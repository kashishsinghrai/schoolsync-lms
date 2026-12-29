"""Schemas for tenant-scoped SCHOOL_ADMIN and non-PII SUPER_ADMIN audit log endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel


class SchoolAuditLogItem(BaseModel):
    """Redacted school audit record scoped strictly to the admin's own school."""

    id: uuid.UUID
    school_id: uuid.UUID
    actor_user_id: uuid.UUID | None
    actor_role: str | None
    action: str
    entity_type: str
    entity_id: uuid.UUID | None
    student_name: str | None = None
    parent_name: str | None = None
    request_id: str | None
    ip_address: str | None
    before_state: dict[str, Any] | None
    after_state: dict[str, Any] | None
    created_at: datetime


class SchoolAuditLogListResponse(BaseModel):
    """Paginated school audit trail response."""

    items: list[SchoolAuditLogItem]
    total: int
    limit: int
    offset: int


class PlatformAuditLogItem(BaseModel):
    """Metadata-only platform audit record with zero student/parent PII or secrets."""

    id: uuid.UUID
    school_id: uuid.UUID | None
    action: str
    entity_type: str
    school_entity_id: uuid.UUID | None
    actor_role: str | None
    request_id: str | None
    metadata: dict[str, Any] | None
    created_at: datetime


class PlatformAuditLogListResponse(BaseModel):
    """Paginated platform governance audit trail for SUPER_ADMIN."""

    items: list[PlatformAuditLogItem]
    total: int
    limit: int
    offset: int
