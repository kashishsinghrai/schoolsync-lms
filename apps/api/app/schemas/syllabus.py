"""Pydantic v2 request and response schemas for Phase 6A subjects, calendar shifts, and lessons."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from ipaddress import ip_address
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import (
    CalendarEventType,
    LearningResourceType,
    LessonUnderstandingLevel,
    ResourceApprovalStatus,
    SyllabusStatus,
)
from app.schemas.ai_gateway import LessonSummaryOutput


def _clean_text(value: str, *, field_name: str, min_len: int = 1) -> str:
    """Trim whitespace and require non-empty visible content."""
    stripped = value.strip()
    if len(stripped) < min_len:
        raise ValueError(
            f"{field_name} must contain at least {min_len} non-whitespace character(s)."
        )
    return stripped


def validate_safe_https_url(value: str | None) -> str | None:
    """Enforce strictly public HTTPS URLs to block javascript:/data:/http: resource links."""
    if value is None:
        return None
    stripped = value.strip()
    if not stripped:
        return None
    if any(ch.isspace() or ord(ch) < 32 for ch in stripped):
        raise ValueError("content_url must not contain whitespace or control characters.")

    parsed = urlsplit(stripped)
    if parsed.scheme.lower() != "https" or not parsed.netloc or not parsed.hostname:
        raise ValueError("content_url must use https:// with a valid hostname.")
    if parsed.username or parsed.password:
        raise ValueError("content_url must not embed username or password credentials.")

    host = parsed.hostname.lower()
    if host in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("content_url cannot reference loopback hosts.")
    try:
        ip_obj = ip_address(host)
    except ValueError:
        ip_obj = None
    if ip_obj is not None and (
        ip_obj.is_loopback
        or ip_obj.is_private
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
    ):
        raise ValueError("content_url cannot reference private or reserved IP addresses.")
    return stripped


class CreateSubjectRequest(BaseModel):
    """Payload to create a school-scoped subject."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=2, max_length=24)
    name: str = Field(min_length=2, max_length=80)

    @field_validator("code")
    @classmethod
    def clean_code(cls, value: str) -> str:
        """Normalize subject short code to uppercase ASCII tokens."""
        cleaned = _clean_text(value, field_name="code", min_len=2).upper()
        allowed = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-")
        if not all(ch in allowed for ch in cleaned):
            raise ValueError("code may contain only letters, digits, '-' and '_'.")
        return cleaned

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        """Trim and validate subject display name."""
        return _clean_text(value, field_name="name", min_len=2)


class UpdateSubjectRequest(BaseModel):
    """Partial update payload for a subject catalog entry."""

    model_config = ConfigDict(extra="forbid")

    code: str | None = Field(default=None, min_length=2, max_length=24)
    name: str | None = Field(default=None, min_length=2, max_length=80)
    is_active: bool | None = None

    @field_validator("code")
    @classmethod
    def clean_code(cls, value: str | None) -> str | None:
        """Normalize optional subject code updates."""
        if value is None:
            return None
        cleaned = _clean_text(value, field_name="code", min_len=2).upper()
        allowed = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-")
        if not all(ch in allowed for ch in cleaned):
            raise ValueError("code may contain only letters, digits, '-' and '_'.")
        return cleaned

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        """Trim optional subject name updates."""
        if value is None:
            return None
        return _clean_text(value, field_name="name", min_len=2)

    @model_validator(mode="after")
    def require_any_field(self) -> UpdateSubjectRequest:
        """Reject empty PATCH payloads."""
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided for subject update.")
        if "code" in self.model_fields_set and self.code is None:
            raise ValueError("code cannot be set to null.")
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("name cannot be set to null.")
        if "is_active" in self.model_fields_set and self.is_active is None:
            raise ValueError("is_active cannot be set to null.")
        return self


class SubjectResponse(BaseModel):
    """Subject catalog record returned to school users."""

    id: uuid.UUID
    school_id: uuid.UUID
    code: str
    name: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class SubjectListResponse(BaseModel):
    """Paginated list of subjects."""

    items: list[SubjectResponse]
    total: int
    limit: int
    offset: int


class UpsertSectionSubjectRequest(BaseModel):
    """Assign or update a section subject and its faculty mapping."""

    model_config = ConfigDict(extra="forbid")

    subject_id: uuid.UUID
    teacher_id: uuid.UUID | None = None
    weekly_periods: int = Field(default=5, ge=1, le=40)
    is_active: bool = True


class SectionSubjectResponse(BaseModel):
    """Hydrated section-to-subject faculty assignment."""

    id: uuid.UUID
    school_id: uuid.UUID
    academic_year_id: uuid.UUID
    section_id: uuid.UUID
    subject_id: uuid.UUID
    subject_code: str
    subject_name: str
    teacher_id: uuid.UUID | None
    teacher_name: str | None
    weekly_periods: int
    is_active: bool
    updated_at: datetime


class SectionSubjectListResponse(BaseModel):
    """Paginated subject assignments for one section."""

    section_id: uuid.UUID
    items: list[SectionSubjectResponse]
    total: int
    limit: int
    offset: int


class CreateCalendarEventRequest(BaseModel):
    """Payload to register a school holiday, PTM, exam day, or teacher leave."""

    model_config = ConfigDict(extra="forbid")

    academic_year_id: uuid.UUID
    event_date: date
    event_type: CalendarEventType
    title: str = Field(min_length=2, max_length=160)
    section_id: uuid.UUID | None = None
    teacher_id: uuid.UUID | None = None
    affects_syllabus: bool = True

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        """Trim and require a readable event title."""
        return _clean_text(value, field_name="title", min_len=2)

    @model_validator(mode="after")
    def validate_leave_target(self) -> CreateCalendarEventRequest:
        """Require teacher_id for TEACHER_LEAVE events."""
        if self.event_type == CalendarEventType.TEACHER_LEAVE and self.teacher_id is None:
            raise ValueError("teacher_id is required when event_type is TEACHER_LEAVE.")
        return self


class CalendarEventResponse(BaseModel):
    """Academic calendar event item."""

    id: uuid.UUID
    school_id: uuid.UUID
    academic_year_id: uuid.UUID
    event_date: date
    event_type: CalendarEventType
    title: str
    section_id: uuid.UUID | None
    section_label: str | None
    teacher_id: uuid.UUID | None
    teacher_name: str | None
    affects_syllabus: bool
    created_at: datetime


class CalendarEventListResponse(BaseModel):
    """Paginated list of academic calendar events."""

    items: list[CalendarEventResponse]
    total: int
    limit: int
    offset: int


class SyllabusShiftPreviewItem(BaseModel):
    """Pending or approved calendar shift record for a single chapter."""

    chapter_id: uuid.UUID
    academic_year_id: uuid.UUID
    section_id: uuid.UUID
    class_name: str
    section_name: str
    subject_id: uuid.UUID
    subject_name: str
    teacher_name: str | None
    term_label: str
    sequence_no: int
    chapter_title: str
    planned_end_date: date
    shifted_end_date: date | None
    preview_shifted_end_date: date
    pending_shift_days: int
    approved_shift_days: int
    substitute_requested: bool
    parent_notified_at: datetime | None
    trigger_events: list[str]


class SyllabusShiftPreviewListResponse(BaseModel):
    """Paginated syllabus shift preview list for admin review."""

    items: list[SyllabusShiftPreviewItem]
    total: int
    limit: int
    offset: int


class CalendarEventCreateResponse(BaseModel):
    """Calendar event creation result together with affected pending shift previews."""

    event: CalendarEventResponse
    affected_shifts: list[SyllabusShiftPreviewItem]


class ApproveSyllabusShiftsRequest(BaseModel):
    """Explicit School Admin approval payload to publish pending shifts to parents."""

    model_config = ConfigDict(extra="forbid")

    chapter_ids: list[uuid.UUID] = Field(min_length=1, max_length=100)
    request_substitute: bool = False


