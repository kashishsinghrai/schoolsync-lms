"""PR 3A real PostgreSQL schema, composite FK, GiST exclusion, and grant security tests.

All runtime checks execute connected as the non-owner ``schoolsync_app`` database role
against the dedicated test database (never SQLite and never development DB).
"""

from __future__ import annotations

import uuid
from datetime import date

import pytest
from sqlalchemy import select, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    AcademicYear,
    AttendanceCaptureMode,
    AttendanceConsentState,
    AttendanceRecord,
    AttendanceSession,
    AttendanceSessionStatus,
    AttendanceStatus,
    EnrolmentStatus,
    School,
    SchoolClass,
    SchoolStatus,
    Section,
    StudentEnrolment,
    TeacherAssignmentRole,
    TeacherSectionAssignment,
    User,
    UserRole,
)


def _uid_tag() -> str:
    """Return a short unique uppercase suffix so fixture identifiers do not collide."""
    return uuid.uuid4().hex[:8].upper()


def _create_school(session: Session, *, timezone: str | None = None) -> School:
    """Insert an approved School fixture row (omitting timezone tests default)."""
    tag = _uid_tag()
    kwargs: dict[str, object] = {
        "name": f"Phase3 School {tag}",
        "code": f"P3_{tag}",
        "city": "Jaipur",
        "state": "Rajasthan",
        "status": SchoolStatus.APPROVED,
    }
    if timezone is not None:
        kwargs["timezone"] = timezone
    school = School(**kwargs)
    session.add(school)
    session.flush()
    return school


def _create_user(
    session: Session,
    *,
    school_id: uuid.UUID,
    role: UserRole,
) -> User:
    """Insert a role-scoped user fixture row for composite FK testing."""
    tag = _uid_tag().lower()
    user = User(
        school_id=school_id,
        role=role,
        full_name=f"{role.value} {tag}",
        email=f"{role.value.lower()}_{tag}@school.test" if role != UserRole.STUDENT else None,
        username=f"adm_{tag}" if role == UserRole.STUDENT else None,
    )
    session.add(user)
    session.flush()
    return user


def _create_academic_structure(
    session: Session,
    *,
    school_id: uuid.UUID,
    year_name: str = "2026-2027",
    start_date: date = date(2026, 4, 1),
    end_date: date = date(2027, 3, 31),
    is_current: bool = True,
    class_name: str = "Class 5",
    grade_level: int = 5,
    section_name: str = "A",
) -> tuple[AcademicYear, SchoolClass, Section]:
    """Seed one AcademicYear, SchoolClass, and Section inside school_id."""
    year = AcademicYear(
        school_id=school_id,
        name=year_name,
        start_date=start_date,
        end_date=end_date,
        is_current=is_current,
    )
    school_class = SchoolClass(
        school_id=school_id,
        name=class_name,
        grade_level=grade_level,
    )
    session.add_all([year, school_class])
    session.flush()

    section = Section(
        school_id=school_id,
        academic_year_id=year.id,
        class_id=school_class.id,
        name=section_name,
    )
    session.add(section)
    session.flush()
    return year, school_class, section


