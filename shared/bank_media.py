from __future__ import annotations

import json
import os
from typing import Any, Dict, Iterable

from reportlab.lib.pagesizes import letter


def load_notes(bank_config: Dict[str, Any]) -> list[Any]:
    try:
        if os.path.exists(bank_config["notes_path"]):
            with open(bank_config["notes_path"], "r", encoding="utf-8") as file:
                return json.load(file)
    except Exception as exc:
        print(f"Error loading notes for {bank_config['id']}: {exc}")
    return []


def save_notes(bank_config: Dict[str, Any], notes: Iterable[Any]) -> None:
    try:
        os.makedirs(os.path.dirname(bank_config["notes_path"]), exist_ok=True)
        with open(bank_config["notes_path"], "w", encoding="utf-8") as file:
            json.dump(list(notes), file, indent=4)
    except Exception as exc:
        print(f"Error saving notes for {bank_config['id']}: {exc}")


def get_full_image_path(image_path: str | None, bank_config: Dict[str, Any]) -> str | None:
    if not image_path:
        return None

    normalized = image_path.lstrip("/")
    candidates = [
        os.path.join(bank_config["base_dir"], normalized),
        os.path.join(bank_config["images_dir"], normalized),
    ]

    if normalized.startswith("images/"):
        candidates.append(os.path.join(bank_config["images_dir"], normalized[len("images/"):]))

    bank_prefix = f"{bank_config['id'].rstrip('/')}/"
    if normalized.startswith(bank_prefix):
        candidates.append(os.path.join(bank_config["base_dir"], normalized[len(bank_prefix):]))

    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate

    return os.path.join(bank_config["base_dir"], normalized)


def format_points(value: Any) -> str:
    if value is None:
        return ""
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return str(value)
    if numeric.is_integer():
        return str(int(round(numeric)))
    return str(numeric)


def draw_marks_table(canvas_obj: Any, breakdown: list[Dict[str, Any]], margin: int = 60, bottom_margin: int = 120) -> None:
    if not breakdown:
        return

    width, _ = letter
    max_columns = 8
    header_height = 24
    body_height = 32
    table_width = width - margin * 2
    rows = [breakdown[index : index + max_columns] for index in range(0, len(breakdown), max_columns)]

    y = bottom_margin + len(rows) * (header_height + body_height)
    for row in rows:
        columns = len(row) or 1
        cell_width = table_width / columns
        y -= header_height
        for idx, entry in enumerate(row):
            x = margin + idx * cell_width
            canvas_obj.rect(x, y, cell_width, header_height, stroke=1, fill=0)
            label = entry.get("label", "")
            total = entry.get("total")
            display = label
            total_str = format_points(total)
            if total_str:
                display = f"{label} ({total_str})"
            canvas_obj.setFont("Helvetica", 10)
            canvas_obj.drawCentredString(x + cell_width / 2, y + header_height / 2 - 3, display)

        body_y = y - body_height
        for idx in range(columns):
            x = margin + idx * cell_width
            canvas_obj.rect(x, body_y, cell_width, body_height, stroke=1, fill=0)
        y = body_y


def draw_title_page(canvas_obj: Any, bank_config: Dict[str, Any], options: Dict[str, Any], *, default_title_notes: str) -> None:
    width, height = letter
    margin = 72
    y = height - 90

    title = (options.get("title") or bank_config["label"]).strip()
    canvas_obj.setFont("Helvetica-Bold", 26)
    canvas_obj.drawCentredString(width / 2, y, title)
    y -= 38

    subtitle = (options.get("subtitle") or "").strip()
    if subtitle:
        canvas_obj.setFont("Helvetica", 20)
        canvas_obj.drawCentredString(width / 2, y, subtitle)
        y -= 32

    date_text = (options.get("date") or "").strip()
    if date_text:
        canvas_obj.setFont("Helvetica", 14)
        canvas_obj.drawCentredString(width / 2, y, date_text)
        y -= 28

    y -= 10
    canvas_obj.setFont("Helvetica-Bold", 16)

    def draw_line(label: str, line_length: int = 260, extra_text: str = "") -> None:
        nonlocal y
        canvas_obj.drawString(margin, y, label)
        line_start = margin + 65
        line_end = min(line_start + line_length, width - margin)
        canvas_obj.line(line_start, y - 6, line_end, y - 6)
        if extra_text:
            canvas_obj.drawString(line_end + 10, y, extra_text)
        y -= 32

    def draw_line_smaller(label: str, line_length: int = 60, extra_text: str = "") -> None:
        nonlocal y
        canvas_obj.drawString(margin, y, label)
        line_start = margin + 65
        line_end = min(line_start + line_length, width - margin)
        canvas_obj.line(line_start, y - 6, line_end, y - 6)
        if extra_text:
            canvas_obj.drawString(line_end + 10, y, extra_text)
        y -= 32

    draw_line("Name:")
    draw_line_smaller("Class:")
    total_points = options.get("total_points")
    extra = f"/ {format_points(total_points)}" if total_points else ""
    draw_line_smaller("Mark:", extra_text=extra)

    notes = (options.get("notes") or default_title_notes).splitlines()
    if notes:
        canvas_obj.setFont("Helvetica", 12)
        for note_line in notes:
            canvas_obj.drawCentredString(width / 2, y, note_line.strip())
            y -= 18
        y -= 6

    breakdown = options.get("breakdown") or []
    if options.get("show_marks_table", True) and breakdown:
        draw_marks_table(canvas_obj, breakdown, margin=margin, bottom_margin=120)
