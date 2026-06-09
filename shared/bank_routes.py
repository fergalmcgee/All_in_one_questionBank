from __future__ import annotations

from typing import Any, Dict


def build_base_additional(
    *,
    image_base_url: str,
    generate_pdf_url: str,
    search_url: str,
    notes_url: str,
    questions_api_base: str,
    extra: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    data = {
        "image_base_url": image_base_url,
        "generate_pdf_url": generate_pdf_url,
        "search_url": search_url,
        "notes_url": notes_url,
        "questions_api_base": questions_api_base,
    }
    if extra:
        data.update(extra)
    return data
