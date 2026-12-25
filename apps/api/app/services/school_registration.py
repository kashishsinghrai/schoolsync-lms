"""School self-registration, 24h expiry cleanup, and admin email verification."""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import (
    MIN_PRIVILEGED_PASSWORD_LENGTH,
    generate_verification_token,
    hash_password,
    hash_token,
)
from app.models.auth import EmailVerificationToken
from app.models.enums import SchoolStatus, UserRole
from app.models.school import School
from app.models.user import User
from app.schemas.auth import (
    RegisterSchoolRequest,
    RegisterSchoolResponse,
    VerifyEmailResponse,
)
from app.services.audit import record_audit_log
from app.services.email import EmailAdapter, send_school_verification_email

logger = logging.getLogger("schoolsync.registration")

REGISTRATION_VERIFICATION_HOURS = 24


def expire_unverified_school_if_needed(
    db: Session,
    *,
    school: School,
    admin_user: User | None,
    now: datetime,
    request_id: str | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> bool:
    """Mark a pending unverified school REJECTED once its 24h verification window lapses."""
    if school.status != SchoolStatus.PENDING_APPROVAL:
        return False
    if admin_user is not None and admin_user.email_verified_at is not None:
        return False
    if school.verification_expires_at is None or school.verification_expires_at >= now:
        return False

    school.status = SchoolStatus.REJECTED
    school.rejection_reason = "Unverified after 24h"
    school.verification_expires_at = None
    record_audit_log(
        db,
        action="SCHOOL_REGISTRATION_EXPIRED",
        entity_type="school",
        entity_id=school.id,
        school_id=school.id,
        actor_user_id=admin_user.id if admin_user is not None else None,
        actor_role=admin_user.role if admin_user is not None else None,
        request_id=request_id,
        ip_address=ip_address,
        user_agent=user_agent,
        before_state={"status": SchoolStatus.PENDING_APPROVAL.value},
        after_state={
            "status": SchoolStatus.REJECTED.value,
            "rejection_reason": school.rejection_reason,
        },
    )
    return True


def register_school(
    db: Session,
    *,
    payload: RegisterSchoolRequest,
    app_settings: Settings,
    email_adapter: EmailAdapter,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> RegisterSchoolResponse:
    """Register a school and initial SCHOOL_ADMIN atomically, then dispatch email post-commit."""
    now = datetime.now(UTC)
    expires_at = now + timedelta(hours=REGISTRATION_VERIFICATION_HOURS)

    # Lock active non-rejected registration for this code and reclaim if 24h verification lapsed.
    existing_school = db.execute(
        select(School)
        .where(School.code == payload.school_code, School.status != SchoolStatus.REJECTED)
        .with_for_update()
    ).scalar_one_or_none()

    if existing_school is not None:
        existing_admin = db.execute(
            select(User)
            .where(User.school_id == existing_school.id, User.role == UserRole.SCHOOL_ADMIN)
            .order_by(User.created_at.asc(), User.id.asc())
            .limit(1)
            .with_for_update()
        ).scalar_one_or_none()

        expired = expire_unverified_school_if_needed(
            db,
            school=existing_school,
            admin_user=existing_admin,
            now=now,
            request_id=request_id,
            ip_address=client_ip,
            user_agent=user_agent,
        )
        if not expired:
            raise AppError(409, "SCHOOL_CODE_TAKEN", "School code is already registered.")
        db.flush()

    school = School(
        name=payload.school_name,
        code=payload.school_code,
        board=payload.board,
        city=payload.city,
        state=payload.state,
        status=SchoolStatus.PENDING_APPROVAL,
        verification_expires_at=expires_at,
    )
    db.add(school)

    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(409, "SCHOOL_CODE_TAKEN", "School code is already registered.") from exc

    password_hash = hash_password(payload.password, min_length=MIN_PRIVILEGED_PASSWORD_LENGTH)
    admin = User(
        school_id=school.id,
        role=UserRole.SCHOOL_ADMIN,
        full_name=payload.admin_full_name,
        email=payload.admin_email,
        phone=payload.admin_phone,
        password_hash=password_hash,
        token_version=1,
        email_verified_at=None,
        is_active=True,
        must_change_password=False,
        activated_at=now,
    )
    db.add(admin)
    db.flush()

    raw_token, token_digest = generate_verification_token()
    verification_token = EmailVerificationToken(
        school_id=school.id,
        user_id=admin.id,
        token_hash=token_digest,
        attempt_count=0,
        max_attempts=5,
        expires_at=expires_at,
    )
    db.add(verification_token)

    record_audit_log(
        db,
        action="SCHOOL_REGISTERED",
        entity_type="school",
        entity_id=school.id,
        school_id=school.id,
        actor_user_id=admin.id,
        actor_role=UserRole.SCHOOL_ADMIN,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "school_code": school.code,
            "name": school.name,
            "status": school.status.value,
            "verification_expires_at": expires_at,
        },
    )

    # Commit registration before SMTP dispatch so DB locks are never held during email I/O.
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(409, "SCHOOL_CODE_TAKEN", "School code is already registered.") from exc

    email_dispatched = True
    try:
        send_school_verification_email(
            email_adapter,
            app_settings=app_settings,
            to_email=admin.email or payload.admin_email,
            school_name=school.name,
            school_code=school.code,
            raw_token=raw_token,
        )
    except Exception as exc:
        email_dispatched = False
        # Log failure type and trace ID only; never write verification tokens to logs.
        logger.error(
            "Verification email dispatch failed for school_id=%s request_id=%s error_type=%s",
            school.id,
            request_id,
            type(exc).__name__,
        )

    return RegisterSchoolResponse(
        school_id=school.id,
        school_code=school.code,
        status=school.status.value,
        verification_required=True,
        email_dispatched=email_dispatched,
    )


def verify_school_admin_email(
    db: Session,
    *,
    raw_token: str,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> VerifyEmailResponse:
    """Verify the initial SCHOOL_ADMIN email token using ordered PostgreSQL row locks."""
    token_digest = hash_token(raw_token)
    ref = db.execute(
        select(
            EmailVerificationToken.id,
            EmailVerificationToken.school_id,
            EmailVerificationToken.user_id,
        ).where(EmailVerificationToken.token_hash == token_digest)
    ).one_or_none()

    if ref is None:
        raise AppError(400, "INVALID_VERIFICATION_TOKEN", "Invalid verification token.")

    token_id: uuid.UUID = ref[0]
    school_id: uuid.UUID = ref[1]
    user_id: uuid.UUID = ref[2]

    # Acquire row locks strictly in global hierarchy order: schools -> users -> token.
    school = db.execute(
        select(School).where(School.id == school_id).with_for_update()
    ).scalar_one()
    admin_user = db.execute(
        select(User).where(User.id == user_id).with_for_update()
    ).scalar_one()
    token_row = db.execute(
        select(EmailVerificationToken)
        .where(EmailVerificationToken.id == token_id)
        .with_for_update()
    ).scalar_one()

    now = datetime.now(UTC)

    if token_row.attempt_count >= token_row.max_attempts:
        raise AppError(
            403,
            "VERIFICATION_TOKEN_LOCKED",
            "Verification token is locked after maximum attempts.",
        )

    if token_row.verified_at is not None:
        token_row.attempt_count += 1
        db.commit()
        raise AppError(
            400,
            "VERIFICATION_TOKEN_ALREADY_USED",
            "Verification token has already been used.",
        )

    if school.status != SchoolStatus.PENDING_APPROVAL:
        token_row.attempt_count += 1
        db.commit()
        raise AppError(
            409,
            "SCHOOL_NOT_PENDING",
            "School registration is no longer pending verification.",
        )

    token_expired = token_row.expires_at <= now
    window_expired = (
        school.verification_expires_at is not None and school.verification_expires_at <= now
    )
    if token_expired or window_expired:
        token_row.attempt_count += 1
        school.status = SchoolStatus.REJECTED
        school.rejection_reason = "Unverified after 24h"
        school.verification_expires_at = None
        record_audit_log(
            db,
            action="SCHOOL_REGISTRATION_EXPIRED",
            entity_type="school",
            entity_id=school.id,
            school_id=school.id,
            actor_user_id=admin_user.id,
            actor_role=admin_user.role,
            request_id=request_id,
            ip_address=client_ip,
            user_agent=user_agent,
            before_state={"status": SchoolStatus.PENDING_APPROVAL.value},
            after_state={
                "status": SchoolStatus.REJECTED.value,
                "rejection_reason": school.rejection_reason,
            },
        )
        db.commit()
        raise AppError(
            410,
            "VERIFICATION_EXPIRED",
            "Verification token has expired; please register the school again.",
        )

    token_row.verified_at = now
    admin_user.email_verified_at = now
    school.verification_expires_at = None
    record_audit_log(
        db,
        action="ADMIN_EMAIL_VERIFIED",
        entity_type="user",
        entity_id=admin_user.id,
        school_id=school.id,
        actor_user_id=admin_user.id,
        actor_role=admin_user.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state={"email_verified": False},
        after_state={"email_verified": True},
    )
    db.commit()

    return VerifyEmailResponse(
        verified=True,
        school_id=school.id,
        status=school.status.value,
    )
