"""HTTP security, request-ID correlation, and request size limit middlewares."""

import re
from collections.abc import MutableMapping
from typing import Any
from uuid import uuid4

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import build_error_payload

_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


class _PayloadTooLargeError(Exception):
    """Internal signal raised when streamed request body exceeds max_bytes."""


class RequestIDMiddleware:
    """Attach a validated or generated X-Request-Id to scope state and response headers."""

    def __init__(self, app: ASGIApp) -> None:
        """Wrap the downstream ASGI application."""
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Validate or generate X-Request-Id and echo it on HTTP response headers."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        incoming_id = headers.get("x-request-id", "").strip()
        # Reject untrusted X-Request-Id formats to avoid log injection or malformed headers.
        request_id = incoming_id if _VALID_REQUEST_ID.match(incoming_id) else str(uuid4())

        state: MutableMapping[str, Any] = scope.setdefault("state", {})
        state["request_id"] = request_id

        async def send_with_request_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                response_headers = MutableHeaders(scope=message)
                response_headers["X-Request-Id"] = request_id
            await send(message)

        await self.app(scope, receive, send_with_request_id)


class SecurityHeadersMiddleware:
    """Add baseline HTTP security headers to every API response."""

    def __init__(self, app: ASGIApp, *, is_production: bool = False) -> None:
        """Configure security headers, enabling HSTS only in production."""
        self.app = app
        self.is_production = is_production

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Inject defensive security headers into outgoing HTTP responses."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_security_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                response_headers = MutableHeaders(scope=message)
                response_headers["X-Content-Type-Options"] = "nosniff"
                response_headers["X-Frame-Options"] = "DENY"
                response_headers["Referrer-Policy"] = "no-referrer"
                response_headers["Permissions-Policy"] = (
                    "geolocation=(), microphone=(), camera=()"
                )
                # Prevent shared browsers or proxies from caching auth responses or student PII.
                response_headers.setdefault("Cache-Control", "no-store")
                if self.is_production:
                    response_headers["Strict-Transport-Security"] = (
                        "max-age=31536000; includeSubDomains"
                    )
            await send(message)

        await self.app(scope, receive, send_with_security_headers)


class RequestSizeLimitMiddleware:
    """Reject requests whose Content-Length or streamed body exceeds max_bytes."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        max_bytes: int,
        upload_max_bytes: int | None = None,
        upload_path_prefixes: tuple[str, ...] = ("/api/v1/attachments",),
    ) -> None:
        """Configure HTTP request body caps, with higher limits on attachment uploads."""
        self.app = app
        self.max_bytes = max_bytes
        self.upload_max_bytes = upload_max_bytes if upload_max_bytes is not None else max_bytes
        self.upload_path_prefixes = upload_path_prefixes

    def _limit_for_request(self, scope: Scope) -> int:
        """Use the upload size cap only on POST requests targeting attachment endpoints."""
        if scope.get("method", "").upper() == "POST":
            path = scope.get("path", "")
            if any(path.startswith(prefix) for prefix in self.upload_path_prefixes):
                return self.upload_max_bytes
        return self.max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Reject oversized requests via Content-Length or streamed chunk tracking."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = scope.get("state", {}).get("request_id")
        request_limit = self._limit_for_request(scope)
        headers = Headers(scope=scope)
        content_length_raw = headers.get("content-length")

        # Guard both Content-Length and streamed chunks because chunked uploads can omit the header.
        if content_length_raw is not None:
            try:
                content_length = int(content_length_raw)
            except ValueError:
                response = JSONResponse(
                    status_code=400,
                    content=build_error_payload(
                        request_id,
                        "INVALID_CONTENT_LENGTH",
                        "Invalid Content-Length header",
                    ),
                )
                await response(scope, receive, send)
                return

            if content_length > request_limit:
                response = self._payload_too_large_response(request_id, request_limit)
                await response(scope, receive, send)
                return

        bytes_received = 0
        response_started = False

        async def limited_receive() -> Message:
            nonlocal bytes_received
            message = await receive()
            if message["type"] == "http.request":
                bytes_received += len(message.get("body", b""))
                if bytes_received > request_limit:
                    raise _PayloadTooLargeError()
            return message

        async def tracked_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracked_send)
        except _PayloadTooLargeError:
            if not response_started:
                response = self._payload_too_large_response(request_id, request_limit)
                await response(scope, receive, send)

    def _payload_too_large_response(
        self,
        request_id: str | None,
        limit_bytes: int,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=413,
            content=build_error_payload(
                request_id,
                "PAYLOAD_TOO_LARGE",
                f"Request body exceeds maximum allowed size of {limit_bytes} bytes",
            ),
        )
