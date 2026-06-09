from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage
from typing import Any, Mapping


def _is_enabled(value: str | None, *, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def notify_feedback_submission(
    *,
    bank_config: Mapping[str, Any],
    note: str,
    timestamp: str,
    source: str,
    environ: Mapping[str, str] | None = None,
) -> bool:
    env = os.environ if environ is None else environ
    smtp_host = (env.get("QB_SMTP_HOST") or "").strip()
    recipients = [
        address.strip()
        for address in (env.get("QB_FEEDBACK_EMAIL_TO") or "").split(",")
        if address.strip()
    ]
    if not smtp_host or not recipients:
        return False

    try:
        smtp_port = int(env.get("QB_SMTP_PORT") or "587")
    except ValueError:
        print("Feedback email skipped: QB_SMTP_PORT must be a number.")
        return False

    username = (env.get("QB_SMTP_USERNAME") or "").strip()
    password = env.get("QB_SMTP_PASSWORD") or ""
    sender = (env.get("QB_SMTP_FROM") or username or recipients[0]).strip()
    use_ssl = _is_enabled(env.get("QB_SMTP_USE_SSL"))
    use_tls = _is_enabled(env.get("QB_SMTP_USE_TLS"), default=not use_ssl)

    message = EmailMessage()
    message["Subject"] = f"[Paper Cuts] Feedback for {bank_config['label']}"
    message["From"] = sender
    message["To"] = ", ".join(recipients)
    message.set_content(
        "\n".join(
            [
                "A new Paper Cuts issue or suggestion was submitted.",
                "",
                f"Source: {source}",
                f"Question bank: {bank_config['label']} ({bank_config['id']})",
                f"Submitted: {timestamp}",
                "",
                "Feedback:",
                note,
            ]
        )
    )

    smtp_class = smtplib.SMTP_SSL if use_ssl else smtplib.SMTP
    try:
        with smtp_class(smtp_host, smtp_port, timeout=10) as server:
            if use_tls and not use_ssl:
                server.starttls()
            if username:
                server.login(username, password)
            server.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        print(f"Feedback email failed: {exc}")
        return False

    return True
