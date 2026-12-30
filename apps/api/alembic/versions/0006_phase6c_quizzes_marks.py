"""Add Phase 6C question bank, quizzes, question papers, marks, and study hint flag.

Revision ID: 0006_phase6c_quizzes_marks
Revises: 0005_phase6b_homework_doubts
Create Date: 2026-12-30 10:30:00.000000+00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op
from app.core.config import settings

revision: str = "0006_phase6c_quizzes_marks"
down_revision: str | Sequence[str] | None = "0005_phase6b_homework_doubts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

QUESTION_TYPE_ENUM = postgresql.ENUM(
    "MCQ",
    "SHORT_ANSWER",
    "FILL_BLANK",
    "LONG_ANSWER",
    name="question_type",
    create_type=False,
)
QUESTION_DIFFICULTY_ENUM = postgresql.ENUM(
    "EASY",
    "MEDIUM",
    "HARD",
    name="question_difficulty",
    create_type=False,
)
QUIZ_TYPE_ENUM = postgresql.ENUM(
    "DAILY_QUIZ",
    "LESSON_QUIZ",
    name="quiz_type",
    create_type=False,
)
QUIZ_ATTEMPT_STATUS_ENUM = postgresql.ENUM(
    "IN_PROGRESS",
    "SUBMITTED",
    name="quiz_attempt_status",
    create_type=False,
)
PUBLISH_STATUS_ENUM = postgresql.ENUM(
    "DRAFT",
    "PUBLISHED",
    "LOCKED",
    name="publish_status",
    create_type=False,
)
PAPER_APPROVAL_STATUS_ENUM = postgresql.ENUM(
    "DRAFT",
    "SUBMITTED_FOR_APPROVAL",
    "APPROVED",
    "ARCHIVED",
    name="paper_approval_status",
    create_type=False,
)
ASSESSMENT_TYPE_ENUM = postgresql.ENUM(
    "UNIT_TEST",
    "TERM_EXAM",
    "LAB",
    name="assessment_type",
    create_type=False,
)

ALL_PHASE6C_ENUMS = (
    QUESTION_TYPE_ENUM,
    QUESTION_DIFFICULTY_ENUM,
    QUIZ_TYPE_ENUM,
    QUIZ_ATTEMPT_STATUS_ENUM,
    PUBLISH_STATUS_ENUM,
    PAPER_APPROVAL_STATUS_ENUM,
    ASSESSMENT_TYPE_ENUM,
)

PHASE6C_TABLES = (
    "question_bank_items",
    "quizzes",
    "quiz_questions",
    "quiz_attempts",
    "question_papers",
    "question_paper_items",
    "assessments",
    "student_marks",
    "report_card_notes",
)


def _quoted_identifier(name: str) -> str:
    """Validate and quote a PostgreSQL identifier safely."""
    allowed = "abcdefghijklmnopqrstuvwxyz0123456789_"
    if not name or not (name[0].isascii() and (name[0].islower() or name[0] == "_")):
        raise ValueError(f"Unsafe PostgreSQL identifier: {name!r}")
    if not all(ch in allowed for ch in name):
        raise ValueError(f"Unsafe PostgreSQL identifier: {name!r}")
    return f'"{name}"'


def upgrade() -> None:
    """Add Study Mode opt-in flag, Phase 6C enums/tables, composite FKs, and grants."""
    bind = op.get_bind()
    for enum_type in ALL_PHASE6C_ENUMS:
        enum_type.create(bind, checkfirst=True)

    # Keep AI study hints disabled until explicitly enabled per school alongside parent consent.
    op.add_column(
        "schools",
        sa.Column(
            "ai_study_hints_enabled",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )

    # 1. question_bank_items
    op.create_table(
        "question_bank_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("class_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("subject_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chapter_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("question_type", QUESTION_TYPE_ENUM, nullable=False),
        sa.Column("difficulty", QUESTION_DIFFICULTY_ENUM, nullable=False),
        sa.Column("marks", sa.SmallInteger(), nullable=False),
        sa.Column("prompt_text", sa.Text(), nullable=False),
        sa.Column("options_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("correct_answer_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("explanation_text", sa.Text(), nullable=True),
        sa.Column(
            "ai_generated",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "human_verified",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("verified_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("marks > 0", name="ck_question_bank_marks_positive"),
        sa.ForeignKeyConstraint(
            ["school_id", "class_id"],
            ["classes.school_id", "classes.id"],
            name="fk_question_bank_school_class",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "subject_id"],
            ["subjects.school_id", "subjects.id"],
            name="fk_question_bank_school_subject",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "chapter_id"],
            ["syllabus_chapters.school_id", "syllabus_chapters.id"],
            name="fk_question_bank_school_chapter",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "created_by_id"],
            ["users.school_id", "users.id"],
            name="fk_question_bank_school_creator",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "verified_by_id"],
            ["users.school_id", "users.id"],
            name="fk_question_bank_school_verifier",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_question_bank_items"),
        sa.UniqueConstraint("school_id", "id", name="uq_question_bank_school_id"),
    )
    op.create_index(
        "ix_question_bank_filter",
        "question_bank_items",
        ["school_id", "class_id", "subject_id", "difficulty", "human_verified"],
        unique=False,
    )

    # 2. quizzes
    op.create_table(
        "quizzes",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("academic_year_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("section_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("subject_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("topic_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column(
            "quiz_type",
            QUIZ_TYPE_ENUM,
            server_default=sa.text("'DAILY_QUIZ'"),
            nullable=False,
        ),
        sa.Column("quiz_date", sa.Date(), nullable=False),
        sa.Column(
            "status",
            PUBLISH_STATUS_ENUM,
            server_default=sa.text("'DRAFT'"),
            nullable=False,
        ),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "academic_year_id", "section_id"],
            ["sections.school_id", "sections.academic_year_id", "sections.id"],
            name="fk_quizzes_school_year_section",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "subject_id"],
            ["subjects.school_id", "subjects.id"],
            name="fk_quizzes_school_subject",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "topic_id"],
            ["syllabus_topics.school_id", "syllabus_topics.id"],
            name="fk_quizzes_school_topic",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "created_by_id"],
            ["users.school_id", "users.id"],
            name="fk_quizzes_school_creator",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_quizzes"),
        sa.UniqueConstraint("school_id", "id", name="uq_quizzes_school_id"),
    )
    op.create_index(
        "ix_quizzes_school_sec_date",
        "quizzes",
        ["school_id", "section_id", "quiz_date"],
        unique=False,
    )

    # 3. quiz_questions
    op.create_table(
        "quiz_questions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("quiz_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("question_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sequence_no", sa.SmallInteger(), nullable=False),
        sa.Column("marks_override", sa.SmallInteger(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "sequence_no > 0 AND (marks_override IS NULL OR marks_override > 0)",
            name="ck_quiz_questions_positive",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "quiz_id"],
            ["quizzes.school_id", "quizzes.id"],
            name="fk_quiz_questions_school_quiz",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "question_id"],
            ["question_bank_items.school_id", "question_bank_items.id"],
            name="fk_quiz_questions_school_question",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_quiz_questions"),
        sa.UniqueConstraint("school_id", "quiz_id", "sequence_no", name="uq_quiz_questions_order"),
        sa.UniqueConstraint("school_id", "quiz_id", "question_id", name="uq_quiz_questions_unique"),
    )

    # 4. quiz_attempts
    op.create_table(
        "quiz_attempts",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("quiz_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("student_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "answers_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("auto_score", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column("max_score", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column(
            "status",
            QUIZ_ATTEMPT_STATUS_ENUM,
            server_default=sa.text("'IN_PROGRESS'"),
            nullable=False,
        ),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("client_request_id", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "auto_score IS NULL OR auto_score >= 0",
            name="ck_quiz_attempts_scores",
        ),
        sa.CheckConstraint(
            "max_score IS NULL OR max_score > 0",
            name="ck_quiz_attempts_max_score",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "quiz_id"],
            ["quizzes.school_id", "quizzes.id"],
            name="fk_quiz_attempts_school_quiz",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["users.school_id", "users.id"],
            name="fk_quiz_attempts_school_student",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_quiz_attempts"),
        sa.UniqueConstraint("school_id", "quiz_id", "student_id", name="uq_quiz_attempts_student"),
    )
    op.create_index(
        "uq_quiz_attempts_idempotency",
        "quiz_attempts",
        ["school_id", "quiz_id", "student_id", "client_request_id"],
        unique=True,
        postgresql_where=sa.text("client_request_id IS NOT NULL"),
    )

    # 5. question_papers
    op.create_table(
        "question_papers",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("academic_year_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("section_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("subject_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("total_marks", sa.SmallInteger(), nullable=False),
        sa.Column("easy_marks", sa.SmallInteger(), nullable=False),
        sa.Column("medium_marks", sa.SmallInteger(), nullable=False),
        sa.Column("hard_marks", sa.SmallInteger(), nullable=False),
        sa.Column(
            "status",
            PAPER_APPROVAL_STATUS_ENUM,
            server_default=sa.text("'DRAFT'"),
            nullable=False,
        ),
        sa.Column(
            "ai_assisted",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reviewed_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_note", sa.String(length=500), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "total_marks > 0 AND easy_marks >= 0 AND medium_marks >= 0 AND hard_marks >= 0 "
            "AND (easy_marks + medium_marks + hard_marks) = total_marks",
            name="ck_question_papers_marks_split",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "academic_year_id", "section_id"],
            ["sections.school_id", "sections.academic_year_id", "sections.id"],
            name="fk_question_papers_school_year_section",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "subject_id"],
            ["subjects.school_id", "subjects.id"],
            name="fk_question_papers_school_subject",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "created_by_id"],
            ["users.school_id", "users.id"],
            name="fk_question_papers_school_creator",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "reviewed_by_id"],
            ["users.school_id", "users.id"],
            name="fk_question_papers_school_reviewer",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_question_papers"),
        sa.UniqueConstraint("school_id", "id", name="uq_question_papers_school_id"),
    )
    op.create_index(
        "ix_question_papers_school_status",
        "question_papers",
        ["school_id", "status"],
        unique=False,
    )

    # 6. question_paper_items
    op.create_table(
        "question_paper_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("paper_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("question_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sequence_no", sa.SmallInteger(), nullable=False),
        sa.Column("marks", sa.SmallInteger(), nullable=False),
        sa.Column("section_label", sa.String(length=32), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("sequence_no > 0 AND marks > 0", name="ck_paper_items_positive"),
        sa.ForeignKeyConstraint(
            ["school_id", "paper_id"],
            ["question_papers.school_id", "question_papers.id"],
            name="fk_question_paper_items_school_paper",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "question_id"],
            ["question_bank_items.school_id", "question_bank_items.id"],
            name="fk_question_paper_items_school_question",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_question_paper_items"),
        sa.UniqueConstraint("school_id", "paper_id", "sequence_no", name="uq_paper_items_order"),
        sa.UniqueConstraint("school_id", "paper_id", "question_id", name="uq_paper_items_unique"),
    )

    # 7. assessments
    op.create_table(
        "assessments",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("academic_year_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("section_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("subject_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("term_label", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("assessment_type", ASSESSMENT_TYPE_ENUM, nullable=False),
        sa.Column("assessment_date", sa.Date(), nullable=False),
        sa.Column("max_marks", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("pass_marks", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column(
            "status",
            PUBLISH_STATUS_ENUM,
            server_default=sa.text("'DRAFT'"),
            nullable=False,
        ),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("published_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "max_marks > 0 AND pass_marks >= 0 AND pass_marks <= max_marks AND version >= 1",
            name="ck_assessments_marks",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "academic_year_id", "section_id"],
            ["sections.school_id", "sections.academic_year_id", "sections.id"],
            name="fk_assessments_school_year_section",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "subject_id"],
            ["subjects.school_id", "subjects.id"],
            name="fk_assessments_school_subject",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "created_by_id"],
            ["users.school_id", "users.id"],
            name="fk_assessments_school_creator",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "published_by_id"],
            ["users.school_id", "users.id"],
            name="fk_assessments_school_publisher",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_assessments"),
        sa.UniqueConstraint("school_id", "id", name="uq_assessments_school_id"),
        sa.UniqueConstraint(
            "school_id",
            "academic_year_id",
            "section_id",
            "subject_id",
            "name",
            name="uq_assessments_name",
        ),
    )
    op.create_index(
        "ix_assessments_school_sec_term",
        "assessments",
        ["school_id", "section_id", "term_label"],
        unique=False,
    )

    # 8. student_marks
    op.create_table(
        "student_marks",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("assessment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("student_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("marks_obtained", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column(
            "is_absent",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("remarks", sa.String(length=300), nullable=True),
        sa.Column("entered_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(is_absent = true AND marks_obtained IS NULL) OR "
            "(is_absent = false AND marks_obtained >= 0)",
            name="ck_student_marks_absent_or_score",
        ),
        sa.CheckConstraint("version >= 1", name="ck_student_marks_version"),
        sa.ForeignKeyConstraint(
            ["school_id", "assessment_id"],
            ["assessments.school_id", "assessments.id"],
            name="fk_student_marks_school_assessment",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["users.school_id", "users.id"],
            name="fk_student_marks_school_student",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "entered_by_id"],
            ["users.school_id", "users.id"],
            name="fk_student_marks_school_entered_by",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "updated_by_id"],
            ["users.school_id", "users.id"],
            name="fk_student_marks_school_updated_by",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_student_marks"),
        sa.UniqueConstraint(
            "school_id",
            "assessment_id",
            "student_id",
            name="uq_student_marks_unique",
        ),
    )
    op.create_index(
        "ix_student_marks_school_student",
        "student_marks",
        ["school_id", "student_id"],
        unique=False,
    )

    # 9. report_card_notes
    op.create_table(
        "report_card_notes",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("academic_year_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("student_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("term_label", sa.String(length=40), nullable=False),
        sa.Column("help_at_home_tip", sa.Text(), nullable=False),
        sa.Column("strength_label", sa.String(length=64), nullable=True),
        sa.Column("author_teacher_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "academic_year_id"],
            ["academic_years.school_id", "academic_years.id"],
            name="fk_report_card_notes_school_year",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["users.school_id", "users.id"],
            name="fk_report_card_notes_school_student",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "author_teacher_id"],
            ["users.school_id", "users.id"],
            name="fk_report_card_notes_school_author",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_report_card_notes"),
        sa.UniqueConstraint(
            "school_id",
            "academic_year_id",
            "student_id",
            "term_label",
            name="uq_report_card_notes_unique",
        ),
    )

    app_role = _quoted_identifier(settings.app_db_user)
    for table_name in PHASE6C_TABLES:
        quoted_table = _quoted_identifier(table_name)
        op.execute(f"REVOKE ALL ON TABLE public.{quoted_table} FROM PUBLIC;")
        op.execute(
            f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.{quoted_table} TO {app_role};"
        )


def downgrade() -> None:
    """Revert Phase 6C tables, indexes, study hints flag, and enum types cleanly."""
    op.drop_table("report_card_notes")

    op.drop_index("ix_student_marks_school_student", table_name="student_marks")
    op.drop_table("student_marks")

    op.drop_index("ix_assessments_school_sec_term", table_name="assessments")
    op.drop_table("assessments")

    op.drop_table("question_paper_items")

    op.drop_index("ix_question_papers_school_status", table_name="question_papers")
    op.drop_table("question_papers")

    op.drop_index("uq_quiz_attempts_idempotency", table_name="quiz_attempts")
    op.drop_table("quiz_attempts")

    op.drop_table("quiz_questions")

    op.drop_index("ix_quizzes_school_sec_date", table_name="quizzes")
    op.drop_table("quizzes")

    op.drop_index("ix_question_bank_filter", table_name="question_bank_items")
    op.drop_table("question_bank_items")

    op.drop_column("schools", "ai_study_hints_enabled")

    bind = op.get_bind()
    for enum_type in reversed(ALL_PHASE6C_ENUMS):
        enum_type.drop(bind, checkfirst=True)
