"""Authentication tokens, onboarding invites, password resets, and rate-limit ORM models."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    CHAR,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import (
    ClientPlatform,
    InviteRole,
    PasswordResetChannel,
    RateLimitScope,
    pg_enum,
)
from app.models.mixins import CreatedAtMixin, UpdatedAtMixin, UUIDPrimaryKeyMixin


class EmailVerificationToken(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Single-use hashed token verifying initial school admin email ownership."""

    __tablename__ = "email_verification_tokens"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "user_id"],
            ["users.school_id", "users.id"],
            name="fk_email_verification_tokens_school_user",
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "token_hash",
            name="uq_email_verification_tokens_token_hash",
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    token_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    attempt_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    max_attempts: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=5,
        server_default=text("5"),
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class Invite(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Onboarding invite links and short contact-less student activation codes."""

    __tablename__ = "invites"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "invited_by_id"],
            ["users.school_id", "users.id"],
            name="fk_invites_school_inviter",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "target_user_id"],
            ["users.school_id", "users.id"],
            name="fk_invites_school_target",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("token_hash", name="uq_invites_token_hash"),
        Index(
            "ix_invites_school_status",
            "school_id",
            "role",
            "accepted_at",
            "expires_at",
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    target_user_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    role: Mapped[InviteRole] = mapped_column(pg_enum(InviteRole, "invite_role"), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    token_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    attempt_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    max_attempts: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=5,
        server_default=text("5"),
    )
    invited_by_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class RefreshToken(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Hash-only refresh token family tracking for rotation and reuse detection."""

    __tablename__ = "refresh_tokens"
    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_refresh_tokens_user",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["school_id", "user_id"],
            ["users.school_id", "users.id"],
            name="fk_refresh_tokens_school_user",
            ondelete="CASCADE",
        ),
        UniqueConstraint("token_hash", name="uq_refresh_tokens_hash"),
        Index("ix_refresh_tokens_family", "family_id"),
        Index("ix_refresh_tokens_user_active", "user_id", "revoked_at", "expires_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    school_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    family_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    token_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    replaced_by_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(
            "refresh_tokens.id",
            name="fk_refresh_tokens_replaced_by",
            ondelete="SET NULL",
        ),
        nullable=True,
    )
    client_platform: Mapped[ClientPlatform] = mapped_column(
        pg_enum(ClientPlatform, "client_platform"),
        nullable=False,
    )
    user_agent: Mapped[str | None] = mapped_column(String(512), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    revoked_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)


class PasswordResetToken(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Hashed self-service and assisted student password reset tokens."""

    __tablename__ = "password_reset_tokens"
    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_password_reset_user",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["school_id", "user_id"],
            ["users.school_id", "users.id"],
            name="fk_password_reset_school_user",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["school_id", "issued_by_id"],
            ["users.school_id", "users.id"],
            name="fk_password_reset_school_issuer",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("token_hash", name="uq_password_reset_token_hash"),
        Index("ix_password_reset_user", "user_id", "used_at", "revoked_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    school_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    token_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    delivery_channel: Mapped[PasswordResetChannel] = mapped_column(
        pg_enum(PasswordResetChannel, "password_reset_channel"),
        nullable=False,
    )
    issued_by_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    attempt_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    max_attempts: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=5,
        server_default=text("5"),
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class AuthRateLimit(UUIDPrimaryKeyMixin, UpdatedAtMixin, Base):
    """Database-backed rate-limit bucket partitioned by account, IP, or session."""

    __tablename__ = "auth_rate_limits"
    __table_args__ = (
        UniqueConstraint(
            "scope",
            "bucket_key",
            "endpoint",
            name="uq_auth_rate_limits_bucket",
        ),
        Index("ix_auth_rate_limits_locked_until", "locked_until"),
    )

    scope: Mapped[RateLimitScope] = mapped_column(
        pg_enum(RateLimitScope, "rate_limit_scope"),
        nullable=False,
    )
    bucket_key: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    endpoint: Mapped[str] = mapped_column(String(64), nullable=False)
    attempt_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    window_started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    locked_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
