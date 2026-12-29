"""Parent-student linking, append-only consent ledger, and post-activation enforcement."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.auth import RefreshToken
from app.models.enums import (
    ConsentCaptureChannel,
    ConsentStatus,
    ConsentType,
    LinkStatus,
    RelationshipType,
    UserRole,
)
from app.models.governance import ParentConsent
from app.models.user import ParentStudent, StudentProfile, User
from app.schemas.onboarding import (
    AdminOfflineConsentRequest,
    ConsentHistoryResponse,
    ConsentRecordResponse,
    ConsentSummaryResponse,
    ConsentWriteResponse,
    ParentChildrenResponse,
    ParentChildSummary,
    ParentConsentDecisionRequest,
    ParentLinkSummary,
    StudentParentLinksResponse,
)
from app.services.audit import record_audit_log

PERSONAL_CONSENT_CHANNELS = frozenset(
    {ConsentCaptureChannel.MOBILE_APP, ConsentCaptureChannel.WEB_PORTAL}
)


def _to_consent_record(row: ParentConsent) -> ConsentRecordResponse:
    return ConsentRecordResponse(
        id=row.id,
        school_id=row.school_id,
        parent_id=row.parent_id,
        student_id=row.student_id,
        consent_type=row.consent_type,
        consent_version=row.consent_version,
        status=row.status,
        captured_via=row.captured_via,
        recorded_by_id=row.recorded_by_id,
        notes=row.notes,
        created_at=row.created_at,
    )


def _to_link_summary(link: ParentStudent, parent: User) -> ParentLinkSummary:
    return ParentLinkSummary(
        link_id=link.id,
        school_id=link.school_id,
        student_id=link.student_id,
        parent_id=link.parent_id,
        parent_full_name=parent.full_name,
        parent_email=parent.email,
        parent_phone=parent.phone,
        relationship_type=link.relationship_type,
        status=link.status,
        verified_by_id=link.verified_by_id,
        created_at=link.created_at,
        updated_at=link.updated_at,
    )


def _evaluate_type_from_latest(
    *,
    has_active_links: bool,
    latest_by_parent: dict[uuid.UUID, ParentConsent],
) -> tuple[bool, bool]:
    """Return (is_granted, any_parent_revoked) for one ConsentType.

    Requires at least one ACTIVE parent link and fails closed if any actively linked
    parent's latest ledger entry is REVOKED, even when another parent granted consent.
    """
    if not has_active_links:
        return False, False
    any_revoked = any(
        entry.status == ConsentStatus.REVOKED for entry in latest_by_parent.values()
    )
    if any_revoked:
        return False, True
    any_granted = any(
        entry.status == ConsentStatus.GRANTED for entry in latest_by_parent.values()
    )
    return any_granted, False


def _load_consent_state(
    db: Session,
    *,
    school_id: uuid.UUID,
    student_id: uuid.UUID,
    consent_type: ConsentType | None = None,
) -> tuple[bool, dict[ConsentType, dict[uuid.UUID, ParentConsent]]]:
    """Fetch latest consent decision per ACTIVE linked parent using DISTINCT ON ordering.

    Only ACTIVE ParentStudent links count; revoked links never grant or veto consent.
    """
    active_parent_ids = list(
        db.execute(
            select(ParentStudent.parent_id).where(
                ParentStudent.school_id == school_id,
                ParentStudent.student_id == student_id,
                ParentStudent.status == LinkStatus.ACTIVE,
            )
        ).scalars()
    )
    if not active_parent_ids:
        return False, {}

    stmt = select(ParentConsent).where(
        ParentConsent.school_id == school_id,
        ParentConsent.student_id == student_id,
        ParentConsent.parent_id.in_(active_parent_ids),
    )
    if consent_type is not None:
        stmt = (
            stmt.where(ParentConsent.consent_type == consent_type)
            .ext(distinct_on(ParentConsent.parent_id))
            .order_by(
                ParentConsent.parent_id.asc(),
                ParentConsent.created_at.desc(),
                ParentConsent.id.desc(),
            )
        )
    else:
        stmt = (
            stmt.ext(distinct_on(ParentConsent.consent_type, ParentConsent.parent_id))
            .order_by(
                ParentConsent.consent_type.asc(),
                ParentConsent.parent_id.asc(),
                ParentConsent.created_at.desc(),
                ParentConsent.id.desc(),
            )
        )

    latest_rows = list(db.execute(stmt).scalars())
    by_type: dict[ConsentType, dict[uuid.UUID, ParentConsent]] = {
        ctype: {} for ctype in ConsentType
    }
    for row in latest_rows:
        by_type[row.consent_type][row.parent_id] = row
    return True, by_type


def get_consent_summary(
    db: Session,
    *,
    school_id: uuid.UUID,
    student_id: uuid.UUID,
) -> ConsentSummaryResponse:
    """Compute effective multi-parent consent booleans across ACTIVE parent links."""
    has_active_links, by_type = _load_consent_state(
        db,
        school_id=school_id,
        student_id=student_id,
    )
    dp_granted, dp_revoked = _evaluate_type_from_latest(
        has_active_links=has_active_links,
        latest_by_parent=by_type.get(ConsentType.DATA_PROCESSING, {}),
    )
    card_granted, card_revoked = _evaluate_type_from_latest(
        has_active_links=has_active_links,
        latest_by_parent=by_type.get(ConsentType.ATTENDANCE_CARD, {}),
    )
    comm_granted, _ = _evaluate_type_from_latest(
        has_active_links=has_active_links,
        latest_by_parent=by_type.get(ConsentType.COMMUNICATIONS, {}),
    )
    return ConsentSummaryResponse(
        data_processing_granted=dp_granted,
        attendance_card_granted=card_granted,
        communications_granted=comm_granted,
        has_active_parent_link=has_active_links,
        any_parent_revoked_data_processing=dp_revoked,
        any_parent_revoked_attendance_card=card_revoked,
    )


def has_valid_consent(
    db: Session,
    *,
    school_id: uuid.UUID,
    student_id: uuid.UUID,
    consent_type: ConsentType,
) -> bool:
    """Return True when active linked parent(s) satisfy consent_type with zero revocations."""
    has_active_links, by_type = _load_consent_state(
        db,
        school_id=school_id,
        student_id=student_id,
        consent_type=consent_type,
    )
    granted, _ = _evaluate_type_from_latest(
        has_active_links=has_active_links,
        latest_by_parent=by_type.get(consent_type, {}),
    )
    return granted


def assert_student_consent(
    db: Session,
    *,
    school_id: uuid.UUID,
    student_id: uuid.UUID,
    consent_type: ConsentType,
) -> None:
    """Raise 403 CONSENT_REQUIRED when required multi-parent consent is missing or revoked."""
    if not has_valid_consent(
        db,
        school_id=school_id,
        student_id=student_id,
        consent_type=consent_type,
    ):
        raise AppError(
            403,
            "CONSENT_REQUIRED",
            f"Parental {consent_type.value} consent is missing or revoked.",
        )


def get_consent_status_flags_for_students(
    db: Session,
    *,
    school_id: uuid.UUID,
    student_ids: Sequence[uuid.UUID],
) -> dict[uuid.UUID, tuple[bool, bool, bool, bool]]:
    """Batch-evaluate (dp_granted, dp_revoked, card_granted, card_revoked) per student."""
    unique_ids = list(dict.fromkeys(student_ids))
    if not unique_ids:
        return {}

    link_rows = db.execute(
        select(ParentStudent.student_id, ParentStudent.parent_id).where(
            ParentStudent.school_id == school_id,
            ParentStudent.student_id.in_(unique_ids),
            ParentStudent.status == LinkStatus.ACTIVE,
        )
    ).all()
    active_parents_by_student: dict[uuid.UUID, set[uuid.UUID]] = {}
    for sid, pid in link_rows:
        active_parents_by_student.setdefault(sid, set()).add(pid)

    linked_student_ids = list(active_parents_by_student.keys())
    grouped: dict[uuid.UUID, dict[ConsentType, dict[uuid.UUID, ParentConsent]]] = {}
    if linked_student_ids:
        latest_rows = list(
            db.execute(
                select(ParentConsent)
                .where(
                    ParentConsent.school_id == school_id,
                    ParentConsent.student_id.in_(linked_student_ids),
                    ParentConsent.consent_type.in_(
                        [ConsentType.DATA_PROCESSING, ConsentType.ATTENDANCE_CARD]
                    ),
                )
                .ext(
                    distinct_on(
                        ParentConsent.student_id,
                        ParentConsent.consent_type,
                        ParentConsent.parent_id,
                    )
                )
                .order_by(
                    ParentConsent.student_id.asc(),
                    ParentConsent.consent_type.asc(),
                    ParentConsent.parent_id.asc(),
                    ParentConsent.created_at.desc(),
                    ParentConsent.id.desc(),
                )
            ).scalars()
        )
        for row in latest_rows:
            # Ignore historical rows authored by parents whose link has since been revoked.
            if row.parent_id not in active_parents_by_student.get(row.student_id, ()):
                continue
            student_buckets = grouped.setdefault(row.student_id, {})
            type_bucket = student_buckets.setdefault(row.consent_type, {})
            type_bucket[row.parent_id] = row

    result: dict[uuid.UUID, tuple[bool, bool, bool, bool]] = {}
    for sid in unique_ids:
        has_links = sid in active_parents_by_student
        student_buckets = grouped.get(sid, {})
        dp_granted, dp_revoked = _evaluate_type_from_latest(
            has_active_links=has_links,
            latest_by_parent=student_buckets.get(ConsentType.DATA_PROCESSING, {}),
        )
        card_granted, card_revoked = _evaluate_type_from_latest(
            has_active_links=has_links,
            latest_by_parent=student_buckets.get(ConsentType.ATTENDANCE_CARD, {}),
        )
        result[sid] = (dp_granted, dp_revoked, card_granted, card_revoked)
    return result


def get_consent_flags_for_students(
    db: Session,
    *,
    school_id: uuid.UUID,
    student_ids: Sequence[uuid.UUID],
) -> dict[uuid.UUID, tuple[bool, bool]]:
    """Batch-evaluate (DATA_PROCESSING, ATTENDANCE_CARD) consent flags for roster students."""
    status_flags = get_consent_status_flags_for_students(
        db,
        school_id=school_id,
        student_ids=student_ids,
    )
    return {
        sid: (dp_granted, card_granted)
        for sid, (dp_granted, _dp_revoked, card_granted, _card_revoked) in status_flags.items()
    }


def _suspend_student_sessions_if_consent_missing(
    db: Session,
    *,
    student: User,
    actor: User,
    trigger_action: str,
    now: datetime,
    request_id: str | None,
    ip_address: str | None,
    user_agent: str | None,
) -> int:
    """Revoke active tokens and bump token_version if DATA_PROCESSING becomes invalid."""
    if student.role != UserRole.STUDENT or student.activated_at is None:
        return 0
    if student.school_id is None:
        raise RuntimeError("Student record must belong to a school.")

    if has_valid_consent(
        db,
        school_id=student.school_id,
        student_id=student.id,
        consent_type=ConsentType.DATA_PROCESSING,
    ):
        return 0

    # Bump token_version and revoke refresh tokens immediately inside the same TX while
    # keeping activation, consent ledger, and enrollment records intact for compliance audit.
    student.token_version += 1
    revoked_res = db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id == student.id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=now, revoked_reason="CONSENT_REVOKED")
    )
    revoked_count = int(revoked_res.rowcount or 0)
    record_audit_log(
        db,
        action="STUDENT_CONSENT_ACCESS_SUSPENDED",
        entity_type="user",
        entity_id=student.id,
        school_id=student.school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=ip_address,
        user_agent=user_agent,
        after_state={
            "trigger": trigger_action,
            "token_version": student.token_version,
            "revoked_sessions": revoked_count,
        },
    )
    return revoked_count


def _get_school_student_or_404(
    db: Session,
    *,
    school_id: uuid.UUID,
    student_id: uuid.UUID,
    for_update: bool = False,
) -> User:
    """Fetch student in caller's school or raise 404 to prevent cross-tenant ID enumeration."""
    stmt = select(User).where(
        User.id == student_id,
        User.school_id == school_id,
        User.role == UserRole.STUDENT,
    )
    if for_update:
        stmt = stmt.with_for_update()
    student = db.execute(stmt).scalar_one_or_none()
    if student is None:
        raise AppError(404, "STUDENT_NOT_FOUND", "Student not found.")
    return student


