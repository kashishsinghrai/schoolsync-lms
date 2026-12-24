# Phase 2 Requirements and Acceptance Criteria: Database and Authentication

## 1. Purpose and Scope

Phase 2 establishes the multi-tenant database foundation, platform governance, school email verification, onboarding flows, dual-client authentication (React web for administration and Flutter mobile for teachers, parents, and students), tenant and parent-child authorization boundaries, append-only parent consent history, and database-enforced immutable audit logging for SchoolSync LMS.

This phase covers schema, authentication, onboarding, security boundaries, and per-PR security tests only. Business feature endpoints for Attendance (the first vertical feature slice) are scheduled immediately after Phase 2, while foundational identity fields needed for attendance (such as `student_card_code` on student profiles) are included in the Phase 2 schema design.

## 2. User Roles

- `SUPER_ADMIN`: Platform-level operator (`school_id = NULL`). Reviews and approves, rejects, or suspends schools using school metadata and aggregate counts only. Cannot browse individual student, teacher, or parent PII.
- `SCHOOL_ADMIN`: Manages a single approved school via the React web portal (staff invites, student onboarding, parent linking, consents, assisted resets, and school oversight).
- `TEACHER`: Belongs to one school. Operates via the Flutter mobile app on assigned classes and students.
- `PARENT`: Belongs to one school. Accesses data strictly for their own actively linked children, manages append-only parental consent, and may trigger assisted password resets for their linked children.
- `STUDENT`: Belongs to one school. Accesses their own learning, schedule, and attendance data. Supports accounts without personal email or phone numbers; student login never depends on unique email or phone.

## 3. Functional Requirements and Acceptance Criteria

### FR-1: Safe Platform Super Admin Bootstrap
- **Requirement:** The system must create the initial `SUPER_ADMIN` through an offline/CLI bootstrap command rather than an open HTTP signup endpoint.
- **Acceptance Criteria:**
  1. No public HTTP route allows registering a `SUPER_ADMIN`.
  2. Running the bootstrap CLI fails safely if a `SUPER_ADMIN` already exists unless an explicit recovery/override flag is used.
  3. Password meets minimum complexity rules and is hashed with Argon2id before storage.
  4. Bootstrap creates an `AuditLog` entry (`SUPER_ADMIN_BOOTSTRAPPED`).

### FR-2: School Registration, Admin Verification, and Platform Approval
- **Requirement:** Any school may submit a registration request creating a school record and an initial `SCHOOL_ADMIN` account in a pending state, requiring verified admin email/identity before a `SUPER_ADMIN` can approve the school.
- **Acceptance Criteria:**
  1. `POST /api/v1/auth/register-school` creates a `School` with `status = PENDING_APPROVAL` and an initial `SCHOOL_ADMIN` user (`email_verified_at = NULL`) atomically in one database transaction, then dispatches a verification email via `EmailAdapter`.
  2. Duplicate school codes or conflicting `(school_id, email)` identifiers return `409 Conflict` without partial inserts.
  3. `POST /api/v1/auth/verify-email` verifies the single-use hashed token and sets `email_verified_at` on the `SCHOOL_ADMIN` account, writing an `AuditLog` entry (`ADMIN_EMAIL_VERIFIED`).
  4. Attempting to log in as any user belonging to a `PENDING_APPROVAL`, `REJECTED`, or `SUSPENDED` school fails with `403 Forbidden` and an explicit error code (`SCHOOL_PENDING_APPROVAL`, `SCHOOL_REJECTED`, or `SCHOOL_SUSPENDED`).
  5. Registration writes an `AuditLog` entry (`SCHOOL_REGISTERED`).

### FR-3: Super Admin School Review and Approval (Least Privilege)
- **Requirement:** `SUPER_ADMIN` users inspect pending school registrations using school metadata and aggregate user counts only, and cannot approve a school until the school admin's email or identity is verified.
- **Acceptance Criteria:**
  1. Non-`SUPER_ADMIN` callers (including `SCHOOL_ADMIN`) receive `403 Forbidden` on platform school review endpoints.
  2. Platform endpoints return school metadata (including `admin_email_verified`) and aggregate counts (`total_admins`, `total_teachers`, `total_parents`, `total_students`) without exposing individual student, teacher, or parent PII rosters.
  3. `SUPER_ADMIN` receives `403 Forbidden` on school-level PII endpoints.
  4. Approving a school fails (`400 ADMIN_EMAIL_NOT_VERIFIED`) if the initial `SCHOOL_ADMIN` has `email_verified_at IS NULL`, unless a documented offline identity-verification reason is recorded (`identity_verified_note` audited in `AuditLog`).
  5. Approving a verified school transitions `PENDING_APPROVAL -> APPROVED`, sets `approved_by_id` and `approved_at`, and records an `AuditLog` entry (`SCHOOL_APPROVED`).
  6. Rejecting a school transitions `PENDING_APPROVAL -> REJECTED`, records `rejection_reason`, and writes an `AuditLog` entry (`SCHOOL_REJECTED`).
  7. Suspending an `APPROVED` school immediately blocks new logins, increments `token_version` (or marks school inactive), revokes active refresh sessions for that school, and logs `SCHOOL_SUSPENDED`.

