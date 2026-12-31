"""PostgreSQL security and workflow tests for PR 7C Mind Maps and Model Papers."""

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
    AITaskType,
    ConsentStatus,
    UserRole,
)
from app.schemas.ai_gateway import (
    MindMapInput,
    MindMapOutput,
    PredictionModelPaperInput,
    PredictionModelPaperOutput,
)
from app.services.ai_gateway import MockAIProvider
from app.services.email import InMemoryTestEmailAdapter
from tests.test_pr2b_super_admin_approval import _get_or_create_test_super_admin
from tests.test_pr6a_ai_gateway_syllabus import _login_headers, _seed_two_schools_curriculum


class _CapturingPhase7CGateway(MockAIProvider):
    """Test AI provider recording sanitized prompts sent to Mind Map and Model Paper calls."""

    def __init__(self) -> None:
        self.mind_map_inputs: list[MindMapInput] = []
        self.paper_inputs: list[PredictionModelPaperInput] = []

    def generate_mind_map(self, payload: MindMapInput) -> MindMapOutput:
        self.mind_map_inputs.append(payload)
        return super().generate_mind_map(payload)

    def generate_prediction_model_paper(
        self, payload: PredictionModelPaperInput
    ) -> PredictionModelPaperOutput:
        self.paper_inputs.append(payload)
        return super().generate_prediction_model_paper(payload)


def test_pr7c_unit_ai_gateway_mindmap_and_model_paper_schemas() -> None:
    """MockAIProvider generates valid unverified Mind Map and weighted Model Paper drafts."""
    provider = MockAIProvider()
    mm_out = provider.generate_mind_map(
        MindMapInput(
            grade_level="Class 8",
            subject_name="Science",
            chapter_title="Light and Reflection",
            topic_titles=["Laws of Reflection", "Plane Mirrors"],
        )
    )
    assert mm_out.human_verified is False
    assert len(mm_out.nodes) >= 3
    assert any(n.parent_id == "n_root" for n in mm_out.nodes)
    assert len(mm_out.edges) >= 2

    mp_out = provider.generate_prediction_model_paper(
        PredictionModelPaperInput(
            grade_level="Class 8",
            subject_name="Science",
            board_name="CBSE",
            chapter_titles=["Light", "Sound"],
            total_marks=15,
            duration_minutes=45,
        )
    )
    assert mp_out.human_verified is False
    assert mp_out.practice_label == "Practice Draft — Teacher Verified"
    assert sum(w.weightage_percent for w in mp_out.weightage) == 100
    assert sum(q.marks for q in mp_out.questions) == 15


def _setup_subject_and_chapter(
    client: TestClient,
    *,
    admin_hdr: dict[str, str],
    teacher_hdr: dict[str, str],
    section_id: uuid.UUID,
    teacher_id: uuid.UUID,
) -> tuple[str, str]:
    subj_res = client.post(
        "/api/v1/school/subjects",
        headers=admin_hdr,
        json={"code": f"PHY_{uuid.uuid4().hex[:4].upper()}", "name": "Physics"},
    )
    assert subj_res.status_code == 201, subj_res.text
    subject_id = subj_res.json()["id"]

    assign_res = client.put(
        f"/api/v1/school/sections/{section_id}/subjects",
        headers=admin_hdr,
        json={"subject_id": subject_id, "teacher_id": str(teacher_id), "weekly_periods": 5},
    )
    assert assign_res.status_code == 200, assign_res.text

    today = date.today()
    chap_res = client.post(
        f"/api/v1/school/sections/{section_id}/syllabus/chapters",
        headers=admin_hdr,
        json={
            "subject_id": subject_id,
            "title": "Light and Reflection",
            "sequence_no": 1,
            "planned_start_date": today.isoformat(),
            "planned_end_date": (today + timedelta(days=5)).isoformat(),
        },
    )
    assert chap_res.status_code == 201, chap_res.text
    chapter_id = chap_res.json()["id"]

    topic_res = client.post(
        f"/api/v1/teacher/chapters/{chapter_id}/topics",
        headers=teacher_hdr,
        json={
            "title": "Laws of Reflection",
            "sequence_no": 1,
            "planned_date": (today + timedelta(days=1)).isoformat(),
        },
    )
    assert topic_res.status_code == 201, topic_res.text
    return subject_id, chapter_id


