"""Daily section attendance marking, card scans, corrections, locks, and daily reports."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import case, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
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
from app.models.attendance import AttendanceRecord, AttendanceSession
from app.models.enums import (
    AttendanceCaptureMode,
    AttendanceConsentState,
    AttendanceSessionStatus,
    AttendanceStatus,
    ConsentType,
    LinkStatus,
    UserRole,
)
from app.models.school import School
from app.models.user import ParentStudent, StudentProfile, User
from app.schemas.attendance import (
    AttendanceEntryItem,
    AttendanceRecordResponse,
    AttendanceSessionActionResponse,
    AttendanceSummaryCounts,
    CardScanRequest,
    CorrectAttendanceRequest,
    DailyAttendanceReportResponse,
    DailyReportSectionItem,
    ParentChildAttendanceResponse,
    PersonalAttendanceEntryItem,
    PersonalAttendanceSummary,
    RosterSaveRequest,
    SectionAttendanceResponse,
    StudentSelfAttendanceResponse,
)
from app.services.academic_setup import (
    compute_teacher_edit_deadline,
    school_local_today,
)
from app.services.audit import record_audit_log
from app.services.consent import (
    assert_student_consent,
    get_consent_flags_for_students,
    get_consent_summary,
    has_valid_consent,
)

# Cap parent/student history lookups to one school term (~3 months) so unbounded
# historical queries cannot force oversized full-range scans or summaries.
MAX_ATTENDANCE_VIEW_RANGE_DAYS = 93

_ATTENDANCE_CONSTRAINTS: dict[str, tuple[str, str]] = {
    "uq_attendance_session_section_date": (
        "ATTENDANCE_SESSION_CONFLICT",
        "Concurrent modification to the daily section session; retry cleanly.",
    ),
    "uq_attendance_record_student_date": (
        "ATTENDANCE_CONFLICT",
        "Student already has an attendance record for this date.",
    ),
    "uq_attendance_record_session_student": (
        "ATTENDANCE_CONFLICT",
        "Student already has a conflicting attendance record in this session.",
    ),
    "fk_attendance_records_session_match": (
        "ATTENDANCE_SESSION_CONFLICT",
        "Attendance record does not match the locked session.",
    ),
}


def _require_school_id(user: User) -> uuid.UUID:
    """Extract non-null tenant school_id from an authenticated school user."""
    if user.school_id is None:
        raise RuntimeError("School-scoped user must have a non-null school_id.")
    return user.school_id


def _map_attendance_integrity_error(exc: IntegrityError) -> AppError:
    """Translate PostgreSQL constraint races on attendance tables into deterministic 409s."""
    orig: Any = getattr(exc, "orig", None)
    diag = getattr(orig, "diag", None)
    constraint_name = getattr(diag, "constraint_name", None)
    sqlstate = getattr(orig, "sqlstate", None)

    if isinstance(constraint_name, str) and constraint_name in _ATTENDANCE_CONSTRAINTS:
        code, message = _ATTENDANCE_CONSTRAINTS[constraint_name]
        return AppError(409, code, message)

    if sqlstate in {"23505", "23503", "23P01"}:
        return AppError(
            409,
            "ATTENDANCE_CONFLICT",
            "Attendance save conflicted with a concurrent update.",
        )
    return AppError(
        409,
        "CONSTRAINT_VIOLATION",
        "Operation violates attendance integrity constraints.",
    )


def effective_teacher_deadline(
    school: School,
    attendance_date: date,
    *,
    session: AttendanceSession | None = None,
) -> datetime:
    """Compute effective monotonic UTC deadline across school TZ and session snapshot."""
    tz_deadline = compute_teacher_edit_deadline(attendance_date, school.timezone)
    if session is not None and session.teacher_edit_deadline_at is not None:
        return min(tz_deadline, session.teacher_edit_deadline_at)
    return tz_deadline


def is_past_teacher_cutoff(
    school: School,
    attendance_date: date,
    *,
    now_utc: datetime | None = None,
    session: AttendanceSession | None = None,
) -> bool:
    """Determine monotonically whether attendance_date is past the teacher edit window.

    Returns True if any of three conditions holds:
    1. Current UTC time reached (attendance_date + 2 days) 00:00 in the active school timezone.
    2. attendance_date <= school.teacher_cutoff_floor_date (already closed before TZ change).
    3. Existing session's clamped teacher_edit_deadline_at has passed.
    """
    current_utc = now_utc or datetime.now(UTC)
    if (
        school.teacher_cutoff_floor_date is not None
        and attendance_date <= school.teacher_cutoff_floor_date
    ):
        return True
    return current_utc >= effective_teacher_deadline(school, attendance_date, session=session)


def _compute_canonical_roster_hash(
    *,
    section_id: uuid.UUID,
    payload: RosterSaveRequest,
) -> str:
    """Hash canonical roster inputs so exact retries pass while changed payloads return 409."""
    canonical = {
        "section_id": str(section_id),
        "attendance_date": payload.attendance_date.isoformat(),
        "submit": payload.submit,
        "reason": payload.reason,
        "entries": [
            {
                "student_id": str(entry.student_id),
                "status": entry.status.value,
                "remarks": entry.remarks,
            }
            for entry in sorted(payload.entries, key=lambda item: str(item.student_id))
        ],
    }
    encoded = json.dumps(canonical, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _validate_attendance_date_bounds(
    *,
    school: School,
    academic_year: AcademicYear,
    attendance_date: date,
) -> None:
    """Reject attendance dates outside the section academic year or in the school's future."""
    if not (academic_year.start_date <= attendance_date <= academic_year.end_date):
        raise AppError(
            400,
            "DATE_OUTSIDE_ACADEMIC_YEAR",
            f"Attendance date {attendance_date.isoformat()} falls outside academic year "
            f"[{academic_year.start_date.isoformat()}, {academic_year.end_date.isoformat()}].",
        )
    local_today = school_local_today(school)
    if attendance_date > local_today:
        raise AppError(
            400,
            "FUTURE_ATTENDANCE_FORBIDDEN",
            f"Cannot mark or inspect future attendance ({attendance_date.isoformat()} > "
            f"{local_today.isoformat()} in {school.timezone}).",
        )


def _resolve_section_context(
    db: Session,
    *,
    actor: User,
    section_id: uuid.UUID,
    lock_school_share: bool = False,
    lock_section_update: bool = False,
) -> tuple[School, Section, AcademicYear, SchoolClass]:
    """Load section + year + class + school cleanly, enforcing 404 cross-school and 403 teacher."""
    school_id = _require_school_id(actor)

    sec_check = db.execute(
        select(Section.id).where(Section.id == section_id, Section.school_id == school_id)
    ).scalar_one_or_none()
    if sec_check is None:
        raise AppError(404, "SECTION_NOT_FOUND", "Section not found.")

    # Check active assignment on TEACHER before taking write locks when unauthorized.
    if actor.role == UserRole.TEACHER:
        assigned = db.execute(
            select(TeacherSectionAssignment.id).where(
                TeacherSectionAssignment.school_id == school_id,
                TeacherSectionAssignment.section_id == section_id,
                TeacherSectionAssignment.teacher_id == actor.id,
                TeacherSectionAssignment.is_active.is_(True),
            )
        ).scalar_one_or_none()
        if assigned is None:
            raise AppError(
                403,
                "TEACHER_NOT_ASSIGNED_TO_SECTION",
                "You are not actively assigned to this section.",
            )

    school_stmt = select(School).where(School.id == school_id)
    if lock_school_share:
        # FOR SHARE prevents timezone updates from racing while allowing parallel sections.
        school_stmt = school_stmt.with_for_update(read=True)
    school = db.execute(school_stmt).scalar_one()

    section_stmt = select(Section).where(Section.id == section_id, Section.school_id == school_id)
    if lock_section_update:
        section_stmt = section_stmt.with_for_update()
    section = db.execute(section_stmt).scalar_one()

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
    return school, section, academic_year, school_class