def link_parent_to_student(
    db: Session,
    *,
    school_admin: User,
    student_id: uuid.UUID,
    parent_id: uuid.UUID,
    relationship_type: RelationshipType,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> ParentLinkSummary:
    """Create or re-activate a tenant-scoped ParentStudent ownership link."""
    if school_admin.school_id is None:
        raise RuntimeError("School admin user must belong to a school.")
    school_id = school_admin.school_id

    if parent_id == student_id:
        raise AppError(400, "INVALID_PARENT_LINK", "A user cannot be linked as their own parent.")

    student = _get_school_student_or_404(
        db,
        school_id=school_id,
        student_id=student_id,
        for_update=True,
    )
    parent = db.execute(
        select(User).where(
            User.id == parent_id,
            User.school_id == school_id,
            User.role == UserRole.PARENT,
        )
    ).scalar_one_or_none()
    if parent is None:
        raise AppError(404, "PARENT_NOT_FOUND", "Parent not found.")

    existing = db.execute(
        select(ParentStudent)
        .where(
            ParentStudent.school_id == school_id,
            ParentStudent.parent_id == parent.id,
            ParentStudent.student_id == student.id,
        )
        .with_for_update()
    ).scalar_one_or_none()

    if existing is not None:
        if existing.status == LinkStatus.ACTIVE:
            raise AppError(
                409,
                "PARENT_LINK_ALREADY_EXISTS",
                "Parent is already actively linked to this student.",
            )
        before = {
            "status": existing.status.value,
            "relationship_type": existing.relationship_type.value,
        }
        existing.status = LinkStatus.ACTIVE
        existing.relationship_type = relationship_type
        existing.verified_by_id = school_admin.id
        record_audit_log(
            db,
            action="PARENT_STUDENT_LINK_REACTIVATED",
            entity_type="parent_student",
            entity_id=existing.id,
            school_id=school_id,
            actor_user_id=school_admin.id,
            actor_role=school_admin.role,
            request_id=request_id,
            ip_address=client_ip,
            user_agent=user_agent,
            before_state=before,
            after_state={
                "status": LinkStatus.ACTIVE.value,
                "relationship_type": relationship_type.value,
                "parent_id": str(parent.id),
                "student_id": str(student.id),
            },
        )
        db.commit()
        db.refresh(existing)
        return _to_link_summary(existing, parent)

    link = ParentStudent(
        school_id=school_id,
        parent_id=parent.id,
        student_id=student.id,
        relationship_type=relationship_type,
        status=LinkStatus.ACTIVE,
        verified_by_id=school_admin.id,
    )
    db.add(link)
    db.flush()
    record_audit_log(
        db,
        action="PARENT_STUDENT_LINKED",
        entity_type="parent_student",
        entity_id=link.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "parent_id": str(parent.id),
            "student_id": str(student.id),
            "relationship_type": relationship_type.value,
            "status": LinkStatus.ACTIVE.value,
        },
    )
    db.commit()
    db.refresh(link)
    return _to_link_summary(link, parent)


