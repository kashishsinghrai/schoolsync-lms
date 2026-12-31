"""API endpoints for PR 7C Mind Maps and Prediction-Based Model Papers."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.api.deps import AIGatewayDep, AppSettings, DBSession, require_school_roles
from app.core.network import extract_client_ip
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.phase7c import (
    GenerateMindMapRequest,
    GenerateModelPaperRequest,
    MindMapStaffListResponse,
    MindMapStaffResponse,
    ModelPaperStaffListResponse,
    ModelPaperStaffResponse,
    SchoolChapterChoiceListResponse,
    StudentMindMapListResponse,
    StudentModelPaperDetailResponse,
    StudentModelPaperListResponse,
    SubmitModelPaperPracticeRequest,
    SubmitModelPaperPracticeResponse,
    UpdateMindMapRequest,
    UpdateModelPaperRequest,
)
from app.services.phase7c_ai_studio import (
    generate_mind_map_draft,
    generate_prediction_model_paper_draft,
    get_student_model_paper_detail,
    list_school_syllabus_chapters,
    list_staff_mind_maps,
    list_staff_model_papers,
    list_student_mind_maps,
    list_student_model_papers,
    submit_student_model_paper_practice,
    update_mind_map,
    update_prediction_model_paper,
)

school_phase7c_router = APIRouter(prefix="/school", tags=["School Mind Maps & Model Papers"])
teacher_phase7c_router = APIRouter(prefix="/teacher", tags=["Teacher Mind Maps & Model Papers"])
student_phase7c_router = APIRouter(prefix="/student", tags=["Student Mind Maps & Model Papers"])

SchoolAdminUser = Annotated[User, Depends(require_school_roles(UserRole.SCHOOL_ADMIN))]
TeacherUser = Annotated[User, Depends(require_school_roles(UserRole.TEACHER))]
StudentUser = Annotated[User, Depends(require_school_roles(UserRole.STUDENT))]


@school_phase7c_router.get(
    "/syllabus/chapters",
    status_code=status.HTTP_200_OK,
    response_model=SchoolChapterChoiceListResponse,
)
def school_list_syllabus_chapters_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    section_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SchoolChapterChoiceListResponse:
    """List syllabus chapters scoped cleanly to the caller's school."""
    return list_school_syllabus_chapters(
        db,
        school_admin=school_admin,
        section_id=section_id,
        subject_id=subject_id,
        limit=limit,
        offset=offset,
    )


@school_phase7c_router.get(
    "/mind-maps",
    status_code=status.HTTP_200_OK,
    response_model=MindMapStaffListResponse,
)
def school_list_mind_maps_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    section_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    chapter_id: uuid.UUID | None = None,
    human_verified: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> MindMapStaffListResponse:
    """List paginated Mind Maps across the caller's school."""
    return list_staff_mind_maps(
        db,
        actor=school_admin,
        section_id=section_id,
        subject_id=subject_id,
        chapter_id=chapter_id,
        human_verified=human_verified,
        limit=limit,
        offset=offset,
    )


