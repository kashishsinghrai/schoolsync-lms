# Phase 2 Requirements and Acceptance Criteria: Database and Authentication

## 1. Purpose and Scope

Phase 2 establishes the multi-tenant database foundation, platform governance, onboarding flows, dual-client authentication (React web for administration and Flutter mobile for teachers, parents, and students), tenant and parent-child authorization boundaries, parent consent tracking, and immutable audit logging for SchoolSync LMS.

This phase covers schema, authentication, onboarding, security boundaries, and security tests only. Business feature endpoints for Attendance (the first vertical feature slice) are scheduled immediately after Phase 2, while foundational identity fields needed for attendance (such as `student_card_code` on student profiles) are included in the Phase 2 schema design.

## 2. User Roles

- `SUPER_ADMIN`: Platform-level operator (`school_id = NULL`). Reviews and approves, rejects, or suspends schools using school metadata and aggregate counts only. Cannot browse individual student, teacher, or parent PII.
- `SCHOOL_ADMIN`: Manages a single approved school via the React web portal (staff invites, student onboarding, parent linking, consents, assisted resets, and school oversight).
- `TEACHER`: Belongs to one school. Operates via the Flutter mobile app on assigned classes and students.
- `PARENT`: Belongs to one school. Accesses data strictly for their own actively linked children, manages parental consent, and may trigger assisted password resets for their linked children.
- `STUDENT`: Belongs to one school. Accesses their own learning, schedule, and attendance data. Supports accounts with or without personal email or phone numbers.

## 3. Functional Requirements and Acceptance Criteria

### FR-1: Safe Platform Super Admin Bootstrap
- **Requirement:** The system must create the initial `SUPER_ADMIN` through an offline/CLI bootstrap command rather than an open HTTP signup endpoint.
- **Acceptance Criteria:**
  1. No public HTTP route allows registering a `SUPER_ADMIN`.
  2. Running the bootstrap CLI fails safely if a `SUPER_ADMIN` already exists unless an explicit recovery/override flag is used.
  3. Password meets minimum complexity rules and is hashed with Argon2id before storage.
  4. Bootstrap creates an `AuditLog` entry (`SUPER_ADMIN_BOOTSTRAPPED`).

### FR-2: School Registration Pending Platform Approval
- **Requirement:** Any school may submit a registration request creating a school record and an initial `SCHOOL_ADMIN` account in a pending state, which cannot be used until approved by a `SUPER_ADMIN`.
- **Acceptance Criteria:**
  1. `POST /api/v1/auth/register-school` creates a `School` with `status = PENDING_APPROVAL` and an initial `SCHOOL_ADMIN` user atomically in one database transaction.
  2. Duplicate school codes or conflicting login identifiers return `409 Conflict` without partial inserts.
  3. Attempting to log in as a user belonging to a `PENDING_APPROVAL`, `REJECTED`, or `SUSPENDED` school fails with `403 Forbidden` and an explicit error code (`SCHOOL_PENDING_APPROVAL`, `SCHOOL_REJECTED`, or `SCHOOL_SUSPENDED`).
  4. Registration writes an `AuditLog` entry (`SCHOOL_REGISTERED`).

### FR-3: Super Admin School Review and Approval (Least Privilege)
- **Requirement:** `SUPER_ADMIN` users inspect pending school registrations using school metadata and aggregate user counts only, and approve, reject, or suspend schools.
- **Acceptance Criteria:**
  1. Non-`SUPER_ADMIN` callers (including `SCHOOL_ADMIN`) receive `403 Forbidden` on platform school review endpoints.
  2. Platform endpoints return school metadata and aggregate counts (`total_admins`, `total_teachers`, `total_parents`, `total_students`) without exposing individual student, teacher, or parent PII rosters.
  3. `SUPER_ADMIN` receives `403 Forbidden` on school-level PII endpoints.
  4. Approving a school transitions `PENDING_APPROVAL -> APPROVED`, sets `approved_by_id` and `approved_at`, and records an `AuditLog` entry (`SCHOOL_APPROVED`).
  5. Rejecting a school transitions `PENDING_APPROVAL -> REJECTED`, records `rejection_reason`, and writes an `AuditLog` entry (`SCHOOL_REJECTED`).
  6. Suspending an `APPROVED` school immediately blocks new logins and revokes active refresh sessions for that school.

