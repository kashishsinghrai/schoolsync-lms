"""Pydantic request and response contracts for Phase 6C quizzes, papers, marks, and study mode."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import (
    AssessmentType,
    PaperApprovalStatus,
    PublishStatus,
    QuestionDifficulty,
    QuestionType,
    QuizAttemptStatus,
    QuizType,
)


class StudyHintsSettingResponse(BaseModel):
    """Per-school opt-in status for Student Study Mode AI hints."""

    ai_study_hints_enabled: bool


class UpdateStudyHintsSettingRequest(BaseModel):
    """Toggle enabling or disabling Student Study Mode AI hints for a school."""

    model_config = ConfigDict(extra="forbid")

    ai_study_hints_enabled: bool


class QuestionOptionSchema(BaseModel):
    """Single answer option entry stored on MCQ bank items."""

    model_config = ConfigDict(extra="forbid")

    key: str = Field(min_length=1, max_length=16)
    text: str = Field(min_length=1, max_length=500)


class CreateQuestionBankRequest(BaseModel):
    """Create a manually authored question bank entry (`human_verified=True`)."""

    model_config = ConfigDict(extra="forbid")

    class_id: uuid.UUID
    subject_id: uuid.UUID
    chapter_id: uuid.UUID | None = None
    question_type: QuestionType
    difficulty: QuestionDifficulty
    marks: int = Field(ge=1, le=50)
    prompt_text: str = Field(min_length=3, max_length=2500)
    options: list[QuestionOptionSchema] = Field(default_factory=list, max_length=6)
    correct_key: str | None = Field(default=None, max_length=256)
    explanation_text: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _validate_format(self) -> CreateQuestionBankRequest:
        self.prompt_text = self.prompt_text.strip()
        if len(self.prompt_text) < 3:
            raise ValueError("prompt_text must contain at least 3 characters.")
        if self.explanation_text is not None:
            self.explanation_text = self.explanation_text.strip() or None
        if self.correct_key is not None:
            self.correct_key = self.correct_key.strip() or None
        if self.question_type == QuestionType.MCQ:
            if len(self.options) < 2:
                raise ValueError("MCQ questions must provide at least 2 options.")
            keys = {opt.key.strip().upper() for opt in self.options}
            if not self.correct_key or self.correct_key.upper() not in keys:
                raise ValueError("MCQ correct_key must match one of the supplied options.")
        return self


class UpdateQuestionBankRequest(BaseModel):
    """Edit an existing or AI-drafted question and mark it human-verified."""

    model_config = ConfigDict(extra="forbid")

    difficulty: QuestionDifficulty | None = None
    marks: int | None = Field(default=None, ge=1, le=50)
    prompt_text: str | None = Field(default=None, min_length=3, max_length=2500)
    options: list[QuestionOptionSchema] | None = Field(default=None, max_length=6)
    correct_key: str | None = Field(default=None, max_length=256)
    explanation_text: str | None = Field(default=None, max_length=2000)
    mark_verified: bool = True


class QuestionBankItemResponse(BaseModel):
    """Staff-facing question bank record including canonical answer key and verification status."""

    id: uuid.UUID
    class_id: uuid.UUID
    class_name: str
    subject_id: uuid.UUID
    subject_name: str
    chapter_id: uuid.UUID | None
    chapter_title: str | None
    question_type: QuestionType
    difficulty: QuestionDifficulty
    marks: int
    prompt_text: str
    options: list[QuestionOptionSchema]
    correct_key: str | None
    explanation_text: str | None
    ai_generated: bool
    human_verified: bool
    created_at: datetime


class QuestionBankListResponse(BaseModel):
    """Paginated staff question bank listing."""

    items: list[QuestionBankItemResponse]
    total: int
    limit: int
    offset: int


class CreateQuizRequest(BaseModel):
    """Assemble a quiz from selected question bank items."""

    model_config = ConfigDict(extra="forbid")

    section_id: uuid.UUID
    subject_id: uuid.UUID
    topic_id: uuid.UUID | None = None
    title: str = Field(min_length=2, max_length=160)
    quiz_type: QuizType = QuizType.DAILY_QUIZ
    quiz_date: date
    question_ids: list[uuid.UUID] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def _clean_title(self) -> CreateQuizRequest:
        self.title = self.title.strip()
        if len(self.title) < 2:
            raise ValueError("title must contain at least 2 characters.")
        return self


class GenerateAIQuizRequest(BaseModel):
    """Request AI-generated unverified draft questions for a section/subject/chapter."""

    model_config = ConfigDict(extra="forbid")

    section_id: uuid.UUID
    subject_id: uuid.UUID
    chapter_id: uuid.UUID | None = None
    topic_id: uuid.UUID | None = None
    title: str = Field(min_length=2, max_length=160)
    quiz_type: QuizType = QuizType.DAILY_QUIZ
    quiz_date: date
    question_count: int = Field(default=5, ge=1, le=20)
    easy_count: int = Field(default=2, ge=0, le=20)
    medium_count: int = Field(default=2, ge=0, le=20)
    hard_count: int = Field(default=1, ge=0, le=20)
    question_types: list[Literal["MCQ", "SHORT_ANSWER", "FILL_BLANK"]] = Field(
        default_factory=lambda: ["MCQ"],
        min_length=1,
        max_length=3,
    )

    @model_validator(mode="after")
    def _clean_title(self) -> GenerateAIQuizRequest:
        self.title = self.title.strip()
        if len(self.title) < 2:
            raise ValueError("title must contain at least 2 characters.")
        return self


class QuizQuestionStaffItem(BaseModel):
    """Staff-facing quiz item showing verification status and canonical answer."""

    question_id: uuid.UUID
    sequence_no: int
    marks: int
    question_type: QuestionType
    difficulty: QuestionDifficulty
    prompt_text: str
    options: list[QuestionOptionSchema]
    correct_key: str | None
    explanation_text: str | None
    ai_generated: bool
    human_verified: bool


class QuizStaffResponse(BaseModel):
    """Full quiz overview for teachers and school administrators."""

    id: uuid.UUID
    section_id: uuid.UUID
    class_name: str
    section_name: str
    subject_id: uuid.UUID
    subject_name: str
    topic_id: uuid.UUID | None
    title: str
    quiz_type: QuizType
    quiz_date: date
    status: PublishStatus
    published_at: datetime | None
    total_marks: int
    unverified_count: int
    questions: list[QuizQuestionStaffItem]


class QuizListResponse(BaseModel):
    """Paginated listing of section quizzes for staff."""

    items: list[QuizStaffResponse]
    total: int
    limit: int
    offset: int


class StudentQuizListItem(BaseModel):
    """Student-facing published quiz summary without answer keys."""

    id: uuid.UUID
    section_id: uuid.UUID
    subject_id: uuid.UUID
    subject_name: str
    title: str
    quiz_type: QuizType
    quiz_date: date
    question_count: int
    total_marks: int
    attempt_status: QuizAttemptStatus | None
    auto_score: Decimal | None
    max_score: Decimal | None
    submitted_at: datetime | None


class StudentQuizListResponse(BaseModel):
    """Paginated list of published quizzes for the student's active section."""

    items: list[StudentQuizListItem]
    total: int
    limit: int
    offset: int


