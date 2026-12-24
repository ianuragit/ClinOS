from fhir.resources.capabilitystatement import CapabilityStatement
from fhir.resources.encounter import Encounter as EncounterResource
from fhir.resources.observation import Observation as ObservationResource
from fhir.resources.patient import Patient as PatientResource

from .exchange import ADAPTERS
from .models import Observation, Patient
from .vitals import DIASTOLIC, SYSTOLIC, VITALS


def resource(record):
    if isinstance(record, Patient):
        return PatientResource.parse_obj(
            {
                "id": str(record.pk),
                "identifier": [{"value": record.mrn}],
                "name": [{"text": record.name}],
                "birthDate": record.birth_date.isoformat(),
            }
        )
    if isinstance(record, Observation):
        return observation(record)
    period = {"start": record.created.isoformat()}
    if record.completed:
        period["end"] = record.completed.isoformat()
    return EncounterResource.parse_obj(
        {
            "id": str(record.pk),
            "status": "finished" if record.completed else "in-progress",
            "class": {
                "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
                "code": "AMB",
            },
            "subject": {"reference": f"Patient/{record.patient_id}"},
            "period": period,
            "reasonCode": [{"text": record.reason}],
        }
    )


def metadata():
    return CapabilityStatement.parse_obj(
        {
            "status": "draft",
            "date": "2026-01-01",
            "kind": "capability",
            "fhirVersion": "4.0.1",
            "format": ["json"],
            "rest": [
                {
                    "mode": "server",
                    "resource": [
                        {"type": kind, "interaction": [{"code": "read"}]}
                        for kind in ["Patient", "Encounter", "Observation", *ADAPTERS]
                    ],
                }
            ],
        }
    )


def concept(code):
    return {"coding": [{"system": "http://loinc.org", "code": code}]}


def quantity(spec, value):
    return {
        "value": value,
        "unit": spec.unit,
        "code": spec.ucum,
        "system": "http://unitsofmeasure.org",
    }


def observation(record):
    data = {
        "id": str(record.pk),
        "status": record.status,
        "category": [
            {
                "coding": [
                    {
                        "system": "http://terminology.hl7.org/CodeSystem/observation-category",
                        "code": "vital-signs",
                    }
                ]
            }
        ],
        "subject": {"reference": f"Patient/{record.encounter.patient_id}"},
        "encounter": {"reference": f"Encounter/{record.encounter_id}"},
        "effectiveDateTime": (record.original_time or record.created).isoformat(),
        "performer": [{"display": record.author.username}],
    }
    if record.status == "entered-in-error":
        data["code"] = concept(
            "85354-9" if record.kind == "pressure" else VITALS[record.kind].loinc
        )
        data["dataAbsentReason"] = {
            "coding": [
                {
                    "system": "http://terminology.hl7.org/CodeSystem/data-absent-reason",
                    "code": "error",
                }
            ]
        }
        return ObservationResource.parse_obj(data)
    if record.context:
        data["note"] = [{"text": record.context}]
    if record.kind == "pressure":
        data["code"] = concept("85354-9")
        data["component"] = [
            {"code": concept(spec.loinc), "valueQuantity": quantity(spec, value)}
            for spec, value in [(SYSTOLIC, record.value), (DIASTOLIC, record.diastolic)]
        ]
    else:
        spec = VITALS[record.kind]
        data["code"] = concept(spec.loinc)
        data["valueQuantity"] = quantity(spec, record.value)
    return ObservationResource.parse_obj(data)
