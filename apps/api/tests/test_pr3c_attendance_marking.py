"""PR 3C real PostgreSQL attendance marking, card scan, cutoff, audit, and race tests.

All runtime checks execute against real PostgreSQL (``schoolsync_test``) connected as
the non-owner ``schoolsync_app`` database role.
"""

from __future__ import annotations

import secrets
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from threading import Barrier
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.security import generate_student_card_code, hash_password
from app.main import create_app
from app.models import (
    AcademicYear,
    AttendanceRecord,
    AttendanceSession,
    AuditLog,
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
from app.services import academic_setup as academic_setup_svc
from app.services import attendance as attendance_svc
from app.services.bootstrap import bootstrap_super_admin
from app.services.email import InMemoryTestEmailAdapter


def _uid_tag() -> str:
    """Return short unique uppercase tag for isolated fixture values."""
    return uuid.uuid4().hex[:8].upper()


def _digits8() -> str:
    """Return 8 random numeric digits for unique test E.164 phones."""
    return str(uuid.uuid4().int % 100_000_000).zfill(8)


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


def _seed_school_with_attendance_fixture(
    session_factory: sessionmaker[Session],
    *,
    timezone: str = "Asia/Kolkata",
) -> dict[str, object]:
    """Seed one school, academic year, two sections, teachers, parent, and 3 students."""
    tag = _uid_tag().lower()
    code = f"ATT_{_uid_tag()}"
    pw = f"TestAttend!{secrets.token_hex(6)}"
    pw_hash = hash_password(pw)
    now = datetime.now(UTC)
    local_today = now.astimezone(ZoneInfo(timezone)).date()
    year_start = local_today - timedelta(days=30)
    year_end = local_today + timedelta(days=300)

    with session_factory() as db:
        with db.begin():
            school = School(
                name=f"Attendance School {code}",
                code=code,
                city="Jaipur",
                state="Rajasthan",
                timezone=timezone,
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
            teacher = User(
                school_id=school.id,
                role=UserRole.TEACHER,
                full_name=f"Teacher {tag}",
                email=f"t1_{tag}@school.test",
                phone=f"+9192{_digits8()}",
                password_hash=pw_hash,
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            co_teacher = User(
                school_id=school.id,
                role=UserRole.TEACHER,
                full_name=f"CoTeacher {tag}",
                email=f"t2_{tag}@school.test",
                phone=f"+9193{_digits8()}",
                password_hash=pw_hash,
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            unassigned_teacher = User(
                school_id=school.id,
                role=UserRole.TEACHER,
                full_name=f"Unassigned {tag}",
                email=f"t3_{tag}@school.test",
                phone=f"+9194{_digits8()}",
                password_hash=pw_hash,
                email_verified_at=now,
                activated_at=now,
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
            # s1: activated + dual consent; s2: UNACTIVATED + dual consent; s3: no consent.
            s1 = User(
                school_id=school.id,
                role=UserRole.STUDENT,
                full_name=f"Student One {tag}",
                email=f"s1_pii_{tag}@private.test",
                phone=f"+9196{_digits8()}",
                username=f"adm1_{tag}",
                password_hash=pw_hash,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            s2 = User(
                school_id=school.id,
                role=UserRole.STUDENT,
                full_name=f"Student Unactivated Consented {tag}",
                email=f"s2_pii_{tag}@private.test",
                phone=f"+9197{_digits8()}",
                username=f"adm2_{tag}",
                password_hash=None,
                activated_at=None,
                is_active=True,
                token_version=1,
            )
            s3 = User(
                school_id=school.id,
                role=UserRole.STUDENT,
                full_name=f"Student Unconsented {tag}",
                email=f"s3_pii_{tag}@private.test",
                phone=f"+9198{_digits8()}",
                username=f"adm3_{tag}",
                password_hash=None,
                activated_at=None,
                is_active=True,
                token_version=1,
            )
            db.add_all([admin, teacher, co_teacher, unassigned_teacher, parent, s1, s2, s3])
            db.flush()

            p1 = StudentProfile(
                school_id=school.id,
                user_id=s1.id,
                admission_number=f"A1-{_uid_tag()}",
                student_card_code=generate_student_card_code(code),
                grade_level=6,
            )
            p2 = StudentProfile(
                school_id=school.id,
                user_id=s2.id,
                admission_number=f"A2-{_uid_tag()}",
                student_card_code=generate_student_card_code(code),
                grade_level=6,
            )
            p3 = StudentProfile(
                school_id=school.id,
                user_id=s3.id,
                admission_number=f"A3-{_uid_tag()}",
                student_card_code=generate_student_card_code(code),
                grade_level=6,
            )
            db.add_all([p1, p2, p3])
            db.flush()

            for stu in (s1, s2):
                db.add(
                    ParentStudent(
                        school_id=school.id,
                        parent_id=parent.id,
                        student_id=stu.id,
                        relationship_type=RelationshipType.MOTHER,
                        status=LinkStatus.ACTIVE,
                        verified_by_id=admin.id,
                    )
                )
            db.flush()
            for stu in (s1, s2):
                for ctype in (ConsentType.DATA_PROCESSING, ConsentType.ATTENDANCE_CARD):
                    db.add(
                        ParentConsent(
                            school_id=school.id,
                            parent_id=parent.id,
                            student_id=stu.id,
                            consent_type=ctype,
                            consent_version="v1.0",
                            status=ConsentStatus.GRANTED,
                            captured_via=ConsentCaptureChannel.WEB_PORTAL,
                            recorded_by_id=parent.id,
                        )
                    )

            year = AcademicYear(
                school_id=school.id,
                name="2026-2027",
                start_date=year_start,
                end_date=year_end,
                is_current=True,
            )
            cls = SchoolClass(school_id=school.id, name="Class 6", grade_level=6)
            db.add_all([year, cls])
            db.flush()

            sec_a = Section(
                school_id=school.id,
                academic_year_id=year.id,
                class_id=cls.id,
                name="A",
            )
            sec_b = Section(
                school_id=school.id,
                academic_year_id=year.id,
                class_id=cls.id,
                name="B",
            )
            db.add_all([sec_a, sec_b])
            db.flush()

            db.add_all(
                [
                    TeacherSectionAssignment(
                        school_id=school.id,
                        section_id=sec_a.id,
                        teacher_id=teacher.id,
                        assignment_role=TeacherAssignmentRole.CLASS_TEACHER,
                        assigned_by_id=admin.id,
                    ),
                    TeacherSectionAssignment(
                        school_id=school.id,
                        section_id=sec_a.id,
                        teacher_id=co_teacher.id,
                        assignment_role=TeacherAssignmentRole.CO_TEACHER,
                        assigned_by_id=admin.id,
                    ),
                    StudentEnrolment(
                        school_id=school.id,
                        academic_year_id=year.id,
                        section_id=sec_a.id,
                        student_id=s1.id,
                        roll_number=1,
                        start_date=year_start,
                        enrolled_by_id=admin.id,
                    ),
                    StudentEnrolment(
                        school_id=school.id,
                        academic_year_id=year.id,
                        section_id=sec_a.id,
                        student_id=s2.id,
                        roll_number=2,
                        start_date=year_start,
                        enrolled_by_id=admin.id,
                    ),
                    StudentEnrolment(
                        school_id=school.id,
                        academic_year_id=year.id,
                        section_id=sec_a.id,
                        student_id=s3.id,
                        roll_number=3,
                        start_date=year_start,
                        enrolled_by_id=admin.id,
                    ),
                ]
            )

        return {
            "school": school,
            "password": pw,
            "local_today": local_today,
            "year": year,
            "sec_a": sec_a,
            "sec_b": sec_b,
            "admin": admin,
            "teacher": teacher,
            "co_teacher": co_teacher,
            "unassigned_teacher": unassigned_teacher,
            "parent": parent,
            "s1": s1,
            "p1": p1,
            "s2": s2,
            "p2": p2,
            "s3": s3,
            "p3": p3,
        }


def test_roster_save_card_coexistence_conflicts_completeness_and_not_marked(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Verify NOT_MARKED semantics, card coexistence, 409 conflicts, and strict submit."""
    client, _, _, session_factory = pg_api_bundle
    fx = _seed_school_with_attendance_fixture(session_factory)
    school = fx["school"]
    admin = fx["admin"]
    teacher = fx["teacher"]
    co_teacher = fx["co_teacher"]
    sec_a = fx["sec_a"]
    s1, s2, s3 = fx["s1"], fx["s2"], fx["s3"]
    p2 = fx["p2"]
    today = fx["local_today"]
    pw = str(fx["password"])
    assert isinstance(school, School)
    assert isinstance(admin, User) and isinstance(teacher, User) and isinstance(co_teacher, User)
    assert isinstance(sec_a, Section)
    assert isinstance(s1, User) and isinstance(s2, User) and isinstance(s3, User)
    assert isinstance(p2, StudentProfile)
    assert isinstance(today, date)
    assert admin.email and teacher.email and co_teacher.email

    t_hdr = _login_hdr(
        client, school_code=school.code, role="TEACHER", email=teacher.email, password=pw
    )
    co_hdr = _login_hdr(
        client, school_code=school.code, role="TEACHER", email=co_teacher.email, password=pw
    )

    # 1. Before any marking, GET returns all 3 enrolled students explicitly as NOT_MARKED, no PII.
    initial = client.get(
        f"/api/v1/teacher/sections/{sec_a.id}/attendance?attendance_date={today.isoformat()}",
        headers=t_hdr,
    )
    assert initial.status_code == 200, initial.text
    ij = initial.json()
    assert ij["summary"]["total_students"] == 3
    assert ij["summary"]["not_marked_count"] == 3
    assert ij["summary"]["absent_count"] == 0
    assert all(
        row["marking_status"] == "NOT_MARKED" and row["status"] is None for row in ij["entries"]
    )
    for student_obj in (s1, s2, s3):
        assert student_obj.email not in initial.text
        assert student_obj.phone not in initial.text

    # 2. CARD_SCAN succeeds for UNACTIVATED dual-consented student s2 (creates CARD_SCAN mark).
    scan_res = client.post(
        f"/api/v1/teacher/sections/{sec_a.id}/attendance/card-scan",
        json={"student_card_code": p2.student_card_code, "attendance_date": today.isoformat()},
        headers=t_hdr,
    )
    assert scan_res.status_code == 200, scan_res.text
    assert scan_res.json()["capture_mode"] == "CARD_SCAN"
    assert scan_res.json()["consent_state"] == "GRANTED"
    assert scan_res.json()["status"] == "PRESENT"

    # Re-scanning with identical status is idempotent replay; different status conflicts 409.
    rescan = client.post(
        f"/api/v1/teacher/sections/{sec_a.id}/attendance/card-scan",
        json={"student_card_code": p2.student_card_code, "attendance_date": today.isoformat()},
        headers=t_hdr,
    )
    assert rescan.status_code == 200
    assert rescan.json()["idempotent_replay"] is True

    scan_conflict = client.post(
        f"/api/v1/teacher/sections/{sec_a.id}/attendance/card-scan",
        json={
            "student_card_code": p2.student_card_code,
            "attendance_date": today.isoformat(),
            "status": "LATE",
        },
        headers=t_hdr,
    )
    assert scan_conflict.status_code == 409
    assert scan_conflict.json()["error"]["code"] == "ATTENDANCE_CONFLICT"

    # 3. submit=true leaving s1 or s3 unmarked fails 400 and rolls back (stays OPEN).
    incomplete = client.post(
        f"/api/v1/teacher/sections/{sec_a.id}/attendance/roster",
        json={
            "attendance_date": today.isoformat(),
            "submit": True,
            "entries": [{"student_id": str(s1.id), "status": "PRESENT"}],
        },
        headers=t_hdr,
    )
    assert incomplete.status_code == 400
    assert incomplete.json()["error"]["code"] == "INCOMPLETE_ROSTER_SUBMISSION"
    assert str(s3.id) in incomplete.json()["error"]["details"]["unmarked_student_ids"]

    after_inc = client.get(
        f"/api/v1/teacher/sections/{sec_a.id}/attendance?attendance_date={today.isoformat()}",
        headers=t_hdr,
    ).json()
    assert after_inc["session_status"] == "OPEN"
    assert after_inc["summary"]["marked_count"] == 1

    # 4. Differing status for s2 (ABSENT vs CARD_SCAN PRESENT) rolls back all entries -> 409.
    conflict_save = client.post(
        f"/api/v1/teacher/sections/{sec_a.id}/attendance/roster",
        json={
            "attendance_date": today.isoformat(),
            "submit": False,
            "entries": [
                {"student_id": str(s2.id), "status": "ABSENT"},
                {"student_id": str(s3.id), "status": "PRESENT"},
            ],
        },
        headers=co_hdr,
    )
    assert conflict_save.status_code == 409
    assert conflict_save.json()["error"]["code"] == "ATTENDANCE_CONFLICT"
    assert conflict_save.json()["error"]["details"]["conflicts"][0]["student_id"] == str(s2.id)
    assert (
        conflict_save.json()["error"]["details"]["conflicts"][0]["existing_status"] == "PRESENT"
    )

    after_conf = client.get(
        f"/api/v1/teacher/sections/{sec_a.id}/attendance?attendance_date={today.isoformat()}",
        headers=t_hdr,
    ).json()
    assert after_conf["summary"]["marked_count"] == 1

    # 5. Co-teacher saves s2=PRESENT (same status -> preserves CARD_SCAN) + s3=ABSENT (consent
    #    pending -> allowed cleanly with CONSENT_PENDING tag!), submit=False keeps OPEN.
    partial_ok = client.post(
        f"/api/v1/teacher/sections/{sec_a.id}/attendance/roster",
        json={
            "attendance_date": today.isoformat(),
            "submit": False,
            "entries": [
                {"student_id": str(s2.id), "status": "PRESENT"},
                {"student_id": str(s3.id), "status": "ABSENT"},
            ],
        },
        headers=co_hdr,
    )
    assert partial_ok.status_code == 200, partial_ok.text
    pj = partial_ok.json()
    assert pj["session_status"] == "OPEN"
    assert pj["summary"]["marked_count"] == 2
    assert pj["summary"]["not_marked_count"] == 1
    assert pj["summary"]["consent_pending_count"] == 1
    by_sid = {row["student_id"]: row for row in pj["entries"]}
    # Original CARD_SCAN attribution and capture_mode were preserved untouched!
    assert by_sid[str(s2.id)]["capture_mode"] == "CARD_SCAN"
    assert by_sid[str(s2.id)]["marked_by_id"] == str(teacher.id)
    assert by_sid[str(s3.id)]["consent_state"] == "CONSENT_PENDING"
    assert by_sid[str(s1.id)]["marking_status"] == "NOT_MARKED"

    # 6. Finalizing remaining student s1 with submit=true completes the session cleanly.
    submit_ok = client.post(
        f"/api/v1/teacher/sections/{sec_a.id}/attendance/roster",
        json={
            "attendance_date": today.isoformat(),
            "submit": True,
            "entries": [{"student_id": str(s1.id), "status": "PRESENT"}],
        },
        headers=t_hdr,
    )
    assert submit_ok.status_code == 200, submit_ok.text
    sj = submit_ok.json()
    assert sj["session_status"] == "SUBMITTED"
    assert sj["summary"]["marked_count"] == 3
    assert sj["summary"]["not_marked_count"] == 0
    assert sj["summary"]["present_count"] == 2
    assert sj["summary"]["absent_count"] == 1

    # Date boundary guards: future date and out-of-year date return 400.
    tomorrow = today + timedelta(days=1)
    assert (
        client.post(
            f"/api/v1/teacher/sections/{sec_a.id}/attendance/roster",
            json={"attendance_date": tomorrow.isoformat(), "submit": False, "entries": []},
            headers=t_hdr,
        ).status_code
        == 400
    )
    outside_year = fx["year"].start_date - timedelta(days=1)
    assert (
        client.get(
            f"/api/v1/teacher/sections/{sec_a.id}/attendance?attendance_date={outside_year}",
            headers=t_hdr,
        ).status_code
        == 400
    )


def test_idempotency_retry_safety_and_client_request_id_conflict_409(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Repeated client_request_id replays 200 safely; changed data or actor returns 409."""
    client, email_adapter, settings, session_factory = pg_api_bundle
    fx = _seed_school_with_attendance_fixture(session_factory)
    school = fx["school"]
    teacher = fx["teacher"]
    co_teacher = fx["co_teacher"]
    sec_a = fx["sec_a"]
    s1, s2, s3 = fx["s1"], fx["s2"], fx["s3"]
    today = fx["local_today"]
    pw = str(fx["password"])
    assert isinstance(school, School) and isinstance(sec_a, Section)
    assert isinstance(teacher, User) and isinstance(co_teacher, User)
    assert isinstance(s1, User) and isinstance(s2, User) and isinstance(s3, User)
    assert isinstance(today, date)
    assert teacher.email and co_teacher.email

    t_hdr = _login_hdr(
        client, school_code=school.code, role="TEACHER", email=teacher.email, password=pw
    )
    co_hdr = _login_hdr(
        client, school_code=school.code, role="TEACHER", email=co_teacher.email, password=pw
    )

    req_id_1 = str(uuid.uuid4())
    payload_1 = {
        "attendance_date": today.isoformat(),
        "submit": False,
        "client_request_id": req_id_1,
        "entries": [
            {"student_id": str(s1.id), "status": "PRESENT"},
            {"student_id": str(s2.id), "status": "LATE", "remarks": "Bus delay"},
        ],
    }
    first = client.post(
        f"/api/v1/teacher/sections/{sec_a.id}/attendance/roster",
        json=payload_1,
        headers=t_hdr,
    )
    assert first.status_code == 200, first.text

    with session_factory() as db:
        audit_count_after_first = len(
            list(
                db.execute(
                    select(AuditLog.id).where(
                        AuditLog.school_id == school.id,
                        AuditLog.action == "ATTENDANCE_MARKED",
                    )
                ).scalars()
            )
        )
    assert audit_count_after_first == 2

    # Same client_request_id with reordered identical entries -> 200 with zero new audit rows.
    reordered_retry = {
        **payload_1,
        "entries": list(reversed(payload_1["entries"])),
    }
    retry = client.post(
        f"/api/v1/teacher/sections/{sec_a.id}/attendance/roster",
        json=reordered_retry,
        headers=t_hdr,
    )
    assert retry.status_code == 200
    assert retry.json()["session_version"] == first.json()["session_version"]

    with session_factory() as db:
        audit_count_after_retry = len(
            list(
                db.execute(
                    select(AuditLog.id).where(
                        AuditLog.school_id == school.id,
                        AuditLog.action == "ATTENDANCE_MARKED",
                    )
                ).scalars()
            )
        )
    assert audit_count_after_retry == 2

    # Reusing req_id_1 with altered status or submit or different actor returns 409.
    for mutated_payload, hdr in (
        ({**payload_1, "submit": True}, t_hdr),
        (
            {
                **payload_1,
                "entries": [{"student_id": str(s1.id), "status": "ABSENT"}],
            },
            t_hdr,
        ),
        (payload_1, co_hdr),
    ):
        conflict = client.post(
            f"/api/v1/teacher/sections/{sec_a.id}/attendance/roster",
            json=mutated_payload,
            headers=hdr,
        )
        assert conflict.status_code == 409
        assert conflict.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"

    # Concurrent identical retry and conflicting reuse of client_request_id on yesterday.
    yesterday = (today - timedelta(days=1)).isoformat()
    app = create_app(settings, session_factory=session_factory, email_adapter=email_adapter)
    req_id_2 = str(uuid.uuid4())
    payload_2 = {
        "attendance_date": yesterday,
        "submit": False,
        "client_request_id": req_id_2,
        "entries": [{"student_id": str(s1.id), "status": "PRESENT"}],
    }
    same_barrier = Barrier(2)

    def _race_same_req(_idx: int) -> int:
        with TestClient(app) as local_client:
            same_barrier.wait()
            return local_client.post(
                f"/api/v1/teacher/sections/{sec_a.id}/attendance/roster",
                json=payload_2,
                headers=t_hdr,
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        same_codes = list(pool.map(_race_same_req, [0, 1]))
    assert same_codes == [200, 200]

    req_id_3 = str(uuid.uuid4())
    diff_barrier = Barrier(2)

    def _race_diff_req(status_choice: str) -> int:
        with TestClient(app) as local_client:
            diff_barrier.wait()
            return local_client.post(
                f"/api/v1/teacher/sections/{sec_a.id}/attendance/roster",
                json={
                    "attendance_date": yesterday,
                    "submit": False,
                    "client_request_id": req_id_3,
                    "entries": [{"student_id": str(s2.id), "status": status_choice}],
                },
                headers=t_hdr,
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        diff_codes = sorted(pool.map(_race_diff_req, ["PRESENT", "ABSENT"]))
    assert diff_codes == [200, 409]


def test_card_scan_consent_blocks_and_concurrent_revocation_race(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Card scan enforces dual consent and blocks deterministically when revocation races."""
    client, email_adapter, settings, session_factory = pg_api_bundle
    fx = _seed_school_with_attendance_fixture(session_factory)
    school = fx["school"]
    teacher = fx["teacher"]
    unassigned = fx["unassigned_teacher"]
    parent = fx["parent"]
    sec_a = fx["sec_a"]
    s1, s2, s3 = fx["s1"], fx["s2"], fx["s3"]
    p1, p2, p3 = fx["p1"], fx["p2"], fx["p3"]
    today = fx["local_today"]
    pw = str(fx["password"])
    assert isinstance(school, School) and isinstance(sec_a, Section)
    assert isinstance(teacher, User) and isinstance(unassigned, User) and isinstance(parent, User)
    assert isinstance(s1, User) and isinstance(s2, User) and isinstance(s3, User)
    assert (
        isinstance(p1, StudentProfile)
        and isinstance(p2, StudentProfile)
        and isinstance(p3, StudentProfile)
    )
    assert isinstance(today, date)
    assert teacher.email and unassigned.email and parent.email and p1.admission_number

    t_hdr = _login_hdr(
        client, school_code=school.code, role="TEACHER", email=teacher.email, password=pw
    )
    p_hdr = _login_hdr(
        client, school_code=school.code, role="PARENT", email=parent.email, password=pw
    )
    stu_hdr = _login_hdr(
        client,
        school_code=school.code,
        role="STUDENT",
        admission_number=p1.admission_number,
        password=pw,
    )
    un_hdr = _login_hdr(
        client, school_code=school.code, role="TEACHER", email=unassigned.email, password=pw
    )
    sa_hdr = _seed_super_admin_headers(client, session_factory)

    # 1. Missing consent blocks card scan -> 403 CONSENT_REQUIRED + AuditLog.
    blocked_uncon = client.post(
        f"/api/v1/teacher/sections/{sec_a.id}/attendance/card-scan",
        json={"student_card_code": p3.student_card_code, "attendance_date": today.isoformat()},
        headers=t_hdr,
    )
    assert blocked_uncon.status_code == 403
    assert blocked_uncon.json()["error"]["code"] == "CONSENT_REQUIRED"

    # Non-staff and unassigned teacher cannot operate card scan -> 403.
    for hdr in (p_hdr, stu_hdr, un_hdr, sa_hdr):
        assert (
            client.post(
                f"/api/v1/teacher/sections/{sec_a.id}/attendance/card-scan",
                json={"student_card_code": p2.student_card_code},
                headers=hdr,
            ).status_code
            == 403
        )

    # 2. Deterministic lock-contention proof: while a parent revocation transaction holds
    #    FOR UPDATE on User(s2), card scan must wait and observe REVOKED -> 403, no record.
    app = create_app(settings, session_factory=session_factory, email_adapter=email_adapter)
    revoking_locked = threading.Event()
    release_revoke = threading.Event()
    scan_results: list[int] = []

    def _hold_revocation_tx() -> None:
        with session_factory() as db:
            with db.begin():
                db.execute(select(User).where(User.id == s2.id).with_for_update()).scalar_one()
                revoking_locked.set()
                release_revoke.wait(timeout=10)
                db.add(
                    ParentConsent(
                        school_id=school.id,
                        parent_id=parent.id,
                        student_id=s2.id,
                        consent_type=ConsentType.ATTENDANCE_CARD,
                        consent_version="v1.0",
                        status=ConsentStatus.REVOKED,
                        captured_via=ConsentCaptureChannel.WEB_PORTAL,
                        recorded_by_id=parent.id,
                    )
                )

    def _attempt_card_scan_during_revoke() -> None:
        assert revoking_locked.wait(timeout=10)
        with TestClient(app) as local_client:
            res = local_client.post(
                f"/api/v1/teacher/sections/{sec_a.id}/attendance/card-scan",
                json={
                    "student_card_code": p2.student_card_code,
                    "attendance_date": today.isoformat(),
                },
                headers=t_hdr,
            )
            scan_results.append(res.status_code)

    t_revoke = threading.Thread(target=_hold_revocation_tx)
    t_scan = threading.Thread(target=_attempt_card_scan_during_revoke)
    t_revoke.start()
    t_scan.start()
    time.sleep(0.25)
    release_revoke.set()
    t_revoke.join(timeout=10)
    t_scan.join(timeout=10)

    assert scan_results == [403]
    with session_factory() as db:
        assert (
            db.execute(
                select(AttendanceRecord.id).where(
                    AttendanceRecord.school_id == school.id,
                    AttendanceRecord.student_id == s2.id,
                )
            ).scalar_one_or_none()
            is None
        )
        blocked_logs = list(
            db.execute(
                select(AuditLog.id).where(
                    AuditLog.school_id == school.id,
                    AuditLog.action == "CARD_SCAN_BLOCKED_CONSENT",
                )
            ).scalars()
        )
    assert len(blocked_logs) >= 2

    # 3. Unconstrained HTTP race between parent revoke and card-scan for s1: never 500, and
    #    if revocation commits before scan locks student, card scan returns 403 cleanly.
    race_barrier = Barrier(2)

    def _call_revoke() -> int:
        with TestClient(app) as local_client:
            race_barrier.wait()
            return local_client.post(
                f"/api/v1/parent/children/{s1.id}/consents",
                json={"consent_type": "ATTENDANCE_CARD", "status": "REVOKED"},
                headers=p_hdr,
            ).status_code

    def _call_scan() -> int:
        with TestClient(app) as local_client:
            race_barrier.wait()
            return local_client.post(
                f"/api/v1/teacher/sections/{sec_a.id}/attendance/card-scan",
                json={
                    "student_card_code": p1.student_card_code,
                    "attendance_date": today.isoformat(),
                },
                headers=t_hdr,
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        f_rev = pool.submit(_call_revoke)
        f_scan = pool.submit(_call_scan)
        rev_status = f_rev.result()
        scan_status = f_scan.result()

    assert rev_status == 201
    assert scan_status in {200, 403}


def test_monotonic_cutoff_timezone_change_lock_correction_and_admin_reason(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Timezone shift westward cannot reopen teacher cutoff; test admin reason, lock/unlock."""
    client, _, _, session_factory = pg_api_bundle
    fx = _seed_school_with_attendance_fixture(session_factory, timezone="Asia/Kolkata")
    school = fx["school"]
    admin = fx["admin"]
    teacher = fx["teacher"]
    sec_a = fx["sec_a"]
    sec_b = fx["sec_b"]
    s1, s2, s3 = fx["s1"], fx["s2"], fx["s3"]
    pw = str(fx["password"])
    assert isinstance(school, School) and isinstance(admin, User) and isinstance(teacher, User)
    assert isinstance(sec_a, Section) and isinstance(sec_b, Section)
    assert isinstance(s1, User) and isinstance(s2, User) and isinstance(s3, User)
    assert admin.email and teacher.email

    # Add Student s3 copy in sec_b on same academic year or transfer? Use fresh student in sec_b.
    with session_factory() as db:
        with db.begin():
            yr = db.execute(
                select(AcademicYear).where(AcademicYear.school_id == school.id)
            ).scalar_one()
            # Ensure year spans Dec 1..Dec 31, 2026 so fixed clock dates fall inside year.
            target_d = date(2026, 12, 10)
            if yr.start_date > target_d - timedelta(days=5):
                yr.start_date = date(2026, 4, 1)
                yr.end_date = date(2027, 3, 31)
                for enr in db.execute(
                    select(StudentEnrolment).where(StudentEnrolment.school_id == school.id)
                ).scalars():
                    enr.start_date = date(2026, 4, 1)

            s4 = User(
                school_id=school.id,
                role=UserRole.STUDENT,
                full_name="Section B Unmarked",
                username=f"sb_{_uid_tag().lower()}",
                is_active=True,
                token_version=1,
            )
            db.add(s4)
            db.flush()
            db.add(
                StudentProfile(
                    school_id=school.id,
                    user_id=s4.id,
                    admission_number=f"SB-{_uid_tag()}",
                    student_card_code=generate_student_card_code(school.code),
                    grade_level=6,
                )
            )
            db.add(
                TeacherSectionAssignment(
                    school_id=school.id,
                    section_id=sec_b.id,
                    teacher_id=teacher.id,
                    assignment_role=TeacherAssignmentRole.CLASS_TEACHER,
                    assigned_by_id=admin.id,
                )
            )
            db.add(
                StudentEnrolment(
                    school_id=school.id,
                    academic_year_id=yr.id,
                    section_id=sec_b.id,
                    student_id=s4.id,
                    roll_number=1,
                    start_date=date(2026, 4, 1),
                    enrolled_by_id=admin.id,
                )
            )
            s4_id = s4.id

    admin_hdr = _login_hdr(
        client, school_code=school.code, role="SCHOOL_ADMIN", email=admin.email, password=pw
    )
    t_hdr = _login_hdr(
        client, school_code=school.code, role="TEACHER", email=teacher.email, password=pw
    )

    clock_state = {"now": datetime(2026, 12, 11, 18, 29, 58, tzinfo=UTC)}

    class FrozenDateTime(datetime):
        """Deterministic UTC/TZ clock double for cutoff boundary tests."""

        @classmethod
        def now(cls, tz=None):  # noqa: ANN001, ANN206
            current = clock_state["now"]
            return current if tz is None else current.astimezone(tz)

    monkeypatch.setattr(attendance_svc, "datetime", FrozenDateTime)
    monkeypatch.setattr(academic_setup_svc, "datetime", FrozenDateTime)

    target_date = "2026-12-10"
    # 1. At 2026-12-11 23:59:58+05:30 (2s before cutoff), teacher marks and edits cleanly.
    mark_res = client.post(
        f"/api/v1/teacher/sections/{sec_a.id}/attendance/roster",
        json={
            "attendance_date": target_date,
            "submit": True,
            "entries": [
                {"student_id": str(s1.id), "status": "PRESENT"},
                {"student_id": str(s2.id), "status": "PRESENT"},
                {"student_id": str(s3.id), "status": "ABSENT"},
            ],
        },
        headers=t_hdr,
    )
    assert mark_res.status_code == 200, mark_res.text
    s3_record_id = next(
        row["record_id"] for row in mark_res.json()["entries"] if row["student_id"] == str(s3.id)
    )
    session_id = mark_res.json()["session_id"]

    patch_ok = client.patch(
        f"/api/v1/teacher/attendance/records/{s3_record_id}",
        json={"status": "EXCUSED", "correction_reason": "Medical note verified"},
        headers=t_hdr,
    )
    assert patch_ok.status_code == 200
    assert patch_ok.json()["version"] == 2

    # 2. 4 seconds later -> 2026-12-12 00:00:02+05:30: teacher cutoff is closed!
    clock_state["now"] = datetime(2026, 12, 11, 18, 30, 2, tzinfo=UTC)
    closed_patch = client.patch(
        f"/api/v1/teacher/attendance/records/{s3_record_id}",
        json={"status": "ABSENT", "correction_reason": "Past deadline attempt"},
        headers=t_hdr,
    )
    assert closed_patch.status_code == 403
    assert closed_patch.json()["error"]["code"] == "CORRECTION_WINDOW_CLOSED"

    # 3. Switch school timezone westward to America/Los_Angeles where local clock says 2026-12-11
    #    10:30:02 AM! Must NOT reopen Dec 10 for EITHER existing session A OR unopened section B!
    tz_switch = client.patch(
        "/api/v1/school/settings/timezone",
        json={"timezone": "America/Los_Angeles"},
        headers=admin_hdr,
    )
    assert tz_switch.status_code == 200

    with session_factory() as db:
        refetched_school = db.get(School, school.id)
        refetched_sess = db.get(AttendanceSession, uuid.UUID(session_id))
        assert refetched_school is not None and refetched_sess is not None
        assert refetched_school.teacher_cutoff_floor_date == date(2026, 12, 10)
        assert refetched_sess.teacher_edit_deadline_at == datetime(2026, 12, 11, 18, 30, tzinfo=UTC)

    reopen_patch = client.patch(
        f"/api/v1/teacher/attendance/records/{s3_record_id}",
        json={"status": "ABSENT", "correction_reason": "Try after TZ shift"},
        headers=t_hdr,
    )
    assert reopen_patch.status_code == 403
    assert reopen_patch.json()["error"]["code"] == "CORRECTION_WINDOW_CLOSED"

    reopen_unopened_sec = client.post(
        f"/api/v1/teacher/sections/{sec_b.id}/attendance/roster",
        json={
            "attendance_date": target_date,
            "submit": True,
            "entries": [{"student_id": str(s4_id), "status": "PRESENT"}],
        },
        headers=t_hdr,
    )
    assert reopen_unopened_sec.status_code == 403
    assert reopen_unopened_sec.json()["error"]["code"] == "CORRECTION_WINDOW_CLOSED"

    # 4. Admin first-time marking on past-cutoff Section B requires non-blank reason.
    no_reason = client.post(
        f"/api/v1/school/sections/{sec_b.id}/attendance/roster",
        json={
            "attendance_date": target_date,
            "submit": True,
            "reason": "  ",
            "entries": [{"student_id": str(s4_id), "status": "PRESENT"}],
        },
        headers=admin_hdr,
    )
    assert no_reason.status_code == 400
    assert no_reason.json()["error"]["code"] == "LATE_REASON_REQUIRED"

    with_reason = client.post(
        f"/api/v1/school/sections/{sec_b.id}/attendance/roster",
        json={
            "attendance_date": target_date,
            "submit": True,
            "reason": "Late attendance reconciliation after excursion",
            "entries": [{"student_id": str(s4_id), "status": "PRESENT"}],
        },
        headers=admin_hdr,
    )
    assert with_reason.status_code == 200
    assert (
        with_reason.json()["entries"][0]["late_mark_reason"]
        == "Late attendance reconciliation after excursion"
    )

    # 5. Lock/unlock lifecycle, stale expected_version 409, and teacher block on locked open day.
    lock_res = client.post(
        f"/api/v1/school/attendance/sessions/{session_id}/lock",
        headers=admin_hdr,
    )
    assert lock_res.status_code == 200
    assert lock_res.json()["status"] == "LOCKED"
    assert (
        client.post(
            f"/api/v1/school/attendance/sessions/{session_id}/lock",
            headers=admin_hdr,
        ).status_code
        == 409
    )

    # Stale expected_version fails 409; valid admin override updates cleanly.
    stale = client.patch(
        f"/api/v1/school/attendance/records/{s3_record_id}",
        json={
            "status": "LATE",
            "correction_reason": "Admin override",
            "expected_version": 1,
        },
        headers=admin_hdr,
    )
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "ATTENDANCE_VERSION_CONFLICT"

    admin_override = client.patch(
        f"/api/v1/school/attendance/records/{s3_record_id}",
        json={
            "status": "LATE",
            "correction_reason": "Admin override verified",
            "expected_version": 2,
        },
        headers=admin_hdr,
    )
    assert admin_override.status_code == 200
    assert admin_override.json()["version"] == 3

    # Unlock SUBMITTED session restores SUBMITTED (and teacher blocked cleanly when locked today).
    unlock_res = client.post(
        f"/api/v1/school/attendance/sessions/{session_id}/unlock",
        headers=admin_hdr,
    )
    assert unlock_res.status_code == 200
    assert unlock_res.json()["status"] == "SUBMITTED"
    assert (
        client.post(
            f"/api/v1/school/attendance/sessions/{session_id}/unlock",
            headers=admin_hdr,
        ).status_code
        == 409
    )

    # Verify today's locked session blocks teachers even when date is still within edit window.
    today_res = client.post(
        f"/api/v1/teacher/sections/{sec_a.id}/attendance/roster",
        json={
            "attendance_date": "2026-12-11",
            "submit": False,
            "entries": [{"student_id": str(s1.id), "status": "PRESENT"}],
        },
        headers=t_hdr,
    )
    assert today_res.status_code == 200
    today_sess_id = today_res.json()["session_id"]
    today_rec_id = next(
        row["record_id"] for row in today_res.json()["entries"] if row["student_id"] == str(s1.id)
    )
    assert (
        client.post(
            f"/api/v1/school/attendance/sessions/{today_sess_id}/lock",
            headers=admin_hdr,
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/teacher/attendance/records/{today_rec_id}",
            json={"status": "ABSENT", "correction_reason": "Attempt while locked"},
            headers=t_hdr,
        ).json()["error"]["code"]
        == "ATTENDANCE_LOCKED"
    )
    # Unlocking OPEN session restores OPEN cleanly.
    unlock_open = client.post(
        f"/api/v1/school/attendance/sessions/{today_sess_id}/unlock",
        headers=admin_hdr,
    )
    assert unlock_open.status_code == 200
    assert unlock_open.json()["status"] == "OPEN"


def test_daily_report_roles_cross_school_unassigned_and_concurrent_saves(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Verify daily report, role/cross-school/unassigned isolation, and race safety."""
    client, email_adapter, settings, session_factory = pg_api_bundle
    sa_hdr = _seed_super_admin_headers(client, session_factory)
    a = _seed_school_with_attendance_fixture(session_factory)
    b = _seed_school_with_attendance_fixture(session_factory)

    school_a = a["school"]
    school_b = b["school"]
    admin_a, admin_b = a["admin"], b["admin"]
    t_a, un_a, t_b = a["teacher"], a["unassigned_teacher"], b["teacher"]
    parent_a = a["parent"]
    s1_a, s2_a, s3_a = a["s1"], a["s2"], a["s3"]
    p1_a = a["p1"]
    sec_a, sec_b = a["sec_a"], a["sec_b"]
    sec_b_school = b["sec_a"]
    today = a["local_today"]
    pw_a = str(a["password"])
    pw_b = str(b["password"])

    assert isinstance(school_a, School) and isinstance(school_b, School)
    assert isinstance(admin_a, User) and isinstance(admin_b, User)
    assert isinstance(t_a, User) and isinstance(un_a, User) and isinstance(t_b, User)
    assert isinstance(parent_a, User) and isinstance(p1_a, StudentProfile)
    assert isinstance(s1_a, User) and isinstance(s2_a, User) and isinstance(s3_a, User)
    assert isinstance(sec_a, Section) and isinstance(sec_b, Section)
    assert isinstance(sec_b_school, Section) and isinstance(today, date)
    assert admin_a.email and admin_b.email and t_a.email and un_a.email and t_b.email
    assert parent_a.email

    hdr_admin_a = _login_hdr(
        client, school_code=school_a.code, role="SCHOOL_ADMIN", email=admin_a.email, password=pw_a
    )
    hdr_admin_b = _login_hdr(
        client, school_code=school_b.code, role="SCHOOL_ADMIN", email=admin_b.email, password=pw_b
    )
    hdr_t_a = _login_hdr(
        client, school_code=school_a.code, role="TEACHER", email=t_a.email, password=pw_a
    )
    hdr_un_a = _login_hdr(
        client, school_code=school_a.code, role="TEACHER", email=un_a.email, password=pw_a
    )
    hdr_t_b = _login_hdr(
        client, school_code=school_b.code, role="TEACHER", email=t_b.email, password=pw_b
    )
    hdr_parent_a = _login_hdr(
        client, school_code=school_a.code, role="PARENT", email=parent_a.email, password=pw_a
    )
    hdr_student_a = _login_hdr(
        client,
        school_code=school_a.code,
        role="STUDENT",
        admission_number=p1_a.admission_number,
        password=pw_a,
    )

    # Seed one mark in School A (leaving 2 NOT_MARKED) + check daily report separation.
    partial = client.post(
        f"/api/v1/school/sections/{sec_a.id}/attendance/roster",
        json={
            "attendance_date": today.isoformat(),
            "submit": False,
            "entries": [{"student_id": str(s1_a.id), "status": "PRESENT"}],
        },
        headers=hdr_admin_a,
    )
    assert partial.status_code == 200
    sess_a_id = partial.json()["session_id"]
    rec_a_id = next(
        row["record_id"] for row in partial.json()["entries"] if row["student_id"] == str(s1_a.id)
    )

    rep_page = client.get(
        f"/api/v1/school/attendance/reports/daily?attendance_date={today.isoformat()}&limit=1&offset=0",
        headers=hdr_admin_a,
    )
    assert rep_page.status_code == 200, rep_page.text
    rj = rep_page.json()
    assert rj["total"] == 2
    assert len(rj["items"]) == 1
    assert rj["totals"]["total_students"] == 3
    assert rj["totals"]["marked_count"] == 1
    assert rj["totals"]["not_marked_count"] == 2
    assert rj["totals"]["absent_count"] == 0

    # Role matrix across all PR 3C endpoints.
    school_calls: list[tuple[str, str, dict[str, object] | None]] = [
        ("GET", f"/api/v1/school/sections/{sec_a.id}/attendance", None),
        (
            "POST",
            f"/api/v1/school/sections/{sec_a.id}/attendance/roster",
            {"attendance_date": today.isoformat(), "submit": False, "entries": []},
        ),
        (
            "POST",
            f"/api/v1/school/sections/{sec_a.id}/attendance/card-scan",
            {"student_card_code": p1_a.student_card_code},
        ),
        (
            "PATCH",
            f"/api/v1/school/attendance/records/{rec_a_id}",
            {"status": "ABSENT", "correction_reason": "Role gate test"},
        ),
        ("POST", f"/api/v1/school/attendance/sessions/{sess_a_id}/lock", None),
        ("POST", f"/api/v1/school/attendance/sessions/{sess_a_id}/unlock", None),
        ("GET", "/api/v1/school/attendance/reports/daily", None),
    ]
    for method, path, body in school_calls:
        assert client.request(method, path, json=body).status_code == 401
        for bad_hdr in (hdr_t_a, hdr_un_a, hdr_parent_a, hdr_student_a, sa_hdr):
            assert client.request(method, path, json=body, headers=bad_hdr).status_code == 403

    teacher_calls: list[tuple[str, str, dict[str, object] | None]] = [
        ("GET", f"/api/v1/teacher/sections/{sec_a.id}/attendance", None),
        (
            "POST",
            f"/api/v1/teacher/sections/{sec_a.id}/attendance/roster",
            {"attendance_date": today.isoformat(), "submit": False, "entries": []},
        ),
        (
            "POST",
            f"/api/v1/teacher/sections/{sec_a.id}/attendance/card-scan",
            {"student_card_code": p1_a.student_card_code},
        ),
        (
            "PATCH",
            f"/api/v1/teacher/attendance/records/{rec_a_id}",
            {"status": "ABSENT", "correction_reason": "Role gate test"},
        ),
    ]
    for method, path, body in teacher_calls:
        assert client.request(method, path, json=body).status_code == 401
        for bad_hdr in (hdr_admin_a, hdr_parent_a, hdr_student_a, sa_hdr):
            assert client.request(method, path, json=body, headers=bad_hdr).status_code == 403
        # Unassigned own-school teacher receives 403; cross-school teacher receives 404.
        assert client.request(method, path, json=body, headers=hdr_un_a).status_code == 403
        assert client.request(method, path, json=body, headers=hdr_t_b).status_code == 404

    # Cross-school Admin B hitting ALL School A attendance IDs -> 404 cleanly.
    cross_admin_404s = [
        ("GET", f"/api/v1/school/sections/{sec_a.id}/attendance", None),
        (
            "POST",
            f"/api/v1/school/sections/{sec_a.id}/attendance/roster",
            {"attendance_date": today.isoformat(), "submit": False, "entries": []},
        ),
        (
            "POST",
            f"/api/v1/school/sections/{sec_a.id}/attendance/card-scan",
            {"student_card_code": p1_a.student_card_code},
        ),
        (
            "PATCH",
            f"/api/v1/school/attendance/records/{rec_a_id}",
            {"status": "ABSENT", "correction_reason": "Cross school attempt"},
        ),
        ("POST", f"/api/v1/school/attendance/sessions/{sess_a_id}/lock", None),
        ("POST", f"/api/v1/school/attendance/sessions/{sess_a_id}/unlock", None),
    ]
    for method, path, body in cross_admin_404s:
        assert client.request(method, path, json=body, headers=hdr_admin_b).status_code == 404

    # School B Admin scanning School A card into School B section -> 404.
    assert (
        client.post(
            f"/api/v1/school/sections/{sec_b_school.id}/attendance/card-scan",
            json={"student_card_code": p1_a.student_card_code},
            headers=hdr_admin_b,
        ).status_code
        == 404
    )

    # Concurrent saves & corrections never return 500.
    app = create_app(settings, session_factory=session_factory, email_adapter=email_adapter)
    roster_barrier = Barrier(2)

    def _race_roster_conflict(status_val: str) -> int:
        with TestClient(app) as local_client:
            roster_barrier.wait()
            return local_client.post(
                f"/api/v1/teacher/sections/{sec_a.id}/attendance/roster",
                json={
                    "attendance_date": today.isoformat(),
                    "submit": False,
                    "entries": [{"student_id": str(s2_a.id), "status": status_val}],
                },
                headers=hdr_t_a,
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        r_codes = sorted(pool.map(_race_roster_conflict, ["PRESENT", "ABSENT"]))
    assert r_codes == [200, 409]

    same_barrier = Barrier(2)

    def _race_roster_same(_idx: int) -> int:
        with TestClient(app) as local_client:
            same_barrier.wait()
            return local_client.post(
                f"/api/v1/teacher/sections/{sec_a.id}/attendance/roster",
                json={
                    "attendance_date": today.isoformat(),
                    "submit": False,
                    "entries": [{"student_id": str(s3_a.id), "status": "PRESENT"}],
                },
                headers=hdr_t_a,
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        same_codes = list(pool.map(_race_roster_same, [0, 1]))
    assert same_codes == [200, 200]

    ver_barrier = Barrier(2)

    def _race_patch(target_status: str) -> int:
        with TestClient(app) as local_client:
            ver_barrier.wait()
            return local_client.patch(
                f"/api/v1/teacher/attendance/records/{rec_a_id}",
                json={
                    "status": target_status,
                    "correction_reason": "Concurrent patch check",
                    "expected_version": 1,
                },
                headers=hdr_t_a,
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        v_codes = sorted(pool.map(_race_patch, ["LATE", "HALF_DAY"]))
    assert v_codes == [200, 409]

    # Confirm platform audit log never exposes student PII.
    plat = client.get("/api/v1/platform/audit-logs?limit=50", headers=sa_hdr)
    assert plat.status_code == 200
    assert s1_a.full_name not in plat.text
    assert p1_a.student_card_code not in plat.text
