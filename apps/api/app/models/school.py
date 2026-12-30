"""School tenant ORM model."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import SchoolStatus, pg_enum
from app.models.mixins import CreatedAtMixin, UpdatedAtMixin, UUIDPrimaryKeyMixin


class School(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """School tenant root entity gated by email verification and SUPER_ADMIN approval."""

    __tablename__ = "schools"
    __table_args__ = (
        Index(
            "uq_schools_code_active",
            "code",
            unique=True,
            postgresql_where=text("status <> 'REJECTED'"),
        ),
        Index("ix_schools_status", "status"),
        Index("ix_schools_verification_expiry", "status", "verification_expires_at"),
    )

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    board: Mapped[str | None] = mapped_column(String(64), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # Validated IANA zone so daily future-date and teacher edit cutoffs use local school time.
    timezone: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="Asia/Kolkata",
        server_default=text("'Asia/Kolkata'"),
    )
    # Monotonic floor recording the latest attendance_date whose teacher cutoff already elapsed
    # prior to a timezone change so switching westward never reopens closed historical dates.
    teacher_cutoff_floor_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )
    # Opt-in flag enabling Student Study Mode AI hints per school alongside DATA_PROCESSING consent.
    ai_study_hints_enabled: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    status: Mapped[SchoolStatus] = mapped_column(
        pg_enum(SchoolStatus, "school_status"),
        nullable=False,
        default=SchoolStatus.PENDING_APPROVAL,
        server_default=text("'PENDING_APPROVAL'"),
    )
    verification_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    identity_verified_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_by_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(
            "users.id",
            name="fk_schools_approved_by_id",
            use_alter=True,
            ondelete="RESTRICT",
        ),
        nullable=True,
    )
    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
