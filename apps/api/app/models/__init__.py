"""ORM model registry imported by Alembic and application startup."""

from app.models.academic import (
    AcademicYear,
    SchoolClass,
    Section,
    StudentEnrolment,
    TeacherSectionAssignment,
)
from app.models.attendance import AttendanceRecord, AttendanceSession
from app.models.auth import (
    AuthRateLimit,
    EmailVerificationToken,
    Invite,
    PasswordResetToken,
    RefreshToken,
)
from app.models.enums import (
    AttendanceCaptureMode,
    AttendanceConsentState,
    AttendanceSessionStatus,
    AttendanceStatus,
    ClientPlatform,
    ConsentCaptureChannel,
    ConsentStatus,
    ConsentType,
    EnrolmentStatus,
    InviteRole,
    LinkStatus,
    PasswordResetChannel,
    RateLimitScope,
    RelationshipType,
    SchoolStatus,
    TeacherAssignmentRole,
    UserRole,
)
from app.models.governance import AuditLog, ParentConsent
from app.models.school import School
from app.models.user import ParentStudent, StudentProfile, User

__all__ = [
    "AcademicYear",
    "AttendanceCaptureMode",
    "AttendanceConsentState",
    "AttendanceRecord",
    "AttendanceSession",
    "AttendanceSessionStatus",
    "AttendanceStatus",
    "AuditLog",
    "AuthRateLimit",
    "ClientPlatform",
    "ConsentCaptureChannel",
    "ConsentStatus",
    "ConsentType",
    "EmailVerificationToken",
    "EnrolmentStatus",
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
    "SchoolClass",
    "SchoolStatus",
    "Section",
    "StudentEnrolment",
    "StudentProfile",
    "TeacherAssignmentRole",
    "TeacherSectionAssignment",
    "User",
    "UserRole",
]
