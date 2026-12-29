"""Phase 6A models for subjects, calendar shifts, syllabus lessons, resources, and AI logs."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import (
    AITaskType,
    CalendarEventType,
    LearningResourceType,
    LessonUnderstandingLevel,
    ResourceApprovalStatus,
    SyllabusStatus,
    pg_enum,
)
from app.models.mixins import CreatedAtMixin, UpdatedAtMixin, UUIDPrimaryKeyMixin


class Subject(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """School-scoped curriculum subject catalog entry."""

    __tablename__ = "subjects"
    __table_args__ = (
        UniqueConstraint("school_id", "id", name="uq_subjects_school_id"),
        UniqueConstraint("school_id", "code", name="uq_subjects_school_code"),
        UniqueConstraint("school_id", "name", name="uq_subjects_school_name"),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("schools.id", name="fk_subjects_school_id", ondelete="RESTRICT"),
        nullable=False,
    )
    code: Mapped[str] = mapped_column(String(24), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )


class SectionSubjectAssignment(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Active mapping linking a section, subject, and optional subject teacher."""

    __tablename__ = "section_subject_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "academic_year_id", "section_id"],
            ["sections.school_id", "sections.academic_year_id", "sections.id"],
            name="fk_sec_subj_school_year_section",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "subject_id"],
            ["subjects.school_id", "subjects.id"],
            name="fk_sec_subj_school_subject",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "teacher_id"],
            ["users.school_id", "users.id"],
            name="fk_sec_subj_school_teacher",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "assigned_by_id"],
            ["users.school_id", "users.id"],
            name="fk_sec_subj_school_actor",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "weekly_periods BETWEEN 1 AND 40",
            name="ck_sec_subj_weekly_periods",
        ),
        Index(
            "uq_sec_subj_active",
            "school_id",
            "section_id",
            "subject_id",
            unique=True,
            postgresql_where=text("is_active = true"),
        ),
        Index(
            "ix_sec_subj_teacher_active",
            "school_id",
            "teacher_id",
            "is_active",
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    section_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    subject_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    teacher_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    weekly_periods: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    assigned_by_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)


class CalendarEvent(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """School calendar event that can trigger pending syllabus date shifts."""

    __tablename__ = "calendar_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "academic_year_id"],
            ["academic_years.school_id", "academic_years.id"],
            name="fk_cal_events_school_year",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "academic_year_id", "section_id"],
            ["sections.school_id", "sections.academic_year_id", "sections.id"],
            name="fk_cal_events_school_year_section",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "teacher_id"],
            ["users.school_id", "users.id"],
            name="fk_cal_events_school_teacher",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "created_by_id"],
            ["users.school_id", "users.id"],
            name="fk_cal_events_school_actor",
            ondelete="RESTRICT",
        ),
        Index(
            "ix_calendar_events_school_year_date",
            "school_id",
            "academic_year_id",
            "event_date",
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    event_date: Mapped[date] = mapped_column(Date, nullable=False)
    event_type: Mapped[CalendarEventType] = mapped_column(
        pg_enum(CalendarEventType, "calendar_event_type"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    section_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    teacher_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    affects_syllabus: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    created_by_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)


class SyllabusChapter(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Planned and calendar-shifted syllabus chapter unit for one section and subject."""

    __tablename__ = "syllabus_chapters"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "academic_year_id", "section_id"],
            ["sections.school_id", "sections.academic_year_id", "sections.id"],
            name="fk_syl_chapters_school_year_section",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "subject_id"],
            ["subjects.school_id", "subjects.id"],
            name="fk_syl_chapters_school_subject",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("school_id", "id", name="uq_syllabus_chapters_school_id"),
        UniqueConstraint(
            "school_id",
            "section_id",
            "subject_id",
            "sequence_no",
            name="uq_syllabus_chapters_order",
        ),
        CheckConstraint("sequence_no > 0", name="ck_syllabus_chapters_seq"),
        CheckConstraint("planned_periods > 0", name="ck_syllabus_chapters_periods"),
        CheckConstraint(
            "planned_end_date >= planned_start_date",
            name="ck_syllabus_chapter_dates",
        ),
        CheckConstraint("pending_shift_days >= 0", name="ck_syllabus_chapters_pending_shift"),
        CheckConstraint("approved_shift_days >= 0", name="ck_syllabus_chapters_approved_shift"),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    section_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    subject_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    term_label: Mapped[str] = mapped_column(String(48), nullable=False)
    sequence_no: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    planned_periods: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    planned_start_date: Mapped[date] = mapped_column(Date, nullable=False)
    planned_end_date: Mapped[date] = mapped_column(Date, nullable=False)
    shifted_end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    pending_shift_days: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    approved_shift_days: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    actual_completed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[SyllabusStatus] = mapped_column(
        pg_enum(SyllabusStatus, "syllabus_status"),
        nullable=False,
        default=SyllabusStatus.PLANNED,
        server_default=text("'PLANNED'"),
    )
    substitute_requested: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    parent_notified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class SyllabusTopic(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Individual lesson topic within a syllabus chapter, including shared notes."""

    __tablename__ = "syllabus_topics"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "chapter_id"],
            ["syllabus_chapters.school_id", "syllabus_chapters.id"],
            name="fk_syl_topics_school_chapter",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "marked_by_id"],
            ["users.school_id", "users.id"],
            name="fk_syl_topics_school_marker",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("school_id", "id", name="uq_syllabus_topics_school_id"),
        UniqueConstraint(
            "school_id",
            "chapter_id",
            "sequence_no",
            name="uq_syllabus_topics_order",
        ),
        CheckConstraint("sequence_no > 0", name="ck_syllabus_topics_seq"),
        CheckConstraint("periods_spent >= 0", name="ck_syllabus_topics_periods_spent"),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    chapter_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    sequence_no: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    planned_date: Mapped[date] = mapped_column(Date, nullable=False)
    shifted_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    taught_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    periods_spent: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    status: Mapped[SyllabusStatus] = mapped_column(
        pg_enum(SyllabusStatus, "syllabus_status"),
        nullable=False,
        default=SyllabusStatus.PLANNED,
        server_default=text("'PLANNED'"),
    )
    summary_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary_shared: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    marked_by_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)


