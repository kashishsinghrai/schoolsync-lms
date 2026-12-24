import json
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings validated from environment variables at startup."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "SchoolSync LMS API"
    app_env: Literal["development", "test", "production"] = "development"
    app_host: str = "0.0.0.0"
    app_port: int = Field(default=4000, gt=0, le=65535)
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173"]
    )
    max_request_bytes: int = Field(default=1_048_576, gt=0)
    db_check_on_startup: bool = True
    database_url: str = Field(min_length=1)
    migration_database_url: str | None = None
    schoolsync_bootstrap_database_url: str | None = None
    schoolsync_test_database_url: str | None = None
    schoolsync_test_migration_database_url: str | None = None
    app_db_user: str = Field(default="schoolsync_app", min_length=1, max_length=63)

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        """Parse comma-separated or JSON-encoded CORS origins from env vars."""
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("["):
                decoded = json.loads(stripped)
                if isinstance(decoded, list):
                    origins = [str(item).strip() for item in decoded if str(item).strip()]
                else:
                    raise ValueError("CORS_ORIGINS JSON value must be a list")
            else:
                origins = [origin.strip() for origin in stripped.split(",") if origin.strip()]
            if not origins:
                raise ValueError("CORS_ORIGINS must contain at least one origin")
            return origins
        return value

    @field_validator(
        "database_url",
        "migration_database_url",
        "schoolsync_bootstrap_database_url",
        "schoolsync_test_database_url",
        "schoolsync_test_migration_database_url",
    )
    @classmethod
    def normalize_database_url(cls, value: str | None) -> str | None:
        """Ensure PostgreSQL URLs explicitly target the psycopg v3 SQLAlchemy driver."""
        if value is None:
            return None
        if value.startswith("postgres://"):
            return value.replace("postgres://", "postgresql+psycopg://", 1)
        if value.startswith("postgresql://"):
            return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value

    @field_validator("app_db_user")
    @classmethod
    def validate_app_db_user(cls, value: str) -> str:
        """Restrict runtime DB role name to a safe unquoted PostgreSQL identifier."""
        allowed = "abcdefghijklmnopqrstuvwxyz0123456789_"
        if not value or not (value[0].isascii() and (value[0].islower() or value[0] == "_")):
            raise ValueError("app_db_user must start with a lowercase ASCII letter or '_'.")
        if not all(ch in allowed for ch in value):
            raise ValueError(
                "app_db_user may contain only lowercase ASCII letters, digits, and '_'."
            )
        return value


@lru_cache
def get_settings() -> Settings:
    """Return cached validated settings."""
    return Settings()


settings = get_settings()
