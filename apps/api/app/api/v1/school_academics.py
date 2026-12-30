"""School Admin endpoints for study hints opt-in, question bank, quizzes, papers, and marks."""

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
    CreateQuizRequest,
    GenerateAIQuizRequest,
    OverrideMarksRequest,
    QuestionBankItemResponse,
    QuestionBankListResponse,
    QuestionPaperListResponse,
    QuestionPaperResponse,
    QuizListResponse,
    QuizStaffResponse,
    ReportCardNoteItem,
    ReviewQuestionPaperRequest,
    SaveMarksRequest,
    StudyHintsSettingResponse,
    TermLockRequest,
    TermLockResponse,
    UpdateQuestionBankRequest,
    UpdateStudyHintsSettingRequest,
    UpsertReportCardNoteRequest,
)
from app.services.assessments_bank import (
    create_question_bank_item,
    create_quiz,
    generate_ai_quiz_draft,
    get_question_paper,
    get_study_hints_setting,
    list_question_bank,
    list_question_papers,
    list_staff_quizzes,
    publish_quiz,
    review_question_paper,
    update_question_bank_item,
    update_study_hints_setting,
)
from app.services.assessments_marks import (
    create_assessment,
    get_assessment_marks,
    list_assessments,
    lock_assessment,
    lock_term_report_cards,
    override_assessment_marks,
    publish_assessment,
    save_assessment_marks,
    upsert_report_card_note,
)

router = APIRouter(prefix="/school", tags=["School Assessments & Question Bank"])

SchoolAdminUser = Annotated[User, Depends(require_school_roles(UserRole.SCHOOL_ADMIN))]


@router.get(
    "/settings/study-hints",
    status_code=status.HTTP_200_OK,
    response_model=StudyHintsSettingResponse,
)
def get_study_hints_setting_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
) -> StudyHintsSettingResponse:
    """Return whether Student Study Mode AI hints are enabled for the school."""
    return get_study_hints_setting(db, school_admin=school_admin)


