"""Argon2id password hashing, JWT access token helpers, and SHA-256 token hashing."""

from __future__ import annotations

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

import jwt
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from jwt import InvalidTokenError

from app.core.config import Settings
from app.core.errors import AppError
from app.models.enums import UserRole
from app.models.user import User

MIN_PRIVILEGED_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 128

_PASSWORD_HASHER = PasswordHasher(type=Type.ID)
# Precomputed in memory so unknown accounts execute the same Argon2id CPU work as known ones.
_DUMMY_PASSWORD_HASH = _PASSWORD_HASHER.hash("timing-safe-dummy-verification-secret")


@dataclass(frozen=True, slots=True)
class AccessTokenClaims:
    """Validated claims decoded from an access JWT."""

    user_id: uuid.UUID
    school_id: uuid.UUID | None
    role: UserRole
    token_version: int
    jti: uuid.UUID


def validate_password_length(
    password: str,
    *,
    min_length: int = MIN_PRIVILEGED_PASSWORD_LENGTH,
) -> str:
    """Enforce password length boundaries and reject whitespace-only values."""
    if not password or not password.strip():
        raise ValueError("Password cannot be empty or whitespace only.")
    if len(password) < min_length:
        raise ValueError(f"Password must be at least {min_length} characters long.")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise ValueError(f"Password must not exceed {MAX_PASSWORD_LENGTH} characters.")
    return password


def hash_password(plain_password: str, *, min_length: int = MIN_PRIVILEGED_PASSWORD_LENGTH) -> str:
    """Hash a validated password with Argon2id."""
    validated = validate_password_length(plain_password, min_length=min_length)
    return _PASSWORD_HASHER.hash(validated)


def verify_password(plain_password: str, password_hash: str | None) -> bool:
    """Verify a plaintext password against an Argon2id hash without raising."""
    if not plain_password or not password_hash:
        return False
    try:
        return _PASSWORD_HASHER.verify(password_hash, plain_password)
    except (VerifyMismatchError, InvalidHashError, VerificationError):
        return False


def verify_dummy_password(plain_password: str) -> None:
    """Execute Argon2id verification against a dummy hash for timing parity."""
    verify_password(plain_password, _DUMMY_PASSWORD_HASH)


def hash_token(raw_token: str) -> str:
    """Return lowercase hex SHA-256 digest matching CHAR(64) database columns."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_opaque_token() -> tuple[str, str]:
    """Generate a high-entropy URL-safe opaque token and its SHA-256 digest."""
    raw_token = secrets.token_urlsafe(32)
    return raw_token, hash_token(raw_token)


def generate_verification_token() -> tuple[str, str]:
    """Generate a high-entropy URL-safe verification token and its SHA-256 digest."""
    return generate_opaque_token()


def _require_jwt_secret(app_settings: Settings) -> str:
    """Validate that a real, sufficiently long JWT secret key is configured."""
    secret = app_settings.jwt_secret_key
    if not secret or secret.startswith("CHANGE_ME") or len(secret.encode("utf-8")) < 32:
        raise RuntimeError(
            "JWT_SECRET_KEY must be set to a random secret of at least 32 bytes."
        )
    return secret


def create_access_token(
    *,
    user: User,
    app_settings: Settings,
    now: datetime | None = None,
) -> tuple[str, int]:
    """Mint a signed HS256 access JWT carrying sub, sid, role, tv, type, jti, iat, exp."""
    secret = _require_jwt_secret(app_settings)
    issued_at = int((now or datetime.now(UTC)).timestamp())
    expires_in = app_settings.access_token_expire_minutes * 60
    payload = {
        "sub": str(user.id),
        "sid": str(user.school_id) if user.school_id is not None else None,
        "role": user.role.value,
        "tv": user.token_version,
        "type": "access",
        "jti": str(uuid.uuid4()),
        "iat": issued_at,
        "exp": issued_at + expires_in,
    }
    encoded = jwt.encode(payload, secret, algorithm="HS256")
    return encoded, expires_in


def decode_access_token(token: str, app_settings: Settings) -> AccessTokenClaims:
    """Verify HS256 access JWT signature and required claims."""
    secret = _require_jwt_secret(app_settings)
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            options={"require": ["sub", "role", "tv", "type", "jti", "iat", "exp"]},
        )
    except InvalidTokenError as exc:
        raise AppError(
            401,
            "INVALID_TOKEN",
            "Invalid or expired authentication token",
        ) from exc

    if "sid" not in payload or payload.get("type") != "access":
        raise AppError(401, "INVALID_TOKEN", "Invalid or missing authentication token claims")

    raw_tv = payload.get("tv")
    if isinstance(raw_tv, bool) or not isinstance(raw_tv, int) or raw_tv < 1:
        raise AppError(401, "INVALID_TOKEN", "Invalid token version claim")

    try:
        user_id = uuid.UUID(str(payload["sub"]))
        jti = uuid.UUID(str(payload["jti"]))
        raw_sid = payload["sid"]
        school_id = uuid.UUID(str(raw_sid)) if raw_sid is not None else None
        role = UserRole(str(payload["role"]))
    except (ValueError, KeyError) as exc:
        raise AppError(401, "INVALID_TOKEN", "Malformed authentication token claims") from exc

    if (role == UserRole.SUPER_ADMIN and school_id is not None) or (
        role != UserRole.SUPER_ADMIN and school_id is None
    ):
        raise AppError(401, "INVALID_TOKEN", "Invalid tenant claim for role")

    return AccessTokenClaims(
        user_id=user_id,
        school_id=school_id,
        role=role,
        token_version=raw_tv,
        jti=jti,
    )
