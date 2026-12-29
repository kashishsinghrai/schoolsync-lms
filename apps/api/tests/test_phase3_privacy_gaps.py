"""Privacy gap regression tests for platform audit isolation and log redaction.

Verifies against real PostgreSQL (``schoolsync_test`` as ``schoolsync_app``) that:
1. ``GET /api/v1/platform/audit-logs`` exposes zero attendance or student data after
   Phase 2 and Phase 3 actions, including synthetic/future student or attendance payloads.
2. Application logs across normal, error, email-failure, and unhandled-500 paths never
   emit student card codes, passwords, raw tokens/codes, or student personal data.
"""

from __future__ import annotations

import logging
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.main import create_app
from app.models import AuditLog, User, UserRole
from app.services.audit_query import _extract_non_pii_platform_metadata
from app.services.bootstrap import bootstrap_super_admin
from app.services.email import EmailMessage, InMemoryTestEmailAdapter


def _uid_tag() -> str:
    """Return short unique uppercase tag for isolated fixture values."""
    return uuid.uuid4().hex[:8].upper()


def _digits8() -> str:
    """Return 8 pseudo-random numeric digits for synthetic test phone numbers."""
    return f"{secrets.randbelow(90000000) + 10000000}"


class _FailingEmailAdapter:
    """Test double simulating SMTP failure to verify error logs never leak tokens or PII."""

    def send(self, message: EmailMessage) -> None:
        """Raise SMTP-like error without exposing email body contents."""
        raise ConnectionError("Simulated SMTP transport failure")


def _extract_token(body_text: str) -> str:
    """Extract raw query token from test email body."""
    if "token=" not in body_text:
        raise ValueError("Missing token= in outbound test email.")
    return body_text.split("token=", 1)[1].strip().split()[0]


def _seed_super_admin(session_factory: sessionmaker[Session]) -> tuple[str, str]:
    """Ensure a SUPER_ADMIN exists with a fresh ephemeral password and return (email, pw)."""
    pw = f"PlatformGap!{secrets.token_hex(6)}"
    with session_factory() as db:
        existing = db.execute(
            select(User).where(User.role == UserRole.SUPER_ADMIN).limit(1)
        ).scalar_one_or_none()
        if existing is None:
            # Call bootstrap outside an outer `db.begin()` block because it commits and
            # refreshes the ORM row itself, which fails on an explicit context transaction.
            sa = bootstrap_super_admin(
                db,
                email=f"sa_gap_{_uid_tag().lower()}@schoolsync.test",
                full_name="Platform Auditor",
                password=pw,
            )
            return sa.email or "", pw

        from app.core.security import hash_password

        existing.password_hash = hash_password(pw)
        existing.token_version += 1
        email = existing.email or ""
        db.commit()
        return email, pw


def _login(
    client: TestClient,
    *,
    school_code: str | None,
    role: str,
    password: str,
    email: str | None = None,
    card_code: str | None = None,
    admission_number: str | None = None,
    platform_header: str = "mobile",
) -> dict[str, object]:
    """Authenticate through public or platform login and return JSON payload."""
    if role == "SUPER_ADMIN":
        res = client.post(
            "/api/v1/platform/auth/login",
            json={"email": email, "password": password},
            headers={"X-Client-Platform": platform_header},
        )
    elif card_code is not None:
        res = client.post(
            "/api/v1/auth/login",
            json={"student_card_code": card_code, "password": password},
            headers={"X-Client-Platform": platform_header},
        )
    elif admission_number is not None:
        res = client.post(
            "/api/v1/auth/login",
            json={
                "school_code": school_code,
                "admission_number": admission_number,
                "password": password,
            },
            headers={"X-Client-Platform": platform_header},
        )
    else:
        res = client.post(
            "/api/v1/auth/login",
            json={
                "school_code": school_code,
                "role": role,
                "identifier_type": "email",
                "identifier": email,
                "password": password,
            },
            headers={"X-Client-Platform": platform_header},
        )
    assert res.status_code == 200, res.text
    return dict(res.json())


def test_platform_audit_logs_expose_zero_attendance_or_student_data_after_phase3(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Platform audit logs must hide all Phase 3 attendance/enrolment rows and metadata."""
    email_adapter = InMemoryTestEmailAdapter(app_env="test")
    app = create_app(
        pg_runtime_settings,
        session_factory=pg_session_factory,
        email_adapter=email_adapter,
    )
    tag = _uid_tag().lower()
    school_code = f"PGP_{_uid_tag()}"
    admin_pw = f"AdminPass!{secrets.token_hex(6)}"
    teacher_pw = f"TeacherPass!{secrets.token_hex(6)}"
    parent_pw = f"ParentPass!{secrets.token_hex(6)}"
    student_pw = f"StuPass!{secrets.token_hex(6)}"
    student_name = f"Diya Confidential {tag}"
    student_adm = f"ADM-GAP-{tag[:5]}"
    student_email = f"diya_{tag}@student.test"
    student_phone = f"+9198{_digits8()}"
    teacher_email = f"tch_{tag}@school.test"
    parent_email = f"par_{tag}@school.test"
    parent_name = f"Kavita Confidential {tag}"
    internal_remark = f"Sensitive clinic remark {tag}"
    internal_corr_reason = f"Mixed up with peer {tag}"
    internal_late_reason = f"Late admin override {tag}"

    with TestClient(app) as client:
        sa_email, sa_pw = _seed_super_admin(pg_session_factory)
        sa_login = _login(
            client,
            school_code=None,
            role="SUPER_ADMIN",
            password=sa_pw,
            email=sa_email,
        )
        sa_hdr = {"Authorization": f"Bearer {sa_login['access_token']}"}

        # Register, verify, approve school.
        reg = client.post(
            "/api/v1/auth/register-school",
            json={
                "school_name": f"Gap Privacy Academy {school_code}",
                "school_code": school_code,
                "board": "CBSE",
                "city": "Jaipur",
                "state": "Rajasthan",
                "admin_full_name": "Admin Privacy",
                "admin_email": f"admin_{tag}@school.test",
                "admin_phone": f"+9191{_digits8()}",
                "password": admin_pw,
            },
        )
        assert reg.status_code == 201, reg.text
        school_id = reg.json()["school_id"]
        ver_tok = _extract_token(email_adapter.sent_messages[-1].body_text)
        assert client.post("/api/v1/auth/verify-email", json={"token": ver_tok}).status_code == 200
        assert (
            client.post(
                f"/api/v1/platform/schools/{school_id}/approve",
                json={"identity_verified_note": "Privacy check approval"},
                headers=sa_hdr,
            ).status_code
            == 200
        )

        admin_login = _login(
            client,
            school_code=school_code,
            role="SCHOOL_ADMIN",
            password=admin_pw,
            email=f"admin_{tag}@school.test",
        )
        admin_hdr = {"Authorization": f"Bearer {admin_login['access_token']}"}

        # Onboard teacher + parent.
        assert (
            client.post(
                "/api/v1/school/invites",
                json={"email": teacher_email, "role": "TEACHER", "full_name": "Teacher Gap"},
                headers=admin_hdr,
            ).status_code
            == 201
        )
        t_inv_tok = _extract_token(email_adapter.sent_messages[-1].body_text)
        assert (
            client.post(
                "/api/v1/auth/accept-invite",
                json={
                    "token": t_inv_tok,
                    "full_name": "Teacher Gap",
                    "new_password": teacher_pw,
                },
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/api/v1/school/invites",
                json={"email": parent_email, "role": "PARENT", "full_name": parent_name},
                headers=admin_hdr,
            ).status_code
            == 201
        )
        p_inv_tok = _extract_token(email_adapter.sent_messages[-1].body_text)
        p_acc = client.post(
            "/api/v1/auth/accept-invite",
            json={
                "token": p_inv_tok,
                "full_name": parent_name,
                "new_password": parent_pw,
            },
        )
        assert p_acc.status_code == 200
        parent_id = p_acc.json()["user_id"]

        # Provision contact-less + optional PII student, link parent, grant consents, activate.
        stu_res = client.post(
            "/api/v1/school/students",
            json={
                "full_name": student_name,
                "admission_number": student_adm,
                "grade_level": 7,
                "email": student_email,
                "phone": student_phone,
            },
            headers=admin_hdr,
        )
        assert stu_res.status_code == 201, stu_res.text
        student_id = stu_res.json()["student_id"]
        card_code = stu_res.json()["student_card_code"]
        act_code = stu_res.json()["activation_code"]

        assert (
            client.post(
                f"/api/v1/school/students/{student_id}/parents",
                json={"parent_id": parent_id, "relationship_type": "MOTHER"},
                headers=admin_hdr,
            ).status_code
            == 201
        )
        p_login = _login(
            client,
            school_code=school_code,
            role="PARENT",
            password=parent_pw,
            email=parent_email,
        )
        p_hdr = {"Authorization": f"Bearer {p_login['access_token']}"}
        assert (
            client.post(
                f"/api/v1/parent/children/{student_id}/consents",
                json={"consent_type": "DATA_PROCESSING", "status": "GRANTED"},
                headers=p_hdr,
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/auth/activate-student",
                json={
                    "student_card_code": card_code,
                    "activation_code": act_code,
                    "new_password": student_pw,
                },
            ).status_code
            == 200
        )

        # Phase 3 setup: timezone update, academic year, class, sections, enrolment, transfer.
        assert (
            client.patch(
                "/api/v1/school/settings/timezone",
                json={"timezone": "Asia/Colombo"},
                headers=admin_hdr,
            ).status_code
            == 200
        )
        assert (
            client.patch(
                "/api/v1/school/settings/timezone",
                json={"timezone": "Asia/Kolkata"},
                headers=admin_hdr,
            ).status_code
            == 200
        )
        local_today = datetime.now(UTC).astimezone(ZoneInfo("Asia/Kolkata")).date()
        yr_res = client.post(
            "/api/v1/school/academic-years",
            json={
                "name": "2026-2027",
                "start_date": (local_today - timedelta(days=30)).isoformat(),
                "end_date": (local_today + timedelta(days=200)).isoformat(),
                "is_current": True,
            },
            headers=admin_hdr,
        )
        assert yr_res.status_code == 201
        yr_id = yr_res.json()["id"]
        cls_res = client.post(
            "/api/v1/school/classes",
            json={"name": "Class 7", "grade_level": 7},
            headers=admin_hdr,
        )
        assert cls_res.status_code == 201
        cls_id = cls_res.json()["id"]
        sec_a_res = client.post(
            "/api/v1/school/sections",
            json={"academic_year_id": yr_id, "class_id": cls_id, "name": "A"},
            headers=admin_hdr,
        )
        sec_b_res = client.post(
            "/api/v1/school/sections",
            json={"academic_year_id": yr_id, "class_id": cls_id, "name": "B"},
            headers=admin_hdr,
        )
        assert sec_a_res.status_code == 201
        assert sec_b_res.status_code == 201
        sec_a_id = sec_a_res.json()["id"]
        sec_b_id = sec_b_res.json()["id"]

        t_login = _login(
            client,
            school_code=school_code,
            role="TEACHER",
            password=teacher_pw,
            email=teacher_email,
        )
        t_hdr = {"Authorization": f"Bearer {t_login['access_token']}"}
        teacher_id = t_login["user"]["id"]
        assert (
            client.post(
                f"/api/v1/school/sections/{sec_a_id}/teachers",
                json={"teacher_id": teacher_id, "assignment_role": "CLASS_TEACHER"},
                headers=admin_hdr,
            ).status_code
            == 201
        )
        enr_res = client.post(
            f"/api/v1/school/sections/{sec_a_id}/enrolments",
            json={
                "student_id": student_id,
                "start_date": (local_today - timedelta(days=20)).isoformat(),
                "roll_number": 1,
            },
            headers=admin_hdr,
        )
        assert enr_res.status_code == 201
        enr_id = enr_res.json()["id"]

        # Blocked card scan (no ATTENDANCE_CARD consent yet) -> CARD_SCAN_BLOCKED_CONSENT.
        blocked_scan = client.post(
            f"/api/v1/teacher/sections/{sec_a_id}/attendance/card-scan",
            json={"student_card_code": card_code, "attendance_date": local_today.isoformat()},
            headers=t_hdr,
        )
        assert blocked_scan.status_code == 403

        # Grant card consent, scan PRESENT, roster submit, PATCH correction, lock/unlock, late mark.
        assert (
            client.post(
                f"/api/v1/parent/children/{student_id}/consents",
                json={"consent_type": "ATTENDANCE_CARD", "status": "GRANTED"},
                headers=p_hdr,
            ).status_code
            == 201
        )
        scan_ok = client.post(
            f"/api/v1/teacher/sections/{sec_a_id}/attendance/card-scan",
            json={"student_card_code": card_code, "attendance_date": local_today.isoformat()},
            headers=t_hdr,
        )
        assert scan_ok.status_code == 200
        rec_id = scan_ok.json()["id"]
        sess_id = scan_ok.json()["session_id"]

        assert (
            client.post(
                f"/api/v1/teacher/sections/{sec_a_id}/attendance/roster",
                json={
                    "attendance_date": local_today.isoformat(),
                    "submit": True,
                    "entries": [{"student_id": student_id, "status": "PRESENT"}],
                },
                headers=t_hdr,
            ).status_code
            == 200
        )
        assert (
            client.post(
                f"/api/v1/school/attendance/sessions/{sess_id}/lock",
                headers=admin_hdr,
            ).status_code
            == 200
        )
        assert (
            client.patch(
                f"/api/v1/school/attendance/records/{rec_id}",
                json={
                    "status": "EXCUSED",
                    "remarks": internal_remark,
                    "correction_reason": internal_corr_reason,
                    "expected_version": 1,
                },
                headers=admin_hdr,
            ).status_code
            == 200
        )
        assert (
            client.post(
                f"/api/v1/school/attendance/sessions/{sess_id}/unlock",
                headers=admin_hdr,
            ).status_code
            == 200
        )
        past_date = (local_today - timedelta(days=5)).isoformat()
        assert (
            client.post(
                f"/api/v1/school/sections/{sec_a_id}/attendance/roster",
                json={
                    "attendance_date": past_date,
                    "submit": True,
                    "reason": internal_late_reason,
                    "entries": [{"student_id": student_id, "status": "ABSENT"}],
                },
                headers=admin_hdr,
            ).status_code
            == 200
        )

        # Transfer and withdraw enrolment cleanly.
        xfer = client.post(
            f"/api/v1/school/enrolments/{enr_id}/transfer",
            json={
                "target_section_id": sec_b_id,
                "effective_date": (local_today - timedelta(days=1)).isoformat(),
                "roll_number": 9,
            },
            headers=admin_hdr,
        )
        # Attendance exists on today so effective_date <= today conflicts; advance-free check:
        if xfer.status_code == 409:
            assert (
                client.post(
                    f"/api/v1/school/enrolments/{enr_id}/withdraw",
                    json={"effective_date": (local_today + timedelta(days=1)).isoformat()},
                    headers=admin_hdr,
                ).status_code
                == 200
            )

        # Revoke DATA_PROCESSING consent to trigger suspension audit.
        assert (
            client.post(
                f"/api/v1/parent/children/{student_id}/consents",
                json={"consent_type": "DATA_PROCESSING", "status": "REVOKED"},
                headers=p_hdr,
            ).status_code
            == 201
        )

        # Collect ALL platform audit log pages for this school.
        all_items: list[dict[str, object]] = []
        offset = 0
        while True:
            plat_res = client.get(
                f"/api/v1/platform/audit-logs?school_id={school_id}&limit=100&offset={offset}",
                headers=sa_hdr,
            )
            assert plat_res.status_code == 200, plat_res.text
            body = plat_res.json()
            all_items.extend(body["items"])
            if len(all_items) >= body["total"] or not body["items"]:
                break
            offset += 100

        serialized = str(all_items)

        # Zero attendance, classroom, enrolment, or parent-link actions/entities may appear.
        forbidden_entity_types = {
            "attendance_record",
            "attendance_session",
            "student_enrolment",
            "teacher_section_assignment",
            "academic_year",
            "school_class",
            "section",
            "parent_student",
        }
        forbidden_actions = {
            "ATTENDANCE_MARKED",
            "ATTENDANCE_ADMIN_LATE_MARK",
            "ATTENDANCE_CORRECTED",
            "ATTENDANCE_ADMIN_OVERRIDE",
            "ATTENDANCE_SESSION_SUBMITTED",
            "ATTENDANCE_SESSION_LOCKED",
            "ATTENDANCE_SESSION_UNLOCKED",
            "CARD_SCAN_BLOCKED_CONSENT",
            "STUDENT_ENROLLED",
            "STUDENT_ENROLMENT_TRANSFERRED",
            "STUDENT_ENROLMENT_WITHDRAWN",
            "PARENT_STUDENT_LINKED",
            "PARENT_STUDENT_LINK_REVOKED",
        }
        for item in all_items:
            assert str(item["entity_type"]).lower() not in forbidden_entity_types
            assert str(item["action"]) not in forbidden_actions
            if str(item["entity_type"]).lower() != "school":
                assert item["school_entity_id"] is None

        # Zero student PII, attendance values, card codes, or internal staff text may appear.
        for sensitive in (
            student_id,
            parent_id,
            teacher_id,
            sec_a_id,
            sec_b_id,
            rec_id,
            sess_id,
            enr_id,
            student_name,
            student_adm,
            card_code,
            act_code,
            student_email,
            student_phone,
            parent_name,
            parent_email,
            teacher_email,
            admin_pw,
            teacher_pw,
            parent_pw,
            student_pw,
            ver_tok,
            t_inv_tok,
            p_inv_tok,
            internal_remark,
            internal_corr_reason,
            internal_late_reason,
            "PRESENT",
            "ABSENT",
            "EXCUSED",
            "CARD_SCAN",
            "CONSENT_PENDING",
            "SUBMITTED",
            "LOCKED",
            "WITHDRAWN",
            "teacher_cutoff_floor_date",
            "student_name",
            "parent_name",
        ):
            assert sensitive not in serialized, f"Leaked into platform audit logs: {sensitive}"

    # Direct unit defense-in-depth check on synthetic Phase 3 / unknown entity audit rows.
    for synthetic_type, synthetic_action, state in (
        (
            "attendance_record",
            "ATTENDANCE_CORRECTED",
            {"status": "ABSENT", "correction_reason": "Sensitive note", "student_card_code": "X-1"},
        ),
        (
            "student_enrolment",
            "STUDENT_ENROLMENT_WITHDRAWN",
            {"status": "WITHDRAWN", "reason": "Medical leave"},
        ),
        (
            "unknown_future_entity",
            "FUTURE_ACTION",
            {"status": "LEAKED", "reason": "Private"},
        ),
    ):
        row = AuditLog(
            id=uuid.uuid4(),
            school_id=uuid.uuid4(),
            action=synthetic_action,
            entity_type=synthetic_type,
            entity_id=uuid.uuid4(),
            before_state=state,
            after_state=state,
            created_at=datetime.now(UTC),
        )
        assert _extract_non_pii_platform_metadata(row) is None


def test_application_logs_contain_no_card_codes_passwords_tokens_or_student_pii(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Application and console logs must never print card codes, credentials, tokens, or PII."""
    tag = _uid_tag().lower()
    school_code = f"LGP_{_uid_tag()}"
    admin_pw = f"AdminLog!{secrets.token_hex(6)}"
    wrong_pw = f"WrongSecret!{secrets.token_hex(6)}"
    teacher_pw = f"TeacherLog!{secrets.token_hex(6)}"
    parent_pw = f"ParentLog!{secrets.token_hex(6)}"
    student_pw = f"StuLog!{secrets.token_hex(6)}"
    student_name = f"Rohan LogGuard {tag}"
    student_adm = f"ADM-LOG-{tag[:5]}"
    student_email = f"rohan_{tag}@student.test"
    student_phone = f"+9197{_digits8()}"
    admin_email = f"admin_{tag}@schoollog.test"
    teacher_email = f"tch_{tag}@schoollog.test"
    parent_email = f"par_{tag}@schoollog.test"
    internal_remark = f"Private log check remark {tag}"
    internal_corr_reason = f"Private correction text {tag}"

    caplog.set_level(logging.DEBUG)

    email_adapter = InMemoryTestEmailAdapter(app_env="test")
    app = create_app(
        pg_runtime_settings,
        session_factory=pg_session_factory,
        email_adapter=email_adapter,
    )

    # Also register a temporary boom route to prove 500 logs omit SQL parameter values.
    @app.get("/api/v1/_test/privacy-boom")
    def trigger_boom_with_sensitive_args() -> None:
        raise RuntimeError(
            f"[SQL: INSERT] [parameters: {{'card_code': 'SENSITIVE-{tag}', "
            f"'full_name': '{student_name}', 'token': 'raw_boom_token_{tag}'}}]"
        )

    sa_email, sa_pw = _seed_super_admin(pg_session_factory)
    tokens_and_codes: list[str] = []

    with TestClient(app, raise_server_exceptions=False) as client:
        sa_login = _login(
            client,
            school_code=None,
            role="SUPER_ADMIN",
            password=sa_pw,
            email=sa_email,
        )
        sa_tok = str(sa_login["access_token"])
        tokens_and_codes.append(sa_tok)
        sa_hdr = {"Authorization": f"Bearer {sa_tok}"}

        reg = client.post(
            "/api/v1/auth/register-school",
            json={
                "school_name": f"Log Privacy School {school_code}",
                "school_code": school_code,
                "city": "Pune",
                "state": "Maharashtra",
                "admin_full_name": "Admin Log",
                "admin_email": admin_email,
                "admin_phone": f"+9191{_digits8()}",
                "password": admin_pw,
            },
        )
        assert reg.status_code == 201
        school_id = reg.json()["school_id"]
        ver_tok = _extract_token(email_adapter.sent_messages[-1].body_text)
        tokens_and_codes.append(ver_tok)
        assert client.post("/api/v1/auth/verify-email", json={"token": ver_tok}).status_code == 200
        assert (
            client.post(
                f"/api/v1/platform/schools/{school_id}/approve",
                json={"identity_verified_note": "Log check"},
                headers=sa_hdr,
            ).status_code
            == 200
        )

        admin_login = _login(
            client,
            school_code=school_code,
            role="SCHOOL_ADMIN",
            password=admin_pw,
            email=admin_email,
        )
        admin_tok = str(admin_login["access_token"])
        admin_rt = str(admin_login["refresh_token"])
        tokens_and_codes.extend([admin_tok, admin_rt])
        admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

        # Trigger teacher + parent invites, wrong login, student provisioning + card login.
        assert (
            client.post(
                "/api/v1/school/invites",
                json={"email": teacher_email, "role": "TEACHER", "full_name": "Teacher Log"},
                headers=admin_hdr,
            ).status_code
            == 201
        )
        t_tok = _extract_token(email_adapter.sent_messages[-1].body_text)
        tokens_and_codes.append(t_tok)
        assert (
            client.post(
                "/api/v1/auth/accept-invite",
                json={
                    "token": t_tok,
                    "full_name": "Teacher Log",
                    "new_password": teacher_pw,
                },
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/api/v1/school/invites",
                json={"email": parent_email, "role": "PARENT", "full_name": "Parent Log"},
                headers=admin_hdr,
            ).status_code
            == 201
        )
        p_tok = _extract_token(email_adapter.sent_messages[-1].body_text)
        tokens_and_codes.append(p_tok)
        p_acc = client.post(
            "/api/v1/auth/accept-invite",
            json={
                "token": p_tok,
                "full_name": "Parent Log",
                "new_password": parent_pw,
            },
        )
        assert p_acc.status_code == 200
        parent_id = p_acc.json()["user_id"]

        stu_res = client.post(
            "/api/v1/school/students",
            json={
                "full_name": student_name,
                "admission_number": student_adm,
                "grade_level": 8,
                "email": student_email,
                "phone": student_phone,
            },
            headers=admin_hdr,
        )
        assert stu_res.status_code == 201
        student_id = stu_res.json()["student_id"]
        card_code = stu_res.json()["student_card_code"]
        act_code = stu_res.json()["activation_code"]
        tokens_and_codes.extend([card_code, act_code])

        assert (
            client.post(
                f"/api/v1/school/students/{student_id}/parents",
                json={"parent_id": parent_id, "relationship_type": "FATHER"},
                headers=admin_hdr,
            ).status_code
            == 201
        )
        p_login = _login(
            client,
            school_code=school_code,
            role="PARENT",
            password=parent_pw,
            email=parent_email,
        )
        p_access = str(p_login["access_token"])
        tokens_and_codes.append(p_access)
        p_hdr = {"Authorization": f"Bearer {p_access}"}
        for ctype in ("DATA_PROCESSING", "ATTENDANCE_CARD"):
            assert (
                client.post(
                    f"/api/v1/parent/children/{student_id}/consents",
                    json={"consent_type": ctype, "status": "GRANTED"},
                    headers=p_hdr,
                ).status_code
                == 201
            )

        assert (
            client.post(
                "/api/v1/auth/activate-student",
                json={
                    "student_card_code": card_code,
                    "activation_code": act_code,
                    "new_password": student_pw,
                },
            ).status_code
            == 200
        )

        # Wrong-password and valid card-code logins.
        assert (
            client.post(
                "/api/v1/auth/login",
                json={"student_card_code": card_code, "password": wrong_pw},
                headers={"X-Client-Platform": "mobile"},
            ).status_code
            == 401
        )
        stu_login = _login(
            client,
            school_code=school_code,
            role="STUDENT",
            password=student_pw,
            card_code=card_code,
        )
        stu_access = str(stu_login["access_token"])
        stu_rt = str(stu_login["refresh_token"])
        tokens_and_codes.extend([stu_access, stu_rt])
        stu_hdr = {"Authorization": f"Bearer {stu_access}"}

        # Assisted reset issuance and redemption (revokes earlier student token cleanly).
        reset_issue = client.post(
            f"/api/v1/parent/children/{student_id}/reset-password",
            headers=p_hdr,
        )
        assert reset_issue.status_code == 200
        reset_code = reset_issue.json()["reset_code"]
        student_pw2 = f"StuReset!{secrets.token_hex(6)}"
        tokens_and_codes.extend([reset_code, student_pw2])
        assert (
            client.post(
                "/api/v1/auth/redeem-assisted-reset",
                json={
                    "student_card_code": card_code,
                    "reset_code": reset_code,
                    "new_password": student_pw2,
                },
            ).status_code
            == 200
        )
        stu_login2 = _login(
            client,
            school_code=school_code,
            role="STUDENT",
            password=student_pw2,
            card_code=card_code,
        )
        stu_access2 = str(stu_login2["access_token"])
        stu_rt2 = str(stu_login2["refresh_token"])
        tokens_and_codes.extend([stu_access2, stu_rt2])
        stu_hdr = {"Authorization": f"Bearer {stu_access2}"}

        # Phase 3 marking & views (including validation errors and 500 boom handler).
        local_today = datetime.now(UTC).astimezone(ZoneInfo("Asia/Kolkata")).date()
        yr = client.post(
            "/api/v1/school/academic-years",
            json={
                "name": "2026-2027",
                "start_date": (local_today - timedelta(days=10)).isoformat(),
                "end_date": (local_today + timedelta(days=200)).isoformat(),
                "is_current": True,
            },
            headers=admin_hdr,
        ).json()
        cls = client.post(
            "/api/v1/school/classes",
            json={"name": "Class 8", "grade_level": 8},
            headers=admin_hdr,
        ).json()
        sec = client.post(
            "/api/v1/school/sections",
            json={"academic_year_id": yr["id"], "class_id": cls["id"], "name": "A"},
            headers=admin_hdr,
        ).json()
        t_login = _login(
            client,
            school_code=school_code,
            role="TEACHER",
            password=teacher_pw,
            email=teacher_email,
        )
        t_hdr = {"Authorization": f"Bearer {t_login['access_token']}"}
        tokens_and_codes.append(str(t_login["access_token"]))
        assert (
            client.post(
                f"/api/v1/school/sections/{sec['id']}/teachers",
                json={"teacher_id": t_login["user"]["id"], "assignment_role": "CLASS_TEACHER"},
                headers=admin_hdr,
            ).status_code
            == 201
        )
        assert (
            client.post(
                f"/api/v1/school/sections/{sec['id']}/enrolments",
                json={
                    "student_id": student_id,
                    "start_date": (local_today - timedelta(days=5)).isoformat(),
                },
                headers=admin_hdr,
            ).status_code
            == 201
        )
        scan_ok = client.post(
            f"/api/v1/teacher/sections/{sec['id']}/attendance/card-scan",
            json={"student_card_code": card_code, "attendance_date": local_today.isoformat()},
            headers=t_hdr,
        )
        assert scan_ok.status_code == 200
        assert (
            client.patch(
                f"/api/v1/teacher/attendance/records/{scan_ok.json()['id']}",
                json={
                    "status": "EXCUSED",
                    "remarks": internal_remark,
                    "correction_reason": internal_corr_reason,
                },
                headers=t_hdr,
            ).status_code
            == 200
        )
        assert client.get("/api/v1/student/attendance", headers=stu_hdr).status_code == 200

        boom_res = client.get("/api/v1/_test/privacy-boom")
        assert boom_res.status_code == 500
        assert f"SENSITIVE-{tag}" not in boom_res.text

    # Also test email dispatch failure path under FailingEmailAdapter.
    failing_app = create_app(
        pg_runtime_settings,
        session_factory=pg_session_factory,
        email_adapter=_FailingEmailAdapter(),
    )
    with TestClient(failing_app) as fail_client:
        fail_reg = fail_client.post(
            "/api/v1/auth/register-school",
            json={
                "school_name": f"Fail SMTP School {tag}",
                "school_code": f"FAIL_{_uid_tag()}",
                "city": "Delhi",
                "state": "Delhi",
                "admin_full_name": "Fail Admin",
                "admin_email": f"fail_{tag}@school.test",
                "admin_phone": f"+9196{_digits8()}",
                "password": admin_pw,
            },
        )
        assert fail_reg.status_code == 201
        assert fail_reg.json()["email_dispatched"] is False

    captured = capsys.readouterr()
    combined_logs = f"{caplog.text}\n{captured.out}\n{captured.err}"

    assert "error_type=RuntimeError" in combined_logs
    assert "error_type=ConnectionError" in combined_logs

    forbidden_log_values = [
        *tokens_and_codes,
        admin_pw,
        wrong_pw,
        teacher_pw,
        parent_pw,
        student_pw,
        sa_pw,
        student_name,
        student_adm,
        student_email,
        student_phone,
        internal_remark,
        internal_corr_reason,
        f"SENSITIVE-{tag}",
        f"raw_boom_token_{tag}",
    ]
    for secret_val in forbidden_log_values:
        assert secret_val not in combined_logs, f"Sensitive value leaked to logs: {secret_val}"
