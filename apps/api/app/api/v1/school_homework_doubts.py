"""School Admin oversight routes for monitoring homework completion and doubt SLAs."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import DBSession, require_school_roles
from app.models.enums import DoubtStatus, HomeworkStatus, UserRole
from app.models.user import User
from app.schemas.homework_doubts import (
    SchoolAdminDoubtListResponse,
    SchoolHomeworkOverviewResponse,
)
from app.services.homework_doubts import (
    list_school_doubts_overview,
    list_school_homework_overview,
)

router = APIRouter(prefix="/school", tags=["School Homework & Doubts Oversight"])

SchoolAdminUser = Annotated[User, Depends(require_school_roles(UserRole.SCHOOL_ADMIN))]


@router.get(
    "/homework",
    status_code=status.HTTP_200_OK,
    response_model=SchoolHomeworkOverviewResponse,
)
def list_school_homework_overview_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    section_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    homework_status: Annotated[HomeworkStatus | None, Query(alias="status")] = None,
    search: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SchoolHomeworkOverviewResponse:
    """List paginated homework submission metrics across the caller's school."""
    return list_school_homework_overview(
        db,
        school_admin=school_admin,
        section_id=section_id,
        subject_id=subject_id,
        status_filter=homework_status,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/doubts",
    status_code=status.HTTP_200_OK,
    response_model=SchoolAdminDoubtListResponse,
)
def list_school_doubts_overview_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    doubt_status: Annotated[DoubtStatus | None, Query(alias="status")] = None,
    section_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    search: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SchoolAdminDoubtListResponse:
    """List paginated doubt thread response SLAs across the caller's school."""
    return list_school_doubts_overview(
        db,
        school_admin=school_admin,
        status_filter=doubt_status,
        section_id=section_id,
        subject_id=subject_id,
        search=search,
        limit=limit,
        offset=offset,
    )
