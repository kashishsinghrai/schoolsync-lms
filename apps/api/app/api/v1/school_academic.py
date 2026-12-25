"""School Admin academic structure, timezone, enrolment, and teacher assignment routes."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query, Request, status

from app.api.deps import AppSettings, DBSession, require_school_roles
from app.core.network import extract_client_ip
from app.models.enums import EnrolmentStatus, UserRole
from app.models.user import User
from app.schemas.academic import (
    AcademicYearListResponse,
    AcademicYearResponse,
    AssignTeacherRequest,
    CreateAcademicYearRequest,
    CreateClassRequest,
    CreateSectionRequest,
    EnrolmentResponse,
    EnrolStudentRequest,
    SchoolClassListResponse,
    SchoolClassResponse,
    SchoolTimezoneResponse,
    SectionEnrolmentListResponse,
    SectionListResponse,
    SectionResponse,
    TeacherAssignmentListResponse,
    TeacherAssignmentResponse,
    TransferEnrolmentRequest,
    TransferEnrolmentResponse,
    UpdateClassRequest,
    UpdateSchoolTimezoneRequest,
    UpdateSectionRequest,
    WithdrawEnrolmentRequest,
)
from app.services.academic_setup import (
    assign_teacher_to_section,
    create_academic_year,
    create_school_class,
    create_section,
    get_school_timezone,
    list_academic_years,
    list_school_classes,
    list_section_teachers,
    list_sections,
    set_current_academic_year,
    unassign_teacher_from_section,
    update_school_class,
    update_school_timezone,
    update_section,
)
from app.services.enrolments import (
    enrol_student_in_section,
    list_section_enrolments,
    transfer_student_enrolment,
    withdraw_student_enrolment,
)

router = APIRouter(prefix="/school", tags=["School Academic Setup"])

SchoolAdminUser = Annotated[User, Depends(require_school_roles(UserRole.SCHOOL_ADMIN))]


@router.get(
    "/settings/timezone",
    status_code=status.HTTP_200_OK,
    response_model=SchoolTimezoneResponse,
)
def get_school_timezone_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
) -> SchoolTimezoneResponse:
    """Return the authenticated school admin's configured school IANA timezone."""
    return get_school_timezone(db, school_admin=school_admin)


