# Phase 2 Technical Design: Database, Authentication, RBAC and Security

This document translates [phase-2-auth-requirements.md](./phase-2-auth-requirements.md) into concrete database schemas, API contracts, security controls, adversarial test cases, and a multi-PR implementation plan. No code or Alembic migrations are created until approved.

---

## 1. Database Design (SQLAlchemy 2 + Alembic on PostgreSQL)

### Global Schema Conventions
- **Primary keys:** `UUID` (`postgresql.UUID(as_uuid=True)`), generated via `uuid4` / PostgreSQL `gen_random_uuid()`.
- **Timestamps:** `TIMESTAMPTZ` stored in UTC (`created_at`, `updated_at`).
- **Delete safety:** Foreign keys default to `ON DELETE RESTRICT` on audit, academic, and user tables so historical records cannot be silently wiped. Only ephemeral session tables (`refresh_tokens`, `password_reset_tokens`) may cascade if a user row were ever purged in test teardown.
- **Tenant column:** Every school-owned table carries a non-null `school_id` (`FK -> schools.id`) except `users` (nullable strictly for `SUPER_ADMIN`) and `audit_logs` (nullable for platform-level `SUPER_ADMIN` actions).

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
| `username` | `VARCHAR(64)` | `NULL` (lowercased) | Required for students without email/phone (e.g. admission number) |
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
| `admission_number` | `VARCHAR(64)` | `NOT NULL` | School admission/roll reference |
| `student_card_code` | `VARCHAR(64)` | `NOT NULL`, `UNIQUE` (`uq_student_card_code`) | Unique ID/QR card code for login & attendance scan (e.g. `SUNRISE-26-0042`) |
| `grade_level` | `SMALLINT` | `NULL` | Class 1–12 |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Created timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Updated timestamp |
- **Constraints & Indexes:**
  - `uq_student_profiles_school_admission`: `UNIQUE (school_id, admission_number)`
  - `uq_student_profiles_card_code`: `UNIQUE (student_card_code)`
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
| `revoked_reason` | `VARCHAR(64)` | `NULL` (`ROTATED`, `LOGOUT`, `LOGOUT_ALL`, `REUSE_DETECTED`, `PASSWORD_RESET`, `SCHOOL_SUSPENDED`) | Audit reason |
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
| `issued_by_id` | `UUID` | `FK -> users.id`, `NULL` | Admin/parent ID if assisted reset |
| `expires_at` | `TIMESTAMPTZ` | `NOT NULL` | Short TTL (`30m` email / `24h` assisted) |
| `used_at` | `TIMESTAMPTZ` | `NULL` | Single-use marker |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Issued timestamp |
- **Indexes:** `uq_password_reset_token_hash (token_hash)`, `ix_password_reset_user (user_id, used_at)`.

#### 1.9 `audit_logs`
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

#### 1.10 Planned Next-Phase Attendance Tables (Preview — Built After Phase 2 Approval)
To ensure Phase 2 aligns cleanly with the "Attendance end-to-end first" milestone:
- `classes` (`id`, `school_id`, `name`, `grade_level`)
- `sections` (`id`, `school_id`, `class_id`, `name`, `class_teacher_id`)
- `enrollments` (`id`, `school_id`, `student_id`, `section_id`, `academic_year`, `roll_number`) — paired with `student_profiles.student_card_code`
- `attendances` (`id`, `school_id`, `section_id`, `student_id`, `marked_by_id`, `attendance_date`, `status` [`PRESENT`, `ABSENT`, `LATE`], `source` [`ROSTER`, `CARD_SCAN`], `UNIQUE (student_id, section_id, attendance_date)`, `INDEX (school_id, section_id, attendance_date)`), with every create/update recording an `AuditLog`.

---

## 2. Roles and Permission Matrix

