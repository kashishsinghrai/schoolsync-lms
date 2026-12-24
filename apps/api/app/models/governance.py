"""Append-only governance ledgers for parental consent and audit logs."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import ForeignKey, ForeignKeyConstraint, Index, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import ConsentCaptureChannel, ConsentStatus, ConsentType, pg_enum
from app.models.mixins import CreatedAtMixin, UUIDPrimaryKeyMixin


class ParentConsent(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Append-only ledger of parent consent grants and revocations per student."""

    __tablename__ = "parent_consents"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "parent_id", "student_id"],
            [
                "parent_students.school_id",
                "parent_students.parent_id",
                "parent_students.student_id",
            ],
            name="fk_parent_consents_link",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "recorded_by_id"],
            ["users.school_id", "users.id"],
            name="fk_parent_consents_recorder",
            ondelete="RESTRICT",
        ),
        Index(
            "ix_parent_consents_latest",
            "school_id",
            "student_id",
            "parent_id",
            "consent_type",
            text("created_at DESC"),
            text("id DESC"),
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    parent_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    student_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    consent_type: Mapped[ConsentType] = mapped_column(
        pg_enum(ConsentType, "consent_type"),
        nullable=False,
    )
    consent_version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[ConsentStatus] = mapped_column(
        pg_enum(ConsentStatus, "consent_status"),
        nullable=False,
    )
    captured_via: Mapped[ConsentCaptureChannel] = mapped_column(
        pg_enum(ConsentCaptureChannel, "consent_capture_channel"),
        nullable=False,
    )
    recorded_by_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)


class AuditLog(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Append-only audit trail recording security, governance, and academic mutations."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_school_time", "school_id", "created_at"),
        Index("ix_audit_logs_entity", "entity_type", "entity_id"),
        Index("ix_audit_logs_action_time", "action", "created_at"),
    )

    school_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("schools.id", name="fk_audit_logs_school_id", ondelete="RESTRICT"),
        nullable=True,
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", name="fk_audit_logs_actor_user_id", ondelete="RESTRICT"),
        nullable=True,
    )
    actor_role: Mapped[str | None] = mapped_column(String(32), nullable=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(512), nullable=True)
    before_state: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    after_state: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
