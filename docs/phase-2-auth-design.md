# Phase 2 Technical Design: Database, Authentication, RBAC and Security

This document translates [phase-2-auth-requirements.md](./phase-2-auth-requirements.md) into concrete PostgreSQL/SQLAlchemy 2 schemas, API contracts, security controls, per-PR security tests, and build sequence. No code or Alembic migrations are created until approved.

---

## 1. Database Design (SQLAlchemy 2 + Alembic on PostgreSQL)

### Global Schema Conventions and Database Privilege Separation
- **Primary keys:** `UUID` (`postgresql.UUID(as_uuid=True)`), generated via `uuid4` / PostgreSQL `gen_random_uuid()`.
- **Timestamps:** `TIMESTAMPTZ` stored in UTC (`created_at`, and `updated_at` on mutable tables only — omitted from append-only tables).
- **Delete safety:** Foreign keys default to `ON DELETE RESTRICT` on governance, user, consent, and audit tables.
- **Composite Foreign Keys for Tenant Integrity:** Tenant-owned parent tables (`users`, `student_profiles`, `parent_students`, and planned `classes`, `sections`) declare `UNIQUE (school_id, id)` so child and relationship tables enforce composite FKs `(school_id, *_id)`. PostgreSQL rejects cross-school foreign key links at the storage layer.
- **Database-Level Immutability Triggers (Including `TRUNCATE`):**
  ```sql
  CREATE OR REPLACE FUNCTION prevent_append_only_mutation()
  RETURNS trigger AS $$
  BEGIN
    RAISE EXCEPTION '% is append-only; % is not allowed', TG_TABLE_NAME, TG_OP;
  END;
  $$ LANGUAGE plpgsql;
  ```
  Applied to both **`audit_logs`** and **`parent_consents`** via:
  - `BEFORE UPDATE OR DELETE ... FOR EACH ROW EXECUTE FUNCTION prevent_append_only_mutation()`
  - `BEFORE TRUNCATE ... FOR EACH STATEMENT EXECUTE FUNCTION prevent_append_only_mutation()`
- **Non-Owner Runtime Database User (`schoolsync_app` vs `schoolsync_migrator`):**
  - `schoolsync_migrator` owns all tables and triggers and runs `alembic upgrade head`.
  - `schoolsync_app` (used by FastAPI at runtime via `DATABASE_URL`) is **NOT** a superuser and **does NOT own any table**, so it cannot run `DROP TRIGGER`, `ALTER TABLE ... DISABLE TRIGGER`, `DROP TABLE`, or `TRUNCATE`.
  - `schoolsync_app` receives `SELECT, INSERT, UPDATE, DELETE` on normal operational tables, and strictly **`SELECT, INSERT` only** on `audit_logs` and `parent_consents`.

### Table Specifications

#### 1.1 `schools`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | School identifier |
| `name` | `VARCHAR(200)` | `NOT NULL` | Display name |
| `code` | `VARCHAR(32)` | `NOT NULL` (uppercase normalized) | Short tenant login/card prefix (e.g. `SUNRISE`) |
| `board` | `VARCHAR(64)` | `NULL` | Optional board (CBSE, ICSE, State) |
| `city` | `VARCHAR(100)` | `NULL` | School city |
| `state` | `VARCHAR(100)` | `NULL` | School state |
| `status` | `ENUM` | `NOT NULL`, default `PENDING_APPROVAL` (`PENDING_APPROVAL`, `APPROVED`, `REJECTED`, `SUSPENDED`) | Governance gate |
| `verification_expires_at` | `TIMESTAMPTZ` | `NULL` (`created_at + 24h` while pending verification) | Expires unverified registrations after 24h |
| `rejection_reason` | `TEXT` | `NULL` | Reason if rejected/suspended |
| `identity_verified_note` | `TEXT` | `NULL` | Optional documented offline verification note by `SUPER_ADMIN` |
| `approved_by_id` | `UUID` | `FK -> users.id`, `NULL` | `SUPER_ADMIN` who approved/rejected |
| `approved_at` | `TIMESTAMPTZ` | `NULL` | Decision timestamp |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Created timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Updated timestamp |
- **Partial Unique Index & Indexes:**
  - `uq_schools_code_active`: `UNIQUE (code) WHERE status <> 'REJECTED'` *(frees school codes once rejected or expired after 24h)*.
  - `ix_schools_status`: `(status)`.
  - `ix_schools_verification_expiry`: `(status, verification_expires_at)`.

#### 1.2 `users`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | User identifier |
| `school_id` | `UUID` | `FK -> schools.id`, `NULL` | Tenant scope (`NULL` only for `SUPER_ADMIN`) |
| `role` | `ENUM` | `NOT NULL` (`SUPER_ADMIN`, `SCHOOL_ADMIN`, `TEACHER`, `PARENT`, `STUDENT`) | Authorization role |
| `full_name` | `VARCHAR(160)` | `NOT NULL` | User display name |
| `email` | `VARCHAR(255)` | `NULL` (lowercased) | Unique per `(school_id, role)` for non-student roles; separate unique rule for `SUPER_ADMIN` |
| `phone` | `VARCHAR(20)` | `NULL` (E.164 normalized) | Unique per `(school_id, role)` for non-student roles; separate unique rule for `SUPER_ADMIN` |
| `username` | `VARCHAR(64)` | `NULL` (lowercased) | School-scoped identifier (`admission_number` for students) |
| `password_hash` | `TEXT` | `NULL` until invite/activation accepted | Argon2id hash |
| `token_version` | `INTEGER` | `NOT NULL`, default `1` | Incremented on password reset, assisted reset, `logout-all`, or suspension to invalidate active access JWTs immediately |
| `email_verified_at` | `TIMESTAMPTZ` | `NULL` | Required for initial `SCHOOL_ADMIN` before `SUPER_ADMIN` approval |
| `is_active` | `BOOLEAN` | `NOT NULL`, default `TRUE` | Account disable switch |
| `must_change_password` | `BOOLEAN` | `NOT NULL`, default `FALSE` | Forces password update on next login |
| `activated_at` | `TIMESTAMPTZ` | `NULL` | Set when invite/activation completes |
| `last_login_at` | `TIMESTAMPTZ` | `NULL` | Last successful login |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Created timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Updated timestamp |
- **Check Constraints:**
  - `ck_users_super_admin_school`: `(role = 'SUPER_ADMIN' AND school_id IS NULL AND email IS NOT NULL) OR (role <> 'SUPER_ADMIN' AND school_id IS NOT NULL)`
  - `ck_users_login_identifier`: `email IS NOT NULL OR phone IS NOT NULL OR username IS NOT NULL`
- **Composite Unique Key (for tenant-safe FKs):**
  - `uq_users_school_id_id`: `UNIQUE (school_id, id)`
