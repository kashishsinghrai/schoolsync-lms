# Phase 2 Technical Design: Database, Authentication, RBAC and Security

This document translates [phase-2-auth-requirements.md](./phase-2-auth-requirements.md) into concrete database schemas, API contracts, security controls, adversarial test cases, and a multi-PR implementation plan reflecting all locked architectural decisions (`Q1`–`Q7`). No code or Alembic migrations are created until approved.

---

## 1. Database Design (SQLAlchemy 2 + Alembic on PostgreSQL)

### Global Schema Conventions
- **Primary keys:** `UUID` (`postgresql.UUID(as_uuid=True)`), generated via `uuid4` / PostgreSQL `gen_random_uuid()`.
- **Timestamps:** `TIMESTAMPTZ` stored in UTC (`created_at`, `updated_at`).
- **Delete safety:** Foreign keys default to `ON DELETE RESTRICT` on audit, academic, and user tables so historical records cannot be silently wiped. Only ephemeral session tables (`refresh_tokens`, `password_reset_tokens`) may cascade if a user row were ever purged in test teardown.
- **Tenant column:** Every school-owned table carries a non-null `school_id` (`FK -> schools.id`) except `users` (nullable strictly for `SUPER_ADMIN`), `audit_logs` (nullable for platform-level `SUPER_ADMIN` actions), and `auth_rate_limits` (keyed by IP or scoped account hash).

### Table Specifications

#### 1.1 `schools`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | School identifier |
| `name` | `VARCHAR(200)` | `NOT NULL` | Display name |
| `code` | `VARCHAR(32)` | `NOT NULL`, `UNIQUE` (`uq_schools_code`, uppercase normalized) | Short tenant login/card prefix (e.g. `SUNRISE`) |
| `board` | `VARCHAR(64)` | `NULL` | Optional board (CBSE, ICSE, State) |
| `city` | `VARCHAR(100)` | `NULL` | School city |
| `state` | `VARCHAR(100)` | `NULL` | School state |
| `status` | `ENUM` | `NOT NULL`, default `PENDING_APPROVAL` (`PENDING_APPROVAL`, `APPROVED`, `REJECTED`, `SUSPENDED`) | Governance gate |
| `rejection_reason` | `TEXT` | `NULL` | Reason if rejected/suspended |
| `approved_by_id` | `UUID` | `FK -> users.id`, `NULL` | `SUPER_ADMIN` who approved/rejected |
| `approved_at` | `TIMESTAMPTZ` | `NULL` | Decision timestamp |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Created timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Updated timestamp |
- **Indexes:** `ix_schools_status (status)`, `uq_schools_code (code)`.

#### 1.2 `users`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | User identifier |
| `school_id` | `UUID` | `FK -> schools.id`, `NULL` | Tenant scope (`NULL` only for `SUPER_ADMIN`) |
| `role` | `ENUM` | `NOT NULL` (`SUPER_ADMIN`, `SCHOOL_ADMIN`, `TEACHER`, `PARENT`, `STUDENT`) | Authorization role |
| `full_name` | `VARCHAR(160)` | `NOT NULL` | User display name |
| `email` | `VARCHAR(255)` | `NULL` (lowercased) | Email for admins, teachers, parents, or contact-enabled students |
| `phone` | `VARCHAR(20)` | `NULL` (E.164 normalized) | Optional phone identifier |
| `username` | `VARCHAR(64)` | `NULL` (lowercased) | School-scoped login identifier (`admission_number` for students without email/phone) |
| `password_hash` | `TEXT` | `NULL` until invite/activation accepted | Argon2id hash |
| `is_active` | `BOOLEAN` | `NOT NULL`, default `TRUE` | Account disable switch |
| `must_change_password` | `BOOLEAN` | `NOT NULL`, default `FALSE` | Forces password update on next login |
| `activated_at` | `TIMESTAMPTZ` | `NULL` | Set when invite/activation completes |
| `last_login_at` | `TIMESTAMPTZ` | `NULL` | Last successful login |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Created timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Updated timestamp |
- **Check Constraints:**
  - `ck_users_super_admin_school`: `(role = 'SUPER_ADMIN' AND school_id IS NULL) OR (role <> 'SUPER_ADMIN' AND school_id IS NOT NULL)`
  - `ck_users_login_identifier`: `email IS NOT NULL OR phone IS NOT NULL OR username IS NOT NULL`
- **Indexes & Partial Unique Constraints:**
  - `uq_users_email_not_null`: `UNIQUE (email) WHERE email IS NOT NULL`
  - `uq_users_phone_not_null`: `UNIQUE (phone) WHERE phone IS NOT NULL`
  - `uq_users_school_username_not_null`: `UNIQUE (school_id, username) WHERE username IS NOT NULL`
  - `ix_users_school_role`: `(school_id, role)`

