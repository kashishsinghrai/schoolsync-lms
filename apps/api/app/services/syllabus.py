"""Domain services for Phase 6A subjects, calendar shifts, lessons, resources, and AI logs."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import func, or_, select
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
from app.models.enums import (
    ConsentType,
    EnrolmentStatus,
    LessonUnderstandingLevel,
    LinkStatus,
    ResourceApprovalStatus,
    SyllabusStatus,
    UserRole,
)
from app.models.school import School
from app.models.syllabus import (
    CalendarEvent,
    LearningResource,
    LessonCheck,
    SectionSubjectAssignment,
    Subject,
    SyllabusChapter,
    SyllabusTopic,
)
from app.models.user import ParentStudent, StudentProfile, User
from app.schemas.syllabus import (
    ApproveSyllabusShiftsRequest,
    ApproveSyllabusShiftsResponse,
    CalendarEventCreateResponse,
    CalendarEventListResponse,
    CalendarEventResponse,
    CreateCalendarEventRequest,
    CreateLearningResourceRequest,
    CreateSubjectRequest,
    CreateSyllabusChapterRequest,
    CreateSyllabusTopicRequest,
    LearningResourceListResponse,
    LearningResourceResponse,
    LessonAISummaryDraftResponse,
    LessonCheckResponse,
    MarkTopicTaughtRequest,
    ParentChapterSyllabusItem,
    ParentChildSyllabusResponse,
    ParentTopicSyllabusItem,
    SectionSubjectListResponse,
    SectionSubjectResponse,
    StudentApprovedResourceItem,
    StudentResourcesFeedResponse,
    StudentSharedLessonItem,
    SubjectListResponse,
    SubjectResponse,
    SyllabusChapterResponse,
    SyllabusShiftPreviewItem,
    SyllabusShiftPreviewListResponse,
    SyllabusTopicResponse,
    TeacherLessonCheckSummaryResponse,
    TeacherSyllabusAssignmentItem,
    TeacherSyllabusAssignmentListResponse,
    TeacherSyllabusPlanResponse,
    UpdateLearningResourceStatusRequest,
    UpdateSubjectRequest,
    UpdateTopicNotesRequest,
    UpsertLessonCheckRequest,
    UpsertSectionSubjectRequest,
)
from app.services.academic_setup import school_local_today
from app.services.ai_gateway import AIGatewayProvider, execute_ai_lesson_summary
from app.services.audit import record_audit_log
from app.services.consent import assert_student_consent

_SYLLABUS_INTEGRITY_ERRORS: dict[str, tuple[str, str]] = {
    "uq_subjects_school_code": (
        "SUBJECT_CODE_TAKEN",
        "Another subject in this school already uses that code.",
    ),
    "uq_subjects_school_name": (
        "SUBJECT_NAME_TAKEN",
        "Another subject in this school already uses that name.",
    ),
    "uq_sec_subj_active": (
        "SECTION_SUBJECT_ALREADY_ASSIGNED",
        "This subject already has an active mapping in the section.",
    ),
    "uq_syllabus_chapters_order": (
        "SYLLABUS_CHAPTER_ORDER_CONFLICT",
        "A chapter with that sequence number already exists for this section and subject.",
    ),
    "uq_syllabus_topics_order": (
        "SYLLABUS_TOPIC_ORDER_CONFLICT",
        "A lesson topic with that sequence number already exists in this chapter.",
    ),
}


def _require_school_id(user: User) -> uuid.UUID:
    """Extract mandatory tenant school_id from a school-scoped user."""
    if user.school_id is None:
        raise RuntimeError("School-scoped user must carry a non-null school_id.")
    return user.school_id


def _map_syllabus_integrity_error(exc: IntegrityError) -> AppError:
    """Convert PostgreSQL unique/check violations into deterministic 409 conflict errors."""
    orig: Any = getattr(exc, "orig", None)
    diag = getattr(orig, "diag", None)
    constraint_name = getattr(diag, "constraint_name", None)
    if isinstance(constraint_name, str) and constraint_name in _SYLLABUS_INTEGRITY_ERRORS:
        code, message = _SYLLABUS_INTEGRITY_ERRORS[constraint_name]
        return AppError(409, code, message)
    return AppError(
        409,
        "SYLLABUS_CONFLICT",
        "Request conflicts with existing curriculum records or sequence rules.",
    )


def _to_subject_response(subject: Subject) -> SubjectResponse:
    return SubjectResponse(
        id=subject.id,
        school_id=subject.school_id,
        code=subject.code,
        name=subject.name,
        is_active=subject.is_active,
        created_at=subject.created_at,
        updated_at=subject.updated_at,
    )


def _to_resource_response(row: LearningResource) -> LearningResourceResponse:
    return LearningResourceResponse(
        id=row.id,
        school_id=row.school_id,
        chapter_id=row.chapter_id,
        topic_id=row.topic_id,
        resource_type=row.resource_type,
        title=row.title,
        provider_label=row.provider_label,
        duration_seconds=row.duration_seconds,
        content_url=row.content_url,
        content_markdown=row.content_markdown,
        approval_status=row.approval_status,
        ai_generated=row.ai_generated,
        approved_by_id=row.approved_by_id,
        approved_at=row.approved_at,
        created_at=row.created_at,
    )


def _resolve_school_and_year(
    db: Session,
    *,
    school_id: uuid.UUID,
    academic_year_id: uuid.UUID,
) -> tuple[School, AcademicYear]:
    school = db.get(School, school_id)
    if school is None:
        raise AppError(404, "SCHOOL_NOT_FOUND", "School not found.")
    year = db.execute(
        select(AcademicYear).where(
            AcademicYear.school_id == school_id,
            AcademicYear.id == academic_year_id,
        )
    ).scalar_one_or_none()
    if year is None:
        raise AppError(404, "ACADEMIC_YEAR_NOT_FOUND", "Academic year not found.")
    return school, year


def _build_shift_context(
    db: Session,
    *,
    school_id: uuid.UUID,
    academic_year_id: uuid.UUID,
) -> tuple[
    list[CalendarEvent],
    dict[tuple[uuid.UUID, uuid.UUID], uuid.UUID | None],
    dict[uuid.UUID, set[uuid.UUID]],
]:
    """Load events and active faculty assignments used to evaluate syllabus shifts."""
    events = (
        db.execute(
            select(CalendarEvent)
            .where(
                CalendarEvent.school_id == school_id,
                CalendarEvent.academic_year_id == academic_year_id,
                CalendarEvent.affects_syllabus.is_(True),
            )
            .order_by(CalendarEvent.event_date.asc(), CalendarEvent.created_at.asc())
        )
        .scalars()
        .all()
    )
    sec_subj_rows = db.execute(
        select(
            SectionSubjectAssignment.section_id,
            SectionSubjectAssignment.subject_id,
            SectionSubjectAssignment.teacher_id,
        ).where(
            SectionSubjectAssignment.school_id == school_id,
            SectionSubjectAssignment.academic_year_id == academic_year_id,
            SectionSubjectAssignment.is_active.is_(True),
        )
    ).all()
    subject_teachers: dict[tuple[uuid.UUID, uuid.UUID], uuid.UUID | None] = {
        (sec_id, subj_id): teacher_id for sec_id, subj_id, teacher_id in sec_subj_rows
    }

    sec_teacher_rows = db.execute(
        select(
            TeacherSectionAssignment.section_id,
            TeacherSectionAssignment.teacher_id,
        )
        .join(
            Section,
            (Section.school_id == TeacherSectionAssignment.school_id)
            & (Section.id == TeacherSectionAssignment.section_id),
        )
        .where(
            TeacherSectionAssignment.school_id == school_id,
            Section.academic_year_id == academic_year_id,
            TeacherSectionAssignment.is_active.is_(True),
        )
    ).all()
    section_teachers: dict[uuid.UUID, set[uuid.UUID]] = defaultdict(set)
    for sec_id, t_id in sec_teacher_rows:
        section_teachers[sec_id].add(t_id)

    return list(events), subject_teachers, section_teachers


def _event_affects_chapter(
    event: CalendarEvent,
    chapter: SyllabusChapter,
    *,
    chain_start_date: date,
    subject_teachers: dict[tuple[uuid.UUID, uuid.UUID], uuid.UUID | None],
    section_teachers: dict[uuid.UUID, set[uuid.UUID]],
) -> bool:
    """Return True if a syllabus-impacting event overlaps a section-subject chapter."""
    if not (chain_start_date <= event.event_date <= chapter.planned_end_date):
        return False
    if event.section_id is not None and event.section_id != chapter.section_id:
        return False
    if event.teacher_id is not None:
        assigned_subj_teacher = subject_teachers.get((chapter.section_id, chapter.subject_id))
        if assigned_subj_teacher is not None:
            return assigned_subj_teacher == event.teacher_id
        return event.teacher_id in section_teachers.get(chapter.section_id, set())
    return True


def _recalculate_pending_shifts(
    db: Session,
    *,
    school_id: uuid.UUID,
    academic_year_id: uuid.UUID,
) -> list[SyllabusChapter]:
    """Recalculate unapproved pending_shift_days cleanly from calendar events.

    Completed chapters are untouched so finished instruction never retroactively shifts.
    Approved shifted dates are preserved until the School Admin explicitly approves new deltas.
    """
    events, subject_teachers, section_teachers = _build_shift_context(
        db,
        school_id=school_id,
        academic_year_id=academic_year_id,
    )
    chapters = (
        db.execute(
            select(SyllabusChapter)
            .where(
                SyllabusChapter.school_id == school_id,
                SyllabusChapter.academic_year_id == academic_year_id,
            )
            .order_by(
                SyllabusChapter.section_id.asc(),
                SyllabusChapter.subject_id.asc(),
                SyllabusChapter.sequence_no.asc(),
            )
            .with_for_update()
        )
        .scalars()
        .all()
    )

    by_stream: dict[tuple[uuid.UUID, uuid.UUID], list[SyllabusChapter]] = defaultdict(list)
    for chap in chapters:
        by_stream[(chap.section_id, chap.subject_id)].append(chap)

    changed: list[SyllabusChapter] = []
    for stream_chapters in by_stream.values():
        chain_start_date: date | None = None
        for chap in stream_chapters:
            if chap.status == SyllabusStatus.COMPLETED:
                if chap.pending_shift_days != 0:
                    chap.pending_shift_days = 0
                    changed.append(chap)
                chain_start_date = None
                continue

            if chain_start_date is None:
                chain_start_date = chap.planned_start_date

            impacting_dates = {
                evt.event_date
                for evt in events
                if _event_affects_chapter(
                    evt,
                    chap,
                    chain_start_date=chain_start_date,
                    subject_teachers=subject_teachers,
                    section_teachers=section_teachers,
                )
            }
            target_shift = min(len(impacting_dates), 365)
            new_pending = max(0, target_shift - chap.approved_shift_days)
            if chap.pending_shift_days != new_pending:
                chap.pending_shift_days = new_pending
                changed.append(chap)

    if changed:
        db.flush()
    return changed


def _hydrate_shift_preview_items(
    db: Session,
    *,
    school_id: uuid.UUID,
    chapters: list[SyllabusChapter],
) -> list[SyllabusShiftPreviewItem]:
    """Attach section, subject, faculty name, and trigger event summaries to chapters."""
    if not chapters:
        return []

    year_ids = {c.academic_year_id for c in chapters}
    section_ids = {c.section_id for c in chapters}
    subject_ids = {c.subject_id for c in chapters}

    section_rows = db.execute(
        select(Section.id, Section.name, SchoolClass.name)
        .join(
            SchoolClass,
            (SchoolClass.school_id == Section.school_id)
            & (SchoolClass.id == Section.class_id),
        )
        .where(Section.school_id == school_id, Section.id.in_(section_ids))
    ).all()
    section_info = {row[0]: (row[2], row[1]) for row in section_rows}

    subject_rows = db.execute(
        select(Subject.id, Subject.name).where(
            Subject.school_id == school_id,
            Subject.id.in_(subject_ids),
        )
    ).all()
    subject_info = {row[0]: row[1] for row in subject_rows}

    assign_rows = db.execute(
        select(
            SectionSubjectAssignment.section_id,
            SectionSubjectAssignment.subject_id,
            User.full_name,
        )
        .outerjoin(
            User,
            (User.school_id == SectionSubjectAssignment.school_id)
            & (User.id == SectionSubjectAssignment.teacher_id),
        )
        .where(
            SectionSubjectAssignment.school_id == school_id,
            SectionSubjectAssignment.section_id.in_(section_ids),
            SectionSubjectAssignment.subject_id.in_(subject_ids),
            SectionSubjectAssignment.is_active.is_(True),
        )
    ).all()
    faculty_info = {(row[0], row[1]): row[2] for row in assign_rows}

    events_by_year: dict[
        uuid.UUID,
        tuple[
            list[CalendarEvent],
            dict[tuple[uuid.UUID, uuid.UUID], uuid.UUID | None],
            dict[uuid.UUID, set[uuid.UUID]],
        ],
    ] = {}
    for yr_id in year_ids:
        events_by_year[yr_id] = _build_shift_context(
            db,
            school_id=school_id,
            academic_year_id=yr_id,
        )

    items: list[SyllabusShiftPreviewItem] = []
    for chap in chapters:
        events, subj_teachers, sec_teachers = events_by_year[chap.academic_year_id]
        triggers = [
            f"{evt.event_type.value}: {evt.title} ({evt.event_date.strftime('%d %b %Y')})"
            for evt in events
            if _event_affects_chapter(
                evt,
                chap,
                chain_start_date=chap.planned_start_date,
                subject_teachers=subj_teachers,
                section_teachers=sec_teachers,
            )
        ]
        if not triggers:
            # Also capture upstream events affecting earlier uncompleted chapters cleanly.
            triggers = [
                f"{evt.event_type.value}: {evt.title} ({evt.event_date.strftime('%d %b %Y')})"
                for evt in events
                if _event_affects_chapter(
                    evt,
                    chap,
                    chain_start_date=date.min,
                    subject_teachers=subj_teachers,
                    section_teachers=sec_teachers,
                )
            ]

        class_name, section_name = section_info.get(chap.section_id, ("Class", "Section"))
        projected_delta = chap.approved_shift_days + chap.pending_shift_days
        preview_end = chap.planned_end_date + timedelta(days=projected_delta)
        items.append(
            SyllabusShiftPreviewItem(
                chapter_id=chap.id,
                academic_year_id=chap.academic_year_id,
                section_id=chap.section_id,
                class_name=class_name,
                section_name=section_name,
                subject_id=chap.subject_id,
                subject_name=subject_info.get(chap.subject_id, "Subject"),
                teacher_name=faculty_info.get((chap.section_id, chap.subject_id)),
                term_label=chap.term_label,
                sequence_no=chap.sequence_no,
                chapter_title=chap.title,
                planned_end_date=chap.planned_end_date,
                shifted_end_date=chap.shifted_end_date,
                preview_shifted_end_date=preview_end,
                pending_shift_days=chap.pending_shift_days,
                approved_shift_days=chap.approved_shift_days,
                substitute_requested=chap.substitute_requested,
                parent_notified_at=chap.parent_notified_at,
                trigger_events=triggers,
            )
        )
    return items


# ---------------------------------------------------------------------------
# School Admin: Subjects & Section Subject Assignments
# ---------------------------------------------------------------------------


def list_subjects(
    db: Session,
    *,
    school_admin: User,
    include_inactive: bool,
    search: str | None,
    limit: int,
    offset: int,
) -> SubjectListResponse:
    """List paginated subjects belonging strictly to the caller's school."""
    school_id = _require_school_id(school_admin)
    filters = [Subject.school_id == school_id]
    if not include_inactive:
        filters.append(Subject.is_active.is_(True))
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        filters.append(or_(Subject.code.ilike(pattern), Subject.name.ilike(pattern)))

    total = int(db.execute(select(func.count(Subject.id)).where(*filters)).scalar_one())
    rows = (
        db.execute(
            select(Subject)
            .where(*filters)
            .order_by(Subject.name.asc(), Subject.code.asc())
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )
    return SubjectListResponse(
        items=[_to_subject_response(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def create_subject(
    db: Session,
    *,
    school_admin: User,
    payload: CreateSubjectRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> SubjectResponse:
    """Create a school subject catalog entry with uniqueness and audit trail."""
    school_id = _require_school_id(school_admin)
    subject = Subject(
        school_id=school_id,
        code=payload.code,
        name=payload.name,
        is_active=True,
    )
    db.add(subject)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise _map_syllabus_integrity_error(exc) from exc

    record_audit_log(
        db,
        action="SUBJECT_CREATED",
        entity_type="subject",
        entity_id=subject.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={"code": subject.code, "name": subject.name, "is_active": True},
    )
    db.commit()
    db.refresh(subject)
    return _to_subject_response(subject)


def update_subject(
    db: Session,
    *,
    school_admin: User,
    subject_id: uuid.UUID,
    payload: UpdateSubjectRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> SubjectResponse:
    """Update a subject's code, display name, or active status inside the caller's school."""
    school_id = _require_school_id(school_admin)
    subject = db.execute(
        select(Subject)
        .where(Subject.school_id == school_id, Subject.id == subject_id)
        .with_for_update()
    ).scalar_one_or_none()
    if subject is None:
        raise AppError(404, "SUBJECT_NOT_FOUND", "Subject not found.")

    before_state = {"code": subject.code, "name": subject.name, "is_active": subject.is_active}
    if "code" in payload.model_fields_set and payload.code is not None:
        subject.code = payload.code
    if "name" in payload.model_fields_set and payload.name is not None:
        subject.name = payload.name
    if "is_active" in payload.model_fields_set and payload.is_active is not None:
        subject.is_active = payload.is_active

    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise _map_syllabus_integrity_error(exc) from exc

    record_audit_log(
        db,
        action="SUBJECT_UPDATED",
        entity_type="subject",
        entity_id=subject.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state=before_state,
        after_state={"code": subject.code, "name": subject.name, "is_active": subject.is_active},
    )
    db.commit()
    db.refresh(subject)
    return _to_subject_response(subject)


def list_section_subjects(
    db: Session,
    *,
    school_admin: User,
    section_id: uuid.UUID,
    include_inactive: bool,
    limit: int,
    offset: int,
) -> SectionSubjectListResponse:
    """List paginated subject assignments configured for a section in caller's school."""
    school_id = _require_school_id(school_admin)
    section = db.execute(
        select(Section).where(Section.school_id == school_id, Section.id == section_id)
    ).scalar_one_or_none()
    if section is None:
        raise AppError(404, "SECTION_NOT_FOUND", "Section not found.")

    filters = [
        SectionSubjectAssignment.school_id == school_id,
        SectionSubjectAssignment.section_id == section.id,
    ]
    if not include_inactive:
        filters.append(SectionSubjectAssignment.is_active.is_(True))

    total = int(
        db.execute(select(func.count(SectionSubjectAssignment.id)).where(*filters)).scalar_one()
    )
    rows = db.execute(
        select(SectionSubjectAssignment, Subject, User.full_name)
        .join(
            Subject,
            (Subject.school_id == SectionSubjectAssignment.school_id)
            & (Subject.id == SectionSubjectAssignment.subject_id),
        )
        .outerjoin(
            User,
            (User.school_id == SectionSubjectAssignment.school_id)
            & (User.id == SectionSubjectAssignment.teacher_id),
        )
        .where(*filters)
        .order_by(Subject.name.asc())
        .limit(limit)
        .offset(offset)
    ).all()

    items = [
        SectionSubjectResponse(
            id=assign.id,
            school_id=assign.school_id,
            academic_year_id=assign.academic_year_id,
            section_id=assign.section_id,
            subject_id=assign.subject_id,
            subject_code=subj.code,
            subject_name=subj.name,
            teacher_id=assign.teacher_id,
            teacher_name=teacher_name,
            weekly_periods=assign.weekly_periods,
            is_active=assign.is_active,
            updated_at=assign.updated_at,
        )
        for assign, subj, teacher_name in rows
    ]
    return SectionSubjectListResponse(
        section_id=section.id,
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


def upsert_section_subject_assignment(
    db: Session,
    *,
    school_admin: User,
    section_id: uuid.UUID,
    payload: UpsertSectionSubjectRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> SectionSubjectResponse:
    """Create, update, or deactivate a subject teacher assignment inside a section."""
    school_id = _require_school_id(school_admin)
    section = db.execute(
        select(Section)
        .where(Section.school_id == school_id, Section.id == section_id)
        .with_for_update()
    ).scalar_one_or_none()
    if section is None:
        raise AppError(404, "SECTION_NOT_FOUND", "Section not found.")
    if not section.is_active:
        raise AppError(409, "SECTION_INACTIVE", "Cannot modify subjects for an inactive section.")

    subject = db.execute(
        select(Subject).where(Subject.school_id == school_id, Subject.id == payload.subject_id)
    ).scalar_one_or_none()
    if subject is None:
        raise AppError(404, "SUBJECT_NOT_FOUND", "Subject not found.")
    if payload.is_active and not subject.is_active:
        raise AppError(409, "SUBJECT_INACTIVE", "Cannot assign an archived subject.")

    teacher_name: str | None = None
    if payload.teacher_id is not None:
        teacher = db.execute(
            select(User).where(User.school_id == school_id, User.id == payload.teacher_id)
        ).scalar_one_or_none()
        if teacher is None:
            raise AppError(404, "TEACHER_NOT_FOUND", "Teacher not found.")
        if (
            teacher.role != UserRole.TEACHER
            or not teacher.is_active
            or teacher.activated_at is None
        ):
            raise AppError(
                409,
                "INVALID_TEACHER",
                "Assigned faculty must be an active activated teacher.",
            )
        teacher_name = teacher.full_name

    existing = db.execute(
        select(SectionSubjectAssignment)
        .where(
            SectionSubjectAssignment.school_id == school_id,
            SectionSubjectAssignment.section_id == section.id,
            SectionSubjectAssignment.subject_id == subject.id,
            SectionSubjectAssignment.is_active.is_(True),
        )
        .with_for_update()
    ).scalar_one_or_none()

    if existing is None:
        if not payload.is_active:
            raise AppError(
                404,
                "SECTION_SUBJECT_NOT_FOUND",
                "Active section subject mapping not found.",
            )
        row = SectionSubjectAssignment(
            school_id=school_id,
            academic_year_id=section.academic_year_id,
            section_id=section.id,
            subject_id=subject.id,
            teacher_id=payload.teacher_id,
            weekly_periods=payload.weekly_periods,
            is_active=True,
            assigned_by_id=school_admin.id,
        )
        db.add(row)
        before_state = None
        action = "SECTION_SUBJECT_ASSIGNED"
    else:
        before_state = {
            "teacher_id": existing.teacher_id,
            "weekly_periods": existing.weekly_periods,
            "is_active": existing.is_active,
        }
        existing.teacher_id = payload.teacher_id
        existing.weekly_periods = payload.weekly_periods
        existing.is_active = payload.is_active
        existing.assigned_by_id = school_admin.id
        row = existing
        action = "SECTION_SUBJECT_UPDATED"

    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise _map_syllabus_integrity_error(exc) from exc

    _recalculate_pending_shifts(
        db,
        school_id=school_id,
        academic_year_id=section.academic_year_id,
    )

    record_audit_log(
        db,
        action=action,
        entity_type="section_subject_assignment",
        entity_id=row.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state=before_state,
        after_state={
            "section_id": section.id,
            "subject_id": subject.id,
            "teacher_id": row.teacher_id,
            "weekly_periods": row.weekly_periods,
            "is_active": row.is_active,
        },
    )
    db.commit()
    db.refresh(row)
    return SectionSubjectResponse(
        id=row.id,
        school_id=row.school_id,
        academic_year_id=row.academic_year_id,
        section_id=row.section_id,
        subject_id=row.subject_id,
        subject_code=subject.code,
        subject_name=subject.name,
        teacher_id=row.teacher_id,
        teacher_name=teacher_name,
        weekly_periods=row.weekly_periods,
        is_active=row.is_active,
        updated_at=row.updated_at,
    )


# ---------------------------------------------------------------------------
# School Admin: Calendar Events & Syllabus Shift Review / Approval
# ---------------------------------------------------------------------------


def _hydrate_calendar_event(
    db: Session,
    *,
    school_id: uuid.UUID,
    event: CalendarEvent,
) -> CalendarEventResponse:
    section_label: str | None = None
    if event.section_id is not None:
        sec_row = db.execute(
            select(SchoolClass.name, Section.name)
            .join(
                Section,
                (Section.school_id == SchoolClass.school_id)
                & (Section.class_id == SchoolClass.id),
            )
            .where(Section.school_id == school_id, Section.id == event.section_id)
        ).one_or_none()
        if sec_row is not None:
            section_label = f"{sec_row[0]} - {sec_row[1]}"

    teacher_name: str | None = None
    if event.teacher_id is not None:
        teacher_name = db.execute(
            select(User.full_name).where(
                User.school_id == school_id,
                User.id == event.teacher_id,
            )
        ).scalar_one_or_none()

    return CalendarEventResponse(
        id=event.id,
        school_id=event.school_id,
        academic_year_id=event.academic_year_id,
        event_date=event.event_date,
        event_type=event.event_type,
        title=event.title,
        section_id=event.section_id,
        section_label=section_label,
        teacher_id=event.teacher_id,
        teacher_name=teacher_name,
        affects_syllabus=event.affects_syllabus,
        created_at=event.created_at,
    )


def list_calendar_events(
    db: Session,
    *,
    school_admin: User,
    academic_year_id: uuid.UUID | None,
    section_id: uuid.UUID | None,
    from_date: date | None,
    to_date: date | None,
    limit: int,
    offset: int,
) -> CalendarEventListResponse:
    """List paginated academic calendar events belonging strictly to the caller's school."""
    school_id = _require_school_id(school_admin)
    filters = [CalendarEvent.school_id == school_id]
    if academic_year_id is not None:
        filters.append(CalendarEvent.academic_year_id == academic_year_id)
    if section_id is not None:
        filters.append(CalendarEvent.section_id == section_id)
    if from_date is not None:
        filters.append(CalendarEvent.event_date >= from_date)
    if to_date is not None:
        filters.append(CalendarEvent.event_date <= to_date)

    total = int(db.execute(select(func.count(CalendarEvent.id)).where(*filters)).scalar_one())
    rows = (
        db.execute(
            select(CalendarEvent)
            .where(*filters)
            .order_by(CalendarEvent.event_date.asc(), CalendarEvent.created_at.asc())
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )
    items = [_hydrate_calendar_event(db, school_id=school_id, event=row) for row in rows]
    return CalendarEventListResponse(items=items, total=total, limit=limit, offset=offset)


def create_calendar_event(
    db: Session,
    *,
    school_admin: User,
    payload: CreateCalendarEventRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> CalendarEventCreateResponse:
    """Create a holiday/PTM/leave event and compute pending syllabus shift previews."""
    school_id = _require_school_id(school_admin)
    _, academic_year = _resolve_school_and_year(
        db,
        school_id=school_id,
        academic_year_id=payload.academic_year_id,
    )
    if not (academic_year.start_date <= payload.event_date <= academic_year.end_date):
        raise AppError(
            400,
            "DATE_OUTSIDE_ACADEMIC_YEAR",
            "Event date must fall inside the selected academic year dates.",
        )

    if payload.section_id is not None:
        section = db.execute(
            select(Section).where(
                Section.school_id == school_id,
                Section.id == payload.section_id,
            )
        ).scalar_one_or_none()
        if section is None:
            raise AppError(404, "SECTION_NOT_FOUND", "Section not found.")
        if section.academic_year_id != academic_year.id:
            raise AppError(
                409,
                "SECTION_YEAR_MISMATCH",
                "Section does not belong to the selected academic year.",
            )

    if payload.teacher_id is not None:
        teacher = db.execute(
            select(User).where(User.school_id == school_id, User.id == payload.teacher_id)
        ).scalar_one_or_none()
        if teacher is None:
            raise AppError(404, "TEACHER_NOT_FOUND", "Teacher not found.")
        if (
            teacher.role != UserRole.TEACHER
            or not teacher.is_active
            or teacher.activated_at is None
        ):
            raise AppError(
                409,
                "INVALID_TEACHER",
                "Leave target must be an active activated teacher.",
            )

    event = CalendarEvent(
        school_id=school_id,
        academic_year_id=academic_year.id,
        event_date=payload.event_date,
        event_type=payload.event_type,
        title=payload.title,
        section_id=payload.section_id,
        teacher_id=payload.teacher_id,
        affects_syllabus=payload.affects_syllabus,
        created_by_id=school_admin.id,
    )
    db.add(event)
    db.flush()

    changed_chapters = _recalculate_pending_shifts(
        db,
        school_id=school_id,
        academic_year_id=academic_year.id,
    )
    pending_chapters = [c for c in changed_chapters if c.pending_shift_days > 0]

    record_audit_log(
        db,
        action="CALENDAR_EVENT_CREATED",
        entity_type="calendar_event",
        entity_id=event.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "academic_year_id": academic_year.id,
            "event_date": event.event_date,
            "event_type": event.event_type,
            "affects_syllabus": event.affects_syllabus,
            "pending_shift_chapters": len(pending_chapters),
        },
    )
    db.commit()
    db.refresh(event)

    return CalendarEventCreateResponse(
        event=_hydrate_calendar_event(db, school_id=school_id, event=event),
        affected_shifts=_hydrate_shift_preview_items(
            db,
            school_id=school_id,
            chapters=pending_chapters,
        ),
    )


def delete_calendar_event(
    db: Session,
    *,
    school_admin: User,
    event_id: uuid.UUID,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> dict[str, Any]:
    """Delete an event and recalculate unapproved pending syllabus deltas."""
    school_id = _require_school_id(school_admin)
    event = db.execute(
        select(CalendarEvent)
        .where(CalendarEvent.school_id == school_id, CalendarEvent.id == event_id)
        .with_for_update()
    ).scalar_one_or_none()
    if event is None:
        raise AppError(404, "CALENDAR_EVENT_NOT_FOUND", "Calendar event not found.")

    academic_year_id = event.academic_year_id
    before_state = {
        "event_date": event.event_date,
        "event_type": event.event_type,
        "title": event.title,
    }
    db.delete(event)
    db.flush()

    _recalculate_pending_shifts(
        db,
        school_id=school_id,
        academic_year_id=academic_year_id,
    )
    record_audit_log(
        db,
        action="CALENDAR_EVENT_DELETED",
        entity_type="calendar_event",
        entity_id=event_id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state=before_state,
    )
    db.commit()
    return {"deleted": True, "event_id": str(event_id)}


def list_syllabus_shift_previews(
    db: Session,
    *,
    school_admin: User,
    academic_year_id: uuid.UUID | None,
    section_id: uuid.UUID | None,
    include_approved: bool,
    limit: int,
    offset: int,
) -> SyllabusShiftPreviewListResponse:
    """List pending (and optionally already approved) syllabus calendar shift previews."""
    school_id = _require_school_id(school_admin)
    filters = [SyllabusChapter.school_id == school_id]
    if academic_year_id is not None:
        filters.append(SyllabusChapter.academic_year_id == academic_year_id)
    if section_id is not None:
        filters.append(SyllabusChapter.section_id == section_id)
    if include_approved:
        filters.append(
            or_(
                SyllabusChapter.pending_shift_days > 0,
                SyllabusChapter.approved_shift_days > 0,
            )
        )
    else:
        filters.append(SyllabusChapter.pending_shift_days > 0)

    total = int(db.execute(select(func.count(SyllabusChapter.id)).where(*filters)).scalar_one())
    rows = (
        db.execute(
            select(SyllabusChapter)
            .where(*filters)
            .order_by(
                SyllabusChapter.pending_shift_days.desc(),
                SyllabusChapter.planned_end_date.asc(),
                SyllabusChapter.sequence_no.asc(),
            )
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )
    items = _hydrate_shift_preview_items(db, school_id=school_id, chapters=list(rows))
    return SyllabusShiftPreviewListResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


def approve_syllabus_shifts(
    db: Session,
    *,
    school_admin: User,
    payload: ApproveSyllabusShiftsRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> ApproveSyllabusShiftsResponse:
    """Commit pending syllabus shifts to parent-visible shifted dates under row locks."""
    school_id = _require_school_id(school_admin)
    unique_ids = list(dict.fromkeys(payload.chapter_ids))
    chapters = (
        db.execute(
            select(SyllabusChapter)
            .where(SyllabusChapter.school_id == school_id, SyllabusChapter.id.in_(unique_ids))
            .order_by(SyllabusChapter.id.asc())
            .with_for_update()
        )
        .scalars()
        .all()
    )
    if len(chapters) != len(unique_ids):
        raise AppError(
            404,
            "SYLLABUS_CHAPTER_NOT_FOUND",
            "One or more selected chapters were not found in your school.",
        )

    now_utc = datetime.now(UTC)
    approved_chapters: list[SyllabusChapter] = []
    for chap in chapters:
        if chap.pending_shift_days <= 0 and not payload.request_substitute:
            continue
        before_state = {
            "pending_shift_days": chap.pending_shift_days,
            "approved_shift_days": chap.approved_shift_days,
            "shifted_end_date": chap.shifted_end_date,
            "substitute_requested": chap.substitute_requested,
        }
        if chap.pending_shift_days > 0:
            chap.approved_shift_days += chap.pending_shift_days
            chap.pending_shift_days = 0
            chap.shifted_end_date = chap.planned_end_date + timedelta(days=chap.approved_shift_days)
            if chap.status == SyllabusStatus.PLANNED:
                chap.status = SyllabusStatus.SHIFTED
            chap.parent_notified_at = now_utc

            # Cascade approved delta onto uncompleted topics so students and parents see new dates.
            topics = (
                db.execute(
                    select(SyllabusTopic)
                    .where(
                        SyllabusTopic.school_id == school_id,
                        SyllabusTopic.chapter_id == chap.id,
                        SyllabusTopic.status != SyllabusStatus.COMPLETED,
                    )
                    .with_for_update()
                )
                .scalars()
                .all()
            )
            for topic in topics:
                topic.shifted_date = topic.planned_date + timedelta(days=chap.approved_shift_days)
                if topic.status == SyllabusStatus.PLANNED:
                    topic.status = SyllabusStatus.SHIFTED

        if payload.request_substitute:
            chap.substitute_requested = True

        approved_chapters.append(chap)
        record_audit_log(
            db,
            action="SYLLABUS_SHIFT_APPROVED",
            entity_type="syllabus_chapter",
            entity_id=chap.id,
            school_id=school_id,
            actor_user_id=school_admin.id,
            actor_role=school_admin.role,
            request_id=request_id,
            ip_address=client_ip,
            user_agent=user_agent,
            before_state=before_state,
            after_state={
                "pending_shift_days": chap.pending_shift_days,
                "approved_shift_days": chap.approved_shift_days,
                "shifted_end_date": chap.shifted_end_date,
                "substitute_requested": chap.substitute_requested,
                "parent_notified_at": chap.parent_notified_at,
            },
        )

    db.commit()
    for chap in approved_chapters:
        db.refresh(chap)

    hydrated = _hydrate_shift_preview_items(
        db,
        school_id=school_id,
        chapters=approved_chapters,
    )
    return ApproveSyllabusShiftsResponse(
        approved_count=len(hydrated),
        items=hydrated,
    )


# ---------------------------------------------------------------------------
# Teacher / Admin Chapter & Topic Authoring + Progress + Resources
# ---------------------------------------------------------------------------


def _assert_actor_section_subject_access(
    db: Session,
    *,
    actor: User,
    section_id: uuid.UUID,
    subject_id: uuid.UUID | None = None,
) -> tuple[School, Section, AcademicYear, SchoolClass]:
    """Enforce school ownership and active teacher assignment (section or subject) cleanly."""
    school_id = _require_school_id(actor)
    school = db.get(School, school_id)
    if school is None:
        raise AppError(404, "SCHOOL_NOT_FOUND", "School not found.")

    row = db.execute(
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
        .where(Section.school_id == school_id, Section.id == section_id)
    ).one_or_none()
    if row is None:
        raise AppError(404, "SECTION_NOT_FOUND", "Section not found.")

    section, academic_year, school_class = row
    if actor.role == UserRole.SCHOOL_ADMIN:
        return school, section, academic_year, school_class

    if actor.role != UserRole.TEACHER:
        raise AppError(403, "FORBIDDEN", "School or teacher permissions required.")

    has_class_assignment = (
        db.execute(
            select(TeacherSectionAssignment.id).where(
                TeacherSectionAssignment.school_id == school_id,
                TeacherSectionAssignment.section_id == section.id,
                TeacherSectionAssignment.teacher_id == actor.id,
                TeacherSectionAssignment.is_active.is_(True),
            )
        ).scalar_one_or_none()
        is not None
    )
    if has_class_assignment:
        return school, section, academic_year, school_class

    subj_filters = [
        SectionSubjectAssignment.school_id == school_id,
        SectionSubjectAssignment.section_id == section.id,
        SectionSubjectAssignment.teacher_id == actor.id,
        SectionSubjectAssignment.is_active.is_(True),
    ]
    if subject_id is not None:
        subj_filters.append(SectionSubjectAssignment.subject_id == subject_id)

    has_subject_assignment = (
        db.execute(select(SectionSubjectAssignment.id).where(*subj_filters)).scalar_one_or_none()
        is not None
    )
    if not has_subject_assignment:
        raise AppError(
            403,
            "TEACHER_NOT_ASSIGNED_TO_SECTION",
            "You are not assigned to teach this section or subject.",
        )

    return school, section, academic_year, school_class


def list_teacher_syllabus_assignments(
    db: Session,
    *,
    teacher: User,
    limit: int,
    offset: int,
) -> TeacherSyllabusAssignmentListResponse:
    """List section-subject pairs selectable by the authenticated teacher."""
    school_id = _require_school_id(teacher)
    class_section_ids = set(
        db.execute(
            select(TeacherSectionAssignment.section_id).where(
                TeacherSectionAssignment.school_id == school_id,
                TeacherSectionAssignment.teacher_id == teacher.id,
                TeacherSectionAssignment.is_active.is_(True),
            )
        )
        .scalars()
        .all()
    )

    filters = [
        SectionSubjectAssignment.school_id == school_id,
        SectionSubjectAssignment.is_active.is_(True),
        Section.is_active.is_(True),
    ]
    if class_section_ids:
        filters.append(
            or_(
                SectionSubjectAssignment.teacher_id == teacher.id,
                SectionSubjectAssignment.section_id.in_(class_section_ids),
            )
        )
    else:
        filters.append(SectionSubjectAssignment.teacher_id == teacher.id)

    rows = db.execute(
        select(SectionSubjectAssignment, Section, SchoolClass, AcademicYear, Subject)
        .join(
            Section,
            (Section.school_id == SectionSubjectAssignment.school_id)
            & (Section.id == SectionSubjectAssignment.section_id),
        )
        .join(
            SchoolClass,
            (SchoolClass.school_id == Section.school_id)
            & (SchoolClass.id == Section.class_id),
        )
        .join(
            AcademicYear,
            (AcademicYear.school_id == Section.school_id)
            & (AcademicYear.id == Section.academic_year_id),
        )
        .join(
            Subject,
            (Subject.school_id == SectionSubjectAssignment.school_id)
            & (Subject.id == SectionSubjectAssignment.subject_id),
        )
        .where(*filters)
        .order_by(SchoolClass.grade_level.asc(), Section.name.asc(), Subject.name.asc())
    ).all()

    items = [
        TeacherSyllabusAssignmentItem(
            section_id=sec.id,
            class_name=cls.name,
            grade_level=cls.grade_level,
            section_name=sec.name,
            academic_year_id=year.id,
            academic_year_name=year.name,
            subject_id=subj.id,
            subject_code=subj.code,
            subject_name=subj.name,
            weekly_periods=assign.weekly_periods,
            is_class_teacher=sec.id in class_section_ids,
        )
        for assign, sec, cls, year, subj in rows
    ]
    return TeacherSyllabusAssignmentListResponse(
        items=items[offset : offset + limit],
        total=len(items),
        limit=limit,
        offset=offset,
    )


def create_syllabus_chapter(
    db: Session,
    *,
    actor: User,
    section_id: uuid.UUID,
    payload: CreateSyllabusChapterRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> SyllabusChapterResponse:
    """Create a curriculum chapter (with optional initial topics) under teacher/admin scope."""
    _, section, academic_year, _ = _assert_actor_section_subject_access(
        db,
        actor=actor,
        section_id=section_id,
        subject_id=payload.subject_id,
    )
    school_id = section.school_id

    subject = db.execute(
        select(Subject).where(Subject.school_id == school_id, Subject.id == payload.subject_id)
    ).scalar_one_or_none()
    if subject is None:
        raise AppError(404, "SUBJECT_NOT_FOUND", "Subject not found.")

    if not (
        academic_year.start_date <= payload.planned_start_date
        and payload.planned_end_date <= academic_year.end_date
    ):
        raise AppError(
            400,
            "DATE_OUTSIDE_ACADEMIC_YEAR",
            "Chapter planned dates must fall inside the section academic year.",
        )

    chapter = SyllabusChapter(
        school_id=school_id,
        academic_year_id=academic_year.id,
        section_id=section.id,
        subject_id=subject.id,
        term_label=payload.term_label,
        sequence_no=payload.sequence_no,
        title=payload.title,
        planned_periods=payload.planned_periods,
        planned_start_date=payload.planned_start_date,
        planned_end_date=payload.planned_end_date,
        status=SyllabusStatus.PLANNED,
    )
    db.add(chapter)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise _map_syllabus_integrity_error(exc) from exc

    topics: list[SyllabusTopic] = []
    for t_in in payload.topics:
        if not (academic_year.start_date <= t_in.planned_date <= academic_year.end_date):
            db.rollback()
            raise AppError(
                400,
                "DATE_OUTSIDE_ACADEMIC_YEAR",
                "Topic planned_date must fall inside the section academic year.",
            )
        topic = SyllabusTopic(
            school_id=school_id,
            chapter_id=chapter.id,
            sequence_no=t_in.sequence_no,
            title=t_in.title,
            planned_date=t_in.planned_date,
            status=SyllabusStatus.PLANNED,
        )
        db.add(topic)
        topics.append(topic)

    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise _map_syllabus_integrity_error(exc) from exc

    _recalculate_pending_shifts(
        db,
        school_id=school_id,
        academic_year_id=academic_year.id,
    )

    record_audit_log(
        db,
        action="SYLLABUS_CHAPTER_CREATED",
        entity_type="syllabus_chapter",
        entity_id=chapter.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "section_id": section.id,
            "subject_id": subject.id,
            "sequence_no": chapter.sequence_no,
            "topic_count": len(topics),
        },
    )
    db.commit()
    db.refresh(chapter)
    for t in topics:
        db.refresh(t)

    return SyllabusChapterResponse(
        id=chapter.id,
        school_id=chapter.school_id,
        academic_year_id=chapter.academic_year_id,
        section_id=chapter.section_id,
        subject_id=chapter.subject_id,
        subject_name=subject.name,
        term_label=chapter.term_label,
        sequence_no=chapter.sequence_no,
        title=chapter.title,
        planned_periods=chapter.planned_periods,
        planned_start_date=chapter.planned_start_date,
        planned_end_date=chapter.planned_end_date,
        shifted_end_date=chapter.shifted_end_date,
        pending_shift_days=chapter.pending_shift_days,
        approved_shift_days=chapter.approved_shift_days,
        actual_completed_date=chapter.actual_completed_date,
        status=chapter.status,
        substitute_requested=chapter.substitute_requested,
        parent_notified_at=chapter.parent_notified_at,
        completed_topics=0,
        total_topics=len(topics),
        topics=[
            SyllabusTopicResponse(
                id=t.id,
                chapter_id=t.chapter_id,
                sequence_no=t.sequence_no,
                title=t.title,
                planned_date=t.planned_date,
                shifted_date=t.shifted_date,
                taught_date=t.taught_date,
                periods_spent=t.periods_spent,
                status=t.status,
                summary_notes=t.summary_notes,
                summary_shared=t.summary_shared,
                lesson_check_counts={},
            )
            for t in sorted(topics, key=lambda item: item.sequence_no)
        ],
    )


def create_syllabus_topic(
    db: Session,
    *,
    actor: User,
    chapter_id: uuid.UUID,
    payload: CreateSyllabusTopicRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> SyllabusTopicResponse:
    """Append a lesson topic inside a syllabus chapter."""
    school_id = _require_school_id(actor)
    chapter = db.execute(
        select(SyllabusChapter)
        .where(SyllabusChapter.school_id == school_id, SyllabusChapter.id == chapter_id)
        .with_for_update()
    ).scalar_one_or_none()
    if chapter is None:
        raise AppError(404, "SYLLABUS_CHAPTER_NOT_FOUND", "Syllabus chapter not found.")

    _, _, academic_year, _ = _assert_actor_section_subject_access(
        db,
        actor=actor,
        section_id=chapter.section_id,
        subject_id=chapter.subject_id,
    )
    if not (academic_year.start_date <= payload.planned_date <= academic_year.end_date):
        raise AppError(
            400,
            "DATE_OUTSIDE_ACADEMIC_YEAR",
            "Topic planned_date must fall inside the section academic year.",
        )

    topic = SyllabusTopic(
        school_id=school_id,
        chapter_id=chapter.id,
        sequence_no=payload.sequence_no,
        title=payload.title,
        planned_date=payload.planned_date,
        shifted_date=(
            payload.planned_date + timedelta(days=chapter.approved_shift_days)
            if chapter.approved_shift_days > 0
            else None
        ),
        status=(
            SyllabusStatus.SHIFTED if chapter.approved_shift_days > 0 else SyllabusStatus.PLANNED
        ),
    )
    db.add(topic)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise _map_syllabus_integrity_error(exc) from exc

    if chapter.status == SyllabusStatus.COMPLETED:
        chapter.status = SyllabusStatus.IN_PROGRESS
        chapter.actual_completed_date = None

    record_audit_log(
        db,
        action="SYLLABUS_TOPIC_CREATED",
        entity_type="syllabus_topic",
        entity_id=topic.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "chapter_id": chapter.id,
            "sequence_no": topic.sequence_no,
            "planned_date": topic.planned_date,
        },
    )
    db.commit()
    db.refresh(topic)
    return SyllabusTopicResponse(
        id=topic.id,
        chapter_id=topic.chapter_id,
        sequence_no=topic.sequence_no,
        title=topic.title,
        planned_date=topic.planned_date,
        shifted_date=topic.shifted_date,
        taught_date=topic.taught_date,
        periods_spent=topic.periods_spent,
        status=topic.status,
        summary_notes=topic.summary_notes,
        summary_shared=topic.summary_shared,
        lesson_check_counts={},
    )


def get_teacher_section_syllabus(
    db: Session,
    *,
    teacher: User,
    section_id: uuid.UUID,
    subject_id: uuid.UUID | None,
) -> TeacherSyllabusPlanResponse:
    """Return full section syllabus chapters, topics, shift deltas, and pulse aggregates."""
    school, section, academic_year, school_class = _assert_actor_section_subject_access(
        db,
        actor=teacher,
        section_id=section_id,
        subject_id=subject_id,
    )
    school_id = school.id

    chap_filters = [
        SyllabusChapter.school_id == school_id,
        SyllabusChapter.section_id == section.id,
    ]
    if subject_id is not None:
        chap_filters.append(SyllabusChapter.subject_id == subject_id)

    chapters = (
        db.execute(
            select(SyllabusChapter)
            .where(*chap_filters)
            .order_by(SyllabusChapter.sequence_no.asc(), SyllabusChapter.planned_start_date.asc())
        )
        .scalars()
        .all()
    )
    chapter_ids = [c.id for c in chapters]
    subject_ids = {c.subject_id for c in chapters}
    subject_names: dict[uuid.UUID, str] = {}
    if subject_ids:
        for s_id, s_name in db.execute(
            select(Subject.id, Subject.name).where(
                Subject.school_id == school_id,
                Subject.id.in_(subject_ids),
            )
        ).all():
            subject_names[s_id] = s_name

    topics_by_chapter: dict[uuid.UUID, list[SyllabusTopic]] = defaultdict(list)
    topic_ids: list[uuid.UUID] = []
    if chapter_ids:
        topic_rows = (
            db.execute(
                select(SyllabusTopic)
                .where(
                    SyllabusTopic.school_id == school_id,
                    SyllabusTopic.chapter_id.in_(chapter_ids),
                )
                .order_by(SyllabusTopic.sequence_no.asc())
            )
            .scalars()
            .all()
        )
        for t in topic_rows:
            topics_by_chapter[t.chapter_id].append(t)
            topic_ids.append(t.id)

    counts_by_topic: dict[uuid.UUID, dict[str, int]] = defaultdict(
        lambda: {"UNDERSTOOD": 0, "PARTLY": 0, "NEEDS_HELP": 0}
    )
    if topic_ids:
        check_rows = db.execute(
            select(
                LessonCheck.topic_id,
                LessonCheck.understanding_level,
                func.count(LessonCheck.id),
            )
            .where(LessonCheck.school_id == school_id, LessonCheck.topic_id.in_(topic_ids))
            .group_by(LessonCheck.topic_id, LessonCheck.understanding_level)
        ).all()
        for t_id, level, cnt in check_rows:
            counts_by_topic[t_id][level.value] = int(cnt)

    chapter_responses: list[SyllabusChapterResponse] = []
    total_topics = 0
    completed_topics_total = 0

    for chap in chapters:
        chap_topics = topics_by_chapter.get(chap.id, [])
        done_count = sum(1 for t in chap_topics if t.status == SyllabusStatus.COMPLETED)
        total_topics += len(chap_topics)
        completed_topics_total += done_count
        chapter_responses.append(
            SyllabusChapterResponse(
                id=chap.id,
                school_id=chap.school_id,
                academic_year_id=chap.academic_year_id,
                section_id=chap.section_id,
                subject_id=chap.subject_id,
                subject_name=subject_names.get(chap.subject_id, "Subject"),
                term_label=chap.term_label,
                sequence_no=chap.sequence_no,
                title=chap.title,
                planned_periods=chap.planned_periods,
                planned_start_date=chap.planned_start_date,
                planned_end_date=chap.planned_end_date,
                shifted_end_date=chap.shifted_end_date,
                pending_shift_days=chap.pending_shift_days,
                approved_shift_days=chap.approved_shift_days,
                actual_completed_date=chap.actual_completed_date,
                status=chap.status,
                substitute_requested=chap.substitute_requested,
                parent_notified_at=chap.parent_notified_at,
                completed_topics=done_count,
                total_topics=len(chap_topics),
                topics=[
                    SyllabusTopicResponse(
                        id=t.id,
                        chapter_id=t.chapter_id,
                        sequence_no=t.sequence_no,
                        title=t.title,
                        planned_date=t.planned_date,
                        shifted_date=t.shifted_date,
                        taught_date=t.taught_date,
                        periods_spent=t.periods_spent,
                        status=t.status,
                        summary_notes=t.summary_notes,
                        summary_shared=t.summary_shared,
                        lesson_check_counts=dict(counts_by_topic.get(t.id, {})),
                    )
                    for t in chap_topics
                ],
            )
        )

    completion_percent = (
        int(round((completed_topics_total / total_topics) * 100)) if total_topics > 0 else 0
    )
    return TeacherSyllabusPlanResponse(
        section_id=section.id,
        class_name=school_class.name,
        grade_level=school_class.grade_level,
        section_name=section.name,
        academic_year_id=academic_year.id,
        academic_year_name=academic_year.name,
        school_timezone=school.timezone,
        completion_percent=completion_percent,
        chapters=chapter_responses,
    )


def _resolve_teacher_topic_context(
    db: Session,
    *,
    teacher: User,
    topic_id: uuid.UUID,
    lock_topic: bool = False,
) -> tuple[School, AcademicYear, SchoolClass, Section, Subject, SyllabusChapter, SyllabusTopic]:
    """Load topic, chapter, subject, and section while verifying teacher access."""
    school_id = _require_school_id(teacher)
    topic_stmt = select(SyllabusTopic).where(
        SyllabusTopic.school_id == school_id,
        SyllabusTopic.id == topic_id,
    )
    if lock_topic:
        topic_stmt = topic_stmt.with_for_update()
    topic = db.execute(topic_stmt).scalar_one_or_none()
    if topic is None:
        raise AppError(404, "SYLLABUS_TOPIC_NOT_FOUND", "Lesson topic not found.")

    chap_stmt = select(SyllabusChapter).where(
        SyllabusChapter.school_id == school_id,
        SyllabusChapter.id == topic.chapter_id,
    )
    if lock_topic:
        chap_stmt = chap_stmt.with_for_update()
    chapter = db.execute(chap_stmt).scalar_one_or_none()
    if chapter is None:
        raise AppError(404, "SYLLABUS_CHAPTER_NOT_FOUND", "Syllabus chapter not found.")

    school, section, academic_year, school_class = _assert_actor_section_subject_access(
        db,
        actor=teacher,
        section_id=chapter.section_id,
        subject_id=chapter.subject_id,
    )
    subject = db.execute(
        select(Subject).where(Subject.school_id == school_id, Subject.id == chapter.subject_id)
    ).scalar_one()
    return school, academic_year, school_class, section, subject, chapter, topic


def mark_topic_taught(
    db: Session,
    *,
    teacher: User,
    topic_id: uuid.UUID,
    payload: MarkTopicTaughtRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> SyllabusTopicResponse:
    """Record a topic as taught on a non-future school local date and roll up chapter status."""
    school, academic_year, _, _, _, chapter, topic = _resolve_teacher_topic_context(
        db,
        teacher=teacher,
        topic_id=topic_id,
        lock_topic=True,
    )
    school_id = school.id
    local_today = school_local_today(school)
    target_date = payload.taught_date or local_today
    if target_date > local_today:
        raise AppError(
            400,
            "FUTURE_DATE_NOT_ALLOWED",
            "Taught date cannot be in the future.",
        )
    if not (academic_year.start_date <= target_date <= academic_year.end_date):
        raise AppError(
            400,
            "DATE_OUTSIDE_ACADEMIC_YEAR",
            "Taught date must fall within the section academic year.",
        )

    before_state = {
        "status": topic.status,
        "taught_date": topic.taught_date,
        "periods_spent": topic.periods_spent,
    }
    topic.status = SyllabusStatus.COMPLETED
    topic.taught_date = target_date
    topic.periods_spent = payload.periods_spent
    topic.marked_by_id = teacher.id
    db.flush()

    sibling_topics = (
        db.execute(
            select(SyllabusTopic).where(
                SyllabusTopic.school_id == school_id,
                SyllabusTopic.chapter_id == chapter.id,
            )
        )
        .scalars()
        .all()
    )
    if sibling_topics and all(t.status == SyllabusStatus.COMPLETED for t in sibling_topics):
        chapter.status = SyllabusStatus.COMPLETED
        taught_dates = [t.taught_date for t in sibling_topics if t.taught_date is not None]
        chapter.actual_completed_date = max(taught_dates) if taught_dates else target_date
        chapter.pending_shift_days = 0
    elif chapter.status in {SyllabusStatus.PLANNED, SyllabusStatus.SHIFTED}:
        chapter.status = SyllabusStatus.IN_PROGRESS

    record_audit_log(
        db,
        action="SYLLABUS_TOPIC_MARKED_TAUGHT",
        entity_type="syllabus_topic",
        entity_id=topic.id,
        school_id=school_id,
        actor_user_id=teacher.id,
        actor_role=teacher.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state=before_state,
        after_state={
            "status": topic.status,
            "taught_date": topic.taught_date,
            "periods_spent": topic.periods_spent,
            "chapter_status": chapter.status,
        },
    )
    db.commit()
    db.refresh(topic)
    return SyllabusTopicResponse(
        id=topic.id,
        chapter_id=topic.chapter_id,
        sequence_no=topic.sequence_no,
        title=topic.title,
        planned_date=topic.planned_date,
        shifted_date=topic.shifted_date,
        taught_date=topic.taught_date,
        periods_spent=topic.periods_spent,
        status=topic.status,
        summary_notes=topic.summary_notes,
        summary_shared=topic.summary_shared,
        lesson_check_counts={},
    )


def update_topic_notes(
    db: Session,
    *,
    teacher: User,
    topic_id: uuid.UUID,
    payload: UpdateTopicNotesRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> SyllabusTopicResponse:
    """Save teacher-edited lesson summary notes and control student visibility."""
    school, _, _, _, _, _, topic = _resolve_teacher_topic_context(
        db,
        teacher=teacher,
        topic_id=topic_id,
        lock_topic=True,
    )
    before_state = {
        "has_summary_notes": topic.summary_notes is not None,
        "summary_shared": topic.summary_shared,
    }
    if "summary_notes" in payload.model_fields_set:
        topic.summary_notes = payload.summary_notes
    if "summary_shared" in payload.model_fields_set and payload.summary_shared is not None:
        topic.summary_shared = payload.summary_shared

    record_audit_log(
        db,
        action="SYLLABUS_TOPIC_NOTES_UPDATED",
        entity_type="syllabus_topic",
        entity_id=topic.id,
        school_id=school.id,
        actor_user_id=teacher.id,
        actor_role=teacher.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state=before_state,
        after_state={
            "has_summary_notes": topic.summary_notes is not None,
            "summary_shared": topic.summary_shared,
        },
    )
    db.commit()
    db.refresh(topic)
    return SyllabusTopicResponse(
        id=topic.id,
        chapter_id=topic.chapter_id,
        sequence_no=topic.sequence_no,
        title=topic.title,
        planned_date=topic.planned_date,
        shifted_date=topic.shifted_date,
        taught_date=topic.taught_date,
        periods_spent=topic.periods_spent,
        status=topic.status,
        summary_notes=topic.summary_notes,
        summary_shared=topic.summary_shared,
        lesson_check_counts={},
    )


def draft_topic_ai_summary(
    db: Session,
    *,
    teacher: User,
    gateway: AIGatewayProvider,
    topic_id: uuid.UUID,
    raw_outline: str,
    request_id: str | None,
) -> LessonAISummaryDraftResponse:
    """Invoke PII-scrubbed AI Gateway lesson summary draft without publishing to students."""
    school, _, school_class, _, subject, chapter, topic = _resolve_teacher_topic_context(
        db,
        teacher=teacher,
        topic_id=topic_id,
    )
    known_identifiers = [teacher.full_name, school.name]
    outline = raw_outline.strip() or (topic.summary_notes or "")

    draft = execute_ai_lesson_summary(
        db,
        gateway,
        school_id=school.id,
        actor_user_id=teacher.id,
        actor_role=teacher.role.value,
        grade_level=school_class.name,
        subject_name=subject.name,
        chapter_title=chapter.title,
        topic_title=topic.title,
        raw_outline=outline,
        known_identifiers=known_identifiers,
        request_id=request_id,
    )
    db.commit()
    return LessonAISummaryDraftResponse(
        topic_id=topic.id,
        provider_name=gateway.provider_name,
        model_name=gateway.model_name,
        draft=draft,
    )


def list_chapter_resources_for_teacher(
    db: Session,
    *,
    teacher: User,
    chapter_id: uuid.UUID,
    limit: int,
    offset: int,
) -> LearningResourceListResponse:
    """List suggested, approved, and skipped learning resources for a chapter."""
    school_id = _require_school_id(teacher)
    chapter = db.execute(
        select(SyllabusChapter).where(
            SyllabusChapter.school_id == school_id,
            SyllabusChapter.id == chapter_id,
        )
    ).scalar_one_or_none()
    if chapter is None:
        raise AppError(404, "SYLLABUS_CHAPTER_NOT_FOUND", "Syllabus chapter not found.")

    _assert_actor_section_subject_access(
        db,
        actor=teacher,
        section_id=chapter.section_id,
        subject_id=chapter.subject_id,
    )

    filters = [
        LearningResource.school_id == school_id,
        LearningResource.chapter_id == chapter.id,
    ]
    total = int(db.execute(select(func.count(LearningResource.id)).where(*filters)).scalar_one())
    rows = (
        db.execute(
            select(LearningResource)
            .where(*filters)
            .order_by(LearningResource.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )
    return LearningResourceListResponse(
        chapter_id=chapter.id,
        items=[_to_resource_response(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def create_chapter_resource(
    db: Session,
    *,
    teacher: User,
    chapter_id: uuid.UUID,
    payload: CreateLearningResourceRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> LearningResourceResponse:
    """Add a curated HTTPS resource or note to a chapter for approval and student sharing."""
    school_id = _require_school_id(teacher)
    chapter = db.execute(
        select(SyllabusChapter).where(
            SyllabusChapter.school_id == school_id,
            SyllabusChapter.id == chapter_id,
        )
    ).scalar_one_or_none()
    if chapter is None:
        raise AppError(404, "SYLLABUS_CHAPTER_NOT_FOUND", "Syllabus chapter not found.")

    _assert_actor_section_subject_access(
        db,
        actor=teacher,
        section_id=chapter.section_id,
        subject_id=chapter.subject_id,
    )

    if payload.topic_id is not None:
        topic = db.execute(
            select(SyllabusTopic).where(
                SyllabusTopic.school_id == school_id,
                SyllabusTopic.chapter_id == chapter.id,
                SyllabusTopic.id == payload.topic_id,
            )
        ).scalar_one_or_none()
        if topic is None:
            raise AppError(
                404,
                "SYLLABUS_TOPIC_NOT_FOUND",
                "Referenced topic was not found in this chapter.",
            )

    now_utc = datetime.now(UTC)
    is_approved = payload.approval_status == ResourceApprovalStatus.APPROVED
    row = LearningResource(
        school_id=school_id,
        chapter_id=chapter.id,
        topic_id=payload.topic_id,
        resource_type=payload.resource_type,
        title=payload.title,
        provider_label=payload.provider_label,
        duration_seconds=payload.duration_seconds,
        content_url=payload.content_url,
        content_markdown=payload.content_markdown,
        approval_status=payload.approval_status,
        ai_generated=False,
        created_by_id=teacher.id,
        approved_by_id=teacher.id if is_approved else None,
        approved_at=now_utc if is_approved else None,
    )
    db.add(row)
    db.flush()

    record_audit_log(
        db,
        action="LEARNING_RESOURCE_CREATED",
        entity_type="learning_resource",
        entity_id=row.id,
        school_id=school_id,
        actor_user_id=teacher.id,
        actor_role=teacher.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "chapter_id": chapter.id,
            "resource_type": row.resource_type,
            "approval_status": row.approval_status,
        },
    )
    db.commit()
    db.refresh(row)
    return _to_resource_response(row)


def update_learning_resource_status(
    db: Session,
    *,
    teacher: User,
    resource_id: uuid.UUID,
    payload: UpdateLearningResourceStatusRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> LearningResourceResponse:
    """Approve or skip a chapter resource cleanly under teacher authorization."""
    school_id = _require_school_id(teacher)
    resource = db.execute(
        select(LearningResource)
        .where(LearningResource.school_id == school_id, LearningResource.id == resource_id)
        .with_for_update()
    ).scalar_one_or_none()
    if resource is None:
        raise AppError(404, "LEARNING_RESOURCE_NOT_FOUND", "Learning resource not found.")

    chapter = db.execute(
        select(SyllabusChapter).where(
            SyllabusChapter.school_id == school_id,
            SyllabusChapter.id == resource.chapter_id,
        )
    ).scalar_one()
    _assert_actor_section_subject_access(
        db,
        actor=teacher,
        section_id=chapter.section_id,
        subject_id=chapter.subject_id,
    )

    before_state = {"approval_status": resource.approval_status}
    resource.approval_status = payload.approval_status
    if payload.approval_status == ResourceApprovalStatus.APPROVED:
        resource.approved_by_id = teacher.id
        resource.approved_at = datetime.now(UTC)
    else:
        resource.approved_by_id = None
        resource.approved_at = None

    record_audit_log(
        db,
        action="LEARNING_RESOURCE_STATUS_UPDATED",
        entity_type="learning_resource",
        entity_id=resource.id,
        school_id=school_id,
        actor_user_id=teacher.id,
        actor_role=teacher.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state=before_state,
        after_state={"approval_status": resource.approval_status},
    )
    db.commit()
    db.refresh(resource)
    return _to_resource_response(resource)


def get_topic_lesson_checks_for_teacher(
    db: Session,
    *,
    teacher: User,
    topic_id: uuid.UUID,
) -> TeacherLessonCheckSummaryResponse:
    """Return aggregated lesson comprehension counts and anonymized tricky notes."""
    school, _, _, _, _, _, topic = _resolve_teacher_topic_context(
        db,
        teacher=teacher,
        topic_id=topic_id,
    )
    rows = (
        db.execute(
            select(LessonCheck)
            .where(LessonCheck.school_id == school.id, LessonCheck.topic_id == topic.id)
            .order_by(LessonCheck.submitted_at.desc())
        )
        .scalars()
        .all()
    )
    understood = sum(
        1 for r in rows if r.understanding_level == LessonUnderstandingLevel.UNDERSTOOD
    )
    partly = sum(1 for r in rows if r.understanding_level == LessonUnderstandingLevel.PARTLY)
    needs_help = sum(
        1 for r in rows if r.understanding_level == LessonUnderstandingLevel.NEEDS_HELP
    )
    notes = [r.tricky_note for r in rows if r.tricky_note]
    return TeacherLessonCheckSummaryResponse(
        topic_id=topic.id,
        total_responses=len(rows),
        understood_count=understood,
        partly_count=partly,
        needs_help_count=needs_help,
        tricky_notes=notes,
    )


# ---------------------------------------------------------------------------
# Student: Approved Resources & Lesson Comprehension Pulse
# ---------------------------------------------------------------------------


def _resolve_active_student_enrolment(
    db: Session,
    *,
    school_id: uuid.UUID,
    student_id: uuid.UUID,
) -> tuple[Section, SchoolClass, AcademicYear] | None:
    """Locate student's active section enrolment, prioritizing current academic year."""
    row = db.execute(
        select(Section, SchoolClass, AcademicYear)
        .join(
            StudentEnrolment,
            (StudentEnrolment.school_id == Section.school_id)
            & (StudentEnrolment.section_id == Section.id),
        )
        .join(
            SchoolClass,
            (SchoolClass.school_id == Section.school_id)
            & (SchoolClass.id == Section.class_id),
        )
        .join(
            AcademicYear,
            (AcademicYear.school_id == Section.school_id)
            & (AcademicYear.id == Section.academic_year_id),
        )
        .where(
            StudentEnrolment.school_id == school_id,
            StudentEnrolment.student_id == student_id,
            StudentEnrolment.status == EnrolmentStatus.ACTIVE,
        )
        .order_by(AcademicYear.is_current.desc(), StudentEnrolment.start_date.desc())
        .limit(1)
    ).one_or_none()
    return row


def get_student_resources_feed(
    db: Session,
    *,
    student: User,
    subject_id: uuid.UUID | None,
    topic_id: uuid.UUID | None,
    limit: int,
    offset: int,
) -> StudentResourcesFeedResponse:
    """Return strictly APPROVED chapter resources and shared lesson summaries."""
    school_id = _require_school_id(student)
    assert_student_consent(
        db,
        school_id=school_id,
        student_id=student.id,
        consent_type=ConsentType.DATA_PROCESSING,
    )

    enrolment = _resolve_active_student_enrolment(
        db,
        school_id=school_id,
        student_id=student.id,
    )
    if enrolment is None:
        return StudentResourcesFeedResponse(
            student_id=student.id,
            section_id=None,
            class_name=None,
            section_name=None,
            shared_lessons=[],
            items=[],
            total=0,
            limit=limit,
            offset=offset,
        )

    section, school_class, _ = enrolment

    res_filters = [
        LearningResource.school_id == school_id,
        SyllabusChapter.section_id == section.id,
        LearningResource.approval_status == ResourceApprovalStatus.APPROVED,
    ]
    if subject_id is not None:
        res_filters.append(SyllabusChapter.subject_id == subject_id)
    if topic_id is not None:
        res_filters.append(LearningResource.topic_id == topic_id)

    total = int(
        db.execute(
            select(func.count(LearningResource.id))
            .join(
                SyllabusChapter,
                (SyllabusChapter.school_id == LearningResource.school_id)
                & (SyllabusChapter.id == LearningResource.chapter_id),
            )
            .where(*res_filters)
        ).scalar_one()
    )
    res_rows = db.execute(
        select(
            LearningResource,
            SyllabusChapter.title,
            Subject.id,
            Subject.name,
            SyllabusTopic.title,
        )
        .join(
            SyllabusChapter,
            (SyllabusChapter.school_id == LearningResource.school_id)
            & (SyllabusChapter.id == LearningResource.chapter_id),
        )
        .join(
            Subject,
            (Subject.school_id == SyllabusChapter.school_id)
            & (Subject.id == SyllabusChapter.subject_id),
        )
        .outerjoin(
            SyllabusTopic,
            (SyllabusTopic.school_id == LearningResource.school_id)
            & (SyllabusTopic.id == LearningResource.topic_id),
        )
        .where(*res_filters)
        .order_by(
            LearningResource.approved_at.desc().nullslast(),
            LearningResource.created_at.desc(),
        )
        .limit(limit)
        .offset(offset)
    ).all()

    items = [
        StudentApprovedResourceItem(
            id=res.id,
            chapter_id=res.chapter_id,
            chapter_title=chap_title,
            topic_id=res.topic_id,
            topic_title=t_title,
            subject_id=subj_id,
            subject_name=subj_name,
            resource_type=res.resource_type,
            title=res.title,
            provider_label=res.provider_label,
            duration_seconds=res.duration_seconds,
            content_url=res.content_url,
            content_markdown=res.content_markdown,
            approved_at=res.approved_at,
        )
        for res, chap_title, subj_id, subj_name, t_title in res_rows
    ]

    # Load lessons where either summary is shared or lesson is completed/in-progress for checks.
    lesson_filters = [
        SyllabusTopic.school_id == school_id,
        SyllabusChapter.section_id == section.id,
        or_(
            SyllabusTopic.summary_shared.is_(True),
            SyllabusTopic.status == SyllabusStatus.COMPLETED,
        ),
    ]
    if subject_id is not None:
        lesson_filters.append(SyllabusChapter.subject_id == subject_id)

    lesson_rows = db.execute(
        select(
            SyllabusTopic,
            SyllabusChapter.id,
            SyllabusChapter.title,
            Subject.id,
            Subject.name,
            LessonCheck,
        )
        .join(
            SyllabusChapter,
            (SyllabusChapter.school_id == SyllabusTopic.school_id)
            & (SyllabusChapter.id == SyllabusTopic.chapter_id),
        )
        .join(
            Subject,
            (Subject.school_id == SyllabusChapter.school_id)
            & (Subject.id == SyllabusChapter.subject_id),
        )
        .outerjoin(
            LessonCheck,
            (LessonCheck.school_id == SyllabusTopic.school_id)
            & (LessonCheck.topic_id == SyllabusTopic.id)
            & (LessonCheck.student_id == student.id),
        )
        .where(*lesson_filters)
        .order_by(SyllabusTopic.taught_date.desc().nullslast(), SyllabusTopic.planned_date.desc())
        .limit(30)
    ).all()

    shared_lessons = [
        StudentSharedLessonItem(
            topic_id=topic.id,
            chapter_id=chap_id,
            chapter_title=chap_title,
            subject_id=subj_id,
            subject_name=subj_name,
            title=topic.title,
            status=topic.status,
            taught_date=topic.taught_date,
            # Guard summary_notes strictly by summary_shared so unshared drafts stay private.
            summary_notes=topic.summary_notes if topic.summary_shared else None,
            my_understanding_level=check.understanding_level if check is not None else None,
            my_tricky_note=check.tricky_note if check is not None else None,
        )
        for topic, chap_id, chap_title, subj_id, subj_name, check in lesson_rows
    ]

    return StudentResourcesFeedResponse(
        student_id=student.id,
        section_id=section.id,
        class_name=school_class.name,
        section_name=section.name,
        shared_lessons=shared_lessons,
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


def upsert_student_lesson_check(
    db: Session,
    *,
    student: User,
    topic_id: uuid.UUID,
    payload: UpsertLessonCheckRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> LessonCheckResponse:
    """Record or update a student's own understanding pulse for an enrolled section topic."""
    school_id = _require_school_id(student)
    assert_student_consent(
        db,
        school_id=school_id,
        student_id=student.id,
        consent_type=ConsentType.DATA_PROCESSING,
    )

    topic_row = db.execute(
        select(SyllabusTopic, SyllabusChapter)
        .join(
            SyllabusChapter,
            (SyllabusChapter.school_id == SyllabusTopic.school_id)
            & (SyllabusChapter.id == SyllabusTopic.chapter_id),
        )
        .where(SyllabusTopic.school_id == school_id, SyllabusTopic.id == topic_id)
    ).one_or_none()
    if topic_row is None:
        raise AppError(404, "SYLLABUS_TOPIC_NOT_FOUND", "Lesson topic not found.")

    topic, chapter = topic_row
    enrolled = db.execute(
        select(StudentEnrolment.id).where(
            StudentEnrolment.school_id == school_id,
            StudentEnrolment.student_id == student.id,
            StudentEnrolment.section_id == chapter.section_id,
            StudentEnrolment.status == EnrolmentStatus.ACTIVE,
        )
    ).scalar_one_or_none()
    if enrolled is None:
        raise AppError(
            403,
            "STUDENT_NOT_ENROLLED_IN_SECTION",
            "You can only submit lesson feedback for your actively enrolled section.",
        )

    existing = db.execute(
        select(LessonCheck)
        .where(
            LessonCheck.school_id == school_id,
            LessonCheck.topic_id == topic.id,
            LessonCheck.student_id == student.id,
        )
        .with_for_update()
    ).scalar_one_or_none()

    now_utc = datetime.now(UTC)
    before_state = (
        {
            "understanding_level": existing.understanding_level,
            "has_tricky_note": existing.tricky_note is not None,
        }
        if existing is not None
        else None
    )
    if existing is None:
        row = LessonCheck(
            school_id=school_id,
            topic_id=topic.id,
            student_id=student.id,
            understanding_level=payload.understanding_level,
            tricky_note=payload.tricky_note,
            submitted_at=now_utc,
        )
        db.add(row)
    else:
        existing.understanding_level = payload.understanding_level
        existing.tricky_note = payload.tricky_note
        existing.submitted_at = now_utc
        row = existing
    db.flush()

    record_audit_log(
        db,
        action="LESSON_CHECK_SUBMITTED",
        entity_type="lesson_check",
        entity_id=row.id,
        school_id=school_id,
        actor_user_id=student.id,
        actor_role=student.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state=before_state,
        after_state={
            "topic_id": topic.id,
            "understanding_level": row.understanding_level,
            "has_tricky_note": row.tricky_note is not None,
        },
    )
    db.commit()
    db.refresh(row)
    return LessonCheckResponse(
        id=row.id,
        topic_id=row.topic_id,
        student_id=row.student_id,
        understanding_level=row.understanding_level,
        tricky_note=row.tricky_note,
        submitted_at=row.submitted_at,
    )


# ---------------------------------------------------------------------------
# Parent: Approved Child Syllabus View (Zero Pending/Unshared Leaks)
# ---------------------------------------------------------------------------


def get_parent_child_syllabus(
    db: Session,
    *,
    parent: User,
    student_id: uuid.UUID,
) -> ParentChildSyllabusResponse:
    """Return approved syllabus progress strictly for an actively linked child."""
    school_id = _require_school_id(parent)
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
    enrolment = _resolve_active_student_enrolment(
        db,
        school_id=school_id,
        student_id=student.id,
    )
    if enrolment is None:
        return ParentChildSyllabusResponse(
            student_id=student.id,
            full_name=student.full_name,
            grade_level=profile.grade_level,
            section_id=None,
            class_name=None,
            section_name=None,
            academic_year_name=None,
            chapters=[],
        )

    section, school_class, academic_year = enrolment
    chapters = (
        db.execute(
            select(SyllabusChapter)
            .where(
                SyllabusChapter.school_id == school_id,
                SyllabusChapter.section_id == section.id,
            )
            .order_by(SyllabusChapter.sequence_no.asc(), SyllabusChapter.planned_start_date.asc())
        )
        .scalars()
        .all()
    )
    subject_ids = {c.subject_id for c in chapters}
    subject_names: dict[uuid.UUID, str] = {}
    if subject_ids:
        for s_id, s_name in db.execute(
            select(Subject.id, Subject.name).where(
                Subject.school_id == school_id,
                Subject.id.in_(subject_ids),
            )
        ).all():
            subject_names[s_id] = s_name

    chapter_ids = [c.id for c in chapters]
    topics_by_chap: dict[uuid.UUID, list[SyllabusTopic]] = defaultdict(list)
    if chapter_ids:
        for t in (
            db.execute(
                select(SyllabusTopic)
                .where(
                    SyllabusTopic.school_id == school_id,
                    SyllabusTopic.chapter_id.in_(chapter_ids),
                )
                .order_by(SyllabusTopic.sequence_no.asc())
            )
            .scalars()
            .all()
        ):
            topics_by_chap[t.chapter_id].append(t)

    parent_chapters: list[ParentChapterSyllabusItem] = []
    for chap in chapters:
        chap_topics = topics_by_chap.get(chap.id, [])
        done_count = sum(1 for t in chap_topics if t.status == SyllabusStatus.COMPLETED)
        # Never expose unapproved pending shift days as active SHIFTED status to parents.
        visible_chap_status = (
            SyllabusStatus.PLANNED
            if (chap.status == SyllabusStatus.SHIFTED and chap.approved_shift_days == 0)
            else chap.status
        )
        parent_chapters.append(
            ParentChapterSyllabusItem(
                chapter_id=chap.id,
                subject_id=chap.subject_id,
                subject_name=subject_names.get(chap.subject_id, "Subject"),
                term_label=chap.term_label,
                sequence_no=chap.sequence_no,
                title=chap.title,
                planned_start_date=chap.planned_start_date,
                planned_end_date=chap.planned_end_date,
                shifted_end_date=chap.shifted_end_date if chap.approved_shift_days > 0 else None,
                approved_shift_days=chap.approved_shift_days,
                actual_completed_date=chap.actual_completed_date,
                status=visible_chap_status,
                parent_notified_at=chap.parent_notified_at,
                completed_topics=done_count,
                total_topics=len(chap_topics),
                topics=[
                    ParentTopicSyllabusItem(
                        topic_id=t.id,
                        sequence_no=t.sequence_no,
                        title=t.title,
                        planned_date=t.planned_date,
                        shifted_date=t.shifted_date if chap.approved_shift_days > 0 else None,
                        taught_date=t.taught_date,
                        status=(
                            SyllabusStatus.PLANNED
                            if (
                                t.status == SyllabusStatus.SHIFTED
                                and chap.approved_shift_days == 0
                            )
                            else t.status
                        ),
                        summary_notes=t.summary_notes if t.summary_shared else None,
                    )
                    for t in chap_topics
                ],
            )
        )

    return ParentChildSyllabusResponse(
        student_id=student.id,
        full_name=student.full_name,
        grade_level=profile.grade_level,
        section_id=section.id,
        class_name=school_class.name,
        section_name=section.name,
        academic_year_name=academic_year.name,
        chapters=parent_chapters,
    )