| Capability / Endpoint Area | `SUPER_ADMIN` | `SCHOOL_ADMIN` | `TEACHER` | `PARENT` | `STUDENT` |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Register school (`POST /auth/register-school`) | Public | Public | Public | Public | Public |
| List / Approve / Reject / Suspend schools | **Yes** | No (`403`) | No (`403`) | No (`403`) | No (`403`) |
| Create `SCHOOL_ADMIN`, `TEACHER`, `PARENT`, `STUDENT` | No (`403`) | **Yes** (own school) | No (`403`) | No (`403`) | No (`403`) |
| View users in school | Aggregate/meta only | **Yes** (own school) | Assigned sections (Phase 4) | Linked children only | Self only |
| Link `ParentStudent` | No | **Yes** (own school) | No (`403`) | No (`403`) | No (`403`) |
| Grant / Revoke `ParentConsent` | No | Offline form record (audited) | No (`403`) | **Yes** (linked child only) | No (`403`) |
| View `ParentConsent` | No | **Yes** (own school) | Consent status flag only | **Yes** (linked child only) | No |
| Trigger self password reset (email) | **Yes** (own account) | **Yes** (own account) | **Yes** (own account) | **Yes** (own account) | **Yes** (if email set) |
| Issue assisted reset for contact-less student | No | **Yes** (own school) | No (`403`) | Optional (Q2) | No (`403`) |
| View `AuditLog` | Platform + school audit view | **Yes** (own school only) | No (`403`) | No (`403`) | No (`403`) |
| *(Phase 4 Preview)* Mark / Edit `Attendance` | No | **Yes** (own school, audited) | **Yes** (assigned sections, audited) | No (`403`) | No (`403`) |
| *(Phase 4 Preview)* View `Attendance` | No | **Yes** (own school) | Assigned sections | **Linked children only** | **Self only** |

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
   -> Any authenticated request with old tokens -> Rejected by require_approved_school dependency (403)

[SUPER_ADMIN Review]
   -> GET /api/v1/platform/schools?status=PENDING_APPROVAL
   -> POST /api/v1/platform/schools/{school_id}/approve
      -> Verify caller is SUPER_ADMIN
      -> Require school.status == PENDING_APPROVAL (409 otherwise)
      -> Update status = APPROVED, approved_by_id, approved_at
      -> Insert AuditLog (action = SCHOOL_APPROVED)
   -> POST /api/v1/platform/schools/{school_id}/reject (requires non-empty reason)
      -> Update status = REJECTED, rejection_reason, approved_by_id, approved_at
      -> Insert AuditLog (action = SCHOOL_REJECTED)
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

| Role | Account Creation | Activation Flow | Login Identifier |
| :--- | :--- | :--- | :--- |
| **Additional `SCHOOL_ADMIN` / `TEACHER`** | `SCHOOL_ADMIN` calls `POST /api/v1/school/invites` with `email` (or `phone`) + `role`. | System stores SHA-256 hash of 32-byte random token in `invites` (`48h` expiry). User submits token + password to `POST /api/v1/auth/accept-invite`, setting `password_hash` and `activated_at`. | Email (or phone) + Password |
| **`PARENT`** | `SCHOOL_ADMIN` invites parent (or creates parent + links `ParentStudent`). | Same single-use invite token (`accept-invite`), optionally capturing initial `ParentConsent` during onboarding. | Email (or phone) + Password |
| **`STUDENT` (with email or phone)** | `SCHOOL_ADMIN` creates student profile (`admission_number`, `student_card_code`) + invite. | Student accepts invite token and sets password. | Email/Phone OR `(school_code + admission_number)` OR `student_card_code` + Password |
| **`STUDENT` (NO email and NO phone)** | `SCHOOL_ADMIN` creates `User` (`email=NULL`, `phone=NULL`, `username=admission_number`, `role=STUDENT`) + `StudentProfile` (`student_card_code`, e.g. `SUNRISE-26-0042`) + `Invite` (`target_user_id = user.id`, `7d` expiry) containing a one-time Activation Code. | School prints/hands the one-time Activation Code (with `school_code` / `student_card_code`) to the student/parent. At `POST /api/v1/auth/activate-student`, student supplies `(school_code + admission_number)` or `student_card_code` + Activation Code + new password. Account activates (`activated_at` set, `must_change_password = false`), invite marked used, `AuditLog` recorded. | `(school_code + admission_number)` OR `student_card_code` + Password |

