"""Encounter-scoped work, immutable report versions and private text documents."""

from django import forms
from django.contrib.auth.models import User
from django.db import transaction
from django.utils import timezone

from .care import Conflict, claim_revision
from .forms import ChartAction
from .history_forms import calendar
from .models import Document, Report, Request
from .policy import audit


class OrderForm(ChartAction, forms.ModelForm):
    class Meta:
        model = Request
        fields = ["title", "indication", "priority", "destination", "due", "owner"]
        labels = {
            "title": "Requested service or action",
            "indication": "Clinical indication",
            "destination": "Destination or specialist",
            "due": "Due date",
            "owner": "Responsible clinician",
        }
        widgets = {"due": calendar()}

    def __init__(self, *args, kind, **kwargs):
        super().__init__(*args, **kwargs)
        owner = self.fields["owner"]
        assert isinstance(owner, forms.ModelChoiceField)
        owner.queryset = User.objects.filter(
            is_active=True,
            assignment__role="clinician",
            assignment__facility=self.patient.facility,
        )
        self.fields["destination"].required = kind == "referral"

    def clean_due(self):
        day = self.cleaned_data["due"]
        if day < timezone.localdate():
            raise forms.ValidationError("Choose today or a later date.")
        return day


class ResultForm(ChartAction, forms.ModelForm):
    class Meta:
        model = Report
        fields = ["source", "status", "flag", "findings", "reason"]
        labels = {
            "source": "Reporting service",
            "flag": "Flag as reported",
            "reason": "Reason for correction",
        }
        widgets = {"findings": forms.Textarea(attrs={"rows": 6})}

    def __init__(self, *args, previous, **kwargs):
        super().__init__(*args, **kwargs)
        options = (
            ["corrected"]
            if previous and previous.status != "preliminary"
            else ["preliminary", "final"]
        )
        self.fields["status"] = forms.ChoiceField(
            choices=[(key, key.title()) for key in options]
        )
        if options == ["corrected"]:
            self.fields["reason"].required = True
        else:
            del self.fields["reason"]


class ReviewForm(ChartAction):
    review = forms.CharField(label="Review and next steps", max_length=600)
    verified = forms.BooleanField(
        label="I reviewed this report version and its reported flag."
    )


class Outcome(ChartAction):
    outcome = forms.CharField(label="Outcome or cancellation reason", max_length=600)


class DocumentForm(ChartAction, forms.ModelForm):
    upload = forms.FileField(
        label="Or import a UTF-8 text file (up to 50 KB)",
        required=False,
        widget=forms.FileInput(attrs={"accept": ".txt"}),
    )

    class Meta:
        model = Document
        fields = ["category", "title", "source", "date", "body"]
        labels = {
            "source": "Document author or source",
            "date": "Document date",
            "body": "Document text",
        }
        widgets = {"date": calendar(), "body": forms.Textarea(attrs={"rows": 6})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["body"].required = False
        self.order_fields(
            ["category", "title", "source", "date", "body", "upload", "confirm"]
        )

    def clean_date(self):
        day = self.cleaned_data["date"]
        if day > timezone.localdate():
            raise forms.ValidationError("Document date cannot be in the future.")
        return day

    def clean(self):
        data = super().clean() or {}
        file = data.get("upload")
        if bool(file) == bool(data.get("body")):
            raise forms.ValidationError("Enter text or choose a single text file.")
        if file:
            if not file.name.lower().endswith(".txt") or file.size > 50000:
                raise forms.ValidationError(
                    "Only .txt files up to 50 KB are supported."
                )
            try:
                text = file.read().decode("utf-8-sig")
            except UnicodeDecodeError as exc:
                raise forms.ValidationError("A UTF-8 text file is required.") from exc
            if not text.strip() or any(
                not c.isprintable() and c not in "\n\r\t" for c in text
            ):
                raise forms.ValidationError("Remove binary or control characters.")
            data["body"] = text
        return data


@transaction.atomic
def save(request, visit, action, form, target=None):
    data = form.cleaned_data
    claim_revision(request, visit, data)
    user = request.user
    now = timezone.now()
    if target is None:
        if action in ("lab", "imaging") and visit.completed:
            raise Conflict("Create a new encounter to order diagnostic tests.")
        item = form.save(commit=False)
        item.encounter = visit
        item.author = user
        if action == "document":
            item.imported = bool(data["upload"])
        else:
            item.kind = action
        item.save()
    else:
        target.refresh_from_db()
        if action == "ack":
            if (
                target.superseded
                or target.acknowledged
                or target.order.encounter_id != visit.pk
            ):
                raise Conflict("Review the current report before acknowledging it.")
            target.acknowledged = now
            target.reviewer = user
            target.review = data["review"]
            target.save(update_fields=["reviewer", "acknowledged", "review"])
            item = target
        elif target.encounter_id != visit.pk:
            raise Conflict("Encounter mismatch.")
        elif action == "withdraw":
            if target.withdrawn:
                raise Conflict("Document already withdrawn.")
            target.withdrawn = now
            target.withdrawn_by = user
            target.reason = data["outcome"]
            target.save(update_fields=["withdrawn", "withdrawn_by", "reason"])
            item = target
        elif action == "result":
            if not target.diagnostic or target.state == "revoked":
                raise Conflict("This request cannot receive results.")
            prior = target.report_set.first()
            item = form.save(commit=False)
            if (item.status == "corrected") != bool(
                prior and prior.status != "preliminary"
            ):
                raise Conflict("The report status changed. Reopen the request.")
            if prior:
                prior.superseded = now
                prior.save(update_fields=["superseded"])
            item.version = prior.version + 1 if prior else 1
            item.order = target
            item.author = user
            item.save()
            if item.status != "preliminary" and target.state == "active":
                finish(target, "completed", user, now, "Report received")
        else:
            if (
                target.state != "active"
                or target.report_set.exists()
                or (action == "finish" and target.diagnostic)
            ):
                raise Conflict("Review this request and its existing reports.")
            finish(
                target,
                "completed" if action == "finish" else "revoked",
                user,
                now,
                data["outcome"],
            )
            item = target
    audit(user, "coordination." + action, item.pk)


def finish(order, state, user, now, outcome):
    order.state = state
    order.closed = now
    order.closed_by = user
    order.outcome = outcome
    order.save(update_fields=["state", "closed", "closed_by", "outcome"])
