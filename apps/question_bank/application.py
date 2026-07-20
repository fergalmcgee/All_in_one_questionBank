from flask import (
    Flask,
    abort,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    Response,
    url_for,
)
import os
import random
import io
import json
import tempfile
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from shared.bank_content import (
    QUESTION_BANKS,
    build_bank_config as shared_build_bank_config,
    load_questions_data as shared_load_questions_data,
)
from shared.bank_context import build_template_context as shared_build_template_context
from shared.bank_generation import (
    build_title_page_options as shared_build_title_page_options,
    normalize_questions_for_pdf as shared_normalize_questions_for_pdf,
    select_questions_from_form as shared_select_questions_from_form,
)
from shared.bank_helpers import (
    build_question_lookup,
    calculate_difficulty_breakdown as shared_calculate_difficulty_breakdown,
    calculate_topic_points as shared_calculate_topic_points,
    collect_mark_breakdown as shared_collect_mark_breakdown,
    generate_questions as shared_generate_questions,
    get_question_id as shared_get_question_id,
    get_question_points as shared_get_question_points,
    is_unrelated as shared_is_unrelated,
    max_fitting_prefix as shared_max_fitting_prefix,
    natural_key as shared_natural_key,
)
from shared.bank_media import (
    draw_marks_table as shared_draw_marks_table,
    draw_title_page as shared_draw_title_page,
    format_points as shared_format_points,
    get_full_image_path as shared_get_full_image_path,
    load_notes as shared_load_notes,
    save_notes as shared_save_notes,
)
from shared.bank_notifications import notify_feedback_submission
from shared.bank_queries import (
    format_topic_groups as shared_format_topic_groups,
    search_question_groups as shared_search_question_groups,
)
from shared.bank_pdf import render_question_and_answer_pdfs as shared_render_question_and_answer_pdfs
from shared.bank_routes import build_base_additional as shared_build_base_additional
from shared.bank_site import (
    landing_options as shared_landing_options,
    render_robots_txt as shared_render_robots_txt,
    render_sitemap_xml as shared_render_sitemap_xml,
    sitemap_urls as shared_sitemap_urls,
)
from shared.time_utils import utc_date_iso, utc_timestamp_z

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BASE_DIR = str(PROJECT_ROOT)
DEFAULT_SEARCH_PLACEHOLDER = "Search by concept, keyword or tag"
DEFAULT_TITLE_NOTES = (
    "Class should be your CS class NOT your AS class — e.g. CS1\n"
    "Leave mark blank (Teachers use)"
)
REVIEW_STORAGE_DIR = os.path.join(BASE_DIR, 'review_logs')
QUESTION_BANK_PUBLIC_URL = os.getenv("QUESTION_BANK_PUBLIC_URL", "https://qb.papercuts.school").rstrip("/")
REVIEW_PUBLIC_URL = os.getenv("REVIEW_PUBLIC_URL", "https://review.papercuts.school").rstrip("/")
# Create a Flask application instance
app = Flask(
    __name__,
    template_folder=str(PROJECT_ROOT / 'templates'),
    static_folder=str(PROJECT_ROOT / 'static'),
)

# Helper functions should be defined before routes