class StudentQuizQuestionView(BaseModel):
    """Question payload delivered to students prior to submission (no answer keys!)."""

    question_id: uuid.UUID
    sequence_no: int
    question_type: QuestionType
    difficulty: QuestionDifficulty
    marks: int
    prompt_text: str
    options: list[QuestionOptionSchema]


class QuizAttemptQuestionResult(BaseModel):
    """Per-question feedback revealed ONLY after quiz attempt submission."""

    question_id: uuid.UUID
    sequence_no: int
    submitted_answer: str | None
    correct_key: str | None
    is_correct: bool | None
    awarded_marks: Decimal
    max_marks: int
    explanation_text: str | None


class QuizAttemptSubmitResponse(BaseModel):
    """Scored quiz attempt returned upon or after final submission."""

    attempt_id: uuid.UUID
    quiz_id: uuid.UUID
    status: QuizAttemptStatus
    auto_score: Decimal
    max_score: Decimal
    percentage: int
    submitted_at: datetime
    results: list[QuizAttemptQuestionResult]


class StudentQuizDetailResponse(BaseModel):
    """Student quiz detail omitting answer keys until attempt.status == SUBMITTED."""

    id: uuid.UUID
    subject_id: uuid.UUID
    subject_name: str
    title: str
    quiz_type: QuizType
    quiz_date: date
    total_marks: int
    questions: list[StudentQuizQuestionView]
    attempt: QuizAttemptSubmitResponse | None