def _get_or_create_locked_session(
    db: Session,
    *,
    school: School,
    section: Section,
    attendance_date: date,
    opened_by_id: uuid.UUID,
) -> AttendanceSession:
    """Upsert section's daily AttendanceSession without races and lock it FOR UPDATE."""
    deadline = compute_teacher_edit_deadline(attendance_date, school.timezone)
    insert_stmt = (
        pg_insert(AttendanceSession)
        .values(
            school_id=school.id,
            academic_year_id=section.academic_year_id,
            section_id=section.id,
            attendance_date=attendance_date,
            status=AttendanceSessionStatus.OPEN,
            version=1,
            opened_by_id=opened_by_id,
            teacher_edit_deadline_at=deadline,
        )
        .on_conflict_do_nothing(
            index_elements=["school_id", "section_id", "attendance_date"]
        )
    )
    db.execute(insert_stmt)
    session = db.execute(
        select(AttendanceSession)
        .where(
            AttendanceSession.school_id == school.id,
            AttendanceSession.section_id == section.id,
            AttendanceSession.attendance_date == attendance_date,
        )
        .with_for_update()
    ).scalar_one()
    # Clamp downward if an earlier row lacked teacher_edit_deadline_at.
    if session.teacher_edit_deadline_at is None:
        session.teacher_edit_deadline_at = deadline
    else:
        session.teacher_edit_deadline_at = min(session.teacher_edit_deadline_at, deadline)
    return session


def _fetch_date_effective_enrolments(
    db: Session,
    *,
    school_id: uuid.UUID,
    section_id: uuid.UUID,
    attendance_date: date,
) -> list[tuple[StudentEnrolment, User, StudentProfile]]:
    """Load students enrolled in section_id on attendance_date in deterministic order."""
    return list(
        db.execute(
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
                StudentEnrolment.section_id == section_id,
                StudentEnrolment.start_date <= attendance_date,
                (
                    StudentEnrolment.end_date.is_(None)
                    | (StudentEnrolment.end_date >= attendance_date)
                ),
            )
            .order_by(
                StudentEnrolment.roll_number.asc().nulls_last(),
                User.full_name.asc(),
                StudentEnrolment.id.asc(),
            )
        ).all()
    )


def _compute_section_summary(
    *,
    enrolled_student_ids: list[uuid.UUID],
    records_by_student: dict[uuid.UUID, AttendanceRecord],
    consent_flags: dict[uuid.UUID, tuple[bool, bool]],
) -> AttendanceSummaryCounts:
    """Compute exact section counts where unrecorded enrolled students count as NOT_MARKED."""
    counts = {
        "present": 0,
        "absent": 0,
        "late": 0,
        "half_day": 0,
        "excused": 0,
        "consent_pending": 0,
        "marked": 0,
        "not_marked": 0,
    }
    for sid in enrolled_student_ids:
        rec = records_by_student.get(sid)
        if rec is None:
            counts["not_marked"] += 1
            continue
        counts["marked"] += 1
        if rec.status == AttendanceStatus.PRESENT:
            counts["present"] += 1
        elif rec.status == AttendanceStatus.ABSENT:
            counts["absent"] += 1
        elif rec.status == AttendanceStatus.LATE:
            counts["late"] += 1
        elif rec.status == AttendanceStatus.HALF_DAY:
            counts["half_day"] += 1
        elif rec.status == AttendanceStatus.EXCUSED:
            counts["excused"] += 1
        if rec.consent_state == AttendanceConsentState.CONSENT_PENDING:
            counts["consent_pending"] += 1

    return AttendanceSummaryCounts(
        total_students=len(enrolled_student_ids),
        marked_count=counts["marked"],
        not_marked_count=counts["not_marked"],
        present_count=counts["present"],
        absent_count=counts["absent"],
        late_count=counts["late"],
        half_day_count=counts["half_day"],
        excused_count=counts["excused"],
        consent_pending_count=counts["consent_pending"],
    )


def _build_section_attendance_response(
    db: Session,
    *,
    school: School,
    section: Section,
    academic_year: AcademicYear,
    school_class: SchoolClass,
    attendance_date: date,
    session: AttendanceSession | None,
    limit: int,
    offset: int,
) -> SectionAttendanceResponse:
    """Assemble paginated attendance sheet + full-section summary cleanly without PII."""
    enrolled_rows = _fetch_date_effective_enrolments(
        db,
        school_id=school.id,
        section_id=section.id,
        attendance_date=attendance_date,
    )
    enrolled_ids = [stu.id for _, stu, _ in enrolled_rows]

    records_by_student: dict[uuid.UUID, AttendanceRecord] = {}
    if session is not None:
        session_records = list(
            db.execute(
                select(AttendanceRecord).where(
                    AttendanceRecord.school_id == school.id,
                    AttendanceRecord.session_id == session.id,
                )
            ).scalars()
        )
        records_by_student = {rec.student_id: rec for rec in session_records}

    all_flags = get_consent_flags_for_students(
        db,
        school_id=school.id,
        student_ids=enrolled_ids,
    )
    summary = _compute_section_summary(
        enrolled_student_ids=enrolled_ids,
        records_by_student=records_by_student,
        consent_flags=all_flags,
    )

    page_rows = enrolled_rows[offset : offset + limit]
    entries: list[AttendanceEntryItem] = []
    for enrolment, student, profile in page_rows:
        rec = records_by_student.get(student.id)
        dp_granted, card_granted = all_flags.get(student.id, (False, False))
        effective_consent = (
            rec.consent_state
            if rec is not None
            else (
                AttendanceConsentState.GRANTED
                if dp_granted
                else AttendanceConsentState.CONSENT_PENDING
            )
        )
        # Never fabricate ABSENT when no AttendanceRecord exists; always report NOT_MARKED.
        entries.append(
            AttendanceEntryItem(
                marking_status="MARKED" if rec is not None else "NOT_MARKED",
                record_id=rec.id if rec is not None else None,
                student_id=student.id,
                enrolment_id=enrolment.id,
                full_name=student.full_name,
                admission_number=profile.admission_number,
                student_card_code=profile.student_card_code,
                roll_number=enrolment.roll_number,
                enrolment_status=enrolment.status,
                status=rec.status if rec is not None else None,
                capture_mode=rec.capture_mode if rec is not None else None,
                consent_state=effective_consent,
                attendance_card_granted=card_granted,
                remarks=rec.remarks if rec is not None else None,
                late_mark_reason=rec.late_mark_reason if rec is not None else None,
                marked_by_id=rec.marked_by_id if rec is not None else None,
                marked_at=rec.marked_at if rec is not None else None,
                corrected_by_id=rec.corrected_by_id if rec is not None else None,
                corrected_at=rec.corrected_at if rec is not None else None,
                correction_reason=rec.correction_reason if rec is not None else None,
                version=rec.version if rec is not None else None,
            )
        )

    past_cutoff = is_past_teacher_cutoff(school, attendance_date, session=session)
    deadline = effective_teacher_deadline(school, attendance_date, session=session)
    return SectionAttendanceResponse(
        session_id=session.id if session is not None else None,
        school_id=school.id,
        academic_year_id=academic_year.id,
        academic_year_name=academic_year.name,
        section_id=section.id,
        section_name=section.name,
        class_id=school_class.id,
        class_name=school_class.name,
        grade_level=school_class.grade_level,
        attendance_date=attendance_date,
        session_status=session.status if session is not None else AttendanceSessionStatus.OPEN,
        session_version=session.version if session is not None else 0,
        past_teacher_cutoff=past_cutoff,
        teacher_edit_deadline_at=deadline,
        summary=summary,
        entries=entries,
        total=len(enrolled_rows),
        limit=limit,
        offset=offset,
    )


