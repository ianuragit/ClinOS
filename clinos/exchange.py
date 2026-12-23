"""Read-only R4 adapters for chart history and clinical work."""

from base64 import b64encode
from typing import Callable

from fhir.resources.allergyintolerance import AllergyIntolerance
from fhir.resources.condition import Condition
from fhir.resources.diagnosticreport import DiagnosticReport
from fhir.resources.documentreference import DocumentReference
from fhir.resources.medicationrequest import MedicationRequest
from fhir.resources.medicationstatement import MedicationStatement
from fhir.resources.servicerequest import ServiceRequest
from fhir.resources.task import Task
from pydantic import BaseModel

from .models import (
    Allergy,
    Diagnosis,
    Document,
    Entry,
    Medication,
    Prescription,
    Report,
    Request,
)


def coding(system, code):
    return {
        "coding": [
            {"system": "http://terminology.hl7.org/CodeSystem/" + system, "code": code}
        ]
    }


def condition(r):
    result = {
        "clinicalStatus": coding(
            "condition-clinical", "resolved" if r.ended else "active"
        ),
        "verificationStatus": coding("condition-ver-status", r.verification),
        "code": {"text": r.name},
        "recordedDate": r.created.isoformat(),
    }
    if r.onset:
        result["onsetDateTime"] = r.onset.isoformat()
    if r.narrative:
        result["note"] = [{"text": r.narrative}]
    return result


def allergy(r):
    reaction = {"manifestation": [{"text": r.reaction}]}
    if r.severity != "unknown":
        reaction["severity"] = r.severity
    return {
        "clinicalStatus": coding(
            "allergyintolerance-clinical", "inactive" if r.ended else "active"
        ),
        "verificationStatus": coding(
            "allergyintolerance-verification",
            "confirmed" if r.verification == "confirmed" else "unconfirmed",
        ),
        "code": {"text": r.name},
        "reaction": [reaction],
        "recordedDate": r.created.isoformat(),
    }


def medication(r):
    result = {
        "status": "stopped" if r.ended else "active",
        "medicationCodeableConcept": {"text": r.name},
        "dateAsserted": r.created.isoformat(),
        "dosage": [{"text": r.instructions}],
        "informationSource": {"display": r.get_source_display()},
    }
    if r.started or r.stopped:
        result["effectivePeriod"] = {
            key: value.isoformat()
            for key, value in [("start", r.started), ("end", r.stopped)]
            if value
        }
    return result


def prescription(r):
    return {
        "status": "cancelled" if r.ended else "active",
        "intent": "order",
        "authoredOn": r.signed.isoformat(),
        "medicationCodeableConcept": {"text": f"{r.name} {r.strength}"},
        "requester": {"display": r.signed_by.username},
        "dosageInstruction": [
            {
                "text": " · ".join(
                    [r.dose, r.route, r.frequency, r.duration, r.instructions]
                )
            }
        ],
        "note": [
            {"text": f"Simulation only. Invalid for dispensing. Quantity {r.quantity}"}
        ],
    }


def service(r):
    data = {
        "status": r.state,
        "intent": "order",
        "priority": r.priority,
        "code": {"text": r.title},
        "category": [{"text": r.get_kind_display()}],
        "reasonCode": [{"text": r.indication}],
        "requester": {"display": r.author.username},
        "authoredOn": r.created.isoformat(),
        "occurrencePeriod": {"end": r.due.isoformat()},
    }
    if r.destination:
        data["performer"] = [{"display": r.destination}]
    return data


def task(r):
    return {
        "status": {
            "active": "requested",
            "revoked": "cancelled",
            "completed": "completed",
        }[r.state],
        "intent": "order",
        "priority": r.priority,
        "description": r.title,
        "reasonCode": {"text": r.indication},
        "owner": {"display": r.owner.username},
        "restriction": {"period": {"end": r.due.isoformat()}},
        "authoredOn": r.created.isoformat(),
    }


def report(r):
    return {
        "status": r.status,
        "basedOn": [{"reference": f"ServiceRequest/{r.order_id}"}],
        "code": {"text": r.order.title},
        "performer": [{"display": r.source}],
        "conclusion": r.findings,
        "conclusionCode": [{"text": "Reported flag: " + r.get_flag_display()}],
    }


def document(r):
    return {
        "status": "current",
        "description": r.title,
        "type": {"text": r.get_category_display()},
        "date": r.created.isoformat(),
        "author": [{"display": r.source}],
        "content": [
            {
                "attachment": {
                    "contentType": "text/plain",
                    "title": r.title,
                    "creation": r.date.isoformat(),
                    "data": b64encode(r.body.encode()).decode(),
                }
            }
        ],
    }


ADAPTERS: dict[str, tuple[type[Entry], type[BaseModel], Callable]] = {
    "Condition": (Diagnosis, Condition, condition),
    "AllergyIntolerance": (Allergy, AllergyIntolerance, allergy),
    "MedicationStatement": (Medication, MedicationStatement, medication),
    "MedicationRequest": (Prescription, MedicationRequest, prescription),
    "ServiceRequest": (Request, ServiceRequest, service),
    "Task": (Request, Task, task),
    "DiagnosticReport": (Report, DiagnosticReport, report),
    "DocumentReference": (Document, DocumentReference, document),
}


def resource(kind, record):
    _, schema, mapper = ADAPTERS[kind]
    visit = record.order.encounter if kind == "DiagnosticReport" else record.encounter
    data = mapper(record)
    data["id"] = str(record.pk)
    data["meta"] = {
        "tag": [
            {
                "system": "http://terminology.hl7.org/CodeSystem/v3-ActReason",
                "code": "HTEST",
                "display": "test health data",
            }
        ]
    }
    patient_key = {"AllergyIntolerance": "patient", "Task": "for"}.get(kind, "subject")
    data[patient_key] = {"reference": f"Patient/{visit.patient_id}"}
    ref = {"reference": f"Encounter/{visit.pk}"}
    if kind == "DocumentReference":
        data["context"] = {"encounter": [ref]}
    else:
        data["context" if kind == "MedicationStatement" else "encounter"] = ref
    return schema.parse_obj(data)