@school_phase7c_router.post(
    "/mind-maps/generate",
    status_code=status.HTTP_201_CREATED,
    response_model=MindMapStaffResponse,
)
def school_generate_mind_map_endpoint(
    payload: GenerateMindMapRequest,
    request: Request,
    db: DBSession,
    ai_gateway: AIGatewayDep,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> MindMapStaffResponse:
    """Generate an unverified Mind Map draft for a school chapter."""
    return generate_mind_map_draft(
        db,
        actor=school_admin,
        ai_gateway=ai_gateway,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@school_phase7c_router.patch(
    "/mind-maps/{mind_map_id}",
    status_code=status.HTTP_200_OK,
    response_model=MindMapStaffResponse,
)
def school_update_mind_map_endpoint(
    mind_map_id: uuid.UUID,
    payload: UpdateMindMapRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> MindMapStaffResponse:
    """Edit nodes/edges or mark a Mind Map verified for student study mode."""
    return update_mind_map(
        db,
        actor=school_admin,
        mind_map_id=mind_map_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@school_phase7c_router.get(
    "/model-papers",
    status_code=status.HTTP_200_OK,
    response_model=ModelPaperStaffListResponse,
)
def school_list_model_papers_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    section_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    human_verified: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ModelPaperStaffListResponse:
    """List paginated Prediction Model Papers in the caller's school."""
    return list_staff_model_papers(
        db,
        actor=school_admin,
        section_id=section_id,
        subject_id=subject_id,
        human_verified=human_verified,
        limit=limit,
        offset=offset,
    )


@school_phase7c_router.post(
    "/model-papers/generate",
    status_code=status.HTTP_201_CREATED,
    response_model=ModelPaperStaffResponse,
)
def school_generate_model_paper_endpoint(
    payload: GenerateModelPaperRequest,
    request: Request,
    db: DBSession,
    ai_gateway: AIGatewayDep,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> ModelPaperStaffResponse:
    """Generate an unverified Prediction Model Paper draft for teacher review."""
    return generate_prediction_model_paper_draft(
        db,
        actor=school_admin,
        ai_gateway=ai_gateway,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@school_phase7c_router.patch(
    "/model-papers/{paper_id}",
    status_code=status.HTTP_200_OK,
    response_model=ModelPaperStaffResponse,
)
def school_update_model_paper_endpoint(
    paper_id: uuid.UUID,
    payload: UpdateModelPaperRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> ModelPaperStaffResponse:
    """Edit weightage/questions or verify a Prediction Model Paper for student practice."""
    return update_prediction_model_paper(
        db,
        actor=school_admin,
        paper_id=paper_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@teacher_phase7c_router.get(
    "/mind-maps",
    status_code=status.HTTP_200_OK,
    response_model=MindMapStaffListResponse,
)
def teacher_list_mind_maps_endpoint(
    db: DBSession,
    teacher: TeacherUser,
    section_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    chapter_id: uuid.UUID | None = None,
    human_verified: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> MindMapStaffListResponse:
    """List Mind Maps scoped strictly to sections/subjects taught by the caller."""
    return list_staff_mind_maps(
        db,
        actor=teacher,
        section_id=section_id,
        subject_id=subject_id,
        chapter_id=chapter_id,
        human_verified=human_verified,
        limit=limit,
        offset=offset,
    )


@teacher_phase7c_router.post(
    "/mind-maps/generate",
    status_code=status.HTTP_201_CREATED,
    response_model=MindMapStaffResponse,
)
def teacher_generate_mind_map_endpoint(
    payload: GenerateMindMapRequest,
    request: Request,
    db: DBSession,
    ai_gateway: AIGatewayDep,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> MindMapStaffResponse:
    """Generate an unverified Mind Map draft for an assigned chapter."""
    return generate_mind_map_draft(
        db,
        actor=teacher,
        ai_gateway=ai_gateway,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@teacher_phase7c_router.patch(
    "/mind-maps/{mind_map_id}",
    status_code=status.HTTP_200_OK,
    response_model=MindMapStaffResponse,
)
def teacher_update_mind_map_endpoint(
    mind_map_id: uuid.UUID,
    payload: UpdateMindMapRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> MindMapStaffResponse:
    """Edit nodes/edges or mark an assigned Mind Map verified."""
    return update_mind_map(
        db,
        actor=teacher,
        mind_map_id=mind_map_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@teacher_phase7c_router.get(
    "/model-papers",
    status_code=status.HTTP_200_OK,
    response_model=ModelPaperStaffListResponse,
)
def teacher_list_model_papers_endpoint(
    db: DBSession,
    teacher: TeacherUser,
    section_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    human_verified: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ModelPaperStaffListResponse:
    """List Prediction Model Papers scoped strictly to assigned sections/subjects."""
    return list_staff_model_papers(
        db,
        actor=teacher,
        section_id=section_id,
        subject_id=subject_id,
        human_verified=human_verified,
        limit=limit,
        offset=offset,
    )


@teacher_phase7c_router.post(
    "/model-papers/generate",
    status_code=status.HTTP_201_CREATED,
    response_model=ModelPaperStaffResponse,
)
def teacher_generate_model_paper_endpoint(
    payload: GenerateModelPaperRequest,
    request: Request,
    db: DBSession,
    ai_gateway: AIGatewayDep,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> ModelPaperStaffResponse:
    """Generate an unverified Prediction Model Paper draft for an assigned subject."""
    return generate_prediction_model_paper_draft(
        db,
        actor=teacher,
        ai_gateway=ai_gateway,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@teacher_phase7c_router.patch(
    "/model-papers/{paper_id}",
    status_code=status.HTTP_200_OK,
    response_model=ModelPaperStaffResponse,
)
def teacher_update_model_paper_endpoint(
    paper_id: uuid.UUID,
    payload: UpdateModelPaperRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> ModelPaperStaffResponse:
    """Edit weightage/questions or verify an assigned Prediction Model Paper."""
    return update_prediction_model_paper(
        db,
        actor=teacher,
        paper_id=paper_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@student_phase7c_router.get(
    "/mind-maps",
    status_code=status.HTTP_200_OK,
    response_model=StudentMindMapListResponse,
)
def student_list_mind_maps_endpoint(
    db: DBSession,
    student: StudentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> StudentMindMapListResponse:
    """Return teacher-verified Mind Maps for the consented student's section."""
    return list_student_mind_maps(db, student=student, limit=limit, offset=offset)


@student_phase7c_router.get(
    "/model-papers",
    status_code=status.HTTP_200_OK,
    response_model=StudentModelPaperListResponse,
)
def student_list_model_papers_endpoint(
    db: DBSession,
    student: StudentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> StudentModelPaperListResponse:
    """Return verified prediction practice papers for the consented student."""
    return list_student_model_papers(db, student=student, limit=limit, offset=offset)


@student_phase7c_router.get(
    "/model-papers/{paper_id}",
    status_code=status.HTTP_200_OK,
    response_model=StudentModelPaperDetailResponse,
)
def student_get_model_paper_detail_endpoint(
    paper_id: uuid.UUID,
    db: DBSession,
    student: StudentUser,
) -> StudentModelPaperDetailResponse:
    """Return one verified practice paper while stripping answer keys before submission."""
    return get_student_model_paper_detail(db, student=student, paper_id=paper_id)


@student_phase7c_router.post(
    "/model-papers/{paper_id}/submit",
    status_code=status.HTTP_200_OK,
    response_model=SubmitModelPaperPracticeResponse,
)
def student_submit_model_paper_endpoint(
    paper_id: uuid.UUID,
    payload: SubmitModelPaperPracticeRequest,
    db: DBSession,
    student: StudentUser,
) -> SubmitModelPaperPracticeResponse:
    """Check practice model paper responses and reveal answer explanations after submit."""
    return submit_student_model_paper_practice(
        db,
        student=student,
        paper_id=paper_id,
        payload=payload,
    )
