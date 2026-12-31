"""ORM models for Fees, append-only Fee Payments, Parent Concerns, and Trust SLAs."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import (
    ConcernCategory,
    ConcernStatus,
    FeeCategory,
    InvoiceStatus,
    PaymentMode,
    UserRole,
    pg_enum,
)
from app.models.mixins import CreatedAtMixin, UpdatedAtMixin, UUIDPrimaryKeyMixin


class FeeStructure(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """School or class fee definition stored strictly in integer paise."""

    __tablename__ = "fee_structures"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "academic_year_id"],
            ["academic_years.school_id", "academic_years.id"],
            name="fk_fee_structures_school_year",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "class_id"],
            ["classes.school_id", "classes.id"],
            name="fk_fee_structures_school_class",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "created_by_id"],
            ["users.school_id", "users.id"],
            name="fk_fee_structures_school_creator",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("school_id", "id", name="uq_fee_structures_school_id"),
        UniqueConstraint(
            "school_id",
            "academic_year_id",
            "id",
            name="uq_fee_structures_school_year_id",
        ),
        CheckConstraint("amount_paise > 0", name="ck_fee_structures_amount_positive"),
        Index(
            "ix_fee_structures_school_year",
            "school_id",
            "academic_year_id",
            "is_active",
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("schools.id", name="fk_fee_structures_school", ondelete="RESTRICT"),
        nullable=False,
    )
    academic_year_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    class_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    category: Mapped[FeeCategory] = mapped_column(
        pg_enum(FeeCategory, "fee_category"),
        nullable=False,
    )
    amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    created_by_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)


class StudentFeeInvoice(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Student fee bill linked to one structure with optimistic concurrency version."""

    __tablename__ = "student_fee_invoices"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "academic_year_id", "fee_structure_id"],
            [
                "fee_structures.school_id",
                "fee_structures.academic_year_id",
                "fee_structures.id",
            ],
            name="fk_fee_invoices_school_structure",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["users.school_id", "users.id"],
            name="fk_fee_invoices_school_student",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("school_id", "id", name="uq_fee_invoices_school_id"),
        UniqueConstraint(
            "school_id",
            "student_id",
            "fee_structure_id",
            name="uq_fee_invoices_student_structure",
        ),
        CheckConstraint("amount_paise > 0", name="ck_fee_invoices_amount_positive"),
        CheckConstraint(
            "paid_paise >= 0 AND paid_paise <= amount_paise",
            name="ck_fee_invoices_paid_bounds",
        ),
        CheckConstraint("version >= 1", name="ck_fee_invoices_version_positive"),
        Index("ix_fee_invoices_school_status_due", "school_id", "status", "due_date"),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    student_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    fee_structure_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    category: Mapped[FeeCategory] = mapped_column(
        pg_enum(FeeCategory, "fee_category"),
        nullable=False,
    )
    amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    paid_paise: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[InvoiceStatus] = mapped_column(
        pg_enum(InvoiceStatus, "invoice_status"),
        nullable=False,
        default=InvoiceStatus.PENDING,
        server_default=text("'PENDING'"),
    )
    last_reminded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1"),
    )