SEO_COPY = {
    "CSA2": {
        "title": "Cambridge A Level Computer Science Question Bank | Paper Cuts",
        "description": "Build personalised Cambridge A Level Computer Science question papers with curated past-paper questions, tags, and instant PDF exports.",
    },
    "CSAS": {
        "title": "Cambridge AS Computer Science Question Bank | Paper Cuts",
        "description": "Search Cambridge AS Computer Science questions by topic, assemble papers, and download polished PDFs for class or homework.",
    },
    "CSIG": {
        "title": "Cambridge IGCSE Computer Science Question Bank | Paper Cuts",
        "description": "Find IGCSE Computer Science questions by concept, preview images, and generate printable worksheets in minutes.",
    },
    "ECAS": {
        "title": "Cambridge AS Economics Question Bank | Paper Cuts",
        "description": "Build AS Economics multiple-choice test papers from image-based questions and answer keys.",
    },
    "ECIG": {
        "title": "Cambridge IGCSE Economics Question Bank | Paper Cuts",
        "description": "Build IGCSE Economics papers from syllabus-mapped image-based questions and answer keys.",
    },
    "PHAS": {
        "title": "Cambridge AS Physics Question Bank | Paper Cuts",
        "description": "Create tailored AS Physics worksheets with searchable Cambridge questions, tags, and automatic mark totals.",
    },
    "PHIG": {
        "title": "Cambridge IGCSE Physics Question Bank | Paper Cuts",
        "description": "Browse IGCSE Physics question groups, preview diagrams, and export classroom-ready papers instantly.",
    },
    "PHA2": {
        "title": "Cambridge A Level Physics Question Bank | Paper Cuts",
        "description": "Mix and match Cambridge A Level Physics questions, balance marks, and generate professional PDFs.",
    },
}


def _sitemap_urls():
    return shared_sitemap_urls(
        QUESTION_BANKS,
        index_url=url_for('index', _external=True),
        practice_url=None,
        bank_url_for=lambda bank_id: url_for('bank_home', bank_id=bank_id, _external=True),
    )


# Helper functions should be defined before routes


@app.route('/robots.txt')
def robots_txt():
    sitemap_url = url_for('sitemap_xml', _external=True)
    disallow_paths = [
        "/bank/*/get_questions",
        "/bank/*/search_questions",
        "/bank/*/review/data",
        "/bank/*/review/status",
        "/bank/*/generate_pdf",
        "/practice/*/session",
    ]
    content = shared_render_robots_txt(sitemap_url=sitemap_url, disallow_paths=disallow_paths)
    return Response(content, mimetype='text/plain')


@app.route('/sitemap.xml')
def sitemap_xml():
    pages = _sitemap_urls()
    xml = shared_render_sitemap_xml(pages, lastmod=utc_date_iso())
    return Response(xml, mimetype='application/xml')


def get_bank_config(bank_id):
    try:
        return shared_build_bank_config(bank_id, root_dir=BASE_DIR)
    except (FileNotFoundError, KeyError):
        abort(404)



def _natural_key(value):
    return shared_natural_key(value)


@lru_cache(maxsize=None)
def get_question_lookup(bank_id):
    return build_question_lookup(load_questions_data(bank_id))

def load_questions_data(bank_id):
    try:
        return shared_load_questions_data(bank_id, root_dir=BASE_DIR)
    except (FileNotFoundError, KeyError):
        abort(404)


def _review_state_path(bank_id):
    return os.path.join(REVIEW_STORAGE_DIR, f"{bank_id}.json")


def _load_review_state(bank_id):
    path = _review_state_path(bank_id)
    if not os.path.exists(path):
        return {"bank_id": bank_id, "groups": {}, "updated_at": None}
    try:
        with open(path, "r", encoding="utf-8") as file:
            data = json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"bank_id": bank_id, "groups": {}, "updated_at": None}
    if not isinstance(data, dict):
        return {"bank_id": bank_id, "groups": {}, "updated_at": None}
    if "groups" not in data or not isinstance(data["groups"], dict):
        data["groups"] = {}
    return data


def _write_review_state(bank_id, groups):
    os.makedirs(REVIEW_STORAGE_DIR, exist_ok=True)
    path = _review_state_path(bank_id)
    payload = {
        "bank_id": bank_id,
        "updated_at": utc_timestamp_z(),
        "groups": groups,
    }
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as file:
        json.dump(payload, file, indent=2)
    os.replace(tmp_path, path)
@app.route('/bank/<bank_id>/images/<path:filename>')
def serve_bank_image(bank_id, filename):
    config = get_bank_config(bank_id)
    return send_from_directory(config['images_dir'], filename)


@app.route('/practice')
def practice_root():
    return redirect(f"{REVIEW_PUBLIC_URL}/")


