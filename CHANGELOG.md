# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- PR 3C daily attendance marking, card scans, corrections, session lock/unlock, and daily reports:
  - Added Alembic migration `0003_tz_cutoff_monotonic_guard` (`schools.teacher_cutoff_floor_date` and `attendance_sessions.teacher_edit_deadline_at`) and clamped updates in `update_school_timezone` so switching `schools.timezone` westward never reopens expired dates or extends existing teacher edit windows (`apps/api/alembic/versions/0003_tz_cutoff_monotonic_guard.py`, `apps/api/app/models/school.py`, `apps/api/app/models/attendance.py`, `apps/api/app/services/academic_setup.py`).
  - Added `GET /sections/{section_id}/attendance`, `POST /sections/{section_id}/attendance/roster`, `POST /sections/{section_id}/attendance/card-scan`, and `PATCH /attendance/records/{record_id}` for both assigned `TEACHER` and `SCHOOL_ADMIN` routes, plus `POST /school/attendance/sessions/{session_id}/lock|unlock` and `GET /school/attendance/reports/daily` (`apps/api/app/schemas/attendance.py`, `apps/api/app/services/attendance.py`, `apps/api/app/api/v1/teacher.py`, `apps/api/app/api/v1/school_attendance.py`, `apps/api/app/api/v1/router.py`).
  - Enforced explicit `NOT_MARKED` reads (never fabricated as `ABSENT`), atomic `ROSTER` saves preserving matching existing/card marks and failing `409 ATTENDANCE_CONFLICT` with conflicting student details, strict `submit=true` completeness (`400 INCOMPLETE_ROSTER_SUBMISSION`), canonical-hash idempotent retries vs `409 IDEMPOTENCY_CONFLICT`, `User` `FOR UPDATE` locking blocking card scans during concurrent consent revocation (`403 CONSENT_REQUIRED` + `CARD_SCAN_BLOCKED_CONSENT` audit), mandatory `SCHOOL_ADMIN` reasons past cutoff/locked (including first-time marks), optimistic `expected_version` checks (`409 ATTENDANCE_VERSION_CONFLICT`), and full `AuditLog` trails.
  - Added PostgreSQL security, concurrency, monotonic cutoff, and role/cross-school/unassigned-teacher integration tests (`apps/api/tests/test_pr3c_attendance_marking.py`) and extended `apps/api/scripts/smoke_test.py`.
- PR 3B academic setup, date-bounded enrolments, teacher assignments, and teacher roster APIs:
  - Added `GET/PATCH /api/v1/school/settings/timezone` validating IANA timezone identifiers via `zoneinfo`, plus paginated CRUD and current-year switching for `academic_years`, `classes`, and `sections` (`apps/api/app/schemas/academic.py`, `apps/api/app/services/academic_setup.py`, `apps/api/app/api/v1/school_academic.py`).
  - Added paginated section enrolment, atomic same-year transfer, and withdrawal endpoints (`/api/v1/school/sections/{section_id}/enrolments`, `/api/v1/school/enrolments/{enrolment_id}/transfer`, `/withdraw`), enforcing deterministic row locks, mapping PostgreSQL uniqueness/GiST overlap conflicts cleanly to `409`, rejecting transfers/withdrawals that would orphan attendance on or after `effective_date` (`409 ENROLMENT_ATTENDANCE_CONFLICT` with `earliest_allowed_date`), and cleanly handling transfers on an enrolment's own `start_date` (`apps/api/app/services/enrolments.py`).
  - Added teacher section assignment/unassignment endpoints and `GET /api/v1/teacher/sections` + `GET /api/v1/teacher/sections/{section_id}/roster` returning paginated date-effective academic and consent flags with zero student email/phone PII (`403` for unassigned own-school teachers, `404` cross-school) (`apps/api/app/api/v1/teacher.py`, `apps/api/app/services/consent.py`).
  - Recorded `AuditLog` entries on every academic setup, timezone, enrolment, transfer, withdrawal, and teacher assignment mutation, and added PostgreSQL role, cross-school, unassigned-teacher, attendance-conflict, and concurrency tests (`apps/api/tests/test_pr3b_academic_setup.py`) plus smoke test coverage (`apps/api/scripts/smoke_test.py`).