- **Per-School/Role & Platform Partial Unique Indexes:**
  - `uq_users_super_admin_email`: `UNIQUE (email) WHERE role = 'SUPER_ADMIN' AND email IS NOT NULL`
  - `uq_users_super_admin_phone`: `UNIQUE (phone) WHERE role = 'SUPER_ADMIN' AND phone IS NOT NULL`
  - `uq_users_school_role_email`: `UNIQUE (school_id, role, email) WHERE school_id IS NOT NULL AND email IS NOT NULL AND role <> 'STUDENT'`
  - `uq_users_school_role_phone`: `UNIQUE (school_id, role, phone) WHERE school_id IS NOT NULL AND phone IS NOT NULL AND role <> 'STUDENT'`
  - `uq_users_school_username`: `UNIQUE (school_id, username) WHERE school_id IS NOT NULL AND username IS NOT NULL`
  - `ix_users_school_role`: `(school_id, role)`
  - *Student exemption:* `STUDENT` rows are excluded from `email` and `phone` unique constraints so student accounts and login never depend on unique phone/email.

#### 1.3 Handling One Person With Two Roles or Two Schools
1. **One person across two schools (`School A` and `School B`):**
   - Separate isolated `users` rows (`(school_id=A, role=..., email=x)` and `(school_id=B, role=..., email=x)`).
   - School login requires `school_code` (or globally unique `student_card_code`), so the server resolves the exact tenant row unambiguously.
2. **One person with two roles in the SAME school (e.g., Teacher + Parent in `School A`):**
   - Supported natively by `uq_users_school_role_email` / `uq_users_school_role_phone`: the same person can hold both a `TEACHER` row and a `PARENT` row in `School A` using the same email or phone, with separate passwords, permissions, and sessions.
   - Because email/phone login requires **both `school_code` and `role`**, the server always verifies the exact `(school_id, role, email/phone)` match and never confuses Teacher and Parent permissions.

#### 1.4 `student_profiles`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Student profile ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `user_id` | `UUID` | `NOT NULL`, `UNIQUE` | Links 1:1 with student `users` row |
| `admission_number` | `VARCHAR(64)` | `NOT NULL` | School admission reference |
| `student_card_code` | `VARCHAR(64)` | `NOT NULL`, `UNIQUE` (`uq_student_profiles_card_code`) | Globally unique non-sequential CSPRNG card code (e.g. `SUNRISE-7F4K9P2M`) |
| `grade_level` | `SMALLINT` | `NULL` | Class 1–12 |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Created timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Updated timestamp |
- **Composite FK & Constraints:**
  - `fk_student_profiles_school_user`: `FOREIGN KEY (school_id, user_id) REFERENCES users (school_id, id) ON DELETE RESTRICT`
  - `uq_student_profiles_school_admission`: `UNIQUE (school_id, admission_number)`
  - `uq_student_profiles_card_code`: `UNIQUE (student_card_code)`
  - `uq_student_profiles_school_id`: `UNIQUE (school_id, id)`
  - `ix_student_profiles_school_id`: `(school_id)`

#### 1.5 `parent_students`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Link ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `parent_id` | `UUID` | `NOT NULL` | Parent user |
| `student_id` | `UUID` | `NOT NULL` | Student user |
| `relationship_type` | `ENUM` | `NOT NULL` (`MOTHER`, `FATHER`, `GUARDIAN`) | Relationship label |
| `status` | `ENUM` | `NOT NULL`, default `ACTIVE` (`ACTIVE`, `REVOKED`) | Ownership toggle (only `ACTIVE` links count for access & consent) |
| `verified_by_id` | `UUID` | `NULL` | `SCHOOL_ADMIN` who created/verified link |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Created timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Updated timestamp |
- **Composite FKs & Constraints:**
  - `fk_parent_students_school`: `FOREIGN KEY (school_id) REFERENCES schools (id) ON DELETE RESTRICT`
  - `fk_parent_students_parent`: `FOREIGN KEY (school_id, parent_id) REFERENCES users (school_id, id) ON DELETE RESTRICT`
  - `fk_parent_students_student`: `FOREIGN KEY (school_id, student_id) REFERENCES users (school_id, id) ON DELETE RESTRICT`
  - `fk_parent_students_verifier`: `FOREIGN KEY (school_id, verified_by_id) REFERENCES users (school_id, id) ON DELETE RESTRICT`
  - `uq_parent_students_link`: `UNIQUE (school_id, parent_id, student_id)`
  - `ck_parent_not_same_user`: `parent_id <> student_id`
  - `ix_parent_students_parent`: `(school_id, parent_id, status)`
  - `ix_parent_students_student`: `(school_id, student_id, status)`

#### 1.6 `parent_consents` (Append-Only Ledger)
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Consent event ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `parent_id` | `UUID` | `NOT NULL` | Parent linked to student |
| `student_id` | `UUID` | `NOT NULL` | Subject student |
| `consent_type` | `ENUM` | `NOT NULL` (`DATA_PROCESSING`, `ATTENDANCE_CARD`, `COMMUNICATIONS`) | Purpose of consent |
| `consent_version` | `VARCHAR(32)` | `NOT NULL` (e.g. `v1.0`) | Notice version |
| `status` | `ENUM` | `NOT NULL` (`GRANTED`, `REVOKED`) | Immutable decision recorded by this row |
| `captured_via` | `ENUM` | `NOT NULL` (`MOBILE_APP`, `WEB_PORTAL`, `ADMIN_OFFLINE_FORM`) | Collection channel |
| `recorded_by_id` | `UUID` | `NOT NULL` | Acting `PARENT` or `SCHOOL_ADMIN` (offline form) |
| `notes` | `TEXT` | `NULL` | Optional offline paper form reference |
| `ip_address` | `VARCHAR(45)` | `NULL` | Request IP at capture time |
| `request_id` | `VARCHAR(64)` | `NULL` | Trace correlation ID |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Event timestamp (no `updated_at`) |
- **Composite FKs, Trigger & Indexes:**
  - `fk_parent_consents_link`: `FOREIGN KEY (school_id, parent_id, student_id) REFERENCES parent_students (school_id, parent_id, student_id) ON DELETE RESTRICT`
  - `fk_parent_consents_recorder`: `FOREIGN KEY (school_id, recorded_by_id) REFERENCES users (school_id, id) ON DELETE RESTRICT`
  - `ix_parent_consents_latest`: `(school_id, student_id, parent_id, consent_type, created_at DESC, id DESC)` — efficiently fetches each active parent's latest decision.
  - **PostgreSQL Triggers:** `BEFORE UPDATE OR DELETE` (row) and `BEFORE TRUNCATE` (statement) execute `prevent_append_only_mutation()`.

