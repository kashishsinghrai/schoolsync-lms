"""Dual-client transport negotiation, strict Origin checks, and cookie CSRF protection."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from urllib.parse import urlparse

from fastapi import Request, Response

from app.core.config import Settings
from app.core.errors import AppError
from app.models.enums import ClientPlatform

REFRESH_COOKIE_NAME = "schoolsync_refresh"
REFRESH_COOKIE_PATH = "/api/v1/auth"
CSRF_COOKIE_NAME = "schoolsync_csrf"
CSRF_HEADER_NAME = "x-csrf-token"


@dataclass(frozen=True, slots=True)
class ClientTransportContext:
    """Resolved client platform and refresh token delivery channel."""

    has_origin: bool
    client_platform: ClientPlatform
    use_cookie_delivery: bool


def _is_origin_allowed(origin: str, request: Request, app_settings: Settings) -> bool:
    """Allow configured CORS origins, plus non-production Swagger UI same-origin."""
    normalized = origin.strip().rstrip("/")
    allowed = {item.rstrip("/") for item in app_settings.cors_origins}
    if normalized in allowed:
        return True
    if app_settings.app_env != "production":
        server_origin = str(request.base_url).rstrip("/")
        if normalized == server_origin:
            return True
    return False


def _validate_client_platform_header(raw_value: str | None) -> str:
    """Normalize optional X-Client-Platform header and reject unknown client modes."""
    normalized = (raw_value or "").strip().lower()
    if normalized and normalized not in {"web", "mobile"}:
        raise AppError(
            400,
            "INVALID_CLIENT_PLATFORM",
            "X-Client-Platform must be either 'web' or 'mobile'.",
        )
    return normalized


def _verify_cookie_csrf(request: Request, app_settings: Settings) -> None:
    """Enforce Sec-Fetch-Site, Referer origin, and double-submit CSRF cookie/header match."""
    sec_fetch_site = (request.headers.get("sec-fetch-site") or "").strip().lower()
    if sec_fetch_site == "cross-site":
        raise AppError(403, "CSRF_VALIDATION_FAILED", "Cross-site cookie request rejected.")

    if not request.headers.get("origin"):
        referer = request.headers.get("referer")
        if referer:
            parsed = urlparse(referer)
            referer_origin = f"{parsed.scheme}://{parsed.netloc}" if parsed.netloc else ""
            if not referer_origin or not _is_origin_allowed(
                referer_origin, request, app_settings
            ):
                raise AppError(403, "CSRF_VALIDATION_FAILED", "Referer origin is not allowed.")

    csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME)
    csrf_header = request.headers.get(CSRF_HEADER_NAME)
    if (
        not csrf_cookie
        or not csrf_header
        or not secrets.compare_digest(csrf_cookie, csrf_header.strip())
    ):
        raise AppError(
            403,
            "CSRF_VALIDATION_FAILED",
            "Missing or invalid CSRF token for cookie session request.",
        )


def resolve_login_transport(request: Request, app_settings: Settings) -> ClientTransportContext:
    """Enforce browser Origin rule so browsers never receive refresh tokens in JSON."""
    origin = (request.headers.get("origin") or "").strip()
    platform_hdr = _validate_client_platform_header(request.headers.get("x-client-platform"))

    if origin:
        if not _is_origin_allowed(origin, request, app_settings):
            raise AppError(403, "CORS_ORIGIN_NOT_ALLOWED", "Origin is not allowed.")
        # Never give browsers refresh tokens in JSON even if X-Client-Platform: mobile is sent,
        # so XSS cannot exfiltrate long-lived refresh tokens from browser memory/storage.
        if platform_hdr == "mobile":
            raise AppError(
                400,
                "INVALID_CLIENT_PLATFORM",
                "Requests with an Origin header cannot request mobile JSON token delivery.",
            )
        return ClientTransportContext(
            has_origin=True,
            client_platform=ClientPlatform.WEB,
            use_cookie_delivery=True,
        )

    if platform_hdr == "mobile":
        return ClientTransportContext(
            has_origin=False,
            client_platform=ClientPlatform.MOBILE,
            use_cookie_delivery=False,
        )

    return ClientTransportContext(
        has_origin=False,
        client_platform=ClientPlatform.WEB,
        use_cookie_delivery=True,
    )


def resolve_refresh_or_logout_token(
    request: Request,
    *,
    body_refresh_token: str | None,
    app_settings: Settings,
) -> tuple[ClientTransportContext, str | None]:
    """Extract refresh token safely while enforcing browser Origin and cookie CSRF guards."""
    origin = (request.headers.get("origin") or "").strip()
    platform_hdr = _validate_client_platform_header(request.headers.get("x-client-platform"))
    cookie_token = request.cookies.get(REFRESH_COOKIE_NAME)

    if origin:
        if not _is_origin_allowed(origin, request, app_settings):
            raise AppError(403, "CORS_ORIGIN_NOT_ALLOWED", "Origin is not allowed.")
        if platform_hdr == "mobile" or body_refresh_token is not None:
            raise AppError(
                400,
                "INVALID_CLIENT_PLATFORM",
                "Browser requests must use HttpOnly cookie transport without body tokens.",
            )
        _verify_cookie_csrf(request, app_settings)
        return (
            ClientTransportContext(
                has_origin=True,
                client_platform=ClientPlatform.WEB,
                use_cookie_delivery=True,
            ),
            cookie_token,
        )

    if platform_hdr == "mobile":
        if cookie_token is not None:
            raise AppError(
                400,
                "INVALID_CLIENT_PLATFORM",
                "Mobile requests cannot combine refresh cookies with mobile header transport.",
            )
        return (
            ClientTransportContext(
                has_origin=False,
                client_platform=ClientPlatform.MOBILE,
                use_cookie_delivery=False,
            ),
            body_refresh_token,
        )

    if body_refresh_token is not None and cookie_token is None:
        raise AppError(
            400,
            "INVALID_CLIENT_PLATFORM",
            "Refresh token JSON body requires X-Client-Platform: mobile without Origin.",
        )

    _verify_cookie_csrf(request, app_settings)
    return (
        ClientTransportContext(
            has_origin=False,
            client_platform=ClientPlatform.WEB,
            use_cookie_delivery=True,
        ),
        cookie_token,
    )


def set_auth_cookies(
    response: Response,
    *,
    raw_refresh_token: str,
    app_settings: Settings,
    max_age_seconds: int,
) -> None:
    """Attach HttpOnly refresh cookie and JS-readable double-submit CSRF cookie."""
    # Keep the refresh cookie unreadable by JS and scoped to /api/v1/auth so it is never sent
    # on normal API calls, while exposing schoolsync_csrf for the X-CSRF-Token header check.
    is_secure = app_settings.app_env == "production"
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=raw_refresh_token,
        max_age=max_age_seconds,
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        samesite="lax",
        secure=is_secure,
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=secrets.token_urlsafe(32),
        max_age=max_age_seconds,
        path="/",
        httponly=False,
        samesite="lax",
        secure=is_secure,
    )


def clear_auth_cookies(response: Response, *, app_settings: Settings) -> None:
    """Clear auth refresh and CSRF cookies on browser logout."""
    is_secure = app_settings.app_env == "production"
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        samesite="lax",
        secure=is_secure,
    )
    response.delete_cookie(
        key=CSRF_COOKIE_NAME,
        path="/",
        httponly=False,
        samesite="lax",
        secure=is_secure,
    )
