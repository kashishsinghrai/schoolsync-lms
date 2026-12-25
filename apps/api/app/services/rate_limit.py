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


class RateLimiter(Protocol):
    """Swappable rate limiter interface backed by PostgreSQL in Phase 2."""

    def enforce(self, *, rule: RateLimitRule, raw_key: str) -> None:
        """Increment and enforce attempt limit for the key, raising 429 on exceedance."""


class DatabaseRateLimiter:
    """Row-locked PostgreSQL rate limiter that persists counters independently of route TXs."""

    def __init__(self, session_factory: Callable[[], Session]) -> None:
        self._session_factory = session_factory

    @staticmethod
    def _hash_key(raw_key: str) -> str:
        return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()

    def enforce(self, *, rule: RateLimitRule, raw_key: str) -> None:
        """Check cooldown and persist incremented counter in an isolated committed TX."""
        bucket_key = self._hash_key(raw_key)
        now = datetime.now(UTC)
        blocked_retry_after: int | None = None

        with self._session_factory() as rl_session:
            with rl_session.begin():
                insert_stmt = (
                    pg_insert(AuthRateLimit)
                    .values(
                        scope=rule.scope,
                        bucket_key=bucket_key,
                        endpoint=rule.endpoint,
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

                row = rl_session.execute(
                    select(AuthRateLimit)
                    .where(
                        AuthRateLimit.scope == rule.scope,
                        AuthRateLimit.bucket_key == bucket_key,
                        AuthRateLimit.endpoint == rule.endpoint,
                    )
                    .with_for_update()
                ).scalar_one()

                if row.locked_until is not None and row.locked_until > now:
                    blocked_retry_after = max(
                        1,
                        int((row.locked_until - now).total_seconds()),
                    )
                else:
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

                    if row.attempt_count > rule.max_attempts:
                        row.locked_until = now + timedelta(seconds=rule.lockout_seconds)
                        blocked_retry_after = rule.lockout_seconds

        if blocked_retry_after is not None:
            raise AppError(
                429,
                "TOO_MANY_REQUESTS",
                "Too many attempts; temporary cooldown active.",
                details={"retry_after": blocked_retry_after},
                headers={"Retry-After": str(blocked_retry_after)},
            )
