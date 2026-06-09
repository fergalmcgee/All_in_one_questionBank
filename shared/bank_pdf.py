from __future__ import annotations

import os
import tempfile
import uuid
from typing import Any, Callable, Dict, Iterable, Tuple

from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas


def render_question_and_answer_pdfs(
    questions: Iterable[Dict[str, Any]],
    bank_config: Dict[str, Any],
    *,
    get_question_lookup: Callable[[str], Dict[str, str]],
    get_full_image_path: Callable[[str | None, Dict[str, Any]], str | None],
    draw_title_page: Callable[[Any, Dict[str, Any], Dict[str, Any]], None],
    title_page_options: Dict[str, Any] | None = None,
    unique_filenames: bool = False,
    question_page_break_mode: str = "conservative",
    image_scale: float = 1.0,
) -> Tuple[str, str, None]:
    image_scale = max(0.1, min(image_scale, 1.0))
    suffix = f"_{uuid.uuid4().hex}" if unique_filenames else ""
    question_filename = f"question_paper_{bank_config['id']}{suffix}.pdf"
    answer_filename = f"answer_key_{bank_config['id']}{suffix}.pdf"
    question_pdf_path = os.path.join(tempfile.gettempdir(), question_filename)
    answer_pdf_path = os.path.join(tempfile.gettempdir(), answer_filename)

    p_questions = canvas.Canvas(question_pdf_path, pagesize=letter)
    p_answers = canvas.Canvas(answer_pdf_path, pagesize=letter)
    width, height = letter

    if title_page_options:
        draw_title_page(p_questions, bank_config, title_page_options)
        p_questions.showPage()

    group_lookup = get_question_lookup(bank_config["id"])
    group_labels: Dict[str, str] = {}
    first_question_indices: Dict[int, str] = {}
    question_group_keys: list[str] = []
    fallback_counter = 0

    question_list = list(questions)
    for idx, question_data in enumerate(question_list):
        question = question_data["question"]
        qid = question.get("question_id")
        group_key = group_lookup.get(qid)
        if not group_key:
            fallback_counter += 1
            group_key = f"auto_{fallback_counter}"
        question_group_keys.append(group_key)
        if group_key not in group_labels:
            label = f"Question {len(group_labels) + 1}"
            group_labels[group_key] = label
            first_question_indices[idx] = label

    y_position_questions = height - 40
    y_position_answers = height - 40
    answer_counter = 1
    answer_groups_started: set[str] = set()

    for idx, question_data in enumerate(question_list):
        question = question_data["question"]
        group_key = question_group_keys[idx]
        label = first_question_indices.get(idx)

        image_entries = []
        total_height = 0
        for image_path in question.get("images", []):
            full_image_path = get_full_image_path(image_path, bank_config)
            if full_image_path and os.path.exists(full_image_path):
                try:
                    image = ImageReader(full_image_path)
                    img_width, img_height = image.getSize()

                    max_width = width - 80
                    max_height = height - 80
                    width_scale = max_width / img_width
                    height_scale = max_height / img_height
                    scale = min(width_scale * 0.9, height_scale * 0.9, 1.0) * image_scale
                    scaled_width = img_width * scale
                    scaled_height = img_height * scale
                    total_height += scaled_height
                    image_entries.append((image, scaled_width, scaled_height))
                except Exception as exc:
                    print(f"Error processing question image {image_path}: {exc}")

        if question_page_break_mode == "conservative":
            question_block_height = 0
            if label:
                question_block_height += 30
            if image_entries:
                question_block_height += total_height + (len(image_entries) * 10)
            if question_block_height and y_position_questions - question_block_height < 50:
                p_questions.showPage()
                y_position_questions = height - 40
        elif question_page_break_mode == "label_only":
            if label and total_height and y_position_questions - (20 + total_height) < 50:
                p_questions.showPage()
                y_position_questions = height - 40
        else:
            raise ValueError(f"Unsupported question_page_break_mode: {question_page_break_mode}")

        if label:
            y_position_questions -= 10
            p_questions.setFont("Helvetica-Bold", 12)
            p_questions.drawString(40, y_position_questions, label)
            y_position_questions -= 10

        for image, scaled_width, scaled_height in image_entries:
            if y_position_questions - scaled_height - 20 < 50:
                p_questions.showPage()
                y_position_questions = height - 40
            p_questions.setFont("Helvetica", 12)
            p_questions.drawImage(
                image,
                40,
                y_position_questions - scaled_height,
                width=scaled_width,
                height=scaled_height,
            )
            y_position_questions -= scaled_height

        for answer_image_path in question.get("answer_images", []):
            full_answer_path = get_full_image_path(answer_image_path, bank_config)
            if full_answer_path and os.path.exists(full_answer_path):
                try:
                    image = ImageReader(full_answer_path)
                    img_width, img_height = image.getSize()

                    max_width = width - 80
                    scale = min(max_width / img_width, 1.0) * image_scale
                    scaled_width = img_width * scale
                    scaled_height = img_height * scale

                    starts_answer_group = group_key not in answer_groups_started
                    header_height = 20 if starts_answer_group else 0
                    if y_position_answers - header_height - scaled_height - 20 < 50:
                        p_answers.showPage()
                        y_position_answers = height - 40

                    if starts_answer_group:
                        p_answers.setFont("Helvetica", 12)
                        p_answers.drawString(
                            20,
                            y_position_answers,
                            f"{answer_counter}   Paper Information:   {answer_image_path[-19:-4]}",
                        )
                        answer_counter += 1
                        answer_groups_started.add(group_key)
                        y_position_answers -= 20

                    p_answers.drawImage(
                        image,
                        40,
                        y_position_answers - scaled_height,
                        width=scaled_width,
                        height=scaled_height,
                    )
                    y_position_answers -= scaled_height + 20
                except Exception as exc:
                    print(f"Error processing answer image {answer_image_path}: {exc}")

    p_questions.save()
    p_answers.save()
    return question_filename, answer_filename, None