#### 1.7 `email_verification_tokens`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Verification record ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `user_id` | `UUID` | `NOT NULL` | Target `SCHOOL_ADMIN` / user |
| `token_hash` | `CHAR(64)` | `NOT NULL`, `UNIQUE` | SHA-256 hash of verification token |
| `attempt_count` | `INTEGER` | `NOT NULL`, default `0` | Verification attempt counter |
| `max_attempts` | `INTEGER` | `NOT NULL`, default `5` | Max failed tries |
| `expires_at` | `TIMESTAMPTZ` | `NOT NULL` | Expiry (`24h`) |
| `verified_at` | `TIMESTAMPTZ` | `NULL` | Single-use completion timestamp |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Issued timestamp |
- **Composite FK:** `FOREIGN KEY (school_id, user_id) REFERENCES users (school_id, id) ON DELETE CASCADE`.

#### 1.8 `invites`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Invite / activation ID |
| `school_id` | `UUID` | `NOT NULL` | Target school |
| `target_user_id` | `UUID` | `NULL` | Links to pre-created student/user for activation code flow |
| `role` | `ENUM` | `NOT NULL` (`SCHOOL_ADMIN`, `TEACHER`, `PARENT`, `STUDENT`) | Assigned role |
| `email` | `VARCHAR(255)` | `NULL` | Invitee email (nullable for email-less student) |
| `phone` | `VARCHAR(20)` | `NULL` | Invitee phone |
| `token_hash` | `CHAR(64)` | `NOT NULL`, `UNIQUE` | SHA-256 (URL invite) or HMAC-SHA256 (`user_id:code` for short typed activation code) |
| `attempt_count` | `INTEGER` | `NOT NULL`, default `0` | Failed guess counter |
| `max_attempts` | `INTEGER` | `NOT NULL`, default `5` | Permanently burns code after `5` wrong attempts |
| `invited_by_id` | `UUID` | `NOT NULL` | Issuing `SCHOOL_ADMIN` |
| `expires_at` | `TIMESTAMPTZ` | `NOT NULL` | Expiration (`48h` invite / `7d` activation slip) |
| `accepted_at` | `TIMESTAMPTZ` | `NULL` | Single-use completion timestamp |
| `revoked_at` | `TIMESTAMPTZ` | `NULL` | Cancelled/burn timestamp |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Created timestamp |
- **Composite FKs:**
  - `fk_invites_school_inviter`: `FOREIGN KEY (school_id, invited_by_id) REFERENCES users (school_id, id) ON DELETE RESTRICT`
  - `fk_invites_school_target`: `FOREIGN KEY (school_id, target_user_id) REFERENCES users (school_id, id) ON DELETE RESTRICT` *(uses `MATCH SIMPLE`)*
- **Indexes:** `ix_invites_school_status (school_id, role, accepted_at, expires_at)`, `uq_invites_token_hash (token_hash)`.

#### 1.9 `refresh_tokens` (Hash-Only Storage)
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Session token ID |
| `user_id` | `UUID` | `NOT NULL` | Token owner |
| `school_id` | `UUID` | `NULL` | Tenant scope (`NULL` for `SUPER_ADMIN`) |
| `family_id` | `UUID` | `NOT NULL` | Shared across rotations in one login session (session rate-limit key) |
| `token_hash` | `CHAR(64)` | `NOT NULL`, `UNIQUE` | SHA-256 hex digest of opaque refresh token (no recoverable tokens stored) |
| `replaced_by_id` | `UUID` | `FK -> refresh_tokens.id`, `NULL` | Points to next rotated token |
| `client_platform` | `ENUM` | `NOT NULL` (`WEB`, `MOBILE`) | Originating client type |
| `user_agent` | `VARCHAR(512)` | `NULL` | Truncated device/browser info |
| `ip_address` | `VARCHAR(45)` | `NULL` | Request IP |
| `expires_at` | `TIMESTAMPTZ` | `NOT NULL` | Absolute token expiry |
| `revoked_at` | `TIMESTAMPTZ` | `NULL` | Set on rotation, logout, reset, or reuse theft |
| `revoked_reason` | `VARCHAR(64)` | `NULL` (`ROTATED`, `LOGOUT`, `LOGOUT_ALL`, `REUSE_DETECTED`, `PASSWORD_RESET`, `ASSISTED_RESET`, `SCHOOL_SUSPENDED`) | Audit reason |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Issued timestamp |
- **Composite FK & Indexes:**
  - `fk_refresh_tokens_user`: `FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE`
  - `fk_refresh_tokens_school_user`: `FOREIGN KEY (school_id, user_id) REFERENCES users (school_id, id) ON DELETE CASCADE`
  - `uq_refresh_tokens_hash (token_hash)`, `ix_refresh_tokens_family (family_id)`, `ix_refresh_tokens_user_active (user_id, revoked_at, expires_at)`.

#### 1.10 `password_reset_tokens`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Reset record ID |
| `user_id` | `UUID` | `NOT NULL` | Target user |
| `school_id` | `UUID` | `NULL` | Tenant scope |
| `token_hash` | `CHAR(64)` | `NOT NULL`, `UNIQUE` | SHA-256 (email link) or HMAC-SHA256 (`user_id:code` for short typed assisted reset code) |
| `delivery_channel` | `ENUM` | `NOT NULL` (`EMAIL`, `ADMIN_ASSISTED`, `PARENT_ASSISTED`) | How reset was issued |
| `issued_by_id` | `UUID` | `NULL` | Admin or actively linked Parent ID if assisted reset |
| `attempt_count` | `INTEGER` | `NOT NULL`, default `0` | Failed verification counter |
| `max_attempts` | `INTEGER` | `NOT NULL`, default `5` | Permanently invalidates code after `5` wrong guesses |
| `expires_at` | `TIMESTAMPTZ` | `NOT NULL` | Short TTL (`30m` email / `2h` assisted) |
| `used_at` | `TIMESTAMPTZ` | `NULL` | Single-use marker |
| `revoked_at` | `TIMESTAMPTZ` | `NULL` | Burned on max attempts or superseded by newer reset |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Issued timestamp |
- **Composite FKs & Indexes:**
  - `fk_password_reset_user`: `FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE`
  - `fk_password_reset_school_user`: `FOREIGN KEY (school_id, user_id) REFERENCES users (school_id, id) ON DELETE CASCADE`
  - `fk_password_reset_school_issuer`: `FOREIGN KEY (school_id, issued_by_id) REFERENCES users (school_id, id) ON DELETE RESTRICT`
  - `uq_password_reset_token_hash (token_hash)`, `ix_password_reset_user (user_id, used_at, revoked_at)`.

