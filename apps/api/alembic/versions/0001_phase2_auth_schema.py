"""Initial Phase 2 auth, multi-tenant identity, consent, and audit schema.

Revision ID: 0001_phase2_auth_schema
Revises:
Create Date: 2026-12-25 03:30:00.000000+00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op
from app.core.config import settings

# revision identifiers, used by Alembic.
revision: str = "0001_phase2_auth_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHOOL_STATUS_ENUM = postgresql.ENUM(
    "PENDING_APPROVAL",
    "APPROVED",
    "REJECTED",
    "SUSPENDED",
    name="school_status",
    create_type=False,
)
USER_ROLE_ENUM = postgresql.ENUM(
    "SUPER_ADMIN",
    "SCHOOL_ADMIN",
    "TEACHER",
    "PARENT",
    "STUDENT",
    name="user_role",
    create_type=False,
)
RELATIONSHIP_TYPE_ENUM = postgresql.ENUM(
    "MOTHER",
    "FATHER",
    "GUARDIAN",
    name="relationship_type",
    create_type=False,
)
LINK_STATUS_ENUM = postgresql.ENUM(
    "ACTIVE",
    "REVOKED",
    name="link_status",
    create_type=False,
)
CONSENT_TYPE_ENUM = postgresql.ENUM(
    "DATA_PROCESSING",
    "ATTENDANCE_CARD",
    "COMMUNICATIONS",
    name="consent_type",
    create_type=False,
)
CONSENT_STATUS_ENUM = postgresql.ENUM(
    "GRANTED",
    "REVOKED",
    name="consent_status",
    create_type=False,
)
CONSENT_CAPTURE_CHANNEL_ENUM = postgresql.ENUM(
    "MOBILE_APP",
    "WEB_PORTAL",
    "ADMIN_OFFLINE_FORM",
    name="consent_capture_channel",
    create_type=False,
)
INVITE_ROLE_ENUM = postgresql.ENUM(
    "SCHOOL_ADMIN",
    "TEACHER",
    "PARENT",
    "STUDENT",
    name="invite_role",
    create_type=False,
)
CLIENT_PLATFORM_ENUM = postgresql.ENUM(
    "WEB",
    "MOBILE",
    name="client_platform",
    create_type=False,
)
PASSWORD_RESET_CHANNEL_ENUM = postgresql.ENUM(
    "EMAIL",
    "ADMIN_ASSISTED",
    "PARENT_ASSISTED",
    name="password_reset_channel",
    create_type=False,
)
RATE_LIMIT_SCOPE_ENUM = postgresql.ENUM(
    "IP",
    "ACCOUNT",
    "SESSION",
    name="rate_limit_scope",
    create_type=False,
)

ALL_ENUMS = (
    SCHOOL_STATUS_ENUM,
    USER_ROLE_ENUM,
    RELATIONSHIP_TYPE_ENUM,
    LINK_STATUS_ENUM,
    CONSENT_TYPE_ENUM,
    CONSENT_STATUS_ENUM,
    CONSENT_CAPTURE_CHANNEL_ENUM,
    INVITE_ROLE_ENUM,
    CLIENT_PLATFORM_ENUM,
    PASSWORD_RESET_CHANNEL_ENUM,
    RATE_LIMIT_SCOPE_ENUM,
)

OPERATIONAL_TABLES = (
    "schools",
    "users",
    "student_profiles",
    "parent_students",
    "email_verification_tokens",
    "invites",
    "refresh_tokens",
    "password_reset_tokens",
    "auth_rate_limits",
)

APPEND_ONLY_TABLES = (
    "parent_consents",
    "audit_logs",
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
    """Create Phase 2 tables, constraints, triggers, and runtime role grants."""
    bind = op.get_bind()
    for enum_type in ALL_ENUMS:
        enum_type.create(bind, checkfirst=True)

    # 1.1 schools (approved_by_id FK is added after users to resolve circular dependency)
    op.create_table(
        "schools",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("board", sa.String(length=64), nullable=True),
        sa.Column("city", sa.String(length=100), nullable=True),
        sa.Column("state", sa.String(length=100), nullable=True),
        sa.Column(
            "status",
            SCHOOL_STATUS_ENUM,
            nullable=False,
            server_default=sa.text("'PENDING_APPROVAL'"),
        ),
        sa.Column("verification_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("identity_verified_note", sa.Text(), nullable=True),
        sa.Column("approved_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_schools"),
    )
    # Unique only for non-rejected schools so rejected or expired registrations free the code.
    op.create_index(
        "uq_schools_code_active",
        "schools",
        ["code"],
        unique=True,
        postgresql_where=sa.text("status <> 'REJECTED'"),
    )
    op.create_index("ix_schools_status", "schools", ["status"], unique=False)
    op.create_index(
        "ix_schools_verification_expiry",
        "schools",
        ["status", "verification_expires_at"],
        unique=False,
    )

    # 1.2 users
    op.create_table(
        "users",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("role", USER_ROLE_ENUM, nullable=False),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("phone", sa.String(length=20), nullable=True),
        sa.Column("username", sa.String(length=64), nullable=True),
        sa.Column("password_hash", sa.Text(), nullable=True),
        sa.Column(
            "token_version",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "must_change_password",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "(role = 'SUPER_ADMIN' AND school_id IS NULL AND email IS NOT NULL) OR "
            "(role <> 'SUPER_ADMIN' AND school_id IS NOT NULL)",
            name="ck_users_super_admin_school",
        ),
        sa.CheckConstraint(
            "email IS NOT NULL OR phone IS NOT NULL OR username IS NOT NULL",
            name="ck_users_login_identifier",
        ),
        sa.ForeignKeyConstraint(
            ["school_id"],
            ["schools.id"],
            name="fk_users_school_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        # Exposes (school_id, id) so child tables enforce same-school FKs inside PostgreSQL.
        sa.UniqueConstraint("school_id", "id", name="uq_users_school_id_id"),
    )
    op.create_index(
        "uq_users_super_admin_email",
        "users",
        ["email"],
        unique=True,
        postgresql_where=sa.text("role = 'SUPER_ADMIN' AND email IS NOT NULL"),
    )
    op.create_index(
        "uq_users_super_admin_phone",
        "users",
        ["phone"],
        unique=True,
        postgresql_where=sa.text("role = 'SUPER_ADMIN' AND phone IS NOT NULL"),
    )
    # Exempt STUDENT rows so siblings can share guardian contacts without blocking enrollment.
    op.create_index(
        "uq_users_school_role_email",
        "users",
        ["school_id", "role", "email"],
        unique=True,
        postgresql_where=sa.text(
            "school_id IS NOT NULL AND email IS NOT NULL AND role <> 'STUDENT'"
        ),
    )
    op.create_index(
        "uq_users_school_role_phone",
        "users",
        ["school_id", "role", "phone"],
        unique=True,
        postgresql_where=sa.text(
            "school_id IS NOT NULL AND phone IS NOT NULL AND role <> 'STUDENT'"
        ),
    )
    op.create_index(
        "uq_users_school_username",
        "users",
        ["school_id", "username"],
        unique=True,
        postgresql_where=sa.text("school_id IS NOT NULL AND username IS NOT NULL"),
    )
    op.create_index("ix_users_school_role", "users", ["school_id", "role"], unique=False)

    # Complete circular FK after users exists.
    op.create_foreign_key(
        "fk_schools_approved_by_id",
        "schools",
        "users",
        ["approved_by_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    # 1.4 student_profiles
    op.create_table(
        "student_profiles",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("admission_number", sa.String(length=64), nullable=False),
        sa.Column("student_card_code", sa.String(length=64), nullable=False),
        sa.Column("grade_level", sa.SmallInteger(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "user_id"],
            ["users.school_id", "users.id"],
            name="fk_student_profiles_school_user",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_student_profiles"),
        sa.UniqueConstraint("user_id", name="uq_student_profiles_user_id"),
        sa.UniqueConstraint(
            "school_id",
            "admission_number",
            name="uq_student_profiles_school_admission",
        ),
        sa.UniqueConstraint("student_card_code", name="uq_student_profiles_card_code"),
        sa.UniqueConstraint("school_id", "id", name="uq_student_profiles_school_id"),
    )
    op.create_index(
        "ix_student_profiles_school_id",
        "student_profiles",
        ["school_id"],
        unique=False,
    )

    # 1.5 parent_students
    op.create_table(
        "parent_students",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("parent_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("student_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("relationship_type", RELATIONSHIP_TYPE_ENUM, nullable=False),
        sa.Column(
            "status",
            LINK_STATUS_ENUM,
            nullable=False,
            server_default=sa.text("'ACTIVE'"),
        ),
        sa.Column("verified_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("parent_id <> student_id", name="ck_parent_not_same_user"),
        sa.ForeignKeyConstraint(
            ["school_id"],
            ["schools.id"],
            name="fk_parent_students_school",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "parent_id"],
            ["users.school_id", "users.id"],
            name="fk_parent_students_parent",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["users.school_id", "users.id"],
            name="fk_parent_students_student",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "verified_by_id"],
            ["users.school_id", "users.id"],
            name="fk_parent_students_verifier",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_parent_students"),
        sa.UniqueConstraint(
            "school_id",
            "parent_id",
            "student_id",
            name="uq_parent_students_link",
        ),
    )
    op.create_index(
        "ix_parent_students_parent",
        "parent_students",
        ["school_id", "parent_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_parent_students_student",
        "parent_students",
        ["school_id", "student_id", "status"],
        unique=False,
    )

    # 1.6 parent_consents (append-only)
    op.create_table(
        "parent_consents",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("parent_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("student_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("consent_type", CONSENT_TYPE_ENUM, nullable=False),
        sa.Column("consent_version", sa.String(length=32), nullable=False),
        sa.Column("status", CONSENT_STATUS_ENUM, nullable=False),
        sa.Column("captured_via", CONSENT_CAPTURE_CHANNEL_ENUM, nullable=False),
        sa.Column("recorded_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("ip_address", sa.String(length=45), nullable=True),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "parent_id", "student_id"],
            [
                "parent_students.school_id",
                "parent_students.parent_id",
                "parent_students.student_id",
            ],
            name="fk_parent_consents_link",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "recorded_by_id"],
            ["users.school_id", "users.id"],
            name="fk_parent_consents_recorder",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_parent_consents"),
    )
    op.create_index(
        "ix_parent_consents_latest",
        "parent_consents",
        [
            "school_id",
            "student_id",
            "parent_id",
            "consent_type",
            sa.text("created_at DESC"),
            sa.text("id DESC"),
        ],
        unique=False,
    )

    # 1.7 email_verification_tokens
    op.create_table(
        "email_verification_tokens",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token_hash", sa.CHAR(length=64), nullable=False),
        sa.Column(
            "attempt_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "max_attempts",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("5"),
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "user_id"],
            ["users.school_id", "users.id"],
            name="fk_email_verification_tokens_school_user",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_email_verification_tokens"),
        sa.UniqueConstraint(
            "token_hash",
            name="uq_email_verification_tokens_token_hash",
        ),
    )

    # 1.8 invites
    op.create_table(
        "invites",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("target_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("role", INVITE_ROLE_ENUM, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("phone", sa.String(length=20), nullable=True),
        sa.Column("token_hash", sa.CHAR(length=64), nullable=False),
        sa.Column(
            "attempt_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "max_attempts",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("5"),
        ),
        sa.Column("invited_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "invited_by_id"],
            ["users.school_id", "users.id"],
            name="fk_invites_school_inviter",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "target_user_id"],
            ["users.school_id", "users.id"],
            name="fk_invites_school_target",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_invites"),
        sa.UniqueConstraint("token_hash", name="uq_invites_token_hash"),
    )
    op.create_index(
        "ix_invites_school_status",
        "invites",
        ["school_id", "role", "accepted_at", "expires_at"],
        unique=False,
    )

    # 1.9 refresh_tokens
    op.create_table(
        "refresh_tokens",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("family_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token_hash", sa.CHAR(length=64), nullable=False),
        sa.Column("replaced_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("client_platform", CLIENT_PLATFORM_ENUM, nullable=False),
        sa.Column("user_agent", sa.String(length=512), nullable=True),
        sa.Column("ip_address", sa.String(length=45), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_reason", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["replaced_by_id"],
            ["refresh_tokens.id"],
            name="fk_refresh_tokens_replaced_by",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_refresh_tokens_user",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "user_id"],
            ["users.school_id", "users.id"],
            name="fk_refresh_tokens_school_user",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_refresh_tokens"),
        sa.UniqueConstraint("token_hash", name="uq_refresh_tokens_hash"),
    )
    op.create_index("ix_refresh_tokens_family", "refresh_tokens", ["family_id"], unique=False)
    op.create_index(
        "ix_refresh_tokens_user_active",
        "refresh_tokens",
        ["user_id", "revoked_at", "expires_at"],
        unique=False,
    )

    # 1.10 password_reset_tokens
    op.create_table(
        "password_reset_tokens",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("token_hash", sa.CHAR(length=64), nullable=False),
        sa.Column("delivery_channel", PASSWORD_RESET_CHANNEL_ENUM, nullable=False),
        sa.Column("issued_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "attempt_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "max_attempts",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("5"),
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_password_reset_user",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "user_id"],
            ["users.school_id", "users.id"],
            name="fk_password_reset_school_user",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "issued_by_id"],
            ["users.school_id", "users.id"],
            name="fk_password_reset_school_issuer",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_password_reset_tokens"),
        sa.UniqueConstraint("token_hash", name="uq_password_reset_token_hash"),
    )
    op.create_index(
        "ix_password_reset_user",
        "password_reset_tokens",
        ["user_id", "used_at", "revoked_at"],
        unique=False,
    )

    # 1.11 auth_rate_limits
    op.create_table(
        "auth_rate_limits",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("scope", RATE_LIMIT_SCOPE_ENUM, nullable=False),
        sa.Column("bucket_key", sa.CHAR(length=64), nullable=False),
        sa.Column("endpoint", sa.String(length=64), nullable=False),
        sa.Column(
            "attempt_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "window_started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_auth_rate_limits"),
        sa.UniqueConstraint(
            "scope",
            "bucket_key",
            "endpoint",
            name="uq_auth_rate_limits_bucket",
        ),
    )
    op.create_index(
        "ix_auth_rate_limits_locked_until",
        "auth_rate_limits",
        ["locked_until"],
        unique=False,
    )

    # 1.12 audit_logs (append-only)
    op.create_table(
        "audit_logs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_role", sa.String(length=32), nullable=True),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.Column("ip_address", sa.String(length=45), nullable=True),
        sa.Column("user_agent", sa.String(length=512), nullable=True),
        sa.Column("before_state", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("after_state", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["school_id"],
            ["schools.id"],
            name="fk_audit_logs_school_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name="fk_audit_logs_actor_user_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_audit_logs"),
    )
    op.create_index(
        "ix_audit_logs_school_time",
        "audit_logs",
        ["school_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_audit_logs_entity",
        "audit_logs",
        ["entity_type", "entity_id"],
        unique=False,
    )
    op.create_index(
        "ix_audit_logs_action_time",
        "audit_logs",
        ["action", "created_at"],
        unique=False,
    )

    # Triggers enforce append-only immutability on ledgers even against privileged sessions,
    # while runtime grants restrict schoolsync_app to SELECT and INSERT only.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_append_only_mutation()
        RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION '% is append-only; % is not allowed', TG_TABLE_NAME, TG_OP;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    for table_name in APPEND_ONLY_TABLES:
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

    # Least-privilege table grants for the non-owner runtime database role.
    app_role = _quoted_identifier(settings.app_db_user)
    for table_name in OPERATIONAL_TABLES:
        quoted_table = _quoted_identifier(table_name)
        op.execute(f"REVOKE ALL ON TABLE public.{quoted_table} FROM PUBLIC;")
        op.execute(
            f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.{quoted_table} TO {app_role};"
        )
    for table_name in APPEND_ONLY_TABLES:
        quoted_table = _quoted_identifier(table_name)
        op.execute(f"REVOKE ALL ON TABLE public.{quoted_table} FROM PUBLIC;")
        op.execute(f"GRANT SELECT, INSERT ON TABLE public.{quoted_table} TO {app_role};")


def downgrade() -> None:
    """Revert Phase 2 triggers, functions, tables, and enum types."""
    for table_name in APPEND_ONLY_TABLES:
        op.execute(
            f"DROP TRIGGER IF EXISTS trg_{table_name}_prevent_truncate ON public.{table_name};"
        )
        op.execute(
            f"DROP TRIGGER IF EXISTS trg_{table_name}_prevent_row_mutation "
            f"ON public.{table_name};"
        )
    op.execute("DROP FUNCTION IF EXISTS prevent_append_only_mutation();")

    op.drop_index("ix_audit_logs_action_time", table_name="audit_logs")
    op.drop_index("ix_audit_logs_entity", table_name="audit_logs")
    op.drop_index("ix_audit_logs_school_time", table_name="audit_logs")
    op.drop_table("audit_logs")

    op.drop_index("ix_auth_rate_limits_locked_until", table_name="auth_rate_limits")
    op.drop_table("auth_rate_limits")

    op.drop_index("ix_password_reset_user", table_name="password_reset_tokens")
    op.drop_table("password_reset_tokens")

    op.drop_index("ix_refresh_tokens_user_active", table_name="refresh_tokens")
    op.drop_index("ix_refresh_tokens_family", table_name="refresh_tokens")
    op.drop_table("refresh_tokens")

    op.drop_index("ix_invites_school_status", table_name="invites")
    op.drop_table("invites")

    op.drop_table("email_verification_tokens")

    op.drop_index("ix_parent_consents_latest", table_name="parent_consents")
    op.drop_table("parent_consents")

    op.drop_index("ix_parent_students_student", table_name="parent_students")
    op.drop_index("ix_parent_students_parent", table_name="parent_students")
    op.drop_table("parent_students")

    op.drop_index("ix_student_profiles_school_id", table_name="student_profiles")
    op.drop_table("student_profiles")

    op.drop_constraint("fk_schools_approved_by_id", "schools", type_="foreignkey")

    op.drop_index("ix_users_school_role", table_name="users")
    op.drop_index("uq_users_school_username", table_name="users")
    op.drop_index("uq_users_school_role_phone", table_name="users")
    op.drop_index("uq_users_school_role_email", table_name="users")
    op.drop_index("uq_users_super_admin_phone", table_name="users")
    op.drop_index("uq_users_super_admin_email", table_name="users")
    op.drop_table("users")

    op.drop_index("ix_schools_verification_expiry", table_name="schools")
    op.drop_index("ix_schools_status", table_name="schools")
    op.drop_index("uq_schools_code_active", table_name="schools")
    op.drop_table("schools")

    bind = op.get_bind()
    for enum_type in reversed(ALL_ENUMS):
        enum_type.drop(bind, checkfirst=True)
