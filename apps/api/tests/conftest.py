import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg://schoolsync:schoolsync_dev_password@localhost:5432/schoolsync_db",
)

from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture
def test_settings() -> Settings:
    """Provide isolated test settings without requiring DB startup pings."""
    return Settings(
        app_env="test",
        cors_origins=["http://localhost:5173"],
        max_request_bytes=1024,
        db_check_on_startup=False,
        database_url="postgresql+psycopg://schoolsync:schoolsync_dev_password@localhost:5432/schoolsync_db",
    )


@pytest.fixture
def client(test_settings: Settings) -> Generator[TestClient]:
    """Yield a FastAPI TestClient using test settings."""
    app = create_app(test_settings)
    with TestClient(app) as test_client:
        yield test_client
