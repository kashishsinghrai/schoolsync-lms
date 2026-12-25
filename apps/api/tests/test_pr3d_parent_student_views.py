"""PR 3D real PostgreSQL parent child attendance and student self-view security tests.

All runtime checks execute against real PostgreSQL (``schoolsync_test``) connected as
the non-owner ``schoolsync_app`` database role.
"""

from __future__ import annotations

import secrets
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.security import create_access_token, generate_student_card_code, hash_password
from app.main import create_app
from app.models import (
    AcademicYear,
    AttendanceCaptureMode,
    AttendanceConsentState,
    AttendanceRecord,
    AttendanceSession,
    AttendanceSessionStatus,
    AttendanceStatus,
    ConsentCaptureChannel,
    ConsentStatus,
    ConsentType,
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
from app.services.academic_setup import compute_teacher_edit_deadline
from app.services.bootstrap import bootstrap_super_admin
from app.services.email import InMemoryTestEmailAdapter


def _uid_tag() -> str:
    """Return short unique uppercase tag for isolated fixture values."""
    return uuid.uuid4().hex[:8].upper()


def _digits8() -> str:
    """Return 8 pseudo-random numeric digits for synthetic test phone numbers."""
    return f"{secrets.randbelow(90000000) + 10000000}"


@pytest.fixture
def pg_api_bundle(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
) -> tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]]:
    """Yield TestClient connected to real PostgreSQL test DB and in-memory email adapter."""
    email_adapter = InMemoryTestEmailAdapter(app_env="test")
    app = create_app(
        pg_runtime_settings,
        session_factory=pg_session_factory,
        email_adapter=email_adapter,
    )
    with TestClient(app) as client:
        yield client, email_adapter, pg_runtime_settings, pg_session_factory