class ApproveSyllabusShiftsResponse(BaseModel):
    """Summary of newly published syllabus shift notifications."""

    approved_count: int
    items: list[SyllabusShiftPreviewItem]


class CreateSyllabusTopicInlineRequest(BaseModel):
    """Topic definition created inline with a syllabus chapter."""

    model_config = ConfigDict(extra="forbid")

    sequence_no: int = Field(ge=1, le=200)
    title: str = Field(min_length=2, max_length=160)
    planned_date: date

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        """Trim topic title."""
        return _clean_text(value, field_name="title", min_len=2)


class CreateSyllabusChapterRequest(BaseModel):
    """Payload to create a syllabus chapter with optional initial lesson topics."""

    model_config = ConfigDict(extra="forbid")

    subject_id: uuid.UUID
    term_label: str = Field(default="Term 1", min_length=2, max_length=48)
    sequence_no: int = Field(ge=1, le=200)
    title: str = Field(min_length=2, max_length=160)
    planned_periods: int = Field(default=6, ge=1, le=200)
    planned_start_date: date
    planned_end_date: date
    topics: list[CreateSyllabusTopicInlineRequest] = Field(default_factory=list, max_length=50)

    @field_validator("term_label", "title")
    @classmethod
    def clean_strings(cls, value: str, info: object) -> str:
        """Trim chapter title and term label."""
        field_name = getattr(info, "field_name", None) or "value"
        return _clean_text(value, field_name=field_name, min_len=2)

    @model_validator(mode="after")
    def validate_dates(self) -> CreateSyllabusChapterRequest:
        """Ensure chapter end date does not precede start date."""
        if self.planned_end_date < self.planned_start_date:
            raise ValueError("planned_end_date cannot be earlier than planned_start_date.")
        return self


class CreateSyllabusTopicRequest(BaseModel):
    """Payload to append a lesson topic inside an existing chapter."""

    model_config = ConfigDict(extra="forbid")

    sequence_no: int = Field(ge=1, le=200)
    title: str = Field(min_length=2, max_length=160)
    planned_date: date

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        """Trim lesson topic title."""
        return _clean_text(value, field_name="title", min_len=2)


class SyllabusTopicResponse(BaseModel):
    """Lesson topic state inside a teacher or admin syllabus view."""

    id: uuid.UUID
    chapter_id: uuid.UUID
    sequence_no: int
    title: str
    planned_date: date
    shifted_date: date | None
    taught_date: date | None
    periods_spent: int
    status: SyllabusStatus
    summary_notes: str | None
    summary_shared: bool
    lesson_check_counts: dict[str, int] = Field(default_factory=dict)


class SyllabusChapterResponse(BaseModel):
    """Chapter progress, calendar shifts, and topics for teacher syllabus view."""

    id: uuid.UUID
    school_id: uuid.UUID
    academic_year_id: uuid.UUID
    section_id: uuid.UUID
    subject_id: uuid.UUID
    subject_name: str
    term_label: str
    sequence_no: int
    title: str
    planned_periods: int
    planned_start_date: date
    planned_end_date: date
    shifted_end_date: date | None
    pending_shift_days: int
    approved_shift_days: int
    actual_completed_date: date | None
    status: SyllabusStatus
    substitute_requested: bool
    parent_notified_at: datetime | None
    completed_topics: int
    total_topics: int
    topics: list[SyllabusTopicResponse]


class TeacherSyllabusPlanResponse(BaseModel):
    """Teacher syllabus plan for a section, optionally filtered by subject."""

    section_id: uuid.UUID
    class_name: str
    grade_level: int
    section_name: str
    academic_year_id: uuid.UUID
    academic_year_name: str
    school_timezone: str
    completion_percent: int
    chapters: list[SyllabusChapterResponse]


class TeacherSyllabusAssignmentItem(BaseModel):
    """Assigned section-subject pair selectable in Teacher Syllabus Plan."""

    section_id: uuid.UUID
    class_name: str
    grade_level: int
    section_name: str
    academic_year_id: uuid.UUID
    academic_year_name: str
    subject_id: uuid.UUID
    subject_code: str
    subject_name: str
    weekly_periods: int | None
    is_class_teacher: bool


