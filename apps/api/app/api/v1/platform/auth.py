"""Platform SUPER_ADMIN authentication route."""

from __future__ import annotations

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse

from app.api.deps import AppSettings, DBSession, RateLimiterDep
from app.api.v1.auth import build_token_json_response
from app.core.network import extract_client_ip
from app.core.transport import resolve_login_transport
from app.schemas.auth import PlatformLoginRequest, TokenSessionResponse
from app.services.auth_sessions import login_platform_admin

router = APIRouter(prefix="/platform/auth", tags=["Platform Authentication"])


@router.post(
    "/login",
    status_code=status.HTTP_200_OK,
    response_model=TokenSessionResponse,
)
def platform_login_endpoint(
    payload: PlatformLoginRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    rate_limiter: RateLimiterDep,
) -> JSONResponse:
    """Authenticate a SUPER_ADMIN account without requiring school_code."""
    transport = resolve_login_transport(request, app_settings)
    client_ip = extract_client_ip(request, app_settings.trusted_proxies)
    result = login_platform_admin(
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
