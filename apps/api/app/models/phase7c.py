"""ORM models for teacher-reviewed concept mind maps and prediction practice papers.

This module owns the database schema for study studio content generated via the AI
gateway. Content here stays isolated from official exam assessments and report-card
marks so practice papers can never alter deterministic grade records.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    SmallInteger,
    String,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import CreatedAtMixin, UpdatedAtMixin, UUIDPrimaryKeyMixin


class MindMap(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Store a chapter concept map tied to one school, section, subject, and chapter.

    Part of the AI study studio flow: drafts are created with human_verified=False and
    remain hidden from students until an assigned teacher or school admin verifies them.
    """

    __tablename__ = "mind_maps"
    __table_args__ = (
        # Composite foreign keys (school_id, target_id) prevent linking a record from one
        # school to a section, subject, chapter, or user belonging to another school.
        ForeignKeyConstraint(
            ["school_id", "section_id"],
            ["sections.school_id", "sections.id"],
            name="fk_mind_maps_school_section",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "subject_id"],
            ["subjects.school_id", "subjects.id"],
            name="fk_mind_maps_school_subject",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "chapter_id"],
            ["syllabus_chapters.school_id", "syllabus_chapters.id"],
            name="fk_mind_maps_school_chapter",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "created_by_id"],
            ["users.school_id", "users.id"],
            name="fk_mind_maps_school_creator",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "verified_by_id"],
            ["users.school_id", "users.id"],
            name="fk_mind_maps_school_verifier",
            ondelete="RESTRICT",
        ),
        CheckConstraint("char_length(title) >= 2", name="ck_mind_maps_title_len"),
        Index(
            "ix_mind_maps_school_chapter_verified",
            "school_id",
            "chapter_id",
            "human_verified",
        ),
        Index(
            "ix_mind_maps_school_section_verified",
            "school_id",
            "section_id",
            "human_verified",
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    section_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    subject_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    chapter_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    nodes_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    edges_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    ai_generated: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    # AI drafts stay invisible to students until a teacher or admin explicitly verifies them.
    human_verified: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    created_by_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    verified_by_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PredictionModelPaper(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Store a weighted prediction practice paper tied to one school, section, and subject.

    Part of the board-neutral practice flow: each row is labeled as a teacher-verified
    practice draft and carries chapter weightage predictions plus question answer keys.
    Only rows with human_verified=True become visible to consented students.
    """

    __tablename__ = "prediction_model_papers"
    __table_args__ = (
        # Composite foreign keys keep every linked entity inside the same school tenant.
        ForeignKeyConstraint(
            ["school_id", "section_id"],
            ["sections.school_id", "sections.id"],
            name="fk_pred_papers_school_section",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "subject_id"],
            ["subjects.school_id", "subjects.id"],
            name="fk_pred_papers_school_subject",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "created_by_id"],
            ["users.school_id", "users.id"],
            name="fk_pred_papers_school_creator",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "verified_by_id"],
            ["users.school_id", "users.id"],
            name="fk_pred_papers_school_verifier",
            ondelete="RESTRICT",
        ),
        CheckConstraint("char_length(title) >= 2", name="ck_pred_papers_title_len"),
        CheckConstraint(
            "duration_minutes BETWEEN 5 AND 240",
            name="ck_pred_papers_duration",
        ),
        CheckConstraint("total_marks BETWEEN 1 AND 500", name="ck_pred_papers_total_marks"),
        Index(
            "ix_pred_papers_school_subject_verified",
            "school_id",
            "subject_id",
            "human_verified",
        ),
        Index(
            "ix_pred_papers_school_section_verified",
            "school_id",
            "section_id",
            "human_verified",
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    section_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    subject_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    board_name: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
        default="General",
        server_default=text("'General'"),
    )
    duration_minutes: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
        default=45,
        server_default=text("45"),
    )
    total_marks: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    # Default stays fixed on "Practice Draft — Teacher Verified" so students clearly distinguish
    # these revision papers from official school assessments.
    practice_label: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="Practice Draft — Teacher Verified",
        server_default=text("'Practice Draft — Teacher Verified'"),
    )
    weightage_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    paper_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    ai_generated: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    human_verified: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    created_by_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    verified_by_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