class TeacherSyllabusAssignmentListResponse(BaseModel):
    """Paginated section-subject entries available to the authenticated teacher."""

    items: list[TeacherSyllabusAssignmentItem]
    total: int
    limit: int
    offset: int


class MarkTopicTaughtRequest(BaseModel):
    """Payload to record a topic as taught on school local date <= today."""

    model_config = ConfigDict(extra="forbid")

    taught_date: date | None = None
    periods_spent: int = Field(default=1, ge=0, le=20)


class UpdateTopicNotesRequest(BaseModel):
    """Teacher lesson notes and student visibility update payload."""

    model_config = ConfigDict(extra="forbid")

    summary_notes: str | None = Field(default=None, max_length=4000)
    summary_shared: bool | None = None

    @field_validator("summary_notes")
    @classmethod
    def clean_notes(cls, value: str | None) -> str | None:
        """Trim empty notes to None."""
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @model_validator(mode="after")
    def require_any_field(self) -> UpdateTopicNotesRequest:
        """Reject empty PATCH notes payload."""
        if not self.model_fields_set:
            raise ValueError("Provide summary_notes or summary_shared to update lesson notes.")
        if "summary_shared" in self.model_fields_set and self.summary_shared is None:
            raise ValueError("summary_shared cannot be null.")
        return self


class LessonAISummaryDraftRequest(BaseModel):
    """Optional outline passed by Teacher to generate an editable AI lesson summary."""

    model_config = ConfigDict(extra="forbid")

    raw_outline: str = Field(default="", max_length=2000)


class LessonAISummaryDraftResponse(BaseModel):
    """Teacher-only AI lesson summary draft preview; never auto-shared to students."""

    topic_id: uuid.UUID
    provider_name: str
    model_name: str
    draft: LessonSummaryOutput


class CreateLearningResourceRequest(BaseModel):
    """Teacher or AI-curated learning resource creation payload."""

    model_config = ConfigDict(extra="forbid")

    topic_id: uuid.UUID | None = None
    resource_type: LearningResourceType
    title: str = Field(min_length=2, max_length=160)
    provider_label: str | None = Field(default=None, max_length=80)
    duration_seconds: int | None = Field(default=None, gt=0, le=86400)
    content_url: str | None = Field(default=None, max_length=512)
    content_markdown: str | None = Field(default=None, max_length=8000)
    approval_status: ResourceApprovalStatus = ResourceApprovalStatus.SUGGESTED

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        """Trim learning resource title."""
        return _clean_text(value, field_name="title", min_len=2)

    @field_validator("provider_label", "content_markdown")
    @classmethod
    def clean_optional_text(cls, value: str | None) -> str | None:
        """Normalize whitespace-only text fields to None."""
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @field_validator("content_url")
    @classmethod
    def check_https_url(cls, value: str | None) -> str | None:
        """Enforce public HTTPS scheme on external links."""
        return validate_safe_https_url(value)

    @model_validator(mode="after")
    def require_content_payload(self) -> CreateLearningResourceRequest:
        """Ensure resource carries either a safe HTTPS link or markdown body."""
        if self.content_url is None and self.content_markdown is None:
            raise ValueError("Provide content_url or content_markdown for a learning resource.")
        return self


class UpdateLearningResourceStatusRequest(BaseModel):
    """Approve or skip a curated chapter learning resource."""

    model_config = ConfigDict(extra="forbid")

    approval_status: ResourceApprovalStatus


class LearningResourceResponse(BaseModel):
    """Learning resource entry returned to Teachers."""

    id: uuid.UUID
    school_id: uuid.UUID
    chapter_id: uuid.UUID
    topic_id: uuid.UUID | None
    resource_type: LearningResourceType
    title: str
    provider_label: str | None
    duration_seconds: int | None
    content_url: str | None
    content_markdown: str | None
    approval_status: ResourceApprovalStatus
    ai_generated: bool
    approved_by_id: uuid.UUID | None
    approved_at: datetime | None
    created_at: datetime


class LearningResourceListResponse(BaseModel):
    """Paginated teacher view of chapter learning resources."""

    chapter_id: uuid.UUID
    items: list[LearningResourceResponse]
    total: int
    limit: int
    offset: int


class StudentApprovedResourceItem(BaseModel):
    """Student-visible learning resource strictly guaranteed to have approval_status=APPROVED."""

    id: uuid.UUID
    chapter_id: uuid.UUID
    chapter_title: str
    topic_id: uuid.UUID | None
    topic_title: str | None
    subject_id: uuid.UUID
    subject_name: str
    resource_type: LearningResourceType
    title: str
    provider_label: str | None
    duration_seconds: int | None
    content_url: str | None
    content_markdown: str | None
    approved_at: datetime | None


class StudentSharedLessonItem(BaseModel):
    """Student lesson topic with shared teacher summary and student's own check state."""

    topic_id: uuid.UUID
    chapter_id: uuid.UUID
    chapter_title: str
    subject_id: uuid.UUID
    subject_name: str
    title: str
    status: SyllabusStatus
    taught_date: date | None
    summary_notes: str | None
    my_understanding_level: LessonUnderstandingLevel | None
    my_tricky_note: str | None


class StudentResourcesFeedResponse(BaseModel):
    """Student resources feed containing approved resources and shared lesson notes only."""

    student_id: uuid.UUID
    section_id: uuid.UUID | None
    class_name: str | None
    section_name: str | None
    shared_lessons: list[StudentSharedLessonItem]
    items: list[StudentApprovedResourceItem]
    total: int
    limit: int
    offset: int


class UpsertLessonCheckRequest(BaseModel):
    """Student comprehension pulse submitted on a lesson topic."""

    model_config = ConfigDict(extra="forbid")

    understanding_level: LessonUnderstandingLevel
    tricky_note: str | None = Field(default=None, max_length=500)

    @field_validator("tricky_note")
    @classmethod
    def clean_note(cls, value: str | None) -> str | None:
        """Trim blank tricky notes to None."""
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class LessonCheckResponse(BaseModel):
    """Saved comprehension pulse confirmation for the submitting student."""

    id: uuid.UUID
    topic_id: uuid.UUID
    student_id: uuid.UUID
    understanding_level: LessonUnderstandingLevel
    tricky_note: str | None
    submitted_at: datetime


class TeacherLessonCheckSummaryResponse(BaseModel):
    """Aggregated comprehension pulse breakdown seen by Teachers without student PII."""

    topic_id: uuid.UUID
    total_responses: int
    understood_count: int
    partly_count: int
    needs_help_count: int
    tricky_notes: list[str]


class ParentTopicSyllabusItem(BaseModel):
    """Parent-visible lesson progress with approved shifted dates and shared notes only."""

    topic_id: uuid.UUID
    sequence_no: int
    title: str
    planned_date: date
    shifted_date: date | None
    taught_date: date | None
    status: SyllabusStatus
    summary_notes: str | None


class ParentChapterSyllabusItem(BaseModel):
    """Parent-visible chapter progress without unapproved pending shift numbers."""

    chapter_id: uuid.UUID
    subject_id: uuid.UUID
    subject_name: str
    term_label: str
    sequence_no: int
    title: str
    planned_start_date: date
    planned_end_date: date
    shifted_end_date: date | None
    approved_shift_days: int
    actual_completed_date: date | None
    status: SyllabusStatus
    parent_notified_at: datetime | None
    completed_topics: int
    total_topics: int
    topics: list[ParentTopicSyllabusItem]


class ParentChildSyllabusResponse(BaseModel):
    """Linked parent view of child's approved syllabus schedule and lesson summaries."""

    student_id: uuid.UUID
    full_name: str
    grade_level: int
    section_id: uuid.UUID | None
    class_name: str | None
    section_name: str | None
    academic_year_name: str | None
    chapters: list[ParentChapterSyllabusItem]