### FR-4: Multi-School / Multi-Role Identity and Role Onboarding
- **Requirement:** Email and phone are unique **per school** (with a separate uniqueness rule for `SUPER_ADMIN`), student login never depends on unique email/phone, and approved `SCHOOL_ADMIN` users can onboard staff, parents, and contact-less students.
- **Acceptance Criteria:**
  1. The same person may hold separate accounts in two different schools (`School A` and `School B`) using the same email or phone; login disambiguates via required `school_code` (or globally unique `student_card_code`).
  2. `STUDENT` rows do not enforce uniqueness on `email` or `phone` (supporting siblings sharing a guardian contact or students with `email = NULL` and `phone = NULL`).
  3. Non-student school roles (`SCHOOL_ADMIN`, `TEACHER`, `PARENT`) enforce unique `(school_id, email)` and `(school_id, phone)` where non-null; `SUPER_ADMIN` enforces separate uniqueness on `email` and `phone` among `SUPER_ADMIN` rows.
  4. Students without email or phone are created by `SCHOOL_ADMIN` with a unique `(school_id, username)` (`admission_number`), a globally unique non-sequential `student_card_code` containing a random component, and a short typeable one-time activation code (`8` uppercase characters).
  5. Activation and assisted reset codes are random, expiring, single-use, HMAC-hashed at rest, and permanently invalidated after `5` failed guesses (`attempt_count >= max_attempts`).
  6. Student activation requires `GRANTED` parental consent (`DATA_PROCESSING`); missing consent blocks activation (`403 CONSENT_REQUIRED`).
  7. Parents link to students in the same school via `ParentStudent`, enforced by composite `(school_id, id)` foreign keys at the database layer.

### FR-5: Dual-Client Login (React Web and Flutter Mobile)
- **Requirement:** Users authenticate with `school_code` + identifier + password (or `student_card_code` + password), and browser requests (`Origin` present) must never receive refresh tokens in JSON.
- **Acceptance Criteria:**
  1. School login accepts `school_code` + (`email`, `phone`, or `admission_number`) + `password`, OR `student_card_code` + `password`. `SUPER_ADMIN` uses a dedicated platform login endpoint without `school_code`.
  2. `student_card_code` is strictly an identifier; authentication always requires valid password verification against Argon2id hash.
  3. If the client sends an optional `requested_role`, the backend rejects login if `requested_role != user.role` (`403 ROLE_MISMATCH`).
  4. Any request containing a browser `Origin` header **never** receives `refresh_token` in the JSON response body (even if it claims to be mobile). Browser clients receive the refresh token strictly in an `httpOnly`, `SameSite=Lax`, path-scoped cookie (`Secure` in production).
  5. Non-browser mobile clients (no `Origin` header and `X-Client-Platform: mobile`) receive both `access_token` and `refresh_token` in JSON for OS secure storage (`flutter_secure_storage`).
  6. Failed logins return generic `401 INVALID_CREDENTIALS`, increment per-account failure counters, and apply temporary lockouts when limits are reached without locking out shared school NAT IPs prematurely.

### FR-6: Token Refresh, Grace Window, Rotation, Immediate Invalidation, and Logout
- **Requirement:** Access tokens expire in `15` minutes and include `token_version` for immediate revocation on password reset or `logout-all`; refresh tokens rotate safely under concurrency and detect replay theft.
- **Acceptance Criteria:**
  1. Access JWTs embed `"tv": user.token_version`; protected routes verify `jwt.tv == user.token_version` so password resets and `logout-all` invalidate active access tokens immediately.
  2. Refresh tokens are stored only as SHA-256 hashes and rotated on every `/refresh`.
  3. Concurrent refresh calls are prevented on clients via single-flight request coalescing AND handled safely on the server using a short grace window (`10` seconds) for recently `ROTATED` tokens without triggering false `REUSE_DETECTED` logouts.
  4. Replaying a revoked refresh token outside the grace window (or exceeding the bounded grace retry count) revokes the entire `family_id`, logs `TOKEN_REUSE_DETECTED`, and returns `401`.
  5. Refresh rate limiting is scoped **per session** (`family_id`), not per IP, so shared school Wi-Fi networks are never throttled.
  6. Browser `Origin` requests to `/refresh` never receive `refresh_token` in JSON and require allowed `Origin` validation.

### FR-7: Password Reset
- **Requirement:** Users with email can complete self-service password resets safely; `SCHOOL_ADMIN` and actively linked `PARENT` users can issue assisted resets for students.
- **Acceptance Criteria:**
  1. Public forgot-password requests accept `school_code` + `email`, always return a generic `200` message (anti-enumeration), and use `EmailAdapter` without returning or logging tokens in production.
  2. `SCHOOL_ADMIN` (own school) and an actively linked `PARENT` (`parent_students.status = ACTIVE` in the same school) may issue an assisted student password reset (`POST .../reset-password`).
  3. Assisted reset codes are short enough to type (`8` chars), random, single-use, expiring (`2` hours), HMAC-hashed at rest, and invalidated after `5` failed verification attempts.
  4. Every password reset (self-service or assisted) increments `users.token_version`, immediately revokes all active student refresh sessions, and writes an `AuditLog` entry inside the same transaction.

### FR-8: School Isolation and Parent-Child Ownership Checks
- **Requirement:** Tenant and parent-child isolation must be enforced both at the database constraint level (composite foreign keys) and in every FastAPI endpoint.
- **Acceptance Criteria:**
  1. Tenant-owned linking/child tables enforce composite foreign keys including `school_id` (`FOREIGN KEY (school_id, user_id) REFERENCES users (school_id, id)`), preventing cross-school linking in PostgreSQL itself.
  2. Server ignores any client-supplied `school_id` for non-`SUPER_ADMIN` callers.
  3. Cross-school or non-linked child lookups return `404 Not Found`.

### FR-9: Append-Only Parent Consent History and Enforcement
- **Requirement:** Parental consent decisions form an append-only ledger enforced at both API and PostgreSQL trigger levels, gating student activation and card-scan attendance.
- **Acceptance Criteria:**
  1. `parent_consents` is append-only (each `GRANTED` or `REVOKED` action inserts a new row; `UPDATE` and `DELETE` are blocked by a PostgreSQL trigger).
  2. Current consent state is resolved from the latest row (`created_at DESC, id DESC`).
  3. Only an actively linked `PARENT` (or `SCHOOL_ADMIN` recording signed offline paper consent with audit metadata) can append a consent row.
  4. Without latest consent == `GRANTED`, student account activation and `CARD_SCAN` attendance are blocked (`403 CONSENT_REQUIRED`).
  5. Manual roster attendance (`ROSTER`) remains allowed while consent is missing/revoked and is explicitly flagged `"consent_pending"`.
  6. Every consent event writes an `AuditLog` entry in the same transaction.
  7. **Legal Review Flag:** Allowing manual roster attendance prior to parental consent requires formal legal and privacy review before onboarding real schools or real student data.

### FR-10: Database-Enforced Immutable Audit Logging
- **Requirement:** Audit logs must be append-only in both application code and PostgreSQL triggers.
- **Acceptance Criteria:**
  1. `audit_logs` has a PostgreSQL `BEFORE UPDATE OR DELETE` trigger raising an exception on any mutation or deletion attempt.
  2. Audit entries are written inside the same DB transaction as the event they record and never store plaintext secrets, passwords, or tokens.

## 4. Non-Functional and Security Requirements

- **NFR-1 (Password Hashing):** Argon2id only (`pwdlib[argon2]` / `argon2-cffi`).
- **NFR-2 (Database Access & Integrity):** SQLAlchemy 2 ORM / parameterized queries only, composite `school_id` foreign keys, and PostgreSQL triggers protecting `audit_logs` and `parent_consents`.
- **NFR-3 (Rate Limiting):** `DatabaseRateLimiter` behind swappable `RateLimiter` interface: failed logins counted per account (`5` failures -> `15m` temporary lockout), high campus-safe per-IP ceiling (`200` failures / `15m`), and per-session refresh rate limit (never per-IP). Temporary lockouts only.
- **NFR-4 (Email Adapter Safety):** `dev` and `test` email adapters fail startup if configured when `APP_ENV == "production"`. Production never logs or returns raw tokens or codes.
- **NFR-5 (PR Quality & Security Tests):** Security tests targeting every new control must ship in the **same PR** as each feature, alongside `ruff check .`, `pytest`, `pip-audit`, and `CHANGELOG.md` updates.

## 5. Locked Decisions Summary

- **Q1 & Identity:** Per-school email/phone uniqueness (separate `SUPER_ADMIN` rule); school login takes `school_code`; student login supports `(school_code + admission_number + password)` and `(student_card_code + password)` without unique student email/phone; same person in two schools uses separate per-school accounts.
- **Q2:** Both `SCHOOL_ADMIN` and actively linked `PARENT` may trigger assisted student password resets (audited, increments `token_version`, revokes all student sessions).
- **Q3:** Missing consent blocks student activation and card attendance; manual roster attendance allowed marked `"consent_pending"` (flagged for legal review). Consent history is append-only.
- **Q4:** `SUPER_ADMIN` sees school metadata + aggregate counts only, and approval requires verified school admin email/identity.
- **Q5:** Globally unique non-sequential CSPRNG `student_card_code` prefixed by `school.code`.
- **Q6:** DB-backed rate limiter behind swappable interface: failed login by account + high campus-safe per-IP limit, refresh limit per session (not per IP), temporary lockouts only.
- **Q7 & Tokens:** `EmailAdapter` with hard production guard against dev/test backends; `token_version` for immediate access token revocation; short grace window + client single-flight for concurrent refresh; browser `Origin` never receives refresh tokens in JSON.