class SubmitQuizAttemptRequest(BaseModel):
    """Student quiz answers keyed by question_id UUID string."""

    model_config = ConfigDict(extra="forbid")

    answers: dict[str, str] = Field(default_factory=dict)
    client_request_id: str | None = Field(default=None, min_length=4, max_length=64)


class QuestionPaperItemInput(BaseModel):
    """Explicit question ordering and mark allocation in a manual question paper."""

    model_config = ConfigDict(extra="forbid")

    question_id: uuid.UUID
    marks: int = Field(ge=1, le=50)
    section_label: str | None = Field(default=None, max_length=32)


class CreateQuestionPaperRequest(BaseModel):
    """Create a teacher question paper blueprint with explicit items."""

    model_config = ConfigDict(extra="forbid")

    section_id: uuid.UUID
    subject_id: uuid.UUID
    title: str = Field(min_length=2, max_length=160)
    easy_marks: int = Field(ge=0, le=500)
    medium_marks: int = Field(ge=0, le=500)
    hard_marks: int = Field(ge=0, le=500)
    items: list[QuestionPaperItemInput] = Field(min_length=1, max_length=100)


class DraftAIQuestionPaperRequest(BaseModel):
    """Generate a difficulty-balanced AI-assisted question paper draft."""

    model_config = ConfigDict(extra="forbid")

    section_id: uuid.UUID
    subject_id: uuid.UUID
    title: str = Field(min_length=2, max_length=160)
    chapter_ids: list[uuid.UUID] = Field(default_factory=list, max_length=20)
    easy_marks: int = Field(ge=0, le=500)
    medium_marks: int = Field(ge=0, le=500)
    hard_marks: int = Field(ge=0, le=500)

    @model_validator(mode="after")
    def _check_total(self) -> DraftAIQuestionPaperRequest:
        self.title = self.title.strip()
        if (self.easy_marks + self.medium_marks + self.hard_marks) <= 0:
            raise ValueError("Combined easy/medium/hard marks must be greater than 0.")
        return self


class ReorderQuestionPaperRequest(BaseModel):
    """Shuffle or update ordered question items on a DRAFT question paper."""

    model_config = ConfigDict(extra="forbid")

    question_ids: list[uuid.UUID] = Field(min_length=1, max_length=100)


class ReviewQuestionPaperRequest(BaseModel):
    """School Admin decision approving or returning a submitted question paper."""

    model_config = ConfigDict(extra="forbid")

    decision: Literal["APPROVED", "RETURNED", "ARCHIVED"]
    review_note: str | None = Field(default=None, max_length=500)


class QuestionPaperItemView(BaseModel):
    """Hydrated question item belonging to a question paper."""

    question_id: uuid.UUID
    sequence_no: int
    marks: int
    section_label: str | None
    question_type: QuestionType
    difficulty: QuestionDifficulty
    prompt_text: str
    ai_generated: bool
    human_verified: bool


class QuestionPaperResponse(BaseModel):
    """Teacher or School Admin view of a structured question paper."""

    id: uuid.UUID
    section_id: uuid.UUID
    class_name: str
    section_name: str
    subject_id: uuid.UUID
    subject_name: str
    title: str
    total_marks: int
    easy_marks: int
    medium_marks: int
    hard_marks: int
    status: PaperApprovalStatus
    ai_assisted: bool
    unverified_count: int
    review_note: str | None
    reviewed_at: datetime | None
    created_at: datetime
    items: list[QuestionPaperItemView]


