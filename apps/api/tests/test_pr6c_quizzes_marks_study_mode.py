"""PostgreSQL security and workflow tests for Phase 6C quizzes, papers, marks, and study mode."""

from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Barrier

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.security import create_access_token
from app.main import create_app
from app.models import (
    AIGenerationLog,
    AuditLog,
    ConsentStatus,
    StudentProfile,
    User,
    UserRole,
)
from app.schemas.ai_gateway import (
    QuestionPaperBuildInput,
    QuestionPaperBuildOutput,
    QuizQuestionGenerateInput,
    QuizQuestionsGenerateOutput,
    StudyHintInput,
    StudyHintOutput,
)
from app.services.ai_gateway import MockAIProvider
from app.services.email import InMemoryTestEmailAdapter
from tests.test_pr2b_super_admin_approval import _get_or_create_test_super_admin
from tests.test_pr6a_ai_gateway_syllabus import _login_headers, _seed_two_schools_curriculum


class _CapturingPhase6CGateway(MockAIProvider):
    """Test AI provider recording sanitized prompts sent to quiz, paper, and study hint calls."""

    def __init__(self) -> None:
        self.quiz_inputs: list[QuizQuestionGenerateInput] = []
        self.paper_inputs: list[QuestionPaperBuildInput] = []
        self.study_inputs: list[StudyHintInput] = []

    def generate_quiz_questions(
        self, payload: QuizQuestionGenerateInput
    ) -> QuizQuestionsGenerateOutput:
        self.quiz_inputs.append(payload)
        return super().generate_quiz_questions(payload)

    def build_question_paper(
        self, payload: QuestionPaperBuildInput
    ) -> QuestionPaperBuildOutput:
        self.paper_inputs.append(payload)
        return super().build_question_paper(payload)

    def generate_study_hint(self, payload: StudyHintInput) -> StudyHintOutput:
        self.study_inputs.append(payload)
        return super().generate_study_hint(payload)


def _setup_subject_and_chapter(
    client: TestClient,
    *,
    admin_hdr: dict[str, str],
    teacher_hdr: dict[str, str],
    section_id: uuid.UUID,
    teacher_id: uuid.UUID,
) -> dict[str, str]:
    subj_res = client.post(
        "/api/v1/school/subjects",
        headers=admin_hdr,
        json={"code": f"SCI_{uuid.uuid4().hex[:4].upper()}", "name": "Science"},
    )
    assert subj_res.status_code == 201, subj_res.text
    subject_id = subj_res.json()["id"]

    assign_res = client.put(
        f"/api/v1/school/sections/{section_id}/subjects",
        headers=admin_hdr,
        json={"subject_id": subject_id, "teacher_id": str(teacher_id), "weekly_periods": 6},
    )
    assert assign_res.status_code == 200, assign_res.text

    today = date.today()
    chap_res = client.post(
        f"/api/v1/school/sections/{section_id}/syllabus/chapters",
        headers=admin_hdr,
        json={
            "subject_id": subject_id,
            "title": "Force and Pressure",
            "sequence_no": 1,
            "planned_start_date": today.isoformat(),
            "planned_end_date": (today + timedelta(days=5)).isoformat(),
        },
    )
    assert chap_res.status_code == 201, chap_res.text
    chapter_id = chap_res.json()["id"]

    res_create = client.post(
        f"/api/v1/teacher/chapters/{chapter_id}/resources",
        headers=teacher_hdr,
        json={
            "title": "Pressure Concept Visual Guide",
            "resource_type": "GUIDE",
            "content_url": "https://cdn.vidyasetu.example.org/science/pressure.pdf",
        },
    )
    assert res_create.status_code == 201, res_create.text
    res_approve = client.patch(
        f"/api/v1/teacher/resources/{res_create.json()['id']}",
        headers=teacher_hdr,
        json={"approval_status": "APPROVED"},
    )
    assert res_approve.status_code == 200

    years_res = client.get("/api/v1/school/academic-years", headers=admin_hdr)
    assert years_res.status_code == 200
    academic_year_id = years_res.json()["items"][0]["id"]

    classes_res = client.get("/api/v1/school/classes", headers=admin_hdr)
    assert classes_res.status_code == 200
    class_id = classes_res.json()["items"][0]["id"]

    return {
        "class_id": class_id,
        "subject_id": subject_id,
        "chapter_id": chapter_id,
        "academic_year_id": academic_year_id,
    }


