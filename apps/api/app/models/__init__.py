"""ORM model registry imported by Alembic and application startup."""

from app.models.auth import (
    AuthRateLimit,
    EmailVerificationToken,
    Invite,
    PasswordResetToken,
    RefreshToken,
)
from app.models.enums import (
    ClientPlatform,
    ConsentCaptureChannel,
    ConsentStatus,
    ConsentType,
    InviteRole,
    LinkStatus,
    PasswordResetChannel,
    RateLimitScope,
    RelationshipType,
    SchoolStatus,
    UserRole,
)
from app.models.governance import AuditLog, ParentConsent
from app.models.school import School
from app.models.user import ParentStudent, StudentProfile, User

__all__ = [
    "AuditLog",
    "AuthRateLimit",
    "ClientPlatform",
    "ConsentCaptureChannel",
    "ConsentStatus",
    "ConsentType",
    "EmailVerificationToken",
    "Invite",
    "InviteRole",
    "LinkStatus",
    "ParentConsent",
    "ParentStudent",
    "PasswordResetChannel",
    "PasswordResetToken",
    "RateLimitScope",
    "RefreshToken",
    "RelationshipType",
    "School",
    "SchoolStatus",
    "StudentProfile",
    "User",
    "UserRole",
]
