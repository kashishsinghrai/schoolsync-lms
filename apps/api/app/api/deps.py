"""FastAPI authentication, tenant gate, and service dependency providers."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.enums import ConsentType, SchoolStatus, UserRole
from app.models.school import School
from app.models.user import User
from app.services.ai_gateway import AIGatewayProvider
from app.services.consent import has_valid_consent
from app.services.email import EmailAdapter
from app.services.rate_limit import RateLimiter
from app.services.storage import AttachmentStorageAdapter

_bearer_scheme = HTTPBearer(
    auto_error=False,
    scheme_name="BearerAuth",
    description="Paste the JWT access_token returned by login.",
)


def get_settings_dep(request: Request) -> Settings:
    """Return active Settings bound to the FastAPI app instance."""
    return request.app.state.settings


def get_email_adapter(request: Request) -> EmailAdapter:
    """Return the configured EmailAdapter bound to the FastAPI app instance."""
    return request.app.state.email_adapter


def get_rate_limiter(request: Request) -> RateLimiter:
    """Return the active RateLimiter bound to the FastAPI app instance."""
    return request.app.state.rate_limiter


def get_ai_gateway(request: Request) -> AIGatewayProvider:
    """Return the active AIGatewayProvider bound to the FastAPI app instance."""
    return request.app.state.ai_gateway


def get_attachment_storage(request: Request) -> AttachmentStorageAdapter:
    """Return the active AttachmentStorageAdapter bound to the FastAPI app instance."""
    return request.app.state.attachment_storage


def assert_school_active_for_auth(school: School | None) -> None:
    """Reject authentication/access for unapproved, rejected, or suspended schools."""
    if school is None:
        raise AppError(403, "SCHOOL_NOT_FOUND", "Associated school was not found.")
    if school.status == SchoolStatus.PENDING_APPROVAL:
        raise AppError(
            403,
            "SCHOOL_PENDING_APPROVAL",
            "School registration is pending platform approval.",
        )
    if school.status == SchoolStatus.REJECTED:
        raise AppError(
            403,
            "SCHOOL_REJECTED",
            "School registration has been rejected.",
        )
    if school.status == SchoolStatus.SUSPENDED:
        raise AppError(
            403,
            "SCHOOL_SUSPENDED",
            "School access has been suspended.",
        )


BearerCredentials = Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)]
DBSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings_dep)]
EmailAdapterDep = Annotated[EmailAdapter, Depends(get_email_adapter)]
RateLimiterDep = Annotated[RateLimiter, Depends(get_rate_limiter)]
AIGatewayDep = Annotated[AIGatewayProvider, Depends(get_ai_gateway)]
AttachmentStorageDep = Annotated[AttachmentStorageAdapter, Depends(get_attachment_storage)]


def get_current_user(
    credentials: BearerCredentials,
    db: DBSession,
    app_settings: AppSettings,
) -> User:
    """Authenticate an access Bearer JWT against live user, token_version, and school state."""
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials.strip()
    ):
        raise AppError(401, "AUTH_REQUIRED", "Authentication credentials were not provided.")

    claims = decode_access_token(credentials.credentials.strip(), app_settings)
    user = db.get(User, claims.user_id)
    if user is None:
        raise AppError(401, "INVALID_TOKEN", "Invalid or expired authentication token.")

    # Compare token_version against DB so password resets, logout-all, consent revocation,
    # and school suspension invalidate active 15m JWTs immediately.
    if user.token_version != claims.token_version:
        raise AppError(401, "TOKEN_REVOKED", "Authentication token has been revoked.")

    if user.role != claims.role or user.school_id != claims.school_id:
        raise AppError(401, "INVALID_TOKEN", "Token claims do not match account state.")

    if not user.is_active or user.activated_at is None:
        raise AppError(403, "ACCOUNT_INACTIVE", "Account is disabled or not activated.")

    if user.school_id is not None:
        school = db.get(School, user.school_id)
        assert_school_active_for_auth(school)

    # Re-check active parental DATA_PROCESSING consent on every student request so revoking
    # consent cuts off portal access immediately instead of waiting for JWT expiry.
    if user.role == UserRole.STUDENT and user.school_id is not None:
        if not has_valid_consent(
            db,
            school_id=user.school_id,
            student_id=user.id,
            consent_type=ConsentType.DATA_PROCESSING,
        ):
            raise AppError(
                403,
                "CONSENT_REQUIRED",
                "Parental data processing consent is missing or revoked.",
            )

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_super_admin(current_user: CurrentUser) -> User:
    """Allow strictly platform SUPER_ADMIN accounts with NULL school_id."""
    if current_user.role != UserRole.SUPER_ADMIN or current_user.school_id is not None:
        raise AppError(403, "FORBIDDEN", "Platform SUPER_ADMIN privileges required.")
    return current_user


SuperAdminUser = Annotated[User, Depends(require_super_admin)]


def require_school_roles(*allowed_roles: UserRole) -> Callable[[CurrentUser], User]:
    """Build a school-tenant authorization guard rejecting SUPER_ADMIN and wrong roles."""

    def _dependency(current_user: CurrentUser) -> User:
        # Block SUPER_ADMIN explicitly so platform admins cannot browse school PII endpoints.
        if (
            current_user.role == UserRole.SUPER_ADMIN
            or current_user.school_id is None
            or current_user.role not in allowed_roles
        ):
            raise AppError(403, "FORBIDDEN", "School-scoped permissions required.")
        return current_user

    return _dependency