@app.route('/practice/<bank_id>')
def practice_home(bank_id):
    get_bank_config(bank_id)
    return redirect(f"{REVIEW_PUBLIC_URL}/practice/{bank_id}")


@app.route('/practice/<bank_id>/session')
def practice_session(bank_id):
    questions_data = load_questions_data(bank_id)
    topic = request.args.get('topic')
    count = int(request.args.get('count', 10))

    question_pool = []

    def extend_unique(target_list, items):
        seen = set()
        for item in target_list:
            if item:
                seen.add(item)
        for item in items or []:
            if item and item not in seen:
                target_list.append(item)
                seen.add(item)

    for topic_name, groups in questions_data.items():
        if topic and topic != topic_name:
            continue
        for group in groups:
            questions = group.get('questions', []) or []
            if not questions:
                continue

            question_ids = []
            q_images = []
            answer_images = []
            total_points = 0

            for question in questions:
                qid = question.get('question_id')
                if qid:
                    question_ids.append(qid)
                total_points += get_question_points(question)
                extend_unique(q_images, question.get('images', []))
                extend_unique(answer_images, question.get('answer_images', []))

            if not q_images and not answer_images:
                continue

            primary_id = (
                group.get('group_id')
                or (question_ids[0] if question_ids else None)
                or f"{topic_name}_group_{len(question_pool) + 1}"
            )

            question_pool.append({
                'id': primary_id,
                'group_id': group.get('group_id'),
                'question_ids': question_ids,
                'topic': topic_name,
                'question_images': q_images,
                'answer_images': answer_images,
                'points': total_points,
            })

    random.shuffle(question_pool)
    return jsonify(question_pool[:count])

def get_question_points(question):
    return shared_get_question_points(question)

def calculate_topic_points(topic_data):
    return shared_calculate_topic_points(topic_data)

def get_question_id(question):
    return shared_get_question_id(question)

def build_template_context(bank_id, questions_data=None, additional_data=None):
    bank_config = get_bank_config(bank_id)
    if questions_data is None:
        questions_data = load_questions_data(bank_id)
    return shared_build_template_context(
        bank_id=bank_id,
        bank_config=bank_config,
        question_banks=QUESTION_BANKS,
        questions_data=questions_data,
        default_search_placeholder=DEFAULT_SEARCH_PLACEHOLDER,
        default_title_notes=DEFAULT_TITLE_NOTES,
        seo_copy=SEO_COPY,
        default_title_template="{label} Question Bank | Paper Cuts",
        default_description_template="Generate tailored {label} worksheets with Paper Cuts.",
        additional_data=additional_data,
    )

# Routes
@app.route('/')
def index():
    landing_options = shared_landing_options(QUESTION_BANKS)
    return render_template(
        'landing.html',
        banks=landing_options,
        site_variant='teacher',
        page_title='Cambridge Question Bank and Test Generator | Paper Cuts',
        page_description='Build customised Cambridge question papers and worksheets by subject, topic and marks with Paper Cuts.',
        canonical_url=f"{QUESTION_BANK_PUBLIC_URL}/",
    )


def _build_base_additional(bank_id):
    return shared_build_base_additional(
        image_base_url=url_for('serve_bank_image', bank_id=bank_id, filename='').rstrip('/'),
        generate_pdf_url=url_for('generate_pdf', bank_id=bank_id),
        search_url=url_for('search_questions', bank_id=bank_id),
        notes_url=url_for('submit_note', bank_id=bank_id),
        questions_api_base=url_for('get_questions', bank_id=bank_id),
        extra={
            'review_data_url': url_for('review_data', bank_id=bank_id),
            'review_url': url_for('review_page', bank_id=bank_id),
            'review_status_url': url_for('review_status', bank_id=bank_id),
        },
    )


