# Prioritized implementation backlog

See the [capability matrix](docs/interoperability/capability-matrix.md) for the current implementation. Patient history, SOAP charting, simulated prescriptions and observation corrections are available for synthetic testing. Licensing awaits owner approval.

1. **Clinical review and correction safety.** Review measurement bounds and units, validate correction notifications and history reconciliation, formalize co-signing and chart access policy, and test recovery after interrupted writes. Address walk-in retry safety, concurrent registration and namesake resolution.
2. **Clinic operations.** Add practitioner availability, atomic rescheduling, no-show handling and check-out. Evaluate configurable durations, handoffs and per-facility time zones with clinical staff.
3. **Operational controls.** Add least-privilege database roles, MFA/OIDC, role-change auditing, consent, protected audit export, privacy procedures and restore drills. Block real data until independently assessed.
4. **Chart and interoperability.** Validate terminology, expand structured result values and add referral feedback and result escalation workflows. Evaluate isolated file scanning and quarantine before enabling binary clinical attachments. Independently validate profiles, terminology and SMART authorization before external integration.
5. **Localization and release readiness.** Add reviewed translations, optional jurisdiction packs, scale testing, clinical validation, security assessment, accessibility review and release governance.
