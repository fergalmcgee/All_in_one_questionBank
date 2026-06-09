from __future__ import annotations

from typing import Any, Dict

from .bank_helpers import available_bank_options, calculate_topic_points


def build_template_context(
    *,
    bank_id: str,
    bank_config: Dict[str, Any],
    question_banks: Dict[str, Dict[str, Any]],
    questions_data: Dict[str, Any],
    default_search_placeholder: str,
    default_title_notes: str,
    seo_copy: Dict[str, Dict[str, str]] | None = None,
    default_title_template: str,
    default_description_template: str,
    additional_data: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    topic_points = {
        topic: calculate_topic_points(questions_data[topic])
        for topic in questions_data.keys()
    }
    top_topics = sorted(
        topic_points.keys(),
        key=lambda topic: topic_points[topic],
        reverse=True,
    )

    available = available_bank_options(question_banks, sort_by_label=True)

    placeholder = bank_config.get("search_placeholder", default_search_placeholder)
    suggestions = bank_config.get("search_examples", [])

    seo_entry = (seo_copy or {}).get(bank_id, {})
    default_title = default_title_template.format(label=bank_config["label"])
    default_description = default_description_template.format(label=bank_config["label"])

    data = {
        "bank_id": bank_id,
        "bank_label": bank_config["label"],
        "topics": list(questions_data.keys()),
        "topic_points": topic_points,
        "top_topics": top_topics,
        "available_banks": available,
        "search_placeholder": placeholder,
        "search_suggestions": suggestions,
        "default_title_notes": default_title_notes,
        "page_title": seo_entry.get("title", default_title),
        "page_description": seo_entry.get("description", default_description),
    }

    if additional_data:
        data.update(additional_data)

    return data