class QuestionPaperListResponse(BaseModel):
    """Paginated question paper listing."""

    items: list[QuestionPaperResponse]
    total: int
    limit: int
    offset: int


class CreateAssessmentRequest(BaseModel):
    """Create a DRAFT graded assessment for a section and subject."""

    model_config = ConfigDict(extra="forbid")

    section_id: uuid.UUID
    subject_id: uuid.UUID
    term_label: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=120)
    assessment_type: AssessmentType
    assessment_date: date
    max_marks: Decimal = Field(gt=0, le=500)
    pass_marks: Decimal = Field(ge=0, le=500)

    @model_validator(mode="after")
    def _validate_marks(self) -> CreateAssessmentRequest:
        self.term_label = self.term_label.strip()
        self.name = self.name.strip()
        if self.pass_marks > self.max_marks:
            raise ValueError("pass_marks cannot exceed max_marks.")
        return self


class MarkEntryInput(BaseModel):
    """Single student score or absence record submitted for an assessment."""

    model_config = ConfigDict(extra="forbid")

    student_id: uuid.UUID
    marks_obtained: Decimal | None = Field(default=None, ge=0, le=500)
    is_absent: bool = False
    remarks: str | None = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def _validate_absent_xor_marks(self) -> MarkEntryInput:
        if self.remarks is not None:
            self.remarks = self.remarks.strip() or None
        if self.is_absent:
            if self.marks_obtained is not None:
                raise ValueError("marks_obtained must be null when is_absent is true.")
        elif self.marks_obtained is None:
            raise ValueError("marks_obtained is required when is_absent is false.")
        return self


class SaveMarksRequest(BaseModel):
    """Optimistically locked bulk mark entry payload."""

    model_config = ConfigDict(extra="forbid")

    expected_version: int = Field(ge=1)
    entries: list[MarkEntryInput] = Field(min_length=1, max_length=150)


class OverrideMarksRequest(BaseModel):
    """Audited post-publish override payload for School Admin corrections."""

    model_config = ConfigDict(extra="forbid")

    expected_version: int = Field(ge=1)
    reason: str = Field(min_length=3, max_length=500)
    entries: list[MarkEntryInput] = Field(min_length=1, max_length=150)

    @model_validator(mode="after")
    def _validate_reason(self) -> OverrideMarksRequest:
        self.reason = self.reason.strip()
        if len(self.reason) < 3:
            raise ValueError("reason must contain at least 3 characters.")
        return self


class TermLockRequest(BaseModel):
    """School Admin action locking all published assessments for a section and term."""

    model_config = ConfigDict(extra="forbid")

    section_id: uuid.UUID
    term_label: str = Field(min_length=2, max_length=40)


class TermLockResponse(BaseModel):
    """Count of assessments transitioned from PUBLISHED to LOCKED."""

    section_id: uuid.UUID
    term_label: str
    locked_count: int


class UpsertReportCardNoteRequest(BaseModel):
    """Save term-level home-activity guidance shared on Parent Report Card views."""

    model_config = ConfigDict(extra="forbid")

    academic_year_id: uuid.UUID
    student_id: uuid.UUID
    term_label: str = Field(min_length=2, max_length=40)
    help_at_home_tip: str = Field(min_length=3, max_length=1500)
    strength_label: str | None = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def _clean_fields(self) -> UpsertReportCardNoteRequest:
        self.term_label = self.term_label.strip()
        self.help_at_home_tip = self.help_at_home_tip.strip()
        if len(self.help_at_home_tip) < 3:
            raise ValueError("help_at_home_tip must contain at least 3 characters.")
        if self.strength_label is not None:
            self.strength_label = self.strength_label.strip() or None
        return self


class ReportCardNoteItem(BaseModel):
    """Published home guidance attached to a student term report card."""

    term_label: str
    help_at_home_tip: str
    strength_label: str | None
    updated_at: datetime


