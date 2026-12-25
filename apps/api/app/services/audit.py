"""Co-transactional append-only audit logging helper with secret redaction."""

from __future__ import annotations

import enum
import uuid
from collections.abc import Mapping
from datetime import date, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.models.enums import UserRole
from app.models.governance import AuditLog

REDACTED_VALUE = "[REDACTED]"

# Explicit non-secret metadata keys that match generic *_code or *token* substrings.
SAFE_KEY_EXCEPTIONS = frozenset(
    {
        "token_version",
        "school_code",
        "card_code",
        "student_card_code",
        "status_code",
        "error_code",
        "country_code",
        "postal_code",
    }
)

SENSITIVE_KEY_EXACT = frozenset(
    {
        "password",
        "password_hash",
        "new_password",
        "current_password",
        "old_password",
        "token",
        "access_token",
        "refresh_token",
        "id_token",
        "token_hash",
        "reset_token",
        "verification_token",
        "invite_token",
        "activation_code",
        "reset_code",
        "verification_code",
        "secret",
        "jwt_secret",
        "code_hash_secret",
        "api_key",
        "private_key",
        "authorization",
        "cookie",
        "otp",
        "pin",
    }
)

SENSITIVE_KEY_MARKERS = (
    "password",
    "passwd",
    "secret",
    "token",
    "private_key",
    "api_key",
    "activation_code",
    "reset_code",
    "verification_code",
)


def _is_sensitive_key(key: str) -> bool:
    """Return True when a snapshot field name represents credentials, tokens, or OTPs."""
    normalized = key.strip().lower()
    if normalized in SAFE_KEY_EXCEPTIONS:
        return False
    if normalized in SENSITIVE_KEY_EXACT:
        return True
    return any(marker in normalized for marker in SENSITIVE_KEY_MARKERS)


def _normalize_json_value(value: Any) -> Any:
    """Convert rich Python types cleanly for JSONB storage while redacting nested mappings."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, enum.Enum):
        return _normalize_json_value(value.value)
    if isinstance(value, Mapping):
        return {
            str(k): (
                REDACTED_VALUE
                if _is_sensitive_key(str(k))
                else _normalize_json_value(v)
            )
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_normalize_json_value(item) for item in value]
    return str(value)


def redact_audit_state(state: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """Recursively sanitize and redact sensitive fields from an audit state snapshot."""
    if state is None:
        return None
    sanitized = _normalize_json_value(dict(state))
    if not isinstance(sanitized, dict):
        raise TypeError("Sanitized audit state must serialize to a JSON object.")
    return sanitized


def record_audit_log(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID | None = None,
    school_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
    actor_role: UserRole | str | None = None,
    request_id: str | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    before_state: Mapping[str, Any] | None = None,
    after_state: Mapping[str, Any] | None = None,
    flush: bool = True,
) -> AuditLog:
    """Stage an append-only AuditLog row inside the caller's database transaction.

    The caller controls transaction commit/rollback so business state changes and audit
    records succeed or roll back atomically together.
    """
    normalized_role = actor_role.value if isinstance(actor_role, UserRole) else actor_role
    entry = AuditLog(
        school_id=school_id,
        actor_user_id=actor_user_id,
        actor_role=normalized_role[:32] if normalized_role is not None else None,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        request_id=request_id[:64] if request_id is not None else None,
        ip_address=ip_address[:45] if ip_address is not None else None,
        user_agent=user_agent[:512] if user_agent is not None else None,
        before_state=redact_audit_state(before_state),
        after_state=redact_audit_state(after_state),
    )
    db.add(entry)
    if flush:
        db.flush()
    return entry