#### 1.3 `student_profiles`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Student profile ID |
| `school_id` | `UUID` | `FK -> schools.id`, `NOT NULL` | Tenant scope |
| `user_id` | `UUID` | `FK -> users.id`, `NOT NULL`, `UNIQUE` | Links 1:1 with `users` (`role = STUDENT`) |
| `admission_number` | `VARCHAR(64)` | `NOT NULL` | School admission reference |
| `student_card_code` | `VARCHAR(64)` | `NOT NULL`, `UNIQUE` (`uq_student_profiles_card_code`) | Globally unique non-sequential ID/QR code (e.g. `SUNRISE-7F4K9P2M`) |
| `grade_level` | `SMALLINT` | `NULL` | Class 1–12 |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Created timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Updated timestamp |
- **Constraints & Indexes:**
  - `uq_student_profiles_school_admission`: `UNIQUE (school_id, admission_number)`
  - `uq_student_profiles_card_code`: `UNIQUE (student_card_code)` (globally unique, generated via `secrets` CSPRNG using unambiguous uppercase alphanumeric characters prefixed with `school.code`, never sequential)
  - `ix_student_profiles_school_id`: `(school_id)`

#### 1.4 `parent_students`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Link ID |
| `school_id` | `UUID` | `FK -> schools.id`, `NOT NULL` | Tenant scope |
| `parent_id` | `UUID` | `FK -> users.id`, `NOT NULL` | Parent user |
| `student_id` | `UUID` | `FK -> users.id`, `NOT NULL` | Student user |
| `relationship_type` | `ENUM` | `NOT NULL` (`MOTHER`, `FATHER`, `GUARDIAN`) | Relationship label |
| `status` | `ENUM` | `NOT NULL`, default `ACTIVE` (`ACTIVE`, `REVOKED`) | Ownership toggle |
| `verified_by_id` | `UUID` | `FK -> users.id`, `NULL` | `SCHOOL_ADMIN` who created/verified link |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Created timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Updated timestamp |
- **Constraints & Indexes:**
  - `uq_parent_students_link`: `UNIQUE (school_id, parent_id, student_id)`
  - `ck_parent_not_same_user`: `parent_id <> student_id`
  - `ix_parent_students_parent`: `(school_id, parent_id, status)`
  - `ix_parent_students_student`: `(school_id, student_id, status)`

#### 1.5 `parent_consents`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Consent record ID |
| `school_id` | `UUID` | `FK -> schools.id`, `NOT NULL` | Tenant scope |
| `parent_id` | `UUID` | `FK -> users.id`, `NOT NULL` | Granting/revoking parent |
| `student_id` | `UUID` | `FK -> users.id`, `NOT NULL` | Subject student |
| `consent_type` | `ENUM` | `NOT NULL` (`DATA_PROCESSING`, `ATTENDANCE_CARD`, `COMMUNICATIONS`) | Purpose of consent |
| `consent_version` | `VARCHAR(32)` | `NOT NULL` (e.g. `v1.0`) | Version of notice consented to |
| `status` | `ENUM` | `NOT NULL` (`PENDING`, `GRANTED`, `REVOKED`) | Current consent state |
| `granted_at` | `TIMESTAMPTZ` | `NULL` | Grant timestamp |
| `revoked_at` | `TIMESTAMPTZ` | `NULL` | Revocation timestamp |
| `captured_via` | `ENUM` | `NOT NULL` (`MOBILE_APP`, `WEB_PORTAL`, `ADMIN_OFFLINE_FORM`) | Collection channel |
| `ip_address` | `VARCHAR(45)` | `NULL` | Request IP at capture time |
| `request_id` | `VARCHAR(64)` | `NULL` | Trace correlation ID |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Created timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Updated timestamp |
- **Constraints & Indexes:**
  - `uq_parent_consents_scope`: `UNIQUE (school_id, parent_id, student_id, consent_type, consent_version)`
  - `ix_parent_consents_lookup`: `(school_id, student_id, consent_type, status)`

#### 1.6 `invites`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Invite ID |
| `school_id` | `UUID` | `FK -> schools.id`, `NOT NULL` | Target school |
| `target_user_id` | `UUID` | `FK -> users.id`, `NULL` | Links to pre-created student/user for activation code flow |
| `role` | `ENUM` | `NOT NULL` (`SCHOOL_ADMIN`, `TEACHER`, `PARENT`, `STUDENT`) | Assigned role |
| `email` | `VARCHAR(255)` | `NULL` | Invitee email (nullable for email-less student) |
| `phone` | `VARCHAR(20)` | `NULL` | Invitee phone |
| `token_hash` | `CHAR(64)` | `NOT NULL`, `UNIQUE` | SHA-256 hex digest of invite/activation token |
| `invited_by_id` | `UUID` | `FK -> users.id`, `NOT NULL` | Issuing `SCHOOL_ADMIN` |
| `expires_at` | `TIMESTAMPTZ` | `NOT NULL` | Expiration (`48h` invite / `7d` activation slip) |
| `accepted_at` | `TIMESTAMPTZ` | `NULL` | Single-use completion timestamp |
| `revoked_at` | `TIMESTAMPTZ` | `NULL` | Cancelled/superseded timestamp |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Created timestamp |
- **Indexes:** `ix_invites_school_status (school_id, role, accepted_at, expires_at)`, `uq_invites_token_hash (token_hash)`.

