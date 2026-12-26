"""End-to-end local auth smoke test against a running API and the test database.

Safety guarantees:
- Refuses to run when APP_ENV=production.
- Refuses any non-loopback API URL or non-loopback database host.
- Connects strictly to SCHOOLSYNC_TEST_DATABASE_URL (never DATABASE_URL / schoolsync_db).
- Uses runtime-generated ephemeral passwords only (no hardcoded passwords).
- Never prints access tokens, refresh tokens, CSRF tokens, or passwords.
"""

from __future__ import annotations

import argparse
import os
import secrets
import sys
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import Session, sessionmaker

API_DIR = Path(__file__).resolve().parents[1]
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app.core.config import Settings  # noqa: E402
from app.core.security import hash_password, hash_token  # noqa: E402
from app.models import (  # noqa: E402
    ConsentCaptureChannel,
    ConsentStatus,
    ConsentType,
    Invite,
    LinkStatus,
    ParentConsent,
    ParentStudent,
    RelationshipType,
    School,
    SchoolStatus,
    StudentProfile,
    User,
    UserRole,
)

ALLOWED_LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
FORBIDDEN_DB_NAMES = frozenset({"schoolsync_db", "postgres", "template0", "template1"})


class SmokeTestError(RuntimeError):
    """Raised when a smoke check fails."""


@dataclass(frozen=True, slots=True)
class SmokeConfig:
    """Validated local-only smoke test configuration."""

    base_url: str
    origin: str
    test_database_url: URL
    app_db_user: str


def _ephemeral_password() -> str:
    """Generate a high-entropy random password for a single smoke-test run."""
    return secrets.token_urlsafe(24)


def _validate_local_http_url(raw_url: str, label: str) -> str:
    """Ensure API or Origin URL uses http/https on a local loopback host only."""
    parsed = urlparse(raw_url.strip())
    host = (parsed.hostname or "").strip("[]").lower()
    if parsed.scheme not in {"http", "https"} or host not in ALLOWED_LOCAL_HOSTS:
        raise SystemExit(
            f"{label} must target a local loopback address "
            f"(localhost, 127.0.0.1, ::1); got {raw_url!r}."
        )
    return raw_url.strip().rstrip("/")


def _validate_test_db_url(raw_url: str | None) -> URL:
    """Ensure target database URL is local, non-placeholder, and strictly a test DB."""
    if not raw_url:
        raise SystemExit(
            "SCHOOLSYNC_TEST_DATABASE_URL must be configured to run smoke_test.py."
        )
    parsed = make_url(raw_url)
    host = (parsed.host or "").strip("[]").lower()
    if host not in ALLOWED_LOCAL_HOSTS:
        raise SystemExit(
            "SCHOOLSYNC_TEST_DATABASE_URL must target local PostgreSQL only "
            f"(localhost, 127.0.0.1, ::1); got {parsed.host!r}."
        )
    if not parsed.username or not parsed.password or not parsed.database:
        raise SystemExit(
            "SCHOOLSYNC_TEST_DATABASE_URL must include username, password, and database."
        )
    if parsed.password.startswith("CHANGE_ME"):
        raise SystemExit(
            "SCHOOLSYNC_TEST_DATABASE_URL still uses a placeholder password."
        )
    db_name = parsed.database
    if (
        db_name in FORBIDDEN_DB_NAMES
        or not db_name.startswith("schoolsync_")
        or "test" not in db_name.lower()
    ):
        raise SystemExit(
            f"Refusing non-test database {db_name!r}; smoke_test.py requires a "
            "dedicated schoolsync_*_test database."
        )
    return parsed


def validate_smoke_config(settings: Settings, *, base_url: str) -> SmokeConfig:
    """Validate production refusal, loopback API URL, and test database constraints."""
    env_override = os.environ.get("APP_ENV", "").strip().lower()
    if env_override == "production" or settings.app_env == "production":
        raise SystemExit("Refusing to run smoke_test.py when APP_ENV=production.")

    clean_base_url = _validate_local_http_url(base_url, "--base-url")
    raw_origin = settings.cors_origins[0] if settings.cors_origins else "http://localhost:5173"
    clean_origin = _validate_local_http_url(raw_origin, "CORS_ORIGINS[0]")
    test_db_url = _validate_test_db_url(settings.schoolsync_test_database_url)

    return SmokeConfig(
        base_url=clean_base_url,
        origin=clean_origin,
        test_database_url=test_db_url,
        app_db_user=settings.app_db_user,
    )


def _uid_tag() -> str:
    return uuid.uuid4().hex[:8].upper()


def _digits8() -> str:
    return str(uuid.uuid4().int % 100_000_000).zfill(8)


def _assert_step(condition: bool, label: str, detail: str = "") -> None:
    """Raise SmokeTestError when an assertion fails or print a pass line on success."""
    if not condition:
        suffix = f" ({detail})" if detail else ""
        raise SmokeTestError(f"{label}{suffix}")
    print(f"[PASS] {label}")


