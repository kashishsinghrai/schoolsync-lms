"""User, student profile, and parent-student relationship ORM models."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import LinkStatus, RelationshipType, UserRole, pg_enum
from app.models.mixins import CreatedAtMixin, UpdatedAtMixin, UUIDPrimaryKeyMixin


class User(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Unified platform and tenant user account table."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "(role = 'SUPER_ADMIN' AND school_id IS NULL AND email IS NOT NULL) OR "
            "(role <> 'SUPER_ADMIN' AND school_id IS NOT NULL)",
            name="ck_users_super_admin_school",
        ),
        CheckConstraint(
            "email IS NOT NULL OR phone IS NOT NULL OR username IS NOT NULL",
            name="ck_users_login_identifier",
        ),
        UniqueConstraint("school_id", "id", name="uq_users_school_id_id"),
        Index(
            "uq_users_super_admin_email",
            "email",
            unique=True,
            postgresql_where=text("role = 'SUPER_ADMIN' AND email IS NOT NULL"),
        ),
        Index(
            "uq_users_super_admin_phone",
            "phone",
            unique=True,
            postgresql_where=text("role = 'SUPER_ADMIN' AND phone IS NOT NULL"),
        ),
        Index(
            "uq_users_school_role_email",
            "school_id",
            "role",
            "email",
            unique=True,
            postgresql_where=text(
                "school_id IS NOT NULL AND email IS NOT NULL AND role <> 'STUDENT'"
            ),
        ),
        Index(
            "uq_users_school_role_phone",
            "school_id",
            "role",
            "phone",
            unique=True,
            postgresql_where=text(
                "school_id IS NOT NULL AND phone IS NOT NULL AND role <> 'STUDENT'"
            ),
        ),
        Index(
            "uq_users_school_username",
            "school_id",
            "username",
            unique=True,
            postgresql_where=text("school_id IS NOT NULL AND username IS NOT NULL"),
        ),
        Index("ix_users_school_role", "school_id", "role"),
    )

    school_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("schools.id", name="fk_users_school_id", ondelete="RESTRICT"),
        nullable=True,
    )
    role: Mapped[UserRole] = mapped_column(pg_enum(UserRole, "user_role"), nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    password_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    token_version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1"),
    )
    email_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    must_change_password: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    activated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class StudentProfile(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Student academic identity and globally unique non-sequential card code."""

    __tablename__ = "student_profiles"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "user_id"],
            ["users.school_id", "users.id"],
            name="fk_student_profiles_school_user",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("user_id", name="uq_student_profiles_user_id"),
        UniqueConstraint(
            "school_id",
            "admission_number",
            name="uq_student_profiles_school_admission",
        ),
        UniqueConstraint("student_card_code", name="uq_student_profiles_card_code"),
        UniqueConstraint("school_id", "id", name="uq_student_profiles_school_id"),
        Index("ix_student_profiles_school_id", "school_id"),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    admission_number: Mapped[str] = mapped_column(String(64), nullable=False)
    student_card_code: Mapped[str] = mapped_column(String(64), nullable=False)
    grade_level: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)


class ParentStudent(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Tenant-isolated parent-to-student relationship link."""

    __tablename__ = "parent_students"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id"],
            ["schools.id"],
            name="fk_parent_students_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "parent_id"],
            ["users.school_id", "users.id"],
            name="fk_parent_students_parent",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["users.school_id", "users.id"],
            name="fk_parent_students_student",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "verified_by_id"],
            ["users.school_id", "users.id"],
            name="fk_parent_students_verifier",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "school_id",
            "parent_id",
            "student_id",
            name="uq_parent_students_link",
        ),
        CheckConstraint("parent_id <> student_id", name="ck_parent_not_same_user"),
        Index("ix_parent_students_parent", "school_id", "parent_id", "status"),
        Index("ix_parent_students_student", "school_id", "student_id", "status"),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    parent_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    student_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    relationship_type: Mapped[RelationshipType] = mapped_column(
        pg_enum(RelationshipType, "relationship_type"),
        nullable=False,
    )
    status: Mapped[LinkStatus] = mapped_column(
        pg_enum(LinkStatus, "link_status"),
        nullable=False,
        default=LinkStatus.ACTIVE,
        server_default=text("'ACTIVE'"),
    )
    verified_by_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