**Security note on `student_card_code`:** `student_card_code` acts as a public/printed username/card ID (used for quick attendance scans and login identification), **never** as a secret password by itself. Login always requires password verification.

---

## 6. Login, Tokens, Logout, and Password Reset (React Web and Flutter)

### Cryptography & Token Policy
- **Password hashing:** Argon2id (`pwdlib[argon2]` / `argon2-cffi`, time cost `>= 2`, memory `>= 19 MiB` or `64 MiB`).
- **Access token (JWT):** Signed (`HS256` with `JWT_ACCESS_SECRET` min 32 bytes; config designed cleanly for future `RS256`/`EdDSA`), TTL **`15 minutes`**.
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
3. **If `revoked_at IS NOT NULL` (Reuse / Theft Detected!):**
   - Execute `UPDATE refresh_tokens SET revoked_at = now(), revoked_reason = 'REUSE_DETECTED' WHERE family_id = token.family_id AND revoked_at IS NULL`.
   - Insert `AuditLog (action = TOKEN_REUSE_DETECTED)` and commit.
   - Return `401 TOKEN_REUSE_DETECTED`.
4. Verify user (`is_active == True`) and school (`school_id is None or school.status == 'APPROVED'`).
5. Generate new token `T2` in the same `family_id`, update `T1.revoked_at = now()`, `T1.revoked_reason = 'ROTATED'`, `T1.replaced_by_id = T2.id`, commit, and issue new access + refresh tokens.

### Logout & Password Reset
- `POST /api/v1/auth/logout`: Revokes entire current `family_id` (`revoked_reason = 'LOGOUT'`).
- `POST /api/v1/auth/logout-all`: Authenticated endpoint revoking ALL unrevoked `refresh_tokens` for `current_user.id` (`revoked_reason = 'LOGOUT_ALL'`).
- **Self-Service Reset (users with email):**
  - `POST /api/v1/auth/forgot-password`: Rate-limited; if active user in approved school matches email, inserts hashed single-use token (`30m` TTL) into `password_reset_tokens` and dispatches via email adapter. Always returns `200 { "message": "If an account exists, reset instructions have been sent." }`.
  - `POST /api/v1/auth/reset-password`: Validates token hash, updates `password_hash` (Argon2id), sets `used_at`, **revokes all active refresh token families** for that user, writes `AuditLog (PASSWORD_RESET)`.
- **Assisted Reset (students without email/phone):**
  - `POST /api/v1/school/users/{user_id}/assisted-reset`: `SCHOOL_ADMIN` (scoped to own `school_id`, `AuditLog` recorded) issues a single-use short-lived reset code (`delivery_channel = ADMIN_ASSISTED`) and revokes active refresh sessions for that student.

### Rate Limiting
- Apply sliding/fixed window limits on:
  - `POST /api/v1/auth/login`: max `5` attempts / `15` min per `(ip, identifier)` and `20` / `15` min per `ip`.
  - `POST /api/v1/auth/refresh`: max `30` / `15` min per `ip`.
  - `POST /api/v1/auth/forgot-password` & `register-school`: max `5` / `15` min per `ip`.
- Return `429 TOO_MANY_REQUESTS` with `Retry-After` header and standardized error envelope.

---

## 7. School Isolation and Parent-Child Ownership Checks

