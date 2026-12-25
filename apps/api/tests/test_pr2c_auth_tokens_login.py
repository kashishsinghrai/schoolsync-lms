"""PR 2C authentication, dual-client transport, CSRF, refresh rotation, and security tests.

All database tests execute against real PostgreSQL (schoolsync_test) connected as
the non-owner runtime role schoolsync_app.
"""

from __future__ import annotations

import secrets
import statistics
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.security import decode_access_token, hash_password, hash_token
from app.main import create_app
from app.models import (
    AuditLog,
    AuthRateLimit,
    ClientPlatform,
    ConsentCaptureChannel,
    ConsentStatus,
    ConsentType,
    LinkStatus,
    ParentConsent,
    ParentStudent,
    RateLimitScope,
    RefreshToken,
    RelationshipType,
    School,
    SchoolStatus,
    StudentProfile,
    User,
    UserRole,
)
from app.services.bootstrap import bootstrap_super_admin
from app.services.email import InMemoryTestEmailAdapter


def _uid_tag() -> str:
    return uuid.uuid4().hex[:8].upper()


def _digits8() -> str:
    return str(uuid.uuid4().int % 100_000_000).zfill(8)


def _ensure_super_admin(session_factory: sessionmaker[Session]) -> tuple[User, str]:
    pw = "SuperStrongPassword!123"
    with session_factory() as db:
        existing = db.execute(
            select(User).where(User.role == UserRole.SUPER_ADMIN).limit(1)
        ).scalar_one_or_none()
        if existing is not None:
            existing.password_hash = hash_password(pw)
            existing.is_active = True
            existing.activated_at = existing.activated_at or datetime.now(UTC)
            db.commit()
            db.refresh(existing)
            return existing, pw
        created = bootstrap_super_admin(
            db,
            email=f"sa_{_uid_tag().lower()}@schoolsync.test",
            full_name="Platform Super Admin",
            password=pw,
        )
        return created, pw


def _create_school_with_users(
    session_factory: sessionmaker[Session],
    *,
    status: SchoolStatus = SchoolStatus.APPROVED,
    school_code: str | None = None,
) -> dict[str, object]:
    """Seed a school with TEACHER, PARENT, STUDENT (+ StudentProfile), and SCHOOL_ADMIN."""
    tag = _uid_tag().lower()
    code = school_code or f"SCH_{_uid_tag()}"
    now = datetime.now(UTC)
    password = f"ValidTest!{secrets.token_hex(6)}"
    pw_hash = hash_password(password)

    with session_factory() as db:
        with db.begin():
            school = School(
                name=f"School {code}",
                code=code,
                city="Jaipur",
                state="Rajasthan",
                status=status,
            )
            db.add(school)
            db.flush()

            admin = User(
                school_id=school.id,
                role=UserRole.SCHOOL_ADMIN,
                full_name=f"Admin {tag}",
                email=f"admin_{tag}@school.test",
                phone=f"+9191{_digits8()}",
                password_hash=pw_hash,
                email_verified_at=now,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            teacher = User(
                school_id=school.id,
                role=UserRole.TEACHER,
                full_name=f"Teacher {tag}",
                email=f"shared_{tag}@school.test",
                phone=f"+9192{_digits8()}",
                password_hash=pw_hash,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            # Same email as TEACHER in the same school to verify multi-role login separation.
            parent_pw = "ParentOnlyPass!123"
            parent = User(
                school_id=school.id,
                role=UserRole.PARENT,
                full_name=f"Parent {tag}",
                email=f"shared_{tag}@school.test",
                phone=f"+9193{_digits8()}",
                password_hash=hash_password(parent_pw),
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            student_adm = f"ADM-{tag}"
            student = User(
                school_id=school.id,
                role=UserRole.STUDENT,
                full_name=f"Student {tag}",
                username=student_adm,
                password_hash=pw_hash,
                activated_at=now,
                is_active=True,
                token_version=1,
            )
            db.add_all([admin, teacher, parent, student])
            db.flush()

            card_code = f"{code}-{_uid_tag()}"
            profile = StudentProfile(
                school_id=school.id,
                user_id=student.id,
                admission_number=student_adm,
                student_card_code=card_code,
                grade_level=8,
            )
            db.add(profile)
            db.add(
                ParentStudent(
                    school_id=school.id,
                    parent_id=parent.id,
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
                    parent_id=parent.id,
                    student_id=student.id,
                    consent_type=ConsentType.DATA_PROCESSING,
                    consent_version="v1.0",
                    status=ConsentStatus.GRANTED,
                    captured_via=ConsentCaptureChannel.MOBILE_APP,
                    recorded_by_id=parent.id,
                )
            )

        return {
            "school": school,
            "code": code,
            "password": password,
            "parent_password": parent_pw,
            "admin": admin,
            "teacher": teacher,
            "parent": parent,
            "student": student,
            "admission_number": student_adm,
            "card_code": card_code,
        }


def test_staff_parent_student_and_platform_login_flows(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Verify role-scoped email/phone login, student admission/card login, and /me."""
    client, _, settings, session_factory = pg_api_bundle
    bundle = _create_school_with_users(session_factory)
    teacher: User = bundle["teacher"]  # type: ignore[assignment]
    parent: User = bundle["parent"]  # type: ignore[assignment]
    student: User = bundle["student"]  # type: ignore[assignment]
    code: str = bundle["code"]  # type: ignore[assignment]
    pw: str = bundle["password"]  # type: ignore[assignment]
    parent_pw: str = bundle["parent_password"]  # type: ignore[assignment]

    # 1. TEACHER email login (no Origin -> cookie transport, never JSON refresh_token).
    t_res = client.post(
        "/api/v1/auth/login",
        json={
            "school_code": code.lower(),
            "role": "TEACHER",
            "identifier_type": "email",
            "identifier": teacher.email,
            "password": pw,
        },
    )
    assert t_res.status_code == 200, t_res.text
    t_body = t_res.json()
    assert "refresh_token" not in t_body
    assert t_res.cookies.get("schoolsync_refresh") is not None
    assert t_res.cookies.get("schoolsync_csrf") is not None
    assert t_body["user"]["id"] == str(teacher.id)
    assert t_body["user"]["role"] == "TEACHER"
    assert t_body["school"]["code"] == code

    # Same email with PARENT password and role="TEACHER" must fail (role isolated).
    mismatch_res = client.post(
        "/api/v1/auth/login",
        json={
            "school_code": code,
            "role": "TEACHER",
            "identifier_type": "email",
            "identifier": teacher.email,
            "password": parent_pw,
        },
    )
    assert mismatch_res.status_code == 401
    assert mismatch_res.json()["error"]["code"] == "INVALID_CREDENTIALS"

    # PARENT logs in with same shared email using role="PARENT" + phone too.
    p_res = client.post(
        "/api/v1/auth/login",
        json={
            "school_code": code,
            "role": "PARENT",
            "identifier_type": "phone",
            "identifier": parent.phone,
            "password": parent_pw,
        },
        headers={"X-Client-Platform": "mobile"},
    )
    assert p_res.status_code == 200
    assert p_res.json()["user"]["id"] == str(parent.id)
    assert p_res.json()["refresh_token"] is not None

    # 2. STUDENT login via admission_number OR globally unique student_card_code.
    adm_res = client.post(
        "/api/v1/auth/login",
        json={
            "school_code": code,
            "admission_number": bundle["admission_number"],
            "password": pw,
        },
    )
    assert adm_res.status_code == 200
    assert adm_res.json()["user"]["id"] == str(student.id)

    card_res = client.post(
        "/api/v1/auth/login",
        json={"student_card_code": bundle["card_code"], "password": pw},
    )
    assert card_res.status_code == 200
    student_access = card_res.json()["access_token"]

    # Card code without password rejected (422).
    no_pw_card = client.post(
        "/api/v1/auth/login",
        json={"student_card_code": bundle["card_code"]},
    )
    assert no_pw_card.status_code == 422

    # Role="STUDENT" or "SUPER_ADMIN" rejected on staff/parent email/phone login.
    bad_role = client.post(
        "/api/v1/auth/login",
        json={
            "school_code": code,
            "role": "SUPER_ADMIN",
            "identifier_type": "email",
            "identifier": teacher.email,
            "password": pw,
        },
    )
    assert bad_role.status_code == 422

    # 3. GET /api/v1/auth/me returns student_profile for self student.
    me_res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {student_access}"},
    )
    assert me_res.status_code == 200
    me_body = me_res.json()
    assert me_body["user"]["id"] == str(student.id)
    assert me_body["student_profile"]["student_card_code"] == bundle["card_code"]

    # Claims verification on returned access token.
    claims = decode_access_token(student_access, settings)
    assert claims.school_id == bundle["school"].id  # type: ignore[attr-defined]
    assert claims.role == UserRole.STUDENT


def test_unapproved_rejected_and_suspended_schools_block_login(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Valid credentials in PENDING_APPROVAL, REJECTED, or SUSPENDED schools get 403."""
    client, _, _, session_factory = pg_api_bundle
    for status_val, expected_code in (
        (SchoolStatus.PENDING_APPROVAL, "SCHOOL_PENDING_APPROVAL"),
        (SchoolStatus.REJECTED, "SCHOOL_REJECTED"),
        (SchoolStatus.SUSPENDED, "SCHOOL_SUSPENDED"),
    ):
        bundle = _create_school_with_users(session_factory, status=status_val)
        admin: User = bundle["admin"]  # type: ignore[assignment]
        res = client.post(
            "/api/v1/auth/login",
            json={
                "school_code": bundle["code"],
                "role": "SCHOOL_ADMIN",
                "identifier_type": "email",
                "identifier": admin.email,
                "password": bundle["password"],
            },
        )
        assert res.status_code == 403
        assert res.json()["error"]["code"] == expected_code

        # Wrong password still gives 401 INVALID_CREDENTIALS (no status leak to unauth caller).
        wrong_res = client.post(
            "/api/v1/auth/login",
            json={
                "school_code": bundle["code"],
                "role": "SCHOOL_ADMIN",
                "identifier_type": "email",
                "identifier": admin.email,
                "password": "WrongPassword!999",
            },
        )
        assert wrong_res.status_code == 401
        assert wrong_res.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_browser_origin_and_csrf_guards(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Browser Origin never gets refresh_token in JSON; cookie routes require Origin + CSRF."""
    client, _, _, session_factory = pg_api_bundle
    bundle = _create_school_with_users(session_factory)
    admin: User = bundle["admin"]  # type: ignore[assignment]

    # Disallowed Origin -> 403 CORS_ORIGIN_NOT_ALLOWED.
    evil_res = client.post(
        "/api/v1/auth/login",
        json={
            "school_code": bundle["code"],
            "role": "SCHOOL_ADMIN",
            "identifier_type": "email",
            "identifier": admin.email,
            "password": bundle["password"],
        },
        headers={"Origin": "https://evil.example.com"},
    )
    assert evil_res.status_code == 403
    assert evil_res.json()["error"]["code"] == "CORS_ORIGIN_NOT_ALLOWED"

    # Allowed Origin + X-Client-Platform: mobile -> 400 INVALID_CLIENT_PLATFORM.
    conflicting_res = client.post(
        "/api/v1/auth/login",
        json={
            "school_code": bundle["code"],
            "role": "SCHOOL_ADMIN",
            "identifier_type": "email",
            "identifier": admin.email,
            "password": bundle["password"],
        },
        headers={
            "Origin": "http://localhost:5173",
            "X-Client-Platform": "mobile",
        },
    )
    assert conflicting_res.status_code == 400
    assert conflicting_res.json()["error"]["code"] == "INVALID_CLIENT_PLATFORM"

    # Valid browser login -> HttpOnly refresh cookie + JS CSRF cookie, no refresh_token JSON.
    client.cookies.clear()
    login_res = client.post(
        "/api/v1/auth/login",
        json={
            "school_code": bundle["code"],
            "role": "SCHOOL_ADMIN",
            "identifier_type": "email",
            "identifier": admin.email,
            "password": bundle["password"],
        },
        headers={"Origin": "http://localhost:5173"},
    )
    assert login_res.status_code == 200
    assert "refresh_token" not in login_res.json()
    csrf_cookie = client.cookies.get("schoolsync_csrf")
    refresh_cookie = client.cookies.get("schoolsync_refresh")
    assert csrf_cookie is not None
    assert refresh_cookie is not None
    set_cookie_hdr = "\n".join(login_res.headers.get_list("set-cookie"))
    assert "HttpOnly" in set_cookie_hdr
    assert "Path=/api/v1/auth" in set_cookie_hdr

    # Cookie refresh without X-CSRF-Token -> 403 CSRF_VALIDATION_FAILED.
    no_csrf = client.post(
        "/api/v1/auth/refresh",
        headers={"Origin": "http://localhost:5173"},
    )
    assert no_csrf.status_code == 403
    assert no_csrf.json()["error"]["code"] == "CSRF_VALIDATION_FAILED"

    # Cookie refresh with wrong X-CSRF-Token -> 403 CSRF_VALIDATION_FAILED.
    bad_csrf = client.post(
        "/api/v1/auth/refresh",
        headers={"Origin": "http://localhost:5173", "X-CSRF-Token": "wrong-csrf"},
    )
    assert bad_csrf.status_code == 403

    # Cross-site Sec-Fetch-Site rejected even with valid CSRF header.
    cross_site = client.post(
        "/api/v1/auth/refresh",
        headers={
            "Origin": "http://localhost:5173",
            "X-CSRF-Token": csrf_cookie,
            "Sec-Fetch-Site": "cross-site",
        },
    )
    assert cross_site.status_code == 403

    # Valid Origin + matching X-CSRF-Token -> rotates cookie without returning JSON token.
    ok_refresh = client.post(
        "/api/v1/auth/refresh",
        headers={"Origin": "http://localhost:5173", "X-CSRF-Token": csrf_cookie},
    )
    assert ok_refresh.status_code == 200
    assert "refresh_token" not in ok_refresh.json()
    new_csrf = client.cookies.get("schoolsync_csrf")
    assert new_csrf is not None and new_csrf != csrf_cookie

    # Logout without CSRF -> 403; logout with CSRF -> 200 and clears cookies.
    bad_logout = client.post(
        "/api/v1/auth/logout",
        headers={"Origin": "http://localhost:5173"},
    )
    assert bad_logout.status_code == 403

    ok_logout = client.post(
        "/api/v1/auth/logout",
        headers={"Origin": "http://localhost:5173", "X-CSRF-Token": new_csrf},
    )
    assert ok_logout.status_code == 200
    assert ok_logout.json() == {"logged_out": True}


def test_concurrent_refresh_grace_409_and_post_10s_theft_revocation(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Within 10s rotated reuse returns 409 keeping family; after 10s revokes entire family."""
    app = create_app(
        pg_runtime_settings,
        session_factory=pg_session_factory,
        email_adapter=InMemoryTestEmailAdapter(app_env="test"),
    )
    bundle = _create_school_with_users(pg_session_factory)
    teacher: User = bundle["teacher"]  # type: ignore[assignment]

    with TestClient(app) as client:
        login_res = client.post(
            "/api/v1/auth/login",
            json={
                "school_code": bundle["code"],
                "role": "TEACHER",
                "identifier_type": "email",
                "identifier": teacher.email,
                "password": bundle["password"],
            },
            headers={"X-Client-Platform": "mobile"},
        )
        assert login_res.status_code == 200
        t1 = login_res.json()["refresh_token"]

    # 1. Two threads concurrently refreshing the same T1 -> strictly [200, 409].
    barrier = Barrier(2)

    def _call_refresh(_idx: int) -> tuple[int, dict[str, object]]:
        with TestClient(app) as thread_client:
            barrier.wait()
            res = thread_client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": t1},
                headers={"X-Client-Platform": "mobile"},
            )
            return res.status_code, res.json()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(_call_refresh, [0, 1]))

    statuses = sorted(r[0] for r in results)
    assert statuses == [200, 409]
    winner = next(r[1] for r in results if r[0] == 200)
    loser = next(r[1] for r in results if r[0] == 409)
    assert loser["error"]["code"] == "REFRESH_CONCURRENT_RETRY"  # type: ignore[index]
    t2 = str(winner["refresh_token"])

    # Family is NOT killed by 409: retrying with T2 succeeds cleanly and yields T3!
    with TestClient(app) as client:
        ok_t3 = client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": t2},
            headers={"X-Client-Platform": "mobile"},
        )
        assert ok_t3.status_code == 200
        t3 = ok_t3.json()["refresh_token"]

        # 2. Age T1 beyond 10s grace window and replay T1 -> theft revocation kills T3 too!
        with pg_session_factory() as db:
            with db.begin():
                db.execute(
                    update(RefreshToken)
                    .where(RefreshToken.token_hash == hash_token(t1))
                    .values(revoked_at=datetime.now(UTC) - timedelta(seconds=15))
                )

        theft_res = client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": t1},
            headers={"X-Client-Platform": "mobile"},
        )
        assert theft_res.status_code == 401
        assert theft_res.json()["error"]["code"] == "TOKEN_REUSE_DETECTED"

        # Active descendant T3 must now ALSO be revoked!
        t3_after = client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": t3},
            headers={"X-Client-Platform": "mobile"},
        )
        assert t3_after.status_code == 401
        assert t3_after.json()["error"]["code"] == "TOKEN_REUSE_DETECTED"

        with pg_session_factory() as db:
            audit_thefts = db.execute(
                select(AuditLog).where(
                    AuditLog.actor_user_id == teacher.id,
                    AuditLog.action == "TOKEN_REUSE_DETECTED",
                )
            ).scalars().all()
            assert len(audit_thefts) == 2

        # 3. Replay of a LOGOUT-revoked token even within 1s triggers immediate theft 401, not 409.
        login2 = client.post(
            "/api/v1/auth/login",
            json={
                "school_code": bundle["code"],
                "role": "TEACHER",
                "identifier_type": "email",
                "identifier": teacher.email,
                "password": bundle["password"],
            },
            headers={"X-Client-Platform": "mobile"},
        )
        t_out = login2.json()["refresh_token"]
        assert (
            client.post(
                "/api/v1/auth/logout",
                json={"refresh_token": t_out},
                headers={"X-Client-Platform": "mobile"},
            ).status_code
            == 200
        )
        replay_logout = client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": t_out},
            headers={"X-Client-Platform": "mobile"},
        )
        assert replay_logout.status_code == 401
        assert replay_logout.json()["error"]["code"] == "TOKEN_REUSE_DETECTED"


def test_logout_all_immediately_invalidates_jwt_and_refresh_tokens(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """logout-all bumps token_version (killing active access JWTs) and revokes refresh rows."""
    client, _, _, session_factory = pg_api_bundle
    bundle = _create_school_with_users(session_factory)
    parent: User = bundle["parent"]  # type: ignore[assignment]

    res1 = client.post(
        "/api/v1/auth/login",
        json={
            "school_code": bundle["code"],
            "role": "PARENT",
            "identifier_type": "email",
            "identifier": parent.email,
            "password": bundle["parent_password"],
        },
        headers={"X-Client-Platform": "mobile"},
    )
    res2 = client.post(
        "/api/v1/auth/login",
        json={
            "school_code": bundle["code"],
            "role": "PARENT",
            "identifier_type": "email",
            "identifier": parent.email,
            "password": bundle["parent_password"],
        },
        headers={"X-Client-Platform": "mobile"},
    )
    access_1 = res1.json()["access_token"]
    refresh_1 = res1.json()["refresh_token"]
    access_2 = res2.json()["access_token"]
    refresh_2 = res2.json()["refresh_token"]

    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access_1}"}).status_code
        == 200
    )

    logout_all = client.post(
        "/api/v1/auth/logout-all",
        headers={"Authorization": f"Bearer {access_1}"},
    )
    assert logout_all.status_code == 200
    assert logout_all.json()["logged_out_all"] is True
    assert logout_all.json()["revoked_sessions"] >= 2

    # Both active access JWTs fail immediately via token_version mismatch.
    for acc in (access_1, access_2):
        me_denied = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {acc}"})
        assert me_denied.status_code == 401
        assert me_denied.json()["error"]["code"] == "TOKEN_REVOKED"

    # Both refresh tokens fail immediately too.
    for ref in (refresh_1, refresh_2):
        ref_denied = client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": ref},
            headers={"X-Client-Platform": "mobile"},
        )
        assert ref_denied.status_code == 401
        assert ref_denied.json()["error"]["code"] == "TOKEN_REUSE_DETECTED"


