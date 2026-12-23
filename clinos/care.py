"""Transactional appointment and encounter transitions after scoped retrieval."""

from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from .models import Appointment, Encounter, Note, Observation, Patient
from .policy import audit
from .records import start_visit
from .vitals import VITALS


class Conflict(Exception):
    """The submitted transition no longer applies. Roll back the entire write."""


@transaction.atomic
def book(request, form):
    data = form.cleaned_data
    try:
        item = Appointment.objects.create(
            author=request.user,
            patient=form.patient,
            clinician=data["clinician"],
            starts=data["starts"],
        )
    except IntegrityError as exc:
        raise Conflict(
            "This patient or clinician is already booked in that slot."
        ) from exc
    audit(request.user, "appointment.book", item.pk)
    return item


@transaction.atomic
def transition(request, item, action, form):
    items = Appointment.objects.filter(
        pk=item.pk,
        patient=form.patient,
        patient_id__in=Patient.objects.filter(facility=request.facility),
    )
    if action == "check-in":
        if timezone.localdate(item.starts) != timezone.localdate():
            raise Conflict("Check-in is available on the scheduled day.")
        changed = items.filter(state="booked").update(
            state="waiting", checked_in=timezone.now(), checked_by=request.user
        )
    elif action == "cancel":
        changed = items.filter(state__in=["booked", "waiting"]).update(
            state="cancelled"
        )
    elif action == "start":
        changed = items.filter(state="waiting", clinician=request.user).update(
            state="seen"
        )
    else:
        raise ValueError(action)
    if not changed:
        raise Conflict("Appointment changed. Review the current schedule.")
    audit(request.user, f"appointment.{action}", item.pk)
    if action == "start":
        return start_visit(request, form, item)
    return None


def available(visit, latest):
    if latest and latest.state != "draft":
        return ["amend"] if visit.completed else ["vitals", "amend", "complete"]
    if visit.completed:
        return []
    return ["vitals", "draft", "sign"] if latest else ["vitals", "draft"]


@transaction.atomic
def claim_revision(request, visit, data):
    # One compare-and-swap protects every chart change, including added readings.
    # A joined filter would move the revision predicate into a subquery,
    # where PostgreSQL cannot recheck it after waiting on a concurrent writer.
    rows = Encounter.objects.filter(
        pk=visit.pk,
        patient_id__in=Patient.objects.filter(facility=request.facility),
        revision=data["revision"],
    )
    if rows.update(revision=F("revision") + 1) != 1:
        raise Conflict(
            "Another change was saved. Reopen the chart and review it before entering data again."
        )
    visit.refresh_from_db(fields=["completed"])


@transaction.atomic
def document(request, visit, action, data):
    claim_revision(request, visit, data)
    latest = visit.note_set.first()
    if action not in available(visit, latest):
        raise Conflict("This action is unavailable. Review the current chart.")
    if (
        action in ("draft", "amend")
        and latest
        and bool(latest.soap) != bool(data.get("soap"))
    ):
        raise Conflict("Keep the original note format.")
    if action == "complete":
        if visit.prescription_set.filter(signed=None, ended=None).exists():
            raise Conflict("Sign or cancel outstanding prescription drafts first.")
        visit.completed = timezone.now()
        visit.completed_by = request.user
        visit.save(update_fields=["completed", "completed_by"])
        if visit.appointment_id:
            if not Appointment.objects.filter(
                pk=visit.appointment_id, state="seen"
            ).update(state="completed"):
                raise Conflict(
                    "Review the linked appointment before completing this encounter."
                )
            audit(request.user, "appointment.complete", visit.appointment_id)
        audit(request.user, "encounter.complete", visit.pk)
    elif action == "vitals":
        values = {key: data[key] for key in VITALS if data[key] is not None}
        if data["systolic"] is not None:
            values["pressure"] = data["systolic"]
        for kind, value in values.items():
            observation = Observation.objects.create(
                author=request.user,
                encounter=visit,
                kind=kind,
                value=value,
                diastolic=data["diastolic"] if kind == "pressure" else None,
                context=data["context"],
            )
            audit(request.user, "observation.create", observation.pk)
    else:
        if action == "sign" and latest.author_id != request.user.pk:
            raise Conflict("Only the author of the latest draft can sign it.")
        if action == "amend" and latest.body == data["body"]:
            raise Conflict("Change the note text before signing an amendment.")
        note = Note.objects.create(
            author=request.user,
            encounter=visit,
            version=latest.version + 1 if latest else 1,
            state={"draft": "draft", "sign": "signed", "amend": "amended"}[action],
            body=latest.body if action == "sign" else data["body"],
            rationale=data.get("rationale", ""),
            soap=latest.soap if action == "sign" else data.get("soap", {}),
        )
        audit(request.user, f"note.{action}", note.pk)
