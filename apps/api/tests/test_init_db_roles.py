"""Unit safety guard tests for the PostgreSQL role bootstrap script."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.core.config import Settings
from scripts.init_db_roles import validate_and_resolve_config


def _valid_local_settings(**overrides: object) -> Settings:
    """Build valid local Settings with explicit dummy test values and no real secrets."""
    payload: dict[str, object] = {
        "app_env": "development",
        "db_check_on_startup": False,
        "app_db_user": "schoolsync_app",
        "database_url": "postgresql+psycopg://schoolsync_app:unit_app_pw@localhost:5432/schoolsync_db",
        "migration_database_url": (
            "postgresql+psycopg://schoolsync_migrator:unit_mig_pw@localhost:5432/schoolsync_db"
        ),
        "schoolsync_test_database_url": (
            "postgresql+psycopg://schoolsync_app:unit_app_pw@127.0.0.1:5432/schoolsync_test"
        ),
        "schoolsync_test_migration_database_url": (
            "postgresql+psycopg://schoolsync_migrator:unit_mig_pw@[::1]:5432/schoolsync_test"
        ),
        "schoolsync_bootstrap_database_url": (
            "postgresql+psycopg://schoolsync:unit_admin_pw@localhost:5432/postgres"
        ),
    }
    payload.update(overrides)
    return Settings(**payload)


def test_init_db_roles_has_no_drop_delete_or_hardcoded_passwords() -> None:
    """Bootstrap script must contain no DROP/DELETE SQL and no literal secret strings."""
    script_path = Path(__file__).resolve().parents[1] / "scripts" / "init_db_roles.py"
    source = script_path.read_text(encoding="utf-8")

    # Check actual code lines (excluding docstrings/comments if any, though script is clean overall)
    assert re.search(r"\bDROP\b", source) is None
    assert re.search(r"\bDELETE\b", source) is None
    assert "PASSWORD '" not in source
    assert 'PASSWORD "' not in source
    assert "schoolsync_dev_password" not in source


def test_validate_and_resolve_config_accepts_local_hosts_only() -> None:
    """Accept localhost, 127.0.0.1, and ::1 for schoolsync_* DBs when non-production."""
    config = validate_and_resolve_config(_valid_local_settings())
    assert config.migrator_role == "schoolsync_migrator"
    assert config.app_role == "schoolsync_app"
    assert config.target_databases == ("schoolsync_db", "schoolsync_test")


def test_validate_and_resolve_config_blocks_production() -> None:
    """Refuse running local bootstrap script when APP_ENV=production."""
    prod_settings = _valid_local_settings().model_copy(update={"app_env": "production"})
    with pytest.raises(SystemExit, match="production"):
        validate_and_resolve_config(prod_settings)


@pytest.mark.parametrize(
    "field_name,bad_url",
    [
        (
            "schoolsync_bootstrap_database_url",
            "postgresql+psycopg://schoolsync:pw@db.example.com:5432/postgres",
        ),
        (
            "database_url",
            "postgresql+psycopg://schoolsync_app:pw@10.0.1.25:5432/schoolsync_db",
        ),
        (
            "migration_database_url",
            "postgresql+psycopg://schoolsync_migrator:pw@rds.internal:5432/schoolsync_db",
        ),
        (
            "schoolsync_test_database_url",
            "postgresql+psycopg://schoolsync_app:pw@192.168.1.10:5432/schoolsync_test",
        ),
    ],
)
def test_validate_and_resolve_config_blocks_non_local_hosts(
    field_name: str,
    bad_url: str,
) -> None:
    """Refuse any remote or non-loopback PostgreSQL hostname or IP."""
    with pytest.raises(SystemExit, match="local PostgreSQL only"):
        validate_and_resolve_config(_valid_local_settings(**{field_name: bad_url}))


def test_validate_and_resolve_config_protects_bootstrap_role() -> None:
    """Never allow overwriting existing schoolsync/postgres bootstrap superuser roles."""
    with pytest.raises(SystemExit, match="protected or bootstrap"):
        validate_and_resolve_config(
            _valid_local_settings(
                migration_database_url=(
                    "postgresql+psycopg://schoolsync:pw@localhost:5432/schoolsync_db"
                )
            )
        )


@pytest.mark.parametrize(
    "field_name,bad_url",
    [
        (
            "database_url",
            "postgresql+psycopg://schoolsync_app:unit_app_pw@localhost:5432/postgres",
        ),
        (
            "schoolsync_test_database_url",
            "postgresql+psycopg://schoolsync_app:unit_app_pw@localhost:5432/navkey_test",
        ),
    ],
)
def test_validate_and_resolve_config_blocks_non_schoolsync_databases(
    field_name: str,
    bad_url: str,
) -> None:
    """Ensure only schoolsync_* databases can be targeted by the bootstrap script."""
    if field_name == "database_url":
        overrides = {
            "database_url": bad_url,
            "migration_database_url": (
                "postgresql+psycopg://schoolsync_migrator:unit_mig_pw@localhost:5432/postgres"
            ),
            "schoolsync_test_database_url": None,
            "schoolsync_test_migration_database_url": None,
        }
    else:
        overrides = {
            "schoolsync_test_database_url": bad_url,
            "schoolsync_test_migration_database_url": (
                "postgresql+psycopg://schoolsync_migrator:unit_mig_pw@localhost:5432/navkey_test"
            ),
        }
    with pytest.raises(SystemExit, match="schoolsync_\\*"):
        validate_and_resolve_config(_valid_local_settings(**overrides))
