"""Ephemeral Playwright E2E seed helper writing test credentials only to a local JSON file.

Safety guarantees:
- Refuses to run when APP_ENV=production.
- Connects strictly to SCHOOLSYNC_TEST_DATABASE_URL (never DATABASE_URL / schoolsync_db).
- Uses runtime-generated high-entropy passwords and tokens only.
- Never prints passwords or tokens to stdout/stderr logs.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import Session, sessionmaker

API_DIR = Path(__file__).resolve().parents[1]
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app.core.config import Settings  # noqa: E402
from app.core.security import (  # noqa: E402
    generate_opaque_token,
    generate_short_code_token,
    hash_password,
)
from app.models import (  # noqa: E402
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
    EmailVerificationToken,
    EnrolmentStatus,
    Invite,
    InviteRole,
    LinkStatus,
    ParentConsent,
    ParentStudent,
    PasswordResetChannel,
    PasswordResetToken,
    RelationshipType,
    School,
    SchoolClass,
    SchoolStatus,
    Section,
    StudentEnrolment,
    StudentProfile,
    User,
    UserRole,
)

ALLOWED_LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
FORBIDDEN_DB_NAMES = frozenset({"schoolsync_db", "postgres", "template0", "template1"})


def _validate_test_db_url(raw_url: str | None) -> URL:
    """Ensure seed script targets only a local dedicated schoolsync_*_test database."""
    if not raw_url:
        raise SystemExit(
            "SCHOOLSYNC_TEST_DATABASE_URL must be set before running e2e_auth_seed.py."
        )
    parsed = make_url(raw_url)
    host = (parsed.host or "").strip("[]").lower()
    if host not in ALLOWED_LOCAL_HOSTS:
        raise SystemExit(
            f"Refusing non-local database host {parsed.host!r} in e2e_auth_seed.py."
        )
    if not parsed.username or not parsed.password or not parsed.database:
        raise SystemExit(
            "SCHOOLSYNC_TEST_DATABASE_URL must include username, password, and database."
        )
    if parsed.password.startswith("CHANGE_ME"):
        raise SystemExit("SCHOOLSYNC_TEST_DATABASE_URL still uses a placeholder password.")
    db_name = parsed.database
    if (
        db_name in FORBIDDEN_DB_NAMES
        or not db_name.startswith("schoolsync_")
        or "test" not in db_name.lower()
    ):
        raise SystemExit(
            f"Refusing non-test database {db_name!r}; e2e_auth_seed.py only targets test DB."
        )
    return parsed


def _build_runtime_password() -> str:
    """Generate a high-entropy 12+ character password at runtime."""
    return f"E2e!{secrets.token_urlsafe(15)}"


def seed_e2e_auth_records(
    db: Session,
    *,
    settings: Settings,
    include_onboarding_fixtures: bool = False,
    include_attendance_fixtures: bool = False,
) -> dict[str, str]:
    """Insert clean isolated test principals, pending school token, and reset token."""
    tag = uuid.uuid4().hex[:8].upper()
    now = datetime.now(UTC)

    school_code = f"E2E_{tag}"
    pending_code = f"E2EP_{tag}"

    school = School(
        name=f"E2E VidyaSetu Academy {tag}",
        code=school_code,
        board="CBSE",
        city="Pune",
        state="Maharashtra",
        timezone="Asia/Kolkata",
        status=SchoolStatus.APPROVED,
        identity_verified_note="Seeded by local Playwright E2E harness",
    )
    pending_school = School(
        name=f"E2E Pending School {tag}",
        code=pending_code,
        board="CBSE",
        city="Pune",
        state="Maharashtra",
        timezone="Asia/Kolkata",
        status=SchoolStatus.PENDING_APPROVAL,
        verification_expires_at=now + timedelta(hours=24),
    )
    db.add_all([school, pending_school])
    db.flush()

    school_admin_email = f"principal_{tag.lower()}@e2e.test"
    school_admin_password = _build_runtime_password()
    school_admin = User(
        school_id=school.id,
        role=UserRole.SCHOOL_ADMIN,
        full_name="E2E School Principal",
        email=school_admin_email,
        password_hash=hash_password(school_admin_password, min_length=12),
        is_active=True,
        email_verified_at=now,
        activated_at=now,
    )

    reset_admin_email = f"reset_admin_{tag.lower()}@e2e.test"
    reset_admin_initial_pw = _build_runtime_password()
    reset_admin_new_pw = _build_runtime_password()
    reset_admin = User(
        school_id=school.id,
        role=UserRole.SCHOOL_ADMIN,
        full_name="E2E Reset Principal",
        email=reset_admin_email,
        password_hash=hash_password(reset_admin_initial_pw, min_length=12),
        is_active=True,
        email_verified_at=now,
        activated_at=now,
    )

    pending_admin_email = f"pending_{tag.lower()}@e2e.test"
    pending_admin_pw = _build_runtime_password()
    pending_admin = User(
        school_id=pending_school.id,
        role=UserRole.SCHOOL_ADMIN,
        full_name="E2E Pending Admin",
        email=pending_admin_email,
        password_hash=hash_password(pending_admin_pw, min_length=12),
        is_active=True,
        email_verified_at=None,
        activated_at=None,
    )

    review_code = f"E2ER_{tag}"
    review_school = School(
        name=f"E2E Review Pending School {tag}",
        code=review_code,
        board="ICSE",
        city="Bengaluru",
        state="Karnataka",
        timezone="Asia/Kolkata",
        status=SchoolStatus.PENDING_APPROVAL,
        verification_expires_at=now + timedelta(hours=24),
    )
    unverified_code = f"E2EU_{tag}"
    unverified_school = School(
        name=f"E2E Unverified Pending School {tag}",
        code=unverified_code,
        board="CBSE",
        city="Lucknow",
        state="Uttar Pradesh",
        timezone="Asia/Kolkata",
        status=SchoolStatus.PENDING_APPROVAL,
        verification_expires_at=now + timedelta(hours=24),
    )
    reject_code = f"E2EX_{tag}"
    reject_school = School(
        name=f"E2E Reject Candidate School {tag}",
        code=reject_code,
        board="CBSE",
        city="Jaipur",
        state="Rajasthan",
        timezone="Asia/Kolkata",
        status=SchoolStatus.PENDING_APPROVAL,
        verification_expires_at=now + timedelta(hours=24),
    )
    suspend_code = f"E2ES_{tag}"
    suspend_school = School(
        name=f"E2E Active Suspend Target {tag}",
        code=suspend_code,
        board="CBSE",
        city="Hyderabad",
        state="Telangana",
        timezone="Asia/Kolkata",
        status=SchoolStatus.APPROVED,
        approved_at=now,
        identity_verified_note="Seeded approved school for E2E suspension flow",
    )
    db.add_all([review_school, unverified_school, reject_school, suspend_school])
    db.flush()

    review_admin = User(
        school_id=review_school.id,
        role=UserRole.SCHOOL_ADMIN,
        full_name="E2E Review Admin",
        email=f"review_{tag.lower()}@e2e.test",
        password_hash=hash_password(_build_runtime_password(), min_length=12),
        is_active=True,
        email_verified_at=now,
        activated_at=now,
    )
    unverified_admin = User(
        school_id=unverified_school.id,
        role=UserRole.SCHOOL_ADMIN,
        full_name="E2E Unverified Admin",
        email=f"unverified_{tag.lower()}@e2e.test",
        password_hash=hash_password(_build_runtime_password(), min_length=12),
        is_active=True,
        email_verified_at=None,
        activated_at=None,
    )
    teacher_user = User(
        school_id=school.id,
        role=UserRole.TEACHER,
        full_name="E2E Demo Teacher",
        email=f"teacher_{tag.lower()}@e2e.test",
        password_hash=hash_password(_build_runtime_password(), min_length=12),
        is_active=True,
        email_verified_at=now,
        activated_at=now,
    )
    teacher_user_2 = User(
        school_id=school.id,
        role=UserRole.TEACHER,
        full_name="Ananya Deshmukh E2E",
        email=f"ananya_{tag.lower()}@e2e.test",
        password_hash=hash_password(_build_runtime_password(), min_length=12),
        is_active=True,
        email_verified_at=now,
        activated_at=now,
    )
    invited_teacher = User(
        school_id=school.id,
        role=UserRole.TEACHER,
        full_name="Invited Pending Teacher E2E",
        email=f"invited_teacher_{tag.lower()}@e2e.test",
        password_hash=None,
        is_active=True,
        email_verified_at=None,
        activated_at=None,
    )
    parent_user = User(
        school_id=school.id,
        role=UserRole.PARENT,
        full_name="E2E Demo Parent",
        email=f"parent_{tag.lower()}@e2e.test",
        password_hash=hash_password(_build_runtime_password(), min_length=12),
        is_active=True,
        email_verified_at=now,
        activated_at=now,
    )
    student_user_1 = User(
        school_id=school.id,
        role=UserRole.STUDENT,
        full_name="E2E Demo Student One",
        username=f"e2e_stu1_{tag.lower()}",
        password_hash=hash_password(_build_runtime_password(), min_length=12),
        is_active=True,
        activated_at=now,
    )
    student_user_2 = User(
        school_id=school.id,
        role=UserRole.STUDENT,
        full_name="E2E Demo Student Two",
        username=f"e2e_stu2_{tag.lower()}",
        password_hash=hash_password(_build_runtime_password(), min_length=12),
        is_active=True,
        activated_at=now,
    )
    student_user_att = User(
        school_id=school.id,
        role=UserRole.STUDENT,
        full_name="Aarav Attendance Guard E2E",
        username=f"e2e_att_{tag.lower()}",
        password_hash=hash_password(_build_runtime_password(), min_length=12),
        is_active=True,
        activated_at=now,
    )
    reject_admin = User(
        school_id=reject_school.id,
        role=UserRole.SCHOOL_ADMIN,
        full_name="E2E Reject Admin",
        email=f"reject_{tag.lower()}@e2e.test",
        password_hash=hash_password(_build_runtime_password(), min_length=12),
        is_active=True,
        email_verified_at=now,
        activated_at=now,
    )
    suspend_admin = User(
        school_id=suspend_school.id,
        role=UserRole.SCHOOL_ADMIN,
        full_name="E2E Suspend Admin",
        email=f"suspend_{tag.lower()}@e2e.test",
        password_hash=hash_password(_build_runtime_password(), min_length=12),
        is_active=True,
        email_verified_at=now,
        activated_at=now,
    )

    super_admin_email = f"platform_{tag.lower()}@e2e.test"
    super_admin_password = _build_runtime_password()
    super_admin = User(
        school_id=None,
        role=UserRole.SUPER_ADMIN,
        full_name="E2E Platform Operator",
        email=super_admin_email,
        password_hash=hash_password(super_admin_password, min_length=12),
        is_active=True,
        email_verified_at=now,
        activated_at=now,
    )

    db.add_all(
        [
            school_admin,
            reset_admin,
            pending_admin,
            review_admin,
            unverified_admin,
            reject_admin,
            suspend_admin,
            super_admin,
            teacher_user,
            teacher_user_2,
            invited_teacher,
            parent_user,
            student_user_1,
            student_user_2,
            student_user_att,
        ]
    )
    db.flush()

    db.add_all(
        [
            StudentProfile(
                school_id=school.id,
                user_id=student_user_1.id,
                admission_number=f"E2E-ADM-1-{tag}",
                student_card_code=f"CARD-E2E-1-{tag}",
                grade_level=8,
            ),
            StudentProfile(
                school_id=school.id,
                user_id=student_user_2.id,
                admission_number=f"E2E-ADM-2-{tag}",
                student_card_code=f"CARD-E2E-2-{tag}",
                grade_level=8,
            ),
            StudentProfile(
                school_id=school.id,
                user_id=student_user_att.id,
                admission_number=f"E2E-ADM-3-{tag}",
                student_card_code=f"CARD-E2E-3-{tag}",
                grade_level=7,
            ),
        ]
    )
    db.flush()

    # Flush ParentStudent links before inserting ParentConsent rows so PostgreSQL
    # foreign key fk_parent_consents_link sees committed link rows first.
    for linked_stu in (student_user_1, student_user_2, student_user_att):
        db.add(
            ParentStudent(
                school_id=school.id,
                parent_id=parent_user.id,
                student_id=linked_stu.id,
                relationship_type=RelationshipType.MOTHER,
                status=LinkStatus.ACTIVE,
                verified_by_id=school_admin.id,
            )
        )
    db.flush()

    for linked_stu in (student_user_1, student_user_2, student_user_att):
        db.add(
            ParentConsent(
                school_id=school.id,
                parent_id=parent_user.id,
                student_id=linked_stu.id,
                consent_type=ConsentType.DATA_PROCESSING,
                consent_version="v1.0",
                status=ConsentStatus.GRANTED,
                captured_via=ConsentCaptureChannel.ADMIN_OFFLINE_FORM,
                recorded_by_id=school_admin.id,
                notes="Signed admission consent slip (pre-activation)",
                created_at=now - timedelta(days=5),
            )
        )
    db.flush()

    archive_year = AcademicYear(
        school_id=school.id,
        name="2024-2025",
        start_date=date(2024, 4, 1),
        end_date=date(2025, 3, 31),
        is_current=False,
    )
    archive_class = SchoolClass(
        school_id=school.id,
        name="Class 7",
        grade_level=7,
        is_active=True,
    )
    db.add_all([archive_year, archive_class])
    db.flush()

    archive_section = Section(
        school_id=school.id,
        academic_year_id=archive_year.id,
        class_id=archive_class.id,
        name="Archive A",
        room_label="Room 101",
        capacity=35,
        is_active=True,
    )
    db.add(archive_section)
    db.flush()

    archive_enrolment = StudentEnrolment(
        school_id=school.id,
        academic_year_id=archive_year.id,
        section_id=archive_section.id,
        student_id=student_user_att.id,
        roll_number=1,
        status=EnrolmentStatus.ACTIVE,
        start_date=date(2024, 4, 10),
        end_date=None,
        enrolled_by_id=school_admin.id,
    )
    archive_session = AttendanceSession(
        school_id=school.id,
        academic_year_id=archive_year.id,
        section_id=archive_section.id,
        attendance_date=date(2025, 1, 15),
        status=AttendanceSessionStatus.OPEN,
        version=1,
        opened_by_id=school_admin.id,
    )
    db.add_all([archive_enrolment, archive_session])
    db.flush()

    db.add(
        AttendanceRecord(
            school_id=school.id,
            session_id=archive_session.id,
            section_id=archive_section.id,
            student_id=student_user_att.id,
            attendance_date=date(2025, 1, 15),
            status=AttendanceStatus.PRESENT,
            capture_mode=AttendanceCaptureMode.ROSTER,
            consent_state=AttendanceConsentState.CONSENT_PENDING,
            marked_by_id=school_admin.id,
            version=1,
        )
    )
    db.flush()

    raw_verify_token, verify_digest = generate_opaque_token()
    db.add(
        EmailVerificationToken(
            school_id=pending_school.id,
            user_id=pending_admin.id,
            token_hash=verify_digest,
            attempt_count=0,
            max_attempts=5,
            expires_at=now + timedelta(hours=24),
        )
    )

    raw_reset_token, reset_digest = generate_opaque_token()
    db.add(
        PasswordResetToken(
            user_id=reset_admin.id,
            school_id=school.id,
            token_hash=reset_digest,
            delivery_channel=PasswordResetChannel.EMAIL,
            issued_by_id=None,
            attempt_count=0,
            max_attempts=5,
            expires_at=now + timedelta(minutes=30),
        )
    )

    pending_parent_invite_email = f"pending_parent_{tag.lower()}@e2e.test"
    expired_teacher_invite_email = f"expired_teacher_{tag.lower()}@e2e.test"
    pending_student_name = "Kabir Pending Activation E2E"
    pending_student_admission_number = f"E2E-ADM-4-{tag}"

    if include_onboarding_fixtures:
        pending_student = User(
            school_id=school.id,
            role=UserRole.STUDENT,
            full_name=pending_student_name,
            username=f"e2e_pending_{tag.lower()}",
            password_hash=None,
            is_active=True,
            activated_at=None,
        )
        db.add(pending_student)
        db.flush()
        db.add(
            StudentProfile(
                school_id=school.id,
                user_id=pending_student.id,
                admission_number=pending_student_admission_number,
                student_card_code=f"CARD-E2E-4-{tag}",
                grade_level=8,
            )
        )
        _, student_code_digest = generate_short_code_token(
            app_settings=settings,
            user_id=pending_student.id,
        )
        _, parent_invite_digest = generate_opaque_token()
        _, expired_invite_digest = generate_opaque_token()
        db.add_all(
            [
                Invite(
                    school_id=school.id,
                    target_user_id=pending_student.id,
                    role=InviteRole.STUDENT,
                    email=None,
                    phone=None,
                    token_hash=student_code_digest,
                    attempt_count=0,
                    max_attempts=5,
                    invited_by_id=school_admin.id,
                    expires_at=now + timedelta(days=7),
                ),
                Invite(
                    school_id=school.id,
                    target_user_id=None,
                    role=InviteRole.PARENT,
                    email=pending_parent_invite_email,
                    phone="+919876500112",
                    token_hash=parent_invite_digest,
                    attempt_count=0,
                    max_attempts=5,
                    invited_by_id=school_admin.id,
                    expires_at=now + timedelta(hours=48),
                ),
                Invite(
                    school_id=school.id,
                    target_user_id=None,
                    role=InviteRole.TEACHER,
                    email=expired_teacher_invite_email,
                    phone=None,
                    token_hash=expired_invite_digest,
                    attempt_count=0,
                    max_attempts=5,
                    invited_by_id=school_admin.id,
                    expires_at=now - timedelta(hours=2),
                ),
            ]
        )

        # Record a subsequent personal mobile revocation on the already-linked and activated
        # student Aarav Attendance Guard E2E, suspending portal access until re-granted.
        consent_row = ParentConsent(
            school_id=school.id,
            parent_id=parent_user.id,
            student_id=student_user_att.id,
            consent_type=ConsentType.DATA_PROCESSING,
            consent_version="v1.0",
            status=ConsentStatus.REVOKED,
            captured_via=ConsentCaptureChannel.MOBILE_APP,
            recorded_by_id=parent_user.id,
            notes="Withdrawn personally on parent mobile app",
            created_at=now - timedelta(minutes=2),
        )
        db.add(consent_row)
        student_user_att.token_version += 1
        db.flush()

        db.add_all(
            [
                AuditLog(
                    school_id=school.id,
                    actor_user_id=parent_user.id,
                    actor_role=UserRole.PARENT,
                    action="PARENT_CONSENT_RECORDED",
                    entity_type="parent_consent",
                    entity_id=consent_row.id,
                    created_at=now - timedelta(minutes=2),
                    after_state={
                        "parent_id": str(parent_user.id),
                        "student_id": str(student_user_att.id),
                        "consent_type": ConsentType.DATA_PROCESSING.value,
                        "consent_version": "v1.0",
                        "status": ConsentStatus.REVOKED.value,
                        "captured_via": ConsentCaptureChannel.MOBILE_APP.value,
                    },
                ),
                AuditLog(
                    school_id=school.id,
                    actor_user_id=parent_user.id,
                    actor_role=UserRole.PARENT,
                    action="STUDENT_CONSENT_ACCESS_SUSPENDED",
                    entity_type="user",
                    entity_id=student_user_att.id,
                    created_at=now - timedelta(minutes=2),
                    after_state={
                        "student_id": str(student_user_att.id),
                        "reason": "DATA_PROCESSING_CONSENT_MISSING",
                        "trigger": "PARENT_CONSENT_REVOKED",
                        "new_token_version": student_user_att.token_version,
                    },
                ),
            ]
        )

    if include_attendance_fixtures:
        local_today = now.astimezone(ZoneInfo(school.timezone)).date()
        past_cutoff_date = local_today - timedelta(days=3)

        # Grant card scan consent for Student One only so E2E covers both valid scans and
        # blocked CONSENT_REQUIRED scans on Student Two.
        db.add(
            ParentConsent(
                school_id=school.id,
                parent_id=parent_user.id,
                student_id=student_user_1.id,
                consent_type=ConsentType.ATTENDANCE_CARD,
                consent_version="v1.0",
                status=ConsentStatus.GRANTED,
                captured_via=ConsentCaptureChannel.WEB_PORTAL,
                recorded_by_id=parent_user.id,
                notes="Card scan enabled by parent portal",
                created_at=now - timedelta(days=4),
            )
        )

        current_year = AcademicYear(
            school_id=school.id,
            name="2026-2027",
            start_date=local_today - timedelta(days=60),
            end_date=local_today + timedelta(days=240),
            is_current=True,
        )
        att_class = SchoolClass(
            school_id=school.id,
            name="Class 8",
            grade_level=8,
            is_active=True,
        )
        db.add_all([current_year, att_class])
        db.flush()

        section_a = Section(
            school_id=school.id,
            academic_year_id=current_year.id,
            class_id=att_class.id,
            name="Section A",
            room_label="Room 201",
            capacity=40,
            is_active=True,
        )
        section_b = Section(
            school_id=school.id,
            academic_year_id=current_year.id,
            class_id=att_class.id,
            name="Section B",
            room_label="Room 202",
            capacity=40,
            is_active=True,
        )
        db.add_all([section_a, section_b])
        db.flush()

        db.add_all(
            [
                StudentEnrolment(
                    school_id=school.id,
                    academic_year_id=current_year.id,
                    section_id=section_a.id,
                    student_id=student_user_1.id,
                    roll_number=1,
                    status=EnrolmentStatus.ACTIVE,
                    start_date=local_today - timedelta(days=30),
                    enrolled_by_id=school_admin.id,
                ),
                StudentEnrolment(
                    school_id=school.id,
                    academic_year_id=current_year.id,
                    section_id=section_a.id,
                    student_id=student_user_2.id,
                    roll_number=2,
                    status=EnrolmentStatus.ACTIVE,
                    start_date=local_today - timedelta(days=30),
                    enrolled_by_id=school_admin.id,
                ),
                StudentEnrolment(
                    school_id=school.id,
                    academic_year_id=current_year.id,
                    section_id=section_b.id,
                    student_id=student_user_att.id,
                    roll_number=1,
                    status=EnrolmentStatus.ACTIVE,
                    start_date=local_today - timedelta(days=30),
                    enrolled_by_id=school_admin.id,
                ),
            ]
        )

        # Seed Section B as SUBMITTED for today while keeping Section A completely unmarked.
        sec_b_today_session = AttendanceSession(
            school_id=school.id,
            academic_year_id=current_year.id,
            section_id=section_b.id,
            attendance_date=local_today,
            status=AttendanceSessionStatus.SUBMITTED,
            version=1,
            opened_by_id=teacher_user.id,
            submitted_by_id=teacher_user.id,
            submitted_at=now - timedelta(hours=1),
        )
        # Seed a closed teacher-window session 3 days ago on Section A with one marked row
        # and one unmarked student so past-cutoff reason rules can be verified live.
        sec_a_past_session = AttendanceSession(
            school_id=school.id,
            academic_year_id=current_year.id,
            section_id=section_a.id,
            attendance_date=past_cutoff_date,
            status=AttendanceSessionStatus.OPEN,
            version=1,
            opened_by_id=teacher_user.id,
        )
        db.add_all([sec_b_today_session, sec_a_past_session])
        db.flush()

        db.add_all(
            [
                AttendanceRecord(
                    school_id=school.id,
                    session_id=sec_b_today_session.id,
                    section_id=section_b.id,
                    student_id=student_user_att.id,
                    attendance_date=local_today,
                    status=AttendanceStatus.PRESENT,
                    capture_mode=AttendanceCaptureMode.ROSTER,
                    consent_state=AttendanceConsentState.GRANTED,
                    marked_by_id=teacher_user.id,
                    version=1,
                ),
                AttendanceRecord(
                    school_id=school.id,
                    session_id=sec_a_past_session.id,
                    section_id=section_a.id,
                    student_id=student_user_1.id,
                    attendance_date=past_cutoff_date,
                    status=AttendanceStatus.PRESENT,
                    capture_mode=AttendanceCaptureMode.ROSTER,
                    consent_state=AttendanceConsentState.GRANTED,
                    marked_by_id=teacher_user.id,
                    version=1,
                ),
            ]
        )
        db.flush()

    db.commit()
    result = {
        "school_code": school_code,
        "school_name": school.name,
        "school_admin_email": school_admin_email,
        "school_admin_password": school_admin_password,
        "reset_admin_email": reset_admin_email,
        "reset_admin_new_password": reset_admin_new_pw,
        "super_admin_email": super_admin_email,
        "super_admin_password": super_admin_password,
        "verify_token": raw_verify_token,
        "reset_token": raw_reset_token,
        "review_school_code": review_code,
        "review_school_name": review_school.name,
        "unverified_school_code": unverified_code,
        "unverified_school_name": unverified_school.name,
        "reject_school_code": reject_code,
        "reject_school_name": reject_school.name,
        "suspend_school_code": suspend_code,
        "suspend_school_name": suspend_school.name,
        "app_env": settings.app_env,
    }
    if include_onboarding_fixtures:
        result.update(
            {
                "pending_student_name": pending_student_name,
                "pending_student_admission_number": pending_student_admission_number,
                "pending_parent_invite_email": pending_parent_invite_email,
                "expired_teacher_invite_email": expired_teacher_invite_email,
            }
        )
    if include_attendance_fixtures:
        local_today = now.astimezone(ZoneInfo(school.timezone)).date()
        past_cutoff_date = local_today - timedelta(days=3)
        result.update(
            {
                "att_today": local_today.isoformat(),
                "att_past_date": past_cutoff_date.isoformat(),
                "att_student_one_name": "E2E Demo Student One",
                "att_student_one_card": f"CARD-E2E-1-{tag}",
                "att_student_two_name": "E2E Demo Student Two",
                "att_student_two_card": f"CARD-E2E-2-{tag}",
            }
        )
    return result


def main() -> int:
    """Parse output file path, seed test database safely, and write credentials JSON."""
    parser = argparse.ArgumentParser(description="Seed local test DB for Playwright auth E2E.")
    parser.add_argument(
        "--output-file",
        required=True,
        help="Path to write temporary JSON credentials for the Playwright runner.",
    )
    parser.add_argument(
        "--include-onboarding-fixtures",
        action="store_true",
        help="Also seed onboarding invites and personal parent revocation fixtures.",
    )
    parser.add_argument(
        "--include-attendance-fixtures",
        action="store_true",
        help="Also seed current academic year, active sections, and attendance sessions.",
    )
    args = parser.parse_args()

    settings = Settings(_env_file=".env")
    if settings.app_env == "production":
        raise SystemExit("Refusing to seed E2E fixtures when APP_ENV=production.")

    test_url = _validate_test_db_url(settings.schoolsync_test_database_url)
    engine = create_engine(test_url, future=True)
    session_local = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    try:
        with session_local() as db:
            db.execute(text("SELECT 1"))
            data = seed_e2e_auth_records(
                db,
                settings=settings,
                include_onboarding_fixtures=args.include_onboarding_fixtures,
                include_attendance_fixtures=args.include_attendance_fixtures,
            )
    finally:
        engine.dispose()

    out_path = Path(args.output_file)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(data), encoding="utf-8")
    if os.name == "posix":
        out_path.chmod(0o600)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
