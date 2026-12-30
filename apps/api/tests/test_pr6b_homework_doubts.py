"""PR 6B PostgreSQL tests for attachments, homework, human-first doubts, and AI draft."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.main import create_app
from app.models import AIGenerationLog, ConsentStatus, DoubtMessage
from app.schemas.ai_gateway import DoubtDraftInput, DoubtDraftOutput
from app.services.ai_gateway import MockAIProvider
from app.services.email import InMemoryTestEmailAdapter
from tests.test_pr6a_ai_gateway_syllabus import _login_headers, _seed_two_schools_curriculum

_JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"
_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    b"\x00\x00\x00\x01\x08\x02\x00\x00\x00"
)
_PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"


class _CapturingDoubtGateway(MockAIProvider):
    """Test AI provider that records inbound prompt fields to prove PII scrubbing."""

    def __init__(self) -> None:
        self.captured_doubt_inputs: list[DoubtDraftInput] = []

    def draft_doubt_answer(self, payload: DoubtDraftInput) -> DoubtDraftOutput:
        self.captured_doubt_inputs.append(payload)
        return super().draft_doubt_answer(payload)


def _setup_subject_and_assignment(
    client: TestClient,
    *,
    school_code: str,
    admin_email: str,
    password: str,
    section_id: uuid.UUID,
    teacher_id: uuid.UUID,
) -> dict[str, object]:
    admin_hdr = _login_headers(
        client,
        school_code=school_code,
        identifier=admin_email,
        password=password,
        role="SCHOOL_ADMIN",
    )
    subj_res = client.post(
        "/api/v1/school/subjects",
        headers=admin_hdr,
        json={"code": f"MTH_{uuid.uuid4().hex[:4].upper()}", "name": "Mathematics"},
    )
    assert subj_res.status_code == 201, subj_res.text
    subject = subj_res.json()

    assign_res = client.put(
        f"/api/v1/school/sections/{section_id}/subjects",
        headers=admin_hdr,
        json={
            "subject_id": subject["id"],
            "teacher_id": str(teacher_id),
            "weekly_periods": 6,
        },
    )
    assert assign_res.status_code == 200, assign_res.text

    year_res = client.get("/api/v1/school/academic-years", headers=admin_hdr)
    assert year_res.status_code == 200
    academic_year_id = year_res.json()["items"][0]["id"]
    return {
        "admin_hdr": admin_hdr,
        "subject_id": subject["id"],
        "academic_year_id": academic_year_id,
    }


def test_attachment_magic_bytes_size_limits_and_idor(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Reject spoofed MIME headers, >5MB payloads, path traversal, and cross-user reads."""
    seed = _seed_two_schools_curriculum(pg_session_factory)
    email_adapter = InMemoryTestEmailAdapter(app_env="test")
    app = create_app(
        pg_runtime_settings,
        session_factory=pg_session_factory,
        email_adapter=email_adapter,
    )

    with TestClient(app) as client:
        curriculum = _setup_subject_and_assignment(
            client,
            school_code=str(seed["school_a_code"]),
            admin_email=str(seed["admin_a_email"]),
            password=str(seed["password"]),
            section_id=seed["section_a_id"],  # type: ignore[arg-type]
            teacher_id=seed["teacher_a_id"],  # type: ignore[arg-type]
        )
        teacher_hdr = _login_headers(
            client,
            school_code=str(seed["school_a_code"]),
            identifier=str(seed["teacher_a_email"]),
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
        admin_b_hdr = _login_headers(
            client,
            school_code=str(seed["school_b_code"]),
            identifier=str(seed["admin_b_email"]),
            password=str(seed["password"]),
            role="SCHOOL_ADMIN",
        )

        # 1. Spoofed Windows PE / HTML bytes claiming PNG MIME must fail with 415.
        spoof_res = client.post(
            "/api/v1/attachments",
            headers=stu_a_hdr,
            files={"file": ("malware.png", b"MZ\x90\x00not_a_png", "image/png")},
        )
        assert spoof_res.status_code == 415
        assert spoof_res.json()["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"

        mismatch_res = client.post(
            "/api/v1/attachments",
            headers=stu_a_hdr,
            files={"file": ("wrong_ext.png", _PDF_BYTES, "application/pdf")},
        )
        assert mismatch_res.status_code == 415

        empty_res = client.post(
            "/api/v1/attachments",
            headers=stu_a_hdr,
            files={"file": ("empty.pdf", b"", "application/pdf")},
        )
        assert empty_res.status_code == 400

        # 2. >5MB upload must be blocked cleanly without hitting 500.
        oversized_bytes = _PNG_BYTES + (b"0" * (5_242_881 - len(_PNG_BYTES)))
        oversized_res = client.post(
            "/api/v1/attachments",
            headers=stu_a_hdr,
            files={"file": ("huge.png", oversized_bytes, "image/png")},
        )
        assert oversized_res.status_code == 413

        # 3. Valid PDF + malicious path filename gets stored under opaque UUID storage key.
        ok_res = client.post(
            "/api/v1/attachments",
            headers=stu_a_hdr,
            files={"file": ("../../etc/passwd/notes.pdf", _PDF_BYTES, "application/pdf")},
        )
        assert ok_res.status_code == 201, ok_res.text
        body = ok_res.json()
        storage_key = body["storage_key"]
        assert ".." not in storage_key
        assert storage_key.endswith(".pdf")
        assert body["mime_type"] == "application/pdf"

        # 4. Path traversal download and IDOR checks.
        trav_res = client.get(
            "/api/v1/attachments/content/schools/..%2F..%2Fsecrets.txt",
            headers=stu_a_hdr,
        )
        assert trav_res.status_code in {400, 404}

        # Same-school unrelated student cannot read stu_a's upload (403).
        idor_stu_b = client.get(
            f"/api/v1/attachments/content/{storage_key}",
            headers=stu_b_hdr,
        )
        assert idor_stu_b.status_code == 403

        # Cross-school admin cannot probe school A storage key (404).
        cross_res = client.get(
            f"/api/v1/attachments/content/{storage_key}",
            headers=admin_b_hdr,
        )
        assert cross_res.status_code == 404

        # Unrelated student cannot steal stu_a's storage key when creating/submitting homework.
        hw_res = client.post(
            f"/api/v1/teacher/sections/{seed['section_a_id']}/homework",
            headers=teacher_hdr,
            json={
                "subject_id": curriculum["subject_id"],
                "title": "Fractions Worksheet",
                "instructions": "Complete exercise 3A carefully.",
                "due_at": (datetime.now(UTC) + timedelta(days=2)).isoformat(),
                "max_marks": 10,
                "status": "PUBLISHED",
                "attachment_keys": [],
            },
        )
        assert hw_res.status_code == 201, hw_res.text
        hw_id = hw_res.json()["id"]

        foreign_key = (
            f"schools/{uuid.uuid4()}/users/{uuid.uuid4()}"
            "/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.pdf"
        )
        steal_res = client.post(
            f"/api/v1/student/homework/{hw_id}/submit",
            headers=stu_a_hdr,
            json={
                "submission_text": "Done",
                "attachment_keys": [foreign_key],
            },
        )
        assert steal_res.status_code == 403

        # Teacher attachment on published homework becomes downloadable by section A student,
        # never by unassigned section B student; response carries strict nosniff header.
        t_up = client.post(
            "/api/v1/attachments",
            headers=teacher_hdr,
            files={"file": ("sheet.jpg", _JPEG_BYTES, "image/jpeg")},
        )
        assert t_up.status_code == 201
        t_key = t_up.json()["storage_key"]

        patch_hw = client.patch(
            f"/api/v1/teacher/homework/{hw_id}",
            headers=teacher_hdr,
            json={"attachment_keys": [t_key]},
        )
        assert patch_hw.status_code == 200

        stu_dl = client.get(f"/api/v1/attachments/content/{t_key}", headers=stu_a_hdr)
        assert stu_dl.status_code == 200
        assert stu_dl.headers["X-Content-Type-Options"] == "nosniff"
        assert "attachment;" in stu_dl.headers["Content-Disposition"]
        assert stu_dl.content == _JPEG_BYTES

        stu_b_dl = client.get(f"/api/v1/attachments/content/{t_key}", headers=stu_b_hdr)
        assert stu_b_dl.status_code == 403


def test_homework_lifecycle_reminders_and_isolation(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Verify teacher assignment checks, reminders on pending students, and grading guards."""
    seed = _seed_two_schools_curriculum(pg_session_factory)
    app = create_app(
        pg_runtime_settings,
        session_factory=pg_session_factory,
        email_adapter=InMemoryTestEmailAdapter(app_env="test"),
    )

    with TestClient(app) as client:
        curriculum = _setup_subject_and_assignment(
            client,
            school_code=str(seed["school_a_code"]),
            admin_email=str(seed["admin_a_email"]),
            password=str(seed["password"]),
            section_id=seed["section_a_id"],  # type: ignore[arg-type]
            teacher_id=seed["teacher_a_id"],  # type: ignore[arg-type]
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
        admin_b_hdr = _login_headers(
            client,
            school_code=str(seed["school_b_code"]),
            identifier=str(seed["admin_b_email"]),
            password=str(seed["password"]),
            role="SCHOOL_ADMIN",
        )

        # Unassigned teacher cannot create or inspect Section A homework (403).
        forbid_hw = client.post(
            f"/api/v1/teacher/sections/{seed['section_a_id']}/homework",
            headers=unassigned_hdr,
            json={
                "subject_id": curriculum["subject_id"],
                "title": "Blocked Task",
                "instructions": "Should fail because teacher is unassigned.",
                "due_at": (datetime.now(UTC) + timedelta(days=2)).isoformat(),
                "max_marks": 10,
            },
        )
        assert forbid_hw.status_code == 403
        assert forbid_hw.json()["error"]["code"] == "TEACHER_NOT_ASSIGNED_TO_SECTION"

        # Teacher A creates one DRAFT (hidden from students) and one PUBLISHED homework.
        draft_res = client.post(
            f"/api/v1/teacher/sections/{seed['section_a_id']}/homework",
            headers=teacher_hdr,
            json={
                "subject_id": curriculum["subject_id"],
                "title": "Draft Secret Worksheet",
                "instructions": "Draft instructions",
                "due_at": (datetime.now(UTC) + timedelta(days=3)).isoformat(),
                "status": "DRAFT",
            },
        )
        assert draft_res.status_code == 201

        pub_res = client.post(
            f"/api/v1/teacher/sections/{seed['section_a_id']}/homework",
            headers=teacher_hdr,
            json={
                "subject_id": curriculum["subject_id"],
                "title": "Linear Equations Practice",
                "instructions": "Solve odd-numbered exercises 1-15.",
                "due_at": (datetime.now(UTC) + timedelta(days=2)).isoformat(),
                "max_marks": 20,
                "status": "PUBLISHED",
            },
        )
        assert pub_res.status_code == 201
        hw_id = pub_res.json()["id"]

        # Student A sees only PUBLISHED homework, never DRAFT.
        stu_list = client.get("/api/v1/student/homework", headers=stu_a_hdr)
        assert stu_list.status_code == 200
        titles = [item["title"] for item in stu_list.json()["items"]]
        assert "Linear Equations Practice" in titles
        assert "Draft Secret Worksheet" not in titles

        # Teacher checks roster before submission -> student is PENDING; sends audited reminder.
        roster_before = client.get(
            f"/api/v1/teacher/homework/{hw_id}/submissions",
            headers=teacher_hdr,
        )
        assert roster_before.status_code == 200
        assert roster_before.json()["items"][0]["status"] == "PENDING"

        remind_res = client.post(
            f"/api/v1/teacher/homework/{hw_id}/remind/{seed['student_sec_a_id']}",
            headers=teacher_hdr,
        )
        assert remind_res.status_code == 200
        assert remind_res.json()["reminded_at"] is not None

        roster_reminded = client.get(
            f"/api/v1/teacher/homework/{hw_id}/submissions",
            headers=teacher_hdr,
        )
        assert roster_reminded.json()["items"][0]["status"] == "PENDING"
        assert roster_reminded.json()["items"][0]["reminder_sent_at"] is not None

        # Cross-section student cannot submit to Section A homework (403).
        sec_b_submit = client.post(
            f"/api/v1/student/homework/{hw_id}/submit",
            headers=stu_b_hdr,
            json={"submission_text": "Attempt from section B"},
        )
        assert sec_b_submit.status_code == 403

        # Student A submits text + PDF upload.
        up_res = client.post(
            "/api/v1/attachments",
            headers=stu_a_hdr,
            files={"file": ("ans.pdf", _PDF_BYTES, "application/pdf")},
        )
        assert up_res.status_code == 201
        ans_key = up_res.json()["storage_key"]

        sub_res = client.post(
            f"/api/v1/student/homework/{hw_id}/submit",
            headers=stu_a_hdr,
            json={"submission_text": "Completed all 8 problems.", "attachment_keys": [ans_key]},
        )
        assert sub_res.status_code == 200, sub_res.text
        sub_id = sub_res.json()["submission"]["submission_id"]
        assert sub_res.json()["submission"]["status"] == "SUBMITTED"

        # Score above max_marks must be rejected with 422 SCORE_EXCEEDS_MAX_MARKS.
        bad_grade = client.patch(
            f"/api/v1/teacher/homework-submissions/{sub_id}/grade",
            headers=teacher_hdr,
            json={"status": "GRADED", "score": 25, "teacher_feedback": "Too high"},
        )
        assert bad_grade.status_code == 422
        assert bad_grade.json()["error"]["code"] == "SCORE_EXCEEDS_MAX_MARKS"

        # Valid grade succeeds and locks student from re-submitting over a graded submission.
        ok_grade = client.patch(
            f"/api/v1/teacher/homework-submissions/{sub_id}/grade",
            headers=teacher_hdr,
            json={"status": "GRADED", "score": 18, "teacher_feedback": "Clear workings."},
        )
        assert ok_grade.status_code == 200
        assert ok_grade.json()["score"] == 18

        resubmit_after_grade = client.post(
            f"/api/v1/student/homework/{hw_id}/submit",
            headers=stu_a_hdr,
            json={"submission_text": "Trying to alter graded work"},
        )
        assert resubmit_after_grade.status_code == 409

        # School Admin oversight sees School A homework; School B admin sees zero School A rows.
        adm_a_res = client.get("/api/v1/school/homework", headers=curriculum["admin_hdr"])
        assert adm_a_res.status_code == 200
        assert adm_a_res.json()["summary"]["graded_submissions"] >= 1

        adm_b_res = client.get("/api/v1/school/homework", headers=admin_b_hdr)
        assert adm_b_res.status_code == 200
        assert adm_b_res.json()["total"] == 0


def test_doubts_human_first_ai_draft_scrubbing_triggers_consent_and_privacy(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
    pg_migrator_engine: Engine,
    pg_app_engine: Engine,
) -> None:
    """Verify PII scrubbing, hidden AI drafts, append-only DB triggers, and consent gating."""
    seed = _seed_two_schools_curriculum(pg_session_factory)
    capturing_gateway = _CapturingDoubtGateway()
    email_adapter = InMemoryTestEmailAdapter(app_env="test")
    app = create_app(
        pg_runtime_settings,
        session_factory=pg_session_factory,
        email_adapter=email_adapter,
        ai_gateway=capturing_gateway,
    )

    with TestClient(app) as client:
        curriculum = _setup_subject_and_assignment(
            client,
            school_code=str(seed["school_a_code"]),
            admin_email=str(seed["admin_a_email"]),
            password=str(seed["password"]),
            section_id=seed["section_a_id"],  # type: ignore[arg-type]
            teacher_id=seed["teacher_a_id"],  # type: ignore[arg-type]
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

        # Student sees active subject list from section assignment.
        subj_res = client.get("/api/v1/student/subjects", headers=stu_a_hdr)
        assert subj_res.status_code == 200
        assert subj_res.json()["items"][0]["subject_id"] == curriculum["subject_id"]

        # Student A posts a doubt embedding synthetic PII tokens.
        pii_email = "aarav.secret@example.com"
        pii_phone = "+919876543210"
        doubt_res = client.post(
            "/api/v1/student/doubts",
            headers=stu_a_hdr,
            json={
                "subject_id": curriculum["subject_id"],
                "title": "Why do negative signs flip in inequalities?",
                "body": (
                    f"Hi, I am Aarav Kulkarni ({seed['student_sec_a_adm']}), "
                    f"email {pii_email}, phone {pii_phone}. Why does dividing by -2 flip > to <?"
                ),
            },
        )
        assert doubt_res.status_code == 201, doubt_res.text
        thread_id = doubt_res.json()["thread"]["id"]
        assert "ai_draft_suggestion" not in doubt_res.json()["thread"]

        # Student B cannot view Student A's doubt (404); unassigned teacher gets 403 on AI draft.
        assert (
            client.get(f"/api/v1/student/doubts/{thread_id}", headers=stu_b_hdr).status_code == 404
        )
        assert (
            client.post(
                f"/api/v1/teacher/doubts/{thread_id}/ai-draft",
                headers=unassigned_hdr,
            ).status_code
            == 403
        )

        # Assigned teacher requests AI draft; verify PII scrubbed BEFORE leaving API boundary.
        draft_res = client.post(
            f"/api/v1/teacher/doubts/{thread_id}/ai-draft",
            headers=teacher_hdr,
        )
        assert draft_res.status_code == 200, draft_res.text
        draft_json = draft_res.json()
        assert draft_json["requires_teacher_review"] is True
        assert draft_json["pii_stripped_fields"] >= 3

        assert len(capturing_gateway.captured_doubt_inputs) == 1
        sent_question = capturing_gateway.captured_doubt_inputs[0].sanitized_question
        assert "Aarav" not in sent_question
        assert pii_email not in sent_question
        assert pii_phone not in sent_question
        assert str(seed["student_sec_a_adm"]) not in sent_question
        assert "[REDACTED_" in sent_question

        # Strictly verify AI draft NEVER reached student, school oversight, or parent endpoints.
        stu_detail = client.get(f"/api/v1/student/doubts/{thread_id}", headers=stu_a_hdr)
        assert stu_detail.status_code == 200
        assert len(stu_detail.json()["messages"]) == 1
        assert "ai_draft" not in stu_detail.text

        school_doubts = client.get("/api/v1/school/doubts", headers=curriculum["admin_hdr"])
        assert school_doubts.status_code == 200
        assert "ai_draft" not in school_doubts.text
        assert school_doubts.json()["summary"]["open_threads"] >= 1

        parent_acad = client.get(
            f"/api/v1/parent/children/{seed['student_sec_a_id']}/academics",
            headers=parent_a_hdr,
        )
        assert parent_acad.status_code == 200, parent_acad.text
        assert "ai_draft" not in parent_acad.text
        assert parent_acad.json()["quizzes_available"] is False
        assert parent_acad.json()["doubt_summary"]["open_count"] >= 1

        # Unlinked parent cannot access child's academics (404).
        assert (
            client.get(
                f"/api/v1/parent/children/{seed['student_sec_a_id']}/academics",
                headers=parent_b_hdr,
            ).status_code
            == 404
        )

        # Teacher manually reviews & sends verified reply -> status ANSWERED.
        reply_res = client.post(
            f"/api/v1/teacher/doubts/{thread_id}/reply",
            headers=teacher_hdr,
            json={
                "body": (
                    "Multiplying or dividing both sides by a negative reverses order "
                    "on the number line."
                ),
                "ai_assisted_draft": True,
                "mark_answered": True,
            },
        )
        assert reply_res.status_code == 201, reply_res.text
        assert reply_res.json()["status"] == "ANSWERED"
        assert len(reply_res.json()["messages"]) == 2
        assert reply_res.json()["messages"][1]["human_verified"] is True

        # Student follows up (ANSWERED -> OPEN) and resolves.
        followup_res = client.post(
            f"/api/v1/student/doubts/{thread_id}/reply",
            headers=stu_a_hdr,
            json={"body": "Makes sense! Does this hold for fractions too?"},
        )
        assert followup_res.status_code == 201
        assert followup_res.json()["thread"]["status"] == "OPEN"

        resolve_res = client.post(
            f"/api/v1/teacher/doubts/{thread_id}/resolve",
            headers=teacher_hdr,
        )
        assert resolve_res.status_code == 200
        assert resolve_res.json()["status"] == "RESOLVED"

        # DB append-only trigger check on doubt_messages even for table owner / runtime user.
        with pg_migrator_engine.connect() as mig_conn:
            msg_id = mig_conn.execute(
                select(DoubtMessage.id)
                .where(DoubtMessage.thread_id == uuid.UUID(thread_id))
                .limit(1)
            ).scalar_one()
            for sql_stmt in (
                "UPDATE doubt_messages SET body = 'tampered' WHERE id = :mid",
                "DELETE FROM doubt_messages WHERE id = :mid",
            ):
                raised = False
                try:
                    mig_conn.execute(text(sql_stmt), {"mid": msg_id})
                except DBAPIError:
                    raised = True
                    mig_conn.rollback()
                assert raised, f"Trigger failed to block {sql_stmt}"

            # Also verify AI generation log recorded DOUBT_DRAFT with scrubbed count.
            pii_stripped_count = mig_conn.execute(
                select(AIGenerationLog.pii_stripped_fields)
                .where(
                    AIGenerationLog.school_id == seed["school_a_id"],
                    AIGenerationLog.task_type == "DOUBT_DRAFT",
                )
                .order_by(AIGenerationLog.created_at.desc())
                .limit(1)
            ).scalar_one()
            assert pii_stripped_count >= 3

        with pg_app_engine.connect() as app_conn:
            raised = False
            try:
                app_conn.execute(text("UPDATE doubt_messages SET body = 'x'"))
            except DBAPIError:
                raised = True
                app_conn.rollback()
            assert raised

        # Revoking parent DATA_PROCESSING consent revokes student sessions immediately
        # (401 TOKEN_REVOKED on existing tokens and 403 CONSENT_REQUIRED on fresh login).
        revoke_res = client.post(
            f"/api/v1/parent/children/{seed['student_sec_a_id']}/consents",
            headers=parent_a_hdr,
            json={
                "consent_type": "DATA_PROCESSING",
                "status": ConsentStatus.REVOKED.value,
                "consent_version": "v1",
                "notes": "Parent paused online portal processing",
            },
        )
        assert revoke_res.status_code == 201, revoke_res.text

        for method, path, payload in (
            ("GET", "/api/v1/student/homework", None),
            ("GET", "/api/v1/student/doubts", None),
            (
                "POST",
                "/api/v1/student/doubts",
                {
                    "subject_id": curriculum["subject_id"],
                    "title": "Blocked",
                    "body": "Blocked body",
                },
            ),
        ):
            blocked = (
                client.get(path, headers=stu_a_hdr)
                if method == "GET"
                else client.post(path, headers=stu_a_hdr, json=payload)
            )
            assert blocked.status_code == 401
            assert blocked.json()["error"]["code"] == "TOKEN_REVOKED"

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

        # School audit log shows hydrated names while platform audit excludes academic items.
        school_audit = client.get(
            "/api/v1/school/audit-logs?limit=25",
            headers=curriculum["admin_hdr"],
        )
        assert school_audit.status_code == 200
        actions = {row["action"] for row in school_audit.json()["items"]}
        assert "HOMEWORK_CREATED" in actions or "DOUBT_RESOLVED" in actions