def test_account_and_session_rate_limits_with_shared_ip_isolation(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Account login lockout spares other users on same IP; refresh throttles per session."""
    import anyio

    async def _run() -> None:
        app = create_app(
            pg_runtime_settings,
            session_factory=pg_session_factory,
            email_adapter=InMemoryTestEmailAdapter(app_env="test"),
        )
        bundle = _create_school_with_users(pg_session_factory)
        teacher: User = bundle["teacher"]  # type: ignore[assignment]
        admin: User = bundle["admin"]  # type: ignore[assignment]
        shared_campus_ip = f"fd00:{uuid.uuid4().hex[:4]}:{uuid.uuid4().hex[:4]}::30"

        transport = httpx.ASGITransport(app=app, client=(shared_campus_ip, 5000))
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as ac:
            # 1. Fail 3 times on TEACHER, then succeed -> resets failure counter.
            for _ in range(3):
                r = await ac.post(
                    "/api/v1/auth/login",
                    json={
                        "school_code": bundle["code"],
                        "role": "TEACHER",
                        "identifier_type": "email",
                        "identifier": teacher.email,
                        "password": "WrongPassword!1",
                    },
                    headers={"X-Client-Platform": "mobile"},
                )
                assert r.status_code == 401

            ok_reset = await ac.post(
                "/api/v1/auth/login",
                json={
                    "school_code": bundle["code"],
                    "role": "TEACHER",
                    "identifier_type": "email",
                    "identifier": teacher.email,
                    "password": bundle["password"],
                },
                headers={"X-Client-Platform": "mobile"},
            )
            assert ok_reset.status_code == 200
            session1_refresh = ok_reset.json()["refresh_token"]

            # 2. Fail 5 times on TEACHER -> 6th attempt gets 429 even with RIGHT password.
            for _ in range(5):
                r = await ac.post(
                    "/api/v1/auth/login",
                    json={
                        "school_code": bundle["code"],
                        "role": "TEACHER",
                        "identifier_type": "email",
                        "identifier": teacher.email,
                        "password": "WrongPassword!2",
                    },
                )
                assert r.status_code == 401

            locked = await ac.post(
                "/api/v1/auth/login",
                json={
                    "school_code": bundle["code"],
                    "role": "TEACHER",
                    "identifier_type": "email",
                    "identifier": teacher.email,
                    "password": bundle["password"],
                },
            )
            assert locked.status_code == 429
            assert locked.headers.get("Retry-After") is not None

            # 3. SCHOOL_ADMIN at the exact same campus NAT IP logs in cleanly (200).
            admin_login = await ac.post(
                "/api/v1/auth/login",
                json={
                    "school_code": bundle["code"],
                    "role": "SCHOOL_ADMIN",
                    "identifier_type": "email",
                    "identifier": admin.email,
                    "password": bundle["password"],
                },
                headers={"X-Client-Platform": "mobile"},
            )
            assert admin_login.status_code == 200
            session2_refresh = admin_login.json()["refresh_token"]

            # 4. Refresh rate limit is per session (family_id: 12/min), NOT per IP.
            current_s1 = session1_refresh
            for _ in range(12):
                ref_ok = await ac.post(
                    "/api/v1/auth/refresh",
                    json={"refresh_token": current_s1},
                    headers={"X-Client-Platform": "mobile"},
                )
                assert ref_ok.status_code == 200
                current_s1 = ref_ok.json()["refresh_token"]

            ref_locked = await ac.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": current_s1},
                headers={"X-Client-Platform": "mobile"},
            )
            assert ref_locked.status_code == 429
            assert ref_locked.headers.get("Retry-After") is not None

            # Session 2 on the EXACT same IP still refreshes cleanly (200).
            s2_ref = await ac.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": session2_refresh},
                headers={"X-Client-Platform": "mobile"},
            )
            assert s2_ref.status_code == 200

            with pg_session_factory() as db:
                row_s1 = db.execute(
                    select(RefreshToken).where(RefreshToken.token_hash == hash_token(current_s1))
                ).scalar_one()
                assert row_s1.client_platform == ClientPlatform.MOBILE
                rl_session_row = db.execute(
                    select(AuthRateLimit).where(
                        AuthRateLimit.scope == RateLimitScope.SESSION,
                        AuthRateLimit.bucket_key == hash_token(str(row_s1.family_id)),
                        AuthRateLimit.endpoint == "refresh",
                    )
                ).scalar_one()
                assert rl_session_row.locked_until is not None

    anyio.run(_run)


def test_unknown_account_vs_wrong_password_response_and_timing_parity(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Unknown school/user and wrong password return identical JSON error and Argon2id timing."""
    client, _, _, session_factory = pg_api_bundle
    bundle = _create_school_with_users(session_factory)
    teacher: User = bundle["teacher"]  # type: ignore[assignment]

    probes = [
        {
            "school_code": f"NO_SUCH_{_uid_tag()}",
            "role": "TEACHER",
            "identifier_type": "email",
            "identifier": f"missing_{_uid_tag()}@none.test",
            "password": "ProbePassword!123",
        },
        {
            "school_code": bundle["code"],
            "role": "TEACHER",
            "identifier_type": "email",
            "identifier": f"unknown_{_uid_tag()}@school.test",
            "password": "ProbePassword!123",
        },
        {
            "school_code": bundle["code"],
            "role": "TEACHER",
            "identifier_type": "email",
            "identifier": teacher.email,
            "password": "WrongPassword!123",
        },
    ]

    timings: list[list[float]] = [[], [], []]
    payloads: list[dict[str, object]] = []
    for _ in range(2):
        for idx, probe in enumerate(probes):
            t0 = time.perf_counter()
            res = client.post("/api/v1/auth/login", json=probe)
            elapsed = time.perf_counter() - t0
            assert res.status_code == 401
            timings[idx].append(elapsed)
            if len(payloads) < 3:
                payloads.append(res.json()["error"])

    assert payloads[0] == payloads[1] == payloads[2] == {
        "code": "INVALID_CREDENTIALS",
        "message": "Invalid credentials.",
        "details": None,
    }
    med_unknown_school = statistics.median(timings[0])
    med_unknown_user = statistics.median(timings[1])
    med_wrong_pw = statistics.median(timings[2])
    # All probes perform real Argon2id verification rather than fast sub-ms rejection.
    assert med_unknown_school >= med_wrong_pw * 0.35
    assert med_unknown_user >= med_wrong_pw * 0.35


def test_swagger_docs_super_admin_login_and_bearer_authorize(
    pg_api_bundle: tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]],
) -> None:
    """Verify /docs, OpenAPI BearerAuth scheme, platform login from /docs, and Authorize flow."""
    client, _, _, session_factory = pg_api_bundle
    super_admin, sa_pw = _ensure_super_admin(session_factory)

    docs_res = client.get("/docs")
    assert docs_res.status_code == 200

    openapi_res = client.get("/openapi.json")
    assert openapi_res.status_code == 200
    openapi = openapi_res.json()
    schemes = openapi["components"]["securitySchemes"]
    assert "BearerAuth" in schemes
    assert schemes["BearerAuth"]["type"] == "http"
    assert schemes["BearerAuth"]["scheme"] == "bearer"
    assert openapi["paths"]["/api/v1/platform/schools"]["get"]["security"] == [
        {"BearerAuth": []}
    ]

    # Simulate Swagger UI Try-it-out POST from same-origin /docs (Origin: http://testserver).
    client.cookies.clear()
    login_res = client.post(
        "/api/v1/platform/auth/login",
        json={"email": super_admin.email, "password": sa_pw},
        headers={"Origin": "http://testserver", "Referer": "http://testserver/docs"},
    )
    assert login_res.status_code == 200, login_res.text
    body = login_res.json()
    assert "refresh_token" not in body
    assert body["school"] is None
    assert body["user"]["role"] == "SUPER_ADMIN"
    access_token = body["access_token"]

    # Simulate Authorize -> BearerAuth header calling protected platform and /me endpoints.
    schools_res = client.get(
        "/api/v1/platform/schools",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert schools_res.status_code == 200

    me_res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["user"]["id"] == str(super_admin.id)
