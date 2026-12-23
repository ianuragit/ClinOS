# Relational model

```mermaid
erDiagram
    Organization ||--o{ Facility : contains
    Facility ||--o{ Assignment : scopes
    User ||--o| Assignment : holds
    Facility ||--o{ Patient : registers
    Patient ||--o{ Appointment : books
    User ||--o{ Appointment : provides
    Appointment o|--o| Encounter : opens
    Patient ||--o{ Encounter : has
    Encounter ||--o{ Diagnosis : identifies
    Encounter ||--o{ Allergy : records
    Encounter ||--o{ Medication : reconciles
    Encounter ||--o{ Prescription : originates
    Observation ||--o| Correction : withdrawn
    Correction o|--o| Observation : replaces
    Encounter ||--o{ Note : versions
    Encounter ||--o{ Observation : measurements
    User ||--o{ Patient : registers
    User ||--o{ Encounter : authors
    User ||--o{ Audit : acts
    Facility o|--o{ Audit : scopes
```

Patients and encounters use UUIDs. MRNs are unique random 12-character hexadecimal strings. A facility determines the organization and a patient determines encounter scope. Clinical foreign keys protect referenced rows. Each event stores time, actor, optional facility, action and optional target UUID. The action determines target type. Search text and clinical content are excluded.

Appointments derive scope from the patient. Partial unique constraints enforce patient and clinician exclusivity at an exact start time except for cancelled rows. Scheduled encounters have a one-to-one appointment link. Walk-ins have no link. Arrival records include time and user. Completion updates both linked records in one transaction.

An encounter revision starts at zero. Each visit write increments it using an UPDATE conditioned on the expected revision. Scope uses a patient-ID subquery so the revision predicate stays on the updated row. A stale submission receives HTTP 409. The PostgreSQL race tests cover duplicate writes, starts, check-ins and bookings.

Notes are full snapshots ordered by encounter-local version. Draft edits append rows. Signing copies the latest saved text. Signed amendments require changed text and a rationale. Observation rows hold one decimal reading or paired blood pressure and use creation time as measurement time. All writes include audit events in the same transaction. Privileged database edits are outside these application guarantees.

## Patient history and corrections

Migration 0003 preserves existing notes with empty SOAP metadata. New SOAP versions store a JSON snapshot with fixed subjective, objective, assessment and plan keys plus a generated text representation. The renderer fixes section order independently of database JSON key ordering.

Diagnoses, allergies, medications and prescriptions inherit clinician, creation time and source encounter. They derive the patient through that encounter. Ending a record adds a reason, clinician, time and acting encounter. Medication stop dates describe use independently of the time recorded. A prescription sign operation records the reviewer and history revision. Prescription state does not imply medication use.

Changes to these lists atomically compare and increment both the acting encounter revision and the patient history revision. This serializes history updates across encounters. Clinical details are never accepted from the browser when signing a stored draft. Failures roll back both revisions.

A correction links a unique original observation to its author, reason and optional unique replacement. The original values remain in the restricted chart. Each replacement carries forward original measurement time, records its own creation time and may itself be withdrawn. No subsequent measurement replaces a reading automatically.