def list_student_parent_links(
    db: Session,
    *,
    school_admin: User,
    student_id: uuid.UUID,
) -> StudentParentLinksResponse:
    """List all parent links (active and revoked) for a student in caller's school."""
    if school_admin.school_id is None:
        raise RuntimeError("School admin user must belong to a school.")
    school_id = school_admin.school_id
    _get_school_student_or_404(db, school_id=school_id, student_id=student_id)

    rows = db.execute(
        select(ParentStudent, User)
        .join(
            User,
            (User.school_id == ParentStudent.school_id) & (User.id == ParentStudent.parent_id),
        )
        .where(
            ParentStudent.school_id == school_id,
            ParentStudent.student_id == student_id,
        )
        .order_by(ParentStudent.created_at.asc(), ParentStudent.id.asc())
    ).all()
    return StudentParentLinksResponse(
        student_id=student_id,
        links=[_to_link_summary(link, parent) for link, parent in rows],
    )


def revoke_parent_student_link(
    db: Session,
    *,
    school_admin: User,
    student_id: uuid.UUID,
    parent_id: uuid.UUID,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> ParentLinkSummary:
    """Revoke a parent link and suspend activated student sessions if consent becomes missing."""
    if school_admin.school_id is None:
        raise RuntimeError("School admin user must belong to a school.")
    school_id = school_admin.school_id

    student = _get_school_student_or_404(
        db,
        school_id=school_id,
        student_id=student_id,
        for_update=True,
    )
    parent = db.execute(
        select(User).where(
            User.id == parent_id,
            User.school_id == school_id,
            User.role == UserRole.PARENT,
        )
    ).scalar_one_or_none()
    if parent is None:
        raise AppError(404, "PARENT_LINK_NOT_FOUND", "Parent-student link not found.")

    link = db.execute(
        select(ParentStudent)
        .where(
            ParentStudent.school_id == school_id,
            ParentStudent.student_id == student.id,
            ParentStudent.parent_id == parent.id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if link is None:
        raise AppError(404, "PARENT_LINK_NOT_FOUND", "Parent-student link not found.")

    if link.status == LinkStatus.REVOKED:
        raise AppError(409, "PARENT_LINK_ALREADY_REVOKED", "Parent link is already revoked.")

    now = datetime.now(UTC)
    link.status = LinkStatus.REVOKED
    link.verified_by_id = school_admin.id
    record_audit_log(
        db,
        action="PARENT_STUDENT_LINK_REVOKED",
        entity_type="parent_student",
        entity_id=link.id,
        school_id=school_id,
        actor_user_id=school_admin.id,
        actor_role=school_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state={"status": LinkStatus.ACTIVE.value},
        after_state={
            "status": LinkStatus.REVOKED.value,
            "parent_id": str(parent.id),
            "student_id": str(student.id),
        },
    )
    db.flush()

    _suspend_student_sessions_if_consent_missing(
        db,
        student=student,
        actor=school_admin,
        trigger_action="PARENT_STUDENT_LINK_REVOKED",
        now=now,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(link)
    return _to_link_summary(link, parent)


def _append_consent_entry(
    db: Session,
    *,
    school_id: uuid.UUID,
    student: User,
    link: ParentStudent,
    actor: User,
    consent_type: ConsentType,
    consent_status: ConsentStatus,
    consent_version: str,
    captured_via: ConsentCaptureChannel,
    notes: str | None,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> ConsentWriteResponse:
    """Validate offline anti-override guard, append immutable consent, and enforce withdrawal."""
    latest_entry = db.execute(
        select(ParentConsent)
        .where(
            ParentConsent.school_id == school_id,
            ParentConsent.parent_id == link.parent_id,
            ParentConsent.student_id == student.id,
            ParentConsent.consent_type == consent_type,
        )
        .order_by(ParentConsent.created_at.desc(), ParentConsent.id.desc())
        .limit(1)
    ).scalar_one_or_none()

    # Offline school paper slips can record an initial grant, but must never overwrite a
    # personal parent revocation until that parent personally submits a newer GRANTED choice
    # (even if intervening ADMIN_OFFLINE_FORM REVOKED rows were appended afterward).
    if (
        captured_via == ConsentCaptureChannel.ADMIN_OFFLINE_FORM
        and consent_status == ConsentStatus.GRANTED
    ):
        latest_personal_entry = db.execute(
            select(ParentConsent)
            .where(
                ParentConsent.school_id == school_id,
                ParentConsent.parent_id == link.parent_id,
                ParentConsent.student_id == student.id,
                ParentConsent.consent_type == consent_type,
                ParentConsent.captured_via.in_(PERSONAL_CONSENT_CHANNELS),
            )
            .order_by(ParentConsent.created_at.desc(), ParentConsent.id.desc())
            .limit(1)
        ).scalar_one_or_none()
        if (
            latest_personal_entry is not None
            and latest_personal_entry.status == ConsentStatus.REVOKED
        ):
            raise AppError(
                403,
                "PARENT_REVOCATION_OVERRIDE_FORBIDDEN",
                "An admin offline form cannot override a revocation recorded "
                "personally by a parent; only that parent can grant again.",
            )

    # Compute created_at AFTER holding the student and parent-link row locks so concurrent
    # writers never invert chronological order if PostgreSQL transaction_timestamp() ran earlier.
    now = datetime.now(UTC)
    entry_created_at = now
    if latest_entry is not None and entry_created_at <= latest_entry.created_at:
        entry_created_at = latest_entry.created_at + timedelta(microseconds=1)

    entry = ParentConsent(
        school_id=school_id,
        parent_id=link.parent_id,
        student_id=student.id,
        consent_type=consent_type,
        consent_version=consent_version,
        status=consent_status,
        captured_via=captured_via,
        recorded_by_id=actor.id,
        notes=notes,
        ip_address=client_ip[:45] if client_ip else None,
        request_id=request_id[:64] if request_id else None,
        created_at=entry_created_at,
    )
    db.add(entry)
    db.flush()

    record_audit_log(
        db,
        action="PARENT_CONSENT_RECORDED",
        entity_type="parent_consent",
        entity_id=entry.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "parent_id": str(link.parent_id),
            "student_id": str(student.id),
            "consent_type": consent_type.value,
            "consent_version": consent_version,
            "status": consent_status.value,
            "captured_via": captured_via.value,
        },
    )

    if consent_type == ConsentType.DATA_PROCESSING and consent_status == ConsentStatus.REVOKED:
        _suspend_student_sessions_if_consent_missing(
            db,
            student=student,
            actor=actor,
            trigger_action="PARENT_CONSENT_REVOKED",
            now=now,
            request_id=request_id,
            ip_address=client_ip,
            user_agent=user_agent,
        )

    db.commit()
    db.refresh(entry)
    summary = get_consent_summary(db, school_id=school_id, student_id=student.id)
    return ConsentWriteResponse(record=_to_consent_record(entry), summary=summary)


def record_consent_as_parent(
    db: Session,
    *,
    parent: User,
    student_id: uuid.UUID,
    payload: ParentConsentDecisionRequest,
    has_origin: bool,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> ConsentWriteResponse:
    """Append a parent's personal consent decision strictly for an actively linked child."""
    if parent.school_id is None:
        raise RuntimeError("Parent user must belong to a school.")
    school_id = parent.school_id

    student = db.execute(
        select(User)
        .where(
            User.id == student_id,
            User.school_id == school_id,
            User.role == UserRole.STUDENT,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if student is None:
        raise AppError(404, "CHILD_NOT_FOUND", "Student not found.")

    link = db.execute(
        select(ParentStudent)
        .where(
            ParentStudent.school_id == school_id,
            ParentStudent.parent_id == parent.id,
            ParentStudent.student_id == student.id,
            ParentStudent.status == LinkStatus.ACTIVE,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if link is None:
        raise AppError(404, "CHILD_NOT_FOUND", "Student not found.")

    channel = payload.captured_via or (
        ConsentCaptureChannel.WEB_PORTAL if has_origin else ConsentCaptureChannel.MOBILE_APP
    )
    return _append_consent_entry(
        db,
        school_id=school_id,
        student=student,
        link=link,
        actor=parent,
        consent_type=payload.consent_type,
        consent_status=payload.status,
        consent_version=payload.consent_version,
        captured_via=channel,
        notes=payload.notes,
        client_ip=client_ip,
        user_agent=user_agent,
        request_id=request_id,
    )


def record_consent_as_admin_offline(
    db: Session,
    *,
    school_admin: User,
    student_id: uuid.UUID,
    payload: AdminOfflineConsentRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> ConsentWriteResponse:
    """Append an offline signed form consent decision for an actively linked parent."""
    if school_admin.school_id is None:
        raise RuntimeError("School admin user must belong to a school.")
    school_id = school_admin.school_id

    student = _get_school_student_or_404(
        db,
        school_id=school_id,
        student_id=student_id,
        for_update=True,
    )
    link = db.execute(
        select(ParentStudent)
        .where(
            ParentStudent.school_id == school_id,
            ParentStudent.parent_id == payload.parent_id,
            ParentStudent.student_id == student.id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if link is None:
        raise AppError(404, "PARENT_LINK_NOT_FOUND", "Parent-student link not found.")
    if link.status != LinkStatus.ACTIVE:
        raise AppError(
            409,
            "PARENT_LINK_REVOKED",
            "Cannot record consent on a revoked parent-student link.",
        )

    return _append_consent_entry(
        db,
        school_id=school_id,
        student=student,
        link=link,
        actor=school_admin,
        consent_type=payload.consent_type,
        consent_status=payload.status,
        consent_version=payload.consent_version,
        captured_via=ConsentCaptureChannel.ADMIN_OFFLINE_FORM,
        notes=payload.notes,
        client_ip=client_ip,
        user_agent=user_agent,
        request_id=request_id,
    )


def get_student_consent_history_for_admin(
    db: Session,
    *,
    school_admin: User,
    student_id: uuid.UUID,
) -> ConsentHistoryResponse:
    """Return full append-only consent ledger and summary for a student in caller's school."""
    if school_admin.school_id is None:
        raise RuntimeError("School admin user must belong to a school.")
    school_id = school_admin.school_id
    _get_school_student_or_404(db, school_id=school_id, student_id=student_id)

    rows = list(
        db.execute(
            select(ParentConsent)
            .where(
                ParentConsent.school_id == school_id,
                ParentConsent.student_id == student_id,
            )
            .order_by(ParentConsent.created_at.desc(), ParentConsent.id.desc())
        ).scalars()
    )
    summary = get_consent_summary(db, school_id=school_id, student_id=student_id)
    return ConsentHistoryResponse(
        student_id=student_id,
        summary=summary,
        records=[_to_consent_record(r) for r in rows],
    )


def get_child_consent_history_for_parent(
    db: Session,
    *,
    parent: User,
    student_id: uuid.UUID,
) -> ConsentHistoryResponse:
    """Return caller parent's consent rows and child summary strictly if actively linked."""
    if parent.school_id is None:
        raise RuntimeError("Parent user must belong to a school.")
    school_id = parent.school_id

    link = db.execute(
        select(ParentStudent).where(
            ParentStudent.school_id == school_id,
            ParentStudent.parent_id == parent.id,
            ParentStudent.student_id == student_id,
            ParentStudent.status == LinkStatus.ACTIVE,
        )
    ).scalar_one_or_none()
    if link is None:
        raise AppError(404, "CHILD_NOT_FOUND", "Student not found.")

    rows = list(
        db.execute(
            select(ParentConsent)
            .where(
                ParentConsent.school_id == school_id,
                ParentConsent.student_id == student_id,
                ParentConsent.parent_id == parent.id,
            )
            .order_by(ParentConsent.created_at.desc(), ParentConsent.id.desc())
        ).scalars()
    )
    summary = get_consent_summary(db, school_id=school_id, student_id=student_id)
    return ConsentHistoryResponse(
        student_id=student_id,
        summary=summary,
        records=[_to_consent_record(r) for r in rows],
    )


def list_parent_children(
    db: Session,
    *,
    parent: User,
    limit: int = 20,
    offset: int = 0,
) -> ParentChildrenResponse:
    """List paginated actively linked children belonging to caller PARENT."""
    if parent.school_id is None:
        raise RuntimeError("Parent user must belong to a school.")
    school_id = parent.school_id

    base_stmt = (
        select(ParentStudent, User, StudentProfile)
        .join(
            User,
            (User.school_id == ParentStudent.school_id) & (User.id == ParentStudent.student_id),
        )
        .join(
            StudentProfile,
            (StudentProfile.school_id == User.school_id) & (StudentProfile.user_id == User.id),
        )
        .where(
            ParentStudent.school_id == school_id,
            ParentStudent.parent_id == parent.id,
            ParentStudent.status == LinkStatus.ACTIVE,
        )
    )
    total = int(
        db.execute(select(func.count()).select_from(base_stmt.subquery())).scalar_one()
    )
    rows = db.execute(
        base_stmt.order_by(User.full_name.asc(), User.id.asc())
        .limit(limit)
        .offset(offset)
    ).all()

    children = [
        ParentChildSummary(
            student_id=student.id,
            full_name=student.full_name,
            admission_number=profile.admission_number,
            student_card_code=profile.student_card_code,
            grade_level=profile.grade_level,
            activated=student.activated_at is not None,
            relationship_type=link.relationship_type,
            consent_summary=get_consent_summary(
                db,
                school_id=school_id,
                student_id=student.id,
            ),
        )
        for link, student, profile in rows
    ]
    return ParentChildrenResponse(
        children=children,
        total=total,
        limit=limit,
        offset=offset,
    )
