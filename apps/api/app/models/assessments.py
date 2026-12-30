"""ORM models for question bank, quizzes, question papers, assessments, and marks."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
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
from app.models.enums import (
    AssessmentType,
    PaperApprovalStatus,
    PublishStatus,
    QuestionDifficulty,
    QuestionType,
    QuizAttemptStatus,
    QuizType,
    pg_enum,
)
from app.models.mixins import CreatedAtMixin, UpdatedAtMixin, UUIDPrimaryKeyMixin


class QuestionBankItem(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Reusable curriculum question scoped to a school, class, and subject."""

    __tablename__ = "question_bank_items"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "class_id"],
            ["classes.school_id", "classes.id"],
            name="fk_question_bank_school_class",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "subject_id"],
            ["subjects.school_id", "subjects.id"],
            name="fk_question_bank_school_subject",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "chapter_id"],
            ["syllabus_chapters.school_id", "syllabus_chapters.id"],
            name="fk_question_bank_school_chapter",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "created_by_id"],
            ["users.school_id", "users.id"],
            name="fk_question_bank_school_creator",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "verified_by_id"],
            ["users.school_id", "users.id"],
            name="fk_question_bank_school_verifier",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("school_id", "id", name="uq_question_bank_school_id"),
        CheckConstraint("marks > 0", name="ck_question_bank_marks_positive"),
        Index(
            "ix_question_bank_filter",
            "school_id",
            "class_id",
            "subject_id",
            "difficulty",
            "human_verified",
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    class_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    subject_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    chapter_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    question_type: Mapped[QuestionType] = mapped_column(
        pg_enum(QuestionType, "question_type"),
        nullable=False,
    )
    difficulty: Mapped[QuestionDifficulty] = mapped_column(
        pg_enum(QuestionDifficulty, "question_difficulty"),
        nullable=False,
    )
    marks: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    prompt_text: Mapped[str] = mapped_column(Text, nullable=False)
    options_json: Mapped[list[dict[str, str]] | None] = mapped_column(JSONB, nullable=True)
    correct_answer_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    explanation_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_generated: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    # AI-drafted items default to false so students cannot receive unverified questions.
    human_verified: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    created_by_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    verified_by_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )


class Quiz(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Section-scoped daily or lesson comprehension quiz bound to one academic year."""

    __tablename__ = "quizzes"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "academic_year_id", "section_id"],
            ["sections.school_id", "sections.academic_year_id", "sections.id"],
            name="fk_quizzes_school_year_section",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "subject_id"],
            ["subjects.school_id", "subjects.id"],
            name="fk_quizzes_school_subject",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "topic_id"],
            ["syllabus_topics.school_id", "syllabus_topics.id"],
            name="fk_quizzes_school_topic",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "created_by_id"],
            ["users.school_id", "users.id"],
            name="fk_quizzes_school_creator",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("school_id", "id", name="uq_quizzes_school_id"),
        Index("ix_quizzes_school_sec_date", "school_id", "section_id", "quiz_date"),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    section_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    subject_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    topic_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    quiz_type: Mapped[QuizType] = mapped_column(
        pg_enum(QuizType, "quiz_type"),
        nullable=False,
        default=QuizType.DAILY_QUIZ,
        server_default=text("'DAILY_QUIZ'"),
    )
    quiz_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[PublishStatus] = mapped_column(
        pg_enum(PublishStatus, "publish_status"),
        nullable=False,
        default=PublishStatus.DRAFT,
        server_default=text("'DRAFT'"),
    )
    created_by_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class QuizQuestion(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Ordered link attaching verified question bank items to a quiz."""

    __tablename__ = "quiz_questions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "quiz_id"],
            ["quizzes.school_id", "quizzes.id"],
            name="fk_quiz_questions_school_quiz",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "question_id"],
            ["question_bank_items.school_id", "question_bank_items.id"],
            name="fk_quiz_questions_school_question",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("school_id", "quiz_id", "sequence_no", name="uq_quiz_questions_order"),
        UniqueConstraint("school_id", "quiz_id", "question_id", name="uq_quiz_questions_unique"),
        CheckConstraint(
            "sequence_no > 0 AND (marks_override IS NULL OR marks_override > 0)",
            name="ck_quiz_questions_positive",
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    quiz_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    question_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    sequence_no: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    marks_override: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)