class FeePayment(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Append-only manual fee receipt ledger protected against updates and deletes."""

    __tablename__ = "fee_payments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "invoice_id"],
            ["student_fee_invoices.school_id", "student_fee_invoices.id"],
            name="fk_fee_payments_school_invoice",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["users.school_id", "users.id"],
            name="fk_fee_payments_school_student",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "recorded_by_id"],
            ["users.school_id", "users.id"],
            name="fk_fee_payments_school_recorder",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("school_id", "receipt_number", name="uq_fee_payments_receipt"),
        # Deduplicate retried receipt submissions from mobile/admin clients without double billing.
        Index(
            "uq_fee_payments_idempotency",
            "school_id",
            "client_request_id",
            unique=True,
            postgresql_where=text("client_request_id IS NOT NULL"),
        ),
        CheckConstraint("amount_paise > 0", name="ck_fee_payments_amount_positive"),
        Index(
            "ix_fee_payments_school_invoice",
            "school_id",
            "invoice_id",
            text("paid_at DESC"),
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    invoice_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    student_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    payment_mode: Mapped[PaymentMode] = mapped_column(
        pg_enum(PaymentMode, "payment_mode"),
        nullable=False,
    )
    receipt_number: Mapped[str] = mapped_column(String(40), nullable=False)
    external_reference: Mapped[str | None] = mapped_column(String(128), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(400), nullable=True)
    recorded_by_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    paid_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )
    client_request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)


class ParentConcern(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Parent support ticket bound to an active parent-student ownership link and SLA deadline."""

    __tablename__ = "parent_concerns"
    __table_args__ = (
        # Enforce at the database layer that concerns reference an active parent-child link row.
        ForeignKeyConstraint(
            ["school_id", "raised_by_parent_id", "student_id"],
            [
                "parent_students.school_id",
                "parent_students.parent_id",
                "parent_students.student_id",
            ],
            name="fk_parent_concerns_link",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "assigned_to_user_id"],
            ["users.school_id", "users.id"],
            name="fk_parent_concerns_assignee",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("school_id", "id", name="uq_parent_concerns_school_id"),
        UniqueConstraint("school_id", "ticket_code", name="uq_concerns_school_ticket"),
        CheckConstraint("version >= 1", name="ck_parent_concerns_version_positive"),
        Index(
            "ix_parent_concerns_school_status",
            "school_id",
            "status",
            text("sla_due_at ASC"),
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    student_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    raised_by_parent_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    ticket_code: Mapped[str] = mapped_column(String(24), nullable=False)
    category: Mapped[ConcernCategory] = mapped_column(
        pg_enum(ConcernCategory, "concern_category"),
        nullable=False,
    )
    subject: Mapped[str] = mapped_column(String(160), nullable=False)
    message_text: Mapped[str] = mapped_column(Text, nullable=False)
    attachment_key: Mapped[str | None] = mapped_column(String(300), nullable=True)
    status: Mapped[ConcernStatus] = mapped_column(
        pg_enum(ConcernStatus, "concern_status"),
        nullable=False,
        default=ConcernStatus.OPEN,
        server_default=text("'OPEN'"),
    )
    assigned_to_user_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    sla_due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    first_responded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    resolution_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1"),
    )


class ConcernUpdate(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Append-only concern timeline entry recording status transitions and staff responses."""

    __tablename__ = "concern_updates"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "concern_id"],
            ["parent_concerns.school_id", "parent_concerns.id"],
            name="fk_concern_updates_school_concern",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "actor_user_id"],
            ["users.school_id", "users.id"],
            name="fk_concern_updates_school_actor",
            ondelete="RESTRICT",
        ),
        Index(
            "ix_concern_updates_concern_time",
            "school_id",
            "concern_id",
            text("created_at ASC"),
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    concern_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    actor_user_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    actor_role: Mapped[UserRole] = mapped_column(pg_enum(UserRole, "user_role"), nullable=False)
    status_snapshot: Mapped[ConcernStatus] = mapped_column(
        pg_enum(ConcernStatus, "concern_status"),
        nullable=False,
    )
    note_text: Mapped[str] = mapped_column(Text, nullable=False)
    attachment_key: Mapped[str | None] = mapped_column(String(300), nullable=True)


class SchoolTrustSla(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Per-school academic year SLA threshold backing computed Bharosa Trust scorecards."""

    __tablename__ = "school_trust_slas"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "academic_year_id"],
            ["academic_years.school_id", "academic_years.id"],
            name="fk_school_trust_slas_school_year",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "updated_by_id"],
            ["users.school_id", "users.id"],
            name="fk_school_trust_slas_school_updater",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "school_id",
            "academic_year_id",
            "metric_key",
            name="uq_school_trust_sla_metric",
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    metric_key: Mapped[str] = mapped_column(String(48), nullable=False)
    display_title: Mapped[str] = mapped_column(String(120), nullable=False)
    target_value: Mapped[str] = mapped_column(String(64), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    updated_by_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
