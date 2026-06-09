## App Layout

This directory introduces explicit app boundaries while keeping the legacy
root entrypoints working.

- `question_bank/`: teacher/admin question bank app
- `student_practice/`: student-facing practice app
- `realtime/`: live presenter/student session app

Current compatibility entrypoints remain at the repo root:

- `app.py`
- `appStudent.py`
- `questionRealTime/app.py`

New package entrypoints can be used for clearer deployment wiring over time.
