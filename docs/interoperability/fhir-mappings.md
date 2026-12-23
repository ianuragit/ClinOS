# R4 mappings

| Source | Wire representation |
|---|---|
| Patient UUID, MRN, full name, birth date | Patient.id, identifier[0].value, name[0].text, birthDate |
| Encounter UUID and created time | Encounter.id and period.start in UTC |
| Encounter patient and reason | subject.reference as Patient/{uuid} and reasonCode[0].text |
| Ambulatory visit | status in-progress or finished, class AMB from http://terminology.hl7.org/CodeSystem/v3-ActCode and period.end on completion |
| Observation UUID, encounter and patient | Observation.id, encounter.reference and subject.reference |
| Save time, recorder, optional measurement context | effectiveDateTime, performer.display and note[0].text |

MRNs have deployment-local meaning. Do not match across servers by value. No coded diagnoses, inferred sex, practitioner references, version history or assigning authority URI are emitted.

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