@router.put(
    "/settings/study-hints",
    status_code=status.HTTP_200_OK,
    response_model=StudyHintsSettingResponse,
)
def update_study_hints_setting_endpoint(
    payload: UpdateStudyHintsSettingRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> StudyHintsSettingResponse:
    """Enable or disable Study Mode AI hints for the school."""
    return update_study_hints_setting(
        db,
        school_admin=school_admin,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/question-bank",
    status_code=status.HTTP_200_OK,
    response_model=QuestionBankListResponse,
)
def list_school_question_bank_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    class_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    difficulty: QuestionDifficulty | None = None,
    human_verified: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> QuestionBankListResponse:
    """List school question bank entries across classes and subjects."""
    return list_question_bank(
        db,
        actor=school_admin,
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
def create_school_question_bank_endpoint(
    payload: CreateQuestionBankRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> QuestionBankItemResponse:
    """Create a manually verified question bank item for the school."""
    return create_question_bank_item(
        db,
        actor=school_admin,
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
def update_school_question_bank_endpoint(
    item_id: uuid.UUID,
    payload: UpdateQuestionBankRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> QuestionBankItemResponse:
    """Edit or human-verify a school question bank item."""
    return update_question_bank_item(
        db,
        actor=school_admin,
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
def list_school_quizzes_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    section_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> QuizListResponse:
    """List paginated school quizzes."""
    return list_staff_quizzes(
        db,
        actor=school_admin,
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
def create_school_quiz_endpoint(
    payload: CreateQuizRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> QuizStaffResponse:
    """Assemble a DRAFT quiz from existing question bank items."""
    return create_quiz(
        db,
        actor=school_admin,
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
def generate_school_ai_quiz_endpoint(
    payload: GenerateAIQuizRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    ai_gateway: AIGatewayDep,
    school_admin: SchoolAdminUser,
) -> QuizStaffResponse:
    """Generate an unverified DRAFT quiz via the pluggable AI Gateway."""
    return generate_ai_quiz_draft(
        db,
        actor=school_admin,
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
def publish_school_quiz_endpoint(
    quiz_id: uuid.UUID,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> QuizStaffResponse:
    """Publish a quiz once all questions are human-verified."""
    return publish_quiz(
        db,
        actor=school_admin,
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
def list_school_question_papers_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    section_id: uuid.UUID | None = None,
    paper_status: Annotated[PaperApprovalStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> QuestionPaperListResponse:
    """List submitted and reviewed school question papers."""
    return list_question_papers(
        db,
        actor=school_admin,
        section_id=section_id,
        status_filter=paper_status,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/question-papers/{paper_id}",
    status_code=status.HTTP_200_OK,
    response_model=QuestionPaperResponse,
)
def get_school_question_paper_endpoint(
    paper_id: uuid.UUID,
    db: DBSession,
    school_admin: SchoolAdminUser,
) -> QuestionPaperResponse:
    """Inspect a single school question paper."""
    return get_question_paper(db, actor=school_admin, paper_id=paper_id)


@router.post(
    "/question-papers/{paper_id}/review",
    status_code=status.HTTP_200_OK,
    response_model=QuestionPaperResponse,
)
def review_school_question_paper_endpoint(
    paper_id: uuid.UUID,
    payload: ReviewQuestionPaperRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> QuestionPaperResponse:
    """Approve, return to draft, or archive a submitted question paper."""
    return review_question_paper(
        db,
        school_admin=school_admin,
        paper_id=paper_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/assessments",
    status_code=status.HTTP_200_OK,
    response_model=AssessmentListResponse,
)
def list_school_assessments_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    section_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    term_label: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AssessmentListResponse:
    """List school assessments and marks entry progress."""
    return list_assessments(
        db,
        actor=school_admin,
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
def create_school_assessment_endpoint(
    payload: CreateAssessmentRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> AssessmentSummaryResponse:
    """Create a DRAFT graded assessment for a section and subject."""
    return create_assessment(
        db,
        actor=school_admin,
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
def get_school_assessment_marks_endpoint(
    assessment_id: uuid.UUID,
    db: DBSession,
    school_admin: SchoolAdminUser,
) -> AssessmentMarksResponse:
    """Inspect assessment details and per-student marks roster."""
    return get_assessment_marks(db, actor=school_admin, assessment_id=assessment_id)


@router.put(
    "/assessments/{assessment_id}/marks",
    status_code=status.HTTP_200_OK,
    response_model=AssessmentMarksResponse,
)
def save_school_assessment_marks_endpoint(
    assessment_id: uuid.UUID,
    payload: SaveMarksRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> AssessmentMarksResponse:
    """Save DRAFT marks with optimistic version check."""
    return save_assessment_marks(
        db,
        actor=school_admin,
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
def publish_school_assessment_endpoint(
    assessment_id: uuid.UUID,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> AssessmentSummaryResponse:
    """Publish assessment results to students and linked parents."""
    return publish_assessment(
        db,
        actor=school_admin,
        assessment_id=assessment_id,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/assessments/{assessment_id}/lock",
    status_code=status.HTTP_200_OK,
    response_model=AssessmentSummaryResponse,
)
def lock_school_assessment_endpoint(
    assessment_id: uuid.UUID,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> AssessmentSummaryResponse:
    """Lock a PUBLISHED assessment for report card finalization."""
    return lock_assessment(
        db,
        school_admin=school_admin,
        assessment_id=assessment_id,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/assessments/{assessment_id}/override-marks",
    status_code=status.HTTP_200_OK,
    response_model=AssessmentMarksResponse,
)
def override_school_assessment_marks_endpoint(
    assessment_id: uuid.UUID,
    payload: OverrideMarksRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> AssessmentMarksResponse:
    """Override published or locked marks with mandatory reason and version check."""
    return override_assessment_marks(
        db,
        school_admin=school_admin,
        assessment_id=assessment_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/report-cards/term-lock",
    status_code=status.HTTP_200_OK,
    response_model=TermLockResponse,
)
def lock_term_report_cards_endpoint(
    payload: TermLockRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> TermLockResponse:
    """Lock all published assessments for a section and term."""
    return lock_term_report_cards(
        db,
        school_admin=school_admin,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.put(
    "/report-card-notes",
    status_code=status.HTTP_200_OK,
    response_model=ReportCardNoteItem,
)
def upsert_school_report_card_note_endpoint(
    payload: UpsertReportCardNoteRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> ReportCardNoteItem:
    """Create or update home-support guidance on a student term report card."""
    return upsert_report_card_note(
        db,
        actor=school_admin,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )
