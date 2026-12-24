# Current capabilities

| Surface | Supported | Deferred |
|---|---|---|
| Browser | Login, patient registration, search, scoped audit review | Care-team policies, consent workflows |
| Scheduling | Daily facility schedule, 30-minute appointments, cancellation, day-of check-in, waiting queue and assigned clinician start | Availability, reminders, no-shows, direct rescheduling, check-out |
| Encounter | Walk-ins, measurements, versioned free-text or SOAP notes, signing, completion, amendments, reading corrections | Custom templates, reopening, verified electronic signatures |
| Patient history | Encounter diagnoses, problem resolution, allergy reactions and inactivation, current and historical medications | Validated terminology, allergy testing and automated reconciliation |
| Prescriptions | Draft, review, local signing, cancellation | Legal prescriptions, safety checks, e-prescribing and dispensing |
| REST v1 | Patient, encounter and observation GET by UUID | Collections, write API, external client authorization |
| R4 Patient | GET /fhir/r4/Patient/{uuid} | Searches, writes and custom profiles |
| R4 Encounter | GET /fhir/r4/Encounter/{uuid} with completion state | Searches, writes and custom profiles |
| R4 Observation | GET /fhir/r4/Observation/{uuid} for seven vital sign types | Searches, writes, device and terminology validation |
| R4 server | GET /fhir/r4/metadata | Bundles, history, SMART, external adapters |
| Orders and results | Local lab and imaging requests, manually entered reports, corrections and version-specific acknowledgment | External transmission, automated flags, escalation and structured result components |
| Coordination | Facility worklist, due dates, assigned referrals and follow-ups, completion and cancellation | Reminders, external routing and appointment automation |
| Documents | Private authored and imported UTF-8 text, withdrawal, browser printing and PDF output | Binary attachments, scanning, OCR and signed PDF archiving |
| R4 chart history | Condition, AllergyIntolerance, MedicationStatement, MedicationRequest reads | External terminology validation, legal prescribing |
| R4 work and documents | ServiceRequest, DiagnosticReport, Task and DocumentReference reads | Search, writes, subscriptions and external exchange |