#### 1.7 `refresh_tokens`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Session token ID |
| `user_id` | `UUID` | `FK -> users.id`, `NOT NULL` | Token owner |
| `school_id` | `UUID` | `FK -> schools.id`, `NULL` | Tenant scope (`NULL` for `SUPER_ADMIN`) |
| `family_id` | `UUID` | `NOT NULL` | Shared across rotations in one login session |
| `token_hash` | `CHAR(64)` | `NOT NULL`, `UNIQUE` | SHA-256 hex digest of opaque refresh token |
| `replaced_by_id` | `UUID` | `FK -> refresh_tokens.id`, `NULL` | Points to next rotated token |
| `client_platform` | `ENUM` | `NOT NULL` (`WEB`, `MOBILE`) | Originating client type |
| `user_agent` | `VARCHAR(512)` | `NULL` | Truncated device/browser info |
| `ip_address` | `VARCHAR(45)` | `NULL` | Request IP |
| `expires_at` | `TIMESTAMPTZ` | `NOT NULL` | Absolute token expiry |
| `revoked_at` | `TIMESTAMPTZ` | `NULL` | Set on rotation, logout, reset, or reuse theft |
| `revoked_reason` | `VARCHAR(64)` | `NULL` (`ROTATED`, `LOGOUT`, `LOGOUT_ALL`, `REUSE_DETECTED`, `PASSWORD_RESET`, `ASSISTED_RESET`, `SCHOOL_SUSPENDED`) | Audit reason |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Issued timestamp |
- **Indexes:** `uq_refresh_tokens_hash (token_hash)`, `ix_refresh_tokens_family (family_id)`, `ix_refresh_tokens_user_active (user_id, revoked_at, expires_at)`.

#### 1.8 `password_reset_tokens`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Reset record ID |
| `user_id` | `UUID` | `FK -> users.id`, `NOT NULL` | Target user |
| `school_id` | `UUID` | `FK -> schools.id`, `NULL` | Tenant scope |
| `token_hash` | `CHAR(64)` | `NOT NULL`, `UNIQUE` | SHA-256 hash of random reset token/code |
| `delivery_channel` | `ENUM` | `NOT NULL` (`EMAIL`, `ADMIN_ASSISTED`, `PARENT_ASSISTED`) | How reset was issued |
| `issued_by_id` | `UUID` | `FK -> users.id`, `NULL` | Admin or actively linked Parent ID if assisted reset |
| `expires_at` | `TIMESTAMPTZ` | `NOT NULL` | Short TTL (`30m` email / `24h` assisted) |
| `used_at` | `TIMESTAMPTZ` | `NULL` | Single-use marker |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Issued timestamp |
- **Indexes:** `uq_password_reset_token_hash (token_hash)`, `ix_password_reset_user (user_id, used_at)`.

#### 1.9 `auth_rate_limits`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Rate-limit bucket ID |
| `scope` | `ENUM` | `NOT NULL` (`IP`, `ACCOUNT`) | Rate-limit dimension |
| `bucket_key` | `CHAR(64)` | `NOT NULL` | SHA-256 hash of normalized IP or account identifier |
| `endpoint` | `VARCHAR(64)` | `NOT NULL` | Endpoint group (`login`, `refresh`, `forgot_password`, `register_school`, `activate_student`) |
| `attempt_count` | `INTEGER` | `NOT NULL`, default `0` | Failed/request attempts inside current window |
| `window_started_at` | `TIMESTAMPTZ` | `NOT NULL` | Sliding/fixed window start |
| `locked_until` | `TIMESTAMPTZ` | `NULL` | Temporary cooldown lockout expiry (never permanent) |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Last update timestamp |
- **Constraints & Indexes:**
  - `uq_auth_rate_limits_bucket`: `UNIQUE (scope, bucket_key, endpoint)`
  - `ix_auth_rate_limits_locked_until`: `(locked_until)`

#### 1.10 `audit_logs`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Audit record ID |
| `school_id` | `UUID` | `FK -> schools.id`, `NULL` | Tenant scope (`NULL` for platform events) |
| `actor_user_id` | `UUID` | `FK -> users.id`, `NULL` | Acting user (`NULL` for anonymous failed login/bootstrap) |
| `actor_role` | `VARCHAR(32)` | `NULL` | Role snapshot at event time |
| `action` | `VARCHAR(80)` | `NOT NULL` | Event name (e.g. `SCHOOL_APPROVED`, `ATTENDANCE_MARKED`) |
| `entity_type` | `VARCHAR(64)` | `NOT NULL` | Target model (`school`, `user`, `parent_consent`, `attendance`) |
| `entity_id` | `UUID` | `NULL` | Target entity UUID |
| `request_id` | `VARCHAR(64)` | `NULL` | Correlates with HTTP `X-Request-Id` |
| `ip_address` | `VARCHAR(45)` | `NULL` | Client IP |
| `user_agent` | `VARCHAR(512)` | `NULL` | Client user agent |
| `before_state` | `JSONB` | `NULL` | Redacted pre-change snapshot |
| `after_state` | `JSONB` | `NULL` | Redacted post-change snapshot |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Append-only timestamp |
- **Indexes:** `ix_audit_logs_school_time (school_id, created_at)`, `ix_audit_logs_entity (entity_type, entity_id)`, `ix_audit_logs_action_time (action, created_at)`.

