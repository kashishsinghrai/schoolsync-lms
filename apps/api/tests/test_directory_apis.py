"""Real PostgreSQL security, isolation, pagination, search, and audit tests for directories."""

from __future__ import annotations

import secrets
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.security import generate_student_card_code, hash_password, hash_token
from app.main import create_app
from app.models import (
    AcademicYear,
    ConsentCaptureChannel,
    ConsentStatus,
    ConsentType,
    EnrolmentStatus,
    Invite,
    InviteRole,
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
from app.services.bootstrap import bootstrap_super_admin
from app.services.email import InMemoryTestEmailAdapter


def _uid_tag() -> str:
    """Return short unique uppercase tag to isolate fixtures across test runs."""
    return uuid.uuid4().hex[:8].upper()


def _digits8() -> str:
    """Return 8 random numeric digits for unique test E.164 phones."""
    return f"{secrets.randbelow(90000000) + 10000000}"


@pytest.fixture
def pg_api_bundle(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
) -> tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]]:
    """Yield TestClient wired cleanly to real PostgreSQL and in-memory test email."""
    email_adapter = InMemoryTestEmailAdapter(app_env="test")
    app = create_app(
        pg_runtime_settings,
        session_factory=pg_session_factory,
        email_adapter=email_adapter,
    )
    with TestClient(app) as client:
        yield client, email_adapter, pg_runtime_settings, pg_session_factory


def _login_headers(
    client: TestClient,
    *,
    school_code: str,
    role: str,
    email: str | None = None,
    admission_number: str | None = None,
    password: str,
) -> dict[str, str]:
    """Authenticate an actor and return Authorization bearer header."""
    if role == "STUDENT":
        res = client.post(
            "/api/v1/auth/login",
            json={
                "school_code": school_code,
                "admission_number": admission_number,
                "password": password,
            },
            headers={"X-Client-Platform": "mobile"},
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
            headers={"X-Client-Platform": "mobile"},
        )
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _seed_super_admin_headers(
    client: TestClient,
    session_factory: sessionmaker[Session],
) -> dict[str, str]:
    """Ensure a SUPER_ADMIN exists with fresh credentials and return auth headers."""
    pw = f"PlatformDir!{secrets.token_hex(6)}"
    with session_factory() as db:
        sa = db.execute(
            select(User).where(User.role == UserRole.SUPER_ADMIN).limit(1)
        ).scalar_one_or_none()
        if sa is None:
            sa = bootstrap_super_admin(
                db,
                email=f"sa_dir_{_uid_tag().lower()}@schoolsync.test",
                full_name="Platform Dir Auditor",
                password=pw,
            )
            email = sa.email or ""
        else:
            sa.password_hash = hash_password(pw)
            sa.token_version += 1
            email = sa.email or ""
            db.commit()

    res = client.post(
        "/api/v1/platform/auth/login",
        json={"email": email, "password": pw},
        headers={"X-Client-Platform": "mobile"},
    )
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _seed_school_fixture(
    session_factory: sessionmaker[Session],
    *,
    school_status: SchoolStatus = SchoolStatus.APPROVED,
    prefix: str = "DIR",
) -> dict[str, object]:
    """Seed one school with admin, teachers, parents, students, enrolment, and consents."""
    tag = _uid_tag().lower()
    code = f"{prefix}_{_uid_tag()}"
    pw = f"DirTest!{secrets.token_hex(6)}"
    pw_hash = hash_password(pw)
    now = datetime.now(UTC)

    with session_factory() as db:
        with db.begin():
            school = School(
                name=f"Directory Academy {code}",
                code=code,
                board="CBSE",
                city="Pune",
                state="Maharashtra",
                timezone="Asia/Kolkata",
                status=school_status,
                approved_at=now if school_status == SchoolStatus.APPROVED else None,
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
            )
            teacher = User(
                school_id=school.id,
                role=UserRole.TEACHER,
                full_name=f"Alice Teacher {tag}",
                email=f"teacher_{tag}@school.test",
                phone=f"+9192{_digits8()}",
                password_hash=pw_hash,
                email_verified_at=now,
                activated_at=now,
                is_active=True,
            )
            parent = User(
                school_id=school.id,
                role=UserRole.PARENT,
                full_name=f"Meera Parent {tag}",
                email=f"parent_{tag}@school.test",
                phone=f"+9193{_digits8()}",
                password_hash=pw_hash,
                email_verified_at=now,
                activated_at=now,
                is_active=True,
            )
            adm_num = f"ADM-{tag[:6].upper()}"
            student = User(
                school_id=school.id,
                role=UserRole.STUDENT,
                full_name=f"Aarav Student {tag}",
                username=adm_num.lower(),
                email=f"student_{tag}@school.test",
                phone=f"+9194{_digits8()}",
                password_hash=pw_hash,
                activated_at=now,
                is_active=True,
            )
            db.add_all([admin, teacher, parent, student])
            db.flush()

            profile = StudentProfile(
                school_id=school.id,
                user_id=student.id,
                admission_number=adm_num,
                student_card_code=generate_student_card_code(code),
                grade_level=6,
            )
            db.add(profile)

            link = ParentStudent(
                school_id=school.id,
                parent_id=parent.id,
                student_id=student.id,
                relationship_type=RelationshipType.MOTHER,
                status=LinkStatus.ACTIVE,
                verified_by_id=admin.id,
            )
            db.add(link)
            db.flush()
            db.add_all(
                [
                    ParentConsent(
                        school_id=school.id,
                        parent_id=parent.id,
                        student_id=student.id,
                        consent_type=ConsentType.DATA_PROCESSING,
                        consent_version="v1.0",
                        status=ConsentStatus.GRANTED,
                        captured_via=ConsentCaptureChannel.MOBILE_APP,
                        recorded_by_id=parent.id,
                    ),
                    ParentConsent(
                        school_id=school.id,
                        parent_id=parent.id,
                        student_id=student.id,
                        consent_type=ConsentType.ATTENDANCE_CARD,
                        consent_version="v1.0",
                        status=ConsentStatus.GRANTED,
                        captured_via=ConsentCaptureChannel.MOBILE_APP,
                        recorded_by_id=parent.id,
                    ),
                ]
            )

            year = AcademicYear(
                school_id=school.id,
                name="2026-27",
                start_date=date(2026, 4, 1),
                end_date=date(2027, 3, 31),
                is_current=True,
            )
            s_class = SchoolClass(
                school_id=school.id,
                name="Class 6",
                grade_level=6,
                is_active=True,
            )
            db.add_all([year, s_class])
            db.flush()

            section = Section(
                school_id=school.id,
                academic_year_id=year.id,
                class_id=s_class.id,
                name="A",
                is_active=True,
            )
            db.add(section)
            db.flush()

            db.add(
                TeacherSectionAssignment(
                    school_id=school.id,
                    section_id=section.id,
                    teacher_id=teacher.id,
                    assignment_role=TeacherAssignmentRole.CLASS_TEACHER,
                    is_active=True,
                    assigned_by_id=admin.id,
                )
            )
            db.add(
                StudentEnrolment(
                    school_id=school.id,
                    academic_year_id=year.id,
                    section_id=section.id,
                    student_id=student.id,
                    roll_number=1,
                    status=EnrolmentStatus.ACTIVE,
                    start_date=date(2026, 4, 1),
                    enrolled_by_id=admin.id,
                )
            )

        return {
            "school_id": school.id,
            "school_code": code,
            "password": pw,
            "admin_id": admin.id,
            "admin_email": admin.email,
            "teacher_id": teacher.id,
            "teacher_email": teacher.email,
            "parent_id": parent.id,
            "parent_email": parent.email,
            "student_id": student.id,
            "admission_number": adm_num,
            "student_card_code": profile.student_card_code,
            "year_id": year.id,
            "section_id": section.id,
        }


