from __future__ import annotations

from typing import Any, Callable, Dict, Iterable, List, Tuple


def select_questions_from_form(
    form: Any,
    questions_data: Dict[str, Any],
    *,
    get_question_points: Callable[[Dict[str, Any]], int],
    generate_questions: Callable[[Dict[str, Any], Iterable[str], int, bool], List[Dict[str, Any]]],
) -> Tuple[List[Dict[str, Any]], int]:
    selected_topics = [topic for topic in form.getlist("topics") if topic in questions_data]
    if not selected_topics:
        raise ValueError("Please select at least one topic.")

    try:
        target_points = int(form.get("points", 0))
    except (TypeError, ValueError) as exc:
        raise ValueError("Please enter a valid number of points.") from exc

    is_custom = form.get("custom_selection") == "true"

    if is_custom:
        selected_questions: List[Dict[str, Any]] = []
        total_points = 0
        selected_question_ids = form.getlist("selected_questions")

        for selection in selected_question_ids:
            try:
                topic, group_index = selection.split("|")
                group_index = int(group_index)
            except (ValueError, AttributeError) as exc:
                raise ValueError("Invalid question selection received.") from exc

            if topic not in questions_data:
                raise ValueError("A selected topic is not available in this bank.")

            groups = questions_data[topic]
            if group_index < 0 or group_index >= len(groups):
                raise ValueError("A selected question group could not be found.")

            group = groups[group_index]
            for question in group["questions"]:
                selected_questions.append(question)
                total_points += get_question_points(question)
    else:
        exclude_unrelated = form.get("exclude_unrelated") == "on"
        selected_questions = generate_questions(
            questions_data,
            selected_topics,
            target_points,
            exclude_unrelated,
        )
        total_points = sum(
            get_question_points(item if isinstance(item, dict) and "question" not in item else item["question"])
            for item in selected_questions
        )

    if not selected_questions:
        raise ValueError("No questions could be selected. Please check your criteria.")

    return selected_questions, total_points


def normalize_questions_for_pdf(
    selected_questions: Iterable[Dict[str, Any]],
    *,
    get_question_points: Callable[[Dict[str, Any]], int],
) -> List[Dict[str, Any]]:
    normalized_questions: List[Dict[str, Any]] = []
    for question in selected_questions:
        if isinstance(question, dict) and "question" not in question:
            normalized_questions.append(
                {
                    "question": question,
                    "images": question.get("images", []),
                    "answer_images": question.get("answer_images", []),
                    "points": get_question_points(question),
                    "question_id": question.get("question_id", ""),
                }
            )
        else:
            normalized_questions.append(question)
    return normalized_questions


def build_title_page_options(
    form: Any,
    *,
    bank_id: str,
    bank_config: Dict[str, Any],
    normalized_questions: List[Dict[str, Any]],
    total_points: int,
    collect_mark_breakdown: Callable[[List[Dict[str, Any]], str], List[Dict[str, Any]]],
    default_title_notes: str,
) -> Dict[str, Any] | None:
    if not form.get("title_page_enabled"):
        return None

    def get_form_value(name: str, default: str = "") -> str:
        getlist = getattr(form, "getlist", None)
        if callable(getlist):
            values = getlist(name)
            if values:
                return values[-1]
        return form.get(name, default)

    breakdown = collect_mark_breakdown(normalized_questions, bank_id)
    notes_text = form.get("title_page_notes", "") or ""
    notes_text = notes_text.strip() or default_title_notes
    return {
        "title": (form.get("title_page_title") or bank_config["label"]).strip() or bank_config["label"],
        "subtitle": (form.get("title_page_subtitle") or "").strip(),
        "date": (form.get("title_page_date") or "").strip(),
        "notes": notes_text,
        "total_points": total_points,
        "breakdown": breakdown,
        "show_marks_table": get_form_value("title_page_show_marks_table", "1") == "1",
    }