### FR-4: Role Onboarding (Teachers, Parents, and Students Without Email or Phone)
- **Requirement:** Approved `SCHOOL_ADMIN` users can onboard additional admins, teachers, parents, and students, including students who have no personal email or phone number.
- **Acceptance Criteria:**
  1. Admins, teachers, parents, and contact-enabled students can be invited via time-limited, single-use SHA-256 hashed invite tokens dispatched via the configured email adapter.
  2. Students without an email or phone are created by `SCHOOL_ADMIN` with a unique school-scoped `username` (`admission_number`), a globally unique non-sequential `student_card_code` containing a random component, and a one-time hashed activation code.
  3. Unactivated users cannot log in until they accept their invite or complete activation by setting their password.
  4. Student activation requires active parental consent (`GRANTED` `DATA_PROCESSING` consent); missing consent blocks student activation (`403 CONSENT_REQUIRED`).
  5. Parents can be linked to one or more students in the same school via `ParentStudent`, preventing cross-school linking at the database and service layers.

### FR-5: Dual-Client Login (React Web and Flutter Mobile)
- **Requirement:** Users authenticate with valid credentials, receive a short-lived access token and rotating refresh token appropriate to their client type, and cannot spoof roles or school membership.
- **Acceptance Criteria:**
  1. Login accepts email, phone, `(school_code + admission_number)`, or `student_card_code` plus password.
  2. `student_card_code` is strictly an identifier; authentication always requires valid password verification against Argon2id hash.
  3. If the client sends an optional `requested_role` (from a role-selection UI), the backend rejects login if `requested_role != user.role` (`403 ROLE_MISMATCH`). The backend never uses `requested_role` to grant privileges.
  4. Web clients (`X-Client-Platform: web`) receive the refresh token in an `httpOnly`, `SameSite=Lax`, path-scoped cookie (`Secure` in production) and the access token in the JSON response body.
  5. Mobile clients (`X-Client-Platform: mobile`) receive both `access_token` and `refresh_token` in the JSON response body for storage in OS secure storage (`flutter_secure_storage`).
  6. Failed login attempts do not reveal whether the identifier or password was wrong (generic `401 INVALID_CREDENTIALS`) and are subject to temporary DB-backed rate-limit lockouts by both account and IP.

### FR-6: Token Refresh, Rotation, Theft Detection, and Logout
- **Requirement:** Access tokens expire quickly (`15` minutes); refresh tokens rotate on every use, detect replay attacks, and can be revoked on logout.
- **Acceptance Criteria:**
  1. Refresh tokens are stored in PostgreSQL only as SHA-256 hashes, never plaintext.
  2. Calling `/refresh` with a valid active token marks that token revoked (`replaced_by_id` set) and issues a new token in the same `family_id`.
  3. Replaying an already-revoked refresh token immediately revokes all active tokens in that `family_id`, logs `TOKEN_REUSE_DETECTED` to `AuditLog`, and returns `401`.
  4. `/logout` revokes the caller's current token family and clears web cookies; `/logout-all` revokes all active refresh token families for the user.

### FR-7: Password Reset
- **Requirement:** Users with email can request and complete self-service password resets safely; students (including those without email/phone) can have passwords reset by their `SCHOOL_ADMIN` or an actively linked `PARENT`.
- **Acceptance Criteria:**
  1. Public forgot-password requests always return a generic `200` message regardless of whether the email exists (anti-enumeration), and use the configured email adapter without returning or logging tokens in production.
  2. Reset tokens are random, single-use, SHA-256 hashed in DB, and expire within `30` minutes.
  3. `SCHOOL_ADMIN` (for students in their own school) and an actively linked `PARENT` (`parent_students.status = ACTIVE` in the same school) may trigger an assisted student password reset.
  4. Every assisted or self-service password reset writes an `AuditLog` entry (`PASSWORD_RESET` / `ASSISTED_RESET_ISSUED`) and immediately revokes all active refresh token families for the student.

### FR-8: School Isolation and Parent-Child Ownership Checks
- **Requirement:** Every authenticated endpoint enforces school tenant boundaries and parent-child linkage strictly on the server.
- **Acceptance Criteria:**
  1. Server ignores any client-supplied `school_id` in headers, query params, or JSON bodies for non-`SUPER_ADMIN` users; `school_id` comes solely from verified user/token context.
  2. Accessing a record ID belonging to another school returns `404 Not Found` (preventing cross-tenant ID enumeration).
  3. A `PARENT` user can only view, consent for, or reset passwords for students linked via an `ACTIVE` `ParentStudent` row in the same school; requesting another student in the same school returns `404 Not Found`.