#### 1.11 `auth_rate_limits`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Rate-limit bucket ID |
| `scope` | `ENUM` | `NOT NULL` (`IP`, `ACCOUNT`, `SESSION`) | Rate-limit dimension |
| `bucket_key` | `CHAR(64)` | `NOT NULL` | SHA-256 hash of normalized IP, `(school_id, role, identifier)`, or `family_id` |
| `endpoint` | `VARCHAR(64)` | `NOT NULL` | Endpoint group (`login`, `refresh`, `forgot_password`, `register_school`, `activate_student`, `redeem_reset`, `verify_email`) |
| `attempt_count` | `INTEGER` | `NOT NULL`, default `0` | Attempt counter inside current window |
| `window_started_at` | `TIMESTAMPTZ` | `NOT NULL` | Window start timestamp |
| `locked_until` | `TIMESTAMPTZ` | `NULL` | Temporary cooldown lockout expiry (never permanent) |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Last update timestamp |
- **Constraints & Indexes:**
  - `uq_auth_rate_limits_bucket`: `UNIQUE (scope, bucket_key, endpoint)`
  - `ix_auth_rate_limits_locked_until`: `(locked_until)`

#### 1.12 `audit_logs` (Append-Only Ledger)
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Audit record ID |
| `school_id` | `UUID` | `FK -> schools.id`, `NULL` | Tenant scope (`NULL` for platform events) |
| `actor_user_id` | `UUID` | `FK -> users.id`, `NULL` | Acting user (`NULL` for anonymous/bootstrap) |
| `actor_role` | `VARCHAR(32)` | `NULL` | Role snapshot at event time |
| `action` | `VARCHAR(80)` | `NOT NULL` | Event name (e.g. `SCHOOL_APPROVED`, `ATTENDANCE_MARKED`) |
| `entity_type` | `VARCHAR(64)` | `NOT NULL` | Target model (`school`, `user`, `parent_consent`, `attendance`) |
| `entity_id` | `UUID` | `NULL` | Target entity UUID |
| `request_id` | `VARCHAR(64)` | `NULL` | Correlates with HTTP `X-Request-Id` |
| `ip_address` | `VARCHAR(45)` | `NULL` | Client IP |
| `user_agent` | `VARCHAR(512)` | `NULL` | Client user agent |
| `before_state` | `JSONB` | `NULL` | Redacted pre-change snapshot |
| `after_state` | `JSONB` | `NULL` | Redacted post-change snapshot |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Append-only timestamp (no `updated_at`) |
- **PostgreSQL Triggers:** `BEFORE UPDATE OR DELETE` (row) and `BEFORE TRUNCATE` (statement) execute `prevent_append_only_mutation()`.
- **Indexes:** `ix_audit_logs_school_time (school_id, created_at)`, `ix_audit_logs_entity (entity_type, entity_id)`, `ix_audit_logs_action_time (action, created_at)`.

#### 1.13 Planned Next-Phase Attendance Tables (Preview — Built After Phase 2 Approval)
- `classes` (`id`, `school_id`, `name`, `grade_level`, `UNIQUE (school_id, id)`)
- `sections` (`id`, `school_id`, `class_id`, `name`, `class_teacher_id`, composite FKs `(school_id, class_id)` and `(school_id, class_teacher_id)`, `UNIQUE (school_id, id)`)
- `enrollments` (`id`, `school_id`, `student_id`, `section_id`, `academic_year`, `roll_number`, composite FKs `(school_id, student_id)` and `(school_id, section_id)`)
- `attendances` (`id`, `school_id`, `section_id`, `student_id`, `marked_by_id`, `attendance_date`, `status` [`PRESENT`, `ABSENT`, `LATE`], `source` [`ROSTER`, `CARD_SCAN`], `consent_status` [`GRANTED`, `CONSENT_PENDING`], composite FKs `(school_id, section_id)`, `(school_id, student_id)`, `(school_id, marked_by_id)`, `UNIQUE (student_id, section_id, attendance_date)`, `INDEX (school_id, section_id, attendance_date)`).

---

## 2. Roles and Permission Matrix

| Capability / Endpoint Area | `SUPER_ADMIN` | `SCHOOL_ADMIN` | `TEACHER` | `PARENT` | `STUDENT` |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Register school (`POST /auth/register-school`) + verify email | Public | Public | Public | Public | Public |
| Platform school review (`GET` / `approve` / `reject` / `suspend`, meta + counts only) | **Yes** | No (`403`) | No (`403`) | No (`403`) | No (`403`) |
| Browse school user PII rosters | No (`403`) | **Yes** (own school) | Assigned sections (Phase 4) | Linked children only | Self only |
| Create `SCHOOL_ADMIN`, `TEACHER`, `PARENT`, `STUDENT` | No (`403`) | **Yes** (own school) | No (`403`) | No (`403`) | No (`403`) |
| Link `ParentStudent` | No (`403`) | **Yes** (own school) | No (`403`) | No (`403`) | No (`403`) |
| Append `ParentConsent` (`GRANTED` / `REVOKED`) | No (`403`) | Offline form record (audited) | No (`403`) | **Yes** (linked child only) | No (`403`) |
| View `ParentConsent` history | No (`403`) | **Yes** (own school) | Latest status flag only | **Yes** (linked child only) | No (`403`) |
| Self-service password reset (email) | **Yes** (own account) | **Yes** (own account) | **Yes** (own account) | **Yes** (own account) | **Yes** (if email set) |
| Assisted reset for activated student | No (`403`) | **Yes** (own school, audited) | No (`403`) | **Yes** (actively linked child only, audited) | No (`403`) |
| View `AuditLog` | Platform + school audit metadata | **Yes** (own school only) | No (`403`) | No (`403`) | No (`403`) |
| *(Phase 4 Preview)* Mark `Attendance` (`ROSTER` / `CARD_SCAN`) | No (`403`) | **Yes** (own school, audited) | **Yes** (assigned sections, audited) | No (`403`) | No (`403`) |
| *(Phase 4 Preview)* View `Attendance` | No (`403`) | **Yes** (own school) | Assigned sections | **Linked children only** | **Self only** |

---

## 3. School Registration, 24h Verification Expiry, and `SUPER_ADMIN` Approval

