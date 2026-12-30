"""Teacher routes for homework assignments, submission grading, reminders, and doubts."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.api.deps import (
    AIGatewayDep,
    AppSettings,
    AttachmentStorageDep,
    DBSession,
    require_school_roles,
)
from app.core.network import extract_client_ip
from app.models.enums import DoubtStatus, UserRole
from app.models.user import User
from app.schemas.homework_doubts import (
    CreateHomeworkRequest,
    GradeHomeworkSubmissionRequest,
    HomeworkAssignmentItem,
    HomeworkListResponse,
    HomeworkReminderResponse,
    ReplyDoubtRequest,
    TeacherDoubtAIDraftResponse,
    TeacherDoubtListResponse,
    TeacherDoubtThreadItem,
    TeacherHomeworkSubmissionRosterItem,
    TeacherHomeworkSubmissionsResponse,
    UpdateHomeworkRequest,
)
from app.services.homework_doubts import (
    create_homework,
    generate_teacher_doubt_ai_draft,
    grade_homework_submission,
    list_homework_submissions,
    list_teacher_doubts,
    list_teacher_homework,
    reply_teacher_doubt,
    resolve_teacher_doubt,
    send_homework_reminder,
    update_homework,
)

router = APIRouter(prefix="/teacher", tags=["Teacher Homework & Doubts"])

TeacherUser = Annotated[User, Depends(require_school_roles(UserRole.TEACHER))]


@router.get(
    "/sections/{section_id}/homework",
    status_code=status.HTTP_200_OK,
    response_model=HomeworkListResponse,
)
def list_teacher_homework_endpoint(
    section_id: uuid.UUID,
    db: DBSession,
    teacher: TeacherUser,
    subject_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> HomeworkListResponse:
    """List homework assignments scoped to a section and optional subject for the teacher."""
    return list_teacher_homework(
        db,
        teacher=teacher,
        section_id=section_id,
        subject_id=subject_id,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/sections/{section_id}/homework",
    status_code=status.HTTP_201_CREATED,
    response_model=HomeworkAssignmentItem,
)
def create_teacher_homework_endpoint(
    section_id: uuid.UUID,
    payload: CreateHomeworkRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    storage: AttachmentStorageDep,
    teacher: TeacherUser,
) -> HomeworkAssignmentItem:
    """Create a homework assignment inside an assigned section and subject."""
    return create_homework(
        db,
        actor=teacher,
        section_id=section_id,
        payload=payload,
        storage=storage,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.patch(
    "/homework/{homework_id}",
    status_code=status.HTTP_200_OK,
    response_model=HomeworkAssignmentItem,
)
def update_teacher_homework_endpoint(
    homework_id: uuid.UUID,
    payload: UpdateHomeworkRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    storage: AttachmentStorageDep,
    teacher: TeacherUser,
) -> HomeworkAssignmentItem:
    """Update an existing homework assignment's due date, instructions, or status."""
    return update_homework(
        db,
        actor=teacher,
        homework_id=homework_id,
        payload=payload,
        storage=storage,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/homework/{homework_id}/submissions",
    status_code=status.HTTP_200_OK,
    response_model=TeacherHomeworkSubmissionsResponse,
)
def list_homework_submissions_endpoint(
    homework_id: uuid.UUID,
    db: DBSession,
    teacher: TeacherUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TeacherHomeworkSubmissionsResponse:
    """List paginated student submissions and pending roster entries for an assignment."""
    return list_homework_submissions(
        db,
        actor=teacher,
        homework_id=homework_id,
        limit=limit,
        offset=offset,
    )


@router.patch(
    "/homework-submissions/{submission_id}/grade",
    status_code=status.HTTP_200_OK,
    response_model=TeacherHomeworkSubmissionRosterItem,
)
def grade_homework_submission_endpoint(
    submission_id: uuid.UUID,
    payload: GradeHomeworkSubmissionRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> TeacherHomeworkSubmissionRosterItem:
    """Grade a student homework submission or request a redo."""
    return grade_homework_submission(
        db,
        actor=teacher,
        submission_id=submission_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/homework/{homework_id}/remind/{student_id}",
    status_code=status.HTTP_200_OK,
    response_model=HomeworkReminderResponse,
)
def send_homework_reminder_endpoint(
    homework_id: uuid.UUID,
    student_id: uuid.UUID,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> HomeworkReminderResponse:
    """Record an audited gentle reminder for an enrolled student on this assignment."""
    return send_homework_reminder(
        db,
        actor=teacher,
        homework_id=homework_id,
        student_id=student_id,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/doubts",
    status_code=status.HTTP_200_OK,
    response_model=TeacherDoubtListResponse,
)
def list_teacher_doubts_endpoint(
    db: DBSession,
    teacher: TeacherUser,
    doubt_status: Annotated[DoubtStatus | None, Query(alias="status")] = None,
    section_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TeacherDoubtListResponse:
    """List student doubt threads assigned to sections or subjects taught by the caller."""
    return list_teacher_doubts(
        db,
        teacher=teacher,
        status_filter=doubt_status,
        section_id=section_id,
        subject_id=subject_id,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/doubts/{thread_id}/ai-draft",
    status_code=status.HTTP_200_OK,
    response_model=TeacherDoubtAIDraftResponse,
)
def generate_teacher_doubt_ai_draft_endpoint(
    thread_id: uuid.UUID,
    request: Request,
    db: DBSession,
    gateway: AIGatewayDep,
    teacher: TeacherUser,
) -> TeacherDoubtAIDraftResponse:
    """Generate a PII-scrubbed AI reply draft kept strictly for teacher review."""
    return generate_teacher_doubt_ai_draft(
        db,
        teacher=teacher,
        gateway=gateway,
        thread_id=thread_id,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/doubts/{thread_id}/reply",
    status_code=status.HTTP_201_CREATED,
    response_model=TeacherDoubtThreadItem,
)
def reply_teacher_doubt_endpoint(
    thread_id: uuid.UUID,
    payload: ReplyDoubtRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    storage: AttachmentStorageDep,
    teacher: TeacherUser,
) -> TeacherDoubtThreadItem:
    """Publish a human-verified teacher reply into an append-only doubt thread."""
    return reply_teacher_doubt(
        db,
        teacher=teacher,
        thread_id=thread_id,
        payload=payload,
        storage=storage,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/doubts/{thread_id}/resolve",
    status_code=status.HTTP_200_OK,
    response_model=TeacherDoubtThreadItem,
)
def resolve_teacher_doubt_endpoint(
    thread_id: uuid.UUID,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> TeacherDoubtThreadItem:
    """Mark a student doubt thread RESOLVED after verification."""
    return resolve_teacher_doubt(
        db,
        teacher=teacher,
        thread_id=thread_id,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )
