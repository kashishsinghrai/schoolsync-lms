# Phase 2 Requirements and Acceptance Criteria: Database and Authentication

## 1. Purpose and Scope

Phase 2 establishes the multi-tenant database foundation, platform governance, school email verification, onboarding flows, dual-client authentication (React web for administration and Flutter mobile for teachers, parents, and students), tenant and parent-child authorization boundaries, append-only parent consent history, and database-enforced immutable audit logging for SchoolSync LMS.

This phase covers schema, authentication, onboarding, security boundaries, and per-PR security tests only. Business feature endpoints for Attendance (the first vertical feature slice) are scheduled immediately after Phase 2, while foundational identity fields needed for attendance (such as `student_card_code` on student profiles) are included in the Phase 2 schema design.

## 2. User Roles

- `SUPER_ADMIN`: Platform-level operator (`school_id = NULL`). Reviews and approves, rejects, or suspends schools using school metadata and aggregate counts only. Cannot browse individual student, teacher, or parent PII.
- `SCHOOL_ADMIN`: Manages a single approved school via the React web portal (staff invites, student onboarding, parent linking, consents, assisted resets, and school oversight).
- `TEACHER`: Belongs to one school. Operates via the Flutter mobile app on assigned classes and students.
- `PARENT`: Belongs to one school. Accesses data strictly for their own actively linked children, manages append-only parental consent, and may trigger assisted password resets for already-activated linked children.
- `STUDENT`: Belongs to one school. Accesses their own learning, schedule, and attendance data. Supports accounts without personal email or phone numbers; student login never depends on unique email or phone. Requires at least an `8`-character password (`12` characters minimum for `SUPER_ADMIN`, `SCHOOL_ADMIN`, `TEACHER`, and `PARENT`).

## 3. Functional Requirements and Acceptance Criteria

### FR-1: Safe Platform Super Admin Bootstrap
- **Requirement:** The system must create the initial `SUPER_ADMIN` through an offline/CLI bootstrap command rather than an open HTTP signup endpoint.
- **Acceptance Criteria:**
  1. No public HTTP route allows registering a `SUPER_ADMIN`.
  2. Running the bootstrap CLI fails safely if a `SUPER_ADMIN` already exists unless an explicit recovery/override flag is used.
  3. Password meets minimum complexity rules and is hashed with Argon2id before storage.
  4. Bootstrap creates an `AuditLog` entry (`SUPER_ADMIN_BOOTSTRAPPED`).

### FR-2: School Registration, Admin Verification, Expiry, and Platform Approval
- **Requirement:** Any school may submit a registration request creating a school record and an initial `SCHOOL_ADMIN` account in a pending state, requiring verified admin email/identity within `24` hours before `SUPER_ADMIN` approval.
- **Acceptance Criteria:**
  1. `POST /api/v1/auth/register-school` creates a `School` (`status = PENDING_APPROVAL`, `verification_expires_at = now + 24h`) and an initial `SCHOOL_ADMIN` user (`email_verified_at = NULL`) atomically in one transaction, then dispatches a verification email via `EmailAdapter`.
  2. `schools.code` is unique only where `status <> 'REJECTED'`, so rejected or expired unverified school registrations do not permanently block a school code.
  3. `POST /api/v1/auth/verify-email` verifies the single-use hashed token before `24h` expiry and sets `email_verified_at` on the `SCHOOL_ADMIN` account, writing an `AuditLog` entry (`ADMIN_EMAIL_VERIFIED`).
  4. Unverified registrations whose `24h` window expires transition to `REJECTED` (automatically on expiry/re-registration of the code or via cleanup), freeing the `school_code`.
  5. Attempting to log in as any user belonging to a `PENDING_APPROVAL`, `REJECTED`, or `SUSPENDED` school fails with `403 Forbidden` (`SCHOOL_PENDING_APPROVAL`, `SCHOOL_REJECTED`, or `SCHOOL_SUSPENDED`).
  6. Registration writes an `AuditLog` entry (`SCHOOL_REGISTERED`).

### FR-3: Super Admin School Review and Approval (Least Privilege)
- **Requirement:** `SUPER_ADMIN` users inspect pending school registrations using school metadata and aggregate user counts only, and cannot approve a school until the school admin's email or identity is verified.
- **Acceptance Criteria:**
  1. Non-`SUPER_ADMIN` callers (including `SCHOOL_ADMIN`) receive `403 Forbidden` on platform school review endpoints.
  2. Platform endpoints return school metadata (including `admin_email_verified`) and aggregate counts (`total_admins`, `total_teachers`, `total_parents`, `total_students`) without exposing individual student, teacher, or parent PII rosters.
  3. `SUPER_ADMIN` receives `403 Forbidden` on school-level PII endpoints.
  4. Approving a school fails (`400 ADMIN_EMAIL_NOT_VERIFIED`) if the initial `SCHOOL_ADMIN` has `email_verified_at IS NULL`, unless a documented offline identity-verification reason is recorded (`identity_verified_note` audited in `AuditLog`).
  5. Approving a verified school transitions `PENDING_APPROVAL -> APPROVED`, sets `approved_by_id` and `approved_at`, and records an `AuditLog` entry (`SCHOOL_APPROVED`).
  6. Rejecting a school transitions `PENDING_APPROVAL -> REJECTED`, records `rejection_reason`, releases the school `code` for future non-rejected use, and writes an `AuditLog` entry (`SCHOOL_REJECTED`).
  7. Suspending an `APPROVED` school immediately blocks new logins, increments `token_version` for school users, revokes active refresh sessions for that school, and logs `SCHOOL_SUSPENDED`.

### FR-4: Multi-School / Multi-Role Identity and Role Onboarding
- **Requirement:** Non-student email and phone are unique per `(school_id, role)` (with a separate uniqueness rule for `SUPER_ADMIN`), student login never depends on unique email/phone, and one person can hold multiple roles in the same school or accounts across different schools.
- **Acceptance Criteria:**
  1. Non-student school roles (`SCHOOL_ADMIN`, `TEACHER`, `PARENT`) enforce unique `(school_id, role, email)` and `(school_id, role, phone)` where non-null. A Teacher who is also a Parent in the same school can hold both roles using the same email/phone as separate role-scoped user rows.
  2. Separate `SUPER_ADMIN` uniqueness enforces unique `email` and `phone` among `SUPER_ADMIN` rows (`school_id IS NULL`).
  3. `STUDENT` rows never enforce uniqueness on `email` or `phone` (supporting siblings sharing guardian contact info or students with `email = NULL` and `phone = NULL`).
  4. Students without email or phone are created by `SCHOOL_ADMIN` in a pending/unactivated state (`activated_at = NULL`) with a unique `(school_id, username)` (`admission_number`), a globally unique non-sequential `student_card_code` containing a random component, and a short typeable one-time activation code (`8` uppercase characters).
  5. `SCHOOL_ADMIN` may reissue a lost or locked activation code for an unactivated student; reissuing revokes all prior open activation invites for that student and records an `AuditLog` entry without logging the raw code.
  6. Activation codes are random, expiring (`7d`), single-use, HMAC-hashed at rest (`CODE_HASH_SECRET`), and permanently invalidated after `5` failed guesses (`attempt_count >= max_attempts`).
  7. During student activation, the submitted activation code must be verified **before** evaluating parental consent so consent status is never disclosed to code guessers, and a `403 CONSENT_REQUIRED` failure must not increment attempts or consume the activation code.
  8. Student activation requires satisfied `DATA_PROCESSING` parental consent from actively linked parents; missing or revoked consent blocks student activation (`403 CONSENT_REQUIRED`).
  9. Parents link to students in the same school via `ParentStudent`, enforced by composite `(school_id, id)` foreign keys at the database layer.

### FR-5: Dual-Client Login (React Web and Flutter Mobile)
- **Requirement:** Email/phone login requires `school_code` and `role` (verified by the server), student login uses `admission_number` or `student_card_code` plus password, and browser requests (`Origin` present) must never receive refresh tokens in JSON.
- **Acceptance Criteria:**
  1. Staff/Parent login (`SCHOOL_ADMIN`, `TEACHER`, `PARENT`) requires `school_code` + `role` + (`email` or `phone`) + `password`. The server queries `(school_id, role, email/phone)` and rejects invalid combinations (`401 INVALID_CREDENTIALS`); the client-provided `role` can never elevate privileges beyond the matched database row.
  2. Student login accepts `(school_code + admission_number + password)` OR `(student_card_code + password)`. Student login never relies on email or phone uniqueness.
  3. `SUPER_ADMIN` logs in via a dedicated platform login endpoint (`POST /api/v1/platform/auth/login`) without `school_code`.
  4. `student_card_code` is strictly an identifier; authentication always requires valid Argon2id password verification.
  5. Any request containing a browser `Origin` header **never** receives `refresh_token` in the JSON response body (even if it claims to be mobile). Browser clients receive the refresh token strictly in an `httpOnly`, `SameSite=Lax`, path-scoped cookie (`Secure` in production).
  6. Non-browser mobile clients (no `Origin` header and `X-Client-Platform: mobile`) receive both `access_token` and `refresh_token` in JSON for OS secure storage (`flutter_secure_storage`).
  7. Failed logins return generic `401 INVALID_CREDENTIALS`, increment per-account failure counters, and apply temporary lockouts without blocking shared school NAT IPs on normal traffic.

