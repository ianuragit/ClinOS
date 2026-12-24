# System and workflow

```mermaid
flowchart LR
    Browser -->|Cookie and CSRF| Django
    subgraph Application
    Django --> Policy
    Policy --> Forms
    Forms --> Records
    Policy --> Records
    Records --> FHIR
    Records --> Audit
    end
    Records --> DB[(PostgreSQL or SQLite)]
    Audit --> DB
```

```mermaid
flowchart TD
    Login --> Directory --> Search
    Search -->|Verified match| Profile
    Search -->|No match| Register
    Register -->|Possible duplicate| Search
    Register -->|Accepted| Profile
    Profile -->|Clinician| Verify[Check identity and enter MRN]
    Verify -->|Mismatch| Verify
    Verify -->|Confirmed| Save[Commit encounter and audit]
    Profile --> Book --> Arrival[Check in] --> Queue
    Queue -->|Assigned clinician| Verify
    Save --> Chart
    Chart --> Vitals --> Chart
    Vitals --> Correction --> History
    Chart --> Problems[Diagnoses, allergies and medication history]
    Problems --> Rx[Draft simulated prescription]
    Rx --> Review[Review patient history] --> Attest[Sign demo prescription]
    Attest --> Cancel
    Chart --> SOAP --> Sign
    Chart --> Draft --> Sign --> Complete
    Chart --> Order --> Report --> ReviewResult[Acknowledge current version]
    Report --> CorrectionReport[Correct report] --> ReviewResult
    ReviewResult --> FollowUp[Assign follow-up or referral] --> Outcome
    Chart --> Documents
    Chart --> Print[Print summary]
    Sign --> Amend
    Complete --> Amend
    Amend --> History
```

See [domain boundaries](domain-boundaries.md), [data model](data-model.md), [deployment](deployment.md), [decisions](decisions/0001-stack.md), [security](security.md), [threat model](threat-model.md), [safety](clinical-safety.md), [data governance](data-governance.md) and [localization](internationalization.md).
