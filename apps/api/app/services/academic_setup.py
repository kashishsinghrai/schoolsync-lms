"""Academic setup, timezone, teacher assignment, and PII-free roster services."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.academic import (
    AcademicYear,
    SchoolClass,
    Section,
    StudentEnrolment,
    TeacherSectionAssignment,
)
from app.models.attendance import AttendanceSession
from app.models.enums import (
    AttendanceConsentState,
    EnrolmentStatus,
    TeacherAssignmentRole,
    UserRole,
)
from app.models.school import School
from app.models.user import StudentProfile, User
from app.schemas.academic import (
    AcademicYearListResponse,
    AcademicYearResponse,
    AssignTeacherRequest,
    CreateAcademicYearRequest,
    CreateClassRequest,
    CreateSectionRequest,
    SchoolClassListResponse,
    SchoolClassResponse,
    SchoolTimezoneResponse,
    SectionListResponse,
    SectionResponse,
    TeacherAssignmentListResponse,
    TeacherAssignmentResponse,
    TeacherRosterStudentItem,
    TeacherSectionListResponse,
    TeacherSectionRosterResponse,
    TeacherSectionSummary,
    UpdateClassRequest,
    UpdateSchoolTimezoneRequest,
    UpdateSectionRequest,
)
from app.services.audit import record_audit_log
from app.services.consent import get_consent_flags_for_students

_INTEGRITY_CONSTRAINT_ERRORS: dict[str, tuple[str, str]] = {
    "uq_academic_years_school_name": (
        "ACADEMIC_YEAR_NAME_TAKEN",
        "An academic year with that name already exists in this school.",
    ),
    "uq_academic_years_one_current": (
        "CURRENT_ACADEMIC_YEAR_CONFLICT",
        "Another academic year is currently active for this school.",
    ),
    "uq_classes_school_name": (
        "CLASS_NAME_TAKEN",
        "A class with that name already exists in this school.",
    ),
    "uq_sections_unique_name": (
        "SECTION_NAME_TAKEN",
        "A section with that name already exists for this class and academic year.",
    ),
    "uq_student_enrolments_one_active_per_year": (
        "STUDENT_ALREADY_ENROLLED",
        "Student already has an active enrolment in this academic year.",
    ),
    "uq_student_enrolments_active_roll": (
        "ROLL_NUMBER_TAKEN",
        "Roll number is already assigned to another active student in this section.",
    ),
    "ex_student_enrolments_no_overlap": (
        "ENROLMENT_DATE_OVERLAP",
        "Enrolment date range overlaps an existing enrolment in this academic year.",
    ),
    "uq_teacher_section_active": (
        "TEACHER_ALREADY_ASSIGNED",
        "Teacher already has an active assignment for this section.",
    ),
}


def school_local_today(school: School) -> date:
    """Return today's calendar date evaluated in the school's configured IANA timezone."""
    return datetime.now(ZoneInfo(school.timezone)).date()


def compute_teacher_edit_deadline(attendance_date: date, timezone_name: str) -> datetime:
    """Return UTC deadline instant corresponding to (attendance_date + 1 day) 23:59:59+epsilon."""
    # Teacher edit window runs until midnight at the end of attendance_date + 1 day in tz.
    local_midnight = datetime.combine(
        attendance_date + timedelta(days=2),
        time.min,
        tzinfo=ZoneInfo(timezone_name),
    )
    return local_midnight.astimezone(UTC)


def map_academic_integrity_error(exc: IntegrityError) -> AppError:
    """Translate PostgreSQL unique/exclusion violations into deterministic 409 conflicts."""
    orig: Any = getattr(exc, "orig", None)
    diag = getattr(orig, "diag", None)
    constraint_name = getattr(diag, "constraint_name", None)
    sqlstate = getattr(orig, "sqlstate", None)

    if isinstance(constraint_name, str) and constraint_name in _INTEGRITY_CONSTRAINT_ERRORS:
        code, message = _INTEGRITY_CONSTRAINT_ERRORS[constraint_name]
        return AppError(409, code, message)

    if sqlstate in {"23505", "23P01"}:
        return AppError(
            409,
            "RESOURCE_CONFLICT",
            "Request conflicts with a concurrent update or uniqueness rule.",
        )
    return AppError(
        409,
        "CONSTRAINT_VIOLATION",
        "Operation violates academic integrity constraints.",
    )


def _require_school_id(user: User) -> uuid.UUID:
    """Extract non-null tenant school_id from an authenticated school-scoped user."""
    if user.school_id is None:
        raise RuntimeError("School-scoped user must have a non-null school_id.")
    return user.school_id


def _to_year_response(row: AcademicYear) -> AcademicYearResponse:
    return AcademicYearResponse(
        id=row.id,
        school_id=row.school_id,
        name=row.name,
        start_date=row.start_date,
        end_date=row.end_date,
        is_current=row.is_current,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _to_class_response(row: SchoolClass) -> SchoolClassResponse:
    return SchoolClassResponse(
        id=row.id,
        school_id=row.school_id,
        name=row.name,
        grade_level=row.grade_level,
        is_active=row.is_active,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _to_section_response(
    section: Section,
    academic_year: AcademicYear,
    school_class: SchoolClass,
    *,
    class_teacher_names: list[str] | None = None,
    active_student_count: int = 0,
) -> SectionResponse:
    return SectionResponse(
        id=section.id,
        school_id=section.school_id,
        academic_year_id=section.academic_year_id,
        academic_year_name=academic_year.name,
        class_id=section.class_id,
        class_name=school_class.name,
        grade_level=school_class.grade_level,
        name=section.name,
        room_label=section.room_label,
        capacity=section.capacity,
        is_active=section.is_active,
        class_teacher_names=class_teacher_names or [],
        active_student_count=active_student_count,
        created_at=section.created_at,
        updated_at=section.updated_at,
    )


def _hydrate_section_summaries(
    db: Session,
    *,
    school_id: uuid.UUID,
    section_ids: list[uuid.UUID],
) -> tuple[dict[uuid.UUID, list[str]], dict[uuid.UUID, int]]:
    """Fetch active class teacher names and active student counts in two batched queries."""
    if not section_ids:
        return {}, {}

    teacher_rows = db.execute(
        select(TeacherSectionAssignment.section_id, User.full_name)
        .join(
            User,
            (User.school_id == TeacherSectionAssignment.school_id)
            & (User.id == TeacherSectionAssignment.teacher_id),
        )
        .where(
            TeacherSectionAssignment.school_id == school_id,
            TeacherSectionAssignment.section_id.in_(section_ids),
            TeacherSectionAssignment.is_active.is_(True),
            TeacherSectionAssignment.assignment_role == TeacherAssignmentRole.CLASS_TEACHER,
        )
        .order_by(
            TeacherSectionAssignment.assigned_at.asc(),
            TeacherSectionAssignment.id.asc(),
        )
    ).all()
    teachers_by_section: dict[uuid.UUID, list[str]] = {}
    for sec_id, full_name in teacher_rows:
        teachers_by_section.setdefault(sec_id, []).append(full_name)

    enrolment_rows = db.execute(
        select(StudentEnrolment.section_id, func.count(StudentEnrolment.id))
        .where(
            StudentEnrolment.school_id == school_id,
            StudentEnrolment.section_id.in_(section_ids),
            StudentEnrolment.status == EnrolmentStatus.ACTIVE,
        )
        .group_by(StudentEnrolment.section_id)
    ).all()
    counts_by_section = {sec_id: int(cnt) for sec_id, cnt in enrolment_rows}
    return teachers_by_section, counts_by_section


def _to_teacher_assignment_response(
    assignment: TeacherSectionAssignment,
    teacher: User,
) -> TeacherAssignmentResponse:
    return TeacherAssignmentResponse(
        id=assignment.id,
        school_id=assignment.school_id,
        section_id=assignment.section_id,
        teacher_id=assignment.teacher_id,
        teacher_full_name=teacher.full_name,
        teacher_email=teacher.email,
        assignment_role=assignment.assignment_role,
        is_active=assignment.is_active,
        assigned_by_id=assignment.assigned_by_id,
        assigned_at=assignment.assigned_at,
        unassigned_at=assignment.unassigned_at,
        created_at=assignment.created_at,
        updated_at=assignment.updated_at,
    )


def get_school_timezone(db: Session, *, school_admin: User) -> SchoolTimezoneResponse:
    """Return the caller school's configured IANA timezone."""
    school_id = _require_school_id(school_admin)
    school = db.get(School, school_id)
    if school is None:
        raise AppError(404, "SCHOOL_NOT_FOUND", "School not found.")
    return SchoolTimezoneResponse(school_id=school.id, timezone=school.timezone)


