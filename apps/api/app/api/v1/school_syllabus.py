"""School Admin endpoints for subjects, section mappings, calendar events, and shift approval."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, Query, Request, status

from app.api.deps import AppSettings, DBSession, require_school_roles
from app.core.network import extract_client_ip
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.syllabus import (
    ApproveSyllabusShiftsRequest,
    ApproveSyllabusShiftsResponse,
    CalendarEventCreateResponse,
    CalendarEventListResponse,
    CreateCalendarEventRequest,
    CreateSubjectRequest,
    CreateSyllabusChapterRequest,
    CreateSyllabusTopicRequest,
    SectionSubjectListResponse,
    SectionSubjectResponse,
    SubjectListResponse,
    SubjectResponse,
    SyllabusChapterResponse,
    SyllabusShiftPreviewListResponse,
    SyllabusTopicResponse,
    UpdateSubjectRequest,
    UpsertSectionSubjectRequest,
)
from app.services.syllabus import (
    approve_syllabus_shifts,
    create_calendar_event,
    create_subject,
    create_syllabus_chapter,
    create_syllabus_topic,
    delete_calendar_event,
    list_calendar_events,
    list_section_subjects,
    list_subjects,
    list_syllabus_shift_previews,
    update_subject,
    upsert_section_subject_assignment,
)

router = APIRouter(prefix="/school", tags=["School Curriculum & Calendar"])

SchoolAdminUser = Annotated[User, Depends(require_school_roles(UserRole.SCHOOL_ADMIN))]


@router.get(
    "/subjects",
    status_code=status.HTTP_200_OK,
    response_model=SubjectListResponse,
)
def list_subjects_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    include_inactive: bool = False,
    search: Annotated[str | None, Query(max_length=80)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SubjectListResponse:
    """List paginated subjects for the caller's school."""
    return list_subjects(
        db,
        school_admin=school_admin,
        include_inactive=include_inactive,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/subjects",
    status_code=status.HTTP_201_CREATED,
    response_model=SubjectResponse,
)
def create_subject_endpoint(
    payload: CreateSubjectRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> SubjectResponse:
    """Create a school-scoped subject catalog record."""
    return create_subject(
        db,
        school_admin=school_admin,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.patch(
    "/subjects/{subject_id}",
    status_code=status.HTTP_200_OK,
    response_model=SubjectResponse,
)
def update_subject_endpoint(
    subject_id: uuid.UUID,
    payload: UpdateSubjectRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> SubjectResponse:
    """Update a subject's code, display name, or active state."""
    return update_subject(
        db,
        school_admin=school_admin,
        subject_id=subject_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/sections/{section_id}/subjects",
    status_code=status.HTTP_200_OK,
    response_model=SectionSubjectListResponse,
)
def list_section_subjects_endpoint(
    section_id: uuid.UUID,
    db: DBSession,
    school_admin: SchoolAdminUser,
    include_inactive: bool = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SectionSubjectListResponse:
    """List paginated subject assignments for a school section."""
    return list_section_subjects(
        db,
        school_admin=school_admin,
        section_id=section_id,
        include_inactive=include_inactive,
        limit=limit,
        offset=offset,
    )


@router.put(
    "/sections/{section_id}/subjects",
    status_code=status.HTTP_200_OK,
    response_model=SectionSubjectResponse,
)
def upsert_section_subject_endpoint(
    section_id: uuid.UUID,
    payload: UpsertSectionSubjectRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> SectionSubjectResponse:
    """Assign, reassign, or deactivate a subject teacher mapping in a section."""
    return upsert_section_subject_assignment(
        db,
        school_admin=school_admin,
        section_id=section_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/sections/{section_id}/syllabus/chapters",
    status_code=status.HTTP_201_CREATED,
    response_model=SyllabusChapterResponse,
)
def admin_create_syllabus_chapter_endpoint(
    section_id: uuid.UUID,
    payload: CreateSyllabusChapterRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> SyllabusChapterResponse:
    """Create a baseline syllabus chapter and topics as School Admin."""
    return create_syllabus_chapter(
        db,
        actor=school_admin,
        section_id=section_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/chapters/{chapter_id}/topics",
    status_code=status.HTTP_201_CREATED,
    response_model=SyllabusTopicResponse,
)
def admin_create_syllabus_topic_endpoint(
    chapter_id: uuid.UUID,
    payload: CreateSyllabusTopicRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> SyllabusTopicResponse:
    """Add a baseline topic inside an existing chapter as School Admin."""
    return create_syllabus_topic(
        db,
        actor=school_admin,
        chapter_id=chapter_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/calendar/events",
    status_code=status.HTTP_200_OK,
    response_model=CalendarEventListResponse,
)
def list_calendar_events_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    academic_year_id: uuid.UUID | None = None,
    section_id: uuid.UUID | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> CalendarEventListResponse:
    """List paginated academic calendar events for the caller's school."""
    return list_calendar_events(
        db,
        school_admin=school_admin,
        academic_year_id=academic_year_id,
        section_id=section_id,
        from_date=from_date,
        to_date=to_date,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/calendar/events",
    status_code=status.HTTP_201_CREATED,
    response_model=CalendarEventCreateResponse,
)
def create_calendar_event_endpoint(
    payload: CreateCalendarEventRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> CalendarEventCreateResponse:
    """Register a holiday, PTM, exam day, or teacher leave and preview syllabus shifts."""
    return create_calendar_event(
        db,
        school_admin=school_admin,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.delete(
    "/calendar/events/{event_id}",
    status_code=status.HTTP_200_OK,
)
def delete_calendar_event_endpoint(
    event_id: uuid.UUID,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> dict[str, Any]:
    """Delete a calendar event and recalculate pending unapproved shift previews."""
    return delete_calendar_event(
        db,
        school_admin=school_admin,
        event_id=event_id,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/syllabus/shifts/preview",
    status_code=status.HTTP_200_OK,
    response_model=SyllabusShiftPreviewListResponse,
)
def list_syllabus_shifts_preview_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    academic_year_id: uuid.UUID | None = None,
    section_id: uuid.UUID | None = None,
    include_approved: bool = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SyllabusShiftPreviewListResponse:
    """List pending (and optionally already notified) chapter syllabus shifts."""
    return list_syllabus_shift_previews(
        db,
        school_admin=school_admin,
        academic_year_id=academic_year_id,
        section_id=section_id,
        include_approved=include_approved,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/syllabus/shifts/approve",
    status_code=status.HTTP_200_OK,
    response_model=ApproveSyllabusShiftsResponse,
)
def approve_syllabus_shifts_endpoint(
    payload: Annotated[ApproveSyllabusShiftsRequest, Body()],
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> ApproveSyllabusShiftsResponse:
    """Commit pending syllabus shifts and publish updated dates to parents."""
    return approve_syllabus_shifts(
        db,
        school_admin=school_admin,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )
