from django.db import transaction
from django.db.models import Q, QuerySet

from .models import (
    Allergy,
    Appointment,
    Diagnosis,
    Document,
    Encounter,
    Facility,
    Medication,
    Observation,
    Patient,
    Prescription,
    Report,
    Request,
)
from .policy import audit


def directory(request, term):
    rows = Patient.objects.filter(facility=request.facility)
    if term:
        rows = rows.filter(Q(name__icontains=term) | Q(mrn__iexact=term))
    audit(request.user, "patient.search")
    return rows


def retrieve(request, model, pk, channel):
    rows: QuerySet
    if model is Patient:
        rows = Patient.objects.filter(facility=request.facility)
    elif model is Observation:
        rows = Observation.objects.filter(
            encounter__patient__facility=request.facility
        ).select_related("encounter", "correction", "author")
    elif model is Report:
        rows = Report.objects.filter(
            order__encounter__patient__facility=request.facility, superseded=None
        ).select_related("order__encounter")
    elif model in (Document, Diagnosis, Allergy, Prescription, Medication, Request):
        rows = model.objects.filter(
            encounter__patient__facility=request.facility
        ).select_related("encounter")
        if model is Document:
            rows = rows.filter(withdrawn=None)
        if model is Prescription:
            rows = rows.filter(signed__isnull=False)
    elif model in (Encounter, Appointment):
        rows = model.objects.filter(patient__facility=request.facility).select_related(
            "patient"
        )
    else:
        raise ValueError("Unknown record type")
    record = rows.filter(pk=pk).first()
    action = "read" if record else "unavailable"
    audit(request.user, f"{channel}.{model.__name__}.{action}", pk)
    return record


@transaction.atomic
def register(request, form):
    patient = form.save(commit=False)
    patient.facility = request.facility
    patient.author = request.user
    # Serialize duplicate checks even when no matching patient row exists yet.
    Facility.objects.select_for_update().get(pk=request.facility.pk)
    if Patient.objects.filter(
        facility=request.facility,
        name__iexact=patient.name,
        birth_date=patient.birth_date,
    ).exists():
        form.add_error(
            None,
            "Possible duplicate. Search existing records and verify identity before proceeding.",
        )
        audit(request.user, "patient.duplicate")
        return None
    patient.save()
    audit(request.user, "patient.create", patient.pk)
    return patient


@transaction.atomic
def start_visit(request, form, appointment=None):
    if appointment is None:
        # The signed form key binds the new UUID to this user and patient.
        visit, created = Encounter.objects.get_or_create(
            pk=form.cleaned_data["submission"],
            patient=form.patient,
            author=request.user,
            defaults={"reason": form.cleaned_data["reason"]},
        )
        if created:
            audit(request.user, "encounter.create", visit.pk)
        elif visit.reason != form.cleaned_data["reason"]:
            form.add_error(
                None,
                "This form was already submitted. Review the patient profile before starting another encounter.",
            )
            audit(request.user, "encounter.retry_conflict", visit.pk)
            return None
        return visit
    visit = form.save(commit=False)
    visit.patient = form.patient
    visit.appointment = appointment
    visit.author = request.user
    visit.save()
    audit(request.user, "encounter.create", visit.pk)
    return visit
