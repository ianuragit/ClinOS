# Security evidence

| Control | Verification |
|---|---|
| Django hashed passwords and validators, Axes failure limits | test_provisioning and test_csrf_and_lockout |
| Per-request roles with no superuser exception | test_roles |
| Scoped object queries across web, REST and FHIR | test_boundaries |
| Transactional audit, author attribution and history | test_transaction and test_reads |
| CSRF, server sessions, no-store, same-origin referrers, CSP and frame denial | CSRF test, response headers and browser flow |

Sessions expire after 30 minutes of inactivity or browser close subject to restoration behavior. Sign out explicitly. Local HTTP lacks transport protection, Secure cookies, redirection and HSTS. HTTPS=1 enables secure cookies, redirect and one-hour HSTS only for a correctly configured HTTPS server. Do not enable it on the HTTP demo. Subdomain HSTS and preload require domain-owner review. No reverse proxy trust configuration is included.

Hardening priorities include separate least-privilege database roles, MFA, OIDC, audit export, sanitized operational monitoring, bounded request rates and independent OWASP ASVS and API review.

## Chart and schedule controls

Schedule access requires reception or clinician assignment. Queue and provider choices are facility-scoped. Chart URLs, observation APIs and FHIR metadata require a clinician. Clinical writes require POST, CSRF validation, identity confirmation and current revision. Appointment transitions check expected state at write time. Schedule, chart history and read operations log access. Audit entries for note changes identify versions by UUID without storing note text.

See clinos/test_care.py for scope, assignment, rollback, stale submission, signature and concurrency regressions. The demo permits in-facility collaboration without a care-team relationship. It lacks independently verified digital signatures and database-level immutability.

Clinical history changes require a current patient history revision as well as the encounter revision. A new allergy in a separate encounter invalidates an older prescription review. Draft authors sign only in the originating encounter. Reviews require a checkbox and MRN confirmation. Other facility clinicians can cancel with a reason. Correction targets must belong to the URL encounter. See clinos/test_history.py and ConcurrentSubmissions in clinos/test_care.py for permission, replay, rollback and race cases.

Prescription signatures record an application user and timestamp only. The system does not verify prescribing credentials, protect against a compromised operator or validate clinical appropriateness. Independent review is required before any expansion beyond synthetic data.

## Documents, summaries and clinical work

All worklist, chart, download, summary and R4 routes require clinician role and facility scope. Every mutation verifies the patient MRN and encounter revision. Targets must match the encounter. Any assigned clinician at that facility can review a result. Assignment indicates responsibility and does not create an exclusive access rule.

Only text is retained. Imports require a .txt suffix, UTF-8 decoding, nonempty content, a 50,000-byte file limit and control-character checks. The form endpoint also checks declared request length. HTML templates escape document text. Downloads use generated filenames, attachment disposition, plain text, nosniff and no-store. There are no public storage URLs. No malware scanner or binary upload workflow exists. Enforce request limits before Django and deploy quarantine and scanning before expanding file support.

Summary generation is audited. The browser cannot reliably confirm a physical print. Printed pages, downloads and inline FHIR document content fall outside application access controls once copied.
