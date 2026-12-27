"""PR 3B real PostgreSQL integration, security, concurrency, and roster tests.

All database tests execute against real PostgreSQL (``schoolsync_test``) connected as
the non-owner runtime role ``schoolsync_app``.
"""

from __future__ import annotations

import secrets
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.security import generate_student_card_code, hash_password
from app.main import create_app
from app.models import (
    AcademicYear,
    AttendanceCaptureMode,
    AttendanceConsentState,
    AttendanceRecord,
    AttendanceSession,
    AttendanceSessionStatus,
    AttendanceStatus,
    AuditLog,
    ConsentCaptureChannel,
    ConsentStatus,
    ConsentType,
    LinkStatus,
    ParentConsent,
    ParentStudent,
    RelationshipType,
    School,
    SchoolStatus,
    StudentEnrolment,
    StudentProfile,
    User,
    UserRole,
)
from app.services.bootstrap import bootstrap_super_admin
from app.services.email import InMemoryTestEmailAdapter


def _uid_tag() -> str:
    """Return a short random uppercase suffix to isolate fixtures across tests."""
    return uuid.uuid4().hex[:8].upper()


def _digits8() -> str:
    """Return 8 random numeric digits for unique test E.164 phone numbers."""
    return str(uuid.uuid4().int % 100_000_000).zfill(8)


@pytest.fixture
def pg_api_bundle(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
) -> tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]]:
    """Yield TestClient wired cleanly to real PostgreSQL and in-memory email adapter."""
    email_adapter = InMemoryTestEmailAdapter(app_env="test")
    app = create_app(
        pg_runtime_settings,
        session_factory=pg_session_factory,
        email_adapter=email_adapter,
    )
    with TestClient(app) as client:
        yield client, email_adapter, pg_runtime_settings, pg_session_factory