class AssessmentSummaryResponse(BaseModel):
    """Section/subject assessment metadata with marks progress."""

    id: uuid.UUID
    section_id: uuid.UUID
    class_name: str
    section_name: str
    subject_id: uuid.UUID
    subject_name: str
    term_label: str
    name: str
    assessment_type: AssessmentType
    assessment_date: date
    max_marks: Decimal
    pass_marks: Decimal
    status: PublishStatus
    version: int
    entered_count: int
    enrolled_count: int
    published_at: datetime | None


class AssessmentListResponse(BaseModel):
    """Paginated listing of assessments."""

    items: list[AssessmentSummaryResponse]
    total: int
    limit: int
    offset: int


class StudentMarkRosterItem(BaseModel):
    """Enrolled student mark state inside an assessment without teacher contact PII."""

    student_id: uuid.UUID
    full_name: str
    admission_number: str | None
    roll_number: int | None
    marks_obtained: Decimal | None
    is_absent: bool
    result_band: Literal["PASS", "NEEDS_HELP", "ABSENT", "NOT_ENTERED"]
    remarks: str | None
    version: int


class AssessmentMarksResponse(BaseModel):
    """Full assessment metadata paired with ordered section roster marks."""

    assessment: AssessmentSummaryResponse
    roster: list[StudentMarkRosterItem]


class StudentSubjectResultItem(BaseModel):
    """Single published assessment mark exposed privately to a student or parent."""

    assessment_id: uuid.UUID
    subject_id: uuid.UUID
    subject_name: str
    term_label: str
    assessment_name: str
    assessment_type: AssessmentType
    assessment_date: date
    max_marks: Decimal
    pass_marks: Decimal
    marks_obtained: Decimal | None
    is_absent: bool
    percentage: int | None
    performance_band: Literal["STRONG", "ON_TRACK", "NEEDS_PRACTICE", "ABSENT"]
    remarks: str | None


class StudentTermResultGroup(BaseModel):
    """Term-grouped summary across published assessments."""

    term_label: str
    overall_percentage: int | None
    total_obtained: Decimal
    total_max: Decimal
    items: list[StudentSubjectResultItem]
    note: ReportCardNoteItem | None


class NextFocusResourceItem(BaseModel):
    """Approved learning resource recommended when a subject needs extra practice."""

    resource_id: uuid.UUID
    subject_id: uuid.UUID
    subject_name: str
    chapter_title: str
    title: str
    content_url: str | None


class StudentResultsResponse(BaseModel):
    """Private published results view for the authenticated student (zero peer ranks)."""

    student_id: uuid.UUID
    full_name: str
    terms: list[StudentTermResultGroup]
    next_focus_resources: list[NextFocusResourceItem]


class ParentReportCardResponse(BaseModel):
    """Parent portal child report card view strictly limited to PUBLISHED/LOCKED marks."""

    student_id: uuid.UUID
    full_name: str
    class_name: str | None
    section_name: str | None
    terms: list[StudentTermResultGroup]


class StudyHintRequest(BaseModel):
    """Sanitized student study context for requesting a Socratic Study Mode hint."""

    model_config = ConfigDict(extra="forbid")

    subject_id: uuid.UUID
    task_title: str = Field(min_length=2, max_length=300)
    chapter_title: str | None = Field(default=None, max_length=160)


class StudyHintResponse(BaseModel):
    """Educational Socratic hint returned in Study Mode with mandatory disclaimer."""

    socratic_hint: str
    steps: list[str]
    disclaimer: str


class ParentQuizTrendItem(BaseModel):
    """Single quiz score summary shared with an actively linked parent."""

    quiz_id: uuid.UUID
    title: str
    subject_name: str
    quiz_date: date
    auto_score: Decimal | None
    max_score: Decimal | None
    percentage: int | None
    submitted_at: datetime | None


class ParentQuizSummary(BaseModel):
    """Daily quiz summary metrics rendered on Parent Homework & Quiz screen."""

    attempted_count: int
    total_published: int
    weekly_average_percent: int | None
    latest_quiz: ParentQuizTrendItem | None
    recent_quizzes: list[ParentQuizTrendItem]
