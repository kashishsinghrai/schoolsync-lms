"""Pydantic schemas for daily attendance marking, corrections, reports, and views."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import (
    AttendanceCaptureMode,
    AttendanceConsentState,
    AttendanceSessionStatus,
    AttendanceStatus,
    EnrolmentStatus,
)
from app.schemas.onboarding import ConsentSummaryResponse


def _clean_optional_text(value: str | None) -> str | None:
    """Normalize blank optional strings to None."""
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


class RosterEntryInput(BaseModel):
    """Single student attendance entry inside a bulk roster save request."""

    model_config = ConfigDict(extra="forbid")

    student_id: uuid.UUID
    status: AttendanceStatus
    remarks: str | None = Field(default=None, max_length=255)

    @field_validator("remarks")
    @classmethod
    def clean_remarks(cls, value: str | None) -> str | None:
        """Trim whitespace-only remarks to None."""
        return _clean_optional_text(value)


class RosterSaveRequest(BaseModel):
    """Atomic whole-class roster save payload supporting retries via client_request_id."""

    model_config = ConfigDict(extra="forbid")

    attendance_date: date
    submit: bool = True
    client_request_id: uuid.UUID | None = None
    reason: str | None = Field(default=None, max_length=500)
    entries: list[RosterEntryInput] = Field(default_factory=list, max_length=500)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str | None) -> str | None:
        """Trim whitespace-only reasons to None for uniform late-mark checks."""
        return _clean_optional_text(value)

    @model_validator(mode="after")
    def ensure_unique_students(self) -> RosterSaveRequest:
        """Reject duplicate student_id rows inside the same roster payload."""
        seen: set[uuid.UUID] = set()
        for entry in self.entries:
            if entry.student_id in seen:
                raise ValueError(f"Duplicate student_id in entries: {entry.student_id}")
            seen.add(entry.student_id)
        return self


class CardScanRequest(BaseModel):
    """Staff-only card-scan attendance request keyed by student_card_code."""

    model_config = ConfigDict(extra="forbid")

    student_card_code: str = Field(min_length=3, max_length=64)
    attendance_date: date | None = None
    status: Literal[AttendanceStatus.PRESENT, AttendanceStatus.LATE] = AttendanceStatus.PRESENT
    reason: str | None = Field(default=None, max_length=500)

    @field_validator("student_card_code")
    @classmethod
    def normalize_card_code(cls, value: str) -> str:
        """Trim and uppercase card code for case-insensitive matching."""
        cleaned = value.strip().upper()
        if len(cleaned) < 3:
            raise ValueError("student_card_code must contain at least 3 characters.")
        return cleaned

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str | None) -> str | None:
        """Trim whitespace-only reasons to None."""
        return _clean_optional_text(value)


class CorrectAttendanceRequest(BaseModel):
    """Audited correction payload for updating an existing attendance record."""

    model_config = ConfigDict(extra="forbid")

    status: AttendanceStatus
    remarks: str | None = Field(default=None, max_length=255)
    correction_reason: str = Field(min_length=3, max_length=500)
    expected_version: int | None = Field(default=None, ge=1)

    @field_validator("remarks")
    @classmethod
    def clean_remarks(cls, value: str | None) -> str | None:
        """Trim whitespace-only remarks to None."""
        return _clean_optional_text(value)

    @field_validator("correction_reason")
    @classmethod
    def require_reason(cls, value: str) -> str:
        """Enforce non-whitespace minimum length on correction_reason."""
        stripped = value.strip()
        if len(stripped) < 3:
            raise ValueError("correction_reason must contain at least 3 non-whitespace characters.")
        return stripped


class AttendanceSummaryCounts(BaseModel):
    """Explicit daily attendance counters distinguishing NOT_MARKED from ABSENT."""

    total_students: int = 0
    marked_count: int = 0
    not_marked_count: int = 0
    present_count: int = 0
    absent_count: int = 0
    late_count: int = 0
    half_day_count: int = 0
    excused_count: int = 0
    consent_pending_count: int = 0


class AttendanceEntryItem(BaseModel):
    """Date-effective student attendance view row without personal contact PII."""

    marking_status: Literal["MARKED", "NOT_MARKED"]
    record_id: uuid.UUID | None
    student_id: uuid.UUID
    enrolment_id: uuid.UUID
    full_name: str
    admission_number: str
    student_card_code: str
    roll_number: int | None
    enrolment_status: EnrolmentStatus
    status: AttendanceStatus | None
    capture_mode: AttendanceCaptureMode | None
    consent_state: AttendanceConsentState
    attendance_card_granted: bool
    remarks: str | None
    late_mark_reason: str | None
    marked_by_id: uuid.UUID | None
    marked_at: datetime | None
    corrected_by_id: uuid.UUID | None
    corrected_at: datetime | None
    correction_reason: str | None
    version: int | None


class SectionAttendanceResponse(BaseModel):
    """Paginated section daily attendance sheet plus full-section summary counts."""

    session_id: uuid.UUID | None
    school_id: uuid.UUID
    academic_year_id: uuid.UUID
    academic_year_name: str
    section_id: uuid.UUID
    section_name: str
    class_id: uuid.UUID
    class_name: str
    grade_level: int
    attendance_date: date
    session_status: AttendanceSessionStatus
    session_version: int
    past_teacher_cutoff: bool
    teacher_edit_deadline_at: datetime
    summary: AttendanceSummaryCounts
    entries: list[AttendanceEntryItem]
    total: int
    limit: int
    offset: int


class AttendanceRecordResponse(BaseModel):
    """Persisted attendance mark returned on card scan and record correction."""

    id: uuid.UUID
    school_id: uuid.UUID
    session_id: uuid.UUID
    section_id: uuid.UUID
    student_id: uuid.UUID
    attendance_date: date
    status: AttendanceStatus
    capture_mode: AttendanceCaptureMode
    consent_state: AttendanceConsentState
    remarks: str | None
    late_mark_reason: str | None
    marked_by_id: uuid.UUID
    marked_at: datetime
    corrected_by_id: uuid.UUID | None
    corrected_at: datetime | None
    correction_reason: str | None
    version: int
    session_status: AttendanceSessionStatus
    session_version: int
    idempotent_replay: bool = False


class AttendanceSessionActionResponse(BaseModel):
    """Updated daily session lock/unlock state."""

    session_id: uuid.UUID
    school_id: uuid.UUID
    section_id: uuid.UUID
    attendance_date: date
    status: AttendanceSessionStatus
    version: int
    locked_by_id: uuid.UUID | None
    locked_at: datetime | None
    submitted_by_id: uuid.UUID | None
    submitted_at: datetime | None
    teacher_edit_deadline_at: datetime | None


class DailyReportSectionItem(BaseModel):
    """Per-section summary row inside the school daily attendance report."""

    section_id: uuid.UUID
    section_name: str
    class_id: uuid.UUID
    class_name: str
    grade_level: int
    academic_year_id: uuid.UUID
    academic_year_name: str
    session_id: uuid.UUID | None
    session_status: AttendanceSessionStatus | None
    summary: AttendanceSummaryCounts


class DailyAttendanceReportResponse(BaseModel):
    """Paginated school-wide daily attendance summary separating NOT_MARKED from ABSENT."""

    school_id: uuid.UUID
    attendance_date: date
    totals: AttendanceSummaryCounts
    items: list[DailyReportSectionItem]
    total: int
    limit: int
    offset: int


class PersonalAttendanceSummary(BaseModel):
    """Single-student attendance counts across a bounded date range."""

    total_days: int = 0
    marked_count: int = 0
    not_marked_count: int = 0
    present_count: int = 0
    absent_count: int = 0
    late_count: int = 0
    half_day_count: int = 0
    excused_count: int = 0
    consent_pending_count: int = 0


class PersonalAttendanceEntryItem(BaseModel):
    """Privacy-filtered daily entry for parent child view and student self view.

    Intentionally excludes staff IDs (marked_by_id, corrected_by_id), internal remarks,
    late_mark_reason, and raw correction_reason audit notes to avoid leaking staff or
    other-student details.
    """

    attendance_date: date
    marking_status: Literal["MARKED", "NOT_MARKED"]
    status: AttendanceStatus | None
    capture_mode: AttendanceCaptureMode | None
    consent_state: AttendanceConsentState | None
    class_name: str
    grade_level: int
    section_name: str
    academic_year_name: str
    marked_at: datetime | None
    was_corrected: bool
    corrected_at: datetime | None


class ParentChildAttendanceResponse(BaseModel):
    """Paginated child attendance report for an actively linked parent."""

    student_id: uuid.UUID
    full_name: str
    admission_number: str
    student_card_code: str
    grade_level: int | None
    school_timezone: str
    from_date: date
    to_date: date
    consent_summary: ConsentSummaryResponse
    summary: PersonalAttendanceSummary
    items: list[PersonalAttendanceEntryItem]
    total: int
    limit: int
    offset: int


class StudentSelfAttendanceResponse(BaseModel):
    """Paginated self-attendance report for the authenticated consented student."""

    student_id: uuid.UUID
    full_name: str
    admission_number: str
    student_card_code: str
    grade_level: int | None
    school_timezone: str
    from_date: date
    to_date: date
    summary: PersonalAttendanceSummary
    items: list[PersonalAttendanceEntryItem]
    total: int
    limit: int
    offset: int
