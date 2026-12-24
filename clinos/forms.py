from decimal import Decimal
from uuid import uuid4

from django import forms
from django.contrib.auth.models import User
from django.core.signing import BadSignature, Signer
from django.utils import timezone

from .models import SOAP_FIELDS, Encounter, Patient
from .vitals import INPUTS


class Registration(forms.ModelForm):
    class Meta:
        model = Patient
        fields = ["name", "birth_date"]
        widgets = {
            "birth_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
        }

    def clean_birth_date(self):
        date = self.cleaned_data["birth_date"]
        if date > timezone.localdate():
            raise forms.ValidationError(
                "Check the date. Birth date cannot be in the future."
            )
        return date

    def clean_name(self):
        return " ".join(self.cleaned_data["name"].split())


class Identity(forms.Form):
    confirm = forms.CharField(
        label="Confirm patient by entering the medical record number",
        max_length=12,
        widget=forms.TextInput(attrs={"autocomplete": "off"}),
    )

    def __init__(self, patient, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.patient = patient

    def clean_confirm(self):
        if self.cleaned_data["confirm"].upper() != self.patient.mrn:
            raise forms.ValidationError(
                "Number does not match. Check patient identity."
            )
        return self.patient.mrn


class Visit(Identity, forms.ModelForm):
    class Meta:
        model = Encounter
        fields = ["reason"]
        widgets = {"reason": forms.Textarea(attrs={"rows": 3})}


class WalkIn(Visit):
    submission = forms.CharField(widget=forms.HiddenInput)

    def __init__(self, patient, user, *args, **kwargs):
        super().__init__(patient, *args, **kwargs)
        self.signer = Signer(
            salt=f"clinos.walkin.{patient.facility_id}.{patient.pk}.{user.pk}"
        )
        if not self.is_bound:
            self.initial["submission"] = self.signer.sign(str(uuid4()))

    def clean_submission(self):
        try:
            return self.signer.unsign(self.cleaned_data["submission"])
        except BadSignature as exc:
            raise forms.ValidationError(
                "Reopen this patient's new encounter form."
            ) from exc


class Booking(Identity):
    clinician = forms.ModelChoiceField(queryset=User.objects.none())
    starts = forms.DateTimeField(
        label="Start time",
        widget=forms.DateTimeInput(
            attrs={"type": "datetime-local", "step": 1800}, format="%Y-%m-%dT%H:%M"
        ),
    )

    def __init__(self, patient, *args, **kwargs):
        super().__init__(patient, *args, **kwargs)
        assert isinstance(self.fields["clinician"], forms.ModelChoiceField)
        self.fields["clinician"].queryset = User.objects.filter(
            is_active=True,
            assignment__facility=patient.facility,
            assignment__role="clinician",
        ).order_by("username")
        self.fields[
            "starts"
        ].help_text = f"{timezone.get_current_timezone_name()} · Choose a future time on the hour or half hour."

    def clean_starts(self):
        start = self.cleaned_data["starts"]
        local = timezone.localtime(start)
        if (
            start <= timezone.now()
            or local.minute not in [0, 30]
            or local.second
            or local.microsecond
        ):
            raise forms.ValidationError(
                "Choose a future slot on the hour or half hour."
            )
        return start


class ChartAction(Identity):
    revision = forms.IntegerField(min_value=0, widget=forms.HiddenInput)


class Draft(ChartAction):
    body = forms.CharField(
        label="Clinical note", widget=forms.Textarea, max_length=12000
    )


class Amendment(Draft):
    rationale = forms.CharField(label="Reason for amendment", max_length=300)


class Vitals(ChartAction):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for key, m in INPUTS.items():
            self.fields[key] = forms.DecimalField(
                label=f"{m.label} ({m.unit})",
                min_value=Decimal(m.minimum),
                max_value=Decimal(m.maximum),
                decimal_places=m.places,
                max_digits=7,
                required=False,
            )
        self.fields["context"] = forms.CharField(
            label="Measurement context (optional)", required=False, max_length=150
        )
        self.order_fields([*INPUTS, "context", "confirm"])

    def clean(self):
        data = super().clean() or {}
        if self.errors:
            return data
        if not any(data.get(k) is not None for k in INPUTS):
            raise forms.ValidationError("Enter at least one measurement.")
        if data.get("weight") == 0:
            self.add_error("weight", "Weight must be positive.")
        sys, dia = data.get("systolic"), data.get("diastolic")
        if (sys is None) != (dia is None):
            raise forms.ValidationError("Enter both blood pressure values.")
        if sys is not None and sys <= dia:
            raise forms.ValidationError(
                "Check pressure values. Systolic must exceed diastolic."
            )
        return data


class Soap(ChartAction):
    def __init__(self, *args, amend=False, **kwargs):
        super().__init__(*args, **kwargs)
        for key in SOAP_FIELDS:
            self.fields[key] = forms.CharField(
                label=key.title(),
                max_length=2900,
                widget=forms.Textarea(attrs={"rows": 4}),
            )
        if amend:
            self.fields["rationale"] = forms.CharField(
                label="Reason for amendment", max_length=300
            )
        self.order_fields([*SOAP_FIELDS, "rationale", "confirm"])

    def clean(self):
        data = super().clean() or {}
        if not self.errors:
            data["soap"] = {key: data[key] for key in SOAP_FIELDS}
            data["body"] = "\n\n".join(
                f"{key.title()}\n{data[key]}" for key in SOAP_FIELDS
            )
        return data