#### 1.11 Planned Next-Phase Attendance Tables (Preview — Built After Phase 2 Approval)
To align cleanly with the "Attendance end-to-end first" milestone:
- `classes` (`id`, `school_id`, `name`, `grade_level`)
- `sections` (`id`, `school_id`, `class_id`, `name`, `class_teacher_id`)
- `enrollments` (`id`, `school_id`, `student_id`, `section_id`, `academic_year`, `roll_number`) — paired with `student_profiles.student_card_code`
- `attendances` (`id`, `school_id`, `section_id`, `student_id`, `marked_by_id`, `attendance_date`, `status` [`PRESENT`, `ABSENT`, `LATE`], `source` [`ROSTER`, `CARD_SCAN`], `consent_status` [`GRANTED`, `CONSENT_PENDING`], `UNIQUE (student_id, section_id, attendance_date)`, `INDEX (school_id, section_id, attendance_date)`). Card scans (`CARD_SCAN`) require `GRANTED` `ATTENDANCE_CARD` consent (`403 CONSENT_REQUIRED`); manual `ROSTER` entries are allowed and tagged `CONSENT_PENDING` when consent is not granted, with every create/edit recorded in `AuditLog`.

---

## 2. Roles and Permission Matrix

| Capability / Endpoint Area | `SUPER_ADMIN` | `SCHOOL_ADMIN` | `TEACHER` | `PARENT` | `STUDENT` |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Register school (`POST /auth/register-school`) | Public | Public | Public | Public | Public |
| List / Approve / Reject / Suspend schools (meta + counts) | **Yes** | No (`403`) | No (`403`) | No (`403`) | No (`403`) |
| Browse school user PII rosters | No (`403`) | **Yes** (own school) | Assigned sections (Phase 4) | Linked children only | Self only |
| Create `SCHOOL_ADMIN`, `TEACHER`, `PARENT`, `STUDENT` | No (`403`) | **Yes** (own school) | No (`403`) | No (`403`) | No (`403`) |
| Link `ParentStudent` | No (`403`) | **Yes** (own school) | No (`403`) | No (`403`) | No (`403`) |
| Grant / Revoke `ParentConsent` | No (`403`) | Offline form record (audited) | No (`403`) | **Yes** (linked child only) | No (`403`) |
| View `ParentConsent` | No (`403`) | **Yes** (own school) | Consent status flag only | **Yes** (linked child only) | No (`403`) |
| Trigger self password reset (email) | **Yes** (own account) | **Yes** (own account) | **Yes** (own account) | **Yes** (own account) | **Yes** (if email set) |
| Assisted reset for student (email-less or linked) | No (`403`) | **Yes** (own school, audited) | No (`403`) | **Yes** (actively linked child only, audited) | No (`403`) |
| View `AuditLog` | Platform + school audit metadata | **Yes** (own school only) | No (`403`) | No (`403`) | No (`403`) |
| *(Phase 4 Preview)* Mark `Attendance` (`ROSTER` / `CARD_SCAN`) | No (`403`) | **Yes** (own school, audited) | **Yes** (assigned sections, audited) | No (`403`) | No (`403`) |
| *(Phase 4 Preview)* View `Attendance` | No (`403`) | **Yes** (own school) | Assigned sections | **Linked children only** | **Self only** |

---

## 3. School Registration with `SUPER_ADMIN` Approval

```text
[POST /api/v1/auth/register-school]
   -> Validate payload (school name, code, city, admin name, admin email, password)
   -> Single DB transaction:
      1. Insert School (status = PENDING_APPROVAL)
      2. Insert User (role = SCHOOL_ADMIN, school_id = school.id, password_hash = Argon2id, activated_at = now)
      3. Insert AuditLog (action = SCHOOL_REGISTERED)
   -> Return 201 Created { school_id, status: "PENDING_APPROVAL" }

[While PENDING_APPROVAL / REJECTED / SUSPENDED]
   -> POST /api/v1/auth/login -> Reject with 403 (SCHOOL_PENDING_APPROVAL / SCHOOL_REJECTED / SCHOOL_SUSPENDED)
   -> Any authenticated request with existing tokens -> Rejected by require_approved_school dependency (403)

[SUPER_ADMIN Review — Metadata & Aggregate Counts Only]
   -> GET /api/v1/platform/schools?status=PENDING_APPROVAL
      -> Returns school metadata + aggregate role counts (never student/teacher/parent PII lists)
   -> POST /api/v1/platform/schools/{school_id}/approve
      -> Verify caller is SUPER_ADMIN
      -> Require school.status == PENDING_APPROVAL (409 otherwise)
      -> Update status = APPROVED, approved_by_id, approved_at
      -> Insert AuditLog (action = SCHOOL_APPROVED)
   -> POST /api/v1/platform/schools/{school_id}/reject (requires non-empty reason)
      -> Update status = REJECTED, rejection_reason, approved_by_id, approved_at
      -> Insert AuditLog (action = SCHOOL_REJECTED)
   -> POST /api/v1/platform/schools/{school_id}/suspend
      -> Update status = SUSPENDED, revoke active refresh tokens for school
      -> Insert AuditLog (action = SCHOOL_SUSPENDED)
```

---

## 4. How the First `SUPER_ADMIN` Is Created Safely

