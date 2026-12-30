"""FastAPI application factory, lifecycle management, and middleware stack."""

import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.api.v1.router import api_v1_router
from app.core.config import Settings, settings
from app.core.errors import register_exception_handlers
from app.core.middleware import (
    RequestIDMiddleware,
    RequestSizeLimitMiddleware,
    SecurityHeadersMiddleware,
)
from app.db.session import SessionLocal, close_db_connection, verify_db_connection
from app.services.ai_gateway import AIGatewayProvider, build_ai_gateway
from app.services.email import EmailAdapter, SMTPEmailAdapter, build_email_adapter
from app.services.rate_limit import DatabaseRateLimiter, RateLimiter
from app.services.storage import AttachmentStorageAdapter, build_attachment_storage

logger = logging.getLogger("schoolsync.api")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Run startup verification and cleanly release resources on SIGINT/SIGTERM."""
    app_settings: Settings = app.state.settings
    app_settings.enforce_production_guards()
    app_settings.validate_jwt_secret()
    app_settings.validate_code_hash_secret()
    if app_settings.db_check_on_startup:
        verify_db_connection()
        logger.info("Database connection verified on startup")

    logger.info(
        "Starting %s (env=%s, port=%s)",
        app_settings.app_name,
        app_settings.app_env,
        app_settings.app_port,
    )
    try:
        yield
    finally:
        close_db_connection()
        logger.info("Graceful shutdown complete; database connection pool disposed")


def create_app(
    app_settings: Settings | None = None,
    *,
    session_factory: Callable[[], Session] | None = None,
    email_adapter: EmailAdapter | None = None,
    rate_limiter: RateLimiter | None = None,
    ai_gateway: AIGatewayProvider | None = None,
    attachment_storage: AttachmentStorageAdapter | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application instance with startup security guards."""
    resolved_settings = app_settings or settings
    resolved_settings.enforce_production_guards()
    resolved_settings.validate_jwt_secret()
    resolved_settings.validate_code_hash_secret()

    resolved_email_adapter = email_adapter or build_email_adapter(resolved_settings)
    if resolved_settings.app_env == "production" and not isinstance(
        resolved_email_adapter,
        SMTPEmailAdapter,
    ):
        raise ValueError("APP_ENV=production requires SMTPEmailAdapter.")

    resolved_session_factory = session_factory or SessionLocal
    resolved_rate_limiter = rate_limiter or DatabaseRateLimiter(resolved_session_factory)
    resolved_ai_gateway = ai_gateway or build_ai_gateway(resolved_settings)
    resolved_attachment_storage = attachment_storage or build_attachment_storage(
        resolved_settings
    )

    app = FastAPI(
        title=resolved_settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if resolved_settings.app_env != "production" else None,
        redoc_url=None,
    )
    app.state.settings = resolved_settings
    app.state.session_factory = resolved_session_factory
    app.state.email_adapter = resolved_email_adapter
    app.state.rate_limiter = resolved_rate_limiter
    app.state.ai_gateway = resolved_ai_gateway
    app.state.attachment_storage = resolved_attachment_storage

    # Registered innermost-to-outermost so RequestIDMiddleware runs first on every request.
    app.add_middleware(
        RequestSizeLimitMiddleware,
        max_bytes=resolved_settings.max_request_bytes,
        upload_max_bytes=resolved_settings.attachment_max_bytes + 524_288,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "X-Request-Id",
            "X-CSRF-Token",
            "X-Client-Platform",
        ],
    )
    app.add_middleware(
        SecurityHeadersMiddleware,
        is_production=(resolved_settings.app_env == "production"),
    )
    app.add_middleware(RequestIDMiddleware)

    register_exception_handlers(app)
    app.include_router(api_v1_router)

    return app


app = create_app()