@app.route('/bank/<bank_id>')
def bank_home(bank_id):
    questions_data = load_questions_data(bank_id)
    additional = _build_base_additional(bank_id)
    additional.update({
        'canonical_url': f"{QUESTION_BANK_PUBLIC_URL}/bank/{bank_id}",
        'cross_site_url': f"{REVIEW_PUBLIC_URL}/practice/{bank_id}",
    })
    context = build_template_context(bank_id, questions_data, additional_data=additional)
    return render_template('index.html', **context)


def _collect_review_groups(bank_id, questions_data=None):
    if questions_data is None:
        questions_data = load_questions_data(bank_id)

    review_groups = []
    for topic_name, groups in questions_data.items():
        for group_index, group in enumerate(groups):
            normalized_questions = []
            for question in group.get('questions', []):
                normalized_questions.append({
                    'question_id': question.get('question_id'),
                    'question_text': question.get('question_text', ''),
                    'images': question.get('images', []),
                    'answer_images': question.get('answer_images', []),
                    'points': get_question_points(question),
                })

            review_groups.append({
                'topic': topic_name,
                'group_index': group_index,
                'group_id': group.get('group_id'),
                'tags': group.get('tags', []),
                'questions': normalized_questions,
            })

    review_groups.sort(key=lambda item: (_natural_key(item['topic']), item['group_index']))
    return review_groups


@app.route('/bank/<bank_id>/review')
def review_page(bank_id):
    questions_data = load_questions_data(bank_id)
    base_extra = _build_base_additional(bank_id)
    context = build_template_context(
        bank_id,
        questions_data,
        additional_data={
            **base_extra,
            'review_group_count': len(_collect_review_groups(bank_id, questions_data)),
        },
    )
    return render_template('review.html', **context)


@app.route('/bank/<bank_id>/review/data')
def review_data(bank_id):
    groups = _collect_review_groups(bank_id)
    return jsonify({'bank_id': bank_id, 'groups': groups})


@app.route('/bank/<bank_id>/review/status', methods=['GET', 'POST'])
def review_status(bank_id):
    if request.method == 'GET':
        state = _load_review_state(bank_id)
        return jsonify({
            'bank_id': bank_id,
            'entries': state.get('groups', {}),
            'updated_at': state.get('updated_at'),
        })

    payload = request.get_json(silent=True) or {}
    key = payload.get('key')
    if not key:
        return jsonify({'success': False, 'error': 'Missing entry key.'}), 400

    status = payload.get('status')
    notes = payload.get('notes') or ''
    topic = payload.get('topic') or ''
    group_id = payload.get('group_id') or None
    label = payload.get('label') or group_id or ''

    group_index = payload.get('group_index')
    try:
        group_index = int(group_index) if group_index is not None else None
    except (TypeError, ValueError):
        group_index = None

    state = _load_review_state(bank_id)
    groups = state.get('groups', {})

    if status is None and not notes:
        groups.pop(key, None)
    else:
        groups[key] = {
            'topic': topic,
            'group_index': group_index,
            'group_id': group_id,
            'label': label,
            'status': status,
            'notes': notes,
            'updated_at': utc_timestamp_z(),
        }

    _write_review_state(bank_id, groups)

    return jsonify({'success': True, 'entries': groups})


