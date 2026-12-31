"""Unit tests for system health, middleware headers, CORS, size limits, and error handlers."""

import logging
import re
import secrets
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.core.config import Settings
from app.core.errors import AppError
from app.db.base import Base
from app.main import create_app


def test_health_endpoint_exact_response(client: TestClient) -> None:
    """Health endpoint returns exact minimal JSON status payload."""
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"ok": True}


def test_request_id_generated_and_echoed(client: TestClient) -> None:
    """Middleware generates valid UUIDs and replaces malformed incoming X-Request-Id values."""
    generated_res = client.get("/api/v1/health")
    generated_id = generated_res.headers.get("X-Request-Id")
    assert generated_id is not None
    UUID(generated_id)

    custom_res = client.get("/api/v1/health", headers={"X-Request-Id": "client-trace-42"})
    assert custom_res.headers.get("X-Request-Id") == "client-trace-42"

    invalid_res = client.get("/api/v1/health", headers={"X-Request-Id": "bad id with spaces!"})
    replaced_id = invalid_res.headers.get("X-Request-Id")
    assert replaced_id is not None
    assert replaced_id != "bad id with spaces!"
    UUID(replaced_id)


def test_security_headers_present(client: TestClient, test_settings: Settings) -> None:
    """Baseline security headers appear on every response and HSTS only in production."""
    res = client.get("/api/v1/health")
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["X-Frame-Options"] == "DENY"
    assert res.headers["Referrer-Policy"] == "no-referrer"
    assert res.headers["Permissions-Policy"] == "geolocation=(), microphone=(), camera=()"
    assert res.headers["Cache-Control"] == "no-store"
    assert "Strict-Transport-Security" not in res.headers

    prod_settings = test_settings.model_copy(
        update={
            "app_env": "production",
            "email_backend": "smtp",
            "smtp_host": "smtp.example.test",
            "smtp_from_email": "noreply@example.test",
            "jwt_secret_key": secrets.token_urlsafe(32),
        }
    )
    prod_app = create_app(prod_settings)
    with TestClient(prod_app) as prod_client:
        prod_res = prod_client.get("/api/v1/health")
        assert (
            prod_res.headers["Strict-Transport-Security"]
            == "max-age=31536000; includeSubDomains"
        )


def test_cors_allows_configured_origin_only(client: TestClient) -> None:
    """CORS headers echo only explicitly allowlisted origins."""
    allowed = client.get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
    assert allowed.headers.get("Access-Control-Allow-Origin") == "http://localhost:5173"

    blocked = client.get("/api/v1/health", headers={"Origin": "https://evil.example.com"})
    assert blocked.headers.get("Access-Control-Allow-Origin") is None


def test_404_returns_uniform_json_error(client: TestClient) -> None:
    """Unknown routes return the standardized JSON error envelope."""
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "NOT_FOUND"
    assert body["error"]["message"] == "Route not found"
    assert body["request_id"] == response.headers.get("X-Request-Id")


def test_central_error_handlers(
    test_settings: Settings,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """AppError, validation errors, and uncaught exceptions map to sanitized JSON envelopes."""
    caplog.set_level(logging.ERROR)
    app = create_app(test_settings)

    class SampleBody(BaseModel):
        count: int

    @app.get("/api/v1/_test/app-error")
    def trigger_app_error() -> None:
        raise AppError(409, "CONFLICT", "Duplicate record", {"field": "code"})

    @app.get("/api/v1/_test/boom")
    def trigger_unexpected_error() -> None:
        raise RuntimeError(
            "sensitive internal traceback detail [parameters: {'student_card_code': 'SCH-9999'}]"
        )

    @app.post("/api/v1/_test/validate")
    def trigger_validation(payload: SampleBody) -> dict[str, int]:
        return {"count": payload.count}

    with TestClient(app, raise_server_exceptions=False) as local_client:
        app_err = local_client.get("/api/v1/_test/app-error")
        assert app_err.status_code == 409
        assert app_err.json()["error"] == {
            "code": "CONFLICT",
            "message": "Duplicate record",
            "details": {"field": "code"},
        }

        val_err = local_client.post("/api/v1/_test/validate", json={"count": "not-an-int"})
        assert val_err.status_code == 422
        assert val_err.json()["error"]["code"] == "VALIDATION_ERROR"
        assert isinstance(val_err.json()["error"]["details"], list)

        boom_err = local_client.get("/api/v1/_test/boom")
        assert boom_err.status_code == 500
        assert boom_err.json()["error"]["code"] == "INTERNAL_SERVER_ERROR"
        assert "sensitive internal traceback detail" not in boom_err.text
        assert boom_err.headers.get("X-Request-Id") == boom_err.json()["request_id"]

    # Confirm 500 error log preserves file:function:line stack location without exc text/values.
    assert "error_type=RuntimeError" in caplog.text
    assert re.search(
        r"tests/test_health\.py:trigger_unexpected_error:\d+",
        caplog.text,
    )
    assert "sensitive internal traceback detail" not in caplog.text
    assert "SCH-9999" not in caplog.text
    assert "student_card_code" not in caplog.text


def test_request_size_limit_rejects_oversized_payload(test_settings: Settings) -> None:
    """Middleware rejects request payloads exceeding configured max_request_bytes with 413."""
    small_limit_settings = test_settings.model_copy(update={"max_request_bytes": 32})
    app = create_app(small_limit_settings)

    @app.post("/api/v1/_test/echo")
    async def echo(payload: dict[str, str]) -> dict[str, str]:
        return payload

    with TestClient(app) as local_client:
        oversized = {"text": "x" * 100}
        response = local_client.post("/api/v1/_test/echo", json=oversized)

        assert response.status_code == 413
        body = response.json()
        assert body["success"] is False
        assert body["error"]["code"] == "PAYLOAD_TOO_LARGE"
        assert response.headers.get("X-Request-Id") is not None
        assert response.headers.get("X-Content-Type-Options") == "nosniff"


def test_database_url_normalization_and_registered_metadata() -> None:
    """PostgreSQL URLs normalize to psycopg driver and ORM metadata registers all tables."""
    import app.models  # noqa: F401

    normalized = Settings(
        database_url="postgresql://user:pass@localhost:5432/schoolsync_db",
        db_check_on_startup=False,
    )
    assert normalized.database_url.startswith("postgresql+psycopg://")
    expected_tables = {
        "schools",
        "users",
        "student_profiles",
        "parent_students",
        "parent_consents",
        "email_verification_tokens",
        "invites",
        "refresh_tokens",
        "password_reset_tokens",
        "auth_rate_limits",
        "audit_logs",
        "academic_years",
        "classes",
        "sections",
        "student_enrolments",
        "teacher_section_assignments",
        "attendance_sessions",
        "attendance_records",
        "subjects",
        "section_subject_assignments",
        "calendar_events",
        "syllabus_chapters",
        "syllabus_topics",
        "learning_resources",
        "lesson_checks",
        "ai_generation_logs",
        "homework_assignments",
        "homework_submissions",
        "doubt_threads",
        "doubt_messages",
        "question_bank_items",
        "quizzes",
        "quiz_questions",
        "quiz_attempts",
        "question_papers",
        "question_paper_items",
        "assessments",
        "student_marks",
        "report_card_notes",
        "fee_structures",
        "student_fee_invoices",
        "fee_payments",
        "parent_concerns",
        "concern_updates",
        "school_trust_slas",
        "mind_maps",
        "prediction_model_papers",
    }
    assert expected_tables == set(Base.metadata.tables.keys())