def test_schools_timezone_default_and_academic_check_constraints(db_session: Session) -> None:
    """Verify schools.timezone default plus academic year, class, and section constraints."""
    school_default = _create_school(db_session)
    db_session.refresh(school_default)
    assert school_default.timezone == "Asia/Kolkata"

    school_custom = _create_school(db_session, timezone="Asia/Dubai")
    assert school_custom.timezone == "Asia/Dubai"

    # AcademicYear end_date <= start_date must fail ck_academic_years_dates.
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                AcademicYear(
                    school_id=school_default.id,
                    name="BAD_YEAR",
                    start_date=date(2026, 4, 1),
                    end_date=date(2026, 4, 1),
                    is_current=False,
                )
            )
            db_session.flush()

    # Only one current academic year per school allowed.
    db_session.add(
        AcademicYear(
            school_id=school_default.id,
            name="2026-2027",
            start_date=date(2026, 4, 1),
            end_date=date(2027, 3, 31),
            is_current=True,
        )
    )
    db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                AcademicYear(
                    school_id=school_default.id,
                    name="2027-2028",
                    start_date=date(2027, 4, 1),
                    end_date=date(2028, 3, 31),
                    is_current=True,
                )
            )
            db_session.flush()

    # Another school can have is_current=True simultaneously; same school allows historical rows.
    db_session.add_all(
        [
            AcademicYear(
                school_id=school_custom.id,
                name="2026-2027",
                start_date=date(2026, 4, 1),
                end_date=date(2027, 3, 31),
                is_current=True,
            ),
            AcademicYear(
                school_id=school_default.id,
                name="2025-2026",
                start_date=date(2025, 4, 1),
                end_date=date(2026, 3, 31),
                is_current=False,
            ),
        ]
    )
    db_session.flush()

    # Grade level must stay within K-12 (1..12).
    for bad_grade in (0, 13):
        with pytest.raises(IntegrityError):
            with db_session.begin_nested():
                db_session.add(
                    SchoolClass(
                        school_id=school_default.id,
                        name=f"Bad Grade {bad_grade}",
                        grade_level=bad_grade,
                    )
                )
                db_session.flush()

    # Section capacity > 0 when supplied.
    year_row = db_session.execute(
        select(AcademicYear).where(
            AcademicYear.school_id == school_default.id,
            AcademicYear.is_current.is_(True),
        )
    ).scalar_one()
    cls = SchoolClass(school_id=school_default.id, name="Class 1", grade_level=1)
    db_session.add(cls)
    db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                Section(
                    school_id=school_default.id,
                    academic_year_id=year_row.id,
                    class_id=cls.id,
                    name="A",
                    capacity=0,
                )
            )
            db_session.flush()


def test_phase3_cross_school_composite_fks_rejected(db_session: Session) -> None:
    """PostgreSQL composite FKs must block every cross-school link across Phase 3 tables."""
    school_a = _create_school(db_session)
    school_b = _create_school(db_session)

    admin_a = _create_user(db_session, school_id=school_a.id, role=UserRole.SCHOOL_ADMIN)
    teacher_a = _create_user(db_session, school_id=school_a.id, role=UserRole.TEACHER)
    student_a = _create_user(db_session, school_id=school_a.id, role=UserRole.STUDENT)

    admin_b = _create_user(db_session, school_id=school_b.id, role=UserRole.SCHOOL_ADMIN)
    teacher_b = _create_user(db_session, school_id=school_b.id, role=UserRole.TEACHER)
    student_b = _create_user(db_session, school_id=school_b.id, role=UserRole.STUDENT)

    year_a, class_a, section_a = _create_academic_structure(db_session, school_id=school_a.id)
    year_b, class_b, section_b = _create_academic_structure(db_session, school_id=school_b.id)

    # 1. Section linking school_a with school_b academic year or class must fail.
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                Section(
                    school_id=school_a.id,
                    academic_year_id=year_b.id,
                    class_id=class_a.id,
                    name="X",
                )
            )
            db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                Section(
                    school_id=school_a.id,
                    academic_year_id=year_a.id,
                    class_id=class_b.id,
                    name="Y",
                )
            )
            db_session.flush()

    # 2. Enrolment with cross-school student, section, or enrolled_by actor must fail.
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                StudentEnrolment(
                    school_id=school_a.id,
                    academic_year_id=year_a.id,
                    section_id=section_a.id,
                    student_id=student_b.id,
                    start_date=date(2026, 4, 1),
                    enrolled_by_id=admin_a.id,
                )
            )
            db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                StudentEnrolment(
                    school_id=school_a.id,
                    academic_year_id=year_a.id,
                    section_id=section_a.id,
                    student_id=student_a.id,
                    start_date=date(2026, 4, 1),
                    enrolled_by_id=admin_b.id,
                )
            )
            db_session.flush()

    # 3. TeacherSectionAssignment cross-school teacher or section must fail.
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                TeacherSectionAssignment(
                    school_id=school_a.id,
                    section_id=section_a.id,
                    teacher_id=teacher_b.id,
                    assignment_role=TeacherAssignmentRole.CLASS_TEACHER,
                    assigned_by_id=admin_a.id,
                )
            )
            db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                TeacherSectionAssignment(
                    school_id=school_a.id,
                    section_id=section_b.id,
                    teacher_id=teacher_a.id,
                    assignment_role=TeacherAssignmentRole.CLASS_TEACHER,
                    assigned_by_id=admin_a.id,
                )
            )
            db_session.flush()

    # 4. AttendanceSession cross-school opener, submitter, or locker must fail.
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                AttendanceSession(
                    school_id=school_a.id,
                    academic_year_id=year_a.id,
                    section_id=section_a.id,
                    attendance_date=date(2026, 7, 10),
                    opened_by_id=teacher_b.id,
                )
            )
            db_session.flush()

    valid_session = AttendanceSession(
        school_id=school_a.id,
        academic_year_id=year_a.id,
        section_id=section_a.id,
        attendance_date=date(2026, 7, 10),
        opened_by_id=teacher_a.id,
    )
    db_session.add(valid_session)
    db_session.flush()

    # 5. AttendanceRecord cross-school student or marker must fail.
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                AttendanceRecord(
                    school_id=school_a.id,
                    session_id=valid_session.id,
                    section_id=section_a.id,
                    student_id=student_b.id,
                    attendance_date=date(2026, 7, 10),
                    status=AttendanceStatus.PRESENT,
                    capture_mode=AttendanceCaptureMode.ROSTER,
                    consent_state=AttendanceConsentState.GRANTED,
                    marked_by_id=teacher_a.id,
                )
            )
            db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                AttendanceRecord(
                    school_id=school_a.id,
                    session_id=valid_session.id,
                    section_id=section_a.id,
                    student_id=student_a.id,
                    attendance_date=date(2026, 7, 10),
                    status=AttendanceStatus.PRESENT,
                    capture_mode=AttendanceCaptureMode.ROSTER,
                    consent_state=AttendanceConsentState.GRANTED,
                    marked_by_id=teacher_b.id,
                )
            )
            db_session.flush()


