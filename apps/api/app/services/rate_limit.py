"""Database-backed rate limiter persisting counters in independent transactions."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.auth import AuthRateLimit
from app.models.enums import RateLimitScope


@dataclass(frozen=True, slots=True)
class RateLimitRule:
    """Window and temporary cooldown policy for an auth endpoint and partition scope."""

    endpoint: str
    scope: RateLimitScope
    max_attempts: int
    window_seconds: int
    lockout_seconds: int


REGISTER_SCHOOL_ACCOUNT_RULE = RateLimitRule(
    endpoint="register_school",
    scope=RateLimitScope.ACCOUNT,
    max_attempts=5,
    window_seconds=900,
    lockout_seconds=900,
)
REGISTER_SCHOOL_IP_RULE = RateLimitRule(
    endpoint="register_school",
    scope=RateLimitScope.IP,
    max_attempts=30,
    window_seconds=900,
    lockout_seconds=900,
)
VERIFY_EMAIL_IP_RULE = RateLimitRule(
    endpoint="verify_email",
    scope=RateLimitScope.IP,
    max_attempts=30,
    window_seconds=900,
    lockout_seconds=900,
)
LOGIN_ACCOUNT_RULE = RateLimitRule(
    endpoint="login",
    scope=RateLimitScope.ACCOUNT,
    max_attempts=5,
    window_seconds=900,
    lockout_seconds=900,
)
# High campus-safe IP ceiling avoids locking out shared school Wi-Fi/NAT during login peaks.
LOGIN_IP_RULE = RateLimitRule(
    endpoint="login",
    scope=RateLimitScope.IP,
    max_attempts=200,
    window_seconds=900,
    lockout_seconds=900,
)
# Scoped strictly per token family so shared school networks never throttle refresh calls.
REFRESH_SESSION_RULE = RateLimitRule(
    endpoint="refresh",
    scope=RateLimitScope.SESSION,
    max_attempts=12,
    window_seconds=60,
    lockout_seconds=60,
)
ACCEPT_INVITE_IP_RULE = RateLimitRule(
    endpoint="accept_invite",
    scope=RateLimitScope.IP,
    max_attempts=200,
    window_seconds=900,
    lockout_seconds=900,
)
ACCEPT_INVITE_TOKEN_RULE = RateLimitRule(
    endpoint="accept_invite",
    scope=RateLimitScope.ACCOUNT,
    max_attempts=10,
    window_seconds=900,
    lockout_seconds=900,
)
ACTIVATE_STUDENT_IP_RULE = RateLimitRule(
    endpoint="activate_student",
    scope=RateLimitScope.IP,
    max_attempts=200,
    window_seconds=900,
    lockout_seconds=900,
)
ACTIVATE_STUDENT_ACCOUNT_RULE = RateLimitRule(
    endpoint="activate_student",
    scope=RateLimitScope.ACCOUNT,
    max_attempts=10,
    window_seconds=900,
    lockout_seconds=900,
)
FORGOT_PASSWORD_IP_RULE = RateLimitRule(
    endpoint="forgot_password",
    scope=RateLimitScope.IP,
    max_attempts=200,
    window_seconds=900,
    lockout_seconds=900,
)
FORGOT_PASSWORD_ACCOUNT_RULE = RateLimitRule(
    endpoint="forgot_password",
    scope=RateLimitScope.ACCOUNT,
    max_attempts=5,
    window_seconds=900,
    lockout_seconds=900,
)
RESET_PASSWORD_IP_RULE = RateLimitRule(
    endpoint="reset_password",
    scope=RateLimitScope.IP,
    max_attempts=200,
    window_seconds=900,
    lockout_seconds=900,
)
REDEEM_RESET_IP_RULE = RateLimitRule(
    endpoint="redeem_reset",
    scope=RateLimitScope.IP,
    max_attempts=200,
    window_seconds=900,
    lockout_seconds=900,
)
REDEEM_RESET_ACCOUNT_RULE = RateLimitRule(
    endpoint="redeem_reset",
    scope=RateLimitScope.ACCOUNT,
    max_attempts=10,
    window_seconds=900,
    lockout_seconds=900,
)


class RateLimiter(Protocol):
    """Swappable rate limiter interface backed by PostgreSQL in Phase 2."""

    def enforce(self, *, rule: RateLimitRule, raw_key: str) -> None:
        """Increment and enforce attempt limit for the key, raising 429 on exceedance."""

    def check_not_locked(self, *, rule: RateLimitRule, raw_key: str) -> None:
        """Raise 429 if key currently has an active cooldown lockout."""

    def record_failure(self, *, rule: RateLimitRule, raw_key: str) -> None:
        """Increment failed-attempt counter and apply cooldown once threshold is reached."""

    def reset(self, *, rule: RateLimitRule, raw_key: str) -> None:
        """Clear attempt counter and lockout for the bucket (e.g. on successful login)."""


def _raise_rate_limited(retry_after: int) -> None:
    raise AppError(
        429,
        "TOO_MANY_REQUESTS",
        "Too many attempts; temporary cooldown active.",
        details={"retry_after": retry_after},
        headers={"Retry-After": str(retry_after)},
    )


class DatabaseRateLimiter:
    """Row-locked PostgreSQL rate limiter persisting counters independently of route TXs.

    Using a separate short session prevents failed HTTP responses (e.g. 401/403/409)
    or route rollbacks from erasing recorded brute-force attempt counters.
    """

    def __init__(self, session_factory: Callable[[], Session]) -> None:
        """Store the session factory used for isolated rate-limit transactions."""
        self._session_factory = session_factory

    @staticmethod
    def _hash_key(raw_key: str) -> str:
        return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()

    @staticmethod
    def _upsert_and_lock(
        rl_session: Session,
        *,
        scope: RateLimitScope,
        bucket_key: str,
        endpoint: str,
        now: datetime,
    ) -> AuthRateLimit:
        """Create bucket if missing without race errors, then lock row FOR UPDATE."""
        insert_stmt = (
            pg_insert(AuthRateLimit)
            .values(
                scope=scope,
                bucket_key=bucket_key,
                endpoint=endpoint,
                attempt_count=0,
                window_started_at=now,
                locked_until=None,
                updated_at=now,
            )
            .on_conflict_do_nothing(
                constraint="uq_auth_rate_limits_bucket",
            )
        )
        rl_session.execute(insert_stmt)
        return rl_session.execute(
            select(AuthRateLimit)
            .where(
                AuthRateLimit.scope == scope,
                AuthRateLimit.bucket_key == bucket_key,
                AuthRateLimit.endpoint == endpoint,
            )
            .with_for_update()
        ).scalar_one()

    @staticmethod
    def _increment_in_window(
        row: AuthRateLimit,
        *,
        rule: RateLimitRule,
        now: datetime,
    ) -> None:
        window_expired = now >= (
            row.window_started_at + timedelta(seconds=rule.window_seconds)
        )
        lock_expired = row.locked_until is not None and row.locked_until <= now
        if window_expired or lock_expired:
            row.attempt_count = 1
            row.window_started_at = now
            row.locked_until = None
        else:
            row.attempt_count += 1
        row.updated_at = now

    def enforce(self, *, rule: RateLimitRule, raw_key: str) -> None:
        """Check cooldown and persist incremented counter in an isolated committed TX."""
        bucket_key = self._hash_key(raw_key)
        now = datetime.now(UTC)
        blocked_retry_after: int | None = None

        with self._session_factory() as rl_session:
            with rl_session.begin():
                row = self._upsert_and_lock(
                    rl_session,
                    scope=rule.scope,
                    bucket_key=bucket_key,
                    endpoint=rule.endpoint,
                    now=now,
                )
                if row.locked_until is not None and row.locked_until > now:
                    blocked_retry_after = max(
                        1,
                        int((row.locked_until - now).total_seconds()),
                    )
                else:
                    self._increment_in_window(row, rule=rule, now=now)
                    if row.attempt_count > rule.max_attempts:
                        row.locked_until = now + timedelta(seconds=rule.lockout_seconds)
                        blocked_retry_after = rule.lockout_seconds

        if blocked_retry_after is not None:
            _raise_rate_limited(blocked_retry_after)

    def check_not_locked(self, *, rule: RateLimitRule, raw_key: str) -> None:
        """Verify bucket is not in a cooldown lockout without incrementing its counter."""
        bucket_key = self._hash_key(raw_key)
        now = datetime.now(UTC)
        with self._session_factory() as rl_session:
            locked_until = rl_session.execute(
                select(AuthRateLimit.locked_until).where(
                    AuthRateLimit.scope == rule.scope,
                    AuthRateLimit.bucket_key == bucket_key,
                    AuthRateLimit.endpoint == rule.endpoint,
                )
            ).scalar_one_or_none()
        if locked_until is not None and locked_until > now:
            retry_after = max(1, int((locked_until - now).total_seconds()))
            _raise_rate_limited(retry_after)

    def record_failure(self, *, rule: RateLimitRule, raw_key: str) -> None:
        """Increment failed-attempt counter in a committed TX and lock after max_attempts."""
        bucket_key = self._hash_key(raw_key)
        now = datetime.now(UTC)
        with self._session_factory() as rl_session:
            with rl_session.begin():
                row = self._upsert_and_lock(
                    rl_session,
                    scope=rule.scope,
                    bucket_key=bucket_key,
                    endpoint=rule.endpoint,
                    now=now,
                )
                if row.locked_until is not None and row.locked_until > now:
                    return
                self._increment_in_window(row, rule=rule, now=now)
                if row.attempt_count >= rule.max_attempts:
                    row.locked_until = now + timedelta(seconds=rule.lockout_seconds)

    def reset(self, *, rule: RateLimitRule, raw_key: str) -> None:
        """Reset attempt count and clear cooldown for the bucket on successful login."""
        bucket_key = self._hash_key(raw_key)
        now = datetime.now(UTC)
        with self._session_factory() as rl_session:
            with rl_session.begin():
                row = rl_session.execute(
                    select(AuthRateLimit)
                    .where(
                        AuthRateLimit.scope == rule.scope,
                        AuthRateLimit.bucket_key == bucket_key,
                        AuthRateLimit.endpoint == rule.endpoint,
                    )
                    .with_for_update()
                ).scalar_one_or_none()
                if row is not None:
                    row.attempt_count = 0
                    row.window_started_at = now
                    row.locked_until = None
                    row.updated_at = now