def _login_hdr(
    client: TestClient,
    *,
    school_code: str,
    role: str,
    email: str | None = None,
    admission_number: str | None = None,
    password: str,
) -> dict[str, str]:
    """Authenticate a school user via mobile login and return Bearer header."""
    if admission_number is not None:
        payload: dict[str, str] = {
            "school_code": school_code,
            "admission_number": admission_number,
            "password": password,
        }
    else:
        if email is None:
            raise ValueError("email is required for non-student login.")
        payload = {
            "school_code": school_code,
            "role": role,
            "identifier_type": "email",
            "identifier": email,
            "password": password,
        }
    res = client.post(
        "/api/v1/auth/login",
        json=payload,
        headers={"X-Client-Platform": "mobile"},
    )
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _seed_super_admin_headers(
    client: TestClient,
    session_factory: sessionmaker[Session],
) -> dict[str, str]:
    """Ensure a SUPER_ADMIN exists and return mobile Bearer headers."""
    sa_pw = f"PlatformSa!{secrets.token_hex(8)}"
    with session_factory() as db:
        with db.begin():
            existing = db.execute(
                select(User).where(User.role == UserRole.SUPER_ADMIN).limit(1)
            ).scalar_one_or_none()
            if existing is None:
                sa = bootstrap_super_admin(
                    db,
                    email=f"sa_{_uid_tag().lower()}@schoolsync.test",
                    full_name="Platform Admin",
                    password=sa_pw,
                )
            else:
                existing.password_hash = hash_password(sa_pw)
                sa = existing
            sa_email = sa.email
    res = client.post(
        "/api/v1/platform/auth/login",
        json={"email": sa_email, "password": sa_pw},
        headers={"X-Client-Platform": "mobile"},
    )
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _seed_parent_student_fixture(
    session_factory: sessionmaker[Session],
    *,
    timezone: str = "Asia/Kolkata",
) -> dict[str, Any]:
    """Seed two isolated schools with sections, parents, teachers, and consented students."""
    tag = _uid_tag().lower()
    code_a = f"PV_{_uid_tag()}"
    code_b = f"PVB_{_uid_tag()}"
    pw = f"ViewTest!{secrets.token_hex(6)}"
    pw_hash = hash_password(pw)
    now = datetime.now(UTC)
    local_today = now.astimezone(ZoneInfo(timezone)).date()
    year_start = local_today - timedelta(days=120)
    year_end = local_today + timedelta(days=200)

    with session_factory() as db:
        with db.begin():
            school_a = School(
                name=f"Parent View School {code_a}",
                code=code_a,
                city="Pune",
                state="Maharashtra",
                timezone=timezone,
                status=SchoolStatus.APPROVED,
            )
            school_b = School(
                name=f"Other School {code_b}",
                code=code_b,
                city="Kochi",
                state="Kerala",
                timezone=timezone,
                status=SchoolStatus.APPROVED,
            )
            db.add_all([school_a, school_b])
            db.flush()

            adm_s1 = f"ADM-{tag[:4]}-101"
            adm_s2 = f"ADM-{tag[:4]}-102"
            adm_s3 = f"ADM-{tag[:4]}-103"
            adm_sb = f"ADM-{tag[:4]}-B01"

            admin_a = User(
                school_id=school_a.id,
                role=UserRole.SCHOOL_ADMIN,
                full_name="Principal A",
                email=f"admin_{tag}@schoola.test",
                phone=f"+9191{_digits8()}",
                password_hash=pw_hash,
                email_verified_at=now,
                is_active=True,
                activated_at=now,
            )
            teacher_a = User(
                school_id=school_a.id,
                role=UserRole.TEACHER,
                full_name="Teacher A",
                email=f"teacher_{tag}@schoola.test",
                phone=f"+9192{_digits8()}",
                password_hash=pw_hash,
                email_verified_at=now,
                is_active=True,
                activated_at=now,
            )
            parent_1 = User(
                school_id=school_a.id,
                role=UserRole.PARENT,
                full_name="Parent One",
                email=f"p1_{tag}@schoola.test",
                phone=f"+9193{_digits8()}",
                password_hash=pw_hash,
                email_verified_at=now,
                is_active=True,
                activated_at=now,
            )
            parent_2 = User(
                school_id=school_a.id,
                role=UserRole.PARENT,
                full_name="Parent Two",
                email=f"p2_{tag}@schoola.test",
                phone=f"+9194{_digits8()}",
                password_hash=pw_hash,
                email_verified_at=now,
                is_active=True,
                activated_at=now,
            )
            parent_b = User(
                school_id=school_b.id,
                role=UserRole.PARENT,
                full_name="Parent School B",
                email=f"pb_{tag}@schoolb.test",
                phone=f"+9195{_digits8()}",
                password_hash=pw_hash,
                email_verified_at=now,
                is_active=True,
                activated_at=now,
            )

            s1 = User(
                school_id=school_a.id,
                role=UserRole.STUDENT,
                full_name="Riya Primary Student",
                username=adm_s1,
                password_hash=pw_hash,
                is_active=True,
                activated_at=now,
            )
            s2 = User(
                school_id=school_a.id,
                role=UserRole.STUDENT,
                full_name="Aarav Rao Sibling Peer",
                username=adm_s2,
                password_hash=pw_hash,
                is_active=True,
                activated_at=now,
            )
            s3 = User(
                school_id=school_a.id,
                role=UserRole.STUDENT,
                full_name="Kabir Second Child",
                username=adm_s3,
                password_hash=pw_hash,
                is_active=True,
                activated_at=now,
            )
            sb = User(
                school_id=school_b.id,
                role=UserRole.STUDENT,
                full_name="Maya School B Student",
                username=adm_sb,
                password_hash=pw_hash,
                is_active=True,
                activated_at=now,
            )
            db.add_all(
                [admin_a, teacher_a, parent_1, parent_2, parent_b, s1, s2, s3, sb]
            )
            db.flush()

            card_s1 = generate_student_card_code(code_a)
            card_s2 = generate_student_card_code(code_a)
            card_s3 = generate_student_card_code(code_a)
            card_sb = generate_student_card_code(code_b)
            db.add_all(
                [
                    StudentProfile(
                        school_id=school_a.id,
                        user_id=s1.id,
                        admission_number=adm_s1,
                        student_card_code=card_s1,
                        grade_level=6,
                    ),
                    StudentProfile(
                        school_id=school_a.id,
                        user_id=s2.id,
                        admission_number=adm_s2,
                        student_card_code=card_s2,
                        grade_level=6,
                    ),
                    StudentProfile(
                        school_id=school_a.id,
                        user_id=s3.id,
                        admission_number=adm_s3,
                        student_card_code=card_s3,
                        grade_level=6,
                    ),
                    StudentProfile(
                        school_id=school_b.id,
                        user_id=sb.id,
                        admission_number=adm_sb,
                        student_card_code=card_sb,
                        grade_level=6,
                    ),
                ]
            )

            # Parent 1 is ACTIVE for s1 and s3, and REVOKED for s2 (owned ACTIVE by Parent 2).
            db.add_all(
                [
                    ParentStudent(
                        school_id=school_a.id,
                        parent_id=parent_1.id,
                        student_id=s1.id,
                        relationship_type=RelationshipType.MOTHER,
                        status=LinkStatus.ACTIVE,
                        verified_by_id=admin_a.id,
                    ),
                    ParentStudent(
                        school_id=school_a.id,
                        parent_id=parent_1.id,
                        student_id=s3.id,
                        relationship_type=RelationshipType.MOTHER,
                        status=LinkStatus.ACTIVE,
                        verified_by_id=admin_a.id,
                    ),
                    ParentStudent(
                        school_id=school_a.id,
                        parent_id=parent_1.id,
                        student_id=s2.id,
                        relationship_type=RelationshipType.GUARDIAN,
                        status=LinkStatus.REVOKED,
                        verified_by_id=admin_a.id,
                    ),
                    ParentStudent(
                        school_id=school_a.id,
                        parent_id=parent_2.id,
                        student_id=s2.id,
                        relationship_type=RelationshipType.FATHER,
                        status=LinkStatus.ACTIVE,
                        verified_by_id=admin_a.id,
                    ),
                    ParentStudent(
                        school_id=school_b.id,
                        parent_id=parent_b.id,
                        student_id=sb.id,
                        relationship_type=RelationshipType.MOTHER,
                        status=LinkStatus.ACTIVE,
                    ),
                ]
            )
            db.flush()

            # Initial consents for s1, s2, s3.
            for link_parent_id, target_sid in (
                (parent_1.id, s1.id),
                (parent_2.id, s2.id),
                (parent_1.id, s3.id),
            ):
                for ctype in (ConsentType.DATA_PROCESSING, ConsentType.ATTENDANCE_CARD):
                    db.add(
                        ParentConsent(
                            school_id=school_a.id,
                            parent_id=link_parent_id,
                            student_id=target_sid,
                            consent_type=ctype,
                            consent_version="v1.0",
                            status=ConsentStatus.GRANTED,
                            captured_via=ConsentCaptureChannel.MOBILE_APP,
                            recorded_by_id=link_parent_id,
                        )
                    )

            yr = AcademicYear(
                school_id=school_a.id,
                name="2026-2027",
                start_date=year_start,
                end_date=year_end,
                is_current=True,
            )
            cls = SchoolClass(school_id=school_a.id, name="Class 6", grade_level=6)
            db.add_all([yr, cls])
            db.flush()

            sec_a = Section(
                school_id=school_a.id,
                academic_year_id=yr.id,
                class_id=cls.id,
                name="A",
            )
            sec_b = Section(
                school_id=school_a.id,
                academic_year_id=yr.id,
                class_id=cls.id,
                name="B",
            )
            db.add_all([sec_a, sec_b])
            db.flush()

            db.add_all(
                [
                    TeacherSectionAssignment(
                        school_id=school_a.id,
                        section_id=sec_a.id,
                        teacher_id=teacher_a.id,
                        assignment_role=TeacherAssignmentRole.CLASS_TEACHER,
                        assigned_by_id=admin_a.id,
                    ),
                    TeacherSectionAssignment(
                        school_id=school_a.id,
                        section_id=sec_b.id,
                        teacher_id=teacher_a.id,
                        assignment_role=TeacherAssignmentRole.CLASS_TEACHER,
                        assigned_by_id=admin_a.id,
                    ),
                ]
            )
            db.add_all(
                [
                    StudentEnrolment(
                        school_id=school_a.id,
                        academic_year_id=yr.id,
                        section_id=sec_a.id,
                        student_id=s1.id,
                        roll_number=1,
                        start_date=year_start,
                        enrolled_by_id=admin_a.id,
                    ),
                    StudentEnrolment(
                        school_id=school_a.id,
                        academic_year_id=yr.id,
                        section_id=sec_a.id,
                        student_id=s2.id,
                        roll_number=2,
                        start_date=year_start,
                        enrolled_by_id=admin_a.id,
                    ),
                ]
            )
            db.flush()

            return {
                "school_a": school_a,
                "school_b": school_b,
                "code_a": code_a,
                "code_b": code_b,
                "password": pw,
                "admin_a": admin_a,
                "teacher_a": teacher_a,
                "parent_1": parent_1,
                "parent_2": parent_2,
                "parent_b": parent_b,
                "s1": s1,
                "s2": s2,
                "s3": s3,
                "sb": sb,
                "adm_s1": adm_s1,
                "adm_s2": adm_s2,
                "card_s1": card_s1,
                "card_s2": card_s2,
                "yr": yr,
                "cls": cls,
                "sec_a": sec_a,
                "sec_b": sec_b,
                "local_today": local_today,
            }


