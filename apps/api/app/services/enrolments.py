"""Student enrolment, transfer, withdrawal, and attendance-bound validation services."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.academic import AcademicYear, Section, StudentEnrolment
from app.models.attendance import AttendanceRecord
from app.models.enums import EnrolmentStatus, UserRole
from app.models.school import School
from app.models.user import StudentProfile, User
from app.schemas.academic import (
    EnrolmentResponse,
    EnrolStudentRequest,
    SectionEnrolmentListResponse,
    TransferEnrolmentRequest,
    TransferEnrolmentResponse,
    WithdrawEnrolmentRequest,
)
from app.services.academic_setup import map_academic_integrity_error, school_local_today
from app.services.audit import record_audit_log


def _require_school_id(user: User) -> uuid.UUID:
    """Extract non-null tenant school_id from an authenticated school admin."""
    if user.school_id is None:
        raise RuntimeError("School admin user must have a non-null school_id.")
    return user.school_id


def _to_enrolment_response(
    enrolment: StudentEnrolment,
    student: User,
    profile: StudentProfile,
) -> EnrolmentResponse:
    return EnrolmentResponse(
        id=enrolment.id,
        school_id=enrolment.school_id,
        academic_year_id=enrolment.academic_year_id,
        section_id=enrolment.section_id,
        student_id=enrolment.student_id,
        student_full_name=student.full_name,
        admission_number=profile.admission_number,
        student_card_code=profile.student_card_code,
        roll_number=enrolment.roll_number,
        status=enrolment.status,
        start_date=enrolment.start_date,
        end_date=enrolment.end_date,
        enrolled_by_id=enrolment.enrolled_by_id,
        enrolled_at=enrolment.enrolled_at,
        ended_at=enrolment.ended_at,
        created_at=enrolment.created_at,
        updated_at=enrolment.updated_at,
    )


def _check_close_effective_date(
    db: Session,
    *,
    school_id: uuid.UUID,
    enrolment: StudentEnrolment,
    academic_year: AcademicYear,
    effective_date: date,
    action_label: str,
) -> None:
    """Validate effective_date bounds so closing an enrolment never orphans attendance rows."""
    if not (academic_year.start_date <= effective_date <= academic_year.end_date):
        raise AppError(
            400,
            "DATE_OUTSIDE_ACADEMIC_YEAR",
            f"Effective date {effective_date.isoformat()} falls outside academic year "
            f"[{academic_year.start_date.isoformat()}, {academic_year.end_date.isoformat()}].",
        )

    max_att_date = db.execute(
        select(func.max(AttendanceRecord.attendance_date)).where(
            AttendanceRecord.school_id == school_id,
            AttendanceRecord.student_id == enrolment.student_id,
            AttendanceRecord.section_id == enrolment.section_id,
            AttendanceRecord.attendance_date >= enrolment.start_date,
        )
    ).scalar_one_or_none()

    latest_anchor = (
        max(enrolment.start_date, max_att_date)
        if max_att_date is not None
        else enrolment.start_date
    )
    earliest_allowed = latest_anchor + timedelta(days=1)

    # Check recorded attendance first because end_date = effective_date - 1 day would leave
    # attendance on or after effective_date outside the closed enrolment window.
    if max_att_date is not None and max_att_date >= effective_date:
        raise AppError(
            409,
            "ENROLMENT_ATTENDANCE_CONFLICT",
            f"Cannot {action_label} on {effective_date.isoformat()} because attendance exists "
            f"in the current section up to {max_att_date.isoformat()}. "
            f"Earliest allowed effective_date is {earliest_allowed.isoformat()}.",
            details={
                "earliest_allowed_date": earliest_allowed.isoformat(),
                "max_attendance_date": max_att_date.isoformat(),
                "enrolment_start_date": enrolment.start_date.isoformat(),
            },
        )

    # ck_student_enrolments_dates requires end_date >= start_date when closing a row, so
    # effective_date <= start_date must reject cleanly instead of raising a DB check failure.
    if effective_date <= enrolment.start_date:
        raise AppError(
            400,
            "INVALID_EFFECTIVE_DATE",
            f"Cannot {action_label} on {effective_date.isoformat()} because effective_date "
            f"must be after enrolment start_date ({enrolment.start_date.isoformat()}). "
            f"Earliest allowed effective_date is {earliest_allowed.isoformat()}.",
            details={
                "earliest_allowed_date": earliest_allowed.isoformat(),
                "enrolment_start_date": enrolment.start_date.isoformat(),
            },
        )


def enrol_student_in_section(
    db: Session,
    *,
    school_admin: User,
    section_id: uuid.UUID,
    payload: EnrolStudentRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> EnrolmentResponse:
    """Enrol an active student in a section, enforcing date bounds, roll uniqueness, and locks."""
    school_id = _require_school_id(school_admin)

    # Global hierarchy lock order: Section -> AcademicYear -> User(student) -> StudentEnrolment.
    # Locking Section serializes concurrent same-roll enrolments inside the section cleanly.
    section = db.execute(
        select(Section)
        .where(Section.id == section_id, Section.school_id == school_id)
        .with_for_update()
    ).scalar_one_or_none()
    if section is None:
        raise AppError(404, "SECTION_NOT_FOUND", "Section not found.")
    if not section.is_active:
        raise AppError(400, "SECTION_INACTIVE", "Cannot enrol into an inactive section.")

    academic_year = db.execute(
        select(AcademicYear)
        .where(
            AcademicYear.id == section.academic_year_id,
            AcademicYear.school_id == school_id,
        )
        .with_for_update()
    ).scalar_one()

    student = db.execute(
        select(User)
        .where(User.id == payload.student_id, User.school_id == school_id)
        .with_for_update()
    ).scalar_one_or_none()
    if student is None:
        raise AppError(404, "STUDENT_NOT_FOUND", "Student not found.")
    if student.role != UserRole.STUDENT:
        raise AppError(400, "INVALID_USER_ROLE", "Target user is not a student.")
    if not student.is_active:
        raise AppError(400, "ACCOUNT_INACTIVE", "Inactive student cannot be enrolled.")

    profile = db.execute(
        select(StudentProfile).where(
            StudentProfile.school_id == school_id,
            StudentProfile.user_id == student.id,
        )
    ).scalar_one_or_none()
    if profile is None:
        raise RuntimeError("Student user is missing its StudentProfile record.")

    school = db.get(School, school_id)
    if school is None:
        raise RuntimeError("Authenticated user's school row was not found.")

    start_date = payload.start_date or school_local_today(school)
    if not (academic_year.start_date <= start_date <= academic_year.end_date):
        raise AppError(
            400,
            "DATE_OUTSIDE_ACADEMIC_YEAR",
            f"Enrolment start_date {start_date.isoformat()} falls outside academic year "
            f"[{academic_year.start_date.isoformat()}, {academic_year.end_date.isoformat()}].",
        )

    existing_active = db.execute(
        select(StudentEnrolment.id).where(
            StudentEnrolment.school_id == school_id,
            StudentEnrolment.academic_year_id == academic_year.id,
            StudentEnrolment.student_id == student.id,
            StudentEnrolment.status == EnrolmentStatus.ACTIVE,
        )
    ).scalar_one_or_none()
    if existing_active is not None:
        raise AppError(
            409,
            "STUDENT_ALREADY_ENROLLED",
            "Student already has an active enrolment in this academic year.",
        )

    # Active new enrolment spans [start_date, infinity); any row with NULL end_date or
    # end_date >= start_date overlaps in this academic year.
    overlapping = db.execute(
        select(StudentEnrolment.id).where(
            StudentEnrolment.school_id == school_id,
            StudentEnrolment.academic_year_id == academic_year.id,
            StudentEnrolment.student_id == student.id,
            (StudentEnrolment.end_date.is_(None) | (StudentEnrolment.end_date >= start_date)),
        )
    ).first()
    if overlapping is not None:
        raise AppError(
            409,
            "ENROLMENT_DATE_OVERLAP",
            "Requested enrolment start_date overlaps an existing enrolment in this academic year.",
        )

    if payload.roll_number is not None:
        roll_taken = db.execute(
            select(StudentEnrolment.id).where(
                StudentEnrolment.school_id == school_id,
                StudentEnrolment.section_id == section.id,
                StudentEnrolment.status == EnrolmentStatus.ACTIVE,
                StudentEnrolment.roll_number == payload.roll_number,
            )
        ).scalar_one_or_none()
        if roll_taken is not None:
            raise AppError(
                409,
                "ROLL_NUMBER_TAKEN",
                "Roll number is already assigned to another active student in this section.",
            )

    enrolment = StudentEnrolment(
        school_id=school_id,
        academic_year_id=section.academic_year_id,
        section_id=section.id,
        student_id=student.id,
        roll_number=payload.roll_number,
        status=EnrolmentStatus.ACTIVE,
        start_date=start_date,
        end_date=None,
        enrolled_by_id=school_admin.id,
    )
    db.add(enrolment)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise map_academic_integrity_error(exc) from exc

    record_audit_log(
        db,
        action="STUDENT_ENROLLED",
        entity_type="student_enrolment",
        entity_id=enrolment.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "academic_year_id": str(enrolment.academic_year_id),
            "section_id": str(enrolment.section_id),
            "student_id": str(enrolment.student_id),
            "roll_number": enrolment.roll_number,
            "start_date": enrolment.start_date.isoformat(),
            "status": enrolment.status.value,
        },
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise map_academic_integrity_error(exc) from exc
    db.refresh(enrolment)
    return _to_enrolment_response(enrolment, student, profile)


def list_section_enrolments(
    db: Session,
    *,
    school_admin: User,
    section_id: uuid.UUID,
    effective_date: date | None,
    status: EnrolmentStatus | None,
    limit: int,
    offset: int,
) -> SectionEnrolmentListResponse:
    """List paginated current or date-effective enrolments for a school section."""
    school_id = _require_school_id(school_admin)
    section = db.execute(
        select(Section.id).where(Section.id == section_id, Section.school_id == school_id)
    ).scalar_one_or_none()
    if section is None:
        raise AppError(404, "SECTION_NOT_FOUND", "Section not found.")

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
            StudentEnrolment.section_id == section_id,
        )
    )
    if effective_date is not None:
        stmt = stmt.where(
            StudentEnrolment.start_date <= effective_date,
            (
                StudentEnrolment.end_date.is_(None)
                | (StudentEnrolment.end_date >= effective_date)
            ),
        )
    if status is not None:
        stmt = stmt.where(StudentEnrolment.status == status)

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
    return SectionEnrolmentListResponse(
        section_id=section_id,
        effective_date=effective_date,
        items=[_to_enrolment_response(enr, usr, prof) for enr, usr, prof in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def transfer_student_enrolment(
    db: Session,
    *,
    school_admin: User,
    enrolment_id: uuid.UUID,
    payload: TransferEnrolmentRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> TransferEnrolmentResponse:
    """Atomically close source enrolment on effective_date - 1 and open target enrolment."""
    school_id = _require_school_id(school_admin)

    enrolment_ref = db.execute(
        select(
            StudentEnrolment.id,
            StudentEnrolment.section_id,
            StudentEnrolment.academic_year_id,
            StudentEnrolment.student_id,
        ).where(
            StudentEnrolment.id == enrolment_id,
            StudentEnrolment.school_id == school_id,
        )
    ).one_or_none()
    if enrolment_ref is None:
        raise AppError(404, "ENROLMENT_NOT_FOUND", "Enrolment not found.")

    target_section_ref = db.execute(
        select(Section.id, Section.academic_year_id, Section.is_active).where(
            Section.id == payload.target_section_id,
            Section.school_id == school_id,
        )
    ).one_or_none()
    if target_section_ref is None:
        raise AppError(404, "SECTION_NOT_FOUND", "Target section not found.")

    old_section_id = enrolment_ref[1]
    section_ids_ordered = sorted({old_section_id, payload.target_section_id})
    # Lock Sections strictly in sorted UUID order before AcademicYear -> User -> Enrolment so
    # simultaneous transfers and same-section roll assignments cannot deadlock.
    locked_sections = {
        sec.id: sec
        for sec in db.execute(
            select(Section)
            .where(Section.school_id == school_id, Section.id.in_(section_ids_ordered))
            .order_by(Section.id.asc())
            .with_for_update()
        ).scalars()
    }
    old_section = locked_sections[old_section_id]
    target_section = locked_sections[payload.target_section_id]

    academic_year = db.execute(
        select(AcademicYear)
        .where(
            AcademicYear.id == old_section.academic_year_id,
            AcademicYear.school_id == school_id,
        )
        .with_for_update()
    ).scalar_one()

    student = db.execute(
        select(User)
        .where(User.id == enrolment_ref[3], User.school_id == school_id)
        .with_for_update()
    ).scalar_one()
    profile = db.execute(
        select(StudentProfile).where(
            StudentProfile.school_id == school_id,
            StudentProfile.user_id == student.id,
        )
    ).scalar_one()

    old_enrolment = db.execute(
        select(StudentEnrolment)
        .where(
            StudentEnrolment.id == enrolment_id,
            StudentEnrolment.school_id == school_id,
        )
        .with_for_update()
    ).scalar_one()

    if old_enrolment.status != EnrolmentStatus.ACTIVE:
        raise AppError(
            409,
            "ENROLMENT_NOT_ACTIVE",
            "Only active enrolments can be transferred.",
        )
    if target_section.id == old_enrolment.section_id:
        raise AppError(
            400,
            "SAME_SECTION_TRANSFER",
            "Target section must be different from the student's current section.",
        )
    if not target_section.is_active:
        raise AppError(400, "SECTION_INACTIVE", "Target section is inactive.")
    if target_section.academic_year_id != old_enrolment.academic_year_id:
        raise AppError(
            400,
            "CROSS_YEAR_TRANSFER_FORBIDDEN",
            "Transfers must stay within the same academic year.",
        )

    school = db.get(School, school_id)
    if school is None:
        raise RuntimeError("Authenticated user's school row was not found.")

    effective_date = payload.effective_date or school_local_today(school)
    _check_close_effective_date(
        db,
        school_id=school_id,
        enrolment=old_enrolment,
        academic_year=academic_year,
        effective_date=effective_date,
        action_label="transfer enrolment",
    )

    if payload.roll_number is not None:
        roll_taken = db.execute(
            select(StudentEnrolment.id).where(
                StudentEnrolment.school_id == school_id,
                StudentEnrolment.section_id == target_section.id,
                StudentEnrolment.status == EnrolmentStatus.ACTIVE,
                StudentEnrolment.roll_number == payload.roll_number,
            )
        ).scalar_one_or_none()
        if roll_taken is not None:
            raise AppError(
                409,
                "ROLL_NUMBER_TAKEN",
                "Roll number is already assigned to another active student in target section.",
            )

    now = datetime.now(UTC)
    before_state = {
        "previous_enrolment_id": str(old_enrolment.id),
        "previous_section_id": str(old_enrolment.section_id),
        "status": old_enrolment.status.value,
        "start_date": old_enrolment.start_date.isoformat(),
        "end_date": None,
    }

    old_enrolment.status = EnrolmentStatus.TRANSFERRED
    old_enrolment.end_date = effective_date - timedelta(days=1)
    old_enrolment.ended_at = now
    # Flush close before inserting so ex_student_enrolments_no_overlap sees [start, eff-1] first.
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise map_academic_integrity_error(exc) from exc

    new_enrolment = StudentEnrolment(
        school_id=school_id,
        academic_year_id=old_enrolment.academic_year_id,
        section_id=target_section.id,
        student_id=student.id,
        roll_number=payload.roll_number,
        status=EnrolmentStatus.ACTIVE,
        start_date=effective_date,
        end_date=None,
        enrolled_by_id=school_admin.id,
        enrolled_at=now,
    )
    db.add(new_enrolment)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise map_academic_integrity_error(exc) from exc

    record_audit_log(
        db,
        action="STUDENT_ENROLMENT_TRANSFERRED",
        entity_type="student_enrolment",
        entity_id=new_enrolment.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state=before_state,
        after_state={
            "previous_enrolment_id": str(old_enrolment.id),
            "previous_end_date": old_enrolment.end_date.isoformat(),
            "new_enrolment_id": str(new_enrolment.id),
            "new_section_id": str(new_enrolment.section_id),
            "new_start_date": new_enrolment.start_date.isoformat(),
            "roll_number": new_enrolment.roll_number,
        },
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise map_academic_integrity_error(exc) from exc

    db.refresh(old_enrolment)
    db.refresh(new_enrolment)
    return TransferEnrolmentResponse(
        previous_enrolment=_to_enrolment_response(old_enrolment, student, profile),
        new_enrolment=_to_enrolment_response(new_enrolment, student, profile),
    )


def withdraw_student_enrolment(
    db: Session,
    *,
    school_admin: User,
    enrolment_id: uuid.UUID,
    payload: WithdrawEnrolmentRequest | None,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> EnrolmentResponse:
    """Withdraw an active enrolment cleanly without orphaning existing attendance rows."""
    school_id = _require_school_id(school_admin)

    enrolment_ref = db.execute(
        select(
            StudentEnrolment.id,
            StudentEnrolment.section_id,
            StudentEnrolment.academic_year_id,
            StudentEnrolment.student_id,
        ).where(
            StudentEnrolment.id == enrolment_id,
            StudentEnrolment.school_id == school_id,
        )
    ).one_or_none()
    if enrolment_ref is None:
        raise AppError(404, "ENROLMENT_NOT_FOUND", "Enrolment not found.")

    # Follow identical lock hierarchy: Section -> AcademicYear -> User -> StudentEnrolment.
    db.execute(
        select(Section)
        .where(Section.id == enrolment_ref[1], Section.school_id == school_id)
        .with_for_update()
    ).scalar_one()
    academic_year = db.execute(
        select(AcademicYear)
        .where(
            AcademicYear.id == enrolment_ref[2],
            AcademicYear.school_id == school_id,
        )
        .with_for_update()
    ).scalar_one()
    student = db.execute(
        select(User)
        .where(User.id == enrolment_ref[3], User.school_id == school_id)
        .with_for_update()
    ).scalar_one()
    profile = db.execute(
        select(StudentProfile).where(
            StudentProfile.school_id == school_id,
            StudentProfile.user_id == student.id,
        )
    ).scalar_one()
    enrolment = db.execute(
        select(StudentEnrolment)
        .where(
            StudentEnrolment.id == enrolment_id,
            StudentEnrolment.school_id == school_id,
        )
        .with_for_update()
    ).scalar_one()

    if enrolment.status != EnrolmentStatus.ACTIVE:
        raise AppError(
            409,
            "ENROLMENT_NOT_ACTIVE",
            "Only active enrolments can be withdrawn.",
        )

    school = db.get(School, school_id)
    if school is None:
        raise RuntimeError("Authenticated user's school row was not found.")

    effective_date = (
        payload.effective_date
        if payload is not None and payload.effective_date is not None
        else school_local_today(school)
    )
    _check_close_effective_date(
        db,
        school_id=school_id,
        enrolment=enrolment,
        academic_year=academic_year,
        effective_date=effective_date,
        action_label="withdraw enrolment",
    )

    now = datetime.now(UTC)
    before_state = {
        "section_id": str(enrolment.section_id),
        "student_id": str(enrolment.student_id),
        "status": enrolment.status.value,
        "end_date": None,
    }
    enrolment.status = EnrolmentStatus.WITHDRAWN
    enrolment.end_date = effective_date - timedelta(days=1)
    enrolment.ended_at = now

    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise map_academic_integrity_error(exc) from exc

    record_audit_log(
        db,
        action="STUDENT_ENROLMENT_WITHDRAWN",
        entity_type="student_enrolment",
        entity_id=enrolment.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state=before_state,
        after_state={
            "status": enrolment.status.value,
            "end_date": enrolment.end_date.isoformat(),
        },
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise map_academic_integrity_error(exc) from exc

    db.refresh(enrolment)
    return _to_enrolment_response(enrolment, student, profile)
