"""Add Phase 6D fee structures, student invoices, append-only payments, concerns, and trust SLAs.

Revision ID: 0007_phase6d_fees_concerns_sla
Revises: 0006_phase6c_quizzes_marks
Create Date: 2026-12-30 14:30:00.000000+00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op
from app.core.config import settings

revision: str = "0007_phase6d_fees_concerns_sla"
down_revision: str | Sequence[str] | None = "0006_phase6c_quizzes_marks"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FEE_CATEGORY_ENUM = postgresql.ENUM(
    "TUITION",
    "LAB",
    "BUS",
    "EXAM",
    "OTHER",
    name="fee_category",
    create_type=False,
)
INVOICE_STATUS_ENUM = postgresql.ENUM(
    "PENDING",
    "DUE_SOON",
    "PARTIAL",
    "PAID",
    "OVERDUE",
    "WAIVED",
    name="invoice_status",
    create_type=False,
)
PAYMENT_MODE_ENUM = postgresql.ENUM(
    "CASH",
    "UPI",
    "CARD",
    "BANK_TRANSFER",
    name="payment_mode",
    create_type=False,
)
CONCERN_CATEGORY_ENUM = postgresql.ENUM(
    "BUS",
    "STUDIES",
    "FEES",
    "OTHER",
    name="concern_category",
    create_type=False,
)
CONCERN_STATUS_ENUM = postgresql.ENUM(
    "OPEN",
    "IN_PROGRESS",
    "RESOLVED",
    name="concern_status",
    create_type=False,
)
# Reuses existing user_role type from 0001; never recreate or drop here.
USER_ROLE_ENUM = postgresql.ENUM(
    "SUPER_ADMIN",
    "SCHOOL_ADMIN",
    "TEACHER",
    "PARENT",
    "STUDENT",
    name="user_role",
    create_type=False,
)

ALL_PHASE6D_ENUMS = (
    FEE_CATEGORY_ENUM,
    INVOICE_STATUS_ENUM,
    PAYMENT_MODE_ENUM,
    CONCERN_CATEGORY_ENUM,
    CONCERN_STATUS_ENUM,
)

PHASE6D_OPERATIONAL_TABLES = (
    "fee_structures",
    "student_fee_invoices",
    "parent_concerns",
    "school_trust_slas",
)
PHASE6D_APPEND_ONLY_TABLES = (
    "fee_payments",
    "concern_updates",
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
    """Create Phase 6D tables, composite FKs, append-only triggers, and app grants."""
    bind = op.get_bind()
    for enum_type in ALL_PHASE6D_ENUMS:
        enum_type.create(bind, checkfirst=True)

    # 1. fee_structures
    op.create_table(
        "fee_structures",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("academic_year_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("class_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(length=140), nullable=False),
        sa.Column("category", FEE_CATEGORY_ENUM, nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column(
            "is_active",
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
        sa.CheckConstraint("amount_paise > 0", name="ck_fee_structures_amount_positive"),
        sa.ForeignKeyConstraint(
            ["school_id"],
            ["schools.id"],
            name="fk_fee_structures_school",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "academic_year_id"],
            ["academic_years.school_id", "academic_years.id"],
            name="fk_fee_structures_school_year",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "class_id"],
            ["classes.school_id", "classes.id"],
            name="fk_fee_structures_school_class",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "created_by_id"],
            ["users.school_id", "users.id"],
            name="fk_fee_structures_school_creator",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_fee_structures"),
        sa.UniqueConstraint("school_id", "id", name="uq_fee_structures_school_id"),
        sa.UniqueConstraint(
            "school_id",
            "academic_year_id",
            "id",
            name="uq_fee_structures_school_year_id",
        ),
    )
    op.create_index(
        "ix_fee_structures_school_year",
        "fee_structures",
        ["school_id", "academic_year_id", "is_active"],
        unique=False,
    )

    # 2. student_fee_invoices
    op.create_table(
        "student_fee_invoices",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("academic_year_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("student_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("fee_structure_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=140), nullable=False),
        sa.Column("category", FEE_CATEGORY_ENUM, nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column(
            "paid_paise",
            sa.BigInteger(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column(
            "status",
            INVOICE_STATUS_ENUM,
            server_default=sa.text("'PENDING'"),
            nullable=False,
        ),
        sa.Column("last_reminded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "version",
            sa.Integer(),
            server_default=sa.text("1"),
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
        sa.CheckConstraint("amount_paise > 0", name="ck_fee_invoices_amount_positive"),
        sa.CheckConstraint(
            "paid_paise >= 0 AND paid_paise <= amount_paise",
            name="ck_fee_invoices_paid_bounds",
        ),
        sa.CheckConstraint("version >= 1", name="ck_fee_invoices_version_positive"),
        sa.ForeignKeyConstraint(
            ["school_id", "academic_year_id", "fee_structure_id"],
            [
                "fee_structures.school_id",
                "fee_structures.academic_year_id",
                "fee_structures.id",
            ],
            name="fk_fee_invoices_school_structure",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["users.school_id", "users.id"],
            name="fk_fee_invoices_school_student",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_student_fee_invoices"),
        sa.UniqueConstraint("school_id", "id", name="uq_fee_invoices_school_id"),
        sa.UniqueConstraint(
            "school_id",
            "student_id",
            "fee_structure_id",
            name="uq_fee_invoices_student_structure",
        ),
    )
    op.create_index(
        "ix_fee_invoices_school_status_due",
        "student_fee_invoices",
        ["school_id", "status", "due_date"],
        unique=False,
    )

    # 3. fee_payments (append-only financial receipt ledger)
    op.create_table(
        "fee_payments",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("invoice_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("student_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("payment_mode", PAYMENT_MODE_ENUM, nullable=False),
        sa.Column("receipt_number", sa.String(length=40), nullable=False),
        sa.Column("external_reference", sa.String(length=128), nullable=True),
        sa.Column("notes", sa.String(length=400), nullable=True),
        sa.Column("recorded_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "paid_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("client_request_id", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("amount_paise > 0", name="ck_fee_payments_amount_positive"),
        sa.ForeignKeyConstraint(
            ["school_id", "invoice_id"],
            ["student_fee_invoices.school_id", "student_fee_invoices.id"],
            name="fk_fee_payments_school_invoice",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["users.school_id", "users.id"],
            name="fk_fee_payments_school_student",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "recorded_by_id"],
            ["users.school_id", "users.id"],
            name="fk_fee_payments_school_recorder",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_fee_payments"),
        sa.UniqueConstraint("school_id", "receipt_number", name="uq_fee_payments_receipt"),
    )
    op.create_index(
        "uq_fee_payments_idempotency",
        "fee_payments",
        ["school_id", "client_request_id"],
        unique=True,
        postgresql_where=sa.text("client_request_id IS NOT NULL"),
    )
    op.create_index(
        "ix_fee_payments_school_invoice",
        "fee_payments",
        ["school_id", "invoice_id", sa.text("paid_at DESC")],
        unique=False,
    )

    # 4. parent_concerns
    op.create_table(
        "parent_concerns",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("student_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("raised_by_parent_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ticket_code", sa.String(length=24), nullable=False),
        sa.Column("category", CONCERN_CATEGORY_ENUM, nullable=False),
        sa.Column("subject", sa.String(length=160), nullable=False),
        sa.Column("message_text", sa.Text(), nullable=False),
        sa.Column("attachment_key", sa.String(length=300), nullable=True),
        sa.Column(
            "status",
            CONCERN_STATUS_ENUM,
            server_default=sa.text("'OPEN'"),
            nullable=False,
        ),
        sa.Column("assigned_to_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("sla_due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("first_responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolution_summary", sa.Text(), nullable=True),
        sa.Column(
            "version",
            sa.Integer(),
            server_default=sa.text("1"),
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
        sa.CheckConstraint("version >= 1", name="ck_parent_concerns_version_positive"),
        sa.ForeignKeyConstraint(
            ["school_id", "raised_by_parent_id", "student_id"],
            [
                "parent_students.school_id",
                "parent_students.parent_id",
                "parent_students.student_id",
            ],
            name="fk_parent_concerns_link",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "assigned_to_user_id"],
            ["users.school_id", "users.id"],
            name="fk_parent_concerns_assignee",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_parent_concerns"),
        sa.UniqueConstraint("school_id", "id", name="uq_parent_concerns_school_id"),
        sa.UniqueConstraint("school_id", "ticket_code", name="uq_concerns_school_ticket"),
    )
    op.create_index(
        "ix_parent_concerns_school_status",
        "parent_concerns",
        ["school_id", "status", sa.text("sla_due_at ASC")],
        unique=False,
    )

    # 5. concern_updates (append-only support ticket timeline)
    op.create_table(
        "concern_updates",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("concern_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_role", USER_ROLE_ENUM, nullable=False),
        sa.Column("status_snapshot", CONCERN_STATUS_ENUM, nullable=False),
        sa.Column("note_text", sa.Text(), nullable=False),
        sa.Column("attachment_key", sa.String(length=300), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "concern_id"],
            ["parent_concerns.school_id", "parent_concerns.id"],
            name="fk_concern_updates_school_concern",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "actor_user_id"],
            ["users.school_id", "users.id"],
            name="fk_concern_updates_school_actor",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_concern_updates"),
    )
    op.create_index(
        "ix_concern_updates_concern_time",
        "concern_updates",
        ["school_id", "concern_id", sa.text("created_at ASC")],
        unique=False,
    )

    # 6. school_trust_slas
    op.create_table(
        "school_trust_slas",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("school_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("academic_year_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("metric_key", sa.String(length=48), nullable=False),
        sa.Column("display_title", sa.String(length=120), nullable=False),
        sa.Column("target_value", sa.String(length=64), nullable=False),
        sa.Column(
            "is_enabled",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=False),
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
            name="fk_school_trust_slas_school_year",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "updated_by_id"],
            ["users.school_id", "users.id"],
            name="fk_school_trust_slas_school_updater",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_school_trust_slas"),
        sa.UniqueConstraint(
            "school_id",
            "academic_year_id",
            "metric_key",
            name="uq_school_trust_sla_metric",
        ),
    )

    # Protect financial receipts and concern timeline rows from mutation or truncation.
    for table_name in PHASE6D_APPEND_ONLY_TABLES:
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
    for table_name in PHASE6D_OPERATIONAL_TABLES:
        quoted_table = _quoted_identifier(table_name)
        op.execute(f"REVOKE ALL ON TABLE public.{quoted_table} FROM PUBLIC;")
        op.execute(
            f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.{quoted_table} TO {app_role};"
        )
    for table_name in PHASE6D_APPEND_ONLY_TABLES:
        quoted_table = _quoted_identifier(table_name)
        op.execute(f"REVOKE ALL ON TABLE public.{quoted_table} FROM PUBLIC;")
        op.execute(f"GRANT SELECT, INSERT ON TABLE public.{quoted_table} TO {app_role};")


def downgrade() -> None:
    """Revert Phase 6D triggers, tables, indexes, and enum types cleanly."""
    for table_name in PHASE6D_APPEND_ONLY_TABLES:
        op.execute(
            f"DROP TRIGGER IF EXISTS trg_{table_name}_prevent_truncate ON public.{table_name};"
        )
        op.execute(
            f"DROP TRIGGER IF EXISTS trg_{table_name}_prevent_row_mutation "
            f"ON public.{table_name};"
        )

    op.drop_table("school_trust_slas")

    op.drop_index("ix_concern_updates_concern_time", table_name="concern_updates")
    op.drop_table("concern_updates")

    op.drop_index("ix_parent_concerns_school_status", table_name="parent_concerns")
    op.drop_table("parent_concerns")

    op.drop_index("ix_fee_payments_school_invoice", table_name="fee_payments")
    op.drop_index("uq_fee_payments_idempotency", table_name="fee_payments")
    op.drop_table("fee_payments")

    op.drop_index("ix_fee_invoices_school_status_due", table_name="student_fee_invoices")
    op.drop_table("student_fee_invoices")

    op.drop_index("ix_fee_structures_school_year", table_name="fee_structures")
    op.drop_table("fee_structures")

    bind = op.get_bind()
    for enum_type in reversed(ALL_PHASE6D_ENUMS):
        enum_type.drop(bind, checkfirst=True)
