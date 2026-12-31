"""Services for Parent Concerns, immutable Concern Updates, and Bharosa Trust SLAs."""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.academic import AcademicYear, Section, StudentEnrolment
from app.models.attendance import AttendanceSession
from app.models.enums import (
    AttendanceSessionStatus,
    ConcernCategory,
    ConcernStatus,
    ConsentType,
    EnrolmentStatus,
    SyllabusStatus,
    UserRole,
)
from app.models.homework_doubts import (
    DoubtMessage,
    DoubtThread,
    HomeworkAssignment,
    HomeworkSubmission,
)
from app.models.school import School
from app.models.syllabus import SyllabusChapter, SyllabusTopic
from app.models.trust_ops import ConcernUpdate, ParentConcern, SchoolTrustSla
from app.models.user import User
from app.schemas.trust_ops import (
    ConcernDetailResponse,
    ConcernListResponse,
    ConcernSummaryItem,
    ConcernTimelineEntry,
    CreateConcernRequest,
    ParentTrustDashboardResponse,
    SchoolTrustScorecardResponse,
    TrustSlaConfigResponse,
    TrustSlaMetricEvaluation,
    TrustSlaSettingItem,
    UpdateConcernRequest,
    UpdateTrustSlasRequest,
)
from app.services.audit import record_audit_log
from app.services.consent import assert_student_consent
from app.services.fees_ops import _assert_active_parent_link
from app.services.storage import parse_storage_key
from app.services.syllabus import _require_school_id

DEFAULT_TRUST_SLAS: tuple[tuple[str, str, str], ...] = (
    ("attendance_sla", "Daily Attendance Submitted", "90%"),
    ("syllabus_pace", "Syllabus On Track", "80%"),
    ("homework_turnaround", "Homework Checked Within 48h", "48h"),
    ("doubt_turnaround", "Student Doubts Answered Within 24h", "24h"),
    ("concern_sla", "Parent Concerns Addressed Within 24h", "24h"),
)

_IMAGE_MIME_TYPES = frozenset({"image/jpeg", "image/png"})


def _parse_numeric_target(raw: str, *, fallback: int) -> int:
    match = re.search(r"\d+", raw)
    if not match:
        return fallback
    val = int(match.group(0))
    return max(1, val)


def _validate_concern_image_key(
    storage_key: str | None,
    *,
    school_id: uuid.UUID,
    uploader_id: uuid.UUID,
) -> str | None:
    """Enforce tenant, uploader, and image-only rules for concern attachments."""
    if not storage_key:
        return None
    parsed = parse_storage_key(storage_key)
    if parsed.school_id != school_id or parsed.uploader_id != uploader_id:
        raise AppError(
            403,
            "INVALID_ATTACHMENT_OWNER",
            "Attachment must be uploaded by your own account in the same school.",
        )
    if parsed.mime_type not in _IMAGE_MIME_TYPES:
        raise AppError(
            400,
            "INVALID_CONCERN_ATTACHMENT",
            "Concerns support JPEG or PNG image attachments only.",
        )
    return parsed.storage_key


def _attachment_path(key: str | None) -> str | None:
    return f"/api/v1/attachments/content/{key}" if key else None


def _resolve_active_academic_year(
    db: Session,
    *,
    school_id: uuid.UUID,
    academic_year_id: uuid.UUID | None = None,
) -> AcademicYear:
    if academic_year_id is not None:
        yr = db.execute(
            select(AcademicYear).where(
                AcademicYear.school_id == school_id,
                AcademicYear.id == academic_year_id,
            )
        ).scalar_one_or_none()
        if yr is None:
            raise AppError(404, "ACADEMIC_YEAR_NOT_FOUND", "Academic year not found.")
        return yr

    current = db.execute(
        select(AcademicYear).where(
            AcademicYear.school_id == school_id,
            AcademicYear.is_current.is_(True),
        )
    ).scalar_one_or_none()
    if current is not None:
        return current

    latest = db.execute(
        select(AcademicYear)
        .where(AcademicYear.school_id == school_id)
        .order_by(AcademicYear.start_date.desc())
        .limit(1)
    ).scalar_one_or_none()
    if latest is None:
        raise AppError(
            404,
            "ACADEMIC_YEAR_NOT_FOUND",
            "Create an academic year before configuring Trust SLAs.",
        )
    return latest


def _effective_sla_configs(
    db: Session,
    *,
    school_id: uuid.UUID,
    academic_year_id: uuid.UUID,
) -> list[TrustSlaSettingItem]:
    saved = {
        row.metric_key: row
        for row in db.execute(
            select(SchoolTrustSla).where(
                SchoolTrustSla.school_id == school_id,
                SchoolTrustSla.academic_year_id == academic_year_id,
            )
        )
        .scalars()
        .all()
    }
    items: list[TrustSlaSettingItem] = []
    for key, default_title, default_target in DEFAULT_TRUST_SLAS:
        row = saved.get(key)
        if row is not None:
            items.append(
                TrustSlaSettingItem(
                    metric_key=row.metric_key,
                    display_title=row.display_title,
                    target_value=row.target_value,
                    is_enabled=row.is_enabled,
                    updated_at=row.updated_at,
                )
            )
        else:
            items.append(
                TrustSlaSettingItem(
                    metric_key=key,
                    display_title=default_title,
                    target_value=default_target,
                    is_enabled=True,
                    updated_at=None,
                )
            )
    return items


def _hydrate_concern_list(
    db: Session,
    *,
    school_id: uuid.UUID,
    concerns: list[ParentConcern],
) -> list[ConcernSummaryItem]:
    now_utc = datetime.now(UTC)
    user_ids: set[uuid.UUID] = set()
    for c in concerns:
        user_ids.add(c.student_id)
        user_ids.add(c.raised_by_parent_id)
        if c.assigned_to_user_id is not None:
            user_ids.add(c.assigned_to_user_id)

    names: dict[uuid.UUID, str] = {}
    if user_ids:
        for uid, full_name in db.execute(
            select(User.id, User.full_name).where(
                User.school_id == school_id,
                User.id.in_(user_ids),
            )
        ).all():
            names[uid] = full_name

    return [
        ConcernSummaryItem(
            id=c.id,
            ticket_code=c.ticket_code,
            student_id=c.student_id,
            student_name=names.get(c.student_id, "Student"),
            parent_name=names.get(c.raised_by_parent_id, "Parent"),
            category=c.category,
            subject=c.subject,
            status=c.status,
            assigned_to_user_id=c.assigned_to_user_id,
            assigned_to_name=(
                names.get(c.assigned_to_user_id) if c.assigned_to_user_id else None
            ),
            sla_due_at=c.sla_due_at,
            sla_breached=(c.status != ConcernStatus.RESOLVED and now_utc > c.sla_due_at),
            first_responded_at=c.first_responded_at,
            resolved_at=c.resolved_at,
            version=c.version,
            created_at=c.created_at,
            updated_at=c.updated_at,
        )
        for c in concerns
    ]


def _hydrate_concern_detail(
    db: Session,
    *,
    school_id: uuid.UUID,
    concern: ParentConcern,
) -> ConcernDetailResponse:
    summary = _hydrate_concern_list(db, school_id=school_id, concerns=[concern])[0]
    update_rows = db.execute(
        select(ConcernUpdate, User.full_name)
        .join(
            User,
            (User.school_id == ConcernUpdate.school_id)
            & (User.id == ConcernUpdate.actor_user_id),
        )
        .where(ConcernUpdate.school_id == school_id, ConcernUpdate.concern_id == concern.id)
        .order_by(ConcernUpdate.created_at.asc())
    ).all()

    return ConcernDetailResponse(
        id=summary.id,
        ticket_code=summary.ticket_code,
        student_id=summary.student_id,
        student_name=summary.student_name,
        parent_name=summary.parent_name,
        category=summary.category,
        subject=summary.subject,
        message_text=concern.message_text,
        attachment_download_path=_attachment_path(concern.attachment_key),
        status=summary.status,
        assigned_to_user_id=summary.assigned_to_user_id,
        assigned_to_name=summary.assigned_to_name,
        sla_due_at=summary.sla_due_at,
        sla_breached=summary.sla_breached,
        first_responded_at=summary.first_responded_at,
        resolved_at=summary.resolved_at,
        resolution_summary=concern.resolution_summary,
        version=summary.version,
        created_at=summary.created_at,
        updated_at=summary.updated_at,
        updates=[
            ConcernTimelineEntry(
                id=upd.id,
                actor_name=actor_name,
                actor_role=upd.actor_role,
                status_snapshot=upd.status_snapshot,
                note_text=upd.note_text,
                attachment_download_path=_attachment_path(upd.attachment_key),
                created_at=upd.created_at,
            )
            for upd, actor_name in update_rows
        ],
    )


