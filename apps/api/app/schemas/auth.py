"""Schemas for school registration, verification, login, session refresh, and /me."""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.security import MAX_PASSWORD_LENGTH, MIN_PRIVILEGED_PASSWORD_LENGTH
from app.models.enums import SchoolStatus, UserRole

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_SCHOOL_CODE_RE = re.compile(r"^[A-Z0-9_-]{2,32}$")
_PHONE_E164_RE = re.compile(r"^\+[1-9]\d{7,14}$")


def validate_email_value(value: str) -> str:
    """Trim, lowercase, and validate basic email format without storing excess length."""
    normalized = value.strip().lower()
    if len(normalized) > 255 or not _EMAIL_RE.match(normalized):
        raise ValueError("Invalid email address format.")
    return normalized


def validate_phone_value(value: str, *, field_name: str = "phone") -> str:
    """Trim and validate strict E.164 phone number format."""
    stripped = value.strip()
    if not _PHONE_E164_RE.match(stripped):
        raise ValueError(f"{field_name} must be in E.164 format (e.g. +919876543210).")
    return stripped


def normalize_optional_email(value: str | None) -> str | None:
    """Normalize blank strings to None and validate non-empty optional email addresses."""
    if value is None:
        return None
    if not value.strip():
        return None
    return validate_email_value(value)


def normalize_optional_phone(
    value: str | None, *, field_name: str = "phone"
) -> str | None:
    """Normalize blank strings to None and validate non-empty optional E.164 phones."""
    if value is None:
        return None
    if not value.strip():
        return None
    return validate_phone_value(value, field_name=field_name)


