"""Unit and subprocess tests for startup JWT_SECRET_KEY validation and smoke_test guards."""

from __future__ import annotations

import ast
import os
import secrets
import subprocess
import sys
from pathlib import Path

import pytest

from app.core.config import Settings
from app.main import create_app
from scripts.e2e_auth_seed import _validate_test_db_url as validate_e2e_db_url
from scripts.smoke_test import validate_smoke_config

API_DIR = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "bad_secret",
    [
        None,
        "",
        "   ",
        "CHANGE_ME_GENERATE_WITH_PYTHON_SECRETS",
        "CHANGE_ME_" + ("x" * 40),
        "too-short-secret",
        "x" * 31,
        "   " + ("x" * 31) + "   ",
    ],
)
def test_create_app_fails_at_startup_on_missing_or_short_jwt_secret(
    test_settings: Settings,
    bad_secret: str | None,
) -> None:
    """API startup must fail immediately in all environments if JWT_SECRET_KEY is missing/weak."""
    bad_settings = test_settings.model_copy(
        update={
            "app_env": "development",
            "jwt_secret_key": bad_secret,
        }
    )
    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        create_app(bad_settings)


@pytest.mark.parametrize(
    "bad_secret",
    [
        None,
        "",
        "   ",
        "CHANGE_ME_GENERATE_WITH_PYTHON_SECRETS",
        "too-short-secret",
        "x" * 31,
    ],
)
def test_create_app_fails_at_startup_on_missing_or_short_code_hash_secret(
    test_settings: Settings,
    bad_secret: str | None,
) -> None:
    """API startup must fail immediately if CODE_HASH_SECRET is missing or weak."""
    bad_settings = test_settings.model_copy(
        update={
            "app_env": "development",
            "code_hash_secret": bad_secret,
        }
    )
    with pytest.raises(ValueError, match="CODE_HASH_SECRET"):
        create_app(bad_settings)


