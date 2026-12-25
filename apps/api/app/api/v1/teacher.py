"""Teacher portal routes restricted to actively assigned sections without student PII."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import DBSession, require_school_roles
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.academic import TeacherSectionListResponse, TeacherSectionRosterResponse
from app.services.academic_setup import get_teacher_section_roster, list_teacher_sections

router = APIRouter(prefix="/teacher", tags=["Teacher Portal"])

TeacherUser = Annotated[User, Depends(require_school_roles(UserRole.TEACHER))]


@router.get(
    "/sections",
    status_code=status.HTTP_200_OK,
    response_model=TeacherSectionListResponse,
)
def list_teacher_sections_endpoint(
    db: DBSession,
    teacher: TeacherUser,
    academic_year_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TeacherSectionListResponse:
    """List paginated sections actively assigned to the authenticated teacher."""
    return list_teacher_sections(
        db,
        teacher=teacher,
        academic_year_id=academic_year_id,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/sections/{section_id}/roster",
    status_code=status.HTTP_200_OK,
    response_model=TeacherSectionRosterResponse,
)
def get_teacher_section_roster_endpoint(
    section_id: uuid.UUID,
    db: DBSession,
    teacher: TeacherUser,
    attendance_date: date | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TeacherSectionRosterResponse:
    """Return date-effective student roster for an assigned section without email or phone PII."""
    return get_teacher_section_roster(
        db,
        teacher=teacher,
        section_id=section_id,
        attendance_date=attendance_date,
        limit=limit,
        offset=offset,
    )
