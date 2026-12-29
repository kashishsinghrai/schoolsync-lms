"""Pydantic schemas for School Admin teacher, student, parent, and invite directories."""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import InviteRole, RelationshipType, TeacherAssignmentRole
from app.schemas.auth import normalize_optional_email, normalize_optional_phone


class InviteStatus(enum.StrEnum):
    """Derived lifecycle state for school onboarding invites."""

    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    EXPIRED = "EXPIRED"
    REVOKED = "REVOKED"


def _clean_person_name(value: str) -> str:
    """Trim surrounding whitespace and reject blank display names."""
    stripped = value.strip()
    if len(stripped) < 2:
        raise ValueError("full_name must contain at least 2 non-whitespace characters.")
    return stripped


class UpdateDirectoryContactProfileRequest(BaseModel):
    """Shared profile PATCH payload for email/phone-backed TEACHER and PARENT accounts."""

    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=20)
    is_active: bool | None = None

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, value: str | None) -> str | None:
        """Validate non-null display name updates."""
        if value is None:
            return None
        return _clean_person_name(value)

    @field_validator("email")
    @classmethod
    def clean_email(cls, value: str | None) -> str | None:
        """Normalize optional email updates."""
        return normalize_optional_email(value)

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value: str | None) -> str | None:
        """Normalize and validate optional E.164 phone updates."""
        return normalize_optional_phone(value)

    @model_validator(mode="after")
    def validate_patch_invariants(self) -> UpdateDirectoryContactProfileRequest:
        """Reject empty updates, explicit nulls on required fields, and clearing all contacts."""
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided for profile update.")
        if "full_name" in self.model_fields_set and self.full_name is None:
            raise ValueError("full_name cannot be set to null.")
        if "is_active" in self.model_fields_set and self.is_active is None:
            raise ValueError("is_active cannot be set to null.")
        if (
            "email" in self.model_fields_set
            and "phone" in self.model_fields_set
            and self.email is None
            and self.phone is None
        ):
            raise ValueError("At least one of email or phone must remain non-null.")
        return self


class UpdateTeacherProfileRequest(UpdateDirectoryContactProfileRequest):
    """Profile update request for a school teacher."""


class UpdateParentProfileRequest(UpdateDirectoryContactProfileRequest):
    """Profile or contact number update request for a school parent."""


class UpdateStudentProfileRequest(BaseModel):
    """Profile update request for a school student (admission and card codes stay immutable)."""

    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    grade_level: int | None = Field(default=None, ge=1, le=12)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=20)
    is_active: bool | None = None

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, value: str | None) -> str | None:
        """Validate non-null student display name updates."""
        if value is None:
            return None
        return _clean_person_name(value)

    @field_validator("email")
    @classmethod
    def clean_email(cls, value: str | None) -> str | None:
        """Normalize optional student email updates."""
        return normalize_optional_email(value)

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value: str | None) -> str | None:
        """Normalize and validate optional student E.164 phone updates."""
        return normalize_optional_phone(value)

    @model_validator(mode="after")
    def validate_patch_invariants(self) -> UpdateStudentProfileRequest:
        """Reject empty updates and explicit nulls on non-nullable student columns."""
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided for student update.")
        if "full_name" in self.model_fields_set and self.full_name is None:
            raise ValueError("full_name cannot be set to null.")
        if "is_active" in self.model_fields_set and self.is_active is None:
            raise ValueError("is_active cannot be set to null.")
        return self


class TeacherSectionAssignmentBrief(BaseModel):
    """Compact active section assignment attached to a teacher directory entry."""

    assignment_id: uuid.UUID
    section_id: uuid.UUID
    section_name: str
    class_id: uuid.UUID
    class_name: str
    grade_level: int
    academic_year_id: uuid.UUID
    academic_year_name: str
    assignment_role: TeacherAssignmentRole


class TeacherDirectoryItem(BaseModel):
    """School teacher profile and active section assignment summary."""

    id: uuid.UUID
    school_id: uuid.UUID
    full_name: str
    email: str | None
    phone: str | None
    is_active: bool
    activated: bool
    activated_at: datetime | None
    last_login_at: datetime | None
    active_section_count: int
    assigned_sections: list[TeacherSectionAssignmentBrief]
    created_at: datetime
    updated_at: datetime


class TeacherDirectoryListResponse(BaseModel):
    """Paginated list of teachers in caller admin's school."""

    items: list[TeacherDirectoryItem]
    total: int
    limit: int
    offset: int


class StudentCurrentEnrolmentBrief(BaseModel):
    """Active enrolment placement attached to a student directory entry."""

    enrolment_id: uuid.UUID
    academic_year_id: uuid.UUID
    academic_year_name: str
    section_id: uuid.UUID
    section_name: str
    class_id: uuid.UUID
    class_name: str
    grade_level: int
    roll_number: int | None
    start_date: date


class StudentDirectoryItem(BaseModel):
    """School student directory entry paired with enrolment and consent status flags."""

    id: uuid.UUID
    school_id: uuid.UUID
    full_name: str
    admission_number: str
    student_card_code: str
    grade_level: int | None
    email: str | None
    phone: str | None
    is_active: bool
    activated: bool
    activated_at: datetime | None
    active_parent_count: int
    data_processing_granted: bool
    data_processing_revoked: bool = False
    attendance_card_granted: bool
    attendance_card_revoked: bool = False
    current_enrolment: StudentCurrentEnrolmentBrief | None
    created_at: datetime
    updated_at: datetime


class StudentDirectoryListResponse(BaseModel):
    """Paginated list of students in caller admin's school."""

    items: list[StudentDirectoryItem]
    total: int
    limit: int
    offset: int


class ParentLinkedChildBrief(BaseModel):
    """Actively linked student reference shown on a parent directory entry."""

    link_id: uuid.UUID
    student_id: uuid.UUID
    full_name: str
    admission_number: str
    grade_level: int | None
    relationship_type: RelationshipType


class ParentDirectoryItem(BaseModel):
    """School parent directory entry paired with actively linked student summaries."""

    id: uuid.UUID
    school_id: uuid.UUID
    full_name: str
    email: str | None
    phone: str | None
    is_active: bool
    activated: bool
    activated_at: datetime | None
    last_login_at: datetime | None
    linked_children_count: int
    linked_children: list[ParentLinkedChildBrief]
    created_at: datetime
    updated_at: datetime


class ParentDirectoryListResponse(BaseModel):
    """Paginated list of parents in caller admin's school."""

    items: list[ParentDirectoryItem]
    total: int
    limit: int
    offset: int


class InviteDirectoryItem(BaseModel):
    """School onboarding invite summary exposing derived status without token hashes."""

    id: uuid.UUID
    school_id: uuid.UUID
    role: InviteRole
    target_user_id: uuid.UUID | None
    target_student_name: str | None = None
    target_admission_number: str | None = None
    email: str | None
    phone: str | None
    status: InviteStatus
    attempt_count: int
    max_attempts: int
    invited_by_id: uuid.UUID | None
    invited_by_name: str | None
    expires_at: datetime
    accepted_at: datetime | None
    revoked_at: datetime | None
    created_at: datetime


class InviteDirectoryListResponse(BaseModel):
    """Paginated list of onboarding invites in caller admin's school."""

    items: list[InviteDirectoryItem]
    total: int
    limit: int
    offset: int
