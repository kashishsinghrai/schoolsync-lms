"""Shared pytest fixtures for unit tests and real PostgreSQL integration checks."""

from __future__ import annotations

import hashlib
import os
import secrets
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

API_DIR = Path(__file__).resolve().parents[1]
ENV_FILE = API_DIR / ".env"

if not os.environ.get("DATABASE_URL") and not ENV_FILE.exists():
    os.environ["DATABASE_URL"] = (
        "postgresql+psycopg://unit_placeholder:not_a_real_secret@localhost:5432/unit_placeholder"
    )
if not os.environ.get("JWT_SECRET_KEY") and not ENV_FILE.exists():
    os.environ["JWT_SECRET_KEY"] = secrets.token_urlsafe(48)
if not os.environ.get("CODE_HASH_SECRET") and not ENV_FILE.exists():
    os.environ["CODE_HASH_SECRET"] = secrets.token_urlsafe(48)

from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.services.email import InMemoryTestEmailAdapter  # noqa: E402


def _load_test_settings() -> Settings:
    """Load test settings from environment and apps/api/.env."""
    return Settings(_env_file=ENV_FILE if ENV_FILE.exists() else None)


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    """Provide isolated unit-test settings with ephemeral JWT key and no DB ping."""
    return Settings(
        app_env="test",
        cors_origins=["http://localhost:5173"],
        max_request_bytes=1024,
        db_check_on_startup=False,
        database_url=(
            "postgresql+psycopg://unit_placeholder:not_a_real_secret@localhost:5432/"
            "unit_placeholder"
        ),
        email_backend="test",
        jwt_secret_key=secrets.token_urlsafe(48),
        code_hash_secret=secrets.token_urlsafe(48),
        attachment_storage_dir=str(tmp_path / "attachments"),
    )


@pytest.fixture
def client(test_settings: Settings) -> Generator[TestClient]:
    """Yield a FastAPI TestClient wired with isolated unit-test settings."""
    app = create_app(test_settings)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def pg_app_engine() -> Generator[Engine]:
    """Create a pooled SQLAlchemy engine as non-owner runtime role on test DB."""
    cfg = _load_test_settings()
    if not cfg.schoolsync_test_database_url:
        pytest.fail(
            "SCHOOLSYNC_TEST_DATABASE_URL must be configured for PostgreSQL security tests."
        )

    engine = create_engine(
        cfg.schoolsync_test_database_url,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=10,
        connect_args={"connect_timeout": 5},
    )
    with engine.connect() as conn:
        current_user, current_db = conn.execute(
            text("SELECT current_user, current_database()")
        ).one()
        assert current_user == cfg.app_db_user, (
            f"Tests must connect as non-owner role {cfg.app_db_user!r}, got {current_user!r}."
        )
        assert current_db != "schoolsync_db", (
            "Security tests must run in a dedicated test database, never development DB."
        )
        # Clear shared Starlette TestClient IP rate-limit rows across repeat local pytest runs.
        conn.execute(
            text("DELETE FROM auth_rate_limits WHERE bucket_key = :tc_hash"),
            {"tc_hash": hashlib.sha256(b"testclient").hexdigest()},
        )
        conn.commit()
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture(scope="session")
def pg_migrator_engine() -> Generator[Engine]:
    """Create a SQLAlchemy engine connected as table-owner migrator role on test DB."""
    cfg = _load_test_settings()
    if not cfg.schoolsync_test_migration_database_url:
        pytest.fail(
            "SCHOOLSYNC_TEST_MIGRATION_DATABASE_URL must be configured for trigger verification."
        )

    engine = create_engine(
        cfg.schoolsync_test_migration_database_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 5},
    )
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def db_session(pg_app_engine: Engine) -> Generator[Session]:
    """Provide a transactional SQLAlchemy session as schoolsync_app with savepoint rollback."""
    connection = pg_app_engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def pg_session_factory(pg_app_engine: Engine) -> sessionmaker[Session]:
    """Return a sessionmaker bound to schoolsync_test as schoolsync_app."""
    return sessionmaker(
        bind=pg_app_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )


@pytest.fixture
def pg_runtime_settings(test_settings: Settings) -> Settings:
    """Provide test Settings using real schoolsync_test URL and ephemeral runtime JWT secret."""
    cfg = _load_test_settings()
    assert cfg.schoolsync_test_database_url is not None
    return test_settings.model_copy(
        update={
            "database_url": cfg.schoolsync_test_database_url,
            "max_request_bytes": 1_048_576,
            "email_backend": "test",
            "jwt_secret_key": secrets.token_urlsafe(48),
            "trusted_proxies": [],
        }
    )


@pytest.fixture
def pg_api_bundle(
    pg_runtime_settings: Settings,
    pg_session_factory: sessionmaker[Session],
) -> Generator[tuple[TestClient, InMemoryTestEmailAdapter, Settings, sessionmaker[Session]]]:
    """Yield TestClient + in-memory email adapter backed by real schoolsync_test DB."""
    email_adapter = InMemoryTestEmailAdapter(app_env="test")
    app = create_app(
        pg_runtime_settings,
        session_factory=pg_session_factory,
        email_adapter=email_adapter,
    )
    with TestClient(app) as test_client:
        yield test_client, email_adapter, pg_runtime_settings, pg_session_factory