def test_uvicorn_module_import_fails_at_startup_without_jwt_secret(tmp_path: Path) -> None:
    """Importing app.main with missing/short JWT_SECRET_KEY must exit non-zero clearly."""
    clean_env = {
        k: v
        for k, v in os.environ.items()
        if k not in {"JWT_SECRET_KEY", "CODE_HASH_SECRET", "DATABASE_URL"}
    }
    clean_env["APP_ENV"] = "development"
    clean_env["DATABASE_URL"] = "postgresql+psycopg://app:pw@localhost:5432/schoolsync_db"
    # Intentional <32 char key to prove process startup exits cleanly before serving traffic.
    clean_env["JWT_SECRET_KEY"] = "short"  # noqa: S105
    clean_env["CODE_HASH_SECRET"] = secrets.token_urlsafe(48)

    # Execute from tmp_path so Pydantic Settings does not read workspace .env.
    clean_env["PYTHONPATH"] = str(API_DIR)
    proc = subprocess.run(
        [sys.executable, "-c", "import app.main"],
        cwd=str(tmp_path),
        env=clean_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0
    assert "JWT_SECRET_KEY" in proc.stderr


def test_uvicorn_module_import_fails_at_startup_without_code_hash_secret(tmp_path: Path) -> None:
    """Importing app.main with missing/short CODE_HASH_SECRET must exit non-zero clearly."""
    clean_env = {
        k: v
        for k, v in os.environ.items()
        if k not in {"JWT_SECRET_KEY", "CODE_HASH_SECRET", "DATABASE_URL"}
    }
    clean_env["APP_ENV"] = "development"
    clean_env["DATABASE_URL"] = "postgresql+psycopg://app:pw@localhost:5432/schoolsync_db"
    clean_env["JWT_SECRET_KEY"] = secrets.token_urlsafe(48)
    # Intentional <32 char key to prove process startup exits cleanly before serving traffic.
    clean_env["CODE_HASH_SECRET"] = "short"  # noqa: S105
    clean_env["PYTHONPATH"] = str(API_DIR)

    proc = subprocess.run(
        [sys.executable, "-c", "import app.main"],
        cwd=str(tmp_path),
        env=clean_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0
    assert "CODE_HASH_SECRET" in proc.stderr


def _valid_smoke_settings(**overrides: object) -> Settings:
    payload: dict[str, object] = {
        "app_env": "test",
        "db_check_on_startup": False,
        "app_db_user": "schoolsync_app",
        "database_url": (
            "postgresql+psycopg://schoolsync_app:unit_pw@localhost:5432/schoolsync_db"
        ),
        "schoolsync_test_database_url": (
            "postgresql+psycopg://schoolsync_app:unit_pw@localhost:5432/schoolsync_test"
        ),
        "jwt_secret_key": secrets.token_urlsafe(48),
        "code_hash_secret": secrets.token_urlsafe(48),
    }
    payload.update(overrides)
    return Settings(**payload)


def test_smoke_test_guards_refuse_production_remote_and_dev_db(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify smoke_test.py enforces production, loopback, and test-DB-only guards."""
    monkeypatch.delenv("APP_ENV", raising=False)

    valid = validate_smoke_config(
        _valid_smoke_settings(),
        base_url="http://127.0.0.1:4000",
    )
    assert valid.base_url == "http://127.0.0.1:4000"

    # Production APP_ENV in settings or OS env must abort.
    with pytest.raises(SystemExit, match="production"):
        validate_smoke_config(
            _valid_smoke_settings(
                app_env="production",
                email_backend="smtp",
                smtp_host="h",
                smtp_from_email="a@b.test",
            ),
            base_url="http://127.0.0.1:4000",
        )
    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(SystemExit, match="production"):
        validate_smoke_config(_valid_smoke_settings(), base_url="http://127.0.0.1:4000")
    monkeypatch.delenv("APP_ENV", raising=False)

    # Non-local API URLs must abort.
    with pytest.raises(SystemExit, match="local loopback"):
        validate_smoke_config(
            _valid_smoke_settings(),
            base_url="https://api.schoolsync.example.com",
        )

    # Non-local DB host or non-test DB name must abort.
    with pytest.raises(SystemExit, match="local PostgreSQL only"):
        validate_smoke_config(
            _valid_smoke_settings(
                schoolsync_test_database_url=(
                    "postgresql+psycopg://schoolsync_app:unit_pw@10.0.0.5:5432/schoolsync_test"
                )
            ),
            base_url="http://127.0.0.1:4000",
        )
    with pytest.raises(SystemExit, match="non-test database"):
        validate_smoke_config(
            _valid_smoke_settings(
                schoolsync_test_database_url=(
                    "postgresql+psycopg://schoolsync_app:unit_pw@localhost:5432/schoolsync_db"
                )
            ),
            base_url="http://127.0.0.1:4000",
        )


def test_smoke_test_has_no_hardcoded_passwords_or_token_prints() -> None:
    """smoke_test.py must generate passwords at runtime and never print tokens/secrets."""
    source = (API_DIR / "scripts" / "smoke_test.py").read_text(encoding="utf-8")
    tree = ast.parse(source)

    # No string literal assigned to any *_password variable.
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if (
                    isinstance(target, ast.Name)
                    and "password" in target.id.lower()
                    and isinstance(node.value, ast.Constant)
                    and isinstance(node.value.value, str)
                ):
                    raise AssertionError(
                        f"Hardcoded password literal assigned to {target.id!r}."
                    )
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "print"
        ):
            dumped = ast.dump(node).lower()
            sensitive_names = (
                "access_token",
                "refresh_token",
                "csrf_cookie",
                "teacher_password",
            )
            for forbidden in sensitive_names:
                assert forbidden not in dumped, (
                    f"print() references sensitive identifier {forbidden}"
                )


def test_e2e_seed_script_enforces_test_db_and_no_secret_prints() -> None:
    """e2e_auth_seed.py must refuse non-test DBs and contain no print or literal passwords."""
    with pytest.raises(SystemExit, match="non-local database host"):
        validate_e2e_db_url(
            "postgresql+psycopg://schoolsync_app:unit_pw@10.0.0.5:5432/schoolsync_test"
        )
    with pytest.raises(SystemExit, match="non-test database"):
        validate_e2e_db_url(
            "postgresql+psycopg://schoolsync_app:unit_pw@localhost:5432/schoolsync_db"
        )

    source = (API_DIR / "scripts" / "e2e_auth_seed.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id != "print", "e2e_auth_seed.py must not print credentials."
