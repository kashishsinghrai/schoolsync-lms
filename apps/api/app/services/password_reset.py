"""Self-service password reset, assisted student reset, and session invalidation services."""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api.deps import assert_school_active_for_auth
from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import (
    MIN_PRIVILEGED_PASSWORD_LENGTH,
    MIN_STUDENT_PASSWORD_LENGTH,
    generate_opaque_token,
    generate_short_code_token,
    hash_password,
    hash_token,
    verify_dummy_password,
    verify_short_code,
)
from app.models.auth import PasswordResetToken, RefreshToken
from app.models.enums import (
    ConsentType,
    LinkStatus,
    PasswordResetChannel,
    SchoolStatus,
    UserRole,
)
from app.models.school import School
from app.models.user import ParentStudent, StudentProfile, User
from app.schemas.password_reset import (
    AssistedResetIssueResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    RedeemAssistedResetRequest,
    RedeemAssistedResetResponse,
    RedeemResetByAdmissionRequest,
    RedeemResetByCardRequest,
    ResetPasswordRequest,
    ResetPasswordResponse,
)
from app.services.audit import record_audit_log
from app.services.consent import assert_student_consent, has_valid_consent
from app.services.email import EmailAdapter, send_password_reset_email
from app.services.rate_limit import (
    FORGOT_PASSWORD_ACCOUNT_RULE,
    FORGOT_PASSWORD_IP_RULE,
    REDEEM_RESET_ACCOUNT_RULE,
    REDEEM_RESET_IP_RULE,
    RESET_PASSWORD_IP_RULE,
    RateLimiter,
)

logger = logging.getLogger("schoolsync.password_reset")

EMAIL_RESET_EXPIRE_MINUTES = 30
ASSISTED_RESET_EXPIRE_HOURS = 2
# Generic public API response string returned for all forgot-password requests; not a secret.
UNIFORM_FORGOT_PASSWORD_MESSAGE = (
    "If an eligible account matches those details, a password reset link has been dispatched."  # noqa: S105
)


def revoke_user_sessions(
    db: Session,
    *,
    user: User,
    now: datetime,
    reason: str,
) -> int:
    """Increment token_version immediately and revoke every active refresh token for user."""
    user.token_version += 1
    result = db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id == user.id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=now, revoked_reason=reason)
    )
    return int(result.rowcount or 0)


_revoke_user_sessions = revoke_user_sessions


def _revoke_open_reset_tokens(
    db: Session,
    *,
    user_id: uuid.UUID,
    now: datetime,
    exclude_token_id: uuid.UUID | None = None,
) -> int:
    """Revoke prior unused reset tokens deterministically so only the newest token works."""
    stmt = (
        select(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user_id,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.revoked_at.is_(None),
        )
        .order_by(PasswordResetToken.created_at.asc(), PasswordResetToken.id.asc())
        .with_for_update()
    )
    if exclude_token_id is not None:
        stmt = stmt.where(PasswordResetToken.id != exclude_token_id)

    open_rows = list(db.execute(stmt).scalars())
    for row in open_rows:
        row.revoked_at = now
    return len(open_rows)