def _to_record_response(
    record: AttendanceRecord,
    *,
    session: AttendanceSession,
    idempotent_replay: bool = False,
) -> AttendanceRecordResponse:
    return AttendanceRecordResponse(
        id=record.id,
        school_id=record.school_id,
        session_id=record.session_id,
        section_id=record.section_id,
        student_id=record.student_id,
        attendance_date=record.attendance_date,
        status=record.status,
        capture_mode=record.capture_mode,
        consent_state=record.consent_state,
        remarks=record.remarks,
        late_mark_reason=record.late_mark_reason,
        marked_by_id=record.marked_by_id,
        marked_at=record.marked_at,
        corrected_by_id=record.corrected_by_id,
        corrected_at=record.corrected_at,
        correction_reason=record.correction_reason,
        version=record.version,
        session_status=session.status,
        session_version=session.version,
        idempotent_replay=idempotent_replay,
    )


def get_section_attendance(
    db: Session,
    *,
    actor: User,
    section_id: uuid.UUID,
    attendance_date: date | None,
    limit: int,
    offset: int,
) -> SectionAttendanceResponse:
    """Read date-effective section attendance view with explicit NOT_MARKED status."""
    school, section, academic_year, school_class = _resolve_section_context(
        db,
        actor=actor,
        section_id=section_id,
    )
    target_date = attendance_date or school_local_today(school)
    _validate_attendance_date_bounds(
        school=school,
        academic_year=academic_year,
        attendance_date=target_date,
    )
    session = db.execute(
        select(AttendanceSession).where(
            AttendanceSession.school_id == school.id,
            AttendanceSession.section_id == section.id,
            AttendanceSession.attendance_date == target_date,
        )
    ).scalar_one_or_none()
    return _build_section_attendance_response(
        db,
        school=school,
        section=section,
        academic_year=academic_year,
        school_class=school_class,
        attendance_date=target_date,
        session=session,
        limit=limit,
        offset=offset,
    )


