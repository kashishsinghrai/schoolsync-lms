"""Pydantic request and response schemas for Phase 3B academic setup and rosters."""

from __future__ import annotations

import uuid
import zoneinfo
from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import (
    AttendanceConsentState,
    EnrolmentStatus,
    TeacherAssignmentRole,
)


def _clean_text(value: str, *, field_name: str, min_len: int = 1) -> str:
    """Trim whitespace and require non-empty visible content."""
    stripped = value.strip()
    if len(stripped) < min_len:
        raise ValueError(
            f"{field_name} must contain at least {min_len} non-whitespace character(s)."
        )
    return stripped


def validate_iana_timezone(value: str) -> str:
    """Verify an explicit IANA timezone name recognized by Python's zoneinfo database."""
    stripped = _clean_text(value, field_name="timezone", min_len=2)
    # Require explicit presence in the IANA table and ZoneInfo loadability so ambiguous
    # offsets or invalid labels are rejected consistently across OS environments.
    if stripped not in zoneinfo.available_timezones():
        raise ValueError("timezone must be a valid IANA timezone identifier (e.g. Asia/Kolkata).")
    try:
        ZoneInfo(stripped)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("timezone must be a valid IANA timezone identifier.") from exc
    return stripped


class SchoolTimezoneResponse(BaseModel):
    """School timezone configuration summary."""

    school_id: uuid.UUID
    timezone: str


class UpdateSchoolTimezoneRequest(BaseModel):
    """Payload to update a school's validated IANA timezone."""

    model_config = ConfigDict(extra="forbid")

    timezone: str = Field(min_length=2, max_length=64)

    @field_validator("timezone")
    @classmethod
    def check_timezone(cls, value: str) -> str:
        """Validate IANA timezone string."""
        return validate_iana_timezone(value)


class CreateAcademicYearRequest(BaseModel):
    """Payload to create a school-scoped academic year with strict date ordering."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=32)
    start_date: date
    end_date: date
    is_current: bool = False

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        """Trim and validate academic year name."""
        return _clean_text(value, field_name="name", min_len=2)

    @model_validator(mode="after")
    def validate_dates(self) -> CreateAcademicYearRequest:
        """Ensure academic year spans at least one day past start_date."""
        if self.end_date <= self.start_date:
            raise ValueError("end_date must be strictly after start_date.")
        return self


class AcademicYearResponse(BaseModel):
    """Academic year record scoped to one school."""

    id: uuid.UUID
    school_id: uuid.UUID
    name: str
    start_date: date
    end_date: date
    is_current: bool
    created_at: datetime
    updated_at: datetime


class AcademicYearListResponse(BaseModel):
    """Paginated list of academic years for caller's school."""

    items: list[AcademicYearResponse]
    total: int
    limit: int
    offset: int


class CreateClassRequest(BaseModel):
    """Payload to define a K-12 class (grades 1 to 12) within a school."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=64)
    grade_level: int = Field(ge=1, le=12)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        """Trim and validate class display name."""
        return _clean_text(value, field_name="name", min_len=1)


class UpdateClassRequest(BaseModel):
    """Partial update payload for a school class definition."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=64)
    grade_level: int | None = Field(default=None, ge=1, le=12)
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        """Trim non-null class name updates."""
        if value is None:
            return None
        return _clean_text(value, field_name="name", min_len=1)

    @model_validator(mode="after")
    def require_any_field(self) -> UpdateClassRequest:
        """Reject empty PATCH payloads so audit logs only record meaningful edits."""
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided for class update.")
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("name cannot be set to null.")
        if "grade_level" in self.model_fields_set and self.grade_level is None:
            raise ValueError("grade_level cannot be set to null.")
        if "is_active" in self.model_fields_set and self.is_active is None:
            raise ValueError("is_active cannot be set to null.")
        return self


class SchoolClassResponse(BaseModel):
    """Class entity returned for a school."""

    id: uuid.UUID
    school_id: uuid.UUID
    name: str
    grade_level: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class SchoolClassListResponse(BaseModel):
    """Paginated list of classes for caller's school."""

    items: list[SchoolClassResponse]
    total: int
    limit: int
    offset: int


class CreateSectionRequest(BaseModel):
    """Payload to create a section under an academic year and class."""

    model_config = ConfigDict(extra="forbid")

    academic_year_id: uuid.UUID
    class_id: uuid.UUID
    name: str = Field(min_length=1, max_length=32)
    room_label: str | None = Field(default=None, max_length=32)
    capacity: int | None = Field(default=None, gt=0, le=32767)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        """Trim and validate section identifier."""
        return _clean_text(value, field_name="name", min_len=1)

    @field_validator("room_label")
    @classmethod
    def clean_room_label(cls, value: str | None) -> str | None:
        """Normalize whitespace-only room labels to None."""
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class UpdateSectionRequest(BaseModel):
    """Partial update payload for a section."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=32)
    room_label: str | None = Field(default=None, max_length=32)
    capacity: int | None = Field(default=None, gt=0, le=32767)
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        """Trim non-null section name updates."""
        if value is None:
            return None
        return _clean_text(value, field_name="name", min_len=1)

    @field_validator("room_label")
    @classmethod
    def clean_room_label(cls, value: str | None) -> str | None:
        """Normalize whitespace-only room labels to None."""
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @model_validator(mode="after")
    def require_any_field(self) -> UpdateSectionRequest:
        """Reject empty PATCH payloads or null overrides on non-nullable columns."""
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided for section update.")
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("name cannot be set to null.")
        if "is_active" in self.model_fields_set and self.is_active is None:
            raise ValueError("is_active cannot be set to null.")
        return self


class SectionResponse(BaseModel):
    """Section record enriched with class and academic-year labels."""

    id: uuid.UUID
    school_id: uuid.UUID
    academic_year_id: uuid.UUID
    academic_year_name: str
    class_id: uuid.UUID
    class_name: str
    grade_level: int
    name: str
    room_label: str | None
    capacity: int | None
    is_active: bool
    class_teacher_names: list[str] = Field(default_factory=list)
    active_student_count: int = 0
    created_at: datetime
    updated_at: datetime


class SectionListResponse(BaseModel):
    """Paginated list of sections for caller's school."""

    items: list[SectionResponse]
    total: int
    limit: int
    offset: int


class EnrolStudentRequest(BaseModel):
    """Payload to enrol an active school student into a section from start_date."""

    model_config = ConfigDict(extra="forbid")

    student_id: uuid.UUID
    start_date: date | None = None
    roll_number: int | None = Field(default=None, gt=0)


class TransferEnrolmentRequest(BaseModel):
    """Payload to transfer an active enrolment to another section in the same year."""

    model_config = ConfigDict(extra="forbid")

    target_section_id: uuid.UUID
    effective_date: date | None = None
    roll_number: int | None = Field(default=None, gt=0)


class WithdrawEnrolmentRequest(BaseModel):
    """Optional effective_date payload when withdrawing a student from their section."""

    model_config = ConfigDict(extra="forbid")

    effective_date: date | None = None


class EnrolmentResponse(BaseModel):
    """Date-bounded student enrolment state with student academic identifiers only."""

    id: uuid.UUID
    school_id: uuid.UUID
    academic_year_id: uuid.UUID
    section_id: uuid.UUID
    student_id: uuid.UUID
    student_full_name: str
    admission_number: str
    student_card_code: str
    roll_number: int | None
    status: EnrolmentStatus
    start_date: date
    end_date: date | None
    enrolled_by_id: uuid.UUID
    enrolled_at: datetime
    ended_at: datetime | None
    created_at: datetime
    updated_at: datetime


class SectionEnrolmentListResponse(BaseModel):
    """Paginated enrolment roster (current or historical effective_date) for a section."""

    section_id: uuid.UUID
    effective_date: date | None
    items: list[EnrolmentResponse]
    total: int
    limit: int
    offset: int


class TransferEnrolmentResponse(BaseModel):
    """Atomic transfer result showing closed source enrolment and new active enrolment."""

    previous_enrolment: EnrolmentResponse
    new_enrolment: EnrolmentResponse


class AssignTeacherRequest(BaseModel):
    """Payload assigning an active activated teacher to a section."""

    model_config = ConfigDict(extra="forbid")

    teacher_id: uuid.UUID
    assignment_role: TeacherAssignmentRole = TeacherAssignmentRole.CLASS_TEACHER


class TeacherAssignmentResponse(BaseModel):
    """Teacher section assignment detail."""

    id: uuid.UUID
    school_id: uuid.UUID
    section_id: uuid.UUID
    teacher_id: uuid.UUID
    teacher_full_name: str
    teacher_email: str | None
    assignment_role: TeacherAssignmentRole
    is_active: bool
    assigned_by_id: uuid.UUID
    assigned_at: datetime
    unassigned_at: datetime | None
    created_at: datetime
    updated_at: datetime


class TeacherAssignmentListResponse(BaseModel):
    """Paginated teacher assignments configured for a section."""

    section_id: uuid.UUID
    items: list[TeacherAssignmentResponse]
    total: int
    limit: int
    offset: int


class TeacherSectionSummary(BaseModel):
    """Assigned section metadata returned on GET /api/v1/teacher/sections."""

    section_id: uuid.UUID
    school_id: uuid.UUID
    academic_year_id: uuid.UUID
    academic_year_name: str
    academic_year_start_date: date
    academic_year_end_date: date
    academic_year_is_current: bool
    class_id: uuid.UUID
    class_name: str
    grade_level: int
    section_name: str
    room_label: str | None
    capacity: int | None
    section_is_active: bool
    assignment_role: TeacherAssignmentRole
    assigned_at: datetime


class TeacherSectionListResponse(BaseModel):
    """Paginated list of sections actively assigned to the authenticated teacher."""

    items: list[TeacherSectionSummary]
    total: int
    limit: int
    offset: int


class TeacherRosterStudentItem(BaseModel):
    """Academic-only student roster item for teachers; omits email and phone PII strictly."""

    student_id: uuid.UUID
    enrolment_id: uuid.UUID
    full_name: str
    admission_number: str
    student_card_code: str
    roll_number: int | None
    enrolment_status: EnrolmentStatus
    start_date: date
    end_date: date | None
    activated: bool
    consent_state: AttendanceConsentState
    attendance_card_granted: bool


class TeacherSectionRosterResponse(BaseModel):
    """Paginated date-effective roster for a teacher's assigned section."""

    section_id: uuid.UUID
    section_name: str
    class_id: uuid.UUID
    class_name: str
    grade_level: int
    academic_year_id: uuid.UUID
    academic_year_name: str
    effective_date: date
    items: list[TeacherRosterStudentItem]
    total: int
    limit: int
    offset: int