class RegisterSchoolRequest(BaseModel):
    """Input payload for submitting a new school registration request."""

    school_name: str = Field(min_length=2, max_length=200)
    school_code: str = Field(min_length=2, max_length=32)
    board: str | None = Field(default=None, max_length=64)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    admin_full_name: str = Field(min_length=2, max_length=160)
    admin_email: str = Field(min_length=5, max_length=255)
    admin_phone: str | None = Field(default=None, max_length=20)
    password: str = Field(
        min_length=MIN_PRIVILEGED_PASSWORD_LENGTH,
        max_length=MAX_PASSWORD_LENGTH,
    )

    @field_validator("school_name", "admin_full_name")
    @classmethod
    def validate_required_text(cls, value: str) -> str:
        """Trim surrounding whitespace and reject blank names."""
        stripped = value.strip()
        if len(stripped) < 2:
            raise ValueError("Field must contain at least 2 non-whitespace characters.")
        return stripped

    @field_validator("board", "city", "state")
    @classmethod
    def clean_optional_text(cls, value: str | None) -> str | None:
        """Normalize empty optional strings to None."""
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @field_validator("school_code")
    @classmethod
    def normalize_school_code(cls, value: str) -> str:
        """Normalize school code to uppercase alphanumeric/underscore/hyphen."""
        normalized = value.strip().upper()
        if not _SCHOOL_CODE_RE.match(normalized):
            raise ValueError(
                "school_code must be 2-32 characters of A-Z, 0-9, '_' or '-'."
            )
        return normalized

    @field_validator("admin_email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        """Normalize and validate admin email."""
        return validate_email_value(value)

    @field_validator("admin_phone")
    @classmethod
    def normalize_phone(cls, value: str | None) -> str | None:
        """Validate optional E.164 phone format."""
        return normalize_optional_phone(value, field_name="admin_phone")

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        """Reject whitespace-only passwords."""
        if not value.strip():
            raise ValueError("Password cannot be whitespace only.")
        return value


class RegisterSchoolResponse(BaseModel):
    """Non-sensitive metadata returned after registering a school."""

    school_id: uuid.UUID
    school_code: str
    status: str
    verification_required: bool
    email_dispatched: bool


class VerifyEmailRequest(BaseModel):
    """Verification token submission payload."""

    token: str = Field(min_length=16, max_length=256)

    @field_validator("token")
    @classmethod
    def strip_token(cls, value: str) -> str:
        """Trim surrounding whitespace cleanly."""
        stripped = value.strip()
        if len(stripped) < 16:
            raise ValueError("Invalid verification token length.")
        return stripped


class VerifyEmailResponse(BaseModel):
    """Response confirming initial school admin email verification."""

    verified: bool
    school_id: uuid.UUID
    status: str


class StaffOrParentLoginRequest(BaseModel):
    """Login request for SCHOOL_ADMIN, TEACHER, or PARENT with explicit school_code and role."""

    model_config = ConfigDict(extra="forbid")

    school_code: str = Field(min_length=2, max_length=32)
    role: Literal[UserRole.SCHOOL_ADMIN, UserRole.TEACHER, UserRole.PARENT]
    identifier_type: Literal["email", "phone"]
    identifier: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)

    @field_validator("school_code")
    @classmethod
    def normalize_school_code(cls, value: str) -> str:
        """Normalize school_code to uppercase."""
        normalized = value.strip().upper()
        if not normalized:
            raise ValueError("school_code cannot be blank.")
        return normalized

    @field_validator("identifier")
    @classmethod
    def normalize_identifier(cls, value: str) -> str:
        """Trim identifier without short-circuiting format checks before constant-time verify."""
        stripped = value.strip()
        if not stripped:
            raise ValueError("identifier cannot be blank.")
        return stripped


class StudentAdmissionLoginRequest(BaseModel):
    """Student login using school_code and admission_number plus password."""

    model_config = ConfigDict(extra="forbid")

    school_code: str = Field(min_length=2, max_length=32)
    admission_number: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)

    @field_validator("school_code")
    @classmethod
    def normalize_school_code(cls, value: str) -> str:
        """Normalize school_code to uppercase."""
        normalized = value.strip().upper()
        if not normalized:
            raise ValueError("school_code cannot be blank.")
        return normalized

    @field_validator("admission_number")
    @classmethod
    def normalize_admission_number(cls, value: str) -> str:
        """Trim and reject blank admission numbers."""
        stripped = value.strip()
        if not stripped:
            raise ValueError("admission_number cannot be blank.")
        return stripped


class StudentCardLoginRequest(BaseModel):
    """Student login using globally unique student_card_code plus password."""

    model_config = ConfigDict(extra="forbid")

    student_card_code: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)

    @field_validator("student_card_code")
    @classmethod
    def normalize_card_code(cls, value: str) -> str:
        """Normalize student card code to uppercase."""
        normalized = value.strip().upper()
        if not normalized:
            raise ValueError("student_card_code cannot be blank.")
        return normalized


SchoolLoginRequest = (
    StaffOrParentLoginRequest | StudentAdmissionLoginRequest | StudentCardLoginRequest
)


class PlatformLoginRequest(BaseModel):
    """Dedicated SUPER_ADMIN platform login request."""

    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        """Trim and lowercase email without bypassing constant-time login checks."""
        normalized = value.strip().lower()
        if not normalized:
            raise ValueError("email cannot be blank.")
        return normalized


class RefreshTokenRequest(BaseModel):
    """Optional JSON body for mobile clients rotating refresh tokens."""

    model_config = ConfigDict(extra="forbid")

    refresh_token: str | None = Field(default=None, min_length=16, max_length=512)


class LogoutRequest(BaseModel):
    """Optional JSON body for mobile clients revoking their current session family."""

    model_config = ConfigDict(extra="forbid")

    refresh_token: str | None = Field(default=None, min_length=16, max_length=512)


class AuthUserResponse(BaseModel):
    """Authenticated user details returned by login, refresh, and /me."""

    id: uuid.UUID
    school_id: uuid.UUID | None
    role: UserRole
    full_name: str
    email: str | None
    phone: str | None
    username: str | None
    must_change_password: bool
    email_verified_at: datetime | None
    activated_at: datetime | None
    last_login_at: datetime | None


class AuthSchoolResponse(BaseModel):
    """School summary embedded in tenant login/refresh/me responses."""

    id: uuid.UUID
    name: str
    code: str
    status: SchoolStatus


class StudentProfileSummaryResponse(BaseModel):
    """Student academic profile returned on self GET /api/v1/auth/me."""

    admission_number: str
    student_card_code: str
    grade_level: int | None


class TokenSessionResponse(BaseModel):
    """Session payload; refresh_token is omitted completely for browser/cookie responses."""

    access_token: str
    # OAuth2 token type discriminator string, not a hardcoded secret.
    token_type: Literal["bearer"] = "bearer"  # noqa: S105
    expires_in: int
    refresh_token: str | None = None
    user: AuthUserResponse
    school: AuthSchoolResponse | None


class LogoutResponse(BaseModel):
    """Response returned by POST /api/v1/auth/logout."""

    logged_out: bool


class LogoutAllResponse(BaseModel):
    """Response returned by POST /api/v1/auth/logout-all."""

    logged_out_all: bool
    revoked_sessions: int


class MeResponse(BaseModel):
    """Current authenticated principal profile returned by GET /api/v1/auth/me."""

    user: AuthUserResponse
    school: AuthSchoolResponse | None
    student_profile: StudentProfileSummaryResponse | None = None
