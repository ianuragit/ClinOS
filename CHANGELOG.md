# Changelog

## Unreleased

- Added lab and radiology requests, a clinician worklist, versioned results and explicit acknowledgment.
- Added referrals, assigned follow-ups, private clinical text documents and printable encounter summaries.
- Added eight R4 read types, migration 0004, concurrent acknowledgment checks and a browser-to-PDF regression.

- Added patient-wide problems, allergies, reported medication lists and local prescription drafts with explicit review, signature and cancellation.
- Added SOAP drafts, signatures and amendments, retaining prior free-text notes.
- Added observation withdrawal and replacement. Consumers must inspect observation status before reading values. Withdrawn records omit measurements.
- Added migration 0003, cross-encounter conflict checks and clinical workflow regressions.

- Added facility schedules, arrival queue, cancellations and linked ambulatory encounters.
- Added draft revisions, explicit signing, completion and signed amendments with preserved history.
- Added vital signs, paired blood pressure, R4 Observation and matching REST reads. Finished encounters now include an end time.
- Added migration 0002, PostgreSQL concurrency regressions and a scheduled-care Chromium journey.

- Added a synthetic outpatient workflow with facility assignments, audit review, registration, search and ambulatory encounter creation.
- Added read-only REST and R4 representations, local Compose setup, tests and engineering documentation.