def create_parent_concern(
    db: Session,
    *,
    parent: User,
    student_id: uuid.UUID,
    payload: CreateConcernRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> ConcernDetailResponse:
    """Create a parent support ticket with composite parent-child ownership & SLA deadline."""
    school_id = _require_school_id(parent)
    _assert_active_parent_link(
        db, school_id=school_id, parent_id=parent.id, student_id=student_id
    )
    assert_student_consent(
        db,
        school_id=school_id,
        student_id=student_id,
        consent_type=ConsentType.DATA_PROCESSING,
    )

    clean_attachment_key = _validate_concern_image_key(
        payload.attachment_key,
        school_id=school_id,
        uploader_id=parent.id,
    )

    # Serialize ticket numbering across concurrent parent submissions per school.
    school = db.execute(
        select(School).where(School.id == school_id).with_for_update()
    ).scalar_one_or_none()
    if school is None:
        raise AppError(404, "SCHOOL_NOT_FOUND", "School not found.")

    concern_count = int(
        db.execute(
            select(func.count(ParentConcern.id)).where(ParentConcern.school_id == school_id)
        ).scalar_one()
    )
    ticket_code = f"CON-{concern_count + 1:03d}"

    sla_hours = 24
    current_year = db.execute(
        select(AcademicYear)
        .where(AcademicYear.school_id == school_id, AcademicYear.is_current.is_(True))
        .limit(1)
    ).scalar_one_or_none()
    if current_year is not None:
        sla_row = db.execute(
            select(SchoolTrustSla).where(
                SchoolTrustSla.school_id == school_id,
                SchoolTrustSla.academic_year_id == current_year.id,
                SchoolTrustSla.metric_key == "concern_sla",
                SchoolTrustSla.is_enabled.is_(True),
            )
        ).scalar_one_or_none()
        if sla_row is not None:
            sla_hours = min(168, _parse_numeric_target(sla_row.target_value, fallback=24))

    now_utc = datetime.now(UTC)
    concern = ParentConcern(
        school_id=school_id,
        student_id=student_id,
        raised_by_parent_id=parent.id,
        ticket_code=ticket_code,
        category=payload.category,
        subject=payload.subject,
        message_text=payload.message_text,
        attachment_key=clean_attachment_key,
        status=ConcernStatus.OPEN,
        sla_due_at=now_utc + timedelta(hours=sla_hours),
        version=1,
    )
    db.add(concern)
    db.flush()

    db.add(
        ConcernUpdate(
            school_id=school_id,
            concern_id=concern.id,
            actor_user_id=parent.id,
            actor_role=parent.role,
            status_snapshot=ConcernStatus.OPEN,
            note_text=payload.message_text,
            attachment_key=clean_attachment_key,
        )
    )
    db.flush()

    record_audit_log(
        db,
        action="CONCERN_RAISED",
        entity_type="parent_concern",
        entity_id=concern.id,
        school_id=school_id,
        actor_user_id=parent.id,
        actor_role=parent.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "student_id": str(student_id),
            "parent_id": str(parent.id),
            "ticket_code": ticket_code,
            "category": payload.category.value,
        },
    )
    db.commit()
    return _hydrate_concern_detail(db, school_id=school_id, concern=concern)


def list_parent_child_concerns(
    db: Session,
    *,
    parent: User,
    student_id: uuid.UUID,
    status_filter: ConcernStatus | None,
    limit: int,
    offset: int,
) -> ConcernListResponse:
    """List concerns raised for an actively linked child with consent check."""
    school_id = _require_school_id(parent)
    _assert_active_parent_link(
        db, school_id=school_id, parent_id=parent.id, student_id=student_id
    )
    assert_student_consent(
        db,
        school_id=school_id,
        student_id=student_id,
        consent_type=ConsentType.DATA_PROCESSING,
    )

    all_rows = db.execute(
        select(ParentConcern)
        .where(
            ParentConcern.school_id == school_id,
            ParentConcern.student_id == student_id,
        )
        .order_by(ParentConcern.created_at.desc())
    ).scalars().all()

    return _build_concern_list_response(
        db,
        school_id=school_id,
        all_rows=all_rows,
        status_filter=status_filter,
        limit=limit,
        offset=offset,
    )


def get_parent_concern_detail(
    db: Session,
    *,
    parent: User,
    concern_id: uuid.UUID,
) -> ConcernDetailResponse:
    """Return concern detail & updates strictly when parent is actively linked to that child."""
    school_id = _require_school_id(parent)
    concern = db.execute(
        select(ParentConcern).where(
            ParentConcern.school_id == school_id,
            ParentConcern.id == concern_id,
        )
    ).scalar_one_or_none()
    if concern is None:
        raise AppError(404, "CONCERN_NOT_FOUND", "Concern ticket not found.")

    _assert_active_parent_link(
        db, school_id=school_id, parent_id=parent.id, student_id=concern.student_id
    )
    assert_student_consent(
        db,
        school_id=school_id,
        student_id=concern.student_id,
        consent_type=ConsentType.DATA_PROCESSING,
    )
    return _hydrate_concern_detail(db, school_id=school_id, concern=concern)