```text
1. [POST /api/v1/auth/register-school]
   -> Validate payload (school name, code, city, admin name, admin email, password)
   -> Lazy expiry cleanup inside transaction:
      If an existing PENDING_APPROVAL school has the same code AND email_verified_at IS NULL
      AND verification_expires_at < now():
        -> Transition expired row to status = REJECTED (rejection_reason = "Unverified after 24h")
        -> Insert AuditLog (action = SCHOOL_REGISTRATION_EXPIRED)
        -> Code is now free under uq_schools_code_active (WHERE status <> 'REJECTED')
   -> Single DB transaction:
      a. Insert School (status = PENDING_APPROVAL, verification_expires_at = now() + 24h)
      b. Insert User (role = SCHOOL_ADMIN, school_id = school.id, email_verified_at = NULL, activated_at = now())
      c. Insert EmailVerificationToken (SHA-256 hash, 24h TTL, max_attempts = 5)
      d. Insert AuditLog (action = SCHOOL_REGISTERED)
   -> Send verification email via EmailAdapter (never return/log raw token in production)
   -> Return 201 Created { school_id, status: "PENDING_APPROVAL", verification_required: true }

2. [POST /api/v1/auth/verify-email]
   -> Validate token hash, attempt_count < 5, expires_at > now(), school.verification_expires_at > now()
   -> Set admin user.email_verified_at = now(), verified_at = now(), school.verification_expires_at = NULL
   -> Insert AuditLog (action = ADMIN_EMAIL_VERIFIED)

3. [SUPER_ADMIN Review — Metadata & Aggregate Counts Only]
   -> GET /api/v1/platform/schools?status=PENDING_APPROVAL
      -> Returns school metadata + admin_email_verified + aggregate role counts
   -> POST /api/v1/platform/schools/{school_id}/approve
      -> Require caller role == SUPER_ADMIN
      -> Require school.status == PENDING_APPROVAL (409 otherwise)
      -> Require initial SCHOOL_ADMIN email_verified_at IS NOT NULL
         (400 ADMIN_EMAIL_NOT_VERIFIED unless explicit identity_verified_note provided for manual offline check)
      -> Update status = APPROVED, approved_by_id, approved_at
      -> Insert AuditLog (action = SCHOOL_APPROVED)
   -> POST /api/v1/platform/schools/{school_id}/reject (requires non-empty reason)
      -> Update status = REJECTED, rejection_reason, approved_by_id, approved_at (frees school.code)
      -> Insert AuditLog (action = SCHOOL_REJECTED)
   -> POST /api/v1/platform/schools/{school_id}/suspend
      -> Update status = SUSPENDED, increment token_version on school users, revoke active refresh tokens
      -> Insert AuditLog (action = SCHOOL_SUSPENDED)
```

---

## 4. Safe Creation of First `SUPER_ADMIN`

- **No public HTTP signup endpoint:** No `/register-super-admin` route exists.
- **Bootstrap CLI command:** `python -m app.cli bootstrap-super-admin`
  1. Reads credentials from bootstrap env variables or masked terminal prompt (`getpass`), rejecting passwords `< 12` chars.
  2. Aborts (`exit 1`) if any `SUPER_ADMIN` already exists in `users`.
  3. Inserts `User` (`school_id = NULL`, `role = SUPER_ADMIN`, Argon2id hash, `email_verified_at = now()`, `activated_at = now()`, `token_version = 1`) and appends `AuditLog (SUPER_ADMIN_BOOTSTRAPPED)` in one transaction.
  4. Remove `BOOTSTRAP_SUPER_ADMIN_PASSWORD` from `.env` / deployment secrets immediately after first run.

---

## 5. Onboarding Teachers, Parents, and Students (Without Phone/Email Support)

### Short Typeable Human Codes & Non-Sequential Card Codes
- **Card Code (`student_card_code`):** `<SCHOOL_CODE>-<8-char-CSPRNG>` using unambiguous uppercase alphabet (`23456789ABCDEFGHJKLMNPQRSTUVWXYZ`), globally unique across all schools, never sequential. Strictly an identifier; always requires a password to log in.
- **Short Typeable Codes (Student Activation & Assisted Password Reset):**
  - `8` uppercase unambiguous characters (`XXXX-XXXX` display, normalized uppercase without hyphens on verify, ~40 bits entropy).
  - Stored in `invites.token_hash` / `password_reset_tokens.token_hash` as **`HMAC-SHA256(CODE_HASH_SECRET, f"{user_id}:{normalized_code}")`**.
  - `CODE_HASH_SECRET` is validated at API startup alongside `JWT_SECRET_KEY` (non-placeholder, `>= 32` bytes).
  - **Attempt limit:** `attempt_count` increments atomically (`SELECT ... FOR UPDATE`) on every wrong guess. At `5` failed attempts (`attempt_count >= max_attempts`), the code is marked revoked (`revoked_at = now()` -> `403 CODE_LOCKED_MAX_ATTEMPTS`).
  - **Expiry:** `7 days` for student activation slip, `2 hours` for assisted reset code.
  - **Single-use:** Marked `accepted_at` / `used_at` inside transaction on success.

### Role Onboarding Summary & Consent-First Activation Order
- **`SCHOOL_ADMIN` / `TEACHER` / `PARENT` / contact-enabled `STUDENT`:** Invited via `POST /api/v1/school/invites` with `(school_id, role, email/phone)` (`STUDENT` exempt from email/phone uniqueness; minimum `12` characters password for staff/parents, `8` characters for students); `32`-byte random URL token stored as SHA-256 hash (`48h` expiry, `5` max attempts) sent via `EmailAdapter`. For a `STUDENT` invite, the unactivated `User` and `StudentProfile` are pre-created (`activated_at = NULL`) so `ParentStudent` linking and `ParentConsent` can occur before `accept-invite`.
- **Contact-less `STUDENT`:** Provisioned via `POST /api/v1/school/students` in a pending/unactivated state (`email`/`phone` optional, `activated_at = NULL`, login blocked with `403 ACCOUNT_INACTIVE`), with unique `(school_id, username)` (`admission_number`), random `student_card_code`, and a short `8`-char activation code (`invites.target_user_id = student.id`). Provisioning never activates the account.
- **Activation Code Reissue:** `POST /api/v1/school/students/{student_id}/reissue-activation-code` revokes all open prior activation invites for an unactivated student, issues a new `8`-char HMAC-hashed code, returns it once to the `SCHOOL_ADMIN`, and appends an `AuditLog` entry without logging the raw code.
- **Strict Code-Before-Consent Verification Order (`POST /api/v1/auth/activate-student` and student `/accept-invite`):**
  1. Acquire row locks (`School -> User -> Invite` via `SELECT ... FOR UPDATE`).
  2. Verify the submitted activation code / invite token HMAC/SHA-256 digest, expiry, and `attempt_count < max_attempts` **before** querying `parent_consents`. Wrong codes increment `attempt_count` (revoking at `5`) and return `400 INVALID_ACTIVATION_CODE` / `403 CODE_LOCKED_MAX_ATTEMPTS` without ever revealing whether parental consent exists.
  3. Only after the code validates cleanly, evaluate multi-parent `DATA_PROCESSING` consent (`403 CONSENT_REQUIRED` if missing or any active parent revoked). A `403 CONSENT_REQUIRED` outcome leaves `attempt_count`, `accepted_at`, and `revoked_at` untouched so the code is not consumed or burned.
  4. Once both code and consent succeed, hash `new_password` with Argon2id, set `activated_at = now()`, mark `Invite.accepted_at = now()`, increment `token_version += 1`, and record `AuditLog`.

