"""Schemas for school registration and admin email verification endpoints."""

from __future__ import annotations

import re
import uuid

from pydantic import BaseModel, Field, field_validator

from app.core.security import MAX_PASSWORD_LENGTH, MIN_PRIVILEGED_PASSWORD_LENGTH

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_SCHOOL_CODE_RE = re.compile(r"^[A-Z0-9_-]{2,32}$")
_PHONE_E164_RE = re.compile(r"^\+[1-9]\d{7,14}$")


def validate_email_value(value: str) -> str:
    """Trim, lowercase, and validate basic email format without storing excess length."""
    normalized = value.strip().lower()
    if len(normalized) > 255 or not _EMAIL_RE.match(normalized):
        raise ValueError("Invalid email address format.")
    return normalized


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
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            return None
        if not _PHONE_E164_RE.match(stripped):
            raise ValueError("admin_phone must be in E.164 format (e.g. +919876543210).")
        return stripped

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