def request_forgot_password(
    db: Session,
    *,
    payload: ForgotPasswordRequest,
    app_settings: Settings,
    email_adapter: EmailAdapter,
    rate_limiter: RateLimiter,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> ForgotPasswordResponse:
    """Issue a 30m email reset token with uniform response and timing parity."""
    # Fallback rate-limit bucket key when client IP is unavailable; not a network socket bind.
    ip_key = client_ip or "0.0.0.0"  # noqa: S104
    scope_prefix = payload.school_code if payload.school_code else "PLATFORM"
    acct_key = f"forgot:{scope_prefix}:{payload.role.value}:{payload.email}"

    rate_limiter.enforce(rule=FORGOT_PASSWORD_IP_RULE, raw_key=ip_key)
    rate_limiter.enforce(rule=FORGOT_PASSWORD_ACCOUNT_RULE, raw_key=acct_key)

    # Constant CPU padding ensures missing and matching accounts share similar response timing.
    verify_dummy_password("forgot-password-timing-parity")

    school: School | None = None
    target_user: User | None = None
    if payload.role == UserRole.SUPER_ADMIN:
        target_user = db.execute(
            select(User).where(
                User.role == UserRole.SUPER_ADMIN,
                User.school_id.is_(None),
                User.email == payload.email,
            )
        ).scalar_one_or_none()
    else:
        if payload.school_code is None:
            raise RuntimeError("Non-super-admin forgot-password request requires school_code.")
        school = db.execute(
            select(School).where(
                School.code == payload.school_code,
                School.status == SchoolStatus.APPROVED,
            )
        ).scalar_one_or_none()
        if school is not None:
            # Guard against multiple sibling STUDENT accounts sharing one guardian email; treat
            # duplicate matches as ineligible silently to avoid resetting the wrong child.
            matching_users = list(
                db.execute(
                    select(User).where(
                        User.school_id == school.id,
                        User.role == payload.role,
                        User.email == payload.email,
                    )
                ).scalars()
            )
            if len(matching_users) == 1:
                target_user = matching_users[0]

    is_eligible = (
        target_user is not None
        and target_user.is_active
        and target_user.activated_at is not None
        and target_user.email is not None
    )
    if is_eligible and target_user is not None and target_user.role == UserRole.STUDENT:
        if target_user.school_id is None:
            raise RuntimeError("Student account must belong to a school.")
        is_eligible = has_valid_consent(
            db,
            school_id=target_user.school_id,
            student_id=target_user.id,
            consent_type=ConsentType.DATA_PROCESSING,
        )

    if not is_eligible or target_user is None:
        return ForgotPasswordResponse(
            accepted=True,
            message=UNIFORM_FORGOT_PASSWORD_MESSAGE,
        )

    # Lock in hierarchy order: School -> User -> PasswordResetToken
    if school is not None:
        db.execute(select(School).where(School.id == school.id).with_for_update()).scalar_one()
    locked_user = db.execute(
        select(User).where(User.id == target_user.id).with_for_update()
    ).scalar_one()

    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=EMAIL_RESET_EXPIRE_MINUTES)
    revoked_prior = _revoke_open_reset_tokens(db, user_id=locked_user.id, now=now)

    raw_token, token_digest = generate_opaque_token()
    reset_row = PasswordResetToken(
        user_id=locked_user.id,
        school_id=locked_user.school_id,
        token_hash=token_digest,
        delivery_channel=PasswordResetChannel.EMAIL,
        issued_by_id=None,
        attempt_count=0,
        max_attempts=5,
        expires_at=expires_at,
    )
    db.add(reset_row)
    db.flush()

    record_audit_log(
        db,
        action="PASSWORD_RESET_REQUESTED",
        entity_type="password_reset_token",
        entity_id=reset_row.id,
        school_id=locked_user.school_id,
        actor_user_id=locked_user.id,
        actor_role=locked_user.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "delivery_channel": PasswordResetChannel.EMAIL.value,
            "revoked_previous_codes": revoked_prior,
            "expires_at": expires_at,
        },
    )
    db.commit()

    school_name = school.name if school is not None else "SchoolSync Platform"
    school_code = school.code if school is not None else None
    try:
        send_password_reset_email(
            email_adapter,
            app_settings=app_settings,
            to_email=locked_user.email or payload.email,
            school_name=school_name,
            school_code=school_code,
            role=locked_user.role.value,
            raw_token=raw_token,
        )
    except Exception as exc:
        logger.error(
            "Password reset email dispatch failed for user_id=%s request_id=%s error_type=%s",
            locked_user.id,
            request_id,
            type(exc).__name__,
        )

    return ForgotPasswordResponse(
        accepted=True,
        message=UNIFORM_FORGOT_PASSWORD_MESSAGE,
    )