def _build_concern_list_response(
    db: Session,
    *,
    school_id: uuid.UUID,
    all_rows: list[ParentConcern],
    status_filter: ConcernStatus | None,
    limit: int,
    offset: int,
) -> ConcernListResponse:
    now_utc = datetime.now(UTC)
    open_cnt = 0
    in_progress_cnt = 0
    resolved_cnt = 0
    overdue_cnt = 0
    filtered: list[ParentConcern] = []
    for row in all_rows:
        if row.status == ConcernStatus.OPEN:
            open_cnt += 1
        elif row.status == ConcernStatus.IN_PROGRESS:
            in_progress_cnt += 1
        else:
            resolved_cnt += 1
        if row.status != ConcernStatus.RESOLVED and now_utc > row.sla_due_at:
            overdue_cnt += 1
        if status_filter is None or row.status == status_filter:
            filtered.append(row)

    page = filtered[offset : offset + limit]
    return ConcernListResponse(
        open_count=open_cnt,
        in_progress_count=in_progress_cnt,
        resolved_count=resolved_cnt,
        overdue_sla_count=overdue_cnt,
        items=_hydrate_concern_list(db, school_id=school_id, concerns=page),
        total=len(filtered),
        limit=limit,
        offset=offset,
    )


def list_staff_concerns(
    db: Session,
    *,
    actor: User,
    status_filter: ConcernStatus | None,
    category_filter: ConcernCategory | None,
    assigned_to_me: bool,
    search: str | None,
    limit: int,
    offset: int,
) -> ConcernListResponse:
    """List School Admin concerns or only assigned tickets for Teachers."""
    school_id = _require_school_id(actor)
    stmt = select(ParentConcern).where(ParentConcern.school_id == school_id)

    if actor.role == UserRole.TEACHER or assigned_to_me:
        stmt = stmt.where(ParentConcern.assigned_to_user_id == actor.id)
    if category_filter is not None:
        stmt = stmt.where(ParentConcern.category == category_filter)
    if search and search.strip():
        needle = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                ParentConcern.ticket_code.ilike(needle),
                ParentConcern.subject.ilike(needle),
            )
        )

    all_rows = db.execute(
        stmt.order_by(ParentConcern.sla_due_at.asc(), ParentConcern.created_at.desc())
    ).scalars().all()
    return _build_concern_list_response(
        db,
        school_id=school_id,
        all_rows=all_rows,
        status_filter=status_filter,
        limit=limit,
        offset=offset,
    )


def get_staff_concern_detail(
    db: Session,
    *,
    actor: User,
    concern_id: uuid.UUID,
) -> ConcernDetailResponse:
    """Inspect a school concern as School Admin or the assigned Teacher."""
    school_id = _require_school_id(actor)
    concern = db.execute(
        select(ParentConcern).where(
            ParentConcern.school_id == school_id,
            ParentConcern.id == concern_id,
        )
    ).scalar_one_or_none()
    if concern is None:
        raise AppError(404, "CONCERN_NOT_FOUND", "Concern ticket not found.")
    if actor.role == UserRole.TEACHER and concern.assigned_to_user_id != actor.id:
        raise AppError(403, "FORBIDDEN", "Teachers can view only assigned concern tickets.")
    return _hydrate_concern_detail(db, school_id=school_id, concern=concern)


