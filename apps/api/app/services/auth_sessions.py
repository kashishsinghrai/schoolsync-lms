"""Authentication, token rotation, concurrent grace, logout, and /me services."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api.deps import assert_school_active_for_auth
from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_token,
    verify_dummy_password,
    verify_password,
)
from app.core.transport import ClientTransportContext
from app.models.auth import RefreshToken
from app.models.enums import ClientPlatform, ConsentType, SchoolStatus, UserRole
from app.models.school import School
from app.models.user import StudentProfile, User
from app.schemas.auth import (
    AuthSchoolResponse,
    AuthUserResponse,
    LogoutAllResponse,
    LogoutResponse,
    MeResponse,
    PlatformLoginRequest,
    SchoolLoginRequest,
    StaffOrParentLoginRequest,
    StudentAdmissionLoginRequest,
    StudentCardLoginRequest,
    StudentProfileSummaryResponse,
    TokenSessionResponse,
)
from app.services.audit import record_audit_log
from app.services.consent import assert_student_consent
from app.services.rate_limit import (
    LOGIN_ACCOUNT_RULE,
    LOGIN_IP_RULE,
    REFRESH_SESSION_RULE,
    RateLimiter,
)


@dataclass(frozen=True, slots=True)
class IssuedSessionResult:
    """Issued access/refresh tokens ready for cookie or JSON transport serialization."""

    payload: TokenSessionResponse
    raw_refresh_token: str
    refresh_max_age_seconds: int


def _to_auth_user(user: User) -> AuthUserResponse:
    return AuthUserResponse(
        id=user.id,
        school_id=user.school_id,
        role=user.role,
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        username=user.username,
        must_change_password=user.must_change_password,
        email_verified_at=user.email_verified_at,
        activated_at=user.activated_at,
        last_login_at=user.last_login_at,
    )


def _to_auth_school(school: School | None) -> AuthSchoolResponse | None:
    if school is None:
        return None
    return AuthSchoolResponse(
        id=school.id,
        name=school.name,
        code=school.code,
        status=school.status,
    )


def _lookup_school_by_code(db: Session, school_code: str) -> School | None:
    """Find active/non-rejected school by code, falling back to latest rejected school.

    Falling back lets login report 403 SCHOOL_REJECTED after valid credentials instead of
    returning a misleading 401 INVALID_CREDENTIALS when a school registration was denied.
    """
    active_school = db.execute(
        select(School).where(School.code == school_code, School.status != SchoolStatus.REJECTED)
    ).scalar_one_or_none()
    if active_school is not None:
        return active_school
    return db.execute(
        select(School)
        .where(School.code == school_code, School.status == SchoolStatus.REJECTED)
        .order_by(School.created_at.desc(), School.id.desc())
        .limit(1)
    ).scalar_one_or_none()


def _resolve_school_principal(
    db: Session,
    payload: SchoolLoginRequest,
) -> tuple[User | None, School | None, str]:
    """Resolve user, school, and rate-limit account key for any school login payload."""
    if isinstance(payload, StaffOrParentLoginRequest):
        normalized_ident = (
            payload.identifier.lower()
            if payload.identifier_type == "email"
            else payload.identifier
        )
        rl_key = (
            f"school:{payload.school_code}:{payload.role.value}:"
            f"{payload.identifier_type}:{normalized_ident}"
        )
        school = _lookup_school_by_code(db, payload.school_code)
        if school is None:
            return None, None, rl_key

        column = User.email if payload.identifier_type == "email" else User.phone
        user = db.execute(
            select(User).where(
                User.school_id == school.id,
                User.role == payload.role,
                column == normalized_ident,
            )
        ).scalar_one_or_none()
        return user, school, rl_key

    if isinstance(payload, StudentAdmissionLoginRequest):
        adm_lower = payload.admission_number.lower()
        rl_key = f"school:{payload.school_code}:STUDENT:admission:{adm_lower}"
        school = _lookup_school_by_code(db, payload.school_code)
        if school is None:
            return None, None, rl_key

        user = db.execute(
            select(User)
            .join(
                StudentProfile,
                (StudentProfile.school_id == User.school_id)
                & (StudentProfile.user_id == User.id),
            )
            .where(
                User.school_id == school.id,
                User.role == UserRole.STUDENT,
                func.lower(StudentProfile.admission_number) == adm_lower,
            )
        ).scalar_one_or_none()
        if user is None:
            user = db.execute(
                select(User).where(
                    User.school_id == school.id,
                    User.role == UserRole.STUDENT,
                    User.username == adm_lower,
                )
            ).scalar_one_or_none()
        return user, school, rl_key

    if not isinstance(payload, StudentCardLoginRequest):
        raise TypeError("Expected StudentCardLoginRequest for student card login lookup.")
    rl_key = f"card:STUDENT:{payload.student_card_code}"
    row = db.execute(
        select(User, School)
        .join(
            StudentProfile,
            (StudentProfile.school_id == User.school_id) & (StudentProfile.user_id == User.id),
        )
        .join(School, School.id == User.school_id)
        .where(
            User.role == UserRole.STUDENT,
            func.upper(StudentProfile.student_card_code) == payload.student_card_code,
        )
    ).one_or_none()
    if row is None:
        return None, None, rl_key
    return row[0], row[1], rl_key


def _complete_login(
    db: Session,
    *,
    user: User | None,
    school: School | None,
    plain_password: str,
    account_rl_key: str,
    client_ip: str,
    user_agent: str | None,
    request_id: str | None,
    transport: ClientTransportContext,
    app_settings: Settings,
    rate_limiter: RateLimiter,
) -> IssuedSessionResult:
    """Authenticate password in timing-symmetric manner, enforce state gates, and issue tokens."""
    rate_limiter.check_not_locked(rule=LOGIN_IP_RULE, raw_key=client_ip)
    rate_limiter.check_not_locked(rule=LOGIN_ACCOUNT_RULE, raw_key=account_rl_key)

    # Verify password timing symmetrically first; enforce school, active, and consent gates
    # afterward so unauthenticated callers cannot probe school status or student consent state.
    if user is None or user.password_hash is None:
        verify_dummy_password(plain_password)
        rate_limiter.record_failure(rule=LOGIN_ACCOUNT_RULE, raw_key=account_rl_key)
        rate_limiter.record_failure(rule=LOGIN_IP_RULE, raw_key=client_ip)
        raise AppError(401, "INVALID_CREDENTIALS", "Invalid credentials.")

    if not verify_password(plain_password, user.password_hash):
        rate_limiter.record_failure(rule=LOGIN_ACCOUNT_RULE, raw_key=account_rl_key)
        rate_limiter.record_failure(rule=LOGIN_IP_RULE, raw_key=client_ip)
        raise AppError(401, "INVALID_CREDENTIALS", "Invalid credentials.")

    # Verify tenant/account status only after valid password proof to avoid enumeration.
    if user.role != UserRole.SUPER_ADMIN:
        assert_school_active_for_auth(school)

    if not user.is_active or user.activated_at is None:
        raise AppError(403, "ACCOUNT_INACTIVE", "Account is disabled or not activated.")

    # Re-check active parental DATA_PROCESSING consent so revoked consent stops session renewal.
    if user.role == UserRole.STUDENT and user.school_id is not None:
        assert_student_consent(
            db,
            school_id=user.school_id,
            student_id=user.id,
            consent_type=ConsentType.DATA_PROCESSING,
        )

    rate_limiter.reset(rule=LOGIN_ACCOUNT_RULE, raw_key=account_rl_key)

    now = datetime.now(UTC)
    raw_refresh, refresh_digest = generate_opaque_token()
    family_id = uuid.uuid4()
    ttl_days = (
        app_settings.refresh_token_mobile_expire_days
        if transport.client_platform == ClientPlatform.MOBILE
        else app_settings.refresh_token_web_expire_days
    )
    max_age_seconds = ttl_days * 86_400

    user.last_login_at = now
    refresh_row = RefreshToken(
        user_id=user.id,
        school_id=user.school_id,
        family_id=family_id,
        token_hash=refresh_digest,
        client_platform=transport.client_platform,
        user_agent=user_agent[:512] if user_agent else None,
        ip_address=client_ip[:45] if client_ip else None,
        expires_at=now + timedelta(seconds=max_age_seconds),
    )
    db.add(refresh_row)
    db.flush()

    record_audit_log(
        db,
        action="USER_LOGGED_IN",
        entity_type="user",
        entity_id=user.id,
        school_id=user.school_id,
        actor_user_id=user.id,
        actor_role=user.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "family_id": str(family_id),
            "client_platform": transport.client_platform.value,
        },
    )
    db.commit()

    access_token, expires_in = create_access_token(
        user=user,
        app_settings=app_settings,
        now=now,
    )
    payload = TokenSessionResponse(
        access_token=access_token,
        expires_in=expires_in,
        refresh_token=None if transport.use_cookie_delivery else raw_refresh,
        user=_to_auth_user(user),
        school=_to_auth_school(school),
    )
    return IssuedSessionResult(
        payload=payload,
        raw_refresh_token=raw_refresh,
        refresh_max_age_seconds=max_age_seconds,
    )


def login_school_user(
    db: Session,
    *,
    payload: SchoolLoginRequest,
    client_ip: str,
    user_agent: str | None,
    request_id: str | None,
    transport: ClientTransportContext,
    app_settings: Settings,
    rate_limiter: RateLimiter,
) -> IssuedSessionResult:
    """Authenticate SCHOOL_ADMIN, TEACHER, PARENT, or STUDENT and start a token family."""
    user, school, account_rl_key = _resolve_school_principal(db, payload)
    return _complete_login(
        db,
        user=user,
        school=school,
        plain_password=payload.password,
        account_rl_key=account_rl_key,
        client_ip=client_ip,
        user_agent=user_agent,
        request_id=request_id,
        transport=transport,
        app_settings=app_settings,
        rate_limiter=rate_limiter,
    )


def login_platform_admin(
    db: Session,
    *,
    payload: PlatformLoginRequest,
    client_ip: str,
    user_agent: str | None,
    request_id: str | None,
    transport: ClientTransportContext,
    app_settings: Settings,
    rate_limiter: RateLimiter,
) -> IssuedSessionResult:
    """Authenticate a platform SUPER_ADMIN without school_code."""
    account_rl_key = f"platform:SUPER_ADMIN:{payload.email}"
    user = db.execute(
        select(User).where(
            User.role == UserRole.SUPER_ADMIN,
            User.school_id.is_(None),
            User.email == payload.email,
        )
    ).scalar_one_or_none()
    return _complete_login(
        db,
        user=user,
        school=None,
        plain_password=payload.password,
        account_rl_key=account_rl_key,
        client_ip=client_ip,
        user_agent=user_agent,
        request_id=request_id,
        transport=transport,
        app_settings=app_settings,
        rate_limiter=rate_limiter,
    )


def refresh_session(
    db: Session,
    *,
    raw_refresh_token: str | None,
    client_ip: str,
    user_agent: str | None,
    request_id: str | None,
    transport: ClientTransportContext,
    app_settings: Settings,
    rate_limiter: RateLimiter,
) -> IssuedSessionResult:
    """Rotate refresh token with 10s 409 grace window and post-10s theft family revocation."""
    if not raw_refresh_token or len(raw_refresh_token.strip()) < 16:
        raise AppError(401, "INVALID_REFRESH_TOKEN", "Invalid refresh token.")

    digest = hash_token(raw_refresh_token.strip())
    ref = db.execute(
        select(RefreshToken.id, RefreshToken.family_id).where(RefreshToken.token_hash == digest)
    ).one_or_none()
    if ref is None:
        raise AppError(401, "INVALID_REFRESH_TOKEN", "Invalid refresh token.")

    token_id: uuid.UUID = ref[0]
    family_id: uuid.UUID = ref[1]

    # Rate limit refresh per session (family_id), never per shared school IP.
    rate_limiter.enforce(rule=REFRESH_SESSION_RULE, raw_key=str(family_id))

    token_row = db.execute(
        select(RefreshToken).where(RefreshToken.id == token_id).with_for_update()
    ).scalar_one()

    now = datetime.now(UTC)

    user = db.get(User, token_row.user_id)
    if user is None:
        raise AppError(401, "INVALID_REFRESH_TOKEN", "Invalid refresh token.")
    school = db.get(School, user.school_id) if user.school_id is not None else None

    if token_row.revoked_at is not None:
        grace_cutoff = timedelta(seconds=app_settings.refresh_grace_seconds)
        # Allow a short grace window after clean rotation so racing client tabs get 409 and
        # retry with the newer token instead of triggering false-positive theft revocation.
        if token_row.revoked_reason == "ROTATED" and (now - token_row.revoked_at) <= grace_cutoff:
            raise AppError(
                409,
                "REFRESH_CONCURRENT_RETRY",
                "Token already rotated; retry with the latest token.",
            )

        # Outside grace window or non-rotation revocation -> revoke entire family.
        family_rows = list(
            db.execute(
                select(RefreshToken)
                .where(
                    RefreshToken.family_id == family_id,
                    RefreshToken.revoked_at.is_(None),
                )
                .order_by(RefreshToken.created_at.asc(), RefreshToken.id.asc())
                .with_for_update()
            ).scalars()
        )
        for active_row in family_rows:
            active_row.revoked_at = now
            active_row.revoked_reason = "REUSE_DETECTED"

        record_audit_log(
            db,
            action="TOKEN_REUSE_DETECTED",
            entity_type="refresh_token",
            entity_id=token_row.id,
            school_id=user.school_id,
            actor_user_id=user.id,
            actor_role=user.role,
            request_id=request_id,
            ip_address=client_ip,
            user_agent=user_agent,
            after_state={
                "family_id": str(family_id),
                "prior_revoked_reason": token_row.revoked_reason,
                "revoked_family_tokens": len(family_rows),
            },
        )
        db.commit()
        raise AppError(
            401,
            "TOKEN_REUSE_DETECTED",
            "Refresh token reuse detected; session family revoked.",
        )

    if token_row.expires_at <= now:
        token_row.revoked_at = now
        token_row.revoked_reason = "EXPIRED"
        db.commit()
        raise AppError(401, "REFRESH_TOKEN_EXPIRED", "Refresh token has expired.")

    if user.role != UserRole.SUPER_ADMIN:
        assert_school_active_for_auth(school)
    if not user.is_active or user.activated_at is None:
        raise AppError(403, "ACCOUNT_INACTIVE", "Account is disabled or not activated.")

    # Re-check active parental DATA_PROCESSING consent so revoked consent stops session renewal.
    if user.role == UserRole.STUDENT and user.school_id is not None:
        assert_student_consent(
            db,
            school_id=user.school_id,
            student_id=user.id,
            consent_type=ConsentType.DATA_PROCESSING,
        )

    new_raw_refresh, new_digest = generate_opaque_token()
    ttl_days = (
        app_settings.refresh_token_mobile_expire_days
        if token_row.client_platform == ClientPlatform.MOBILE
        else app_settings.refresh_token_web_expire_days
    )
    max_age_seconds = ttl_days * 86_400

    replacement = RefreshToken(
        user_id=user.id,
        school_id=user.school_id,
        family_id=token_row.family_id,
        token_hash=new_digest,
        client_platform=token_row.client_platform,
        user_agent=user_agent[:512] if user_agent else None,
        ip_address=client_ip[:45] if client_ip else None,
        expires_at=now + timedelta(seconds=max_age_seconds),
    )
    db.add(replacement)
    db.flush()

    token_row.revoked_at = now
    token_row.revoked_reason = "ROTATED"
    token_row.replaced_by_id = replacement.id

    db.commit()

    access_token, expires_in = create_access_token(
        user=user,
        app_settings=app_settings,
        now=now,
    )
    payload = TokenSessionResponse(
        access_token=access_token,
        expires_in=expires_in,
        refresh_token=None if transport.use_cookie_delivery else new_raw_refresh,
        user=_to_auth_user(user),
        school=_to_auth_school(school),
    )
    return IssuedSessionResult(
        payload=payload,
        raw_refresh_token=new_raw_refresh,
        refresh_max_age_seconds=max_age_seconds,
    )


def logout_session(
    db: Session,
    *,
    raw_refresh_token: str | None,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> LogoutResponse:
    """Revoke the current refresh token family cleanly (idempotent if already revoked)."""
    if not raw_refresh_token:
        return LogoutResponse(logged_out=True)

    digest = hash_token(raw_refresh_token.strip())
    token_row = db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == digest)
    ).scalar_one_or_none()
    if token_row is None:
        return LogoutResponse(logged_out=True)

    now = datetime.now(UTC)
    user = db.get(User, token_row.user_id)
    family_rows = list(
        db.execute(
            select(RefreshToken)
            .where(
                RefreshToken.family_id == token_row.family_id,
                RefreshToken.revoked_at.is_(None),
            )
            .order_by(RefreshToken.created_at.asc(), RefreshToken.id.asc())
            .with_for_update()
        ).scalars()
    )
    for row in family_rows:
        row.revoked_at = now
        row.revoked_reason = "LOGOUT"

    record_audit_log(
        db,
        action="LOGOUT",
        entity_type="refresh_token",
        entity_id=token_row.id,
        school_id=token_row.school_id,
        actor_user_id=token_row.user_id,
        actor_role=user.role if user is not None else None,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "family_id": str(token_row.family_id),
            "revoked_tokens": len(family_rows),
        },
    )
    db.commit()
    return LogoutResponse(logged_out=True)


def logout_all_sessions(
    db: Session,
    *,
    current_user: User,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> LogoutAllResponse:
    """Increment token_version and revoke every active refresh session for current_user."""
    now = datetime.now(UTC)
    locked_user = db.execute(
        select(User).where(User.id == current_user.id).with_for_update()
    ).scalar_one()
    locked_user.token_version += 1

    revoked_result = db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == locked_user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now, revoked_reason="LOGOUT_ALL")
    )
    revoked_count = int(revoked_result.rowcount or 0)

    record_audit_log(
        db,
        action="LOGOUT_ALL",
        entity_type="user",
        entity_id=locked_user.id,
        school_id=locked_user.school_id,
        actor_user_id=locked_user.id,
        actor_role=locked_user.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "token_version": locked_user.token_version,
            "revoked_sessions": revoked_count,
        },
    )
    db.commit()
    return LogoutAllResponse(logged_out_all=True, revoked_sessions=revoked_count)


def get_me_profile(db: Session, *, current_user: User) -> MeResponse:
    """Return authenticated principal summary plus school and self student profile if applicable."""
    school = db.get(School, current_user.school_id) if current_user.school_id is not None else None
    student_summary: StudentProfileSummaryResponse | None = None
    if current_user.role == UserRole.STUDENT:
        profile = db.execute(
            select(StudentProfile).where(StudentProfile.user_id == current_user.id)
        ).scalar_one_or_none()
        if profile is not None:
            student_summary = StudentProfileSummaryResponse(
                admission_number=profile.admission_number,
                student_card_code=profile.student_card_code,
                grade_level=profile.grade_level,
            )

    return MeResponse(
        user=_to_auth_user(current_user),
        school=_to_auth_school(school),
        student_profile=student_summary,
    )