def _seed_smoke_principals(
    session_factory: sessionmaker[Session],
) -> dict[str, object]:
    """Insert ephemeral APPROVED school, TEACHER, STUDENT, and SUPER_ADMIN in test DB."""
    tag = _uid_tag()
    code = f"SMK_{tag}"
    now = datetime.now(UTC)

    admin_password = _ephemeral_password()
    teacher_password = _ephemeral_password()
    parent_password = _ephemeral_password()
    student_password = _ephemeral_password()
    super_admin_password = _ephemeral_password()
    admin_email = f"smk_admin_{tag.lower()}@smoke.test"
    teacher_email = f"smk_teacher_{tag.lower()}@smoke.test"
    seed_parent_email = f"smk_seedparent_{tag.lower()}@smoke.test"
    super_admin_email = f"smk_sa_{tag.lower()}@smoke.test"
    admission_no = f"SMKADM{tag}"
    card_code = f"{code}-{secrets.token_hex(4).upper()}"

    with session_factory() as db:
        with db.begin():
            school = School(
                name=f"Smoke Academy {tag}",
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
                full_name=f"Smoke Admin {tag}",
                email=admin_email,
                phone=f"+9194{_digits8()}",
                password_hash=hash_password(admin_password),
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            teacher = User(
                school_id=school.id,
                role=UserRole.TEACHER,
                full_name=f"Smoke Teacher {tag}",
                email=teacher_email,
                phone=f"+9195{_digits8()}",
                password_hash=hash_password(teacher_password),
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            seed_parent = User(
                school_id=school.id,
                role=UserRole.PARENT,
                full_name=f"Smoke Seed Parent {tag}",
                email=seed_parent_email,
                phone=f"+9196{_digits8()}",
                password_hash=hash_password(parent_password),
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            student = User(
                school_id=school.id,
                role=UserRole.STUDENT,
                full_name=f"Smoke Student {tag}",
                username=admission_no.lower(),
                password_hash=hash_password(student_password),
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            super_admin = User(
                school_id=None,
                role=UserRole.SUPER_ADMIN,
                full_name=f"Smoke Platform {tag}",
                email=super_admin_email,
                password_hash=hash_password(super_admin_password),
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            db.add_all([admin, teacher, seed_parent, student, super_admin])
            db.flush()

            profile = StudentProfile(
                school_id=school.id,
                user_id=student.id,
                admission_number=admission_no,
                student_card_code=card_code,
                grade_level=8,
            )
            db.add(profile)
            db.add(
                ParentStudent(
                    school_id=school.id,
                    parent_id=seed_parent.id,
                    student_id=student.id,
                    relationship_type=RelationshipType.GUARDIAN,
                    status=LinkStatus.ACTIVE,
                    verified_by_id=admin.id,
                )
            )
            db.flush()
            db.add(
                ParentConsent(
                    school_id=school.id,
                    parent_id=seed_parent.id,
                    student_id=student.id,
                    consent_type=ConsentType.DATA_PROCESSING,
                    consent_version="v1.0",
                    status=ConsentStatus.GRANTED,
                    captured_via=ConsentCaptureChannel.MOBILE_APP,
                    recorded_by_id=seed_parent.id,
                )
            )

    return {
        "school_code": code,
        "admin_email": admin_email,
        "admin_password": admin_password,
        "teacher_id": str(teacher.id),
        "teacher_email": teacher_email,
        "teacher_password": teacher_password,
        "card_code": card_code,
        "student_password": student_password,
        "super_admin_email": super_admin_email,
        "super_admin_password": super_admin_password,
    }


def _error_code(response: httpx.Response) -> str:
    """Extract the API envelope error code or fall back to HTTP status string."""
    try:
        data = response.json()
        if isinstance(data, dict) and isinstance(data.get("error"), dict):
            return str(data["error"].get("code", ""))
    except ValueError:
        pass
    return f"HTTP_{response.status_code}"


def run_smoke_suite(config: SmokeConfig) -> int:
    """Execute the end-to-end local auth smoke test suite."""
    steps_passed = 0

    def passed(condition: bool, label: str, detail: str = "") -> None:
        nonlocal steps_passed
        _assert_step(condition, label, detail)
        steps_passed += 1

    engine = create_engine(
        config.test_database_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 5},
    )
    try:
        with engine.connect() as conn:
            current_user, current_db = conn.execute(
                text("SELECT current_user, current_database()")
            ).one()
            if current_db in FORBIDDEN_DB_NAMES or current_user != config.app_db_user:
                raise SystemExit(
                    f"Unexpected database target db={current_db!r}, user={current_user!r}."
                )

        session_factory = sessionmaker(
            bind=engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )
        principals = _seed_smoke_principals(session_factory)

        with httpx.Client(base_url=config.base_url, timeout=15.0) as client:
            # 1. Health & security headers
            health = client.get("/api/v1/health")
            passed(
                health.status_code == 200
                and health.json() == {"ok": True}
                and bool(health.headers.get("X-Request-Id"))
                and health.headers.get("X-Content-Type-Options") == "nosniff",
                "Health endpoint and security headers",
                f"status={health.status_code}",
            )

            # 2. Bad password rejected before login
            bad_login = client.post(
                "/api/v1/auth/login",
                json={
                    "school_code": principals["school_code"],
                    "role": "TEACHER",
                    "identifier_type": "email",
                    "identifier": principals["teacher_email"],
                    "password": _ephemeral_password(),
                },
                headers={"X-Client-Platform": "mobile"},
            )
            passed(
                bad_login.status_code == 401
                and _error_code(bad_login) == "INVALID_CREDENTIALS",
                "Wrong password returns generic 401 INVALID_CREDENTIALS",
                f"status={bad_login.status_code}, code={_error_code(bad_login)}",
            )

            # 3. Mobile teacher login proves live API reads test DB
            mobile_login = client.post(
                "/api/v1/auth/login",
                json={
                    "school_code": principals["school_code"],
                    "role": "TEACHER",
                    "identifier_type": "email",
                    "identifier": principals["teacher_email"],
                    "password": principals["teacher_password"],
                },
                headers={"X-Client-Platform": "mobile"},
            )
            if mobile_login.status_code == 401:
                raise SmokeTestError(
                    "Running API rejected test-DB credentials (status=401). "
                    "Ensure uvicorn was started with DATABASE_URL set to "
                    "SCHOOLSYNC_TEST_DATABASE_URL."
                )
            login_json = mobile_login.json() if mobile_login.status_code == 200 else {}
            access_token = str(login_json.get("access_token") or "")
            t1 = str(login_json.get("refresh_token") or "")
            passed(
                mobile_login.status_code == 200 and bool(access_token) and bool(t1),
                "Mobile TEACHER login returns access and refresh tokens",
                f"status={mobile_login.status_code}",
            )

            # 4. /auth/me verification
            me_res = client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            me_body = me_res.json() if me_res.status_code == 200 else {}
            passed(
                me_res.status_code == 200
                and me_body.get("user", {}).get("id") == principals["teacher_id"]
                and me_body.get("school", {}).get("code") == principals["school_code"],
                "GET /api/v1/auth/me verifies teacher principal and school",
                f"status={me_res.status_code}",
            )

            # 5. Refresh rotation + 10s concurrent grace 409 without family kill
            rot_res = client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": t1},
                headers={"X-Client-Platform": "mobile"},
            )
            rot_json = rot_res.json() if rot_res.status_code == 200 else {}
            t2 = str(rot_json.get("refresh_token") or "")
            rotated_access = str(rot_json.get("access_token") or "")
            passed(
                rot_res.status_code == 200 and bool(t2) and t2 != t1 and bool(rotated_access),
                "Mobile refresh rotation issues new token pair",
                f"status={rot_res.status_code}",
            )

            grace_res = client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": t1},
                headers={"X-Client-Platform": "mobile"},
            )
            passed(
                grace_res.status_code == 409
                and _error_code(grace_res) == "REFRESH_CONCURRENT_RETRY",
                "Immediate rotated token replay returns 409 REFRESH_CONCURRENT_RETRY",
                f"status={grace_res.status_code}, code={_error_code(grace_res)}",
            )

            rot2_res = client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": t2},
                headers={"X-Client-Platform": "mobile"},
            )
            rot2_json = rot2_res.json() if rot2_res.status_code == 200 else {}
            t3 = str(rot2_json.get("refresh_token") or "")
            latest_access = str(rot2_json.get("access_token") or "")
            passed(
                rot2_res.status_code == 200 and bool(t3) and t3 != t2 and bool(latest_access),
                "Grace conflict preserves token family for latest rotated token",
                f"status={rot2_res.status_code}",
            )

            # 6. Student card login + /auth/me student_profile check
            card_login = client.post(
                "/api/v1/auth/login",
                json={
                    "student_card_code": principals["card_code"],
                    "password": principals["student_password"],
                },
                headers={"X-Client-Platform": "mobile"},
            )
            card_access = (
                str(card_login.json().get("access_token") or "")
                if card_login.status_code == 200
                else ""
            )
            student_me = client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {card_access}"},
            )
            passed(
                card_login.status_code == 200
                and student_me.status_code == 200
                and student_me.json().get("student_profile", {}).get("student_card_code")
                == principals["card_code"],
                "Student card code login and /auth/me profile resolution",
                f"login={card_login.status_code}, me={student_me.status_code}",
            )

            # 7. logout-all immediately invalidates JWT token_version and refresh family
            logout_all = client.post(
                "/api/v1/auth/logout-all",
                headers={"Authorization": f"Bearer {latest_access}"},
            )
            stale_me = client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {latest_access}"},
            )
            stale_ref = client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": t3},
                headers={"X-Client-Platform": "mobile"},
            )
            passed(
                logout_all.status_code == 200
                and logout_all.json().get("logged_out_all") is True
                and stale_me.status_code == 401
                and stale_ref.status_code == 401,
                "POST /api/v1/auth/logout-all immediately revokes JWT and refresh sessions",
                f"me={stale_me.status_code}, ref={stale_ref.status_code}",
            )

            # 8. Browser Origin cookie + double-submit CSRF flow
            client.cookies.clear()
            web_login = client.post(
                "/api/v1/auth/login",
                json={
                    "school_code": principals["school_code"],
                    "role": "TEACHER",
                    "identifier_type": "email",
                    "identifier": principals["teacher_email"],
                    "password": principals["teacher_password"],
                },
                headers={"Origin": config.origin},
            )
            csrf_cookie = client.cookies.get("schoolsync_csrf", path="/")
            refresh_cookie = client.cookies.get("schoolsync_refresh", path="/api/v1/auth")
            web_json = web_login.json() if web_login.status_code == 200 else {}
            passed(
                web_login.status_code == 200
                and web_json.get("refresh_token") is None
                and bool(csrf_cookie)
                and bool(refresh_cookie),
                "Browser Origin login omits JSON refresh_token and sets auth cookies",
                f"status={web_login.status_code}",
            )

            no_csrf = client.post(
                "/api/v1/auth/refresh",
                headers={"Origin": config.origin},
            )
            passed(
                no_csrf.status_code == 403
                and _error_code(no_csrf) == "CSRF_VALIDATION_FAILED",
                "Cookie refresh without X-CSRF-Token returns 403 CSRF_VALIDATION_FAILED",
                f"status={no_csrf.status_code}, code={_error_code(no_csrf)}",
            )

            with_csrf = client.post(
                "/api/v1/auth/refresh",
                headers={"Origin": config.origin, "X-CSRF-Token": csrf_cookie or ""},
            )
            next_csrf = client.cookies.get("schoolsync_csrf", path="/")
            passed(
                with_csrf.status_code == 200
                and with_csrf.json().get("refresh_token") is None
                and bool(next_csrf),
                "Cookie refresh with valid X-CSRF-Token rotates session cleanly",
                f"status={with_csrf.status_code}",
            )

            web_logout = client.post(
                "/api/v1/auth/logout",
                headers={"Origin": config.origin, "X-CSRF-Token": next_csrf or ""},
            )
            passed(
                web_logout.status_code == 200
                and web_logout.json().get("logged_out") is True,
                "Browser cookie logout clears session cleanly",
                f"status={web_logout.status_code}",
            )

            # 9. Platform SUPER_ADMIN login and /platform/schools metadata endpoint
            client.cookies.clear()
            sa_login = client.post(
                "/api/v1/platform/auth/login",
                json={
                    "email": principals["super_admin_email"],
                    "password": principals["super_admin_password"],
                },
                headers={"Origin": config.origin},
            )
            sa_json = sa_login.json() if sa_login.status_code == 200 else {}
            sa_access = str(sa_json.get("access_token") or "")
            sa_csrf = client.cookies.get("schoolsync_csrf", path="/")
            schools_res = client.get(
                "/api/v1/platform/schools",
                headers={"Authorization": f"Bearer {sa_access}"},
            )
            sa_logout = client.post(
                "/api/v1/auth/logout",
                headers={"Origin": config.origin, "X-CSRF-Token": sa_csrf or ""},
            )
            passed(
                sa_login.status_code == 200
                and sa_json.get("refresh_token") is None
                and schools_res.status_code == 200
                and sa_logout.status_code == 200,
                "Platform SUPER_ADMIN login and /api/v1/platform/schools metadata check",
                f"login={sa_login.status_code}, schools={schools_res.status_code}",
            )

            # 10. PR 2D: Invite parent, accept invite, provision student, reissue, link, consent
            client.cookies.clear()
            admin_login = client.post(
                "/api/v1/auth/login",
                json={
                    "school_code": principals["school_code"],
                    "role": "SCHOOL_ADMIN",
                    "identifier_type": "email",
                    "identifier": principals["admin_email"],
                    "password": principals["admin_password"],
                },
                headers={"X-Client-Platform": "mobile"},
            )
            admin_access = (
                str(admin_login.json().get("access_token") or "")
                if admin_login.status_code == 200
                else ""
            )
            passed(
                admin_login.status_code == 200 and bool(admin_access),
                "SCHOOL_ADMIN login succeeds for onboarding smoke steps",
                f"status={admin_login.status_code}",
            )

            onb_tag = _uid_tag().lower()
            invited_parent_email = f"smk_inv_parent_{onb_tag}@smoke.test"
            inv_res = client.post(
                "/api/v1/school/invites",
                json={
                    "role": "PARENT",
                    "full_name": f"Smoke Parent {onb_tag}",
                    "email": invited_parent_email,
                    "phone": f"+9197{_digits8()}",
                },
                headers={"Authorization": f"Bearer {admin_access}"},
            )
            inv_id = inv_res.json().get("invite_id") if inv_res.status_code == 201 else None
            passed(
                inv_res.status_code == 201 and bool(inv_id),
                "SCHOOL_ADMIN creates PARENT onboarding invite",
                f"status={inv_res.status_code}",
            )

            # Bind a runtime opaque invite token in test DB to verify /accept-invite over HTTP.
            raw_invite_secret = secrets.token_urlsafe(32)
            with session_factory() as db:
                with db.begin():
                    inv_row = db.get(Invite, uuid.UUID(str(inv_id)))
                    if inv_row is None:
                        raise RuntimeError(f"Expected Invite row for invite_id={inv_id}.")
                    inv_row.token_hash = hash_token(raw_invite_secret)

            invited_parent_secret = _ephemeral_password()
            accept_res = client.post(
                "/api/v1/auth/accept-invite",
                json={
                    "token": raw_invite_secret,
                    "full_name": f"Smoke Parent {onb_tag}",
                    "new_password": invited_parent_secret,
                },
            )
            new_parent_id = (
                str(accept_res.json().get("user_id") or "")
                if accept_res.status_code == 200
                else ""
            )
            passed(
                accept_res.status_code == 200
                and accept_res.json().get("accepted") is True
                and bool(new_parent_id),
                "PARENT accepts onboarding invite over /api/v1/auth/accept-invite",
                f"status={accept_res.status_code}",
            )

            parent_login = client.post(
                "/api/v1/auth/login",
                json={
                    "school_code": principals["school_code"],
                    "role": "PARENT",
                    "identifier_type": "email",
                    "identifier": invited_parent_email,
                    "password": invited_parent_secret,
                },
                headers={"X-Client-Platform": "mobile"},
            )
            parent_access = (
                str(parent_login.json().get("access_token") or "")
                if parent_login.status_code == 200
                else ""
            )
            passed(
                parent_login.status_code == 200 and bool(parent_access),
                "Newly onboarded PARENT logs in successfully",
                f"status={parent_login.status_code}",
            )

            # 11. Provision contact-less pending student and reissue activation code
            prov_res = client.post(
                "/api/v1/school/students",
                json={
                    "full_name": f"Smoke Onboarded Student {onb_tag}",
                    "admission_number": f"SMK2-{onb_tag.upper()}",
                    "grade_level": 6,
                },
                headers={"Authorization": f"Bearer {admin_access}"},
            )
            prov_json = prov_res.json() if prov_res.status_code == 201 else {}
            new_student_id = str(prov_json.get("student_id") or "")
            new_card_code = str(prov_json.get("student_card_code") or "")
            first_code = str(prov_json.get("activation_code") or "")
            passed(
                prov_res.status_code == 201
                and prov_json.get("activated") is False
                and bool(new_card_code)
                and bool(first_code),
                "SCHOOL_ADMIN provisions contact-less pending student",
                f"status={prov_res.status_code}",
            )

            reissue_res = client.post(
                f"/api/v1/school/students/{new_student_id}/reissue-activation-code",
                headers={"Authorization": f"Bearer {admin_access}"},
            )
            reissue_json = reissue_res.json() if reissue_res.status_code == 200 else {}
            fresh_code = str(reissue_json.get("activation_code") or "")
            passed(
                reissue_res.status_code == 200
                and reissue_json.get("revoked_previous_codes") == 1
                and bool(fresh_code)
                and fresh_code != first_code,
                "SCHOOL_ADMIN reissues student activation code and revokes old code",
                f"status={reissue_res.status_code}",
            )

            # 12. Verify code-before-consent order & non-burning consent failure
            new_student_secret = _ephemeral_password()
            wrong_code_no_consent = client.post(
                "/api/v1/auth/activate-student",
                json={
                    "student_card_code": new_card_code,
                    "activation_code": "ZZZZ-ZZZZ",
                    "new_password": new_student_secret,
                },
            )
            passed(
                wrong_code_no_consent.status_code == 400
                and _error_code(wrong_code_no_consent) == "INVALID_ACTIVATION_CODE",
                "Wrong activation code hides missing consent status (400 INVALID_ACTIVATION_CODE)",
                f"status={wrong_code_no_consent.status_code}",
            )

            valid_code_no_consent = client.post(
                "/api/v1/auth/activate-student",
                json={
                    "student_card_code": new_card_code,
                    "activation_code": fresh_code,
                    "new_password": new_student_secret,
                },
            )
            passed(
                valid_code_no_consent.status_code == 403
                and _error_code(valid_code_no_consent) == "CONSENT_REQUIRED",
                "Valid code fails with 403 CONSENT_REQUIRED before parent grant",
                f"status={valid_code_no_consent.status_code}",
            )

            # 13. Link parent, grant DATA_PROCESSING consent, activate with same code, and login
            link_res = client.post(
                f"/api/v1/school/students/{new_student_id}/parents",
                json={"parent_id": new_parent_id, "relationship_type": "MOTHER"},
                headers={"Authorization": f"Bearer {admin_access}"},
            )
            children_res = client.get(
                "/api/v1/parent/children",
                headers={"Authorization": f"Bearer {parent_access}"},
            )
            consent_res = client.post(
                f"/api/v1/parent/children/{new_student_id}/consents",
                json={
                    "consent_type": "DATA_PROCESSING",
                    "status": "GRANTED",
                    "consent_version": "v1.0",
                },
                headers={"Authorization": f"Bearer {parent_access}"},
            )
            passed(
                link_res.status_code == 201
                and children_res.status_code == 200
                and consent_res.status_code == 201
                and consent_res.json()["summary"]["data_processing_granted"] is True,
                "Parent-student link and parent DATA_PROCESSING consent grant succeed",
                f"link={link_res.status_code}, consent={consent_res.status_code}",
            )

            activate_ok = client.post(
                "/api/v1/auth/activate-student",
                json={
                    "student_card_code": new_card_code,
                    "activation_code": fresh_code,
                    "new_password": new_student_secret,
                },
            )
            new_student_login = client.post(
                "/api/v1/auth/login",
                json={
                    "student_card_code": new_card_code,
                    "password": new_student_secret,
                },
                headers={"X-Client-Platform": "mobile"},
            )
            new_student_access = (
                str(new_student_login.json().get("access_token") or "")
                if new_student_login.status_code == 200
                else ""
            )
            passed(
                activate_ok.status_code == 200
                and activate_ok.json().get("activated") is True
                and new_student_login.status_code == 200
                and bool(new_student_access),
                "Student activates with preserved code after consent and logs in",
                f"activate={activate_ok.status_code}, login={new_student_login.status_code}",
            )

            # 14. Parent revocation suspends student immediately and blocks admin offline override
            revoke_res = client.post(
                f"/api/v1/parent/children/{new_student_id}/consents",
                json={
                    "consent_type": "DATA_PROCESSING",
                    "status": "REVOKED",
                    "consent_version": "v1.0",
                },
                headers={"Authorization": f"Bearer {parent_access}"},
            )
            offline_override = client.post(
                f"/api/v1/school/students/{new_student_id}/consents",
                json={
                    "parent_id": new_parent_id,
                    "consent_type": "DATA_PROCESSING",
                    "status": "GRANTED",
                    "consent_version": "v1.0",
                    "notes": "Signed paper slip #SMK-101",
                },
                headers={"Authorization": f"Bearer {admin_access}"},
            )
            revoked_me = client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {new_student_access}"},
            )
            revoked_login = client.post(
                "/api/v1/auth/login",
                json={
                    "student_card_code": new_card_code,
                    "password": new_student_secret,
                },
                headers={"X-Client-Platform": "mobile"},
            )
            passed(
                revoke_res.status_code == 201
                and offline_override.status_code == 403
                and _error_code(offline_override) == "PARENT_REVOCATION_OVERRIDE_FORBIDDEN"
                and revoked_me.status_code in {401, 403}
                and revoked_login.status_code == 403
                and _error_code(revoked_login) == "CONSENT_REQUIRED",
                "Personal parent revocation suspends student and blocks offline admin override",
                f"override={offline_override.status_code}, login={revoked_login.status_code}",
            )

            # 15. PR 2E: Parent re-grants consent, issues reset, student redeems and logs in
            blocked_reset = client.post(
                f"/api/v1/parent/children/{new_student_id}/reset-password",
                headers={"Authorization": f"Bearer {parent_access}"},
            )
            regrant_res = client.post(
                f"/api/v1/parent/children/{new_student_id}/consents",
                json={
                    "consent_type": "DATA_PROCESSING",
                    "status": "GRANTED",
                    "consent_version": "v1.0",
                },
                headers={"Authorization": f"Bearer {parent_access}"},
            )
            parent_issue = client.post(
                f"/api/v1/parent/children/{new_student_id}/reset-password",
                headers={"Authorization": f"Bearer {parent_access}"},
            )
            parent_reset_code = (
                str(parent_issue.json().get("reset_code") or "")
                if parent_issue.status_code == 200
                else ""
            )
            student_reset_secret = _ephemeral_password()
            redeem_res = client.post(
                "/api/v1/auth/redeem-assisted-reset",
                json={
                    "student_card_code": new_card_code,
                    "reset_code": parent_reset_code,
                    "new_password": student_reset_secret,
                },
            )
            reset_login = client.post(
                "/api/v1/auth/login",
                json={
                    "student_card_code": new_card_code,
                    "password": student_reset_secret,
                },
                headers={"X-Client-Platform": "mobile"},
            )
            passed(
                blocked_reset.status_code == 403
                and regrant_res.status_code == 201
                and parent_issue.status_code == 200
                and bool(parent_reset_code)
                and redeem_res.status_code == 200
                and redeem_res.json().get("reset") is True
                and reset_login.status_code == 200,
                "Parent assisted student reset, redemption, and login succeed under consent guard",
                f"issue={parent_issue.status_code}, redeem={redeem_res.status_code}",
            )

            # 16. PR 2E: /auth/forgot-password returns uniform 200 for unknown and active users
            forgot_missing = client.post(
                "/api/v1/auth/forgot-password",
                json={
                    "school_code": principals["school_code"],
                    "role": "TEACHER",
                    "email": f"missing_{onb_tag}@smoke.test",
                },
            )
            forgot_active = client.post(
                "/api/v1/auth/forgot-password",
                json={
                    "school_code": principals["school_code"],
                    "role": "TEACHER",
                    "email": principals["teacher_email"],
                },
            )
            passed(
                forgot_missing.status_code == 200
                and forgot_active.status_code == 200
                and forgot_missing.json() == forgot_active.json(),
                "POST /api/v1/auth/forgot-password returns identical payload for missing vs active",
                f"missing={forgot_missing.status_code}, active={forgot_active.status_code}",
            )

            # 17. PR 2E: School audit logs scoped to school; Platform audit logs exclude PII
            school_audit = client.get(
                "/api/v1/school/audit-logs?limit=20&offset=0",
                headers={"Authorization": f"Bearer {admin_access}"},
            )
            sa_audit_login = client.post(
                "/api/v1/platform/auth/login",
                json={
                    "email": principals["super_admin_email"],
                    "password": principals["super_admin_password"],
                },
                headers={"X-Client-Platform": "mobile"},
            )
            sa_audit_token = (
                str(sa_audit_login.json().get("access_token") or "")
                if sa_audit_login.status_code == 200
                else ""
            )
            platform_audit = client.get(
                "/api/v1/platform/audit-logs?limit=20&offset=0",
                headers={"Authorization": f"Bearer {sa_audit_token}"},
            )
            passed(
                school_audit.status_code == 200
                and school_audit.json().get("total", 0) >= 1
                and platform_audit.status_code == 200
                and platform_audit.json().get("total", 0) >= 1
                and invited_parent_email not in platform_audit.text
                and new_card_code not in platform_audit.text
                and '"actor_user_id"' not in platform_audit.text,
                "School and non-PII platform audit log endpoints enforce tenant and privacy bounds",
                f"school={school_audit.status_code}, platform={platform_audit.status_code}",
            )

            # 18. PR 3B: Academic setup, timezone, enrol/transfer/withdraw, and PII-free roster
            tz_res = client.patch(
                "/api/v1/school/settings/timezone",
                json={"timezone": "Asia/Kolkata"},
                headers={"Authorization": f"Bearer {admin_access}"},
            )
            today_kolkata = datetime.now(ZoneInfo("Asia/Kolkata")).date()
            ay_start = min(date(2026, 4, 1), today_kolkata - timedelta(days=30))
            ay_end = max(date(2027, 3, 31), today_kolkata + timedelta(days=30))
            ay_res = client.post(
                "/api/v1/school/academic-years",
                json={
                    "name": f"2026-2027-{onb_tag}",
                    "start_date": ay_start.isoformat(),
                    "end_date": ay_end.isoformat(),
                    "is_current": False,
                },
                headers={"Authorization": f"Bearer {admin_access}"},
            )
            ay_id = str(ay_res.json().get("id") or "") if ay_res.status_code == 201 else ""
            ay_cur = client.post(
                f"/api/v1/school/academic-years/{ay_id}/set-current",
                headers={"Authorization": f"Bearer {admin_access}"},
            )
            cls_res = client.post(
                "/api/v1/school/classes",
                json={"name": f"Grade 7 {onb_tag}", "grade_level": 7},
                headers={"Authorization": f"Bearer {admin_access}"},
            )
            cls_id = str(cls_res.json().get("id") or "") if cls_res.status_code == 201 else ""
            sec_a_res = client.post(
                "/api/v1/school/sections",
                json={"academic_year_id": ay_id, "class_id": cls_id, "name": "A"},
                headers={"Authorization": f"Bearer {admin_access}"},
            )
            sec_b_res = client.post(
                "/api/v1/school/sections",
                json={"academic_year_id": ay_id, "class_id": cls_id, "name": "B"},
                headers={"Authorization": f"Bearer {admin_access}"},
            )
            sec_a_id = (
                str(sec_a_res.json().get("id") or "") if sec_a_res.status_code == 201 else ""
            )
            sec_b_id = (
                str(sec_b_res.json().get("id") or "") if sec_b_res.status_code == 201 else ""
            )
            assign_res = client.post(
                f"/api/v1/school/sections/{sec_a_id}/teachers",
                json={"teacher_id": principals["teacher_id"], "assignment_role": "CLASS_TEACHER"},
                headers={"Authorization": f"Bearer {admin_access}"},
            )
            enrol_res = client.post(
                f"/api/v1/school/sections/{sec_a_id}/enrolments",
                json={
                    "student_id": new_student_id,
                    "start_date": "2026-04-01",
                    "roll_number": 1,
                },
                headers={"Authorization": f"Bearer {admin_access}"},
            )
            enr_id = str(enrol_res.json().get("id") or "") if enrol_res.status_code == 201 else ""
            same_day_transfer = client.post(
                f"/api/v1/school/enrolments/{enr_id}/transfer",
                json={"target_section_id": sec_b_id, "effective_date": "2026-04-01"},
                headers={"Authorization": f"Bearer {admin_access}"},
            )
            passed(
                tz_res.status_code == 200
                and ay_res.status_code == 201
                and ay_cur.status_code == 200
                and cls_res.status_code == 201
                and sec_a_res.status_code == 201
                and sec_b_res.status_code == 201
                and assign_res.status_code == 201
                and enrol_res.status_code == 201
                and same_day_transfer.status_code == 400
                and _error_code(same_day_transfer) == "INVALID_EFFECTIVE_DATE",
                "PR 3B academic setup, teacher assign, enrolment, and same-day transfer guard",
                f"ay={ay_cur.status_code}, enrol={enrol_res.status_code}",
            )

            smoke_teacher_login = client.post(
                "/api/v1/auth/login",
                json={
                    "school_code": principals["school_code"],
                    "role": "TEACHER",
                    "identifier_type": "email",
                    "identifier": principals["teacher_email"],
                    "password": principals["teacher_password"],
                },
                headers={"X-Client-Platform": "mobile"},
            )
            smoke_teacher_hdr = {
                "Authorization": f"Bearer {smoke_teacher_login.json().get('access_token', '')}"
            }
            teacher_secs = client.get(
                "/api/v1/teacher/sections?limit=20&offset=0",
                headers=smoke_teacher_hdr,
            )
            unassigned_b = client.get(
                f"/api/v1/teacher/sections/{sec_b_id}/roster?attendance_date=2026-04-05",
                headers=smoke_teacher_hdr,
            )
            roster_apr5 = client.get(
                f"/api/v1/teacher/sections/{sec_a_id}/roster?attendance_date=2026-04-05",
                headers=smoke_teacher_hdr,
            )
            transfer_ok = client.post(
                f"/api/v1/school/enrolments/{enr_id}/transfer",
                json={
                    "target_section_id": sec_b_id,
                    "effective_date": "2026-04-10",
                    "roll_number": 4,
                },
                headers={"Authorization": f"Bearer {admin_access}"},
            )
            new_enr_id = (
                str(transfer_ok.json().get("new_enrolment", {}).get("id") or "")
                if transfer_ok.status_code == 200
                else ""
            )
            roster_apr10_old = client.get(
                f"/api/v1/teacher/sections/{sec_a_id}/roster?attendance_date=2026-04-10",
                headers=smoke_teacher_hdr,
            )
            withdraw_ok = client.post(
                f"/api/v1/school/enrolments/{new_enr_id}/withdraw",
                json={"effective_date": "2026-04-15"},
                headers={"Authorization": f"Bearer {admin_access}"},
            )
            passed(
                smoke_teacher_login.status_code == 200
                and teacher_secs.status_code == 200
                and teacher_secs.json().get("total") == 1
                and unassigned_b.status_code == 403
                and roster_apr5.status_code == 200
                and roster_apr5.json().get("total") == 1
                and '"email"' not in roster_apr5.text
                and '"phone"' not in roster_apr5.text
                and transfer_ok.status_code == 200
                and roster_apr10_old.status_code == 200
                and roster_apr10_old.json().get("total") == 0
                and withdraw_ok.status_code == 200
                and withdraw_ok.json().get("status") == "WITHDRAWN",
                "PR 3B teacher roster PII isolation, date-effective transfer, and withdrawal",
                f"transfer={transfer_ok.status_code}, withdraw={withdraw_ok.status_code}",
            )

            # 19. PR 3C: Attendance read (NOT_MARKED), card scan consent, roster retry, lock, report
            reenrol_res = client.post(
                f"/api/v1/school/sections/{sec_a_id}/enrolments",
                json={
                    "student_id": new_student_id,
                    "start_date": "2026-04-15",
                    "roll_number": 2,
                },
                headers={"Authorization": f"Bearer {admin_access}"},
            )
            today_iso = today_kolkata.isoformat()
            att_initial = client.get(
                f"/api/v1/teacher/sections/{sec_a_id}/attendance?attendance_date={today_iso}",
                headers=smoke_teacher_hdr,
            )
            scan_blocked = client.post(
                f"/api/v1/teacher/sections/{sec_a_id}/attendance/card-scan",
                json={"student_card_code": new_card_code, "attendance_date": today_iso},
                headers=smoke_teacher_hdr,
            )
            card_consent_grant = client.post(
                f"/api/v1/parent/children/{new_student_id}/consents",
                json={
                    "consent_type": "ATTENDANCE_CARD",
                    "status": "GRANTED",
                    "consent_version": "v1.0",
                },
                headers={"Authorization": f"Bearer {parent_access}"},
            )
            scan_ok = client.post(
                f"/api/v1/teacher/sections/{sec_a_id}/attendance/card-scan",
                json={"student_card_code": new_card_code, "attendance_date": today_iso},
                headers=smoke_teacher_hdr,
            )
            scan_rec_id = str(scan_ok.json().get("id") or "") if scan_ok.status_code == 200 else ""
            scan_sess_id = (
                str(scan_ok.json().get("session_id") or "") if scan_ok.status_code == 200 else ""
            )

            smoke_req_id = str(uuid.uuid4())
            roster_submit = client.post(
                f"/api/v1/teacher/sections/{sec_a_id}/attendance/roster",
                json={
                    "attendance_date": today_iso,
                    "submit": True,
                    "client_request_id": smoke_req_id,
                    "entries": [{"student_id": new_student_id, "status": "PRESENT"}],
                },
                headers=smoke_teacher_hdr,
            )
            roster_retry = client.post(
                f"/api/v1/teacher/sections/{sec_a_id}/attendance/roster",
                json={
                    "attendance_date": today_iso,
                    "submit": True,
                    "client_request_id": smoke_req_id,
                    "entries": [{"student_id": new_student_id, "status": "PRESENT"}],
                },
                headers=smoke_teacher_hdr,
            )
            roster_req_conflict = client.post(
                f"/api/v1/teacher/sections/{sec_a_id}/attendance/roster",
                json={
                    "attendance_date": today_iso,
                    "submit": True,
                    "client_request_id": smoke_req_id,
                    "entries": [{"student_id": new_student_id, "status": "ABSENT"}],
                },
                headers=smoke_teacher_hdr,
            )
            passed(
                reenrol_res.status_code == 201
                and att_initial.status_code == 200
                and att_initial.json()["summary"]["not_marked_count"] == 1
                and att_initial.json()["entries"][0]["marking_status"] == "NOT_MARKED"
                and scan_blocked.status_code == 403
                and _error_code(scan_blocked) == "CONSENT_REQUIRED"
                and card_consent_grant.status_code == 201
                and scan_ok.status_code == 200
                and scan_ok.json().get("capture_mode") == "CARD_SCAN"
                and roster_submit.status_code == 200
                and roster_submit.json()["session_status"] == "SUBMITTED"
                and roster_submit.json()["entries"][0]["capture_mode"] == "CARD_SCAN"
                and roster_retry.status_code == 200
                and roster_req_conflict.status_code == 409
                and _error_code(roster_req_conflict) == "IDEMPOTENCY_CONFLICT",
                "PR 3C NOT_MARKED read, card scan consent gate, card coexistence, and idempotency",
                f"scan={scan_ok.status_code}, roster={roster_submit.status_code}",
            )

            lock_ok = client.post(
                f"/api/v1/school/attendance/sessions/{scan_sess_id}/lock",
                headers={"Authorization": f"Bearer {admin_access}"},
            )
            teacher_locked_edit = client.patch(
                f"/api/v1/teacher/attendance/records/{scan_rec_id}",
                json={"status": "LATE", "correction_reason": "Locked edit test"},
                headers=smoke_teacher_hdr,
            )
            admin_override = client.patch(
                f"/api/v1/school/attendance/records/{scan_rec_id}",
                json={
                    "status": "LATE",
                    "correction_reason": "Verified late arrival",
                    "expected_version": 1,
                },
                headers={"Authorization": f"Bearer {admin_access}"},
            )
            daily_report = client.get(
                f"/api/v1/school/attendance/reports/daily?attendance_date={today_iso}",
                headers={"Authorization": f"Bearer {admin_access}"},
            )
            unlock_ok = client.post(
                f"/api/v1/school/attendance/sessions/{scan_sess_id}/unlock",
                headers={"Authorization": f"Bearer {admin_access}"},
            )
            passed(
                lock_ok.status_code == 200
                and lock_ok.json()["status"] == "LOCKED"
                and teacher_locked_edit.status_code == 403
                and _error_code(teacher_locked_edit) == "ATTENDANCE_LOCKED"
                and admin_override.status_code == 200
                and admin_override.json()["version"] == 2
                and daily_report.status_code == 200
                and daily_report.json()["totals"]["late_count"] >= 1
                and unlock_ok.status_code == 200
                and unlock_ok.json()["status"] == "SUBMITTED",
                "PR 3C session lock/unlock, audited admin correction, and daily attendance report",
                f"lock={lock_ok.status_code}, override={admin_override.status_code}",
            )

            # 20. PR 3D: Parent child view (including under revoked consent), student self view,
            # date bounds, and field redaction
            stu_view_login = client.post(
                "/api/v1/auth/login",
                json={
                    "student_card_code": new_card_code,
                    "password": student_reset_secret,
                },
                headers={"X-Client-Platform": "mobile"},
            )
            stu_view_token = (
                str(stu_view_login.json().get("access_token") or "")
                if stu_view_login.status_code == 200
                else ""
            )
            stu_view_hdr = {"Authorization": f"Bearer {stu_view_token}"}
            stu_att = client.get(
                f"/api/v1/student/attendance?from_date={today_iso}&to_date={today_iso}",
                headers=stu_view_hdr,
            )
            parent_att = client.get(
                f"/api/v1/parent/children/{new_student_id}/attendance"
                f"?from_date={today_iso}&to_date={today_iso}",
                headers={"Authorization": f"Bearer {parent_access}"},
            )
            tomorrow_iso = (today_kolkata + timedelta(days=1)).isoformat()
            bad_future = client.get(
                f"/api/v1/parent/children/{new_student_id}/attendance?to_date={tomorrow_iso}",
                headers={"Authorization": f"Bearer {parent_access}"},
            )
            rev_for_3d = client.post(
                f"/api/v1/parent/children/{new_student_id}/consents",
                json={
                    "consent_type": "DATA_PROCESSING",
                    "status": "REVOKED",
                    "consent_version": "v1.0",
                },
                headers={"Authorization": f"Bearer {parent_access}"},
            )
            parent_att_revoked = client.get(
                f"/api/v1/parent/children/{new_student_id}/attendance"
                f"?from_date={today_iso}&to_date={today_iso}",
                headers={"Authorization": f"Bearer {parent_access}"},
            )
            stu_att_revoked = client.get(
                f"/api/v1/student/attendance?from_date={today_iso}&to_date={today_iso}",
                headers=stu_view_hdr,
            )
            passed(
                stu_view_login.status_code == 200
                and stu_att.status_code == 200
                and stu_att.json()["summary"]["late_count"] == 1
                and stu_att.json()["items"][0]["was_corrected"] is True
                and '"correction_reason"' not in stu_att.text
                and '"marked_by_id"' not in stu_att.text
                and '"remarks"' not in stu_att.text
                and parent_att.status_code == 200
                and parent_att.json()["items"][0]["was_corrected"] is True
                and '"correction_reason"' not in parent_att.text
                and bad_future.status_code == 400
                and _error_code(bad_future) == "FUTURE_ATTENDANCE_FORBIDDEN"
                and rev_for_3d.status_code == 201
                and parent_att_revoked.status_code == 200
                and parent_att_revoked.json()["consent_summary"]["data_processing_granted"]
                is False
                and stu_att_revoked.status_code in (401, 403),
                "PR 3D parent/student views, field redaction, bounds, and revoked consent rule",
                (
                    f"parent={parent_att_revoked.status_code}, "
                    f"stu_revoked={stu_att_revoked.status_code}"
                ),
            )

            # 21. Directory APIs: lists, search, invite filter, audited profile edits
            admin_hdr = {"Authorization": f"Bearer {admin_access}"}
            dir_teachers = client.get(
                "/api/v1/school/teachers?limit=20&offset=0",
                headers=admin_hdr,
            )
            dir_students = client.get(
                f"/api/v1/school/students?q={new_card_code}",
                headers=admin_hdr,
            )
            dir_parents = client.get(
                f"/api/v1/school/parents?q={invited_parent_email}",
                headers=admin_hdr,
            )
            dir_invites = client.get(
                "/api/v1/school/invites?status=ACCEPTED&role=PARENT",
                headers=admin_hdr,
            )
            upd_stu_dir = client.patch(
                f"/api/v1/school/students/{new_student_id}",
                json={"grade_level": 7},
                headers=admin_hdr,
            )
            upd_par_dir = client.patch(
                f"/api/v1/school/parents/{new_parent_id}",
                json={"phone": f"+9199{_digits8()}"},
                headers=admin_hdr,
            )
            upd_tch_dir = client.patch(
                f"/api/v1/school/teachers/{principals['teacher_id']}",
                json={"full_name": f"Smoke Teacher Updated {onb_tag}"},
                headers=admin_hdr,
            )
            dir_audit = client.get(
                f"/api/v1/school/audit-logs?entity_id={new_student_id}"
                "&action=STUDENT_PROFILE_UPDATED",
                headers=admin_hdr,
            )
            passed(
                dir_teachers.status_code == 200
                and dir_teachers.json().get("total", 0) >= 1
                and dir_students.status_code == 200
                and dir_students.json().get("total") == 1
                and dir_parents.status_code == 200
                and dir_parents.json().get("total") == 1
                and dir_invites.status_code == 200
                and dir_invites.json().get("total", 0) >= 1
                and '"token_hash"' not in dir_invites.text
                and upd_stu_dir.status_code == 200
                and upd_stu_dir.json().get("grade_level") == 7
                and upd_par_dir.status_code == 200
                and upd_tch_dir.status_code == 200
                and dir_audit.status_code == 200
                and dir_audit.json().get("total", 0) >= 1,
                "Directory lists, invite status filters, audited profile edits",
                f"stu={upd_stu_dir.status_code}, par={upd_par_dir.status_code}",
            )

        print(f"SMOKE TEST: PASS ({steps_passed}/{steps_passed} checks)")
        return 0
    except SmokeTestError as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        print("SMOKE TEST: FAIL", file=sys.stderr)
        return 1
    finally:
        engine.dispose()


def main(argv: list[str] | None = None) -> int:
    """Parse CLI options, enforce safety guards, and execute the smoke suite."""
    parser = argparse.ArgumentParser(description="Run local auth smoke tests against running API")
    parser.add_argument(
        "--base-url",
        default=os.environ.get("SMOKE_API_BASE_URL", "http://127.0.0.1:4000"),
        help="Local loopback API base URL (default: http://127.0.0.1:4000).",
    )
    args = parser.parse_args(argv)

    env_file = API_DIR / ".env"
    loaded_settings = Settings(_env_file=env_file if env_file.exists() else None)
    config = validate_smoke_config(loaded_settings, base_url=args.base_url)
    return run_smoke_suite(config)


if __name__ == "__main__":
    raise SystemExit(main())
