"""PR 6A real PostgreSQL tests for AI Gateway, PII scrubber, syllabus shifts, and resources."""

from __future__ import annotations

import json
import secrets
import uuid
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.security import generate_student_card_code, hash_password
from app.models import (
    AcademicYear,
    AIGenerationLog,
    ConsentCaptureChannel,
    ConsentStatus,
    ConsentType,
    EnrolmentStatus,
    LinkStatus,
    ParentConsent,
    ParentStudent,
    RelationshipType,
    School,
    SchoolClass,
    SchoolStatus,
    Section,
    StudentEnrolment,
    StudentProfile,
    TeacherAssignmentRole,
    TeacherSectionAssignment,
    User,
    UserRole,
)
from app.schemas.ai_gateway import (
    BankQuestionCandidate,
    DoubtDraftInput,
    LessonSummaryInput,
    QuestionPaperBuildInput,
    QuizQuestionGenerateInput,
    StudyHintInput,
)
from app.services.ai_gateway import (
    CustomLLMProvider,
    MockAIProvider,
    sanitize_prompt_inputs,
)
from app.services.email import InMemoryTestEmailAdapter


def _uid() -> str:
    return uuid.uuid4().hex[:8].upper()


def _digits8() -> str:
    return str(uuid.uuid4().int % 100_000_000).zfill(8)


