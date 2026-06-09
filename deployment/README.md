## Deployment

The repo now supports three explicit Passenger/WGI startup targets:

- `passenger_wsgi.py`: question bank app
- `passenger_wsgi_student.py`: student practice app
- `passenger_wsgi_realtime.py`: realtime app

All three can use the same repo as `PassengerAppRoot`, with a different
`PassengerStartupFile` per deployment target.

### Current Production-Compatible Setup

The existing root deployment can continue using:

```apache
PassengerAppRoot /path/to/questionBank
PassengerStartupFile passenger_wsgi.py
```

### Student Practice App

Use:

```apache
PassengerAppRoot /path/to/questionBank
PassengerStartupFile passenger_wsgi_student.py
```

### Realtime App

Use:

```apache
PassengerAppRoot /path/to/questionBank
PassengerStartupFile passenger_wsgi_realtime.py
```

Static/template/content paths still resolve from the repo root, so the app root
does not need to change yet.

## Optional Feedback Email Notifications

Issue and suggestion submissions are always saved to the bank's `notes.json`
file. To also send an email notification, set:

```text
QB_SMTP_HOST=smtp.example.com
QB_SMTP_PORT=587
QB_SMTP_USERNAME=notifications@example.com
QB_SMTP_PASSWORD=replace-me
QB_SMTP_FROM=notifications@example.com
QB_FEEDBACK_EMAIL_TO=teacher@example.com
```

Port `587` uses STARTTLS by default. For an SSL SMTP endpoint such as port
`465`, also set:

```text
QB_SMTP_USE_SSL=true
QB_SMTP_USE_TLS=false
```

Multiple notification recipients can be supplied as a comma-separated list.
If SMTP is not configured or sending fails, the feedback is still stored
locally and the submitter still receives a success response.
