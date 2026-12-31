"""Parent routes strictly scoped to actively linked children inside the parent's school."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.api.deps import AppSettings, DBSession, require_school_roles
from app.core.network import extract_client_ip
from app.models.enums import ConcernStatus, UserRole
from app.models.user import User
from app.schemas.assessments import ParentReportCardResponse
from app.schemas.attendance import ParentChildAttendanceResponse
from app.schemas.homework_doubts import ParentChildAcademicsResponse
from app.schemas.onboarding import (
    ConsentHistoryResponse,
    ConsentWriteResponse,
    ParentChildrenResponse,
    ParentConsentDecisionRequest,
)
from app.schemas.password_reset import AssistedResetIssueResponse
from app.schemas.syllabus import ParentChildSyllabusResponse
from app.schemas.trust_ops import (
    ConcernDetailResponse,
    ConcernListResponse,
    CreateConcernRequest,
    FeePaymentReceiptDetail,
    ParentChildFeesResponse,
    ParentTrustDashboardResponse,
)
from app.services.assessments_marks import get_parent_child_report_card
from app.services.attendance import get_parent_child_attendance
from app.services.concerns_sla_ops import (
    create_parent_concern,
    get_parent_child_trust_dashboard,
    get_parent_concern_detail,
    list_parent_child_concerns,
)
from app.services.consent import (
    get_child_consent_history_for_parent,
    list_parent_children,
    record_consent_as_parent,
)
from app.services.fees_ops import get_fee_payment_receipt_detail, get_parent_child_fees
from app.services.homework_doubts import get_parent_child_academics
from app.services.password_reset import issue_assisted_student_reset_by_parent
from app.services.syllabus import get_parent_child_syllabus

router = APIRouter(prefix="/parent", tags=["Parent Portal"])

ParentUser = Annotated[User, Depends(require_school_roles(UserRole.PARENT))]


@router.get(
    "/children",
    status_code=status.HTTP_200_OK,
    response_model=ParentChildrenResponse,
)
def list_parent_children_endpoint(
    db: DBSession,
    parent: ParentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ParentChildrenResponse:
    """List paginated actively linked children and their consent summaries."""
    return list_parent_children(db, parent=parent, limit=limit, offset=offset)


@router.get(
    "/children/{student_id}/attendance",
    status_code=status.HTTP_200_OK,
    response_model=ParentChildAttendanceResponse,
)
def get_parent_child_attendance_endpoint(
    student_id: uuid.UUID,
    db: DBSession,
    parent: ParentUser,
    from_date: date | None = None,
    to_date: date | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 31,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ParentChildAttendanceResponse:
    """Read bounded child attendance history strictly for an actively linked child."""
    return get_parent_child_attendance(
        db,
        parent=parent,
        student_id=student_id,
        from_date=from_date,
        to_date=to_date,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/children/{student_id}/consents",
    status_code=status.HTTP_201_CREATED,
    response_model=ConsentWriteResponse,
)
def record_parent_consent_endpoint(
    student_id: uuid.UUID,
    payload: ParentConsentDecisionRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    parent: ParentUser,
) -> ConsentWriteResponse:
    """Append a GRANTED or REVOKED parental consent decision for an actively linked child."""
    has_origin = bool((request.headers.get("origin") or "").strip())
    return record_consent_as_parent(
        db,
        parent=parent,
        student_id=student_id,
        payload=payload,
        has_origin=has_origin,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/children/{student_id}/consents",
    status_code=status.HTTP_200_OK,
    response_model=ConsentHistoryResponse,
)
def get_child_consent_history_endpoint(
    student_id: uuid.UUID,
    db: DBSession,
    parent: ParentUser,
) -> ConsentHistoryResponse:
    """Read caller parent's consent history for an actively linked child."""
    return get_child_consent_history_for_parent(
        db,
        parent=parent,
        student_id=student_id,
    )


@router.post(
    "/children/{student_id}/reset-password",
    status_code=status.HTTP_200_OK,
    response_model=AssistedResetIssueResponse,
)
def issue_parent_assisted_reset_endpoint(
    student_id: uuid.UUID,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    parent: ParentUser,
) -> AssistedResetIssueResponse:
    """Issue a 2h assisted reset code for an activated actively linked child."""
    return issue_assisted_student_reset_by_parent(
        db,
        parent=parent,
        student_id=student_id,
        app_settings=app_settings,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/children/{student_id}/syllabus",
    status_code=status.HTTP_200_OK,
    response_model=ParentChildSyllabusResponse,
)
def get_parent_child_syllabus_endpoint(
    student_id: uuid.UUID,
    db: DBSession,
    parent: ParentUser,
) -> ParentChildSyllabusResponse:
    """Read approved child syllabus schedule and shared summaries for an actively linked child."""
    return get_parent_child_syllabus(
        db,
        parent=parent,
        student_id=student_id,
    )


@router.get(
    "/children/{student_id}/academics",
    status_code=status.HTTP_200_OK,
    response_model=ParentChildAcademicsResponse,
)
def get_parent_child_academics_endpoint(
    student_id: uuid.UUID,
    db: DBSession,
    parent: ParentUser,
) -> ParentChildAcademicsResponse:
    """Read actively linked child homework progress and doubt status counts."""
    return get_parent_child_academics(
        db,
        parent=parent,
        student_id=student_id,
    )


@router.get(
    "/children/{student_id}/report-card",
    status_code=status.HTTP_200_OK,
    response_model=ParentReportCardResponse,
)
def get_parent_child_report_card_endpoint(
    student_id: uuid.UUID,
    db: DBSession,
    parent: ParentUser,
) -> ParentReportCardResponse:
    """Return PUBLISHED/LOCKED term results and home guidance for an actively linked child."""
    return get_parent_child_report_card(
        db,
        parent=parent,
        student_id=student_id,
    )


@router.get(
    "/children/{student_id}/fees",
    status_code=status.HTTP_200_OK,
    response_model=ParentChildFeesResponse,
)
def get_parent_child_fees_endpoint(
    student_id: uuid.UUID,
    db: DBSession,
    parent: ParentUser,
) -> ParentChildFeesResponse:
    """Read fee invoices and receipts for an actively linked and consented child."""
    return get_parent_child_fees(db, parent=parent, student_id=student_id)


@router.get(
    "/fee-payments/{payment_id}/receipt",
    status_code=status.HTTP_200_OK,
    response_model=FeePaymentReceiptDetail,
)
def get_parent_fee_receipt_endpoint(
    payment_id: uuid.UUID,
    db: DBSession,
    parent: ParentUser,
) -> FeePaymentReceiptDetail:
    """Return an itemized fee receipt belonging strictly to an actively linked child."""
    return get_fee_payment_receipt_detail(db, actor=parent, payment_id=payment_id)


@router.get(
    "/children/{student_id}/concerns",
    status_code=status.HTTP_200_OK,
    response_model=ConcernListResponse,
)
def list_parent_child_concerns_endpoint(
    student_id: uuid.UUID,
    db: DBSession,
    parent: ParentUser,
    concern_status: Annotated[ConcernStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ConcernListResponse:
    """List support concerns raised for an actively linked and consented child."""
    return list_parent_child_concerns(
        db,
        parent=parent,
        student_id=student_id,
        status_filter=concern_status,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/children/{student_id}/concerns",
    status_code=status.HTTP_201_CREATED,
    response_model=ConcernDetailResponse,
)
def create_parent_concern_endpoint(
    student_id: uuid.UUID,
    payload: CreateConcernRequest,
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    parent: ParentUser,
) -> ConcernDetailResponse:
    """Submit a categorized concern with optional image proof and computed SLA deadline."""
    return create_parent_concern(
        db,
        parent=parent,
        student_id=student_id,
        payload=payload,
        client_ip=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get(
    "/concerns/{concern_id}",
    status_code=status.HTTP_200_OK,
    response_model=ConcernDetailResponse,
)
def get_parent_concern_detail_endpoint(
    concern_id: uuid.UUID,
    db: DBSession,
    parent: ParentUser,
) -> ConcernDetailResponse:
    """Inspect concern updates strictly for an actively linked child."""
    return get_parent_concern_detail(db, parent=parent, concern_id=concern_id)


@router.get(
    "/children/{student_id}/trust-dashboard",
    status_code=status.HTTP_200_OK,
    response_model=ParentTrustDashboardResponse,
)
def get_parent_child_trust_dashboard_endpoint(
    student_id: uuid.UUID,
    db: DBSession,
    parent: ParentUser,
) -> ParentTrustDashboardResponse:
    """Compute Bharosa Trust SLA compliance scorecard strictly from real child/section logs."""
    return get_parent_child_trust_dashboard(db, parent=parent, student_id=student_id)