class LearningResource(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Curated lesson/chapter learning resource gated by teacher approval."""

    __tablename__ = "learning_resources"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "chapter_id"],
            ["syllabus_chapters.school_id", "syllabus_chapters.id"],
            name="fk_learn_res_school_chapter",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "topic_id"],
            ["syllabus_topics.school_id", "syllabus_topics.id"],
            name="fk_learn_res_school_topic",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "created_by_id"],
            ["users.school_id", "users.id"],
            name="fk_learn_res_school_creator",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "approved_by_id"],
            ["users.school_id", "users.id"],
            name="fk_learn_res_school_approver",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("school_id", "id", name="uq_learning_resources_school_id"),
        CheckConstraint(
            "duration_seconds IS NULL OR duration_seconds > 0",
            name="ck_learning_resources_duration",
        ),
        Index(
            "ix_learning_resources_chapter_status",
            "school_id",
            "chapter_id",
            "approval_status",
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    chapter_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    topic_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    resource_type: Mapped[LearningResourceType] = mapped_column(
        pg_enum(LearningResourceType, "learning_resource_type"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    provider_label: Mapped[str | None] = mapped_column(String(80), nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    content_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    content_markdown: Mapped[str | None] = mapped_column(Text, nullable=True)
    approval_status: Mapped[ResourceApprovalStatus] = mapped_column(
        pg_enum(ResourceApprovalStatus, "resource_approval_status"),
        nullable=False,
        default=ResourceApprovalStatus.SUGGESTED,
        server_default=text("'SUGGESTED'"),
    )
    ai_generated: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    created_by_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    approved_by_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class LessonCheck(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Per-student comprehension pulse submitted on a lesson topic."""

    __tablename__ = "lesson_checks"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "topic_id"],
            ["syllabus_topics.school_id", "syllabus_topics.id"],
            name="fk_lesson_checks_school_topic",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["users.school_id", "users.id"],
            name="fk_lesson_checks_school_student",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "school_id",
            "topic_id",
            "student_id",
            name="uq_lesson_checks_student_topic",
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    topic_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    student_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    understanding_level: Mapped[LessonUnderstandingLevel] = mapped_column(
        pg_enum(LessonUnderstandingLevel, "lesson_understanding_level"),
        nullable=False,
    )
    tricky_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AIGenerationLog(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Append-only PII-free ledger recording AI Gateway executions and fallbacks."""

    __tablename__ = "ai_generation_logs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "actor_user_id"],
            ["users.school_id", "users.id"],
            name="fk_ai_gen_logs_school_actor",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('SUCCESS', 'FALLBACK', 'REJECTED')",
            name="ck_ai_gen_logs_status",
        ),
        CheckConstraint(
            "latency_ms >= 0 AND pii_stripped_fields >= 0",
            name="ck_ai_gen_logs_counts",
        ),
        Index(
            "ix_ai_generation_logs_school_time",
            "school_id",
            text("created_at DESC"),
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    actor_user_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(24), nullable=False)
    task_type: Mapped[AITaskType] = mapped_column(
        pg_enum(AITaskType, "ai_task_type"),
        nullable=False,
    )
    provider_name: Mapped[str] = mapped_column(String(32), nullable=False)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    pii_stripped_fields: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
