# ADR 1 • A modular Django application

Accepted for the synthetic pilot. The initial repository at bc8fee7 had only a README. No existing stack, tests, license or deployment was present.

Django 5.2 LTS supplies password hashing, CSRF, migrations, templates and test clients. Server-rendered pages use one session and one origin with just a password visibility script. This avoids a second build and duplicated client state for a form-driven workflow. Reconsider React and DRF when interactive charting, complex APIs or independent clients justify their cost.

PostgreSQL is the Compose baseline. SQLite accelerates single-developer testing but differs on case folding, locking and concurrency. A single transaction includes each clinical creation and audit insert. Internal identifiers stay independent of external standards. An isolated R4 converter keeps the older Pydantic v1 dependency replaceable. Evaluate migration or a separate validator before extending mappings.
