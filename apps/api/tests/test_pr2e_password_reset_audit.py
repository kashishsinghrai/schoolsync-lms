"""PR 2E self-service reset, assisted student reset, and audit endpoint security tests.

All database tests execute against real PostgreSQL (schoolsync_test) connected as
the non-owner runtime role schoolsync_app.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import statistics
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.security import hash_password
from app.main import create_app
from app.models import (
    AuditLog,
    ConsentCaptureChannel,
    ConsentStatus,
    ConsentType,
    LinkStatus,
    ParentConsent,
    ParentStudent,
    PasswordResetToken,
    RefreshToken,
    RelationshipType,
    School,
    SchoolStatus,
    StudentProfile,
    User,
    UserRole,
)
from app.services.email import EmailMessage, InMemoryTestEmailAdapter


def _uid_tag() -> str:
    return uuid.uuid4().hex[:8].upper()


def _digits8() -> str:
    return str(uuid.uuid4().int % 100_000_000).zfill(8)


def _extract_reset_token(message: EmailMessage) -> str:
    for line in message.body_text.splitlines():
        if "token=" in line:
            parsed = urlparse(line.strip())
            values = parse_qs(parsed.query).get("token")
            if values:
                return values[0]
    raise AssertionError("Reset token URL not found in captured email.")


def _seed_school_principals(
    session_factory: sessionmaker[Session],
) -> dict[str, object]:
    """Seed approved school, admin, teacher, parent, linked consented active student."""
    tag = _uid_tag()
    school_code = f"PR2E_{tag}"
    admin_pw = "SchoolAdminPass!123"
    teacher_pw = "TeacherPass!123"
    parent_pw = "ParentPass!1234"
    student_pw = "StudentPass!12"
    sibling_pw = "SiblingPass!12"
    shared_guardian_email = f"shared_guardian_{tag.lower()}@school.test"
    admission_number = f"ADM-{tag}"
    card_code = f"SC-{school_code}-01"
    sibling_adm = f"ADM-SIB-{tag}"
    sibling_card = f"SC-{school_code}-02"
    now = datetime.now(UTC)

    with session_factory() as db:
        with db.begin():
            school = School(
                name=f"Reset Audit School {tag}",
                code=school_code,
                city="Pune",
                state="Maharashtra",
                status=SchoolStatus.APPROVED,
            )
            db.add(school)
            db.flush()

            admin = User(
                school_id=school.id,
                role=UserRole.SCHOOL_ADMIN,
                full_name=f"Admin {tag}",
                email=f"admin_{tag.lower()}@school.test",
                phone=f"+9191{_digits8()}",
                password_hash=hash_password(admin_pw),
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            teacher = User(
                school_id=school.id,
                role=UserRole.TEACHER,
                full_name=f"Teacher {tag}",
                email=f"teacher_{tag.lower()}@school.test",
                phone=f"+9192{_digits8()}",
                password_hash=hash_password(teacher_pw),
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            parent = User(
                school_id=school.id,
                role=UserRole.PARENT,
                full_name=f"Parent {tag}",
                email=f"parent_{tag.lower()}@school.test",
                phone=f"+9193{_digits8()}",
                password_hash=hash_password(parent_pw),
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            student = User(
                school_id=school.id,
                role=UserRole.STUDENT,
                full_name=f"Student {tag}",
                email=f"student_{tag.lower()}@school.test",
                username=f"stu_{tag.lower()}",
                password_hash=hash_password(student_pw),
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            sib1 = User(
                school_id=school.id,
                role=UserRole.STUDENT,
                full_name=f"Sibling One {tag}",
                email=shared_guardian_email,
                username=f"sib1_{tag.lower()}",
                password_hash=hash_password(sibling_pw),
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            sib2 = User(
                school_id=school.id,
                role=UserRole.STUDENT,
                full_name=f"Sibling Two {tag}",
                email=shared_guardian_email,
                username=f"sib2_{tag.lower()}",
                password_hash=hash_password(sibling_pw),
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            db.add_all([admin, teacher, parent, student, sib1, sib2])
            db.flush()

            db.add_all(
                [
                    StudentProfile(
                        school_id=school.id,
                        user_id=student.id,
                        admission_number=admission_number,
                        student_card_code=card_code,
                        grade_level=8,
                    ),
                    StudentProfile(
                        school_id=school.id,
                        user_id=sib1.id,
                        admission_number=sibling_adm,
                        student_card_code=sibling_card,
                        grade_level=5,
                    ),
                    StudentProfile(
                        school_id=school.id,
                        user_id=sib2.id,
                        admission_number=f"ADM-SIB2-{tag}",
                        student_card_code=f"SC-{school_code}-03",
                        grade_level=3,
                    ),
                ]
            )
            db.flush()

            db.add(
                ParentStudent(
                    school_id=school.id,
                    parent_id=parent.id,
                    student_id=student.id,
                    relationship_type=RelationshipType.MOTHER,
                    status=LinkStatus.ACTIVE,
                    verified_by_id=admin.id,
                )
            )
            db.flush()

            db.add(
                ParentConsent(
                    school_id=school.id,
                    parent_id=parent.id,
                    student_id=student.id,
                    consent_type=ConsentType.DATA_PROCESSING,
                    consent_version="v1.0",
                    status=ConsentStatus.GRANTED,
                    captured_via=ConsentCaptureChannel.WEB_PORTAL,
                    recorded_by_id=parent.id,
                    notes="Initial consent",
                )
            )
            db.flush()
            for obj in (school, admin, teacher, parent, student):
                db.refresh(obj)

    return {
        "tag": tag,
        "school": school,
        "school_code": school_code,
        "admin": admin,
        "admin_pw": admin_pw,
        "teacher": teacher,
        "teacher_pw": teacher_pw,
        "parent": parent,
        "parent_pw": parent_pw,
        "student": student,
        "student_pw": student_pw,
        "admission_number": admission_number,
        "card_code": card_code,
        "shared_guardian_email": shared_guardian_email,
    }


def _login_staff_or_parent(
    client: TestClient,
    *,
    school_code: str,
    role: str,
    email: str,
    password: str,
) -> dict[str, object]:
    res = client.post(
        "/api/v1/auth/login",
        json={
            "school_code": school_code,
            "role": role,
            "identifier_type": "email",
            "identifier": email,
            "password": password,
        },
        headers={"X-Client-Platform": "mobile"},
    )
    assert res.status_code == 200, res.text
    return dict(res.json())


def _login_student_card(
    client: TestClient,
    *,
    card_code: str,
    password: str,
) -> dict[str, object]:
    res = client.post(
        "/api/v1/auth/login",
        json={"student_card_code": card_code, "password": password},
        headers={"X-Client-Platform": "mobile"},
    )
    assert res.status_code == 200, res.text
    return dict(res.json())


def _seed_super_admin(session_factory: sessionmaker[Session]) -> tuple[User, str]:
    tag = _uid_tag()
    email = f"super_{tag.lower()}@platform.test"
    pw = "SuperAdminPass!123"
    now = datetime.now(UTC)
    with session_factory() as db:
        with db.begin():
            sa = User(
                school_id=None,
                role=UserRole.SUPER_ADMIN,
                full_name=f"Super {tag}",
                email=email,
                phone=f"+9199{_digits8()}",
                password_hash=hash_password(pw),
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            db.add(sa)
            db.flush()
            db.refresh(sa)
    return sa, pw


def test_forgot_and_reset_password_uniform_enumeration_and_timing(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Verify uniform responses, sibling email safety, consent gates, and revocation."""
    client, email_adapter, _, session_factory = pg_api_bundle
    data = _seed_school_principals(session_factory)
    school = data["school"]
    teacher = data["teacher"]
    parent = data["parent"]
    student = data["student"]
    admin = data["admin"]
    assert isinstance(school, School)
    assert isinstance(teacher, User)
    assert isinstance(parent, User)
    assert isinstance(student, User)
    assert isinstance(admin, User)
    assert teacher.email is not None
    assert parent.email is not None
    assert student.email is not None

    teacher_login = _login_staff_or_parent(
        client,
        school_code=school.code,
        role="TEACHER",
        email=teacher.email,
        password=str(data["teacher_pw"]),
    )
    old_teacher_access = str(teacher_login["access_token"])

    # Log count baseline before requests.
    before_emails = len(email_adapter.sent_messages)

    # 1. Unknown school, unknown user, role mismatch, unactivated user, shared sibling email.
    unactivated_email = f"unact_{_uid_tag().lower()}@school.test"
    with session_factory() as db:
        with db.begin():
            db.add(
                User(
                    school_id=school.id,
                    role=UserRole.TEACHER,
                    full_name="Unactivated Teacher",
                    email=unactivated_email,
                    password_hash=None,
                    activated_at=None,
                    is_active=True,
                    token_version=1,
                )
            )

    uniform_cases = [
        {"school_code": f"NOPE_{_uid_tag()}", "role": "TEACHER", "email": teacher.email},
        {
            "school_code": school.code,
            "role": "TEACHER",
            "email": f"missing_{_uid_tag()}@school.test",
        },
        {"school_code": school.code, "role": "PARENT", "email": teacher.email},
        {"school_code": school.code, "role": "TEACHER", "email": unactivated_email},
        {
            "school_code": school.code,
            "role": "STUDENT",
            "email": str(data["shared_guardian_email"]),
        },
    ]
    baseline_payload = client.post("/api/v1/auth/forgot-password", json=uniform_cases[0])
    assert baseline_payload.status_code == 200
    expected_body = baseline_payload.json()
    assert expected_body["accepted"] is True

    unknown_timings: list[float] = []
    for case in uniform_cases:
        t0 = time.perf_counter()
        res = client.post("/api/v1/auth/forgot-password", json=case)
        unknown_timings.append(time.perf_counter() - t0)
        assert res.status_code == 200, res.text
        assert res.json() == expected_body
    assert len(email_adapter.sent_messages) == before_emails

    # 2. Eligible active TEACHER gets exact same JSON body, plus email with reset token.
    known_timings: list[float] = []
    for _ in range(3):
        fresh_email_payload = {
            "school_code": school.code,
            "role": "TEACHER",
            "email": teacher.email,
        }
        t0 = time.perf_counter()
        res = client.post("/api/v1/auth/forgot-password", json=fresh_email_payload)
        known_timings.append(time.perf_counter() - t0)
        assert res.status_code == 200, res.text
        assert res.json() == expected_body

    # Assert timing stays in the same order of magnitude (dummy work matches real path).
    med_unknown = statistics.median(unknown_timings)
    med_known = statistics.median(known_timings)
    assert med_unknown >= med_known * 0.2, (
        "Suspicious forgot-password timing gap: "
        f"unknown={med_unknown:.4f}s vs known={med_known:.4f}s"
    )

    assert len(email_adapter.sent_messages) == before_emails + 3
    revoked_token = _extract_reset_token(email_adapter.sent_messages[-2])
    latest_token = _extract_reset_token(email_adapter.sent_messages[-1])
    assert revoked_token != latest_token

    # Earlier open token was revoked when newer reset was requested.
    new_teacher_pw = "TeacherReset!2026"
    stale_attempt = client.post(
        "/api/v1/auth/reset-password",
        json={"token": revoked_token, "new_password": new_teacher_pw},
    )
    assert stale_attempt.status_code == 400

    # Latest token succeeds, bumps token_version, revokes sessions, invalidates old JWT.
    reset_ok = client.post(
        "/api/v1/auth/reset-password",
        json={"token": latest_token, "new_password": new_teacher_pw},
    )
    assert reset_ok.status_code == 200, reset_ok.text
    assert reset_ok.json() == {"reset": True}

    me_old = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {old_teacher_access}"},
    )
    assert me_old.status_code == 401

    replay = client.post(
        "/api/v1/auth/reset-password",
        json={"token": latest_token, "new_password": "TeacherReset!2027"},
    )
    assert replay.status_code == 400

    # Old password fails; new password logs in.
    old_pw_login = client.post(
        "/api/v1/auth/login",
        json={
            "school_code": school.code,
            "role": "TEACHER",
            "identifier_type": "email",
            "identifier": teacher.email,
            "password": str(data["teacher_pw"]),
        },
        headers={"X-Client-Platform": "mobile"},
    )
    assert old_pw_login.status_code == 401
    _login_staff_or_parent(
        client,
        school_code=school.code,
        role="TEACHER",
        email=teacher.email,
        password=new_teacher_pw,
    )

    # 3. Expired self-service reset token (>30m) fails with 410 Gone.
    parent_req = client.post(
        "/api/v1/auth/forgot-password",
        json={"school_code": school.code, "role": "PARENT", "email": parent.email},
    )
    assert parent_req.status_code == 200
    exp_token = _extract_reset_token(email_adapter.sent_messages[-1])
    with session_factory() as db:
        with db.begin():
            tok_row = db.execute(
                select(PasswordResetToken)
                .where(PasswordResetToken.user_id == parent.id)
                .order_by(PasswordResetToken.created_at.desc())
            ).scalar_one()
            tok_row.expires_at = datetime.now(UTC) - timedelta(minutes=1)

    expired_res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": exp_token, "new_password": "ParentNewPass!99"},
    )
    assert expired_res.status_code == 410

    # 4. Student with revoked DATA_PROCESSING consent receives uniform 200 and NO reset email.
    parent_tok = str(
        _login_staff_or_parent(
            client,
            school_code=school.code,
            role="PARENT",
            email=parent.email,
            password=str(data["parent_pw"]),
        )["access_token"]
    )
    rev_res = client.post(
        f"/api/v1/parent/children/{student.id}/consents",
        json={
            "consent_type": "DATA_PROCESSING",
            "status": "REVOKED",
            "consent_version": "v1.0",
        },
        headers={"Authorization": f"Bearer {parent_tok}"},
    )
    assert rev_res.status_code == 201

    pre_consent_emails = len(email_adapter.sent_messages)
    stu_forgot = client.post(
        "/api/v1/auth/forgot-password",
        json={"school_code": school.code, "role": "STUDENT", "email": student.email},
    )
    assert stu_forgot.status_code == 200
    assert stu_forgot.json() == expected_body
    assert len(email_adapter.sent_messages) == pre_consent_emails