def test_directory_endpoints_require_school_admin_and_approved_school(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Only SCHOOL_ADMIN of an APPROVED school can read or edit school directories."""
    client, _email_adapter, _settings, session_factory = pg_api_bundle
    data = _seed_school_fixture(session_factory)
    sa_hdr = _seed_super_admin_headers(client, session_factory)

    teacher_hdr = _login_headers(
        client,
        school_code=str(data["school_code"]),
        role="TEACHER",
        email=str(data["teacher_email"]),
        password=str(data["password"]),
    )
    parent_hdr = _login_headers(
        client,
        school_code=str(data["school_code"]),
        role="PARENT",
        email=str(data["parent_email"]),
        password=str(data["password"]),
    )
    student_hdr = _login_headers(
        client,
        school_code=str(data["school_code"]),
        role="STUDENT",
        admission_number=str(data["admission_number"]),
        password=str(data["password"]),
    )

    get_paths = [
        "/api/v1/school/teachers",
        "/api/v1/school/students",
        "/api/v1/school/parents",
        "/api/v1/school/invites",
    ]
    patch_cases = [
        (f"/api/v1/school/teachers/{data['teacher_id']}", {"full_name": "Blocked Update"}),
        (f"/api/v1/school/parents/{data['parent_id']}", {"full_name": "Blocked Update"}),
        (f"/api/v1/school/students/{data['student_id']}", {"full_name": "Blocked Update"}),
    ]

    for path in get_paths:
        assert client.get(path).status_code == 401
        for hdr in (teacher_hdr, parent_hdr, student_hdr, sa_hdr):
            assert client.get(path, headers=hdr).status_code == 403

    for path, body in patch_cases:
        assert client.patch(path, json=body).status_code == 401
        for hdr in (teacher_hdr, parent_hdr, student_hdr, sa_hdr):
            assert client.patch(path, json=body, headers=hdr).status_code == 403

    # Suspending the school must immediately block an already-issued SCHOOL_ADMIN token.
    admin_hdr = _login_headers(
        client,
        school_code=str(data["school_code"]),
        role="SCHOOL_ADMIN",
        email=str(data["admin_email"]),
        password=str(data["password"]),
    )
    suspend_res = client.post(
        f"/api/v1/platform/schools/{data['school_id']}/suspend",
        json={"reason": "Directory suspension check"},
        headers=sa_hdr,
    )
    assert suspend_res.status_code == 200
    for path in get_paths:
        assert client.get(path, headers=admin_hdr).status_code == 401
    suspended_login = client.post(
        "/api/v1/auth/login",
        json={
            "school_code": data["school_code"],
            "role": "SCHOOL_ADMIN",
            "identifier_type": "email",
            "identifier": data["admin_email"],
            "password": data["password"],
        },
        headers={"X-Client-Platform": "mobile"},
    )
    assert suspended_login.status_code == 403


def test_cross_school_isolation_and_role_mismatch_protection(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """School B admin must never see or mutate School A directories or probe across roles."""
    client, _email_adapter, _settings, session_factory = pg_api_bundle
    school_a = _seed_school_fixture(session_factory, prefix="DRA")
    school_b = _seed_school_fixture(session_factory, prefix="DRB")

    with session_factory() as db:
        with db.begin():
            db.add(
                Invite(
                    school_id=school_a["school_id"],
                    role=InviteRole.TEACHER,
                    email=f"inv_a_{_uid_tag().lower()}@school.test",
                    token_hash=hash_token(secrets.token_urlsafe(32)),
                    attempt_count=0,
                    max_attempts=5,
                    invited_by_id=school_a["admin_id"],
                    expires_at=datetime.now(UTC) + timedelta(hours=48),
                )
            )

    admin_a_hdr = _login_headers(
        client,
        school_code=str(school_a["school_code"]),
        role="SCHOOL_ADMIN",
        email=str(school_a["admin_email"]),
        password=str(school_a["password"]),
    )
    admin_b_hdr = _login_headers(
        client,
        school_code=str(school_b["school_code"]),
        role="SCHOOL_ADMIN",
        email=str(school_b["admin_email"]),
        password=str(school_b["password"]),
    )

    for path in (
        "/api/v1/school/teachers",
        "/api/v1/school/students",
        "/api/v1/school/parents",
        "/api/v1/school/invites",
    ):
        res_b = client.get(f"{path}?limit=100", headers=admin_b_hdr)
        assert res_b.status_code == 200
        ids_b = {item["id"] for item in res_b.json()["items"]}
        assert str(school_a["teacher_id"]) not in ids_b
        assert str(school_a["student_id"]) not in ids_b
        assert str(school_a["parent_id"]) not in ids_b
        for item in res_b.json()["items"]:
            assert item["school_id"] == str(school_b["school_id"])

    # Foreign section/academic_year filters yield zero rows rather than cross-tenant leakage.
    assert (
        client.get(
            f"/api/v1/school/teachers?section_id={school_a['section_id']}",
            headers=admin_b_hdr,
        ).json()["total"]
        == 0
    )
    assert (
        client.get(
            f"/api/v1/school/students?academic_year_id={school_a['year_id']}",
            headers=admin_b_hdr,
        ).json()["total"]
        == 0
    )

    # Cross-school PATCHes must return uniform 404 without mutating School A records.
    assert (
        client.patch(
            f"/api/v1/school/teachers/{school_a['teacher_id']}",
            json={"full_name": "Cross School Hijack"},
            headers=admin_b_hdr,
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/v1/school/parents/{school_a['parent_id']}",
            json={"full_name": "Cross School Hijack"},
            headers=admin_b_hdr,
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/v1/school/students/{school_a['student_id']}",
            json={"full_name": "Cross School Hijack"},
            headers=admin_b_hdr,
        ).status_code
        == 404
    )

    # Wrong-role target UUID inside caller's own school must also return uniform 404.
    assert (
        client.patch(
            f"/api/v1/school/teachers/{school_a['parent_id']}",
            json={"full_name": "Wrong Role"},
            headers=admin_a_hdr,
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/v1/school/parents/{school_a['student_id']}",
            json={"full_name": "Wrong Role"},
            headers=admin_a_hdr,
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/v1/school/students/{school_a['teacher_id']}",
            json={"full_name": "Wrong Role"},
            headers=admin_a_hdr,
        ).status_code
        == 404
    )


def test_directories_search_wildcard_escaping_filters_and_pagination(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Search escapes SQL wildcards, applies filters accurately, and paginates deterministically."""
    client, _email_adapter, _settings, session_factory = pg_api_bundle
    data = _seed_school_fixture(session_factory, prefix="SRCH")
    tag = _uid_tag().lower()
    pw_hash = hash_password(f"Extra!{secrets.token_hex(6)}")
    now = datetime.now(UTC)

    with session_factory() as db:
        with db.begin():
            t_pct = User(
                school_id=data["school_id"],
                role=UserRole.TEACHER,
                full_name=f"Bala 100% Exact {tag}",
                email=f"tpct_{tag}@school.test",
                phone=f"+9195{_digits8()}",
                password_hash=pw_hash,
                activated_at=now,
                is_active=True,
            )
            t_und = User(
                school_id=data["school_id"],
                role=UserRole.TEACHER,
                full_name=f"Zoya_Score {tag}",
                email=f"tund_{tag}@school.test",
                phone=f"+9196{_digits8()}",
                password_hash=pw_hash,
                activated_at=None,
                is_active=False,
            )
            p_unlinked = User(
                school_id=data["school_id"],
                role=UserRole.PARENT,
                full_name=f"Unlinked Parent {tag}",
                email=f"punlinked_{tag}@school.test",
                phone=f"+9197{_digits8()}",
                password_hash=pw_hash,
                activated_at=now,
                is_active=True,
            )
            adm_2 = f"ADM2-{tag[:5].upper()}"
            s_pending = User(
                school_id=data["school_id"],
                role=UserRole.STUDENT,
                full_name=f"Karan 50% Pending {tag}",
                username=adm_2.lower(),
                email=None,
                phone=None,
                password_hash=None,
                activated_at=None,
                is_active=True,
            )
            db.add_all([t_pct, t_und, p_unlinked, s_pending])
            db.flush()

            s_pending_prof = StudentProfile(
                school_id=data["school_id"],
                user_id=s_pending.id,
                admission_number=adm_2,
                student_card_code=generate_student_card_code(str(data["school_code"])),
                grade_level=4,
            )
            db.add(s_pending_prof)

            # Seed invites covering PENDING, ACCEPTED, REVOKED, and EXPIRED lifecycle states.
            inv_pending = Invite(
                school_id=data["school_id"],
                role=InviteRole.TEACHER,
                email=f"inv_pending_{tag}@school.test",
                phone=f"+9198{_digits8()}",
                token_hash=hash_token(secrets.token_urlsafe(32)),
                invited_by_id=data["admin_id"],
                expires_at=now + timedelta(hours=24),
            )
            inv_accepted = Invite(
                school_id=data["school_id"],
                role=InviteRole.PARENT,
                target_user_id=p_unlinked.id,
                email=p_unlinked.email or f"inv_acc_{tag}@school.test",
                token_hash=hash_token(secrets.token_urlsafe(32)),
                invited_by_id=data["admin_id"],
                expires_at=now + timedelta(hours=24),
                accepted_at=now - timedelta(hours=1),
            )
            inv_revoked = Invite(
                school_id=data["school_id"],
                role=InviteRole.TEACHER,
                email=f"inv_revoked_{tag}@school.test",
                token_hash=hash_token(secrets.token_urlsafe(32)),
                invited_by_id=data["admin_id"],
                expires_at=now + timedelta(hours=24),
                revoked_at=now - timedelta(minutes=10),
            )
            inv_expired = Invite(
                school_id=data["school_id"],
                role=InviteRole.PARENT,
                email=f"inv_expired_{tag}@school.test",
                token_hash=hash_token(secrets.token_urlsafe(32)),
                invited_by_id=data["admin_id"],
                expires_at=now - timedelta(minutes=5),
            )
            db.add_all([inv_pending, inv_accepted, inv_revoked, inv_expired])

    admin_hdr = _login_headers(
        client,
        school_code=str(data["school_code"]),
        role="SCHOOL_ADMIN",
        email=str(data["admin_email"]),
        password=str(data["password"]),
    )

    # Literal wildcard escaping on Teachers directory.
    pct_res = client.get("/api/v1/school/teachers?q=%25", headers=admin_hdr)
    assert pct_res.status_code == 200
    assert pct_res.json()["total"] == 1
    assert "100%" in pct_res.json()["items"][0]["full_name"]

    und_res = client.get("/api/v1/school/teachers?q=Zoya_", headers=admin_hdr)
    assert und_res.status_code == 200
    assert und_res.json()["total"] == 1
    assert "Zoya_Score" in und_res.json()["items"][0]["full_name"]
    # Unescaped '_' would match space in "Alice Teacher"; escaped '_' must return 0.
    und_nomatch = client.get("/api/v1/school/teachers?q=Alice_Teacher", headers=admin_hdr)
    assert und_nomatch.status_code == 200
    assert und_nomatch.json()["total"] == 0

    # Pagination & section filter on Teachers directory.
    page1 = client.get("/api/v1/school/teachers?limit=2&offset=0", headers=admin_hdr)
    page2 = client.get("/api/v1/school/teachers?limit=2&offset=2", headers=admin_hdr)
    assert page1.status_code == 200 and page2.status_code == 200
    assert page1.json()["total"] == 3
    assert len(page1.json()["items"]) == 2
    assert len(page2.json()["items"]) == 1

    sec_teachers = client.get(
        f"/api/v1/school/teachers?section_id={data['section_id']}",
        headers=admin_hdr,
    )
    assert sec_teachers.status_code == 200
    assert sec_teachers.json()["total"] == 1
    assert sec_teachers.json()["items"][0]["active_section_count"] == 1
    assert sec_teachers.json()["items"][0]["assigned_sections"][0]["section_name"] == "A"

    # Students filters: card code search, wildcard escaping, activated, has_active_parent, grade.
    by_card = client.get(
        f"/api/v1/school/students?q={data['student_card_code']}",
        headers=admin_hdr,
    )
    assert by_card.status_code == 200
    assert by_card.json()["total"] == 1
    stu_item = by_card.json()["items"][0]
    assert stu_item["data_processing_granted"] is True
    assert stu_item["attendance_card_granted"] is True
    assert stu_item["active_parent_count"] == 1
    assert stu_item["current_enrolment"]["section_name"] == "A"

    stu_pct = client.get("/api/v1/school/students?q=50%25", headers=admin_hdr)
    assert stu_pct.json()["total"] == 1
    assert stu_pct.json()["items"][0]["activated"] is False
    assert stu_pct.json()["items"][0]["grade_level"] == 4

    unlinked_stu = client.get(
        "/api/v1/school/students?activated=false&has_active_parent=false&grade_level=4",
        headers=admin_hdr,
    )
    assert unlinked_stu.json()["total"] == 1

    # Parents directory linked children filter & hydration.
    linked_parents = client.get(
        "/api/v1/school/parents?has_linked_students=true",
        headers=admin_hdr,
    )
    assert linked_parents.status_code == 200
    assert linked_parents.json()["total"] == 1
    assert linked_parents.json()["items"][0]["linked_children_count"] == 1
    assert (
        linked_parents.json()["items"][0]["linked_children"][0]["admission_number"]
        == data["admission_number"]
    )
    assert (
        client.get(
            "/api/v1/school/parents?has_linked_students=false",
            headers=admin_hdr,
        ).json()["total"]
        == 1
    )

    # Invites directory status filters & no token_hash exposure.
    for status_name in ("PENDING", "ACCEPTED", "REVOKED", "EXPIRED"):
        inv_res = client.get(
            f"/api/v1/school/invites?status={status_name}",
            headers=admin_hdr,
        )
        assert inv_res.status_code == 200
        body = inv_res.json()
        assert body["total"] == 1
        assert body["items"][0]["status"] == status_name
        assert body["items"][0]["invited_by_name"] is not None
        assert "token_hash" not in inv_res.text

    teacher_pending_inv = client.get(
        "/api/v1/school/invites?status=PENDING&role=TEACHER",
        headers=admin_hdr,
    )
    assert teacher_pending_inv.json()["total"] == 1


def test_profile_edits_validation_uniqueness_concurrency_and_session_revocation(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Validate partial profile updates, uniqueness 409s, deactivation lockout, and audit."""
    client, _email_adapter, _settings, session_factory = pg_api_bundle
    data = _seed_school_fixture(session_factory, prefix="EDIT")
    sa_hdr = _seed_super_admin_headers(client, session_factory)
    tag = _uid_tag().lower()
    pw_hash = hash_password(f"Second!{secrets.token_hex(6)}")
    now = datetime.now(UTC)

    with session_factory() as db:
        with db.begin():
            teacher2 = User(
                school_id=data["school_id"],
                role=UserRole.TEACHER,
                full_name=f"Second Teacher {tag}",
                email=f"teacher2_{tag}@school.test",
                phone=f"+9195{_digits8()}",
                password_hash=pw_hash,
                activated_at=now,
                is_active=True,
            )
            teacher3 = User(
                school_id=data["school_id"],
                role=UserRole.TEACHER,
                full_name=f"Third Teacher {tag}",
                email=f"teacher3_{tag}@school.test",
                phone=f"+9196{_digits8()}",
                password_hash=pw_hash,
                activated_at=now,
                is_active=True,
            )
            parent2 = User(
                school_id=data["school_id"],
                role=UserRole.PARENT,
                full_name=f"Second Parent {tag}",
                email=f"parent2_{tag}@school.test",
                phone=f"+9197{_digits8()}",
                password_hash=pw_hash,
                activated_at=now,
                is_active=True,
            )
            adm2 = f"ADMS-{tag[:5].upper()}"
            student2 = User(
                school_id=data["school_id"],
                role=UserRole.STUDENT,
                full_name=f"Sibling Student {tag}",
                username=adm2.lower(),
                email=None,
                phone=None,
                password_hash=None,
                activated_at=None,
                is_active=True,
            )
            db.add_all([teacher2, teacher3, parent2, student2])
            db.flush()
            db.add(
                StudentProfile(
                    school_id=data["school_id"],
                    user_id=student2.id,
                    admission_number=adm2,
                    student_card_code=generate_student_card_code(str(data["school_code"])),
                    grade_level=5,
                )
            )
            teacher2_id = teacher2.id
            teacher3_id = teacher3.id
            teacher2_email = str(teacher2.email)
            teacher2_phone = str(teacher2.phone)
            parent2_phone = str(parent2.phone)
            student2_id = student2.id

    admin_hdr = _login_headers(
        client,
        school_code=str(data["school_code"]),
        role="SCHOOL_ADMIN",
        email=str(data["admin_email"]),
        password=str(data["password"]),
    )

    # Validation edge cases on teacher PATCH.
    assert (
        client.patch(
            f"/api/v1/school/teachers/{data['teacher_id']}",
            json={},
            headers=admin_hdr,
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/api/v1/school/teachers/{data['teacher_id']}",
            json={"full_name": "   "},
            headers=admin_hdr,
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/api/v1/school/teachers/{data['teacher_id']}",
            json={"role": "SCHOOL_ADMIN"},
            headers=admin_hdr,
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/api/v1/school/teachers/{data['teacher_id']}",
            json={"email": None, "phone": None},
            headers=admin_hdr,
        ).status_code
        == 422
    )

    # Clear phone while keeping email, then try clearing remaining email -> 422.
    clear_phone = client.patch(
        f"/api/v1/school/teachers/{data['teacher_id']}",
        json={"phone": None},
        headers=admin_hdr,
    )
    assert clear_phone.status_code == 200
    assert clear_phone.json()["phone"] is None

    clear_last_id = client.patch(
        f"/api/v1/school/teachers/{data['teacher_id']}",
        json={"email": None},
        headers=admin_hdr,
    )
    assert clear_last_id.status_code == 422
    assert clear_last_id.json()["error"]["code"] == "LOGIN_IDENTIFIER_REQUIRED"

    # Uniqueness conflicts scoped by (school_id, role):
    # Matching another TEACHER email/phone -> 409, while sharing a PARENT's email -> 200.
    dup_email = client.patch(
        f"/api/v1/school/teachers/{data['teacher_id']}",
        json={"email": teacher2_email},
        headers=admin_hdr,
    )
    assert dup_email.status_code == 409
    assert dup_email.json()["error"]["code"] == "EMAIL_ALREADY_EXISTS"

    dup_phone = client.patch(
        f"/api/v1/school/teachers/{data['teacher_id']}",
        json={"phone": teacher2_phone},
        headers=admin_hdr,
    )
    assert dup_phone.status_code == 409
    assert dup_phone.json()["error"]["code"] == "PHONE_ALREADY_EXISTS"

    cross_role_email = client.patch(
        f"/api/v1/school/teachers/{data['teacher_id']}",
        json={"email": str(data["parent_email"])},
        headers=admin_hdr,
    )
    assert cross_role_email.status_code == 200

    # Concurrent updates colliding on the same email must yield one 200 and one 409, never 500.
    race_email = f"race_{tag}@school.test"
    barrier = Barrier(2)

    def _race_update(tid: uuid.UUID) -> int:
        barrier.wait(timeout=5)
        res = client.patch(
            f"/api/v1/school/teachers/{tid}",
            json={"email": race_email},
            headers=admin_hdr,
        )
        return res.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_race_update, teacher2_id)
        f2 = pool.submit(_race_update, teacher3_id)
        statuses = sorted([f1.result(), f2.result()])
    assert statuses == [200, 409]

    # Parent phone update ("Update Number") + duplicate phone conflict -> 409.
    new_parent_phone = f"+9199{_digits8()}"
    upd_parent = client.patch(
        f"/api/v1/school/parents/{data['parent_id']}",
        json={"full_name": f"Meera Updated {tag}", "phone": new_parent_phone},
        headers=admin_hdr,
    )
    assert upd_parent.status_code == 200
    assert upd_parent.json()["phone"] == new_parent_phone
    assert (
        client.patch(
            f"/api/v1/school/parents/{data['parent_id']}",
            json={"phone": parent2_phone},
            headers=admin_hdr,
        ).status_code
        == 409
    )

    # Student PATCH allows full_name, grade_level, email/phone updates & clearing both contacts,
    # while rejecting immutable card code overrides and allowing shared sibling contact info.
    assert (
        client.patch(
            f"/api/v1/school/students/{data['student_id']}",
            json={"student_card_code": "HACK9999"},
            headers=admin_hdr,
        ).status_code
        == 422
    )
    shared_emergency_phone = f"+9190{_digits8()}"
    upd_stu1 = client.patch(
        f"/api/v1/school/students/{data['student_id']}",
        json={
            "full_name": f"Aarav Renamed {tag}",
            "grade_level": 7,
            "email": None,
            "phone": None,
        },
        headers=admin_hdr,
    )
    assert upd_stu1.status_code == 200
    assert upd_stu1.json()["full_name"] == f"Aarav Renamed {tag}"
    assert upd_stu1.json()["grade_level"] == 7
    assert upd_stu1.json()["email"] is None and upd_stu1.json()["phone"] is None

    # Siblings can share the same contact email/phone cleanly.
    assert (
        client.patch(
            f"/api/v1/school/students/{data['student_id']}",
            json={"phone": shared_emergency_phone},
            headers=admin_hdr,
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/school/students/{student2_id}",
            json={"phone": shared_emergency_phone},
            headers=admin_hdr,
        ).status_code
        == 200
    )

    # Deactivating a teacher must revoke active access & refresh tokens immediately.
    t_login = client.post(
        "/api/v1/auth/login",
        json={
            "school_code": data["school_code"],
            "role": "TEACHER",
            "identifier_type": "email",
            "identifier": data["parent_email"],
            "password": data["password"],
        },
        headers={"X-Client-Platform": "mobile"},
    )
    assert t_login.status_code == 200
    t_access = t_login.json()["access_token"]
    t_refresh = t_login.json()["refresh_token"]
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {t_access}"}).status_code
        == 200
    )

    deact = client.patch(
        f"/api/v1/school/teachers/{data['teacher_id']}",
        json={"is_active": False},
        headers=admin_hdr,
    )
    assert deact.status_code == 200 and deact.json()["is_active"] is False

    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {t_access}"}).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": t_refresh},
            headers={"X-Client-Platform": "mobile"},
        ).status_code
        == 401
    )

    # School audit shows before/after while platform audit hides PII and students.
    school_audit = client.get(
        f"/api/v1/school/audit-logs?entity_id={data['student_id']}&action=STUDENT_PROFILE_UPDATED",
        headers=admin_hdr,
    )
    assert school_audit.status_code == 200
    assert school_audit.json()["total"] == 2
    # Newest audit entry reflects the sibling-phone edit; the earlier one captured 6 -> 7.
    assert school_audit.json()["items"][0]["after_state"]["phone"] == shared_emergency_phone
    assert school_audit.json()["items"][1]["before_state"]["grade_level"] == 6
    assert school_audit.json()["items"][1]["after_state"]["grade_level"] == 7

    plat_audit = client.get(
        f"/api/v1/platform/audit-logs?school_id={data['school_id']}&limit=100",
        headers=sa_hdr,
    )
    assert plat_audit.status_code == 200
    plat_text = plat_audit.text
    for item in plat_audit.json()["items"]:
        assert item["entity_type"] != "student_profile"
        assert item["action"] != "STUDENT_PROFILE_UPDATED"
    assert f"Aarav Renamed {tag}" not in plat_text
    assert f"Meera Updated {tag}" not in plat_text
    assert new_parent_phone not in plat_text
    assert shared_emergency_phone not in plat_text


def test_invites_directory_lists_contactless_student_invites_cleanly(
    pg_api_bundle: tuple[
        TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]
    ],
) -> None:
    """Contact-less student provisioning creates null-email invites that list without 500."""
    client, _email_adapter, _settings, session_factory = pg_api_bundle
    data = _seed_school_fixture(session_factory, prefix="CLINV")
    admin_hdr = _login_headers(
        client,
        school_code=str(data["school_code"]),
        role="SCHOOL_ADMIN",
        email=str(data["admin_email"]),
        password=str(data["password"]),
    )
    tag = _uid_tag().lower()
    created = client.post(
        "/api/v1/school/students",
        json={
            "full_name": f"Contactless Pupil {tag}",
            "admission_number": f"CL-{tag}",
            "grade_level": 6,
        },
        headers=admin_hdr,
    )
    assert created.status_code == 201, created.text
    student_id = created.json()["student_id"]

    res = client.get("/api/v1/school/invites?status=PENDING&role=STUDENT", headers=admin_hdr)
    assert res.status_code == 200, res.text
    items = res.json()["items"]
    matching = [row for row in items if row["target_user_id"] == student_id]
    assert len(matching) == 1
    assert matching[0]["email"] is None
    assert matching[0]["status"] == "PENDING"
    assert matching[0]["target_student_name"] == f"Contactless Pupil {tag}"
    assert matching[0]["target_admission_number"] == f"CL-{tag}"

    search_res = client.get(
        f"/api/v1/school/invites?role=STUDENT&q=CL-{tag}",
        headers=admin_hdr,
    )
    assert search_res.status_code == 200
    assert any(row["target_user_id"] == student_id for row in search_res.json()["items"])

    # Linking a parent and revoking DATA_PROCESSING sets data_processing_revoked on student list.
    parent_hdr = _login_headers(
        client,
        school_code=str(data["school_code"]),
        role="PARENT",
        email=str(data["parent_email"]),
        password=str(data["password"]),
    )
    assert (
        client.post(
            f"/api/v1/school/students/{student_id}/parents",
            json={"parent_id": str(data["parent_id"]), "relationship_type": "MOTHER"},
            headers=admin_hdr,
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/api/v1/parent/children/{student_id}/consents",
            json={"consent_type": "DATA_PROCESSING", "status": "REVOKED"},
            headers=parent_hdr,
        ).status_code
        == 201
    )
    stu_list = client.get(
        f"/api/v1/school/students?q=CL-{tag}",
        headers=admin_hdr,
    )
    assert stu_list.status_code == 200
    stu_row = stu_list.json()["items"][0]
    assert stu_row["data_processing_granted"] is False
    assert stu_row["data_processing_revoked"] is True