### FR-6: Token Refresh, 409 Grace Conflict, Immediate Invalidation, and Logout
- **Requirement:** Access tokens expire in `15` minutes and include `token_version` for immediate invalidation on password reset or `logout-all`; refresh tokens use one-way hashes only, return `409` on concurrent reuse within `10s` without revoking the family, and revoke the family after `10s`.
- **Acceptance Criteria:**
  1. Access JWTs embed `"tv": user.token_version`; protected routes verify `jwt.tv == user.token_version` so password resets and `logout-all` invalidate active access tokens immediately.
  2. Refresh tokens are stored only as SHA-256 hashes (no plaintext or encrypted/sealed refresh tokens stored in DB).
  3. When a `ROTATED` refresh token is reused within `10` seconds of rotation (`now() - revoked_at <= 10s`), the server returns **`409 Conflict` (`REFRESH_CONCURRENT_RETRY`)** without revoking the token family; clients maintain a single-flight refresh lock and retry with the latest token/cookie if `409` occurs.
  4. Replaying a revoked refresh token after `10` seconds (or any token revoked for logout/reset/theft) revokes the entire `family_id`, logs `TOKEN_REUSE_DETECTED`, and returns `401`.
  5. Refresh rate limiting is scoped **per session** (`family_id`), not per IP, so shared school Wi-Fi networks are never throttled.
  6. Browser `Origin` requests to `/refresh` never receive `refresh_token` in JSON and require allowed `Origin` validation.

### FR-7: Password Reset (Self-Service and Assisted for Activated Students)
- **Requirement:** Users with email can complete self-service password resets safely; `SCHOOL_ADMIN` and actively linked `PARENT` users can issue assisted resets only for already-activated students, with a dedicated student redemption endpoint.
- **Acceptance Criteria:**
  1. Public forgot-password requests accept `(school_code, role, email)`, always return a generic `200` message (anti-enumeration), and dispatch via `EmailAdapter` without returning or logging tokens in production.
  2. `SCHOOL_ADMIN` (own school) and an actively linked `PARENT` (`parent_students.status = ACTIVE` in the same school) may issue an assisted password reset **only if the student is already activated (`activated_at IS NOT NULL`)**. Unactivated students are rejected (`409 STUDENT_NOT_ACTIVATED`) so assisted reset cannot bypass activation consent.
  3. Assisted reset codes are short enough to type (`8` chars), random, single-use, expiring (`2` hours), HMAC-hashed at rest, and permanently burned after `5` failed verification attempts.
  4. Students redeem the code at **`POST /api/v1/auth/redeem-assisted-reset`** using `(school_code + admission_number)` or `student_card_code`, `reset_code`, and `new_password`.
  5. Issuing or redeeming a reset (and self-service resets) increments `users.token_version`, immediately revokes all active student refresh sessions, and writes an `AuditLog` entry inside the same transaction.

### FR-8: School Isolation and Parent-Child Ownership Checks
- **Requirement:** Tenant and parent-child isolation must be enforced both at the database constraint level (composite foreign keys) and in every FastAPI endpoint.
- **Acceptance Criteria:**
  1. Tenant-owned linking/child tables enforce composite foreign keys including `school_id` (`FOREIGN KEY (school_id, user_id) REFERENCES users (school_id, id)`), preventing cross-school linking in PostgreSQL itself.
  2. Server ignores any client-supplied `school_id` for non-`SUPER_ADMIN` callers.
  3. Cross-school or non-linked child lookups return `404 Not Found`.

### FR-9: Append-Only Parent Consent History and Multi-Parent Evaluation
- **Requirement:** Parental consent decisions form an append-only ledger enforced at both API and PostgreSQL trigger/privilege levels, evaluated across actively linked parents.
- **Acceptance Criteria:**
  1. `parent_consents` is append-only (`INSERT` and `SELECT` only; `UPDATE`, `DELETE`, and `TRUNCATE` are blocked by PostgreSQL triggers and DB user privileges).
  2. Only **actively linked parents** (`parent_students.status = ACTIVE` in the same school) count when evaluating consent.
  3. For any required `consent_type`, evaluate the **latest decision** (`created_at DESC, id DESC`) of **each** actively linked parent: **any** active parent whose latest decision is `REVOKED` blocks the action, and at least one active parent must have a latest decision of `GRANTED`.
  4. An `ADMIN_OFFLINE_FORM` entry submitted by `SCHOOL_ADMIN` must **never** override a `REVOKED` decision recorded personally by that parent (`MOBILE_APP` or `WEB_PORTAL`); only that parent personally recording a new `GRANTED` entry may restore their grant (`403 PARENT_REVOCATION_OVERRIDE_FORBIDDEN` otherwise).
  5. Student activation requires `DATA_PROCESSING` consent satisfied; card-scan attendance (`CARD_SCAN`) requires **both** `DATA_PROCESSING` and `ATTENDANCE_CARD` consents satisfied (`403 CONSENT_REQUIRED` otherwise).
  6. If `DATA_PROCESSING` consent becomes missing or `REVOKED` **after** student activation (either by direct revocation or unlinking the only granting parent), the server immediately bumps `token_version`, revokes active student refresh tokens (`CONSENT_REVOKED`), and blocks subsequent student login, refresh, and authenticated access (`403 CONSENT_REQUIRED`) while preserving historical consent, activation, enrollment, and audit records; a personal parent re-grant restores access without re-issuing an activation code. Revoking `ATTENDANCE_CARD` leaves portal access active while disabling `CARD_SCAN` attendance.
  7. Manual roster attendance (`ROSTER`) remains allowed when consent is missing or revoked and must be flagged `"consent_pending"` (`CONSENT_PENDING`).
  8. Every consent event writes an `AuditLog` entry in the same transaction.
  9. **Legal Review Flag:** Allowing manual roster attendance prior to parental consent, the multi-parent consent revocation precedence rule, and post-activation suspension with historical enrollment/audit retention require formal legal and privacy compliance review before onboarding real schools or real student data.

### FR-10: Database-Enforced Immutable Audit Logging and Least-Privilege DB Role
- **Requirement:** Audit logs and consent history must be protected against `UPDATE`, `DELETE`, `TRUNCATE`, and trigger-tampering at the database level.
- **Acceptance Criteria:**
  1. `audit_logs` and `parent_consents` have PostgreSQL `BEFORE UPDATE OR DELETE` (row-level) and `BEFORE TRUNCATE` (statement-level) triggers raising exceptions.
  2. Alembic migrations run under a privileged migration/table-owner role (`schoolsync_migrator`), while the running FastAPI application connects as a non-owner, least-privilege role (`schoolsync_app`) that has only `SELECT, INSERT` on `audit_logs` and `parent_consents` and cannot `TRUNCATE` or alter/disable triggers.
  3. Audit entries are written inside the same DB transaction as the event they record and never store plaintext secrets, passwords, or tokens.

## 4. Non-Functional and Security Requirements

- **NFR-1 (Password Hashing):** Argon2id only (`pwdlib[argon2]` / `argon2-cffi`).
- **NFR-2 (Database Access & Integrity):** SQLAlchemy 2 ORM / parameterized queries only, composite `school_id` foreign keys, non-owner runtime DB user (`schoolsync_app`), and PostgreSQL triggers blocking `UPDATE`, `DELETE`, and `TRUNCATE` on `audit_logs` and `parent_consents`.
- **NFR-3 (Rate Limiting):** `DatabaseRateLimiter` behind swappable `RateLimiter` interface: failed logins counted per account (`5` failures -> `15m` temporary lockout), high campus-safe per-IP ceiling (`200` failures / `15m`), and per-session refresh rate limit (never per-IP). Temporary lockouts only.
- **NFR-4 (Email Adapter Safety):** `dev` and `test` email adapters fail startup if configured when `APP_ENV == "production"`. Production never logs or returns raw tokens or codes.
- **NFR-5 (PR Quality & Security Tests):** Security tests targeting every new control ship in the **same PR** as each feature, alongside `ruff check .`, `pytest`, `pip-audit`, and `CHANGELOG.md` updates.

## 5. Locked Decisions Summary

1. **Identity & Multi-Role:** Non-student email/phone unique per `(school_id, role)` (`SUPER_ADMIN` separate); email/phone login requires `school_code` and `role`; student login uses `(school_code + admission_number)` or `student_card_code` + password without requiring unique email/phone.
2. **Concurrent Refresh:** Removed sealed/recoverable refresh tokens; reuse of a rotated token within `10s` returns `409 Conflict` without family revocation (clients use single-flight and retry with latest token); reuse after `10s` triggers full family theft revocation (`401`).
3. **School Registration & Expiry:** `schools.code` unique only where `status <> 'REJECTED'`; unverified registrations expire after `24h`, freeing the code; `SUPER_ADMIN` approval requires verified admin email/identity.
4. **Assisted Student Reset:** Allowed only for already-activated students (`activated_at IS NOT NULL`) by `SCHOOL_ADMIN` or actively linked `PARENT`, redeemed via `POST /api/v1/auth/redeem-assisted-reset`, always audited with immediate session + `token_version` invalidation.
5. **Consent Enforcement:** Activation requires `DATA_PROCESSING`; card scan requires `DATA_PROCESSING` + `ATTENDANCE_CARD`; evaluated across latest decisions of actively linked parents where any `REVOKED` blocks; manual roster allowed marked `"consent_pending"`; flagged for legal review.
6. **DB Immutability & Least Privilege:** `UPDATE`, `DELETE`, and `TRUNCATE` blocked by triggers on `audit_logs` and `parent_consents`; runtime FastAPI app runs as a non-owner DB user (`schoolsync_app`).
