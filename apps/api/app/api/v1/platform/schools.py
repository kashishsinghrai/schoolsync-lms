"""Platform SUPER_ADMIN school review, approval, rejection, suspension, and reactivation routes."""

from __future__ import annotations

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Body, Query, Request, status

from app.api.deps import AppSettings, DBSession, SuperAdminUser
from app.core.network import extract_client_ip
from app.models.enums import SchoolStatus
from app.schemas.platform import (
    ApproveSchoolRequest,
    PlatformSchoolListResponse,
    PlatformSchoolSummary,
    ReactivateSchoolRequest,
    RejectSchoolRequest,
    SuspendSchoolRequest,
)
from app.services.platform_schools import (
    approve_school,
    list_platform_schools,
    reactivate_school,
    reject_school,
    suspend_school,
)

router = APIRouter(prefix="/platform/schools", tags=["Platform Administration"])


@router.get(
    "",
    status_code=status.HTTP_200_OK,
    response_model=PlatformSchoolListResponse,
)
def list_schools_endpoint(
    db: DBSession,
    _super_admin: SuperAdminUser,
    status_filter: Annotated[SchoolStatus | None, Query(alias="status")] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    sort: Literal["newest", "oldest"] = "newest",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PlatformSchoolListResponse:
    """List schools with aggregate role counts, search, ordering, and metadata only."""
    return list_platform_schools(
        db,
        status_filter=status_filter,
        q=q,
        sort=sort,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/{school_id}/approve",
    status_code=status.HTTP_200_OK,
    response_model=PlatformSchoolSummary,
)
def approve_school_endpoint(
    school_id: uuid.UUID,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    super_admin: SuperAdminUser,
    payload: Annotated[ApproveSchoolRequest | None, Body()] = None,
) -> PlatformSchoolSummary:
    """Approve a pending verified school."""
    client_ip = extract_client_ip(request, app_settings.trusted_proxies)
    return approve_school(
        db,
        school_id=school_id,
        super_admin=super_admin,
        identity_verified_note=payload.identity_verified_note if payload else None,
        client_ip=client_ip,
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/{school_id}/reject",
    status_code=status.HTTP_200_OK,
    response_model=PlatformSchoolSummary,
)
def reject_school_endpoint(
    school_id: uuid.UUID,
    payload: RejectSchoolRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    super_admin: SuperAdminUser,
) -> PlatformSchoolSummary:
    """Reject a pending school with reason and release its school code."""
    client_ip = extract_client_ip(request, app_settings.trusted_proxies)
    return reject_school(
        db,
        school_id=school_id,
        super_admin=super_admin,
        rejection_reason=payload.rejection_reason,
        client_ip=client_ip,
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/{school_id}/suspend",
    status_code=status.HTTP_200_OK,
    response_model=PlatformSchoolSummary,
)
def suspend_school_endpoint(
    school_id: uuid.UUID,
    payload: SuspendSchoolRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    super_admin: SuperAdminUser,
) -> PlatformSchoolSummary:
    """Suspend an approved school, bump school users' token_version, and revoke sessions."""
    client_ip = extract_client_ip(request, app_settings.trusted_proxies)
    return suspend_school(
        db,
        school_id=school_id,
        super_admin=super_admin,
        reason=payload.reason,
        client_ip=client_ip,
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/{school_id}/reactivate",
    status_code=status.HTTP_200_OK,
    response_model=PlatformSchoolSummary,
)
def reactivate_school_endpoint(
    school_id: uuid.UUID,
    payload: ReactivateSchoolRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    super_admin: SuperAdminUser,
) -> PlatformSchoolSummary:
    """Reactivate a suspended school with row lock while keeping prior sessions revoked."""
    client_ip = extract_client_ip(request, app_settings.trusted_proxies)
    return reactivate_school(
        db,
        school_id=school_id,
        super_admin=super_admin,
        reason=payload.reason,
        client_ip=client_ip,
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )
