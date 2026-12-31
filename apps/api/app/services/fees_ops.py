"""Services for Fees Structures, Student Invoices, and Append-Only Fee Receipts."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.academic import AcademicYear, SchoolClass, Section, StudentEnrolment
from app.models.enums import ConsentType, EnrolmentStatus, InvoiceStatus, LinkStatus, UserRole
from app.models.school import School
from app.models.trust_ops import FeePayment, FeeStructure, StudentFeeInvoice
from app.models.user import ParentStudent, StudentProfile, User
from app.schemas.trust_ops import (
    CreateFeeStructureRequest,
    FeeLedgerSummary,
    FeePaymentReceiptDetail,
    FeePaymentReceiptItem,
    FeeStructureItem,
    FeeStructureListResponse,
    GenerateInvoicesRequest,
    GenerateInvoicesResponse,
    ParentChildFeesResponse,
    ParentFeeInvoiceItem,
    RecordFeePaymentRequest,
    RecordFeePaymentResponse,
    SchoolFeeLedgerResponse,
    StudentFeeInvoiceItem,
)
from app.services.audit import record_audit_log
from app.services.consent import assert_student_consent
from app.services.syllabus import _require_school_id

PAYMENT_INSTRUCTIONS_DEFAULT = (
    "Pay fees at the school accounts office by Cash, UPI, or Card. "
    "Digital receipts appear here immediately once recorded by the office."
)


def _school_local_today(school: School):
    return datetime.now(ZoneInfo(school.timezone)).date()


def _effective_invoice_status(invoice: StudentFeeInvoice, *, today_local) -> InvoiceStatus:
    """Compute overdue/due-soon lifecycle accurately against school local calendar date."""
    if invoice.status == InvoiceStatus.WAIVED:
        return InvoiceStatus.WAIVED
    if invoice.paid_paise >= invoice.amount_paise:
        return InvoiceStatus.PAID
    if invoice.paid_paise > 0:
        if invoice.due_date < today_local:
            return InvoiceStatus.OVERDUE
        return InvoiceStatus.PARTIAL
    if invoice.due_date < today_local:
        return InvoiceStatus.OVERDUE
    if invoice.due_date <= today_local + timedelta(days=7):
        return InvoiceStatus.DUE_SOON
    return InvoiceStatus.PENDING


def _assert_active_parent_link(
    db: Session,
    *,
    school_id: uuid.UUID,
    parent_id: uuid.UUID,
    student_id: uuid.UUID,
) -> None:
    link = db.execute(
        select(ParentStudent.id).where(
            ParentStudent.school_id == school_id,
            ParentStudent.parent_id == parent_id,
            ParentStudent.student_id == student_id,
            ParentStudent.status == LinkStatus.ACTIVE,
        )
    ).scalar_one_or_none()
    if link is None:
        raise AppError(
            403,
            "PARENT_STUDENT_NOT_LINKED",
            "Active parent-child link required to access this student's records.",
        )


def _load_student_display_context(
    db: Session,
    *,
    school_id: uuid.UUID,
    student_ids: set[uuid.UUID],
) -> tuple[
    dict[uuid.UUID, User],
    dict[uuid.UUID, StudentProfile],
    dict[uuid.UUID, tuple[str, str]],
]:
    if not student_ids:
        return {}, {}, {}
    users = {
        u.id: u
        for u in db.execute(
            select(User).where(User.school_id == school_id, User.id.in_(student_ids))
        )
        .scalars()
        .all()
    }
    profiles = {
        p.user_id: p
        for p in db.execute(
            select(StudentProfile).where(
                StudentProfile.school_id == school_id,
                StudentProfile.user_id.in_(student_ids),
            )
        )
        .scalars()
        .all()
    }
    placement_rows = db.execute(
        select(StudentEnrolment.student_id, SchoolClass.name, Section.name)
        .join(
            Section,
            (Section.school_id == StudentEnrolment.school_id)
            & (Section.id == StudentEnrolment.section_id),
        )
        .join(
            SchoolClass,
            (SchoolClass.school_id == Section.school_id) & (SchoolClass.id == Section.class_id),
        )
        .where(
            StudentEnrolment.school_id == school_id,
            StudentEnrolment.student_id.in_(student_ids),
            StudentEnrolment.status == EnrolmentStatus.ACTIVE,
        )
    ).all()
    placements = {sid: (cname, sname) for sid, cname, sname in placement_rows}
    return users, profiles, placements


def _hydrate_payments_by_invoice(
    db: Session,
    *,
    school_id: uuid.UUID,
    invoice_ids: list[uuid.UUID],
) -> dict[uuid.UUID, list[FeePaymentReceiptItem]]:
    if not invoice_ids:
        return {}
    rows = db.execute(
        select(FeePayment, User.full_name)
        .join(
            User,
            (User.school_id == FeePayment.school_id) & (User.id == FeePayment.recorded_by_id),
        )
        .where(FeePayment.school_id == school_id, FeePayment.invoice_id.in_(invoice_ids))
        .order_by(FeePayment.paid_at.desc(), FeePayment.created_at.desc())
    ).all()
    grouped: dict[uuid.UUID, list[FeePaymentReceiptItem]] = defaultdict(list)
    for pay, recorder_name in rows:
        grouped[pay.invoice_id].append(
            FeePaymentReceiptItem(
                id=pay.id,
                invoice_id=pay.invoice_id,
                student_id=pay.student_id,
                amount_paise=pay.amount_paise,
                payment_mode=pay.payment_mode,
                receipt_number=pay.receipt_number,
                external_reference=pay.external_reference,
                notes=pay.notes,
                recorded_by_name=recorder_name,
                paid_at=pay.paid_at,
                created_at=pay.created_at,
            )
        )
    return grouped


def _to_school_invoice_item(
    inv: StudentFeeInvoice,
    *,
    today_local,
    student: User | None,
    profile: StudentProfile | None,
    placement: tuple[str, str] | None,
    payments: list[FeePaymentReceiptItem],
) -> StudentFeeInvoiceItem:
    return StudentFeeInvoiceItem(
        id=inv.id,
        student_id=inv.student_id,
        student_name=student.full_name if student else "Student",
        admission_number=profile.admission_number if profile else None,
        class_name=placement[0] if placement else None,
        section_name=placement[1] if placement else None,
        fee_structure_id=inv.fee_structure_id,
        title=inv.title,
        category=inv.category,
        amount_paise=inv.amount_paise,
        paid_paise=inv.paid_paise,
        balance_paise=max(0, inv.amount_paise - inv.paid_paise),
        due_date=inv.due_date,
        status=_effective_invoice_status(inv, today_local=today_local),
        last_reminded_at=inv.last_reminded_at,
        version=inv.version,
        payments=payments,
    )


def list_fee_structures(
    db: Session,
    *,
    actor: User,
    academic_year_id: uuid.UUID | None,
    class_id: uuid.UUID | None,
    is_active: bool | None,
    limit: int,
    offset: int,
) -> FeeStructureListResponse:
    """List paginated fee structures scoped strictly to the School Admin's school."""
    school_id = _require_school_id(actor)
    base_filter = [FeeStructure.school_id == school_id]
    if academic_year_id is not None:
        base_filter.append(FeeStructure.academic_year_id == academic_year_id)
    if class_id is not None:
        base_filter.append(FeeStructure.class_id == class_id)
    if is_active is not None:
        base_filter.append(FeeStructure.is_active == is_active)

    total = int(
        db.execute(select(func.count(FeeStructure.id)).where(*base_filter)).scalar_one()
    )
    rows = db.execute(
        select(FeeStructure, AcademicYear.name, SchoolClass.name)
        .join(
            AcademicYear,
            (AcademicYear.school_id == FeeStructure.school_id)
            & (AcademicYear.id == FeeStructure.academic_year_id),
        )
        .outerjoin(
            SchoolClass,
            (SchoolClass.school_id == FeeStructure.school_id)
            & (SchoolClass.id == FeeStructure.class_id),
        )
        .where(*base_filter)
        .order_by(FeeStructure.due_date.asc(), FeeStructure.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()

    structure_ids = [item.id for item, _, _ in rows]
    counts: dict[uuid.UUID, int] = {}
    if structure_ids:
        for sid, cnt in db.execute(
            select(StudentFeeInvoice.fee_structure_id, func.count(StudentFeeInvoice.id))
            .where(
                StudentFeeInvoice.school_id == school_id,
                StudentFeeInvoice.fee_structure_id.in_(structure_ids),
            )
            .group_by(StudentFeeInvoice.fee_structure_id)
        ).all():
            counts[sid] = int(cnt)

    return FeeStructureListResponse(
        items=[
            FeeStructureItem(
                id=struct.id,
                academic_year_id=struct.academic_year_id,
                academic_year_name=year_name,
                class_id=struct.class_id,
                class_name=class_name,
                title=struct.title,
                category=struct.category,
                amount_paise=struct.amount_paise,
                due_date=struct.due_date,
                is_active=struct.is_active,
                invoice_count=counts.get(struct.id, 0),
                created_at=struct.created_at,
            )
            for struct, year_name, class_name in rows
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


def create_fee_structure(
    db: Session,
    *,
    actor: User,
    payload: CreateFeeStructureRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> FeeStructureItem:
    """Create a school-wide or class fee definition stored strictly in integer paise."""
    school_id = _require_school_id(actor)
    year = db.execute(
        select(AcademicYear).where(
            AcademicYear.school_id == school_id,
            AcademicYear.id == payload.academic_year_id,
        )
    ).scalar_one_or_none()
    if year is None:
        raise AppError(404, "ACADEMIC_YEAR_NOT_FOUND", "Academic year not found.")

    class_name: str | None = None
    if payload.class_id is not None:
        cls = db.execute(
            select(SchoolClass).where(
                SchoolClass.school_id == school_id,
                SchoolClass.id == payload.class_id,
            )
        ).scalar_one_or_none()
        if cls is None:
            raise AppError(404, "CLASS_NOT_FOUND", "Class not found.")
        class_name = cls.name

    structure = FeeStructure(
        school_id=school_id,
        academic_year_id=year.id,
        class_id=payload.class_id,
        title=payload.title,
        category=payload.category,
        amount_paise=payload.amount_paise,
        due_date=payload.due_date,
        is_active=True,
        created_by_id=actor.id,
    )
    db.add(structure)
    db.flush()

    record_audit_log(
        db,
        action="FEE_STRUCTURE_CREATED",
        entity_type="fee_structure",
        entity_id=structure.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "title": structure.title,
            "category": structure.category.value,
            "amount_paise": structure.amount_paise,
            "due_date": structure.due_date.isoformat(),
        },
    )
    db.commit()
    return FeeStructureItem(
        id=structure.id,
        academic_year_id=structure.academic_year_id,
        academic_year_name=year.name,
        class_id=structure.class_id,
        class_name=class_name,
        title=structure.title,
        category=structure.category,
        amount_paise=structure.amount_paise,
        due_date=structure.due_date,
        is_active=structure.is_active,
        invoice_count=0,
        created_at=structure.created_at,
    )


def generate_fee_invoices(
    db: Session,
    *,
    actor: User,
    structure_id: uuid.UUID,
    payload: GenerateInvoicesRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> GenerateInvoicesResponse:
    """Issue invoices for active students matching the fee structure cleanly & idempotently."""
    school_id = _require_school_id(actor)
    school = db.get(School, school_id)
    if school is None:
        raise AppError(404, "SCHOOL_NOT_FOUND", "School not found.")

    structure = db.execute(
        select(FeeStructure)
        .where(FeeStructure.school_id == school_id, FeeStructure.id == structure_id)
        .with_for_update()
    ).scalar_one_or_none()
    if structure is None:
        raise AppError(404, "FEE_STRUCTURE_NOT_FOUND", "Fee structure not found.")

    enrol_stmt = (
        select(StudentEnrolment.student_id)
        .join(
            Section,
            (Section.school_id == StudentEnrolment.school_id)
            & (Section.id == StudentEnrolment.section_id),
        )
        .where(
            StudentEnrolment.school_id == school_id,
            StudentEnrolment.academic_year_id == structure.academic_year_id,
            StudentEnrolment.status == EnrolmentStatus.ACTIVE,
        )
    )
    if payload.section_id is not None:
        sec = db.execute(
            select(Section).where(
                Section.school_id == school_id,
                Section.id == payload.section_id,
            )
        ).scalar_one_or_none()
        if sec is None:
            raise AppError(404, "SECTION_NOT_FOUND", "Section not found.")
        if sec.academic_year_id != structure.academic_year_id:
            raise AppError(
                409,
                "ACADEMIC_YEAR_MISMATCH",
                "Section belongs to a different academic year than the fee structure.",
            )
        if structure.class_id is not None and sec.class_id != structure.class_id:
            raise AppError(
                409,
                "CLASS_MISMATCH",
                "Section class does not match the selected fee structure.",
            )
        enrol_stmt = enrol_stmt.where(StudentEnrolment.section_id == sec.id)
    elif structure.class_id is not None:
        enrol_stmt = enrol_stmt.where(Section.class_id == structure.class_id)

    target_students = list(dict.fromkeys(db.execute(enrol_stmt).scalars().all()))
    existing_students = set(
        db.execute(
            select(StudentFeeInvoice.student_id).where(
                StudentFeeInvoice.school_id == school_id,
                StudentFeeInvoice.fee_structure_id == structure.id,
            )
        )
        .scalars()
        .all()
    )

    today_local = _school_local_today(school)
    initial_status = (
        InvoiceStatus.OVERDUE
        if structure.due_date < today_local
        else (
            InvoiceStatus.DUE_SOON
            if structure.due_date <= today_local + timedelta(days=7)
            else InvoiceStatus.PENDING
        )
    )

    created_count = 0
    skipped_count = 0
    for student_id in target_students:
        if student_id in existing_students:
            skipped_count += 1
            continue
        db.add(
            StudentFeeInvoice(
                school_id=school_id,
                academic_year_id=structure.academic_year_id,
                student_id=student_id,
                fee_structure_id=structure.id,
                title=structure.title,
                category=structure.category,
                amount_paise=structure.amount_paise,
                paid_paise=0,
                due_date=structure.due_date,
                status=initial_status,
                version=1,
            )
        )
        created_count += 1

    db.flush()
    record_audit_log(
        db,
        action="FEE_INVOICES_GENERATED",
        entity_type="fee_structure",
        entity_id=structure.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={"created_count": created_count, "skipped_count": skipped_count},
    )
    db.commit()
    return GenerateInvoicesResponse(
        structure_id=structure.id,
        created_count=created_count,
        skipped_count=skipped_count,
    )


def list_school_fee_ledger(
    db: Session,
    *,
    actor: User,
    status_filter: InvoiceStatus | None,
    academic_year_id: uuid.UUID | None,
    student_id: uuid.UUID | None,
    search: str | None,
    limit: int,
    offset: int,
) -> SchoolFeeLedgerResponse:
    """List School Admin fee ledger rows and real KPI totals in integer paise."""
    school_id = _require_school_id(actor)
    school = db.get(School, school_id)
    if school is None:
        raise AppError(404, "SCHOOL_NOT_FOUND", "School not found.")
    today_local = _school_local_today(school)

    stmt = (
        select(StudentFeeInvoice)
        .join(
            User,
            (User.school_id == StudentFeeInvoice.school_id)
            & (User.id == StudentFeeInvoice.student_id),
        )
        .outerjoin(
            StudentProfile,
            (StudentProfile.school_id == User.school_id) & (StudentProfile.user_id == User.id),
        )
        .where(StudentFeeInvoice.school_id == school_id)
    )
    if academic_year_id is not None:
        stmt = stmt.where(StudentFeeInvoice.academic_year_id == academic_year_id)
    if student_id is not None:
        stmt = stmt.where(StudentFeeInvoice.student_id == student_id)
    if search and search.strip():
        needle = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                User.full_name.ilike(needle),
                StudentProfile.admission_number.ilike(needle),
                StudentFeeInvoice.title.ilike(needle),
            )
        )

    all_matching = db.execute(
        stmt.order_by(StudentFeeInvoice.due_date.asc(), StudentFeeInvoice.created_at.desc())
    ).scalars().all()

    total_billed = 0
    total_collected = 0
    due_within_7 = 0
    overdue_balance = 0
    overdue_count = 0
    paid_count = 0

    filtered_invoices: list[StudentFeeInvoice] = []
    for inv in all_matching:
        eff_status = _effective_invoice_status(inv, today_local=today_local)
        balance = max(0, inv.amount_paise - inv.paid_paise)
        if eff_status != InvoiceStatus.WAIVED:
            total_billed += inv.amount_paise
        total_collected += inv.paid_paise
        if eff_status == InvoiceStatus.PAID:
            paid_count += 1
        elif eff_status == InvoiceStatus.OVERDUE:
            overdue_count += 1
            overdue_balance += balance
        elif eff_status == InvoiceStatus.DUE_SOON or (
            eff_status == InvoiceStatus.PARTIAL and inv.due_date <= today_local + timedelta(days=7)
        ):
            if inv.due_date < today_local:
                overdue_balance += balance
            else:
                due_within_7 += balance

        if status_filter is None or eff_status == status_filter:
            filtered_invoices.append(inv)

    page_rows = filtered_invoices[offset : offset + limit]
    sids = {inv.student_id for inv in page_rows}
    users, profiles, placements = _load_student_display_context(
        db, school_id=school_id, student_ids=sids
    )
    payments_map = _hydrate_payments_by_invoice(
        db, school_id=school_id, invoice_ids=[inv.id for inv in page_rows]
    )

    return SchoolFeeLedgerResponse(
        summary=FeeLedgerSummary(
            total_billed_paise=total_billed,
            total_collected_paise=total_collected,
            due_within_7_days_paise=due_within_7,
            overdue_balance_paise=overdue_balance,
            total_invoices=len(all_matching),
            overdue_count=overdue_count,
            paid_count=paid_count,
        ),
        items=[
            _to_school_invoice_item(
                inv,
                today_local=today_local,
                student=users.get(inv.student_id),
                profile=profiles.get(inv.student_id),
                placement=placements.get(inv.student_id),
                payments=payments_map.get(inv.id, []),
            )
            for inv in page_rows
        ],
        total=len(filtered_invoices),
        limit=limit,
        offset=offset,
    )


def record_fee_payment(
    db: Session,
    *,
    actor: User,
    invoice_id: uuid.UUID,
    payload: RecordFeePaymentRequest,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> RecordFeePaymentResponse:
    """Append an immutable receipt and update student_fee_invoices under deterministic locks."""
    school_id = _require_school_id(actor)

    # Lock School -> StudentFeeInvoice in strict parent-before-child hierarchy so
    # sequential receipt codes never race or deadlock across concurrent requests.
    school = db.execute(
        select(School).where(School.id == school_id).with_for_update()
    ).scalar_one_or_none()
    if school is None:
        raise AppError(404, "SCHOOL_NOT_FOUND", "School not found.")

    if payload.client_request_id:
        existing = db.execute(
            select(FeePayment).where(
                FeePayment.school_id == school_id,
                FeePayment.client_request_id == payload.client_request_id,
            )
        ).scalar_one_or_none()
        if existing is not None:
            if (
                existing.invoice_id != invoice_id
                or existing.amount_paise != payload.amount_paise
                or existing.payment_mode != payload.payment_mode
            ):
                raise AppError(
                    409,
                    "FEE_PAYMENT_IDEMPOTENCY_CONFLICT",
                    "This payment reference was already used with different details.",
                )
            inv = db.execute(
                select(StudentFeeInvoice).where(
                    StudentFeeInvoice.school_id == school_id,
                    StudentFeeInvoice.id == existing.invoice_id,
                )
            ).scalar_one()
            today_local = _school_local_today(school)
            users, profiles, placements = _load_student_display_context(
                db, school_id=school_id, student_ids={inv.student_id}
            )
            pay_map = _hydrate_payments_by_invoice(
                db, school_id=school_id, invoice_ids=[inv.id]
            )
            pay_item = next(p for p in pay_map[inv.id] if p.id == existing.id)
            return RecordFeePaymentResponse(
                invoice=_to_school_invoice_item(
                    inv,
                    today_local=today_local,
                    student=users.get(inv.student_id),
                    profile=profiles.get(inv.student_id),
                    placement=placements.get(inv.student_id),
                    payments=pay_map[inv.id],
                ),
                payment=pay_item,
            )

    invoice = db.execute(
        select(StudentFeeInvoice)
        .where(
            StudentFeeInvoice.school_id == school_id,
            StudentFeeInvoice.id == invoice_id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if invoice is None:
        raise AppError(404, "FEE_INVOICE_NOT_FOUND", "Student fee invoice not found.")

    if (
        payload.expected_version is not None
        and invoice.version != payload.expected_version
    ):
        raise AppError(
            409,
            "INVOICE_VERSION_CONFLICT",
            "This fee invoice changed concurrently. Refresh and review the balance first.",
        )

    if invoice.status == InvoiceStatus.WAIVED:
        raise AppError(409, "INVOICE_WAIVED", "Cannot record payments against a waived invoice.")

    remaining_paise = invoice.amount_paise - invoice.paid_paise
    if remaining_paise <= 0:
        raise AppError(409, "INVOICE_ALREADY_PAID", "This invoice is already paid in full.")
    if payload.amount_paise > remaining_paise:
        raise AppError(
            409,
            "FEE_OVERPAYMENT",
            f"Payment exceeds remaining balance ({remaining_paise} paise).",
        )

    today_local = _school_local_today(school)
    existing_receipt_count = int(
        db.execute(
            select(func.count(FeePayment.id)).where(FeePayment.school_id == school_id)
        ).scalar_one()
    )
    receipt_number = f"REC-{today_local.year}-{existing_receipt_count + 1:04d}"

    now_utc = datetime.now(UTC)
    payment = FeePayment(
        school_id=school_id,
        invoice_id=invoice.id,
        student_id=invoice.student_id,
        amount_paise=payload.amount_paise,
        payment_mode=payload.payment_mode,
        receipt_number=receipt_number,
        external_reference=payload.external_reference,
        notes=payload.notes,
        recorded_by_id=actor.id,
        paid_at=now_utc,
        client_request_id=payload.client_request_id,
    )
    before_paid = invoice.paid_paise
    before_status = invoice.status.value

    invoice.paid_paise = before_paid + payload.amount_paise
    invoice.version += 1
    invoice.status = _effective_invoice_status(invoice, today_local=today_local)

    db.add(payment)
    try:
        db.flush()
    except IntegrityError as exc:
        raise AppError(
            409,
            "FEE_PAYMENT_CONFLICT",
            "Concurrent fee receipt detected. Please retry after refreshing.",
        ) from exc

    record_audit_log(
        db,
        action="FEE_PAYMENT_RECORDED",
        entity_type="fee_payment",
        entity_id=payment.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        before_state={"paid_paise": before_paid, "status": before_status},
        after_state={
            "student_id": str(invoice.student_id),
            "invoice_id": str(invoice.id),
            "amount_paise": payment.amount_paise,
            "payment_mode": payment.payment_mode.value,
            "receipt_number": payment.receipt_number,
            "paid_paise": invoice.paid_paise,
            "status": invoice.status.value,
        },
    )
    db.commit()

    users, profiles, placements = _load_student_display_context(
        db, school_id=school_id, student_ids={invoice.student_id}
    )
    pay_map = _hydrate_payments_by_invoice(
        db, school_id=school_id, invoice_ids=[invoice.id]
    )
    pay_item = next(p for p in pay_map[invoice.id] if p.id == payment.id)
    return RecordFeePaymentResponse(
        invoice=_to_school_invoice_item(
            invoice,
            today_local=today_local,
            student=users.get(invoice.student_id),
            profile=profiles.get(invoice.student_id),
            placement=placements.get(invoice.student_id),
            payments=pay_map[invoice.id],
        ),
        payment=pay_item,
    )


def send_fee_reminder(
    db: Session,
    *,
    actor: User,
    invoice_id: uuid.UUID,
    client_ip: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> StudentFeeInvoiceItem:
    """Record an audited overdue/due fee reminder timestamp without sending bulk SMS."""
    school_id = _require_school_id(actor)
    school = db.get(School, school_id)
    if school is None:
        raise AppError(404, "SCHOOL_NOT_FOUND", "School not found.")

    invoice = db.execute(
        select(StudentFeeInvoice)
        .where(StudentFeeInvoice.school_id == school_id, StudentFeeInvoice.id == invoice_id)
        .with_for_update()
    ).scalar_one_or_none()
    if invoice is None:
        raise AppError(404, "FEE_INVOICE_NOT_FOUND", "Student fee invoice not found.")

    today_local = _school_local_today(school)
    eff_status = _effective_invoice_status(invoice, today_local=today_local)
    if eff_status in (InvoiceStatus.PAID, InvoiceStatus.WAIVED):
        raise AppError(
            409,
            "FEE_INVOICE_SETTLED",
            "Reminders apply only to invoices with an outstanding balance.",
        )

    invoice.last_reminded_at = datetime.now(UTC)
    db.flush()

    record_audit_log(
        db,
        action="FEE_REMINDER_SENT",
        entity_type="student_fee_invoice",
        entity_id=invoice.id,
        school_id=school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=request_id,
        ip_address=client_ip,
        user_agent=user_agent,
        after_state={
            "student_id": str(invoice.student_id),
            "balance_paise": invoice.amount_paise - invoice.paid_paise,
        },
    )
    db.commit()

    users, profiles, placements = _load_student_display_context(
        db, school_id=school_id, student_ids={invoice.student_id}
    )
    pay_map = _hydrate_payments_by_invoice(
        db, school_id=school_id, invoice_ids=[invoice.id]
    )
    return _to_school_invoice_item(
        invoice,
        today_local=today_local,
        student=users.get(invoice.student_id),
        profile=profiles.get(invoice.student_id),
        placement=placements.get(invoice.student_id),
        payments=pay_map.get(invoice.id, []),
    )


def get_fee_payment_receipt_detail(
    db: Session,
    *,
    actor: User,
    payment_id: uuid.UUID,
) -> FeePaymentReceiptDetail:
    """Return an itemized fee receipt after checking school/parent ownership & consent."""
    school_id = _require_school_id(actor)
    row = db.execute(
        select(FeePayment, StudentFeeInvoice, School, User.full_name)
        .join(
            StudentFeeInvoice,
            (StudentFeeInvoice.school_id == FeePayment.school_id)
            & (StudentFeeInvoice.id == FeePayment.invoice_id),
        )
        .join(School, School.id == FeePayment.school_id)
        .join(
            User,
            (User.school_id == FeePayment.school_id) & (User.id == FeePayment.recorded_by_id),
        )
        .where(FeePayment.school_id == school_id, FeePayment.id == payment_id)
    ).first()
    if row is None:
        raise AppError(404, "RECEIPT_NOT_FOUND", "Fee receipt not found.")

    payment, invoice, school, recorder_name = row
    if actor.role == UserRole.PARENT:
        _assert_active_parent_link(
            db,
            school_id=school_id,
            parent_id=actor.id,
            student_id=payment.student_id,
        )
        assert_student_consent(
            db,
            school_id=school_id,
            student_id=payment.student_id,
            consent_type=ConsentType.DATA_PROCESSING,
        )
    elif actor.role != UserRole.SCHOOL_ADMIN:
        raise AppError(403, "FORBIDDEN", "Not authorized to inspect fee receipts.")

    users, profiles, placements = _load_student_display_context(
        db, school_id=school_id, student_ids={payment.student_id}
    )
    student_user = users.get(payment.student_id)
    profile = profiles.get(payment.student_id)
    placement = placements.get(payment.student_id)

    return FeePaymentReceiptDetail(
        id=payment.id,
        receipt_number=payment.receipt_number,
        school_name=school.name,
        school_code=school.code,
        invoice_id=invoice.id,
        invoice_title=invoice.title,
        category=invoice.category,
        student_id=payment.student_id,
        student_name=student_user.full_name if student_user else "Student",
        admission_number=profile.admission_number if profile else None,
        class_name=placement[0] if placement else None,
        section_name=placement[1] if placement else None,
        amount_paise=payment.amount_paise,
        invoice_total_paise=invoice.amount_paise,
        invoice_paid_paise=invoice.paid_paise,
        balance_paise=max(0, invoice.amount_paise - invoice.paid_paise),
        payment_mode=payment.payment_mode,
        external_reference=payment.external_reference,
        notes=payment.notes,
        recorded_by_name=recorder_name,
        paid_at=payment.paid_at,
    )


def get_parent_child_fees(
    db: Session,
    *,
    parent: User,
    student_id: uuid.UUID,
) -> ParentChildFeesResponse:
    """Return actively linked child's fee invoices & receipts when DATA_PROCESSING consent holds."""
    school_id = _require_school_id(parent)
    school = db.get(School, school_id)
    if school is None:
        raise AppError(404, "SCHOOL_NOT_FOUND", "School not found.")

    _assert_active_parent_link(
        db, school_id=school_id, parent_id=parent.id, student_id=student_id
    )
    assert_student_consent(
        db,
        school_id=school_id,
        student_id=student_id,
        consent_type=ConsentType.DATA_PROCESSING,
    )

    today_local = _school_local_today(school)
    invoices = db.execute(
        select(StudentFeeInvoice)
        .where(
            StudentFeeInvoice.school_id == school_id,
            StudentFeeInvoice.student_id == student_id,
        )
        .order_by(StudentFeeInvoice.due_date.asc(), StudentFeeInvoice.created_at.desc())
    ).scalars().all()

    users, _, placements = _load_student_display_context(
        db, school_id=school_id, student_ids={student_id}
    )
    student_user = users.get(student_id)
    placement = placements.get(student_id)
    pay_map = _hydrate_payments_by_invoice(
        db, school_id=school_id, invoice_ids=[inv.id for inv in invoices]
    )

    total_due = 0
    total_paid = 0
    parent_items: list[ParentFeeInvoiceItem] = []
    for inv in invoices:
        eff_status = _effective_invoice_status(inv, today_local=today_local)
        balance = max(0, inv.amount_paise - inv.paid_paise)
        total_paid += inv.paid_paise
        if eff_status != InvoiceStatus.WAIVED:
            total_due += balance
        parent_items.append(
            ParentFeeInvoiceItem(
                id=inv.id,
                title=inv.title,
                category=inv.category,
                amount_paise=inv.amount_paise,
                paid_paise=inv.paid_paise,
                balance_paise=balance,
                due_date=inv.due_date,
                status=eff_status,
                last_reminded_at=inv.last_reminded_at,
                payments=pay_map.get(inv.id, []),
            )
        )

    return ParentChildFeesResponse(
        student_id=student_id,
        full_name=student_user.full_name if student_user else "Student",
        class_name=placement[0] if placement else None,
        section_name=placement[1] if placement else None,
        total_due_paise=total_due,
        total_paid_paise=total_paid,
        payment_instructions=PAYMENT_INSTRUCTIONS_DEFAULT,
        invoices=parent_items,
    )
