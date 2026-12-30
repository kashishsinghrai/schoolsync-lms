"""Pydantic schemas for attachments, homework assignments/submissions, and student doubts."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import DoubtStatus, HomeworkStatus, SubmissionStatus, UserRole
from app.schemas.assessments import ParentQuizSummary


class StrictModel(BaseModel):
    """Base schema rejecting unexpected input fields."""

    model_config = ConfigDict(extra="forbid")


class AttachmentUploadResponse(BaseModel):
    """Metadata returned when a validated binary upload completes."""

    storage_key: str
    mime_type: str
    size_bytes: int
    sha256_hex: str
    original_filename: str
    download_path: str


class AttachmentDescriptor(BaseModel):
    """Public descriptor rendered on homework and doubt payloads for authorized viewers."""

    storage_key: str
    mime_type: str
    filename: str
    download_path: str


class CreateHomeworkRequest(StrictModel):
    """Teacher or School Admin request to create a homework assignment."""

    subject_id: uuid.UUID
    topic_id: uuid.UUID | None = None
    title: str = Field(min_length=3, max_length=160)
    instructions: str = Field(min_length=3, max_length=4000)
    due_at: datetime
    max_marks: int | None = Field(default=None, ge=1, le=1000)
    status: HomeworkStatus = HomeworkStatus.PUBLISHED
    attachment_keys: list[str] = Field(default_factory=list, max_length=5)

    @field_validator("title", "instructions")
    @classmethod
    def _strip_text(cls, value: str) -> str:
        trimmed = value.strip()
        if len(trimmed) < 3:
            raise ValueError("Field must contain at least 3 non-whitespace characters.")
        return trimmed


class UpdateHomeworkRequest(StrictModel):
    """Teacher or School Admin update for an assignment's schedule, instructions, or status."""

    title: str | None = Field(default=None, min_length=3, max_length=160)
    instructions: str | None = Field(default=None, min_length=3, max_length=4000)
    due_at: datetime | None = None
    max_marks: int | None = Field(default=None, ge=1, le=1000)
    status: HomeworkStatus | None = None
    attachment_keys: list[str] | None = Field(default=None, max_length=5)

    @field_validator("title", "instructions")
    @classmethod
    def _strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        if len(trimmed) < 3:
            raise ValueError("Field must contain at least 3 non-whitespace characters.")
        return trimmed


class HomeworkAssignmentItem(BaseModel):
    """Homework task item serialized for teachers and school oversight views."""

    id: uuid.UUID
    school_id: uuid.UUID
    section_id: uuid.UUID
    class_name: str
    section_name: str
    subject_id: uuid.UUID
    subject_name: str
    topic_id: uuid.UUID | None
    topic_title: str | None
    title: str
    instructions: str
    due_at: datetime
    max_marks: int | None
    status: HomeworkStatus
    attachments: list[AttachmentDescriptor]
    created_by_id: uuid.UUID
    created_by_name: str
    submitted_count: int
    graded_count: int
    total_enrolled: int
    created_at: datetime
    updated_at: datetime


class HomeworkListResponse(BaseModel):
    """Paginated list of homework assignments."""

    items: list[HomeworkAssignmentItem]
    total: int
    limit: int
    offset: int


class SchoolHomeworkSummary(BaseModel):
    """Aggregate school-wide homework submission status counters."""

    total_assignments: int
    published_assignments: int
    draft_assignments: int
    closed_assignments: int
    total_submissions: int
    graded_submissions: int


class SchoolHomeworkOverviewResponse(BaseModel):
    """School Admin read-only homework oversight response."""

    summary: SchoolHomeworkSummary
    items: list[HomeworkAssignmentItem]
    total: int
    limit: int
    offset: int


class TeacherHomeworkSubmissionRosterItem(BaseModel):
    """Single student's live status against a homework assignment."""

    submission_id: uuid.UUID | None
    student_id: uuid.UUID
    student_name: str
    roll_number: int | None
    admission_number: str
    status: Literal["PENDING", "SUBMITTED", "LATE", "GRADED", "NEEDS_REDO"]
    submission_text: str | None
    attachments: list[AttachmentDescriptor]
    submitted_at: datetime | None
    score: int | None
    teacher_feedback: str | None
    graded_at: datetime | None
    reminder_sent_at: datetime | None


class TeacherHomeworkSubmissionsResponse(BaseModel):
    """Roster and submission queue for a homework assignment."""

    homework: HomeworkAssignmentItem
    items: list[TeacherHomeworkSubmissionRosterItem]
    total: int
    limit: int
    offset: int


