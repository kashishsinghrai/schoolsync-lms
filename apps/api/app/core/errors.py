"""Central exception types and standardized JSON error formatting."""

import logging
import traceback
from collections.abc import Sequence
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("schoolsync.api")


class AppError(Exception):
    """Domain/application error rendered as a consistent JSON error payload."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: Any = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        """Initialize an application error with HTTP status, code, message, and optional headers."""
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details
        self.headers = headers or {}


def build_error_payload(
    request_id: str | None,
    code: str,
    message: str,
    details: Any = None,
) -> dict[str, Any]:
    """Build the standardized JSON error response envelope."""
    return {
        "success": False,
        "error": {
            "code": code,
            "message": message,
            "details": details,
        },
        "request_id": request_id,
    }


def _error_response(
    request: Request,
    status_code: int,
    code: str,
    message: str,
    details: Any = None,
    extra_headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Render an AppError or framework error with correlated X-Request-Id header."""
    request_id = getattr(request.state, "request_id", None)
    headers: dict[str, str] = {}
    if request_id:
        headers["X-Request-Id"] = request_id
    if extra_headers:
        headers.update(extra_headers)
    return JSONResponse(
        status_code=status_code,
        content=build_error_payload(request_id, code, message, details),
        headers=headers,
    )


def _sanitize_validation_errors(raw_errors: Sequence[Any]) -> list[dict[str, Any]]:
    """Redact sensitive submitted values (passwords/tokens) from 422 validation payloads."""
    sanitized: list[dict[str, Any]] = []
    for err in raw_errors:
        item = dict(err)
        loc_parts = [str(part).lower() for part in item.get("loc", ())]
        # Never reflect submitted secrets back to callers in field validation details.
        if any(
            marker in part
            for part in loc_parts
            for marker in (
                "password",
                "token",
                "secret",
                "activation_code",
                "reset_code",
            )
        ):
            if "input" in item:
                item["input"] = "[REDACTED]"
            if "ctx" in item and isinstance(item["ctx"], dict):
                item["ctx"] = {
                    k: (str(v) if not isinstance(v, str) else v)
                    for k, v in item["ctx"].items()
                }
        sanitized.append(item)
    return list(jsonable_encoder(sanitized))


def _format_safe_stack_locations(exc: BaseException) -> str:
    """Format file:function:line stack frames without exception messages or values."""
    tb = exc.__traceback__
    if tb is None:
        return "none"
    frames = traceback.extract_tb(tb)[-10:]
    formatted: list[str] = []
    for frame in frames:
        norm_path = frame.filename.replace("\\", "/")
        marker = "/apps/api/"
        marker_idx = norm_path.lower().find(marker)
        if marker_idx != -1:
            rel_path = norm_path[marker_idx + len(marker) :]
        else:
            parts = [part for part in norm_path.split("/") if part]
            rel_path = "/".join(parts[-3:]) if len(parts) >= 3 else norm_path
        formatted.append(f"{rel_path}:{frame.name}:{frame.lineno}")
    return " -> ".join(formatted) if formatted else "none"


def register_exception_handlers(app: FastAPI) -> None:
    """Register centralized HTTP, validation, domain, and fallback error handlers."""

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return _error_response(
            request,
            exc.status_code,
            exc.code,
            exc.message,
            exc.details,
            extra_headers=exc.headers,
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        if exc.status_code == status.HTTP_404_NOT_FOUND:
            code = "NOT_FOUND"
            message = "Route not found" if exc.detail == "Not Found" else str(exc.detail)
        elif exc.status_code == status.HTTP_405_METHOD_NOT_ALLOWED:
            code = "METHOD_NOT_ALLOWED"
            message = str(exc.detail)
        else:
            code = "HTTP_ERROR"
            message = str(exc.detail)
        return _error_response(request, exc.status_code, code, message)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        return _error_response(
            request,
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "VALIDATION_ERROR",
            "Request validation failed",
            _sanitize_validation_errors(exc.errors()),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        # Keep safe file:function:line locations for debugging without str(exc) or SQL
        # parameter values so card codes, tokens, passwords, and PII never reach logs.
        logger.error(
            "Unhandled exception for request_id=%s method=%s error_type=%s stack=%s",
            request_id,
            request.method,
            type(exc).__name__,
            _format_safe_stack_locations(exc),
        )
        return _error_response(
            request,
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "INTERNAL_SERVER_ERROR",
            "An unexpected internal error occurred",
        )
