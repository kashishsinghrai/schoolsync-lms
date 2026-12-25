# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- PR 2B platform governance, school registration, verification, and auth foundation:
  - Argon2id password hashing helper and `HS256` access JWT helpers (`sub`, `sid`, `role`, `tv`, `type`, `jti`, `iat`, `exp`), plus `get_current_user`, `require_super_admin`, `require_school_roles`, and school-status gate dependencies (`apps/api/app/core/security.py`, `apps/api/app/api/deps.py`).
  - Single-use `python -m app.cli bootstrap-super-admin` CLI with masked `getpass` prompt and `12`-character minimum password enforcement (`apps/api/app/cli.py`, `apps/api/app/services/bootstrap.py`).
  - `EmailAdapter` abstraction (`SMTPEmailAdapter`, `DevConsoleEmailAdapter`, `InMemoryTestEmailAdapter`) with hard `APP_ENV=production` startup guards, dev-only console token printing (`stderr` when `APP_ENV=development`), and token-free failure logging (`apps/api/app/services/email.py`).
  - Transactional `DatabaseRateLimiter` (`apps/api/app/services/rate_limit.py`) persisting attempt and cooldown counters across error responses, paired with trusted-proxy-only `X-Forwarded-For` IP resolution (`apps/api/app/core/network.py`).
  - Public `POST /api/v1/auth/register-school` and `POST /api/v1/auth/verify-email` (`410 VERIFICATION_EXPIRED`, lazy 24h expiry, race-safe `409 SCHOOL_CODE_TAKEN`, ordered row locking, post-commit email dispatch).
  - Metadata-only `SUPER_ADMIN` endpoints `GET /api/v1/platform/schools`, `POST /approve`, `POST /reject`, and `POST /suspend` with `SELECT ... FOR UPDATE` row locking and immediate `token_version` / refresh session revocation on suspension.
  - Real PostgreSQL concurrency, row-locking, rate-limit persistence, CLI, and security integration tests (`apps/api/tests/test_pr2b_super_admin_approval.py`).
- Phase 2 database schema for `schools`, `users`, `student_profiles`, `parent_students`, `parent_consents`, `email_verification_tokens`, `invites`, `refresh_tokens`, `password_reset_tokens`, `auth_rate_limits`, and `audit_logs` via SQLAlchemy 2 models and initial Alembic migration (`0001_phase2_auth_schema`).
- Multi-tenant composite `(school_id, *_id)` foreign keys, partial unique indexes (`uq_schools_code_active`, `uq_users_school_role_email`, `uq_users_school_role_phone`, `uq_users_super_admin_email`, `uq_users_super_admin_phone`, `uq_users_school_username`), and PostgreSQL append-only immutability triggers (`UPDATE`, `DELETE`, `TRUNCATE`) on `audit_logs` and `parent_consents`.
- Least-privilege PostgreSQL role separation (`MIGRATION_DATABASE_URL` / `schoolsync_migrator` table owner vs non-owner runtime `DATABASE_URL` / `schoolsync_app`) with repeatable local-only role bootstrap script `apps/api/scripts/init_db_roles.py` enforcing non-production, local loopback host, protected bootstrap role, and `schoolsync_*` database guards.
- Co-transactional `record_audit_log` helper with recursive credential/token snapshot redaction (`apps/api/app/services/audit.py`).
- Real PostgreSQL security and schema integrity test suite (`apps/api/tests/test_db_schema_security.py`) executed as `schoolsync_app` against dedicated `schoolsync_test`, plus bootstrap guard unit tests (`apps/api/tests/test_init_db_roles.py`).
- Phase 2 authentication, RBAC, multi-tenancy, parental consent, and audit requirements and technical design documents (`docs/phase-2-auth-requirements.md`, `docs/phase-2-auth-design.md`).
- Phase 1 FastAPI API skeleton (`apps/api`) with Pydantic settings, security middleware, central error handling, SQLAlchemy 2 / Alembic wiring, and `apps/web` React landing shell.

### Changed
- Removed static development database password fallback from test configuration and added placeholder environment variables in `apps/api/.env.example`.
- Updated `apps/api/app/core/errors.py` to redact password/token input values from validation error payloads and added pinned `argon2-cffi` and `PyJWT` dependencies plus `JWT_SECRET_KEY` / `EMAIL_BACKEND` / `TRUSTED_PROXIES` placeholders in `apps/api/.env.example`.
- Added `pip-audit` to `apps/api/requirements-dev.txt` for pre-PR vulnerability scanning.