class QuizAttempt(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Idempotent per-student attempt and server-computed score for a published quiz."""

    __tablename__ = "quiz_attempts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "quiz_id"],
            ["quizzes.school_id", "quizzes.id"],
            name="fk_quiz_attempts_school_quiz",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["users.school_id", "users.id"],
            name="fk_quiz_attempts_school_student",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("school_id", "quiz_id", "student_id", name="uq_quiz_attempts_student"),
        Index(
            "uq_quiz_attempts_idempotency",
            "school_id",
            "quiz_id",
            "student_id",
            "client_request_id",
            unique=True,
            postgresql_where=text("client_request_id IS NOT NULL"),
        ),
        CheckConstraint(
            "auto_score IS NULL OR auto_score >= 0",
            name="ck_quiz_attempts_scores",
        ),
        CheckConstraint(
            "max_score IS NULL OR max_score > 0",
            name="ck_quiz_attempts_max_score",
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    quiz_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    student_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    answers_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )
    auto_score: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    max_score: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    status: Mapped[QuizAttemptStatus] = mapped_column(
        pg_enum(QuizAttemptStatus, "quiz_attempt_status"),
        nullable=False,
        default=QuizAttemptStatus.IN_PROGRESS,
        server_default=text("'IN_PROGRESS'"),
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    client_request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)


class QuestionPaper(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Difficulty-balanced exam paper drafted by a teacher and reviewed by School Admin."""

    __tablename__ = "question_papers"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "academic_year_id", "section_id"],
            ["sections.school_id", "sections.academic_year_id", "sections.id"],
            name="fk_question_papers_school_year_section",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "subject_id"],
            ["subjects.school_id", "subjects.id"],
            name="fk_question_papers_school_subject",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "created_by_id"],
            ["users.school_id", "users.id"],
            name="fk_question_papers_school_creator",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "reviewed_by_id"],
            ["users.school_id", "users.id"],
            name="fk_question_papers_school_reviewer",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("school_id", "id", name="uq_question_papers_school_id"),
        CheckConstraint(
            "total_marks > 0 AND easy_marks >= 0 AND medium_marks >= 0 AND hard_marks >= 0 "
            "AND (easy_marks + medium_marks + hard_marks) = total_marks",
            name="ck_question_papers_marks_split",
        ),
        Index("ix_question_papers_school_status", "school_id", "status"),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    section_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    subject_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    total_marks: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    easy_marks: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    medium_marks: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    hard_marks: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    status: Mapped[PaperApprovalStatus] = mapped_column(
        pg_enum(PaperApprovalStatus, "paper_approval_status"),
        nullable=False,
        default=PaperApprovalStatus.DRAFT,
        server_default=text("'DRAFT'"),
    )
    ai_assisted: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    created_by_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_note: Mapped[str | None] = mapped_column(String(500), nullable=True)