- **No public HTTP signup endpoint:** There is no `/api/v1/auth/register-super-admin` route.
- **Bootstrap CLI command:** `python -m app.cli bootstrap-super-admin` (runs locally or as a one-time deployment job).
  1. Reads credentials from explicit bootstrap env variables (`BOOTSTRAP_SUPER_ADMIN_EMAIL`, `BOOTSTRAP_SUPER_ADMIN_PASSWORD`, `BOOTSTRAP_SUPER_ADMIN_NAME`) or interactive masked terminal input (`getpass`), rejecting weak passwords (`< 12` chars).
  2. Queries `SELECT count(*) FROM users WHERE role = 'SUPER_ADMIN'`. If count > 0, aborts immediately (`exit 1`) so an attacker or accidental rerun cannot create another super admin.
  3. Inserts `User` (`school_id = NULL`, `role = SUPER_ADMIN`, Argon2id hash, `activated_at = now()`) and writes `AuditLog (action = SUPER_ADMIN_BOOTSTRAPPED)` inside one transaction.
  4. Operational rule: remove `BOOTSTRAP_SUPER_ADMIN_PASSWORD` from `.env` / cloud env vars immediately after running bootstrap once.

---

## 5. Onboarding Teachers, Parents, and Students (Including Without Phone or Email)

### Card Code Generation Rule (`student_card_code`)
- Generated using Python `secrets` CSPRNG (e.g. `<SCHOOL_CODE>-<8-char-random-alphanumeric>` excluding ambiguous characters `0`, `O`, `1`, `I`, `L`, such as `SUNRISE-7F4K9P2M`).
- Globally unique (`uq_student_profiles_card_code`), non-sequential (cannot be guessed or incremented), and used strictly as an identifier (always paired with password for login).

### Account Creation and Activation Flows

| Role | Account Creation | Activation Flow | Login Identifier |
| :--- | :--- | :--- | :--- |
| **Additional `SCHOOL_ADMIN` / `TEACHER`** | `SCHOOL_ADMIN` calls `POST /api/v1/school/invites` with `email` (or `phone`) + `role`. | System stores SHA-256 hash of 32-byte random token in `invites` (`48h` expiry) and sends via `EmailAdapter`. User submits token + password to `POST /api/v1/auth/accept-invite`, setting `password_hash` and `activated_at`. | Email (or phone) + Password |
| **`PARENT`** | `SCHOOL_ADMIN` invites parent and creates `ParentStudent` link (`ACTIVE`). | Same single-use invite token (`accept-invite`), allowing parent to grant `ParentConsent` during onboarding or from mobile app. | Email (or phone) + Password |
| **`STUDENT` (with email or phone)** | `SCHOOL_ADMIN` creates `User` + `StudentProfile` (`admission_number`, random `student_card_code`) + invite. | Requires `GRANTED` `DATA_PROCESSING` consent in `parent_consents` before activation completes (`403 CONSENT_REQUIRED` otherwise). | Email/Phone OR `(school_code + admission_number)` OR `student_card_code` + Password |
| **`STUDENT` (NO email and NO phone)** | `SCHOOL_ADMIN` creates `User` (`email=NULL`, `phone=NULL`, `username=admission_number`, `role=STUDENT`) + `StudentProfile` (random `student_card_code`) + `Invite` (`target_user_id = user.id`, `7d` expiry) containing a one-time Activation Code. | Activation (`POST /api/v1/auth/activate-student`) verifies `(school_code + admission_number)` or `student_card_code` + Activation Code + **active `DATA_PROCESSING` `ParentConsent`** (`403 CONSENT_REQUIRED` if missing). Sets password, sets `activated_at`, marks invite used, writes `AuditLog`. | `(school_code + admission_number)` OR `student_card_code` + Password |

---

## 6. Login, Tokens, Logout, Password Reset, Email Adapter, and Rate Limiting

### Cryptography & Token Policy
- **Password hashing:** Argon2id (`pwdlib[argon2]` / `argon2-cffi`, time cost `>= 2`, memory `>= 19 MiB` or `64 MiB`).
- **Access token (JWT):** Signed (`HS256` with `JWT_ACCESS_SECRET` min 32 bytes; config allows clean transition to asymmetric keys later), TTL **`15 minutes`**.
  - Claims: `sub` (user UUID), `sid` (school UUID or `null`), `role`, `type: "access"`, `jti`, `iat`, `exp`.
- **Refresh token:** `secrets.token_urlsafe(32)` opaque random string, stored in `refresh_tokens` as **`SHA-256(token)`**.
  - TTL: **`14 days`** (`WEB`), **`30 days`** (`MOBILE`).

### Dual-Client Transport

| Flow | React Web (`apps/web`, `X-Client-Platform: web`) | Flutter Mobile (`apps/mobile`, `X-Client-Platform: mobile`) |
| :--- | :--- | :--- |
| **Login response** | JSON `{ access_token, expires_in, user, school }` + `Set-Cookie: schoolsync_refresh=<token>; HttpOnly; SameSite=Lax; Path=/api/v1/auth; Secure (prod)` | JSON `{ access_token, refresh_token, expires_in, user, school }` (stored in `flutter_secure_storage`) |
| **API calls** | `Authorization: Bearer <access_token>` (held in React memory, never `localStorage`) | `Authorization: Bearer <access_token>` |
| **Refresh (`POST /api/v1/auth/refresh`)** | Reads cookie (`credentials: 'include'`), requires `X-Client-Platform: web` + allowed `Origin`/`Referer` check (CSRF defense) | Reads `{ "refresh_token": "..." }` from JSON body |
| **Logout (`POST /api/v1/auth/logout`)** | Revokes token family, sets `Max-Age=0` cleared cookie | Revokes token family from body refresh token |

