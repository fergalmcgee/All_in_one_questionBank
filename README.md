# All_in_one_questionBank

The repo is being split into clearer app boundaries while keeping the current
entrypoints stable.

## Current App Entry Points

- `app.py`: question bank / teacher app
- `appStudent.py`: student practice app
- `questionRealTime/app.py`: realtime presenter/student app

## New Package Entry Points

- `apps/question_bank/main.py`
- `apps/student_practice/main.py`
- `apps/realtime/main.py`

WSGI entrypoints are also available under each app package:

- `apps/question_bank/wsgi.py`
- `apps/student_practice/wsgi.py`
- `apps/realtime/wsgi.py`

Passenger startup files are available at the repo root:

- `passenger_wsgi.py`
- `passenger_wsgi_student.py`
- `passenger_wsgi_realtime.py`

See `deployment/README.md` for deployment examples.

## Smoke Tests

Run a basic cross-app smoke test with:

```bash
./.venv/bin/python scripts/smoke_test_apps.py
```

Run the lightweight regression suite with:

```bash
./.venv/bin/python -m unittest discover -s tests
```

## Shared Core

Shared code that used to be duplicated across the apps has been extracted into
repo-level modules such as:

- `bank_content.py`
- `bank_helpers.py`
- `bank_media.py`
- `bank_queries.py`
- `bank_context.py`
- `bank_site.py`
- `bank_routes.py`
- `bank_pdf.py`
- `bank_generation.py`
