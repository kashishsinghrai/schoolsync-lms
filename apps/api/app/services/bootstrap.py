"""Offline CLI service for creating the initial platform SUPER_ADMIN account."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import MIN_PRIVILEGED_PASSWORD_LENGTH, hash_password
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.auth import validate_email_value
from app.services.audit import record_audit_log


class SuperAdminBootstrapError(Exception):
    """Raised when SUPER_ADMIN bootstrap prerequisites fail."""


def bootstrap_super_admin(
    db: Session,
    *,
    email: str,
    full_name: str,
    password: str,
) -> User:
    """Create the initial verified SUPER_ADMIN user and audit log atomically."""
    normalized_email = validate_email_value(email)
    clean_name = full_name.strip()
    if len(clean_name) < 2 or len(clean_name) > 160:
        raise SuperAdminBootstrapError("Full name must be between 2 and 160 characters.")

    try:
        password_hash = hash_password(password, min_length=MIN_PRIVILEGED_PASSWORD_LENGTH)
    except ValueError as exc:
        raise SuperAdminBootstrapError(str(exc)) from exc

    existing = db.execute(
        select(User.id).where(User.role == UserRole.SUPER_ADMIN).limit(1)
    ).scalar_one_or_none()
    if existing is not None:
        raise SuperAdminBootstrapError("A SUPER_ADMIN user already exists; aborting.")

    now = datetime.now(UTC)
    user = User(
        school_id=None,
        role=UserRole.SUPER_ADMIN,
        full_name=clean_name,
        email=normalized_email,
        password_hash=password_hash,
        token_version=1,
        email_verified_at=now,
        is_active=True,
        must_change_password=False,
        activated_at=now,
    )
    db.add(user)
    try:
        db.flush()
        record_audit_log(
            db,
            action="SUPER_ADMIN_BOOTSTRAPPED",
            entity_type="user",
            entity_id=user.id,
            school_id=None,
            actor_user_id=user.id,
            actor_role=UserRole.SUPER_ADMIN,
            after_state={
                "email": user.email,
                "role": user.role.value,
                "token_version": user.token_version,
            },
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise SuperAdminBootstrapError("A SUPER_ADMIN user already exists; aborting.") from exc

    db.refresh(user)
    return user