### FR-9: Parent Consent Tracking and Enforcement
- **Requirement:** The system records, displays, and enforces verifiable parental consent per student.
- **Acceptance Criteria:**
  1. Each consent record captures `school_id`, `parent_id`, `student_id`, `consent_type` (`DATA_PROCESSING`, `ATTENDANCE_CARD`, `COMMUNICATIONS`), `consent_version`, `status` (`PENDING`, `GRANTED`, `REVOKED`), timestamp, and capture metadata (`ip_address`, `request_id`).
  2. Only an actively linked `PARENT` (or `SCHOOL_ADMIN` recording signed offline paper consent with audit metadata) can grant or update consent.
  3. Without `GRANTED` parental consent, student account activation (`403 CONSENT_REQUIRED`) and card-scan attendance (`CARD_SCAN`, `403 CONSENT_REQUIRED`) are blocked.
  4. Manual roster attendance (`ROSTER`) remains allowed while parental consent is pending/missing and must be flagged clearly as `"consent_pending"` in attendance views and records.
  5. Every consent grant or revocation writes an `AuditLog` entry.
  6. **Legal Review Flag:** Allowing manual roster attendance prior to receiving parental consent must undergo legal and privacy compliance review before onboarding real schools or real student data.

### FR-10: Immutable Audit Logging
- **Requirement:** Sensitive authentication, governance, consent, and future academic/financial changes produce append-only audit records.
- **Acceptance Criteria:**
  1. `AuditLog` has no API endpoints to edit or delete rows.
  2. Audit entries are written inside the same database transaction as the action they record.
  3. Audit records never store plaintext passwords, JWTs, refresh tokens, or reset tokens.

## 4. Non-Functional and Security Requirements

- **NFR-1 (Password Hashing):** Argon2id only via vetted library (`pwdlib[argon2]` / `argon2-cffi`).
- **NFR-2 (Database Access):** SQLAlchemy 2 ORM and parameterized queries only; zero raw SQL string interpolation.
- **NFR-3 (Rate Limiting):** Database-backed rate limiter behind a swappable interface limiting login and sensitive auth endpoints by both **account** and **IP**, applying **temporary lockouts only** (no permanent lockouts) and returning `429 Too Many Requests` with `Retry-After`.
- **NFR-4 (Email Adapter Safety):** Email dispatch uses an adapter interface; `dev` and `test` email adapters must fail startup if configured when `APP_ENV == "production"`. Production must never log or return invite/reset tokens.
- **NFR-5 (Validation):** Strict Pydantic schemas on all request inputs and response models; no leaked `password_hash` or internal fields.
- **NFR-6 (Dependency & Log Hygiene):** Run `pip-audit`, `ruff check .`, and `pytest` before each PR merge. Logs must never contain secrets, tokens, or real student PII.

## 5. Locked Decisions (Approved for Design)

- **Q1 (Student login without email/phone):** Support both `(school_code + admission_number + password)` and `(student_card_code + password)`. `student_card_code` is strictly an identifier and always requires a password.
- **Q2 (Student password reset):** Both `SCHOOL_ADMIN` (own school) and an actively linked `PARENT` (`ACTIVE` `ParentStudent`) may reset a student's password. Always write an `AuditLog` entry and immediately revoke all active student sessions.
- **Q3 (`ParentConsent` enforcement):** Without parental consent, block student activation and card-scan attendance (`403 CONSENT_REQUIRED`). Allow manual roster attendance marked `"consent_pending"`. Flagged as requiring legal review before real school/student data.
- **Q4 (`SUPER_ADMIN` visibility):** `SUPER_ADMIN` sees school metadata and aggregate counts only (no individual student/teacher/parent PII).
- **Q5 (`student_card_code` format):** Globally unique with a school prefix and a cryptographically random, non-sequential suffix.
- **Q6 (Pre-Redis rate limiting):** Database-backed rate limiter (`auth_rate_limits`) behind a swappable `RateLimiter` interface, scoped by both account and IP, using temporary cooldown lockouts only.
- **Q7 (Email delivery):** Use an `EmailAdapter` interface; make `dev` and `test` adapters impossible to enable in production (`APP_ENV == "production"`), and never return or log tokens in production.
