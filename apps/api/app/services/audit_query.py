"""Read services for paginated school-isolated and PII-free platform audit trails."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.governance import AuditLog
from app.models.user import User
from app.schemas.audit import (
    PlatformAuditLogItem,
    PlatformAuditLogListResponse,
    SchoolAuditLogItem,
    SchoolAuditLogListResponse,
)
from app.services.audit import redact_audit_state

# Entity types that carry classroom, attendance, enrolment, student profile, or family
# relationship data and must stay completely invisible on SUPER_ADMIN platform audit.
PLATFORM_EXCLUDED_ENTITY_TYPES = frozenset(
    {
        "academic_year",
        "school_class",
        "section",
        "student_enrolment",
        "student_profile",
        "teacher_section_assignment",
        "attendance_session",
        "attendance_record",
        "parent_student",
    }
)

PLATFORM_EXCLUDED_ACTIONS = frozenset({"CARD_SCAN_BLOCKED_CONSENT"})

# Strictly partition non-PII governance keys by entity_type (lowercase) so shared keys such
# as "status" or "reason" on attendance/enrolment rows can never pass through to SUPER_ADMIN.
PLATFORM_AUDIT_ALLOWED_KEYS_BY_ENTITY: dict[str, frozenset[str]] = {
    "school": frozenset(
        {
            "status",
            "rejection_reason",
            "identity_verified_note",
            "school_code",
            "verification_expires_at",
            "reason",
        }
    ),
    "parent_consent": frozenset(
        {
            "consent_type",
            "consent_version",
            "captured_via",
            "status",
        }
    ),
    "user": frozenset(
        {
            "role",
            "client_platform",
            "email_verified",
            "activated",
            "revoked_sessions",
            "token_version",
            "trigger",
        }
    ),
    "invite": frozenset(
        {
            "expires_at",
            "role",
            "attempt_count",
            "revoked_previous_codes",
        }
    ),
    "refresh_token": frozenset(
        {
            "client_platform",
            "revoked_tokens",
            "prior_revoked_reason",
            "revoked_family_tokens",
        }
    ),
    "password_reset_token": frozenset(
        {
            "expires_at",
            "delivery_channel",
            "revoked_sessions",
            "revoked_previous_codes",
            "attempt_count",
        }
    ),
}


def _apply_common_audit_filters(
    stmt: Any,
    *,
    action: str | None,
    entity_type: str | None,
    from_dt: datetime | None,
    to_dt: datetime | None,
) -> Any:
    """Apply shared optional action, entity_type, and UTC timestamp bounds to audit queries."""
    if action:
        stmt = stmt.where(AuditLog.action == action.strip())
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type.strip())
    if from_dt is not None:
        stmt = stmt.where(AuditLog.created_at >= from_dt)
    if to_dt is not None:
        stmt = stmt.where(AuditLog.created_at <= to_dt)
    return stmt


def _extract_non_pii_platform_metadata(row: AuditLog) -> dict[str, Any] | None:
    """Allowlist strictly non-PII governance keys scoped by entity_type and redact secrets."""
    normalized_entity = (row.entity_type or "").strip().lower()
    if (
        normalized_entity in PLATFORM_EXCLUDED_ENTITY_TYPES
        or row.action in PLATFORM_EXCLUDED_ACTIONS
    ):
        return None
    allowed_keys = PLATFORM_AUDIT_ALLOWED_KEYS_BY_ENTITY.get(normalized_entity, frozenset())
    if not allowed_keys:
        return None

    metadata: dict[str, Any] = {}
    for bucket_name, source in (("before", row.before_state), ("after", row.after_state)):
        if not isinstance(source, dict):
            continue
        filtered = {
            key: value
            for key, value in source.items()
            if key in allowed_keys
        }
        redacted = redact_audit_state(filtered)
        if redacted:
            metadata[bucket_name] = redacted
    return metadata or None


def list_school_audit_logs(
    db: Session,
    *,
    school_admin: User,
    limit: int = 20,
    offset: int = 0,
    action: str | None = None,
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
    from_dt: datetime | None = None,
    to_dt: datetime | None = None,
) -> SchoolAuditLogListResponse:
    """Return paginated redacted audit rows scoped strictly to school_admin.school_id."""
    if school_admin.school_id is None:
        raise RuntimeError("School admin user must have a non-null school_id.")
    school_id = school_admin.school_id

    base_stmt = select(AuditLog).where(AuditLog.school_id == school_id)
    base_stmt = _apply_common_audit_filters(
        base_stmt,
        action=action,
        entity_type=entity_type,
        from_dt=from_dt,
        to_dt=to_dt,
    )
    if entity_id is not None:
        base_stmt = base_stmt.where(AuditLog.entity_id == entity_id)
    if actor_user_id is not None:
        base_stmt = base_stmt.where(AuditLog.actor_user_id == actor_user_id)

    total = int(
        db.execute(select(func.count()).select_from(base_stmt.subquery())).scalar_one()
    )
    rows = list(
        db.execute(
            base_stmt.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .limit(limit)
            .offset(offset)
        ).scalars()
    )

    items = [
        SchoolAuditLogItem(
            id=row.id,
            school_id=school_id,
            actor_user_id=row.actor_user_id,
            actor_role=row.actor_role,
            action=row.action,
            entity_type=row.entity_type,
            entity_id=row.entity_id,
            request_id=row.request_id,
            ip_address=row.ip_address,
            # Re-redact on read as defense-in-depth so legacy or external rows never leak secrets.
            before_state=redact_audit_state(row.before_state),
            after_state=redact_audit_state(row.after_state),
            created_at=row.created_at,
        )
        for row in rows
    ]
    return SchoolAuditLogListResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


def list_platform_audit_logs(
    db: Session,
    *,
    limit: int = 20,
    offset: int = 0,
    school_id: uuid.UUID | None = None,
    action: str | None = None,
    entity_type: str | None = None,
    from_dt: datetime | None = None,
    to_dt: datetime | None = None,
) -> PlatformAuditLogListResponse:
    """Return paginated platform/governance audit rows with zero attendance or student data."""
    base_stmt = select(AuditLog).where(
        func.lower(AuditLog.entity_type).notin_(PLATFORM_EXCLUDED_ENTITY_TYPES),
        AuditLog.action.notin_(PLATFORM_EXCLUDED_ACTIONS),
    )
    if school_id is not None:
        base_stmt = base_stmt.where(AuditLog.school_id == school_id)
    base_stmt = _apply_common_audit_filters(
        base_stmt,
        action=action,
        entity_type=entity_type,
        from_dt=from_dt,
        to_dt=to_dt,
    )

    total = int(
        db.execute(select(func.count()).select_from(base_stmt.subquery())).scalar_one()
    )
    rows = list(
        db.execute(
            base_stmt.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .limit(limit)
            .offset(offset)
        ).scalars()
    )

    items = [
        PlatformAuditLogItem(
            id=row.id,
            school_id=row.school_id,
            action=row.action,
            entity_type=row.entity_type,
            # Only expose target UUIDs for school entities; hide user/student IDs from SUPER_ADMIN.
            school_entity_id=(
                row.entity_id if (row.entity_type or "").lower() == "school" else None
            ),
            actor_role=row.actor_role,
            request_id=row.request_id,
            # Strip before/after JSON keys down to an entity-scoped non-PII allowlist.
            metadata=_extract_non_pii_platform_metadata(row),
            created_at=row.created_at,
        )
        for row in rows
    ]
    return PlatformAuditLogListResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )
