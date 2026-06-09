from __future__ import annotations

from datetime import datetime, timezone


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def utc_date_iso() -> str:
    return now_utc().date().isoformat()


def utc_timestamp_z() -> str:
    return now_utc().isoformat().replace("+00:00", "Z")
