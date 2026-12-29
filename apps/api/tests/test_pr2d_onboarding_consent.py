"""PR 2D onboarding, code reissue, parent links, consent ledger, and IDOR security tests.

All database tests execute against real PostgreSQL (schoolsync_test) connected as
the non-owner runtime role schoolsync_app.
"""

from __future__ import annotations

import secrets
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.security import UNAMBIGUOUS_CODE_ALPHABET, hash_password
from app.main import create_app
from app.models import (
    AuditLog,
    Invite,
    LinkStatus,
    ParentConsent,
    RefreshToken,
    School,
    SchoolStatus,
    User,
    UserRole,
)
from app.services.email import EmailMessage, InMemoryTestEmailAdapter


def _uid_tag() -> str:
    return uuid.uuid4().hex[:8].upper()


def _digits8() -> str:
    return str(uuid.uuid4().int % 100_000_000).zfill(8)


def _extract_token(message: EmailMessage) -> str:
    for line in message.body_text.splitlines():
        if "token=" in line:
            parsed = urlparse(line.strip())
            values = parse_qs(parsed.query).get("token")
            if values:
                return values[0]
    raise AssertionError("Invite token URL not found in captured email.")


def _seed_approved_school_with_admin(
    session_factory: sessionmaker[Session],
) -> tuple[School, User, str]:
    tag = _uid_tag()
    code = f"ONB_{tag}"
    pw = "SchoolAdminPass!123"
    now = datetime.now(UTC)

    with session_factory() as db:
        with db.begin():
            school = School(
                name=f"Onboarding Academy {tag}",
                code=code,
                city="Jaipur",
                state="Rajasthan",
                status=SchoolStatus.APPROVED,
            )
            db.add(school)
            db.flush()

            admin = User(
                school_id=school.id,
                role=UserRole.SCHOOL_ADMIN,
                full_name=f"Admin {tag}",
                email=f"admin_{tag.lower()}@school.test",
                phone=f"+9191{_digits8()}",
                password_hash=hash_password(pw),
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            db.add(admin)
            db.flush()
            db.refresh(school)
            db.refresh(admin)
    return school, admin, pw


def _login_mobile(
    client: TestClient,
    *,
    school_code: str,
    role: str,
    email: str,
    password: str,
) -> str:
    res = client.post(
        "/api/v1/auth/login",
        json={
            "school_code": school_code,
            "role": role,
            "identifier_type": "email",
            "identifier": email,
            "password": password,
        },
        headers={"X-Client-Platform": "mobile"},
    )
    assert res.status_code == 200, res.text
    return str(res.json()["access_token"])


def _auth_headers(
    client: TestClient,
    *,
    school_code: str,
    role: str,
    email: str,
    password: str,
) -> dict[str, str]:
    token = _login_mobile(
        client,
        school_code=school_code,
        role=role,
        email=email,
        password=password,
    )
    return {"Authorization": f"Bearer {token}"}


def test_invites_and_accept_invite_flows(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Verify staff/parent invites, email student invites with consent gate, and replay block."""
    client, email_adapter, _, session_factory = pg_api_bundle
    school, admin, admin_pw = _seed_approved_school_with_admin(session_factory)
    assert admin.email is not None
    admin_token = _login_mobile(
        client,
        school_code=school.code,
        role="SCHOOL_ADMIN",
        email=admin.email,
        password=admin_pw,
    )
    admin_hdr = {"Authorization": f"Bearer {admin_token}"}

    # 1. TEACHER invite -> email dispatched, token omitted from JSON, short pw rejected on accept.
    teacher_email = f"teacher_{_uid_tag().lower()}@school.test"
    t_inv = client.post(
        "/api/v1/school/invites",
        json={
            "role": "TEACHER",
            "full_name": "Anita Verma",
            "email": teacher_email,
            "phone": f"+9192{_digits8()}",
        },
        headers=admin_hdr,
    )
    assert t_inv.status_code == 201, t_inv.text
    t_raw_token = _extract_token(email_adapter.sent_messages[-1])
    assert t_raw_token not in t_inv.text

    short_pw = client.post(
        "/api/v1/auth/accept-invite",
        json={"token": t_raw_token, "full_name": "Anita Verma", "new_password": "Student8!"},
    )
    assert short_pw.status_code == 422

    # 2. Resending invite before acceptance revokes prior invite token cleanly.
    t_inv2 = client.post(
        "/api/v1/school/invites",
        json={
            "role": "TEACHER",
            "full_name": "Anita Verma",
            "email": teacher_email,
        },
        headers=admin_hdr,
    )
    assert t_inv2.status_code == 201
    t_raw_token2 = _extract_token(email_adapter.sent_messages[-1])
    teacher_pw = f"TeacherTest!{secrets.token_hex(6)}"

    old_tok_res = client.post(
        "/api/v1/auth/accept-invite",
        json={
            "token": t_raw_token,
            "full_name": "Anita Verma",
            "new_password": teacher_pw,
        },
    )
    assert old_tok_res.status_code == 400
    assert old_tok_res.json()["error"]["code"] == "INVITE_REVOKED"

    accept_ok = client.post(
        "/api/v1/auth/accept-invite",
        json={
            "token": t_raw_token2,
            "full_name": "Anita Verma",
            "new_password": teacher_pw,
        },
    )
    assert accept_ok.status_code == 200, accept_ok.text
    assert accept_ok.json()["role"] == "TEACHER"

    # Reusing already accepted invite fails; re-inviting accepted role/email returns 409.
    replay = client.post(
        "/api/v1/auth/accept-invite",
        json={
            "token": t_raw_token2,
            "full_name": "Anita Verma",
            "new_password": teacher_pw,
        },
    )
    assert replay.status_code == 400
    assert replay.json()["error"]["code"] == "INVITE_ALREADY_USED"

    dup_inv = client.post(
        "/api/v1/school/invites",
        json={
            "role": "TEACHER",
            "full_name": "Anita Verma",
            "email": teacher_email,
        },
        headers=admin_hdr,
    )
    assert dup_inv.status_code == 409

    # Teacher cannot invoke /school/invites -> 403.
    teacher_token = _login_mobile(
        client,
        school_code=school.code,
        role="TEACHER",
        email=teacher_email,
        password=teacher_pw,
    )
    forbidden = client.post(
        "/api/v1/school/invites",
        json={
            "role": "PARENT",
            "full_name": "Unauthorized Attempt",
            "email": "p_unauth@school.test",
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert forbidden.status_code == 403

    # 3. Invite PARENT + contact-enabled STUDENT -> student accept-invite blocked until consent.
    parent_email = f"parent_{_uid_tag().lower()}@school.test"
    parent_pw = f"ParentTest!{secrets.token_hex(6)}"
    p_inv = client.post(
        "/api/v1/school/invites",
        json={"role": "PARENT", "full_name": "Ramesh Verma", "email": parent_email},
        headers=admin_hdr,
    )
    assert p_inv.status_code == 201
    p_token_raw = _extract_token(email_adapter.sent_messages[-1])
    p_acc = client.post(
        "/api/v1/auth/accept-invite",
        json={
            "token": p_token_raw,
            "full_name": "Ramesh Verma",
            "new_password": parent_pw,
        },
    )
    assert p_acc.status_code == 200
    parent_id = p_acc.json()["user_id"]

    stu_email = f"stu_{_uid_tag().lower()}@school.test"
    s_inv = client.post(
        "/api/v1/school/invites",
        json={
            "role": "STUDENT",
            "full_name": "Kabir Verma",
            "email": stu_email,
            "admission_number": f"ADM-{_uid_tag()}",
            "grade_level": 7,
        },
        headers=admin_hdr,
    )
    assert s_inv.status_code == 201, s_inv.text
    stu_id = s_inv.json()["target_user_id"]
    stu_card = s_inv.json()["student_card_code"]
    stu_raw_token = _extract_token(email_adapter.sent_messages[-1])

    # Student accept-invite fails 403 CONSENT_REQUIRED without burning token.
    no_consent = client.post(
        "/api/v1/auth/accept-invite",
        json={"token": stu_raw_token, "new_password": "StudentPw!8"},
    )
    assert no_consent.status_code == 403
    assert no_consent.json()["error"]["code"] == "CONSENT_REQUIRED"

    # Link parent -> grant DATA_PROCESSING -> student accepts same invite token cleanly.
    lnk = client.post(
        f"/api/v1/school/students/{stu_id}/parents",
        json={"parent_id": parent_id, "relationship_type": "FATHER"},
        headers=admin_hdr,
    )
    assert lnk.status_code == 201
    parent_jwt = _login_mobile(
        client,
        school_code=school.code,
        role="PARENT",
        email=parent_email,
        password=parent_pw,
    )
    c_res = client.post(
        f"/api/v1/parent/children/{stu_id}/consents",
        json={"consent_type": "DATA_PROCESSING", "status": "GRANTED"},
        headers={"Authorization": f"Bearer {parent_jwt}"},
    )
    assert c_res.status_code == 201

    s_acc = client.post(
        "/api/v1/auth/accept-invite",
        json={"token": stu_raw_token, "new_password": "StudentPw!8"},
    )
    assert s_acc.status_code == 200, s_acc.text
    assert s_acc.json()["activated"] is True

    stu_login = client.post(
        "/api/v1/auth/login",
        json={"student_card_code": stu_card, "password": "StudentPw!8"},
        headers={"X-Client-Platform": "mobile"},
    )
    assert stu_login.status_code == 200


def test_provision_student_card_randomness_and_code_reissue(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Verify non-sequential cards, no code leakage in AuditLog, and admin code reissue."""
    client, _, _, session_factory = pg_api_bundle
    school, admin, admin_pw = _seed_approved_school_with_admin(session_factory)
    assert admin.email is not None
    admin_hdr = _auth_headers(
        client,
        school_code=school.code,
        role="SCHOOL_ADMIN",
        email=admin.email,
        password=admin_pw,
    )

    suffixes: list[str] = []
    first_student_id: str | None = None
    first_code: str | None = None
    first_card: str | None = None

    for idx in range(5):
        res = client.post(
            "/api/v1/school/students",
            json={
                "full_name": f"Contactless Student {idx}",
                "admission_number": f"CL-{idx}-{_uid_tag()}",
                "grade_level": 5,
            },
            headers=admin_hdr,
        )
        assert res.status_code == 201, res.text
        body = res.json()
        assert body["activated"] is False
        card = body["student_card_code"]
        assert card.startswith(f"{school.code}-")
        suffix = card.split("-")[-1]
        assert len(suffix) == 8
        assert all(ch in UNAMBIGUOUS_CODE_ALPHABET for ch in suffix)
        suffixes.append(suffix)
        if idx == 0:
            first_student_id = body["student_id"]
            first_code = body["activation_code"]
            first_card = card

    assert len(set(suffixes)) == 5
    # Verify AuditLog never persisted the raw activation code.
    with session_factory() as db:
        prov_audit = db.execute(
            select(AuditLog).where(
                AuditLog.entity_id == uuid.UUID(str(first_student_id)),
                AuditLog.action == "STUDENT_PROVISIONED",
            )
        ).scalar_one()
        assert first_code not in str(prov_audit.after_state)

    # Unactivated student cannot log in yet.
    unact_login = client.post(
        "/api/v1/auth/login",
        json={"student_card_code": first_card, "password": "AnythingLong!123"},
    )
    assert unact_login.status_code == 401

    # Duplicate admission_number (case-insensitive) fails 409.
    dup_adm = client.post(
        "/api/v1/school/students",
        json={
            "full_name": "Duplicate Adm",
            "admission_number": (
                client.post(
                    "/api/v1/school/students",
                    json={"full_name": "Unique Adm", "admission_number": "CASE-ADM-1"},
                    headers=admin_hdr,
                ).json()["admission_number"].lower()
            ),
        },
        headers=admin_hdr,
    )
    assert dup_adm.status_code == 409
    assert dup_adm.json()["error"]["code"] == "ADMISSION_NUMBER_TAKEN"

    # Admin reissues activation code -> old code revoked & rejected, new code issued & audited.
    reissue = client.post(
        f"/api/v1/school/students/{first_student_id}/reissue-activation-code",
        headers=admin_hdr,
    )
    assert reissue.status_code == 200, reissue.text
    re_body = reissue.json()
    assert re_body["revoked_previous_codes"] == 1
    assert re_body["activation_code"] != first_code

    old_try = client.post(
        "/api/v1/auth/activate-student",
        json={
            "student_card_code": first_card,
            "activation_code": first_code,
            "new_password": "StudentPass!88",
        },
    )
    assert old_try.status_code == 400
    assert old_try.json()["error"]["code"] == "INVALID_ACTIVATION_CODE"


def test_activation_verifies_code_before_consent_and_preserves_code(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Wrong code must not reveal consent status; 403 CONSENT_REQUIRED must not consume code."""
    client, email_adapter, _, session_factory = pg_api_bundle
    school, admin, admin_pw = _seed_approved_school_with_admin(session_factory)
    assert admin.email is not None
    admin_hdr = _auth_headers(
        client,
        school_code=school.code,
        role="SCHOOL_ADMIN",
        email=admin.email,
        password=admin_pw,
    )

    stu = client.post(
        "/api/v1/school/students",
        json={
            "full_name": "Rohan Kumar",
            "admission_number": f"ADM-{_uid_tag()}",
            "grade_level": 4,
        },
        headers=admin_hdr,
    ).json()
    stu_uuid = uuid.UUID(stu["student_id"])
    code = stu["activation_code"]

    # 1. Wrong code while consent is missing -> returns 400, NOT 403 CONSENT_REQUIRED.
    bad_guess = client.post(
        "/api/v1/auth/activate-student",
        json={
            "school_code": school.code,
            "admission_number": stu["admission_number"],
            "activation_code": "2222-2222",
            "new_password": "StudentPass!99",
        },
    )
    assert bad_guess.status_code == 400
    assert bad_guess.json()["error"]["code"] == "INVALID_ACTIVATION_CODE"

    # 2. Valid code while consent missing -> 403 CONSENT_REQUIRED, does NOT increment attempt_count.
    good_no_consent = client.post(
        "/api/v1/auth/activate-student",
        json={
            "school_code": school.code,
            "admission_number": stu["admission_number"],
            "activation_code": code,
            "new_password": "StudentPass!99",
        },
    )
    assert good_no_consent.status_code == 403
    assert good_no_consent.json()["error"]["code"] == "CONSENT_REQUIRED"

    with session_factory() as db:
        inv_row = db.execute(
            select(Invite).where(
                Invite.target_user_id == stu_uuid,
                Invite.revoked_at.is_(None),
            )
        ).scalar_one()
        assert inv_row.attempt_count == 1
        assert inv_row.accepted_at is None
        assert inv_row.revoked_at is None

    # 3. Link parent & grant consent -> exact same code (lowercase without hyphen) now succeeds.
    p_email = f"parent_{_uid_tag().lower()}@school.test"
    p_pw = f"ParentTest!{secrets.token_hex(6)}"
    client.post(
        "/api/v1/school/invites",
        json={"role": "PARENT", "full_name": "Meera Kumar", "email": p_email},
        headers=admin_hdr,
    )
    p_tok = _extract_token(email_adapter.sent_messages[-1])
    p_id = client.post(
        "/api/v1/auth/accept-invite",
        json={"token": p_tok, "full_name": "Meera Kumar", "new_password": p_pw},
    ).json()["user_id"]

    client.post(
        f"/api/v1/school/students/{stu_uuid}/parents",
        json={"parent_id": p_id, "relationship_type": "MOTHER"},
        headers=admin_hdr,
    )
    p_jwt = _login_mobile(
        client,
        school_code=school.code,
        role="PARENT",
        email=p_email,
        password=p_pw,
    )
    client.post(
        f"/api/v1/parent/children/{stu_uuid}/consents",
        json={"consent_type": "DATA_PROCESSING", "status": "GRANTED"},
        headers={"Authorization": f"Bearer {p_jwt}"},
    )

    normalized_typed = code.replace("-", "").lower()
    act_ok = client.post(
        "/api/v1/auth/activate-student",
        json={
            "school_code": school.code,
            "admission_number": stu["admission_number"],
            "activation_code": f" {normalized_typed[:4]} {normalized_typed[4:]} ",
            "new_password": "StudentPass!99",
        },
    )
    assert act_ok.status_code == 200, act_ok.text
    assert act_ok.json()["activated"] is True

    # Already-activated student cannot reissue code -> 409.
    re_after = client.post(
        f"/api/v1/school/students/{stu_uuid}/reissue-activation-code",
        headers=admin_hdr,
    )
    assert re_after.status_code == 409


def test_activation_max_attempts_burn_and_concurrent_race(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
) -> None:
    """5 wrong activation attempts permanently burn code even under concurrent threads."""
    email_adapter = InMemoryTestEmailAdapter(app_env="test")
    app = create_app(
        pg_runtime_settings,
        session_factory=pg_session_factory,
        email_adapter=email_adapter,
    )
    school, admin, admin_pw = _seed_approved_school_with_admin(pg_session_factory)
    assert admin.email is not None

    with TestClient(app) as client:
        admin_hdr = _auth_headers(
            client,
            school_code=school.code,
            role="SCHOOL_ADMIN",
            email=admin.email,
            password=admin_pw,
        )
        stu = client.post(
            "/api/v1/school/students",
            json={"full_name": "Brute Force Test", "admission_number": f"BF-{_uid_tag()}"},
            headers=admin_hdr,
        ).json()
        stu_uuid = uuid.UUID(stu["student_id"])
        real_code = stu["activation_code"]

    synthetic_ip = f"fd00:{uuid.uuid4().hex[:4]}::99"
    barrier = Barrier(8)

    def attempt_bad_code() -> int:
        barrier.wait()
        with TestClient(app, client=(synthetic_ip, 50000)) as local_client:
            res = local_client.post(
                "/api/v1/auth/activate-student",
                json={
                    "student_card_code": stu["student_card_code"],
                    "activation_code": "2222-3333",
                    "new_password": "StudentPass!88",
                },
            )
            return res.status_code

    with ThreadPoolExecutor(max_workers=8) as pool:
        statuses = list(pool.map(lambda _: attempt_bad_code(), range(8)))

    assert statuses.count(400) == 4
    assert statuses.count(403) == 4

    with TestClient(app, client=(synthetic_ip, 50000)) as client:
        # Even the genuine code is now permanently locked -> 403 CODE_LOCKED_MAX_ATTEMPTS.
        burned = client.post(
            "/api/v1/auth/activate-student",
            json={
                "student_card_code": stu["student_card_code"],
                "activation_code": real_code,
                "new_password": "StudentPass!88",
            },
        )
        assert burned.status_code == 403
        assert burned.json()["error"]["code"] == "CODE_LOCKED_MAX_ATTEMPTS"

        # Reissue unblocks activation with a fresh code once parent consents.
        admin_hdr = _auth_headers(
            client,
            school_code=school.code,
            role="SCHOOL_ADMIN",
            email=admin.email,
            password=admin_pw,
        )
        reissued = client.post(
            f"/api/v1/school/students/{stu_uuid}/reissue-activation-code",
            headers=admin_hdr,
        )
        assert reissued.status_code == 200
        assert reissued.json()["activation_code"] != real_code


def test_offline_admin_form_never_overrides_parent_personal_revocation(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Admin offline form cannot grant over a personal parent revocation; only parent can."""
    client, email_adapter, _, session_factory = pg_api_bundle
    school, admin, admin_pw = _seed_approved_school_with_admin(session_factory)
    assert admin.email is not None
    admin_hdr = _auth_headers(
        client,
        school_code=school.code,
        role="SCHOOL_ADMIN",
        email=admin.email,
        password=admin_pw,
    )

    p_email = f"p_ov_{_uid_tag().lower()}@school.test"
    p_pw = f"ParentTest!{secrets.token_hex(6)}"
    client.post(
        "/api/v1/school/invites",
        json={"role": "PARENT", "full_name": "Sunita Devi", "email": p_email},
        headers=admin_hdr,
    )
    p_id = client.post(
        "/api/v1/auth/accept-invite",
        json={
            "token": _extract_token(email_adapter.sent_messages[-1]),
            "full_name": "Sunita Devi",
            "new_password": p_pw,
        },
    ).json()["user_id"]
    p_hdr = _auth_headers(
        client,
        school_code=school.code,
        role="PARENT",
        email=p_email,
        password=p_pw,
    )

    stu = client.post(
        "/api/v1/school/students",
        json={"full_name": "Aarav", "admission_number": f"OV-{_uid_tag()}"},
        headers=admin_hdr,
    ).json()
    stu_id = stu["student_id"]
    client.post(
        f"/api/v1/school/students/{stu_id}/parents",
        json={"parent_id": p_id, "relationship_type": "MOTHER"},
        headers=admin_hdr,
    )

    # Admin offline form works initially before personal revocation.
    off1 = client.post(
        f"/api/v1/school/students/{stu_id}/consents",
        json={
            "parent_id": p_id,
            "consent_type": "DATA_PROCESSING",
            "status": "GRANTED",
            "notes": "Paper form #001 signed",
        },
        headers=admin_hdr,
    )
    assert off1.status_code == 201

    # Parent personally revokes via web/mobile portal.
    p_rev = client.post(
        f"/api/v1/parent/children/{stu_id}/consents",
        json={
            "consent_type": "DATA_PROCESSING",
            "status": "REVOKED",
            "captured_via": "WEB_PORTAL",
        },
        headers=p_hdr,
    )
    assert p_rev.status_code == 201
    assert p_rev.json()["summary"]["data_processing_granted"] is False

    # Admin offline form MUST be rejected 403 trying to grant again.
    off_override = client.post(
        f"/api/v1/school/students/{stu_id}/consents",
        json={
            "parent_id": p_id,
            "consent_type": "DATA_PROCESSING",
            "status": "GRANTED",
            "notes": "Follow-up paper form #002",
        },
        headers=admin_hdr,
    )
    assert off_override.status_code == 403
    assert off_override.json()["error"]["code"] == "PARENT_REVOCATION_OVERRIDE_FORBIDDEN"

    # Activation remains blocked.
    act_blocked = client.post(
        "/api/v1/auth/activate-student",
        json={
            "student_card_code": stu["student_card_code"],
            "activation_code": stu["activation_code"],
            "new_password": "StudentPass!88",
        },
    )
    assert act_blocked.status_code == 403

    # Only that parent personally submitting GRANTED restores consent.
    p_regrant = client.post(
        f"/api/v1/parent/children/{stu_id}/consents",
        json={
            "consent_type": "DATA_PROCESSING",
            "status": "GRANTED",
            "captured_via": "MOBILE_APP",
        },
        headers=p_hdr,
    )
    assert p_regrant.status_code == 201
    assert p_regrant.json()["summary"]["data_processing_granted"] is True

    # Full append-only ledger preserves all 3 rows.
    hist = client.get(f"/api/v1/school/students/{stu_id}/consents", headers=admin_hdr)
    assert hist.status_code == 200
    assert [r["status"] for r in hist.json()["records"]] == ["GRANTED", "REVOKED", "GRANTED"]


def test_admin_offline_revocation_does_not_clear_personal_revocation_lock(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Intervening offline admin REVOKED must not let a subsequent offline GRANTED override."""
    client, email_adapter, _, session_factory = pg_api_bundle
    school, admin, admin_pw = _seed_approved_school_with_admin(session_factory)
    assert admin.email is not None
    admin_hdr = _auth_headers(
        client,
        school_code=school.code,
        role="SCHOOL_ADMIN",
        email=admin.email,
        password=admin_pw,
    )

    p_email = f"lock_p_{_uid_tag().lower()}@school.test"
    p_pw = f"ParentTest!{secrets.token_hex(6)}"
    assert (
        client.post(
            "/api/v1/school/invites",
            json={"role": "PARENT", "full_name": "Neha Verma", "email": p_email},
            headers=admin_hdr,
        ).status_code
        == 201
    )
    p_id = client.post(
        "/api/v1/auth/accept-invite",
        json={
            "token": _extract_token(email_adapter.sent_messages[-1]),
            "full_name": "Neha Verma",
            "new_password": p_pw,
        },
    ).json()["user_id"]
    p_hdr = _auth_headers(
        client,
        school_code=school.code,
        role="PARENT",
        email=p_email,
        password=p_pw,
    )

    stu = client.post(
        "/api/v1/school/students",
        json={"full_name": "Rohan Verma", "admission_number": f"RV-{_uid_tag()}"},
        headers=admin_hdr,
    ).json()
    stu_id = stu["student_id"]

    assert (
        client.post(
            f"/api/v1/school/students/{stu_id}/parents",
            json={"parent_id": p_id, "relationship_type": "MOTHER"},
            headers=admin_hdr,
        ).status_code
        == 201
    )

    # (a) Linked parent revokes DATA_PROCESSING personally.
    personal_revoke = client.post(
        f"/api/v1/parent/children/{stu_id}/consents",
        json={
            "consent_type": "DATA_PROCESSING",
            "status": "REVOKED",
            "captured_via": "MOBILE_APP",
            "notes": "Revoked on parent app",
        },
        headers=p_hdr,
    )
    assert personal_revoke.status_code == 201

    # (b) School admin records an ADMIN_OFFLINE_FORM REVOKED entry on top of it.
    offline_revoke = client.post(
        f"/api/v1/school/students/{stu_id}/consents",
        json={
            "parent_id": p_id,
            "consent_type": "DATA_PROCESSING",
            "status": "REVOKED",
            "notes": "Signed paper withdrawal confirmation #101",
        },
        headers=admin_hdr,
    )
    assert offline_revoke.status_code == 201

    # (c) School admin attempts an ADMIN_OFFLINE_FORM GRANTED entry -> must fail 403.
    offline_grant = client.post(
        f"/api/v1/school/students/{stu_id}/consents",
        json={
            "parent_id": p_id,
            "consent_type": "DATA_PROCESSING",
            "status": "GRANTED",
            "notes": "Follow-up paper grant #102",
        },
        headers=admin_hdr,
    )
    assert offline_grant.status_code == 403
    assert offline_grant.json()["error"]["code"] == "PARENT_REVOCATION_OVERRIDE_FORBIDDEN"

    # Effective consent remains revoked (no override persisted in the append-only ledger).
    hist = client.get(f"/api/v1/school/students/{stu_id}/consents", headers=admin_hdr)
    assert hist.status_code == 200
    body = hist.json()
    assert body["summary"]["data_processing_granted"] is False
    assert body["summary"]["any_parent_revoked_data_processing"] is True
    assert [(r["status"], r["captured_via"]) for r in body["records"]] == [
        ("REVOKED", "ADMIN_OFFLINE_FORM"),
        ("REVOKED", "MOBILE_APP"),
    ]


def test_multi_parent_conflict_and_revoked_link_handling(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Any active parent REVOKED blocks; revoking that parent link ignores their revocation."""
    client, email_adapter, _, session_factory = pg_api_bundle
    school, admin, admin_pw = _seed_approved_school_with_admin(session_factory)
    assert admin.email is not None
    admin_hdr = _auth_headers(
        client,
        school_code=school.code,
        role="SCHOOL_ADMIN",
        email=admin.email,
        password=admin_pw,
    )

    parents: list[tuple[str, dict[str, str]]] = []
    for idx in range(2):
        pe = f"mp_{idx}_{_uid_tag().lower()}@school.test"
        p_pw = f"ParentTest!{secrets.token_hex(6)}"
        client.post(
            "/api/v1/school/invites",
            json={"role": "PARENT", "full_name": f"Parent {idx}", "email": pe},
            headers=admin_hdr,
        )
        pid = client.post(
            "/api/v1/auth/accept-invite",
            json={
                "token": _extract_token(email_adapter.sent_messages[-1]),
                "full_name": f"Parent {idx}",
                "new_password": p_pw,
            },
        ).json()["user_id"]
        ph = _auth_headers(
            client,
            school_code=school.code,
            role="PARENT",
            email=pe,
            password=p_pw,
        )
        parents.append((pid, ph))

    stu = client.post(
        "/api/v1/school/students",
        json={"full_name": "Two Parent Child", "admission_number": f"TP-{_uid_tag()}"},
        headers=admin_hdr,
    ).json()
    stu_id = stu["student_id"]

    client.post(
        f"/api/v1/school/students/{stu_id}/parents",
        json={"parent_id": parents[0][0], "relationship_type": "MOTHER"},
        headers=admin_hdr,
    )
    client.post(
        f"/api/v1/school/students/{stu_id}/parents",
        json={"parent_id": parents[1][0], "relationship_type": "FATHER"},
        headers=admin_hdr,
    )

    # Parent 0 GRANTS both DATA_PROCESSING and ATTENDANCE_CARD; Parent 1 REVOKES DATA_PROCESSING.
    client.post(
        f"/api/v1/parent/children/{stu_id}/consents",
        json={"consent_type": "DATA_PROCESSING", "status": "GRANTED"},
        headers=parents[0][1],
    )
    client.post(
        f"/api/v1/parent/children/{stu_id}/consents",
        json={"consent_type": "ATTENDANCE_CARD", "status": "GRANTED"},
        headers=parents[0][1],
    )
    p1_rev = client.post(
        f"/api/v1/parent/children/{stu_id}/consents",
        json={"consent_type": "DATA_PROCESSING", "status": "REVOKED"},
        headers=parents[1][1],
    )
    assert p1_rev.json()["summary"]["data_processing_granted"] is False
    assert p1_rev.json()["summary"]["any_parent_revoked_data_processing"] is True
    assert p1_rev.json()["summary"]["attendance_card_granted"] is True

    blocked = client.post(
        "/api/v1/auth/activate-student",
        json={
            "student_card_code": stu["student_card_code"],
            "activation_code": stu["activation_code"],
            "new_password": "StudentPass!88",
        },
    )
    assert blocked.status_code == 403

    # Admin revokes Parent 1's ParentStudent link -> Parent 1's revocation is now ignored.
    rev_link = client.post(
        f"/api/v1/school/students/{stu_id}/parents/{parents[1][0]}/revoke",
        headers=admin_hdr,
    )
    assert rev_link.status_code == 200
    assert rev_link.json()["status"] == LinkStatus.REVOKED.value

    now_ok = client.post(
        "/api/v1/auth/activate-student",
        json={
            "student_card_code": stu["student_card_code"],
            "activation_code": stu["activation_code"],
            "new_password": "StudentPass!88",
        },
    )
    assert now_ok.status_code == 200


def test_post_activation_consent_revocation_rule(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Revoking DATA_PROCESSING after activation revokes tokens/JWTs until parent re-grants."""
    client, email_adapter, _, session_factory = pg_api_bundle
    school, admin, admin_pw = _seed_approved_school_with_admin(session_factory)
    assert admin.email is not None
    admin_hdr = _auth_headers(
        client,
        school_code=school.code,
        role="SCHOOL_ADMIN",
        email=admin.email,
        password=admin_pw,
    )

    p_email = f"post_p_{_uid_tag().lower()}@school.test"
    p_pw = f"ParentTest!{secrets.token_hex(6)}"
    client.post(
        "/api/v1/school/invites",
        json={"role": "PARENT", "full_name": "Kiran Rao", "email": p_email},
        headers=admin_hdr,
    )
    p_id = client.post(
        "/api/v1/auth/accept-invite",
        json={
            "token": _extract_token(email_adapter.sent_messages[-1]),
            "full_name": "Kiran Rao",
            "new_password": p_pw,
        },
    ).json()["user_id"]
    p_hdr = _auth_headers(
        client,
        school_code=school.code,
        role="PARENT",
        email=p_email,
        password=p_pw,
    )

    stu = client.post(
        "/api/v1/school/students",
        json={"full_name": "Diya Rao", "admission_number": f"PR-{_uid_tag()}"},
        headers=admin_hdr,
    ).json()
    stu_id = stu["student_id"]
    stu_uuid = uuid.UUID(stu_id)

    client.post(
        f"/api/v1/school/students/{stu_id}/parents",
        json={"parent_id": p_id, "relationship_type": "MOTHER"},
        headers=admin_hdr,
    )
    for ctype in ("DATA_PROCESSING", "ATTENDANCE_CARD"):
        client.post(
            f"/api/v1/parent/children/{stu_id}/consents",
            json={"consent_type": ctype, "status": "GRANTED"},
            headers=p_hdr,
        )

    assert (
        client.post(
            "/api/v1/auth/activate-student",
            json={
                "student_card_code": stu["student_card_code"],
                "activation_code": stu["activation_code"],
                "new_password": "StudentPass!88",
            },
        ).status_code
        == 200
    )

    s_login = client.post(
        "/api/v1/auth/login",
        json={"student_card_code": stu["student_card_code"], "password": "StudentPass!88"},
        headers={"X-Client-Platform": "mobile"},
    )
    assert s_login.status_code == 200
    s_access = s_login.json()["access_token"]
    s_refresh = s_login.json()["refresh_token"]

    # 1. Revoking ATTENDANCE_CARD keeps general LMS login & /me working.
    client.post(
        f"/api/v1/parent/children/{stu_id}/consents",
        json={"consent_type": "ATTENDANCE_CARD", "status": "REVOKED"},
        headers=p_hdr,
    )
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {s_access}"}).status_code
        == 200
    )

    # 2. Revoking DATA_PROCESSING immediately bumps token_version and revokes refresh sessions.
    client.post(
        f"/api/v1/parent/children/{stu_id}/consents",
        json={"consent_type": "DATA_PROCESSING", "status": "REVOKED"},
        headers=p_hdr,
    )

    stale_me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {s_access}"})
    assert stale_me.status_code == 401
    assert stale_me.json()["error"]["code"] == "TOKEN_REVOKED"

    stale_ref = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": s_refresh},
        headers={"X-Client-Platform": "mobile"},
    )
    assert stale_ref.status_code == 401

    login_blocked = client.post(
        "/api/v1/auth/login",
        json={"student_card_code": stu["student_card_code"], "password": "StudentPass!88"},
        headers={"X-Client-Platform": "mobile"},
    )
    assert login_blocked.status_code == 403
    assert login_blocked.json()["error"]["code"] == "CONSENT_REQUIRED"

    with session_factory() as db:
        stu_db = db.get(User, stu_uuid)
        assert stu_db is not None and stu_db.activated_at is not None
        assert stu_db.token_version >= 2
        ref_rows = db.execute(
            select(RefreshToken).where(RefreshToken.user_id == stu_uuid)
        ).scalars().all()
        assert all(r.revoked_reason == "CONSENT_REVOKED" for r in ref_rows)
        consents = db.execute(
            select(ParentConsent).where(ParentConsent.student_id == stu_uuid)
        ).scalars().all()
        assert len(consents) == 4

    # 3. Parent personally re-grants DATA_PROCESSING -> student logs in cleanly without new code.
    client.post(
        f"/api/v1/parent/children/{stu_id}/consents",
        json={"consent_type": "DATA_PROCESSING", "status": "GRANTED"},
        headers=p_hdr,
    )
    restored = client.post(
        "/api/v1/auth/login",
        json={"student_card_code": stu["student_card_code"], "password": "StudentPass!88"},
        headers={"X-Client-Platform": "mobile"},
    )
    assert restored.status_code == 200


def test_cross_school_and_cross_child_idor_matrix(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Enforce 404 across cross-school and cross-child boundaries and 403 on wrong roles."""
    client, email_adapter, _, session_factory = pg_api_bundle
    school_a, admin_a, pw_a = _seed_approved_school_with_admin(session_factory)
    school_b, admin_b, pw_b = _seed_approved_school_with_admin(session_factory)
    assert admin_a.email and admin_b.email

    hdr_a = _auth_headers(
        client,
        school_code=school_a.code,
        role="SCHOOL_ADMIN",
        email=admin_a.email,
        password=pw_a,
    )
    hdr_b = _auth_headers(
        client,
        school_code=school_b.code,
        role="SCHOOL_ADMIN",
        email=admin_b.email,
        password=pw_b,
    )

    # Onboard Parent A + Student A1 + unrelated Student A2 in School A, and Parent B + Student B.
    pa_email = f"pa_{_uid_tag().lower()}@a.test"
    pa_pw = f"ParentTest!{secrets.token_hex(6)}"
    client.post(
        "/api/v1/school/invites",
        json={"role": "PARENT", "full_name": "Parent A", "email": pa_email},
        headers=hdr_a,
    )
    pa_id = client.post(
        "/api/v1/auth/accept-invite",
        json={
            "token": _extract_token(email_adapter.sent_messages[-1]),
            "full_name": "Parent A",
            "new_password": pa_pw,
        },
    ).json()["user_id"]
    pa_hdr = _auth_headers(
        client,
        school_code=school_a.code,
        role="PARENT",
        email=pa_email,
        password=pa_pw,
    )

    stu_a1 = client.post(
        "/api/v1/school/students",
        json={"full_name": "Stu A1", "admission_number": f"A1-{_uid_tag()}"},
        headers=hdr_a,
    ).json()["student_id"]
    stu_a2 = client.post(
        "/api/v1/school/students",
        json={"full_name": "Stu A2", "admission_number": f"A2-{_uid_tag()}"},
        headers=hdr_a,
    ).json()["student_id"]

    stu_b = client.post(
        "/api/v1/school/students",
        json={"full_name": "Stu B", "admission_number": f"B1-{_uid_tag()}"},
        headers=hdr_b,
    ).json()["student_id"]

    pb_email = f"pb_{_uid_tag().lower()}@b.test"
    client.post(
        "/api/v1/school/invites",
        json={"role": "PARENT", "full_name": "Parent B", "email": pb_email},
        headers=hdr_b,
    )
    pb_id = client.post(
        "/api/v1/auth/accept-invite",
        json={
            "token": _extract_token(email_adapter.sent_messages[-1]),
            "full_name": "Parent B",
            "new_password": "ParentStrong!123",
        },
    ).json()["user_id"]

    # Link Parent A strictly to Student A1.
    assert (
        client.post(
            f"/api/v1/school/students/{stu_a1}/parents",
            json={"parent_id": pa_id, "relationship_type": "FATHER"},
            headers=hdr_a,
        ).status_code
        == 201
    )

    # Admin A targeting School B student or Parent B -> strictly 404.
    assert (
        client.post(
            f"/api/v1/school/students/{stu_b}/reissue-activation-code",
            headers=hdr_a,
        ).status_code
        == 404
    )
    assert (
        client.get(f"/api/v1/school/students/{stu_b}/parents", headers=hdr_a).status_code == 404
    )
    assert (
        client.get(f"/api/v1/school/students/{stu_b}/consents", headers=hdr_a).status_code == 404
    )
    assert (
        client.post(
            f"/api/v1/school/students/{stu_b}/parents",
            json={"parent_id": pa_id, "relationship_type": "FATHER"},
            headers=hdr_a,
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/school/students/{stu_a1}/parents",
            json={"parent_id": pb_id, "relationship_type": "FATHER"},
            headers=hdr_a,
        ).status_code
        == 404
    )

    # Parent A targeting unlinked Stu A2 or cross-school Stu B -> strictly 404.
    for target in (stu_a2, stu_b):
        assert (
            client.get(f"/api/v1/parent/children/{target}/consents", headers=pa_hdr).status_code
            == 404
        )
        assert (
            client.post(
                f"/api/v1/parent/children/{target}/consents",
                json={"consent_type": "DATA_PROCESSING", "status": "GRANTED"},
                headers=pa_hdr,
            ).status_code
            == 404
        )

    # Parent A cannot call /school/* routes and Admin A cannot call /parent/* routes -> 403.
    assert client.get("/api/v1/parent/children", headers=hdr_a).status_code == 403
    assert (
        client.get(f"/api/v1/school/students/{stu_a1}/consents", headers=pa_hdr).status_code == 403
    )


def test_concurrent_admin_offline_grant_cannot_override_parent_revocation(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Concurrent admin paper grant and parent revocation never leave effective consent granted."""
    email_adapter = InMemoryTestEmailAdapter(app_env="test")
    app = create_app(
        pg_runtime_settings,
        session_factory=pg_session_factory,
        email_adapter=email_adapter,
    )
    school, admin, admin_pw = _seed_approved_school_with_admin(pg_session_factory)
    assert admin.email is not None

    parent_email = f"race_parent_{_uid_tag().lower()}@school.test"
    parent_pw = f"RaceParent!{secrets.token_hex(6)}"

    with TestClient(app) as client:
        admin_hdr = _auth_headers(
            client,
            school_code=school.code,
            role="SCHOOL_ADMIN",
            email=admin.email,
            password=admin_pw,
        )
        inv = client.post(
            "/api/v1/school/invites",
            json={"role": "PARENT", "full_name": "Race Parent", "email": parent_email},
            headers=admin_hdr,
        )
        assert inv.status_code == 201
        parent_id = client.post(
            "/api/v1/auth/accept-invite",
            json={
                "token": _extract_token(email_adapter.sent_messages[-1]),
                "full_name": "Race Parent",
                "new_password": parent_pw,
            },
        ).json()["user_id"]
        parent_hdr = _auth_headers(
            client,
            school_code=school.code,
            role="PARENT",
            email=parent_email,
            password=parent_pw,
        )

        # Part 1: Repeated rounds racing clean-state parent revocation against admin paper grant.
        # Even when the admin acquires the lock first, the subsequent personal revocation must
        # win chronologically and block any subsequent offline override with 403.
        for round_idx in range(4):
            stu_res = client.post(
                "/api/v1/school/students",
                json={
                    "full_name": f"Race Child {round_idx}",
                    "admission_number": f"RC-{round_idx}-{_uid_tag()}",
                },
                headers=admin_hdr,
            )
            assert stu_res.status_code == 201
            stu_id = stu_res.json()["student_id"]
            assert (
                client.post(
                    f"/api/v1/school/students/{stu_id}/parents",
                    json={"parent_id": parent_id, "relationship_type": "MOTHER"},
                    headers=admin_hdr,
                ).status_code
                == 201
            )

            barrier = Barrier(2)

            def _submit_admin_offline(
                target_stu_id: str = stu_id,
                sync_barrier: Barrier = barrier,
            ) -> tuple[int, str | None]:
                sync_barrier.wait()
                with TestClient(app) as local_client:
                    res = local_client.post(
                        f"/api/v1/school/students/{target_stu_id}/consents",
                        json={
                            "parent_id": parent_id,
                            "consent_type": "DATA_PROCESSING",
                            "status": "GRANTED",
                            "notes": "Paper form submitted concurrently",
                        },
                        headers=admin_hdr,
                    )
                    code = res.json()["error"]["code"] if res.status_code >= 400 else None
                    return res.status_code, code

            def _submit_parent_revoke(
                target_stu_id: str = stu_id,
                sync_barrier: Barrier = barrier,
            ) -> int:
                sync_barrier.wait()
                with TestClient(app) as local_client:
                    res = local_client.post(
                        f"/api/v1/parent/children/{target_stu_id}/consents",
                        json={
                            "consent_type": "DATA_PROCESSING",
                            "status": "REVOKED",
                            "notes": "Personal parent withdrawal",
                        },
                        headers=parent_hdr,
                    )
                    return res.status_code

            with ThreadPoolExecutor(max_workers=2) as pool:
                fut_parent = pool.submit(_submit_parent_revoke)
                fut_admin = pool.submit(_submit_admin_offline)
                parent_status = fut_parent.result()
                admin_status, admin_err = fut_admin.result()

            assert parent_status == 201
            assert admin_status in (201, 403)
            if admin_status == 403:
                assert admin_err == "PARENT_REVOCATION_OVERRIDE_FORBIDDEN"

            hist = client.get(f"/api/v1/school/students/{stu_id}/consents", headers=admin_hdr)
            assert hist.status_code == 200
            summary = hist.json()["summary"]
            assert summary["data_processing_granted"] is False
            assert summary["any_parent_revoked_data_processing"] is True

            # Follow-up admin paper grant after the race is unconditionally blocked.
            follow_up = client.post(
                f"/api/v1/school/students/{stu_id}/consents",
                json={
                    "parent_id": parent_id,
                    "consent_type": "DATA_PROCESSING",
                    "status": "GRANTED",
                    "notes": "Retry paper grant after race",
                },
                headers=admin_hdr,
            )
            assert follow_up.status_code == 403
            assert follow_up.json()["error"]["code"] == "PARENT_REVOCATION_OVERRIDE_FORBIDDEN"

        # Part 2: Parallel admin paper grants racing a fresh revocation after an existing
        # revocation must all fail 403 with zero accidental overrides.
        locked_stu = client.post(
            "/api/v1/school/students",
            json={"full_name": "Locked Race Child", "admission_number": f"LRC-{_uid_tag()}"},
            headers=admin_hdr,
        ).json()["student_id"]
        assert (
            client.post(
                f"/api/v1/school/students/{locked_stu}/parents",
                json={"parent_id": parent_id, "relationship_type": "MOTHER"},
                headers=admin_hdr,
            ).status_code
            == 201
        )
        assert (
            client.post(
                f"/api/v1/parent/children/{locked_stu}/consents",
                json={"consent_type": "ATTENDANCE_CARD", "status": "REVOKED"},
                headers=parent_hdr,
            ).status_code
            == 201
        )

        race_barrier = Barrier(4)

        def _blocked_admin_grant() -> tuple[int, str]:
            race_barrier.wait()
            with TestClient(app) as local_client:
                res = local_client.post(
                    f"/api/v1/school/students/{locked_stu}/consents",
                    json={
                        "parent_id": parent_id,
                        "consent_type": "ATTENDANCE_CARD",
                        "status": "GRANTED",
                        "notes": "Should never override card withdrawal",
                    },
                    headers=admin_hdr,
                )
                return res.status_code, str(res.json()["error"]["code"])

        def _parent_reassert_revoked() -> int:
            race_barrier.wait()
            with TestClient(app) as local_client:
                res = local_client.post(
                    f"/api/v1/parent/children/{locked_stu}/consents",
                    json={"consent_type": "ATTENDANCE_CARD", "status": "REVOKED"},
                    headers=parent_hdr,
                )
                return res.status_code

        with ThreadPoolExecutor(max_workers=4) as pool:
            admin_futs = [pool.submit(_blocked_admin_grant) for _ in range(3)]
            parent_fut = pool.submit(_parent_reassert_revoked)
            admin_outcomes = [f.result() for f in admin_futs]
            assert parent_fut.result() == 201

        assert all(
            status == 403 and code == "PARENT_REVOCATION_OVERRIDE_FORBIDDEN"
            for status, code in admin_outcomes
        )
        final_card = client.get(
            f"/api/v1/school/students/{locked_stu}/consents", headers=admin_hdr
        ).json()["summary"]
        assert final_card["attendance_card_granted"] is False
        assert final_card["any_parent_revoked_attendance_card"] is True
