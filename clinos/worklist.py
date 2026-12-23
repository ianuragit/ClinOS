from django.db.models import Case, Value, When
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_safe

from . import coordination as service
from .care import Conflict
from .forms import ChartAction
from .models import Allergy, Document, Encounter, Report, Request
from .policy import audit, error
from .records import retrieve
from .views import clinical, form_methods

NEW = {
    "lab": "Order lab test",
    "imaging": "Order imaging",
    "referral": "Create referral",
    "followup": "Add follow-up",
    "document": "Save document",
}
UPDATE = {
    "result": "Record result",
    "ack": "Acknowledge result",
    "finish": "Complete request",
    "cancel": "Cancel request",
    "withdraw": "Withdraw document",
}


@clinical
@form_methods
def change(request, pk, action, target=None):
    visit = retrieve(request, Encounter, pk, "web")
    if not visit or action not in (UPDATE if target else NEW):
        return error(request, 404)
    if (
        request.method == "POST"
        and int(request.META.get("CONTENT_LENGTH") or 0) > 256000
    ):
        return HttpResponse("Form too large. Use a text file up to 50 KB.", status=413)
    data = request.POST if request.method == "POST" else None
    initial = {"revision": visit.revision, "owner": request.user.pk}
    args = (visit.patient, data)
    item = None
    form: ChartAction
    if not target:
        if action == "document":
            form = service.DocumentForm(
                *args,
                files=request.FILES if data is not None else None,
                initial=initial,
            )
        else:
            form = service.OrderForm(*args, kind=action, initial=initial)
    else:
        if action == "ack":
            item = Report.objects.filter(order__encounter=visit, pk=target).first()
            form = service.ReviewForm(*args, initial=initial)
        elif action == "withdraw":
            item = visit.document_set.filter(pk=target).first()
            form = service.Outcome(*args, initial=initial)
        else:
            item = visit.request_set.filter(pk=target).first()
            if action == "result" and item:
                form = service.ResultForm(
                    *args, initial=initial, previous=item.report_set.first()
                )
            else:
                form = service.Outcome(*args, initial=initial)
        if not item:
            audit(request.user, "coordination.unavailable", target)
            return error(request, 404)
        audit(request.user, "coordination.read", target)
    conflict = None
    if form.is_valid():
        try:
            service.save(request, visit, action, form, item)
        except Conflict as exc:
            conflict = str(exc)
        else:
            return redirect("chart", pk)
    return render(
        request,
        "coordination_form.html",
        {
            "visit": visit,
            "patient": visit.patient,
            "form": form,
            "action": action,
            "title": (UPDATE if target else NEW)[action],
            "item": item,
            "conflict": conflict,
        },
        status=409 if conflict else 200,
    )


@clinical
@require_safe
def inbox(request):
    audit(request.user, "worklist.read")
    orders = Request.objects.filter(encounter__patient__facility=request.facility)
    pending = (
        Report.objects.filter(order__in=orders, acknowledged=None, superseded=None)
        .select_related("order__encounter__patient", "order__owner")
        .order_by(
            Case(When(flag="critical", then=Value(0)), default=Value(1)), "created"
        )
    )
    active = (
        orders.filter(state="active")
        .select_related("encounter__patient", "owner")
        .order_by("due", "created")
    )
    return render(
        request,
        "inbox.html",
        {"pending": pending, "active": active, "today": timezone.localdate()},
    )


@clinical
@require_safe
def document(request, pk):
    item = retrieve(request, Document, pk, "web")
    if not item or item.withdrawn:
        return error(request, 404)
    response = HttpResponse(item.body, content_type="text/plain; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="document-{pk}.txt"'
    return response


@clinical
@require_safe
def summary(request, pk):
    visit = retrieve(request, Encounter, pk, "summary")
    if not visit:
        return error(request, 404)
    audit(request.user, "summary.read", pk)
    return render(
        request,
        "summary.html",
        {
            "patient": visit.patient,
            "visit": visit,
            "generated": timezone.now(),
            "note": visit.note_set.exclude(state="draft").first(),
            "readings": visit.observation_set.filter(correction__isnull=True),
            "allergies": Allergy.objects.filter(
                encounter__patient=visit.patient, ended=None
            ),
            "prescriptions": visit.prescription_set.filter(
                signed__isnull=False, ended=None
            ),
            "orders": visit.request_set.select_related("owner").prefetch_related(
                "report_set"
            ),
            "documents": visit.document_set.filter(withdrawn=None),
        },
    )