def test_quiz_ai_human_gate_answer_redaction_and_question_papers(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Enforce human verification gate, pre-submit key omission, idempotency, and papers."""
    seed = _seed_two_schools_curriculum(pg_session_factory)
    gateway = _CapturingPhase6CGateway()
    app = create_app(
        pg_runtime_settings,
        session_factory=pg_session_factory,
        email_adapter=InMemoryTestEmailAdapter(app_env="test"),
        ai_gateway=gateway,
    )

    with TestClient(app) as client:
        admin_hdr = _login_headers(
            client,
            school_code=str(seed["school_a_code"]),
            identifier=str(seed["admin_a_email"]),
            password=str(seed["password"]),
            role="SCHOOL_ADMIN",
        )
        admin_b_hdr = _login_headers(
            client,
            school_code=str(seed["school_b_code"]),
            identifier=str(seed["admin_b_email"]),
            password=str(seed["password"]),
            role="SCHOOL_ADMIN",
        )
        teacher_hdr = _login_headers(
            client,
            school_code=str(seed["school_a_code"]),
            identifier=str(seed["teacher_a_email"]),
            password=str(seed["password"]),
            role="TEACHER",
        )
        unassigned_hdr = _login_headers(
            client,
            school_code=str(seed["school_a_code"]),
            identifier=str(seed["teacher_unassigned_email"]),
            password=str(seed["password"]),
            role="TEACHER",
        )
        stu_a_hdr = _login_headers(
            client,
            school_code=str(seed["school_a_code"]),
            identifier=str(seed["student_sec_a_adm"]),
            password=str(seed["password"]),
            role="STUDENT",
        )
        stu_b_hdr = _login_headers(
            client,
            school_code=str(seed["school_a_code"]),
            identifier=str(seed["student_sec_b_adm"]),
            password=str(seed["password"]),
            role="STUDENT",
        )
        parent_a_hdr = _login_headers(
            client,
            school_code=str(seed["school_a_code"]),
            identifier=str(seed["parent_a_email"]),
            password=str(seed["password"]),
            role="PARENT",
        )
        parent_b_hdr = _login_headers(
            client,
            school_code=str(seed["school_a_code"]),
            identifier=str(seed["parent_b_email"]),
            password=str(seed["password"]),
            role="PARENT",
        )

        setup = _setup_subject_and_chapter(
            client,
            admin_hdr=admin_hdr,
            teacher_hdr=teacher_hdr,
            section_id=seed["section_a_id"],  # type: ignore[arg-type]
            teacher_id=seed["teacher_a_id"],  # type: ignore[arg-type]
        )

        # Unassigned teacher cannot access/create bank items or AI quizzes for Section A.
        assert (
            client.post(
                "/api/v1/teacher/question-bank",
                headers=unassigned_hdr,
                json={
                    "class_id": setup["class_id"],
                    "subject_id": setup["subject_id"],
                    "question_type": "MCQ",
                    "difficulty": "EASY",
                    "marks": 1,
                    "prompt_text": "What is SI unit of force?",
                    "options": [
                        {"key": "A", "text": "Newton"},
                        {"key": "B", "text": "Joule"},
                    ],
                    "correct_key": "A",
                },
            ).status_code
            == 403
        )
        # Cross-school admin gets 404.
        assert (
            client.post(
                "/api/v1/school/question-bank",
                headers=admin_b_hdr,
                json={
                    "class_id": setup["class_id"],
                    "subject_id": setup["subject_id"],
                    "question_type": "MCQ",
                    "difficulty": "EASY",
                    "marks": 1,
                    "prompt_text": "Cross school attempt",
                    "options": [
                        {"key": "A", "text": "Opt 1"},
                        {"key": "B", "text": "Opt 2"},
                    ],
                    "correct_key": "A",
                },
            ).status_code
            == 404
        )

        # Teacher generates an AI quiz draft -> questions start with human_verified=False.
        ai_quiz = client.post(
            "/api/v1/teacher/quizzes/ai-generate",
            headers=teacher_hdr,
            json={
                "section_id": str(seed["section_a_id"]),
                "subject_id": setup["subject_id"],
                "chapter_id": setup["chapter_id"],
                "title": "Force Quick Practice",
                "quiz_type": "DAILY_QUIZ",
                "quiz_date": date.today().isoformat(),
                "question_count": 3,
                "easy_count": 1,
                "medium_count": 1,
                "hard_count": 1,
                "question_types": ["MCQ"],
            },
        )
        assert ai_quiz.status_code == 201, ai_quiz.text
        quiz_data = ai_quiz.json()
        quiz_id = quiz_data["id"]
        assert quiz_data["status"] == "DRAFT"
        assert quiz_data["unverified_count"] == 3
        assert all(
            q["ai_generated"] is True and q["human_verified"] is False
            for q in quiz_data["questions"]
        )

        # Publishing before teacher human verification MUST be blocked (409).
        blocked_pub = client.post(
            f"/api/v1/teacher/quizzes/{quiz_id}/publish",
            headers=teacher_hdr,
        )
        assert blocked_pub.status_code == 409
        assert blocked_pub.json()["error"]["code"] == "UNVERIFIED_QUESTIONS_PRESENT"

        # Student cannot see DRAFT quiz (404).
        assert (
            client.get(f"/api/v1/student/quizzes/{quiz_id}", headers=stu_a_hdr).status_code == 404
        )

        # Verify each AI-generated bank question.
        answers_payload: dict[str, str] = {}
        for idx, q in enumerate(quiz_data["questions"]):
            ver_res = client.patch(
                f"/api/v1/teacher/question-bank/{q['question_id']}",
                headers=teacher_hdr,
                json={"mark_verified": True},
            )
            assert ver_res.status_code == 200
            assert ver_res.json()["human_verified"] is True
            # First two answers match canonical key; last intentionally wrong.
            correct_k = q["correct_key"]
            wrong_k = "Z" if correct_k != "Z" else "Y"
            answers_payload[q["question_id"]] = correct_k if idx < 2 else wrong_k

        # Publish now succeeds.
        pub_res = client.post(
            f"/api/v1/teacher/quizzes/{quiz_id}/publish",
            headers=teacher_hdr,
        )
        assert pub_res.status_code == 200, pub_res.text
        assert pub_res.json()["status"] == "PUBLISHED"
        assert pub_res.json()["unverified_count"] == 0

        # Student in another section cannot open Section A quiz (403); student/parent roles
        # cannot access teacher question bank directly (403).
        assert (
            client.get(f"/api/v1/student/quizzes/{quiz_id}", headers=stu_b_hdr).status_code == 403
        )
        assert client.get("/api/v1/teacher/question-bank", headers=stu_a_hdr).status_code == 403
        assert client.get("/api/v1/teacher/question-bank", headers=parent_a_hdr).status_code == 403

        # Prior to submission, Student A quiz view MUST omit answer keys and explanations!
        pre_quiz = client.get(f"/api/v1/student/quizzes/{quiz_id}", headers=stu_a_hdr)
        assert pre_quiz.status_code == 200, pre_quiz.text
        assert "correct_key" not in pre_quiz.text
        assert "correct_answer" not in pre_quiz.text
        assert "explanation" not in pre_quiz.text
        assert pre_quiz.json()["attempt"] is None

        # Submit idempotently with client_request_id.
        req_id = f"quiz-req-{uuid.uuid4().hex[:8]}"
        sub_res = client.post(
            f"/api/v1/student/quizzes/{quiz_id}/submit",
            headers=stu_a_hdr,
            json={"answers": answers_payload, "client_request_id": req_id},
        )
        assert sub_res.status_code == 200, sub_res.text
        sub_json = sub_res.json()
        assert float(sub_json["auto_score"]) == 2.0
        assert float(sub_json["max_score"]) == 3.0
        assert sub_json["percentage"] == 67

        # Replaying identical client_request_id returns same scored attempt safely.
        replay_res = client.post(
            f"/api/v1/student/quizzes/{quiz_id}/submit",
            headers=stu_a_hdr,
            json={"answers": answers_payload, "client_request_id": req_id},
        )
        assert replay_res.status_code == 200
        assert replay_res.json()["attempt_id"] == sub_json["attempt_id"]

        # Changing answers after submission fails cleanly with 409 QUIZ_ALREADY_SUBMITTED.
        cheat_res = client.post(
            f"/api/v1/student/quizzes/{quiz_id}/submit",
            headers=stu_a_hdr,
            json={"answers": answers_payload, "client_request_id": "new-request-id"},
        )
        assert cheat_res.status_code == 409
        assert cheat_res.json()["error"]["code"] == "QUIZ_ALREADY_SUBMITTED"

        # Parent A sees quiz score & weekly average trend; unlinked Parent B gets 404.
        parent_acad = client.get(
            f"/api/v1/parent/children/{seed['student_sec_a_id']}/academics",
            headers=parent_a_hdr,
        )
        assert parent_acad.status_code == 200
        assert parent_acad.json()["quizzes_available"] is True
        assert parent_acad.json()["quiz_summary"]["attempted_count"] == 1
        assert parent_acad.json()["quiz_summary"]["latest_quiz"]["percentage"] == 67
        assert (
            client.get(
                f"/api/v1/parent/children/{seed['student_sec_a_id']}/academics",
                headers=parent_b_hdr,
            ).status_code
            == 404
        )

        # Question Paper Builder: AI draft, verify supplemental items, shuffle, submit, approve.
        paper_res = client.post(
            "/api/v1/teacher/question-papers/ai-draft",
            headers=teacher_hdr,
            json={
                "section_id": str(seed["section_a_id"]),
                "subject_id": setup["subject_id"],
                "title": "Midterm Science Blueprint",
                "chapter_ids": [setup["chapter_id"]],
                "easy_marks": 4,
                "medium_marks": 4,
                "hard_marks": 2,
            },
        )
        assert paper_res.status_code == 201, paper_res.text
        paper = paper_res.json()
        paper_id = paper["id"]
        assert paper["total_marks"] == 10
        assert paper["unverified_count"] >= 1

        # Submitting with unverified drafts returns 409.
        assert (
            client.post(
                f"/api/v1/teacher/question-papers/{paper_id}/submit",
                headers=teacher_hdr,
            ).status_code
            == 409
        )

        # Verify any unverified paper items and shuffle item sequence.
        q_ids = []
        for item in paper["items"]:
            q_ids.append(item["question_id"])
            if not item["human_verified"]:
                assert (
                    client.patch(
                        f"/api/v1/teacher/question-bank/{item['question_id']}",
                        headers=teacher_hdr,
                        json={"mark_verified": True},
                    ).status_code
                    == 200
                )

        if len(q_ids) > 1:
            shuffled = list(reversed(q_ids))
            shuf_res = client.post(
                f"/api/v1/teacher/question-papers/{paper_id}/shuffle",
                headers=teacher_hdr,
                json={"question_ids": shuffled},
            )
            assert shuf_res.status_code == 200
            assert [it["question_id"] for it in shuf_res.json()["items"]] == shuffled

        sub_paper = client.post(
            f"/api/v1/teacher/question-papers/{paper_id}/submit",
            headers=teacher_hdr,
        )
        assert sub_paper.status_code == 200
        assert sub_paper.json()["status"] == "SUBMITTED_FOR_APPROVAL"

        # Teacher cannot review/approve own paper (403); School Admin approves (200).
        assert (
            client.post(
                f"/api/v1/school/question-papers/{paper_id}/review",
                headers=teacher_hdr,
                json={"decision": "APPROVED"},
            ).status_code
            == 403
        )
        rev_paper = client.post(
            f"/api/v1/school/question-papers/{paper_id}/review",
            headers=admin_hdr,
            json={"decision": "APPROVED", "review_note": "Balanced marks verified"},
        )
        assert rev_paper.status_code == 200
        assert rev_paper.json()["status"] == "APPROVED"


def test_assessments_marks_concurrency_overrides_study_mode_and_privacy(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Verify optimistic locking on marks, publish/override, study hints flag, and PII guard."""
    seed = _seed_two_schools_curriculum(pg_session_factory)
    gateway = _CapturingPhase6CGateway()
    app = create_app(
        pg_runtime_settings,
        session_factory=pg_session_factory,
        email_adapter=InMemoryTestEmailAdapter(app_env="test"),
        ai_gateway=gateway,
    )

    with TestClient(app) as client:
        admin_hdr = _login_headers(
            client,
            school_code=str(seed["school_a_code"]),
            identifier=str(seed["admin_a_email"]),
            password=str(seed["password"]),
            role="SCHOOL_ADMIN",
        )
        teacher_hdr = _login_headers(
            client,
            school_code=str(seed["school_a_code"]),
            identifier=str(seed["teacher_a_email"]),
            password=str(seed["password"]),
            role="TEACHER",
        )
        unassigned_hdr = _login_headers(
            client,
            school_code=str(seed["school_a_code"]),
            identifier=str(seed["teacher_unassigned_email"]),
            password=str(seed["password"]),
            role="TEACHER",
        )
        stu_a_hdr = _login_headers(
            client,
            school_code=str(seed["school_a_code"]),
            identifier=str(seed["student_sec_a_adm"]),
            password=str(seed["password"]),
            role="STUDENT",
        )
        parent_a_hdr = _login_headers(
            client,
            school_code=str(seed["school_a_code"]),
            identifier=str(seed["parent_a_email"]),
            password=str(seed["password"]),
            role="PARENT",
        )
        parent_b_hdr = _login_headers(
            client,
            school_code=str(seed["school_a_code"]),
            identifier=str(seed["parent_b_email"]),
            password=str(seed["password"]),
            role="PARENT",
        )

        setup = _setup_subject_and_chapter(
            client,
            admin_hdr=admin_hdr,
            teacher_hdr=teacher_hdr,
            section_id=seed["section_a_id"],  # type: ignore[arg-type]
            teacher_id=seed["teacher_a_id"],  # type: ignore[arg-type]
        )

        # Create Unit Test 2 assessment -> unassigned teacher blocked (403).
        assert (
            client.post(
                "/api/v1/teacher/assessments",
                headers=unassigned_hdr,
                json={
                    "section_id": str(seed["section_a_id"]),
                    "subject_id": setup["subject_id"],
                    "term_label": "Term 1",
                    "name": "Unauthorized Test",
                    "assessment_type": "UNIT_TEST",
                    "assessment_date": date.today().isoformat(),
                    "max_marks": 25,
                    "pass_marks": 9,
                },
            ).status_code
            == 403
        )

        ass_res = client.post(
            "/api/v1/teacher/assessments",
            headers=teacher_hdr,
            json={
                "section_id": str(seed["section_a_id"]),
                "subject_id": setup["subject_id"],
                "term_label": "Term 1",
                "name": "Unit Test 2",
                "assessment_type": "UNIT_TEST",
                "assessment_date": date.today().isoformat(),
                "max_marks": 25,
                "pass_marks": 10,
            },
        )
        assert ass_res.status_code == 201, ass_res.text
        assessment_id = ass_res.json()["id"]

        # Duplicate assessment name cleanly returns 409.
        assert (
            client.post(
                "/api/v1/teacher/assessments",
                headers=teacher_hdr,
                json={
                    "section_id": str(seed["section_a_id"]),
                    "subject_id": setup["subject_id"],
                    "term_label": "Term 1",
                    "name": "Unit Test 2",
                    "assessment_type": "UNIT_TEST",
                    "assessment_date": date.today().isoformat(),
                    "max_marks": 25,
                    "pass_marks": 10,
                },
            ).status_code
            == 409
        )

        # Roster exposes student name/admission/roll without contact email/phone.
        roster_res = client.get(
            f"/api/v1/teacher/assessments/{assessment_id}/marks",
            headers=teacher_hdr,
        )
        assert roster_res.status_code == 200
        assert "email" not in roster_res.text
        assert "phone" not in roster_res.text
        assert roster_res.json()["roster"][0]["result_band"] == "NOT_ENTERED"

        # Marks exceeding max_marks fail cleanly (400).
        bad_marks = client.put(
            f"/api/v1/teacher/assessments/{assessment_id}/marks",
            headers=teacher_hdr,
            json={
                "expected_version": 1,
                "entries": [
                    {
                        "student_id": str(seed["student_sec_a_id"]),
                        "marks_obtained": 30,
                        "is_absent": False,
                    }
                ],
            },
        )
        assert bad_marks.status_code == 400
        assert bad_marks.json()["error"]["code"] == "MARKS_OUT_OF_RANGE"

        # Concurrent optimistic-lock saves with Barrier(2) must produce strictly [200, 409].
        barrier = Barrier(2)

        def _concurrent_mark_save(score: float) -> int:
            with TestClient(app) as local_client:
                barrier.wait()
                return local_client.put(
                    f"/api/v1/teacher/assessments/{assessment_id}/marks",
                    headers=teacher_hdr,
                    json={
                        "expected_version": 1,
                        "entries": [
                            {
                                "student_id": str(seed["student_sec_a_id"]),
                                "marks_obtained": score,
                                "is_absent": False,
                                "remarks": "Needs diagram revision",
                            }
                        ],
                    },
                ).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            race_statuses = sorted(pool.map(_concurrent_mark_save, [8.0, 21.0]))
        assert race_statuses == [200, 409]

        # DRAFT marks must remain invisible to Student and Parent!
        pre_stu_res = client.get("/api/v1/student/results", headers=stu_a_hdr)
        assert pre_stu_res.status_code == 200
        assert pre_stu_res.json()["terms"] == []
        pre_par_rc = client.get(
            f"/api/v1/parent/children/{seed['student_sec_a_id']}/report-card",
            headers=parent_a_hdr,
        )
        assert pre_par_rc.status_code == 200
        assert pre_par_rc.json()["terms"] == []

        # Teacher updates marks using latest version=2 to 8 (NEEDS_PRACTICE) and publishes.
        upd_marks = client.put(
            f"/api/v1/teacher/assessments/{assessment_id}/marks",
            headers=teacher_hdr,
            json={
                "expected_version": 2,
                "entries": [
                    {
                        "student_id": str(seed["student_sec_a_id"]),
                        "marks_obtained": 8,
                        "is_absent": False,
                        "remarks": "Practice numerical formulas",
                    }
                ],
            },
        )
        assert upd_marks.status_code == 200
        assert upd_marks.json()["assessment"]["version"] == 3

        assert (
            client.post(
                f"/api/v1/teacher/assessments/{assessment_id}/publish",
                headers=teacher_hdr,
            ).status_code
            == 200
        )

        # Published assessment blocks normal teacher edits (403 ASSESSMENT_LOCKED).
        assert (
            client.put(
                f"/api/v1/teacher/assessments/{assessment_id}/marks",
                headers=teacher_hdr,
                json={
                    "expected_version": 4,
                    "entries": [
                        {
                            "student_id": str(seed["student_sec_a_id"]),
                            "marks_obtained": 20,
                            "is_absent": False,
                        }
                    ],
                },
            ).status_code
            == 403
        )

        # Teacher adds "How You Can Help at Home" tip and School Admin locks term.
        tip_res = client.put(
            "/api/v1/teacher/report-card-notes",
            headers=teacher_hdr,
            json={
                "academic_year_id": setup["academic_year_id"],
                "student_id": str(seed["student_sec_a_id"]),
                "term_label": "Term 1",
                "help_at_home_tip": "Revise 2 force examples together after dinner.",
                "strength_label": "Consistent class focus",
            },
        )
        assert tip_res.status_code == 200

        lock_res = client.post(
            "/api/v1/school/report-cards/term-lock",
            headers=admin_hdr,
            json={"section_id": str(seed["section_a_id"]), "term_label": "Term 1"},
        )
        assert lock_res.status_code == 200
        assert lock_res.json()["locked_count"] == 1

        # School Admin overrides locked mark with reason (written to AuditLog).
        ovr_res = client.post(
            f"/api/v1/school/assessments/{assessment_id}/override-marks",
            headers=admin_hdr,
            json={
                "expected_version": 5,
                "reason": "Recounted bonus question mark on answer sheet",
                "entries": [
                    {
                        "student_id": str(seed["student_sec_a_id"]),
                        "marks_obtained": 9,
                        "is_absent": False,
                        "remarks": "Recount verified",
                    }
                ],
            },
        )
        assert ovr_res.status_code == 200, ovr_res.text

        # Student sees own published results + Next Focus approved resources; zero peer ranks.
        stu_results = client.get("/api/v1/student/results", headers=stu_a_hdr)
        assert stu_results.status_code == 200
        s_body = stu_results.json()
        assert len(s_body["terms"]) == 1
        assert float(s_body["terms"][0]["total_obtained"]) == 9.0
        assert s_body["terms"][0]["items"][0]["performance_band"] == "NEEDS_PRACTICE"
        assert len(s_body["next_focus_resources"]) == 1
        assert "rank" not in stu_results.text.lower()

        # Parent A sees Report Card + home tip; unlinked Parent B gets 404.
        par_rc = client.get(
            f"/api/v1/parent/children/{seed['student_sec_a_id']}/report-card",
            headers=parent_a_hdr,
        )
        assert par_rc.status_code == 200
        assert (
            par_rc.json()["terms"][0]["note"]["help_at_home_tip"]
            == "Revise 2 force examples together after dinner."
        )
        assert (
            client.get(
                f"/api/v1/parent/children/{seed['student_sec_a_id']}/report-card",
                headers=parent_b_hdr,
            ).status_code
            == 404
        )

        # Study Mode AI hint MUST be blocked while ai_study_hints_enabled=False (403).
        disabled_hint = client.post(
            "/api/v1/student/study-mode/hint",
            headers=stu_a_hdr,
            json={
                "subject_id": setup["subject_id"],
                "task_title": "Force numerical worksheet",
            },
        )
        assert disabled_hint.status_code == 403
        assert disabled_hint.json()["error"]["code"] == "AI_STUDY_HINTS_DISABLED"

        # School Admin enables Study Hints flag.
        enable_res = client.put(
            "/api/v1/school/settings/study-hints",
            headers=admin_hdr,
            json={"ai_study_hints_enabled": True},
        )
        assert enable_res.status_code == 200
        assert enable_res.json()["ai_study_hints_enabled"] is True

        # Fetch student card code + name to confirm PII scrubber strips all student identifiers.
        with pg_session_factory() as db:
            stu_user = db.get(User, seed["student_sec_a_id"])
            stu_prof = db.execute(
                select(StudentProfile).where(
                    StudentProfile.user_id == seed["student_sec_a_id"]
                )
            ).scalar_one()
            assert stu_user is not None
            stu_name = stu_user.full_name
            stu_card = stu_prof.student_card_code

        hint_res = client.post(
            "/api/v1/student/study-mode/hint",
            headers=stu_a_hdr,
            json={
                "subject_id": setup["subject_id"],
                "chapter_title": "Force and Pressure",
                "task_title": (
                    f"{stu_name} ({seed['student_sec_a_adm']}, {stu_card}) "
                    "email aarav.hint@example.org phone +919876543210 solve Q3 pressure"
                ),
            },
        )
        assert hint_res.status_code == 200, hint_res.text
        assert "disclaimer" in hint_res.json()
        captured_study = gateway.study_inputs[-1].sanitized_task_title
        assert stu_name not in captured_study
        assert str(seed["student_sec_a_adm"]) not in captured_study
        assert stu_card not in captured_study
        assert "aarav.hint@example.org" not in captured_study
        assert "9876543210" not in captured_study

        # Confirm AIGenerationLog recorded STUDY_HINT with scrubbed PII count and zero raw PII.
        with pg_session_factory() as db:
            study_log = db.execute(
                select(AIGenerationLog)
                .where(
                    AIGenerationLog.school_id == seed["school_a_id"],
                    AIGenerationLog.task_type == "STUDY_HINT",
                )
                .order_by(AIGenerationLog.created_at.desc())
                .limit(1)
            ).scalar_one()
            assert study_log.pii_stripped_fields >= 4

            override_audits = list(
                db.execute(
                    select(AuditLog).where(
                        AuditLog.school_id == seed["school_a_id"],
                        AuditLog.action == "MARKS_OVERRIDDEN",
                    )
                ).scalars()
            )
            assert len(override_audits) == 1

        # Platform audit log must NEVER leak marks, question bank, or student personal data.
        super_admin = _get_or_create_test_super_admin(pg_session_factory)
        if super_admin.role != UserRole.SUPER_ADMIN:
            raise AssertionError("Expected SUPER_ADMIN actor.")
        sa_token, _ = create_access_token(user=super_admin, app_settings=pg_runtime_settings)
        plat_audits = client.get(
            f"/api/v1/platform/audit-logs?school_id={seed['school_a_id']}&limit=100",
            headers={"Authorization": f"Bearer {sa_token}"},
        )
        assert plat_audits.status_code == 200
        plat_entities = {item["entity_type"] for item in plat_audits.json()["items"]}
        assert plat_entities.isdisjoint(
            {
                "question_bank_item",
                "quiz",
                "quiz_attempt",
                "question_paper",
                "assessment",
                "student_mark",
                "report_card_note",
            }
        )
        assert stu_name not in plat_audits.text
        assert "Recounted bonus question mark" not in plat_audits.text

        # Revoking parent DATA_PROCESSING consent cuts off Study Mode + Results immediately.
        assert (
            client.post(
                f"/api/v1/parent/children/{seed['student_sec_a_id']}/consents",
                headers=parent_a_hdr,
                json={
                    "consent_type": "DATA_PROCESSING",
                    "status": ConsentStatus.REVOKED.value,
                    "consent_version": "v1",
                    "notes": "Paused online quizzes & results",
                },
            ).status_code
            == 201
        )
        revoked_results = client.get("/api/v1/student/results", headers=stu_a_hdr)
        assert revoked_results.status_code == 401
        assert revoked_results.json()["error"]["code"] == "TOKEN_REVOKED"
        relogin = client.post(
            "/api/v1/auth/login",
            headers={"X-Client-Platform": "mobile"},
            json={
                "school_code": str(seed["school_a_code"]),
                "admission_number": str(seed["student_sec_a_adm"]),
                "password": str(seed["password"]),
            },
        )
        assert relogin.status_code == 403
        assert relogin.json()["error"]["code"] == "CONSENT_REQUIRED"