### Changed
- Enabled Ruff docstring (`D`) and security (`S`) rule sets in `apps/api/pyproject.toml` with documented exceptions only for conflicting PEP 257 pairs (`D203`, `D213`) and pytest `assert`s (`tests/*.py` `S101`).
- Replaced runtime `assert` statements across `app/services/`, `scripts/init_db_roles.py`, and `scripts/smoke_test.py` with explicit exception checks so invariants hold under `python -O`, added missing docstrings and per-line documented `# noqa` exceptions, generated runtime test passwords in `tests/test_pr2*.py`, and added header comments across `apps/api/alembic/script.py.mako` and `apps/web` source/config files.
- Added a `secret-scan` job to `.github/workflows/ci.yml` running pinned `gitleaks` `v8.30.1` across full git history and checked-out files, with `.gitleaksignore` and prose cleanup in `docs/phase-3-attendance-design.md` covering the single historical `b4619df` false positive.

### Documentation
- Added clear module docstrings, helper docstrings, and inline rationale comments across backend services, core security/transport modules, Alembic migrations, and tests (explaining lock hierarchies, transaction boundaries, rate-limit persistence, and consent/token gates) with zero runtime behavior changes.

### Fixed
- Normalized direct-peer IPv6 client addresses canonically in `extract_client_ip` (`apps/api/app/core/network.py`) and deterministic RFC 5952 IPv6 test expectations in `test_rate_limits_persist_on_failure_and_ignore_untrusted_xff` (`apps/api/tests/test_pr2b_super_admin_approval.py`) to eliminate leading-zero IPv6 bucket mismatches under rate limiting.

### Changed
- Updated `.github/workflows/ci.yml` workflow actions to `actions/checkout@v7` and `actions/setup-python@v7` to adopt Node.js 24-compatible runner versions.

### Added
- PR 3A Phase 3 academic and daily attendance schema foundation:
  - Added validated school timezone column (`schools.timezone`, default `Asia/Kolkata`) plus Phase 3 SQLAlchemy 2 models and Alembic migration `0002_phase3_attendance_schema` for `academic_years`, `classes`, `sections`, `student_enrolments`, `teacher_section_assignments`, `attendance_sessions`, and `attendance_records` (`apps/api/app/models/academic.py`, `apps/api/app/models/attendance.py`, `apps/api/app/models/school.py`, `apps/api/alembic/versions/0002_phase3_attendance_schema.py`).
  - Enabled PostgreSQL trusted extension `btree_gist` cleanly under `schoolsync_migrator` to enforce `EXCLUDE USING gist` non-overlapping date intervals (`ex_student_enrolments_no_overlap`) per `(school_id, academic_year_id, student_id)`, plus composite foreign keys binding enrolments/sessions to section `academic_year_id`, binding records to session `(section_id, attendance_date)`, and `UNIQUE (school_id, student_id, attendance_date)` across sections, along with least-privilege runtime grants for `schoolsync_app`.
  - Updated `docs/phase-3-attendance-requirements.md` and `docs/phase-3-attendance-design.md` with the GiST enrolment overlap constraint and PR 3B transfer/withdrawal existing-attendance guard.
  - Added PostgreSQL schema integrity, composite FK, GiST exclusion, and runtime-role grant tests (`apps/api/tests/test_pr3a_attendance_schema.py`).
- PR 2E self-service password reset, assisted student reset, and redacted audit log endpoints:
  - Added `POST /api/v1/auth/forgot-password` and `POST /api/v1/auth/reset-password` with uniform 200 enumeration-safe responses, dummy Argon2id timing work, duplicate sibling email protection, 30-minute expiring SHA-256 tokens, session revocation, and `token_version` invalidation (`apps/api/app/services/password_reset.py`, `apps/api/app/api/v1/auth.py`).
  - Added assisted student password reset issuance (`POST /api/v1/school/students/{student_id}/reset-password` and `POST /api/v1/parent/children/{student_id}/reset-password`) and `POST /api/v1/auth/redeem-assisted-reset`, enforcing activation, `DATA_PROCESSING` consent, immediate session revocation, 2-hour expiry, and 5-attempt locking with PostgreSQL row locking (`apps/api/app/api/v1/school.py`, `apps/api/app/api/v1/parent.py`).
  - Added `GET /api/v1/school/audit-logs` (tenant-scoped, paginated, filtered, sensitive key redaction) and `GET /api/v1/platform/audit-logs` (`SUPER_ADMIN` metadata-only with strict non-PII allowlist) (`apps/api/app/services/audit_query.py`, `apps/api/app/api/v1/platform/audit_logs.py`).
  - Added PR 2E PostgreSQL security/concurrency tests (`apps/api/tests/test_pr2e_password_reset_audit.py`) and extended `apps/api/scripts/smoke_test.py` for end-to-end verification.
- PR 2D onboarding, parent-student linking, append-only consent ledger, and consent-gated activation:
  - Enforced `CODE_HASH_SECRET` startup, CI, and `.env.example` validation (`>= 32` bytes, non-placeholder) for HMAC-SHA256 hashing of short `8`-char activation codes (`apps/api/app/core/config.py`, `apps/api/app/core/security.py`, `apps/api/app/main.py`, `.github/workflows/ci.yml`).
  - Added `POST /api/v1/school/invites` and `POST /api/v1/auth/accept-invite` supporting `SCHOOL_ADMIN`, `TEACHER`, `PARENT`, and consent-gated `STUDENT` onboarding.
  - Added pending contact-less student creation (`POST /api/v1/school/students`) with globally unique non-sequential `student_card_code` (`<SCHOOL_CODE>-<8-char-CSPRNG>`) and admin code reissue (`POST /api/v1/school/students/{student_id}/reissue-activation-code`).
  - Added `ParentStudent` linking/revocation endpoints (`/api/v1/school/students/{student_id}/parents*`), parent child/consent endpoints (`/api/v1/parent/children*`), and school admin offline consent ledger endpoints (`/api/v1/school/students/{student_id}/consents`) enforcing that `ADMIN_OFFLINE_FORM` can never override a personal parent revocation (`403 PARENT_REVOCATION_OVERRIDE_FORBIDDEN`).
  - Implemented `POST /api/v1/auth/activate-student` verifying the HMAC activation code strictly before checking `DATA_PROCESSING` consent (never disclosing consent state to guessers or burning codes on `403 CONSENT_REQUIRED`), plus immediate token/session revocation when `DATA_PROCESSING` consent is revoked post-activation.
  - Extended local smoke test (`apps/api/scripts/smoke_test.py`) and added PostgreSQL integration/security/concurrency tests (`apps/api/tests/test_pr2d_onboarding_consent.py`).
- Startup configuration guard, auth smoke test, and GitHub Actions CI:
  - Enforced non-placeholder 32+ byte `JWT_SECRET_KEY` validation at API startup (`create_app` / `lifespan` in `apps/api/app/main.py` via `Settings.validate_jwt_secret` in `apps/api/app/core/config.py`) so invalid keys fail immediately at boot instead of returning 500 on login.
  - Added local-only, non-production auth flow smoke test targeting `SCHOOLSYNC_TEST_DATABASE_URL` with ephemeral CSPRNG passwords and zero token printing (`apps/api/scripts/smoke_test.py`), plus unit/subprocess verification (`apps/api/tests/test_startup_config.py`).
  - Added GitHub Actions workflow running `ruff check .`, `pip-audit`, and `pytest -v` against PostgreSQL on pull requests and pushes to `main` (`.github/workflows/ci.yml`).
- PR 2C dual-client authentication, session rotation, and platform login:
  - `POST /api/v1/auth/login` (role-scoped email/phone login requiring `school_code` and `role`, and student `admission_number` or `student_card_code` + password login) and `POST /api/v1/platform/auth/login` for `SUPER_ADMIN` (`apps/api/app/api/v1/auth.py`, `apps/api/app/api/v1/platform/auth.py`, `apps/api/app/services/auth_sessions.py`).
  - `POST /api/v1/auth/refresh` with hash-only `RefreshToken` rotation, `10s` concurrent retry grace window (`409 REFRESH_CONCURRENT_RETRY` without family kill), and post-`10s` / post-logout family theft revocation (`401 TOKEN_REUSE_DETECTED` + `AuditLog`).
  - `POST /api/v1/auth/logout`, `POST /api/v1/auth/logout-all` (bumping `token_version` and revoking active sessions), and `GET /api/v1/auth/me`.
  - Strict browser `Origin` and double-submit CSRF cookie/header protection (`apps/api/app/core/transport.py`), ensuring browser `Origin` requests never receive `refresh_token` in JSON while allowing same-origin non-production `/docs` Swagger login and `BearerAuth` authorization.
  - Per-account (`5` failures / `15m`) and campus-safe per-IP (`200` / `15m`) login rate limits (with reset on successful login), per-session (`family_id`, `12` / `1m`) refresh rate limit, and Argon2id dummy-hash verification for unknown-account timing parity.
  - PostgreSQL security, CSRF, timing-parity, rate-limit, Swagger `/docs` authorize, and concurrent refresh tests (`apps/api/tests/test_pr2c_auth_tokens_login.py`).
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