### Rotation & Reuse Detection Algorithm
1. Hash incoming refresh token with SHA-256 and lock matching `refresh_tokens` row (`SELECT ... FOR UPDATE`).
2. If not found or `expires_at <= now` -> return `401 INVALID_REFRESH_TOKEN`.
3. **If `revoked_at IS NOT NULL` (Reuse / Theft Detected):**
   - Execute `UPDATE refresh_tokens SET revoked_at = now(), revoked_reason = 'REUSE_DETECTED' WHERE family_id = token.family_id AND revoked_at IS NULL`.
   - Insert `AuditLog (action = TOKEN_REUSE_DETECTED)` and commit.
   - Return `401 TOKEN_REUSE_DETECTED`.
4. Verify user (`is_active == True`) and school (`school_id is None or school.status == 'APPROVED'`).
5. Generate new token `T2` in the same `family_id`, update `T1.revoked_at = now()`, `T1.revoked_reason = 'ROTATED'`, `T1.replaced_by_id = T2.id`, commit, and issue new access + refresh tokens.

### Logout & Password Reset (Including Assisted Student Reset)
- `POST /api/v1/auth/logout`: Revokes entire current `family_id` (`revoked_reason = 'LOGOUT'`).
- `POST /api/v1/auth/logout-all`: Authenticated endpoint revoking ALL unrevoked `refresh_tokens` for `current_user.id` (`revoked_reason = 'LOGOUT_ALL'`).
- **Self-Service Reset (users with email):**
  - `POST /api/v1/auth/forgot-password`: Rate-limited by IP and account; if active user in approved school matches email, inserts hashed single-use token (`30m` TTL) into `password_reset_tokens` and dispatches via `EmailAdapter`. Always returns `200 { "message": "If an account exists, reset instructions have been sent." }`.
  - `POST /api/v1/auth/reset-password`: Validates token hash, updates `password_hash` (Argon2id), sets `used_at`, **revokes all active refresh token families** for that user (`PASSWORD_RESET`), writes `AuditLog (PASSWORD_RESET)`.
- **Assisted Student Password Reset (`SCHOOL_ADMIN` and actively linked `PARENT`):**
  - `POST /api/v1/school/students/{student_id}/reset-password` (`SCHOOL_ADMIN`, scoped to own `school_id`).
  - `POST /api/v1/parent/children/{student_id}/reset-password` (`PARENT`, scoped by `school_id` AND `ACTIVE` `ParentStudent` link).
  - Behavior on either endpoint:
    1. Issues a single-use short-lived reset code (`ADMIN_ASSISTED` or `PARENT_ASSISTED`, `password_reset_tokens`) or sets a temporary password with `must_change_password = True` per endpoint contract.
    2. **Immediately revokes all active `refresh_tokens`** for that student (`revoked_reason = 'ASSISTED_RESET'`).
    3. Writes an immutable `AuditLog` (`ASSISTED_RESET_ISSUED`) recording `actor_user_id`, `actor_role`, `student_id`, and `delivery_channel` inside the same transaction.

### Email Adapter Architecture (Hard Production Safety Guard)
- Define an abstract `EmailAdapter` protocol (`send_invite(...)`, `send_password_reset(...)`).
- Implementations:
  - `SMTPEmailAdapter` / production provider (required when `APP_ENV == "production"`).
  - `DevConsoleEmailAdapter` (allowed ONLY when `APP_ENV == "development"`).
  - `InMemoryTestEmailAdapter` (allowed ONLY when `APP_ENV == "test"`).
- **Startup Guard in `Settings` + `create_app()`:** If `APP_ENV == "production"` and `EMAIL_BACKEND` is `"dev"` or `"test"` (or anything other than a configured production provider), application boot **must raise a fatal configuration error and refuse to start**.
- **Token secrecy guarantee:** Production code paths and responses must never return or log raw invite tokens, activation codes, or reset tokens.

### Database-Backed Rate Limiter (Behind Swappable Interface)
- Define an abstract `RateLimiter` interface (`check_and_increment(scope, identifier, endpoint, limit, window_seconds, lockout_seconds)`) so Phase 2 uses `DatabaseRateLimiter` (`auth_rate_limits` PostgreSQL table with atomic upsert/lock) and Phase 7 swaps in `RedisRateLimiter` without modifying auth services.
- **Dual Enforcement (Account + IP):**
  - `POST /api/v1/auth/login`: Check both `IP` bucket (e.g. `20` failed attempts / `15` min) AND `ACCOUNT` bucket (e.g. `5` failed attempts / `15` min for normalized identifier).
  - `POST /api/v1/auth/activate-student`, `POST /api/v1/auth/forgot-password`, `POST /api/v1/auth/register-school`, `POST /api/v1/auth/refresh`: Enforced by `IP` (and `ACCOUNT` where identifier exists).
