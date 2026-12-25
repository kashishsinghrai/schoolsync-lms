"""Schemas for onboarding invites, student provisioning, parent links, and consent ledgers."""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.security import MAX_PASSWORD_LENGTH, MIN_STUDENT_PASSWORD_LENGTH
from app.models.enums import (
    ConsentCaptureChannel,
    ConsentStatus,
    ConsentType,
    InviteRole,
    LinkStatus,
    RelationshipType,
    UserRole,
)
from app.schemas.auth import validate_email_value

_SCHOOL_CODE_RE = re.compile(r"^[A-Z0-9_-]{2,32}$")
_PHONE_E164_RE = re.compile(r"^\+[1-9]\d{7,14}$")


def _clean_required_text(value: str, *, min_len: int = 2) -> str:
    """Trim whitespace and enforce minimum visible length for required text fields."""
    stripped = value.strip()
    if len(stripped) < min_len:
        raise ValueError(f"Field must contain at least {min_len} non-whitespace characters.")
    return stripped


def _clean_optional_phone(value: str | None) -> str | None:
    """Normalize blank optional strings to None and validate E.164 phone format."""
    if value is None:
        return None
    stripped = value.strip()
    if not stripped:
        return None
    if not _PHONE_E164_RE.match(stripped):
        raise ValueError("phone must be in E.164 format (e.g. +919876543210).")
    return stripped


def _clean_optional_email(value: str | None) -> str | None:
    """Normalize optional email addresses while treating empty strings as omitted."""
    if value is None:
        return None
    stripped = value.strip()
    if not stripped:
        return None
    return validate_email_value(stripped)


class CreateInviteRequest(BaseModel):
    """Payload for SCHOOL_ADMIN inviting staff, parents, or email-enabled students."""

    model_config = ConfigDict(extra="forbid")

    role: InviteRole
    full_name: str = Field(min_length=2, max_length=160)
    email: str = Field(min_length=5, max_length=255)
    phone: str | None = Field(default=None, max_length=20)
    admission_number: str | None = Field(default=None, min_length=1, max_length=64)
    grade_level: int | None = Field(default=None, ge=1, le=12)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        """Trim and validate invitee name."""
        return _clean_required_text(value)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        """Normalize and validate email."""
        return validate_email_value(value)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        """Normalize and validate E.164 phone."""
        return _clean_optional_phone(value)

    @field_validator("admission_number")
    @classmethod
    def validate_admission(cls, value: str | None) -> str | None:
        """Trim optional admission_number."""
        if value is None:
            return None
        return _clean_required_text(value, min_len=1)

    @model_validator(mode="after")
    def validate_student_invite_fields(self) -> CreateInviteRequest:
        """Require admission_number on STUDENT invites and forbid it on non-student roles."""
        if self.role == InviteRole.STUDENT and not self.admission_number:
            raise ValueError("admission_number is required when inviting a STUDENT.")
        if self.role != InviteRole.STUDENT and (
            self.admission_number is not None or self.grade_level is not None
        ):
            raise ValueError(
                "admission_number and grade_level apply only to STUDENT invites."
            )
        return self


class CreateInviteResponse(BaseModel):
    """Non-sensitive metadata returned when an invite is issued."""

    invite_id: uuid.UUID
    school_id: uuid.UUID
    role: InviteRole
    target_user_id: uuid.UUID | None
    student_card_code: str | None = None
    expires_at: datetime
    email_dispatched: bool


class AcceptInviteRequest(BaseModel):
    """Payload submitted to accept an emailed onboarding invite token."""

    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=16, max_length=256)
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    new_password: str = Field(
        min_length=MIN_STUDENT_PASSWORD_LENGTH,
        max_length=MAX_PASSWORD_LENGTH,
    )

    @field_validator("token")
    @classmethod
    def strip_token(cls, value: str) -> str:
        """Trim surrounding whitespace."""
        stripped = value.strip()
        if len(stripped) < 16:
            raise ValueError("Invalid invite token.")
        return stripped

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str | None) -> str | None:
        """Trim optional updated name."""
        if value is None:
            return None
        return _clean_required_text(value)

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        """Reject whitespace-only passwords."""
        if not value.strip():
            raise ValueError("Password cannot be whitespace only.")
        return value


class AcceptInviteResponse(BaseModel):
    """Confirmation of onboarding invite acceptance and account activation."""

    accepted: bool
    user_id: uuid.UUID
    school_id: uuid.UUID
    role: UserRole
    activated: bool


class ProvisionStudentRequest(BaseModel):
    """Payload for SCHOOL_ADMIN provisioning an unactivated (contact-less) student."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=2, max_length=160)
    admission_number: str = Field(min_length=1, max_length=64)
    grade_level: int | None = Field(default=None, ge=1, le=12)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=20)

    @field_validator("full_name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        """Trim and validate student full name."""
        return _clean_required_text(value)

    @field_validator("admission_number")
    @classmethod
    def validate_admission(cls, value: str) -> str:
        """Trim and reject blank admission numbers."""
        return _clean_required_text(value, min_len=1)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        """Normalize optional non-unique email."""
        return _clean_optional_email(value)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        """Normalize optional non-unique E.164 phone."""
        return _clean_optional_phone(value)


class ProvisionStudentResponse(BaseModel):
    """Issued pending student profile and one-time short activation slip code."""

    student_id: uuid.UUID
    school_id: uuid.UUID
    full_name: str
    admission_number: str
    student_card_code: str
    grade_level: int | None
    activated: bool
    activation_code: str
    activation_expires_at: datetime


class ReissueActivationCodeResponse(BaseModel):
    """Issued replacement activation code after revoking prior open student invites."""

    student_id: uuid.UUID
    activation_code: str
    activation_expires_at: datetime
    revoked_previous_codes: int


class StudentActivateByAdmissionRequest(BaseModel):
    """Student activation using school_code, admission_number, and 8-char code."""

    model_config = ConfigDict(extra="forbid")

    school_code: str = Field(min_length=2, max_length=32)
    admission_number: str = Field(min_length=1, max_length=64)
    activation_code: str = Field(min_length=6, max_length=32)
    new_password: str = Field(
        min_length=MIN_STUDENT_PASSWORD_LENGTH,
        max_length=MAX_PASSWORD_LENGTH,
    )

    @field_validator("school_code")
    @classmethod
    def normalize_school_code(cls, value: str) -> str:
        """Normalize school_code to uppercase."""
        normalized = value.strip().upper()
        if not _SCHOOL_CODE_RE.match(normalized):
            raise ValueError("Invalid school_code format.")
        return normalized

    @field_validator("admission_number", "activation_code")
    @classmethod
    def trim_non_blank(cls, value: str) -> str:
        """Trim surrounding whitespace."""
        return _clean_required_text(value, min_len=1)

    @field_validator("new_password")
    @classmethod
    def reject_blank_password(cls, value: str) -> str:
        """Reject whitespace-only passwords."""
        if not value.strip():
            raise ValueError("Password cannot be whitespace only.")
        return value


class StudentActivateByCardRequest(BaseModel):
    """Student activation using globally unique student_card_code and 8-char code."""

    model_config = ConfigDict(extra="forbid")

    student_card_code: str = Field(min_length=2, max_length=64)
    activation_code: str = Field(min_length=6, max_length=32)
    new_password: str = Field(
        min_length=MIN_STUDENT_PASSWORD_LENGTH,
        max_length=MAX_PASSWORD_LENGTH,
    )

    @field_validator("student_card_code")
    @classmethod
    def normalize_card(cls, value: str) -> str:
        """Trim and uppercase card code."""
        return _clean_required_text(value, min_len=2).upper()

    @field_validator("activation_code")
    @classmethod
    def trim_code(cls, value: str) -> str:
        """Trim activation code."""
        return _clean_required_text(value, min_len=6)

    @field_validator("new_password")
    @classmethod
    def reject_blank_password(cls, value: str) -> str:
        """Reject whitespace-only passwords."""
        if not value.strip():
            raise ValueError("Password cannot be whitespace only.")
        return value


ActivateStudentRequest = StudentActivateByAdmissionRequest | StudentActivateByCardRequest


class ActivateStudentResponse(BaseModel):
    """Confirmation returned after code and parental consent verification pass."""

    activated: bool
    student_id: uuid.UUID
    school_id: uuid.UUID
    school_code: str
    admission_number: str
    student_card_code: str


class LinkParentRequest(BaseModel):
    """Payload for SCHOOL_ADMIN linking an existing PARENT to an existing STUDENT."""

    model_config = ConfigDict(extra="forbid")

    parent_id: uuid.UUID
    relationship_type: RelationshipType


class ParentLinkSummary(BaseModel):
    """Tenant-scoped parent-student ownership record."""

    link_id: uuid.UUID
    school_id: uuid.UUID
    student_id: uuid.UUID
    parent_id: uuid.UUID
    parent_full_name: str
    parent_email: str | None
    parent_phone: str | None
    relationship_type: RelationshipType
    status: LinkStatus
    verified_by_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


class StudentParentLinksResponse(BaseModel):
    """List of parent links for a school student."""

    student_id: uuid.UUID
    links: list[ParentLinkSummary]


class ParentConsentDecisionRequest(BaseModel):
    """Payload for an actively linked PARENT granting or revoking child consent."""

    model_config = ConfigDict(extra="forbid")

    consent_type: ConsentType
    status: ConsentStatus
    consent_version: str = Field(default="v1.0", min_length=1, max_length=32)
    captured_via: Literal[
        ConsentCaptureChannel.MOBILE_APP,
        ConsentCaptureChannel.WEB_PORTAL,
    ] | None = None
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("consent_version")
    @classmethod
    def clean_version(cls, value: str) -> str:
        """Trim consent policy version string."""
        return _clean_required_text(value, min_len=1)


class AdminOfflineConsentRequest(BaseModel):
    """Payload for SCHOOL_ADMIN recording a signed offline paper consent form."""

    model_config = ConfigDict(extra="forbid")

    parent_id: uuid.UUID
    consent_type: ConsentType
    status: ConsentStatus
    consent_version: str = Field(default="v1.0", min_length=1, max_length=32)
    notes: str = Field(min_length=3, max_length=1000)

    @field_validator("consent_version")
    @classmethod
    def clean_version(cls, value: str) -> str:
        """Trim consent policy version string."""
        return _clean_required_text(value, min_len=1)

    @field_validator("notes")
    @classmethod
    def clean_notes(cls, value: str) -> str:
        """Require descriptive paper form reference on offline consent entries."""
        return _clean_required_text(value, min_len=3)


class ConsentSummaryResponse(BaseModel):
    """Computed effective consent state evaluated across all ACTIVE parent links."""

    data_processing_granted: bool
    attendance_card_granted: bool
    communications_granted: bool
    has_active_parent_link: bool
    any_parent_revoked_data_processing: bool
    any_parent_revoked_attendance_card: bool


class ConsentRecordResponse(BaseModel):
    """Single immutable row from the append-only parent_consents ledger."""

    id: uuid.UUID
    school_id: uuid.UUID
    parent_id: uuid.UUID
    student_id: uuid.UUID
    consent_type: ConsentType
    consent_version: str
    status: ConsentStatus
    captured_via: ConsentCaptureChannel
    recorded_by_id: uuid.UUID
    notes: str | None
    created_at: datetime


class ConsentWriteResponse(BaseModel):
    """Response returned after appending a parent consent decision."""

    record: ConsentRecordResponse
    summary: ConsentSummaryResponse


class ConsentHistoryResponse(BaseModel):
    """Append-only consent history paired with current effective summary."""

    student_id: uuid.UUID
    summary: ConsentSummaryResponse
    records: list[ConsentRecordResponse]


class ParentChildSummary(BaseModel):
    """Child summary exposed strictly to actively linked parents."""

    student_id: uuid.UUID
    full_name: str
    admission_number: str
    student_card_code: str
    grade_level: int | None
    activated: bool
    relationship_type: RelationshipType
    consent_summary: ConsentSummaryResponse


class ParentChildrenResponse(BaseModel):
    """Paginated list of actively linked children belonging to the authenticated parent."""

    children: list[ParentChildSummary]
    total: int
    limit: int
    offset: int