def test_enrolments_and_sessions_must_match_section_academic_year(db_session: Session) -> None:
    """Enrolments and sessions cannot reference a different academic_year than their section."""
    school = _create_school(db_session)
    admin = _create_user(db_session, school_id=school.id, role=UserRole.SCHOOL_ADMIN)
    teacher = _create_user(db_session, school_id=school.id, role=UserRole.TEACHER)
    student = _create_user(db_session, school_id=school.id, role=UserRole.STUDENT)

    year_old = AcademicYear(
        school_id=school.id,
        name="2025-2026",
        start_date=date(2025, 4, 1),
        end_date=date(2026, 3, 31),
        is_current=False,
    )
    year_new, _, section_new = _create_academic_structure(
        db_session,
        school_id=school.id,
        year_name="2026-2027",
    )
    db_session.add(year_old)
    db_session.flush()

    # Mismatched academic_year_id on StudentEnrolment -> fk_enrolments_school_year_section fails.
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                StudentEnrolment(
                    school_id=school.id,
                    academic_year_id=year_old.id,
                    section_id=section_new.id,
                    student_id=student.id,
                    start_date=date(2026, 4, 1),
                    enrolled_by_id=admin.id,
                )
            )
            db_session.flush()

    # Mismatched academic_year_id on AttendanceSession -> fk_sessions_school_year_section fails.
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                AttendanceSession(
                    school_id=school.id,
                    academic_year_id=year_old.id,
                    section_id=section_new.id,
                    attendance_date=date(2026, 7, 15),
                    opened_by_id=teacher.id,
                )
            )
            db_session.flush()

    # Matching academic_year_id succeeds cleanly.
    db_session.add(
        StudentEnrolment(
            school_id=school.id,
            academic_year_id=year_new.id,
            section_id=section_new.id,
            student_id=student.id,
            start_date=date(2026, 4, 1),
            enrolled_by_id=admin.id,
        )
    )
    db_session.flush()


