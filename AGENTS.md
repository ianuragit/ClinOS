# ClinOS engineering rules

Read README.md, ROADMAP.md and the relevant sections of PRODUCT_VISION.md. The vision describes future scope. Preserve working behavior and existing user changes. Use small reviewable increments.

Use synthetic data only. Never commit credentials, patient data, backups or session material. Do not publish or deploy without explicit approval. Obtain clinical, security and licensing review for consequential decisions. Never claim compliance from automated tests.

Require role and facility checks, clinical validation, provenance and audit on every applicable path. Never silently overwrite clinical history or merge identities. Keep the global edition independent of national requirements and sibling products.

Follow docs/developer-guide/README.md for migrations, lint, typing, database and browser checks. Add negative authorization and safety cases. Update documentation, API contracts, safety register and capability matrix alongside behavior. Report checks actually executed and limitations.