def _seed_school_actors(
    session_factory: sessionmaker[Session],
) -> dict[str, object]:
    """Seed one approved school with admin, teachers, parent, and students."""
    tag = _uid_tag().lower()
    code = f"AC_{_uid_tag()}"
    password = f"TestActor!{secrets.token_hex(6)}"
    pw_hash = hash_password(password)
    now = datetime.now(UTC)

    with session_factory() as db:
        with db.begin():
            school = School(
                name=f"Academic School {code}",
                code=code,
                city="Jaipur",
                state="Rajasthan",
                status=SchoolStatus.APPROVED,
            )
            db.add(school)
            db.flush()

            admin = User(
                school_id=school.id,
                role=UserRole.SCHOOL_ADMIN,
                full_name=f"Admin {tag}",
                email=f"admin_{tag}@school.test",
                phone=f"+9191{_digits8()}",
                password_hash=pw_hash,
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            teacher_active = User(
                school_id=school.id,
                role=UserRole.TEACHER,
                full_name=f"Teacher Active {tag}",
                email=f"t1_{tag}@school.test",
                phone=f"+9192{_digits8()}",
                password_hash=pw_hash,
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            teacher_unassigned = User(
                school_id=school.id,
                role=UserRole.TEACHER,
                full_name=f"Teacher Unassigned {tag}",
                email=f"t2_{tag}@school.test",
                phone=f"+9193{_digits8()}",
                password_hash=pw_hash,
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            teacher_pending = User(
                school_id=school.id,
                role=UserRole.TEACHER,
                full_name=f"Teacher Pending {tag}",
                email=f"t3_{tag}@school.test",
                phone=f"+9194{_digits8()}",
                password_hash=None,
                email_verified_at=None,
                activated_at=None,
                is_active=True,
                token_version=1,
            )
            parent = User(
                school_id=school.id,
                role=UserRole.PARENT,
                full_name=f"Parent {tag}",
                email=f"p_{tag}@school.test",
                phone=f"+9195{_digits8()}",
                password_hash=pw_hash,
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            student_consented = User(
                school_id=school.id,
                role=UserRole.STUDENT,
                full_name=f"Student Consented {tag}",
                email=f"stu_pii_{tag}@private.test",
                phone=f"+9196{_digits8()}",
                username=f"adm1_{tag}",
                password_hash=pw_hash,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            student_unconsented = User(
                school_id=school.id,
                role=UserRole.STUDENT,
                full_name=f"Student Pending {tag}",
                email=f"stu_pii2_{tag}@private.test",
                phone=f"+9197{_digits8()}",
                username=f"adm2_{tag}",
                password_hash=None,
                activated_at=None,
                is_active=True,
                token_version=1,
            )
            student_inactive = User(
                school_id=school.id,
                role=UserRole.STUDENT,
                full_name=f"Student Inactive {tag}",
                username=f"adm3_{tag}",
                password_hash=None,
                activated_at=None,
                is_active=False,
                token_version=1,
            )
            db.add_all(
                [
                    admin,
                    teacher_active,
                    teacher_unassigned,
                    teacher_pending,
                    parent,
                    student_consented,
                    student_unconsented,
                    student_inactive,
                ]
            )
            db.flush()

            prof1 = StudentProfile(
                school_id=school.id,
                user_id=student_consented.id,
                admission_number=f"ADM1-{_uid_tag()}",
                student_card_code=generate_student_card_code(code),
                grade_level=5,
            )
            prof2 = StudentProfile(
                school_id=school.id,
                user_id=student_unconsented.id,
                admission_number=f"ADM2-{_uid_tag()}",
                student_card_code=generate_student_card_code(code),
                grade_level=5,
            )
            prof3 = StudentProfile(
                school_id=school.id,
                user_id=student_inactive.id,
                admission_number=f"ADM3-{_uid_tag()}",
                student_card_code=generate_student_card_code(code),
                grade_level=5,
            )
            db.add_all([prof1, prof2, prof3])
            db.flush()

            link = ParentStudent(
                school_id=school.id,
                parent_id=parent.id,
                student_id=student_consented.id,
                relationship_type=RelationshipType.MOTHER,
                status=LinkStatus.ACTIVE,
                verified_by_id=admin.id,
            )
            db.add(link)
            db.flush()

            for ctype in (ConsentType.DATA_PROCESSING, ConsentType.ATTENDANCE_CARD):
                db.add(
                    ParentConsent(
                        school_id=school.id,
                        parent_id=parent.id,
                        student_id=student_consented.id,
                        consent_type=ctype,
                        consent_version="v1.0",
                        status=ConsentStatus.GRANTED,
                        captured_via=ConsentCaptureChannel.WEB_PORTAL,
                        recorded_by_id=parent.id,
                    )
                )

        return {
            "school": school,
            "password": password,
            "admin": admin,
            "teacher_active": teacher_active,
            "teacher_unassigned": teacher_unassigned,
            "teacher_pending": teacher_pending,
            "parent": parent,
            "student_consented": student_consented,
            "student_consented_profile": prof1,
            "student_unconsented": student_unconsented,
            "student_unconsented_profile": prof2,
            "student_inactive": student_inactive,
        }


def _seed_super_admin_headers(
    client: TestClient,
    session_factory: sessionmaker[Session],
) -> dict[str, str]:
    """Ensure a SUPER_ADMIN exists and return Bearer Authorization headers."""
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
                    full_name="Platform Reviewer",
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


def _auth_headers(
    client: TestClient,
    *,
    school_code: str,
    role: str,
    email: str | None = None,
    admission_number: str | None = None,
    password: str,
) -> dict[str, str]:
    """Authenticate a school user via mobile login and return Bearer headers."""
    if admission_number is not None:
        payload: dict[str, str] = {
            "school_code": school_code,
            "admission_number": admission_number,
            "password": password,
        }
    else:
        if email is None:
            raise ValueError("email is required for staff and parent login.")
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


def test_timezone_academic_years_classes_sections_crud_pagination_and_audit(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Verify timezone validation, setup CRUD, pagination, duplicate 409s, and audits."""
    client, _, _, session_factory = pg_api_bundle
    actors = _seed_school_actors(session_factory)
    school = actors["school"]
    admin = actors["admin"]
    pw = str(actors["password"])
    assert isinstance(school, School)
    assert isinstance(admin, User)
    assert admin.email is not None
    admin_hdr = _auth_headers(
        client,
        school_code=school.code,
        role="SCHOOL_ADMIN",
        email=admin.email,
        password=pw,
    )

    # 1. School timezone default, invalid zone 422, valid update + AuditLog.
    tz_get = client.get("/api/v1/school/settings/timezone", headers=admin_hdr)
    assert tz_get.status_code == 200
    assert tz_get.json()["timezone"] == "Asia/Kolkata"

    for bad_tz in ("Mars/Phobos", "UTC+05:30", "   "):
        bad_res = client.patch(
            "/api/v1/school/settings/timezone",
            json={"timezone": bad_tz},
            headers=admin_hdr,
        )
        assert bad_res.status_code == 422

    tz_patch = client.patch(
        "/api/v1/school/settings/timezone",
        json={"timezone": "America/New_York"},
        headers=admin_hdr,
    )
    assert tz_patch.status_code == 200
    assert tz_patch.json()["timezone"] == "America/New_York"

    # 2. Academic years CRUD, date validation, unique current guard, pagination, and switching.
    bad_dates = client.post(
        "/api/v1/school/academic-years",
        json={"name": "Bad Year", "start_date": "2026-06-01", "end_date": "2026-06-01"},
        headers=admin_hdr,
    )
    assert bad_dates.status_code == 422

    y1 = client.post(
        "/api/v1/school/academic-years",
        json={
            "name": "2025-2026",
            "start_date": "2025-04-01",
            "end_date": "2026-03-31",
            "is_current": True,
        },
        headers=admin_hdr,
    )
    assert y1.status_code == 201, y1.text
    y1_id = y1.json()["id"]

    # Second is_current=True creation must fail cleanly with 409.
    y2_conflict = client.post(
        "/api/v1/school/academic-years",
        json={
            "name": "2026-2027",
            "start_date": "2026-04-01",
            "end_date": "2027-03-31",
            "is_current": True,
        },
        headers=admin_hdr,
    )
    assert y2_conflict.status_code == 409

    # Duplicate name returns 409.
    y1_dup = client.post(
        "/api/v1/school/academic-years",
        json={
            "name": "2025-2026",
            "start_date": "2025-04-01",
            "end_date": "2026-03-31",
            "is_current": False,
        },
        headers=admin_hdr,
    )
    assert y1_dup.status_code == 409

    y2 = client.post(
        "/api/v1/school/academic-years",
        json={
            "name": "2026-2027",
            "start_date": "2026-04-01",
            "end_date": "2027-03-31",
            "is_current": False,
        },
        headers=admin_hdr,
    )
    assert y2.status_code == 201
    y2_id = y2.json()["id"]

    y3 = client.post(
        "/api/v1/school/academic-years",
        json={
            "name": "2027-2028",
            "start_date": "2027-04-01",
            "end_date": "2028-03-31",
            "is_current": False,
        },
        headers=admin_hdr,
    )
    assert y3.status_code == 201

    years_page = client.get(
        "/api/v1/school/academic-years?limit=2&offset=0",
        headers=admin_hdr,
    )
    assert years_page.status_code == 200
    assert years_page.json()["total"] == 3
    assert len(years_page.json()["items"]) == 2
    assert years_page.json()["limit"] == 2
    assert years_page.json()["offset"] == 0

    switch_res = client.post(
        f"/api/v1/school/academic-years/{y2_id}/set-current",
        headers=admin_hdr,
    )
    assert switch_res.status_code == 200
    assert switch_res.json()["is_current"] is True

    # Calling set-current on already active year fails cleanly with 409.
    already_cur = client.post(
        f"/api/v1/school/academic-years/{y2_id}/set-current",
        headers=admin_hdr,
    )
    assert already_cur.status_code == 409

    # 3. Classes CRUD, grade bounds, empty PATCH guard, duplicate 409, and pagination.
    for bad_grade in (0, 13):
        assert (
            client.post(
                "/api/v1/school/classes",
                json={"name": f"Bad {bad_grade}", "grade_level": bad_grade},
                headers=admin_hdr,
            ).status_code
            == 422
        )

    c1 = client.post(
        "/api/v1/school/classes",
        json={"name": "Class 5", "grade_level": 5},
        headers=admin_hdr,
    )
    assert c1.status_code == 201
    c1_id = c1.json()["id"]

    c2 = client.post(
        "/api/v1/school/classes",
        json={"name": "Class 6", "grade_level": 6},
        headers=admin_hdr,
    )
    assert c2.status_code == 201
    c2_id = c2.json()["id"]

    assert (
        client.post(
            "/api/v1/school/classes",
            json={"name": "Class 5", "grade_level": 5},
            headers=admin_hdr,
        ).status_code
        == 409
    )
    assert (
        client.patch(
            f"/api/v1/school/classes/{c1_id}",
            json={},
            headers=admin_hdr,
        ).status_code
        == 422
    )
    c2_patch = client.patch(
        f"/api/v1/school/classes/{c2_id}",
        json={"is_active": False},
        headers=admin_hdr,
    )
    assert c2_patch.status_code == 200
    assert c2_patch.json()["is_active"] is False

    cls_page = client.get("/api/v1/school/classes?limit=1&offset=1", headers=admin_hdr)
    assert cls_page.status_code == 200
    assert cls_page.json()["total"] == 2
    assert len(cls_page.json()["items"]) == 1

    # Cannot create section under inactive class.
    inactive_sec = client.post(
        "/api/v1/school/sections",
        json={"academic_year_id": y2_id, "class_id": c2_id, "name": "A"},
        headers=admin_hdr,
    )
    assert inactive_sec.status_code == 400
    assert inactive_sec.json()["error"]["code"] == "CLASS_INACTIVE"

    # 4. Sections CRUD, validation, duplicate 409, and pagination.
    s1 = client.post(
        "/api/v1/school/sections",
        json={
            "academic_year_id": y2_id,
            "class_id": c1_id,
            "name": "A",
            "room_label": "R-101",
            "capacity": 35,
        },
        headers=admin_hdr,
    )
    assert s1.status_code == 201
    s1_id = s1.json()["id"]

    s2 = client.post(
        "/api/v1/school/sections",
        json={"academic_year_id": y2_id, "class_id": c1_id, "name": "B"},
        headers=admin_hdr,
    )
    assert s2.status_code == 201

    assert (
        client.post(
            "/api/v1/school/sections",
            json={"academic_year_id": y2_id, "class_id": c1_id, "name": "A"},
            headers=admin_hdr,
        ).status_code
        == 409
    )
    assert (
        client.patch(
            f"/api/v1/school/sections/{s1_id}",
            json={},
            headers=admin_hdr,
        ).status_code
        == 422
    )
    s1_patch = client.patch(
        f"/api/v1/school/sections/{s1_id}",
        json={"room_label": None, "capacity": 40},
        headers=admin_hdr,
    )
    assert s1_patch.status_code == 200
    assert s1_patch.json()["room_label"] is None
    assert s1_patch.json()["capacity"] == 40

    sec_page = client.get(
        f"/api/v1/school/sections?academic_year_id={y2_id}&limit=1&offset=0",
        headers=admin_hdr,
    )
    assert sec_page.status_code == 200
    assert sec_page.json()["total"] == 2
    assert len(sec_page.json()["items"]) == 1

    # Verify audit records exist for every mutation type.
    with session_factory() as db:
        actions = set(
            db.execute(
                select(AuditLog.action).where(AuditLog.school_id == school.id)
            ).scalars()
        )
    assert {
        "SCHOOL_TIMEZONE_UPDATED",
        "ACADEMIC_YEAR_CREATED",
        "ACADEMIC_YEAR_SET_CURRENT",
        "CLASS_CREATED",
        "CLASS_UPDATED",
        "SECTION_CREATED",
        "SECTION_UPDATED",
    }.issubset(actions)
    assert y1_id != y2_id


def test_enrolments_transfers_withdrawals_attendance_guards_and_start_date_edge(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Enforce attendance bounds on transfer/withdraw, clean same-day handling, and pagination."""
    client, _, _, session_factory = pg_api_bundle
    actors = _seed_school_actors(session_factory)
    school = actors["school"]
    admin = actors["admin"]
    stu_unconsented = actors["student_unconsented"]
    stu_inactive = actors["student_inactive"]
    teacher = actors["teacher_active"]
    pw = str(actors["password"])
    assert isinstance(school, School)
    assert isinstance(admin, User)
    assert isinstance(stu_unconsented, User)
    assert isinstance(stu_inactive, User)
    assert isinstance(teacher, User)
    assert admin.email is not None

    admin_hdr = _auth_headers(
        client,
        school_code=school.code,
        role="SCHOOL_ADMIN",
        email=admin.email,
        password=pw,
    )

    year1 = client.post(
        "/api/v1/school/academic-years",
        json={
            "name": "2026-2027",
            "start_date": "2026-04-01",
            "end_date": "2027-03-31",
            "is_current": True,
        },
        headers=admin_hdr,
    ).json()
    year2 = client.post(
        "/api/v1/school/academic-years",
        json={
            "name": "2027-2028",
            "start_date": "2027-04-01",
            "end_date": "2028-03-31",
            "is_current": False,
        },
        headers=admin_hdr,
    ).json()
    cls = client.post(
        "/api/v1/school/classes",
        json={"name": "Class 4", "grade_level": 4},
        headers=admin_hdr,
    ).json()
    sec_a = client.post(
        "/api/v1/school/sections",
        json={"academic_year_id": year1["id"], "class_id": cls["id"], "name": "A"},
        headers=admin_hdr,
    ).json()
    sec_b = client.post(
        "/api/v1/school/sections",
        json={"academic_year_id": year1["id"], "class_id": cls["id"], "name": "B"},
        headers=admin_hdr,
    ).json()
    sec_next_year = client.post(
        "/api/v1/school/sections",
        json={"academic_year_id": year2["id"], "class_id": cls["id"], "name": "A"},
        headers=admin_hdr,
    ).json()

    # Reject wrong role, inactive student, and out-of-year start_date.
    assert (
        client.post(
            f"/api/v1/school/sections/{sec_a['id']}/enrolments",
            json={"student_id": str(teacher.id), "start_date": "2026-04-01"},
            headers=admin_hdr,
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/v1/school/sections/{sec_a['id']}/enrolments",
            json={"student_id": str(stu_inactive.id), "start_date": "2026-04-01"},
            headers=admin_hdr,
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/v1/school/sections/{sec_a['id']}/enrolments",
            json={"student_id": str(stu_unconsented.id), "start_date": "2026-03-31"},
            headers=admin_hdr,
        ).status_code
        == 400
    )

    # Enrol consent-pending / unactivated student starting 2026-04-10 (allowed!).
    enr_res = client.post(
        f"/api/v1/school/sections/{sec_a['id']}/enrolments",
        json={"student_id": str(stu_unconsented.id), "start_date": "2026-04-10", "roll_number": 7},
        headers=admin_hdr,
    )
    assert enr_res.status_code == 201, enr_res.text
    enr_id = enr_res.json()["id"]

    # Transferring on the enrolment's own start_date without attendance returns clean 400
    # with earliest_allowed_date = 2026-04-11, never a 500 DB CheckViolation.
    same_start_transfer = client.post(
        f"/api/v1/school/enrolments/{enr_id}/transfer",
        json={"target_section_id": sec_b["id"], "effective_date": "2026-04-10"},
        headers=admin_hdr,
    )
    assert same_start_transfer.status_code == 400
    assert same_start_transfer.json()["error"]["code"] == "INVALID_EFFECTIVE_DATE"
    assert same_start_transfer.json()["error"]["details"]["earliest_allowed_date"] == "2026-04-11"

    # Cross-year and same-section transfers fail cleanly with 400.
    assert (
        client.post(
            f"/api/v1/school/enrolments/{enr_id}/transfer",
            json={"target_section_id": sec_next_year["id"], "effective_date": "2026-04-12"},
            headers=admin_hdr,
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/v1/school/enrolments/{enr_id}/transfer",
            json={"target_section_id": sec_a["id"], "effective_date": "2026-04-12"},
            headers=admin_hdr,
        ).status_code
        == 400
    )

    # Seed attendance on 2026-04-15 in section A so transfer before 2026-04-16 is rejected 409.
    with session_factory() as db:
        with db.begin():
            sess_a = AttendanceSession(
                school_id=school.id,
                academic_year_id=uuid.UUID(year1["id"]),
                section_id=uuid.UUID(sec_a["id"]),
                attendance_date=date(2026, 4, 15),
                status=AttendanceSessionStatus.OPEN,
                opened_by_id=admin.id,
            )
            db.add(sess_a)
            db.flush()
            db.add(
                AttendanceRecord(
                    school_id=school.id,
                    session_id=sess_a.id,
                    section_id=uuid.UUID(sec_a["id"]),
                    student_id=stu_unconsented.id,
                    attendance_date=date(2026, 4, 15),
                    status=AttendanceStatus.PRESENT,
                    capture_mode=AttendanceCaptureMode.ROSTER,
                    consent_state=AttendanceConsentState.CONSENT_PENDING,
                    marked_by_id=admin.id,
                )
            )

    for bad_eff in ("2026-04-10", "2026-04-14", "2026-04-15"):
        blocked = client.post(
            f"/api/v1/school/enrolments/{enr_id}/transfer",
            json={"target_section_id": sec_b["id"], "effective_date": bad_eff},
            headers=admin_hdr,
        )
        assert blocked.status_code == 409
        assert blocked.json()["error"]["code"] == "ENROLMENT_ATTENDANCE_CONFLICT"
        assert blocked.json()["error"]["details"]["earliest_allowed_date"] == "2026-04-16"

    # Transfer on earliest_allowed_date (2026-04-16) succeeds cleanly.
    ok_transfer = client.post(
        f"/api/v1/school/enrolments/{enr_id}/transfer",
        json={"target_section_id": sec_b["id"], "effective_date": "2026-04-16", "roll_number": 3},
        headers=admin_hdr,
    )
    assert ok_transfer.status_code == 200, ok_transfer.text
    prev = ok_transfer.json()["previous_enrolment"]
    new_enr = ok_transfer.json()["new_enrolment"]
    assert prev["status"] == "TRANSFERRED"
    assert prev["end_date"] == "2026-04-15"
    assert new_enr["status"] == "ACTIVE"
    assert new_enr["start_date"] == "2026-04-16"
    assert new_enr["roll_number"] == 3

    # Record attendance in section B on 2026-04-20 and verify withdrawal attendance guard.
    with session_factory() as db:
        with db.begin():
            sess_b = AttendanceSession(
                school_id=school.id,
                academic_year_id=uuid.UUID(year1["id"]),
                section_id=uuid.UUID(sec_b["id"]),
                attendance_date=date(2026, 4, 20),
                status=AttendanceSessionStatus.OPEN,
                opened_by_id=admin.id,
            )
            db.add(sess_b)
            db.flush()
            db.add(
                AttendanceRecord(
                    school_id=school.id,
                    session_id=sess_b.id,
                    section_id=uuid.UUID(sec_b["id"]),
                    student_id=stu_unconsented.id,
                    attendance_date=date(2026, 4, 20),
                    status=AttendanceStatus.PRESENT,
                    capture_mode=AttendanceCaptureMode.ROSTER,
                    consent_state=AttendanceConsentState.CONSENT_PENDING,
                    marked_by_id=admin.id,
                )
            )

    blocked_wd = client.post(
        f"/api/v1/school/enrolments/{new_enr['id']}/withdraw",
        json={"effective_date": "2026-04-20"},
        headers=admin_hdr,
    )
    assert blocked_wd.status_code == 409
    assert blocked_wd.json()["error"]["code"] == "ENROLMENT_ATTENDANCE_CONFLICT"
    assert blocked_wd.json()["error"]["details"]["earliest_allowed_date"] == "2026-04-21"

    ok_wd = client.post(
        f"/api/v1/school/enrolments/{new_enr['id']}/withdraw",
        json={"effective_date": "2026-04-21"},
        headers=admin_hdr,
    )
    assert ok_wd.status_code == 200
    assert ok_wd.json()["status"] == "WITHDRAWN"
    assert ok_wd.json()["end_date"] == "2026-04-20"

    # Re-withdrawing fails 409 ENROLMENT_NOT_ACTIVE.
    assert (
        client.post(
            f"/api/v1/school/enrolments/{new_enr['id']}/withdraw",
            json={"effective_date": "2026-04-25"},
            headers=admin_hdr,
        ).status_code
        == 409
    )

    # Re-enrolling inside withdrawn window fails 409 overlap; day after withdrawal succeeds.
    overlap_reenrol = client.post(
        f"/api/v1/school/sections/{sec_a['id']}/enrolments",
        json={"student_id": str(stu_unconsented.id), "start_date": "2026-04-20"},
        headers=admin_hdr,
    )
    assert overlap_reenrol.status_code == 409
    assert overlap_reenrol.json()["error"]["code"] == "ENROLMENT_DATE_OVERLAP"

    ok_reenrol = client.post(
        f"/api/v1/school/sections/{sec_a['id']}/enrolments",
        json={"student_id": str(stu_unconsented.id), "start_date": "2026-04-21", "roll_number": 9},
        headers=admin_hdr,
    )
    assert ok_reenrol.status_code == 201

    # Date-effective enrolment listing in section A vs B.
    sec_a_day15 = client.get(
        f"/api/v1/school/sections/{sec_a['id']}/enrolments?effective_date=2026-04-15",
        headers=admin_hdr,
    )
    assert sec_a_day15.status_code == 200
    assert sec_a_day15.json()["total"] == 1
    assert sec_a_day15.json()["items"][0]["status"] == "TRANSFERRED"

    sec_a_day16 = client.get(
        f"/api/v1/school/sections/{sec_a['id']}/enrolments?effective_date=2026-04-16",
        headers=admin_hdr,
    )
    assert sec_a_day16.status_code == 200
    assert sec_a_day16.json()["total"] == 0

    sec_b_day16 = client.get(
        f"/api/v1/school/sections/{sec_b['id']}/enrolments?effective_date=2026-04-16",
        headers=admin_hdr,
    )
    assert sec_b_day16.status_code == 200
    assert sec_b_day16.json()["total"] == 1

    # Inactive section rejects new enrolment while preserving existing historical rows.
    client.patch(
        f"/api/v1/school/sections/{sec_b['id']}",
        json={"is_active": False},
        headers=admin_hdr,
    )
    assert (
        client.post(
            f"/api/v1/school/sections/{sec_b['id']}/enrolments",
            json={"student_id": str(actors["student_consented"].id), "start_date": "2026-04-22"},
            headers=admin_hdr,
        ).status_code
        == 400
    )


def test_teacher_assignments_roster_pii_isolation_and_date_effective_view(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Verify teacher assignment lifecycle, 403 unassigned guard, date roster, and zero PII."""
    client, _, _, session_factory = pg_api_bundle
    actors = _seed_school_actors(session_factory)
    school = actors["school"]
    admin = actors["admin"]
    t_active = actors["teacher_active"]
    t_unassigned = actors["teacher_unassigned"]
    t_pending = actors["teacher_pending"]
    stu_con = actors["student_consented"]
    stu_uncon = actors["student_unconsented"]
    pw = str(actors["password"])
    assert isinstance(school, School)
    assert isinstance(admin, User)
    assert isinstance(t_active, User)
    assert isinstance(t_unassigned, User)
    assert isinstance(t_pending, User)
    assert isinstance(stu_con, User)
    assert isinstance(stu_uncon, User)
    assert admin.email and t_active.email and t_unassigned.email

    admin_hdr = _auth_headers(
        client, school_code=school.code, role="SCHOOL_ADMIN", email=admin.email, password=pw
    )
    t_act_hdr = _auth_headers(
        client, school_code=school.code, role="TEACHER", email=t_active.email, password=pw
    )
    t_un_hdr = _auth_headers(
        client, school_code=school.code, role="TEACHER", email=t_unassigned.email, password=pw
    )

    year = client.post(
        "/api/v1/school/academic-years",
        json={"name": "2026-2027", "start_date": "2026-04-01", "end_date": "2027-03-31"},
        headers=admin_hdr,
    ).json()
    cls = client.post(
        "/api/v1/school/classes",
        json={"name": "Class 8", "grade_level": 8},
        headers=admin_hdr,
    ).json()
    sec_a = client.post(
        "/api/v1/school/sections",
        json={"academic_year_id": year["id"], "class_id": cls["id"], "name": "A"},
        headers=admin_hdr,
    ).json()
    sec_b = client.post(
        "/api/v1/school/sections",
        json={"academic_year_id": year["id"], "class_id": cls["id"], "name": "B"},
        headers=admin_hdr,
    ).json()

    # Pending (unactivated) teacher and student cannot be assigned as teacher.
    assert (
        client.post(
            f"/api/v1/school/sections/{sec_a['id']}/teachers",
            json={"teacher_id": str(t_pending.id)},
            headers=admin_hdr,
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/v1/school/sections/{sec_a['id']}/teachers",
            json={"teacher_id": str(stu_con.id)},
            headers=admin_hdr,
        ).status_code
        == 400
    )

    # Assign teacher to Section A; duplicate returns 409.
    a1 = client.post(
        f"/api/v1/school/sections/{sec_a['id']}/teachers",
        json={"teacher_id": str(t_active.id), "assignment_role": "CLASS_TEACHER"},
        headers=admin_hdr,
    )
    assert a1.status_code == 201
    assert (
        client.post(
            f"/api/v1/school/sections/{sec_a['id']}/teachers",
            json={"teacher_id": str(t_active.id)},
            headers=admin_hdr,
        ).status_code
        == 409
    )

    # Enrol two students in A (on Apr 1 and Apr 5), then transfer stu_con to B on Apr 10.
    enr_con = client.post(
        f"/api/v1/school/sections/{sec_a['id']}/enrolments",
        json={"student_id": str(stu_con.id), "start_date": "2026-04-01", "roll_number": 1},
        headers=admin_hdr,
    ).json()
    client.post(
        f"/api/v1/school/sections/{sec_a['id']}/enrolments",
        json={"student_id": str(stu_uncon.id), "start_date": "2026-04-05", "roll_number": 2},
        headers=admin_hdr,
    )
    client.post(
        f"/api/v1/school/enrolments/{enr_con['id']}/transfer",
        json={"target_section_id": sec_b["id"], "effective_date": "2026-04-10", "roll_number": 4},
        headers=admin_hdr,
    )

    # Assigned teacher sees Section A; unassigned teacher sees 0 sections and gets 403 on roster.
    t_secs = client.get("/api/v1/teacher/sections?limit=10&offset=0", headers=t_act_hdr)
    assert t_secs.status_code == 200
    assert t_secs.json()["total"] == 1
    assert t_secs.json()["items"][0]["section_id"] == sec_a["id"]

    t_un_secs = client.get("/api/v1/teacher/sections", headers=t_un_hdr)
    assert t_un_secs.status_code == 200
    assert t_un_secs.json()["total"] == 0

    unassigned_roster = client.get(
        f"/api/v1/teacher/sections/{sec_a['id']}/roster?attendance_date=2026-04-06",
        headers=t_un_hdr,
    )
    assert unassigned_roster.status_code == 403
    assert unassigned_roster.json()["error"]["code"] == "TEACHER_NOT_ASSIGNED_TO_SECTION"

    # Historical date Apr 3 excludes stu_uncon (joined Apr 5) and includes stu_con without PII.
    r_apr3 = client.get(
        f"/api/v1/teacher/sections/{sec_a['id']}/roster?attendance_date=2026-04-03",
        headers=t_act_hdr,
    )
    assert r_apr3.status_code == 200, r_apr3.text
    assert r_apr3.json()["total"] == 1
    item3 = r_apr3.json()["items"][0]
    assert item3["student_id"] == str(stu_con.id)
    assert item3["consent_state"] == "GRANTED"
    assert item3["attendance_card_granted"] is True
    assert "email" not in item3
    assert "phone" not in item3
    assert stu_con.email not in r_apr3.text
    assert stu_con.phone not in r_apr3.text

    # Apr 6 shows both students paginated; Apr 10 shows only stu_uncon cleanly.
    r_apr6_p2 = client.get(
        f"/api/v1/teacher/sections/{sec_a['id']}/roster?attendance_date=2026-04-06&limit=1&offset=1",
        headers=t_act_hdr,
    )
    assert r_apr6_p2.status_code == 200
    assert r_apr6_p2.json()["total"] == 2
    assert len(r_apr6_p2.json()["items"]) == 1
    assert r_apr6_p2.json()["items"][0]["student_id"] == str(stu_uncon.id)
    assert r_apr6_p2.json()["items"][0]["consent_state"] == "CONSENT_PENDING"
    assert r_apr6_p2.json()["items"][0]["attendance_card_granted"] is False
    assert stu_uncon.email not in r_apr6_p2.text
    assert stu_uncon.phone not in r_apr6_p2.text

    r_apr10 = client.get(
        f"/api/v1/teacher/sections/{sec_a['id']}/roster?attendance_date=2026-04-10",
        headers=t_act_hdr,
    )
    assert r_apr10.status_code == 200
    assert r_apr10.json()["total"] == 1
    assert r_apr10.json()["items"][0]["student_id"] == str(stu_uncon.id)

    # Unassign cuts off access immediately; re-unassign -> 409; re-assign works cleanly.
    unassign = client.post(
        f"/api/v1/school/sections/{sec_a['id']}/teachers/{t_active.id}/unassign",
        headers=admin_hdr,
    )
    assert unassign.status_code == 200
    assert unassign.json()["is_active"] is False

    assert (
        client.get(
            f"/api/v1/teacher/sections/{sec_a['id']}/roster?attendance_date=2026-04-10",
            headers=t_act_hdr,
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/school/sections/{sec_a['id']}/teachers/{t_active.id}/unassign",
            headers=admin_hdr,
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/v1/school/sections/{sec_a['id']}/teachers",
            json={"teacher_id": str(t_active.id), "assignment_role": "CO_TEACHER"},
            headers=admin_hdr,
        ).status_code
        == 201
    )


def test_all_endpoints_role_cross_school_and_unassigned_teacher_matrix(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Exercise every PR 3B endpoint for 401/403 role isolation, 404 cross-school, and teacher."""
    client, _, _, session_factory = pg_api_bundle
    sa_hdr = _seed_super_admin_headers(client, session_factory)
    a = _seed_school_actors(session_factory)
    b = _seed_school_actors(session_factory)

    school_a = a["school"]
    school_b = b["school"]
    admin_a = a["admin"]
    admin_b = b["admin"]
    t_assigned_a = a["teacher_active"]
    t_unassigned_a = a["teacher_unassigned"]
    t_b = b["teacher_active"]
    parent_a = a["parent"]
    stu_a = a["student_consented"]
    prof_a = a["student_consented_profile"]
    stu_b = b["student_consented"]

    assert isinstance(school_a, School) and isinstance(school_b, School)
    assert isinstance(admin_a, User) and isinstance(admin_b, User)
    assert isinstance(t_assigned_a, User) and isinstance(t_unassigned_a, User)
    assert isinstance(t_b, User) and isinstance(parent_a, User)
    assert isinstance(stu_a, User) and isinstance(prof_a, StudentProfile)
    assert isinstance(stu_b, User)
    assert admin_a.email and admin_b.email and t_assigned_a.email and t_unassigned_a.email
    assert t_b.email and parent_a.email

    pw_a = str(a["password"])
    pw_b = str(b["password"])
    hdr_admin_a = _auth_headers(
        client, school_code=school_a.code, role="SCHOOL_ADMIN", email=admin_a.email, password=pw_a
    )
    hdr_admin_b = _auth_headers(
        client, school_code=school_b.code, role="SCHOOL_ADMIN", email=admin_b.email, password=pw_b
    )
    hdr_t_assigned_a = _auth_headers(
        client, school_code=school_a.code, role="TEACHER", email=t_assigned_a.email, password=pw_a
    )
    hdr_t_unassigned_a = _auth_headers(
        client, school_code=school_a.code, role="TEACHER", email=t_unassigned_a.email, password=pw_a
    )
    hdr_t_b = _auth_headers(
        client, school_code=school_b.code, role="TEACHER", email=t_b.email, password=pw_b
    )
    hdr_parent_a = _auth_headers(
        client, school_code=school_a.code, role="PARENT", email=parent_a.email, password=pw_a
    )
    hdr_student_a = _auth_headers(
        client,
        school_code=school_a.code,
        role="STUDENT",
        admission_number=prof_a.admission_number,
        password=pw_a,
    )

    # Seed School A resources via Admin A and School B section via Admin B.
    y_a = client.post(
        "/api/v1/school/academic-years",
        json={"name": "2026-2027", "start_date": "2026-04-01", "end_date": "2027-03-31"},
        headers=hdr_admin_a,
    ).json()["id"]
    c_a = client.post(
        "/api/v1/school/classes",
        json={"name": "Class 1", "grade_level": 1},
        headers=hdr_admin_a,
    ).json()["id"]
    s_a1 = client.post(
        "/api/v1/school/sections",
        json={"academic_year_id": y_a, "class_id": c_a, "name": "A"},
        headers=hdr_admin_a,
    ).json()["id"]
    enr_a = client.post(
        f"/api/v1/school/sections/{s_a1}/enrolments",
        json={"student_id": str(stu_a.id), "start_date": "2026-04-01", "roll_number": 1},
        headers=hdr_admin_a,
    ).json()["id"]
    client.post(
        f"/api/v1/school/sections/{s_a1}/teachers",
        json={"teacher_id": str(t_assigned_a.id)},
        headers=hdr_admin_a,
    )

    y_b = client.post(
        "/api/v1/school/academic-years",
        json={"name": "2026-2027", "start_date": "2026-04-01", "end_date": "2027-03-31"},
        headers=hdr_admin_b,
    ).json()["id"]
    c_b = client.post(
        "/api/v1/school/classes",
        json={"name": "Class 1", "grade_level": 1},
        headers=hdr_admin_b,
    ).json()["id"]
    s_b = client.post(
        "/api/v1/school/sections",
        json={"academic_year_id": y_b, "class_id": c_b, "name": "B"},
        headers=hdr_admin_b,
    ).json()["id"]

    # 1. Role matrix across ALL 18 /school/* endpoints (403 for teacher/parent/student/super).
    school_calls: list[tuple[str, str, dict[str, object] | None]] = [
        ("GET", "/api/v1/school/settings/timezone", None),
        ("PATCH", "/api/v1/school/settings/timezone", {"timezone": "UTC"}),
        (
            "POST",
            "/api/v1/school/academic-years",
            {"name": "X", "start_date": "2028-04-01", "end_date": "2029-03-31"},
        ),
        ("GET", "/api/v1/school/academic-years", None),
        ("POST", f"/api/v1/school/academic-years/{y_a}/set-current", None),
        ("POST", "/api/v1/school/classes", {"name": "C2", "grade_level": 2}),
        ("GET", "/api/v1/school/classes", None),
        ("PATCH", f"/api/v1/school/classes/{c_a}", {"name": "Renamed"}),
        (
            "POST",
            "/api/v1/school/sections",
            {"academic_year_id": y_a, "class_id": c_a, "name": "Z"},
        ),
        ("GET", "/api/v1/school/sections", None),
        ("PATCH", f"/api/v1/school/sections/{s_a1}", {"name": "Z"}),
        (
            "POST",
            f"/api/v1/school/sections/{s_a1}/enrolments",
            {"student_id": str(stu_a.id), "start_date": "2026-04-01"},
        ),
        ("GET", f"/api/v1/school/sections/{s_a1}/enrolments", None),
        (
            "POST",
            f"/api/v1/school/enrolments/{enr_a}/transfer",
            {"target_section_id": s_a1, "effective_date": "2026-04-05"},
        ),
        (
            "POST",
            f"/api/v1/school/enrolments/{enr_a}/withdraw",
            {"effective_date": "2026-04-05"},
        ),
        (
            "POST",
            f"/api/v1/school/sections/{s_a1}/teachers",
            {"teacher_id": str(t_assigned_a.id)},
        ),
        ("GET", f"/api/v1/school/sections/{s_a1}/teachers", None),
        ("POST", f"/api/v1/school/sections/{s_a1}/teachers/{t_assigned_a.id}/unassign", None),
    ]
    for method, path, body in school_calls:
        assert client.request(method, path, json=body).status_code == 401
        for bad_hdr in (
            hdr_t_assigned_a,
            hdr_t_unassigned_a,
            hdr_parent_a,
            hdr_student_a,
            sa_hdr,
        ):
            res = client.request(method, path, json=body, headers=bad_hdr)
            assert res.status_code == 403, (
                f"Expected 403 on {method} {path}, got {res.status_code}"
            )

    # 2. Role matrix across /teacher/* endpoints (403 for non-teachers and unassigned teacher).
    for method, path in (
        ("GET", "/api/v1/teacher/sections"),
        ("GET", f"/api/v1/teacher/sections/{s_a1}/roster"),
    ):
        assert client.request(method, path).status_code == 401
        for bad_hdr in (hdr_admin_a, hdr_parent_a, hdr_student_a, sa_hdr):
            assert client.request(method, path, headers=bad_hdr).status_code == 403

    unassigned_res = client.get(
        f"/api/v1/teacher/sections/{s_a1}/roster",
        headers=hdr_t_unassigned_a,
    )
    assert unassigned_res.status_code == 403
    assert (
        client.get(f"/api/v1/teacher/sections/{s_a1}/roster", headers=hdr_t_b).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/teacher/sections/{s_b}/roster",
            headers=hdr_t_assigned_a,
        ).status_code
        == 404
    )

    # 3. Cross-school 404s for School B Admin hitting School A IDs (and empty lists).
    cross_school_404s: list[tuple[str, str, dict[str, object] | None]] = [
        ("POST", f"/api/v1/school/academic-years/{y_a}/set-current", None),
        ("PATCH", f"/api/v1/school/classes/{c_a}", {"name": "Steal"}),
        (
            "POST",
            "/api/v1/school/sections",
            {"academic_year_id": y_a, "class_id": c_a, "name": "X"},
        ),
        (
            "POST",
            "/api/v1/school/sections",
            {"academic_year_id": y_b, "class_id": c_a, "name": "X"},
        ),
        (
            "POST",
            "/api/v1/school/sections",
            {"academic_year_id": y_a, "class_id": c_b, "name": "X"},
        ),
        ("PATCH", f"/api/v1/school/sections/{s_a1}", {"name": "Steal"}),
        (
            "POST",
            f"/api/v1/school/sections/{s_a1}/enrolments",
            {"student_id": str(stu_b.id), "start_date": "2026-04-02"},
        ),
        (
            "POST",
            f"/api/v1/school/sections/{s_b}/enrolments",
            {"student_id": str(stu_a.id), "start_date": "2026-04-02"},
        ),
        ("GET", f"/api/v1/school/sections/{s_a1}/enrolments", None),
        (
            "POST",
            f"/api/v1/school/enrolments/{enr_a}/transfer",
            {"target_section_id": s_b, "effective_date": "2026-04-05"},
        ),
        ("POST", f"/api/v1/school/enrolments/{enr_a}/withdraw", {"effective_date": "2026-04-05"}),
        ("POST", f"/api/v1/school/sections/{s_a1}/teachers", {"teacher_id": str(t_b.id)}),
        ("POST", f"/api/v1/school/sections/{s_b}/teachers", {"teacher_id": str(t_assigned_a.id)}),
        ("GET", f"/api/v1/school/sections/{s_a1}/teachers", None),
        ("POST", f"/api/v1/school/sections/{s_a1}/teachers/{t_assigned_a.id}/unassign", None),
        ("POST", f"/api/v1/school/sections/{s_b}/teachers/{t_assigned_a.id}/unassign", None),
    ]
    for method, path, body in cross_school_404s:
        res = client.request(method, path, json=body, headers=hdr_admin_b)
        assert res.status_code == 404, (
            f"Expected 404 on cross-school {method} {path}, got {res.status_code}"
        )

    # Verify Admin A cannot transfer School A enrolment into School B target section.
    assert (
        client.post(
            f"/api/v1/school/enrolments/{enr_a}/transfer",
            json={"target_section_id": s_b, "effective_date": "2026-04-05"},
            headers=hdr_admin_a,
        ).status_code
        == 404
    )

    # Confirm School B sees only its own year/class/section in list endpoints.
    b_years = client.get("/api/v1/school/academic-years", headers=hdr_admin_b).json()["items"]
    b_classes = client.get("/api/v1/school/classes", headers=hdr_admin_b).json()["items"]
    b_sections = client.get("/api/v1/school/sections", headers=hdr_admin_b).json()["items"]
    assert [it["id"] for it in b_years] == [y_b]
    assert [it["id"] for it in b_classes] == [c_b]
    assert [it["id"] for it in b_sections] == [s_b]

    # Confirm platform audit endpoint never leaks student PII from Phase 3 mutations.
    plat_logs = client.get("/api/v1/platform/audit-logs?limit=50", headers=sa_hdr)
    assert plat_logs.status_code == 200
    assert prof_a.admission_number not in plat_logs.text
    assert stu_a.full_name not in plat_logs.text
    assert stu_a.email not in plat_logs.text


def test_concurrent_races_set_current_enrol_transfer_and_roll_number(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Concurrent set-current, enrol, transfer, and roll races return 409/200, never 500."""
    client, email_adapter, settings, session_factory = pg_api_bundle
    actors = _seed_school_actors(session_factory)
    school = actors["school"]
    admin = actors["admin"]
    stu1 = actors["student_consented"]
    stu2 = actors["student_unconsented"]
    pw = str(actors["password"])
    assert isinstance(school, School)
    assert isinstance(admin, User)
    assert isinstance(stu1, User)
    assert isinstance(stu2, User)
    assert admin.email is not None

    admin_hdr = _auth_headers(
        client, school_code=school.code, role="SCHOOL_ADMIN", email=admin.email, password=pw
    )

    app = create_app(
        settings,
        session_factory=session_factory,
        email_adapter=email_adapter,
    )

    # 1. Concurrent POST /academic-years with is_current=True -> [201, 409].
    post_cur_barrier = Barrier(2)

    def _create_cur_year(idx: int) -> int:
        with TestClient(app) as local_client:
            post_cur_barrier.wait()
            return local_client.post(
                "/api/v1/school/academic-years",
                json={
                    "name": f"203{idx}-203{idx + 1}",
                    "start_date": f"203{idx}-04-01",
                    "end_date": f"203{idx + 1}-03-31",
                    "is_current": True,
                },
                headers=admin_hdr,
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        post_cur_statuses = sorted(pool.map(_create_cur_year, [1, 2]))
    assert post_cur_statuses == [201, 409]

    # 2. Concurrent set-current on same target year -> [200, 409]; on distinct years -> never 500.
    y_alt1 = client.post(
        "/api/v1/school/academic-years",
        json={"name": "2026-2027", "start_date": "2026-04-01", "end_date": "2027-03-31"},
        headers=admin_hdr,
    ).json()["id"]
    y_alt2 = client.post(
        "/api/v1/school/academic-years",
        json={"name": "2027-2028", "start_date": "2027-04-01", "end_date": "2028-03-31"},
        headers=admin_hdr,
    ).json()["id"]

    same_set_barrier = Barrier(2)

    def _set_same(_idx: int) -> int:
        with TestClient(app) as local_client:
            same_set_barrier.wait()
            return local_client.post(
                f"/api/v1/school/academic-years/{y_alt1}/set-current",
                headers=admin_hdr,
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        same_set_statuses = sorted(pool.map(_set_same, [0, 1]))
    assert same_set_statuses == [200, 409]

    diff_set_barrier = Barrier(2)

    def _set_diff(target_id: str) -> int:
        with TestClient(app) as local_client:
            diff_set_barrier.wait()
            return local_client.post(
                f"/api/v1/school/academic-years/{target_id}/set-current",
                headers=admin_hdr,
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        diff_set_statuses = list(pool.map(_set_diff, [y_alt2, y_alt1]))
    assert all(code in {200, 409} for code in diff_set_statuses)
    assert 500 not in diff_set_statuses

    with session_factory() as db:
        current_count = len(
            list(
                db.execute(
                    select(AcademicYear.id).where(
                        AcademicYear.school_id == school.id,
                        AcademicYear.is_current.is_(True),
                    )
                ).scalars()
            )
        )
    assert current_count == 1

    # Seed class + 3 sections under y_alt1 for enrolment/roll/transfer races.
    cls_id = client.post(
        "/api/v1/school/classes",
        json={"name": "Class 10", "grade_level": 10},
        headers=admin_hdr,
    ).json()["id"]
    sec_a = client.post(
        "/api/v1/school/sections",
        json={"academic_year_id": y_alt1, "class_id": cls_id, "name": "A"},
        headers=admin_hdr,
    ).json()["id"]
    sec_b = client.post(
        "/api/v1/school/sections",
        json={"academic_year_id": y_alt1, "class_id": cls_id, "name": "B"},
        headers=admin_hdr,
    ).json()["id"]
    sec_c = client.post(
        "/api/v1/school/sections",
        json={"academic_year_id": y_alt1, "class_id": cls_id, "name": "C"},
        headers=admin_hdr,
    ).json()["id"]

    # 3. Concurrent enrol of same student into sec_a and sec_b -> [201, 409].
    enrol_barrier = Barrier(2)

    def _race_enrol(section_id: str) -> int:
        with TestClient(app) as local_client:
            enrol_barrier.wait()
            return local_client.post(
                f"/api/v1/school/sections/{section_id}/enrolments",
                json={"student_id": str(stu1.id), "start_date": "2026-04-01", "roll_number": 1},
                headers=admin_hdr,
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        enrol_statuses = sorted(pool.map(_race_enrol, [sec_a, sec_b]))
    assert enrol_statuses == [201, 409]

    # Locate active enrolment for stu1 cleanly, then withdraw/test transfer & same-roll races.
    with session_factory() as db:
        stu1_enr = db.execute(
            select(StudentEnrolment).where(
                StudentEnrolment.school_id == school.id,
                StudentEnrolment.student_id == stu1.id,
                StudentEnrolment.academic_year_id == uuid.UUID(y_alt1),
            )
        ).scalar_one()

    # 4. Concurrent transfer of same enrolment to two target sections -> [200, 409].
    targets = [t for t in (sec_a, sec_b, sec_c) if uuid.UUID(t) != stu1_enr.section_id][:2]
    tr_barrier = Barrier(2)

    def _race_transfer(target_id: str) -> int:
        with TestClient(app) as local_client:
            tr_barrier.wait()
            return local_client.post(
                f"/api/v1/school/enrolments/{stu1_enr.id}/transfer",
                json={
                    "target_section_id": target_id,
                    "effective_date": "2026-04-10",
                    "roll_number": 11,
                },
                headers=admin_hdr,
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        tr_statuses = sorted(pool.map(_race_transfer, targets))
    assert tr_statuses == [200, 409]

    # 5. Concurrent enrol with the same roll number -> [201, 409] using a fresh section + student.
    sec_d = client.post(
        "/api/v1/school/sections",
        json={"academic_year_id": y_alt1, "class_id": cls_id, "name": "D"},
        headers=admin_hdr,
    ).json()["id"]
    with session_factory() as db:
        with db.begin():
            stu3 = User(
                school_id=school.id,
                role=UserRole.STUDENT,
                full_name="Student Roll Race",
                username=f"adm_rr_{_uid_tag().lower()}",
                is_active=True,
                token_version=1,
            )
            db.add(stu3)
            db.flush()
            db.add(
                StudentProfile(
                    school_id=school.id,
                    user_id=stu3.id,
                    admission_number=f"ADMRR-{_uid_tag()}",
                    student_card_code=generate_student_card_code(school.code),
                    grade_level=10,
                )
            )
            stu3_id = stu3.id

    roll_barrier = Barrier(2)

    def _race_roll(student_uuid: uuid.UUID) -> int:
        with TestClient(app) as local_client:
            roll_barrier.wait()
            return local_client.post(
                f"/api/v1/school/sections/{sec_d}/enrolments",
                json={
                    "student_id": str(student_uuid),
                    "start_date": "2026-04-01",
                    "roll_number": 5,
                },
                headers=admin_hdr,
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        roll_statuses = sorted(pool.map(_race_roll, [stu2.id, stu3_id]))
    assert roll_statuses == [201, 409]


def test_list_sections_returns_batched_class_teacher_and_active_student_counts(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Verify /school/sections includes active CLASS_TEACHER names and ACTIVE student counts."""
    client, _, _, session_factory = pg_api_bundle
    actors = _seed_school_actors(session_factory)
    school = actors["school"]
    admin = actors["admin"]
    class_teacher = actors["teacher_active"]
    co_teacher = actors["teacher_unassigned"]
    stu1 = actors["student_consented"]
    stu2 = actors["student_unconsented"]
    pw = str(actors["password"])
    assert isinstance(school, School)
    assert isinstance(admin, User)
    assert isinstance(class_teacher, User)
    assert isinstance(co_teacher, User)
    assert isinstance(stu1, User)
    assert isinstance(stu2, User)
    assert admin.email is not None

    admin_hdr = _auth_headers(
        client,
        school_code=school.code,
        role="SCHOOL_ADMIN",
        email=admin.email,
        password=pw,
    )
    year = client.post(
        "/api/v1/school/academic-years",
        json={
            "name": "2026-2027",
            "start_date": "2026-04-01",
            "end_date": "2027-03-31",
            "is_current": True,
        },
        headers=admin_hdr,
    ).json()
    cls = client.post(
        "/api/v1/school/classes",
        json={"name": "Class 8", "grade_level": 8},
        headers=admin_hdr,
    ).json()
    sec_a = client.post(
        "/api/v1/school/sections",
        json={"academic_year_id": year["id"], "class_id": cls["id"], "name": "A"},
        headers=admin_hdr,
    ).json()
    sec_b = client.post(
        "/api/v1/school/sections",
        json={"academic_year_id": year["id"], "class_id": cls["id"], "name": "B"},
        headers=admin_hdr,
    ).json()

    # Assign one CLASS_TEACHER and one CO_TEACHER to Section A; only CLASS_TEACHER shows.
    assert (
        client.post(
            f"/api/v1/school/sections/{sec_a['id']}/teachers",
            json={"teacher_id": str(class_teacher.id), "assignment_role": "CLASS_TEACHER"},
            headers=admin_hdr,
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/api/v1/school/sections/{sec_a['id']}/teachers",
            json={"teacher_id": str(co_teacher.id), "assignment_role": "CO_TEACHER"},
            headers=admin_hdr,
        ).status_code
        == 201
    )

    # Enrol two active students into Section A, then transfer stu2 -> Section B on 2026-05-01
    # (previous end_date = 2026-04-30, new start_date = 2026-05-01).
    assert (
        client.post(
            f"/api/v1/school/sections/{sec_a['id']}/enrolments",
            json={"student_id": str(stu1.id), "start_date": "2026-04-10", "roll_number": 1},
            headers=admin_hdr,
        ).status_code
        == 201
    )
    enr2 = client.post(
        f"/api/v1/school/sections/{sec_a['id']}/enrolments",
        json={"student_id": str(stu2.id), "start_date": "2026-04-10", "roll_number": 2},
        headers=admin_hdr,
    )
    assert enr2.status_code == 201

    transfer_res = client.post(
        f"/api/v1/school/enrolments/{enr2.json()['id']}/transfer",
        json={"target_section_id": sec_b["id"], "effective_date": "2026-05-01", "roll_number": 1},
        headers=admin_hdr,
    )
    assert transfer_res.status_code == 200
    assert transfer_res.json()["previous_enrolment"]["end_date"] == "2026-04-30"
    assert transfer_res.json()["new_enrolment"]["start_date"] == "2026-05-01"

    sec_list = client.get(
        f"/api/v1/school/sections?academic_year_id={year['id']}",
        headers=admin_hdr,
    )
    assert sec_list.status_code == 200
    by_id = {item["id"]: item for item in sec_list.json()["items"]}
    assert by_id[sec_a["id"]]["class_teacher_names"] == [class_teacher.full_name]
    assert by_id[sec_a["id"]]["active_student_count"] == 1
    assert by_id[sec_b["id"]]["class_teacher_names"] == []
    assert by_id[sec_b["id"]]["active_student_count"] == 1

    # Withdraw stu2 on 2026-05-15 -> end_date is 2026-05-14 (day before effective_date),
    # and active_student_count drops to 0.
    withdraw_res = client.post(
        f"/api/v1/school/enrolments/{transfer_res.json()['new_enrolment']['id']}/withdraw",
        json={"effective_date": "2026-05-15"},
        headers=admin_hdr,
    )
    assert withdraw_res.status_code == 200
    assert withdraw_res.json()["end_date"] == "2026-05-14"

    sec_list_after = client.get(
        f"/api/v1/school/sections?academic_year_id={year['id']}",
        headers=admin_hdr,
    )
    assert sec_list_after.status_code == 200
    by_id_after = {item["id"]: item for item in sec_list_after.json()["items"]}
    assert by_id_after[sec_b["id"]]["active_student_count"] == 0