@router.patch(
    "/settings/timezone",
    status_code=status.HTTP_200_OK,
    response_model=SchoolTimezoneResponse,
)
def update_school_timezone_endpoint(
    payload: UpdateSchoolTimezoneRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> SchoolTimezoneResponse:
    """Update and audit the authenticated school's validated IANA timezone."""
    return update_school_timezone(
        db,
        school_admin=school_admin,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/academic-years",
    status_code=status.HTTP_201_CREATED,
    response_model=AcademicYearResponse,
)
def create_academic_year_endpoint(
    payload: CreateAcademicYearRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> AcademicYearResponse:
    """Create a school-scoped academic year with validated start/end dates."""
    return create_academic_year(
        db,
        school_admin=school_admin,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/academic-years",
    status_code=status.HTTP_200_OK,
    response_model=AcademicYearListResponse,
)
def list_academic_years_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    is_current: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AcademicYearListResponse:
    """List paginated academic years scoped to caller admin's school."""
    return list_academic_years(
        db,
        school_admin=school_admin,
        is_current=is_current,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/academic-years/{year_id}/set-current",
    status_code=status.HTTP_200_OK,
    response_model=AcademicYearResponse,
)
def set_current_academic_year_endpoint(
    year_id: uuid.UUID,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> AcademicYearResponse:
    """Switch the active current academic year for caller admin's school."""
    return set_current_academic_year(
        db,
        school_admin=school_admin,
        year_id=year_id,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/classes",
    status_code=status.HTTP_201_CREATED,
    response_model=SchoolClassResponse,
)
def create_class_endpoint(
    payload: CreateClassRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> SchoolClassResponse:
    """Create a K-12 class inside caller admin's school."""
    return create_school_class(
        db,
        school_admin=school_admin,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/classes",
    status_code=status.HTTP_200_OK,
    response_model=SchoolClassListResponse,
)
def list_classes_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    is_active: bool | None = None,
    grade_level: Annotated[int | None, Query(ge=1, le=12)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SchoolClassListResponse:
    """List paginated K-12 classes inside caller admin's school."""
    return list_school_classes(
        db,
        school_admin=school_admin,
        is_active=is_active,
        grade_level=grade_level,
        limit=limit,
        offset=offset,
    )


@router.patch(
    "/classes/{class_id}",
    status_code=status.HTTP_200_OK,
    response_model=SchoolClassResponse,
)
def update_class_endpoint(
    class_id: uuid.UUID,
    payload: UpdateClassRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> SchoolClassResponse:
    """Update class metadata or activation toggle inside caller admin's school."""
    return update_school_class(
        db,
        school_admin=school_admin,
        class_id=class_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/sections",
    status_code=status.HTTP_201_CREATED,
    response_model=SectionResponse,
)
def create_section_endpoint(
    payload: CreateSectionRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> SectionResponse:
    """Create a section under a same-school academic year and active class."""
    return create_section(
        db,
        school_admin=school_admin,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/sections",
    status_code=status.HTTP_200_OK,
    response_model=SectionListResponse,
)
def list_sections_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    academic_year_id: uuid.UUID | None = None,
    class_id: uuid.UUID | None = None,
    is_active: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SectionListResponse:
    """List paginated sections inside caller admin's school."""
    return list_sections(
        db,
        school_admin=school_admin,
        academic_year_id=academic_year_id,
        class_id=class_id,
        is_active=is_active,
        limit=limit,
        offset=offset,
    )


@router.patch(
    "/sections/{section_id}",
    status_code=status.HTTP_200_OK,
    response_model=SectionResponse,
)
def update_section_endpoint(
    section_id: uuid.UUID,
    payload: UpdateSectionRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> SectionResponse:
    """Update a section's name, room, capacity, or active toggle."""
    return update_section(
        db,
        school_admin=school_admin,
        section_id=section_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/sections/{section_id}/enrolments",
    status_code=status.HTTP_201_CREATED,
    response_model=EnrolmentResponse,
)
def enrol_student_endpoint(
    section_id: uuid.UUID,
    payload: EnrolStudentRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> EnrolmentResponse:
    """Enrol an active student into a section from start_date within the academic year."""
    return enrol_student_in_section(
        db,
        school_admin=school_admin,
        section_id=section_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/sections/{section_id}/enrolments",
    status_code=status.HTTP_200_OK,
    response_model=SectionEnrolmentListResponse,
)
def list_section_enrolments_endpoint(
    section_id: uuid.UUID,
    db: DBSession,
    school_admin: SchoolAdminUser,
    effective_date: date | None = None,
    enrolment_status: Annotated[EnrolmentStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SectionEnrolmentListResponse:
    """List paginated current or date-effective enrolments in a school section."""
    return list_section_enrolments(
        db,
        school_admin=school_admin,
        section_id=section_id,
        effective_date=effective_date,
        status=enrolment_status,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/enrolments/{enrolment_id}/transfer",
    status_code=status.HTTP_200_OK,
    response_model=TransferEnrolmentResponse,
)
def transfer_enrolment_endpoint(
    enrolment_id: uuid.UUID,
    payload: TransferEnrolmentRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> TransferEnrolmentResponse:
    """Transfer an active enrolment to another same-year section cleanly."""
    return transfer_student_enrolment(
        db,
        school_admin=school_admin,
        enrolment_id=enrolment_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/enrolments/{enrolment_id}/withdraw",
    status_code=status.HTTP_200_OK,
    response_model=EnrolmentResponse,
)
def withdraw_enrolment_endpoint(
    enrolment_id: uuid.UUID,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
    payload: Annotated[WithdrawEnrolmentRequest | None, Body()] = None,
) -> EnrolmentResponse:
    """Withdraw an active student enrolment without leaving attendance out of bounds."""
    return withdraw_student_enrolment(
        db,
        school_admin=school_admin,
        enrolment_id=enrolment_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/sections/{section_id}/teachers",
    status_code=status.HTTP_201_CREATED,
    response_model=TeacherAssignmentResponse,
)
def assign_teacher_endpoint(
    section_id: uuid.UUID,
    payload: AssignTeacherRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> TeacherAssignmentResponse:
    """Assign an active activated teacher inside caller admin's school to a section."""
    return assign_teacher_to_section(
        db,
        school_admin=school_admin,
        section_id=section_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/sections/{section_id}/teachers",
    status_code=status.HTTP_200_OK,
    response_model=TeacherAssignmentListResponse,
)
def list_section_teachers_endpoint(
    section_id: uuid.UUID,
    db: DBSession,
    school_admin: SchoolAdminUser,
    is_active: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TeacherAssignmentListResponse:
    """List paginated teacher assignments for a section inside caller admin's school."""
    return list_section_teachers(
        db,
        school_admin=school_admin,
        section_id=section_id,
        is_active=is_active,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/sections/{section_id}/teachers/{teacher_id}/unassign",
    status_code=status.HTTP_200_OK,
    response_model=TeacherAssignmentResponse,
)
def unassign_teacher_endpoint(
    section_id: uuid.UUID,
    teacher_id: uuid.UUID,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> TeacherAssignmentResponse:
    """Deactivate a teacher's active assignment to a school section."""
    return unassign_teacher_from_section(
        db,
        school_admin=school_admin,
        section_id=section_id,
        teacher_id=teacher_id,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )
