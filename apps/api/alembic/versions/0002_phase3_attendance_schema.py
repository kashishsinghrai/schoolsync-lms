"""Phase 3 academic structure, date-bounded enrolment, and daily attendance schema.

Revision ID: 0002_phase3_attendance_schema
Revises: 0001_phase2_auth_schema
Create Date: 2026-12-25 17:00:00.000000+00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op
from app.core.config import settings

# revision identifiers, used by Alembic.
revision: str = "0002_phase3_attendance_schema"
down_revision: str | Sequence[str] | None = "0001_phase2_auth_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ENROLMENT_STATUS_ENUM = postgresql.ENUM(
    "ACTIVE",
    "TRANSFERRED",
    "WITHDRAWN",
    name="enrolment_status",
    create_type=False,
)
TEACHER_ASSIGNMENT_ROLE_ENUM = postgresql.ENUM(
    "CLASS_TEACHER",
    "CO_TEACHER",
    name="teacher_assignment_role",
    create_type=False,
)
ATTENDANCE_SESSION_STATUS_ENUM = postgresql.ENUM(
    "OPEN",
    "SUBMITTED",
    "LOCKED",
    name="attendance_session_status",
    create_type=False,
)
ATTENDANCE_STATUS_ENUM = postgresql.ENUM(
    "PRESENT",
    "ABSENT",
    "LATE",
    "HALF_DAY",
    "EXCUSED",
    name="attendance_status",
    create_type=False,
)
ATTENDANCE_CAPTURE_MODE_ENUM = postgresql.ENUM(
    "ROSTER",
    "CARD_SCAN",
    name="attendance_capture_mode",
    create_type=False,
)
ATTENDANCE_CONSENT_STATE_ENUM = postgresql.ENUM(
    "GRANTED",
    "CONSENT_PENDING",
    name="attendance_consent_state",
    create_type=False,
)

ALL_PHASE3_ENUMS = (
    ENROLMENT_STATUS_ENUM,
    TEACHER_ASSIGNMENT_ROLE_ENUM,
    ATTENDANCE_SESSION_STATUS_ENUM,
    ATTENDANCE_STATUS_ENUM,
    ATTENDANCE_CAPTURE_MODE_ENUM,
    ATTENDANCE_CONSENT_STATE_ENUM,
)

PHASE3_OPERATIONAL_TABLES = (
    "academic_years",
    "classes",
    "sections",
    "student_enrolments",
    "teacher_section_assignments",
    "attendance_sessions",
    "attendance_records",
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
    """Create Phase 3 academic/attendance tables, constraints, and runtime grants."""
    # btree_gist is a PostgreSQL trusted extension installable by schoolsync_migrator without
    # superuser; needed so EXCLUDE USING gist combines UUID equality (=) with daterange (&&).
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist;")

    bind = op.get_bind()
    for enum_type in ALL_PHASE3_ENUMS:
        enum_type.create(bind, checkfirst=True)

    # 1.0 Add validated school-local timezone on existing schools table (default Asia/Kolkata).
    op.add_column(
        "schools",
        sa.Column(
            "timezone",
            sa.String(length=64),
            nullable=False,
            server_default=sa.text("'Asia/Kolkata'"),
        ),
    )

    # 1.1 academic_years
    op.create_table(
        "academic_years",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=32), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column(
            "is_current",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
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
        sa.CheckConstraint("end_date > start_date", name="ck_academic_years_dates"),
        sa.ForeignKeyConstraint(
            ["school_id"],
            ["schools.id"],
            name="fk_academic_years_school_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_academic_years"),
        sa.UniqueConstraint("school_id", "id", name="uq_academic_years_school_id"),
        sa.UniqueConstraint("school_id", "name", name="uq_academic_years_school_name"),
    )
    op.create_index(
        "uq_academic_years_one_current",
        "academic_years",
        ["school_id"],
        unique=True,
        postgresql_where=sa.text("is_current = true"),
    )

    # 1.2 classes
    op.create_table(
        "classes",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("grade_level", sa.SmallInteger(), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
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
        sa.CheckConstraint("grade_level BETWEEN 1 AND 12", name="ck_classes_grade_level"),
        sa.ForeignKeyConstraint(
            ["school_id"],
            ["schools.id"],
            name="fk_classes_school_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_classes"),
        sa.UniqueConstraint("school_id", "id", name="uq_classes_school_id"),
        sa.UniqueConstraint("school_id", "name", name="uq_classes_school_name"),
    )

    # 1.3 sections
    op.create_table(
        "sections",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("academic_year_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("class_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=32), nullable=False),
        sa.Column("room_label", sa.String(length=32), nullable=True),
        sa.Column("capacity", sa.SmallInteger(), nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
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
        sa.CheckConstraint("capacity IS NULL OR capacity > 0", name="ck_sections_capacity"),
        sa.ForeignKeyConstraint(
            ["school_id", "academic_year_id"],
            ["academic_years.school_id", "academic_years.id"],
            name="fk_sections_school_year",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "class_id"],
            ["classes.school_id", "classes.id"],
            name="fk_sections_school_class",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_sections"),
        sa.UniqueConstraint("school_id", "id", name="uq_sections_school_id"),
        # Exposes (school_id, academic_year_id, id) so enrolments and attendance sessions must
        # match the section's exact academic_year_id.
        sa.UniqueConstraint(
            "school_id",
            "academic_year_id",
            "id",
            name="uq_sections_school_year_id",
        ),
        sa.UniqueConstraint(
            "school_id",
            "academic_year_id",
            "class_id",
            "name",
            name="uq_sections_unique_name",
        ),
    )

    # 1.4 student_enrolments
    op.create_table(
        "student_enrolments",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("academic_year_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("section_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("student_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("roll_number", sa.Integer(), nullable=True),
        sa.Column(
            "status",
            ENROLMENT_STATUS_ENUM,
            nullable=False,
            server_default=sa.text("'ACTIVE'"),
        ),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("enrolled_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "enrolled_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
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
            "(status = 'ACTIVE' AND end_date IS NULL) OR "
            "(status <> 'ACTIVE' AND end_date IS NOT NULL AND end_date >= start_date)",
            name="ck_student_enrolments_dates",
        ),
        sa.CheckConstraint("roll_number IS NULL OR roll_number > 0", name="ck_enrolments_roll"),
        # Composite FK prevents cross-school or wrong-year enrolments into a section.
        sa.ForeignKeyConstraint(
            ["school_id", "academic_year_id", "section_id"],
            ["sections.school_id", "sections.academic_year_id", "sections.id"],
            name="fk_enrolments_school_year_section",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["users.school_id", "users.id"],
            name="fk_enrolments_school_student",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "enrolled_by_id"],
            ["users.school_id", "users.id"],
            name="fk_enrolments_school_actor",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_student_enrolments"),
        # Reject overlapping enrolment date intervals for the same student and academic year.
        postgresql.ExcludeConstraint(
            ("school_id", "="),
            ("academic_year_id", "="),
            ("student_id", "="),
            (sa.text("daterange(start_date, end_date, '[]')"), "&&"),
            name="ex_student_enrolments_no_overlap",
            using="gist",
        ),
    )
    op.create_index(
        "uq_student_enrolments_one_active_per_year",
        "student_enrolments",
        ["school_id", "academic_year_id", "student_id"],
        unique=True,
        postgresql_where=sa.text("status = 'ACTIVE'"),
    )
    op.create_index(
        "uq_student_enrolments_active_roll",
        "student_enrolments",
        ["school_id", "section_id", "roll_number"],
        unique=True,
        postgresql_where=sa.text("status = 'ACTIVE' AND roll_number IS NOT NULL"),
    )
    op.create_index(
        "ix_student_enrolments_section_dates",
        "student_enrolments",
        ["school_id", "section_id", "start_date", "end_date"],
        unique=False,
    )
    op.create_index(
        "ix_student_enrolments_student_year",
        "student_enrolments",
        ["school_id", "academic_year_id", "student_id", "start_date"],
        unique=False,
    )

    # 1.5 teacher_section_assignments
    op.create_table(
        "teacher_section_assignments",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("section_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("teacher_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "assignment_role",
            TEACHER_ASSIGNMENT_ROLE_ENUM,
            nullable=False,
            server_default=sa.text("'CLASS_TEACHER'"),
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column("assigned_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "assigned_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("unassigned_at", sa.DateTime(timezone=True), nullable=True),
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
            ["school_id", "section_id"],
            ["sections.school_id", "sections.id"],
            name="fk_teacher_assign_school_section",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "teacher_id"],
            ["users.school_id", "users.id"],
            name="fk_teacher_assign_school_teacher",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "assigned_by_id"],
            ["users.school_id", "users.id"],
            name="fk_teacher_assign_school_actor",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_teacher_section_assignments"),
    )
    op.create_index(
        "uq_teacher_section_active",
        "teacher_section_assignments",
        ["school_id", "section_id", "teacher_id"],
        unique=True,
        postgresql_where=sa.text("is_active = true"),
    )
    op.create_index(
        "ix_teacher_assignments_teacher_active",
        "teacher_section_assignments",
        ["school_id", "teacher_id", "is_active"],
        unique=False,
    )

    # 1.6 attendance_sessions
    op.create_table(
        "attendance_sessions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("academic_year_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("section_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("attendance_date", sa.Date(), nullable=False),
        sa.Column(
            "status",
            ATTENDANCE_SESSION_STATUS_ENUM,
            nullable=False,
            server_default=sa.text("'OPEN'"),
        ),
        sa.Column(
            "version",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column("opened_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("submitted_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("locked_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_client_request_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("last_request_actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("last_request_hash", sa.CHAR(length=64), nullable=True),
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
            ["school_id", "academic_year_id", "section_id"],
            ["sections.school_id", "sections.academic_year_id", "sections.id"],
            name="fk_sessions_school_year_section",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "opened_by_id"],
            ["users.school_id", "users.id"],
            name="fk_sessions_school_opener",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "submitted_by_id"],
            ["users.school_id", "users.id"],
            name="fk_sessions_school_submitter",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "locked_by_id"],
            ["users.school_id", "users.id"],
            name="fk_sessions_school_locker",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "last_request_actor_id"],
            ["users.school_id", "users.id"],
            name="fk_sessions_school_last_actor",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_attendance_sessions"),
        sa.UniqueConstraint(
            "school_id",
            "section_id",
            "attendance_date",
            name="uq_attendance_session_section_date",
        ),
        # Composite target allowing attendance_records to verify section_id and date match.
        sa.UniqueConstraint(
            "school_id",
            "id",
            "section_id",
            "attendance_date",
            name="uq_attendance_sessions_identity_match",
        ),
    )
    op.create_index(
        "ix_attendance_sessions_school_date",
        "attendance_sessions",
        ["school_id", sa.text("attendance_date DESC"), "status"],
        unique=False,
    )

    # 1.7 attendance_records
    op.create_table(
        "attendance_records",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("section_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("student_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("attendance_date", sa.Date(), nullable=False),
        sa.Column("status", ATTENDANCE_STATUS_ENUM, nullable=False),
        sa.Column("capture_mode", ATTENDANCE_CAPTURE_MODE_ENUM, nullable=False),
        sa.Column("consent_state", ATTENDANCE_CONSENT_STATE_ENUM, nullable=False),
        sa.Column("remarks", sa.String(length=255), nullable=True),
        sa.Column("late_mark_reason", sa.Text(), nullable=True),
        sa.Column("marked_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "marked_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("corrected_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("corrected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("correction_reason", sa.Text(), nullable=True),
        sa.Column(
            "version",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
        ),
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
            ["school_id", "session_id", "section_id", "attendance_date"],
            [
                "attendance_sessions.school_id",
                "attendance_sessions.id",
                "attendance_sessions.section_id",
                "attendance_sessions.attendance_date",
            ],
            name="fk_attendance_records_session_match",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["users.school_id", "users.id"],
            name="fk_attendance_records_student",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "marked_by_id"],
            ["users.school_id", "users.id"],
            name="fk_attendance_records_marker",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "corrected_by_id"],
            ["users.school_id", "users.id"],
            name="fk_attendance_records_corrector",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_attendance_records"),
        sa.UniqueConstraint(
            "school_id",
            "student_id",
            "attendance_date",
            name="uq_attendance_record_student_date",
        ),
        sa.UniqueConstraint(
            "school_id",
            "session_id",
            "student_id",
            name="uq_attendance_record_session_student",
        ),
    )
    op.create_index(
        "ix_attendance_records_student_date",
        "attendance_records",
        ["school_id", "student_id", sa.text("attendance_date DESC")],
        unique=False,
    )
    op.create_index(
        "ix_attendance_records_school_date_status",
        "attendance_records",
        ["school_id", "attendance_date", "status", "consent_state"],
        unique=False,
    )

    # Least-privilege table grants for the non-owner runtime database role.
    app_role = _quoted_identifier(settings.app_db_user)
    for table_name in PHASE3_OPERATIONAL_TABLES:
        quoted_table = _quoted_identifier(table_name)
        op.execute(f"REVOKE ALL ON TABLE public.{quoted_table} FROM PUBLIC;")
        op.execute(
            f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.{quoted_table} TO {app_role};"
        )


def downgrade() -> None:
    """Revert Phase 3 tables, school timezone column, and enums cleanly."""
    op.drop_index("ix_attendance_records_school_date_status", table_name="attendance_records")
    op.drop_index("ix_attendance_records_student_date", table_name="attendance_records")
    op.drop_table("attendance_records")

    op.drop_index("ix_attendance_sessions_school_date", table_name="attendance_sessions")
    op.drop_table("attendance_sessions")

    op.drop_index(
        "ix_teacher_assignments_teacher_active",
        table_name="teacher_section_assignments",
    )
    op.drop_index("uq_teacher_section_active", table_name="teacher_section_assignments")
    op.drop_table("teacher_section_assignments")

    op.drop_index("ix_student_enrolments_student_year", table_name="student_enrolments")
    op.drop_index("ix_student_enrolments_section_dates", table_name="student_enrolments")
    op.drop_index("uq_student_enrolments_active_roll", table_name="student_enrolments")
    op.drop_index("uq_student_enrolments_one_active_per_year", table_name="student_enrolments")
    op.drop_table("student_enrolments")

    op.drop_table("sections")
    op.drop_table("classes")

    op.drop_index("uq_academic_years_one_current", table_name="academic_years")
    op.drop_table("academic_years")

    op.drop_column("schools", "timezone")

    bind = op.get_bind()
    for enum_type in reversed(ALL_PHASE3_ENUMS):
        enum_type.drop(bind, checkfirst=True)

    # Leave btree_gist installed so downgrades never remove an extension another schema may use.
