"""Patient-wide lists with an encounter and staff member for each change."""

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from . import care
from .history_forms import AllergyForm, MedicationForm, PrescriptionForm, ProblemForm
from .models import (
    Allergy,
    Correction,
    Diagnosis,
    Medication,
    Observation,
    Patient,
    Prescription,
)
from .policy import audit

ENTRIES = {
    "diagnosis": (Diagnosis, ProblemForm, "Add diagnosis", "Resolve diagnosis"),
    "allergy": (Allergy, AllergyForm, "Record allergy", "Inactivate allergy"),
    "medication": (
        Medication,
        MedicationForm,
        "Record medication",
        "Discontinue medication",
    ),
    "prescription": (
        Prescription,
        PrescriptionForm,
        "Draft prescription",
        "Cancel prescription",
    ),
}


def summary(patient):
    def entries(model):
        return (
            model.objects.filter(encounter__patient=patient)
            .select_related("author", "ended_by", "encounter")
            .order_by(F("ended").asc(nulls_first=True), "-created")
        )

    return {
        "problems": entries(Diagnosis),
        "allergies": entries(Allergy),
        "medications": entries(Medication),
        "prescriptions": entries(Prescription).select_related("signed_by"),
    }


@transaction.atomic
def change(request, visit, kind, action, item, form):
    data = form.cleaned_data
    care.claim_revision(request, visit, data)
    if visit.completed and not (kind == "prescription" and action == "end"):
        raise care.Conflict("Use an open encounter to update patient history.")
    patients = Patient.objects.filter(
        pk=visit.patient_id,
        facility=request.facility,
        history_revision=data["history_revision"],
    )
    if patients.update(history_revision=F("history_revision") + 1) != 1:
        raise care.Conflict(
            "Patient history changed. Review the current chart before continuing."
        )
    if action == "add":
        item = form.save(commit=False)
        item.encounter = visit
        item.author = request.user
        if kind == "medication" and item.stopped:
            item.ended = timezone.now()
            item.ended_by = request.user
            item.end_visit = visit
            item.end_reason = "Historical medication"
        item.save()
    else:
        item.refresh_from_db()
        if item.ended or item.encounter.patient_id != visit.patient_id:
            raise care.Conflict("This entry is no longer active.")
        if action == "sign":
            if (
                item.signed
                or item.author_id != request.user.pk
                or item.encounter_id != visit.pk
                or not data["reviewed"]
            ):
                raise care.Conflict(
                    "Only the original prescriber can sign a pending draft in this encounter."
                )
            item.signed = timezone.now()
            item.signed_by = request.user
            item.reviewed_revision = data["history_revision"]
            item.save(update_fields=["signed", "signed_by", "reviewed_revision"])
        else:
            item.ended = timezone.now()
            item.ended_by = request.user
            item.end_reason = data["reason"]
            item.end_visit = visit
            if kind == "medication":
                item.stopped = timezone.localdate()
            item.save()
    audit(request.user, f"{kind}.{action}", item.pk)


@transaction.atomic
def correct(request, visit, reading, action, data):
    care.claim_revision(request, visit, data)
    if (
        reading.encounter_id != visit.pk
        or Correction.objects.filter(original=reading).exists()
    ):
        raise care.Conflict("This reading has already been withdrawn.")
    replacement = None
    if action == "replace":
        value = data["systolic" if reading.kind == "pressure" else reading.kind]
        if (reading.value, reading.diastolic, reading.context) == (
            value,
            data.get("diastolic"),
            data["context"],
        ):
            raise care.Conflict(
                "The replacement must change the reading or its context."
            )
        replacement = Observation.objects.create(
            encounter=visit,
            author=request.user,
            kind=reading.kind,
            value=value,
            diastolic=data.get("diastolic"),
            context=data["context"],
            original_time=reading.original_time or reading.created,
        )
        audit(request.user, "observation.replacement", replacement.pk)
    Correction.objects.create(
        original=reading,
        replacement=replacement,
        author=request.user,
        reason=data["reason"],
    )
    audit(request.user, "observation.withdraw", reading.pk)
