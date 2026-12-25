"""Email delivery abstraction with strict non-production adapter guards."""

from __future__ import annotations

import logging
import smtplib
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
    """Development-only adapter that refuses production/test execution and never logs tokens."""

    def __init__(self, *, app_env: str) -> None:
        if app_env != "development":
            raise ValueError(
                "DevConsoleEmailAdapter may only be instantiated when APP_ENV=development."
            )

    def send(self, message: EmailMessage) -> None:
        """Record sanitized delivery metadata only (never log raw tokens or body content)."""
        logger.info(
            "Dev email delivery handled locally (template=%s, to=%s)",
            message.template_name,
            message.to_email,
        )


class InMemoryTestEmailAdapter:
    """Test-only adapter capturing outbound emails in memory for assertions."""

    def __init__(self, *, app_env: str) -> None:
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
