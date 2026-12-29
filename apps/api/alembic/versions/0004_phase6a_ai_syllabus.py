"""Phase 6A subjects, calendar shifts, syllabus lessons, resources, and AI gateway logs.

Revision ID: 0004_phase6a_ai_syllabus
Revises: 0003_tz_cutoff_monotonic_guard
Create Date: 2026-12-29 20:15:00.000000+00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op
from app.core.config import settings

# revision identifiers, used by Alembic.
revision: str = "0004_phase6a_ai_syllabus"
down_revision: str | Sequence[str] | None = "0003_tz_cutoff_monotonic_guard"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CALENDAR_EVENT_TYPE_ENUM = postgresql.ENUM(
    "HOLIDAY",
    "PTM",
    "TEACHER_LEAVE",
    "EXAM_DAY",
    name="calendar_event_type",
    create_type=False,
)
SYLLABUS_STATUS_ENUM = postgresql.ENUM(
    "PLANNED",
    "IN_PROGRESS",
    "COMPLETED",
    "SHIFTED",
    name="syllabus_status",
    create_type=False,
)
LEARNING_RESOURCE_TYPE_ENUM = postgresql.ENUM(
    "VIDEO",
    "NOTES",
    "GUIDE",
    name="learning_resource_type",
    create_type=False,
)
RESOURCE_APPROVAL_STATUS_ENUM = postgresql.ENUM(
    "SUGGESTED",
    "APPROVED",
    "SKIPPED",
    name="resource_approval_status",
    create_type=False,
)
LESSON_UNDERSTANDING_LEVEL_ENUM = postgresql.ENUM(
    "UNDERSTOOD",
    "PARTLY",
    "NEEDS_HELP",
    name="lesson_understanding_level",
    create_type=False,
)
AI_TASK_TYPE_ENUM = postgresql.ENUM(
    "DOUBT_DRAFT",
    "QUIZ_GENERATE",
    "QUESTION_PAPER",
    "LESSON_SUMMARY",
    "STUDY_HINT",
    name="ai_task_type",
    create_type=False,
)

ALL_PHASE6A_ENUMS = (
    CALENDAR_EVENT_TYPE_ENUM,
    SYLLABUS_STATUS_ENUM,
    LEARNING_RESOURCE_TYPE_ENUM,
    RESOURCE_APPROVAL_STATUS_ENUM,
    LESSON_UNDERSTANDING_LEVEL_ENUM,
    AI_TASK_TYPE_ENUM,
)

PHASE6A_OPERATIONAL_TABLES = (
    "subjects",
    "section_subject_assignments",
    "calendar_events",
    "syllabus_chapters",
    "syllabus_topics",
    "learning_resources",
    "lesson_checks",
)
PHASE6A_APPEND_ONLY_TABLES = ("ai_generation_logs",)


def _quoted_identifier(name: str) -> str:
    """Validate and quote a PostgreSQL identifier safely."""
    allowed = "abcdefghijklmnopqrstuvwxyz0123456789_"
    if not name or not (name[0].isascii() and (name[0].islower() or name[0] == "_")):
        raise ValueError(f"Unsafe PostgreSQL identifier: {name!r}")
    if not all(ch in allowed for ch in name):
        raise ValueError(f"Unsafe PostgreSQL identifier: {name!r}")
    return f'"{name}"'


def upgrade() -> None:
    """Create Phase 6A syllabus/AI Gateway tables, triggers, constraints, and runtime grants."""
    bind = op.get_bind()
    for enum_type in ALL_PHASE6A_ENUMS:
        enum_type.create(bind, checkfirst=True)

    # 1. subjects
    op.create_table(
        "subjects",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=24), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column(
            "is_active",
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
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["school_id"],
            ["schools.id"],
            name="fk_subjects_school_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_subjects"),
        sa.UniqueConstraint("school_id", "id", name="uq_subjects_school_id"),
        sa.UniqueConstraint("school_id", "code", name="uq_subjects_school_code"),
        sa.UniqueConstraint("school_id", "name", name="uq_subjects_school_name"),
    )

    # 2. section_subject_assignments
    op.create_table(
        "section_subject_assignments",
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
        sa.Column("teacher_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("weekly_periods", sa.SmallInteger(), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("assigned_by_id", postgresql.UUID(as_uuid=True), nullable=False),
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
            "weekly_periods BETWEEN 1 AND 40",
            name="ck_sec_subj_weekly_periods",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "academic_year_id", "section_id"],
            ["sections.school_id", "sections.academic_year_id", "sections.id"],
            name="fk_sec_subj_school_year_section",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "subject_id"],
            ["subjects.school_id", "subjects.id"],
            name="fk_sec_subj_school_subject",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "teacher_id"],
            ["users.school_id", "users.id"],
            name="fk_sec_subj_school_teacher",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "assigned_by_id"],
            ["users.school_id", "users.id"],
            name="fk_sec_subj_school_actor",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_section_subject_assignments"),
    )
    op.create_index(
        "uq_sec_subj_active",
        "section_subject_assignments",
        ["school_id", "section_id", "subject_id"],
        unique=True,
        postgresql_where=sa.text("is_active = true"),
    )
    op.create_index(
        "ix_sec_subj_teacher_active",
        "section_subject_assignments",
        ["school_id", "teacher_id", "is_active"],
        unique=False,
    )

    # 3. calendar_events
    op.create_table(
        "calendar_events",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("academic_year_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_date", sa.Date(), nullable=False),
        sa.Column("event_type", CALENDAR_EVENT_TYPE_ENUM, nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("section_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("teacher_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "affects_syllabus",
            sa.Boolean(),
            server_default=sa.text("true"),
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
        sa.ForeignKeyConstraint(
            ["school_id", "academic_year_id"],
            ["academic_years.school_id", "academic_years.id"],
            name="fk_cal_events_school_year",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "academic_year_id", "section_id"],
            ["sections.school_id", "sections.academic_year_id", "sections.id"],
            name="fk_cal_events_school_year_section",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "teacher_id"],
            ["users.school_id", "users.id"],
            name="fk_cal_events_school_teacher",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "created_by_id"],
            ["users.school_id", "users.id"],
            name="fk_cal_events_school_actor",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_calendar_events"),
    )
    op.create_index(
        "ix_calendar_events_school_year_date",
        "calendar_events",
        ["school_id", "academic_year_id", "event_date"],
        unique=False,
    )

    # 4. syllabus_chapters
    op.create_table(
        "syllabus_chapters",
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
        sa.Column("term_label", sa.String(length=48), nullable=False),
        sa.Column("sequence_no", sa.SmallInteger(), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("planned_periods", sa.SmallInteger(), nullable=False),
        sa.Column("planned_start_date", sa.Date(), nullable=False),
        sa.Column("planned_end_date", sa.Date(), nullable=False),
        sa.Column("shifted_end_date", sa.Date(), nullable=True),
        sa.Column(
            "pending_shift_days",
            sa.SmallInteger(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "approved_shift_days",
            sa.SmallInteger(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("actual_completed_date", sa.Date(), nullable=True),
        sa.Column(
            "status",
            SYLLABUS_STATUS_ENUM,
            server_default=sa.text("'PLANNED'"),
            nullable=False,
        ),
        sa.Column(
            "substitute_requested",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("parent_notified_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint("sequence_no > 0", name="ck_syllabus_chapters_seq"),
        sa.CheckConstraint("planned_periods > 0", name="ck_syllabus_chapters_periods"),
        sa.CheckConstraint(
            "planned_end_date >= planned_start_date",
            name="ck_syllabus_chapter_dates",
        ),
        sa.CheckConstraint("pending_shift_days >= 0", name="ck_syllabus_chapters_pending_shift"),
        sa.CheckConstraint("approved_shift_days >= 0", name="ck_syllabus_chapters_approved_shift"),
        sa.ForeignKeyConstraint(
            ["school_id", "academic_year_id", "section_id"],
            ["sections.school_id", "sections.academic_year_id", "sections.id"],
            name="fk_syl_chapters_school_year_section",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "subject_id"],
            ["subjects.school_id", "subjects.id"],
            name="fk_syl_chapters_school_subject",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_syllabus_chapters"),
        sa.UniqueConstraint("school_id", "id", name="uq_syllabus_chapters_school_id"),
        sa.UniqueConstraint(
            "school_id",
            "section_id",
            "subject_id",
            "sequence_no",
            name="uq_syllabus_chapters_order",
        ),
    )

    # 5. syllabus_topics
    op.create_table(
        "syllabus_topics",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chapter_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sequence_no", sa.SmallInteger(), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("planned_date", sa.Date(), nullable=False),
        sa.Column("shifted_date", sa.Date(), nullable=True),
        sa.Column("taught_date", sa.Date(), nullable=True),
        sa.Column(
            "periods_spent",
            sa.SmallInteger(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "status",
            SYLLABUS_STATUS_ENUM,
            server_default=sa.text("'PLANNED'"),
            nullable=False,
        ),
        sa.Column("summary_notes", sa.Text(), nullable=True),
        sa.Column(
            "summary_shared",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("marked_by_id", postgresql.UUID(as_uuid=True), nullable=True),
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
        sa.CheckConstraint("sequence_no > 0", name="ck_syllabus_topics_seq"),
        sa.CheckConstraint("periods_spent >= 0", name="ck_syllabus_topics_periods_spent"),
        sa.ForeignKeyConstraint(
            ["school_id", "chapter_id"],
            ["syllabus_chapters.school_id", "syllabus_chapters.id"],
            name="fk_syl_topics_school_chapter",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "marked_by_id"],
            ["users.school_id", "users.id"],
            name="fk_syl_topics_school_marker",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_syllabus_topics"),
        sa.UniqueConstraint("school_id", "id", name="uq_syllabus_topics_school_id"),
        sa.UniqueConstraint(
            "school_id",
            "chapter_id",
            "sequence_no",
            name="uq_syllabus_topics_order",
        ),
    )

    # 6. learning_resources
    op.create_table(
        "learning_resources",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chapter_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("topic_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("resource_type", LEARNING_RESOURCE_TYPE_ENUM, nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("provider_label", sa.String(length=80), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column("content_url", sa.String(length=512), nullable=True),
        sa.Column("content_markdown", sa.Text(), nullable=True),
        sa.Column(
            "approval_status",
            RESOURCE_APPROVAL_STATUS_ENUM,
            server_default=sa.text("'SUGGESTED'"),
            nullable=False,
        ),
        sa.Column(
            "ai_generated",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("approved_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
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
            "duration_seconds IS NULL OR duration_seconds > 0",
            name="ck_learning_resources_duration",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "chapter_id"],
            ["syllabus_chapters.school_id", "syllabus_chapters.id"],
            name="fk_learn_res_school_chapter",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "topic_id"],
            ["syllabus_topics.school_id", "syllabus_topics.id"],
            name="fk_learn_res_school_topic",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "created_by_id"],
            ["users.school_id", "users.id"],
            name="fk_learn_res_school_creator",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "approved_by_id"],
            ["users.school_id", "users.id"],
            name="fk_learn_res_school_approver",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_learning_resources"),
        sa.UniqueConstraint("school_id", "id", name="uq_learning_resources_school_id"),
    )
    op.create_index(
        "ix_learning_resources_chapter_status",
        "learning_resources",
        ["school_id", "chapter_id", "approval_status"],
        unique=False,
    )

    # 7. lesson_checks
    op.create_table(
        "lesson_checks",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("topic_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("student_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("understanding_level", LESSON_UNDERSTANDING_LEVEL_ENUM, nullable=False),
        sa.Column("tricky_note", sa.String(length=500), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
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
            ["school_id", "topic_id"],
            ["syllabus_topics.school_id", "syllabus_topics.id"],
            name="fk_lesson_checks_school_topic",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["users.school_id", "users.id"],
            name="fk_lesson_checks_school_student",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_lesson_checks"),
        sa.UniqueConstraint(
            "school_id",
            "topic_id",
            "student_id",
            name="uq_lesson_checks_student_topic",
        ),
    )

    # 8. ai_generation_logs (append-only PII-free ledger)
    op.create_table(
        "ai_generation_logs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_role", sa.String(length=24), nullable=False),
        sa.Column("task_type", AI_TASK_TYPE_ENUM, nullable=False),
        sa.Column("provider_name", sa.String(length=32), nullable=False),
        sa.Column("model_name", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column(
            "pii_stripped_fields",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('SUCCESS', 'FALLBACK', 'REJECTED')",
            name="ck_ai_gen_logs_status",
        ),
        sa.CheckConstraint(
            "latency_ms >= 0 AND pii_stripped_fields >= 0",
            name="ck_ai_gen_logs_counts",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "actor_user_id"],
            ["users.school_id", "users.id"],
            name="fk_ai_gen_logs_school_actor",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ai_generation_logs"),
    )
    op.create_index(
        "ix_ai_generation_logs_school_time",
        "ai_generation_logs",
        ["school_id", sa.text("created_at DESC")],
        unique=False,
    )

    # Reuse the shared append-only trigger created in revision 0001 to block mutation/truncation.
    for table_name in PHASE6A_APPEND_ONLY_TABLES:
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
    for table_name in PHASE6A_OPERATIONAL_TABLES:
        quoted_table = _quoted_identifier(table_name)
        op.execute(f"REVOKE ALL ON TABLE public.{quoted_table} FROM PUBLIC;")
        op.execute(
            f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.{quoted_table} TO {app_role};"
        )
    for table_name in PHASE6A_APPEND_ONLY_TABLES:
        quoted_table = _quoted_identifier(table_name)
        op.execute(f"REVOKE ALL ON TABLE public.{quoted_table} FROM PUBLIC;")
        op.execute(f"GRANT SELECT, INSERT ON TABLE public.{quoted_table} TO {app_role};")


def downgrade() -> None:
    """Revert Phase 6A triggers, tables, indexes, and enum types cleanly."""
    for table_name in PHASE6A_APPEND_ONLY_TABLES:
        op.execute(
            f"DROP TRIGGER IF EXISTS trg_{table_name}_prevent_truncate ON public.{table_name};"
        )
        op.execute(
            f"DROP TRIGGER IF EXISTS trg_{table_name}_prevent_row_mutation "
            f"ON public.{table_name};"
        )

    op.drop_index("ix_ai_generation_logs_school_time", table_name="ai_generation_logs")
    op.drop_table("ai_generation_logs")

    op.drop_table("lesson_checks")

    op.drop_index("ix_learning_resources_chapter_status", table_name="learning_resources")
    op.drop_table("learning_resources")

    op.drop_table("syllabus_topics")
    op.drop_table("syllabus_chapters")

    op.drop_index("ix_calendar_events_school_year_date", table_name="calendar_events")
    op.drop_table("calendar_events")

    op.drop_index("ix_sec_subj_teacher_active", table_name="section_subject_assignments")
    op.drop_index("uq_sec_subj_active", table_name="section_subject_assignments")
    op.drop_table("section_subject_assignments")

    op.drop_table("subjects")

    bind = op.get_bind()
    for enum_type in reversed(ALL_PHASE6A_ENUMS):
        enum_type.drop(bind, checkfirst=True)