def save_roster_attendance(
    db: Session,
    *,
    actor: User,
    section_id: uuid.UUID,
    payload: RosterSaveRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
    limit: int = 200,
    offset: int = 0,
) -> SectionAttendanceResponse:
    """Atomically save or complete manual roster attendance with retry safety and conflicts."""
    school, section, academic_year, school_class = _resolve_section_context(
        db,
        actor=actor,
        section_id=section_id,
        lock_school_share=True,
        lock_section_update=True,
    )
    _validate_attendance_date_bounds(
        school=school,
        academic_year=academic_year,
        attendance_date=payload.attendance_date,
    )

    session = _get_or_create_locked_session(
        db,
        school=school,
        section=section,
        attendance_date=payload.attendance_date,
        opened_by_id=actor.id,
    )

    # Check idempotency while holding AttendanceSession FOR UPDATE so simultaneous retries
    # serialize cleanly: matching payload returns 200, altered payload or actor raises 409.
    payload_hash = _compute_canonical_roster_hash(section_id=section.id, payload=payload)
    if (
        payload.client_request_id is not None
        and session.last_client_request_id == payload.client_request_id
    ):
        if (
            session.last_request_actor_id == actor.id
            and session.last_request_hash == payload_hash
        ):
            db.commit()
            return _build_section_attendance_response(
                db,
                school=school,
                section=section,
                academic_year=academic_year,
                school_class=school_class,
                attendance_date=payload.attendance_date,
                session=session,
                limit=limit,
                offset=offset,
            )
        raise AppError(
            409,
            "IDEMPOTENCY_CONFLICT",
            "client_request_id has already been used with different data.",
        )

    past_cutoff = is_past_teacher_cutoff(school, payload.attendance_date, session=session)
    is_locked = session.status == AttendanceSessionStatus.LOCKED

    if actor.role == UserRole.TEACHER:
        if is_locked:
            raise AppError(
                403,
                "ATTENDANCE_LOCKED",
                "Attendance session is locked; only SCHOOL_ADMIN can modify it.",
            )
        if past_cutoff:
            raise AppError(
                403,
                "CORRECTION_WINDOW_CLOSED",
                "Teacher edit window for this attendance date has closed.",
            )
    else:
        if (past_cutoff or is_locked) and (not payload.reason or len(payload.reason) < 3):
            raise AppError(
                400,
                "LATE_REASON_REQUIRED",
                "SCHOOL_ADMIN must supply a non-blank reason when marking past cutoff or locked.",
            )

    enrolled_rows = _fetch_date_effective_enrolments(
        db,
        school_id=school.id,
        section_id=section.id,
        attendance_date=payload.attendance_date,
    )
    enrolled_ids = {stu.id for _, stu, _ in enrolled_rows}
    if not enrolled_ids:
        raise AppError(
            400,
            "NO_STUDENTS_ENROLLED_ON_DATE",
            "No students are enrolled in this section on the requested date.",
        )

    submitted_ids = [entry.student_id for entry in payload.entries]
    not_enrolled = sorted(str(sid) for sid in set(submitted_ids) - enrolled_ids)
    if not_enrolled:
        raise AppError(
            400,
            "STUDENT_NOT_ENROLLED_ON_DATE",
            "One or more submitted students are not enrolled in this section on that date.",
            details={"student_ids": not_enrolled},
        )

    existing_same_date_by_student: dict[uuid.UUID, AttendanceRecord] = {}
    if submitted_ids:
        locked_existing = list(
            db.execute(
                select(AttendanceRecord)
                .where(
                    AttendanceRecord.school_id == school.id,
                    AttendanceRecord.attendance_date == payload.attendance_date,
                    AttendanceRecord.student_id.in_(submitted_ids),
                )
                .order_by(AttendanceRecord.id.asc())
                .with_for_update()
            ).scalars()
        )
        existing_same_date_by_student = {rec.student_id: rec for rec in locked_existing}

    conflicts: list[dict[str, object]] = []
    entries_to_insert = []
    for entry in payload.entries:
        existing = existing_same_date_by_student.get(entry.student_id)
        if existing is not None:
            # Preserve identical existing marks in the same section (e.g. earlier CARD_SCAN or
            # co-teacher retry) untouched; only differing status or cross-section conflicts fail.
            if existing.section_id == section.id and existing.status == entry.status:
                continue
            conflicts.append(
                {
                    "student_id": str(entry.student_id),
                    "existing_record_id": str(existing.id),
                    "existing_section_id": str(existing.section_id),
                    "existing_status": existing.status.value,
                    "existing_version": existing.version,
                    "requested_status": entry.status.value,
                }
            )
        else:
            entries_to_insert.append(entry)

    if conflicts:
        db.rollback()
        raise AppError(
            409,
            "ATTENDANCE_CONFLICT",
            "Attendance already exists with a different status for one or more students.",
            details={"conflicts": conflicts},
        )

    existing_in_session_ids = set(
        db.execute(
            select(AttendanceRecord.student_id).where(
                AttendanceRecord.school_id == school.id,
                AttendanceRecord.session_id == session.id,
            )
        ).scalars()
    )
    covered_ids = existing_in_session_ids | {entry.student_id for entry in payload.entries}
    unmarked_ids = sorted(str(sid) for sid in (enrolled_ids - covered_ids))
    if payload.submit and unmarked_ids:
        db.rollback()
        raise AppError(
            400,
            "INCOMPLETE_ROSTER_SUBMISSION",
            "Every student enrolled on this date must be marked before submitting the session.",
            details={"unmarked_student_ids": unmarked_ids},
        )

    now = datetime.now(UTC)
    insert_ids = [entry.student_id for entry in entries_to_insert]
    consent_flags = get_consent_flags_for_students(
        db,
        school_id=school.id,
        student_ids=insert_ids,
    )
    is_admin_late = actor.role == UserRole.SCHOOL_ADMIN and (past_cutoff or is_locked)
    mark_action = (
        "ATTENDANCE_ADMIN_LATE_MARK" if is_admin_late else "ATTENDANCE_MARKED"
    )

    inserted_records: list[AttendanceRecord] = []
    for entry in entries_to_insert:
        dp_granted, _ = consent_flags.get(entry.student_id, (False, False))
        consent_state = (
            AttendanceConsentState.GRANTED
            if dp_granted
            else AttendanceConsentState.CONSENT_PENDING
        )
        rec = AttendanceRecord(
            school_id=school.id,
            session_id=session.id,
            section_id=section.id,
            student_id=entry.student_id,
            attendance_date=payload.attendance_date,
            status=entry.status,
            capture_mode=AttendanceCaptureMode.ROSTER,
            consent_state=consent_state,
            remarks=entry.remarks,
            late_mark_reason=payload.reason if is_admin_late else None,
            marked_by_id=actor.id,
            marked_at=now,
            version=1,
        )
        db.add(rec)
        inserted_records.append(rec)

    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise _map_attendance_integrity_error(exc) from exc

    for rec in inserted_records:
        record_audit_log(
            db,
            action=mark_action,
            entity_type="attendance_record",
            entity_id=rec.id,
            school_id=school.id,
            actor_user_id=actor.id,
            actor_role=actor.role,
            request_id=request_id,
            ip_address=client_ip,
            user_agent=user_agent,
            after_state={
                "session_id": str(session.id),
                "section_id": str(section.id),
                "student_id": str(rec.student_id),
                "attendance_date": rec.attendance_date.isoformat(),
                "status": rec.status.value,
                "capture_mode": rec.capture_mode.value,
                "consent_state": rec.consent_state.value,
                "late_mark_reason": rec.late_mark_reason,
            },
        )

    transitioned_submitted = False
    if payload.submit and session.status == AttendanceSessionStatus.OPEN:
        session.status = AttendanceSessionStatus.SUBMITTED
        session.submitted_by_id = actor.id
        session.submitted_at = now
        transitioned_submitted = True
        record_audit_log(
            db,
            action="ATTENDANCE_SESSION_SUBMITTED",
            entity_type="attendance_session",
            entity_id=session.id,
            school_id=school.id,
            actor_user_id=actor.id,
            actor_role=actor.role,
            request_id=request_id,
            ip_address=client_ip,
            user_agent=user_agent,
            before_state={"status": AttendanceSessionStatus.OPEN.value},
            after_state={
                "status": AttendanceSessionStatus.SUBMITTED.value,
                "section_id": str(section.id),
                "attendance_date": payload.attendance_date.isoformat(),
            },
        )

    if inserted_records or transitioned_submitted:
        session.version += 1

    if payload.client_request_id is not None:
        session.last_client_request_id = payload.client_request_id
        session.last_request_actor_id = actor.id
        session.last_request_hash = payload_hash

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _map_attendance_integrity_error(exc) from exc

    db.refresh(session)
    return _build_section_attendance_response(
        db,
        school=school,
        section=section,
        academic_year=academic_year,
        school_class=school_class,
        attendance_date=payload.attendance_date,
        session=session,
        limit=limit,
        offset=offset,
    )


