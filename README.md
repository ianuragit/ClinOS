# ClinOS

An outpatient electronic medical record for independent clinics. The synthetic clinic supports registration, scheduling, check-in, walk-in visits, vital signs and corrections, free-text and SOAP notes, diagnoses, allergies, medication history and simulated prescriptions. Signatures are local attestations. Nothing is sent to a pharmacy. Clinicians can record diagnostic orders, review results, assign follow-ups and referrals, import text documents and print summaries. The read-only API exposes three REST and eleven FHIR R4 resource types. See the [capability matrix](docs/interoperability/capability-matrix.md) and [roadmap](ROADMAP.md).

**Local demonstration only. Use synthetic data.** No clinical validation, compliance certification or production security assessment. Licensing awaits owner review.

## Getting started with Docker

Use Docker Compose v2, OpenSSL and a POSIX shell in the repository root. On a fresh checkout run the following once. Skip bootstrap if you already have a populated private .env file.

```sh
sh bootstrap.sh
docker compose build
docker compose run --rm web python manage.py migrate
docker compose run --rm web python manage.py createsuperuser --username owner --email owner@example.invalid
docker compose run --rm web python manage.py demo owner
docker compose run --rm web python manage.py addstaff clinician clinician
docker compose up -d
```

Choose unique passwords at the prompts. Open http://127.0.0.1:8000/ locally and sign in as clinician. The demo assigns the first operator to Willow Clinic and creates three fictional patients. Use a separate regular account for routine testing. Stop with `docker compose down`. Subsequent starts only need `docker compose up -d` unless code or migrations changed.

For cloud machines with an intercepting CA, see the [build instructions](docs/deployment/README.md). For Python 3.12, SQLite, checks and browser tests see [development](docs/developer-guide/README.md).

## Upgrading an existing demo

Back up the database using the [runbook](docs/deployment/README.md). Rebuild the web image, migrate and restart. Use the documented CA bundle option for managed builders. Do not rerun bootstrap or demo on an initialized installation.

```sh
docker compose build web
docker compose run --rm web python manage.py migrate
docker compose up -d
docker compose exec -T web python manage.py test clinos.tests clinos.test_care clinos.test_history clinos.test_coordination
```

Migration 0002 leaves existing encounters open at revision zero with no linked appointment. Migration 0003 adds the patient history and correction tables, leaves previous notes in free-text format and preserves existing observation timestamps. Migration 0004 adds local requests, report versions and clinical documents. Open an existing patient's chart or use the [training exercise](docs/training/README.md) to walk through a scheduled visit.

## Guides

- [User workflow](docs/user-guide/README.md) and [training exercise](docs/training/README.md)
- [Accounts and access](docs/admin-guide/README.md) and [security](SECURITY.md)
- [Architecture](docs/architecture/overview.md), [REST API](docs/api/README.md) and [FHIR R4](docs/interoperability/overview.md)
- [Requirements](docs/product/requirements.md), [long-term brief](PRODUCT_VISION.md) and [contributing](CONTRIBUTING.md)
