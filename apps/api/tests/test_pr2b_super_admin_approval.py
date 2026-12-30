"""PR 2B security, concurrency, CLI bootstrap, rate-limit, and approval tests.

All database tests execute against real PostgreSQL (schoolsync_test) connected as the
non-owner runtime role schoolsync_app without any temporary auth bypasses.
"""

from __future__ import annotations

import logging
import re
import secrets
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from ipaddress import ip_address
from threading import Barrier
from urllib.parse import parse_qs, urlparse

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from app import cli
from app.api.deps import assert_school_active_for_auth, require_school_roles
from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.main import create_app
from app.models import (
    AuditLog,
    AuthRateLimit,
    ClientPlatform,
    EmailVerificationToken,
    RateLimitScope,
    RefreshToken,
    School,
    SchoolStatus,
    User,
    UserRole,
)
from app.services.bootstrap import bootstrap_super_admin
from app.services.email import (
    DevConsoleEmailAdapter,
    EmailAdapter,
    EmailMessage,
    InMemoryTestEmailAdapter,
)


def _uid_tag() -> str:
    return uuid.uuid4().hex[:8].upper()


def _extract_token_from_email(message: EmailMessage) -> str:
    for line in message.body_text.splitlines():
        if "token=" in line:
            parsed = urlparse(line.strip())
            values = parse_qs(parsed.query).get("token")
            if values:
                return values[0]
    raise AssertionError("Verification token URL not found in captured email.")


def _get_or_create_test_super_admin(session_factory: sessionmaker[Session]) -> User:
    """Return existing test SUPER_ADMIN or bootstrap one via the real bootstrap service."""
    with session_factory() as db:
        existing = db.execute(
            select(User).where(User.role == UserRole.SUPER_ADMIN).limit(1)
        ).scalar_one_or_none()
        if existing is not None:
            return existing
        return bootstrap_super_admin(
            db,
            email=f"sa_{_uid_tag().lower()}@schoolsync.test",
            full_name="Platform Reviewer",
            password=f"SuperTest!{secrets.token_hex(8)}",
        )


def _register_payload(
    *,
    school_code: str,
    email: str | None = None,
    password: str | None = None,
) -> dict[str, str]:
    tag = _uid_tag().lower()
    digits = str(uuid.uuid4().int % 100_000_000).zfill(8)
    return {
        "school_name": f"Academy {school_code}",
        "school_code": school_code,
        "board": "CBSE",
        "city": "Jaipur",
        "state": "Rajasthan",
        "admin_full_name": f"Admin {tag}",
        "admin_email": email or f"admin_{tag}@academy.test",
        "admin_phone": f"+9198{digits}",
        "password": password or f"SchoolAdminTest!{secrets.token_hex(6)}",
    }


