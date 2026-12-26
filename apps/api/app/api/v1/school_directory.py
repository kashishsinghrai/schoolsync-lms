"""School Admin paginated directory list and profile edit API routes."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.api.deps import AppSettings, DBSession, require_school_roles
from app.core.network import extract_client_ip
from app.models.enums import InviteRole, UserRole
from app.models.user import User
from app.schemas.directory import (
    InviteDirectoryListResponse,
    InviteStatus,
    ParentDirectoryItem,
    ParentDirectoryListResponse,
    StudentDirectoryItem,
    StudentDirectoryListResponse,
    TeacherDirectoryItem,
    TeacherDirectoryListResponse,
    UpdateParentProfileRequest,
    UpdateStudentProfileRequest,
    UpdateTeacherProfileRequest,
)
from app.services.directory import (
    list_invites_directory,
    list_parents_directory,
    list_students_directory,
    list_teachers_directory,
    update_parent_profile,
    update_student_profile,
    update_teacher_profile,
)

router = APIRouter(prefix="/school", tags=["School Directories"])

SchoolAdminUser = Annotated[User, Depends(require_school_roles(UserRole.SCHOOL_ADMIN))]


@router.get(
    "/teachers",
    status_code=status.HTTP_200_OK,
    response_model=TeacherDirectoryListResponse,
)
def list_teachers_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    q: Annotated[str | None, Query(max_length=100)] = None,
    is_active: bool | None = None,
    section_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TeacherDirectoryListResponse:
    """List paginated, searchable teachers in caller admin's school."""
    return list_teachers_directory(
        db,
        school_admin=school_admin,
        q=q,
        is_active=is_active,
        section_id=section_id,
        limit=limit,
        offset=offset,
    )


@router.patch(
    "/teachers/{teacher_id}",
    status_code=status.HTTP_200_OK,
    response_model=TeacherDirectoryItem,
)
def update_teacher_endpoint(
    teacher_id: uuid.UUID,
    payload: UpdateTeacherProfileRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> TeacherDirectoryItem:
    """Update a same-school teacher's profile or contact details and record an audit trail."""
    return update_teacher_profile(
        db,
        school_admin=school_admin,
        teacher_id=teacher_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/students",
    status_code=status.HTTP_200_OK,
    response_model=StudentDirectoryListResponse,
)
def list_students_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    q: Annotated[str | None, Query(max_length=100)] = None,
    grade_level: Annotated[int | None, Query(ge=1, le=12)] = None,
    is_active: bool | None = None,
    activated: bool | None = None,
    section_id: uuid.UUID | None = None,
    academic_year_id: uuid.UUID | None = None,
    has_active_parent: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> StudentDirectoryListResponse:
    """List paginated, searchable students with placement and consent status."""
    return list_students_directory(
        db,
        school_admin=school_admin,
        q=q,
        grade_level=grade_level,
        is_active=is_active,
        activated=activated,
        section_id=section_id,
        academic_year_id=academic_year_id,
        has_active_parent=has_active_parent,
        limit=limit,
        offset=offset,
    )


@router.patch(
    "/students/{student_id}",
    status_code=status.HTTP_200_OK,
    response_model=StudentDirectoryItem,
)
def update_student_endpoint(
    student_id: uuid.UUID,
    payload: UpdateStudentProfileRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> StudentDirectoryItem:
    """Update a same-school student's editable profile fields and record an audit trail."""
    return update_student_profile(
        db,
        school_admin=school_admin,
        student_id=student_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/parents",
    status_code=status.HTTP_200_OK,
    response_model=ParentDirectoryListResponse,
)
def list_parents_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    q: Annotated[str | None, Query(max_length=100)] = None,
    is_active: bool | None = None,
    has_linked_students: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ParentDirectoryListResponse:
    """List paginated, searchable parents with actively linked child summaries."""
    return list_parents_directory(
        db,
        school_admin=school_admin,
        q=q,
        is_active=is_active,
        has_linked_students=has_linked_students,
        limit=limit,
        offset=offset,
    )


@router.patch(
    "/parents/{parent_id}",
    status_code=status.HTTP_200_OK,
    response_model=ParentDirectoryItem,
)
def update_parent_endpoint(
    parent_id: uuid.UUID,
    payload: UpdateParentProfileRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> ParentDirectoryItem:
    """Update a same-school parent's profile or contact number and record an audit trail."""
    return update_parent_profile(
        db,
        school_admin=school_admin,
        parent_id=parent_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/invites",
    status_code=status.HTTP_200_OK,
    response_model=InviteDirectoryListResponse,
)
def list_invites_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    q: Annotated[str | None, Query(max_length=100)] = None,
    status_filter: Annotated[InviteStatus | None, Query(alias="status")] = None,
    role: InviteRole | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> InviteDirectoryListResponse:
    """List paginated onboarding invites filtered by derived status and role."""
    return list_invites_directory(
        db,
        school_admin=school_admin,
        q=q,
        status_filter=status_filter,
        role_filter=role,
        limit=limit,
        offset=offset,
    )
