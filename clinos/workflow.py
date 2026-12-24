from django import forms
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_safe

from . import care, history, records
from .forms import Amendment, Booking, ChartAction, Draft, Identity, Soap, Visit, Vitals
from .history_forms import End, Replace, Review, Withdraw
from .models import Appointment, Encounter, Patient, Prescription
from .policy import audit, error
from .views import clinical, form_methods, staff


class Day(forms.Form):
    date = forms.DateField(
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
    )


@staff
@require_safe
def schedule(request):
    today = timezone.localdate()
    form = Day(request.GET or None, initial={"date": today})
    day = form.cleaned_data["date"] if form.is_valid() else today
    audit(request.user, "schedule.read")
    items = Appointment.objects.filter(
        patient__facility=request.facility
    ).select_related("patient", "clinician")
    return render(
        request,
        "schedule.html",
        {
            "form": form,
            "day": day,
            "zone": timezone.get_current_timezone_name(),
            "queue": items.filter(state="waiting").order_by("checked_in"),
            "bookings": items.filter(starts__date=day),
        },
    )


def action_page(request, patient, form, title, **context):
    return render(
        request,
        "action.html",
        {"patient": patient, "form": form, "title": title, **context},
        status=409 if context.get("conflict") else 200,
    )


@staff
@form_methods
def booking(request, pk):
    patient = records.retrieve(request, Patient, pk, "web")
    if not patient:
        return error(request, 404)
    form = Booking(patient, request.POST if request.method == "POST" else None)
    if form.is_valid():
        try:
            care.book(request, form)
        except care.Conflict as exc:
            form.add_error(None, str(exc))
        else:
            return redirect("profile", pk)
    return action_page(request, patient, form, "Schedule appointment")


APPOINTMENT_ACTIONS = {
    "check-in": "Check in",
    "cancel": "Cancel appointment",
    "start": "Start scheduled encounter",
}


@staff
@form_methods
def appointment(request, pk, action):
    if action not in APPOINTMENT_ACTIONS:
        return error(request, 404)
    item = records.retrieve(request, Appointment, pk, "web")
    if not item:
        return error(request, 404)
    if action == "start" and (
        request.role != "clinician" or item.clinician_id != request.user.pk
    ):
        audit(request.user, "denied.appointment.start", pk)
        return error(request, 403)
    form_class = Visit if action == "start" else Identity
    form = form_class(item.patient, request.POST if request.method == "POST" else None)
    conflict = None
    if form.is_valid():
        try:
            visit = care.transition(request, item, action, form)
        except care.Conflict as exc:
            conflict = str(exc)
        else:
            if visit:
                return redirect("chart", visit.pk)
            return redirect("profile", item.patient_id)
    return action_page(
        request,
        item.patient,
        form,
        APPOINTMENT_ACTIONS[action],
        item=item,
        conflict=conflict,
    )


ACTIONS = {
    "vitals": ("Record vital signs", Vitals),
    "soap": ("Save SOAP draft", Soap),
    "draft": ("Save draft", Draft),
    "sign": ("Sign note", ChartAction),
    "amend": ("Sign amendment", Amendment),
    "complete": ("Complete encounter", ChartAction),
}


@clinical
@require_safe
def chart(request, pk):
    visit = records.retrieve(request, Encounter, pk, "web")
    if not visit:
        return error(request, 404)
    notes = list(visit.note_set.select_related("author"))
    latest = notes[0] if notes else None
    actions = care.available(visit, latest)
    if latest and latest.author_id != request.user.pk and "sign" in actions:
        actions.remove("sign")
    audit(request.user, "chart.history", pk)
    return render(
        request,
        "chart.html",
        {
            "visit": visit,
            "patient": visit.patient,
            "actions": actions,
            "orders": visit.request_set.select_related(
                "owner", "author", "closed_by"
            ).prefetch_related("report_set__author", "report_set__reviewer"),
            "documents": visit.document_set.select_related("author", "withdrawn_by"),
            **history.summary(visit.patient),
            "latest": latest,
            "history": notes[1:],
            "readings": visit.observation_set.select_related(
                "author",
                "correction__author",
                "correction__replacement",
                "origin__original",
            ),
        },
    )


@clinical
@form_methods
def write(request, pk, action):
    if action not in ACTIONS:
        return error(request, 404)
    visit = records.retrieve(request, Encounter, pk, "web")
    if not visit:
        return error(request, 404)
    latest = visit.note_set.first()
    title, form_class = ACTIONS[action]
    initial = {"revision": visit.revision, "body": latest.body if latest else ""}
    payload = request.POST if request.method == "POST" else None
    if action == "soap" or (action in ("draft", "amend") and latest and latest.soap):
        if action == "soap":
            action = "draft"
        if latest:
            initial.update(latest.soap)
        form = Soap(visit.patient, payload, initial=initial, amend=action == "amend")
    else:
        form = form_class(visit.patient, payload, initial=initial)
    conflict = None
    if action == "sign" and latest and latest.author_id != request.user.pk:
        audit(request.user, "denied.note.sign", pk)
        return error(request, 403)
    if action not in care.available(visit, latest):
        conflict = "This action is unavailable. Review the current chart."
    elif form.is_valid():
        try:
            care.document(request, visit, action, form.cleaned_data)
        except care.Conflict as exc:
            conflict = str(exc)
        else:
            return redirect("chart", pk)
    return action_page(
        request,
        visit.patient,
        form,
        title,
        visit=visit,
        latest=latest,
        action=action,
        conflict=conflict,
    )


@clinical
@form_methods
def entry(request, pk, kind, target=None, action="add"):
    if (
        kind not in history.ENTRIES
        or action not in ("add", "end", "sign")
        or (action == "sign" and kind != "prescription")
        or (action == "add") != (target is None)
    ):
        return error(request, 404)
    visit = records.retrieve(request, Encounter, pk, "web")
    if not visit:
        return error(request, 404)
    model, form_class, title, end_title = history.ENTRIES[kind]
    item = None
    if target:
        item = model._default_manager.filter(
            encounter__patient=visit.patient, pk=target
        ).first()
        if not item:
            audit(request.user, "unavailable." + kind, target)
            return error(request, 404)
        if action == "sign":
            if item.author_id != request.user.pk or item.encounter_id != visit.pk:
                audit(request.user, "denied.prescription.sign", target)
                return error(request, 403)
            form_class, title = Review, "Sign demo prescription"
        else:
            form_class, title = End, end_title
    audit(request.user, "history.review", visit.patient_id)
    form = form_class(
        visit.patient,
        request.POST if request.method == "POST" else None,
        initial={
            "revision": visit.revision,
            "history_revision": visit.patient.history_revision,
        },
    )
    conflict = None
    if (visit.completed and not (kind == "prescription" and action == "end")) or (
        item
        and (
            item.ended
            or (action == "sign" and isinstance(item, Prescription) and item.signed)
        )
    ):
        conflict = "This action is no longer available. Review the chart."
    elif form.is_valid():
        try:
            history.change(request, visit, kind, action, item, form)
        except care.Conflict as exc:
            conflict = str(exc)
        else:
            return redirect("chart", pk)
    return action_page(
        request,
        visit.patient,
        form,
        title,
        visit=visit,
        kind=kind,
        entry=item,
        conflict=conflict,
        **history.summary(visit.patient),
    )


@clinical
@form_methods
def correction(request, pk, target, action):
    if action not in ("withdraw", "replace"):
        return error(request, 404)
    visit = records.retrieve(request, Encounter, pk, "web")
    if not visit:
        return error(request, 404)
    reading = visit.observation_set.filter(pk=target).first()
    if not reading:
        audit(request.user, "unavailable.observation", target)
        return error(request, 404)
    audit(request.user, "observation.review", target)
    initial = {"revision": visit.revision, "context": reading.context}
    data = request.POST if request.method == "POST" else None
    form: Replace | Withdraw
    if action == "replace":
        title = "Replace reading"
        form = Replace(visit.patient, data, initial=initial, reading=reading)
    else:
        title = "Mark entered in error"
        form = Withdraw(visit.patient, data, initial=initial)
    conflict = None
    if hasattr(reading, "correction"):
        conflict = "This reading was already withdrawn."
    elif form.is_valid():
        try:
            history.correct(request, visit, reading, action, form.cleaned_data)
        except care.Conflict as exc:
            conflict = str(exc)
        else:
            return redirect("chart", pk)
    return action_page(
        request,
        visit.patient,
        form,
        title,
        visit=visit,
        reading=reading,
        conflict=conflict,
    )
