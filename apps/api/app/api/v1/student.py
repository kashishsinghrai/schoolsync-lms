"""Student portal routes scoped strictly to the authenticated consented student."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.api.deps import AppSettings, DBSession, require_school_roles
from app.core.network import extract_client_ip
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.attendance import StudentSelfAttendanceResponse
from app.schemas.syllabus import (
    LessonCheckResponse,
    StudentResourcesFeedResponse,
    UpsertLessonCheckRequest,
)
from app.services.attendance import get_student_self_attendance
from app.services.syllabus import get_student_resources_feed, upsert_student_lesson_check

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


@router.get(
    "/resources",
    status_code=status.HTTP_200_OK,
    response_model=StudentResourcesFeedResponse,
)
def get_student_resources_endpoint(
    db: DBSession,
    student: StudentUser,
    subject_id: uuid.UUID | None = None,
    topic_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> StudentResourcesFeedResponse:
    """Return strictly APPROVED learning resources and shared lesson summaries."""
    return get_student_resources_feed(
        db,
        student=student,
        subject_id=subject_id,
        topic_id=topic_id,
        limit=limit,
        offset=offset,
    )


@router.put(
    "/topics/{topic_id}/lesson-check",
    status_code=status.HTTP_200_OK,
    response_model=LessonCheckResponse,
)
def upsert_student_lesson_check_endpoint(
    topic_id: uuid.UUID,
    payload: UpsertLessonCheckRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    student: StudentUser,
) -> LessonCheckResponse:
    """Submit or update the student's comprehension pulse for an enrolled section topic."""
    return upsert_student_lesson_check(
        db,
        student=student,
        topic_id=topic_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )
