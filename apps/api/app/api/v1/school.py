"""School Admin onboarding, student provisioning, parent linking, and offline consent routes."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.api.deps import AppSettings, DBSession, EmailAdapterDep, require_school_roles
from app.core.network import extract_client_ip
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.audit import SchoolAuditLogListResponse
from app.schemas.onboarding import (
    AdminOfflineConsentRequest,
    ConsentHistoryResponse,
    ConsentWriteResponse,
    CreateInviteRequest,
    CreateInviteResponse,
    LinkParentRequest,
    ParentLinkSummary,
    ProvisionStudentRequest,
    ProvisionStudentResponse,
    ReissueActivationCodeResponse,
    StudentParentLinksResponse,
)
from app.schemas.password_reset import AssistedResetIssueResponse
from app.services.audit_query import list_school_audit_logs
from app.services.consent import (
    get_student_consent_history_for_admin,
    link_parent_to_student,
    list_student_parent_links,
    record_consent_as_admin_offline,
    revoke_parent_student_link,
)
from app.services.onboarding import (
    create_invite,
    provision_student,
    reissue_student_activation_code,
)
from app.services.password_reset import issue_assisted_student_reset_by_admin

router = APIRouter(prefix="/school", tags=["School Onboarding & Consent"])

SchoolAdminUser = Annotated[User, Depends(require_school_roles(UserRole.SCHOOL_ADMIN))]


@router.post(
    "/invites",
    status_code=status.HTTP_201_CREATED,
    response_model=CreateInviteResponse,
)
def create_invite_endpoint(
    payload: CreateInviteRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    email_adapter: EmailAdapterDep,
    school_admin: SchoolAdminUser,
) -> CreateInviteResponse:
    """Invite a SCHOOL_ADMIN, TEACHER, PARENT, or email-enabled STUDENT."""
    return create_invite(
        db,
        school_admin=school_admin,
        payload=payload,
        app_settings=app_settings,
        email_adapter=email_adapter,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/students",
    status_code=status.HTTP_201_CREATED,
    response_model=ProvisionStudentResponse,
)
def provision_student_endpoint(
    payload: ProvisionStudentRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> ProvisionStudentResponse:
    """Create an unactivated student (contact-less supported) with random card and 8-char code."""
    return provision_student(
        db,
        school_admin=school_admin,
        payload=payload,
        app_settings=app_settings,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/students/{student_id}/reissue-activation-code",
    status_code=status.HTTP_200_OK,
    response_model=ReissueActivationCodeResponse,
)
def reissue_student_activation_code_endpoint(
    student_id: uuid.UUID,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> ReissueActivationCodeResponse:
    """Revoke prior open activation codes for an unactivated student and issue a new one."""
    return reissue_student_activation_code(
        db,
        school_admin=school_admin,
        student_id=student_id,
        app_settings=app_settings,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/students/{student_id}/parents",
    status_code=status.HTTP_201_CREATED,
    response_model=ParentLinkSummary,
)
def link_parent_endpoint(
    student_id: uuid.UUID,
    payload: LinkParentRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> ParentLinkSummary:
    """Link an existing PARENT to an existing STUDENT inside the admin's school."""
    return link_parent_to_student(
        db,
        school_admin=school_admin,
        student_id=student_id,
        parent_id=payload.parent_id,
        relationship_type=payload.relationship_type,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/students/{student_id}/parents",
    status_code=status.HTTP_200_OK,
    response_model=StudentParentLinksResponse,
)
def list_student_parents_endpoint(
    student_id: uuid.UUID,
    db: DBSession,
    school_admin: SchoolAdminUser,
) -> StudentParentLinksResponse:
    """List parent links for a student inside the admin's school."""
    return list_student_parent_links(
        db,
        school_admin=school_admin,
        student_id=student_id,
    )


@router.post(
    "/students/{student_id}/parents/{parent_id}/revoke",
    status_code=status.HTTP_200_OK,
    response_model=ParentLinkSummary,
)
def revoke_parent_link_endpoint(
    student_id: uuid.UUID,
    parent_id: uuid.UUID,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> ParentLinkSummary:
    """Revoke a ParentStudent link and suspend activated student access if consent is lost."""
    return revoke_parent_student_link(
        db,
        school_admin=school_admin,
        student_id=student_id,
        parent_id=parent_id,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/students/{student_id}/consents",
    status_code=status.HTTP_201_CREATED,
    response_model=ConsentWriteResponse,
)
def record_offline_consent_endpoint(
    student_id: uuid.UUID,
    payload: AdminOfflineConsentRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> ConsentWriteResponse:
    """Record a signed offline consent form without overriding personal parent revocations."""
    return record_consent_as_admin_offline(
        db,
        school_admin=school_admin,
        student_id=student_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/students/{student_id}/consents",
    status_code=status.HTTP_200_OK,
    response_model=ConsentHistoryResponse,
)
def get_student_consent_history_endpoint(
    student_id: uuid.UUID,
    db: DBSession,
    school_admin: SchoolAdminUser,
) -> ConsentHistoryResponse:
    """Read full append-only consent history and effective summary for a school student."""
    return get_student_consent_history_for_admin(
        db,
        school_admin=school_admin,
        student_id=student_id,
    )


@router.post(
    "/students/{student_id}/reset-password",
    status_code=status.HTTP_200_OK,
    response_model=AssistedResetIssueResponse,
)
def issue_assisted_student_reset_endpoint(
    student_id: uuid.UUID,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> AssistedResetIssueResponse:
    """Issue a 2h assisted reset code for an already-activated consented school student."""
    return issue_assisted_student_reset_by_admin(
        db,
        school_admin=school_admin,
        student_id=student_id,
        app_settings=app_settings,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/audit-logs",
    status_code=status.HTTP_200_OK,
    response_model=SchoolAuditLogListResponse,
)
def list_school_audit_logs_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    action: Annotated[str | None, Query(max_length=80)] = None,
    entity_type: Annotated[str | None, Query(max_length=64)] = None,
    entity_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
    from_dt: datetime | None = None,
    to_dt: datetime | None = None,
) -> SchoolAuditLogListResponse:
    """Return paginated redacted audit logs strictly scoped to caller admin's school."""
    return list_school_audit_logs(
        db,
        school_admin=school_admin,
        limit=limit,
        offset=offset,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        actor_user_id=actor_user_id,
        from_dt=from_dt,
        to_dt=to_dt,
    )
