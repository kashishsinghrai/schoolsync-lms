# Phase 2 Requirements and Acceptance Criteria: Database and Authentication

## 1. Purpose and Scope

Phase 2 establishes the multi-tenant database foundation, platform governance, onboarding flows, dual-client authentication (React web for administration and Flutter mobile for teachers, parents, and students), tenant and parent-child authorization boundaries, parent consent tracking, and immutable audit logging for SchoolSync LMS.

This phase covers schema, authentication, onboarding, security boundaries, and security tests only. Business feature endpoints for Attendance (the first vertical feature slice) are scheduled immediately after Phase 2, while foundational identity fields needed for attendance (such as `student_card_code` on student profiles) are included in the Phase 2 schema design.

## 2. User Roles

- `SUPER_ADMIN`: Platform-level operator (`school_id = NULL`). Reviews and approves or rejects school registrations. Must not have unlogged or unrestricted access to school academic operations.
- `SCHOOL_ADMIN`: Manages a single approved school via the React web portal (staff invites, student onboarding, parent linking, consents, and school oversight).
- `TEACHER`: Belongs to one school. Operates via the Flutter mobile app (and future classroom views) on assigned classes and students.
- `PARENT`: Belongs to one school. Accesses data strictly for their own linked children after consent/linking.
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
  3. Attempting to log in as a user belonging to a `PENDING_APPROVAL`, `REJECTED`, or `SUSPENDED` school fails with `403 Forbidden` and an explicit status code (`SCHOOL_PENDING_APPROVAL`, `SCHOOL_REJECTED`, or `SCHOOL_SUSPENDED`).
  4. Registration writes an `AuditLog` entry (`SCHOOL_REGISTERED`).

### FR-3: Super Admin School Review and Approval
- **Requirement:** `SUPER_ADMIN` users can inspect pending school registrations and approve, reject, or suspend schools.
- **Acceptance Criteria:**
  1. Non-`SUPER_ADMIN` callers (including `SCHOOL_ADMIN`) receive `403 Forbidden` on platform school review endpoints.
  2. Approving a school transitions `PENDING_APPROVAL -> APPROVED`, sets `approved_by_id` and `approved_at`, and records an `AuditLog` entry (`SCHOOL_APPROVED`).
  3. Rejecting a school transitions `PENDING_APPROVAL -> REJECTED`, records `rejection_reason`, and writes an `AuditLog` entry (`SCHOOL_REJECTED`).
  4. Suspending an `APPROVED` school immediately blocks new logins and revokes or invalidates active refresh sessions for that school.

### FR-4: Role Onboarding (Teachers, Parents, and Students Without Email or Phone)
- **Requirement:** Approved `SCHOOL_ADMIN` users can onboard additional admins, teachers, parents, and students, including students who have no personal email or phone number.
- **Acceptance Criteria:**
  1. Admins, teachers, parents, and contact-enabled students can be invited via time-limited, single-use hashed invite tokens.
  2. Students without an email or phone are created by `SCHOOL_ADMIN` with a unique school-scoped `username` / `admission_number` and a unique `student_card_code`, plus a one-time hashed activation code.
  3. Unactivated users cannot log in until they accept their invite or complete activation by setting their password.
  4. Parents can be linked to one or more students in the same school via `ParentStudent`, preventing cross-school linking at the database and service layers.

### FR-5: Dual-Client Login (React Web and Flutter Mobile)
- **Requirement:** Users authenticate with valid credentials, receive a short-lived access token and rotating refresh token appropriate to their client type, and cannot spoof roles or school membership.
- **Acceptance Criteria:**
  1. Login accepts email, phone, or `(school_code + admission_number / student_card_code)` plus password.
  2. If the client sends an optional `requested_role` (from a role-selection UI), the backend rejects login if `requested_role != user.role` (`403 ROLE_MISMATCH`). The backend never uses `requested_role` to grant privileges.
  3. Web clients (`X-Client-Platform: web`) receive the refresh token in an `httpOnly`, `SameSite=Lax`, path-scoped cookie (`Secure` in production) and the access token in the JSON response body.
  4. Mobile clients (`X-Client-Platform: mobile`) receive both `access_token` and `refresh_token` in the JSON response body for storage in OS secure storage (`flutter_secure_storage`).
  5. Failed login attempts do not reveal whether the identifier or password was wrong (generic `401 INVALID_CREDENTIALS`) and trigger rate limiting after threshold breaches.

### FR-6: Token Refresh, Rotation, Theft Detection, and Logout
- **Requirement:** Access tokens expire quickly (`15` minutes); refresh tokens rotate on every use, detect replay attacks, and can be revoked on logout.
- **Acceptance Criteria:**
  1. Refresh tokens are stored in PostgreSQL only as SHA-256 hashes, never plaintext.
  2. Calling `/refresh` with a valid active token marks that token revoked (`replaced_by_id` set) and issues a new token in the same `family_id`.
  3. Replaying an already-revoked refresh token immediately revokes all active tokens in that `family_id`, logs `TOKEN_REUSE_DETECTED` to `AuditLog`, and returns `401`.
  4. `/logout` revokes the caller's current token family and clears web cookies; `/logout-all` revokes all active refresh token families for the user.