def test_pr7c_mindmap_model_paper_flow_pii_consent_and_key_omission(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Verify full Mind Map & Model Paper flows, PII scrubbing, consent gate, and key safety."""
    gateway = _CapturingPhase7CGateway()
    app = create_app(
        pg_runtime_settings,
        session_factory=pg_session_factory,
        email_adapter=InMemoryTestEmailAdapter(app_env="test"),
        ai_gateway=gateway,
    )
    with pg_session_factory() as db:
        seed = _seed_two_schools_curriculum(db)

    with TestClient(app) as client:
        admin_hdr = _login_headers(
            client,
            school_code=seed["school_a_code"],
            role=UserRole.SCHOOL_ADMIN.value,
            identifier_type="email",
            identifier=seed["school_a_admin_email"],
            password=seed["school_a_admin_pw"],
        )
        teacher_hdr = _login_headers(
            client,
            school_code=seed["school_a_code"],
            role=UserRole.TEACHER.value,
            identifier_type="email",
            identifier=seed["teacher_a_email"],
            password=seed["teacher_a_pw"],
        )
        unassigned_hdr = _login_headers(
            client,
            school_code=seed["school_a_code"],
            role=UserRole.TEACHER.value,
            identifier_type="email",
            identifier=seed["teacher_other_email"],
            password=seed["teacher_other_pw"],
        )
        parent_hdr = _login_headers(
            client,
            school_code=seed["school_a_code"],
            role=UserRole.PARENT.value,
            identifier_type="email",
            identifier=seed["parent_a_email"],
            password=seed["parent_a_pw"],
        )
        student_hdr = _login_headers(
            client,
            school_code=seed["school_a_code"],
            role=UserRole.STUDENT.value,
            identifier_type="admission_number",
            identifier=seed["student_a_adm"],
            password=seed["student_a_pw"],
        )
        school_b_admin_hdr = _login_headers(
            client,
            school_code=seed["school_b_code"],
            role=UserRole.SCHOOL_ADMIN.value,
            identifier_type="email",
            identifier=seed["school_b_admin_email"],
            password=seed["school_b_admin_pw"],
        )

        subject_id, chapter_id = _setup_subject_and_chapter(
            client,
            admin_hdr=admin_hdr,
            teacher_hdr=teacher_hdr,
            section_id=seed["section_a_id"],
            teacher_id=seed["teacher_a_id"],
        )

        # School Admin chapter listing exposes only School A chapters.
        list_chapters_res = client.get("/api/v1/school/syllabus/chapters", headers=admin_hdr)
        assert list_chapters_res.status_code == 200
        assert any(c["id"] == chapter_id for c in list_chapters_res.json()["items"])
        other_chapters_res = client.get(
            "/api/v1/school/syllabus/chapters", headers=school_b_admin_hdr
        )
        assert other_chapters_res.status_code == 200
        assert all(c["id"] != chapter_id for c in other_chapters_res.json()["items"])

        # 1. Generate Mind Map draft as assigned Teacher with embedded PII -> must scrub cleanly.
        mm_gen_res = client.post(
            "/api/v1/teacher/mind-maps/generate",
            headers=teacher_hdr,
            json={
                "chapter_id": chapter_id,
                "focus_notes": (
                    "Check Aarav parent@example.com +919876543210 CARD-7788"
                ),
            },
        )
        assert mm_gen_res.status_code == 201, mm_gen_res.text
        mm_data = mm_gen_res.json()
        assert mm_data["human_verified"] is False
        assert mm_data["ai_generated"] is True
        assert len(mm_data["nodes"]) >= 3

        assert len(gateway.mind_map_inputs) == 1
        captured_notes = gateway.mind_map_inputs[0].focus_notes
        assert "parent@example.com" not in captured_notes
        assert "9876543210" not in captured_notes
        assert "CARD-7788" not in captured_notes
        assert "[REDACTED_EMAIL]" in captured_notes
        assert "[REDACTED_PHONE]" in captured_notes
        assert "[REDACTED_CARD]" in captured_notes

        mind_map_id = mm_data["id"]

        # Unverified Mind Map stays hidden from consented students.
        stu_mm_before = client.get("/api/v1/student/mind-maps", headers=student_hdr)
        assert stu_mm_before.status_code == 200
        assert all(item["id"] != mind_map_id for item in stu_mm_before.json()["items"])

        # Edit nodes & verify Mind Map cleanly.
        updated_nodes = mm_data["nodes"]
        updated_nodes[0]["summary"] = "Teacher verified core reflection principles."
        mm_verify_res = client.patch(
            f"/api/v1/teacher/mind-maps/{mind_map_id}",
            headers=teacher_hdr,
            json={
                "title": "Verified Reflection Concept Map",
                "nodes": updated_nodes,
                "mark_verified": True,
            },
        )
        assert mm_verify_res.status_code == 200, mm_verify_res.text
        assert mm_verify_res.json()["human_verified"] is True

        stu_mm_after = client.get("/api/v1/student/mind-maps", headers=student_hdr)
        assert stu_mm_after.status_code == 200
        assert any(item["id"] == mind_map_id for item in stu_mm_after.json()["items"])

        # 2. Generate Prediction-Based Model Paper draft -> starts unverified.
        mp_gen_res = client.post(
            "/api/v1/teacher/model-papers/generate",
            headers=teacher_hdr,
            json={
                "section_id": str(seed["section_a_id"]),
                "subject_id": subject_id,
                "board_name": "CBSE",
                "duration_minutes": 40,
                "total_marks": 12,
                "focus_notes": "Student contact student@school.in CARD-9090",
            },
        )
        assert mp_gen_res.status_code == 201, mp_gen_res.text
        mp_data = mp_gen_res.json()
        assert mp_data["human_verified"] is False
        assert mp_data["practice_label"] == "Practice Draft — Teacher Verified"
        assert sum(w["weightage_percent"] for w in mp_data["weightage"]) == 100
        assert len(gateway.paper_inputs) == 1
        assert "student@school.in" not in gateway.paper_inputs[0].focus_notes
        assert "CARD-9090" not in gateway.paper_inputs[0].focus_notes

        paper_id = mp_data["id"]

        # Unverified Model Paper must return 404 to Student.
        assert (
            client.get(
                f"/api/v1/student/model-papers/{paper_id}", headers=student_hdr
            ).status_code
            == 404
        )

        # Teacher verifies Model Paper.
        mp_verify_res = client.patch(
            f"/api/v1/teacher/model-papers/{paper_id}",
            headers=teacher_hdr,
            json={"mark_verified": True},
        )
        assert mp_verify_res.status_code == 200
        assert mp_verify_res.json()["human_verified"] is True

        # Verified Model Paper visible to Student with keys & explanations stripped pre-submit.
        stu_mp_list = client.get("/api/v1/student/model-papers", headers=student_hdr)
        assert stu_mp_list.status_code == 200
        assert any(p["id"] == paper_id for p in stu_mp_list.json()["items"])

        stu_mp_detail = client.get(
            f"/api/v1/student/model-papers/{paper_id}", headers=student_hdr
        )
        assert stu_mp_detail.status_code == 200
        detail_json = stu_mp_detail.json()
        assert detail_json["practice_label"] == "Practice Draft — Teacher Verified"
        for q in detail_json["questions"]:
            assert "correct_key" not in q
            assert "explanation" not in q

        # Submit practice responses -> receive deterministic score + explanations post-submit.
        answers_payload = [
            {
                "question_no": q["question_no"],
                "selected_answer": "A" if q["question_type"] == "MCQ" else "incorrect guess",
            }
            for q in detail_json["questions"]
        ]
        check_res = client.post(
            f"/api/v1/student/model-papers/{paper_id}/submit",
            headers=student_hdr,
            json={"answers": answers_payload},
        )
        assert check_res.status_code == 200, check_res.text
        checked = check_res.json()
        assert checked["earned_marks"] > 0
        assert checked["practice_label"] == "Practice Draft — Teacher Verified"
        assert all("correct_key" in r and "explanation" in r for r in checked["results"])

        # 3. Authorization boundaries: unassigned teacher (403), parent (403), other school (404).
        assert (
            client.post(
                "/api/v1/teacher/mind-maps/generate",
                headers=unassigned_hdr,
                json={"chapter_id": chapter_id},
            ).status_code
            == 403
        )
        assert (
            client.patch(
                f"/api/v1/teacher/model-papers/{paper_id}",
                headers=unassigned_hdr,
                json={"title": "Tampered"},
            ).status_code
            == 403
        )
        assert (
            client.get(
                "/api/v1/teacher/model-papers",
                headers=unassigned_hdr,
            ).json()["total"]
            == 0
        )
        assert (
            client.post(
                "/api/v1/teacher/mind-maps/generate",
                headers=parent_hdr,
                json={"chapter_id": chapter_id},
            ).status_code
            == 403
        )
        assert (
            client.patch(
                f"/api/v1/school/mind-maps/{mind_map_id}",
                headers=school_b_admin_hdr,
                json={"mark_verified": False},
            ).status_code
            == 404
        )
        assert (
            client.patch(
                f"/api/v1/school/model-papers/{paper_id}",
                headers=school_b_admin_hdr,
                json={"mark_verified": False},
            ).status_code
            == 404
        )

        # 4. Revoking parental consent blocks Student Mind Maps & Model Papers (403).
        revoke_res = client.post(
            "/api/v1/consents",
            headers=parent_hdr,
            json={
                "student_id": str(seed["student_a_id"]),
                "consent_type": "DATA_PROCESSING",
                "status": ConsentStatus.REVOKED.value,
                "consent_version": "v1.0",
                "captured_via": "MOBILE_APP",
            },
        )
        assert revoke_res.status_code == 201
        for path in (
            "/api/v1/student/mind-maps",
            "/api/v1/student/model-papers",
            f"/api/v1/student/model-papers/{paper_id}",
        ):
            blocked = client.get(path, headers=student_hdr)
            assert blocked.status_code == 403
            assert blocked.json()["error"]["code"] == "CONSENT_REQUIRED"

        blocked_submit = client.post(
            f"/api/v1/student/model-papers/{paper_id}/submit",
            headers=student_hdr,
            json={"answers": answers_payload},
        )
        assert blocked_submit.status_code == 403
        assert blocked_submit.json()["error"]["code"] == "CONSENT_REQUIRED"

        # 5. Platform Admin audit history must strictly exclude mind_map and prediction_model_paper.
        with pg_session_factory() as db:
            super_admin, _ = _get_or_create_test_super_admin(db)
            super_jwt, _ = create_access_token(
                user_id=super_admin.id,
                role=UserRole.SUPER_ADMIN,
                school_id=None,
                token_version=super_admin.token_version,
                settings=pg_runtime_settings,
            )
            super_hdr = {"Authorization": f"Bearer {super_jwt}"}
            ai_logs = db.execute(
                select(AIGenerationLog).where(
                    AIGenerationLog.school_id == seed["school_a_id"],
                    AIGenerationLog.task_type.in_(
                        [AITaskType.MIND_MAP, AITaskType.PREDICTION_MODEL_PAPER]
                    ),
                )
            ).scalars().all()
            assert len(ai_logs) >= 2

        plat_audit = client.get("/api/v1/platform/audit-logs?limit=100", headers=super_hdr)
        assert plat_audit.status_code == 200
        for entry in plat_audit.json()["items"]:
            assert entry["entity_type"] not in {"mind_map", "prediction_model_paper"}


def test_pr7c_concurrent_verification_updates_no_500(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Concurrent edits/verifications remain row-locked without 500."""
    app = create_app(
        pg_runtime_settings,
        session_factory=pg_session_factory,
        email_adapter=InMemoryTestEmailAdapter(app_env="test"),
        ai_gateway=MockAIProvider(),
    )
    with pg_session_factory() as db:
        seed = _seed_two_schools_curriculum(db)

    with TestClient(app) as client:
        admin_hdr = _login_headers(
            client,
            school_code=seed["school_a_code"],
            role=UserRole.SCHOOL_ADMIN.value,
            identifier_type="email",
            identifier=seed["school_a_admin_email"],
            password=seed["school_a_admin_pw"],
        )
        teacher_hdr = _login_headers(
            client,
            school_code=seed["school_a_code"],
            role=UserRole.TEACHER.value,
            identifier_type="email",
            identifier=seed["teacher_a_email"],
            password=seed["teacher_a_pw"],
        )
        _, chapter_id = _setup_subject_and_chapter(
            client,
            admin_hdr=admin_hdr,
            teacher_hdr=teacher_hdr,
            section_id=seed["section_a_id"],
            teacher_id=seed["teacher_a_id"],
        )

        mm_id = client.post(
            "/api/v1/teacher/mind-maps/generate",
            headers=teacher_hdr,
            json={"chapter_id": chapter_id},
        ).json()["id"]

        barrier = Barrier(2)

        def _verify_call(new_title: str) -> int:
            with TestClient(app) as worker:
                barrier.wait(timeout=5)
                res = worker.patch(
                    f"/api/v1/school/mind-maps/{mm_id}",
                    headers=admin_hdr,
                    json={"title": new_title, "mark_verified": True},
                )
                return res.status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(_verify_call, "Verified Map A")
            f2 = pool.submit(_verify_call, "Verified Map B")
            codes = sorted([f1.result(), f2.result()])

        assert codes == [200, 200]