class GradeHomeworkSubmissionRequest(StrictModel):
    """Teacher or School Admin feedback and optional marks for a homework submission."""

    status: Literal["GRADED", "NEEDS_REDO"] = "GRADED"
    score: int | None = Field(default=None, ge=0, le=1000)
    teacher_feedback: str | None = Field(default=None, max_length=500)


class HomeworkReminderResponse(BaseModel):
    """Confirmation returned after recording an audited homework reminder."""

    homework_id: uuid.UUID
    student_id: uuid.UUID
    reminded_at: datetime


class StudentHomeworkSubmissionView(BaseModel):
    """Student's own homework submission state."""

    submission_id: uuid.UUID
    status: SubmissionStatus
    submission_text: str | None
    attachments: list[AttachmentDescriptor]
    submitted_at: datetime
    score: int | None
    teacher_feedback: str | None
    graded_at: datetime | None
    reminder_sent_at: datetime | None


class StudentHomeworkItem(BaseModel):
    """Single homework task visible to an enrolled student or linked parent."""

    homework_id: uuid.UUID
    section_id: uuid.UUID
    class_name: str
    section_name: str
    subject_id: uuid.UUID
    subject_name: str
    topic_id: uuid.UUID | None
    topic_title: str | None
    title: str
    instructions: str
    due_at: datetime
    max_marks: int | None
    status: HomeworkStatus
    attachments: list[AttachmentDescriptor]
    my_submission: StudentHomeworkSubmissionView | None
    is_overdue: bool
    created_at: datetime


class StudentHomeworkListResponse(BaseModel):
    """Paginated student homework list."""

    student_id: uuid.UUID
    section_id: uuid.UUID | None
    class_name: str | None
    section_name: str | None
    items: list[StudentHomeworkItem]
    total: int
    limit: int
    offset: int


class StudentSectionSubjectItem(BaseModel):
    """Subject taught inside a student's active section."""

    subject_id: uuid.UUID
    subject_code: str
    subject_name: str
    teacher_name: str | None


class StudentSubjectsResponse(BaseModel):
    """Active section subjects available for homework filters and asking doubts."""

    section_id: uuid.UUID | None
    class_name: str | None
    section_name: str | None
    items: list[StudentSectionSubjectItem]


class SubmitHomeworkRequest(StrictModel):
    """Student payload submitting homework text and/or uploaded attachment keys."""

    submission_text: str | None = Field(default=None, max_length=4000)
    attachment_keys: list[str] = Field(default_factory=list, max_length=5)

    @model_validator(mode="after")
    def _require_text_or_attachment(self) -> SubmitHomeworkRequest:
        text_clean = (self.submission_text or "").strip()
        if not text_clean and not self.attachment_keys:
            raise ValueError("Provide a response note or attach at least one file.")
        self.submission_text = text_clean or None
        return self


class SubmitHomeworkResponse(BaseModel):
    """Response confirming homework submission receipt."""

    homework_id: uuid.UUID
    submission: StudentHomeworkSubmissionView


class CreateDoubtRequest(StrictModel):
    """Student request opening a new subject/lesson doubt thread."""

    subject_id: uuid.UUID
    chapter_id: uuid.UUID | None = None
    topic_id: uuid.UUID | None = None
    title: str = Field(min_length=3, max_length=160)
    body: str = Field(min_length=3, max_length=4000)
    attachment_keys: list[str] = Field(default_factory=list, max_length=5)

    @field_validator("title", "body")
    @classmethod
    def _strip_fields(cls, value: str) -> str:
        trimmed = value.strip()
        if len(trimmed) < 3:
            raise ValueError("Field must contain at least 3 non-whitespace characters.")
        return trimmed


