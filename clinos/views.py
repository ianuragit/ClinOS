from django.core.paginator import Paginator
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods, require_safe

from . import exchange, fhir, history, records
from .forms import Registration, WalkIn
from .models import Audit, Observation, Patient, Request
from .policy import allowed, audit, error
from .vitals import VITALS

staff = allowed("clinician", "reception")
clinical = allowed("clinician")
form_methods = require_http_methods(["GET", "POST"])


@allowed("clinician", "reception", "auditor")
@form_methods
def home(request):
    if request.role == "auditor":
        audit(request.user, "audit.review")
        events = (
            Audit.objects.filter(facility=request.facility)
            .select_related("actor")
            .order_by("-at")[:100]
        )
        return render(request, "audit.html", {"events": events})
    term = request.POST.get("q", "").strip()[:150]
    page = Paginator(records.directory(request, term), 15).get_page(
        request.POST.get("page")
    )
    return render(request, "home.html", {"page": page, "term": term})


@staff
@form_methods
def register(request):
    form = Registration(request.POST if request.method == "POST" else None)
    if form.is_valid():
        patient = records.register(request, form)
        if patient:
            return redirect("profile", patient.pk)
    return render(request, "register.html", {"form": form})


@staff
@require_safe
def profile(request, pk):
    patient = records.retrieve(request, Patient, pk, "web")
    if not patient:
        return error(request, 404)
    visits = None
    if request.role == "clinician":
        audit(request.user, "encounter.history", pk)
        visits = patient.encounter_set.select_related("author").all()
    audit(request.user, "appointment.history", pk)
    return render(
        request,
        "profile.html",
        {
            "patient": patient,
            "visits": visits,
            **(history.summary(patient) if request.role == "clinician" else {}),
            "bookings": patient.appointment_set.select_related("clinician").order_by(
                "-starts"
            ),
        },
    )


@clinical
@form_methods
def encounter(request, pk):
    patient = records.retrieve(request, Patient, pk, "web")
    if not patient:
        return error(request, 404)
    form = WalkIn(
        patient, request.user, request.POST if request.method == "POST" else None
    )
    if form.is_valid() and records.start_visit(request, form):
        return redirect("profile", pk)
    return render(request, "visit.html", {"form": form, "patient": patient})


def fhir_response(value):
    return HttpResponse(value.json(), content_type="application/fhir+json")


@clinical
@require_safe
def metadata(request):
    audit(request.user, "fhir.metadata")
    return fhir_response(fhir.metadata())


@clinical
@require_safe
def detail(request, pk, model, channel):
    record = records.retrieve(request, model, pk, channel)
    if not record:
        return error(request, 404)
    if channel == "fhir":
        return fhir_response(fhir.resource(record))
    data = {"id": record.pk, "created": record.created}
    if model is Patient:
        data.update(name=record.name, birth_date=record.birth_date, mrn=record.mrn)
    elif model is Observation:
        data.update(
            status=record.status, effective=record.original_time or record.created
        )
        if record.status == "entered-in-error":
            data.update(
                encounter_id=record.encounter_id,
                kind=record.kind,
                replacement_id=record.correction.replacement_id,
            )
            return JsonResponse(data)
        data.update(
            encounter_id=record.encounter_id,
            kind=record.kind,
            value=record.value,
            diastolic=record.diastolic,
            unit="mm[Hg]" if record.kind == "pressure" else VITALS[record.kind].ucum,
            context=record.context,
        )
    else:
        data.update(
            patient_id=record.patient_id,
            reason=record.reason,
            completed=record.completed,
            observation_ids=list(
                record.observation_set.filter(correction__isnull=True).values_list(
                    "pk", flat=True
                )
            ),
        )
    return JsonResponse(data)


@clinical
@require_safe
def exchange_read(request, pk, kind):
    model = exchange.ADAPTERS[kind][0]
    record = records.retrieve(request, model, pk, "fhir")
    if not record or (
        model is Request and (kind == "Task") != (record.kind == "followup")
    ):
        return error(request, 404)
    return fhir_response(exchange.resource(kind, record))
