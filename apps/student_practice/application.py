from flask import (
    Flask,
    Response,
    abort,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from werkzeug.utils import secure_filename
from datetime import datetime
import uuid
import os
import random
import io
import json
import tempfile
from functools import lru_cache
from pathlib import Path

from shared.bank_content import (
    QUESTION_BANKS,
    build_bank_config as shared_build_bank_config,
    default_bank_id,
    load_questions_data as shared_load_questions_data,
)
from shared.bank_context import build_template_context as shared_build_template_context
from shared.bank_generation import (
    build_title_page_options as shared_build_title_page_options,
    normalize_questions_for_pdf as shared_normalize_questions_for_pdf,
    select_questions_from_form as shared_select_questions_from_form,
)
from shared.bank_helpers import (
    available_bank_options,
    build_question_lookup,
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
from shared.time_utils import now_utc, utc_date_iso, utc_timestamp_z

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BASE_DIR = str(PROJECT_ROOT)
DEFAULT_SEARCH_PLACEHOLDER = "Search by concept, keyword or tag"
DEFAULT_TITLE_NOTES = (
    "Class should be your CS class NOT your AS class — e.g. CS1\n"
    "Leave mark blank (Teachers use)"
)
STUDENT_DATA_DIR = os.path.join(BASE_DIR, 'student_records')
STUDENT_UPLOAD_DIR = os.path.join(STUDENT_DATA_DIR, 'uploads')
ALLOWED_UPLOAD_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.gif', '.heic', '.heif', '.pdf'}
QUESTION_BANK_PUBLIC_URL = os.getenv("QUESTION_BANK_PUBLIC_URL", "https://qb.papercuts.school").rstrip("/")
REVIEW_PUBLIC_URL = os.getenv("REVIEW_PUBLIC_URL", "https://review.papercuts.school").rstrip("/")
RATING_SCORES = {
    'correct': 1.0,
    'partial': 0.5,
    'wrong': 0.0,
    'skip': 0.0,
}
# Create a Flask application instance
app = Flask(
    __name__,
    template_folder=str(PROJECT_ROOT / 'templates'),
    static_folder=str(PROJECT_ROOT / 'static'),
)

# Helper functions should be defined before routes

SEO_COPY = {
    "CSA2": {
        "title": "Cambridge A Level Computer Science Revision | Paper Cuts Practice",
        "description": "Self-mark Cambridge A Level Computer Science questions, upload working, and track mastery topic by topic.",
    },
    "CSAS": {
        "title": "Cambridge AS Computer Science Practice Bank | Paper Cuts",
        "description": "Drill Cambridge AS Computer Science questions, rate answers, and review detailed mark schemes.",
    },
    "CSIG": {
        "title": "Cambridge IGCSE Computer Science Practice | Paper Cuts",
        "description": "Generate randomised IGCSE Computer Science sessions with instant feedback and optional uploads.",
    },
    "ECAS": {
        "title": "Cambridge AS Economics Practice Bank | Paper Cuts",
        "description": "Practise AS Economics multiple-choice question sets with image-based answer references.",
    },
    "ECIG": {
        "title": "Cambridge IGCSE Economics Practice Bank | Paper Cuts",
        "description": "Practise IGCSE Economics questions with topic-based selection and image-based answer references.",
    },
    "PHAS": {
        "title": "Cambridge AS Physics Question Practice | Paper Cuts",
        "description": "Work through AS Physics exam questions, log your marks, and build confidence before exams.",
    },
    "PHIG": {
        "title": "Cambridge IGCSE Physics Practice | Paper Cuts",
        "description": "Revision sessions for Cambridge IGCSE Physics with mark tracking and optional photo uploads.",
    },
    "PHA2": {
        "title": "Cambridge A Level Physics Practice Hub | Paper Cuts",
        "description": "Tackle Cambridge A Level Physics questions, submit solutions, and monitor progress over time.",
    },
}


def _sitemap_urls():
    return shared_sitemap_urls(
        QUESTION_BANKS,
        index_url=url_for('index', _external=True),
        practice_url=None,
        bank_url_for=lambda bank_id: url_for('practice_home', bank_id=bank_id, _external=True),
    )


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


def _ensure_student_dirs(bank_id):
    os.makedirs(STUDENT_DATA_DIR, exist_ok=True)
    bank_dir = os.path.join(STUDENT_DATA_DIR, bank_id)
    os.makedirs(bank_dir, exist_ok=True)
    os.makedirs(os.path.join(STUDENT_UPLOAD_DIR, bank_id), exist_ok=True)
    return bank_dir


def _is_allowed_upload(filename):
    if not filename or '.' not in filename:
        return False
    _, ext = os.path.splitext(filename)
    return ext.lower() in ALLOWED_UPLOAD_EXTENSIONS


def _store_student_response(bank_id, record, uploaded_file):
    bank_dir = _ensure_student_dirs(bank_id)
    attachment_path = None

    if uploaded_file and uploaded_file.filename:
        original_name = secure_filename(uploaded_file.filename)
        if not _is_allowed_upload(original_name):
            abort(400, description="Unsupported file type for upload.")

        _, ext = os.path.splitext(original_name)
        storage_name = f"{record['session_id']}_{record['question_id']}_{uuid.uuid4().hex}{ext.lower()}"
        bank_upload_dir = os.path.join(STUDENT_UPLOAD_DIR, bank_id)
        os.makedirs(bank_upload_dir, exist_ok=True)
        storage_path = os.path.join(bank_upload_dir, storage_name)
        uploaded_file.save(storage_path)
        attachment_path = os.path.relpath(storage_path, BASE_DIR)

    record_payload = dict(record)
    record_payload['attachment_path'] = attachment_path
    record_payload['timestamp'] = utc_timestamp_z()

    filename = now_utc().strftime('%Y%m%d') + '.jsonl'
    file_path = os.path.join(bank_dir, filename)

    with open(file_path, 'a', encoding='utf-8') as handle:
        json.dump(record_payload, handle)
        handle.write('\n')

    return record_payload


def _build_practice_group(topic_name, group):
    group_question_images = []
    group_answer_images = []
    for question in group.get('questions', []):
        imgs = question.get('images') or []
        ans = question.get('answer_images') or []
        if isinstance(imgs, (list, tuple)):
            group_question_images.extend(imgs)
        if isinstance(ans, (list, tuple)):
            group_answer_images.extend(ans)

    parts = []
    for question in group.get('questions', []):
        question_id = question.get('question_id')
        if not question_id:
            continue
        parts.append({
            'id': question_id,
            'topic': topic_name,
            'question_images': question.get('images') or [],
            'answer_images': question.get('answer_images') or [],
            'points': get_question_points(question),
            'group_images': group_question_images,
            'group_answer_images': group_answer_images,
        })

    if not parts:
        return None

    parts.sort(key=lambda item: _natural_key(item['id']))
    return {
        'group_id': group.get('group_id') or parts[0]['id'],
        'topic': topic_name,
        'parts': parts,
    }


def _flatten_practice_groups(groups):
    session_questions = []
    for group_index, group in enumerate(groups, start=1):
        part_count = len(group['parts'])
        for part_index, part in enumerate(group['parts'], start=1):
            item = dict(part)
            item['group_id'] = group['group_id']
            item['group_index'] = group_index
            item['part_number'] = part_index
            item['part_count'] = part_count
            item['group_label'] = f"Group {group_index}"
            session_questions.append(item)
    return session_questions


def _iter_practice_responses(bank_id):
    bank_dir = os.path.join(STUDENT_DATA_DIR, bank_id)
    if not os.path.isdir(bank_dir):
        return

    for filename in sorted(os.listdir(bank_dir), reverse=True):
        if not filename.endswith('.jsonl'):
            continue
        file_path = os.path.join(bank_dir, filename)
        try:
            with open(file_path, 'r', encoding='utf-8') as handle:
                for line in reversed(handle.readlines()):
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        entry = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(entry, dict):
                        yield entry
        except FileNotFoundError:
            continue


def _load_practice_responses(bank_id, *, student_id='', session_id='', limit=None):
    responses = []
    for entry in _iter_practice_responses(bank_id) or []:
        if student_id and entry.get('student_id') != student_id:
            continue
        if session_id and entry.get('session_id') != session_id:
            continue
        responses.append(entry)
        if limit is not None and len(responses) >= limit:
            break
    return responses


def _safe_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _parse_timestamp(value):
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        return None


def _mastery_bucket(percent):
    if percent >= 85:
        return 'Strong'
    if percent >= 70:
        return 'Secure'
    if percent >= 45:
        return 'Developing'
    return 'Needs work'


def _build_mastery_payload(student_id, responses):
    latest_by_question = {}
    for entry in responses:
        question_id = (entry.get('question_id') or '').strip()
        if question_id and question_id not in latest_by_question:
            latest_by_question[question_id] = entry

    topics = {}
    overall_available = 0.0
    overall_earned = 0.0
    latest_attempt = None
    rating_keys = ('correct', 'partial', 'wrong', 'skip')

    for entry in latest_by_question.values():
        topic = (entry.get('topic') or 'Uncategorised').strip() or 'Uncategorised'
        stats = topics.setdefault(topic, {
            'topic': topic,
            'question_count': 0,
            'points_available': 0.0,
            'points_earned': 0.0,
            'correct_count': 0,
            'partial_count': 0,
            'wrong_count': 0,
            'skip_count': 0,
            'last_attempt': None,
        })

        stats['question_count'] += 1
        rating = (entry.get('rating') or 'skip').strip().lower()
        if rating not in RATING_SCORES:
            rating = 'skip'

        stats[f'{rating}_count'] += 1

        points = _safe_float(entry.get('marks_available'), default=0.0)
        if points <= 0:
            points = _safe_float(entry.get('points'), default=1.0)
        if points <= 0:
            points = 1.0

        if entry.get('marks_awarded') not in (None, ''):
            earned = _safe_float(entry.get('marks_awarded'), default=0.0)
            earned = max(0.0, min(earned, points))
        else:
            earned = points * RATING_SCORES[rating]

        stats['points_available'] += points
        stats['points_earned'] += earned
        overall_available += points
        overall_earned += earned

        timestamp = _parse_timestamp(entry.get('timestamp'))
        if timestamp and (latest_attempt is None or timestamp > latest_attempt):
            latest_attempt = timestamp
        if timestamp:
            current_last = _parse_timestamp(stats['last_attempt'])
            if current_last is None or timestamp > current_last:
                stats['last_attempt'] = entry.get('timestamp')

    topic_rows = []
    total_current_questions = 0
    rating_totals = {key: 0 for key in rating_keys}

    for topic_name, stats in topics.items():
        total_current_questions += stats['question_count']
        for key in rating_keys:
            rating_totals[key] += stats[f'{key}_count']

        if stats['points_available'] > 0:
            mastery_percent = round((stats['points_earned'] / stats['points_available']) * 100)
        else:
            mastery_percent = 0

        topic_rows.append({
            **stats,
            'points_available': round(stats['points_available'], 2),
            'points_earned': round(stats['points_earned'], 2),
            'mastery_percent': mastery_percent,
            'status': _mastery_bucket(mastery_percent),
        })

    topic_rows.sort(key=lambda item: (item['mastery_percent'], item['topic'].lower()))

    overall_percent = round((overall_earned / overall_available) * 100) if overall_available > 0 else 0
    weakest_topics = [item['topic'] for item in topic_rows[:3]]

    return {
        'student_id': student_id,
        'attempt_count': len(responses),
        'latest_question_count': total_current_questions,
        'latest_attempt': latest_attempt.isoformat().replace('+00:00', 'Z') if latest_attempt else None,
        'overall': {
            'mastery_percent': overall_percent,
            'status': _mastery_bucket(overall_percent),
            'points_available': round(overall_available, 2),
            'points_earned': round(overall_earned, 2),
            'correct_count': rating_totals['correct'],
            'partial_count': rating_totals['partial'],
            'wrong_count': rating_totals['wrong'],
            'skip_count': rating_totals['skip'],
        },
        'topics': topic_rows,
        'weakest_topics': weakest_topics,
    }


def _clear_practice_responses(bank_id, *, student_id='', session_id=''):
    removed_count = 0
    bank_dir = os.path.join(STUDENT_DATA_DIR, bank_id)
    if not os.path.isdir(bank_dir):
        return removed_count

    for filename in os.listdir(bank_dir):
        if not filename.endswith('.jsonl'):
            continue

        file_path = os.path.join(bank_dir, filename)
        tmp_path = f"{file_path}.tmp"
        kept_lines = []

        try:
            with open(file_path, 'r', encoding='utf-8') as handle:
                for raw_line in handle:
                    line = raw_line.rstrip('\n')
                    if not line.strip():
                        continue
                    try:
                        entry = json.loads(line)
                    except json.JSONDecodeError:
                        kept_lines.append(raw_line)
                        continue

                    if student_id and entry.get('student_id') != student_id:
                        kept_lines.append(raw_line)
                        continue
                    if session_id and entry.get('session_id') != session_id:
                        kept_lines.append(raw_line)
                        continue

                    removed_count += 1

            with open(tmp_path, 'w', encoding='utf-8') as handle:
                for line in kept_lines:
                    handle.write(line if line.endswith('\n') else f"{line}\n")
            os.replace(tmp_path, file_path)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    return removed_count

@app.route("/")
def home():
    landing_options = shared_landing_options(QUESTION_BANKS)
    return render_template(
        'landing.html',
        banks=landing_options,
        site_variant='student',
        page_title='Cambridge Past-Paper Practice and Self-Marking | Paper Cuts',
        page_description='Practise Cambridge questions by topic, reveal mark schemes, award your marks and track weak areas with Paper Cuts Review.',
        canonical_url=f"{REVIEW_PUBLIC_URL}/",
    )


@app.route('/bank/<bank_id>/images/<path:filename>')
def serve_bank_image(bank_id, filename):
    config = get_bank_config(bank_id)
    return send_from_directory(config['images_dir'], filename)


@app.route('/practice')
def practice_root():
    default_bank = default_bank_id()
    return redirect(url_for('practice_home', bank_id=default_bank))


@app.route('/practice/<bank_id>')
def practice_home(bank_id):
    questions_data = load_questions_data(bank_id)
    config = get_bank_config(bank_id)
    topics = sorted(questions_data.keys())
    available = available_bank_options(QUESTION_BANKS)
    return render_template(
        'practice.html',
        bank_id=bank_id,
        bank_label=config['label'],
        page_title=SEO_COPY.get(bank_id, {}).get('title', f"{config['label']} Practice | Paper Cuts"),
        page_description=SEO_COPY.get(bank_id, {}).get('description', f"Practise {config['label']} questions with Paper Cuts."),
        canonical_url=f"{REVIEW_PUBLIC_URL}/practice/{bank_id}",
        cross_site_url=f"{QUESTION_BANK_PUBLIC_URL}/bank/{bank_id}",
        topics=topics,
        available_banks=available,
        practice_pdf_url=url_for('generate_practice_pdfs', bank_id=bank_id),
    )


@app.route('/practice/<bank_id>/session')
def practice_session(bank_id):
    questions_data = load_questions_data(bank_id)
    topic = request.args.get('topic')
    try:
        requested_groups = int(request.args.get('count', 10))
    except (TypeError, ValueError):
        requested_groups = 10
    requested_groups = max(1, requested_groups)

    grouped_questions = []
    for topic_name, groups in questions_data.items():
        if topic and topic != topic_name:
            continue
        for group in groups:
            practice_group = _build_practice_group(topic_name, group)
            if practice_group:
                grouped_questions.append(practice_group)

    if not grouped_questions:
        return jsonify([])

    random.shuffle(grouped_questions)
    selected_groups = grouped_questions[:requested_groups]
    return jsonify(_flatten_practice_groups(selected_groups))


@app.route('/practice/<bank_id>/group')
def practice_group(bank_id):
    questions_data = load_questions_data(bank_id)
    topic = (request.args.get('topic') or '').strip()
    if not topic or topic not in questions_data:
        return jsonify({'success': False, 'error': 'Unknown topic supplied.'}), 404

    try:
        group_index = int(request.args.get('group_index', ''))
    except (TypeError, ValueError):
        return jsonify({'success': False, 'error': 'A valid group_index is required.'}), 400

    groups = questions_data.get(topic) or []
    if group_index < 0 or group_index >= len(groups):
        return jsonify({'success': False, 'error': 'Exam question not found.'}), 404

    practice_group_payload = _build_practice_group(topic, groups[group_index])
    if not practice_group_payload:
        return jsonify({'success': False, 'error': 'Exam question has no practice parts.'}), 404

    return jsonify({
        'success': True,
        'topic': topic,
        'group_index': group_index,
        'items': _flatten_practice_groups([practice_group_payload]),
    })


@app.route('/practice/<bank_id>/response', methods=['POST'])
def log_practice_response(bank_id):
    # Validate bank exists
    get_bank_config(bank_id)

    form = request.form
    uploaded_file = request.files.get('attachment')

    session_id = form.get('session_id') or uuid.uuid4().hex
    question_id = form.get('question_id')
    rating = (form.get('rating') or '').strip().lower()

    if not question_id:
        return jsonify({'success': False, 'error': 'Missing question identifier.'}), 400

    allowed_ratings = {'correct', 'partial', 'wrong', 'skip'}
    if rating not in allowed_ratings:
        return jsonify({'success': False, 'error': 'Unknown rating supplied.'}), 400

    def _normalize(value):
        return value.strip() if isinstance(value, str) else value

    record = {
        'bank_id': bank_id,
        'session_id': session_id,
        'student_id': _normalize(form.get('student_id') or ''),
        'question_id': question_id,
        'group_id': _normalize(form.get('group_id') or ''),
        'topic': _normalize(form.get('topic') or ''),
        'rating': rating,
        'answer_text': _normalize(form.get('answer_text') or ''),
    }

    for key in ('question_images', 'answer_images', 'group_images', 'group_answer_images'):
        values = [value for value in form.getlist(key) if isinstance(value, str) and value.strip()]
        if values:
            record[key] = values

    # Numeric metadata is optional; store as ints if possible
    for key in ('group_index', 'part_number', 'part_count'):
        value = form.get(key)
        if value is not None and value != '':
            try:
                record[key] = int(value)
            except (TypeError, ValueError):
                record[key] = value

    points = form.get('points')
    if points not in (None, ''):
        try:
            record['points'] = float(points)
        except (TypeError, ValueError):
            record['points'] = points

    marks_awarded = form.get('marks_awarded')
    marks_available = form.get('marks_available')
    if marks_awarded not in (None, '') or marks_available not in (None, ''):
        try:
            marks_awarded_value = float(marks_awarded)
            marks_available_value = float(marks_available)
        except (TypeError, ValueError):
            return jsonify({'success': False, 'error': 'Marks must be numeric.'}), 400

        if marks_available_value <= 0:
            return jsonify({'success': False, 'error': 'Available marks must be greater than zero.'}), 400
        if marks_awarded_value < 0 or marks_awarded_value > marks_available_value:
            return jsonify({
                'success': False,
                'error': f'Marks earned must be between 0 and {marks_available_value:g}.',
            }), 400

        record['marks_awarded'] = marks_awarded_value
        record['marks_available'] = marks_available_value
        if rating != 'skip':
            record['rating'] = (
                'correct'
                if marks_awarded_value >= marks_available_value
                else 'partial'
                if marks_awarded_value > 0
                else 'wrong'
            )

    stored = _store_student_response(bank_id, record, uploaded_file)

    return jsonify({'success': True, 'recorded': stored})


@app.route('/practice/<bank_id>/generate_pdfs', methods=['POST'])
def generate_practice_pdfs(bank_id):
    bank_config = get_bank_config(bank_id)
    payload = request.get_json(silent=True) or {}
    raw_questions = payload.get('questions')

    if not isinstance(raw_questions, list) or not raw_questions:
        return jsonify({'success': False, 'error': 'No practice questions were provided.'}), 400

    normalized_questions = []
    for item in raw_questions:
        if not isinstance(item, dict):
            continue

        question_id = (item.get('id') or item.get('question_id') or '').strip()
        question_images = item.get('question_images') or item.get('images') or []
        answer_images = item.get('answer_images') or []

        if not question_id:
            continue
        if not isinstance(question_images, list):
            question_images = []
        if not isinstance(answer_images, list):
            answer_images = []

        question_images = [
            path for path in question_images
            if isinstance(path, str) and path.strip()
        ]
        answer_images = [
            path for path in answer_images
            if isinstance(path, str) and path.strip()
        ]

        normalized_questions.append({
            'question': {
                'question_id': question_id,
                'images': question_images,
                'answer_images': answer_images,
            },
            'question_id': question_id,
            'images': question_images,
            'answer_images': answer_images,
            'points': item.get('points') or 0,
        })

    if not normalized_questions:
        return jsonify({'success': False, 'error': 'No valid practice questions were found.'}), 400

    question_pdf_url, answer_pdf_url, warning_message = generate_pdfs(
        normalized_questions,
        bank_config,
    )

    return jsonify({
        'success': True,
        'question_pdf_url': question_pdf_url,
        'answer_pdf_url': answer_pdf_url,
        'warning_message': warning_message,
    })


@app.route('/practice/<bank_id>/responses')
def list_practice_responses(bank_id):
    get_bank_config(bank_id)

    limit = request.args.get('limit')
    try:
        limit = int(limit) if limit else 200
    except (TypeError, ValueError):
        limit = 200
    limit = max(1, min(limit, 1000))

    student_filter = (request.args.get('student_id') or '').strip()
    session_filter = (request.args.get('session_id') or '').strip()

    responses = _load_practice_responses(
        bank_id,
        student_id=student_filter,
        session_id=session_filter,
        limit=limit,
    )

    return jsonify({'bank_id': bank_id, 'responses': responses})


@app.route('/practice/<bank_id>/responses/clear', methods=['POST'])
def clear_practice_responses(bank_id):
    get_bank_config(bank_id)
    payload = request.get_json(silent=True) or request.form
    student_id = (payload.get('student_id') or '').strip()
    session_id = (payload.get('session_id') or '').strip()

    if not student_id:
        return jsonify({'success': False, 'error': 'Missing student identifier.'}), 400

    removed_count = _clear_practice_responses(bank_id, student_id=student_id, session_id=session_id)
    return jsonify({
        'success': True,
        'bank_id': bank_id,
        'student_id': student_id,
        'removed_count': removed_count,
    })


@app.route('/practice/<bank_id>/mastery')
def practice_mastery(bank_id):
    get_bank_config(bank_id)
    student_id = (request.args.get('student_id') or '').strip()
    if not student_id:
        return jsonify({'success': False, 'error': 'Missing student identifier.'}), 400

    responses = _load_practice_responses(bank_id, student_id=student_id, limit=None)
    return jsonify({
        'success': True,
        'bank_id': bank_id,
        **_build_mastery_payload(student_id, responses),
    })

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
        default_title_template="{label} Practice | Paper Cuts",
        default_description_template="Practice {label} questions with Paper Cuts.",
        additional_data=additional_data,
    )

# Routes
@app.route('/')
def index():
    landing_options = shared_landing_options(QUESTION_BANKS)
    return render_template('landing.html', banks=landing_options)


@app.route('/robots.txt')
def robots_txt():
    sitemap_url = url_for('sitemap_xml', _external=True)
    disallow_paths = [
        "/practice/*/session",
        "/practice/*/response",
        "/practice/*/responses",
        "/bank/*/get_questions",
        "/bank/*/generate_pdf",
        "/bank/*/submit_note",
    ]
    content = shared_render_robots_txt(sitemap_url=sitemap_url, disallow_paths=disallow_paths)
    return Response(content, mimetype='text/plain')


@app.route('/sitemap.xml')
def sitemap_xml():
    pages = _sitemap_urls()
    xml = shared_render_sitemap_xml(pages, lastmod=utc_date_iso())
    return Response(xml, mimetype='application/xml')


def _build_base_additional(bank_id):
    return shared_build_base_additional(
        image_base_url=url_for('serve_bank_image', bank_id=bank_id, filename='').rstrip('/'),
        generate_pdf_url=url_for('generate_pdf', bank_id=bank_id),
        search_url=url_for('search_questions', bank_id=bank_id),
        notes_url=url_for('submit_note', bank_id=bank_id),
        questions_api_base=url_for('get_questions', bank_id=bank_id),
    )


@app.route('/bank/<bank_id>')
def bank_home(bank_id):
    get_bank_config(bank_id)
    return redirect(f"{QUESTION_BANK_PUBLIC_URL}/bank/{bank_id}")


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
        normalized_questions, bank_config, title_page_options=title_page_options
    )

    if is_async:
        return jsonify({
            'success': True,
            'question_pdf_url': question_pdf_url,
            'answer_pdf_url': answer_pdf_url,
            'warning_message': warning_message,
            'total_points': total_points,
        })

    template_data.update({
        'question_pdf_url': question_pdf_url,
        'answer_pdf_url': answer_pdf_url,
        'warning_message': warning_message,
        'total_points': total_points,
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
            source='Student practice',
        )
        return jsonify({'status': 'success', 'message': 'Note added successfully!'}), 200
    return jsonify({'status': 'error', 'message': 'Failed to add note.'}), 400

# Add new route to get questions for a specific topic
@app.route('/bank/<bank_id>/get_questions')
@app.route('/bank/<bank_id>/get_questions/<topic>')
def get_questions(bank_id, topic=None):
    topic = topic or request.args.get('topic', '')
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
        question_page_break_mode="label_only",
    )
    return (
        url_for('view_pdf', filename=question_filename),
        url_for('view_pdf', filename=answer_filename),
        warning_message,
    )

# Run the Flask application if this script is executed directly
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=9100, debug=True)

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
