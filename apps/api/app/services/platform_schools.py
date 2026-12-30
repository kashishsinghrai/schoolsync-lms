"""Platform SUPER_ADMIN school review, approval, rejection, suspension, and reactivation."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.db.query_utils import escape_like_pattern
from app.models.auth import RefreshToken
from app.models.enums import SchoolStatus, UserRole
from app.models.school import School
from app.models.user import User
from app.schemas.platform import (
    PlatformSchoolListResponse,
    PlatformSchoolSummary,
    SchoolRoleCounts,
)
from app.services.audit import record_audit_log
from app.services.school_registration import expire_unverified_school_if_needed


def _build_school_summary(
    school: School,
    *,
    admin_email_verified: bool,
    counts: SchoolRoleCounts,
    now: datetime,
) -> PlatformSchoolSummary:
    """Build strictly non-PII school metadata summary for SUPER_ADMIN responses."""
    verification_expired = (
        school.status == SchoolStatus.PENDING_APPROVAL
        and not admin_email_verified
        and school.verification_expires_at is not None
        and school.verification_expires_at < now
    )
    return PlatformSchoolSummary(
        id=school.id,
        name=school.name,
        code=school.code,
        board=school.board,
        city=school.city,
        state=school.state,
        status=school.status,
        admin_email_verified=admin_email_verified,
        verification_expires_at=school.verification_expires_at,
        verification_expired=verification_expired,
        approved_at=school.approved_at,
        rejection_reason=school.rejection_reason,
        identity_verified_note=school.identity_verified_note,
        created_at=school.created_at,
        counts=counts,
    )


def _fetch_school_summary_details(
    db: Session,
    school_ids: list[uuid.UUID],
) -> tuple[dict[uuid.UUID, bool], dict[uuid.UUID, SchoolRoleCounts]]:
    """Aggregate admin verification flag and per-role counts without querying PII."""
    if not school_ids:
        return {}, {}

    verified_rows = db.execute(
        select(
            User.school_id,
            func.bool_or(User.email_verified_at.is_not(None)),
        )
        .where(User.school_id.in_(school_ids), User.role == UserRole.SCHOOL_ADMIN)
        .group_by(User.school_id)
    ).all()
    verified_map = {sid: bool(flag) for sid, flag in verified_rows if sid is not None}

    count_rows = db.execute(
        select(User.school_id, User.role, func.count())
        .where(User.school_id.in_(school_ids))
        .group_by(User.school_id, User.role)
    ).all()

    counts_map: dict[uuid.UUID, dict[UserRole, int]] = {sid: {} for sid in school_ids}
    for sid, role, count in count_rows:
        if sid is not None:
            counts_map[sid][role] = int(count)

    role_counts = {
        sid: SchoolRoleCounts(
            admins=counts.get(UserRole.SCHOOL_ADMIN, 0),
            teachers=counts.get(UserRole.TEACHER, 0),
            parents=counts.get(UserRole.PARENT, 0),
            students=counts.get(UserRole.STUDENT, 0),
        )
        for sid, counts in counts_map.items()
    }
    return verified_map, role_counts


def _get_school_summary_single(db: Session, school: School, now: datetime) -> PlatformSchoolSummary:
    """Load verification flag and role counts for one school without querying user PII."""
    verified_map, role_counts = _fetch_school_summary_details(db, [school.id])
    return _build_school_summary(
        school,
        admin_email_verified=verified_map.get(school.id, False),
        counts=role_counts.get(school.id, SchoolRoleCounts()),
        now=now,
    )


def list_platform_schools(
    db: Session,
    *,
    status_filter: SchoolStatus | None,
    q: str | None = None,
    sort: Literal["newest", "oldest"] = "newest",
    limit: int,
    offset: int,
) -> PlatformSchoolListResponse:
    """List schools with aggregate counts, escaped name/code search, and ordering."""
    now = datetime.now(UTC)

    count_stmt = select(func.count()).select_from(School)
    items_stmt = select(School)
    if status_filter is not None:
        count_stmt = count_stmt.where(School.status == status_filter)
        items_stmt = items_stmt.where(School.status == status_filter)

    pattern = escape_like_pattern(q)
    if pattern is not None:
        search_clause = or_(
            School.name.ilike(pattern, escape="\\"),
            School.code.ilike(pattern, escape="\\"),
        )
        count_stmt = count_stmt.where(search_clause)
        items_stmt = items_stmt.where(search_clause)

    order_clauses = (
        (School.created_at.asc(), School.id.asc())
        if sort == "oldest"
        else (School.created_at.desc(), School.id.desc())
    )

    total = int(db.execute(count_stmt).scalar_one())
    schools = list(
        db.execute(
            items_stmt.order_by(*order_clauses)
            .limit(limit)
            .offset(offset)
        ).scalars()
    )

    verified_map, role_counts = _fetch_school_summary_details(
        db, [school.id for school in schools]
    )
    items = [
        _build_school_summary(
            school,
            admin_email_verified=verified_map.get(school.id, False),
            counts=role_counts.get(school.id, SchoolRoleCounts()),
            now=now,
        )
        for school in schools
    ]
    return PlatformSchoolListResponse(items=items, total=total, limit=limit, offset=offset)


def approve_school(
    db: Session,
    *,
    school_id: uuid.UUID,
    super_admin: User,
    identity_verified_note: str | None,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> PlatformSchoolSummary:
    """Approve a pending school using SELECT ... FOR UPDATE row locking."""
    now = datetime.now(UTC)
    school = db.execute(
        select(School).where(School.id == school_id).with_for_update()
    ).scalar_one_or_none()
    if school is None:
        raise AppError(404, "SCHOOL_NOT_FOUND", "School was not found.")

    if school.status != SchoolStatus.PENDING_APPROVAL:
        raise AppError(
            409,
            "INVALID_SCHOOL_STATUS",
            f"Cannot approve school with status {school.status.value}.",
        )

    admin_user = db.execute(
        select(User)
        .where(User.school_id == school.id, User.role == UserRole.SCHOOL_ADMIN)
        .order_by(User.created_at.asc(), User.id.asc())
        .limit(1)
        .with_for_update()
    ).scalar_one_or_none()

    admin_verified = admin_user is not None and admin_user.email_verified_at is not None
    if not admin_verified:
        if expire_unverified_school_if_needed(
            db,
            school=school,
            admin_user=admin_user,
            now=now,
            request_id=request_id,
            ip_address=client_ip,
            user_agent=user_agent,
        ):
            db.commit()
            raise AppError(
                400,
                "REGISTRATION_EXPIRED",
                "Unverified school registration expired after 24 hours.",
            )
        if not identity_verified_note:
            raise AppError(
                400,
                "ADMIN_EMAIL_NOT_VERIFIED",
                "Initial school admin email is not verified and no offline note was provided.",
            )

    before_status = school.status.value
    school.status = SchoolStatus.APPROVED
    school.approved_by_id = super_admin.id
    school.approved_at = now
    school.identity_verified_note = identity_verified_note
    school.verification_expires_at = None

    record_audit_log(
        db,
        action="SCHOOL_APPROVED",
        entity_type="school",
        entity_id=school.id,
        school_id=school.id,
        actor_user_id=super_admin.id,
        actor_role=super_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state={"status": before_status},
        after_state={
            "status": school.status.value,
            "identity_verified_note": school.identity_verified_note,
        },
    )
    db.commit()
    return _get_school_summary_single(db, school, now)


def reject_school(
    db: Session,
    *,
    school_id: uuid.UUID,
    super_admin: User,
    rejection_reason: str,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> PlatformSchoolSummary:
    """Reject a pending school with row lock and release its school code."""
    now = datetime.now(UTC)
    school = db.execute(
        select(School).where(School.id == school_id).with_for_update()
    ).scalar_one_or_none()
    if school is None:
        raise AppError(404, "SCHOOL_NOT_FOUND", "School was not found.")

    if school.status != SchoolStatus.PENDING_APPROVAL:
        raise AppError(
            409,
            "INVALID_SCHOOL_STATUS",
            f"Cannot reject school with status {school.status.value}.",
        )

    before_status = school.status.value
    school.status = SchoolStatus.REJECTED
    school.rejection_reason = rejection_reason
    school.approved_by_id = super_admin.id
    school.approved_at = now
    school.verification_expires_at = None

    record_audit_log(
        db,
        action="SCHOOL_REJECTED",
        entity_type="school",
        entity_id=school.id,
        school_id=school.id,
        actor_user_id=super_admin.id,
        actor_role=super_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state={"status": before_status},
        after_state={
            "status": school.status.value,
            "rejection_reason": school.rejection_reason,
        },
    )
    db.commit()
    return _get_school_summary_single(db, school, now)


def _lock_school_for_transition(
    db: Session,
    *,
    school_id: uuid.UUID,
    expected_status: SchoolStatus,
    action_label: str,
) -> School:
    """Acquire a FOR UPDATE row lock on School and verify its expected starting status."""
    school = db.execute(
        select(School).where(School.id == school_id).with_for_update()
    ).scalar_one_or_none()
    if school is None:
        raise AppError(404, "SCHOOL_NOT_FOUND", "School was not found.")

    if school.status != expected_status:
        raise AppError(
            409,
            "INVALID_SCHOOL_STATUS",
            f"Cannot {action_label} school with status {school.status.value}.",
        )
    return school


def suspend_school(
    db: Session,
    *,
    school_id: uuid.UUID,
    super_admin: User,
    reason: str,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> PlatformSchoolSummary:
    """Suspend an approved school, bump users.token_version, and revoke refresh tokens."""
    now = datetime.now(UTC)
    school = _lock_school_for_transition(
        db,
        school_id=school_id,
        expected_status=SchoolStatus.APPROVED,
        action_label="suspend",
    )

    # Lock school users in deterministic User.id order to avoid deadlocks while bumping
    # token_version to cut off all active school JWTs immediately.
    school_users = list(
        db.execute(
            select(User)
            .where(User.school_id == school.id)
            .order_by(User.id.asc())
            .with_for_update()
        ).scalars()
    )
    for school_user in school_users:
        school_user.token_version += 1

    revoked_result = db.execute(
        update(RefreshToken)
        .where(RefreshToken.school_id == school.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now, revoked_reason="SCHOOL_SUSPENDED")
    )

    before_status = school.status.value
    school.status = SchoolStatus.SUSPENDED
    school.rejection_reason = reason

    record_audit_log(
        db,
        action="SCHOOL_SUSPENDED",
        entity_type="school",
        entity_id=school.id,
        school_id=school.id,
        actor_user_id=super_admin.id,
        actor_role=super_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state={"status": before_status},
        after_state={
            "status": school.status.value,
            "rejection_reason": school.rejection_reason,
            "invalidated_users": len(school_users),
            "revoked_refresh_tokens": revoked_result.rowcount or 0,
        },
    )
    db.commit()
    return _get_school_summary_single(db, school, now)


def reactivate_school(
    db: Session,
    *,
    school_id: uuid.UUID,
    super_admin: User,
    reason: str,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> PlatformSchoolSummary:
    """Reactivate a suspended school with row lock while keeping prior sessions revoked."""
    now = datetime.now(UTC)
    school = _lock_school_for_transition(
        db,
        school_id=school_id,
        expected_status=SchoolStatus.SUSPENDED,
        action_label="reactivate",
    )

    before_status = school.status.value
    school.status = SchoolStatus.APPROVED
    # Clear suspension reason on the active school record while preserving history in AuditLog.
    # Prior token_version bumps and revoked refresh tokens stay intact so users must sign in fresh.
    school.rejection_reason = None

    record_audit_log(
        db,
        action="SCHOOL_REACTIVATED",
        entity_type="school",
        entity_id=school.id,
        school_id=school.id,
        actor_user_id=super_admin.id,
        actor_role=super_admin.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state={"status": before_status},
        after_state={
            "status": school.status.value,
            "reason": reason,
        },
    )
    db.commit()
    return _get_school_summary_single(db, school, now)