def _collect_dict_keys(obj: Any) -> set[str]:
    """Recursively gather all dictionary keys inside a JSON response structure."""
    keys: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            keys.add(str(k))
            keys.update(_collect_dict_keys(v))
    elif isinstance(obj, list):
        for item in obj:
            keys.update(_collect_dict_keys(item))
    return keys


def test_parent_and_student_views_role_matrix_and_child_idor(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Verify strict role boundaries, paginated child list, and 404 parent-child IDOR."""
    client, _, _, session_factory = pg_api_bundle
    fx = _seed_parent_student_fixture(session_factory)
    sa_hdr = _seed_super_admin_headers(client, session_factory)

    admin_hdr = _login_hdr(
        client,
        school_code=fx["code_a"],
        role="SCHOOL_ADMIN",
        email=fx["admin_a"].email,
        password=fx["password"],
    )
    teacher_hdr = _login_hdr(
        client,
        school_code=fx["code_a"],
        role="TEACHER",
        email=fx["teacher_a"].email,
        password=fx["password"],
    )
    p1_hdr = _login_hdr(
        client,
        school_code=fx["code_a"],
        role="PARENT",
        email=fx["parent_1"].email,
        password=fx["password"],
    )
    p2_hdr = _login_hdr(
        client,
        school_code=fx["code_a"],
        role="PARENT",
        email=fx["parent_2"].email,
        password=fx["password"],
    )
    s1_hdr = _login_hdr(
        client,
        school_code=fx["code_a"],
        role="STUDENT",
        admission_number=fx["adm_s1"],
        password=fx["password"],
    )

    # 1. Wrong roles calling parent routes must receive 403 FORBIDDEN.
    for hdr in (sa_hdr, admin_hdr, teacher_hdr, s1_hdr):
        assert client.get("/api/v1/parent/children", headers=hdr).status_code == 403
        assert (
            client.get(
                f"/api/v1/parent/children/{fx['s1'].id}/attendance",
                headers=hdr,
            ).status_code
            == 403
        )

    # 2. Wrong roles calling student self-view must receive 403 FORBIDDEN.
    for hdr in (sa_hdr, admin_hdr, teacher_hdr, p1_hdr):
        assert client.get("/api/v1/student/attendance", headers=hdr).status_code == 403

    # 3. Parent child list returns strictly actively linked children with working pagination.
    page1 = client.get("/api/v1/parent/children?limit=1&offset=0", headers=p1_hdr)
    page2 = client.get("/api/v1/parent/children?limit=1&offset=1", headers=p1_hdr)
    assert page1.status_code == 200
    assert page2.status_code == 200
    assert page1.json()["total"] == 2
    assert page2.json()["total"] == 2
    seen_child_ids = {
        page1.json()["children"][0]["student_id"],
        page2.json()["children"][0]["student_id"],
    }
    assert seen_child_ids == {str(fx["s1"].id), str(fx["s3"].id)}
    assert str(fx["s2"].id) not in seen_child_ids
    assert str(fx["sb"].id) not in seen_child_ids

    # 4. IDOR isolation: revoked link, unlinked same school, cross-school, staff, random -> 404.
    for forbidden_target in (
        fx["s2"].id,
        fx["sb"].id,
        fx["teacher_a"].id,
        uuid.uuid4(),
    ):
        res = client.get(
            f"/api/v1/parent/children/{forbidden_target}/attendance",
            headers=p1_hdr,
        )
        assert res.status_code == 404
        assert res.json()["error"]["code"] == "CHILD_NOT_FOUND"

    # Parent 2 cannot view Parent 1's child s1 either.
    p2_idor = client.get(
        f"/api/v1/parent/children/{fx['s1'].id}/attendance",
        headers=p2_hdr,
    )
    assert p2_idor.status_code == 404
    assert p2_idor.json()["error"]["code"] == "CHILD_NOT_FOUND"


def test_parent_view_across_revoked_consent_and_student_consent_blocking(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Verify parent sees CONSENT_PENDING records after revocation while student is blocked."""
    client, _, settings, session_factory = pg_api_bundle
    fx = _seed_parent_student_fixture(session_factory)
    local_today: date = fx["local_today"]
    day_1_ago = local_today - timedelta(days=1)

    teacher_hdr = _login_hdr(
        client,
        school_code=fx["code_a"],
        role="TEACHER",
        email=fx["teacher_a"].email,
        password=fx["password"],
    )
    p1_hdr = _login_hdr(
        client,
        school_code=fx["code_a"],
        role="PARENT",
        email=fx["parent_1"].email,
        password=fx["password"],
    )
    s1_hdr = _login_hdr(
        client,
        school_code=fx["code_a"],
        role="STUDENT",
        admission_number=fx["adm_s1"],
        password=fx["password"],
    )

    # Mark day_1_ago via CARD_SCAN while consented (inside teacher cutoff window).
    scan = client.post(
        f"/api/v1/teacher/sections/{fx['sec_a'].id}/attendance/card-scan",
        json={"student_card_code": fx["card_s1"], "attendance_date": day_1_ago.isoformat()},
        headers=teacher_hdr,
    )
    assert scan.status_code == 200, scan.text

    # Student sees record initially.
    stu_ok = client.get(
        f"/api/v1/student/attendance?from_date={day_1_ago.isoformat()}&to_date={local_today.isoformat()}",
        headers=s1_hdr,
    )
    assert stu_ok.status_code == 200
    assert stu_ok.json()["summary"]["present_count"] == 1

    # Parent revokes DATA_PROCESSING consent personally.
    rev = client.post(
        f"/api/v1/parent/children/{fx['s1'].id}/consents",
        json={
            "consent_type": "DATA_PROCESSING",
            "status": "REVOKED",
            "captured_via": "WEB_PORTAL",
        },
        headers=p1_hdr,
    )
    assert rev.status_code == 201

    # Teacher marks local_today manually via ROSTER -> recorded as CONSENT_PENDING.
    roster_pending = client.post(
        f"/api/v1/teacher/sections/{fx['sec_a'].id}/attendance/roster",
        json={
            "attendance_date": local_today.isoformat(),
            "submit": False,
            "entries": [{"student_id": str(fx["s1"].id), "status": "ABSENT"}],
        },
        headers=teacher_hdr,
    )
    assert roster_pending.status_code == 200, roster_pending.text

    # 1. Existing student token fails immediately (401 TOKEN_REVOKED), re-login blocked 403.
    revoked_call = client.get("/api/v1/student/attendance", headers=s1_hdr)
    assert revoked_call.status_code == 401
    assert revoked_call.json()["error"]["code"] == "TOKEN_REVOKED"

    relogin = client.post(
        "/api/v1/auth/login",
        json={
            "school_code": fx["code_a"],
            "admission_number": fx["adm_s1"],
            "password": fx["password"],
        },
        headers={"X-Client-Platform": "mobile"},
    )
    assert relogin.status_code == 403
    assert relogin.json()["error"]["code"] == "CONSENT_REQUIRED"

    # Even if a token matches the bumped token_version, get_current_user still raises 403.
    with session_factory() as db:
        refreshed_s1 = db.get(User, fx["s1"].id)
        assert refreshed_s1 is not None
        minted_token, _ = create_access_token(
            user=refreshed_s1,
            app_settings=settings,
        )
    direct_blocked = client.get(
        "/api/v1/student/attendance",
        headers={"Authorization": f"Bearer {minted_token}"},
    )
    assert direct_blocked.status_code == 403
    assert direct_blocked.json()["error"]["code"] == "CONSENT_REQUIRED"

    # 2. Linked parent STILL reads dated GRANTED + CONSENT_PENDING entries alongside consent state.
    parent_view = client.get(
        f"/api/v1/parent/children/{fx['s1'].id}/attendance"
        f"?from_date={day_1_ago.isoformat()}&to_date={local_today.isoformat()}",
        headers=p1_hdr,
    )
    assert parent_view.status_code == 200, parent_view.text
    pv_body = parent_view.json()
    assert pv_body["consent_summary"]["data_processing_granted"] is False
    assert pv_body["consent_summary"]["any_parent_revoked_data_processing"] is True
    assert pv_body["summary"]["marked_count"] == 2
    assert pv_body["summary"]["present_count"] == 1
    assert pv_body["summary"]["absent_count"] == 1
    assert pv_body["summary"]["consent_pending_count"] == 1
    by_day = {item["attendance_date"]: item for item in pv_body["items"]}
    assert by_day[local_today.isoformat()]["status"] == "ABSENT"
    assert by_day[local_today.isoformat()]["consent_state"] == "CONSENT_PENDING"
    assert by_day[day_1_ago.isoformat()]["status"] == "PRESENT"
    assert by_day[day_1_ago.isoformat()]["consent_state"] == "GRANTED"

    # 3. Parent re-grants consent -> student logs in and reads attendance again cleanly.
    regrant = client.post(
        f"/api/v1/parent/children/{fx['s1'].id}/consents",
        json={
            "consent_type": "DATA_PROCESSING",
            "status": "GRANTED",
            "captured_via": "WEB_PORTAL",
        },
        headers=p1_hdr,
    )
    assert regrant.status_code == 201
    s1_hdr_new = _login_hdr(
        client,
        school_code=fx["code_a"],
        role="STUDENT",
        admission_number=fx["adm_s1"],
        password=fx["password"],
    )
    stu_restored = client.get(
        f"/api/v1/student/attendance?from_date={day_1_ago.isoformat()}&to_date={local_today.isoformat()}",
        headers=s1_hdr_new,
    )
    assert stu_restored.status_code == 200
    assert stu_restored.json()["summary"]["marked_count"] == 2


def test_privacy_redaction_no_staff_ids_remarks_correction_reason_or_peer_data(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Verify zero leak of staff IDs, internal remarks, correction_reason, or peer data."""
    client, _, _, session_factory = pg_api_bundle
    fx = _seed_parent_student_fixture(session_factory)
    local_today: date = fx["local_today"]
    day_3_ago = local_today - timedelta(days=3)
    day_2_ago = local_today - timedelta(days=2)
    day_1_ago = local_today - timedelta(days=1)

    admin_hdr = _login_hdr(
        client,
        school_code=fx["code_a"],
        role="SCHOOL_ADMIN",
        email=fx["admin_a"].email,
        password=fx["password"],
    )
    teacher_hdr = _login_hdr(
        client,
        school_code=fx["code_a"],
        role="TEACHER",
        email=fx["teacher_a"].email,
        password=fx["password"],
    )
    p1_hdr = _login_hdr(
        client,
        school_code=fx["code_a"],
        role="PARENT",
        email=fx["parent_1"].email,
        password=fx["password"],
    )
    s1_hdr = _login_hdr(
        client,
        school_code=fx["code_a"],
        role="STUDENT",
        admission_number=fx["adm_s1"],
        password=fx["password"],
    )

    internal_remark = "Internal nurse note: inhaler kept in clinic"
    internal_correction_reason = (
        "Swapped accidentally with classmate Aarav Rao Sibling Peer ADM-102"
    )
    internal_late_reason = "Admin closed register while teacher on leave"

    # Day -3: Admin scans peer s2 so an OPEN session exists without marking s1 -> NOT_MARKED.
    peer_scan = client.post(
        f"/api/v1/school/sections/{fx['sec_a'].id}/attendance/card-scan",
        json={
            "student_card_code": fx["card_s2"],
            "attendance_date": day_3_ago.isoformat(),
            "reason": internal_late_reason,
        },
        headers=admin_hdr,
    )
    assert peer_scan.status_code == 200, peer_scan.text

    # Day -2: Admin marks s1 HALF_DAY past cutoff with late_mark_reason + internal remarks.
    mark_2 = client.post(
        f"/api/v1/school/sections/{fx['sec_a'].id}/attendance/roster",
        json={
            "attendance_date": day_2_ago.isoformat(),
            "submit": True,
            "reason": internal_late_reason,
            "entries": [
                {"student_id": str(fx["s1"].id), "status": "HALF_DAY", "remarks": internal_remark},
                {"student_id": str(fx["s2"].id), "status": "PRESENT"},
            ],
        },
        headers=admin_hdr,
    )
    assert mark_2.status_code == 200, mark_2.text

    # Day -1: Teacher marks s1 + s2 within window with remarks, then corrects s1 with reason.
    mark_1 = client.post(
        f"/api/v1/teacher/sections/{fx['sec_a'].id}/attendance/roster",
        json={
            "attendance_date": day_1_ago.isoformat(),
            "submit": False,
            "entries": [
                {"student_id": str(fx["s1"].id), "status": "PRESENT", "remarks": internal_remark},
                {"student_id": str(fx["s2"].id), "status": "ABSENT"},
            ],
        },
        headers=teacher_hdr,
    )
    assert mark_1.status_code == 200, mark_1.text
    rec_1_id = next(
        e["record_id"]
        for e in mark_1.json()["entries"]
        if e["student_id"] == str(fx["s1"].id)
    )
    patch_1 = client.patch(
        f"/api/v1/teacher/attendance/records/{rec_1_id}",
        json={
            "status": "EXCUSED",
            "remarks": internal_remark,
            "correction_reason": internal_correction_reason,
            "expected_version": 1,
        },
        headers=teacher_hdr,
    )
    assert patch_1.status_code == 200, patch_1.text

    # Transfer s1 to Section B on local_today and mark LATE there so transfer continuity is proven.
    enrol_list = client.get(
        f"/api/v1/school/sections/{fx['sec_a'].id}/enrolments",
        headers=admin_hdr,
    )
    assert enrol_list.status_code == 200
    s1_enr_id = next(
        e["id"]
        for e in enrol_list.json()["items"]
        if e["student_id"] == str(fx["s1"].id)
    )
    transfer_res = client.post(
        f"/api/v1/school/enrolments/{s1_enr_id}/transfer",
        json={
            "target_section_id": str(fx["sec_b"].id),
            "effective_date": local_today.isoformat(),
            "roll_number": 7,
        },
        headers=admin_hdr,
    )
    assert transfer_res.status_code == 200, transfer_res.text
    mark_today = client.post(
        f"/api/v1/teacher/sections/{fx['sec_b'].id}/attendance/card-scan",
        json={
            "student_card_code": fx["card_s1"],
            "attendance_date": local_today.isoformat(),
            "status": "LATE",
        },
        headers=teacher_hdr,
    )
    assert mark_today.status_code == 200

    # Fetch both parent child view and student self view.
    qs = f"?from_date={day_3_ago.isoformat()}&to_date={local_today.isoformat()}&limit=20&offset=0"
    parent_res = client.get(
        f"/api/v1/parent/children/{fx['s1'].id}/attendance{qs}",
        headers=p1_hdr,
    )
    student_res = client.get(f"/api/v1/student/attendance{qs}", headers=s1_hdr)
    assert parent_res.status_code == 200, parent_res.text
    assert student_res.status_code == 200, student_res.text

    forbidden_keys = {
        "marked_by_id",
        "corrected_by_id",
        "opened_by_id",
        "submitted_by_id",
        "locked_by_id",
        "remarks",
        "late_mark_reason",
        "correction_reason",
        "record_id",
        "session_id",
    }
    forbidden_substrings = [
        str(fx["admin_a"].id),
        str(fx["teacher_a"].id),
        str(fx["s2"].id),
        str(fx["s3"].id),
        fx["s2"].full_name,
        fx["adm_s2"],
        fx["card_s2"],
        internal_remark,
        internal_correction_reason,
        internal_late_reason,
        str(rec_1_id),
    ]

    for resp in (parent_res, student_res):
        body = resp.json()
        raw_text = resp.text
        assert forbidden_keys.isdisjoint(_collect_dict_keys(body))
        for snippet in forbidden_substrings:
            assert snippet not in raw_text, f"Unexpected secret/peer snippet leaked: {snippet}"

        # Both NOT_MARKED open session (day -3) and all 3 marked days (across Sec A + Sec B) appear.
        assert body["total"] == 4
        assert body["summary"]["total_days"] == 4
        assert body["summary"]["marked_count"] == 3
        assert body["summary"]["not_marked_count"] == 1
        assert body["summary"]["absent_count"] == 0
        assert body["summary"]["excused_count"] == 1
        assert body["summary"]["half_day_count"] == 1
        assert body["summary"]["late_count"] == 1

        by_day = {item["attendance_date"]: item for item in body["items"]}
        assert by_day[day_3_ago.isoformat()]["marking_status"] == "NOT_MARKED"
        assert by_day[day_3_ago.isoformat()]["status"] is None
        assert by_day[day_2_ago.isoformat()]["was_corrected"] is False
        assert by_day[day_2_ago.isoformat()]["section_name"] == "A"
        assert by_day[day_1_ago.isoformat()]["was_corrected"] is True
        assert by_day[day_1_ago.isoformat()]["corrected_at"] is not None
        assert by_day[day_1_ago.isoformat()]["section_name"] == "A"
        assert by_day[local_today.isoformat()]["section_name"] == "B"


def test_date_range_validation_limits_and_pagination_for_parent_and_student(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Verify date-range validation, 93-day bound, pagination bounds, and stable ordering."""
    client, _, _, session_factory = pg_api_bundle
    fx = _seed_parent_student_fixture(session_factory)
    local_today: date = fx["local_today"]

    p1_hdr = _login_hdr(
        client,
        school_code=fx["code_a"],
        role="PARENT",
        email=fx["parent_1"].email,
        password=fx["password"],
    )
    s1_hdr = _login_hdr(
        client,
        school_code=fx["code_a"],
        role="STUDENT",
        admission_number=fx["adm_s1"],
        password=fx["password"],
    )

    # Seed 5 consecutive attendance records directly for clean pagination verification.
    seeded_dates = [local_today - timedelta(days=offset) for offset in range(5)]
    with session_factory() as db:
        with db.begin():
            for idx, att_date in enumerate(seeded_dates):
                sess = AttendanceSession(
                    school_id=fx["school_a"].id,
                    academic_year_id=fx["yr"].id,
                    section_id=fx["sec_a"].id,
                    attendance_date=att_date,
                    status=AttendanceSessionStatus.SUBMITTED,
                    opened_by_id=fx["teacher_a"].id,
                    submitted_by_id=fx["teacher_a"].id,
                    submitted_at=datetime.now(UTC),
                    teacher_edit_deadline_at=compute_teacher_edit_deadline(
                        att_date, "Asia/Kolkata"
                    ),
                )
                db.add(sess)
                db.flush()
                db.add(
                    AttendanceRecord(
                        school_id=fx["school_a"].id,
                        session_id=sess.id,
                        section_id=fx["sec_a"].id,
                        student_id=fx["s1"].id,
                        attendance_date=att_date,
                        status=(
                            AttendanceStatus.LATE if idx == 0 else AttendanceStatus.PRESENT
                        ),
                        capture_mode=AttendanceCaptureMode.ROSTER,
                        consent_state=AttendanceConsentState.GRANTED,
                        marked_by_id=fx["teacher_a"].id,
                    )
                )

    endpoints = [
        (f"/api/v1/parent/children/{fx['s1'].id}/attendance", p1_hdr),
        ("/api/v1/student/attendance", s1_hdr),
    ]

    tomorrow = (local_today + timedelta(days=1)).isoformat()
    yesterday = (local_today - timedelta(days=1)).isoformat()
    too_wide_from = (local_today - timedelta(days=93)).isoformat()
    exact_max_from = (local_today - timedelta(days=92)).isoformat()
    window_from = (local_today - timedelta(days=4)).isoformat()

    for url, hdr in endpoints:
        # Future to_date or future from_date rejected.
        fut_to = client.get(f"{url}?to_date={tomorrow}", headers=hdr)
        assert fut_to.status_code == 400
        assert fut_to.json()["error"]["code"] == "FUTURE_ATTENDANCE_FORBIDDEN"

        fut_from = client.get(f"{url}?from_date={tomorrow}", headers=hdr)
        assert fut_from.status_code == 400
        assert fut_from.json()["error"]["code"] == "FUTURE_ATTENDANCE_FORBIDDEN"

        # Inverted range rejected.
        inverted = client.get(
            f"{url}?from_date={local_today.isoformat()}&to_date={yesterday}",
            headers=hdr,
        )
        assert inverted.status_code == 400
        assert inverted.json()["error"]["code"] == "INVALID_DATE_RANGE"

        # 94 inclusive days (> 93) rejected cleanly; 93 inclusive days allowed.
        oversized = client.get(
            f"{url}?from_date={too_wide_from}&to_date={local_today.isoformat()}",
            headers=hdr,
        )
        assert oversized.status_code == 400
        assert oversized.json()["error"]["code"] == "DATE_RANGE_TOO_LARGE"

        exact_bound = client.get(
            f"{url}?from_date={exact_max_from}&to_date={local_today.isoformat()}",
            headers=hdr,
        )
        assert exact_bound.status_code == 200

        # Invalid pagination parameters rejected with 422.
        assert client.get(f"{url}?limit=0", headers=hdr).status_code == 422
        assert client.get(f"{url}?limit=101", headers=hdr).status_code == 422
        assert client.get(f"{url}?offset=-1", headers=hdr).status_code == 422

        # Multi-page read keeps strict DESC date order and constant full-window summary.
        p_1 = client.get(
            f"{url}?from_date={window_from}&to_date={local_today.isoformat()}&limit=2&offset=0",
            headers=hdr,
        )
        p_2 = client.get(
            f"{url}?from_date={window_from}&to_date={local_today.isoformat()}&limit=2&offset=2",
            headers=hdr,
        )
        p_3 = client.get(
            f"{url}?from_date={window_from}&to_date={local_today.isoformat()}&limit=2&offset=4",
            headers=hdr,
        )
        assert p_1.status_code == 200
        assert p_2.status_code == 200
        assert p_3.status_code == 200

        all_dates = [
            item["attendance_date"]
            for page in (p_1.json(), p_2.json(), p_3.json())
            for item in page["items"]
        ]
        assert all_dates == [d.isoformat() for d in seeded_dates]
        for page in (p_1.json(), p_2.json(), p_3.json()):
            assert page["total"] == 5
            assert page["summary"]["total_days"] == 5
            assert page["summary"]["marked_count"] == 5
            assert page["summary"]["present_count"] == 4
            assert page["summary"]["late_count"] == 1