- **Temporary Lockout Behavior Only:**
  - When threshold is exceeded, set `locked_until = now() + lockout_duration` (e.g. `15 minutes`), return `429 TOO_MANY_REQUESTS` with `Retry-After` header.
  - Lockouts automatically expire when `now() >= locked_until`; successful login resets the `ACCOUNT` failure counter. **Never permanently lock out accounts.**

---

## 7. School Isolation and Parent-Child Ownership Checks

### FastAPI Dependency Enforcement Chain
Every protected endpoint declares explicit dependencies:
1. **`get_current_user`**: Extracts Bearer JWT, verifies signature & expiry, loads `User` (and `School` if `school_id` present) from DB, rejects if `!user.is_active` (`401`) or `!user.activated_at` (`403`).
2. **`require_approved_school`**: For all non-`SUPER_ADMIN` users, verifies `school.status == APPROVED` (`403 SCHOOL_NOT_APPROVED`).
3. **`require_roles(*allowed_roles)`**: Verifies `current_user.role in allowed_roles` (`403 FORBIDDEN`). Note: `SUPER_ADMIN` is explicitly excluded from school PII routes (`403 FORBIDDEN`).
4. **`get_tenant_school_id`**: Returns `current_user.school_id` strictly from authenticated server context. Client-supplied `school_id` in query/body/path is rejected or ignored.
5. **`require_parent_of_student(student_id)`**: For `PARENT` callers, queries `parent_students` (`school_id == tenant_school_id AND parent_id == current_user.id AND student_id == student_id AND status == 'ACTIVE'`). If no matching row exists, returns **`404 Not Found`**.

### 404 vs 403 Policy
- **Wrong role for the endpoint** (e.g., `STUDENT` calling `POST /school/invites`, or `SUPER_ADMIN` calling `GET /school/students`): **`403 Forbidden`**.
- **Right role, wrong tenant or non-linked child ID** (e.g., Teacher/Admin/Parent of School A requesting a resource ID from School B, or Parent A requesting Child B in School A): **`404 Not Found`** so attackers cannot confirm ID existence across tenants or families.

---

## 8. Audit Log and Parent Consent

### Audit Log Design
- **Co-transactional guarantee:** Every service creating/updating a governed entity appends an `AuditLog` row inside the **same SQLAlchemy `Session` transaction** before `db.commit()`.
- **Immutability:** No `PATCH`, `PUT`, or `DELETE` endpoints or repository helpers exist for `audit_logs`.
- **Redaction policy:** `before_state` and `after_state` store explicit allowlisted fields only (e.g., `{"status": "APPROVED"}`, `{"role": "TEACHER"}`), never `password`, `password_hash`, `token`, `token_hash`, or raw cookies.
- **Phase 2 Events:** `SUPER_ADMIN_BOOTSTRAPPED`, `SCHOOL_REGISTERED`, `SCHOOL_APPROVED`, `SCHOOL_REJECTED`, `SCHOOL_SUSPENDED`, `USER_INVITED`, `USER_ACTIVATED`, `LOGIN_FAILED`, `TOKEN_REUSE_DETECTED`, `LOGOUT_ALL`, `PASSWORD_RESET`, `ASSISTED_RESET_ISSUED`, `PARENT_LINKED`, `PARENT_LINK_REVOKED`, `CONSENT_GRANTED`, `CONSENT_REVOKED`. *(Future Attendance, Marks, and Fees mutations reuse this same service.)*