def record_card_scan_attendance(
    db: Session,
    *,
    actor: User,
    section_id: uuid.UUID,
    payload: CardScanRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> AttendanceRecordResponse:
    """Mark attendance by card code, locking student FOR UPDATE to block consent races."""
    school, section, academic_year, _ = _resolve_section_context(
        db,
        actor=actor,
        section_id=section_id,
        lock_school_share=True,
        lock_section_update=True,
    )
    target_date = payload.attendance_date or school_local_today(school)
    _validate_attendance_date_bounds(
        school=school,
        academic_year=academic_year,
        attendance_date=target_date,
    )

    profile = db.execute(
        select(StudentProfile).where(
            StudentProfile.school_id == school.id,
            func.upper(StudentProfile.student_card_code) == payload.student_card_code,
        )
    ).scalar_one_or_none()
    if profile is None:
        raise AppError(404, "STUDENT_NOT_FOUND", "Student not found.")

    # Lock the student user row FOR UPDATE strictly before reading consents so an in-flight
    # consent revocation in consent.py serializes cleanly and cannot let this scan pass.
    student = db.execute(
        select(User)
        .where(
            User.id == profile.user_id,
            User.school_id == school.id,
            User.role == UserRole.STUDENT,
        )
        .with_for_update()
    ).scalar_one()
    if not student.is_active:
        raise AppError(403, "ACCOUNT_INACTIVE", "Student account is disabled.")

    enrolled = db.execute(
        select(StudentEnrolment.id).where(
            StudentEnrolment.school_id == school.id,
            StudentEnrolment.section_id == section.id,
            StudentEnrolment.student_id == student.id,
            StudentEnrolment.start_date <= target_date,
            (
                StudentEnrolment.end_date.is_(None)
                | (StudentEnrolment.end_date >= target_date)
            ),
        )
    ).scalar_one_or_none()
    if enrolled is None:
        raise AppError(
            400,
            "STUDENT_NOT_ENROLLED_ON_DATE",
            "Student is not enrolled in this section on the attendance date.",
        )

    existing_session = db.execute(
        select(AttendanceSession)
        .where(
            AttendanceSession.school_id == school.id,
            AttendanceSession.section_id == section.id,
            AttendanceSession.attendance_date == target_date,
        )
        .with_for_update()
    ).scalar_one_or_none()

    past_cutoff = is_past_teacher_cutoff(school, target_date, session=existing_session)
    is_locked = (
        existing_session is not None
        and existing_session.status == AttendanceSessionStatus.LOCKED
    )
    if actor.role == UserRole.TEACHER:
        if is_locked:
            raise AppError(
                403,
                "ATTENDANCE_LOCKED",
                "Attendance session is locked; only SCHOOL_ADMIN can mark it.",
            )
        if past_cutoff:
            raise AppError(
                403,
                "CORRECTION_WINDOW_CLOSED",
                "Teacher edit window for this attendance date has closed.",
            )
    else:
        if (past_cutoff or is_locked) and (not payload.reason or len(payload.reason) < 3):
            raise AppError(
                400,
                "LATE_REASON_REQUIRED",
                "SCHOOL_ADMIN must supply a non-blank reason when marking past cutoff or locked.",
            )

    has_dp = has_valid_consent(
        db,
        school_id=school.id,
        student_id=student.id,
        consent_type=ConsentType.DATA_PROCESSING,
    )
    has_card = has_valid_consent(
        db,
        school_id=school.id,
        student_id=student.id,
        consent_type=ConsentType.ATTENDANCE_CARD,
    )
    if not (has_dp and has_card):
        # Record blocked attempt cleanly in AuditLog before raising 403; never create session/row.
        record_audit_log(
            db,
            action="CARD_SCAN_BLOCKED_CONSENT",
            entity_type="user",
            entity_id=student.id,
            school_id=school.id,
            actor_user_id=actor.id,
            actor_role=actor.role,
            request_id=request_id,
            ip_address=client_ip,
            user_agent=user_agent,
            after_state={
                "section_id": str(section.id),
                "attendance_date": target_date.isoformat(),
                "data_processing_granted": has_dp,
                "attendance_card_granted": has_card,
            },
        )
        db.commit()
        raise AppError(
            403,
            "CONSENT_REQUIRED",
            "Card scan requires active parental DATA_PROCESSING and ATTENDANCE_CARD consents.",
        )

    session = _get_or_create_locked_session(
        db,
        school=school,
        section=section,
        attendance_date=target_date,
        opened_by_id=actor.id,
    )

    existing_record = db.execute(
        select(AttendanceRecord)
        .where(
            AttendanceRecord.school_id == school.id,
            AttendanceRecord.student_id == student.id,
            AttendanceRecord.attendance_date == target_date,
        )
        .with_for_update()
    ).scalar_one_or_none()

    requested_status = AttendanceStatus(payload.status.value)
    if existing_record is not None:
        if existing_record.section_id == section.id and existing_record.status == requested_status:
            db.commit()
            return _to_record_response(existing_record, session=session, idempotent_replay=True)
        db.rollback()
        raise AppError(
            409,
            "ATTENDANCE_CONFLICT",
            "Attendance already exists for this student on this date with differing details.",
            details={
                "conflicts": [
                    {
                        "student_id": str(student.id),
                        "existing_record_id": str(existing_record.id),
                        "existing_section_id": str(existing_record.section_id),
                        "existing_status": existing_record.status.value,
                        "existing_version": existing_record.version,
                        "requested_status": requested_status.value,
                    }
                ]
            },
        )

    now = datetime.now(UTC)
    is_admin_late = actor.role == UserRole.SCHOOL_ADMIN and (past_cutoff or is_locked)
    mark_action = "ATTENDANCE_ADMIN_LATE_MARK" if is_admin_late else "ATTENDANCE_MARKED"
    record = AttendanceRecord(
        school_id=school.id,
        session_id=session.id,
        section_id=section.id,
        student_id=student.id,
        attendance_date=target_date,
        status=requested_status,
        capture_mode=AttendanceCaptureMode.CARD_SCAN,
        consent_state=AttendanceConsentState.GRANTED,
        remarks=None,
        late_mark_reason=payload.reason if is_admin_late else None,
        marked_by_id=actor.id,
        marked_at=now,
        version=1,
    )
    db.add(record)
    session.version += 1
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise _map_attendance_integrity_error(exc) from exc

    record_audit_log(
        db,
        action=mark_action,
        entity_type="attendance_record",
        entity_id=record.id,
        school_id=school.id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "session_id": str(session.id),
            "section_id": str(section.id),
            "student_id": str(student.id),
            "attendance_date": target_date.isoformat(),
            "status": record.status.value,
            "capture_mode": record.capture_mode.value,
            "consent_state": record.consent_state.value,
            "late_mark_reason": record.late_mark_reason,
        },
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _map_attendance_integrity_error(exc) from exc
    db.refresh(record)
    db.refresh(session)
    return _to_record_response(record, session=session, idempotent_replay=False)


def correct_attendance_record(
    db: Session,
    *,
    actor: User,
    record_id: uuid.UUID,
    payload: CorrectAttendanceRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> AttendanceRecordResponse:
    """Update an existing attendance record with version lock, cutoff check, and AuditLog."""
    school_id = _require_school_id(actor)

    ref = db.execute(
        select(AttendanceRecord.id, AttendanceRecord.section_id, AttendanceRecord.session_id).where(
            AttendanceRecord.id == record_id,
            AttendanceRecord.school_id == school_id,
        )
    ).one_or_none()
    if ref is None:
        raise AppError(404, "ATTENDANCE_RECORD_NOT_FOUND", "Attendance record not found.")

    rec_section_id: uuid.UUID = ref[1]
    rec_session_id: uuid.UUID = ref[2]

    school, _, _, _ = _resolve_section_context(
        db,
        actor=actor,
        section_id=rec_section_id,
        lock_school_share=True,
        lock_section_update=True,
    )
    session = db.execute(
        select(AttendanceSession)
        .where(
            AttendanceSession.id == rec_session_id,
            AttendanceSession.school_id == school.id,
        )
        .with_for_update()
    ).scalar_one()
    record = db.execute(
        select(AttendanceRecord)
        .where(
            AttendanceRecord.id == record_id,
            AttendanceRecord.school_id == school.id,
        )
        .with_for_update()
    ).scalar_one()

    past_cutoff = is_past_teacher_cutoff(school, record.attendance_date, session=session)
    is_locked = session.status == AttendanceSessionStatus.LOCKED
    if actor.role == UserRole.TEACHER:
        if is_locked:
            raise AppError(
                403,
                "ATTENDANCE_LOCKED",
                "Attendance session is locked; only SCHOOL_ADMIN can correct it.",
            )
        if past_cutoff:
            raise AppError(
                403,
                "CORRECTION_WINDOW_CLOSED",
                "Teacher edit window for this attendance date has closed.",
            )

    if payload.expected_version is not None and record.version != payload.expected_version:
        raise AppError(
            409,
            "ATTENDANCE_VERSION_CONFLICT",
            "Attendance record was modified by another request; reload before retrying.",
            details={"current_version": record.version},
        )

    dp_granted = has_valid_consent(
        db,
        school_id=school.id,
        student_id=record.student_id,
        consent_type=ConsentType.DATA_PROCESSING,
    )
    new_consent_state = (
        AttendanceConsentState.GRANTED if dp_granted else AttendanceConsentState.CONSENT_PENDING
    )
    before_state = {
        "status": record.status.value,
        "remarks": record.remarks,
        "consent_state": record.consent_state.value,
        "version": record.version,
    }

    now = datetime.now(UTC)
    record.status = payload.status
    record.remarks = payload.remarks
    record.consent_state = new_consent_state
    record.corrected_by_id = actor.id
    record.corrected_at = now
    record.correction_reason = payload.correction_reason
    record.version += 1
    session.version += 1

    action_name = (
        "ATTENDANCE_ADMIN_OVERRIDE"
        if actor.role == UserRole.SCHOOL_ADMIN and (past_cutoff or is_locked)
        else "ATTENDANCE_CORRECTED"
    )
    record_audit_log(
        db,
        action=action_name,
        entity_type="attendance_record",
        entity_id=record.id,
        school_id=school.id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state=before_state,
        after_state={
            "section_id": str(record.section_id),
            "student_id": str(record.student_id),
            "attendance_date": record.attendance_date.isoformat(),
            "status": record.status.value,
            "remarks": record.remarks,
            "consent_state": record.consent_state.value,
            "correction_reason": record.correction_reason,
            "version": record.version,
        },
    )
    db.commit()
    db.refresh(record)
    db.refresh(session)
    return _to_record_response(record, session=session, idempotent_replay=False)


def _to_session_action_response(session: AttendanceSession) -> AttendanceSessionActionResponse:
    return AttendanceSessionActionResponse(
        session_id=session.id,
        school_id=session.school_id,
        section_id=session.section_id,
        attendance_date=session.attendance_date,
        status=session.status,
        version=session.version,
        locked_by_id=session.locked_by_id,
        locked_at=session.locked_at,
        submitted_by_id=session.submitted_by_id,
        submitted_at=session.submitted_at,
        teacher_edit_deadline_at=session.teacher_edit_deadline_at,
    )


def lock_attendance_session(
    db: Session,
    *,
    school_admin: User,
    session_id: uuid.UUID,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> AttendanceSessionActionResponse:
    """Lock an attendance session so only SCHOOL_ADMIN can edit or add marks."""
    school_id = _require_school_id(school_admin)
    db.execute(
        select(School).where(School.id == school_id).with_for_update(read=True)
    ).scalar_one()
    session = db.execute(
        select(AttendanceSession)
        .where(
            AttendanceSession.id == session_id,
            AttendanceSession.school_id == school_id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if session is None:
        raise AppError(404, "ATTENDANCE_SESSION_NOT_FOUND", "Attendance session not found.")
    if session.status == AttendanceSessionStatus.LOCKED:
        raise AppError(409, "SESSION_ALREADY_LOCKED", "Attendance session is already locked.")

    prev_status = session.status
    now = datetime.now(UTC)
    session.status = AttendanceSessionStatus.LOCKED
    session.locked_by_id = school_admin.id
    session.locked_at = now
    session.version += 1

    record_audit_log(
        db,
        action="ATTENDANCE_SESSION_LOCKED",
        entity_type="attendance_session",
        entity_id=session.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state={"status": prev_status.value},
        after_state={
            "status": session.status.value,
            "section_id": str(session.section_id),
            "attendance_date": session.attendance_date.isoformat(),
        },
    )
    db.commit()
    db.refresh(session)
    return _to_session_action_response(session)


def unlock_attendance_session(
    db: Session,
    *,
    school_admin: User,
    session_id: uuid.UUID,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> AttendanceSessionActionResponse:
    """Unlock a locked attendance session back to SUBMITTED or OPEN and audit it."""
    school_id = _require_school_id(school_admin)
    db.execute(
        select(School).where(School.id == school_id).with_for_update(read=True)
    ).scalar_one()
    session = db.execute(
        select(AttendanceSession)
        .where(
            AttendanceSession.id == session_id,
            AttendanceSession.school_id == school_id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if session is None:
        raise AppError(404, "ATTENDANCE_SESSION_NOT_FOUND", "Attendance session not found.")
    if session.status != AttendanceSessionStatus.LOCKED:
        raise AppError(409, "SESSION_NOT_LOCKED", "Attendance session is not locked.")

    restored_status = (
        AttendanceSessionStatus.SUBMITTED
        if session.submitted_at is not None
        else AttendanceSessionStatus.OPEN
    )
    session.status = restored_status
    session.locked_by_id = None
    session.locked_at = None
    session.version += 1

    record_audit_log(
        db,
        action="ATTENDANCE_SESSION_UNLOCKED",
        entity_type="attendance_session",
        entity_id=session.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state={"status": AttendanceSessionStatus.LOCKED.value},
        after_state={
            "status": restored_status.value,
            "section_id": str(session.section_id),
            "attendance_date": session.attendance_date.isoformat(),
        },
    )
    db.commit()
    db.refresh(session)
    return _to_session_action_response(session)


def get_daily_attendance_report(
    db: Session,
    *,
    school_admin: User,
    attendance_date: date | None,
    academic_year_id: uuid.UUID | None,
    class_id: uuid.UUID | None,
    limit: int,
    offset: int,
) -> DailyAttendanceReportResponse:
    """Return paginated per-section daily report distinguishing NOT_MARKED from ABSENT."""
    school_id = _require_school_id(school_admin)
    school = db.get(School, school_id)
    if school is None:
        raise AppError(404, "SCHOOL_NOT_FOUND", "School not found.")

    target_date = attendance_date or school_local_today(school)
    if target_date > school_local_today(school):
        raise AppError(
            400,
            "FUTURE_ATTENDANCE_FORBIDDEN",
            "Cannot inspect daily attendance report for a future date.",
        )

    sec_stmt = (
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
        .where(
            Section.school_id == school_id,
            AcademicYear.start_date <= target_date,
            AcademicYear.end_date >= target_date,
        )
    )
    if academic_year_id is not None:
        sec_stmt = sec_stmt.where(Section.academic_year_id == academic_year_id)
    if class_id is not None:
        sec_stmt = sec_stmt.where(Section.class_id == class_id)

    all_sections = db.execute(
        sec_stmt.order_by(
            SchoolClass.grade_level.asc(),
            Section.name.asc(),
            Section.id.asc(),
        )
    ).all()
    all_section_ids = [sec.id for sec, _, _ in all_sections]

    enrol_counts_by_sec: dict[uuid.UUID, int] = {}
    session_by_sec: dict[uuid.UUID, AttendanceSession] = {}
    rec_stats_by_sec: dict[uuid.UUID, tuple[int, int, int, int, int, int]] = {}

    if all_section_ids:
        enrol_rows = db.execute(
            select(StudentEnrolment.section_id, func.count(StudentEnrolment.id))
            .where(
                StudentEnrolment.school_id == school_id,
                StudentEnrolment.section_id.in_(all_section_ids),
                StudentEnrolment.start_date <= target_date,
                (
                    StudentEnrolment.end_date.is_(None)
                    | (StudentEnrolment.end_date >= target_date)
                ),
            )
            .group_by(StudentEnrolment.section_id)
        ).all()
        enrol_counts_by_sec = {sid: int(cnt) for sid, cnt in enrol_rows}

        sess_rows = list(
            db.execute(
                select(AttendanceSession).where(
                    AttendanceSession.school_id == school_id,
                    AttendanceSession.section_id.in_(all_section_ids),
                    AttendanceSession.attendance_date == target_date,
                )
            ).scalars()
        )
        session_by_sec = {s.section_id: s for s in sess_rows}

        stat_rows = db.execute(
            select(
                AttendanceRecord.section_id,
                func.sum(
                    case((AttendanceRecord.status == AttendanceStatus.PRESENT, 1), else_=0)
                ),
                func.sum(case((AttendanceRecord.status == AttendanceStatus.ABSENT, 1), else_=0)),
                func.sum(case((AttendanceRecord.status == AttendanceStatus.LATE, 1), else_=0)),
                func.sum(
                    case((AttendanceRecord.status == AttendanceStatus.HALF_DAY, 1), else_=0)
                ),
                func.sum(
                    case((AttendanceRecord.status == AttendanceStatus.EXCUSED, 1), else_=0)
                ),
                func.sum(
                    case(
                        (
                            AttendanceRecord.consent_state
                            == AttendanceConsentState.CONSENT_PENDING,
                            1,
                        ),
                        else_=0,
                    )
                ),
            )
            .where(
                AttendanceRecord.school_id == school_id,
                AttendanceRecord.section_id.in_(all_section_ids),
                AttendanceRecord.attendance_date == target_date,
            )
            .group_by(AttendanceRecord.section_id)
        ).all()
        rec_stats_by_sec = {
            sid: (
                int(p or 0),
                int(a or 0),
                int(lt or 0),
                int(hd or 0),
                int(ex or 0),
                int(cp or 0),
            )
            for sid, p, a, lt, hd, ex, cp in stat_rows
        }

    school_totals = AttendanceSummaryCounts()
    section_items: list[DailyReportSectionItem] = []

    for sec, yr, cls in all_sections:
        total_stu = enrol_counts_by_sec.get(sec.id, 0)
        p, a, lt, hd, ex, cp = rec_stats_by_sec.get(sec.id, (0, 0, 0, 0, 0, 0))
        marked = p + a + lt + hd + ex
        not_marked = max(total_stu - marked, 0)
        sec_summary = AttendanceSummaryCounts(
            total_students=total_stu,
            marked_count=marked,
            not_marked_count=not_marked,
            present_count=p,
            absent_count=a,
            late_count=lt,
            half_day_count=hd,
            excused_count=ex,
            consent_pending_count=cp,
        )
        school_totals.total_students += total_stu
        school_totals.marked_count += marked
        school_totals.not_marked_count += not_marked
        school_totals.present_count += p
        school_totals.absent_count += a
        school_totals.late_count += lt
        school_totals.half_day_count += hd
        school_totals.excused_count += ex
        school_totals.consent_pending_count += cp

        sess = session_by_sec.get(sec.id)
        section_items.append(
            DailyReportSectionItem(
                section_id=sec.id,
                section_name=sec.name,
                class_id=cls.id,
                class_name=cls.name,
                grade_level=cls.grade_level,
                academic_year_id=yr.id,
                academic_year_name=yr.name,
                session_id=sess.id if sess is not None else None,
                session_status=sess.status if sess is not None else None,
                summary=sec_summary,
            )
        )

    paged_items = section_items[offset : offset + limit]
    return DailyAttendanceReportResponse(
        school_id=school_id,
        attendance_date=target_date,
        totals=school_totals,
        items=paged_items,
        total=len(section_items),
        limit=limit,
        offset=offset,
    )


def _resolve_bounded_view_date_range(
    school: School,
    *,
    from_date: date | None,
    to_date: date | None,
) -> tuple[date, date]:
    """Validate optional view bounds against school local today and maximum term span."""
    local_today = school_local_today(school)
    resolved_to = to_date if to_date is not None else local_today
    resolved_from = from_date if from_date is not None else resolved_to.replace(day=1)

    if resolved_to > local_today or resolved_from > local_today:
        raise AppError(
            400,
            "FUTURE_ATTENDANCE_FORBIDDEN",
            f"Cannot inspect attendance beyond today ({local_today.isoformat()} in "
            f"{school.timezone}).",
        )
    if resolved_from > resolved_to:
        raise AppError(
            400,
            "INVALID_DATE_RANGE",
            "from_date must not be after to_date.",
        )

    span_days = (resolved_to - resolved_from).days + 1
    if span_days > MAX_ATTENDANCE_VIEW_RANGE_DAYS:
        raise AppError(
            400,
            "DATE_RANGE_TOO_LARGE",
            f"Requested date range exceeds maximum allowed window of "
            f"{MAX_ATTENDANCE_VIEW_RANGE_DAYS} days.",
            details={
                "max_days": MAX_ATTENDANCE_VIEW_RANGE_DAYS,
                "requested_days": span_days,
            },
        )
    return resolved_from, resolved_to


def _load_personal_attendance_window(
    db: Session,
    *,
    school: School,
    student_id: uuid.UUID,
    from_date: date,
    to_date: date,
    limit: int,
    offset: int,
) -> tuple[PersonalAttendanceSummary, list[PersonalAttendanceEntryItem], int]:
    """Load bounded dated attendance entries for one student without staff or peer data.

    Both parent and student views share this helper so field redaction is identical:
    no staff IDs, no internal remarks/late_mark_reason, and no free-text
    correction_reason (exposed only as a boolean was_corrected + timestamp).
    """
    marked_rows = db.execute(
        select(AttendanceRecord, Section, SchoolClass, AcademicYear)
        .join(
            Section,
            (Section.school_id == AttendanceRecord.school_id)
            & (Section.id == AttendanceRecord.section_id),
        )
        .join(
            SchoolClass,
            (SchoolClass.school_id == Section.school_id) & (SchoolClass.id == Section.class_id),
        )
        .join(
            AcademicYear,
            (AcademicYear.school_id == Section.school_id)
            & (AcademicYear.id == Section.academic_year_id),
        )
        .where(
            AttendanceRecord.school_id == school.id,
            AttendanceRecord.student_id == student_id,
            AttendanceRecord.attendance_date >= from_date,
            AttendanceRecord.attendance_date <= to_date,
        )
        .order_by(AttendanceRecord.attendance_date.desc())
    ).all()

    entries_by_date: dict[date, PersonalAttendanceEntryItem] = {}
    summary = PersonalAttendanceSummary()

    for rec, sec, cls, yr in marked_rows:
        entries_by_date[rec.attendance_date] = PersonalAttendanceEntryItem(
            attendance_date=rec.attendance_date,
            marking_status="MARKED",
            status=rec.status,
            capture_mode=rec.capture_mode,
            consent_state=rec.consent_state,
            class_name=cls.name,
            grade_level=cls.grade_level,
            section_name=sec.name,
            academic_year_name=yr.name,
            marked_at=rec.marked_at,
            was_corrected=rec.corrected_at is not None,
            corrected_at=rec.corrected_at,
        )
        summary.marked_count += 1
        if rec.status == AttendanceStatus.PRESENT:
            summary.present_count += 1
        elif rec.status == AttendanceStatus.ABSENT:
            summary.absent_count += 1
        elif rec.status == AttendanceStatus.LATE:
            summary.late_count += 1
        elif rec.status == AttendanceStatus.HALF_DAY:
            summary.half_day_count += 1
        elif rec.status == AttendanceStatus.EXCUSED:
            summary.excused_count += 1
        if rec.consent_state == AttendanceConsentState.CONSENT_PENDING:
            summary.consent_pending_count += 1

    # Surface dates where the student was enrolled and their section opened a session
    # without recording them yet as explicit NOT_MARKED rather than fabricating ABSENT.
    open_session_rows = db.execute(
        select(AttendanceSession, Section, SchoolClass, AcademicYear)
        .join(
            StudentEnrolment,
            (StudentEnrolment.school_id == AttendanceSession.school_id)
            & (StudentEnrolment.section_id == AttendanceSession.section_id),
        )
        .join(
            Section,
            (Section.school_id == AttendanceSession.school_id)
            & (Section.id == AttendanceSession.section_id),
        )
        .join(
            SchoolClass,
            (SchoolClass.school_id == Section.school_id) & (SchoolClass.id == Section.class_id),
        )
        .join(
            AcademicYear,
            (AcademicYear.school_id == Section.school_id)
            & (AcademicYear.id == Section.academic_year_id),
        )
        .where(
            AttendanceSession.school_id == school.id,
            AttendanceSession.attendance_date >= from_date,
            AttendanceSession.attendance_date <= to_date,
            StudentEnrolment.school_id == school.id,
            StudentEnrolment.student_id == student_id,
            StudentEnrolment.start_date <= AttendanceSession.attendance_date,
            (
                StudentEnrolment.end_date.is_(None)
                | (StudentEnrolment.end_date >= AttendanceSession.attendance_date)
            ),
        )
        .order_by(AttendanceSession.attendance_date.desc())
    ).all()

    for sess, sec, cls, yr in open_session_rows:
        if sess.attendance_date in entries_by_date:
            continue
        entries_by_date[sess.attendance_date] = PersonalAttendanceEntryItem(
            attendance_date=sess.attendance_date,
            marking_status="NOT_MARKED",
            status=None,
            capture_mode=None,
            consent_state=None,
            class_name=cls.name,
            grade_level=cls.grade_level,
            section_name=sec.name,
            academic_year_name=yr.name,
            marked_at=None,
            was_corrected=False,
            corrected_at=None,
        )
        summary.not_marked_count += 1

    summary.total_days = summary.marked_count + summary.not_marked_count
    ordered_entries = sorted(
        entries_by_date.values(),
        key=lambda item: item.attendance_date,
        reverse=True,
    )
    return summary, ordered_entries[offset : offset + limit], len(ordered_entries)


def get_parent_child_attendance(
    db: Session,
    *,
    parent: User,
    student_id: uuid.UUID,
    from_date: date | None,
    to_date: date | None,
    limit: int,
    offset: int,
) -> ParentChildAttendanceResponse:
    """Return bounded, redacted attendance history strictly for an actively linked child.

    Per Phase 3 policy (flagged for legal review), linked parents continue viewing
    child attendance even while DATA_PROCESSING consent is revoked, paired with current
    consent_summary status.
    """
    school_id = _require_school_id(parent)
    school = db.get(School, school_id)
    if school is None:
        raise AppError(404, "SCHOOL_NOT_FOUND", "School not found.")

    child_row = db.execute(
        select(User, StudentProfile)
        .join(
            StudentProfile,
            (StudentProfile.school_id == User.school_id) & (StudentProfile.user_id == User.id),
        )
        .join(
            ParentStudent,
            (ParentStudent.school_id == User.school_id) & (ParentStudent.student_id == User.id),
        )
        .where(
            User.id == student_id,
            User.school_id == school_id,
            User.role == UserRole.STUDENT,
            ParentStudent.parent_id == parent.id,
            ParentStudent.status == LinkStatus.ACTIVE,
        )
    ).one_or_none()
    if child_row is None:
        raise AppError(404, "CHILD_NOT_FOUND", "Student not found.")

    student, profile = child_row
    resolved_from, resolved_to = _resolve_bounded_view_date_range(
        school,
        from_date=from_date,
        to_date=to_date,
    )
    consent_summary = get_consent_summary(db, school_id=school_id, student_id=student.id)
    summary, paged_items, total = _load_personal_attendance_window(
        db,
        school=school,
        student_id=student.id,
        from_date=resolved_from,
        to_date=resolved_to,
        limit=limit,
        offset=offset,
    )
    return ParentChildAttendanceResponse(
        student_id=student.id,
        full_name=student.full_name,
        admission_number=profile.admission_number,
        student_card_code=profile.student_card_code,
        grade_level=profile.grade_level,
        school_timezone=school.timezone,
        from_date=resolved_from,
        to_date=resolved_to,
        consent_summary=consent_summary,
        summary=summary,
        items=paged_items,
        total=total,
        limit=limit,
        offset=offset,
    )


def get_student_self_attendance(
    db: Session,
    *,
    student: User,
    from_date: date | None,
    to_date: date | None,
    limit: int,
    offset: int,
) -> StudentSelfAttendanceResponse:
    """Return bounded, redacted self attendance strictly for an activated consented student."""
    school_id = _require_school_id(student)
    if student.role != UserRole.STUDENT:
        raise AppError(403, "FORBIDDEN", "Student access required.")

    # Defense-in-depth alongside get_current_user dependency consent check.
    assert_student_consent(
        db,
        school_id=school_id,
        student_id=student.id,
        consent_type=ConsentType.DATA_PROCESSING,
    )

    school = db.get(School, school_id)
    if school is None:
        raise AppError(404, "SCHOOL_NOT_FOUND", "School not found.")

    profile = db.execute(
        select(StudentProfile).where(
            StudentProfile.school_id == school_id,
            StudentProfile.user_id == student.id,
        )
    ).scalar_one_or_none()
    if profile is None:
        raise AppError(404, "STUDENT_NOT_FOUND", "Student profile not found.")

    resolved_from, resolved_to = _resolve_bounded_view_date_range(
        school,
        from_date=from_date,
        to_date=to_date,
    )
    summary, paged_items, total = _load_personal_attendance_window(
        db,
        school=school,
        student_id=student.id,
        from_date=resolved_from,
        to_date=resolved_to,
        limit=limit,
        offset=offset,
    )
    return StudentSelfAttendanceResponse(
        student_id=student.id,
        full_name=student.full_name,
        admission_number=profile.admission_number,
        student_card_code=profile.student_card_code,
        grade_level=profile.grade_level,
        school_timezone=school.timezone,
        from_date=resolved_from,
        to_date=resolved_to,
        summary=summary,
        items=paged_items,
        total=total,
        limit=limit,
        offset=offset,
    )
