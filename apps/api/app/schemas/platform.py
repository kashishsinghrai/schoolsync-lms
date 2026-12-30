"""Metadata-only schemas for SUPER_ADMIN platform governance endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import SchoolStatus


def _require_non_blank_reason(value: str, *, field_name: str) -> str:
    """Trim required governance reasons and reject whitespace-only strings."""
    stripped = value.strip()
    if len(stripped) < 3:
        raise ValueError(f"{field_name} must be at least 3 non-whitespace characters.")
    return stripped


class SchoolRoleCounts(BaseModel):
    """Aggregate role headcounts per school with zero user PII."""

    admins: int = 0
    teachers: int = 0
    parents: int = 0
    students: int = 0


class PlatformSchoolSummary(BaseModel):
    """Least-privilege school metadata exposed to SUPER_ADMIN reviewers."""

    id: uuid.UUID
    name: str
    code: str
    board: str | None
    city: str | None
    state: str | None
    status: SchoolStatus
    admin_email_verified: bool
    verification_expires_at: datetime | None
    verification_expired: bool
    approved_at: datetime | None
    rejection_reason: str | None
    identity_verified_note: str | None
    created_at: datetime
    counts: SchoolRoleCounts


class PlatformSchoolListResponse(BaseModel):
    """Paginated list of school metadata records for SUPER_ADMIN."""

    items: list[PlatformSchoolSummary]
    total: int
    limit: int
    offset: int


class ApproveSchoolRequest(BaseModel):
    """Optional offline verification note when approving without email verification."""

    identity_verified_note: str | None = Field(default=None, max_length=1000)

    @field_validator("identity_verified_note")
    @classmethod
    def clean_note(cls, value: str | None) -> str | None:
        """Normalize blank notes to None."""
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class RejectSchoolRequest(BaseModel):
    """Mandatory rejection reason payload."""

    rejection_reason: str = Field(min_length=3, max_length=1000)

    @field_validator("rejection_reason")
    @classmethod
    def require_non_blank_reason(cls, value: str) -> str:
        """Reject whitespace-only reasons."""
        return _require_non_blank_reason(value, field_name="rejection_reason")


class SuspendSchoolRequest(BaseModel):
    """Mandatory suspension reason payload."""

    reason: str = Field(min_length=3, max_length=1000)

    @field_validator("reason")
    @classmethod
    def require_non_blank_reason(cls, value: str) -> str:
        """Reject whitespace-only suspension reasons."""
        return _require_non_blank_reason(value, field_name="reason")


class ReactivateSchoolRequest(BaseModel):
    """Mandatory reactivation reason payload."""

    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=3, max_length=1000)

    @field_validator("reason")
    @classmethod
    def require_non_blank_reason(cls, value: str) -> str:
        """Reject whitespace-only reactivation reasons."""
        return _require_non_blank_reason(value, field_name="reason")