def reset_password_with_token(
    db: Session,
    *,
    payload: ResetPasswordRequest,
    rate_limiter: RateLimiter,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> ResetPasswordResponse:
    """Validate single-use email reset token, update password, and revoke sessions."""
    # Fallback rate-limit bucket key when client IP is unavailable; not a network socket bind.
    ip_key = client_ip or "0.0.0.0"  # noqa: S104
    rate_limiter.check_not_locked(rule=RESET_PASSWORD_IP_RULE, raw_key=ip_key)

    token_digest = hash_token(payload.token)
    ref = db.execute(
        select(
            PasswordResetToken.id,
            PasswordResetToken.user_id,
            PasswordResetToken.school_id,
        ).where(
            PasswordResetToken.token_hash == token_digest,
            PasswordResetToken.delivery_channel == PasswordResetChannel.EMAIL,
        )
    ).one_or_none()
    if ref is None:
        rate_limiter.record_failure(rule=RESET_PASSWORD_IP_RULE, raw_key=ip_key)
        raise AppError(400, "INVALID_RESET_TOKEN", "Invalid password reset token.")

    token_id: uuid.UUID = ref[0]
    user_id: uuid.UUID = ref[1]
    school_id: uuid.UUID | None = ref[2]

    # Lock in strict hierarchy order: School -> User -> PasswordResetToken
    school: School | None = None
    if school_id is not None:
        school = db.execute(
            select(School).where(School.id == school_id).with_for_update()
        ).scalar_one()
    user = db.execute(select(User).where(User.id == user_id).with_for_update()).scalar_one()
    token_row = db.execute(
        select(PasswordResetToken)
        .where(PasswordResetToken.id == token_id)
        .with_for_update()
    ).scalar_one()

    now = datetime.now(UTC)
    if token_row.attempt_count >= token_row.max_attempts:
        raise AppError(
            403,
            "CODE_LOCKED_MAX_ATTEMPTS",
            "Reset token is locked after maximum failed attempts.",
        )
    if token_row.used_at is not None:
        token_row.attempt_count += 1
        db.commit()
        raise AppError(
            400,
            "RESET_TOKEN_ALREADY_USED",
            "Password reset token has already been used.",
        )
    if token_row.revoked_at is not None:
        raise AppError(400, "RESET_TOKEN_REVOKED", "Password reset token has been revoked.")
    if token_row.expires_at <= now:
        raise AppError(410, "RESET_TOKEN_EXPIRED", "Password reset token has expired.")

    if school is not None:
        assert_school_active_for_auth(school)

    if not user.is_active or user.activated_at is None:
        raise AppError(403, "ACCOUNT_INACTIVE", "Account is disabled or not activated.")

    if user.role == UserRole.STUDENT:
        if user.school_id is None:
            raise RuntimeError("Student account must belong to a school.")
        assert_student_consent(
            db,
            school_id=user.school_id,
            student_id=user.id,
            consent_type=ConsentType.DATA_PROCESSING,
        )

    min_len = (
        MIN_STUDENT_PASSWORD_LENGTH
        if user.role == UserRole.STUDENT
        else MIN_PRIVILEGED_PASSWORD_LENGTH
    )
    if len(payload.new_password) < min_len:
        raise AppError(
            422,
            "PASSWORD_TOO_SHORT",
            f"Password must be at least {min_len} characters long.",
        )

    user.password_hash = hash_password(payload.new_password, min_length=min_len)
    user.must_change_password = False
    revoked_sessions = _revoke_user_sessions(
        db,
        user=user,
        now=now,
        reason="PASSWORD_RESET",
    )
    token_row.used_at = now
    _revoke_open_reset_tokens(
        db,
        user_id=user.id,
        now=now,
        exclude_token_id=token_row.id,
    )

    record_audit_log(
        db,
        action="PASSWORD_RESET",
        entity_type="user",
        entity_id=user.id,
        school_id=user.school_id,
        actor_user_id=user.id,
        actor_role=user.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "delivery_channel": PasswordResetChannel.EMAIL.value,
            "token_version": user.token_version,
            "revoked_sessions": revoked_sessions,
        },
    )
    db.commit()
    return ResetPasswordResponse(reset=True)


def _issue_assisted_reset_locked(
    db: Session,
    *,
    school: School,
    student: User,
    actor: User,
    delivery_channel: PasswordResetChannel,
    app_settings: Settings,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> AssistedResetIssueResponse:
    """Issue a short 2h assisted reset code for an already-activated consented student."""
    assert_school_active_for_auth(school)

    # Block assisted resets on unactivated accounts so reset codes cannot bypass onboarding consent.
    if student.activated_at is None:
        raise AppError(
            409,
            "STUDENT_NOT_ACTIVATED",
            "Student account is not yet activated; consent and activation must happen first.",
        )
    if not student.is_active:
        raise AppError(403, "ACCOUNT_INACTIVE", "Student account is disabled.")

    assert_student_consent(
        db,
        school_id=school.id,
        student_id=student.id,
        consent_type=ConsentType.DATA_PROCESSING,
    )

    now = datetime.now(UTC)
    expires_at = now + timedelta(hours=ASSISTED_RESET_EXPIRE_HOURS)
    revoked_prior = _revoke_open_reset_tokens(db, user_id=student.id, now=now)
    revoked_sessions = _revoke_user_sessions(
        db,
        user=student,
        now=now,
        reason="ASSISTED_RESET",
    )

    display_code, code_digest = generate_short_code_token(
        app_settings=app_settings,
        user_id=student.id,
    )
    reset_row = PasswordResetToken(
        user_id=student.id,
        school_id=school.id,
        token_hash=code_digest,
        delivery_channel=delivery_channel,
        issued_by_id=actor.id,
        attempt_count=0,
        max_attempts=5,
        expires_at=expires_at,
    )
    db.add(reset_row)
    db.flush()

    record_audit_log(
        db,
        action="ASSISTED_RESET_ISSUED",
        entity_type="user",
        entity_id=student.id,
        school_id=school.id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "delivery_channel": delivery_channel.value,
            "revoked_previous_codes": revoked_prior,
            "token_version": student.token_version,
            "revoked_sessions": revoked_sessions,
            "expires_at": expires_at,
        },
    )
    db.commit()

    return AssistedResetIssueResponse(
        student_id=student.id,
        reset_code=display_code,
        expires_at=expires_at,
        revoked_sessions=revoked_sessions,
        delivery_channel=delivery_channel,
    )


def issue_assisted_student_reset_by_admin(
    db: Session,
    *,
    school_admin: User,
    student_id: uuid.UUID,
    app_settings: Settings,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> AssistedResetIssueResponse:
    """Issue assisted reset for an activated student in SCHOOL_ADMIN's school."""
    if school_admin.school_id is None:
        raise RuntimeError("School admin user must belong to a school.")
    school = db.execute(
        select(School).where(School.id == school_admin.school_id).with_for_update()
    ).scalar_one()
    student = db.execute(
        select(User)
        .where(
            User.id == student_id,
            User.school_id == school.id,
            User.role == UserRole.STUDENT,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if student is None:
        raise AppError(404, "STUDENT_NOT_FOUND", "Student not found.")

    return _issue_assisted_reset_locked(
        db,
        school=school,
        student=student,
        actor=school_admin,
        delivery_channel=PasswordResetChannel.ADMIN_ASSISTED,
        app_settings=app_settings,
        client_ip=client_ip,
        user_agent=user_agent,
        request_id=request_id,
    )


def issue_assisted_student_reset_by_parent(
    db: Session,
    *,
    parent: User,
    student_id: uuid.UUID,
    app_settings: Settings,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> AssistedResetIssueResponse:
    """Issue assisted reset for an activated child actively linked to caller PARENT."""
    if parent.school_id is None:
        raise RuntimeError("Parent user must belong to a school.")
    school = db.execute(
        select(School).where(School.id == parent.school_id).with_for_update()
    ).scalar_one()
    student = db.execute(
        select(User)
        .where(
            User.id == student_id,
            User.school_id == school.id,
            User.role == UserRole.STUDENT,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if student is None:
        raise AppError(404, "CHILD_NOT_FOUND", "Student not found.")

    link = db.execute(
        select(ParentStudent)
        .where(
            ParentStudent.school_id == school.id,
            ParentStudent.parent_id == parent.id,
            ParentStudent.student_id == student.id,
            ParentStudent.status == LinkStatus.ACTIVE,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if link is None:
        raise AppError(404, "CHILD_NOT_FOUND", "Student not found.")

    return _issue_assisted_reset_locked(
        db,
        school=school,
        student=student,
        actor=parent,
        delivery_channel=PasswordResetChannel.PARENT_ASSISTED,
        app_settings=app_settings,
        client_ip=client_ip,
        user_agent=user_agent,
        request_id=request_id,
    )


def _find_student_for_assisted_reset(
    db: Session,
    payload: RedeemAssistedResetRequest,
) -> tuple[uuid.UUID | None, uuid.UUID | None, str]:
    """Resolve (school_id, student_id, rate_limit_key) by admission_number or card code."""
    if isinstance(payload, RedeemResetByAdmissionRequest):
        adm_lower = payload.admission_number.lower()
        rl_key = f"redeem_reset:{payload.school_code}:{adm_lower}"
        row = db.execute(
            select(School.id, User.id)
            .join(User, User.school_id == School.id)
            .join(
                StudentProfile,
                (StudentProfile.school_id == User.school_id)
                & (StudentProfile.user_id == User.id),
            )
            .where(
                School.code == payload.school_code,
                School.status != SchoolStatus.REJECTED,
                User.role == UserRole.STUDENT,
                func.lower(StudentProfile.admission_number) == adm_lower,
            )
        ).one_or_none()
        if row is None:
            return None, None, rl_key
        return row[0], row[1], rl_key

    if not isinstance(payload, RedeemResetByCardRequest):
        raise TypeError("Expected RedeemResetByCardRequest for card-based student lookup.")
    rl_key = f"redeem_reset:card:{payload.student_card_code}"
    row = db.execute(
        select(School.id, User.id)
        .join(User, User.school_id == School.id)
        .join(
            StudentProfile,
            (StudentProfile.school_id == User.school_id)
            & (StudentProfile.user_id == User.id),
        )
        .where(
            User.role == UserRole.STUDENT,
            func.upper(StudentProfile.student_card_code) == payload.student_card_code,
        )
    ).one_or_none()
    if row is None:
        return None, None, rl_key
    return row[0], row[1], rl_key


def _record_redeem_failure(
    rate_limiter: RateLimiter,
    *,
    acct_rl_key: str,
    ip_key: str,
) -> None:
    """Increment both per-student and per-IP failed assisted-reset attempt buckets."""
    rate_limiter.record_failure(rule=REDEEM_RESET_ACCOUNT_RULE, raw_key=acct_rl_key)
    rate_limiter.record_failure(rule=REDEEM_RESET_IP_RULE, raw_key=ip_key)


def redeem_assisted_reset(
    db: Session,
    *,
    payload: RedeemAssistedResetRequest,
    app_settings: Settings,
    rate_limiter: RateLimiter,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> RedeemAssistedResetResponse:
    """Redeem a short HMAC-hashed assisted reset code for an activated consented student."""
    # Fallback rate-limit bucket key when client IP is unavailable; not a network socket bind.
    ip_key = client_ip or "0.0.0.0"  # noqa: S104
    rate_limiter.check_not_locked(rule=REDEEM_RESET_IP_RULE, raw_key=ip_key)

    school_id, student_id, acct_rl_key = _find_student_for_assisted_reset(db, payload)
    rate_limiter.check_not_locked(rule=REDEEM_RESET_ACCOUNT_RULE, raw_key=acct_rl_key)

    if school_id is None or student_id is None:
        _record_redeem_failure(rate_limiter, acct_rl_key=acct_rl_key, ip_key=ip_key)
        raise AppError(400, "INVALID_RESET_CODE", "Invalid reset details or code.")

    # Acquire locks strictly in hierarchy order: School -> User -> PasswordResetToken
    school = db.execute(
        select(School).where(School.id == school_id).with_for_update()
    ).scalar_one()
    assert_school_active_for_auth(school)

    student = db.execute(
        select(User).where(User.id == student_id).with_for_update()
    ).scalar_one()

    assisted_channels = (
        PasswordResetChannel.ADMIN_ASSISTED,
        PasswordResetChannel.PARENT_ASSISTED,
    )
    # Lock all assisted tokens including used rows so under READ COMMITTED a concurrent
    # loser still sees the newly used latest row instead of falling back to an older locked row.
    assisted_tokens = list(
        db.execute(
            select(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == student.id,
                PasswordResetToken.school_id == school.id,
                PasswordResetToken.delivery_channel.in_(assisted_channels),
            )
            .order_by(PasswordResetToken.created_at.desc(), PasswordResetToken.id.desc())
            .with_for_update()
        ).scalars()
    )

    open_token = next(
        (tok for tok in assisted_tokens if tok.revoked_at is None and tok.used_at is None),
        None,
    )
    latest_token = assisted_tokens[0] if assisted_tokens else None

    if open_token is None:
        if (
            latest_token is not None
            and latest_token.used_at is None
            and latest_token.attempt_count >= latest_token.max_attempts
        ):
            raise AppError(
                403,
                "CODE_LOCKED_MAX_ATTEMPTS",
                "Reset code is locked after maximum failed attempts.",
            )
        if student.activated_at is None:
            raise AppError(
                409,
                "STUDENT_NOT_ACTIVATED",
                "Student account is not activated.",
            )
        _record_redeem_failure(rate_limiter, acct_rl_key=acct_rl_key, ip_key=ip_key)
        raise AppError(400, "INVALID_RESET_CODE", "Invalid reset details or code.")

    now = datetime.now(UTC)
    if open_token.attempt_count >= open_token.max_attempts:
        open_token.revoked_at = now
        db.commit()
        raise AppError(
            403,
            "CODE_LOCKED_MAX_ATTEMPTS",
            "Reset code is locked after maximum failed attempts.",
        )

    if open_token.expires_at <= now:
        raise AppError(
            410,
            "RESET_TOKEN_EXPIRED",
            "Reset code has expired; ask your school admin or parent to issue a new code.",
        )

    secret = app_settings.validate_code_hash_secret()
    is_valid_code = verify_short_code(
        secret=secret,
        user_id=student.id,
        raw_code=payload.reset_code,
        expected_digest=open_token.token_hash,
    )
    if not is_valid_code:
        open_token.attempt_count += 1
        if open_token.attempt_count >= open_token.max_attempts:
            open_token.revoked_at = now
            record_audit_log(
                db,
                action="ASSISTED_RESET_CODE_LOCKED",
                entity_type="password_reset_token",
                entity_id=open_token.id,
                school_id=school.id,
                actor_user_id=student.id,
                actor_role=UserRole.STUDENT,
                request_id=request_id,
                ip_address=client_ip,
                user_agent=user_agent,
                after_state={"attempt_count": open_token.attempt_count},
            )
            db.commit()
            _record_redeem_failure(rate_limiter, acct_rl_key=acct_rl_key, ip_key=ip_key)
            raise AppError(
                403,
                "CODE_LOCKED_MAX_ATTEMPTS",
                "Reset code is locked after maximum failed attempts.",
            )
        db.commit()
        _record_redeem_failure(rate_limiter, acct_rl_key=acct_rl_key, ip_key=ip_key)
        raise AppError(400, "INVALID_RESET_CODE", "Invalid reset details or code.")

    # Never allow assisted reset to activate a student or bypass revoked parental consent.
    if student.activated_at is None:
        raise AppError(
            409,
            "STUDENT_NOT_ACTIVATED",
            "Student account is not activated.",
        )
    if not student.is_active:
        raise AppError(403, "ACCOUNT_INACTIVE", "Student account is disabled.")

    assert_student_consent(
        db,
        school_id=school.id,
        student_id=student.id,
        consent_type=ConsentType.DATA_PROCESSING,
    )

    if len(payload.new_password) < MIN_STUDENT_PASSWORD_LENGTH:
        raise AppError(
            422,
            "PASSWORD_TOO_SHORT",
            f"Password must be at least {MIN_STUDENT_PASSWORD_LENGTH} characters long.",
        )

    student.password_hash = hash_password(
        payload.new_password,
        min_length=MIN_STUDENT_PASSWORD_LENGTH,
    )
    student.must_change_password = False
    revoked_sessions = _revoke_user_sessions(
        db,
        user=student,
        now=now,
        reason="ASSISTED_RESET",
    )
    open_token.used_at = now
    _revoke_open_reset_tokens(
        db,
        user_id=student.id,
        now=now,
        exclude_token_id=open_token.id,
    )

    record_audit_log(
        db,
        action="ASSISTED_RESET_REDEEMED",
        entity_type="user",
        entity_id=student.id,
        school_id=school.id,
        actor_user_id=student.id,
        actor_role=UserRole.STUDENT,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "delivery_channel": open_token.delivery_channel.value,
            "token_version": student.token_version,
            "revoked_sessions": revoked_sessions,
        },
    )
    db.commit()
    rate_limiter.reset(rule=REDEEM_RESET_ACCOUNT_RULE, raw_key=acct_rl_key)

    return RedeemAssistedResetResponse(reset=True, student_id=student.id)
