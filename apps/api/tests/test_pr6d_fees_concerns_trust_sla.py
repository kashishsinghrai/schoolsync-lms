"""PostgreSQL security, trigger, concurrency, and Trust SLA tests for Phase 6D."""

from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, update
from sqlalchemy.exc import DBAPIError, ProgrammingError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.main import create_app
from app.models import (
    AuditLog,
    ConcernUpdate,
    ConsentCaptureChannel,
    ConsentStatus,
    ConsentType,
    FeePayment,
    SchoolClass,
    StudentFeeInvoice,
)
from app.models.attendance import AttendanceSession
from app.models.enums import AttendanceSessionStatus
from app.models.governance import ParentConsent
from app.models.homework_doubts import DoubtThread
from app.models.syllabus import Subject
from app.services.email import InMemoryTestEmailAdapter
from tests.test_pr2b_super_admin_approval import _get_or_create_test_super_admin
from tests.test_pr6a_ai_gateway_syllabus import _login_headers, _seed_two_schools_curriculum

_PNG_1X1_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc````\x00\x00\x00"
    b"\x05\x00\x01\xa5\xf6E@\x00\x00\x00\x00IEND\xaeB`\x82"
)
_PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"


def test_fees_lifecycle_overpayment_idempotency_concurrency_and_immutability(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
    tmp_path,
) -> None:
    """Verify paise math, overpayment rejection, concurrency locks, and append-only triggers."""
    seed = _seed_two_schools_curriculum(pg_session_factory)
    school_a_id = seed["school_a_id"]
    school_a_code = str(seed["school_a_code"])
    year_a_id = seed["year_a_id"]
    section_a_id = seed["section_a_id"]
    student_a_id = seed["student_sec_a_id"]
    student_b_id = seed["student_sec_b_id"]
    password = str(seed["password"])

    runtime = pg_runtime_settings.model_copy(
        update={"attachment_storage_dir": str(tmp_path / "attachments_6d_fees")}
    )
    app = create_app(runtime, session_factory=pg_session_factory)

    with TestClient(app) as client:
        admin_hdr = _login_headers(
            client,
            school_code=school_a_code,
            identifier=str(seed["admin_a_email"]),
            password=password,
            role="SCHOOL_ADMIN",
        )
        admin_b_hdr = _login_headers(
            client,
            school_code=str(seed["school_b_code"]),
            identifier=str(seed["admin_b_email"]),
            password=password,
            role="SCHOOL_ADMIN",
        )
        teacher_hdr = _login_headers(
            client,
            school_code=school_a_code,
            identifier=str(seed["teacher_a_email"]),
            password=password,
            role="TEACHER",
        )
        parent_a_hdr = _login_headers(
            client,
            school_code=school_a_code,
            identifier=str(seed["parent_a_email"]),
            password=password,
            role="PARENT",
        )
        parent_b_hdr = _login_headers(
            client,
            school_code=school_a_code,
            identifier=str(seed["parent_b_email"]),
            password=password,
            role="PARENT",
        )
        student_hdr = _login_headers(
            client,
            school_code=school_a_code,
            identifier=str(seed["student_sec_a_adm"]),
            password=password,
            role="STUDENT",
        )

        # Resolve class_a ID from PostgreSQL for class-scoped structure creation.
        with pg_session_factory() as db:
            class_a_id = db.execute(
                select(SchoolClass.id).where(SchoolClass.school_id == school_a_id)
            ).scalar_one()

        # Negative and zero paise amounts fail schema validation.
        bad_struct = client.post(
            "/api/v1/school/fee-structures",
            headers=admin_hdr,
            json={
                "academic_year_id": str(year_a_id),
                "class_id": str(class_a_id),
                "title": "Invalid Zero Fee",
                "category": "TUITION",
                "amount_paise": 0,
                "due_date": (date.today() - timedelta(days=2)).isoformat(),
            },
        )
        assert bad_struct.status_code == 422

        # Teacher & Student cannot create fee structures or access School Admin fee ledger.
        assert (
            client.get("/api/v1/school/fee-ledger", headers=teacher_hdr).status_code == 403
        )
        assert (
            client.get("/api/v1/school/fee-ledger", headers=student_hdr).status_code == 403
        )

        # Create an overdue fee structure (250000 paise = Rs 2,500) for Grade 8.
        overdue_due = (date.today() - timedelta(days=3)).isoformat()
        struct_res = client.post(
            "/api/v1/school/fee-structures",
            headers=admin_hdr,
            json={
                "academic_year_id": str(year_a_id),
                "class_id": str(class_a_id),
                "title": "Term 2 Tuition Fee",
                "category": "TUITION",
                "amount_paise": 250000,
                "due_date": overdue_due,
            },
        )
        assert struct_res.status_code == 201, struct_res.text
        structure_id = struct_res.json()["id"]

        # Cross-school admin cannot view or generate invoices for School A's structure.
        assert (
            client.post(
                f"/api/v1/school/fee-structures/{structure_id}/generate-invoices",
                headers=admin_b_hdr,
                json={},
            ).status_code
            == 404
        )

        # Generate invoices for Section A (student_sec_a), then repeat idempotently.
        gen_1 = client.post(
            f"/api/v1/school/fee-structures/{structure_id}/generate-invoices",
            headers=admin_hdr,
            json={"section_id": str(section_a_id)},
        )
        assert gen_1.status_code == 200, gen_1.text
        assert gen_1.json()["created_count"] == 1
        assert gen_1.json()["skipped_count"] == 0

        gen_2 = client.post(
            f"/api/v1/school/fee-structures/{structure_id}/generate-invoices",
            headers=admin_hdr,
            json={"section_id": str(section_a_id)},
        )
        assert gen_2.status_code == 200
        assert gen_2.json()["created_count"] == 0
        assert gen_2.json()["skipped_count"] == 1

        ledger_res = client.get("/api/v1/school/fee-ledger", headers=admin_hdr)
        assert ledger_res.status_code == 200, ledger_res.text
        ledger = ledger_res.json()
        assert ledger["summary"]["overdue_count"] == 1
        assert ledger["summary"]["overdue_balance_paise"] == 250000
        inv = ledger["items"][0]
        inv_id = inv["id"]
        assert inv["status"] == "OVERDUE"

        # Record audited reminder on overdue invoice.
        remind_res = client.post(
            f"/api/v1/school/fee-invoices/{inv_id}/remind", headers=admin_hdr
        )
        assert remind_res.status_code == 200
        assert remind_res.json()["last_reminded_at"] is not None

        # Reject overpayment cleanly (409).
        over_res = client.post(
            f"/api/v1/school/fee-invoices/{inv_id}/payments",
            headers=admin_hdr,
            json={
                "amount_paise": 250001,
                "payment_mode": "UPI",
                "external_reference": "UTR-TOO-HIGH",
            },
        )
        assert over_res.status_code == 409
        assert over_res.json()["error"]["code"] == "FEE_OVERPAYMENT"

        # Idempotent client_request_id replays exact receipt without double charging, and
        # rejects reuse of same client_request_id with different payment details.
        req_id = f"pay-{uuid.uuid4().hex[:12]}"
        first_pay = client.post(
            f"/api/v1/school/fee-invoices/{inv_id}/payments",
            headers=admin_hdr,
            json={
                "amount_paise": 100000,
                "payment_mode": "CASH",
                "notes": "First instalment",
                "client_request_id": req_id,
            },
        )
        assert first_pay.status_code == 201, first_pay.text
        receipt_num_1 = first_pay.json()["payment"]["receipt_number"]
        payment_1_id = first_pay.json()["payment"]["id"]
        assert receipt_num_1.startswith("REC-")
        assert first_pay.json()["invoice"]["paid_paise"] == 100000
        assert first_pay.json()["invoice"]["balance_paise"] == 150000

        replay_pay = client.post(
            f"/api/v1/school/fee-invoices/{inv_id}/payments",
            headers=admin_hdr,
            json={
                "amount_paise": 100000,
                "payment_mode": "CASH",
                "notes": "First instalment",
                "client_request_id": req_id,
            },
        )
        assert replay_pay.status_code == 201
        assert replay_pay.json()["payment"]["id"] == payment_1_id
        assert replay_pay.json()["invoice"]["paid_paise"] == 100000

        conflict_replay = client.post(
            f"/api/v1/school/fee-invoices/{inv_id}/payments",
            headers=admin_hdr,
            json={
                "amount_paise": 50000,
                "payment_mode": "CASH",
                "client_request_id": req_id,
            },
        )
        assert conflict_replay.status_code == 409

        # Race two concurrent requests trying to pay the remaining 150000 paise simultaneously.
        # Strict School -> Invoice locking must let exactly one succeed and cleanly 409 the loser.
        barrier = Barrier(2)

        def _race_final_payment(tag: str) -> int:
            with TestClient(app) as worker_client:
                barrier.wait(timeout=10)
                res = worker_client.post(
                    f"/api/v1/school/fee-invoices/{inv_id}/payments",
                    headers=admin_hdr,
                    json={
                        "amount_paise": 150000,
                        "payment_mode": "UPI",
                        "external_reference": f"UTR-{tag}",
                        "client_request_id": f"race-{tag}-{uuid.uuid4().hex[:6]}",
                    },
                )
                return res.status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(_race_final_payment, ["t1", "t2"]))
        assert sorted(statuses) == [201, 409], statuses

        # Reminder on settled PAID invoice cleanly returns 409.
        assert (
            client.post(
                f"/api/v1/school/fee-invoices/{inv_id}/remind", headers=admin_hdr
            ).status_code
            == 409
        )

        # Parent A sees child A's paid invoice & receipt; Parent B (non-linked in same school)
        # cannot view Child A fees or download Child A's receipt (403).
        p_fees = client.get(
            f"/api/v1/parent/children/{student_a_id}/fees", headers=parent_a_hdr
        )
        assert p_fees.status_code == 200, p_fees.text
        assert p_fees.json()["total_paid_paise"] == 250000
        assert p_fees.json()["total_due_paise"] == 0
        assert (
            client.get(
                f"/api/v1/parent/fee-payments/{payment_1_id}/receipt", headers=parent_a_hdr
            ).status_code
            == 200
        )

        assert (
            client.get(
                f"/api/v1/parent/children/{student_a_id}/fees", headers=parent_b_hdr
            ).status_code
            == 403
        )
        assert (
            client.get(
                f"/api/v1/parent/fee-payments/{payment_1_id}/receipt", headers=parent_b_hdr
            ).status_code
            == 403
        )

        # Student B still has no invoice yet unless generated for all classes.
        p_b_fees = client.get(
            f"/api/v1/parent/children/{student_b_id}/fees", headers=parent_b_hdr
        )
        assert p_b_fees.status_code == 200
        assert p_b_fees.json()["invoices"] == []

    # Direct PostgreSQL check as schoolsync_app: fee_payments rejects UPDATE/DELETE.
    with pg_session_factory() as db:
        inv_row = db.execute(
            select(StudentFeeInvoice).where(StudentFeeInvoice.school_id == school_a_id)
        ).scalar_one()
        assert inv_row.paid_paise == 250000
        with pytest.raises((ProgrammingError, DBAPIError)):
            db.execute(
                update(FeePayment)
                .where(FeePayment.school_id == school_a_id)
                .values(amount_paise=1)
            )
            db.flush()
        db.rollback()
        with pytest.raises((ProgrammingError, DBAPIError)):
            db.execute(delete(FeePayment).where(FeePayment.school_id == school_a_id))
            db.flush()
        db.rollback()