---

## 6. Login, Concurrent Refresh (`409` Grace), Token Version, Logout, and Password Reset

### Cryptography & Token Policy
- **Password hashing:** Argon2id (`pwdlib[argon2]` / `argon2-cffi`).
- **Access token (JWT):** Signed (`HS256`, `15` min TTL) carrying `sub`, `sid`, `role`, **`tv` (`user.token_version`)**, `type: "access"`, `jti`, `iat`, `exp`.
  - Every authenticated endpoint compares `jwt["tv"] == user.token_version` (from DB). Any password reset, assisted reset, `logout-all`, or school suspension increments `user.token_version`, **invalidating all outstanding access JWTs immediately**.
- **Refresh token:** `secrets.token_urlsafe(32)`, stored strictly as `SHA-256(token)` in `refresh_tokens` (`14d` web / `30d` mobile). Zero plaintext or encrypted refresh tokens are ever persisted.

### Login Endpoint Contracts
- **School Login (`POST /api/v1/auth/login`):**
  - Accepts one of two forms:
    1. **Email or Phone login (`SCHOOL_ADMIN`, `TEACHER`, `PARENT`):** `{ school_code, role, identifier_type: "email" | "phone", identifier, password }` — `role` is **required**, cannot be `SUPER_ADMIN` or `STUDENT`, and server queries `(school_id, role, email/phone)` and verifies Argon2id password.
    2. **Student login (`STUDENT`):** `{ school_code, admission_number, password }` OR `{ student_card_code, password }` — never depends on unique email or phone.
- **Platform Admin Login (`POST /api/v1/platform/auth/login`):**
  - Accepts `{ email, password }` for `SUPER_ADMIN` (`school_id IS NULL`) without `school_code`.

### Strict Browser `Origin` Rule (Never Return Refresh Token in JSON to Browsers)
- On `POST /api/v1/auth/login`, `POST /api/v1/platform/auth/login`, and `POST /api/v1/auth/refresh`:
  - **If HTTP `Origin` header is present:**
    1. Validate `Origin` is in `settings.cors_origins` (`403 CORS_ORIGIN_NOT_ALLOWED` otherwise).
    2. **NEVER include `refresh_token` in the JSON response body** (even if `X-Client-Platform: mobile` or mobile body flag is sent — reject conflicting mobile headers with `400 INVALID_CLIENT_PLATFORM`).
    3. Set refresh token strictly via `Set-Cookie: schoolsync_refresh=...; HttpOnly; SameSite=Lax; Path=/api/v1/auth; Secure (prod)`.
    4. React Web stores `access_token` in memory only (never `localStorage`).
  - **Only when HTTP `Origin` header is ABSENT and `X-Client-Platform: mobile`:**
    1. Return `{ access_token, refresh_token, expires_in, user, school }` in JSON for Flutter `flutter_secure_storage`.

### Concurrent Refresh Algorithm (`10s` `409` Grace Without Family Revocation + Client Single-Flight)
1. **Client Single-Flight:** Both React (`apps/web`) and Flutter (`apps/mobile`) wrap refresh calls in a shared in-flight promise/mutex so concurrent `401` responses trigger only one `/refresh` call.
2. **Server Rotation & `10s` Grace Window:**
   - Lock `refresh_tokens` row `T1` (`SELECT ... FOR UPDATE`).
   - If `T1.revoked_at IS NULL` and `T1.expires_at > now()`:
     - Create `T2` in same `family_id`, set `T1.revoked_at = now()`, `T1.revoked_reason = 'ROTATED'`, `T1.replaced_by_id = T2.id`, commit, and return `T2` + new access JWT.
   - If `T1.revoked_at IS NOT NULL`:
     - **Within `10s` grace window (`T1.revoked_reason == 'ROTATED'` AND `(now() - T1.revoked_at) <= 10s`):**
       - Do **NOT** revoke `family_id`.
       - Return **`409 Conflict`** (`code: "REFRESH_CONCURRENT_RETRY"`, message: `"Token already rotated; retry with the latest token"`).
       - Clients treat `409` as a signal to wait for their single-flight refresh or retry once with the updated cookie/`flutter_secure_storage` token.
     - **Outside `10s` grace window OR `T1.revoked_reason != 'ROTATED'`:**
       - Treat as theft replay: revoke **all** active tokens in `family_id` (`revoked_reason = 'REUSE_DETECTED'`), insert `AuditLog (TOKEN_REUSE_DETECTED)`, commit, and return `401 TOKEN_REUSE_DETECTED`.

### School-Friendly Rate Limiting (`DatabaseRateLimiter`)
Behind a swappable `RateLimiter` protocol (`DatabaseRateLimiter` in Phase 2 -> `RedisRateLimiter` in Phase 7):
- **Login (`POST /api/v1/auth/login`, `/platform/auth/login`):**
  - **Per-account failed login (`scope = ACCOUNT`):** Only **failed** login attempts increment `attempt_count`; successful login clears it. `5` failed attempts within `15m` -> `15m` temporary lockout (`429 TOO_MANY_REQUESTS` + `Retry-After`).
  - **Per-IP campus safety ceiling (`scope = IP`):** High ceiling (`200` failed attempts / `15m` per IP) so shared school NAT/Wi-Fi networks are not locked out during normal school start hours.
- **Refresh (`POST /api/v1/auth/refresh`):**
  - Rate-limited **per session (`scope = SESSION`, keyed by `family_id`)**, **NOT per IP** (e.g., max `12` refreshes / `1m` per session).
- **Other auth endpoints (`forgot-password`, `register-school`, `verify-email`, `activate-student`, `redeem-assisted-reset`):**
  - Account/token attempt limits + high campus-safe IP ceiling (`30` / `15m`), temporary cooldown lockouts only (never permanent lockouts).

### Logout and Password Reset (Self-Service & Assisted Student Redemption)
- `POST /api/v1/auth/logout`: Revokes current token family (`LOGOUT`); clears cookie when `Origin` present.
- `POST /api/v1/auth/logout-all`: Revokes all user refresh tokens (`LOGOUT_ALL`) and increments `users.token_version += 1`.
- **Self-Service Reset (`POST /api/v1/auth/forgot-password` & `/reset-password`):**
  - `forgot-password` accepts `{ school_code, role, email }`, always returns generic `200`, sends 32-byte single-use token (`30m` TTL) via `EmailAdapter`.
  - `reset-password` validates token hash, sets Argon2id password, increments `token_version += 1`, revokes all active refresh tokens, and appends `AuditLog (PASSWORD_RESET)`.
