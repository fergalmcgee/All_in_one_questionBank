# Deploy Later

When you want to continue this later, ask:

`Help me deploy the separated apps from this repo to cPanel/Passenger, using the new app boundaries and startup files. Please review the current deployment docs and tell me the safest rollout plan.`

Useful context to mention:

- The apps have been separated into:
  - `apps/question_bank/`
  - `apps/student_practice/`
  - `apps/realtime/`
- Shared code lives in:
  - `shared/`
- Legacy entrypoints still exist:
  - `app.py`
  - `appStudent.py`
  - `questionRealTime/app.py`
- Passenger startup files now exist:
  - `passenger_wsgi.py`
  - `passenger_wsgi_student.py`
  - `passenger_wsgi_realtime.py`
- Deployment examples live in:
  - `deployment/README.md`
  - `deployment/passenger.question_bank.conf.example`
  - `deployment/passenger.student_practice.conf.example`
  - `deployment/passenger.realtime.conf.example`

If you want the next assistant to check safety before changing production, ask:

`Before changing anything, compare the current live Passenger/.htaccess setup with the new startup files and give me a low-risk deployment sequence with rollback steps.`

## Starting Apps

Old start commands should still work:

```bash
./.venv/bin/python app.py
./.venv/bin/python appStudent.py
./.venv/bin/python questionRealTime/app.py
```

New package-based start commands also work:

```bash
./.venv/bin/python -m apps.question_bank.application
./.venv/bin/python -m apps.student_practice.application
./.venv/bin/python -m apps.realtime.application
```

For quick validation after changes:

```bash
./.venv/bin/python -m unittest discover -s tests
./.venv/bin/python scripts/smoke_test_apps.py
```
