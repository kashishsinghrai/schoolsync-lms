"""Platform SUPER_ADMIN non-PII audit log read endpoint."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import DBSession, SuperAdminUser
from app.schemas.audit import PlatformAuditLogListResponse
from app.services.audit_query import list_platform_audit_logs

router = APIRouter(prefix="/platform/audit-logs", tags=["Platform Administration"])


@router.get(
    "",
    status_code=status.HTTP_200_OK,
    response_model=PlatformAuditLogListResponse,
)
def list_platform_audit_logs_endpoint(
    db: DBSession,
    _super_admin: SuperAdminUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    school_id: uuid.UUID | None = None,
    action: Annotated[str | None, Query(max_length=80)] = None,
    entity_type: Annotated[str | None, Query(max_length=64)] = None,
    from_dt: datetime | None = None,
    to_dt: datetime | None = None,
) -> PlatformAuditLogListResponse:
    """List paginated platform and school governance metadata with zero user PII."""
    return list_platform_audit_logs(
        db,
        limit=limit,
        offset=offset,
        school_id=school_id,
        action=action,
        entity_type=entity_type,
        from_dt=from_dt,
        to_dt=to_dt,
    )
