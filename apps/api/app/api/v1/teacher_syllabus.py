"""Teacher portal endpoints for syllabus plans, taught tracking, notes, AI drafts, and resources."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query, Request, status

from app.api.deps import AIGatewayDep, AppSettings, DBSession, require_school_roles
from app.core.network import extract_client_ip
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.syllabus import (
    CreateLearningResourceRequest,
    CreateSyllabusChapterRequest,
    CreateSyllabusTopicRequest,
    LearningResourceListResponse,
    LearningResourceResponse,
    LessonAISummaryDraftRequest,
    LessonAISummaryDraftResponse,
    MarkTopicTaughtRequest,
    SyllabusChapterResponse,
    SyllabusTopicResponse,
    TeacherLessonCheckSummaryResponse,
    TeacherSyllabusAssignmentListResponse,
    TeacherSyllabusPlanResponse,
    UpdateLearningResourceStatusRequest,
    UpdateTopicNotesRequest,
)
from app.services.syllabus import (
    create_chapter_resource,
    create_syllabus_chapter,
    create_syllabus_topic,
    draft_topic_ai_summary,
    get_teacher_section_syllabus,
    get_topic_lesson_checks_for_teacher,
    list_chapter_resources_for_teacher,
    list_teacher_syllabus_assignments,
    mark_topic_taught,
    update_learning_resource_status,
    update_topic_notes,
)

router = APIRouter(prefix="/teacher", tags=["Teacher Syllabus & Lessons"])

TeacherUser = Annotated[User, Depends(require_school_roles(UserRole.TEACHER))]


@router.get(
    "/syllabus/assignments",
    status_code=status.HTTP_200_OK,
    response_model=TeacherSyllabusAssignmentListResponse,
)
def list_teacher_syllabus_assignments_endpoint(
    db: DBSession,
    teacher: TeacherUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TeacherSyllabusAssignmentListResponse:
    """List section-subject pairs assigned to the authenticated teacher."""
    return list_teacher_syllabus_assignments(
        db,
        teacher=teacher,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/sections/{section_id}/syllabus",
    status_code=status.HTTP_200_OK,
    response_model=TeacherSyllabusPlanResponse,
)
def get_teacher_section_syllabus_endpoint(
    section_id: uuid.UUID,
    db: DBSession,
    teacher: TeacherUser,
    subject_id: uuid.UUID | None = None,
) -> TeacherSyllabusPlanResponse:
    """Read syllabus chapters, topics, shift deltas, and comprehension counts for a section."""
    return get_teacher_section_syllabus(
        db,
        teacher=teacher,
        section_id=section_id,
        subject_id=subject_id,
    )


@router.post(
    "/sections/{section_id}/syllabus/chapters",
    status_code=status.HTTP_201_CREATED,
    response_model=SyllabusChapterResponse,
)
def teacher_create_syllabus_chapter_endpoint(
    section_id: uuid.UUID,
    payload: CreateSyllabusChapterRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> SyllabusChapterResponse:
    """Create a chapter and optional initial topics in an assigned section and subject."""
    return create_syllabus_chapter(
        db,
        actor=teacher,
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
def teacher_create_syllabus_topic_endpoint(
    chapter_id: uuid.UUID,
    payload: CreateSyllabusTopicRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> SyllabusTopicResponse:
    """Add a lesson topic inside a chapter assigned to the caller teacher."""
    return create_syllabus_topic(
        db,
        actor=teacher,
        chapter_id=chapter_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/topics/{topic_id}/mark-taught",
    status_code=status.HTTP_200_OK,
    response_model=SyllabusTopicResponse,
)
def mark_topic_taught_endpoint(
    topic_id: uuid.UUID,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
    payload: Annotated[MarkTopicTaughtRequest | None, Body()] = None,
) -> SyllabusTopicResponse:
    """Record a lesson topic as taught (<= school local today) and update chapter status."""
    return mark_topic_taught(
        db,
        teacher=teacher,
        topic_id=topic_id,
        payload=payload or MarkTopicTaughtRequest(),
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.patch(
    "/topics/{topic_id}/notes",
    status_code=status.HTTP_200_OK,
    response_model=SyllabusTopicResponse,
)
def update_topic_notes_endpoint(
    topic_id: uuid.UUID,
    payload: UpdateTopicNotesRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> SyllabusTopicResponse:
    """Update teacher lesson summary notes and control student visibility."""
    return update_topic_notes(
        db,
        teacher=teacher,
        topic_id=topic_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/topics/{topic_id}/ai-summary",
    status_code=status.HTTP_200_OK,
    response_model=LessonAISummaryDraftResponse,
)
def draft_topic_ai_summary_endpoint(
    topic_id: uuid.UUID,
    request: Request,
    db: DBSession,
    gateway: AIGatewayDep,
    teacher: TeacherUser,
    payload: Annotated[LessonAISummaryDraftRequest | None, Body()] = None,
) -> LessonAISummaryDraftResponse:
    """Generate a PII-scrubbed editable AI summary draft strictly for teacher review."""
    resolved = payload or LessonAISummaryDraftRequest()
    return draft_topic_ai_summary(
        db,
        teacher=teacher,
        gateway=gateway,
        topic_id=topic_id,
        raw_outline=resolved.raw_outline,
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/chapters/{chapter_id}/resources",
    status_code=status.HTTP_200_OK,
    response_model=LearningResourceListResponse,
)
def list_chapter_resources_endpoint(
    chapter_id: uuid.UUID,
    db: DBSession,
    teacher: TeacherUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> LearningResourceListResponse:
    """List suggested, approved, and skipped resources for an assigned chapter."""
    return list_chapter_resources_for_teacher(
        db,
        teacher=teacher,
        chapter_id=chapter_id,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/chapters/{chapter_id}/resources",
    status_code=status.HTTP_201_CREATED,
    response_model=LearningResourceResponse,
)
def create_chapter_resource_endpoint(
    chapter_id: uuid.UUID,
    payload: CreateLearningResourceRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> LearningResourceResponse:
    """Create a curated chapter resource entry with public HTTPS URL validation."""
    return create_chapter_resource(
        db,
        teacher=teacher,
        chapter_id=chapter_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.patch(
    "/resources/{resource_id}",
    status_code=status.HTTP_200_OK,
    response_model=LearningResourceResponse,
)
def update_learning_resource_status_endpoint(
    resource_id: uuid.UUID,
    payload: UpdateLearningResourceStatusRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> LearningResourceResponse:
    """Approve or skip a chapter learning resource cleanly."""
    return update_learning_resource_status(
        db,
        teacher=teacher,
        resource_id=resource_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/topics/{topic_id}/lesson-checks",
    status_code=status.HTTP_200_OK,
    response_model=TeacherLessonCheckSummaryResponse,
)
def get_topic_lesson_checks_endpoint(
    topic_id: uuid.UUID,
    db: DBSession,
    teacher: TeacherUser,
) -> TeacherLessonCheckSummaryResponse:
    """View aggregated student comprehension pulse counts and tricky notes."""
    return get_topic_lesson_checks_for_teacher(
        db,
        teacher=teacher,
        topic_id=topic_id,
    )