def test_forgot_and_reset_password_rate_limits_and_super_admin(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Verify SUPER_ADMIN self-service reset and per-account rate limits on forgot-password."""
    client, email_adapter, _, session_factory = pg_api_bundle
    sa, sa_pw = _seed_super_admin(session_factory)
    assert sa.email is not None

    sa_login = client.post(
        "/api/v1/platform/auth/login",
        json={"email": sa.email, "password": sa_pw},
        headers={"X-Client-Platform": "mobile"},
    )
    assert sa_login.status_code == 200, sa_login.text
    old_sa_access = str(sa_login.json()["access_token"])

    req = client.post(
        "/api/v1/auth/forgot-password",
        json={"role": "SUPER_ADMIN", "email": sa.email},
    )
    assert req.status_code == 200
    sa_reset_token = _extract_reset_token(email_adapter.sent_messages[-1])

    new_sa_pw = "SuperAdminNew!2026"
    rst = client.post(
        "/api/v1/auth/reset-password",
        json={"token": sa_reset_token, "new_password": new_sa_pw},
    )
    assert rst.status_code == 200, rst.text

    # Old SUPER_ADMIN token is immediately revoked.
    assert (
        client.get(
            "/api/v1/platform/schools",
            headers={"Authorization": f"Bearer {old_sa_access}"},
        ).status_code
        == 401
    )
    # Login works with new password.
    assert (
        client.post(
            "/api/v1/platform/auth/login",
            json={"email": sa.email, "password": new_sa_pw},
            headers={"X-Client-Platform": "mobile"},
        ).status_code
        == 200
    )

    # Trigger per-account 429 limit after 5 requests to the same non-existent account.
    tag = _uid_tag()
    bucket_email = f"rl_{tag.lower()}@school.test"
    for _ in range(5):
        ok = client.post(
            "/api/v1/auth/forgot-password",
            json={"school_code": f"SC_{tag}", "role": "TEACHER", "email": bucket_email},
        )
        assert ok.status_code == 200

    throttled = client.post(
        "/api/v1/auth/forgot-password",
        json={"school_code": f"SC_{tag}", "role": "TEACHER", "email": bucket_email},
    )
    assert throttled.status_code == 429
    assert throttled.headers.get("Retry-After") is not None


def test_assisted_student_reset_lifecycle_admin_and_parent(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Verify SCHOOL_ADMIN/PARENT issuance rules, unactivated/consent blocks, and redemption."""
    client, _, _, session_factory = pg_api_bundle
    data_a = _seed_school_principals(session_factory)
    data_b = _seed_school_principals(session_factory)

    school_a = data_a["school"]
    admin_a = data_a["admin"]
    teacher_a = data_a["teacher"]
    parent_a = data_a["parent"]
    student_a = data_a["student"]
    admin_b = data_b["admin"]
    school_b = data_b["school"]
    assert isinstance(school_a, School)
    assert isinstance(admin_a, User)
    assert isinstance(teacher_a, User)
    assert isinstance(parent_a, User)
    assert isinstance(student_a, User)
    assert isinstance(admin_b, User)
    assert isinstance(school_b, School)
    assert admin_a.email and teacher_a.email and parent_a.email and admin_b.email

    admin_a_tok = str(
        _login_staff_or_parent(
            client,
            school_code=school_a.code,
            role="SCHOOL_ADMIN",
            email=admin_a.email,
            password=str(data_a["admin_pw"]),
        )["access_token"]
    )
    teacher_a_tok = str(
        _login_staff_or_parent(
            client,
            school_code=school_a.code,
            role="TEACHER",
            email=teacher_a.email,
            password=str(data_a["teacher_pw"]),
        )["access_token"]
    )
    parent_a_tok = str(
        _login_staff_or_parent(
            client,
            school_code=school_a.code,
            role="PARENT",
            email=parent_a.email,
            password=str(data_a["parent_pw"]),
        )["access_token"]
    )
    admin_b_tok = str(
        _login_staff_or_parent(
            client,
            school_code=school_b.code,
            role="SCHOOL_ADMIN",
            email=admin_b.email,
            password=str(data_b["admin_pw"]),
        )["access_token"]
    )

    # 1. Provision an UNACTIVATED contact-less student and link parent_a + grant consent.
    prov = client.post(
        "/api/v1/school/students",
        json={
            "full_name": "Pending Student",
            "admission_number": f"PND-{_uid_tag()}",
            "grade_level": 4,
        },
        headers={"Authorization": f"Bearer {admin_a_tok}"},
    )
    assert prov.status_code == 201, prov.text
    pending_id = prov.json()["student_id"]
    pending_card = prov.json()["student_card_code"]

    assert (
        client.post(
            f"/api/v1/school/students/{pending_id}/parents",
            json={"parent_id": str(parent_a.id), "relationship_type": "MOTHER"},
            headers={"Authorization": f"Bearer {admin_a_tok}"},
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/api/v1/parent/children/{pending_id}/consents",
            json={
                "consent_type": "DATA_PROCESSING",
                "status": "GRANTED",
                "consent_version": "v1.0",
            },
            headers={"Authorization": f"Bearer {parent_a_tok}"},
        ).status_code
        == 201
    )

    # Assisted reset CANNOT be issued or redeemed for an unactivated student.
    adm_unact = client.post(
        f"/api/v1/school/students/{pending_id}/reset-password",
        headers={"Authorization": f"Bearer {admin_a_tok}"},
    )
    assert adm_unact.status_code == 409
    assert adm_unact.json()["error"]["code"] == "STUDENT_NOT_ACTIVATED"

    par_unact = client.post(
        f"/api/v1/parent/children/{pending_id}/reset-password",
        headers={"Authorization": f"Bearer {parent_a_tok}"},
    )
    assert par_unact.status_code == 409
    assert par_unact.json()["error"]["code"] == "STUDENT_NOT_ACTIVATED"

    red_unact = client.post(
        "/api/v1/auth/redeem-assisted-reset",
        json={
            "student_card_code": pending_card,
            "reset_code": "AAAA-BBBB",
            "new_password": "StudentPw!99",
        },
    )
    assert red_unact.status_code == 409
    assert red_unact.json()["error"]["code"] == "STUDENT_NOT_ACTIVATED"

    # 2. Authorization & cross-tenant IDOR checks on active student_a.
    assert (
        client.post(
            f"/api/v1/school/students/{student_a.id}/reset-password",
            headers={"Authorization": f"Bearer {teacher_a_tok}"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/parent/children/{student_a.id}/reset-password",
            headers={"Authorization": f"Bearer {teacher_a_tok}"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/school/students/{student_a.id}/reset-password",
            headers={"Authorization": f"Bearer {admin_b_tok}"},
        ).status_code
        == 404
    )

    # Unlinked or REVOKED parent gets 404.
    unlinked_pw = f"UnlinkedTest!{secrets.token_hex(6)}"
    with session_factory() as db:
        with db.begin():
            unlinked_parent = User(
                school_id=school_a.id,
                role=UserRole.PARENT,
                full_name="Unlinked Parent",
                email=f"unlinked_{_uid_tag().lower()}@school.test",
                password_hash=hash_password(unlinked_pw),
                email_verified_at=datetime.now(UTC),
                activated_at=datetime.now(UTC),
                is_active=True,
                token_version=1,
            )
            db.add(unlinked_parent)
            db.flush()
            unlinked_email = unlinked_parent.email
    assert unlinked_email is not None
    unlinked_tok = str(
        _login_staff_or_parent(
            client,
            school_code=school_a.code,
            role="PARENT",
            email=unlinked_email,
            password=unlinked_pw,
        )["access_token"]
    )
    assert (
        client.post(
            f"/api/v1/parent/children/{student_a.id}/reset-password",
            headers={"Authorization": f"Bearer {unlinked_tok}"},
        ).status_code
        == 404
    )

    # 3. Active student session exists, gets invalidated immediately when reset code is issued.
    stu_login = _login_student_card(
        client,
        card_code=str(data_a["card_code"]),
        password=str(data_a["student_pw"]),
    )
    old_stu_access = str(stu_login["access_token"])

    par_issue = client.post(
        f"/api/v1/parent/children/{student_a.id}/reset-password",
        headers={"Authorization": f"Bearer {parent_a_tok}"},
    )
    assert par_issue.status_code == 200, par_issue.text
    par_json = par_issue.json()
    parent_code = str(par_json["reset_code"])
    assert par_json["delivery_channel"] == "PARENT_ASSISTED"
    assert par_json["revoked_sessions"] >= 1

    # Immediate access token invalidation upon issuing assisted reset.
    assert (
        client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {old_stu_access}"},
        ).status_code
        == 401
    )

    # 4. Admin issues newer assisted reset -> revokes parent's open code.
    adm_issue = client.post(
        f"/api/v1/school/students/{student_a.id}/reset-password",
        headers={"Authorization": f"Bearer {admin_a_tok}"},
    )
    assert adm_issue.status_code == 200, adm_issue.text
    admin_code = str(adm_issue.json()["reset_code"])
    assert adm_issue.json()["delivery_channel"] == "ADMIN_ASSISTED"
    assert admin_code != parent_code

    # Parent's old code is revoked.
    stale_redeem = client.post(
        "/api/v1/auth/redeem-assisted-reset",
        json={
            "school_code": school_a.code,
            "admission_number": str(data_a["admission_number"]),
            "reset_code": parent_code,
            "new_password": "StudentChanged!1",
        },
    )
    assert stale_redeem.status_code == 400

    # Redeem with lowercase and stripped hyphen using admission number path.
    normalized_code = admin_code.replace("-", "").lower()
    new_stu_pw = "StudentNew!2026"
    ok_redeem = client.post(
        "/api/v1/auth/redeem-assisted-reset",
        json={
            "school_code": school_a.code,
            "admission_number": str(data_a["admission_number"]),
            "reset_code": normalized_code,
            "new_password": new_stu_pw,
        },
    )
    assert ok_redeem.status_code == 200, ok_redeem.text
    assert ok_redeem.json() == {"reset": True, "student_id": str(student_a.id)}

    # Replay after consumption returns 400.
    replay_redeem = client.post(
        "/api/v1/auth/redeem-assisted-reset",
        json={
            "student_card_code": str(data_a["card_code"]),
            "reset_code": admin_code,
            "new_password": "StudentAnother!1",
        },
    )
    assert replay_redeem.status_code == 400

    # Student logs in with new password cleanly.
    _login_student_card(client, card_code=str(data_a["card_code"]), password=new_stu_pw)

    # 5. Revoking consent blocks assisted reset issuance for both parent and admin.
    assert (
        client.post(
            f"/api/v1/parent/children/{student_a.id}/consents",
            json={
                "consent_type": "DATA_PROCESSING",
                "status": "REVOKED",
                "consent_version": "v1.0",
            },
            headers={"Authorization": f"Bearer {parent_a_tok}"},
        ).status_code
        == 201
    )
    par_no_consent = client.post(
        f"/api/v1/parent/children/{student_a.id}/reset-password",
        headers={"Authorization": f"Bearer {parent_a_tok}"},
    )
    assert par_no_consent.status_code == 403
    assert par_no_consent.json()["error"]["code"] == "CONSENT_REQUIRED"

    adm_no_consent = client.post(
        f"/api/v1/school/students/{student_a.id}/reset-password",
        headers={"Authorization": f"Bearer {admin_a_tok}"},
    )
    assert adm_no_consent.status_code == 403
    assert adm_no_consent.json()["error"]["code"] == "CONSENT_REQUIRED"


def test_assisted_reset_attempts_expiry_midflow_consent_and_concurrency(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Verify attempt lock, expiry, mid-flow consent guard, and concurrent redeem race."""
    app = create_app(
        pg_runtime_settings,
        session_factory=pg_session_factory,
        email_adapter=InMemoryTestEmailAdapter(app_env="test"),
    )
    data = _seed_school_principals(pg_session_factory)
    school = data["school"]
    parent = data["parent"]
    student = data["student"]
    assert isinstance(school, School)
    assert isinstance(parent, User)
    assert isinstance(student, User)
    assert parent.email is not None

    with TestClient(app) as client:
        parent_tok = str(
            _login_staff_or_parent(
                client,
                school_code=school.code,
                role="PARENT",
                email=parent.email,
                password=str(data["parent_pw"]),
            )["access_token"]
        )

        # 1. Mid-flow consent revocation blocks redemption without burning valid code.
        issued_1 = client.post(
            f"/api/v1/parent/children/{student.id}/reset-password",
            headers={"Authorization": f"Bearer {parent_tok}"},
        )
        assert issued_1.status_code == 200
        code_1 = str(issued_1.json()["reset_code"])

        assert (
            client.post(
                f"/api/v1/parent/children/{student.id}/consents",
                json={
                    "consent_type": "DATA_PROCESSING",
                    "status": "REVOKED",
                    "consent_version": "v1.0",
                },
                headers={"Authorization": f"Bearer {parent_tok}"},
            ).status_code
            == 201
        )
        mid_revoked = client.post(
            "/api/v1/auth/redeem-assisted-reset",
            json={
                "student_card_code": str(data["card_code"]),
                "reset_code": code_1,
                "new_password": "StudentMidFlow!1",
            },
        )
        assert mid_revoked.status_code == 403
        assert mid_revoked.json()["error"]["code"] == "CONSENT_REQUIRED"

        assert (
            client.post(
                f"/api/v1/parent/children/{student.id}/consents",
                json={
                    "consent_type": "DATA_PROCESSING",
                    "status": "GRANTED",
                    "consent_version": "v1.0",
                },
                headers={"Authorization": f"Bearer {parent_tok}"},
            ).status_code
            == 201
        )
        after_regrant = client.post(
            "/api/v1/auth/redeem-assisted-reset",
            json={
                "student_card_code": str(data["card_code"]),
                "reset_code": code_1,
                "new_password": "StudentMidFlow!1",
            },
        )
        assert after_regrant.status_code == 200

        # 2. Five wrong guesses lock the code; issuing+redeeming a newer code is not masked.
        issued_2 = client.post(
            f"/api/v1/parent/children/{student.id}/reset-password",
            headers={"Authorization": f"Bearer {parent_tok}"},
        )
        assert issued_2.status_code == 200
        code_2 = str(issued_2.json()["reset_code"])

        for _ in range(4):
            wrong = client.post(
                "/api/v1/auth/redeem-assisted-reset",
                json={
                    "student_card_code": str(data["card_code"]),
                    "reset_code": "ZZZZ-ZZZZ",
                    "new_password": "StudentAttempt!1",
                },
            )
            assert wrong.status_code == 400

        fifth = client.post(
            "/api/v1/auth/redeem-assisted-reset",
            json={
                "student_card_code": str(data["card_code"]),
                "reset_code": "ZZZZ-ZZZZ",
                "new_password": "StudentAttempt!1",
            },
        )
        assert fifth.status_code in {400, 403}

        locked = client.post(
            "/api/v1/auth/redeem-assisted-reset",
            json={
                "student_card_code": str(data["card_code"]),
                "reset_code": code_2,
                "new_password": "StudentAttempt!1",
            },
        )
        assert locked.status_code == 403
        assert locked.json()["error"]["code"] == "CODE_LOCKED_MAX_ATTEMPTS"

        # Issue code_3, redeem it cleanly, and confirm replay gives 400 (not masked by code_2).
        issued_3 = client.post(
            f"/api/v1/parent/children/{student.id}/reset-password",
            headers={"Authorization": f"Bearer {parent_tok}"},
        )
        assert issued_3.status_code == 200
        code_3 = str(issued_3.json()["reset_code"])
        assert (
            client.post(
                "/api/v1/auth/redeem-assisted-reset",
                json={
                    "student_card_code": str(data["card_code"]),
                    "reset_code": code_3,
                    "new_password": "StudentFresh!2026",
                },
            ).status_code
            == 200
        )
        replay_3 = client.post(
            "/api/v1/auth/redeem-assisted-reset",
            json={
                "student_card_code": str(data["card_code"]),
                "reset_code": code_3,
                "new_password": "StudentFresh!2026",
            },
        )
        assert replay_3.status_code == 400
        assert replay_3.json()["error"]["code"] == "INVALID_RESET_CODE"

        # 3. Expired assisted reset (>2h) fails cleanly with 410 Gone.
        issued_4 = client.post(
            f"/api/v1/parent/children/{student.id}/reset-password",
            headers={"Authorization": f"Bearer {parent_tok}"},
        )
        assert issued_4.status_code == 200
        code_4 = str(issued_4.json()["reset_code"])
        with pg_session_factory() as db:
            with db.begin():
                tok4 = db.execute(
                    select(PasswordResetToken)
                    .where(PasswordResetToken.user_id == student.id)
                    .order_by(PasswordResetToken.created_at.desc(), PasswordResetToken.id.desc())
                ).scalars().first()
                assert tok4 is not None
                tok4.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        exp_resp = client.post(
            "/api/v1/auth/redeem-assisted-reset",
            json={
                "student_card_code": str(data["card_code"]),
                "reset_code": code_4,
                "new_password": "StudentExpired!1",
            },
        )
        assert exp_resp.status_code == 410

        # 4. Concurrent valid redeems on isolated student: strictly 1 succeeds, others return 400.
        race_data = _seed_school_principals(pg_session_factory)
        race_school = race_data["school"]
        race_parent = race_data["parent"]
        race_student = race_data["student"]
        assert isinstance(race_school, School)
        assert isinstance(race_parent, User)
        assert isinstance(race_student, User)
        assert race_parent.email is not None

        race_parent_tok = str(
            _login_staff_or_parent(
                client,
                school_code=race_school.code,
                role="PARENT",
                email=race_parent.email,
                password=str(race_data["parent_pw"]),
            )["access_token"]
        )
        issued_5 = client.post(
            f"/api/v1/parent/children/{race_student.id}/reset-password",
            headers={"Authorization": f"Bearer {race_parent_tok}"},
        )
        assert issued_5.status_code == 200
        code_5 = str(issued_5.json()["reset_code"])

        # 5. Concurrent wrong attempts on a third isolated student burn at 5 cleanly.
        lock_data = _seed_school_principals(pg_session_factory)
        lock_school = lock_data["school"]
        lock_parent = lock_data["parent"]
        lock_student = lock_data["student"]
        assert isinstance(lock_school, School)
        assert isinstance(lock_parent, User)
        assert isinstance(lock_student, User)
        assert lock_parent.email is not None

        lock_parent_tok = str(
            _login_staff_or_parent(
                client,
                school_code=lock_school.code,
                role="PARENT",
                email=lock_parent.email,
                password=str(lock_data["parent_pw"]),
            )["access_token"]
        )
        issued_6 = client.post(
            f"/api/v1/parent/children/{lock_student.id}/reset-password",
            headers={"Authorization": f"Bearer {lock_parent_tok}"},
        )
        assert issued_6.status_code == 200
        code_6 = str(issued_6.json()["reset_code"])

    # Clear IP rate-limit bucket so parallel calls don't race against shared client IP noise.
    with pg_session_factory() as db:
        with db.begin():
            db.execute(
                text("DELETE FROM auth_rate_limits WHERE bucket_key = :h"),
                {"h": hashlib.sha256(b"testclient").hexdigest()},
            )

    barrier = Barrier(4)

    def _race_redeem(idx: int) -> int:
        with TestClient(app) as tclient:
            barrier.wait()
            res = tclient.post(
                "/api/v1/auth/redeem-assisted-reset",
                json={
                    "student_card_code": str(race_data["card_code"]),
                    "reset_code": code_5,
                    "new_password": f"StudentRace{idx}!12",
                },
            )
            return res.status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        statuses = list(pool.map(_race_redeem, range(4)))

    assert sorted(statuses) == [200, 400, 400, 400], f"Unexpected race statuses: {statuses}"

    wrong_barrier = Barrier(6)

    def _race_wrong(idx: int) -> int:
        with TestClient(app) as tclient:
            wrong_barrier.wait()
            res = tclient.post(
                "/api/v1/auth/redeem-assisted-reset",
                json={
                    "student_card_code": str(lock_data["card_code"]),
                    "reset_code": f"ZZZZ-ZZ{idx}9",
                    "new_password": "StudentLock!12",
                },
            )
            return res.status_code

    with ThreadPoolExecutor(max_workers=6) as pool:
        wrong_statuses = list(pool.map(_race_wrong, range(6)))

    assert all(code in {400, 403} for code in wrong_statuses), (
        f"Unexpected concurrent wrong-attempt statuses: {wrong_statuses}"
    )

    with TestClient(app) as verify_client:
        post_lock = verify_client.post(
            "/api/v1/auth/redeem-assisted-reset",
            json={
                "student_card_code": str(lock_data["card_code"]),
                "reset_code": code_6,
                "new_password": "StudentLock!12",
            },
        )
        assert post_lock.status_code == 403
        assert post_lock.json()["error"]["code"] == "CODE_LOCKED_MAX_ATTEMPTS"

    # Verify DB RefreshTokens created earlier remain revoked cleanly.
    with pg_session_factory() as db:
        active_rt = db.execute(
            select(RefreshToken).where(
                RefreshToken.user_id == student.id,
                RefreshToken.revoked_at.is_(None),
            )
        ).scalars().all()
        assert active_rt == []
        tok6_row = db.execute(
            select(PasswordResetToken)
            .where(PasswordResetToken.user_id == lock_student.id)
            .order_by(PasswordResetToken.created_at.desc(), PasswordResetToken.id.desc())
        ).scalars().first()
        assert tok6_row is not None
        assert tok6_row.attempt_count == 5
        assert tok6_row.revoked_at is not None


def test_audit_log_endpoints_isolation_pii_and_redaction(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Verify tenant isolation, pagination, secret redaction, and non-PII platform logs."""
    client, _, _, session_factory = pg_api_bundle
    data_a = _seed_school_principals(session_factory)
    data_b = _seed_school_principals(session_factory)
    sa, sa_pw = _seed_super_admin(session_factory)

    school_a = data_a["school"]
    admin_a = data_a["admin"]
    teacher_a = data_a["teacher"]
    parent_a = data_a["parent"]
    student_a = data_a["student"]
    school_b = data_b["school"]
    admin_b = data_b["admin"]
    assert isinstance(school_a, School)
    assert isinstance(admin_a, User)
    assert isinstance(teacher_a, User)
    assert isinstance(parent_a, User)
    assert isinstance(student_a, User)
    assert isinstance(school_b, School)
    assert isinstance(admin_b, User)
    assert admin_a.email and teacher_a.email and parent_a.email and admin_b.email and sa.email

    admin_a_tok = str(
        _login_staff_or_parent(
            client,
            school_code=school_a.code,
            role="SCHOOL_ADMIN",
            email=admin_a.email,
            password=str(data_a["admin_pw"]),
        )["access_token"]
    )
    teacher_a_tok = str(
        _login_staff_or_parent(
            client,
            school_code=school_a.code,
            role="TEACHER",
            email=teacher_a.email,
            password=str(data_a["teacher_pw"]),
        )["access_token"]
    )
    parent_a_tok = str(
        _login_staff_or_parent(
            client,
            school_code=school_a.code,
            role="PARENT",
            email=parent_a.email,
            password=str(data_a["parent_pw"]),
        )["access_token"]
    )
    admin_b_tok = str(
        _login_staff_or_parent(
            client,
            school_code=school_b.code,
            role="SCHOOL_ADMIN",
            email=admin_b.email,
            password=str(data_b["admin_pw"]),
        )["access_token"]
    )
    sa_login = client.post(
        "/api/v1/platform/auth/login",
        json={"email": sa.email, "password": sa_pw},
        headers={"X-Client-Platform": "mobile"},
    )
    assert sa_login.status_code == 200
    sa_tok = str(sa_login.json()["access_token"])

    # Generate real audited events across School A, School B, and platform.
    assert (
        client.post(
            f"/api/v1/school/students/{student_a.id}/reset-password",
            headers={"Authorization": f"Bearer {admin_a_tok}"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/parent/children/{student_a.id}/consents",
            json={"consent_type": "DATA_PROCESSING", "status": "GRANTED"},
            headers={"Authorization": f"Bearer {parent_a_tok}"},
        ).status_code
        == 201
    )
    student_b = data_b["student"]
    parent_b = data_b["parent"]
    assert isinstance(student_b, User)
    assert isinstance(parent_b, User)
    assert (
        client.post(
            f"/api/v1/school/students/{student_b.id}/reset-password",
            headers={"Authorization": f"Bearer {admin_b_tok}"},
        ).status_code
        == 200
    )

    # Append synthetic audit rows via runtime INSERT to test secret redaction, cross-school
    # name scoping, and non-PII platform allowlist.
    with session_factory() as db:
        with db.begin():
            db.add_all(
                [
                    AuditLog(
                        school_id=school_a.id,
                        actor_user_id=admin_a.id,
                        actor_role="SCHOOL_ADMIN",
                        action="TEST_REDACTION_CHECK",
                        entity_type="USER",
                        entity_id=student_a.id,
                        before_state={"password_hash": "raw_argon2", "safe_note": "alpha"},
                        after_state={"reset_token": "leak_me_not", "secret": "s3cr3t"},
                    ),
                    AuditLog(
                        school_id=school_a.id,
                        actor_user_id=admin_a.id,
                        actor_role="SCHOOL_ADMIN",
                        action="CROSS_SCHOOL_NAME_PROBE",
                        entity_type="parent_consent",
                        entity_id=None,
                        after_state={
                            "student_id": str(student_b.id),
                            "parent_id": str(parent_b.id),
                        },
                    ),
                    AuditLog(
                        school_id=None,
                        actor_user_id=sa.id,
                        actor_role="SUPER_ADMIN",
                        action="PLATFORM_SECRET_CHECK",
                        entity_type="SCHOOL",
                        entity_id=school_a.id,
                        ip_address="203.0.113.42",
                        user_agent="PrivateBrowser/1.0",
                        after_state={
                            "status": "APPROVED",
                            "school_code": school_a.code,
                            "student_email": "pii_student@school.test",
                            "token": "topsecret_token",
                        },
                    ),
                ]
            )

    # 1. RBAC guards.
    for non_admin_tok in (teacher_a_tok, parent_a_tok, sa_tok):
        assert (
            client.get(
                "/api/v1/school/audit-logs",
                headers={"Authorization": f"Bearer {non_admin_tok}"},
            ).status_code
            == 403
        )
    for non_sa_tok in (admin_a_tok, teacher_a_tok, parent_a_tok):
        assert (
            client.get(
                "/api/v1/platform/audit-logs",
                headers={"Authorization": f"Bearer {non_sa_tok}"},
            ).status_code
            == 403
        )

    # 2. School A admin audit logs: strict tenant scope, pagination, filtering, secret redaction.
    page1 = client.get(
        "/api/v1/school/audit-logs?limit=2&offset=0",
        headers={"Authorization": f"Bearer {admin_a_tok}"},
    )
    assert page1.status_code == 200, page1.text
    p1_json = page1.json()
    assert p1_json["limit"] == 2
    assert p1_json["offset"] == 0
    assert p1_json["total"] >= 2
    assert len(p1_json["items"]) <= 2

    all_a = client.get(
        "/api/v1/school/audit-logs?limit=100&offset=0",
        headers={"Authorization": f"Bearer {admin_a_tok}"},
    )
    assert all_a.status_code == 200
    items_a = all_a.json()["items"]
    assert all(item["school_id"] == str(school_a.id) for item in items_a)
    assert str(school_b.id) not in all_a.text
    assert "PLATFORM_SECRET_CHECK" not in all_a.text

    # School A consent/link rows include scoped student_name & parent_name; foreign IDs stay null.
    consent_logs = [item for item in items_a if item["action"] == "PARENT_CONSENT_RECORDED"]
    assert len(consent_logs) == 1
    assert consent_logs[0]["student_name"] == student_a.full_name
    assert consent_logs[0]["parent_name"] == parent_a.full_name

    cross_probe_logs = [item for item in items_a if item["action"] == "CROSS_SCHOOL_NAME_PROBE"]
    assert len(cross_probe_logs) == 1
    assert cross_probe_logs[0]["student_name"] is None
    assert cross_probe_logs[0]["parent_name"] is None

    filtered_redacted = client.get(
        "/api/v1/school/audit-logs?action=TEST_REDACTION_CHECK",
        headers={"Authorization": f"Bearer {admin_a_tok}"},
    )
    assert filtered_redacted.status_code == 200
    red_items = filtered_redacted.json()["items"]
    assert len(red_items) == 1
    assert red_items[0]["student_name"] == student_a.full_name
    # Assert the audit redactor replaced sensitive keys with its literal "[REDACTED]" placeholder.
    assert red_items[0]["before_state"]["password_hash"] == "[REDACTED]"  # noqa: S105
    assert red_items[0]["before_state"]["safe_note"] == "alpha"
    assert red_items[0]["after_state"]["reset_token"] == "[REDACTED]"  # noqa: S105
    assert red_items[0]["after_state"]["secret"] == "[REDACTED]"  # noqa: S105

    # 3. Platform audit logs: SUPER_ADMIN gets metadata only, zero student/parent PII or secrets.
    plat_res = client.get(
        "/api/v1/platform/audit-logs?limit=50&offset=0",
        headers={"Authorization": f"Bearer {sa_tok}"},
    )
    assert plat_res.status_code == 200, plat_res.text
    plat_body = plat_res.text
    plat_json = plat_res.json()
    assert plat_json["total"] >= 2

    # Personal student/parent/staff identifiers and raw secrets must NEVER appear.
    forbidden_strings = (
        student_a.email or "",
        student_a.full_name,
        parent_a.email or "",
        parent_a.full_name,
        student_b.full_name,
        parent_b.full_name,
        str(data_a["admission_number"]),
        str(data_a["card_code"]),
        "pii_student@school.test",
        "topsecret_token",
        "raw_argon2",
        "203.0.113.42",
        "PrivateBrowser/1.0",
    )
    for forbidden in forbidden_strings:
        if forbidden:
            assert forbidden not in plat_body, (
                f"Leaked sensitive value in platform audit: {forbidden}"
            )

    serialized_items = json.dumps(plat_json["items"])
    for forbidden_key in (
        '"actor_user_id"',
        '"ip_address"',
        '"user_agent"',
        '"before_state"',
        '"student_name"',
        '"parent_name"',
    ):
        assert forbidden_key not in serialized_items