def test_attendance_records_session_match_and_daily_student_uniqueness(
    db_session: Session,
) -> None:
    """Verify record section/date composite FK and UNIQUE (school_id, student_id, date)."""
    school = _create_school(db_session)
    teacher = _create_user(db_session, school_id=school.id, role=UserRole.TEACHER)
    student = _create_user(db_session, school_id=school.id, role=UserRole.STUDENT)

    year, cls, section_a = _create_academic_structure(
        db_session,
        school_id=school.id,
        section_name="A",
    )
    section_b = Section(
        school_id=school.id,
        academic_year_id=year.id,
        class_id=cls.id,
        name="B",
    )
    db_session.add(section_b)
    db_session.flush()

    day1 = date(2026, 8, 5)
    day2 = date(2026, 8, 6)
    sess_a1 = AttendanceSession(
        school_id=school.id,
        academic_year_id=year.id,
        section_id=section_a.id,
        attendance_date=day1,
        opened_by_id=teacher.id,
    )
    sess_b1 = AttendanceSession(
        school_id=school.id,
        academic_year_id=year.id,
        section_id=section_b.id,
        attendance_date=day1,
        opened_by_id=teacher.id,
    )
    sess_b2 = AttendanceSession(
        school_id=school.id,
        academic_year_id=year.id,
        section_id=section_b.id,
        attendance_date=day2,
        opened_by_id=teacher.id,
    )
    db_session.add_all([sess_a1, sess_b1, sess_b2])
    db_session.flush()

    # 1. Record pointing to sess_a1 with wrong section_id or wrong date must fail.
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                AttendanceRecord(
                    school_id=school.id,
                    session_id=sess_a1.id,
                    section_id=section_b.id,
                    student_id=student.id,
                    attendance_date=day1,
                    status=AttendanceStatus.PRESENT,
                    capture_mode=AttendanceCaptureMode.ROSTER,
                    consent_state=AttendanceConsentState.GRANTED,
                    marked_by_id=teacher.id,
                )
            )
            db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                AttendanceRecord(
                    school_id=school.id,
                    session_id=sess_a1.id,
                    section_id=section_a.id,
                    student_id=student.id,
                    attendance_date=day2,
                    status=AttendanceStatus.PRESENT,
                    capture_mode=AttendanceCaptureMode.ROSTER,
                    consent_state=AttendanceConsentState.GRANTED,
                    marked_by_id=teacher.id,
                )
            )
            db_session.flush()

    # 2. Valid mark in section A on day1.
    db_session.add(
        AttendanceRecord(
            school_id=school.id,
            session_id=sess_a1.id,
            section_id=section_a.id,
            student_id=student.id,
            attendance_date=day1,
            status=AttendanceStatus.PRESENT,
            capture_mode=AttendanceCaptureMode.CARD_SCAN,
            consent_state=AttendanceConsentState.GRANTED,
            marked_by_id=teacher.id,
        )
    )
    db_session.flush()

    # 3. Same student marked in section B on SAME day1 must fail uq_attendance_record_student_date.
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                AttendanceRecord(
                    school_id=school.id,
                    session_id=sess_b1.id,
                    section_id=section_b.id,
                    student_id=student.id,
                    attendance_date=day1,
                    status=AttendanceStatus.ABSENT,
                    capture_mode=AttendanceCaptureMode.ROSTER,
                    consent_state=AttendanceConsentState.GRANTED,
                    marked_by_id=teacher.id,
                )
            )
            db_session.flush()

    # 4. Same student in section B on day2 succeeds cleanly.
    db_session.add(
        AttendanceRecord(
            school_id=school.id,
            session_id=sess_b2.id,
            section_id=section_b.id,
            student_id=student.id,
            attendance_date=day2,
            status=AttendanceStatus.LATE,
            capture_mode=AttendanceCaptureMode.ROSTER,
            consent_state=AttendanceConsentState.CONSENT_PENDING,
            marked_by_id=teacher.id,
        )
    )
    db_session.flush()


