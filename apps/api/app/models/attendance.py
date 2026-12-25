"""Daily section attendance session and per-student mark ORM models."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    CHAR,
    Date,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import (
    AttendanceCaptureMode,
    AttendanceConsentState,
    AttendanceSessionStatus,
    AttendanceStatus,
    pg_enum,
)
from app.models.mixins import CreatedAtMixin, UpdatedAtMixin, UUIDPrimaryKeyMixin


class AttendanceSession(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Daily section attendance header coordinating locks, submissions, and retries."""

    __tablename__ = "attendance_sessions"
    __table_args__ = (
        # Composite FK forces session school_id and academic_year_id to match its section.
        ForeignKeyConstraint(
            ["school_id", "academic_year_id", "section_id"],
            ["sections.school_id", "sections.academic_year_id", "sections.id"],
            name="fk_sessions_school_year_section",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "opened_by_id"],
            ["users.school_id", "users.id"],
            name="fk_sessions_school_opener",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "submitted_by_id"],
            ["users.school_id", "users.id"],
            name="fk_sessions_school_submitter",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "locked_by_id"],
            ["users.school_id", "users.id"],
            name="fk_sessions_school_locker",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "last_request_actor_id"],
            ["users.school_id", "users.id"],
            name="fk_sessions_school_last_actor",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "school_id",
            "section_id",
            "attendance_date",
            name="uq_attendance_session_section_date",
        ),
        # Exposes (school_id, id, section_id, attendance_date) so child attendance_records
        # cannot disagree with their parent session's section or date.
        UniqueConstraint(
            "school_id",
            "id",
            "section_id",
            "attendance_date",
            name="uq_attendance_sessions_identity_match",
        ),
        Index(
            "ix_attendance_sessions_school_date",
            "school_id",
            text("attendance_date DESC"),
            "status",
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    section_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    attendance_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[AttendanceSessionStatus] = mapped_column(
        pg_enum(AttendanceSessionStatus, "attendance_session_status"),
        nullable=False,
        default=AttendanceSessionStatus.OPEN,
        server_default=text("'OPEN'"),
    )
    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1"),
    )
    opened_by_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    submitted_by_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    locked_by_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Frozen UTC teacher-edit expiration clamped whenever the school's timezone changes.
    teacher_edit_deadline_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    last_client_request_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    last_request_actor_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    last_request_hash: Mapped[str | None] = mapped_column(CHAR(64), nullable=True)


class AttendanceRecord(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Per-student daily attendance status with consent snapshot and correction trail."""

    __tablename__ = "attendance_records"
    __table_args__ = (
        # Guarantees school_id, section_id, and attendance_date match the parent session.
        ForeignKeyConstraint(
            ["school_id", "session_id", "section_id", "attendance_date"],
            [
                "attendance_sessions.school_id",
                "attendance_sessions.id",
                "attendance_sessions.section_id",
                "attendance_sessions.attendance_date",
            ],
            name="fk_attendance_records_session_match",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["users.school_id", "users.id"],
            name="fk_attendance_records_student",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "marked_by_id"],
            ["users.school_id", "users.id"],
            name="fk_attendance_records_marker",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "corrected_by_id"],
            ["users.school_id", "users.id"],
            name="fk_attendance_records_corrector",
            ondelete="RESTRICT",
        ),
        # Allows at most one attendance mark per student per date even across section transfers.
        UniqueConstraint(
            "school_id",
            "student_id",
            "attendance_date",
            name="uq_attendance_record_student_date",
        ),
        UniqueConstraint(
            "school_id",
            "session_id",
            "student_id",
            name="uq_attendance_record_session_student",
        ),
        Index(
            "ix_attendance_records_student_date",
            "school_id",
            "student_id",
            text("attendance_date DESC"),
        ),
        Index(
            "ix_attendance_records_school_date_status",
            "school_id",
            "attendance_date",
            "status",
            "consent_state",
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    session_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    section_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    student_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    attendance_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[AttendanceStatus] = mapped_column(
        pg_enum(AttendanceStatus, "attendance_status"),
        nullable=False,
    )
    capture_mode: Mapped[AttendanceCaptureMode] = mapped_column(
        pg_enum(AttendanceCaptureMode, "attendance_capture_mode"),
        nullable=False,
    )
    consent_state: Mapped[AttendanceConsentState] = mapped_column(
        pg_enum(AttendanceConsentState, "attendance_consent_state"),
        nullable=False,
    )
    remarks: Mapped[str | None] = mapped_column(String(255), nullable=True)
    late_mark_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    marked_by_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    marked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    corrected_by_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    corrected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    correction_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1"),
    )
