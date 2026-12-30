"""Add Phase 6B homework assignments, submissions, and append-only doubt threads.

Revision ID: 0005_phase6b_homework_doubts
Revises: 0004_phase6a_ai_syllabus
Create Date: 2026-12-30 08:15:00.000000+00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op
from app.core.config import settings

revision: str = "0005_phase6b_homework_doubts"
down_revision: str | Sequence[str] | None = "0004_phase6a_ai_syllabus"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

HOMEWORK_STATUS_ENUM = postgresql.ENUM(
    "DRAFT",
    "PUBLISHED",
    "CLOSED",
    name="homework_status",
    create_type=False,
)
SUBMISSION_STATUS_ENUM = postgresql.ENUM(
    "SUBMITTED",
    "LATE",
    "GRADED",
    "NEEDS_REDO",
    name="submission_status",
    create_type=False,
)
DOUBT_STATUS_ENUM = postgresql.ENUM(
    "OPEN",
    "ANSWERED",
    "RESOLVED",
    name="doubt_status",
    create_type=False,
)
# Reuses existing user_role type created in revision 0001; never recreate or drop here.
USER_ROLE_ENUM = postgresql.ENUM(
    "SUPER_ADMIN",
    "SCHOOL_ADMIN",
    "TEACHER",
    "PARENT",
    "STUDENT",
    name="user_role",
    create_type=False,
)

ALL_PHASE6B_ENUMS = (
    HOMEWORK_STATUS_ENUM,
    SUBMISSION_STATUS_ENUM,
    DOUBT_STATUS_ENUM,
)

PHASE6B_OPERATIONAL_TABLES = (
    "homework_assignments",
    "homework_submissions",
    "doubt_threads",
)
PHASE6B_APPEND_ONLY_TABLES = ("doubt_messages",)


def _quoted_identifier(name: str) -> str:
    """Validate and quote a PostgreSQL identifier safely."""
    allowed = "abcdefghijklmnopqrstuvwxyz0123456789_"
    if not name or not (name[0].isascii() and (name[0].islower() or name[0] == "_")):
        raise ValueError(f"Unsafe PostgreSQL identifier: {name!r}")
    if not all(ch in allowed for ch in name):
        raise ValueError(f"Unsafe PostgreSQL identifier: {name!r}")
    return f'"{name}"'


def upgrade() -> None:
    """Create Phase 6B homework/doubt tables, composite FKs, triggers, and grants."""
    bind = op.get_bind()
    for enum_type in ALL_PHASE6B_ENUMS:
        enum_type.create(bind, checkfirst=True)

    # 1. homework_assignments
    op.create_table(
        "homework_assignments",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("section_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("subject_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("topic_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("max_marks", sa.SmallInteger(), nullable=True),
        sa.Column(
            "status",
            HOMEWORK_STATUS_ENUM,
            server_default=sa.text("'PUBLISHED'"),
            nullable=False,
        ),
        sa.Column(
            "attachment_keys",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=False),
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
            "max_marks IS NULL OR max_marks > 0",
            name="ck_homework_assignments_max_marks",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "section_id"],
            ["sections.school_id", "sections.id"],
            name="fk_hw_assign_school_section",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "subject_id"],
            ["subjects.school_id", "subjects.id"],
            name="fk_hw_assign_school_subject",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "topic_id"],
            ["syllabus_topics.school_id", "syllabus_topics.id"],
            name="fk_hw_assign_school_topic",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "created_by_id"],
            ["users.school_id", "users.id"],
            name="fk_hw_assign_school_creator",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_homework_assignments"),
        sa.UniqueConstraint("school_id", "id", name="uq_homework_assignments_school_id"),
    )
    op.create_index(
        "ix_homework_assignments_school_sec_due",
        "homework_assignments",
        ["school_id", "section_id", "due_at"],
        unique=False,
    )

    # 2. homework_submissions
    op.create_table(
        "homework_submissions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("homework_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("student_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "status",
            SUBMISSION_STATUS_ENUM,
            server_default=sa.text("'SUBMITTED'"),
            nullable=False,
        ),
        sa.Column("submission_text", sa.Text(), nullable=True),
        sa.Column(
            "attachment_keys",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("score", sa.SmallInteger(), nullable=True),
        sa.Column("teacher_feedback", sa.String(length=500), nullable=True),
        sa.Column("graded_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("graded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reminder_sent_at", sa.DateTime(timezone=True), nullable=True),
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
            "score IS NULL OR score >= 0",
            name="ck_homework_submissions_score",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "homework_id"],
            ["homework_assignments.school_id", "homework_assignments.id"],
            name="fk_hw_sub_school_hw",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["users.school_id", "users.id"],
            name="fk_hw_sub_school_student",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "graded_by_id"],
            ["users.school_id", "users.id"],
            name="fk_hw_sub_school_grader",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_homework_submissions"),
        sa.UniqueConstraint("school_id", "id", name="uq_homework_submissions_school_id"),
        sa.UniqueConstraint(
            "school_id",
            "homework_id",
            "student_id",
            name="uq_homework_submissions_student_hw",
        ),
    )
    op.create_index(
        "ix_homework_submissions_school_student",
        "homework_submissions",
        ["school_id", "student_id", "submitted_at"],
        unique=False,
    )

    # 3. doubt_threads
    op.create_table(
        "doubt_threads",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("section_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("subject_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chapter_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("topic_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("student_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("assigned_teacher_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column(
            "status",
            DOUBT_STATUS_ENUM,
            server_default=sa.text("'OPEN'"),
            nullable=False,
        ),
        sa.Column("ai_draft_suggestion", sa.Text(), nullable=True),
        sa.Column("ai_draft_generated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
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
            ["school_id", "section_id"],
            ["sections.school_id", "sections.id"],
            name="fk_doubt_threads_school_section",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "subject_id"],
            ["subjects.school_id", "subjects.id"],
            name="fk_doubt_threads_school_subject",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "chapter_id"],
            ["syllabus_chapters.school_id", "syllabus_chapters.id"],
            name="fk_doubt_threads_school_chapter",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "topic_id"],
            ["syllabus_topics.school_id", "syllabus_topics.id"],
            name="fk_doubt_threads_school_topic",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["users.school_id", "users.id"],
            name="fk_doubt_threads_school_student",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "assigned_teacher_id"],
            ["users.school_id", "users.id"],
            name="fk_doubt_threads_school_teacher",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_doubt_threads"),
        sa.UniqueConstraint("school_id", "id", name="uq_doubt_threads_school_id"),
    )
    op.create_index(
        "ix_doubt_threads_school_status_created",
        "doubt_threads",
        ["school_id", "status", sa.text("created_at DESC")],
        unique=False,
    )
    op.create_index(
        "ix_doubt_threads_school_student",
        "doubt_threads",
        ["school_id", "student_id", sa.text("created_at DESC")],
        unique=False,
    )

    # 4. doubt_messages (append-only conversation history)
    op.create_table(
        "doubt_messages",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("thread_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sender_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sender_role", USER_ROLE_ENUM, nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "attachment_keys",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "ai_assisted_draft",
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
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "thread_id"],
            ["doubt_threads.school_id", "doubt_threads.id"],
            name="fk_doubt_messages_school_thread",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "sender_user_id"],
            ["users.school_id", "users.id"],
            name="fk_doubt_messages_school_sender",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_doubt_messages"),
    )
    op.create_index(
        "ix_doubt_messages_thread_time",
        "doubt_messages",
        ["school_id", "thread_id", sa.text("created_at ASC")],
        unique=False,
    )

    for table_name in PHASE6B_APPEND_ONLY_TABLES:
        op.execute(
            f"""
            CREATE TRIGGER trg_{table_name}_prevent_row_mutation
            BEFORE UPDATE OR DELETE ON public.{table_name}
            FOR EACH ROW EXECUTE FUNCTION prevent_append_only_mutation();
            """
        )
        op.execute(
            f"""
            CREATE TRIGGER trg_{table_name}_prevent_truncate
            BEFORE TRUNCATE ON public.{table_name}
            FOR EACH STATEMENT EXECUTE FUNCTION prevent_append_only_mutation();
            """
        )

    app_role = _quoted_identifier(settings.app_db_user)
    for table_name in PHASE6B_OPERATIONAL_TABLES:
        quoted_table = _quoted_identifier(table_name)
        op.execute(f"REVOKE ALL ON TABLE public.{quoted_table} FROM PUBLIC;")
        op.execute(
            f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.{quoted_table} TO {app_role};"
        )
    for table_name in PHASE6B_APPEND_ONLY_TABLES:
        quoted_table = _quoted_identifier(table_name)
        op.execute(f"REVOKE ALL ON TABLE public.{quoted_table} FROM PUBLIC;")
        op.execute(f"GRANT SELECT, INSERT ON TABLE public.{quoted_table} TO {app_role};")


def downgrade() -> None:
    """Revert Phase 6B triggers, tables, indexes, and enum types cleanly."""
    for table_name in PHASE6B_APPEND_ONLY_TABLES:
        op.execute(
            f"DROP TRIGGER IF EXISTS trg_{table_name}_prevent_truncate ON public.{table_name};"
        )
        op.execute(
            f"DROP TRIGGER IF EXISTS trg_{table_name}_prevent_row_mutation "
            f"ON public.{table_name};"
        )

    op.drop_index("ix_doubt_messages_thread_time", table_name="doubt_messages")
    op.drop_table("doubt_messages")

    op.drop_index("ix_doubt_threads_school_student", table_name="doubt_threads")
    op.drop_index("ix_doubt_threads_school_status_created", table_name="doubt_threads")
    op.drop_table("doubt_threads")

    op.drop_index("ix_homework_submissions_school_student", table_name="homework_submissions")
    op.drop_table("homework_submissions")

    op.drop_index("ix_homework_assignments_school_sec_due", table_name="homework_assignments")
    op.drop_table("homework_assignments")

    bind = op.get_bind()
    for enum_type in reversed(ALL_PHASE6B_ENUMS):
        enum_type.drop(bind, checkfirst=True)