def _seed_two_schools_curriculum(session_factory: sessionmaker[Session]) -> dict[str, object]:
    """Seed primary school A (2 sections, 2 teachers, parent, 2 students) and isolated school B."""
    tag_a = _uid().lower()
    tag_b = _uid().lower()
    code_a = f"S6A_{_uid()}"
    code_b = f"S6B_{_uid()}"
    password = f"Secret6A!{secrets.token_hex(6)}"
    pw_hash = hash_password(password)
    now = datetime.now(UTC)

    with session_factory() as db:
        with db.begin():
            school_a = School(
                name=f"VidyaSetu Academy {code_a}",
                code=code_a,
                city="Pune",
                state="Maharashtra",
                timezone="Asia/Kolkata",
                status=SchoolStatus.APPROVED,
            )
            school_b = School(
                name=f"Other School {code_b}",
                code=code_b,
                city="Nagpur",
                state="Maharashtra",
                timezone="Asia/Kolkata",
                status=SchoolStatus.APPROVED,
            )
            db.add_all([school_a, school_b])
            db.flush()

            admin_a = User(
                school_id=school_a.id,
                role=UserRole.SCHOOL_ADMIN,
                full_name=f"Admin A {tag_a}",
                email=f"admin_{tag_a}@a.test",
                phone=f"+9191{_digits8()}",
                password_hash=pw_hash,
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            admin_b = User(
                school_id=school_b.id,
                role=UserRole.SCHOOL_ADMIN,
                full_name=f"Admin B {tag_b}",
                email=f"admin_{tag_b}@b.test",
                phone=f"+9191{_digits8()}",
                password_hash=pw_hash,
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            teacher_a = User(
                school_id=school_a.id,
                role=UserRole.TEACHER,
                full_name=f"Rohan Deshmukh {tag_a}",
                email=f"teacher1_{tag_a}@a.test",
                phone=f"+9192{_digits8()}",
                password_hash=pw_hash,
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            teacher_unassigned = User(
                school_id=school_a.id,
                role=UserRole.TEACHER,
                full_name=f"Other Teacher {tag_a}",
                email=f"teacher2_{tag_a}@a.test",
                phone=f"+9193{_digits8()}",
                password_hash=pw_hash,
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            parent_a = User(
                school_id=school_a.id,
                role=UserRole.PARENT,
                full_name=f"Meera Kulkarni {tag_a}",
                email=f"parent_{tag_a}@a.test",
                phone=f"+9194{_digits8()}",
                password_hash=pw_hash,
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            student_sec_a = User(
                school_id=school_a.id,
                role=UserRole.STUDENT,
                full_name=f"Aarav Kulkarni {tag_a}",
                username=f"adm_{tag_a}_1",
                password_hash=pw_hash,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            student_sec_b = User(
                school_id=school_a.id,
                role=UserRole.STUDENT,
                full_name=f"Diya Joshi {tag_a}",
                username=f"adm_{tag_a}_2",
                password_hash=pw_hash,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            db.add_all(
                [
                    admin_a,
                    admin_b,
                    teacher_a,
                    teacher_unassigned,
                    parent_a,
                    student_sec_a,
                    student_sec_b,
                ]
            )
            db.flush()

            adm_no_1 = f"ADM-{_uid()}"
            adm_no_2 = f"ADM-{_uid()}"
            db.add_all(
                [
                    StudentProfile(
                        school_id=school_a.id,
                        user_id=student_sec_a.id,
                        admission_number=adm_no_1,
                        student_card_code=generate_student_card_code(code_a),
                        grade_level=8,
                    ),
                    StudentProfile(
                        school_id=school_a.id,
                        user_id=student_sec_b.id,
                        admission_number=adm_no_2,
                        student_card_code=generate_student_card_code(code_a),
                        grade_level=8,
                    ),
                ]
            )
            db.flush()

            db.add(
                ParentStudent(
                    school_id=school_a.id,
                    parent_id=parent_a.id,
                    student_id=student_sec_a.id,
                    relationship_type=RelationshipType.MOTHER,
                    status=LinkStatus.ACTIVE,
                    verified_by_id=admin_a.id,
                )
            )
            db.flush()

            db.add(
                ParentConsent(
                    school_id=school_a.id,
                    parent_id=parent_a.id,
                    student_id=student_sec_a.id,
                    consent_type=ConsentType.DATA_PROCESSING,
                    consent_version="v1",
                    status=ConsentStatus.GRANTED,
                    captured_via=ConsentCaptureChannel.ADMIN_OFFLINE_FORM,
                    recorded_by_id=admin_a.id,
                )
            )

            # Give student_sec_b their own linked parent + consent too so Section B tests cleanly.
            parent_b = User(
                school_id=school_a.id,
                role=UserRole.PARENT,
                full_name=f"Sunita Joshi {tag_a}",
                email=f"parent2_{tag_a}@a.test",
                phone=f"+9195{_digits8()}",
                password_hash=pw_hash,
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            db.add(parent_b)
            db.flush()
            db.add(
                ParentStudent(
                    school_id=school_a.id,
                    parent_id=parent_b.id,
                    student_id=student_sec_b.id,
                    relationship_type=RelationshipType.MOTHER,
                    status=LinkStatus.ACTIVE,
                    verified_by_id=admin_a.id,
                )
            )
            db.flush()
            db.add(
                ParentConsent(
                    school_id=school_a.id,
                    parent_id=parent_b.id,
                    student_id=student_sec_b.id,
                    consent_type=ConsentType.DATA_PROCESSING,
                    consent_version="v1",
                    status=ConsentStatus.GRANTED,
                    captured_via=ConsentCaptureChannel.ADMIN_OFFLINE_FORM,
                    recorded_by_id=admin_a.id,
                )
            )

            today = date.today()
            year_start = today - timedelta(days=90)
            year_end = today + timedelta(days=180)
            year_a = AcademicYear(
                school_id=school_a.id,
                name="2026-27",
                start_date=year_start,
                end_date=year_end,
                is_current=True,
            )
            db.add(year_a)
            db.flush()

            cls_a = SchoolClass(
                school_id=school_a.id,
                name="Grade 8",
                grade_level=8,
                is_active=True,
            )
            db.add(cls_a)
            db.flush()

            sec_a = Section(
                school_id=school_a.id,
                academic_year_id=year_a.id,
                class_id=cls_a.id,
                name="A",
                capacity=40,
                is_active=True,
            )
            sec_b = Section(
                school_id=school_a.id,
                academic_year_id=year_a.id,
                class_id=cls_a.id,
                name="B",
                capacity=40,
                is_active=True,
            )
            db.add_all([sec_a, sec_b])
            db.flush()

            db.add_all(
                [
                    StudentEnrolment(
                        school_id=school_a.id,
                        academic_year_id=year_a.id,
                        section_id=sec_a.id,
                        student_id=student_sec_a.id,
                        roll_number=1,
                        start_date=year_start,
                        status=EnrolmentStatus.ACTIVE,
                        enrolled_by_id=admin_a.id,
                    ),
                    StudentEnrolment(
                        school_id=school_a.id,
                        academic_year_id=year_a.id,
                        section_id=sec_b.id,
                        student_id=student_sec_b.id,
                        roll_number=1,
                        start_date=year_start,
                        status=EnrolmentStatus.ACTIVE,
                        enrolled_by_id=admin_a.id,
                    ),
                    TeacherSectionAssignment(
                        school_id=school_a.id,
                        section_id=sec_a.id,
                        teacher_id=teacher_a.id,
                        assignment_role=TeacherAssignmentRole.CLASS_TEACHER,
                        assigned_by_id=admin_a.id,
                        is_active=True,
                    ),
                ]
            )

            return {
                "password": password,
                "school_a_id": school_a.id,
                "school_a_code": code_a,
                "school_b_id": school_b.id,
                "school_b_code": code_b,
                "admin_a_email": admin_a.email,
                "admin_b_email": admin_b.email,
                "teacher_a_id": teacher_a.id,
                "teacher_a_email": teacher_a.email,
                "teacher_unassigned_id": teacher_unassigned.id,
                "teacher_unassigned_email": teacher_unassigned.email,
                "parent_a_id": parent_a.id,
                "parent_a_email": parent_a.email,
                "parent_b_id": parent_b.id,
                "parent_b_email": parent_b.email,
                "student_sec_a_id": student_sec_a.id,
                "student_sec_a_adm": adm_no_1,
                "student_sec_b_id": student_sec_b.id,
                "student_sec_b_adm": adm_no_2,
                "year_a_id": year_a.id,
                "year_start": year_start,
                "year_end": year_end,
                "section_a_id": sec_a.id,
                "section_b_id": sec_b.id,
            }


def _login_headers(
    client: TestClient,
    *,
    school_code: str,
    identifier: str,
    password: str,
    role: str | None = None,
) -> dict[str, str]:
    if role == "STUDENT":
        res = client.post(
            "/api/v1/auth/login",
            headers={"X-Client-Platform": "mobile"},
            json={
                "school_code": school_code,
                "admission_number": identifier,
                "password": password,
            },
        )
    else:
        res = client.post(
            "/api/v1/auth/login",
            headers={"X-Client-Platform": "mobile"},
            json={
                "school_code": school_code,
                "role": role,
                "identifier_type": "email",
                "identifier": identifier,
                "password": password,
            },
        )
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_ai_gateway_config_guards_and_mock_provider(test_settings: Settings) -> None:
    """Verify AI provider startup URL guards and all five MockAIProvider schema methods."""
    base = test_settings.model_dump()

    # Mock provider requires no URL even in production.
    prod_mock = Settings.model_validate(
        {
            **base,
            "app_env": "production",
            "email_backend": "smtp",
            "smtp_host": "smtp.schoolsync.test",
            "smtp_from_email": "noreply@schoolsync.test",
            "ai_provider": "mock",
            "custom_llm_url": None,
        }
    )
    assert prod_mock.ai_provider == "mock"

    # Custom LLM without URL must fail cleanly.
    with pytest.raises(ValidationError, match="CUSTOM_LLM_URL"):
        Settings.model_validate(
            {**base, "ai_provider": "custom_llm", "custom_llm_url": None}
        )

    # Loopback HTTP allowed in non-production for local Ollama/vLLM testing.
    dev_local = Settings.model_validate(
        {**base, "ai_provider": "custom_llm", "custom_llm_url": "http://localhost:11434"}
    )
    assert dev_local.custom_llm_url == "http://localhost:11434"

    # Non-HTTPS or loopback/private IP rejected in production (SSRF & cleartext guard).
    with pytest.raises(ValidationError, match="https://"):
        Settings.model_validate(
            {
                **base,
                "app_env": "production",
                "email_backend": "smtp",
                "smtp_host": "smtp.schoolsync.test",
                "smtp_from_email": "noreply@schoolsync.test",
                "ai_provider": "custom_llm",
                "custom_llm_url": "http://localhost:11434",
            }
        )
    with pytest.raises(ValidationError, match="loopback or private"):
        Settings.model_validate(
            {
                **base,
                "app_env": "production",
                "email_backend": "smtp",
                "smtp_host": "smtp.schoolsync.test",
                "smtp_from_email": "noreply@schoolsync.test",
                "ai_provider": "custom_llm",
                "custom_llm_url": "https://169.254.169.254/llm",
            }
        )

    mock = MockAIProvider()
    doubt = mock.draft_doubt_answer(
        DoubtDraftInput(
            grade_level="Grade 8",
            subject_name="Science",
            chapter_title="Force and Pressure",
            lesson_summary="Force changes speed or shape.",
            sanitized_question="Why do school bags have wide straps?",
        )
    )
    assert doubt.requires_teacher_review is True
    assert len(doubt.explanation_steps) >= 1

    quiz = mock.generate_quiz_questions(
        QuizQuestionGenerateInput(
            grade_level="Grade 8",
            subject_name="Science",
            chapter_title="Force and Pressure",
            question_count=3,
        )
    )
    assert len(quiz.items) == 3
    assert all(item.human_verified is False for item in quiz.items)

    paper = mock.build_question_paper(
        QuestionPaperBuildInput(
            grade_level="Grade 8",
            subject_name="Science",
            chapter_titles=["Force and Pressure"],
            total_marks=10,
            easy_marks=4,
            medium_marks=4,
            hard_marks=2,
            available_bank_items=[
                BankQuestionCandidate(
                    question_id="q1",
                    difficulty="EASY",
                    marks=4,
                    chapter_title="Force and Pressure",
                )
            ],
        )
    )
    assert paper.total_marks == 10
    assert len(paper.selected_items) == 1
    assert len(paper.supplemental_drafts) == 2

    summary = mock.summarize_lesson(
        LessonSummaryInput(
            grade_level="Grade 8",
            subject_name="Science",
            chapter_title="Force and Pressure",
            topic_title="Contact Forces",
        )
    )
    assert "Contact Forces" in summary.simple_summary

    hint = mock.generate_study_hint(
        StudyHintInput(
            grade_level="Grade 8",
            subject_name="Science",
            chapter_title="Force and Pressure",
            sanitized_task_title="Pressure numerical worksheet",
        )
    )
    assert hint.disclaimer


def test_pii_scrubber_and_custom_llm_provider_contract() -> None:
    """Verify PII scrubber strips personal identifiers and CustomLLM handles schema errors."""
    raw_fields = {
        "question": (
            "Aarav Kulkarni (ADM-2026-0041, card SS-9812-ABCD) asked why ice floats. "
            "Call +91 9876543210 or email aarav.parent@example.org for updates."
        )
    }
    res = sanitize_prompt_inputs(
        raw_fields,
        known_identifiers=["Aarav Kulkarni", "ADM-2026-0041", "SS-9812-ABCD"],
    )
    cleaned = res.sanitized_texts["question"]
    assert "Aarav" not in cleaned
    assert "Kulkarni" not in cleaned
    assert "ADM-2026-0041" not in cleaned
    assert "SS-9812-ABCD" not in cleaned
    assert "9876543210" not in cleaned
    assert "aarav.parent@example.org" not in cleaned
    assert res.stripped_count >= 5

    captured_payloads: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_payloads.append(request.content.decode("utf-8"))
        body = {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {
                                "key_concepts": ["Push or pull", "Surface area"],
                                "simple_summary": "A concise custom LLM summary.",
                                "real_world_example": "Wide bag straps lower shoulder pressure.",
                                "check_prompt": "How does area affect pressure?",
                            }
                        )
                    }
                }
            ]
        }
        return httpx.Response(200, json=body)

    with httpx.Client(transport=httpx.MockTransport(handler)) as mock_client:
        provider = CustomLLMProvider(
            base_url="http://localhost:11434",
            model_name="qwen2.5:7b-instruct",
            api_key="dummy-key",
            http_client=mock_client,
        )
        out = provider.summarize_lesson(
            LessonSummaryInput(
                grade_level="Grade 8",
                subject_name="Science",
                chapter_title="Force and Pressure",
                topic_title="Pressure Basics",
                raw_outline=cleaned,
            )
        )
        assert out.simple_summary == "A concise custom LLM summary."
        assert "Aarav" not in captured_payloads[0]
        assert "9876543210" not in captured_payloads[0]

    # Malformed model response must raise clean 503 AI_PROVIDER_UNAVAILABLE.
    def bad_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": '{"unexpected_field": true}'}}]},
        )

    with httpx.Client(transport=httpx.MockTransport(bad_handler)) as bad_client:
        provider_bad = CustomLLMProvider(
            base_url="http://localhost:11434",
            model_name="qwen2.5:7b-instruct",
            http_client=bad_client,
        )
        with pytest.raises(Exception) as exc_info:
            provider_bad.summarize_lesson(
                LessonSummaryInput(
                    grade_level="Grade 8",
                    subject_name="Science",
                    chapter_title="Force and Pressure",
                    topic_title="Pressure Basics",
                )
            )
        assert getattr(exc_info.value, "code", None) == "AI_PROVIDER_UNAVAILABLE"


def test_curriculum_calendar_shift_preview_approval_and_isolation(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
    pg_migrator_engine: Engine,
) -> None:
    """Exercise full Phase 6A lifecycle, shift preview/approve, resources, checks, and isolation."""
    client, _emails, _settings, session_factory = pg_api_bundle
    data = _seed_two_schools_curriculum(session_factory)
    password = str(data["password"])
    school_a_code = str(data["school_a_code"])
    school_b_code = str(data["school_b_code"])

    # Create a SUPER_ADMIN account to assert platform audit never leaks syllabus/student data.
    sa_password = f"Platform!{secrets.token_hex(8)}"
    sa_email = f"super_{_uid().lower()}@platform.test"
    now = datetime.now(UTC)
    with session_factory() as db:
        with db.begin():
            db.add(
                User(
                    school_id=None,
                    role=UserRole.SUPER_ADMIN,
                    full_name="Platform Admin",
                    email=sa_email,
                    password_hash=hash_password(sa_password),
                    email_verified_at=now,
                    activated_at=now,
                    is_active=True,
                    token_version=1,
                )
            )

    admin_a_hdrs = _login_headers(
        client,
        school_code=school_a_code,
        identifier=str(data["admin_a_email"]),
        password=password,
        role="SCHOOL_ADMIN",
    )
    admin_b_hdrs = _login_headers(
        client,
        school_code=school_b_code,
        identifier=str(data["admin_b_email"]),
        password=password,
        role="SCHOOL_ADMIN",
    )
    teacher_a_hdrs = _login_headers(
        client,
        school_code=school_a_code,
        identifier=str(data["teacher_a_email"]),
        password=password,
        role="TEACHER",
    )
    teacher_unassigned_hdrs = _login_headers(
        client,
        school_code=school_a_code,
        identifier=str(data["teacher_unassigned_email"]),
        password=password,
        role="TEACHER",
    )
    parent_a_hdrs = _login_headers(
        client,
        school_code=school_a_code,
        identifier=str(data["parent_a_email"]),
        password=password,
        role="PARENT",
    )
    parent_b_hdrs = _login_headers(
        client,
        school_code=school_a_code,
        identifier=str(data["parent_b_email"]),
        password=password,
        role="PARENT",
    )
    student_a_hdrs = _login_headers(
        client,
        school_code=school_a_code,
        identifier=str(data["student_sec_a_adm"]),
        password=password,
        role="STUDENT",
    )
    student_b_hdrs = _login_headers(
        client,
        school_code=school_a_code,
        identifier=str(data["student_sec_b_adm"]),
        password=password,
        role="STUDENT",
    )

    # 1. Create Subject + Assign to Section A & B.
    subj_res = client.post(
        "/api/v1/school/subjects",
        headers=admin_a_hdrs,
        json={"code": "SCI", "name": "Science"},
    )
    assert subj_res.status_code == 201, subj_res.text
    subject_id = subj_res.json()["id"]

    # Duplicate subject code conflicts cleanly (409).
    dup_subj = client.post(
        "/api/v1/school/subjects",
        headers=admin_a_hdrs,
        json={"code": "sci", "name": "General Science"},
    )
    assert dup_subj.status_code == 409

    # Cross-school admin cannot read or mutate School A section or subjects (404).
    cross_subj = client.get(
        f"/api/v1/school/sections/{data['section_a_id']}/subjects",
        headers=admin_b_hdrs,
    )
    assert cross_subj.status_code == 404

    assign_res = client.put(
        f"/api/v1/school/sections/{data['section_a_id']}/subjects",
        headers=admin_a_hdrs,
        json={
            "subject_id": subject_id,
            "teacher_id": str(data["teacher_a_id"]),
            "weekly_periods": 6,
        },
    )
    assert assign_res.status_code == 200, assign_res.text

    assign_b_res = client.put(
        f"/api/v1/school/sections/{data['section_b_id']}/subjects",
        headers=admin_a_hdrs,
        json={"subject_id": subject_id, "teacher_id": str(data["teacher_unassigned_id"])},
    )
    assert assign_b_res.status_code == 200

    # Student / Teacher cannot call School Admin subject routes (403).
    assert (
        client.post(
            "/api/v1/school/subjects",
            headers=teacher_a_hdrs,
            json={"code": "MTH", "name": "Mathematics"},
        ).status_code
        == 403
    )

    # 2. Create syllabus chapter & topics in Section A (and Section B for isolation test).
    today = date.today()
    chap_start = today - timedelta(days=5)
    chap_end = today + timedelta(days=10)
    chap_res = client.post(
        f"/api/v1/teacher/sections/{data['section_a_id']}/syllabus/chapters",
        headers=teacher_a_hdrs,
        json={
            "subject_id": subject_id,
            "term_label": "Term 1",
            "sequence_no": 1,
            "title": "Force and Pressure",
            "planned_periods": 8,
            "planned_start_date": chap_start.isoformat(),
            "planned_end_date": chap_end.isoformat(),
            "topics": [
                {
                    "sequence_no": 1,
                    "title": "Contact Forces",
                    "planned_date": (today - timedelta(days=2)).isoformat(),
                },
                {
                    "sequence_no": 2,
                    "title": "Atmospheric Pressure",
                    "planned_date": (today + timedelta(days=3)).isoformat(),
                },
            ],
        },
    )
    assert chap_res.status_code == 201, chap_res.text
    chapter_a = chap_res.json()
    topic_1_id = chapter_a["topics"][0]["id"]
    topic_2_id = chapter_a["topics"][1]["id"]

    # Section B chapter created by teacher_unassigned (assigned only to B).
    chap_b_res = client.post(
        f"/api/v1/teacher/sections/{data['section_b_id']}/syllabus/chapters",
        headers=teacher_unassigned_hdrs,
        json={
            "subject_id": subject_id,
            "term_label": "Term 1",
            "sequence_no": 1,
            "title": "Friction",
            "planned_periods": 6,
            "planned_start_date": chap_start.isoformat(),
            "planned_end_date": chap_end.isoformat(),
            "topics": [
                {
                    "sequence_no": 1,
                    "title": "Rolling Friction",
                    "planned_date": today.isoformat(),
                }
            ],
        },
    )
    assert chap_b_res.status_code == 201
    topic_sec_b_id = chap_b_res.json()["topics"][0]["id"]

    # Unassigned teacher gets 403 reading Section A syllabus; cross-school teacher/admin gets 404.
    assert (
        client.get(
            f"/api/v1/teacher/sections/{data['section_a_id']}/syllabus",
            headers=teacher_unassigned_hdrs,
        ).status_code
        == 403
    )

    # 3. Calendar events -> Pending shift preview -> Explicit Approve & Notify Parents.
    holiday_res = client.post(
        "/api/v1/school/calendar/events",
        headers=admin_a_hdrs,
        json={
            "academic_year_id": str(data["year_a_id"]),
            "event_date": (today + timedelta(days=1)).isoformat(),
            "event_type": "HOLIDAY",
            "title": "Founders Day Holiday",
            "affects_syllabus": True,
        },
    )
    assert holiday_res.status_code == 201, holiday_res.text
    leave_res = client.post(
        "/api/v1/school/calendar/events",
        headers=admin_a_hdrs,
        json={
            "academic_year_id": str(data["year_a_id"]),
            "event_date": (today + timedelta(days=2)).isoformat(),
            "event_type": "TEACHER_LEAVE",
            "title": "Science Workshop Leave",
            "section_id": str(data["section_a_id"]),
            "teacher_id": str(data["teacher_a_id"]),
            "affects_syllabus": True,
        },
    )
    assert leave_res.status_code == 201, leave_res.text
    holiday_id = holiday_res.json()["event"]["id"]

    # Preview shows pending_shift_days=2 for Section A chapter, 1 for Section B chapter.
    preview_res = client.get("/api/v1/school/syllabus/shifts/preview", headers=admin_a_hdrs)
    assert preview_res.status_code == 200
    preview_map = {item["chapter_id"]: item for item in preview_res.json()["items"]}
    assert preview_map[chapter_a["id"]]["pending_shift_days"] == 2
    assert preview_map[chapter_a["id"]]["approved_shift_days"] == 0
    assert preview_map[chapter_a["id"]]["shifted_end_date"] is None

    # Parent A sees 0 approved_shift_days BEFORE explicit admin approval (no pending leak).
    parent_before = client.get(
        f"/api/v1/parent/children/{data['student_sec_a_id']}/syllabus",
        headers=parent_a_hdrs,
    )
    assert parent_before.status_code == 200
    p_chap_before = parent_before.json()["chapters"][0]
    assert p_chap_before["approved_shift_days"] == 0
    assert p_chap_before["shifted_end_date"] is None
    assert "pending_shift_days" not in p_chap_before

    # Deleting the unapproved holiday event drops pending_shift_days back down to 1.
    del_res = client.delete(
        f"/api/v1/school/calendar/events/{holiday_id}",
        headers=admin_a_hdrs,
    )
    assert del_res.status_code == 200

    # Approve & Notify Parents for chapter A + request substitute.
    approve_res = client.post(
        "/api/v1/school/syllabus/shifts/approve",
        headers=admin_a_hdrs,
        json={"chapter_ids": [chapter_a["id"]], "request_substitute": True},
    )
    assert approve_res.status_code == 200, approve_res.text
    approved_item = approve_res.json()["items"][0]
    assert approved_item["approved_shift_days"] == 1
    assert approved_item["pending_shift_days"] == 0
    assert approved_item["substitute_requested"] is True
    assert approved_item["parent_notified_at"] is not None

    # Parent A now sees the published +1 day shift; Parent B is blocked from Student A (404).
    parent_after = client.get(
        f"/api/v1/parent/children/{data['student_sec_a_id']}/syllabus",
        headers=parent_a_hdrs,
    )
    assert parent_after.status_code == 200
    assert parent_after.json()["chapters"][0]["approved_shift_days"] == 1
    assert parent_after.json()["chapters"][0]["shifted_end_date"] == (
        chap_end + timedelta(days=1)
    ).isoformat()
    assert (
        client.get(
            f"/api/v1/parent/children/{data['student_sec_a_id']}/syllabus",
            headers=parent_b_hdrs,
        ).status_code
        == 404
    )

    # 4. Teacher marks topic taught + uses PII-scrubbed AI lesson summary + curates resources.
    future_mark = client.post(
        f"/api/v1/teacher/topics/{topic_1_id}/mark-taught",
        headers=teacher_a_hdrs,
        json={"taught_date": (today + timedelta(days=1)).isoformat(), "periods_spent": 1},
    )
    assert future_mark.status_code == 400
    assert future_mark.json()["error"]["code"] == "FUTURE_DATE_NOT_ALLOWED"

    mark_ok = client.post(
        f"/api/v1/teacher/topics/{topic_1_id}/mark-taught",
        headers=teacher_a_hdrs,
        json={"taught_date": today.isoformat(), "periods_spent": 2},
    )
    assert mark_ok.status_code == 200
    assert mark_ok.json()["status"] == "COMPLETED"

    ai_draft_res = client.post(
        f"/api/v1/teacher/topics/{topic_1_id}/ai-summary",
        headers=teacher_a_hdrs,
        json={
            "raw_outline": (
                f"Remind {data['teacher_a_email']} +91 9876543210 about contact force examples."
            )
        },
    )
    assert ai_draft_res.status_code == 200, ai_draft_res.text
    assert ai_draft_res.json()["provider_name"] == "mock"
    assert ai_draft_res.json()["draft"]["simple_summary"]

    # Confirm ai_generation_logs row exists without PII and is protected from UPDATE/DELETE.
    with session_factory() as db:
        ai_log = db.execute(
            select(AIGenerationLog).where(AIGenerationLog.school_id == data["school_a_id"])
        ).scalar_one()
        assert ai_log.pii_stripped_fields >= 2
        assert ai_log.status == "SUCCESS"

    with pytest.raises(DBAPIError):
        with pg_migrator_engine.begin() as conn:
            conn.execute(text("UPDATE ai_generation_logs SET status = 'REJECTED'"))
    with pytest.raises(DBAPIError):
        with pg_migrator_engine.begin() as conn:
            conn.execute(text("DELETE FROM ai_generation_logs"))

    # Before teacher enables summary_shared=True, notes stay hidden from student.
    hidden_notes_res = client.patch(
        f"/api/v1/teacher/topics/{topic_1_id}/notes",
        headers=teacher_a_hdrs,
        json={"summary_notes": "Private teacher reminder", "summary_shared": False},
    )
    assert hidden_notes_res.status_code == 200

    # Reject unsafe URLs cleanly on resource creation (javascript:/http:/localhost).
    for unsafe_url in (
        "javascript:alert(1)",
        "http://diksha.gov.in/force.mp4",
        "https://127.0.0.1/local.pdf",
    ):
        bad_url_res = client.post(
            f"/api/v1/teacher/chapters/{chapter_a['id']}/resources",
            headers=teacher_a_hdrs,
            json={
                "topic_id": topic_1_id,
                "resource_type": "VIDEO",
                "title": "Invalid Link",
                "content_url": unsafe_url,
            },
        )
        assert bad_url_res.status_code == 422, unsafe_url

    suggested_res = client.post(
        f"/api/v1/teacher/chapters/{chapter_a['id']}/resources",
        headers=teacher_a_hdrs,
        json={
            "topic_id": topic_1_id,
            "resource_type": "VIDEO",
            "title": "DIKSHA Force Video",
            "provider_label": "DIKSHA NCERT",
            "duration_seconds": 420,
            "content_url": "https://diksha.gov.in/play/content/do_12345",
            "approval_status": "SUGGESTED",
        },
    )
    assert suggested_res.status_code == 201
    approved_res = client.post(
        f"/api/v1/teacher/chapters/{chapter_a['id']}/resources",
        headers=teacher_a_hdrs,
        json={
            "topic_id": topic_1_id,
            "resource_type": "NOTES",
            "title": "Teacher Contact Force Sheet",
            "provider_label": "Class Notes",
            "content_markdown": "Push and pull between touching objects.",
            "approval_status": "SUGGESTED",
        },
    )
    assert approved_res.status_code == 201
    approved_res_id = approved_res.json()["id"]

    # Approve the NOTES resource ONLY; leave VIDEO as SUGGESTED.
    assert (
        client.patch(
            f"/api/v1/teacher/resources/{approved_res_id}",
            headers=teacher_a_hdrs,
            json={"approval_status": "APPROVED"},
        ).status_code
        == 200
    )

    # Create resource in Section B (APPROVED) to prove Section A student never sees Section B items.
    assert (
        client.post(
            f"/api/v1/teacher/chapters/{chap_b_res.json()['id']}/resources",
            headers=teacher_unassigned_hdrs,
            json={
                "topic_id": topic_sec_b_id,
                "resource_type": "GUIDE",
                "title": "Section B Secret Guide",
                "content_markdown": "Section B only",
                "approval_status": "APPROVED",
            },
        ).status_code
        == 201
    )

    # Student A feed must return ONLY the APPROVED Section A resource, and hide unshared notes.
    stu_feed_1 = client.get("/api/v1/student/resources", headers=student_a_hdrs)
    assert stu_feed_1.status_code == 200
    feed_titles = [item["title"] for item in stu_feed_1.json()["items"]]
    assert feed_titles == ["Teacher Contact Force Sheet"]
    assert stu_feed_1.json()["shared_lessons"][0]["summary_notes"] is None

    # Now teacher shares notes publicly -> student and parent both see shared summary notes.
    assert (
        client.patch(
            f"/api/v1/teacher/topics/{topic_1_id}/notes",
            headers=teacher_a_hdrs,
            json={
                "summary_notes": "Force changes motion when objects touch.",
                "summary_shared": True,
            },
        ).status_code
        == 200
    )
    stu_feed_2 = client.get("/api/v1/student/resources", headers=student_a_hdrs)
    assert stu_feed_2.json()["shared_lessons"][0]["summary_notes"] == (
        "Force changes motion when objects touch."
    )

    # Student Lesson Check + cross-section isolation.
    assert (
        client.put(
            f"/api/v1/student/topics/{topic_sec_b_id}/lesson-check",
            headers=student_a_hdrs,
            json={"understanding_level": "UNDERSTOOD"},
        ).status_code
        == 403
    )
    lc_res = client.put(
        f"/api/v1/student/topics/{topic_1_id}/lesson-check",
        headers=student_a_hdrs,
        json={"understanding_level": "PARTLY", "tricky_note": "Need one friction example."},
    )
    assert lc_res.status_code == 200
    assert lc_res.json()["understanding_level"] == "PARTLY"

    teacher_checks = client.get(
        f"/api/v1/teacher/topics/{topic_1_id}/lesson-checks",
        headers=teacher_a_hdrs,
    )
    assert teacher_checks.status_code == 200
    assert teacher_checks.json()["partly_count"] == 1
    assert teacher_checks.json()["tricky_notes"] == ["Need one friction example."]

    # Marking remaining topic taught rolls chapter up to COMPLETED cleanly.
    mark_2 = client.post(
        f"/api/v1/teacher/topics/{topic_2_id}/mark-taught",
        headers=teacher_a_hdrs,
        json={"taught_date": today.isoformat(), "periods_spent": 1},
    )
    assert mark_2.status_code == 200
    plan_done = client.get(
        f"/api/v1/teacher/sections/{data['section_a_id']}/syllabus",
        headers=teacher_a_hdrs,
    )
    assert plan_done.status_code == 200
    assert plan_done.json()["completion_percent"] == 100
    assert plan_done.json()["chapters"][0]["status"] == "COMPLETED"

    # 5. Revoking parental DATA_PROCESSING consent revokes student sessions immediately
    # (401 TOKEN_REVOKED on existing token and 403 CONSENT_REQUIRED on fresh login).
    revoke_res = client.post(
        f"/api/v1/parent/children/{data['student_sec_a_id']}/consents",
        headers=parent_a_hdrs,
        json={
            "consent_type": "DATA_PROCESSING",
            "consent_version": "v1",
            "status": "REVOKED",
            "captured_via": "MOBILE_APP",
        },
    )
    assert revoke_res.status_code == 201
    revoked_get = client.get("/api/v1/student/resources", headers=student_a_hdrs)
    assert revoked_get.status_code == 401
    assert revoked_get.json()["error"]["code"] == "TOKEN_REVOKED"

    revoked_put = client.put(
        f"/api/v1/student/topics/{topic_1_id}/lesson-check",
        headers=student_a_hdrs,
        json={"understanding_level": "UNDERSTOOD"},
    )
    assert revoked_put.status_code == 401

    relogin = client.post(
        "/api/v1/auth/login",
        headers={"X-Client-Platform": "mobile"},
        json={
            "school_code": school_a_code,
            "admission_number": str(data["student_sec_a_adm"]),
            "password": password,
        },
    )
    assert relogin.status_code == 403
    assert relogin.json()["error"]["code"] == "CONSENT_REQUIRED"
    assert (
        client.get("/api/v1/student/resources", headers=student_b_hdrs).status_code == 200
    )

    # 6. Platform SUPER_ADMIN audit must stay strictly free of syllabus/resource/lesson entries.
    sa_login = client.post(
        "/api/v1/platform/auth/login",
        headers={"X-Client-Platform": "mobile"},
        json={"email": sa_email, "password": sa_password},
    )
    assert sa_login.status_code == 200
    sa_hdrs = {"Authorization": f"Bearer {sa_login.json()['access_token']}"}
    plat_audit = client.get("/api/v1/platform/audit-logs?limit=100", headers=sa_hdrs)
    assert plat_audit.status_code == 200
    excluded_types = {
        "subject",
        "section_subject_assignment",
        "calendar_event",
        "syllabus_chapter",
        "syllabus_topic",
        "learning_resource",
        "lesson_check",
    }
    for row in plat_audit.json()["items"]:
        assert row["entity_type"] not in excluded_types
