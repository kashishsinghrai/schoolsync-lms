"""Pydantic schemas for Fees & Receipts, Parent Concerns, and Trust SLA Dashboard."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import (
    ConcernCategory,
    ConcernStatus,
    FeeCategory,
    InvoiceStatus,
    PaymentMode,
    UserRole,
)


class CreateFeeStructureRequest(BaseModel):
    """Create a school-wide or class-scoped fee item billed in integer paise."""

    model_config = ConfigDict(extra="forbid")

    academic_year_id: uuid.UUID
    class_id: uuid.UUID | None = None
    title: str = Field(min_length=2, max_length=140)
    category: FeeCategory
    amount_paise: int = Field(gt=0, le=500_000_000)
    due_date: date

    @model_validator(mode="after")
    def _clean_title(self) -> CreateFeeStructureRequest:
        self.title = self.title.strip()
        if len(self.title) < 2:
            raise ValueError("title must contain at least 2 characters.")
        return self


class FeeStructureItem(BaseModel):
    """Configured fee item with target class metadata and invoice counts."""

    id: uuid.UUID
    academic_year_id: uuid.UUID
    academic_year_name: str
    class_id: uuid.UUID | None
    class_name: str | None
    title: str
    category: FeeCategory
    amount_paise: int
    due_date: date
    is_active: bool
    invoice_count: int
    created_at: datetime


class FeeStructureListResponse(BaseModel):
    """Paginated fee structure listing for School Admin."""

    items: list[FeeStructureItem]
    total: int
    limit: int
    offset: int


class GenerateInvoicesRequest(BaseModel):
    """Issue invoices for active enrolments matching the fee structure scope."""

    model_config = ConfigDict(extra="forbid")

    section_id: uuid.UUID | None = None


class GenerateInvoicesResponse(BaseModel):
    """Summary of newly issued vs. already-existing student invoices."""

    structure_id: uuid.UUID
    created_count: int
    skipped_count: int


class FeePaymentReceiptItem(BaseModel):
    """Single immutable receipt record on an invoice."""

    id: uuid.UUID
    invoice_id: uuid.UUID
    student_id: uuid.UUID
    amount_paise: int
    payment_mode: PaymentMode
    receipt_number: str
    external_reference: str | None
    notes: str | None
    recorded_by_name: str
    paid_at: datetime
    created_at: datetime


class FeePaymentReceiptDetail(BaseModel):
    """Printable receipt payload shared between School Admin and linked Parents."""

    id: uuid.UUID
    receipt_number: str
    school_name: str
    school_code: str
    invoice_id: uuid.UUID
    invoice_title: str
    category: FeeCategory
    student_id: uuid.UUID
    student_name: str
    admission_number: str | None
    class_name: str | None
    section_name: str | None
    amount_paise: int
    invoice_total_paise: int
    invoice_paid_paise: int
    balance_paise: int
    payment_mode: PaymentMode
    external_reference: str | None
    notes: str | None
    recorded_by_name: str
    paid_at: datetime


class StudentFeeInvoiceItem(BaseModel):
    """School Admin fee ledger row showing balances and latest receipts."""

    id: uuid.UUID
    student_id: uuid.UUID
    student_name: str
    admission_number: str | None
    class_name: str | None
    section_name: str | None
    fee_structure_id: uuid.UUID
    title: str
    category: FeeCategory
    amount_paise: int
    paid_paise: int
    balance_paise: int
    due_date: date
    status: InvoiceStatus
    last_reminded_at: datetime | None
    version: int
    payments: list[FeePaymentReceiptItem]


class FeeLedgerSummary(BaseModel):
    """Aggregate School Admin fee metrics computed directly in PostgreSQL paise sums."""

    total_billed_paise: int
    total_collected_paise: int
    due_within_7_days_paise: int
    overdue_balance_paise: int
    total_invoices: int
    overdue_count: int
    paid_count: int


class SchoolFeeLedgerResponse(BaseModel):
    """Paginated School Admin fee ledger paired with summary KPIs."""

    summary: FeeLedgerSummary
    items: list[StudentFeeInvoiceItem]
    total: int
    limit: int
    offset: int


class RecordFeePaymentRequest(BaseModel):
    """Idempotent manual fee receipt submission with optimistic version guard."""

    model_config = ConfigDict(extra="forbid")

    amount_paise: int = Field(gt=0, le=500_000_000)
    payment_mode: PaymentMode
    external_reference: str | None = Field(default=None, max_length=128)
    notes: str | None = Field(default=None, max_length=400)
    expected_version: int | None = Field(default=None, ge=1)
    client_request_id: str | None = Field(default=None, min_length=4, max_length=64)

    @model_validator(mode="after")
    def _clean_optional_fields(self) -> RecordFeePaymentRequest:
        if self.external_reference is not None:
            self.external_reference = self.external_reference.strip() or None
        if self.notes is not None:
            self.notes = self.notes.strip() or None
        if self.client_request_id is not None:
            self.client_request_id = self.client_request_id.strip() or None
        return self


class RecordFeePaymentResponse(BaseModel):
    """Updated invoice plus newly appended immutable receipt."""

    invoice: StudentFeeInvoiceItem
    payment: FeePaymentReceiptItem


class ParentFeeInvoiceItem(BaseModel):
    """Linked child fee invoice view without exposing staff internal IDs."""

    id: uuid.UUID
    title: str
    category: FeeCategory
    amount_paise: int
    paid_paise: int
    balance_paise: int
    due_date: date
    status: InvoiceStatus
    last_reminded_at: datetime | None
    payments: list[FeePaymentReceiptItem]


class ParentChildFeesResponse(BaseModel):
    """Parent portal child fee summary, due invoices, and manual payment guidance."""

    student_id: uuid.UUID
    full_name: str
    class_name: str | None
    section_name: str | None
    total_due_paise: int
    total_paid_paise: int
    payment_instructions: str
    invoices: list[ParentFeeInvoiceItem]


class CreateConcernRequest(BaseModel):
    """Parent request raising a categorized child concern with optional image proof."""

    model_config = ConfigDict(extra="forbid")

    category: ConcernCategory
    subject: str = Field(min_length=3, max_length=160)
    message_text: str = Field(min_length=5, max_length=3000)
    attachment_key: str | None = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def _clean_text(self) -> CreateConcernRequest:
        self.subject = self.subject.strip()
        self.message_text = self.message_text.strip()
        if len(self.subject) < 3:
            raise ValueError("subject must contain at least 3 characters.")
        if len(self.message_text) < 5:
            raise ValueError("message_text must contain at least 5 characters.")
        if self.attachment_key is not None:
            self.attachment_key = self.attachment_key.strip() or None
        return self


class UpdateConcernRequest(BaseModel):
    """School Admin or assigned Teacher ticket update guarded by expected_version."""

    model_config = ConfigDict(extra="forbid")

    expected_version: int = Field(ge=1)
    status: ConcernStatus | None = None
    assigned_to_user_id: uuid.UUID | None = None
    note_text: str | None = Field(default=None, max_length=3000)
    resolution_summary: str | None = Field(default=None, max_length=2000)
    attachment_key: str | None = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def _clean_update(self) -> UpdateConcernRequest:
        if self.note_text is not None:
            self.note_text = self.note_text.strip() or None
        if self.resolution_summary is not None:
            self.resolution_summary = self.resolution_summary.strip() or None
        if self.attachment_key is not None:
            self.attachment_key = self.attachment_key.strip() or None
        if (
            self.status is None
            and self.assigned_to_user_id is None
            and self.note_text is None
            and self.resolution_summary is None
        ):
            raise ValueError("At least one concern update field must be provided.")
        return self


class ConcernTimelineEntry(BaseModel):
    """Append-only timeline entry shown to parents and authorized staff."""

    id: uuid.UUID
    actor_name: str
    actor_role: UserRole
    status_snapshot: ConcernStatus
    note_text: str
    attachment_download_path: str | None
    created_at: datetime


class ConcernSummaryItem(BaseModel):
    """Concise concern list row with SLA deadline and breach status."""

    id: uuid.UUID
    ticket_code: str
    student_id: uuid.UUID
    student_name: str
    parent_name: str
    category: ConcernCategory
    subject: str
    status: ConcernStatus
    assigned_to_user_id: uuid.UUID | None
    assigned_to_name: str | None
    sla_due_at: datetime
    sla_breached: bool
    first_responded_at: datetime | None
    resolved_at: datetime | None
    version: int
    created_at: datetime
    updated_at: datetime


class ConcernDetailResponse(BaseModel):
    """Full ticket view with validated attachment link and immutable update history."""

    id: uuid.UUID
    ticket_code: str
    student_id: uuid.UUID
    student_name: str
    parent_name: str
    category: ConcernCategory
    subject: str
    message_text: str
    attachment_download_path: str | None
    status: ConcernStatus
    assigned_to_user_id: uuid.UUID | None
    assigned_to_name: str | None
    sla_due_at: datetime
    sla_breached: bool
    first_responded_at: datetime | None
    resolved_at: datetime | None
    resolution_summary: str | None
    version: int
    created_at: datetime
    updated_at: datetime
    updates: list[ConcernTimelineEntry]


class ConcernListResponse(BaseModel):
    """Paginated concern queue for School Admin, assigned Teachers, or Parents."""

    open_count: int
    in_progress_count: int
    resolved_count: int
    overdue_sla_count: int
    items: list[ConcernSummaryItem]
    total: int
    limit: int
    offset: int


class TrustSlaSettingItem(BaseModel):
    """Single school SLA commitment configuration row."""

    metric_key: str
    display_title: str
    target_value: str
    is_enabled: bool
    updated_at: datetime | None


class TrustSlaConfigResponse(BaseModel):
    """Academic year SLA settings for a school."""

    academic_year_id: uuid.UUID
    academic_year_name: str
    items: list[TrustSlaSettingItem]


class TrustSlaSettingInput(BaseModel):
    """Editable SLA threshold row submitted by School Admin."""

    model_config = ConfigDict(extra="forbid")

    metric_key: Literal[
        "attendance_sla",
        "syllabus_pace",
        "homework_turnaround",
        "doubt_turnaround",
        "concern_sla",
    ]
    display_title: str = Field(min_length=2, max_length=120)
    target_value: str = Field(min_length=1, max_length=64)
    is_enabled: bool = True

    @model_validator(mode="after")
    def _clean(self) -> TrustSlaSettingInput:
        self.display_title = self.display_title.strip()
        self.target_value = self.target_value.strip()
        if not self.display_title or not self.target_value:
            raise ValueError("display_title and target_value cannot be blank.")
        return self


class UpdateTrustSlasRequest(BaseModel):
    """Bulk update school SLA commitments for an academic year."""

    model_config = ConfigDict(extra="forbid")

    academic_year_id: uuid.UUID
    items: list[TrustSlaSettingInput] = Field(min_length=1, max_length=10)


class TrustSlaMetricEvaluation(BaseModel):
    """Live computed SLA compliance metric derived strictly from operational logs."""

    metric_key: str
    display_title: str
    target_label: str
    actual_label: str
    compliance_percent: int | None
    sample_count: int
    met: bool
    status_tag: Literal["MET", "DELAYED", "NO_DATA"]


class ParentTrustDashboardResponse(BaseModel):
    """Bharosa Trust scorecard for an actively linked child, sorted unmet-first."""

    student_id: uuid.UUID
    full_name: str
    academic_year_name: str
    met_count: int
    evaluated_count: int
    summary_label: str
    metrics: list[TrustSlaMetricEvaluation]


class SchoolTrustScorecardResponse(BaseModel):
    """Live school-wide or teacher-scoped SLA summary derived from real DB logs."""

    academic_year_id: uuid.UUID
    academic_year_name: str
    met_count: int
    evaluated_count: int
    metrics: list[TrustSlaMetricEvaluation]