### FastAPI Dependency Enforcement Chain
Every protected endpoint declares explicit dependencies:
1. **`get_current_user`**: Extracts Bearer JWT, verifies signature & expiry, loads `User` (and `School` if `school_id` present) from DB, rejects if `!user.is_active` (`401`) or `!user.activated_at` (`403`).
2. **`require_approved_school`**: For all non-`SUPER_ADMIN` users, verifies `school.status == APPROVED` (`403 SCHOOL_NOT_APPROVED`).
3. **`require_roles(*allowed_roles)`**: Verifies `current_user.role in allowed_roles` (`403 FORBIDDEN`).
4. **`get_tenant_school_id`**: Returns `current_user.school_id` strictly from authenticated server context. Client-supplied `school_id` in query/body/path is rejected or ignored.
5. **`require_parent_of_student(student_id)`**: For `PARENT` callers, checks `parent_students` (`school_id == tenant_school_id AND parent_id == current_user.id AND student_id == student_id AND status == 'ACTIVE'`). If no matching row exists, returns **`404 Not Found`** (prevents probing whether a student UUID exists in the school).

### 404 vs 403 Policy
- **Wrong role for the endpoint** (e.g., `STUDENT` calling `POST /school/invites`): **`403 Forbidden`**.
- **Right role, wrong tenant or non-linked child ID** (e.g., Teacher/Admin/Parent of School A requesting a resource ID from School B, or Parent A requesting Child B in School A): **`404 Not Found`** so attackers cannot confirm ID existence across tenants or families.

---

## 8. Audit Log and Parent Consent

### Audit Log Design
- **Co-transactional guarantee:** Every service creating/updating a governed entity appends an `AuditLog` row inside the **same SQLAlchemy `Session` transaction** before `db.commit()`. If the business write rolls back, the audit row rolls back; if the audit write fails, the mutation fails.
- **Immutability:** No `PATCH`, `PUT`, or `DELETE` endpoints or repository helpers exist for `audit_logs`.
- **Redaction policy:** `before_state` and `after_state` store explicit allowlisted fields only (e.g., `{"status": "APPROVED"}`, `{"role": "TEACHER"}`), never `password`, `password_hash`, `token`, `token_hash`, or raw cookies.
- **Phase 2 Events:** `SUPER_ADMIN_BOOTSTRAPPED`, `SCHOOL_REGISTERED`, `SCHOOL_APPROVED`, `SCHOOL_REJECTED`, `SCHOOL_SUSPENDED`, `USER_INVITED`, `USER_ACTIVATED`, `LOGIN_FAILED`, `TOKEN_REUSE_DETECTED`, `LOGOUT_ALL`, `PASSWORD_RESET`, `ASSISTED_RESET_ISSUED`, `PARENT_LINKED`, `PARENT_LINK_REVOKED`, `CONSENT_GRANTED`, `CONSENT_REVOKED`. *(Future Attendance, Marks, and Fees mutations reuse this same service.)*

### Parent Consent Design
- `SCHOOL_ADMIN` links a parent to a student (`ParentStudent`) and creates pending consent requirements (or records offline paper consent with `ADMIN_OFFLINE_FORM`).
- `PARENT` views consents via `GET /api/v1/parent/children/{student_id}/consents` and grants/revokes via `POST /api/v1/parent/children/{student_id}/consents`.
- Granting sets `status = GRANTED`, `granted_at = now()`, `ip_address`, `request_id`, and logs `CONSENT_GRANTED`. Revoking sets `status = REVOKED`, `revoked_at = now()`, and logs `CONSENT_REVOKED`.

---

## 9. Security Impact, Adversarial Tests, and Small PR Split Plan

### Security Impact Summary
- **New attack surface introduced:** Public school registration, login/refresh/reset endpoints, cookie + bearer auth, invitation/activation token verification, cross-tenant resource lookups, and parent-child authorization.
- **Primary controls:** Argon2id hashing, SHA-256 hashed single-use tokens, refresh family reuse revocation, server-derived `school_id` + `ParentStudent` checks, strict `CORS` + Origin check for cookie endpoints, rate limiting (`429`), `AuditLog` co-transactional recording, and `404` anti-enumeration.
- **Remaining risks to track:** Pre-Redis in-memory/DB rate limiters do not synchronize across multiple horizontal API workers (addressed by Redis in Phase 7); offline activation slips for email-less students rely on physical school distribution security.

