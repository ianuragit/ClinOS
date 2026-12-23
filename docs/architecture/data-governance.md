# Data governance

Synthetic data only. The demo retains identity, appointment and arrival details, encounter reasons, every draft and signed version, amendment rationales, measurements and corrections, context, SOAP snapshots, diagnoses, allergies, medication history, simulated prescriptions and provenance. Treat prior versions as sensitive even after correction. Search uses POST to avoid URL query strings. Audit target UUIDs and staff activity remain sensitive. Login protection retains failed attempt metadata including usernames and IPs. No analytics or third-party page requests are configured.

The operator controls access, database storage, host encryption, backups and disposal. No automated clinical retention, deletion, legal hold, consent, subject access or secondary use mechanism exists. Before real use, identify lawful purposes, accountable owners, regional retention periods, patient rights procedures and breach response. Never submit records to external model training or public issues.

Requests, all report versions, acknowledgment notes, withdrawal reasons, imported text and follow-up outcomes are retained. Protected document contents also appear in DocumentReference responses. Keep exports and print destinations private. Review access and disposal separately. No real documents, patient identifiers or clinical orders are permitted in this demonstration.