# Define the route for generating a PDF based on selected topics and points
@app.route('/bank/<bank_id>/generate_pdf', methods=['POST'])
def generate_pdf(bank_id):
    questions_data = load_questions_data(bank_id)
    base_extra = _build_base_additional(bank_id)
    template_data = build_template_context(bank_id, questions_data, additional_data=base_extra)
    bank_config = get_bank_config(bank_id)
    is_async = request.headers.get('X-Requested-With', '').lower() == 'xmlhttprequest'

    def respond_error(message, status_code=400):
        if is_async:
            return jsonify({'success': False, 'error': message}), status_code
        template_data['error'] = message
        return render_template('index.html', **template_data), status_code

    try:
        selected_questions, total_points = shared_select_questions_from_form(
            request.form,
            questions_data,
            get_question_points=get_question_points,
            generate_questions=generate_questions,
        )
    except ValueError as exc:
        return respond_error(str(exc))

    normalized_questions = shared_normalize_questions_for_pdf(
        selected_questions,
        get_question_points=get_question_points,
    )
    difficulty_breakdown = shared_calculate_difficulty_breakdown(
        (item.get('question', item) for item in normalized_questions),
        get_points=get_question_points,
    )

    title_page_options = shared_build_title_page_options(
        request.form,
        bank_id=bank_id,
        bank_config=bank_config,
        normalized_questions=normalized_questions,
        total_points=total_points,
        collect_mark_breakdown=collect_mark_breakdown,
        default_title_notes=DEFAULT_TITLE_NOTES,
    )

    question_pdf_url, answer_pdf_url, warning_message = generate_pdfs(
        normalized_questions,
        bank_config,
        title_page_options=title_page_options,
    )

    if is_async:
        return jsonify({
            'success': True,
            'question_pdf_url': question_pdf_url,
            'answer_pdf_url': answer_pdf_url,
            'warning_message': warning_message,
            'total_points': total_points,
            'difficulty_breakdown': difficulty_breakdown,
        })

    template_data.update({
        'question_pdf_url': question_pdf_url,
        'answer_pdf_url': answer_pdf_url,
        'warning_message': warning_message,
        'total_points': total_points,
        'difficulty_breakdown': difficulty_breakdown,
    })

    return render_template('index.html', **template_data)

# Define a route to serve the generated PDFs
@app.route('/view_pdf/<filename>')
def view_pdf(filename):
    response = send_from_directory(
        tempfile.gettempdir(),
        filename,
        conditional=False,
    )
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

def is_unrelated(question):
    return shared_is_unrelated(question)

def _max_fitting_prefix(questions, remaining, get_points):
    return shared_max_fitting_prefix(questions, remaining, get_points)


def generate_questions(questions_data, topics, points, exclude_unrelated, seed=None):
    return shared_generate_questions(questions_data, topics, points, exclude_unrelated, seed=seed)



def collect_mark_breakdown(normalized_questions, bank_id):
    return shared_collect_mark_breakdown(normalized_questions, get_question_lookup(bank_id))


# def generate_questions(topics, points, exclude_unrelated):
#     selected_questions = []
#     current_points = 0
#     topic_pools = {topic: [] for topic in topics}

#     # Step 1: Group the questions by group_id for each topic
#     for topic in topics:
#         for group in questions_data[topic]:
#             if exclude_unrelated:
#                 filtered_questions = [q for q in group['questions'] if not is_unrelated(q)]
#                 if filtered_questions:
#                     topic_pools[topic].append(filtered_questions)
#             else:
#                 topic_pools[topic].append(group['questions'])

#     # Step 2: Shuffle the groups within each topic (but not the questions inside the group)
#     for topic in topic_pools:
#         random.shuffle(topic_pools[topic])  # Shuffle the question groups for each topic

#     # Step 3: Distribute questions in a round-robin fashion until the required points are met
#     while current_points < points and any(topic_pools.values()):
#         for topic in topics:
#             if topic_pools[topic]:
#                 question_group = topic_pools[topic].pop(0)  # Get the next group from the shuffled list
#                 group_points = sum(get_question_points(question) for question in question_group)

#                 # Add the whole group if it doesn't exceed the required points
#                 if current_points + group_points <= points:
#                     selected_questions.extend(question_group)
#                     current_points += group_points
#                 else:
#                     # If adding the whole group exceeds the points, add individual questions (in original order)
#                     for question in question_group:
#                         question_points = get_question_points(question)
#                         if current_points + question_points <= points:
#                             selected_questions.append(question)
#                             current_points += question_points
#                         if current_points >= points:
#                             break

#                 if current_points >= points:
#                     break

#     return selected_questions

# Added to allow user to submit problems!


def load_notes(bank_config):
    return shared_load_notes(bank_config)


def save_notes(bank_config, notes):
    shared_save_notes(bank_config, notes)


