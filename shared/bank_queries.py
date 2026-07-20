from __future__ import annotations

from typing import Any, Callable, Dict, List

from .bank_helpers import (
    DIFFICULTY_LEVELS,
    calculate_difficulty_breakdown,
    dominant_difficulty,
)


def format_topic_groups(
    questions_data: Dict[str, Any],
    topic: str,
    *,
    get_question_points: Callable[[Dict[str, Any]], int],
) -> List[Dict[str, Any]]:
    if topic not in questions_data:
        return []

    formatted_groups: List[Dict[str, Any]] = []
    for group_index, group in enumerate(questions_data[topic]):
        group_questions = []
        group_total_points = 0

        group_tags = [
            tag
            for tag in group.get("tags", [])
            if str(tag).strip().lower() not in DIFFICULTY_LEVELS
        ]
        group_tag_text = f" - [{', '.join(group_tags)}]" if group_tags else ""

        for question in group["questions"]:
            points = get_question_points(question)
            group_total_points += points

            question_tags = question.get("tags", [])
            question_tag_text = f" - [{', '.join(question_tags)}]" if question_tags else ""

            group_questions.append(
                {
                    "question": f"Q{question.get('question_id', '')} ({points} marks){question_tag_text}",
                    "points": points,
                    "question_id": question.get("question_id", ""),
                    "difficulty": str(question.get("difficulty", "")).strip().lower(),
                    "tags": question_tags,
                    "images": question.get("images", []),
                    "answer_images": question.get("answer_images", []),
                }
            )

        difficulty_breakdown = calculate_difficulty_breakdown(
            group.get("questions", []),
            get_points=get_question_points,
        )

        formatted_groups.append(
            {
                "group_id": group.get("group_id", f"Exam question {group_index + 1}"),
                "questions": group_questions,
                "total_points": group_total_points,
                "difficulty_breakdown": difficulty_breakdown,
                "dominant_difficulty": dominant_difficulty(difficulty_breakdown),
                "tags": group_tags,
                "tag_text": group_tag_text,
            }
        )

    return formatted_groups


def search_question_groups(
    questions_data: Dict[str, Any],
    term: str,
    *,
    get_question_points: Callable[[Dict[str, Any]], int],
    limit: int = 25,
) -> List[Dict[str, Any]]:
    normalized_term = term.strip().lower()
    if not normalized_term or len(normalized_term) < 2:
        return []

    results: List[Dict[str, Any]] = []

    for topic, groups in questions_data.items():
        for group_index, group in enumerate(groups):
            group_title = group.get("group_id", f"Exam question {group_index + 1}")
            group_tags = [tag.lower() for tag in group.get("tags", [])]

            group_match = normalized_term in group_title.lower() or any(
                normalized_term in tag for tag in group_tags
            )

            question_match = None
            summary_text = ""

            for question in group.get("questions", []):
                searchable_fields = [
                    question.get("question_id", ""),
                    question.get("question_text", ""),
                    " ".join(question.get("tags", [])),
                ]
                lowered = " ".join(field.lower() for field in searchable_fields)
                if normalized_term in lowered:
                    question_match = question
                    summary_text = question.get("question_text", "")
                    break

            if group_match and not summary_text:
                first_question = group.get("questions", [{}])[0]
                summary_text = first_question.get("question_text", "")

            if group_match or question_match:
                if not summary_text and group.get("questions"):
                    summary_text = group["questions"][0].get("question_text", "")

                if summary_text:
                    summary = summary_text.strip()
                    if len(summary) > 160:
                        summary = summary[:157].rstrip() + "..."
                else:
                    summary = "No question text available."

                results.append(
                    {
                        "topic": topic,
                        "group_index": group_index,
                        "group_title": f"{group_title} ({sum(get_question_points(q) for q in group.get('questions', []))} marks)",
                        "summary": summary,
                    }
                )

    return results[:limit]
