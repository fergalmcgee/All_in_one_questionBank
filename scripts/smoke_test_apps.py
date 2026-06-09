from __future__ import annotations

import sys
from pathlib import Path
from typing import Iterable, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from apps.question_bank.application import app as question_bank_app
from apps.realtime.application import app as realtime_app
from apps.student_practice.application import app as student_practice_app


Check = Tuple[str, Iterable[Tuple[str, int]]]


CHECKS: list[Check] = [
    (
        "question_bank",
        [
            ("/", 200),
            ("/bank/CSAS", 200),
            ("/robots.txt", 200),
            ("/sitemap.xml", 200),
        ],
    ),
    (
        "student_practice",
        [
            ("/", 302),
            ("/practice/CSAS", 200),
            ("/robots.txt", 200),
            ("/sitemap.xml", 200),
        ],
    ),
    (
        "realtime",
        [
            ("/", 302),
            ("/student", 200),
        ],
    ),
]


APPS = {
    "question_bank": question_bank_app,
    "student_practice": student_practice_app,
    "realtime": realtime_app,
}


def main() -> int:
    failures: list[str] = []

    for app_name, checks in CHECKS:
        app = APPS[app_name]
        client = app.test_client()
        for path, expected_status in checks:
            response = client.get(path)
            if response.status_code != expected_status:
                failures.append(
                    f"{app_name} {path} expected {expected_status} got {response.status_code}"
                )
            else:
                print(f"OK  {app_name:16} {path:20} {response.status_code}")

    if failures:
        print("\nFailures:")
        for failure in failures:
            print(f"- {failure}")
        return 1

    print("\nAll smoke checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