def test_enrolment_overlap_exclusion_constraint_and_roll_uniqueness(db_session: Session) -> None:
    """PostgreSQL EXCLUDE USING gist and check constraints must prevent invalid enrolments."""
    school = _create_school(db_session)
    admin = _create_user(db_session, school_id=school.id, role=UserRole.SCHOOL_ADMIN)
    student1 = _create_user(db_session, school_id=school.id, role=UserRole.STUDENT)
    student2 = _create_user(db_session, school_id=school.id, role=UserRole.STUDENT)

    year1, cls, sec1a = _create_academic_structure(
        db_session,
        school_id=school.id,
        year_name="2026-2027",
        start_date=date(2026, 4, 1),
        end_date=date(2027, 3, 31),
        is_current=True,
        section_name="A",
    )
    sec1b = Section(
        school_id=school.id,
        academic_year_id=year1.id,
        class_id=cls.id,
        name="B",
    )
    year2 = AcademicYear(
        school_id=school.id,
        name="2027-2028",
        start_date=date(2027, 4, 1),
        end_date=date(2028, 3, 31),
        is_current=False,
    )
    db_session.add_all([sec1b, year2])
    db_session.flush()

    sec2a = Section(
        school_id=school.id,
        academic_year_id=year2.id,
        class_id=cls.id,
        name="A",
    )
    db_session.add(sec2a)
    db_session.flush()

    # Check date constraints: ACTIVE with end_date set or TRANSFERRED without end_date must fail.
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                StudentEnrolment(
                    school_id=school.id,
                    academic_year_id=year1.id,
                    section_id=sec1a.id,
                    student_id=student1.id,
                    status=EnrolmentStatus.ACTIVE,
                    start_date=date(2026, 4, 1),
                    end_date=date(2026, 9, 30),
                    enrolled_by_id=admin.id,
                )
            )
            db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                StudentEnrolment(
                    school_id=school.id,
                    academic_year_id=year1.id,
                    section_id=sec1a.id,
                    student_id=student1.id,
                    status=EnrolmentStatus.TRANSFERRED,
                    start_date=date(2026, 10, 1),
                    end_date=date(2026, 9, 30),
                    enrolled_by_id=admin.id,
                )
            )
            db_session.flush()

    # Create valid closed historical enrolment [2026-04-01, 2026-09-30].
    db_session.add(
        StudentEnrolment(
            school_id=school.id,
            academic_year_id=year1.id,
            section_id=sec1a.id,
            student_id=student1.id,
            roll_number=1,
            status=EnrolmentStatus.TRANSFERRED,
            start_date=date(2026, 4, 1),
            end_date=date(2026, 9, 30),
            enrolled_by_id=admin.id,
        )
    )
    db_session.flush()

    # Overlapping boundary day [2026-09-30, NULL) must fail ex_student_enrolments_no_overlap.
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                StudentEnrolment(
                    school_id=school.id,
                    academic_year_id=year1.id,
                    section_id=sec1b.id,
                    student_id=student1.id,
                    status=EnrolmentStatus.ACTIVE,
                    start_date=date(2026, 9, 30),
                    enrolled_by_id=admin.id,
                )
            )
            db_session.flush()

    # Seamless next-day transfer [2026-10-01, NULL) succeeds cleanly.
    db_session.add(
        StudentEnrolment(
            school_id=school.id,
            academic_year_id=year1.id,
            section_id=sec1b.id,
            student_id=student1.id,
            roll_number=1,
            status=EnrolmentStatus.ACTIVE,
            start_date=date(2026, 10, 1),
            enrolled_by_id=admin.id,
        )
    )
    db_session.flush()

    # Adding another TRANSFERRED past interval overlapping active [2026-10-01, NULL) must fail.
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                StudentEnrolment(
                    school_id=school.id,
                    academic_year_id=year1.id,
                    section_id=sec1a.id,
                    student_id=student1.id,
                    status=EnrolmentStatus.WITHDRAWN,
                    start_date=date(2026, 11, 1),
                    end_date=date(2026, 11, 5),
                    enrolled_by_id=admin.id,
                )
            )
            db_session.flush()

    # Reuse closed roll_number=1 in sec1a; duplicate active roll=1 in sec1b must fail.
    db_session.add(
        StudentEnrolment(
            school_id=school.id,
            academic_year_id=year1.id,
            section_id=sec1a.id,
            student_id=student2.id,
            roll_number=1,
            status=EnrolmentStatus.ACTIVE,
            start_date=date(2026, 10, 1),
            enrolled_by_id=admin.id,
        )
    )
    db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                StudentEnrolment(
                    school_id=school.id,
                    academic_year_id=year1.id,
                    section_id=sec1b.id,
                    student_id=student2.id,
                    roll_number=1,
                    status=EnrolmentStatus.ACTIVE,
                    start_date=date(2026, 4, 1),
                    enrolled_by_id=admin.id,
                )
            )
            db_session.flush()

    # Different academic_year_id allows student1 without overlap conflict.
    db_session.add(
        StudentEnrolment(
            school_id=school.id,
            academic_year_id=year2.id,
            section_id=sec2a.id,
            student_id=student1.id,
            status=EnrolmentStatus.ACTIVE,
            start_date=date(2027, 4, 1),
            enrolled_by_id=admin.id,
        )
    )
    db_session.flush()


