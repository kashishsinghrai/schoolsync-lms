"""ORM models for homework assignments, submissions, and human-first student doubt threads."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import DoubtStatus, HomeworkStatus, SubmissionStatus, UserRole, pg_enum
from app.models.mixins import CreatedAtMixin, UpdatedAtMixin, UUIDPrimaryKeyMixin


class HomeworkAssignment(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Homework task issued for a section and subject within one school tenant."""

    __tablename__ = "homework_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "section_id"],
            ["sections.school_id", "sections.id"],
            name="fk_hw_assign_school_section",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "subject_id"],
            ["subjects.school_id", "subjects.id"],
            name="fk_hw_assign_school_subject",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "topic_id"],
            ["syllabus_topics.school_id", "syllabus_topics.id"],
            name="fk_hw_assign_school_topic",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "created_by_id"],
            ["users.school_id", "users.id"],
            name="fk_hw_assign_school_creator",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("school_id", "id", name="uq_homework_assignments_school_id"),
        CheckConstraint(
            "max_marks IS NULL OR max_marks > 0",
            name="ck_homework_assignments_max_marks",
        ),
        Index(
            "ix_homework_assignments_school_sec_due",
            "school_id",
            "section_id",
            "due_at",
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    section_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    subject_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    topic_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    instructions: Mapped[str] = mapped_column(Text, nullable=False)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    max_marks: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    status: Mapped[HomeworkStatus] = mapped_column(
        pg_enum(HomeworkStatus, "homework_status"),
        nullable=False,
        default=HomeworkStatus.PUBLISHED,
        server_default=text("'PUBLISHED'"),
    )
    attachment_keys: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    created_by_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)


class HomeworkSubmission(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Per-student submission, attachment references, and grading state for homework."""

    __tablename__ = "homework_submissions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "homework_id"],
            ["homework_assignments.school_id", "homework_assignments.id"],
            name="fk_hw_sub_school_hw",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["users.school_id", "users.id"],
            name="fk_hw_sub_school_student",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "graded_by_id"],
            ["users.school_id", "users.id"],
            name="fk_hw_sub_school_grader",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("school_id", "id", name="uq_homework_submissions_school_id"),
        UniqueConstraint(
            "school_id",
            "homework_id",
            "student_id",
            name="uq_homework_submissions_student_hw",
        ),
        CheckConstraint(
            "score IS NULL OR score >= 0",
            name="ck_homework_submissions_score",
        ),
        Index(
            "ix_homework_submissions_school_student",
            "school_id",
            "student_id",
            "submitted_at",
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    homework_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    student_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    status: Mapped[SubmissionStatus] = mapped_column(
        pg_enum(SubmissionStatus, "submission_status"),
        nullable=False,
        default=SubmissionStatus.SUBMITTED,
        server_default=text("'SUBMITTED'"),
    )
    submission_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    attachment_keys: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    score: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    teacher_feedback: Mapped[str | None] = mapped_column(String(500), nullable=True)
    graded_by_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    graded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reminder_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class DoubtThread(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Student doubt thread with teacher-only AI draft slot that is never auto-sent."""

    __tablename__ = "doubt_threads"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "section_id"],
            ["sections.school_id", "sections.id"],
            name="fk_doubt_threads_school_section",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "subject_id"],
            ["subjects.school_id", "subjects.id"],
            name="fk_doubt_threads_school_subject",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "chapter_id"],
            ["syllabus_chapters.school_id", "syllabus_chapters.id"],
            name="fk_doubt_threads_school_chapter",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "topic_id"],
            ["syllabus_topics.school_id", "syllabus_topics.id"],
            name="fk_doubt_threads_school_topic",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["users.school_id", "users.id"],
            name="fk_doubt_threads_school_student",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "assigned_teacher_id"],
            ["users.school_id", "users.id"],
            name="fk_doubt_threads_school_teacher",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("school_id", "id", name="uq_doubt_threads_school_id"),
        Index(
            "ix_doubt_threads_school_status_created",
            "school_id",
            "status",
            text("created_at DESC"),
        ),
        Index(
            "ix_doubt_threads_school_student",
            "school_id",
            "student_id",
            text("created_at DESC"),
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    section_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    subject_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    chapter_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    topic_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    student_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    assigned_teacher_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[DoubtStatus] = mapped_column(
        pg_enum(DoubtStatus, "doubt_status"),
        nullable=False,
        default=DoubtStatus.OPEN,
        server_default=text("'OPEN'"),
    )
    # Kept strictly for teacher review/editing; never returned on student or parent routes.
    ai_draft_suggestion: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_draft_generated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class DoubtMessage(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Append-only message entry inside a human-first student doubt conversation."""

    __tablename__ = "doubt_messages"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "thread_id"],
            ["doubt_threads.school_id", "doubt_threads.id"],
            name="fk_doubt_messages_school_thread",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "sender_user_id"],
            ["users.school_id", "users.id"],
            name="fk_doubt_messages_school_sender",
            ondelete="RESTRICT",
        ),
        Index(
            "ix_doubt_messages_thread_time",
            "school_id",
            "thread_id",
            text("created_at ASC"),
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    thread_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    sender_user_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    sender_role: Mapped[UserRole] = mapped_column(
        pg_enum(UserRole, "user_role"),
        nullable=False,
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    attachment_keys: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    ai_assisted_draft: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    human_verified: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
