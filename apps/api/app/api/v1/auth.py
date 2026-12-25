"""Authentication routes: registration, verification, dual-client login, refresh, logout, /me."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, Request, Response, status
from fastapi.responses import JSONResponse

from app.api.deps import AppSettings, CurrentUser, DBSession, EmailAdapterDep, RateLimiterDep
from app.core.network import extract_client_ip
from app.core.transport import (
    ClientTransportContext,
    clear_auth_cookies,
    resolve_login_transport,
    resolve_refresh_or_logout_token,
    set_auth_cookies,
)
from app.schemas.auth import (
    LogoutAllResponse,
    LogoutRequest,
    LogoutResponse,
    MeResponse,
    RefreshTokenRequest,
    RegisterSchoolRequest,
    RegisterSchoolResponse,
    SchoolLoginRequest,
    TokenSessionResponse,
    VerifyEmailRequest,
    VerifyEmailResponse,
)
from app.schemas.onboarding import (
    AcceptInviteRequest,
    AcceptInviteResponse,
    ActivateStudentRequest,
    ActivateStudentResponse,
)
from app.schemas.password_reset import (
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    RedeemAssistedResetRequest,
    RedeemAssistedResetResponse,
    ResetPasswordRequest,
    ResetPasswordResponse,
)
from app.services.auth_sessions import (
    IssuedSessionResult,
    get_me_profile,
    login_school_user,
    logout_all_sessions,
    logout_session,
    refresh_session,
)
from app.services.onboarding import accept_invite, activate_student_with_code
from app.services.password_reset import (
    redeem_assisted_reset,
    request_forgot_password,
    reset_password_with_token,
)
from app.services.rate_limit import (
    REGISTER_SCHOOL_ACCOUNT_RULE,
    REGISTER_SCHOOL_IP_RULE,
    VERIFY_EMAIL_IP_RULE,
)
from app.services.school_registration import register_school, verify_school_admin_email

router = APIRouter(prefix="/auth", tags=["Authentication"])


def build_token_json_response(
    result: IssuedSessionResult,
    *,
    transport: ClientTransportContext,
    app_settings: AppSettings,
) -> JSONResponse:
    """Serialize session payload and omit refresh_token completely when using cookie delivery."""
    # Exclude refresh_token from browser JSON bodies so page JS only ever holds the access JWT.
    exclude_fields = {"refresh_token"} if transport.use_cookie_delivery else set()
    content = result.payload.model_dump(mode="json", exclude=exclude_fields)
    response = JSONResponse(status_code=status.HTTP_200_OK, content=content)
    if transport.use_cookie_delivery:
        set_auth_cookies(
            response,
            raw_refresh_token=result.raw_refresh_token,
            app_settings=app_settings,
            max_age_seconds=result.refresh_max_age_seconds,
        )
    return response


@router.post(
    "/register-school",
    status_code=status.HTTP_201_CREATED,
    response_model=RegisterSchoolResponse,
)
def register_school_endpoint(
    payload: RegisterSchoolRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    email_adapter: EmailAdapterDep,
    rate_limiter: RateLimiterDep,
) -> RegisterSchoolResponse:
    """Register a pending school tenant and initial unverified SCHOOL_ADMIN."""
    client_ip = extract_client_ip(request, app_settings.trusted_proxies)
    rate_limiter.enforce(rule=REGISTER_SCHOOL_IP_RULE, raw_key=client_ip)
    rate_limiter.enforce(
        rule=REGISTER_SCHOOL_ACCOUNT_RULE,
        raw_key=f"{payload.school_code}:{payload.admin_email}",
    )

    return register_school(
        db,
        payload=payload,
        app_settings=app_settings,
        email_adapter=email_adapter,
        client_ip=client_ip,
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/verify-email",
    status_code=status.HTTP_200_OK,
    response_model=VerifyEmailResponse,
)
def verify_email_endpoint(
    payload: VerifyEmailRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    rate_limiter: RateLimiterDep,
) -> VerifyEmailResponse:
    """Verify the initial SCHOOL_ADMIN email before 24h expiry."""
    client_ip = extract_client_ip(request, app_settings.trusted_proxies)
    rate_limiter.enforce(rule=VERIFY_EMAIL_IP_RULE, raw_key=client_ip)

    return verify_school_admin_email(
        db,
        raw_token=payload.token,
        client_ip=client_ip,
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/login",
    status_code=status.HTTP_200_OK,
    response_model=TokenSessionResponse,
)
def school_login_endpoint(
    payload: SchoolLoginRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    rate_limiter: RateLimiterDep,
) -> JSONResponse:
    """Authenticate a school user (staff/parent with role, or student via admission/card)."""
    transport = resolve_login_transport(request, app_settings)
    client_ip = extract_client_ip(request, app_settings.trusted_proxies)
    result = login_school_user(
        db,
        payload=payload,
        client_ip=client_ip,
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
        transport=transport,
        app_settings=app_settings,
        rate_limiter=rate_limiter,
    )
    return build_token_json_response(result, transport=transport, app_settings=app_settings)


@router.post(
    "/refresh",
    status_code=status.HTTP_200_OK,
    response_model=TokenSessionResponse,
)
def refresh_token_endpoint(
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    rate_limiter: RateLimiterDep,
    payload: Annotated[RefreshTokenRequest | None, Body()] = None,
) -> JSONResponse:
    """Rotate refresh token with 10s 409 grace window and post-10s theft revocation."""
    transport, raw_token = resolve_refresh_or_logout_token(
        request,
        body_refresh_token=payload.refresh_token if payload else None,
        app_settings=app_settings,
    )
    client_ip = extract_client_ip(request, app_settings.trusted_proxies)
    result = refresh_session(
        db,
        raw_refresh_token=raw_token,
        client_ip=client_ip,
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
        transport=transport,
        app_settings=app_settings,
        rate_limiter=rate_limiter,
    )
    return build_token_json_response(result, transport=transport, app_settings=app_settings)


@router.post(
    "/logout",
    status_code=status.HTTP_200_OK,
    response_model=LogoutResponse,
)
def logout_endpoint(
    request: Request,
    response: Response,
    db: DBSession,
    app_settings: AppSettings,
    payload: Annotated[LogoutRequest | None, Body()] = None,
) -> LogoutResponse:
    """Revoke current refresh token family and clear browser session cookies."""
    transport, raw_token = resolve_refresh_or_logout_token(
        request,
        body_refresh_token=payload.refresh_token if payload else None,
        app_settings=app_settings,
    )
    client_ip = extract_client_ip(request, app_settings.trusted_proxies)
    result = logout_session(
        db,
        raw_refresh_token=raw_token,
        client_ip=client_ip,
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )
    if transport.use_cookie_delivery:
        clear_auth_cookies(response, app_settings=app_settings)
    return result


@router.post(
    "/logout-all",
    status_code=status.HTTP_200_OK,
    response_model=LogoutAllResponse,
)
def logout_all_endpoint(
    request: Request,
    response: Response,
    db: DBSession,
    app_settings: AppSettings,
    current_user: CurrentUser,
) -> LogoutAllResponse:
    """Immediately revoke all sessions and bump token_version for the authenticated user."""
    client_ip = extract_client_ip(request, app_settings.trusted_proxies)
    result = logout_all_sessions(
        db,
        current_user=current_user,
        client_ip=client_ip,
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )
    clear_auth_cookies(response, app_settings=app_settings)
    return result


@router.get(
    "/me",
    status_code=status.HTTP_200_OK,
    response_model=MeResponse,
)
def me_endpoint(
    db: DBSession,
    current_user: CurrentUser,
) -> MeResponse:
    """Return authenticated principal profile, tenant metadata, and self student profile."""
    return get_me_profile(db, current_user=current_user)


@router.post(
    "/accept-invite",
    status_code=status.HTTP_200_OK,
    response_model=AcceptInviteResponse,
)
def accept_invite_endpoint(
    payload: AcceptInviteRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    rate_limiter: RateLimiterDep,
) -> AcceptInviteResponse:
    """Redeem an emailed invite token to activate staff, parent, or consented student."""
    client_ip = extract_client_ip(request, app_settings.trusted_proxies)
    return accept_invite(
        db,
        payload=payload,
        rate_limiter=rate_limiter,
        client_ip=client_ip,
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/activate-student",
    status_code=status.HTTP_200_OK,
    response_model=ActivateStudentResponse,
)
def activate_student_endpoint(
    payload: ActivateStudentRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    rate_limiter: RateLimiterDep,
) -> ActivateStudentResponse:
    """Activate a student with an 8-char code verified strictly before consent check."""
    client_ip = extract_client_ip(request, app_settings.trusted_proxies)
    return activate_student_with_code(
        db,
        payload=payload,
        app_settings=app_settings,
        rate_limiter=rate_limiter,
        client_ip=client_ip,
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/forgot-password",
    status_code=status.HTTP_200_OK,
    response_model=ForgotPasswordResponse,
)
def forgot_password_endpoint(
    payload: ForgotPasswordRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    email_adapter: EmailAdapterDep,
    rate_limiter: RateLimiterDep,
) -> ForgotPasswordResponse:
    """Dispatch a 30m email reset link with anti-enumeration response and timing parity."""
    client_ip = extract_client_ip(request, app_settings.trusted_proxies)
    return request_forgot_password(
        db,
        payload=payload,
        app_settings=app_settings,
        email_adapter=email_adapter,
        rate_limiter=rate_limiter,
        client_ip=client_ip,
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/reset-password",
    status_code=status.HTTP_200_OK,
    response_model=ResetPasswordResponse,
)
def reset_password_endpoint(
    payload: ResetPasswordRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    rate_limiter: RateLimiterDep,
) -> ResetPasswordResponse:
    """Redeem an emailed reset token, update password, and revoke active sessions."""
    client_ip = extract_client_ip(request, app_settings.trusted_proxies)
    return reset_password_with_token(
        db,
        payload=payload,
        rate_limiter=rate_limiter,
        client_ip=client_ip,
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/redeem-assisted-reset",
    status_code=status.HTTP_200_OK,
    response_model=RedeemAssistedResetResponse,
)
def redeem_assisted_reset_endpoint(
    payload: RedeemAssistedResetRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    rate_limiter: RateLimiterDep,
) -> RedeemAssistedResetResponse:
    """Redeem an assisted student reset code for an already-activated consented student."""
    client_ip = extract_client_ip(request, app_settings.trusted_proxies)
    return redeem_assisted_reset(
        db,
        payload=payload,
        app_settings=app_settings,
        rate_limiter=rate_limiter,
        client_ip=client_ip,
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )
