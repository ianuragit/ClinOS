# R4 mappings

| Source | Wire representation |
|---|---|
| Patient UUID, MRN, full name, birth date | Patient.id, identifier[0].value, name[0].text, birthDate |
| Encounter UUID and created time | Encounter.id and period.start in UTC |
| Encounter patient and reason | subject.reference as Patient/{uuid} and reasonCode[0].text |
| Ambulatory visit | status in-progress or finished, class AMB from http://terminology.hl7.org/CodeSystem/v3-ActCode and period.end on completion |
| Observation UUID, encounter and patient | Observation.id, encounter.reference and subject.reference |
| Save time, recorder, optional measurement context | effectiveDateTime, performer.display and note[0].text |

MRNs have deployment-local meaning. Do not match across servers by value. Diagnosis names are exported as text. Unverified local codes, inferred sex, practitioner references, version history and assigning authority URIs are omitted.

## Vital signs

The clinician read route is GET /fhir/r4/Observation/{uuid}. Find IDs in the encounter chart or REST encounter. New readings have status final, category vital-signs and measurement time at entry. LOINC codes use http://loinc.org. Numeric quantities use http://unitsofmeasure.org. Ranges are synthetic input guards pending clinical review. They do not indicate normal values.

| Measurement | LOINC | UCUM | Demo bounds | Decimal places |
|---|---|---|---|---|
| Heart rate | 8867-4 | /min | 1–350 | 0 |
| Respiratory rate | 9279-1 | /min | 1–150 | 0 |
| Body temperature | 8310-5 | Cel | 20–50 | 1 |
| Oxygen saturation | 2708-6 | % | 0–100 | 0 |
| Height | 8302-2 | cm | 10–300 | 1 |
| Weight | 29463-7 | kg | above 0 through 1000 | 3 |
| Systolic | 8480-6 | mm[Hg] | 1–400 | 0 |
| Diastolic | 8462-4 | mm[Hg] | 1–300 | 0 |

Blood pressure is one 85354-9 panel with systolic and diastolic component quantities. It has no top-level valueQuantity. All other observations use one valueQuantity. Recorder names are display text only. Clinical notes, appointment metadata, and device identifiers are outside this contract. No implementation guide or profile compliance is claimed.

### Corrections

A direct read of a withdrawn UUID returns status entered-in-error, dataAbsentReason error and no quantity, component values or context. A replacement has a new UUID, status corrected and the original effectiveDateTime. Its performer display identifies the correcting clinician. Use REST replacement_id to trace a replacement. FHIR history, Provenance resources, notifications and correction searches are unavailable. Clients must refresh cached records before use.

## Additional clinician reads

GET /fhir/r4/{resourceType}/{uuid} uses the same session and facility restrictions as Patient. Use the case-sensitive names below and the resource IDs shown on the chart. Each representation carries patient and encounter references plus a test-data tag. Check /fhir/r4/metadata for the supported read interactions.

| R4 type | Source and interpretation |
|---|---|
| Condition | Diagnosis name, provisional or confirmed verification, active or resolved state, optional onset and narrative |
| AllergyIntolerance | Allergen, reaction, known severity, reported as unconfirmed or confirmed, active or inactive |
| MedicationStatement | Reported medication, source, directions and dates of use when available |
| MedicationRequest | Signed simulated prescription only. Includes cancellation state, authored time, instructions and a warning against dispensing. No drafts. |
| ServiceRequest | Lab, imaging or referral request. Includes category, service, indication, priority, destination when given and due date. |
| DiagnosticReport | Current report UUID, source, findings, reported flag, preliminary/final/corrected status and basedOn reference to ServiceRequest |
| Task | Follow-up request, responsible staff display, reason, deadline and requested/completed/cancelled state |
| DocumentReference | Current document source, category, date, title and inline base64 UTF-8 plain text. Treat the whole response as sensitive. |

Superseded reports, withdrawn documents and unsigned prescriptions return 404. A follow-up UUID is available as Task only. A diagnostic or referral UUID is available as ServiceRequest only. Acknowledgment is a local workflow, independent of report status. No FHIR search, write, history, binary storage, clinical note or acknowledgment endpoint is provided. Test-data tags do not make simulated records suitable for use by clinical systems.
