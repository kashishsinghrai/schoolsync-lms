"""Student portal routes scoped strictly to the authenticated consented student."""

from __future__ import annotations

import uuid
from datetime import date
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
from app.schemas.assessments import (
    QuizAttemptSubmitResponse,
    StudentQuizDetailResponse,
    StudentQuizListResponse,
    StudentResultsResponse,
    StudyHintRequest,
    StudyHintResponse,
    SubmitQuizAttemptRequest,
)
from app.schemas.attendance import StudentSelfAttendanceResponse
from app.schemas.homework_doubts import (
    CreateDoubtRequest,
    ReplyDoubtRequest,
    StudentDoubtListResponse,
    StudentDoubtThreadDetailResponse,
    StudentHomeworkListResponse,
    StudentSubjectsResponse,
    SubmitHomeworkRequest,
    SubmitHomeworkResponse,
)
from app.schemas.syllabus import (
    LessonCheckResponse,
    StudentResourcesFeedResponse,
    UpsertLessonCheckRequest,
)
from app.services.assessments_bank import (
    get_student_quiz_detail,
    list_student_quizzes,
    submit_student_quiz,
)
from app.services.assessments_marks import (
    generate_student_study_hint,
    get_student_results,
)
from app.services.attendance import get_student_self_attendance
from app.services.homework_doubts import (
    create_student_doubt,
    get_student_doubt_detail,
    list_student_doubts,
    list_student_homework,
    list_student_section_subjects,
    post_student_doubt_reply,
    resolve_student_doubt,
    submit_student_homework,
)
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


@router.get(
    "/subjects",
    status_code=status.HTTP_200_OK,
    response_model=StudentSubjectsResponse,
)
def get_student_subjects_endpoint(
    db: DBSession,
    student: StudentUser,
) -> StudentSubjectsResponse:
    """List active subjects assigned to the student's current section."""
    return list_student_section_subjects(db, student=student)


@router.get(
    "/homework",
    status_code=status.HTTP_200_OK,
    response_model=StudentHomeworkListResponse,
)
def list_student_homework_endpoint(
    db: DBSession,
    student: StudentUser,
    subject_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> StudentHomeworkListResponse:
    """Return published and closed homework tasks for the consented student's section."""
    return list_student_homework(
        db,
        student=student,
        subject_id=subject_id,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/homework/{homework_id}/submit",
    status_code=status.HTTP_200_OK,
    response_model=SubmitHomeworkResponse,
)
def submit_student_homework_endpoint(
    homework_id: uuid.UUID,
    payload: SubmitHomeworkRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    storage: AttachmentStorageDep,
    student: StudentUser,
) -> SubmitHomeworkResponse:
    """Submit homework response text and uploaded attachments for the enrolled student."""
    return submit_student_homework(
        db,
        student=student,
        homework_id=homework_id,
        payload=payload,
        storage=storage,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/doubts",
    status_code=status.HTTP_200_OK,
    response_model=StudentDoubtListResponse,
)
def list_student_doubts_endpoint(
    db: DBSession,
    student: StudentUser,
    doubt_status: Annotated[DoubtStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> StudentDoubtListResponse:
    """List only the authenticated student's own doubt threads."""
    return list_student_doubts(
        db,
        student=student,
        status_filter=doubt_status,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/doubts",
    status_code=status.HTTP_201_CREATED,
    response_model=StudentDoubtThreadDetailResponse,
)
def create_student_doubt_endpoint(
    payload: CreateDoubtRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    storage: AttachmentStorageDep,
    student: StudentUser,
) -> StudentDoubtThreadDetailResponse:
    """Create a new human-first doubt thread for a subject taught in the student's section."""
    return create_student_doubt(
        db,
        student=student,
        payload=payload,
        storage=storage,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/doubts/{thread_id}",
    status_code=status.HTTP_200_OK,
    response_model=StudentDoubtThreadDetailResponse,
)
def get_student_doubt_detail_endpoint(
    thread_id: uuid.UUID,
    db: DBSession,
    student: StudentUser,
) -> StudentDoubtThreadDetailResponse:
    """Return one student-owned doubt thread and its verified messages."""
    return get_student_doubt_detail(
        db,
        student=student,
        thread_id=thread_id,
    )


@router.post(
    "/doubts/{thread_id}/reply",
    status_code=status.HTTP_201_CREATED,
    response_model=StudentDoubtThreadDetailResponse,
)
def reply_student_doubt_endpoint(
    thread_id: uuid.UUID,
    payload: ReplyDoubtRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    storage: AttachmentStorageDep,
    student: StudentUser,
) -> StudentDoubtThreadDetailResponse:
    """Append a student follow-up message on their own non-resolved doubt thread."""
    return post_student_doubt_reply(
        db,
        student=student,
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
    response_model=StudentDoubtThreadDetailResponse,
)
def resolve_student_doubt_endpoint(
    thread_id: uuid.UUID,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    student: StudentUser,
) -> StudentDoubtThreadDetailResponse:
    """Allow the owning student to mark a doubt resolved."""
    return resolve_student_doubt(
        db,
        student=student,
        thread_id=thread_id,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/quizzes",
    status_code=status.HTTP_200_OK,
    response_model=StudentQuizListResponse,
)
def list_student_quizzes_endpoint(
    db: DBSession,
    student: StudentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> StudentQuizListResponse:
    """List PUBLISHED quizzes for the consented student's active section without keys."""
    return list_student_quizzes(db, student=student, limit=limit, offset=offset)


@router.get(
    "/quizzes/{quiz_id}",
    status_code=status.HTTP_200_OK,
    response_model=StudentQuizDetailResponse,
)
def get_student_quiz_detail_endpoint(
    quiz_id: uuid.UUID,
    db: DBSession,
    student: StudentUser,
) -> StudentQuizDetailResponse:
    """Return student quiz questions while omitting answer keys prior to submission."""
    return get_student_quiz_detail(db, student=student, quiz_id=quiz_id)


@router.post(
    "/quizzes/{quiz_id}/submit",
    status_code=status.HTTP_200_OK,
    response_model=QuizAttemptSubmitResponse,
)
def submit_student_quiz_endpoint(
    quiz_id: uuid.UUID,
    payload: SubmitQuizAttemptRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    student: StudentUser,
) -> QuizAttemptSubmitResponse:
    """Auto-score and submit the consented student's quiz attempt idempotently."""
    return submit_student_quiz(
        db,
        student=student,
        quiz_id=quiz_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/results",
    status_code=status.HTTP_200_OK,
    response_model=StudentResultsResponse,
)
def get_student_results_endpoint(
    db: DBSession,
    student: StudentUser,
) -> StudentResultsResponse:
    """Return PUBLISHED/LOCKED self marks and Next Focus approved resources."""
    return get_student_results(db, student=student)


@router.post(
    "/study-mode/hint",
    status_code=status.HTTP_200_OK,
    response_model=StudyHintResponse,
)
def generate_student_study_hint_endpoint(
    payload: StudyHintRequest,
    request: Request,
    db: DBSession,
    ai_gateway: AIGatewayDep,
    student: StudentUser,
) -> StudyHintResponse:
    """Return a Socratic Study Mode hint when school flag and parent consent allow."""
    return generate_student_study_hint(
        db,
        student=student,
        ai_gateway=ai_gateway,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )
