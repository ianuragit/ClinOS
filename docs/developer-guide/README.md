# Python setup and checks

Use Python 3.12 and a POSIX shell from the checkout root. SQLite uses local.sqlite3 independently from Compose. Bootstrap only once. It refuses an existing .env. Source only a trusted, locally generated file.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r dev.txt
test -f .env || sh bootstrap.sh
set -a
. ./.env
set +a
python manage.py migrate
python manage.py createsuperuser --username owner --email owner@example.invalid
python manage.py demo owner
python manage.py addstaff clinician clinician
python manage.py runserver 127.0.0.1:8000
```

On later sessions activate the environment, export the settings again and run the last line. If Compose is already running, choose 8001. For a preinstalled uv, use `uv venv --python 3.12` and `uv pip sync dev.txt` as the environment and installation steps.

Run checks in an activated shell with SECRET_KEY exported. The browser test uses a temporary database and a synthetic account. Use an installed Chromium via CHROMIUM or omit that variable after running `playwright install chromium`.

```sh
ruff format --check
ruff check
mypy clinos
python manage.py check
python manage.py makemigrations --check
CHROMIUM=/usr/bin/chromium python manage.py test clinos.tests clinos.test_care clinos.test_history clinos.test_coordination clinos.browser
docker compose exec -T web python manage.py test clinos.tests clinos.test_care clinos.test_history clinos.test_coordination
```

The last command needs a running Compose instance and tests PostgreSQL separately. For dependency changes edit the .in files, run `uv pip compile requirements.in -o requirements.txt` then `uv pip compile dev.in -o dev.txt` and review the resolved versions and licenses. Generate schema updates with `python manage.py makemigrations clinos`. Review the SQL and test upgrades before merging.

The SQLite run skips the six multi-connection race tests. Run them on PostgreSQL with the Compose command above after rebuilding the web image. The Chromium suite exercises registration, walk-ins, the schedule, cancellation, arrival, a linked visit, vital signs, signing, completion and post-completion amendment. The third journey covers history, prescription review, correction, SOAP and cancellation. The fourth covers orders, results, acknowledgment, correction, referrals, follow-ups, text file import, print styling and PDF generation. All use isolated synthetic data.

Validate the API contract from the repository root with `uvx --from openapi-spec-validator openapi-spec-validator docs/api/openapi.yaml`. R4 model and mapping assertions run with the backend tests. They do not replace official profile validation.
