"""School Admin and assigned staff routes for Fees, Concerns, and Trust SLAs."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.api.deps import AppSettings, DBSession, require_school_roles
from app.core.network import extract_client_ip
from app.models.enums import ConcernCategory, ConcernStatus, InvoiceStatus, UserRole
from app.models.user import User
from app.schemas.trust_ops import (
    ConcernDetailResponse,
    ConcernListResponse,
    CreateFeeStructureRequest,
    FeePaymentReceiptDetail,
    FeeStructureItem,
    FeeStructureListResponse,
    GenerateInvoicesRequest,
    GenerateInvoicesResponse,
    RecordFeePaymentRequest,
    RecordFeePaymentResponse,
    SchoolFeeLedgerResponse,
    SchoolTrustScorecardResponse,
    StudentFeeInvoiceItem,
    TrustSlaConfigResponse,
    UpdateConcernRequest,
    UpdateTrustSlasRequest,
)
from app.services.concerns_sla_ops import (
    get_school_trust_scorecard,
    get_school_trust_slas,
    get_staff_concern_detail,
    list_staff_concerns,
    update_school_trust_slas,
    update_staff_concern,
)
from app.services.fees_ops import (
    create_fee_structure,
    generate_fee_invoices,
    get_fee_payment_receipt_detail,
    list_fee_structures,
    list_school_fee_ledger,
    record_fee_payment,
    send_fee_reminder,
)

router = APIRouter(prefix="/school", tags=["School Fees, Concerns & Trust SLAs"])

SchoolAdminUser = Annotated[User, Depends(require_school_roles(UserRole.SCHOOL_ADMIN))]
StaffConcernActor = Annotated[
    User,
    Depends(require_school_roles(UserRole.SCHOOL_ADMIN, UserRole.TEACHER)),
]


@router.get(
    "/fee-structures",
    status_code=status.HTTP_200_OK,
    response_model=FeeStructureListResponse,
)
def list_fee_structures_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    academic_year_id: uuid.UUID | None = None,
    class_id: uuid.UUID | None = None,
    is_active: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> FeeStructureListResponse:
    """List school or class fee definitions configured in integer paise."""
    return list_fee_structures(
        db,
        actor=school_admin,
        academic_year_id=academic_year_id,
        class_id=class_id,
        is_active=is_active,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/fee-structures",
    status_code=status.HTTP_201_CREATED,
    response_model=FeeStructureItem,
)
def create_fee_structure_endpoint(
    payload: CreateFeeStructureRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> FeeStructureItem:
    """Create a school-wide or class-scoped fee item."""
    return create_fee_structure(
        db,
        actor=school_admin,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/fee-structures/{structure_id}/generate-invoices",
    status_code=status.HTTP_200_OK,
    response_model=GenerateInvoicesResponse,
)
def generate_fee_invoices_endpoint(
    structure_id: uuid.UUID,
    payload: GenerateInvoicesRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> GenerateInvoicesResponse:
    """Issue invoices for active enrolled students without creating duplicates."""
    return generate_fee_invoices(
        db,
        actor=school_admin,
        structure_id=structure_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/fee-ledger",
    status_code=status.HTTP_200_OK,
    response_model=SchoolFeeLedgerResponse,
)
def list_school_fee_ledger_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    invoice_status: Annotated[InvoiceStatus | None, Query(alias="status")] = None,
    academic_year_id: uuid.UUID | None = None,
    student_id: uuid.UUID | None = None,
    search: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SchoolFeeLedgerResponse:
    """Inspect student fee balances, summary totals, and recorded receipts."""
    return list_school_fee_ledger(
        db,
        actor=school_admin,
        status_filter=invoice_status,
        academic_year_id=academic_year_id,
        student_id=student_id,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/fee-invoices/{invoice_id}/payments",
    status_code=status.HTTP_201_CREATED,
    response_model=RecordFeePaymentResponse,
)
def record_fee_payment_endpoint(
    invoice_id: uuid.UUID,
    payload: RecordFeePaymentRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> RecordFeePaymentResponse:
    """Record a manual Cash/UPI/Card fee payment with overpayment & idempotency checks."""
    return record_fee_payment(
        db,
        actor=school_admin,
        invoice_id=invoice_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/fee-invoices/{invoice_id}/remind",
    status_code=status.HTTP_200_OK,
    response_model=StudentFeeInvoiceItem,
)
def send_fee_reminder_endpoint(
    invoice_id: uuid.UUID,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> StudentFeeInvoiceItem:
    """Record an audited fee reminder timestamp for an unsettled invoice."""
    return send_fee_reminder(
        db,
        actor=school_admin,
        invoice_id=invoice_id,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/fee-payments/{payment_id}/receipt",
    status_code=status.HTTP_200_OK,
    response_model=FeePaymentReceiptDetail,
)
def get_school_fee_receipt_endpoint(
    payment_id: uuid.UUID,
    db: DBSession,
    school_admin: SchoolAdminUser,
) -> FeePaymentReceiptDetail:
    """Return full receipt details for School Admin viewing or printing."""
    return get_fee_payment_receipt_detail(db, actor=school_admin, payment_id=payment_id)


@router.get(
    "/concerns",
    status_code=status.HTTP_200_OK,
    response_model=ConcernListResponse,
)
def list_staff_concerns_endpoint(
    db: DBSession,
    actor: StaffConcernActor,
    concern_status: Annotated[ConcernStatus | None, Query(alias="status")] = None,
    category: ConcernCategory | None = None,
    assigned_to_me: bool = False,
    search: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ConcernListResponse:
    """List School Admin concerns or tickets assigned to the calling Teacher."""
    return list_staff_concerns(
        db,
        actor=actor,
        status_filter=concern_status,
        category_filter=category,
        assigned_to_me=assigned_to_me,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/concerns/{concern_id}",
    status_code=status.HTTP_200_OK,
    response_model=ConcernDetailResponse,
)
def get_staff_concern_detail_endpoint(
    concern_id: uuid.UUID,
    db: DBSession,
    actor: StaffConcernActor,
) -> ConcernDetailResponse:
    """Inspect concern message thread and immutable updates for authorized staff."""
    return get_staff_concern_detail(db, actor=actor, concern_id=concern_id)


@router.patch(
    "/concerns/{concern_id}",
    status_code=status.HTTP_200_OK,
    response_model=ConcernDetailResponse,
)
def update_staff_concern_endpoint(
    concern_id: uuid.UUID,
    payload: UpdateConcernRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    actor: StaffConcernActor,
) -> ConcernDetailResponse:
    """Assign, respond, or resolve a parent concern with optimistic version control."""
    return update_staff_concern(
        db,
        actor=actor,
        concern_id=concern_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/trust-slas",
    status_code=status.HTTP_200_OK,
    response_model=TrustSlaConfigResponse,
)
def get_school_trust_slas_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    academic_year_id: uuid.UUID | None = None,
) -> TrustSlaConfigResponse:
    """Read Trust SLA threshold settings for an academic year."""
    return get_school_trust_slas(db, actor=school_admin, academic_year_id=academic_year_id)


@router.put(
    "/trust-slas",
    status_code=status.HTTP_200_OK,
    response_model=TrustSlaConfigResponse,
)
def update_school_trust_slas_endpoint(
    payload: UpdateTrustSlasRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    school_admin: SchoolAdminUser,
) -> TrustSlaConfigResponse:
    """Update Trust SLA commitments for an academic year."""
    return update_school_trust_slas(
        db,
        actor=school_admin,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/trust-slas/scorecard",
    status_code=status.HTTP_200_OK,
    response_model=SchoolTrustScorecardResponse,
)
def get_school_trust_scorecard_endpoint(
    db: DBSession,
    school_admin: SchoolAdminUser,
    academic_year_id: uuid.UUID | None = None,
) -> SchoolTrustScorecardResponse:
    """Evaluate school-wide Trust SLA compliance from live database operational logs."""
    return get_school_trust_scorecard(
        db, actor=school_admin, academic_year_id=academic_year_id
    )
