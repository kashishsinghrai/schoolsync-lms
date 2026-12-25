"""Teacher portal routes restricted to actively assigned sections without student PII."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.api.deps import AppSettings, DBSession, require_school_roles
from app.core.network import extract_client_ip
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.academic import TeacherSectionListResponse, TeacherSectionRosterResponse
from app.schemas.attendance import (
    AttendanceRecordResponse,
    CardScanRequest,
    CorrectAttendanceRequest,
    RosterSaveRequest,
    SectionAttendanceResponse,
)
from app.services.academic_setup import get_teacher_section_roster, list_teacher_sections
from app.services.attendance import (
    correct_attendance_record,
    get_section_attendance,
    record_card_scan_attendance,
    save_roster_attendance,
)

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


@router.get(
    "/sections/{section_id}/attendance",
    status_code=status.HTTP_200_OK,
    response_model=SectionAttendanceResponse,
)
def get_teacher_section_attendance_endpoint(
    section_id: uuid.UUID,
    db: DBSession,
    teacher: TeacherUser,
    attendance_date: date | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SectionAttendanceResponse:
    """Read date-effective section attendance view without exposing student contact PII."""
    return get_section_attendance(
        db,
        actor=teacher,
        section_id=section_id,
        attendance_date=attendance_date,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/sections/{section_id}/attendance/roster",
    status_code=status.HTTP_200_OK,
    response_model=SectionAttendanceResponse,
)
def save_teacher_section_roster_endpoint(
    section_id: uuid.UUID,
    payload: RosterSaveRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
    limit: Annotated[int, Query(ge=1, le=200)] = 200,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SectionAttendanceResponse:
    """Atomically save or submit roster attendance within teacher assignment and window."""
    return save_roster_attendance(
        db,
        actor=teacher,
        section_id=section_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
        limit=limit,
        offset=offset,
    )


@router.post(
    "/sections/{section_id}/attendance/card-scan",
    status_code=status.HTTP_200_OK,
    response_model=AttendanceRecordResponse,
)
def scan_teacher_section_card_endpoint(
    section_id: uuid.UUID,
    payload: CardScanRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> AttendanceRecordResponse:
    """Mark attendance via card scan strictly for assigned section and dual-consented student."""
    return record_card_scan_attendance(
        db,
        actor=teacher,
        section_id=section_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.patch(
    "/attendance/records/{record_id}",
    status_code=status.HTTP_200_OK,
    response_model=AttendanceRecordResponse,
)
def correct_teacher_attendance_record_endpoint(
    record_id: uuid.UUID,
    payload: CorrectAttendanceRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> AttendanceRecordResponse:
    """Correct an attendance record strictly while unlocked, assigned, and within window."""
    return correct_attendance_record(
        db,
        actor=teacher,
        record_id=record_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )
