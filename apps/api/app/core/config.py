"""Application settings validated from environment variables at startup."""

import json
from functools import lru_cache
from ipaddress import ip_address, ip_network
from typing import Annotated, Literal, Self
from urllib.parse import urlparse

from pydantic import Field, SecretStr, field_validator, model_validator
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
    # Bind all interfaces so the API is reachable inside Docker;
    # ingress is restricted by the host or reverse proxy.
    app_host: str = "0.0.0.0"  # noqa: S104
    app_port: int = Field(default=4000, gt=0, le=65535)
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173"]
    )
    trusted_proxies: Annotated[list[str], NoDecode] = Field(default_factory=list)
    max_request_bytes: int = Field(default=1_048_576, gt=0)
    db_check_on_startup: bool = True
    database_url: str = Field(min_length=1)
    migration_database_url: str | None = None
    schoolsync_bootstrap_database_url: str | None = None
    schoolsync_test_database_url: str | None = None
    schoolsync_test_migration_database_url: str | None = None
    app_db_user: str = Field(default="schoolsync_app", min_length=1, max_length=63)

    jwt_secret_key: str | None = None
    code_hash_secret: str | None = None
    access_token_expire_minutes: int = Field(default=15, gt=0, le=1440)
    refresh_token_web_expire_days: int = Field(default=14, gt=0, le=90)
    refresh_token_mobile_expire_days: int = Field(default=30, gt=0, le=180)
    refresh_grace_seconds: int = Field(default=10, ge=0, le=60)

    email_backend: Literal["smtp", "dev", "test"] = "dev"
    email_verification_base_url: str = "http://localhost:5173/verify-email"
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, gt=0, le=65535)
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str | None = None
    smtp_use_tls: bool = True

    ai_provider: Literal["mock", "custom_llm"] = "mock"
    custom_llm_url: str | None = None
    custom_llm_api_key: SecretStr | None = None
    custom_llm_model: str = Field(default="qwen2.5:7b-instruct", min_length=1, max_length=120)
    ai_request_timeout_seconds: int = Field(default=20, gt=0, le=120)

    attachment_storage_backend: Literal["local_volume"] = "local_volume"
    attachment_storage_dir: str = Field(default="./data/attachments", min_length=1)
    attachment_max_bytes: int = Field(default=5_242_880, ge=1024, le=10_485_760)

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

    @field_validator("trusted_proxies", mode="before")
    @classmethod
    def parse_trusted_proxies(cls, value: str | list[str] | None) -> list[str]:
        """Parse and validate trusted reverse proxy IPs or CIDRs."""
        if value is None:
            return []
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                decoded = json.loads(stripped)
                if not isinstance(decoded, list):
                    raise ValueError("TRUSTED_PROXIES JSON value must be a list")
                items = [str(item).strip() for item in decoded if str(item).strip()]
            else:
                items = [item.strip() for item in stripped.split(",") if item.strip()]
        else:
            items = [str(item).strip() for item in value if str(item).strip()]

        for entry in items:
            ip_network(entry, strict=False)
        return items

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

    @staticmethod
    def _validate_secret_key(raw_value: str | None, env_name: str) -> str:
        """Validate that a secret setting is configured, non-placeholder, and >= 32 bytes."""
        secret = (raw_value or "").strip()
        if (
            not secret
            or secret.startswith("CHANGE_ME")
            or len(secret.encode("utf-8")) < 32
        ):
            raise ValueError(
                f"Startup configuration error: {env_name} must be set to a random "
                "non-placeholder secret of at least 32 bytes. Generate one with: "
                'python -c "import secrets; print(secrets.token_urlsafe(48))"'
            )
        return secret

    def validate_jwt_secret(self) -> str:
        """Validate that JWT_SECRET_KEY is configured, non-placeholder, and >= 32 bytes."""
        return self._validate_secret_key(self.jwt_secret_key, "JWT_SECRET_KEY")

    def validate_code_hash_secret(self) -> str:
        """Validate that CODE_HASH_SECRET is configured, non-placeholder, and >= 32 bytes."""
        return self._validate_secret_key(self.code_hash_secret, "CODE_HASH_SECRET")

    @model_validator(mode="after")
    def enforce_production_guards(self) -> Self:
        """Refuse insecure adapters, unencrypted remote URLs, and weak secrets."""
        self.validate_ai_gateway_settings()
        if self.app_env == "production":
            if self.email_backend != "smtp":
                raise ValueError(
                    "APP_ENV=production requires EMAIL_BACKEND='smtp'; "
                    "dev and test email backends are forbidden."
                )
            if not self.smtp_host or not self.smtp_from_email:
                raise ValueError(
                    "APP_ENV=production requires SMTP_HOST and SMTP_FROM_EMAIL."
                )
            self.validate_jwt_secret()
            self.validate_code_hash_secret()
        return self

    def validate_ai_gateway_settings(self) -> None:
        """Validate AI provider URLs to block cleartext endpoints and local SSRF in prod."""
        if self.custom_llm_url is not None:
            stripped_url = self.custom_llm_url.strip().rstrip("/")
            self.custom_llm_url = stripped_url or None

        if self.ai_provider != "custom_llm":
            return

        if not self.custom_llm_url:
            raise ValueError(
                "Startup configuration error: CUSTOM_LLM_URL must be set when "
                "AI_PROVIDER='custom_llm'."
            )

        parsed = urlparse(self.custom_llm_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc or not parsed.hostname:
            raise ValueError(
                "Startup configuration error: CUSTOM_LLM_URL must be a valid HTTP/HTTPS URL."
            )
        if parsed.username or parsed.password:
            raise ValueError(
                "Startup configuration error: CUSTOM_LLM_URL must not embed credentials."
            )

        host = parsed.hostname.lower()
        is_loopback_host = host in {"localhost", "127.0.0.1", "::1"}
        try:
            ip_obj = ip_address(host)
        except ValueError:
            ip_obj = None

        if parsed.scheme == "http":
            if self.app_env == "production" or not (
                is_loopback_host or (ip_obj is not None and ip_obj.is_loopback)
            ):
                raise ValueError(
                    "Startup configuration error: CUSTOM_LLM_URL may use http:// only for "
                    "loopback hosts in non-production environments; use https:// otherwise."
                )

        if self.app_env == "production":
            if parsed.scheme != "https":
                raise ValueError(
                    "Startup configuration error: APP_ENV=production requires https:// "
                    "for CUSTOM_LLM_URL."
                )
            if is_loopback_host or (
                ip_obj is not None
                and (
                    ip_obj.is_loopback
                    or ip_obj.is_private
                    or ip_obj.is_link_local
                    or ip_obj.is_multicast
                    or ip_obj.is_reserved
                )
            ):
                raise ValueError(
                    "Startup configuration error: CUSTOM_LLM_URL cannot target loopback "
                    "or private/link-local IP addresses in production."
                )


@lru_cache
def get_settings() -> Settings:
    """Return cached validated settings."""
    return Settings()


settings = get_settings()
