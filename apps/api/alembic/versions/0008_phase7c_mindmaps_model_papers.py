"""Add Phase 7C mind_maps and prediction_model_papers tables with composite tenant FKs.

Revision ID: 0008_phase7c_mindmaps_model_papers
Revises: 0007_phase6d_fees_concerns_sla
Create Date: 2026-12-31 15:30:00.000000+00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op
from app.core.config import settings

revision: str = "0008_phase7c_mindmaps_model_papers"
down_revision: str | Sequence[str] | None = "0007_phase6d_fees_concerns_sla"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PHASE7C_OPERATIONAL_TABLES = (
    "mind_maps",
    "prediction_model_papers",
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
    """Create mind_maps, prediction_model_papers, new ai_task_type values, and app grants."""
    op.execute("ALTER TYPE ai_task_type ADD VALUE IF NOT EXISTS 'MIND_MAP'")
    op.execute(
        "ALTER TYPE ai_task_type ADD VALUE IF NOT EXISTS 'PREDICTION_MODEL_PAPER'"
    )

    op.create_table(
        "mind_maps",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("section_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("subject_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chapter_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column(
            "nodes_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "edges_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "ai_generated",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "human_verified",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("verified_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint("char_length(title) >= 2", name="ck_mind_maps_title_len"),
        sa.ForeignKeyConstraint(
            ["school_id", "section_id"],
            ["sections.school_id", "sections.id"],
            name="fk_mind_maps_school_section",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "subject_id"],
            ["subjects.school_id", "subjects.id"],
            name="fk_mind_maps_school_subject",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "chapter_id"],
            ["syllabus_chapters.school_id", "syllabus_chapters.id"],
            name="fk_mind_maps_school_chapter",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "created_by_id"],
            ["users.school_id", "users.id"],
            name="fk_mind_maps_school_creator",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "verified_by_id"],
            ["users.school_id", "users.id"],
            name="fk_mind_maps_school_verifier",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_mind_maps"),
    )
    op.create_index(
        "ix_mind_maps_school_chapter_verified",
        "mind_maps",
        ["school_id", "chapter_id", "human_verified"],
        unique=False,
    )
    op.create_index(
        "ix_mind_maps_school_section_verified",
        "mind_maps",
        ["school_id", "section_id", "human_verified"],
        unique=False,
    )

    op.create_table(
        "prediction_model_papers",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("section_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("subject_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column(
            "board_name",
            sa.String(length=80),
            server_default=sa.text("'General'"),
            nullable=False,
        ),
        sa.Column(
            "duration_minutes",
            sa.SmallInteger(),
            server_default=sa.text("45"),
            nullable=False,
        ),
        sa.Column("total_marks", sa.SmallInteger(), nullable=False),
        sa.Column(
            "practice_label",
            sa.String(length=64),
            server_default=sa.text("'Practice Draft \u2014 Teacher Verified'"),
            nullable=False,
        ),
        sa.Column(
            "weightage_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "paper_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "ai_generated",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "human_verified",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("verified_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint("char_length(title) >= 2", name="ck_pred_papers_title_len"),
        sa.CheckConstraint(
            "duration_minutes BETWEEN 5 AND 240",
            name="ck_pred_papers_duration",
        ),
        sa.CheckConstraint(
            "total_marks BETWEEN 1 AND 500",
            name="ck_pred_papers_total_marks",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "section_id"],
            ["sections.school_id", "sections.id"],
            name="fk_pred_papers_school_section",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "subject_id"],
            ["subjects.school_id", "subjects.id"],
            name="fk_pred_papers_school_subject",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "created_by_id"],
            ["users.school_id", "users.id"],
            name="fk_pred_papers_school_creator",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "verified_by_id"],
            ["users.school_id", "users.id"],
            name="fk_pred_papers_school_verifier",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_prediction_model_papers"),
    )
    op.create_index(
        "ix_pred_papers_school_subject_verified",
        "prediction_model_papers",
        ["school_id", "subject_id", "human_verified"],
        unique=False,
    )
    op.create_index(
        "ix_pred_papers_school_section_verified",
        "prediction_model_papers",
        ["school_id", "section_id", "human_verified"],
        unique=False,
    )

    app_role = _quoted_identifier(settings.app_db_user)
    for table_name in PHASE7C_OPERATIONAL_TABLES:
        quoted_table = _quoted_identifier(table_name)
        op.execute(f"REVOKE ALL ON TABLE public.{quoted_table} FROM PUBLIC;")
        op.execute(
            f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.{quoted_table} TO {app_role};"
        )


def downgrade() -> None:
    """Revert Phase 7C mind_maps and prediction_model_papers tables cleanly."""
    op.drop_index(
        "ix_pred_papers_school_section_verified",
        table_name="prediction_model_papers",
    )
    op.drop_index(
        "ix_pred_papers_school_subject_verified",
        table_name="prediction_model_papers",
    )
    op.drop_table("prediction_model_papers")

    op.drop_index("ix_mind_maps_school_section_verified", table_name="mind_maps")
    op.drop_index("ix_mind_maps_school_chapter_verified", table_name="mind_maps")
    op.drop_table("mind_maps")
    # PostgreSQL keeps unused enum values on ai_task_type safely across downgrades.
