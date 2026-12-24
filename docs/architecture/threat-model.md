# Initial threat model

Assets include identity, encounter content, access records, sessions, backups and secrets. Boundaries appear in the [deployment diagram](deployment.md).

| Threat | Existing defense | Residual risk and action |
|---|---|---|
| Stolen credentials or forged requests | Hashing, lockout, CSRF, session expiry | Shared IP denial, phishing and HTTP interception. Require TLS and MFA before exposure. |
| Object substitution or cross-facility access | Scoped lookups, role gate and denials | Insider browsing within facility. Add care relationships and audit monitoring. |
| Injection or script execution | ORM parameters, escaped templates and CSP | Review new output contexts and uploads before enabling. |
| Database or backup theft, ransomware | Isolated DB network, local secret file | Demo DB role is privileged. Enforce encrypted storage and tested offline recovery. |
| Privileged alteration of records or logs | Chart changes preserve note versions and check revisions | Operator can change rows. Require independent immutable audit sink and corrections ledger. |
| Dependency compromise or resource exhaustion | Version pins, paged directory and local ingress | No signed build, API throttling or bounded history. Add provenance checks and load testing. |
