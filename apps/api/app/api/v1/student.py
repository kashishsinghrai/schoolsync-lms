"""Student portal routes scoped strictly to the authenticated consented student."""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import DBSession, require_school_roles
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.attendance import StudentSelfAttendanceResponse
from app.services.attendance import get_student_self_attendance

router = APIRouter(prefix="/student", tags=["Student Portal"])

StudentUser = Annotated[User, Depends(require_school_roles(UserRole.STUDENT))]


@router.get(
    "/attendance",
    status_code=status.HTTP_200_OK,
    response_model=StudentSelfAttendanceResponse,
)
def get_student_self_attendance_endpoint(
    db: DBSession,
    student: StudentUser,
    from_date: date | None = None,
    to_date: date | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 31,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> StudentSelfAttendanceResponse:
    """Return paginated self attendance for the authenticated consented student."""
    return get_student_self_attendance(
        db,
        student=student,
        from_date=from_date,
        to_date=to_date,
        limit=limit,
        offset=offset,
    )