- **Assisted Student Reset (Activated Students Only):**
  - **Issue:**
    - `SCHOOL_ADMIN`: `POST /api/v1/school/students/{student_id}/reset-password`
    - Actively linked `PARENT`: `POST /api/v1/parent/children/{student_id}/reset-password`
    - **Precondition:** Verify `student.role == 'STUDENT'`, `student.is_active == True`, and **`student.activated_at IS NOT NULL`** (`409 STUDENT_NOT_ACTIVATED` otherwise — never bypasses activation consent!).
    - **Effect on issue:** Supersede prior unused reset codes for that student, insert `password_reset_tokens` (`8`-char HMAC-hashed code, `2h` TTL, `max_attempts = 5`, `ADMIN_ASSISTED` or `PARENT_ASSISTED`), **immediately increment `student.token_version += 1`**, **immediately revoke all active student refresh tokens (`ASSISTED_RESET`)**, and write `AuditLog (ASSISTED_RESET_ISSUED)` in the same transaction.
  - **Redeem (`POST /api/v1/auth/redeem-assisted-reset`):**
    - Accepts `{ school_code, admission_number, reset_code, new_password }` OR `{ student_card_code, reset_code, new_password }`.
    - Verifies `student.activated_at IS NOT NULL`, checks active `password_reset_tokens` row (`used_at IS NULL`, `revoked_at IS NULL`, `expires_at > now()`, `attempt_count < max_attempts`).
    - On wrong `reset_code`: atomically increments `attempt_count += 1` (if `>= 5`, sets `revoked_at = now()`, returns `403 CODE_LOCKED_MAX_ATTEMPTS`), records `ASSISTED_RESET_FAILED` in `AuditLog`.
    - On valid `reset_code`: hashes `new_password` (Argon2id), sets `must_change_password = False`, sets `used_at = now()`, increments `student.token_version += 1`, revokes any refresh tokens, and records `AuditLog (ASSISTED_RESET_REDEEMED)` in one transaction.

---

## 7. Email Adapter Safety & Production Guards

- `EmailAdapter` interface with `SMTPEmailAdapter` (production) and `DevConsoleEmailAdapter` / `InMemoryTestEmailAdapter` (dev/test only).
- **Hard Production Guard:** `Settings` validator + `create_app()` refuse to start (`ValueError` / `SystemExit`) if `APP_ENV == "production"` and `EMAIL_BACKEND` is `"dev"` or `"test"`.
- **Zero Token Leakage:** Production endpoints and logs never return or log raw invite tokens, verification tokens, activation codes, or reset codes.

---

## 8. Multi-Parent Consent Evaluation, Revocation Rules, Legal Flag, and DB Immutability

### Multi-Parent Consent Evaluation Rule
For a given `(school_id, student_id, consent_type)`:
1. Query `parent_students` for all `parent_id`s where `school_id == student.school_id AND student_id == student_id AND status == 'ACTIVE'`.
2. If zero active linked parents exist -> **Not consented (`403 CONSENT_REQUIRED`)**.
3. For **each** active `parent_id`, fetch their **latest** row in `parent_consents` (`ORDER BY created_at DESC, id DESC LIMIT 1`).
4. **Decision check:**
   - If **any** active linked parent's latest row has `status == 'REVOKED'` -> **BLOCKED (`403 CONSENT_REQUIRED`)**.
   - Otherwise, require **at least one** active linked parent's latest row has `status == 'GRANTED'`.

### Offline Admin Form Protection Against Personal Parent Revocation
- When `SCHOOL_ADMIN` records a decision via `POST /api/v1/school/students/{student_id}/consents` (`captured_via = ADMIN_OFFLINE_FORM`), the server checks the latest `parent_consents` row for `(school_id, parent_id, student_id, consent_type)`:
  - If `status == 'GRANTED'` is requested and the latest entry for that parent has `status == 'REVOKED'` with `captured_via IN ('MOBILE_APP', 'WEB_PORTAL')`, reject immediately with **`403 PARENT_REVOCATION_OVERRIDE_FORBIDDEN`**.
  - An admin offline paper form can **never** override a revocation recorded personally by a parent; only that parent personally submitting `GRANTED` via `MOBILE_APP` or `WEB_PORTAL` can restore their grant.

### Post-Activation Consent Revocation Rule
1. **`DATA_PROCESSING` revocation after activation (or revoking the only granting `ParentStudent` link):**
   - On write, re-evaluate `DATA_PROCESSING` consent for the student; if no longer valid and `student.activated_at IS NOT NULL`, atomically bump `student.token_version += 1`, revoke all active student `refresh_tokens` (`revoked_reason = 'CONSENT_REVOKED'`), and record `AuditLog (STUDENT_CONSENT_ACCESS_SUSPENDED)`.
   - All `STUDENT` login, refresh, and authenticated JWT checks enforce active `DATA_PROCESSING` consent (`403 CONSENT_REQUIRED`), pausing portal access immediately while preserving `activated_at`, `parent_consents`, enrollment, and `audit_logs` records (never hard-deleting).
   - If that parent personally re-grants `DATA_PROCESSING` later (and no other active parent has `REVOKED`), student login and portal access resume without requiring re-activation.
2. **`ATTENDANCE_CARD` revocation after activation:**
   - Does **not** suspend LMS portal login (`DATA_PROCESSING` remains satisfied); disables `CARD_SCAN` attendance in Phase 4 while manual `ROSTER` attendance continues flagged `CONSENT_PENDING`.

### Checkpoints & Legal Review Flag
- **Checkpoints:**
  - Student activation (`activate-student` / student `accept-invite`): Requires `DATA_PROCESSING` satisfied.
  - Active `STUDENT` login, refresh, and bearer session: Requires `DATA_PROCESSING` satisfied.
  - Card-scan attendance (`CARD_SCAN`, Phase 4): Requires **both** `DATA_PROCESSING` and `ATTENDANCE_CARD` satisfied.
  - Manual roster attendance (`ROSTER`, Phase 4): Allowed when missing or revoked, tagged `CONSENT_PENDING` (`"consent_pending"`).
- **Legal Review Flag:** Allowing manual roster attendance prior to parental consent, the multi-parent revocation precedence rule, and post-activation login suspension while retaining academic/audit/enrollment history must undergo formal legal compliance review before onboarding real schools or real student data.

---

## 9. Security Impact, Per-PR Security Tests, and Build Split

### Security Impact Summary
- **Controls:** Argon2id hashing, SHA-256 / HMAC-SHA256 one-way token storage (zero recoverable refresh tokens), composite `school_id` foreign keys, PostgreSQL triggers blocking `UPDATE`/`DELETE`/`TRUNCATE` on `audit_logs` and `parent_consents`, non-owner runtime DB user (`schoolsync_app`), `token_version` immediate JWT invalidation, browser `Origin` refresh-JSON block, `409` concurrent refresh grace without family kill, school-NAT-safe rate limiting (`429`), `24h` unverified school expiry releasing codes, multi-parent consent evaluation, code-before-consent verification ordering, offline-form anti-override guard, and immediate session/login suspension on post-activation `DATA_PROCESSING` revocation.
- **Remaining risks:** Allowing manual roster attendance before consent and post-activation access suspension with record retention require legal review before real data; physical activation/reset slips depend on school handover controls; multi-worker Redis rate limiting waits until Phase 7.

