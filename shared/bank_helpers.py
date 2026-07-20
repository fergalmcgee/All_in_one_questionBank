from __future__ import annotations

import random
import re
from typing import Any, Callable, Dict, Iterable, List


DIFFICULTY_LEVELS = ("easy", "medium", "hard")


def natural_key(value: Any) -> List[Any]:
    if not value:
        return []
    if not isinstance(value, str):
        value = str(value)
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", value)]


def build_question_lookup(questions_data: Dict[str, Any]) -> Dict[str, str]:
    lookup: Dict[str, str] = {}
    fallback_index = 0
    for topic, groups in questions_data.items():
        for idx, group in enumerate(groups, start=1):
            group_key = group.get("group_id")
            if not group_key:
                fallback_index += 1
                group_key = f"{topic}_{idx}_{fallback_index}"
            for question in group.get("questions", []):
                qid = question.get("question_id")
                if qid and qid not in lookup:
                    lookup[qid] = group_key
    return lookup


def get_question_points(question: Dict[str, Any]) -> int:
    if "points" in question:
        return question["points"]
    if "parts" in question:
        return sum(part.get("points", 0) for part in question["parts"])
    return 0


def calculate_topic_points(topic_data: Iterable[Dict[str, Any]]) -> int:
    total_points = 0
    for group in topic_data:
        for question in group["questions"]:
            total_points += get_question_points(question)
    return total_points


def calculate_difficulty_breakdown(
    questions: Iterable[Dict[str, Any]],
    *,
    get_points: Callable[[Dict[str, Any]], int] = get_question_points,
) -> Dict[str, int]:
    """Return mark totals for the supported difficulty levels."""
    breakdown = {level: 0 for level in DIFFICULTY_LEVELS}
    for question in questions:
        difficulty = str(question.get("difficulty", "")).strip().lower()
        if difficulty in breakdown:
            breakdown[difficulty] += max(0, get_points(question))
    return breakdown


def dominant_difficulty(breakdown: Dict[str, int]) -> str | None:
    """Return the mark-weighted dominant level, favouring harder levels on ties."""
    if not any(breakdown.get(level, 0) for level in DIFFICULTY_LEVELS):
        return None
    return max(
        DIFFICULTY_LEVELS,
        key=lambda level: (breakdown.get(level, 0), DIFFICULTY_LEVELS.index(level)),
    )


def get_question_id(question: Dict[str, Any]) -> str:
    if "question_id" in question:
        return question["question_id"]
    if "questions" in question and len(question["questions"]) > 0:
        return question["questions"][0]["question_id"]
    raise ValueError(f"Unable to find question ID in question object: {question}")


def available_bank_options(question_banks: Dict[str, Dict[str, Any]], *, sort_by_label: bool = False) -> List[Dict[str, str]]:
    options = [{"id": key, "label": info["label"]} for key, info in question_banks.items()]
    if sort_by_label:
        options.sort(key=lambda item: item["label"])
    return options


def is_unrelated(question: Dict[str, Any]) -> bool:
    if "tags" in question:
        return "unrelated" in [tag.lower() for tag in question["tags"]]
    return False


def max_fitting_prefix(
    questions: Iterable[Dict[str, Any]],
    remaining: int,
    get_points: Callable[[Dict[str, Any]], int],
) -> tuple[list[Dict[str, Any]], int]:
    total = 0
    out: list[Dict[str, Any]] = []
    for question in questions:
        points = get_points(question)
        if total + points > remaining:
            break
        out.append(question)
        total += points
    return out, total


def generate_questions(
    questions_data: Dict[str, Any],
    topics: Iterable[str],
    points: int,
    exclude_unrelated: bool,
    seed: int | None = None,
) -> List[Dict[str, Any]]:
    rng = random.Random(seed) if seed is not None else random

    selected_questions: List[Dict[str, Any]] = []
    current_points = 0

    topic_pools = {topic: [] for topic in topics if topic in questions_data}
    for topic in topics:
        if topic not in questions_data:
            continue
        for group in questions_data[topic]:
            if exclude_unrelated:
                filtered = [question for question in group["questions"] if not is_unrelated(question)]
                if filtered:
                    topic_pools[topic].append(filtered)
            else:
                topic_pools[topic].append(group["questions"])

    for topic in topic_pools.keys():
        rng.shuffle(topic_pools[topic])

    topic_order = list(topics)
    rng.shuffle(topic_order)
    start_idx = rng.randrange(len(topic_order)) if topic_order else 0

    def remaining() -> int:
        return points - current_points

    while current_points < points and any(topic_pools.get(topic) for topic in topic_order):
        made_progress = False

        for index in range(len(topic_order)):
            if current_points >= points:
                break

            topic = topic_order[(start_idx + index) % len(topic_order)]
            if topic not in topic_pools or not topic_pools[topic]:
                continue

            group = topic_pools[topic].pop()
            group_total = sum(get_question_points(question) for question in group)

            if group_total <= remaining():
                selected_questions.extend(group)
                current_points += group_total
                made_progress = True
            else:
                prefix, prefix_points = max_fitting_prefix(group, remaining(), get_question_points)
                if prefix_points > 0:
                    selected_questions.extend(prefix)
                    current_points += prefix_points
                    made_progress = True

        start_idx = (start_idx + 1) % len(topic_order)

        if not made_progress:
            break

    return selected_questions


def collect_mark_breakdown(normalized_questions: Iterable[Dict[str, Any]], lookup: Dict[str, str]) -> List[Dict[str, int | str]]:
    totals: Dict[str, Dict[str, int | str]] = {}
    order: List[str] = []
    fallback_counter = 0

    for item in normalized_questions:
        question = item["question"]
        qid = question.get("question_id")
        group_key = lookup.get(qid)
        if not group_key:
            fallback_counter += 1
            group_key = f"auto_{fallback_counter}"
        if group_key not in totals:
            totals[group_key] = {"label": f"Q {len(order) + 1}", "total": 0}
            order.append(group_key)
        totals[group_key]["total"] += get_question_points(question)

    return [totals[key] for key in order]
