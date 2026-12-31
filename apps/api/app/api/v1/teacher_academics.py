"""Teacher endpoints for question bank, quizzes, question papers, and marks entry."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.api.deps import AIGatewayDep, AppSettings, DBSession, require_school_roles
from app.core.network import extract_client_ip
from app.models.enums import PaperApprovalStatus, QuestionDifficulty, UserRole
from app.models.user import User
from app.schemas.assessments import (
    AssessmentListResponse,
    AssessmentMarksResponse,
    AssessmentSummaryResponse,
    CreateAssessmentRequest,
    CreateQuestionBankRequest,
    CreateQuestionPaperRequest,
    CreateQuizRequest,
    DraftAIQuestionPaperRequest,
    GenerateAIQuizRequest,
    QuestionBankItemResponse,
    QuestionBankListResponse,
    QuestionPaperListResponse,
    QuestionPaperResponse,
    QuizListResponse,
    QuizStaffResponse,
    ReorderQuestionPaperRequest,
    ReportCardNoteItem,
    SaveMarksRequest,
    UpdateQuestionBankRequest,
    UpsertReportCardNoteRequest,
)
from app.schemas.trust_ops import SchoolTrustScorecardResponse
from app.services.assessments_bank import (
    create_question_bank_item,
    create_question_paper,
    create_quiz,
    draft_ai_question_paper,
    generate_ai_quiz_draft,
    get_question_paper,
    list_question_bank,
    list_question_papers,
    list_staff_quizzes,
    publish_quiz,
    shuffle_question_paper,
    submit_question_paper,
    update_question_bank_item,
)
from app.services.assessments_marks import (
    create_assessment,
    get_assessment_marks,
    list_assessments,
    publish_assessment,
    save_assessment_marks,
    upsert_report_card_note,
)
from app.services.concerns_sla_ops import get_school_trust_scorecard

router = APIRouter(prefix="/teacher", tags=["Teacher Assessments & Question Bank"])

TeacherUser = Annotated[User, Depends(require_school_roles(UserRole.TEACHER))]


@router.get(
    "/question-bank",
    status_code=status.HTTP_200_OK,
    response_model=QuestionBankListResponse,
)
def list_teacher_question_bank_endpoint(
    db: DBSession,
    teacher: TeacherUser,
    class_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    difficulty: QuestionDifficulty | None = None,
    human_verified: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> QuestionBankListResponse:
    """List question bank items for classes and subjects taught by the caller."""
    return list_question_bank(
        db,
        actor=teacher,
        class_id=class_id,
        subject_id=subject_id,
        difficulty=difficulty,
        human_verified=human_verified,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/question-bank",
    status_code=status.HTTP_201_CREATED,
    response_model=QuestionBankItemResponse,
)
def create_teacher_question_bank_endpoint(
    payload: CreateQuestionBankRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> QuestionBankItemResponse:
    """Create a manually verified question bank item for an assigned class subject."""
    return create_question_bank_item(
        db,
        actor=teacher,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.patch(
    "/question-bank/{item_id}",
    status_code=status.HTTP_200_OK,
    response_model=QuestionBankItemResponse,
)
def update_teacher_question_bank_endpoint(
    item_id: uuid.UUID,
    payload: UpdateQuestionBankRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> QuestionBankItemResponse:
    """Edit or mark an AI-drafted question as human-verified."""
    return update_question_bank_item(
        db,
        actor=teacher,
        item_id=item_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/quizzes",
    status_code=status.HTTP_200_OK,
    response_model=QuizListResponse,
)
def list_teacher_quizzes_endpoint(
    db: DBSession,
    teacher: TeacherUser,
    section_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> QuizListResponse:
    """List quizzes for the teacher's assigned sections."""
    return list_staff_quizzes(
        db,
        actor=teacher,
        section_id=section_id,
        subject_id=subject_id,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/quizzes",
    status_code=status.HTTP_201_CREATED,
    response_model=QuizStaffResponse,
)
def create_teacher_quiz_endpoint(
    payload: CreateQuizRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> QuizStaffResponse:
    """Assemble a DRAFT quiz from question bank items."""
    return create_quiz(
        db,
        actor=teacher,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/quizzes/ai-generate",
    status_code=status.HTTP_201_CREATED,
    response_model=QuizStaffResponse,
)
def generate_teacher_ai_quiz_endpoint(
    payload: GenerateAIQuizRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    ai_gateway: AIGatewayDep,
    teacher: TeacherUser,
) -> QuizStaffResponse:
    """Generate unverified draft quiz questions via AI Gateway."""
    return generate_ai_quiz_draft(
        db,
        actor=teacher,
        ai_gateway=ai_gateway,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/quizzes/{quiz_id}/publish",
    status_code=status.HTTP_200_OK,
    response_model=QuizStaffResponse,
)
def publish_teacher_quiz_endpoint(
    quiz_id: uuid.UUID,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> QuizStaffResponse:
    """Publish a quiz after verifying every linked question."""
    return publish_quiz(
        db,
        actor=teacher,
        quiz_id=quiz_id,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/question-papers",
    status_code=status.HTTP_200_OK,
    response_model=QuestionPaperListResponse,
)
def list_teacher_question_papers_endpoint(
    db: DBSession,
    teacher: TeacherUser,
    section_id: uuid.UUID | None = None,
    paper_status: Annotated[PaperApprovalStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> QuestionPaperListResponse:
    """List question papers for the teacher's assigned sections."""
    return list_question_papers(
        db,
        actor=teacher,
        section_id=section_id,
        status_filter=paper_status,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/question-papers",
    status_code=status.HTTP_201_CREATED,
    response_model=QuestionPaperResponse,
)
def create_teacher_question_paper_endpoint(
    payload: CreateQuestionPaperRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> QuestionPaperResponse:
    """Create a DRAFT question paper manually from question bank items."""
    return create_question_paper(
        db,
        actor=teacher,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/question-papers/{paper_id}",
    status_code=status.HTTP_200_OK,
    response_model=QuestionPaperResponse,
)
def get_teacher_question_paper_endpoint(
    paper_id: uuid.UUID,
    db: DBSession,
    teacher: TeacherUser,
) -> QuestionPaperResponse:
    """Return one question paper if teacher is assigned to its section/subject."""
    return get_question_paper(db, actor=teacher, paper_id=paper_id)


@router.post(
    "/question-papers/ai-draft",
    status_code=status.HTTP_201_CREATED,
    response_model=QuestionPaperResponse,
)
def draft_teacher_ai_question_paper_endpoint(
    payload: DraftAIQuestionPaperRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    ai_gateway: AIGatewayDep,
    teacher: TeacherUser,
) -> QuestionPaperResponse:
    """Assemble a DRAFT difficulty-weighted question paper using AI Gateway."""
    return draft_ai_question_paper(
        db,
        actor=teacher,
        ai_gateway=ai_gateway,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/question-papers/{paper_id}/shuffle",
    status_code=status.HTTP_200_OK,
    response_model=QuestionPaperResponse,
)
def shuffle_teacher_question_paper_endpoint(
    paper_id: uuid.UUID,
    payload: ReorderQuestionPaperRequest,
    db: DBSession,
    teacher: TeacherUser,
) -> QuestionPaperResponse:
    """Reorder items inside a DRAFT question paper."""
    return shuffle_question_paper(
        db,
        actor=teacher,
        paper_id=paper_id,
        payload=payload,
    )


@router.post(
    "/question-papers/{paper_id}/submit",
    status_code=status.HTTP_200_OK,
    response_model=QuestionPaperResponse,
)
def submit_teacher_question_paper_endpoint(
    paper_id: uuid.UUID,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> QuestionPaperResponse:
    """Submit a fully human-verified question paper for School Admin review."""
    return submit_question_paper(
        db,
        actor=teacher,
        paper_id=paper_id,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/assessments",
    status_code=status.HTTP_200_OK,
    response_model=AssessmentListResponse,
)
def list_teacher_assessments_endpoint(
    db: DBSession,
    teacher: TeacherUser,
    section_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    term_label: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AssessmentListResponse:
    """List assessments for the teacher's assigned sections."""
    return list_assessments(
        db,
        actor=teacher,
        section_id=section_id,
        subject_id=subject_id,
        term_label=term_label,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/assessments",
    status_code=status.HTTP_201_CREATED,
    response_model=AssessmentSummaryResponse,
)
def create_teacher_assessment_endpoint(
    payload: CreateAssessmentRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> AssessmentSummaryResponse:
    """Create a DRAFT assessment for an assigned section and subject."""
    return create_assessment(
        db,
        actor=teacher,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/assessments/{assessment_id}/marks",
    status_code=status.HTTP_200_OK,
    response_model=AssessmentMarksResponse,
)
def get_teacher_assessment_marks_endpoint(
    assessment_id: uuid.UUID,
    db: DBSession,
    teacher: TeacherUser,
) -> AssessmentMarksResponse:
    """Return assessment roster and current marks without student contact PII."""
    return get_assessment_marks(db, actor=teacher, assessment_id=assessment_id)


@router.put(
    "/assessments/{assessment_id}/marks",
    status_code=status.HTTP_200_OK,
    response_model=AssessmentMarksResponse,
)
def save_teacher_assessment_marks_endpoint(
    assessment_id: uuid.UUID,
    payload: SaveMarksRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> AssessmentMarksResponse:
    """Save DRAFT marks for an assigned section using optimistic locking."""
    return save_assessment_marks(
        db,
        actor=teacher,
        assessment_id=assessment_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/assessments/{assessment_id}/publish",
    status_code=status.HTTP_200_OK,
    response_model=AssessmentSummaryResponse,
)
def publish_teacher_assessment_endpoint(
    assessment_id: uuid.UUID,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> AssessmentSummaryResponse:
    """Publish assessment results to enrolled students and linked parents."""
    return publish_assessment(
        db,
        actor=teacher,
        assessment_id=assessment_id,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.put(
    "/report-card-notes",
    status_code=status.HTTP_200_OK,
    response_model=ReportCardNoteItem,
)
def upsert_teacher_report_card_note_endpoint(
    payload: UpsertReportCardNoteRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    teacher: TeacherUser,
) -> ReportCardNoteItem:
    """Save teacher home-activity guidance on a student's term report card."""
    return upsert_report_card_note(
        db,
        actor=teacher,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/trust-slas",
    status_code=status.HTTP_200_OK,
    response_model=SchoolTrustScorecardResponse,
)
def get_teacher_trust_slas_endpoint(
    db: DBSession,
    teacher: TeacherUser,
    academic_year_id: uuid.UUID | None = None,
) -> SchoolTrustScorecardResponse:
    """Return SLA compliance metrics scoped to the calling teacher's assigned sections."""
    return get_school_trust_scorecard(
        db,
        actor=teacher,
        academic_year_id=academic_year_id,
    )