### FR-7: Password Reset
- **Requirement:** Users with email/phone can request and complete password resets safely; students without email/phone have a controlled assisted reset path.
- **Acceptance Criteria:**
  1. Public forgot-password requests always return a generic `200` message regardless of whether the email exists (anti-enumeration).
  2. Reset tokens are random, single-use, SHA-256 hashed in DB, and expire within `30` minutes.
  3. Completing any password reset revokes all active refresh token families for that user and logs `PASSWORD_RESET` in `AuditLog`.
  4. For students without email/phone, `SCHOOL_ADMIN` (or an authorized guardian flow, pending Q2 confirmation) can issue a single-use reset code logged in `AuditLog`.

### FR-8: School Isolation and Parent-Child Ownership Checks
- **Requirement:** Every authenticated endpoint enforces school tenant boundaries and parent-child linkage strictly on the server.
- **Acceptance Criteria:**
  1. Server ignores any client-supplied `school_id` in headers, query params, or JSON bodies for non-`SUPER_ADMIN` users; `school_id` comes solely from verified user/token context.
  2. Accessing a record ID belonging to another school returns `404 Not Found` (preventing cross-tenant ID enumeration).
  3. A `PARENT` user can only view or act on students linked via an `ACTIVE` `ParentStudent` row in the same school; requesting another student in the same school returns `404 Not Found`.

### FR-9: Parent Consent Tracking
- **Requirement:** The system records, displays, and enforces verifiable parental consent per student.
- **Acceptance Criteria:**
  1. Each consent record captures `school_id`, `parent_id`, `student_id`, `consent_type`, `consent_version`, `status` (`PENDING`, `GRANTED`, `REVOKED`), timestamp, and capture metadata (`ip_address`, `request_id`).
  2. Only a verified linked `PARENT` (or `SCHOOL_ADMIN` recording signed offline paper consent with audit metadata) can record or update consent.
  3. Every consent grant or revocation writes an `AuditLog` entry.

### FR-10: Immutable Audit Logging
- **Requirement:** Sensitive authentication, governance, consent, and future academic/financial changes produce append-only audit records.
- **Acceptance Criteria:**
  1. `AuditLog` has no API endpoints to edit or delete rows.
  2. Audit entries are written inside the same database transaction as the action they record.
  3. Audit records never store plaintext passwords, JWTs, refresh tokens, or reset tokens.

## 4. Non-Functional and Security Requirements

- **NFR-1 (Password Hashing):** Argon2id only via vetted library (`argon2-cffi` / `pwdlib[argon2]`).
- **NFR-2 (Database Access):** SQLAlchemy 2 ORM and parameterized queries only; zero raw SQL string interpolation.
- **NFR-3 (Rate Limiting):** Brute-force protection on login, refresh, school registration, and password reset endpoints returning `429 Too Many Requests`.
- **NFR-4 (Validation):** Strict Pydantic schemas on all request inputs and response models; no leaked `password_hash` or internal fields.
- **NFR-5 (Dependency Hygiene):** Run vulnerability audit (`pip-audit`) and full `ruff check .` + `pytest` before each PR merge.
- **NFR-6 (Logging Hygiene):** Structured logs include `request_id` and non-sensitive IDs (`user_id`, `school_id`), never secrets or student PII.

## 5. Open Questions Requiring Approval

Please review and confirm your preferences on these decisions before implementation starts:

1. **Q1 — Student login format when student has no email/phone:** Should school-issued student login require `(school_code + admission_number + password)` OR `(student_card_code + password)` (or support both)? Supporting both makes mobile card-based login and typed admission-number login equally easy, provided `student_card_code` is not treated as a secret on its own.
2. **Q2 — Password reset authority for students without email/phone:** When a student without email/phone forgets their password, should **only `SCHOOL_ADMIN`** issue a one-time reset code, or should a **verified linked `PARENT`** also be allowed to trigger a reset from the Parent app?
3. **Q3 — `ParentConsent` enforcement level:** Should missing `ParentConsent` (`DATA_PROCESSING` / `ATTENDANCE_CARD`) **hard-block** student activation and attendance-card scanning (`403 CONSENT_REQUIRED`), or allow admin-managed roster attendance while flagging `"Consent pending"` until parent grants it?
4. **Q4 — `SUPER_ADMIN` visibility into school PII:** Should `SUPER_ADMIN` only see school metadata and aggregate counts (`school_name`, `code`, `status`, `admin_email`, `total_users`) without browsing individual student/teacher PII, except when explicitly logged for support? (Recommended: aggregate/metadata only for privacy and least privilege.)
5. **Q5 — Student card code format and uniqueness:** Should `student_card_code` be unique per school (e.g. `VS-2026-0042`) or globally unique across all schools (e.g. `<SCHOOL_CODE>-<RANDOM_OR_SEQ>`) so QR scans never collide even without picking a school first? (Recommended: globally unique with school prefix.)
6. **Q6 — Pre-Redis rate limiting (Phase 2 vs Phase 7):** Since Redis arrives in the later hardening phase, is a database-backed or in-process sliding-window rate limiter behind a clean rate-limiter interface acceptable for Phase 2 until swapped to Redis in Phase 7?
7. **Q7 — Email delivery in Phase 2:** Before SMTP/Resend background jobs are wired, should invite/reset tokens in `development` mode log/return only in local dev tests (and via an explicit email-adapter interface) while keeping production strictly non-leaking?