### Parent Consent Design & Enforcement Rules
- `SCHOOL_ADMIN` links a parent to a student (`ParentStudent`) and records offline consent (`ADMIN_OFFLINE_FORM`) if paper-signed, or leaves consent `PENDING` for the parent to grant in-app.
- `PARENT` views consents via `GET /api/v1/parent/children/{student_id}/consents` and grants/revokes via `POST /api/v1/parent/children/{student_id}/consents`.
- Granting sets `status = GRANTED`, `granted_at = now()`, `ip_address`, `request_id`, and logs `CONSENT_GRANTED`. Revoking sets `status = REVOKED`, `revoked_at = now()`, and logs `CONSENT_REVOKED`.
- **Strict Enforcement Matrix (Q3):**
  - Student account activation (`activate-student` / student `accept-invite`): **Blocked (`403 CONSENT_REQUIRED`)** unless `DATA_PROCESSING` consent is `GRANTED`.
  - Card-scan attendance (`CARD_SCAN`, Phase 4): **Blocked (`403 CONSENT_REQUIRED`)** unless `ATTENDANCE_CARD` (and `DATA_PROCESSING`) consent is `GRANTED`.
  - Manual roster attendance (`ROSTER`, Phase 4): **Allowed**, and stamped/displayed as `consent_pending` (`CONSENT_PENDING`) whenever consent is not `GRANTED`.
  - **Legal Compliance Warning:** Allowing manual roster attendance prior to parental consent is flagged as **requiring legal review** (e.g., under India's DPDP Act / school data governance rules) before onboarding real schools or storing real student data.

---

## 9. Security Impact, Adversarial Tests, and Small PR Split Plan

### Security Impact Summary
- **New attack surface introduced:** Public school registration, login/refresh/reset endpoints, cookie + bearer auth, invitation/activation token verification, cross-tenant resource lookups, parent-child authorization, and DB rate-limit tracking.
- **Primary controls:** Argon2id hashing, SHA-256 hashed single-use tokens, refresh family reuse revocation, server-derived `school_id` + `ParentStudent` checks, strict `CORS` + Origin check for cookie endpoints, DB-backed temporary lockout rate limiter by account and IP (`429`), `AuditLog` co-transactional recording, `404` anti-enumeration, production startup guard against dev/test email adapters, and non-sequential CSPRNG `student_card_code`.
- **Remaining risks to track:**
  - Allowing manual roster attendance before parental consent requires legal review prior to production/real student data.
  - Physical distribution of printed activation slips for contact-less students depends on school office verification before handover.
  - Production SMTP/email provider credentials and delivery resilience (BullMQ/background queue) remain deferred to the hardening phase.

### Mandatory Adversarial `pytest` Security Test Matrix
Tests must explicitly attempt to break every boundary:
1. **Unapproved school attacks:** Login/refresh/me/invite fail with `403` when school is `PENDING_APPROVAL`, `REJECTED`, or `SUSPENDED`.
2. **Role spoofing & `SUPER_ADMIN` least-privilege checks:** Student sending `requested_role="SCHOOL_ADMIN"` on login -> `403`; modified JWT claims -> `401`; `SUPER_ADMIN` attempting to hit school PII endpoints -> `403`.
3. **Platform privilege escalation:** `SCHOOL_ADMIN`, `TEACHER`, `PARENT`, `STUDENT` calling `/platform/schools/*` -> `403`.
4. **Cross-school tenant isolation (IDOR):** School A Admin/Teacher/Parent/Student attempting to read/modify/invite/reset/view-audit for School B IDs (including injecting `"school_id": "<school_b_id>"` in request body/query) -> `404` / ignored, School B rows untouched.
5. **Cross-child parent isolation (IDOR):** Parent 1 attempting to view consents or trigger assisted password reset for Student 2 (same school, not linked or `REVOKED` link) -> `404`, Student 2 sessions & password untouched.
6. **Card code security:** Card-code login without password or with wrong password fails (`401` / `422`), and generated `student_card_code` values are verified non-sequential and globally unique.
7. **Consent enforcement:** Student activation without `GRANTED` consent fails (`403 CONSENT_REQUIRED`); succeeds once linked `PARENT` grants consent (and records `AuditLog`).
8. **Refresh token theft replay:** Replay old rotated token `T1` -> `401 TOKEN_REUSE_DETECTED`, current token `T2` in same family also revoked, and `AuditLog` contains `TOKEN_REUSE_DETECTED`.
9. **Password reset invalidation (self + assisted):** Both self-service reset and admin/parent assisted reset revoke all active student refresh tokens (`401` on prior refresh token) and create `AuditLog` rows.
10. **Rate limiting (Account + IP temporary lockout):** Exceeding threshold by account or IP returns `429` with `Retry-After`, and clears after lockout expires.
11. **Production email adapter guard & zero token leak:** `create_app()` with `APP_ENV="production"` and `EMAIL_BACKEND="dev"` or `"test"` fails immediately; responses and `AuditLog` JSON never contain `password_hash`, raw tokens, or activation codes.

### Small PR Split Plan (Phase 2 Build Sequence)

Each PR uses its own `feature/` branch, includes tests + `ruff check .` + `pip-audit` + `CHANGELOG.md` update, and waits for review before merging:

1. **PR 2A (`feature/auth-db-schema`):** SQLAlchemy 2 models (`schools`, `users`, `student_profiles`, `parent_students`, `parent_consents`, `invites`, `refresh_tokens`, `password_reset_tokens`, `auth_rate_limits`, `audit_logs`), initial Alembic migration against Docker Postgres, constraints/indexes, and `AuditLog` service helper.
2. **PR 2B (`feature/super-admin-approval`):** Argon2 password utility, safe `bootstrap-super-admin` CLI command, `EmailAdapter` protocol + production safety guard, `POST /api/v1/auth/register-school`, `SUPER_ADMIN` metadata-only review endpoints (`/platform/schools`, `/approve`, `/reject`, `/suspend`), and approval + least-privilege + audit tests.
3. **PR 2C (`feature/auth-tokens-login`):** Swappable `RateLimiter` interface + `DatabaseRateLimiter` (`auth_rate_limits`, temporary account/IP lockouts), JWT access + rotating opaque refresh tokens, Web cookie + Flutter mobile token transport, `/login` (supporting email/phone/admission_no/card_code + password), `/refresh` reuse-theft detection, `/logout`, `/logout-all`, `/me`, and auth/replay/rate-limit tests.
4. **PR 2D (`feature/onboarding-password-reset`):** School Admin invites, contact-less student creation with non-sequential `student_card_code` + activation slip flow (gated on consent), self-service password reset, `SCHOOL_ADMIN` & linked `PARENT` assisted student password resets (with session revocation + audit), and onboarding/reset tests.
5. **PR 2E (`feature/tenancy-parent-consent-tests`):** `ParentStudent` linking endpoints, `ParentConsent` grant/revoke/view endpoints, `AuditLog` read endpoint for `SCHOOL_ADMIN`/`SUPER_ADMIN`, and the full cross-school + cross-child adversarial security test suite.