def test_concerns_sla_consent_privacy_and_trust_dashboard(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
    tmp_path,
) -> None:
    """Verify concern image uploads, version conflicts, consent gates, SLA math, and audit PII."""
    seed = _seed_two_schools_curriculum(pg_session_factory)
    school_a_id = seed["school_a_id"]
    school_a_code = str(seed["school_a_code"])
    year_a_id = seed["year_a_id"]
    section_a_id = seed["section_a_id"]
    teacher_a_id = seed["teacher_a_id"]
    parent_a_id = seed["parent_a_id"]
    student_a_id = seed["student_sec_a_id"]
    password = str(seed["password"])

    runtime = pg_runtime_settings.model_copy(
        update={"attachment_storage_dir": str(tmp_path / "attachments_6d_concerns")}
    )
    app = create_app(
        runtime,
        session_factory=pg_session_factory,
        email_adapter=InMemoryTestEmailAdapter(app_env="test"),
    )

    with TestClient(app) as client:
        admin_hdr = _login_headers(
            client,
            school_code=school_a_code,
            identifier=str(seed["admin_a_email"]),
            password=password,
            role="SCHOOL_ADMIN",
        )
        teacher_hdr = _login_headers(
            client,
            school_code=school_a_code,
            identifier=str(seed["teacher_a_email"]),
            password=password,
            role="TEACHER",
        )
        unassigned_teacher_hdr = _login_headers(
            client,
            school_code=school_a_code,
            identifier=str(seed["teacher_unassigned_email"]),
            password=password,
            role="TEACHER",
        )
        parent_a_hdr = _login_headers(
            client,
            school_code=school_a_code,
            identifier=str(seed["parent_a_email"]),
            password=password,
            role="PARENT",
        )
        parent_b_hdr = _login_headers(
            client,
            school_code=school_a_code,
            identifier=str(seed["parent_b_email"]),
            password=password,
            role="PARENT",
        )

        # Upload both a PNG image and a PDF: concerns must allow PNG and reject PDF cleanly.
        png_up = client.post(
            "/api/v1/attachments",
            headers=parent_a_hdr,
            files={"file": ("bus_route.png", _PNG_1X1_BYTES, "image/png")},
        )
        assert png_up.status_code == 201, png_up.text
        png_key = png_up.json()["storage_key"]

        pdf_up = client.post(
            "/api/v1/attachments",
            headers=parent_a_hdr,
            files={"file": ("doc.pdf", _PDF_BYTES, "application/pdf")},
        )
        assert pdf_up.status_code == 201
        pdf_key = pdf_up.json()["storage_key"]

        bad_concern = client.post(
            f"/api/v1/parent/children/{student_a_id}/concerns",
            headers=parent_a_hdr,
            json={
                "category": "BUS",
                "subject": "Bus stop timing",
                "message_text": "PDF should not pass image-only guard.",
                "attachment_key": pdf_key,
            },
        )
        assert bad_concern.status_code == 400
        assert bad_concern.json()["error"]["code"] == "INVALID_CONCERN_ATTACHMENT"

        # Configure school Trust SLAs (24h doubt/concern turnaround, 90% attendance SLA).
        sla_put = client.put(
            "/api/v1/school/trust-slas",
            headers=admin_hdr,
            json={
                "academic_year_id": str(year_a_id),
                "items": [
                    {
                        "metric_key": "attendance_sla",
                        "display_title": "Daily Attendance Submitted",
                        "target_value": "90%",
                        "is_enabled": True,
                    },
                    {
                        "metric_key": "concern_sla",
                        "display_title": "Parent Concerns Answered in 24h",
                        "target_value": "24h",
                        "is_enabled": True,
                    },
                    {
                        "metric_key": "doubt_turnaround",
                        "display_title": "Doubts Answered Within 24h",
                        "target_value": "24h",
                        "is_enabled": True,
                    },
                ],
            },
        )
        assert sla_put.status_code == 200, sla_put.text

        # Parent A raises concern CON-001 with validated PNG attachment.
        c_res = client.post(
            f"/api/v1/parent/children/{student_a_id}/concerns",
            headers=parent_a_hdr,
            json={
                "category": "BUS",
                "subject": "Morning stop delay",
                "message_text": "Route 4 bus arrived 25 minutes late near gate 2.",
                "attachment_key": png_key,
            },
        )
        assert c_res.status_code == 201, c_res.text
        concern_id = c_res.json()["id"]
        assert c_res.json()["ticket_code"] == "CON-001"
        assert c_res.json()["status"] == "OPEN"
        att_url = c_res.json()["attachment_download_path"]
        assert att_url

        # Authorized Parent A and School Admin can fetch image; unrelated Parent B & unassigned
        # Teacher get 403 on both concern detail and attachment download.
        assert client.get(att_url, headers=parent_a_hdr).status_code == 200
        assert client.get(att_url, headers=admin_hdr).status_code == 200
        assert client.get(att_url, headers=parent_b_hdr).status_code == 403
        assert client.get(att_url, headers=teacher_hdr).status_code == 403
        assert (
            client.get(f"/api/v1/parent/concerns/{concern_id}", headers=parent_b_hdr).status_code
            == 403
        )
        assert (
            client.get(f"/api/v1/school/concerns/{concern_id}", headers=teacher_hdr).status_code
            == 403
        )

        # School Admin assigns concern to Teacher A (version 1 -> 2), rejects stale version 1.
        assign_res = client.patch(
            f"/api/v1/school/concerns/{concern_id}",
            headers=admin_hdr,
            json={
                "expected_version": 1,
                "assigned_to_user_id": str(teacher_a_id),
                "status": "IN_PROGRESS",
                "note_text": "Assigned to class teacher for transport follow-up.",
            },
        )
        assert assign_res.status_code == 200, assign_res.text
        assert assign_res.json()["version"] == 2
        assert assign_res.json()["status"] == "IN_PROGRESS"

        stale_res = client.patch(
            f"/api/v1/school/concerns/{concern_id}",
            headers=admin_hdr,
            json={"expected_version": 1, "note_text": "Stale edit"},
        )
        assert stale_res.status_code == 409

        # Once assigned to Teacher A, Teacher A can inspect & download image and resolve,
        # while unassigned Teacher remains blocked (403).
        assert client.get(att_url, headers=teacher_hdr).status_code == 200
        assert (
            client.get(
                f"/api/v1/school/concerns/{concern_id}", headers=unassigned_teacher_hdr
            ).status_code
            == 403
        )

        resolve_res = client.patch(
            f"/api/v1/school/concerns/{concern_id}",
            headers=teacher_hdr,
            json={
                "expected_version": 2,
                "status": "RESOLVED",
                "resolution_summary": "Transport team shifted bus departure 10 mins earlier.",
            },
        )
        assert resolve_res.status_code == 200
        assert resolve_res.json()["status"] == "RESOLVED"
        assert len(resolve_res.json()["updates"]) == 3

        # Seed 1 SUBMITTED attendance session + 1 overdue unresolved doubt (>24h old)
        # directly in DB to verify real timestamp SLA math and unmet-first sorting!
        with pg_session_factory() as db:
            with db.begin():
                db.add(
                    AttendanceSession(
                        school_id=school_a_id,
                        academic_year_id=year_a_id,
                        section_id=section_a_id,
                        attendance_date=date.today(),
                        status=AttendanceSessionStatus.SUBMITTED,
                        opened_by_id=teacher_a_id,
                        submitted_by_id=teacher_a_id,
                        submitted_at=datetime.now(UTC),
                        version=1,
                    )
                )
                subj = Subject(
                    school_id=school_a_id,
                    code="ENG",
                    name="English",
                    is_active=True,
                )
                db.add(subj)
                db.flush()
                db.add(
                    DoubtThread(
                        school_id=school_a_id,
                        section_id=section_a_id,
                        subject_id=subj.id,
                        student_id=student_a_id,
                        assigned_teacher_id=teacher_a_id,
                        title="Essay grammar question",
                        created_at=datetime.now(UTC) - timedelta(hours=36),
                    )
                )

        # Check Parent Trust Dashboard: doubt_turnaround is DELAYED (0%), attendance & concern MET.
        # Unmet DELAYED item must appear at index 0!
        trust_res = client.get(
            f"/api/v1/parent/children/{student_a_id}/trust-dashboard",
            headers=parent_a_hdr,
        )
        assert trust_res.status_code == 200, trust_res.text
        trust_body = trust_res.json()
        assert trust_body["metrics"][0]["metric_key"] == "doubt_turnaround"
        assert trust_body["metrics"][0]["status_tag"] == "DELAYED"
        assert trust_body["met_count"] == 2
        assert trust_body["evaluated_count"] == 3
        assert trust_body["summary_label"] == "2/3 Met"

        # Teacher Trust SLA view works scoped to teacher's assigned sections/doubts.
        t_sla = client.get("/api/v1/teacher/trust-slas", headers=teacher_hdr)
        assert t_sla.status_code == 200
        assert t_sla.json()["evaluated_count"] == 3

        # Revoking DATA_PROCESSING consent blocks all Parent 6D endpoints (403 CONSENT_REQUIRED).
        with pg_session_factory() as db:
            with db.begin():
                db.add(
                    ParentConsent(
                        school_id=school_a_id,
                        parent_id=parent_a_id,
                        student_id=student_a_id,
                        consent_type=ConsentType.DATA_PROCESSING,
                        consent_version="v1",
                        status=ConsentStatus.REVOKED,
                        captured_via=ConsentCaptureChannel.MOBILE_APP,
                        recorded_by_id=parent_a_id,
                    )
                )
        revoked_fees = client.get(
            f"/api/v1/parent/children/{student_a_id}/fees", headers=parent_a_hdr
        )
        assert revoked_fees.status_code == 403
        assert revoked_fees.json()["error"]["code"] == "CONSENT_REQUIRED"
        assert (
            client.get(
                f"/api/v1/parent/children/{student_a_id}/concerns", headers=parent_a_hdr
            ).json()["error"]["code"]
            == "CONSENT_REQUIRED"
        )
        assert (
            client.get(
                f"/api/v1/parent/children/{student_a_id}/trust-dashboard",
                headers=parent_a_hdr,
            ).json()["error"]["code"]
            == "CONSENT_REQUIRED"
        )

        # Platform SUPER_ADMIN audit logs must exclude all Phase 6D financial/concern rows.
        super_admin = _get_or_create_test_super_admin(pg_session_factory)
        from app.core.security import create_access_token

        sa_token, _ = create_access_token(
            user=super_admin,
            app_settings=runtime,
        )
        sa_hdr = {"Authorization": f"Bearer {sa_token}"}
        plat_logs = client.get("/api/v1/platform/audit-logs?limit=100", headers=sa_hdr)
        assert plat_logs.status_code == 200
        exposed_types = {item["entity_type"] for item in plat_logs.json()["items"]}
        assert exposed_types.isdisjoint(
            {
                "fee_structure",
                "student_fee_invoice",
                "fee_payment",
                "parent_concern",
                "concern_update",
                "school_trust_sla",
            }
        )

    # Confirm concern_updates rejects direct UPDATE / DELETE under schoolsync_app too.
    with pg_session_factory() as db:
        with pytest.raises((ProgrammingError, DBAPIError)):
            db.execute(
                update(ConcernUpdate)
                .where(ConcernUpdate.school_id == school_a_id)
                .values(note_text="tampered")
            )
            db.flush()
        db.rollback()
        # Verify audit rows recorded cleanly for trust SLA & concerns.
        sla_audit = db.execute(
            select(AuditLog).where(
                AuditLog.school_id == school_a_id,
                AuditLog.entity_type == "school_trust_sla",
            )
        ).scalars().all()
        assert len(sla_audit) >= 1