@app.route('/bank/<bank_id>/submit_note', methods=['POST'])
def submit_note(bank_id):
    note = request.form.get('note')
    if note:
        bank_config = get_bank_config(bank_id)
        notes = load_notes(bank_config)
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M')
        notes.append(f"{timestamp} — {note}")
        save_notes(bank_config, notes)
        notify_feedback_submission(
            bank_config=bank_config,
            note=note,
            timestamp=timestamp,
            source='Teacher question bank',
        )
        return jsonify({'status': 'success', 'message': 'Note added successfully!'}), 200
    return jsonify({'status': 'error', 'message': 'Failed to add note.'}), 400

# Add new route to get questions for a specific topic
@app.route('/bank/<bank_id>/get_questions')
def get_questions(bank_id):
    topic = (request.args.get('topic') or '').strip()
    questions_data = load_questions_data(bank_id)
    return jsonify(
        shared_format_topic_groups(
            questions_data,
            topic,
            get_question_points=get_question_points,
        )
    )


@app.route('/bank/<bank_id>/search_questions')
def search_questions(bank_id):
    term = request.args.get('q', '').strip().lower()
    questions_data = load_questions_data(bank_id)
    return jsonify(
        shared_search_question_groups(
            questions_data,
            term,
            get_question_points=get_question_points,
        )
    )

# Add this helper function to handle image paths consistently
def get_full_image_path(image_path, bank_config):
    return shared_get_full_image_path(image_path, bank_config)




def format_points(value):
    return shared_format_points(value)


def draw_marks_table(canvas_obj, breakdown, margin=60, bottom_margin=120):
    shared_draw_marks_table(canvas_obj, breakdown, margin=margin, bottom_margin=bottom_margin)


def draw_title_page(canvas_obj, bank_config, options):
    shared_draw_title_page(canvas_obj, bank_config, options, default_title_notes=DEFAULT_TITLE_NOTES)


def generate_pdfs(questions, bank_config, title_page_options=None, is_custom=False):
    question_filename, answer_filename, warning_message = shared_render_question_and_answer_pdfs(
        questions,
        bank_config,
        get_question_lookup=get_question_lookup,
        get_full_image_path=get_full_image_path,
        draw_title_page=draw_title_page,
        title_page_options=title_page_options,
        unique_filenames=True,
        question_page_break_mode="conservative",
    )
    return (
        url_for('view_pdf', filename=question_filename),
        url_for('view_pdf', filename=answer_filename),
        warning_message,
    )

# Run the Flask application if this script is executed directly
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=9875, debug=True)

# "I have a structured question paper from a computer science exam. I need a JSON output for each question from the paper with the following structure:

# Each question belongs to a specific topic (e.g., 'Data Representation', 'Networking', etc.).
# Each question should be assigned to a unique group ID based on the topic, the exam session (e.g., 'Summer 2023'), and the paper component (e.g., 31).
# Each question should contain:
# A unique question_id based on its topic and position within the paper.
# A question_text field with the full text of the question.
# An images field, containing the path to an image file for the question in the format: images/questions23/{question_id}.png.
# An answer_images field containing the path to the corresponding answer image in the format: images/answers23/{question_id}A.png.
# A points field indicating the marks for the question.
# A paper field with the name of the exam session (e.g., 'Summer 2023').
# A component field that specifies the paper number (e.g., 31).
# A difficulty field indicating the difficulty level (e.g., 'easy', 'medium', 'hard').
# A tags field with keywords to describe the question (e.g., 'Part A', 'Networking').
# Make sure each topic is represented in the topics dictionary, and every question is properly grouped under its topic. Each topic may have multiple questions, and each question may contain sub-questions."

# Sample JSON Structure for Each Question:

