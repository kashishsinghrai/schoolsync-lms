"""School Admin daily attendance saving, card scan, overrides, locks, and daily report."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.api.deps import AppSettings, DBSession, require_school_roles
from app.core.network import extract_client_ip
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.attendance import (
    AttendanceRecordResponse,
    AttendanceSessionActionResponse,
    CardScanRequest,
    CorrectAttendanceRequest,
    DailyAttendanceReportResponse,
    RosterSaveRequest,
    SectionAttendanceResponse,
)
from app.services.attendance import (
    correct_attendance_record,
    get_daily_attendance_report,
    get_section_attendance,
    lock_attendance_session,
    record_card_scan_attendance,
    save_roster_attendance,
    unlock_attendance_session,
)

router = APIRouter(prefix="/school", tags=["School Attendance"])

SchoolAdminUser = Annotated[User, Depends(require_school_roles(UserRole.SCHOOL_ADMIN))]


@router.get(
    "/sections/{section_id}/attendance",
    status_code=status.HTTP_200_OK,
    response_model=SectionAttendanceResponse,
)
def get_school_section_attendance_endpoint(
    section_id: uuid.UUID,
    db: DBSession,
    school_admin: SchoolAdminUser,
    attendance_date: date | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SectionAttendanceResponse:
    """Read date-effective section attendance view with explicit NOT_MARKED status."""
    return get_section_attendance(
        db,
        actor=school_admin,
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
def save_school_section_roster_endpoint(
    section_id: uuid.UUID,
    payload: RosterSaveRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
    limit: Annotated[int, Query(ge=1, le=200)] = 200,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SectionAttendanceResponse:
    """Atomically save or submit class roster attendance as SCHOOL_ADMIN."""
    return save_roster_attendance(
        db,
        actor=school_admin,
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
def scan_school_section_card_endpoint(
    section_id: uuid.UUID,
    payload: CardScanRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> AttendanceRecordResponse:
    """Record consent-gated student card attendance as SCHOOL_ADMIN."""
    return record_card_scan_attendance(
        db,
        actor=school_admin,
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
def correct_school_attendance_record_endpoint(
    record_id: uuid.UUID,
    payload: CorrectAttendanceRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> AttendanceRecordResponse:
    """Correct or override an attendance record with mandatory reason and audit trail."""
    return correct_attendance_record(
        db,
        actor=school_admin,
        record_id=record_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/attendance/sessions/{session_id}/lock",
    status_code=status.HTTP_200_OK,
    response_model=AttendanceSessionActionResponse,
)
def lock_attendance_session_endpoint(
    session_id: uuid.UUID,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> AttendanceSessionActionResponse:
    """Lock an attendance session so teachers can no longer modify its records."""
    return lock_attendance_session(
        db,
        school_admin=school_admin,
        session_id=session_id,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/attendance/sessions/{session_id}/unlock",
    status_code=status.HTTP_200_OK,
    response_model=AttendanceSessionActionResponse,
)
def unlock_attendance_session_endpoint(
    session_id: uuid.UUID,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> AttendanceSessionActionResponse:
    """Unlock a locked attendance session back to SUBMITTED or OPEN."""
    return unlock_attendance_session(
        db,
        school_admin=school_admin,
        session_id=session_id,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/attendance/reports/daily",
    status_code=status.HTTP_200_OK,
    response_model=DailyAttendanceReportResponse,
)
def get_daily_attendance_report_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    attendance_date: date | None = None,
    academic_year_id: uuid.UUID | None = None,
    class_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> DailyAttendanceReportResponse:
    """Return paginated daily school attendance report distinguishing NOT_MARKED from ABSENT."""
    return get_daily_attendance_report(
        db,
        school_admin=school_admin,
        attendance_date=attendance_date,
        academic_year_id=academic_year_id,
        class_id=class_id,
        limit=limit,
        offset=offset,
    )