class QuestionPaperItem(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Ordered question item belonging to a question paper with assigned marks."""

    __tablename__ = "question_paper_items"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "paper_id"],
            ["question_papers.school_id", "question_papers.id"],
            name="fk_question_paper_items_school_paper",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "question_id"],
            ["question_bank_items.school_id", "question_bank_items.id"],
            name="fk_question_paper_items_school_question",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("school_id", "paper_id", "sequence_no", name="uq_paper_items_order"),
        UniqueConstraint("school_id", "paper_id", "question_id", name="uq_paper_items_unique"),
        CheckConstraint("sequence_no > 0 AND marks > 0", name="ck_paper_items_positive"),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    paper_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    question_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    sequence_no: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    marks: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    section_label: Mapped[str | None] = mapped_column(String(32), nullable=True)


class Assessment(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Versioned graded assessment for a section and subject within one academic year."""

    __tablename__ = "assessments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "academic_year_id", "section_id"],
            ["sections.school_id", "sections.academic_year_id", "sections.id"],
            name="fk_assessments_school_year_section",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "subject_id"],
            ["subjects.school_id", "subjects.id"],
            name="fk_assessments_school_subject",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "created_by_id"],
            ["users.school_id", "users.id"],
            name="fk_assessments_school_creator",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "published_by_id"],
            ["users.school_id", "users.id"],
            name="fk_assessments_school_publisher",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("school_id", "id", name="uq_assessments_school_id"),
        UniqueConstraint(
            "school_id",
            "academic_year_id",
            "section_id",
            "subject_id",
            "name",
            name="uq_assessments_name",
        ),
        CheckConstraint(
            "max_marks > 0 AND pass_marks >= 0 AND pass_marks <= max_marks AND version >= 1",
            name="ck_assessments_marks",
        ),
        Index("ix_assessments_school_sec_term", "school_id", "section_id", "term_label"),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    section_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    subject_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    term_label: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    assessment_type: Mapped[AssessmentType] = mapped_column(
        pg_enum(AssessmentType, "assessment_type"),
        nullable=False,
    )
    assessment_date: Mapped[date] = mapped_column(Date, nullable=False)
    max_marks: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    pass_marks: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    status: Mapped[PublishStatus] = mapped_column(
        pg_enum(PublishStatus, "publish_status"),
        nullable=False,
        default=PublishStatus.DRAFT,
        server_default=text("'DRAFT'"),
    )
    created_by_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    published_by_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1"),
    )


class StudentMark(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Per-student score or absence record under optimistic locking for one assessment."""

    __tablename__ = "student_marks"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "assessment_id"],
            ["assessments.school_id", "assessments.id"],
            name="fk_student_marks_school_assessment",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["users.school_id", "users.id"],
            name="fk_student_marks_school_student",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "entered_by_id"],
            ["users.school_id", "users.id"],
            name="fk_student_marks_school_entered_by",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "updated_by_id"],
            ["users.school_id", "users.id"],
            name="fk_student_marks_school_updated_by",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "school_id",
            "assessment_id",
            "student_id",
            name="uq_student_marks_unique",
        ),
        CheckConstraint(
            "(is_absent = true AND marks_obtained IS NULL) OR "
            "(is_absent = false AND marks_obtained >= 0)",
            name="ck_student_marks_absent_or_score",
        ),
        CheckConstraint("version >= 1", name="ck_student_marks_version"),
        Index("ix_student_marks_school_student", "school_id", "student_id"),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    assessment_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    student_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    marks_obtained: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    is_absent: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    remarks: Mapped[str | None] = mapped_column(String(300), nullable=True)
    entered_by_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    updated_by_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1"),
    )


class ReportCardNote(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Term-level teacher home-support guidance shared on Parent Report Card views."""

    __tablename__ = "report_card_notes"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "academic_year_id"],
            ["academic_years.school_id", "academic_years.id"],
            name="fk_report_card_notes_school_year",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["users.school_id", "users.id"],
            name="fk_report_card_notes_school_student",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "author_teacher_id"],
            ["users.school_id", "users.id"],
            name="fk_report_card_notes_school_author",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "school_id",
            "academic_year_id",
            "student_id",
            "term_label",
            name="uq_report_card_notes_unique",
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    student_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    term_label: Mapped[str] = mapped_column(String(40), nullable=False)
    help_at_home_tip: Mapped[str] = mapped_column(Text, nullable=False)
    strength_label: Mapped[str | None] = mapped_column(String(64), nullable=True)
    author_teacher_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