### Mandatory Adversarial `pytest` Security Test Matrix
Tests must explicitly attempt to break every boundary:
1. **Unapproved school attacks:** Login/refresh/me/invite fail with `403` when school is `PENDING_APPROVAL`, `REJECTED`, or `SUSPENDED`.
2. **Role spoofing attack:** Student sends `requested_role="SCHOOL_ADMIN"` or `"SUPER_ADMIN"` on login -> rejected (`403`), and forged/modified JWT role claims fail signature check (`401`).
3. **Platform privilege escalation:** `SCHOOL_ADMIN`, `TEACHER`, `PARENT`, `STUDENT` calling `/platform/schools/*` -> `403`.
4. **Cross-school tenant isolation (IDOR):** School A Admin/Teacher/Parent/Student attempting to read/modify/invite/reset/view-audit for School B IDs (including injecting `"school_id": "<school_b_id>"` in request body/query) -> `404` / ignored, School B rows untouched.
5. **Cross-child parent isolation (IDOR):** Parent 1 (linked to Student 1 in School A) attempting to read Student 2's profile or consents (also in School A) -> `404`.
6. **Refresh token theft replay:** Replay old rotated token `T1` -> `401 TOKEN_REUSE_DETECTED`, current token `T2` in same family also stops working, and `AuditLog` contains `TOKEN_REUSE_DETECTED`.
7. **Password reset invalidation:** Using password reset token revokes existing active refresh sessions (`401` on old refresh token) and rejects reusing the same reset token (`400`/`401`).
8. **Brute-force rate limiting:** Exceeding login threshold returns `429` with `Retry-After`.
9. **Secret/PII leak checks:** Responses and `AuditLog` JSON never contain `password_hash`, raw refresh tokens, or raw reset tokens; SQL injection strings in email/username/card code fail safely via Pydantic + parameterized ORM.

### Small PR Split Plan (Phase 2 Build Sequence)

Each PR uses its own `feature/` branch, includes tests + `ruff check .` + `pip-audit` + `CHANGELOG.md` update, and waits for review before merging:

1. **PR 2A (`feature/auth-db-schema`):** SQLAlchemy 2 models (`schools`, `users`, `student_profiles`, `parent_students`, `parent_consents`, `invites`, `refresh_tokens`, `password_reset_tokens`, `audit_logs`), initial Alembic migration against Docker Postgres, constraints/indexes, and `AuditLog` service helper.
2. **PR 2B (`feature/super-admin-approval`):** Argon2 password utility, safe `bootstrap-super-admin` CLI command, `POST /api/v1/auth/register-school`, `SUPER_ADMIN` review endpoints (`/platform/schools`, `/approve`, `/reject`, `/suspend`), and approval + audit tests.
3. **PR 2C (`feature/auth-tokens-login`):** JWT access + rotating opaque refresh tokens, Web cookie + Flutter mobile token transport, `/login`, `/refresh` reuse-theft detection, `/logout`, `/logout-all`, `/me`, login rate limiter, and auth + replay tests.
4. **PR 2D (`feature/onboarding-password-reset`):** School Admin invites (`SCHOOL_ADMIN`, `TEACHER`, `PARENT`, `STUDENT`), contact-less student creation with `student_card_code` + activation slip flow, self-service & assisted password reset, and onboarding/reset tests.
5. **PR 2E (`feature/tenancy-parent-consent-tests`):** `ParentStudent` linking endpoints, `ParentConsent` grant/revoke/view endpoints, `AuditLog` read endpoint for `SCHOOL_ADMIN`/`SUPER_ADMIN`, and the full cross-school + cross-child adversarial security test suite.