class ReplyDoubtRequest(StrictModel):
    """Teacher reply or student follow-up message on an existing doubt thread."""

    body: str = Field(min_length=1, max_length=4000)
    attachment_keys: list[str] = Field(default_factory=list, max_length=5)
    ai_assisted_draft: bool = False
    mark_answered: bool = True

    @field_validator("body")
    @classmethod
    def _strip_body(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("Message cannot be blank.")
        return trimmed


class PublicDoubtMessageItem(BaseModel):
    """Doubt conversation message shown to authorized participants (no unverified AI drafts)."""

    id: uuid.UUID
    thread_id: uuid.UUID
    sender_user_id: uuid.UUID
    sender_name: str
    sender_role: UserRole
    body: str
    attachments: list[AttachmentDescriptor]
    ai_assisted_draft: bool
    human_verified: bool
    created_at: datetime


class StudentDoubtThreadSummary(BaseModel):
    """Doubt thread summary for students and parents (strictly omits ai_draft_suggestion)."""

    id: uuid.UUID
    section_id: uuid.UUID
    subject_id: uuid.UUID
    subject_name: str
    chapter_id: uuid.UUID | None
    chapter_title: str | None
    topic_id: uuid.UUID | None
    topic_title: str | None
    title: str
    status: DoubtStatus
    message_count: int
    last_message_at: datetime | None
    resolved_at: datetime | None
    created_at: datetime
    updated_at: datetime


class StudentDoubtThreadDetailResponse(BaseModel):
    """Student doubt detail view containing thread summary and immutable message timeline."""

    thread: StudentDoubtThreadSummary
    messages: list[PublicDoubtMessageItem]


class StudentDoubtListResponse(BaseModel):
    """Paginated student doubts list."""

    items: list[StudentDoubtThreadSummary]
    total: int
    limit: int
    offset: int


class TeacherDoubtThreadItem(BaseModel):
    """Teacher doubt item including optional teacher-only AI draft suggestion."""

    id: uuid.UUID
    school_id: uuid.UUID
    section_id: uuid.UUID
    class_name: str
    section_name: str
    subject_id: uuid.UUID
    subject_name: str
    chapter_id: uuid.UUID | None
    chapter_title: str | None
    topic_id: uuid.UUID | None
    topic_title: str | None
    student_id: uuid.UUID
    student_name: str
    assigned_teacher_id: uuid.UUID | None
    assigned_teacher_name: str | None
    title: str
    status: DoubtStatus
    ai_draft_suggestion: str | None
    ai_draft_generated_at: datetime | None
    message_count: int
    messages: list[PublicDoubtMessageItem]
    resolved_at: datetime | None
    created_at: datetime
    updated_at: datetime


class TeacherDoubtListResponse(BaseModel):
    """Paginated teacher doubts queue."""

    items: list[TeacherDoubtThreadItem]
    total: int
    limit: int
    offset: int


class TeacherDoubtAIDraftResponse(BaseModel):
    """Structured teacher-only AI draft payload stored for manual teacher review."""

    thread_id: uuid.UUID
    draft_answer: str
    explanation_steps: list[str]
    suggested_keywords: list[str]
    requires_teacher_review: Literal[True]
    combined_draft_text: str
    provider_name: str
    model_name: str
    ai_status: str
    pii_stripped_fields: int
    generated_at: datetime


class SchoolAdminDoubtItem(BaseModel):
    """School Admin oversight row for student doubts (zero unverified AI drafts)."""

    id: uuid.UUID
    section_id: uuid.UUID
    class_name: str
    section_name: str
    subject_id: uuid.UUID
    subject_name: str
    student_id: uuid.UUID
    student_name: str
    assigned_teacher_id: uuid.UUID | None
    assigned_teacher_name: str | None
    title: str
    status: DoubtStatus
    message_count: int
    last_message_at: datetime | None
    resolved_at: datetime | None
    created_at: datetime
    updated_at: datetime


class SchoolDoubtSummary(BaseModel):
    """Aggregate School Admin doubt SLA counters."""

    total_threads: int
    open_threads: int
    answered_threads: int
    resolved_threads: int
    open_over_24h: int


class SchoolAdminDoubtListResponse(BaseModel):
    """Paginated School Admin doubt oversight response."""

    summary: SchoolDoubtSummary
    items: list[SchoolAdminDoubtItem]
    total: int
    limit: int
    offset: int


class ParentDoubtSummary(BaseModel):
    """Aggregate child doubt counts visible to linked parents."""

    total_threads: int
    open_count: int
    answered_count: int
    resolved_count: int
    recent_threads: list[StudentDoubtThreadSummary]


class ParentChildAcademicsResponse(BaseModel):
    """Parent portal child homework, doubt, and quiz overview (never exposes AI drafts)."""

    student_id: uuid.UUID
    full_name: str
    class_name: str | None
    section_name: str | None
    homework_items: list[StudentHomeworkItem]
    doubt_summary: ParentDoubtSummary
    quizzes_available: bool = False
    quiz_summary: ParentQuizSummary | None = None
