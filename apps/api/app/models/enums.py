"""PostgreSQL native enum definitions for Phase 2 identity, consent, and auth models."""

from __future__ import annotations

import enum

import sqlalchemy as sa


class SchoolStatus(enum.StrEnum):
    """Lifecycle status of a school tenant."""

    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    SUSPENDED = "SUSPENDED"


class UserRole(enum.StrEnum):
    """Supported authorization roles across platform and school tenants."""

    SUPER_ADMIN = "SUPER_ADMIN"
    SCHOOL_ADMIN = "SCHOOL_ADMIN"
    TEACHER = "TEACHER"
    PARENT = "PARENT"
    STUDENT = "STUDENT"


class RelationshipType(enum.StrEnum):
    """Parent-to-student relationship classifications."""

    MOTHER = "MOTHER"
    FATHER = "FATHER"
    GUARDIAN = "GUARDIAN"


class LinkStatus(enum.StrEnum):
    """Activation state of a parent-student ownership link."""

    ACTIVE = "ACTIVE"
    REVOKED = "REVOKED"


class ConsentType(enum.StrEnum):
    """Categories of parental consent required for minors."""

    DATA_PROCESSING = "DATA_PROCESSING"
    ATTENDANCE_CARD = "ATTENDANCE_CARD"
    COMMUNICATIONS = "COMMUNICATIONS"


class ConsentStatus(enum.StrEnum):
    """Immutable decision value recorded on a consent ledger entry."""

    GRANTED = "GRANTED"
    REVOKED = "REVOKED"


class ConsentCaptureChannel(enum.StrEnum):
    """Channel through which parental consent or revocation was submitted."""

    MOBILE_APP = "MOBILE_APP"
    WEB_PORTAL = "WEB_PORTAL"
    ADMIN_OFFLINE_FORM = "ADMIN_OFFLINE_FORM"


class InviteRole(enum.StrEnum):
    """Tenant roles eligible for onboarding via invites."""

    SCHOOL_ADMIN = "SCHOOL_ADMIN"
    TEACHER = "TEACHER"
    PARENT = "PARENT"
    STUDENT = "STUDENT"


class ClientPlatform(enum.StrEnum):
    """Originating client platform for refresh token tracking."""

    WEB = "WEB"
    MOBILE = "MOBILE"


class PasswordResetChannel(enum.StrEnum):
    """Issuance mechanism for a password reset token."""

    EMAIL = "EMAIL"
    ADMIN_ASSISTED = "ADMIN_ASSISTED"
    PARENT_ASSISTED = "PARENT_ASSISTED"


class RateLimitScope(enum.StrEnum):
    """Partition key scope for rate-limit counters."""

    IP = "IP"
    ACCOUNT = "ACCOUNT"
    SESSION = "SESSION"


class EnrolmentStatus(enum.StrEnum):
    """Lifecycle status of a date-bounded student section enrolment."""

    ACTIVE = "ACTIVE"
    TRANSFERRED = "TRANSFERRED"
    WITHDRAWN = "WITHDRAWN"


class TeacherAssignmentRole(enum.StrEnum):
    """Role held by an assigned teacher within a class section."""

    CLASS_TEACHER = "CLASS_TEACHER"
    CO_TEACHER = "CO_TEACHER"


class AttendanceSessionStatus(enum.StrEnum):
    """Workflow lock state of a daily section attendance session."""

    OPEN = "OPEN"
    SUBMITTED = "SUBMITTED"
    LOCKED = "LOCKED"


class AttendanceStatus(enum.StrEnum):
    """Explicit attendance mark for an enrolled student (omitted rows mean NOT_MARKED)."""

    PRESENT = "PRESENT"
    ABSENT = "ABSENT"
    LATE = "LATE"
    HALF_DAY = "HALF_DAY"
    EXCUSED = "EXCUSED"


class AttendanceCaptureMode(enum.StrEnum):
    """Recording channel enforcing different consent rules."""

    ROSTER = "ROSTER"
    CARD_SCAN = "CARD_SCAN"


class AttendanceConsentState(enum.StrEnum):
    """Parental DATA_PROCESSING consent snapshot stored on each attendance mark."""

    GRANTED = "GRANTED"
    CONSENT_PENDING = "CONSENT_PENDING"


class CalendarEventType(enum.StrEnum):
    """Academic calendar event categories that may affect syllabus schedules."""

    HOLIDAY = "HOLIDAY"
    PTM = "PTM"
    TEACHER_LEAVE = "TEACHER_LEAVE"
    EXAM_DAY = "EXAM_DAY"


class SyllabusStatus(enum.StrEnum):
    """Delivery state of a syllabus chapter or topic."""

    PLANNED = "PLANNED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    SHIFTED = "SHIFTED"


class LearningResourceType(enum.StrEnum):
    """Content format for teacher-curated chapter resources."""

    VIDEO = "VIDEO"
    NOTES = "NOTES"
    GUIDE = "GUIDE"


class ResourceApprovalStatus(enum.StrEnum):
    """Curation workflow state; students may view APPROVED items only."""

    SUGGESTED = "SUGGESTED"
    APPROVED = "APPROVED"
    SKIPPED = "SKIPPED"


class LessonUnderstandingLevel(enum.StrEnum):
    """Student comprehension pulse submitted on a lesson topic."""

    UNDERSTOOD = "UNDERSTOOD"
    PARTLY = "PARTLY"
    NEEDS_HELP = "NEEDS_HELP"


class AITaskType(enum.StrEnum):
    """Categorized AI Gateway operations recorded in append-only logs."""

    DOUBT_DRAFT = "DOUBT_DRAFT"
    QUIZ_GENERATE = "QUIZ_GENERATE"
    QUESTION_PAPER = "QUESTION_PAPER"
    LESSON_SUMMARY = "LESSON_SUMMARY"
    STUDY_HINT = "STUDY_HINT"


class HomeworkStatus(enum.StrEnum):
    """Publication lifecycle for a teacher-created homework assignment."""

    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    CLOSED = "CLOSED"


class SubmissionStatus(enum.StrEnum):
    """Status of a submitted homework artifact after student upload."""

    SUBMITTED = "SUBMITTED"
    LATE = "LATE"
    GRADED = "GRADED"
    NEEDS_REDO = "NEEDS_REDO"


class DoubtStatus(enum.StrEnum):
    """Resolution lifecycle for a human-first student doubt thread."""

    OPEN = "OPEN"
    ANSWERED = "ANSWERED"
    RESOLVED = "RESOLVED"


def pg_enum[EnumT: enum.Enum](enum_cls: type[EnumT], name: str) -> sa.Enum:
    """Create a named PostgreSQL native enum column type using string values."""
    return sa.Enum(
        enum_cls,
        name=name,
        native_enum=True,
        validate_strings=True,
        values_callable=lambda obj: [item.value for item in obj],
    )