def update_school_timezone(
    db: Session,
    *,
    school_admin: User,
    payload: UpdateSchoolTimezoneRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> SchoolTimezoneResponse:
    """Update the school's validated IANA timezone and record an audit entry."""
    school_id = _require_school_id(school_admin)
    school = db.execute(
        select(School).where(School.id == school_id).with_for_update()
    ).scalar_one_or_none()
    if school is None:
        raise AppError(404, "SCHOOL_NOT_FOUND", "School not found.")

    previous_tz = school.timezone
    previous_floor = school.teacher_cutoff_floor_date
    if previous_tz != payload.timezone:
        now_utc = datetime.now(UTC)
        old_local_today = now_utc.astimezone(ZoneInfo(previous_tz)).date()
        # Any date whose teacher cutoff already elapsed under previous_tz stays permanently
        # closed even if switching to a westward timezone shifts local today backward.
        elapsed_floor = old_local_today - timedelta(days=2)
        school.teacher_cutoff_floor_date = (
            elapsed_floor if previous_floor is None else max(previous_floor, elapsed_floor)
        )

        # Lock existing attendance sessions in ID order and clamp frozen deadlines downward
        # (never extend an existing session's deadline on a timezone change).
        existing_sessions = list(
            db.execute(
                select(AttendanceSession)
                .where(AttendanceSession.school_id == school.id)
                .order_by(AttendanceSession.id.asc())
                .with_for_update()
            ).scalars()
        )
        for sess in existing_sessions:
            prior_deadline = sess.teacher_edit_deadline_at or compute_teacher_edit_deadline(
                sess.attendance_date,
                previous_tz,
            )
            new_deadline = compute_teacher_edit_deadline(
                sess.attendance_date,
                payload.timezone,
            )
            sess.teacher_edit_deadline_at = min(prior_deadline, new_deadline)

    school.timezone = payload.timezone
    record_audit_log(
        db,
        action="SCHOOL_TIMEZONE_UPDATED",
        entity_type="school",
        entity_id=school.id,
        school_id=school.id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state={
            "timezone": previous_tz,
            "teacher_cutoff_floor_date": (
                previous_floor.isoformat() if previous_floor is not None else None
            ),
        },
        after_state={
            "timezone": school.timezone,
            "teacher_cutoff_floor_date": (
                school.teacher_cutoff_floor_date.isoformat()
                if school.teacher_cutoff_floor_date is not None
                else None
            ),
        },
    )
    db.commit()
    return SchoolTimezoneResponse(school_id=school.id, timezone=school.timezone)


def create_academic_year(
    db: Session,
    *,
    school_admin: User,
    payload: CreateAcademicYearRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> AcademicYearResponse:
    """Create a tenant-scoped academic year, serializing active-year checks via School lock."""
    school_id = _require_school_id(school_admin)
    # Lock School first so concurrent is_current=True creations cannot race onto the partial
    # unique index before one cleanly rejects with 409.
    db.execute(select(School).where(School.id == school_id).with_for_update()).scalar_one()

    if payload.is_current:
        existing_current = db.execute(
            select(AcademicYear.id).where(
                AcademicYear.school_id == school_id,
                AcademicYear.is_current.is_(True),
            )
        ).scalar_one_or_none()
        if existing_current is not None:
            raise AppError(
                409,
                "CURRENT_ACADEMIC_YEAR_CONFLICT",
                "An active current academic year already exists; use set-current to switch.",
            )

    year = AcademicYear(
        school_id=school_id,
        name=payload.name,
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_current=payload.is_current,
    )
    db.add(year)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise map_academic_integrity_error(exc) from exc

    record_audit_log(
        db,
        action="ACADEMIC_YEAR_CREATED",
        entity_type="academic_year",
        entity_id=year.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "name": year.name,
            "start_date": year.start_date.isoformat(),
            "end_date": year.end_date.isoformat(),
            "is_current": year.is_current,
        },
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise map_academic_integrity_error(exc) from exc
    db.refresh(year)
    return _to_year_response(year)


def list_academic_years(
    db: Session,
    *,
    school_admin: User,
    is_current: bool | None,
    limit: int,
    offset: int,
) -> AcademicYearListResponse:
    """List academic years for caller's school with pagination."""
    school_id = _require_school_id(school_admin)
    stmt = select(AcademicYear).where(AcademicYear.school_id == school_id)
    if is_current is not None:
        stmt = stmt.where(AcademicYear.is_current.is_(is_current))

    total = int(db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one())
    rows = list(
        db.execute(
            stmt.order_by(
                AcademicYear.start_date.desc(),
                AcademicYear.created_at.desc(),
                AcademicYear.id.desc(),
            )
            .limit(limit)
            .offset(offset)
        ).scalars()
    )
    return AcademicYearListResponse(
        items=[_to_year_response(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def set_current_academic_year(
    db: Session,
    *,
    school_admin: User,
    year_id: uuid.UUID,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> AcademicYearResponse:
    """Switch the school's single current academic year atomically under row locks."""
    school_id = _require_school_id(school_admin)
    # Lock School then all school AcademicYears in ID order to guarantee deadlock-free switching.
    db.execute(select(School).where(School.id == school_id).with_for_update()).scalar_one()
    years = list(
        db.execute(
            select(AcademicYear)
            .where(AcademicYear.school_id == school_id)
            .order_by(AcademicYear.id.asc())
            .with_for_update()
        ).scalars()
    )

    target = next((item for item in years if item.id == year_id), None)
    if target is None:
        raise AppError(404, "ACADEMIC_YEAR_NOT_FOUND", "Academic year not found.")
    if target.is_current:
        raise AppError(
            409,
            "ACADEMIC_YEAR_ALREADY_CURRENT",
            "Academic year is already marked as current.",
        )

    previous_current = next((item for item in years if item.is_current), None)
    previous_id = str(previous_current.id) if previous_current is not None else None
    if previous_current is not None:
        previous_current.is_current = False
        # Flush deactivation before setting target.is_current=True so partial unique index passes.
        db.flush()

    target.is_current = True
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise map_academic_integrity_error(exc) from exc

    record_audit_log(
        db,
        action="ACADEMIC_YEAR_SET_CURRENT",
        entity_type="academic_year",
        entity_id=target.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state={
            "previous_current_year_id": previous_id,
            "target_was_current": False,
        },
        after_state={
            "current_year_id": str(target.id),
            "name": target.name,
            "is_current": True,
        },
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise map_academic_integrity_error(exc) from exc
    db.refresh(target)
    return _to_year_response(target)


def create_school_class(
    db: Session,
    *,
    school_admin: User,
    payload: CreateClassRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> SchoolClassResponse:
    """Create a K-12 class inside caller's school and audit it."""
    school_id = _require_school_id(school_admin)
    school_class = SchoolClass(
        school_id=school_id,
        name=payload.name,
        grade_level=payload.grade_level,
        is_active=True,
    )
    db.add(school_class)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise map_academic_integrity_error(exc) from exc

    record_audit_log(
        db,
        action="CLASS_CREATED",
        entity_type="class",
        entity_id=school_class.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "name": school_class.name,
            "grade_level": school_class.grade_level,
            "is_active": school_class.is_active,
        },
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise map_academic_integrity_error(exc) from exc
    db.refresh(school_class)
    return _to_class_response(school_class)


def list_school_classes(
    db: Session,
    *,
    school_admin: User,
    is_active: bool | None,
    grade_level: int | None,
    limit: int,
    offset: int,
) -> SchoolClassListResponse:
    """List school classes with pagination and optional status/grade filters."""
    school_id = _require_school_id(school_admin)
    stmt = select(SchoolClass).where(SchoolClass.school_id == school_id)
    if is_active is not None:
        stmt = stmt.where(SchoolClass.is_active.is_(is_active))
    if grade_level is not None:
        stmt = stmt.where(SchoolClass.grade_level == grade_level)

    total = int(db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one())
    rows = list(
        db.execute(
            stmt.order_by(
                SchoolClass.grade_level.asc(),
                SchoolClass.name.asc(),
                SchoolClass.id.asc(),
            )
            .limit(limit)
            .offset(offset)
        ).scalars()
    )
    return SchoolClassListResponse(
        items=[_to_class_response(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def update_school_class(
    db: Session,
    *,
    school_admin: User,
    class_id: uuid.UUID,
    payload: UpdateClassRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> SchoolClassResponse:
    """Update class metadata or active status inside caller's school with audit trail."""
    school_id = _require_school_id(school_admin)
    school_class = db.execute(
        select(SchoolClass)
        .where(SchoolClass.id == class_id, SchoolClass.school_id == school_id)
        .with_for_update()
    ).scalar_one_or_none()
    if school_class is None:
        raise AppError(404, "CLASS_NOT_FOUND", "Class not found.")

    before_state = {
        "name": school_class.name,
        "grade_level": school_class.grade_level,
        "is_active": school_class.is_active,
    }
    if "name" in payload.model_fields_set and payload.name is not None:
        school_class.name = payload.name
    if "grade_level" in payload.model_fields_set and payload.grade_level is not None:
        school_class.grade_level = payload.grade_level
    if "is_active" in payload.model_fields_set and payload.is_active is not None:
        school_class.is_active = payload.is_active

    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise map_academic_integrity_error(exc) from exc

    record_audit_log(
        db,
        action="CLASS_UPDATED",
        entity_type="class",
        entity_id=school_class.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state=before_state,
        after_state={
            "name": school_class.name,
            "grade_level": school_class.grade_level,
            "is_active": school_class.is_active,
        },
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise map_academic_integrity_error(exc) from exc
    db.refresh(school_class)
    return _to_class_response(school_class)


def create_section(
    db: Session,
    *,
    school_admin: User,
    payload: CreateSectionRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> SectionResponse:
    """Create a section bound to a same-school academic year and active class."""
    school_id = _require_school_id(school_admin)
    # Lock target parent rows in hierarchy order so same-school references cannot disappear.
    academic_year = db.execute(
        select(AcademicYear)
        .where(
            AcademicYear.id == payload.academic_year_id,
            AcademicYear.school_id == school_id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if academic_year is None:
        raise AppError(404, "ACADEMIC_YEAR_NOT_FOUND", "Academic year not found.")

    school_class = db.execute(
        select(SchoolClass)
        .where(
            SchoolClass.id == payload.class_id,
            SchoolClass.school_id == school_id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if school_class is None:
        raise AppError(404, "CLASS_NOT_FOUND", "Class not found.")
    if not school_class.is_active:
        raise AppError(400, "CLASS_INACTIVE", "Cannot create a section under an inactive class.")

    section = Section(
        school_id=school_id,
        academic_year_id=academic_year.id,
        class_id=school_class.id,
        name=payload.name,
        room_label=payload.room_label,
        capacity=payload.capacity,
        is_active=True,
    )
    db.add(section)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise map_academic_integrity_error(exc) from exc

    record_audit_log(
        db,
        action="SECTION_CREATED",
        entity_type="section",
        entity_id=section.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "academic_year_id": str(academic_year.id),
            "class_id": str(school_class.id),
            "name": section.name,
            "room_label": section.room_label,
            "capacity": section.capacity,
            "is_active": section.is_active,
        },
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise map_academic_integrity_error(exc) from exc
    db.refresh(section)
    teachers_by_section, counts_by_section = _hydrate_section_summaries(
        db,
        school_id=school_id,
        section_ids=[section.id],
    )
    return _to_section_response(
        section,
        academic_year,
        school_class,
        class_teacher_names=teachers_by_section.get(section.id, []),
        active_student_count=counts_by_section.get(section.id, 0),
    )


def list_sections(
    db: Session,
    *,
    school_admin: User,
    academic_year_id: uuid.UUID | None,
    class_id: uuid.UUID | None,
    is_active: bool | None,
    limit: int,
    offset: int,
) -> SectionListResponse:
    """List school sections with pagination and optional year/class/active filters."""
    school_id = _require_school_id(school_admin)
    stmt = (
        select(Section, AcademicYear, SchoolClass)
        .join(
            AcademicYear,
            (AcademicYear.school_id == Section.school_id)
            & (AcademicYear.id == Section.academic_year_id),
        )
        .join(
            SchoolClass,
            (SchoolClass.school_id == Section.school_id)
            & (SchoolClass.id == Section.class_id),
        )
        .where(Section.school_id == school_id)
    )
    if academic_year_id is not None:
        stmt = stmt.where(Section.academic_year_id == academic_year_id)
    if class_id is not None:
        stmt = stmt.where(Section.class_id == class_id)
    if is_active is not None:
        stmt = stmt.where(Section.is_active.is_(is_active))

    total = int(db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one())
    rows = db.execute(
        stmt.order_by(
            AcademicYear.start_date.desc(),
            SchoolClass.grade_level.asc(),
            Section.name.asc(),
            Section.id.asc(),
        )
        .limit(limit)
        .offset(offset)
    ).all()
    section_ids = [sec.id for sec, _, _ in rows]
    teachers_by_section, counts_by_section = _hydrate_section_summaries(
        db,
        school_id=school_id,
        section_ids=section_ids,
    )
    return SectionListResponse(
        items=[
            _to_section_response(
                sec,
                yr,
                cls,
                class_teacher_names=teachers_by_section.get(sec.id, []),
                active_student_count=counts_by_section.get(sec.id, 0),
            )
            for sec, yr, cls in rows
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


def update_section(
    db: Session,
    *,
    school_admin: User,
    section_id: uuid.UUID,
    payload: UpdateSectionRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> SectionResponse:
    """Update mutable section attributes in caller's school and audit before/after state."""
    school_id = _require_school_id(school_admin)
    section = db.execute(
        select(Section)
        .where(Section.id == section_id, Section.school_id == school_id)
        .with_for_update()
    ).scalar_one_or_none()
    if section is None:
        raise AppError(404, "SECTION_NOT_FOUND", "Section not found.")

    academic_year = db.execute(
        select(AcademicYear).where(
            AcademicYear.id == section.academic_year_id,
            AcademicYear.school_id == school_id,
        )
    ).scalar_one()
    school_class = db.execute(
        select(SchoolClass).where(
            SchoolClass.id == section.class_id,
            SchoolClass.school_id == school_id,
        )
    ).scalar_one()

    before_state = {
        "name": section.name,
        "room_label": section.room_label,
        "capacity": section.capacity,
        "is_active": section.is_active,
    }
    if "name" in payload.model_fields_set and payload.name is not None:
        section.name = payload.name
    if "room_label" in payload.model_fields_set:
        section.room_label = payload.room_label
    if "capacity" in payload.model_fields_set:
        section.capacity = payload.capacity
    if "is_active" in payload.model_fields_set and payload.is_active is not None:
        section.is_active = payload.is_active

    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise map_academic_integrity_error(exc) from exc

    record_audit_log(
        db,
        action="SECTION_UPDATED",
        entity_type="section",
        entity_id=section.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state=before_state,
        after_state={
            "name": section.name,
            "room_label": section.room_label,
            "capacity": section.capacity,
            "is_active": section.is_active,
        },
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise map_academic_integrity_error(exc) from exc
    db.refresh(section)
    teachers_by_section, counts_by_section = _hydrate_section_summaries(
        db,
        school_id=school_id,
        section_ids=[section.id],
    )
    return _to_section_response(
        section,
        academic_year,
        school_class,
        class_teacher_names=teachers_by_section.get(section.id, []),
        active_student_count=counts_by_section.get(section.id, 0),
    )


def assign_teacher_to_section(
    db: Session,
    *,
    school_admin: User,
    section_id: uuid.UUID,
    payload: AssignTeacherRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> TeacherAssignmentResponse:
    """Assign an active, activated TEACHER in the same school to a section."""
    school_id = _require_school_id(school_admin)
    section = db.execute(
        select(Section)
        .where(Section.id == section_id, Section.school_id == school_id)
        .with_for_update()
    ).scalar_one_or_none()
    if section is None:
        raise AppError(404, "SECTION_NOT_FOUND", "Section not found.")
    if not section.is_active:
        raise AppError(400, "SECTION_INACTIVE", "Cannot assign a teacher to an inactive section.")

    teacher = db.execute(
        select(User)
        .where(User.id == payload.teacher_id, User.school_id == school_id)
        .with_for_update()
    ).scalar_one_or_none()
    if teacher is None:
        raise AppError(404, "TEACHER_NOT_FOUND", "Teacher not found.")
    if teacher.role != UserRole.TEACHER:
        raise AppError(400, "INVALID_USER_ROLE", "Target user is not a teacher.")
    if not teacher.is_active or teacher.activated_at is None:
        raise AppError(
            400,
            "TEACHER_INACTIVE_OR_UNACTIVATED",
            "Teacher must be active and activated before section assignment.",
        )

    existing_active = db.execute(
        select(TeacherSectionAssignment).where(
            TeacherSectionAssignment.school_id == school_id,
            TeacherSectionAssignment.section_id == section.id,
            TeacherSectionAssignment.teacher_id == teacher.id,
            TeacherSectionAssignment.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if existing_active is not None:
        raise AppError(
            409,
            "TEACHER_ALREADY_ASSIGNED",
            "Teacher is already actively assigned to this section.",
        )

    now = datetime.now(UTC)
    assignment = TeacherSectionAssignment(
        school_id=school_id,
        section_id=section.id,
        teacher_id=teacher.id,
        assignment_role=payload.assignment_role,
        is_active=True,
        assigned_by_id=school_admin.id,
        assigned_at=now,
        unassigned_at=None,
    )
    db.add(assignment)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise map_academic_integrity_error(exc) from exc

    record_audit_log(
        db,
        action="TEACHER_SECTION_ASSIGNED",
        entity_type="teacher_section_assignment",
        entity_id=assignment.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "section_id": str(section.id),
            "teacher_id": str(teacher.id),
            "assignment_role": assignment.assignment_role.value,
            "is_active": True,
        },
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise map_academic_integrity_error(exc) from exc
    db.refresh(assignment)
    return _to_teacher_assignment_response(assignment, teacher)


def list_section_teachers(
    db: Session,
    *,
    school_admin: User,
    section_id: uuid.UUID,
    is_active: bool | None,
    limit: int,
    offset: int,
) -> TeacherAssignmentListResponse:
    """List teacher assignments for a school section with pagination."""
    school_id = _require_school_id(school_admin)
    section = db.execute(
        select(Section.id).where(Section.id == section_id, Section.school_id == school_id)
    ).scalar_one_or_none()
    if section is None:
        raise AppError(404, "SECTION_NOT_FOUND", "Section not found.")

    stmt = (
        select(TeacherSectionAssignment, User)
        .join(
            User,
            (User.school_id == TeacherSectionAssignment.school_id)
            & (User.id == TeacherSectionAssignment.teacher_id),
        )
        .where(
            TeacherSectionAssignment.school_id == school_id,
            TeacherSectionAssignment.section_id == section_id,
        )
    )
    if is_active is not None:
        stmt = stmt.where(TeacherSectionAssignment.is_active.is_(is_active))

    total = int(db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one())
    rows = db.execute(
        stmt.order_by(
            TeacherSectionAssignment.is_active.desc(),
            TeacherSectionAssignment.assigned_at.desc(),
            TeacherSectionAssignment.id.desc(),
        )
        .limit(limit)
        .offset(offset)
    ).all()
    return TeacherAssignmentListResponse(
        section_id=section_id,
        items=[_to_teacher_assignment_response(assign, usr) for assign, usr in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def unassign_teacher_from_section(
    db: Session,
    *,
    school_admin: User,
    section_id: uuid.UUID,
    teacher_id: uuid.UUID,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> TeacherAssignmentResponse:
    """Deactivate a teacher's active section assignment and audit the revocation."""
    school_id = _require_school_id(school_admin)
    section = db.execute(
        select(Section)
        .where(Section.id == section_id, Section.school_id == school_id)
        .with_for_update()
    ).scalar_one_or_none()
    if section is None:
        raise AppError(404, "SECTION_NOT_FOUND", "Section not found.")

    teacher = db.execute(
        select(User)
        .where(
            User.id == teacher_id,
            User.school_id == school_id,
            User.role == UserRole.TEACHER,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if teacher is None:
        raise AppError(404, "TEACHER_NOT_FOUND", "Teacher not found.")

    active_assignment = db.execute(
        select(TeacherSectionAssignment)
        .where(
            TeacherSectionAssignment.school_id == school_id,
            TeacherSectionAssignment.section_id == section.id,
            TeacherSectionAssignment.teacher_id == teacher.id,
            TeacherSectionAssignment.is_active.is_(True),
        )
        .with_for_update()
    ).scalar_one_or_none()
    if active_assignment is None:
        any_prior = db.execute(
            select(TeacherSectionAssignment.id).where(
                TeacherSectionAssignment.school_id == school_id,
                TeacherSectionAssignment.section_id == section.id,
                TeacherSectionAssignment.teacher_id == teacher.id,
            )
        ).first()
        if any_prior is None:
            raise AppError(
                404,
                "TEACHER_ASSIGNMENT_NOT_FOUND",
                "Teacher assignment was not found for this section.",
            )
        raise AppError(
            409,
            "TEACHER_ASSIGNMENT_ALREADY_INACTIVE",
            "Teacher is already unassigned from this section.",
        )

    now = datetime.now(UTC)
    active_assignment.is_active = False
    active_assignment.unassigned_at = now

    record_audit_log(
        db,
        action="TEACHER_SECTION_UNASSIGNED",
        entity_type="teacher_section_assignment",
        entity_id=active_assignment.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state={
            "section_id": str(section.id),
            "teacher_id": str(teacher.id),
            "is_active": True,
        },
        after_state={
            "section_id": str(section.id),
            "teacher_id": str(teacher.id),
            "is_active": False,
        },
    )
    db.commit()
    db.refresh(active_assignment)
    return _to_teacher_assignment_response(active_assignment, teacher)


def list_teacher_sections(
    db: Session,
    *,
    teacher: User,
    academic_year_id: uuid.UUID | None,
    limit: int,
    offset: int,
) -> TeacherSectionListResponse:
    """List sections actively assigned to the authenticated TEACHER with pagination."""
    school_id = _require_school_id(teacher)
    stmt = (
        select(TeacherSectionAssignment, Section, AcademicYear, SchoolClass)
        .join(
            Section,
            (Section.school_id == TeacherSectionAssignment.school_id)
            & (Section.id == TeacherSectionAssignment.section_id),
        )
        .join(
            AcademicYear,
            (AcademicYear.school_id == Section.school_id)
            & (AcademicYear.id == Section.academic_year_id),
        )
        .join(
            SchoolClass,
            (SchoolClass.school_id == Section.school_id)
            & (SchoolClass.id == Section.class_id),
        )
        .where(
            TeacherSectionAssignment.school_id == school_id,
            TeacherSectionAssignment.teacher_id == teacher.id,
            TeacherSectionAssignment.is_active.is_(True),
        )
    )
    if academic_year_id is not None:
        stmt = stmt.where(Section.academic_year_id == academic_year_id)

    total = int(db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one())
    rows = db.execute(
        stmt.order_by(
            AcademicYear.start_date.desc(),
            SchoolClass.grade_level.asc(),
            Section.name.asc(),
            Section.id.asc(),
        )
        .limit(limit)
        .offset(offset)
    ).all()
    return TeacherSectionListResponse(
        items=[
            TeacherSectionSummary(
                section_id=sec.id,
                school_id=sec.school_id,
                academic_year_id=yr.id,
                academic_year_name=yr.name,
                academic_year_start_date=yr.start_date,
                academic_year_end_date=yr.end_date,
                academic_year_is_current=yr.is_current,
                class_id=cls.id,
                class_name=cls.name,
                grade_level=cls.grade_level,
                section_name=sec.name,
                room_label=sec.room_label,
                capacity=sec.capacity,
                section_is_active=sec.is_active,
                assignment_role=assign.assignment_role,
                assigned_at=assign.assigned_at,
            )
            for assign, sec, yr, cls in rows
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


def get_teacher_section_roster(
    db: Session,
    *,
    teacher: User,
    section_id: uuid.UUID,
    attendance_date: date | None,
    limit: int,
    offset: int,
) -> TeacherSectionRosterResponse:
    """Return date-effective student roster for an assigned teacher without student contact PII."""
    school_id = _require_school_id(teacher)

    # Check tenant membership first so cross-school IDs always yield 404 rather than 403.
    section_row = db.execute(
        select(Section, AcademicYear, SchoolClass, School)
        .join(
            AcademicYear,
            (AcademicYear.school_id == Section.school_id)
            & (AcademicYear.id == Section.academic_year_id),
        )
        .join(
            SchoolClass,
            (SchoolClass.school_id == Section.school_id)
            & (SchoolClass.id == Section.class_id),
        )
        .join(School, School.id == Section.school_id)
        .where(Section.id == section_id, Section.school_id == school_id)
    ).one_or_none()
    if section_row is None:
        raise AppError(404, "SECTION_NOT_FOUND", "Section not found.")

    section, academic_year, school_class, school = section_row

    active_assignment = db.execute(
        select(TeacherSectionAssignment.id).where(
            TeacherSectionAssignment.school_id == school_id,
            TeacherSectionAssignment.section_id == section.id,
            TeacherSectionAssignment.teacher_id == teacher.id,
            TeacherSectionAssignment.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if active_assignment is None:
        raise AppError(
            403,
            "TEACHER_NOT_ASSIGNED_TO_SECTION",
            "You are not actively assigned to this section.",
        )

    effective_date = attendance_date or school_local_today(school)
    if attendance_date is not None and not (
        academic_year.start_date <= effective_date <= academic_year.end_date
    ):
        raise AppError(
            400,
            "DATE_OUTSIDE_ACADEMIC_YEAR",
            "Requested attendance_date falls outside the section's academic year.",
        )

    # Historical and active rosters resolve membership from [start_date, end_date] on
    # effective_date rather than status = ACTIVE so past transfers appear on prior dates.
    stmt = (
        select(StudentEnrolment, User, StudentProfile)
        .join(
            User,
            (User.school_id == StudentEnrolment.school_id)
            & (User.id == StudentEnrolment.student_id),
        )
        .join(
            StudentProfile,
            (StudentProfile.school_id == User.school_id)
            & (StudentProfile.user_id == User.id),
        )
        .where(
            StudentEnrolment.school_id == school_id,
            StudentEnrolment.section_id == section.id,
            StudentEnrolment.start_date <= effective_date,
            (
                StudentEnrolment.end_date.is_(None)
                | (StudentEnrolment.end_date >= effective_date)
            ),
        )
    )
    total = int(db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one())
    rows = db.execute(
        stmt.order_by(
            StudentEnrolment.roll_number.asc().nulls_last(),
            User.full_name.asc(),
            StudentEnrolment.id.asc(),
        )
        .limit(limit)
        .offset(offset)
    ).all()

    student_ids = [student.id for _, student, _ in rows]
    consent_flags = get_consent_flags_for_students(
        db,
        school_id=school_id,
        student_ids=student_ids,
    )

    items = []
    for enrolment, student, profile in rows:
        dp_granted, card_granted = consent_flags.get(student.id, (False, False))
        # Explicitly exclude User.email and User.phone from teacher-facing roster payloads.
        items.append(
            TeacherRosterStudentItem(
                student_id=student.id,
                enrolment_id=enrolment.id,
                full_name=student.full_name,
                admission_number=profile.admission_number,
                student_card_code=profile.student_card_code,
                roll_number=enrolment.roll_number,
                enrolment_status=enrolment.status,
                start_date=enrolment.start_date,
                end_date=enrolment.end_date,
                activated=student.activated_at is not None,
                consent_state=(
                    AttendanceConsentState.GRANTED
                    if dp_granted
                    else AttendanceConsentState.CONSENT_PENDING
                ),
                attendance_card_granted=card_granted,
            )
        )

    return TeacherSectionRosterResponse(
        section_id=section.id,
        section_name=section.name,
        class_id=school_class.id,
        class_name=school_class.name,
        grade_level=school_class.grade_level,
        academic_year_id=academic_year.id,
        academic_year_name=academic_year.name,
        effective_date=effective_date,
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )
