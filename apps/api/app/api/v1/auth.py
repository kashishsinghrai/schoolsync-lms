"""Public registration and email verification API routes."""

from __future__ import annotations

from fastapi import APIRouter, Request, status

from app.api.deps import AppSettings, DBSession, EmailAdapterDep, RateLimiterDep
from app.core.network import extract_client_ip
from app.schemas.auth import (
    RegisterSchoolRequest,
    RegisterSchoolResponse,
    VerifyEmailRequest,
    VerifyEmailResponse,
)
from app.services.rate_limit import (
    REGISTER_SCHOOL_ACCOUNT_RULE,
    REGISTER_SCHOOL_IP_RULE,
    VERIFY_EMAIL_IP_RULE,
)
from app.services.school_registration import register_school, verify_school_admin_email

router = APIRouter(prefix="/auth", tags=["Authentication"])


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