# json
# Copy code
# {
#     "subject": "Computer Science",
#     "topics": {
#         "Data Representation": [
#             {
#                 "group_id": "DR_S23_32_1",
#                 "tags": ["Data Representation", "Summer 2023", "Medium"],
#                 "questions": [
#                     {
#                         "question_id": "DR_S23_32_1a",
#                         "question_text": "Write the normalised floating‑point representation of the binary number 0101010.111 using a system with 10 bits for the mantissa and 6 bits for the exponent.",
#                         "images": ["images/questions23/DR_S23_32_1a.png"],
#                         "answer_images": ["images/answers23/DR_S23_32_1aA.png"],
#                         "points": 2,
#                         "paper": "Summer 2023",
#                         "component": 32,
#                         "difficulty": "medium",
#                         "tags": ["Part A", "Data Representation"]
#                     },
#                     {
#                         "question_id": "DR_S23_32_1b",
#                         "question_text": "Describe the reason why the normalised form of the binary number 0101011.111001 cannot be represented accurately using this system.",
#                         "images": ["images/questions23/DR_S23_32_1b.png"],
#                         "answer_images": ["images/answers23/DR_S23_32_1bA.png"],
#                         "points": 3,
#                         "paper": "Summer 2023",
#                         "component": 32,
#                         "difficulty": "medium",
#                         "tags": ["Part B", "Data Representation"]
#                     }
#                 ]
#             }
#         ]
#     }
# }
# Instructions:

# The JSON file should include all topics and questions from the exam paper, following this structure.
# Replace {question_id} with a unique identifier for each question.
# Use the paths images/questions23/{question_id}.png for question images and images/answers23/{question_id}A.png for answer images.
# Include all relevant fields such as difficulty, points, paper, component, and tags.
# Goal: Provide JSON output for all questions, ensuring the structure is adhered to. Each question should be placed in its corresponding topic with a unique ID and paths to images. Each JSON object should include all details as specified."

# perfect extraction

# "I need you to extract all questions from the provided exam paper into a structured JSON format.
# Ensure no questions or parts are skipped. The structure should follow my previous request: each question should
#  include all parts, points, and difficulty levels accurately, with the correct images paths.
# Do not miss any question or make up any content. If any part of a question is missed or not included correctly,
# redo the extraction fully."

# Extract all questions from the provided exam paper into a structured JSON format. Ensure each question includes all parts, points, and difficulty levels accurately, with the correct image paths for both questions and answers.

# Each question belongs to a specific topic (e.g., 'Data Representation', 'Networking').
# Each question should be assigned to a unique group ID based on the topic, the exam session (e.g., 'Summer 2021'), and the paper component (e.g., 11).
# Each question should contain:
# A unique question_id based on its topic and position within the paper.
# A question_text field with the full text of the question.
# An images field, containing the path to an image file for the question in the format: images/questions21/{question_id}.png.
# An answer_images field containing the path to the corresponding answer image in the format: images/answers21/{question_id}A.png.
# A points field indicating the marks for the question.
# A paper field with the name of the exam session (e.g., 'Summer 2021').
# A component field that specifies the paper number (e.g., 11).
# A difficulty field indicating the difficulty level (e.g., 'easy', 'medium', 'hard').
# A tags field with keywords to describe the question (e.g., 'Part A', 'Networking').
# Include all question sub-parts such as 1ai and 1aii, ensuring none are skipped.
# Make sure each sub-question has its own unique question_id and follows the above structure.



# The extraction labour needed to extract the questions as images from the original PDF needs to be automated.
#  I have tried using Python to do this, but it seems too complex for regular expression to do.  Every question starts with a
#  number, e.g. 1 2 3  .  Then each question may or may not have several parts, e.g. (a) (b) (c), then each part may or may not
#  have several or no subparts, e.g. (i) (ii) (iii). I want each individual question to be a separate image.
#  Usually, a question will begin with an intro, and then part (a) will start or may not.  Imagine question 2 has 3 parts (a) (b), (c)
#  and (a) and (b) has 2 subparts (i) and (ii).  2(a)(i) would be one image then 2(a)(ii) another and 2(b)(i) would be one
#  image and so on...Some questions span multiple pages.  The pdf also has some tables or diagrams that are part of the questions.
#  All I simply want to do is extract these questions and parts as separate images.  Any ideas on how to automate this?
