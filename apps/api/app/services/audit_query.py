"""Read services for paginated school-isolated and PII-free platform audit trails."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.academic import StudentEnrolment
from app.models.attendance import AttendanceRecord
from app.models.auth import Invite, PasswordResetToken
from app.models.enums import UserRole
from app.models.governance import AuditLog, ParentConsent
from app.models.user import ParentStudent, User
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
        "subject",
        "section_subject_assignment",
        "calendar_event",
        "syllabus_chapter",
        "syllabus_topic",
        "learning_resource",
        "lesson_check",
        "homework_assignment",
        "homework_submission",
        "doubt_thread",
        "doubt_message",
        "question_bank_item",
        "quiz",
        "quiz_question",
        "quiz_attempt",
        "question_paper",
        "question_paper_item",
        "assessment",
        "student_mark",
        "report_card_note",
        "fee_structure",
        "student_fee_invoice",
        "fee_payment",
        "parent_concern",
        "concern_update",
        "school_trust_sla",
        "mind_map",
        "prediction_model_paper",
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


def _parse_optional_uuid(value: object) -> uuid.UUID | None:
    if isinstance(value, uuid.UUID):
        return value
    if isinstance(value, str) and value:
        try:
            return uuid.UUID(value)
        except ValueError:
            return None
    return None


def _extract_state_uuid(row: AuditLog, key: str) -> uuid.UUID | None:
    for bucket in (row.after_state, row.before_state):
        if isinstance(bucket, dict):
            parsed = _parse_optional_uuid(bucket.get(key))
            if parsed is not None:
                return parsed
    return None


def _hydrate_school_audit_actor_names(
    db: Session,
    *,
    school_id: uuid.UUID,
    rows: list[AuditLog],
) -> dict[uuid.UUID, tuple[str | None, str | None]]:
    """Resolve school-scoped student and parent display names per audit entry in batches."""
    if not rows:
        return {}

    per_row_student_id: dict[uuid.UUID, uuid.UUID] = {}
    per_row_parent_id: dict[uuid.UUID, uuid.UUID] = {}

    consent_ids: set[uuid.UUID] = set()
    link_ids: set[uuid.UUID] = set()
    enrolment_ids: set[uuid.UUID] = set()
    attendance_ids: set[uuid.UUID] = set()
    invite_ids: set[uuid.UUID] = set()
    reset_token_ids: set[uuid.UUID] = set()
    direct_user_ids: set[uuid.UUID] = set()

    for row in rows:
        sid = _extract_state_uuid(row, "student_id")
        pid = _extract_state_uuid(row, "parent_id")
        if sid is not None:
            per_row_student_id[row.id] = sid
        if pid is not None:
            per_row_parent_id[row.id] = pid

        etype = (row.entity_type or "").lower()
        if etype in {"user", "student_profile"} and row.entity_id is not None:
            direct_user_ids.add(row.entity_id)
        elif (
            etype == "parent_consent"
            and row.entity_id is not None
            and (sid is None or pid is None)
        ):
            consent_ids.add(row.entity_id)
        elif (
            etype == "parent_student"
            and row.entity_id is not None
            and (sid is None or pid is None)
        ):
            link_ids.add(row.entity_id)
        elif etype == "student_enrolment" and row.entity_id is not None and sid is None:
            enrolment_ids.add(row.entity_id)
        elif etype == "attendance_record" and row.entity_id is not None and sid is None:
            attendance_ids.add(row.entity_id)
        elif etype == "invite" and row.entity_id is not None:
            invite_ids.add(row.entity_id)
        elif etype == "password_reset_token" and row.entity_id is not None:
            reset_token_ids.add(row.entity_id)

        if row.actor_user_id is not None:
            if row.actor_role == UserRole.STUDENT.value and row.id not in per_row_student_id:
                per_row_student_id[row.id] = row.actor_user_id
            elif row.actor_role == UserRole.PARENT.value and row.id not in per_row_parent_id:
                per_row_parent_id[row.id] = row.actor_user_id

    consent_map = (
        {
            cid: (sid, pid)
            for cid, sid, pid in db.execute(
                select(
                    ParentConsent.id,
                    ParentConsent.student_id,
                    ParentConsent.parent_id,
                ).where(
                    ParentConsent.school_id == school_id,
                    ParentConsent.id.in_(consent_ids),
                )
            ).all()
        }
        if consent_ids
        else {}
    )
    link_map = (
        {
            lid: (sid, pid)
            for lid, sid, pid in db.execute(
                select(
                    ParentStudent.id,
                    ParentStudent.student_id,
                    ParentStudent.parent_id,
                ).where(
                    ParentStudent.school_id == school_id,
                    ParentStudent.id.in_(link_ids),
                )
            ).all()
        }
        if link_ids
        else {}
    )
    enrolment_map = (
        {
            eid: sid
            for eid, sid in db.execute(
                select(StudentEnrolment.id, StudentEnrolment.student_id).where(
                    StudentEnrolment.school_id == school_id,
                    StudentEnrolment.id.in_(enrolment_ids),
                )
            ).all()
        }
        if enrolment_ids
        else {}
    )
    attendance_map = (
        {
            aid: sid
            for aid, sid in db.execute(
                select(AttendanceRecord.id, AttendanceRecord.student_id).where(
                    AttendanceRecord.school_id == school_id,
                    AttendanceRecord.id.in_(attendance_ids),
                )
            ).all()
        }
        if attendance_ids
        else {}
    )
    invite_map = (
        {
            iid: tid
            for iid, tid in db.execute(
                select(Invite.id, Invite.target_user_id).where(
                    Invite.school_id == school_id,
                    Invite.id.in_(invite_ids),
                    Invite.target_user_id.is_not(None),
                )
            ).all()
            if tid is not None
        }
        if invite_ids
        else {}
    )
    reset_token_map = (
        {
            rid: uid
            for rid, uid in db.execute(
                select(PasswordResetToken.id, PasswordResetToken.user_id).where(
                    PasswordResetToken.school_id == school_id,
                    PasswordResetToken.id.in_(reset_token_ids),
                )
            ).all()
        }
        if reset_token_ids
        else {}
    )

    candidate_user_ids: set[uuid.UUID] = set(direct_user_ids)
    candidate_user_ids.update(per_row_student_id.values())
    candidate_user_ids.update(per_row_parent_id.values())
    for sid, pid in consent_map.values():
        candidate_user_ids.update((sid, pid))
    for sid, pid in link_map.values():
        candidate_user_ids.update((sid, pid))
    candidate_user_ids.update(enrolment_map.values())
    candidate_user_ids.update(attendance_map.values())
    candidate_user_ids.update(invite_map.values())
    candidate_user_ids.update(reset_token_map.values())

    # Filter strictly by caller admin's school_id so foreign UUIDs can never leak names.
    users_by_id: dict[uuid.UUID, tuple[UserRole, str]] = {}
    if candidate_user_ids:
        for uid, role, full_name in db.execute(
            select(User.id, User.role, User.full_name).where(
                User.school_id == school_id,
                User.id.in_(candidate_user_ids),
                User.role.in_([UserRole.STUDENT, UserRole.PARENT]),
            )
        ).all():
            users_by_id[uid] = (role, full_name)

    resolved: dict[uuid.UUID, tuple[str | None, str | None]] = {}
    for row in rows:
        sid = per_row_student_id.get(row.id)
        pid = per_row_parent_id.get(row.id)
        etype = (row.entity_type or "").lower()
        if row.entity_id is not None:
            if etype == "parent_consent" and row.entity_id in consent_map:
                c_sid, c_pid = consent_map[row.entity_id]
                sid = sid or c_sid
                pid = pid or c_pid
            elif etype == "parent_student" and row.entity_id in link_map:
                l_sid, l_pid = link_map[row.entity_id]
                sid = sid or l_sid
                pid = pid or l_pid
            elif etype == "student_enrolment" and row.entity_id in enrolment_map:
                sid = sid or enrolment_map[row.entity_id]
            elif etype == "attendance_record" and row.entity_id in attendance_map:
                sid = sid or attendance_map[row.entity_id]
            elif etype in {"user", "student_profile"} and row.entity_id in users_by_id:
                user_role, _ = users_by_id[row.entity_id]
                if user_role == UserRole.STUDENT and sid is None:
                    sid = row.entity_id
                elif user_role == UserRole.PARENT and pid is None:
                    pid = row.entity_id
            elif etype == "invite" and row.entity_id in invite_map:
                inv_uid = invite_map[row.entity_id]
                if inv_uid in users_by_id:
                    user_role, _ = users_by_id[inv_uid]
                    if user_role == UserRole.STUDENT and sid is None:
                        sid = inv_uid
                    elif user_role == UserRole.PARENT and pid is None:
                        pid = inv_uid
            elif etype == "password_reset_token" and row.entity_id in reset_token_map:
                rt_uid = reset_token_map[row.entity_id]
                if rt_uid in users_by_id:
                    user_role, _ = users_by_id[rt_uid]
                    if user_role == UserRole.STUDENT and sid is None:
                        sid = rt_uid
                    elif user_role == UserRole.PARENT and pid is None:
                        pid = rt_uid

        student_name = (
            users_by_id[sid][1]
            if sid is not None and sid in users_by_id and users_by_id[sid][0] == UserRole.STUDENT
            else None
        )
        parent_name = (
            users_by_id[pid][1]
            if pid is not None and pid in users_by_id and users_by_id[pid][0] == UserRole.PARENT
            else None
        )
        resolved[row.id] = (student_name, parent_name)

    return resolved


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
    names_by_row_id = _hydrate_school_audit_actor_names(
        db,
        school_id=school_id,
        rows=rows,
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
            student_name=names_by_row_id.get(row.id, (None, None))[0],
            parent_name=names_by_row_id.get(row.id, (None, None))[1],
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