def test_runtime_role_privileges_and_ownership_on_phase3_tables(
    db_session: Session,
    pg_migrator_engine: Engine,
) -> None:
    """Confirm btree_gist exists and schoolsync_app can DML Phase 3 tables without owning any."""
    table_names = (
        "academic_years",
        "classes",
        "sections",
        "student_enrolments",
        "teacher_section_assignments",
        "attendance_sessions",
        "attendance_records",
    )

    with pg_migrator_engine.connect() as mig_conn:
        ext_present = mig_conn.execute(
            text("SELECT 1 FROM pg_extension WHERE extname = 'btree_gist'")
        ).scalar_one_or_none()
        assert ext_present == 1

        owners = mig_conn.execute(
            text(
                "SELECT tablename, tableowner FROM pg_tables "
                "WHERE schemaname = 'public' AND tablename = ANY(:names)"
            ),
            {"names": list(table_names)},
        ).all()
        assert len(owners) == len(table_names)
        assert all(owner == "schoolsync_migrator" for _, owner in owners), owners

    # Verify runtime role holds SELECT/INSERT/UPDATE/DELETE cleanly across Phase 3 tables.
    school = _create_school(db_session)
    admin = _create_user(db_session, school_id=school.id, role=UserRole.SCHOOL_ADMIN)
    teacher = _create_user(db_session, school_id=school.id, role=UserRole.TEACHER)
    student = _create_user(db_session, school_id=school.id, role=UserRole.STUDENT)
    year, _, section = _create_academic_structure(db_session, school_id=school.id)

    enrolment = StudentEnrolment(
        school_id=school.id,
        academic_year_id=year.id,
        section_id=section.id,
        student_id=student.id,
        roll_number=10,
        status=EnrolmentStatus.ACTIVE,
        start_date=date(2026, 4, 1),
        enrolled_by_id=admin.id,
    )
    assign = TeacherSectionAssignment(
        school_id=school.id,
        section_id=section.id,
        teacher_id=teacher.id,
        assignment_role=TeacherAssignmentRole.CLASS_TEACHER,
        assigned_by_id=admin.id,
    )
    sess = AttendanceSession(
        school_id=school.id,
        academic_year_id=year.id,
        section_id=section.id,
        attendance_date=date(2026, 9, 1),
        status=AttendanceSessionStatus.OPEN,
        opened_by_id=teacher.id,
    )
    db_session.add_all([enrolment, assign, sess])
    db_session.flush()

    rec = AttendanceRecord(
        school_id=school.id,
        session_id=sess.id,
        section_id=section.id,
        student_id=student.id,
        attendance_date=date(2026, 9, 1),
        status=AttendanceStatus.PRESENT,
        capture_mode=AttendanceCaptureMode.ROSTER,
        consent_state=AttendanceConsentState.CONSENT_PENDING,
        marked_by_id=teacher.id,
    )
    db_session.add(rec)
    db_session.flush()

    # UPDATE + DELETE must succeed for schoolsync_app on operational tables.
    rec.status = AttendanceStatus.LATE
    enrolment.roll_number = 11
    db_session.flush()
    db_session.delete(rec)
    db_session.flush()
