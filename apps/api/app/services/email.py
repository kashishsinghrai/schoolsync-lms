"""Email delivery abstraction with strict non-production adapter guards."""

from __future__ import annotations

import logging
import smtplib
import sys
from dataclasses import dataclass
from email.message import EmailMessage as MimeEmailMessage
from typing import Protocol
from urllib.parse import urlencode

from app.core.config import Settings

logger = logging.getLogger("schoolsync.email")


@dataclass(frozen=True, slots=True)
class EmailMessage:
    """Structured outbound email payload passed to configured EmailAdapter."""

    to_email: str
    subject: str
    body_text: str
    template_name: str


class EmailAdapter(Protocol):
    """Port interface for sending transactional emails."""

    def send(self, message: EmailMessage) -> None:
        """Dispatch an email message."""


class SMTPEmailAdapter:
    """Production SMTP email adapter with optional STARTTLS and auth."""

    def __init__(
        self,
        *,
        host: str,
        port: int,
        from_email: str,
        username: str | None = None,
        password: str | None = None,
        use_tls: bool = True,
    ) -> None:
        """Store SMTP server connection settings and optional credentials."""
        self.host = host
        self.port = port
        self.from_email = from_email
        self.username = username
        self.password = password
        self.use_tls = use_tls

    def send(self, message: EmailMessage) -> None:
        """Send an email over SMTP without logging secret contents."""
        mime_msg = MimeEmailMessage()
        mime_msg["From"] = self.from_email
        mime_msg["To"] = message.to_email
        mime_msg["Subject"] = message.subject
        mime_msg.set_content(message.body_text)

        with smtplib.SMTP(self.host, self.port, timeout=10) as client:
            if self.use_tls:
                client.starttls()
            if self.username and self.password:
                client.login(self.username, self.password)
            client.send_message(mime_msg)


class DevConsoleEmailAdapter:
    """Development-only adapter printing emails to local stderr; forbidden in prod/test."""

    def __init__(self, *, app_env: str) -> None:
        """Guard console email logging so it can only run when APP_ENV=development."""
        if app_env != "development":
            raise ValueError(
                "DevConsoleEmailAdapter may only be instantiated when APP_ENV=development."
            )
        self._app_env = app_env

    def send(self, message: EmailMessage) -> None:
        """Print outbound email to local dev stderr console (bypassing uvicorn log filters)."""
        if self._app_env != "development":
            raise RuntimeError("DevConsoleEmailAdapter cannot run outside development.")
        print(
            f"\n[DEV EMAIL] template={message.template_name} to={message.to_email}\n"
            f"Subject: {message.subject}\n{message.body_text}\n",
            file=sys.stderr,
            flush=True,
        )


class InMemoryTestEmailAdapter:
    """Test-only adapter capturing outbound emails in memory for assertions."""

    def __init__(self, *, app_env: str) -> None:
        """Guard the in-memory test email collector so it cannot run in production."""
        if app_env == "production":
            raise ValueError("InMemoryTestEmailAdapter is forbidden in production.")
        self.sent_messages: list[EmailMessage] = []

    def send(self, message: EmailMessage) -> None:
        """Capture outbound EmailMessage in memory without logging raw contents."""
        self.sent_messages.append(message)


def build_email_adapter(app_settings: Settings) -> EmailAdapter:
    """Construct the active EmailAdapter while enforcing production restrictions."""
    if app_settings.app_env == "production" and app_settings.email_backend != "smtp":
        raise ValueError(
            "APP_ENV=production requires EMAIL_BACKEND='smtp'; "
            "dev and test email backends are forbidden."
        )

    if app_settings.email_backend == "smtp":
        if not app_settings.smtp_host or not app_settings.smtp_from_email:
            raise ValueError("SMTP_HOST and SMTP_FROM_EMAIL must be set for smtp email backend.")
        return SMTPEmailAdapter(
            host=app_settings.smtp_host,
            port=app_settings.smtp_port,
            from_email=app_settings.smtp_from_email,
            username=app_settings.smtp_username,
            password=app_settings.smtp_password,
            use_tls=app_settings.smtp_use_tls,
        )

    if app_settings.email_backend == "test":
        return InMemoryTestEmailAdapter(app_env=app_settings.app_env)

    return DevConsoleEmailAdapter(app_env=app_settings.app_env)


def send_school_verification_email(
    adapter: EmailAdapter,
    *,
    app_settings: Settings,
    to_email: str,
    school_name: str,
    school_code: str,
    raw_token: str,
) -> None:
    """Build and dispatch the verification email for a newly registered school admin."""
    query = urlencode({"token": raw_token})
    verify_url = f"{app_settings.email_verification_base_url}?{query}"
    body_text = (
        f"Hello,\n\n"
        f"A SchoolSync LMS registration was created for {school_name} ({school_code}).\n"
        f"Verify your email within 24 hours by visiting:\n{verify_url}\n\n"
        f"If you did not initiate this request, you can ignore this message."
    )
    adapter.send(
        EmailMessage(
            to_email=to_email,
            subject=f"Verify SchoolSync registration for {school_code}",
            body_text=body_text,
            template_name="school_verification",
        )
    )


def send_invite_email(
    adapter: EmailAdapter,
    *,
    app_settings: Settings,
    to_email: str,
    school_name: str,
    school_code: str,
    role: str,
    raw_token: str,
) -> None:
    """Build and dispatch an onboarding invitation link without logging raw tokens."""
    base = app_settings.email_verification_base_url.rstrip("/")
    invite_base = (
        base.removesuffix("/verify-email") + "/accept-invite"
        if base.endswith("/verify-email")
        else base
    )
    query = urlencode({"token": raw_token})
    accept_url = f"{invite_base}?{query}"
    body_text = (
        f"Hello,\n\n"
        f"You have been invited as {role} at {school_name} ({school_code}).\n"
        f"Accept your invitation within 48 hours by visiting:\n{accept_url}\n\n"
        f"If you were not expecting this invitation, you can ignore this message."
    )
    adapter.send(
        EmailMessage(
            to_email=to_email,
            subject=f"Invitation to join {school_name} ({school_code}) on SchoolSync",
            body_text=body_text,
            template_name="onboarding_invite",
        )
    )


def send_password_reset_email(
    adapter: EmailAdapter,
    *,
    app_settings: Settings,
    to_email: str,
    school_name: str,
    school_code: str | None,
    role: str,
    raw_token: str,
) -> None:
    """Build and dispatch a self-service password reset link without logging raw tokens."""
    base = app_settings.email_verification_base_url.rstrip("/")
    reset_base = (
        base.removesuffix("/verify-email") + "/reset-password"
        if base.endswith("/verify-email")
        else base
    )
    query = urlencode({"token": raw_token})
    reset_url = f"{reset_base}?{query}"
    scope_label = f"{school_name} ({school_code})" if school_code else school_name
    body_text = (
        f"Hello,\n\n"
        f"A password reset was requested for your {role} account at {scope_label}.\n"
        f"Reset your password within 30 minutes by visiting:\n{reset_url}\n\n"
        f"If you did not request this, you can safely ignore this message."
    )
    adapter.send(
        EmailMessage(
            to_email=to_email,
            subject="Reset your SchoolSync password",
            body_text=body_text,
            template_name="password_reset",
        )
    )