### Small PR Split Plan (With Security Tests in Every PR)

1. **PR 2A (`feature/auth-db-schema`):**
   - **Code:** SQLAlchemy 2 models (`schools`, `users`, `student_profiles`, `parent_students`, `parent_consents`, `email_verification_tokens`, `invites`, `refresh_tokens`, `password_reset_tokens`, `auth_rate_limits`, `audit_logs`), Alembic migration with composite FKs, partial unique indexes (`uq_schools_code_active`, `uq_users_school_role_email/phone`), PostgreSQL `UPDATE`/`DELETE`/`TRUNCATE` immutability triggers, non-owner runtime DB role setup script/migrations (`schoolsync_app` vs `schoolsync_migrator`), and `AuditLog` helper.
   - **Security Tests in PR 2A:** PostgreSQL rejects cross-school composite FKs; allows same email across two schools and across two roles (`TEACHER` + `PARENT`) in the same school while rejecting duplicate `(school_id, role, email)`; allows non-unique/null student email/phone; allows reusing a `REJECTED` school's `code`; verifies `schoolsync_app` cannot `UPDATE`, `DELETE`, `TRUNCATE`, or `DISABLE TRIGGER` on `audit_logs` and `parent_consents`.
2. **PR 2B (`feature/super-admin-approval`):**
   - **Code:** Argon2id helper, `HS256` access JWT validation + `get_current_user` / `require_super_admin` dependencies (brought forward from PR 2C with no backdoor routes), `bootstrap-super-admin` CLI, `EmailAdapter` + production guard, `DatabaseRateLimiter` (`register-school` and `verify-email`, brought forward from PR 2C), `register-school`, `verify-email` (`410 VERIFICATION_EXPIRED` when expired), `24h` expiry enforcement, `SUPER_ADMIN` metadata-only review (`/platform/schools`, `/approve`, `/reject`, `/suspend` with `SELECT ... FOR UPDATE`).
   - **Security Tests in PR 2B:** Unverified admin cannot be approved (`400`); expired `24h` unverified registration fails verification (`410 VERIFICATION_EXPIRED`) and frees `code`; concurrent registration race gives `409`; concurrent `verify-email`/`approve`/`reject`/`suspend` row locks serialized cleanly; unapproved/rejected/suspended school guard (`403`); non-`SUPER_ADMIN` blocked from platform routes (`403`); `SUPER_ADMIN` blocked from `require_school_roles` guard (`403`) + metadata-only `/platform/schools` (no PII); HTTP `/login` and `/school/*` route-level checks complete in PR 2C/2D; `APP_ENV=production` refuses `dev`/`test` email adapters; post-commit email failure safe logging without token; persistent rate limits ignoring untrusted `X-Forwarded-For`; zero raw tokens in responses/logs; `AuditLog` rows verified.
3. **PR 2C (`feature/auth-tokens-login`):**
   - **Code:** `RateLimiter` interface + `DatabaseRateLimiter`, `token_version` JWT claims, `/login` (email/phone requiring `school_code` + `role`, student `admission_number`/`card_code` + password), `/platform/auth/login`, browser `Origin` JSON-refresh block, `/refresh` (`10s` `409` grace + post-`10s` theft family revocation), `/logout`, `/logout-all`, `/me`.
   - **Security Tests in PR 2C:** Email/phone login without matching `role` rejected (`401`/`403`); card code without password rejected; browser `Origin` never gets `refresh_token` in JSON even with `X-Client-Platform: mobile`; `10s` grace reuse returns `409` without killing family while post-`10s` replay revokes family (`401 TOKEN_REUSE_DETECTED`); `logout-all` immediately invalidates active access JWTs via `token_version`; failed login triggers `429` per account without blocking shared school IP on normal traffic; refresh throttles per session (`family_id`), not per IP.
4. **PR 2D (`feature/onboarding-consent`):**
   - **Code:** `CODE_HASH_SECRET` startup/CI validation, `POST /api/v1/school/invites` + `POST /api/v1/auth/accept-invite`, pending contact-less student creation (`POST /api/v1/school/students` with random `student_card_code` + HMAC-hashed `8`-char activation code), `POST /api/v1/school/students/{student_id}/reissue-activation-code`, `ParentStudent` linking endpoints (`/school/students/{student_id}/parents*`), append-only `ParentConsent` service + endpoints (`/parent/children/{student_id}/consents`, `/school/students/{student_id}/consents`), post-activation `DATA_PROCESSING` revocation enforcement, and consent-gated `POST /api/v1/auth/activate-student` (verifying code before consent).
   - **Security Tests in PR 2D:** Wrong activation code fails (`400`) without revealing missing/revoked consent; valid code rejected (`403 CONSENT_REQUIRED`) without consuming attempts or burning code when unlinked/missing/revoked; `5` wrong activation guesses burn code (`403 CODE_LOCKED_MAX_ATTEMPTS`) including concurrent threads; admin reissue revokes prior open codes and is audited; `ADMIN_OFFLINE_FORM` `GRANTED` cannot override a parent's personal `REVOKED` (`403 PARENT_REVOCATION_OVERRIDE_FORBIDDEN`); two-parent conflict (`GRANTED` + `REVOKED`) blocks activation while `REVOKED` link is ignored; revoking `DATA_PROCESSING` after activation immediately invalidates JWTs/refresh tokens and blocks student login until personally re-granted; cross-school and cross-child IDOR returns `404`; `parent_consents` preserves append-only history.
5. **PR 2E (`feature/password-reset-audit`):**
   - **Code:** Self-service reset (`/forgot-password`, `/reset-password`), `SCHOOL_ADMIN` & linked `PARENT` assisted student reset (`/school/students/{student_id}/reset-password`, `/parent/children/{student_id}/reset-password`) + **`POST /api/v1/auth/redeem-assisted-reset`**, and `AuditLog` read endpoints (`GET /api/v1/school/audit-logs`, `GET /api/v1/platform/audit-logs`).
   - **Security Tests in PR 2E:** Assisted reset blocked (`409 STUDENT_NOT_ACTIVATED`) on unactivated students; `5` wrong reset guesses permanently burn code (`403`); unlinked or `REVOKED` parent assisted reset returns `404`; issuing or redeeming assisted reset immediately revokes student refresh sessions and invalidates active access JWTs via `token_version` + logs `AuditLog`; audit read endpoints isolate school data strictly from other schools and redact secrets; `ruff check .`, `pytest`, `pip-audit`, and `CHANGELOG.md`.