def update_staff_concern(
    db: Session,
    *,
    actor: User,
    concern_id: uuid.UUID,
    payload: UpdateConcernRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> ConcernDetailResponse:
    """Assign, respond, or resolve a concern with optimistic concurrency and timeline log."""
    school_id = _require_school_id(actor)
    concern = db.execute(
        select(ParentConcern)
        .where(ParentConcern.school_id == school_id, ParentConcern.id == concern_id)
        .with_for_update()
    ).scalar_one_or_none()
    if concern is None:
        raise AppError(404, "CONCERN_NOT_FOUND", "Concern ticket not found.")

    if actor.role == UserRole.TEACHER:
        if concern.assigned_to_user_id != actor.id:
            raise AppError(403, "FORBIDDEN", "Teachers can update only assigned concerns.")
        if payload.assigned_to_user_id is not None and payload.assigned_to_user_id != actor.id:
            raise AppError(
                403,
                "FORBIDDEN",
                "Only School Admins may assign or reassign concern tickets.",
            )

    if concern.version != payload.expected_version:
        raise AppError(
            409,
            "CONCERN_VERSION_CONFLICT",
            "This concern ticket was updated by another user. Refresh and try again.",
        )

    clean_attachment_key = _validate_concern_image_key(
        payload.attachment_key,
        school_id=school_id,
        uploader_id=actor.id,
    )

    if payload.assigned_to_user_id is not None:
        assignee = db.execute(
            select(User).where(
                User.school_id == school_id,
                User.id == payload.assigned_to_user_id,
                User.role.in_([UserRole.SCHOOL_ADMIN, UserRole.TEACHER]),
                User.is_active.is_(True),
            )
        ).scalar_one_or_none()
        if assignee is None:
            raise AppError(
                404,
                "ASSIGNEE_NOT_FOUND",
                "Assigned staff member was not found in this school.",
            )
        concern.assigned_to_user_id = assignee.id

    before_status = concern.status.value
    next_status = payload.status or concern.status
    now_utc = datetime.now(UTC)

    if concern.first_responded_at is None and (
        payload.note_text is not None or next_status != ConcernStatus.OPEN
    ):
        concern.first_responded_at = now_utc

    concern.status = next_status
    if next_status == ConcernStatus.RESOLVED:
        if concern.resolved_at is None:
            concern.resolved_at = now_utc
        if payload.resolution_summary is not None:
            concern.resolution_summary = payload.resolution_summary
    elif payload.resolution_summary is not None:
        concern.resolution_summary = payload.resolution_summary
    concern.version += 1

    note_body = (
        payload.note_text
        or payload.resolution_summary
        or f"Ticket updated to {next_status.value.replace('_', ' ').title()}."
    )
    db.add(
        ConcernUpdate(
            school_id=school_id,
            concern_id=concern.id,
            actor_user_id=actor.id,
            actor_role=actor.role,
            status_snapshot=next_status,
            note_text=note_body,
            attachment_key=clean_attachment_key,
        )
    )
    db.flush()

    record_audit_log(
        db,
        action="CONCERN_UPDATED" if next_status != ConcernStatus.RESOLVED else "CONCERN_RESOLVED",
        entity_type="parent_concern",
        entity_id=concern.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state={"status": before_status},
        after_state={
            "student_id": str(concern.student_id),
            "parent_id": str(concern.raised_by_parent_id),
            "ticket_code": concern.ticket_code,
            "status": next_status.value,
        },
    )
    db.commit()
    return _hydrate_concern_detail(db, school_id=school_id, concern=concern)


def get_school_trust_slas(
    db: Session,
    *,
    actor: User,
    academic_year_id: uuid.UUID | None,
) -> TrustSlaConfigResponse:
    """Return effective SLA targets (configured or defaults) for an academic year."""
    school_id = _require_school_id(actor)
    year = _resolve_active_academic_year(
        db, school_id=school_id, academic_year_id=academic_year_id
    )
    return TrustSlaConfigResponse(
        academic_year_id=year.id,
        academic_year_name=year.name,
        items=_effective_sla_configs(db, school_id=school_id, academic_year_id=year.id),
    )


def update_school_trust_slas(
    db: Session,
    *,
    actor: User,
    payload: UpdateTrustSlasRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> TrustSlaConfigResponse:
    """Create or update School Admin SLA thresholds audited on change."""
    school_id = _require_school_id(actor)
    year = _resolve_active_academic_year(
        db, school_id=school_id, academic_year_id=payload.academic_year_id
    )

    existing = {
        row.metric_key: row
        for row in db.execute(
            select(SchoolTrustSla).where(
                SchoolTrustSla.school_id == school_id,
                SchoolTrustSla.academic_year_id == year.id,
            )
        )
        .scalars()
        .all()
    }
    for entry in payload.items:
        row = existing.get(entry.metric_key)
        if row is not None:
            row.display_title = entry.display_title
            row.target_value = entry.target_value
            row.is_enabled = entry.is_enabled
            row.updated_by_id = actor.id
        else:
            db.add(
                SchoolTrustSla(
                    school_id=school_id,
                    academic_year_id=year.id,
                    metric_key=entry.metric_key,
                    display_title=entry.display_title,
                    target_value=entry.target_value,
                    is_enabled=entry.is_enabled,
                    updated_by_id=actor.id,
                )
            )
    db.flush()
    record_audit_log(
        db,
        action="TRUST_SLA_UPDATED",
        entity_type="school_trust_sla",
        entity_id=year.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={"metrics_updated": len(payload.items)},
    )
    db.commit()
    return TrustSlaConfigResponse(
        academic_year_id=year.id,
        academic_year_name=year.name,
        items=_effective_sla_configs(db, school_id=school_id, academic_year_id=year.id),
    )


def _compute_trust_metrics(
    db: Session,
    *,
    school: School,
    academic_year: AcademicYear,
    section_ids: list[uuid.UUID] | None,
    student_id: uuid.UUID | None,
    concern_assignee_id: uuid.UUID | None,
) -> list[TrustSlaMetricEvaluation]:
    """Evaluate enabled Trust SLAs strictly from real operational timestamps and counts."""
    school_id = school.id
    now_utc = datetime.now(UTC)
    today_local = datetime.now(ZoneInfo(school.timezone)).date()
    configs = [
        cfg
        for cfg in _effective_sla_configs(
            db, school_id=school_id, academic_year_id=academic_year.id
        )
        if cfg.is_enabled
    ]

    evaluations: list[TrustSlaMetricEvaluation] = []
    for cfg in configs:
        if cfg.metric_key == "attendance_sla":
            target_pct = min(100, _parse_numeric_target(cfg.target_value, fallback=90))
            sess_stmt = select(AttendanceSession).where(
                AttendanceSession.school_id == school_id,
                AttendanceSession.academic_year_id == academic_year.id,
                AttendanceSession.attendance_date <= today_local,
            )
            if section_ids is not None:
                sess_stmt = sess_stmt.where(
                    AttendanceSession.section_id.in_(section_ids or [uuid.UUID(int=0)])
                )
            sessions = db.execute(sess_stmt).scalars().all()
            if not sessions:
                evaluations.append(
                    TrustSlaMetricEvaluation(
                        metric_key=cfg.metric_key,
                        display_title=cfg.display_title,
                        target_label=cfg.target_value,
                        actual_label="No sessions recorded yet",
                        compliance_percent=None,
                        sample_count=0,
                        met=True,
                        status_tag="NO_DATA",
                    )
                )
            else:
                submitted = sum(
                    1
                    for s in sessions
                    if s.status
                    in (AttendanceSessionStatus.SUBMITTED, AttendanceSessionStatus.LOCKED)
                )
                pct = round((submitted / len(sessions)) * 100)
                met = pct >= target_pct
                evaluations.append(
                    TrustSlaMetricEvaluation(
                        metric_key=cfg.metric_key,
                        display_title=cfg.display_title,
                        target_label=cfg.target_value,
                        actual_label=f"{submitted}/{len(sessions)} sessions finalized ({pct}%)",
                        compliance_percent=pct,
                        sample_count=len(sessions),
                        met=met,
                        status_tag="MET" if met else "DELAYED",
                    )
                )

        elif cfg.metric_key == "syllabus_pace":
            target_pct = min(100, _parse_numeric_target(cfg.target_value, fallback=80))
            topic_stmt = (
                select(SyllabusTopic, SyllabusChapter.pending_shift_days)
                .join(
                    SyllabusChapter,
                    (SyllabusChapter.school_id == SyllabusTopic.school_id)
                    & (SyllabusChapter.id == SyllabusTopic.chapter_id),
                )
                .where(
                    SyllabusTopic.school_id == school_id,
                    SyllabusTopic.planned_date <= today_local,
                )
            )
            if section_ids is not None:
                topic_stmt = topic_stmt.where(
                    SyllabusChapter.section_id.in_(section_ids or [uuid.UUID(int=0)])
                )
            topic_rows = db.execute(topic_stmt).all()
            if not topic_rows:
                evaluations.append(
                    TrustSlaMetricEvaluation(
                        metric_key=cfg.metric_key,
                        display_title=cfg.display_title,
                        target_label=cfg.target_value,
                        actual_label="No scheduled topics due yet",
                        compliance_percent=None,
                        sample_count=0,
                        met=True,
                        status_tag="NO_DATA",
                    )
                )
            else:
                on_track = sum(
                    1
                    for topic, pending_days in topic_rows
                    if topic.status == SyllabusStatus.COMPLETED and pending_days <= 0
                )
                pct = round((on_track / len(topic_rows)) * 100)
                met = pct >= target_pct
                evaluations.append(
                    TrustSlaMetricEvaluation(
                        metric_key=cfg.metric_key,
                        display_title=cfg.display_title,
                        target_label=cfg.target_value,
                        actual_label=f"{on_track}/{len(topic_rows)} due topics on track ({pct}%)",
                        compliance_percent=pct,
                        sample_count=len(topic_rows),
                        met=met,
                        status_tag="MET" if met else "DELAYED",
                    )
                )

        elif cfg.metric_key == "homework_turnaround":
            target_hours = _parse_numeric_target(cfg.target_value, fallback=48)
            hw_stmt = (
                select(HomeworkSubmission)
                .join(
                    HomeworkAssignment,
                    (HomeworkAssignment.school_id == HomeworkSubmission.school_id)
                    & (HomeworkAssignment.id == HomeworkSubmission.homework_id),
                )
                .where(HomeworkSubmission.school_id == school_id)
            )
            if section_ids is not None:
                hw_stmt = hw_stmt.where(
                    HomeworkAssignment.section_id.in_(section_ids or [uuid.UUID(int=0)])
                )
            if student_id is not None:
                hw_stmt = hw_stmt.where(HomeworkSubmission.student_id == student_id)
            subs = db.execute(hw_stmt).scalars().all()
            eligible = [
                s
                for s in subs
                if s.graded_at is not None
                or now_utc > s.submitted_at + timedelta(hours=target_hours)
            ]
            if not eligible:
                evaluations.append(
                    TrustSlaMetricEvaluation(
                        metric_key=cfg.metric_key,
                        display_title=cfg.display_title,
                        target_label=cfg.target_value,
                        actual_label="No overdue or checked homework yet",
                        compliance_percent=None,
                        sample_count=0,
                        met=True,
                        status_tag="NO_DATA",
                    )
                )
            else:
                on_time = sum(
                    1
                    for s in eligible
                    if s.graded_at is not None
                    and s.graded_at <= s.submitted_at + timedelta(hours=target_hours)
                )
                pct = round((on_time / len(eligible)) * 100)
                met = pct >= 80
                evaluations.append(
                    TrustSlaMetricEvaluation(
                        metric_key=cfg.metric_key,
                        display_title=cfg.display_title,
                        target_label=cfg.target_value,
                        actual_label=(
                            f"{on_time}/{len(eligible)} checked within {target_hours}h ({pct}%)"
                        ),
                        compliance_percent=pct,
                        sample_count=len(eligible),
                        met=met,
                        status_tag="MET" if met else "DELAYED",
                    )
                )

        elif cfg.metric_key == "doubt_turnaround":
            target_hours = _parse_numeric_target(cfg.target_value, fallback=24)
            doubt_stmt = select(DoubtThread).where(DoubtThread.school_id == school_id)
            if section_ids is not None:
                doubt_stmt = doubt_stmt.where(
                    DoubtThread.section_id.in_(section_ids or [uuid.UUID(int=0)])
                )
            if student_id is not None:
                doubt_stmt = doubt_stmt.where(DoubtThread.student_id == student_id)
            threads = db.execute(doubt_stmt).scalars().all()
            first_reply_by_thread: dict[uuid.UUID, datetime] = {}
            if threads:
                thread_ids = [t.id for t in threads]
                reply_rows = db.execute(
                    select(
                        DoubtMessage.thread_id,
                        func.min(DoubtMessage.created_at),
                    )
                    .where(
                        DoubtMessage.school_id == school_id,
                        DoubtMessage.thread_id.in_(thread_ids),
                        DoubtMessage.sender_role.in_(
                            [UserRole.TEACHER, UserRole.SCHOOL_ADMIN]
                        ),
                    )
                    .group_by(DoubtMessage.thread_id)
                ).all()
                first_reply_by_thread = {tid: ts for tid, ts in reply_rows if ts is not None}

            answered_by_thread = {
                t.id: (first_reply_by_thread.get(t.id) or t.resolved_at)
                for t in threads
            }

            eligible = [
                t
                for t in threads
                if answered_by_thread.get(t.id) is not None
                or now_utc > t.created_at + timedelta(hours=target_hours)
            ]
            if not eligible:
                evaluations.append(
                    TrustSlaMetricEvaluation(
                        metric_key=cfg.metric_key,
                        display_title=cfg.display_title,
                        target_label=cfg.target_value,
                        actual_label="No doubts awaiting SLA yet",
                        compliance_percent=None,
                        sample_count=0,
                        met=True,
                        status_tag="NO_DATA",
                    )
                )
            else:
                on_time = 0
                for t in eligible:
                    answered_at = answered_by_thread.get(t.id)
                    if answered_at is not None and answered_at <= t.created_at + timedelta(
                        hours=target_hours
                    ):
                        on_time += 1
                pct = round((on_time / len(eligible)) * 100)
                met = pct >= 80
                evaluations.append(
                    TrustSlaMetricEvaluation(
                        metric_key=cfg.metric_key,
                        display_title=cfg.display_title,
                        target_label=cfg.target_value,
                        actual_label=(
                            f"{on_time}/{len(eligible)} answered within {target_hours}h ({pct}%)"
                        ),
                        compliance_percent=pct,
                        sample_count=len(eligible),
                        met=met,
                        status_tag="MET" if met else "DELAYED",
                    )
                )

        elif cfg.metric_key == "concern_sla":
            target_hours = _parse_numeric_target(cfg.target_value, fallback=24)
            concern_stmt = select(ParentConcern).where(ParentConcern.school_id == school_id)
            if student_id is not None:
                concern_stmt = concern_stmt.where(ParentConcern.student_id == student_id)
            if concern_assignee_id is not None:
                concern_stmt = concern_stmt.where(
                    ParentConcern.assigned_to_user_id == concern_assignee_id
                )
            concerns = db.execute(concern_stmt).scalars().all()
            eligible = [
                c
                for c in concerns
                if c.first_responded_at is not None
                or c.status == ConcernStatus.RESOLVED
                or now_utc > c.sla_due_at
            ]
            if not eligible:
                evaluations.append(
                    TrustSlaMetricEvaluation(
                        metric_key=cfg.metric_key,
                        display_title=cfg.display_title,
                        target_label=cfg.target_value,
                        actual_label="No concerns past target window",
                        compliance_percent=None,
                        sample_count=0,
                        met=True,
                        status_tag="NO_DATA",
                    )
                )
            else:
                on_time = sum(
                    1
                    for c in eligible
                    if (
                        c.first_responded_at is not None
                        and c.first_responded_at <= c.created_at + timedelta(hours=target_hours)
                    )
                    or (
                        c.resolved_at is not None
                        and c.resolved_at <= c.sla_due_at
                    )
                )
                pct = round((on_time / len(eligible)) * 100)
                met = pct >= 80
                evaluations.append(
                    TrustSlaMetricEvaluation(
                        metric_key=cfg.metric_key,
                        display_title=cfg.display_title,
                        target_label=cfg.target_value,
                        actual_label=f"{on_time}/{len(eligible)} responded on time ({pct}%)",
                        compliance_percent=pct,
                        sample_count=len(eligible),
                        met=met,
                        status_tag="MET" if met else "DELAYED",
                    )
                )

    # Place delayed commitments at the top so unmet promises stand out immediately.
    order_weight = {"DELAYED": 0, "MET": 1, "NO_DATA": 2}
    evaluations.sort(key=lambda item: order_weight[item.status_tag])
    return evaluations


def get_parent_child_trust_dashboard(
    db: Session,
    *,
    parent: User,
    student_id: uuid.UUID,
) -> ParentTrustDashboardResponse:
    """Compute child-scoped Bharosa Trust SLA scorecard from real school logs."""
    school_id = _require_school_id(parent)
    school = db.get(School, school_id)
    if school is None:
        raise AppError(404, "SCHOOL_NOT_FOUND", "School not found.")

    _assert_active_parent_link(
        db, school_id=school_id, parent_id=parent.id, student_id=student_id
    )
    assert_student_consent(
        db,
        school_id=school_id,
        student_id=student_id,
        consent_type=ConsentType.DATA_PROCESSING,
    )

    child = db.execute(
        select(User).where(User.school_id == school_id, User.id == student_id)
    ).scalar_one_or_none()
    if child is None:
        raise AppError(404, "STUDENT_NOT_FOUND", "Student not found.")

    year = _resolve_active_academic_year(db, school_id=school_id)
    enrol_section = db.execute(
        select(StudentEnrolment.section_id).where(
            StudentEnrolment.school_id == school_id,
            StudentEnrolment.academic_year_id == year.id,
            StudentEnrolment.student_id == student_id,
            StudentEnrolment.status == EnrolmentStatus.ACTIVE,
        )
    ).scalar_one_or_none()
    section_ids = [enrol_section] if enrol_section is not None else []

    metrics = _compute_trust_metrics(
        db,
        school=school,
        academic_year=year,
        section_ids=section_ids,
        student_id=student_id,
        concern_assignee_id=None,
    )
    evaluated = [m for m in metrics if m.status_tag != "NO_DATA"]
    met_count = sum(1 for m in evaluated if m.met)
    return ParentTrustDashboardResponse(
        student_id=student_id,
        full_name=child.full_name,
        academic_year_name=year.name,
        met_count=met_count,
        evaluated_count=len(evaluated),
        summary_label=f"{met_count}/{len(evaluated)} Met" if evaluated else "No data logged yet",
        metrics=metrics,
    )


def get_school_trust_scorecard(
    db: Session,
    *,
    actor: User,
    academic_year_id: uuid.UUID | None,
) -> SchoolTrustScorecardResponse:
    """Compute live SLA compliance across the school or scoped to one teacher."""
    school_id = _require_school_id(actor)
    school = db.get(School, school_id)
    if school is None:
        raise AppError(404, "SCHOOL_NOT_FOUND", "School not found.")
    year = _resolve_active_academic_year(
        db, school_id=school_id, academic_year_id=academic_year_id
    )

    section_ids: list[uuid.UUID] | None = None
    concern_assignee: uuid.UUID | None = None
    if actor.role == UserRole.TEACHER:
        section_ids = list(
            db.execute(
                select(Section.id)
                .where(
                    Section.school_id == school_id,
                    Section.academic_year_id == year.id,
                )
            )
            .scalars()
            .all()
        )
        # Filter sections further to active assignments for this teacher.
        from app.models.academic import TeacherSectionAssignment
        from app.models.syllabus import SectionSubjectAssignment

        class_secs = set(
            db.execute(
                select(TeacherSectionAssignment.section_id).where(
                    TeacherSectionAssignment.school_id == school_id,
                    TeacherSectionAssignment.teacher_id == actor.id,
                    TeacherSectionAssignment.is_active.is_(True),
                )
            )
            .scalars()
            .all()
        )
        subj_secs = set(
            db.execute(
                select(SectionSubjectAssignment.section_id).where(
                    SectionSubjectAssignment.school_id == school_id,
                    SectionSubjectAssignment.teacher_id == actor.id,
                    SectionSubjectAssignment.is_active.is_(True),
                )
            )
            .scalars()
            .all()
        )
        assigned_set = class_secs | subj_secs
        section_ids = [sid for sid in section_ids if sid in assigned_set]
        concern_assignee = actor.id

    metrics = _compute_trust_metrics(
        db,
        school=school,
        academic_year=year,
        section_ids=section_ids,
        student_id=None,
        concern_assignee_id=concern_assignee,
    )
    evaluated = [m for m in metrics if m.status_tag != "NO_DATA"]
    met_count = sum(1 for m in evaluated if m.met)
    return SchoolTrustScorecardResponse(
        academic_year_id=year.id,
        academic_year_name=year.name,
        met_count=met_count,
        evaluated_count=len(evaluated),
        metrics=metrics,
    )