def _register_and_extract_token(
    client: TestClient,
    email_adapter: InMemoryTestEmailAdapter,
    *,
    school_code: str,
    client_ip_headers: dict[str, str] | None = None,
) -> tuple[uuid.UUID, str]:
    start_idx = len(email_adapter.sent_messages)
    res = client.post(
        "/api/v1/auth/register-school",
        json=_register_payload(school_code=school_code),
        headers=client_ip_headers or {},
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert len(email_adapter.sent_messages) == start_idx + 1
    raw_token = _extract_token_from_email(email_adapter.sent_messages[-1])
    assert raw_token not in res.text
    return uuid.UUID(body["school_id"]), raw_token


def test_argon2id_hashing_and_jwt_claims(pg_runtime_settings: Settings) -> None:
    """Verify Argon2id hash/verify behavior and JWT claim contract including sid and jti."""
    hashed = hash_password("CorrectHorseBatteryStaple1!")
    assert hashed.startswith("$argon2id$")
    assert verify_password("CorrectHorseBatteryStaple1!", hashed) is True
    assert verify_password("WrongPassword123!", hashed) is False
    assert verify_password("anything", "not-a-valid-hash") is False

    with pytest.raises(ValueError, match="at least 12"):
        hash_password("short11char")

    school_id = uuid.uuid4()
    admin = User(
        id=uuid.uuid4(),
        school_id=school_id,
        role=UserRole.SCHOOL_ADMIN,
        full_name="Test Admin",
        email="adm@school.test",
        token_version=3,
    )
    token, ttl = create_access_token(user=admin, app_settings=pg_runtime_settings)
    assert ttl == 900

    assert pg_runtime_settings.jwt_secret_key is not None
    raw_claims = jwt.decode(token, pg_runtime_settings.jwt_secret_key, algorithms=["HS256"])
    assert set(raw_claims.keys()) == {"sub", "sid", "role", "tv", "type", "jti", "iat", "exp"}
    assert raw_claims["sub"] == str(admin.id)
    assert raw_claims["sid"] == str(school_id)
    assert raw_claims["role"] == "SCHOOL_ADMIN"
    assert raw_claims["tv"] == 3
    assert raw_claims["type"] == "access"
    uuid.UUID(raw_claims["jti"])

    decoded = decode_access_token(token, pg_runtime_settings)
    assert decoded.user_id == admin.id
    assert decoded.school_id == school_id
    assert decoded.token_version == 3

    super_admin = User(
        id=uuid.uuid4(),
        school_id=None,
        role=UserRole.SUPER_ADMIN,
        full_name="Super Admin",
        email="sa@platform.test",
        token_version=1,
    )
    sa_token, _ = create_access_token(user=super_admin, app_settings=pg_runtime_settings)
    sa_decoded = decode_access_token(sa_token, pg_runtime_settings)
    assert sa_decoded.school_id is None
    assert sa_decoded.role == UserRole.SUPER_ADMIN

    expired_token, _ = create_access_token(
        user=super_admin,
        app_settings=pg_runtime_settings,
        now=datetime.now(UTC) - timedelta(minutes=20),
    )
    with pytest.raises(AppError) as err:
        decode_access_token(expired_token, pg_runtime_settings)
    assert err.value.status_code == 401


def test_production_guard_refuses_non_smtp_and_weak_secrets(test_settings: Settings) -> None:
    """APP_ENV=production must refuse dev and test email adapters and placeholder secrets."""
    for backend in ("dev", "test"):
        with pytest.raises(ValueError, match="production"):
            Settings(
                app_env="production",
                database_url=test_settings.database_url,
                email_backend=backend,
                smtp_host="smtp.example.test",
                smtp_from_email="noreply@example.test",
                jwt_secret_key=secrets.token_urlsafe(32),
                code_hash_secret=secrets.token_urlsafe(32),
            )

        bypassed = test_settings.model_copy(
            update={
                "app_env": "production",
                "email_backend": backend,
                "smtp_host": "smtp.example.test",
                "smtp_from_email": "noreply@example.test",
            }
        )
        with pytest.raises(ValueError, match="production"):
            create_app(bypassed)

    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        Settings(
            app_env="production",
            database_url=test_settings.database_url,
            email_backend="smtp",
            smtp_host="smtp.example.test",
            smtp_from_email="noreply@example.test",
            # Intentional <32 char string verifying production startup rejects weak signing keys.
            jwt_secret_key="short",  # noqa: S106
            code_hash_secret=secrets.token_urlsafe(32),
        )

    with pytest.raises(ValueError, match="CODE_HASH_SECRET"):
        Settings(
            app_env="production",
            database_url=test_settings.database_url,
            email_backend="smtp",
            smtp_host="smtp.example.test",
            smtp_from_email="noreply@example.test",
            jwt_secret_key=secrets.token_urlsafe(32),
            # Intentional <32 char string verifying production startup rejects weak code HMAC keys.
            code_hash_secret="short",  # noqa: S106
        )


def test_bootstrap_super_admin_cli_prompt_and_duplicate_abort(
    pg_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify bootstrap CLI masked getpass, min 12 chars, single-use guard, and no secret print."""
    secret_pw = f"BootTest!{secrets.token_hex(8)}"
    monkeypatch.setattr(cli, "SessionLocal", pg_session_factory)
    monkeypatch.delenv("BOOTSTRAP_SUPER_ADMIN_PASSWORD", raising=False)

    with pg_session_factory() as db:
        existing = db.execute(
            select(User).where(User.role == UserRole.SUPER_ADMIN).limit(1)
        ).scalar_one_or_none()

    if existing is None:
        # 1. Weak password (<12 chars) fails cleanly without leaking prompt text.
        prompts = iter(["shortpw", "shortpw"])
        monkeypatch.setattr(cli.getpass, "getpass", lambda _p: next(prompts))
        assert (
            cli.main(
                [
                    "bootstrap-super-admin",
                    "--email",
                    f"boot_{_uid_tag().lower()}@schoolsync.test",
                    "--full-name",
                    "Boot Admin",
                ]
            )
            == 1
        )

        # 2. Valid masked getpass succeeds and logs SUPER_ADMIN_BOOTSTRAPPED.
        good_prompts = iter([secret_pw, secret_pw])
        monkeypatch.setattr(cli.getpass, "getpass", lambda _p: next(good_prompts))
        target_email = f"boot_{_uid_tag().lower()}@schoolsync.test"
        exit_code = cli.main(
            [
                "bootstrap-super-admin",
                "--email",
                target_email,
                "--full-name",
                "Initial Super Admin",
            ]
        )
        assert exit_code == 0
        captured = capsys.readouterr()
        assert secret_pw not in captured.out
        assert secret_pw not in captured.err
        assert "$argon2id$" not in captured.out

        with pg_session_factory() as db:
            created = db.execute(select(User).where(User.email == target_email)).scalar_one()
            assert created.password_hash is not None
            assert created.password_hash.startswith("$argon2id$")
            assert verify_password(secret_pw, created.password_hash) is True
            assert created.email_verified_at is not None
            assert created.activated_at is not None
            audit = db.execute(
                select(AuditLog).where(
                    AuditLog.action == "SUPER_ADMIN_BOOTSTRAPPED",
                    AuditLog.entity_id == created.id,
                )
            ).scalar_one()
            assert audit.actor_user_id == created.id

    # 3. Attempting bootstrap when a SUPER_ADMIN already exists must abort cleanly (exit 1).
    dup_prompts = iter([secret_pw, secret_pw])
    monkeypatch.setattr(cli.getpass, "getpass", lambda _p: next(dup_prompts))
    assert (
        cli.main(
            [
                "bootstrap-super-admin",
                "--email",
                f"second_{_uid_tag().lower()}@schoolsync.test",
                "--full-name",
                "Second Super Admin",
            ]
        )
        == 1
    )
    capsys.readouterr()


def test_registration_password_validation_redacts_input(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Short password returns 422 VALIDATION_ERROR without echoing password back."""
    client, _, _, _ = pg_api_bundle
    bad_pw = "tiny123"
    res = client.post(
        "/api/v1/auth/register-school",
        json=_register_payload(school_code=f"PW_{_uid_tag()}", password=bad_pw),
    )
    assert res.status_code == 422
    assert bad_pw not in res.text
    assert res.json()["error"]["code"] == "VALIDATION_ERROR"


def test_register_verify_24h_expiry_and_code_reuse(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Verify registration flow, zero token logs, 410 expiry, and freeing expired codes."""
    client, email_adapter, _, session_factory = pg_api_bundle
    caplog.set_level(logging.INFO)

    # 1. Valid registration + verification.
    code_ok = f"OK_{_uid_tag()}"
    school_id, raw_token = _register_and_extract_token(
        client, email_adapter, school_code=code_ok
    )
    assert raw_token not in caplog.text

    verify_res = client.post("/api/v1/auth/verify-email", json={"token": raw_token})
    assert verify_res.status_code == 200, verify_res.text
    assert verify_res.json()["verified"] is True
    assert raw_token not in caplog.text

    # Re-using the same token must fail.
    reuse_res = client.post("/api/v1/auth/verify-email", json={"token": raw_token})
    assert reuse_res.status_code == 400
    assert reuse_res.json()["error"]["code"] == "VERIFICATION_TOKEN_ALREADY_USED"

    # 2. Expired token returns 410 VERIFICATION_EXPIRED, rejects school, and frees code.
    code_exp = f"EXP_{_uid_tag()}"
    exp_school_id, exp_token = _register_and_extract_token(
        client, email_adapter, school_code=code_exp
    )
    past = datetime.now(UTC) - timedelta(hours=25)
    with session_factory() as db:
        with db.begin():
            db.execute(
                update(School)
                .where(School.id == exp_school_id)
                .values(verification_expires_at=past)
            )
            db.execute(
                update(EmailVerificationToken)
                .where(EmailVerificationToken.school_id == exp_school_id)
                .values(expires_at=past)
            )

    exp_res = client.post("/api/v1/auth/verify-email", json={"token": exp_token})
    assert exp_res.status_code == 410
    assert exp_res.json()["error"]["code"] == "VERIFICATION_EXPIRED"

    with session_factory() as db:
        expired_school = db.get(School, exp_school_id)
        assert expired_school is not None
        assert expired_school.status == SchoolStatus.REJECTED
        token_row = db.execute(
            select(EmailVerificationToken).where(
                EmailVerificationToken.token_hash == hash_token(exp_token)
            )
        ).scalar_one()
        assert token_row.attempt_count == 1
        audit_exp = db.execute(
            select(AuditLog).where(
                AuditLog.school_id == exp_school_id,
                AuditLog.action == "SCHOOL_REGISTRATION_EXPIRED",
            )
        ).scalar_one_or_none()
        assert audit_exp is not None

    # Same code is now reusable after 24h expiry!
    re_res = client.post(
        "/api/v1/auth/register-school",
        json=_register_payload(school_code=code_exp),
    )
    assert re_res.status_code == 201
    assert uuid.UUID(re_res.json()["school_id"]) != exp_school_id


def test_post_commit_email_failure_does_not_rollback_or_log_token(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """When email send fails post-commit, school persists and raw token never leaks in logs."""

    class FailingEmailAdapter(EmailAdapter):
        def send(self, message: EmailMessage) -> None:
            raise OSError("SMTP gateway unreachable with secret token leak guard")

    caplog.set_level(logging.INFO)
    app = create_app(
        pg_runtime_settings,
        session_factory=pg_session_factory,
        email_adapter=FailingEmailAdapter(),
    )
    code = f"EMFAIL_{_uid_tag()}"
    with TestClient(app) as local_client:
        res = local_client.post(
            "/api/v1/auth/register-school",
            json=_register_payload(school_code=code),
        )
    assert res.status_code == 201
    body = res.json()
    assert body["email_dispatched"] is False

    school_id = uuid.UUID(body["school_id"])
    with pg_session_factory() as db:
        school = db.get(School, school_id)
        assert school is not None
        assert school.status == SchoolStatus.PENDING_APPROVAL
    assert "Verification email dispatch failed" in caplog.text
    assert "token=" not in caplog.text


def test_dev_console_email_adapter_prints_token_only_in_development(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """DevConsoleEmailAdapter must print verification token to stderr in dev and verify cleanly."""
    with pytest.raises(ValueError, match="APP_ENV=development"):
        DevConsoleEmailAdapter(app_env="test")
    with pytest.raises(ValueError, match="APP_ENV=development"):
        DevConsoleEmailAdapter(app_env="production")

    caplog.set_level(logging.INFO)
    dev_settings = pg_runtime_settings.model_copy(
        update={
            "app_env": "development",
            "email_backend": "dev",
        }
    )
    app = create_app(dev_settings, session_factory=pg_session_factory)
    assert isinstance(app.state.email_adapter, DevConsoleEmailAdapter)

    code = f"DEV_{_uid_tag()}"
    secret_pw = f"DevTest!{secrets.token_hex(8)}"
    capsys.readouterr()

    with TestClient(app) as local_client:
        res = local_client.post(
            "/api/v1/auth/register-school",
            json=_register_payload(school_code=code, password=secret_pw),
        )
        assert res.status_code == 201, res.text
        assert res.json()["email_dispatched"] is True

        captured = capsys.readouterr()
        assert "[DEV EMAIL]" in captured.err
        assert "token=" in captured.err
        match = re.search(r"token=([A-Za-z0-9_-]+)", captured.err)
        assert match is not None
        raw_token = match.group(1)

        assert raw_token not in res.text
        assert raw_token not in caplog.text
        assert secret_pw not in captured.out
        assert secret_pw not in captured.err
        assert secret_pw not in caplog.text

        verify_res = local_client.post("/api/v1/auth/verify-email", json={"token": raw_token})
        assert verify_res.status_code == 200
        assert verify_res.json()["verified"] is True


def test_production_never_outputs_or_logs_tokens_or_passwords(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Production SMTP path and failure path must never print or log raw tokens or passwords."""
    captured_mime_bodies: list[str] = []

    class FakeSMTP:
        def __init__(self, host: str, port: int, timeout: int = 10) -> None:
            self.host = host
            self.port = port

        def __enter__(self) -> FakeSMTP:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def starttls(self) -> None:
            return None

        def send_message(self, mime_msg: object) -> None:
            captured_mime_bodies.append(str(mime_msg))

    monkeypatch.setattr("app.services.email.smtplib.SMTP", FakeSMTP)
    caplog.set_level(logging.INFO)

    prod_settings = pg_runtime_settings.model_copy(
        update={
            "app_env": "production",
            "email_backend": "smtp",
            "smtp_host": "smtp.example.test",
            "smtp_from_email": "noreply@example.test",
            "smtp_use_tls": True,
            "jwt_secret_key": secrets.token_urlsafe(48),
        }
    )
    app = create_app(prod_settings, session_factory=pg_session_factory)
    code = f"PROD_{_uid_tag()}"
    secret_pw = f"ProdTest!{secrets.token_hex(8)}"
    capsys.readouterr()

    with TestClient(app) as local_client:
        res = local_client.post(
            "/api/v1/auth/register-school",
            json=_register_payload(school_code=code, password=secret_pw),
        )
    assert res.status_code == 201, res.text
    assert res.json()["email_dispatched"] is True
    assert len(captured_mime_bodies) == 1

    match = re.search(r"token=([A-Za-z0-9_-]+)", captured_mime_bodies[0])
    assert match is not None
    raw_token = match.group(1)

    captured = capsys.readouterr()
    for forbidden in (raw_token, secret_pw):
        assert forbidden not in captured.out
        assert forbidden not in captured.err
        assert forbidden not in caplog.text
        assert forbidden not in res.text
    assert "[DEV EMAIL]" not in captured.err
    assert secret_pw not in captured_mime_bodies[0]

    # Even if SMTP fails in production, logs must not expose token or password.
    class FailingSMTP(FakeSMTP):
        def send_message(self, mime_msg: object) -> None:
            raise OSError("SMTP send failed")

    monkeypatch.setattr("app.services.email.smtplib.SMTP", FailingSMTP)
    fail_code = f"PRDF_{_uid_tag()}"
    with TestClient(app) as local_client:
        fail_res = local_client.post(
            "/api/v1/auth/register-school",
            json=_register_payload(school_code=fail_code, password=secret_pw),
        )
    assert fail_res.status_code == 201
    assert fail_res.json()["email_dispatched"] is False
    fail_cap = capsys.readouterr()
    assert "token=" not in fail_cap.out
    assert "token=" not in fail_cap.err
    assert "token=" not in caplog.text
    assert secret_pw not in fail_cap.out
    assert secret_pw not in fail_cap.err
    assert secret_pw not in caplog.text


def test_super_admin_review_auth_least_privilege_and_lifecycle(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Verify real JWT auth, RBAC, metadata-only output, approve/reject/suspend, and guards."""
    client, email_adapter, runtime_settings, session_factory = pg_api_bundle
    super_admin = _get_or_create_test_super_admin(session_factory)
    sa_token, _ = create_access_token(user=super_admin, app_settings=runtime_settings)

    # Create verified school + unverified school + rejectable school.
    verified_id, ver_tok = _register_and_extract_token(
        client, email_adapter, school_code=f"VER_{_uid_tag()}"
    )
    assert client.post("/api/v1/auth/verify-email", json={"token": ver_tok}).status_code == 200

    unverified_id, _ = _register_and_extract_token(
        client, email_adapter, school_code=f"UNV_{_uid_tag()}"
    )
    reject_code = f"REJ_{_uid_tag()}"
    reject_id, _ = _register_and_extract_token(
        client, email_adapter, school_code=reject_code
    )

    with session_factory() as db:
        verified_admin = db.execute(
            select(User).where(User.school_id == verified_id, User.role == UserRole.SCHOOL_ADMIN)
        ).scalar_one()
    admin_token, _ = create_access_token(user=verified_admin, app_settings=runtime_settings)

    # Unauthenticated & tampered tokens rejected (401).
    assert client.get("/api/v1/platform/schools").status_code == 401
    assert (
        client.get(
            "/api/v1/platform/schools",
            headers={"Authorization": "Bearer invalid.jwt.token"},
        ).status_code
        == 401
    )

    # Non-SUPER_ADMIN role blocked from platform endpoints (403).
    for method, path, body in (
        ("GET", "/api/v1/platform/schools", None),
        ("POST", f"/api/v1/platform/schools/{verified_id}/approve", {}),
        (
            "POST",
            f"/api/v1/platform/schools/{reject_id}/reject",
            {"rejection_reason": "Incomplete"},
        ),
        ("POST", f"/api/v1/platform/schools/{verified_id}/suspend", {"reason": "Policy"}),
        ("POST", f"/api/v1/platform/schools/{verified_id}/reactivate", {"reason": "Resolved"}),
    ):
        denied = client.request(
            method,
            path,
            json=body,
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert denied.status_code == 403

    # SUPER_ADMIN lists metadata + aggregate counts only (zero user PII).
    list_res = client.get(
        "/api/v1/platform/schools?limit=100",
        headers={"Authorization": f"Bearer {sa_token}"},
    )
    assert list_res.status_code == 200
    assert verified_admin.email is not None
    assert verified_admin.email not in list_res.text
    assert verified_admin.full_name not in list_res.text
    assert "password_hash" not in list_res.text
    found_ver = next(item for item in list_res.json()["items"] if item["id"] == str(verified_id))
    assert set(found_ver.keys()) == {
        "id",
        "name",
        "code",
        "board",
        "city",
        "state",
        "status",
        "admin_email_verified",
        "verification_expires_at",
        "verification_expired",
        "approved_at",
        "rejection_reason",
        "identity_verified_note",
        "created_at",
        "counts",
    }
    assert found_ver["admin_email_verified"] is True
    assert found_ver["counts"] == {"admins": 1, "teachers": 0, "parents": 0, "students": 0}

    # Unverified school cannot be approved without offline identity note (400).
    bad_approve = client.post(
        f"/api/v1/platform/schools/{unverified_id}/approve",
        headers={"Authorization": f"Bearer {sa_token}"},
    )
    assert bad_approve.status_code == 400
    assert bad_approve.json()["error"]["code"] == "ADMIN_EMAIL_NOT_VERIFIED"

    # Offline identity note allows approval when explicitly documented.
    note_approve = client.post(
        f"/api/v1/platform/schools/{unverified_id}/approve",
        json={"identity_verified_note": "Verified principal ID card on phone call #42"},
        headers={"Authorization": f"Bearer {sa_token}"},
    )
    assert note_approve.status_code == 200
    assert note_approve.json()["status"] == "APPROVED"

    # Verified school approval succeeds and logs SCHOOL_APPROVED.
    ok_approve = client.post(
        f"/api/v1/platform/schools/{verified_id}/approve",
        headers={"Authorization": f"Bearer {sa_token}"},
    )
    assert ok_approve.status_code == 200
    assert ok_approve.json()["status"] == "APPROVED"

    # Reject pending school releases school code.
    rej_res = client.post(
        f"/api/v1/platform/schools/{reject_id}/reject",
        json={"rejection_reason": "Duplicate submission"},
        headers={"Authorization": f"Bearer {sa_token}"},
    )
    assert rej_res.status_code == 200
    assert rej_res.json()["status"] == "REJECTED"
    re_reg = client.post(
        "/api/v1/auth/register-school",
        json=_register_payload(school_code=reject_code),
    )
    assert re_reg.status_code == 201

    # Add an active refresh token to verified school admin before suspending.
    with session_factory() as db:
        with db.begin():
            db.add(
                RefreshToken(
                    user_id=verified_admin.id,
                    school_id=verified_id,
                    family_id=uuid.uuid4(),
                    token_hash=uuid.uuid4().hex + uuid.uuid4().hex,
                    client_platform=ClientPlatform.WEB,
                    expires_at=datetime.now(UTC) + timedelta(days=7),
                )
            )

    # Suspend school -> bumps token_version and revokes school refresh tokens.
    susp_res = client.post(
        f"/api/v1/platform/schools/{verified_id}/suspend",
        json={"reason": "Non-payment hold"},
        headers={"Authorization": f"Bearer {sa_token}"},
    )
    assert susp_res.status_code == 200
    assert susp_res.json()["status"] == "SUSPENDED"

    with session_factory() as db:
        refreshed_admin = db.get(User, verified_admin.id)
        assert refreshed_admin is not None
        assert refreshed_admin.token_version == verified_admin.token_version + 1
        active_rt = db.execute(
            select(RefreshToken).where(
                RefreshToken.school_id == verified_id,
                RefreshToken.revoked_at.is_(None),
            )
        ).all()
        assert active_rt == []
        actions = set(
            db.execute(
                select(AuditLog.action).where(AuditLog.school_id == verified_id)
            ).scalars()
        )
        expected_actions = {
            "SCHOOL_REGISTERED",
            "ADMIN_EMAIL_VERIFIED",
            "SCHOOL_APPROVED",
            "SCHOOL_SUSPENDED",
        }
        assert expected_actions <= actions

    # Shared guards check (full HTTP /login and /school/* routes come in PR 2C/2D).
    school_guard = require_school_roles(UserRole.SCHOOL_ADMIN)
    with pytest.raises(AppError) as sa_denied:
        school_guard(super_admin)
    assert sa_denied.value.status_code == 403

    for bad_status, expected_code in (
        (SchoolStatus.PENDING_APPROVAL, "SCHOOL_PENDING_APPROVAL"),
        (SchoolStatus.REJECTED, "SCHOOL_REJECTED"),
        (SchoolStatus.SUSPENDED, "SCHOOL_SUSPENDED"),
    ):
        probe_school = School(id=uuid.uuid4(), name="S", code="S", status=bad_status)
        with pytest.raises(AppError) as gate_err:
            assert_school_active_for_auth(probe_school)
        assert gate_err.value.status_code == 403
        assert gate_err.value.code == expected_code

    # Token version bump on SUPER_ADMIN immediately invalidates active SUPER_ADMIN JWT.
    with session_factory() as db:
        with db.begin():
            db.execute(
                update(User)
                .where(User.id == super_admin.id)
                .values(token_version=super_admin.token_version + 1)
            )
    revoked_res = client.get(
        "/api/v1/platform/schools",
        headers={"Authorization": f"Bearer {sa_token}"},
    )
    assert revoked_res.status_code == 401
    assert revoked_res.json()["error"]["code"] == "TOKEN_REVOKED"


def test_concurrent_registration_and_row_locking_races(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Verify concurrent register-school returns 201+409 and row locks serialize state updates."""
    email_adapter = InMemoryTestEmailAdapter(app_env="test")
    app = create_app(
        pg_runtime_settings,
        session_factory=pg_session_factory,
        email_adapter=email_adapter,
    )
    super_admin = _get_or_create_test_super_admin(pg_session_factory)
    sa_token, _ = create_access_token(user=super_admin, app_settings=pg_runtime_settings)

    # 1. Two threads racing to register the exact same school_code -> 201 and 409 (no 500).
    race_code = f"RACE_{_uid_tag()}"
    p1 = _register_payload(school_code=race_code)
    p2 = _register_payload(school_code=race_code)
    barrier_reg = Barrier(2)

    def _call_register(payload: dict[str, str]) -> int:
        with TestClient(app) as local_client:
            barrier_reg.wait()
            return local_client.post("/api/v1/auth/register-school", json=payload).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        reg_statuses = sorted(pool.map(_call_register, [p1, p2]))
    assert reg_statuses == [201, 409]

    # 2. Two threads racing verify-email on the same token -> 200 and 400 (no double audit).
    with pg_session_factory() as db:
        school_row = db.execute(
            select(School).where(
                School.code == race_code,
                School.status == SchoolStatus.PENDING_APPROVAL,
            )
        ).scalar_one()
    matched_email = next(m for m in email_adapter.sent_messages if race_code in m.subject)
    raw_token = _extract_token_from_email(matched_email)
    barrier_ver = Barrier(2)

    def _call_verify(_idx: int) -> int:
        with TestClient(app) as local_client:
            barrier_ver.wait()
            return local_client.post(
                "/api/v1/auth/verify-email",
                json={"token": raw_token},
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        ver_statuses = sorted(pool.map(_call_verify, [0, 1]))
    assert ver_statuses == [200, 400]

    # 3. Concurrent approve + reject on verified school -> one 200 and one 409.
    barrier_rev = Barrier(2)

    def _call_review(action: str) -> int:
        with TestClient(app) as local_client:
            barrier_rev.wait()
            body = {"rejection_reason": "Concurrent test reject"} if action == "reject" else None
            return local_client.post(
                f"/api/v1/platform/schools/{school_row.id}/{action}",
                json=body,
                headers={"Authorization": f"Bearer {sa_token}"},
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        review_statuses = sorted(pool.map(_call_review, ["approve", "reject"]))
    assert review_statuses == [200, 409]

    # 4. If approved, test concurrent suspend + suspend -> one 200 and one 409.
    with pg_session_factory() as db:
        after_school = db.get(School, school_row.id)
        assert after_school is not None
        if after_school.status == SchoolStatus.REJECTED:
            with TestClient(app) as setup_client:
                sid, tok = _register_and_extract_token(
                    setup_client, email_adapter, school_code=f"SUSR_{_uid_tag()}"
                )
                verify_res = setup_client.post(
                    "/api/v1/auth/verify-email",
                    json={"token": tok},
                )
                assert verify_res.status_code == 200
                assert (
                    setup_client.post(
                        f"/api/v1/platform/schools/{sid}/approve",
                        headers={"Authorization": f"Bearer {sa_token}"},
                    ).status_code
                    == 200
                )
                target_suspend_id = sid
        else:
            target_suspend_id = school_row.id

    barrier_susp = Barrier(2)

    def _call_suspend(_idx: int) -> int:
        with TestClient(app) as local_client:
            barrier_susp.wait()
            return local_client.post(
                f"/api/v1/platform/schools/{target_suspend_id}/suspend",
                json={"reason": "Concurrent suspend test"},
                headers={"Authorization": f"Bearer {sa_token}"},
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        susp_statuses = sorted(pool.map(_call_suspend, [0, 1]))
    assert susp_statuses == [200, 409]


def test_rate_limits_persist_on_failure_and_ignore_untrusted_xff(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Rate limit counters must persist on error responses and ignore spoofed XFF headers."""
    import anyio

    async def _run() -> None:
        # 1. With trusted_proxies=[], spoofed X-Forwarded-For cannot bypass IP rate limiting.
        untrusted_settings = pg_runtime_settings.model_copy(update={"trusted_proxies": []})
        app_untrusted = create_app(
            untrusted_settings,
            session_factory=pg_session_factory,
            email_adapter=InMemoryTestEmailAdapter(app_env="test"),
        )
        peer_ip = str(ip_address(f"fd00:{uuid.uuid4().hex[:4]}:{uuid.uuid4().hex[:4]}::10"))
        transport = httpx.ASGITransport(app=app_untrusted, client=(peer_ip, 5000))
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as async_client:
            for idx in range(30):
                bad_res = await async_client.post(
                    "/api/v1/auth/verify-email",
                    json={"token": f"invalid_token_attempt_{idx}_{_uid_tag()}"},
                    headers={"X-Forwarded-For": f"203.0.113.{idx + 1}"},
                )
                assert bad_res.status_code == 400

            locked_res = await async_client.post(
                "/api/v1/auth/verify-email",
                json={"token": f"invalid_token_attempt_31_{_uid_tag()}"},
                headers={"X-Forwarded-For": "203.0.113.250"},
            )
            assert locked_res.status_code == 429
            assert locked_res.headers.get("Retry-After") is not None

        # Verify counter persisted in PostgreSQL despite every HTTP request returning 400/429.
        with pg_session_factory() as db:
            bucket_digest = hash_token(peer_ip)
            rl_row = db.execute(
                select(AuthRateLimit).where(
                    AuthRateLimit.scope == RateLimitScope.IP,
                    AuthRateLimit.bucket_key == bucket_digest,
                    AuthRateLimit.endpoint == "verify_email",
                )
            ).scalar_one()
            assert rl_row.attempt_count == 31
            assert rl_row.locked_until is not None

        # 2. With trusted_proxies configured, spoofed leftmost XFF is ignored in favor of real hop.
        # Include leading zeros in the IPv6 hextets to ensure canonical IP normalization matches.
        proxy_ip = "10.10.0.5"
        unnormalized_client_ip = f"fd00:0{uuid.uuid4().hex[:3]}:0{uuid.uuid4().hex[:3]}::20"
        real_client_ip = str(ip_address(unnormalized_client_ip))
        trusted_settings = pg_runtime_settings.model_copy(
            update={"trusted_proxies": ["10.10.0.0/24"]}
        )
        app_trusted = create_app(
            trusted_settings,
            session_factory=pg_session_factory,
            email_adapter=InMemoryTestEmailAdapter(app_env="test"),
        )
        shared_code = f"RLC_{_uid_tag()}"
        shared_email = f"rl_{_uid_tag().lower()}@school.test"
        trusted_transport = httpx.ASGITransport(app=app_trusted, client=(proxy_ip, 5000))
        async with httpx.AsyncClient(
            transport=trusted_transport, base_url="http://testserver"
        ) as async_client:
            # First succeeds (201), next 4 fail with 409 SCHOOL_CODE_TAKEN, 6th locks with 429!
            first = await async_client.post(
                "/api/v1/auth/register-school",
                json=_register_payload(school_code=shared_code, email=shared_email),
                headers={"X-Forwarded-For": f"1.1.1.1, {unnormalized_client_ip}"},
            )
            assert first.status_code == 201
            for _ in range(4):
                conflict = await async_client.post(
                    "/api/v1/auth/register-school",
                    json=_register_payload(school_code=shared_code, email=shared_email),
                    headers={"X-Forwarded-For": f"8.8.8.8, {unnormalized_client_ip}"},
                )
                assert conflict.status_code == 409

            throttled = await async_client.post(
                "/api/v1/auth/register-school",
                json=_register_payload(school_code=shared_code, email=shared_email),
                headers={"X-Forwarded-For": f"9.9.9.9, {unnormalized_client_ip}"},
            )
            assert throttled.status_code == 429
            assert throttled.headers.get("Retry-After") is not None

        with pg_session_factory() as db:
            # Real right-hand client IP was tracked, NOT spoofed leftmost IPs (1.1.1.1/8.8.8.8).
            trusted_ip_row = db.execute(
                select(AuthRateLimit).where(
                    AuthRateLimit.scope == RateLimitScope.IP,
                    AuthRateLimit.bucket_key == hash_token(real_client_ip),
                    AuthRateLimit.endpoint == "register_school",
                )
            ).scalar_one_or_none()
            assert trusted_ip_row is not None
            assert trusted_ip_row.attempt_count == 6

            spoofed_row = db.execute(
                select(AuthRateLimit).where(
                    AuthRateLimit.scope == RateLimitScope.IP,
                    AuthRateLimit.bucket_key == hash_token("1.1.1.1"),
                )
            ).scalar_one_or_none()
            assert spoofed_row is None

    anyio.run(_run)


def test_platform_schools_search_wildcards_and_sort_order(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """SUPER_ADMIN school list supports escaped name/code search and oldest/newest sort."""
    client, _email_adapter, runtime_settings, session_factory = pg_api_bundle
    super_admin = _get_or_create_test_super_admin(session_factory)
    sa_token, _ = create_access_token(user=super_admin, app_settings=runtime_settings)
    sa_hdr = {"Authorization": f"Bearer {sa_token}"}

    tag = _uid_tag()
    older_code = f"SRCO_{tag[:6]}"
    newer_code = f"SRCN_{tag[:6]}"
    pct_code = f"SRC_{tag[:6]}"

    with session_factory() as db:
        with db.begin():
            s_older = School(
                name=f"Alpha Heritage {tag}",
                code=older_code,
                board="CBSE",
                city="Pune",
                state="Maharashtra",
                status=SchoolStatus.PENDING_APPROVAL,
                created_at=datetime(2025, 1, 1, 8, 0, tzinfo=UTC),
            )
            s_newer = School(
                name=f"Beta%Academy_{tag}",
                code=pct_code,
                board="ICSE",
                city="Jaipur",
                state="Rajasthan",
                status=SchoolStatus.PENDING_APPROVAL,
                created_at=datetime(2026, 6, 1, 8, 0, tzinfo=UTC),
            )
            s_approved = School(
                name=f"Gamma Approved {tag}",
                code=newer_code,
                board="CBSE",
                city="Delhi",
                state="Delhi",
                status=SchoolStatus.APPROVED,
                approved_at=datetime(2026, 6, 2, 8, 0, tzinfo=UTC),
                created_at=datetime(2026, 6, 2, 8, 0, tzinfo=UTC),
            )
            db.add_all([s_older, s_newer, s_approved])

    # Case-insensitive search matches both name and code.
    by_name = client.get(
        f"/api/v1/platform/schools?q={tag.lower()}",
        headers=sa_hdr,
    )
    assert by_name.status_code == 200
    assert by_name.json()["total"] == 3

    by_code = client.get(
        f"/api/v1/platform/schools?q={older_code.lower()}",
        headers=sa_hdr,
    )
    assert by_code.status_code == 200
    assert by_code.json()["total"] == 1
    assert by_code.json()["items"][0]["code"] == older_code

    # Wildcard '%' and '_' in q must match literally, not widen pattern matching.
    by_pct = client.get(
        f"/api/v1/platform/schools?q=Beta%25Academy_{tag}",
        headers=sa_hdr,
    )
    assert by_pct.status_code == 200
    assert by_pct.json()["total"] == 1
    assert by_pct.json()["items"][0]["code"] == pct_code

    unmatched_und = client.get(
        f"/api/v1/platform/schools?q=Alpha_Heritage_{tag}",
        headers=sa_hdr,
    )
    assert unmatched_und.status_code == 200
    assert unmatched_und.json()["total"] == 0

    # Combined status filter + sort=oldest vs sort=newest.
    oldest = client.get(
        f"/api/v1/platform/schools?status=PENDING_APPROVAL&q={tag}&sort=oldest",
        headers=sa_hdr,
    )
    assert oldest.status_code == 200
    assert oldest.json()["total"] == 2
    assert [item["code"] for item in oldest.json()["items"]] == [older_code, pct_code]

    newest = client.get(
        f"/api/v1/platform/schools?status=PENDING_APPROVAL&q={tag}&sort=newest",
        headers=sa_hdr,
    )
    assert newest.status_code == 200
    assert [item["code"] for item in newest.json()["items"]] == [pct_code, older_code]

    # Invalid sort rejects cleanly with 422.
    bad_sort = client.get(
        "/api/v1/platform/schools?sort=random",
        headers=sa_hdr,
    )
    assert bad_sort.status_code == 422


def test_reactivate_school_lifecycle_rbac_sessions_and_concurrency(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Verify SUSPENDED -> APPROVED reactivation, RBAC, session cutoff, audit, and races."""
    client, email_adapter, runtime_settings, session_factory = pg_api_bundle
    super_admin = _get_or_create_test_super_admin(session_factory)
    sa_token, _ = create_access_token(user=super_admin, app_settings=runtime_settings)
    sa_hdr = {"Authorization": f"Bearer {sa_token}"}

    tag = _uid_tag()
    admin_email = f"react_admin_{tag.lower()}@academy.test"
    admin_password = f"Reactivate!{secrets.token_hex(6)}"
    school_code = f"REAC_{tag[:6]}"

    reg_res = client.post(
        "/api/v1/auth/register-school",
        json=_register_payload(
            school_code=school_code,
            email=admin_email,
            password=admin_password,
        ),
    )
    assert reg_res.status_code == 201
    school_id = reg_res.json()["school_id"]
    verify_tok = _extract_token_from_email(email_adapter.sent_messages[-1])
    assert client.post("/api/v1/auth/verify-email", json={"token": verify_tok}).status_code == 200

    # Non-SUSPENDED states (PENDING_APPROVAL, APPROVED, REJECTED) must return 409.
    assert (
        client.post(
            f"/api/v1/platform/schools/{school_id}/reactivate",
            json={"reason": "Not suspended yet"},
            headers=sa_hdr,
        ).status_code
        == 409
    )

    assert (
        client.post(
            f"/api/v1/platform/schools/{school_id}/approve",
            headers=sa_hdr,
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/platform/schools/{school_id}/reactivate",
            json={"reason": "Already approved"},
            headers=sa_hdr,
        ).status_code
        == 409
    )

    # Create a rejected school and confirm reactivate also returns 409 INVALID_SCHOOL_STATUS.
    rej_code = f"REJR_{tag[:6]}"
    rej_sid, rej_tok = _register_and_extract_token(client, email_adapter, school_code=rej_code)
    assert client.post("/api/v1/auth/verify-email", json={"token": rej_tok}).status_code == 200
    assert (
        client.post(
            f"/api/v1/platform/schools/{rej_sid}/reject",
            json={"rejection_reason": "Incomplete paperwork"},
            headers=sa_hdr,
        ).status_code
        == 200
    )
    rej_reactivate = client.post(
        f"/api/v1/platform/schools/{rej_sid}/reactivate",
        json={"reason": "Rejected cannot reactivate"},
        headers=sa_hdr,
    )
    assert rej_reactivate.status_code == 409
    assert rej_reactivate.json()["error"]["code"] == "INVALID_SCHOOL_STATUS"

    # Unauthenticated request -> 401; missing school -> 404; short/blank reason -> 422.
    assert (
        client.post(
            f"/api/v1/platform/schools/{school_id}/reactivate",
            json={"reason": "Valid reason"},
        ).status_code
        == 401
    )
    missing_res = client.post(
        f"/api/v1/platform/schools/{uuid.uuid4()}/reactivate",
        json={"reason": "Missing school check"},
        headers=sa_hdr,
    )
    assert missing_res.status_code == 404
    assert missing_res.json()["error"]["code"] == "SCHOOL_NOT_FOUND"

    # Log in as the approved SCHOOL_ADMIN via mobile client to obtain real access + refresh tokens.
    pre_login = client.post(
        "/api/v1/auth/login",
        headers={"X-Client-Platform": "mobile"},
        json={
            "school_code": school_code,
            "identifier_type": "email",
            "identifier": admin_email,
            "password": admin_password,
            "role": "SCHOOL_ADMIN",
        },
    )
    assert pre_login.status_code == 200, pre_login.text
    old_access_token = pre_login.json()["access_token"]
    old_refresh_token = pre_login.json()["refresh_token"]

    # Suspend the school -> old access + refresh tokens are immediately revoked.
    assert (
        client.post(
            f"/api/v1/platform/schools/{school_id}/suspend",
            json={"reason": "Compliance review"},
            headers=sa_hdr,
        ).status_code
        == 200
    )
    # Whitespace-only or too-short reason on SUSPENDED school returns 422 without changing status.
    for bad_reason in ("  ", "ab", "a b"[:2]):
        assert (
            client.post(
                f"/api/v1/platform/schools/{school_id}/reactivate",
                json={"reason": bad_reason},
                headers=sa_hdr,
            ).status_code
            == 422
        )

    # Fresh login is blocked while SUSPENDED.
    suspended_login = client.post(
        "/api/v1/auth/login",
        headers={"X-Client-Platform": "mobile"},
        json={
            "school_code": school_code,
            "identifier_type": "email",
            "identifier": admin_email,
            "password": admin_password,
            "role": "SCHOOL_ADMIN",
        },
    )
    assert suspended_login.status_code == 403
    assert suspended_login.json()["error"]["code"] == "SCHOOL_SUSPENDED"

    # Non-SUPER_ADMIN token (even with bumped/old or invalid check) cannot bypass auth.
    assert (
        client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {old_access_token}"},
        ).status_code
        == 401
    )

    # Reactivate with padded reason -> trimmed cleanly, status returns to APPROVED.
    react_res = client.post(
        f"/api/v1/platform/schools/{school_id}/reactivate",
        json={"reason": "  Compliance documents verified  "},
        headers=sa_hdr,
    )
    assert react_res.status_code == 200, react_res.text
    react_body = react_res.json()
    assert react_body["status"] == "APPROVED"
    assert react_body["rejection_reason"] is None

    # Pre-suspension sessions must stay invalidated after reactivation (users must sign in fresh).
    stale_me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {old_access_token}"},
    )
    assert stale_me.status_code == 401
    assert stale_me.json()["error"]["code"] == "TOKEN_REVOKED"

    stale_refresh = client.post(
        "/api/v1/auth/refresh",
        headers={"X-Client-Platform": "mobile"},
        json={"refresh_token": old_refresh_token},
    )
    assert stale_refresh.status_code == 401

    # Fresh login succeeds after reactivation.
    fresh_login = client.post(
        "/api/v1/auth/login",
        headers={"X-Client-Platform": "mobile"},
        json={
            "school_code": school_code,
            "identifier_type": "email",
            "identifier": admin_email,
            "password": admin_password,
            "role": "SCHOOL_ADMIN",
        },
    )
    assert fresh_login.status_code == 200, fresh_login.text
    fresh_me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {fresh_login.json()['access_token']}"},
    )
    assert fresh_me.status_code == 200

    # Verify SCHOOL_ADMIN still gets 403 on reactivate endpoint.
    forbidden_react = client.post(
        f"/api/v1/platform/schools/{school_id}/reactivate",
        json={"reason": "Unauthorized retry"},
        headers={"Authorization": f"Bearer {fresh_login.json()['access_token']}"},
    )
    assert forbidden_react.status_code == 403

    # Verify platform audit log recorded SCHOOL_REACTIVATED without PII.
    audit_res = client.get(
        f"/api/v1/platform/audit-logs?school_id={school_id}&action=SCHOOL_REACTIVATED",
        headers=sa_hdr,
    )
    assert audit_res.status_code == 200
    assert audit_res.json()["total"] == 1
    audit_item = audit_res.json()["items"][0]
    assert audit_item["action"] == "SCHOOL_REACTIVATED"
    assert audit_item["entity_type"] == "school"
    assert audit_item["metadata"] == {
        "before": {"status": "SUSPENDED"},
        "after": {"status": "APPROVED", "reason": "Compliance documents verified"},
    }
    assert admin_email not in audit_res.text

    # Re-suspend and run two concurrent reactivate calls -> strictly [200, 409] via FOR UPDATE.
    assert (
        client.post(
            f"/api/v1/platform/schools/{school_id}/suspend",
            json={"reason": "Concurrency verification pause"},
            headers=sa_hdr,
        ).status_code
        == 200
    )
    app = client.app
    barrier_react = Barrier(2)

    def _call_reactivate(_idx: int) -> int:
        with TestClient(app) as local_client:
            barrier_react.wait()
            return local_client.post(
                f"/api/v1/platform/schools/{school_id}/reactivate",
                json={"reason": "Concurrent reactivation test"},
                headers=sa_hdr,
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        react_statuses = sorted(pool.map(_call_reactivate, [0, 1]))
    assert react_statuses == [200, 409]

