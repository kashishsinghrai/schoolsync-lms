"""Schemas for self-service password reset and assisted student password reset."""

from __future__ import annotations

import re
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.security import MAX_PASSWORD_LENGTH, MIN_STUDENT_PASSWORD_LENGTH
from app.models.enums import PasswordResetChannel, UserRole
from app.schemas.auth import validate_email_value

_SCHOOL_CODE_RE = re.compile(r"^[A-Z0-9_-]{2,32}$")


class ForgotPasswordRequest(BaseModel):
    """Self-service password reset request payload scoped by role and optional school_code."""

    model_config = ConfigDict(extra="forbid")

    school_code: str | None = Field(default=None, min_length=2, max_length=32)
    role: UserRole
    email: str = Field(min_length=5, max_length=255)

    @field_validator("school_code")
    @classmethod
    def normalize_school_code(cls, value: str | None) -> str | None:
        """Trim and uppercase school_code if provided."""
        if value is None:
            return None
        normalized = value.strip().upper()
        if not normalized:
            return None
        if not _SCHOOL_CODE_RE.match(normalized):
            raise ValueError("Invalid school_code format.")
        return normalized

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        """Trim and lowercase target email address."""
        return validate_email_value(value)

    @model_validator(mode="after")
    def validate_role_scope(self) -> ForgotPasswordRequest:
        """Require school_code for school accounts and forbid it for SUPER_ADMIN."""
        if self.role == UserRole.SUPER_ADMIN and self.school_code is not None:
            raise ValueError("school_code must not be provided for SUPER_ADMIN.")
        if self.role != UserRole.SUPER_ADMIN and self.school_code is None:
            raise ValueError("school_code is required for school accounts.")
        return self


class ForgotPasswordResponse(BaseModel):
    """Uniform non-enumerating response returned by POST /api/v1/auth/forgot-password."""

    accepted: bool = True
    message: str


class ResetPasswordRequest(BaseModel):
    """Self-service password reset token redemption payload."""

    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(
        min_length=MIN_STUDENT_PASSWORD_LENGTH,
        max_length=MAX_PASSWORD_LENGTH,
    )

    @field_validator("token")
    @classmethod
    def strip_token(cls, value: str) -> str:
        """Trim surrounding whitespace cleanly."""
        stripped = value.strip()
        if len(stripped) < 16:
            raise ValueError("Invalid reset token.")
        return stripped

    @field_validator("new_password")
    @classmethod
    def reject_blank_password(cls, value: str) -> str:
        """Reject whitespace-only passwords."""
        if not value.strip():
            raise ValueError("Password cannot be whitespace only.")
        return value


class ResetPasswordResponse(BaseModel):
    """Confirmation returned after successful self-service password reset."""

    reset: bool = True


class AssistedResetIssueResponse(BaseModel):
    """One-time short reset code issued for an already-activated consented student."""

    student_id: uuid.UUID
    reset_code: str
    expires_at: datetime
    revoked_sessions: int
    delivery_channel: PasswordResetChannel


class RedeemResetByAdmissionRequest(BaseModel):
    """Assisted reset redemption via school_code, admission_number, and 8-char reset_code."""

    model_config = ConfigDict(extra="forbid")

    school_code: str = Field(min_length=2, max_length=32)
    admission_number: str = Field(min_length=1, max_length=64)
    reset_code: str = Field(min_length=6, max_length=32)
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

    @field_validator("admission_number", "reset_code")
    @classmethod
    def trim_non_blank(cls, value: str) -> str:
        """Reject blank values."""
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be blank.")
        return stripped

    @field_validator("new_password")
    @classmethod
    def reject_blank_password(cls, value: str) -> str:
        """Reject whitespace-only passwords."""
        if not value.strip():
            raise ValueError("Password cannot be whitespace only.")
        return value


class RedeemResetByCardRequest(BaseModel):
    """Assisted reset redemption via student_card_code and 8-char reset_code."""

    model_config = ConfigDict(extra="forbid")

    student_card_code: str = Field(min_length=2, max_length=64)
    reset_code: str = Field(min_length=6, max_length=32)
    new_password: str = Field(
        min_length=MIN_STUDENT_PASSWORD_LENGTH,
        max_length=MAX_PASSWORD_LENGTH,
    )

    @field_validator("student_card_code")
    @classmethod
    def normalize_card(cls, value: str) -> str:
        """Trim and uppercase card code."""
        stripped = value.strip().upper()
        if len(stripped) < 2:
            raise ValueError("Invalid student_card_code.")
        return stripped

    @field_validator("reset_code")
    @classmethod
    def trim_code(cls, value: str) -> str:
        """Reject blank reset code."""
        stripped = value.strip()
        if len(stripped) < 6:
            raise ValueError("Invalid reset_code.")
        return stripped

    @field_validator("new_password")
    @classmethod
    def reject_blank_password(cls, value: str) -> str:
        """Reject whitespace-only passwords."""
        if not value.strip():
            raise ValueError("Password cannot be whitespace only.")
        return value


RedeemAssistedResetRequest = RedeemResetByAdmissionRequest | RedeemResetByCardRequest


class RedeemAssistedResetResponse(BaseModel):
    """Confirmation returned when a student redeems an assisted reset code."""

    reset: bool = True
    student_id: uuid.UUID
