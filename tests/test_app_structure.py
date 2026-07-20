from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from werkzeug.datastructures import MultiDict

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import app
import appStudent
import questionRealTime.app as legacy_realtime
import apps.question_bank.application as question_bank_module
import apps.student_practice.application as student_practice_module
from apps.question_bank.application import app as question_bank_app
from apps.realtime.application import app as realtime_app
from apps.student_practice.application import app as student_practice_app
from shared.bank_generation import (
    build_title_page_options,
    normalize_questions_for_pdf,
    select_questions_from_form,
)
from shared.bank_helpers import calculate_difficulty_breakdown, dominant_difficulty
from shared.bank_media import draw_title_page
from shared.bank_pdf import render_question_and_answer_pdfs
from shared.bank_notifications import notify_feedback_submission
from shared.bank_routes import build_base_additional
from shared.bank_queries import format_topic_groups
from shared.bank_site import render_robots_txt, render_sitemap_xml


class AppStructureTests(unittest.TestCase):
    def test_legacy_shims_point_to_packaged_apps(self) -> None:
        self.assertIs(app.app, question_bank_app)
        self.assertIs(appStudent.app, student_practice_app)
        self.assertIs(legacy_realtime.app, realtime_app)

    def test_question_bank_core_routes(self) -> None:
        client = question_bank_app.test_client()
        landing_response = client.get("/")
        self.assertEqual(landing_response.status_code, 200)
        self.assertIn(
            "mailto:fergalmcgee@gmail.com",
            landing_response.get_data(as_text=True),
        )
        self.assertIn(
            'class="contact-link__icon"',
            landing_response.get_data(as_text=True),
        )
        csas_response = client.get("/bank/CSAS")
        self.assertEqual(csas_response.status_code, 200)
        csas_content = csas_response.get_data(as_text=True)
        self.assertIn("mailto:fergalmcgee@gmail.com", csas_content)
        self.assertIn('class="contact-link__icon"', csas_content)
        self.assertIn(
            'rel="canonical" href="https://qb.papercuts.school/bank/CSAS"',
            csas_content,
        )
        self.assertIn("https://review.papercuts.school/practice/CSAS", csas_content)
        self.assertEqual(client.get("/bank/ECAS").status_code, 200)
        self.assertEqual(client.get("/bank/ECIG").status_code, 200)
        self.assertEqual(client.get("/robots.txt").status_code, 200)
        sitemap_content = client.get("/sitemap.xml").get_data(as_text=True)
        self.assertIn("/bank/CSAS", sitemap_content)
        self.assertNotIn("/practice/CSAS", sitemap_content)

    def test_question_bank_manual_builder_has_topic_bulk_controls(self) -> None:
        response = question_bank_app.test_client().get("/bank/CSAS")
        content = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn('dataset.topicSelectionAction = "select"', content)
        self.assertIn('selectAllButton.textContent = "Select all"', content)
        self.assertIn('clearTopicButton.textContent = "Clear topic"', content)
        self.assertIn('collapseButton.dataset.topicCollapse = "true"', content)
        self.assertIn('"aria-controls"', content)
        self.assertIn('querySelector("[data-topic-collapse]")', content)
        self.assertNotIn('querySelector(".collapse-button")', content)
        self.assertEqual(content.count('class="paper-settings"'), 2)
        self.assertIn("Cover page and PDF options", content)
        self.assertIn("Target marks", content)
        self.assertNotIn("Target points", content)
        self.assertIn('id="selectedDifficultySummary"', content)
        self.assertIn('id="previewDifficultySummary"', content)
        self.assertIn("Difficulty mix", content)
        self.assertIn("difficulty-badge--${dominantDifficulty}", content)

    def test_generated_paper_response_includes_difficulty_mix(self) -> None:
        topic = "1. Information and media"
        with patch.object(
            question_bank_module,
            "generate_pdfs",
            return_value=("/question.pdf", "/answer.pdf", ""),
        ):
            response = question_bank_app.test_client().post(
                "/bank/CSAS/generate_pdf",
                data=MultiDict(
                    [
                        ("topics", topic),
                        ("points", "100"),
                        ("custom_selection", "true"),
                        ("selected_questions", f"{topic}|0"),
                    ]
                ),
                headers={"X-Requested-With": "XMLHttpRequest"},
            )

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertTrue(payload["success"])
        self.assertEqual(
            sum(payload["difficulty_breakdown"].values()),
            payload["total_points"],
        )

    def test_pdf_view_routes_disable_browser_cache(self) -> None:
        filename = "question_bank_cache_test.pdf"
        pdf_path = Path(tempfile.gettempdir()) / filename
        pdf_path.write_bytes(b"%PDF-1.4\n% test pdf\n")
        try:
            cases = [
                question_bank_app,
                student_practice_app,
            ]
            for flask_app in cases:
                with self.subTest(app=flask_app.name):
                    response = flask_app.test_client().get(f"/view_pdf/{filename}")

                try:
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(
                        response.headers["Cache-Control"],
                        "no-store, no-cache, must-revalidate, max-age=0",
                    )
                    self.assertEqual(response.headers["Pragma"], "no-cache")
                    self.assertEqual(response.headers["Expires"], "0")
                finally:
                    response.close()
        finally:
            pdf_path.unlink(missing_ok=True)

    def test_feedback_routes_save_notes_and_attempt_notifications(self) -> None:
        cases = [
            (question_bank_module, question_bank_app, "Teacher question bank"),
            (student_practice_module, student_practice_app, "Student practice"),
        ]
        for module, flask_app, expected_source in cases:
            with self.subTest(source=expected_source):
                with (
                    patch.object(module, "load_notes", return_value=[]) as load_notes,
                    patch.object(module, "save_notes") as save_notes,
                    patch.object(module, "notify_feedback_submission") as notify,
                ):
                    response = flask_app.test_client().post(
                        "/bank/CSAS/submit_note",
                        data={"note": "Please check this question."},
                    )

                self.assertEqual(response.status_code, 200)
                load_notes.assert_called_once()
                save_notes.assert_called_once()
                notify.assert_called_once()
                self.assertEqual(notify.call_args.kwargs["source"], expected_source)
                self.assertEqual(
                    notify.call_args.kwargs["note"],
                    "Please check this question.",
                )

    def test_student_practice_core_routes(self) -> None:
        client = student_practice_app.test_client()
        landing_response = client.get("/")
        self.assertEqual(landing_response.status_code, 200)
        self.assertIn(
            "Practise questions and track your marks",
            landing_response.get_data(as_text=True),
        )
        practice_response = client.get("/practice/CSAS")
        self.assertEqual(practice_response.status_code, 200)
        practice_content = practice_response.get_data(as_text=True)
        self.assertIn("Cambridge AS Computer Science Practice Bank", practice_content)
        self.assertIn(
            'rel="canonical" href="https://review.papercuts.school/practice/CSAS"',
            practice_content,
        )
        self.assertIn("https://qb.papercuts.school/bank/CSAS", practice_content)
        self.assertEqual(client.get("/practice/ECAS").status_code, 200)
        self.assertEqual(client.get("/practice/ECIG").status_code, 200)
        self.assertEqual(client.get("/robots.txt").status_code, 200)
        sitemap_content = client.get("/sitemap.xml").get_data(as_text=True)
        self.assertIn("/practice/CSAS", sitemap_content)
        self.assertNotIn("/bank/CSAS", sitemap_content)

    def test_student_practice_group_route_returns_parts(self) -> None:
        questions = student_practice_module.load_questions_data("CSAS")
        topic = next(iter(questions.keys()))

        client = student_practice_app.test_client()
        response = client.get(
            "/practice/CSAS/group",
            query_string={"topic": topic, "group_index": 0},
        )

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertTrue(payload["success"])
        self.assertTrue(payload["items"])
        self.assertEqual(payload["items"][0]["topic"], topic)

    def test_student_practice_mastery_works_with_anonymous_student_id(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            original_data_dir = student_practice_module.STUDENT_DATA_DIR
            original_upload_dir = student_practice_module.STUDENT_UPLOAD_DIR
            student_practice_module.STUDENT_DATA_DIR = tempdir
            student_practice_module.STUDENT_UPLOAD_DIR = str(Path(tempdir) / "uploads")
            try:
                client = student_practice_app.test_client()

                save_response = client.post(
                    "/practice/CSAS/response",
                    data={
                        "session_id": "session-1",
                        "student_id": "anon-1",
                        "question_id": "Q1",
                        "topic": "Logic",
                        "rating": "partial",
                        "points": "4",
                    },
                )
                self.assertEqual(save_response.status_code, 200)
                self.assertEqual(save_response.get_json()["recorded"]["student_id"], "anon-1")

                mastery_response = client.get(
                    "/practice/CSAS/mastery",
                    query_string={"student_id": "anon-1"},
                )
                self.assertEqual(mastery_response.status_code, 200)
                mastery_payload = mastery_response.get_json()
                self.assertTrue(mastery_payload["success"])
                self.assertEqual(mastery_payload["overall"]["mastery_percent"], 50)
                self.assertEqual(mastery_payload["topics"][0]["topic"], "Logic")

                responses_response = client.get(
                    "/practice/CSAS/responses",
                    query_string={"student_id": "anon-1"},
                )
                self.assertEqual(responses_response.status_code, 200)
                self.assertEqual(len(responses_response.get_json()["responses"]), 1)

                clear_response = client.post(
                    "/practice/CSAS/responses/clear",
                    json={"student_id": "anon-1"},
                )
                self.assertEqual(clear_response.status_code, 200)
                self.assertEqual(clear_response.get_json()["removed_count"], 1)

                emptied_response = client.get(
                    "/practice/CSAS/responses",
                    query_string={"student_id": "anon-1"},
                )
                self.assertEqual(emptied_response.status_code, 200)
                self.assertEqual(len(emptied_response.get_json()["responses"]), 0)
            finally:
                student_practice_module.STUDENT_DATA_DIR = original_data_dir
                student_practice_module.STUDENT_UPLOAD_DIR = original_upload_dir

    def test_student_practice_records_exact_marks_for_mastery(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            original_data_dir = student_practice_module.STUDENT_DATA_DIR
            original_upload_dir = student_practice_module.STUDENT_UPLOAD_DIR
            student_practice_module.STUDENT_DATA_DIR = tempdir
            student_practice_module.STUDENT_UPLOAD_DIR = str(Path(tempdir) / "uploads")
            try:
                client = student_practice_app.test_client()
                response = client.post(
                    "/practice/CSAS/response",
                    data={
                        "session_id": "marks-session",
                        "student_id": "marks-student",
                        "question_id": "Q-marks",
                        "topic": "Data representation",
                        "rating": "correct",
                        "points": "4",
                        "marks_awarded": "3",
                        "marks_available": "4",
                    },
                )

                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.get_json()["recorded"]["marks_awarded"], 3.0)
                self.assertEqual(response.get_json()["recorded"]["rating"], "partial")

                mastery = client.get(
                    "/practice/CSAS/mastery",
                    query_string={"student_id": "marks-student"},
                ).get_json()
                self.assertEqual(mastery["overall"]["mastery_percent"], 75)
                self.assertEqual(mastery["overall"]["points_earned"], 3.0)
                self.assertEqual(mastery["overall"]["points_available"], 4.0)

                invalid = client.post(
                    "/practice/CSAS/response",
                    data={
                        "student_id": "marks-student",
                        "question_id": "Q-invalid",
                        "topic": "Data representation",
                        "rating": "correct",
                        "marks_awarded": "5",
                        "marks_available": "4",
                    },
                )
                self.assertEqual(invalid.status_code, 400)
            finally:
                student_practice_module.STUDENT_DATA_DIR = original_data_dir
                student_practice_module.STUDENT_UPLOAD_DIR = original_upload_dir

    def test_student_practice_template_prioritises_active_question_and_marks(self) -> None:
        response = student_practice_app.test_client().get("/practice/CSAS")
        content = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn('id="practiceApp"', content)
        self.assertIn('id="awardedMarks"', content)
        self.assertIn('id="saveMarksBtn"', content)
        self.assertIn("Show progress &amp; search", content)
        self.assertIn("Exam questions", content)
        self.assertNotIn("Question groups", content)

    def test_realtime_core_routes(self) -> None:
        client = realtime_app.test_client()
        self.assertEqual(client.get("/").status_code, 302)
        self.assertEqual(client.get("/student").status_code, 200)

    def test_template_and_static_paths_are_explicit(self) -> None:
        self.assertTrue(question_bank_app.template_folder.endswith("/templates"))
        self.assertTrue(question_bank_app.static_folder.endswith("/static"))
        self.assertTrue(student_practice_app.template_folder.endswith("/templates"))
        self.assertTrue(student_practice_app.static_folder.endswith("/static"))
        self.assertTrue(realtime_app.template_folder.endswith("/questionRealTime/templates"))
        self.assertTrue(realtime_app.static_folder.endswith("/questionRealTime/static"))


class SharedHelperTests(unittest.TestCase):
    def test_difficulty_breakdown_is_mark_weighted(self) -> None:
        questions = [
            {"difficulty": "easy", "points": 2},
            {"difficulty": "medium", "points": 5},
            {"difficulty": "hard", "points": 1},
        ]

        breakdown = calculate_difficulty_breakdown(questions)

        self.assertEqual(breakdown, {"easy": 2, "medium": 5, "hard": 1})
        self.assertEqual(dominant_difficulty(breakdown), "medium")

    def test_question_groups_separate_difficulty_from_regular_tags(self) -> None:
        groups = format_topic_groups(
            {
                "Topic": [
                    {
                        "group_id": "G1",
                        "tags": ["Networks", "Hard"],
                        "questions": [
                            {
                                "question_id": "Q1",
                                "points": 2,
                                "difficulty": "easy",
                            },
                            {
                                "question_id": "Q2",
                                "points": 3,
                                "difficulty": "hard",
                            },
                        ],
                    }
                ]
            },
            "Topic",
            get_question_points=lambda question: question.get("points", 0),
        )

        self.assertEqual(groups[0]["tags"], ["Networks"])
        self.assertEqual(
            groups[0]["difficulty_breakdown"],
            {"easy": 2, "medium": 0, "hard": 3},
        )
        self.assertEqual(groups[0]["dominant_difficulty"], "hard")
        self.assertEqual(groups[0]["questions"][0]["difficulty"], "easy")

    def test_feedback_email_is_disabled_without_smtp_configuration(self) -> None:
        with patch("shared.bank_notifications.smtplib.SMTP") as smtp:
            sent = notify_feedback_submission(
                bank_config={"id": "CSAS", "label": "Computer Science AS"},
                note="Please check this.",
                timestamp="2026-05-31 13:30",
                source="Teacher question bank",
                environ={},
            )

        self.assertFalse(sent)
        smtp.assert_not_called()

    def test_feedback_email_uses_configured_smtp_server(self) -> None:
        server = MagicMock()
        with patch("shared.bank_notifications.smtplib.SMTP") as smtp:
            smtp.return_value.__enter__.return_value = server
            sent = notify_feedback_submission(
                bank_config={"id": "CSAS", "label": "Computer Science AS"},
                note="Please check this.",
                timestamp="2026-05-31 13:30",
                source="Teacher question bank",
                environ={
                    "QB_SMTP_HOST": "smtp.example.com",
                    "QB_SMTP_PORT": "587",
                    "QB_SMTP_USERNAME": "sender@example.com",
                    "QB_SMTP_PASSWORD": "secret",
                    "QB_FEEDBACK_EMAIL_TO": "teacher@example.com",
                },
            )

        self.assertTrue(sent)
        smtp.assert_called_once_with("smtp.example.com", 587, timeout=10)
        server.starttls.assert_called_once_with()
        server.login.assert_called_once_with("sender@example.com", "secret")
        server.send_message.assert_called_once()
        message = server.send_message.call_args.args[0]
        self.assertEqual(message["To"], "teacher@example.com")
        self.assertIn("Please check this.", message.get_content())

    def test_render_robots_txt_includes_sitemap_and_rules(self) -> None:
        content = render_robots_txt(
            sitemap_url="https://example.com/sitemap.xml",
            disallow_paths=["/private", "/api"],
        )
        self.assertIn("User-agent: *", content)
        self.assertIn("Disallow: /private", content)
        self.assertIn("Sitemap: https://example.com/sitemap.xml", content)

    def test_render_sitemap_xml_contains_urls(self) -> None:
        xml = render_sitemap_xml(["https://example.com", "https://example.com/a"])
        self.assertIn("<urlset", xml)
        self.assertIn("https://example.com/a", xml)

    def test_build_base_additional_merges_extra(self) -> None:
        payload = build_base_additional(
            image_base_url="/images",
            generate_pdf_url="/pdf",
            search_url="/search",
            notes_url="/notes",
            questions_api_base="/questions",
            extra={"review_url": "/review"},
        )
        self.assertEqual(payload["review_url"], "/review")
        self.assertEqual(payload["questions_api_base"], "/questions")

    def test_normalize_questions_for_pdf_wraps_plain_question_dicts(self) -> None:
        normalized = normalize_questions_for_pdf(
            [{"question_id": "Q1", "images": ["a.png"], "answer_images": ["b.png"], "points": 2}],
            get_question_points=lambda question: question.get("points", 0),
        )
        self.assertEqual(normalized[0]["question"]["question_id"], "Q1")
        self.assertEqual(normalized[0]["points"], 2)

    def test_custom_selection_can_include_every_group_in_a_topic(self) -> None:
        questions_data = {
            "Topic": [
                {"questions": [{"question_id": "Q1", "points": 2}]},
                {"questions": [{"question_id": "Q2", "points": 3}]},
            ]
        }
        form = MultiDict(
            [
                ("topics", "Topic"),
                ("custom_selection", "true"),
                ("selected_questions", "Topic|0"),
                ("selected_questions", "Topic|1"),
            ]
        )

        selected, total_points = select_questions_from_form(
            form,
            questions_data,
            get_question_points=lambda question: question.get("points", 0),
            generate_questions=lambda *_args, **_kwargs: [],
        )

        self.assertEqual([question["question_id"] for question in selected], ["Q1", "Q2"])
        self.assertEqual(total_points, 5)

    def test_build_title_page_options_returns_none_when_disabled(self) -> None:
        class DummyForm:
            def get(self, key: str, default: str | None = None) -> str | None:
                return default

        options = build_title_page_options(
            DummyForm(),
            bank_id="CSAS",
            bank_config={"label": "Computer Science AS"},
            normalized_questions=[],
            total_points=0,
            collect_mark_breakdown=lambda *_args, **_kwargs: [],
            default_title_notes="default",
        )
        self.assertIsNone(options)

    def test_build_title_page_options_can_hide_mark_table(self) -> None:
        form = MultiDict(
            [
                ("title_page_enabled", "1"),
                ("title_page_show_marks_table", "0"),
            ]
        )

        options = build_title_page_options(
            form,
            bank_id="ECAS",
            bank_config={"label": "Economics AS"},
            normalized_questions=[{"question_id": "Q1"}],
            total_points=60,
            collect_mark_breakdown=lambda *_args, **_kwargs: [{"label": "Q 1", "total": 1}],
            default_title_notes="default",
        )

        self.assertIsNotNone(options)
        self.assertFalse(options["show_marks_table"])
        self.assertEqual(options["breakdown"], [{"label": "Q 1", "total": 1}])

    def test_build_title_page_options_shows_mark_table_by_default(self) -> None:
        form = MultiDict([("title_page_enabled", "1")])

        options = build_title_page_options(
            form,
            bank_id="CSAS",
            bank_config={"label": "Computer Science AS"},
            normalized_questions=[],
            total_points=0,
            collect_mark_breakdown=lambda *_args, **_kwargs: [],
            default_title_notes="default",
        )

        self.assertIsNotNone(options)
        self.assertTrue(options["show_marks_table"])

    def test_draw_title_page_skips_mark_table_when_disabled(self) -> None:
        canvas = MagicMock()

        with patch("shared.bank_media.draw_marks_table") as draw_marks_table:
            draw_title_page(
                canvas,
                {"label": "Economics AS"},
                {
                    "title": "Economics AS",
                    "notes": "default",
                    "total_points": 60,
                    "breakdown": [{"label": "Q 1", "total": 1}],
                    "show_marks_table": False,
                },
                default_title_notes="default",
            )

        draw_marks_table.assert_not_called()

    def test_answer_pdf_starts_groups_with_compact_and_underscored_subpart_ids(self) -> None:
        class FakeCanvas:
            def __init__(self) -> None:
                self.strings = []

            def setFont(self, *_args, **_kwargs) -> None:
                pass

            def drawString(self, *_args) -> None:
                self.strings.append(_args[-1])

            def drawImage(self, *_args, **_kwargs) -> None:
                pass

            def showPage(self) -> None:
                pass

            def save(self) -> None:
                pass

        class FakeImage:
            def getSize(self) -> tuple[int, int]:
                return 100, 100

        question_canvas = FakeCanvas()
        answer_canvas = FakeCanvas()
        questions = [
            {
                "question": {
                    "question_id": "Q_1ai",
                    "images": [],
                    "answer_images": [],
                }
            },
            {
                "question": {
                    "question_id": "Q_1aii",
                    "images": [],
                    "answer_images": ["images/answers/Q_1aiiA.png"],
                }
            },
            {
                "question": {
                    "question_id": "Q_2a_i",
                    "images": [],
                    "answer_images": ["images/answers/Q_2a_iA.png"],
                }
            },
        ]

        with (
            patch("shared.bank_pdf.canvas.Canvas", side_effect=[question_canvas, answer_canvas]),
            patch("shared.bank_pdf.ImageReader", return_value=FakeImage()),
            patch("shared.bank_pdf.os.path.exists", return_value=True),
        ):
            render_question_and_answer_pdfs(
                questions,
                {"id": "TEST"},
                get_question_lookup=lambda _bank_id: {
                    "Q_1ai": "group-1",
                    "Q_1aii": "group-1",
                    "Q_2a_i": "group-2",
                },
                get_full_image_path=lambda path, _config: path,
                draw_title_page=lambda *_args, **_kwargs: None,
            )

        self.assertEqual(len(answer_canvas.strings), 2)
        self.assertTrue(answer_canvas.strings[0].startswith("1   Paper Information:"))
        self.assertTrue(answer_canvas.strings[1].startswith("2   Paper Information:"))


if __name__ == "__main__":
    unittest.main()
