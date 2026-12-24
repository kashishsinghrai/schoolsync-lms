# Phase 2 Technical Design: Database, Authentication, RBAC and Security

This document translates [phase-2-auth-requirements.md](./phase-2-auth-requirements.md) into concrete PostgreSQL/SQLAlchemy 2 schemas, API contracts, security controls, per-PR security tests, and build sequence. No code or Alembic migrations are created until approved.

---

## 1. Database Design (SQLAlchemy 2 + Alembic on PostgreSQL)

### Global Schema Conventions
- **Primary keys:** `UUID` (`postgresql.UUID(as_uuid=True)`), generated via `uuid4` / PostgreSQL `gen_random_uuid()`.
- **Timestamps:** `TIMESTAMPTZ` stored in UTC (`created_at`, and `updated_at` on mutable tables only — omitted from append-only tables).
- **Delete safety:** Foreign keys default to `ON DELETE RESTRICT` on governance, user, consent, and audit tables.
- **Composite Foreign Keys for Tenant Integrity:** Tenant-owned parent tables (`users`, `student_profiles`, `parent_students`, and planned `classes`, `sections`) declare `UNIQUE (school_id, id)` so child and relationship tables enforce composite FKs `(school_id, *_id)`. PostgreSQL itself rejects cross-school foreign key links.
- **Database-Level Immutability Triggers:** A shared PostgreSQL trigger function `prevent_append_only_mutation()` blocks all `UPDATE` and `DELETE` statements on `audit_logs` and `parent_consents`.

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
| `identity_verified_note` | `TEXT` | `NULL` | Optional documented offline verification note by `SUPER_ADMIN` |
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
| `email` | `VARCHAR(255)` | `NULL` (lowercased) | Unique per school for non-student roles; separate unique rule for `SUPER_ADMIN` |
| `phone` | `VARCHAR(20)` | `NULL` (E.164 normalized) | Unique per school for non-student roles; separate unique rule for `SUPER_ADMIN` |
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
- **Per-School & Platform Partial Unique Indexes:**
  - `uq_users_super_admin_email`: `UNIQUE (email) WHERE role = 'SUPER_ADMIN' AND email IS NOT NULL`
  - `uq_users_super_admin_phone`: `UNIQUE (phone) WHERE role = 'SUPER_ADMIN' AND phone IS NOT NULL`
  - `uq_users_school_email`: `UNIQUE (school_id, email) WHERE school_id IS NOT NULL AND email IS NOT NULL AND role <> 'STUDENT'`
  - `uq_users_school_phone`: `UNIQUE (school_id, phone) WHERE school_id IS NOT NULL AND phone IS NOT NULL AND role <> 'STUDENT'`
  - `uq_users_school_username`: `UNIQUE (school_id, username) WHERE school_id IS NOT NULL AND username IS NOT NULL`
  - `ix_users_school_role`: `(school_id, role)`
  - *Note on `STUDENT` email/phone:* Excluded from unique indexes so student accounts never fail or depend on unique phone/email (for example, siblings sharing a parent's contact or students having `NULL` email/phone).

#### 1.3 Handling One Person With Multiple Schools or Multiple Roles
1. **One person across two schools (`School A` and `School B`):**
   - Supported natively by per-school uniqueness (`uq_users_school_email`, `uq_users_school_phone`).
   - The person has two isolated `users` rows (`(school_id=A, email=...)` and `(school_id=B, email=...)`) with independent passwords/sessions/permissions.
   - Login (`POST /api/v1/auth/login`) requires `school_code` (or globally unique `student_card_code`), unambiguously selecting one school account.
2. **One person with two roles in the SAME school (e.g., a Teacher who also has a child enrolled at School A):**
   - **Important Tradeoff Documented:** Because `users` stores one `role` per row AND `uq_users_school_email` makes `(school_id, email)` unique per school for non-students, the **same email cannot be reused for two separate accounts in the same school** under single-role `users`.
   - **Phase 2 approach:** Staff/Parent holding a dual role in the same school uses a distinct second identifier (`email` or `username`) for their second account — OR, if single-email multi-role switching within the same school is preferred later, replace `users.role` with a `user_roles` join table (or change uniqueness to `(school_id, role, email)`). Keeping single-role `users` with `UNIQUE (school_id, email)` in Phase 2 avoids mixed-role privilege bugs and keeps JWT/RBAC rules simple.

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
| `status` | `ENUM` | `NOT NULL`, default `ACTIVE` (`ACTIVE`, `REVOKED`) | Ownership toggle |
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
  - `ix_parent_consents_latest`: `(school_id, student_id, consent_type, created_at DESC, id DESC)` — current state is determined from the latest row (`status == 'GRANTED'`). Absence of a `GRANTED` row means consent is pending/not granted.
  - **PostgreSQL Trigger (`trg_parent_consents_immutable`):** `BEFORE UPDATE OR DELETE` raises an exception so consent history is strictly append-only at the DB level.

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
  - `fk_invites_school_target`: `FOREIGN KEY (school_id, target_user_id) REFERENCES users (school_id, id) ON DELETE RESTRICT` *(uses `MATCH SIMPLE`: skipped when `target_user_id IS NULL`, enforced when set)*
- **Indexes:** `ix_invites_school_status (school_id, role, accepted_at, expires_at)`, `uq_invites_token_hash (token_hash)`.

#### 1.9 `refresh_tokens`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Session token ID |
| `user_id` | `UUID` | `NOT NULL` | Token owner |
| `school_id` | `UUID` | `NULL` | Tenant scope (`NULL` for `SUPER_ADMIN`) |
| `family_id` | `UUID` | `NOT NULL` | Shared across rotations in one login session (session rate-limit key) |
| `token_hash` | `CHAR(64)` | `NOT NULL`, `UNIQUE` | SHA-256 hex digest of opaque refresh token |
| `replaced_by_id` | `UUID` | `FK -> refresh_tokens.id`, `NULL` | Points to next rotated token |
| `grace_sealed_token` | `TEXT` | `NULL` | Ephemeral AEAD (`AES-GCM`) sealed copy of replacement token valid only during `10s` grace window (`grace_expires_at`), cleared/ignored after expiry |
| `grace_expires_at` | `TIMESTAMPTZ` | `NULL` | Expiry (`now() + 10s`) for concurrent refresh grace retry |
| `grace_replays_used` | `SMALLINT` | `NOT NULL`, default `0` | Bounded concurrent retry counter (max `2` inside `10s` grace window) |
| `client_platform` | `ENUM` | `NOT NULL` (`WEB`, `MOBILE`) | Originating client type |
| `user_agent` | `VARCHAR(512)` | `NULL` | Truncated device/browser info |
| `ip_address` | `VARCHAR(45)` | `NULL` | Request IP |
| `expires_at` | `TIMESTAMPTZ` | `NOT NULL` | Absolute token expiry |
| `revoked_at` | `TIMESTAMPTZ` | `NULL` | Set on rotation, logout, reset, or reuse theft |
| `revoked_reason` | `VARCHAR(64)` | `NULL` (`ROTATED`, `LOGOUT`, `LOGOUT_ALL`, `REUSE_DETECTED`, `PASSWORD_RESET`, `ASSISTED_RESET`, `SCHOOL_SUSPENDED`) | Audit reason |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Issued timestamp |
- **Composite FK & Indexes:**
  - `fk_refresh_tokens_user`: `FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE`
  - `fk_refresh_tokens_school_user`: `FOREIGN KEY (school_id, user_id) REFERENCES users (school_id, id) ON DELETE CASCADE` *(enforces school match whenever `school_id IS NOT NULL` via `MATCH SIMPLE`)*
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
| `bucket_key` | `CHAR(64)` | `NOT NULL` | SHA-256 hash of normalized IP, `(school_id, account_identifier)`, or `family_id` |
| `endpoint` | `VARCHAR(64)` | `NOT NULL` | Endpoint group (`login`, `refresh`, `forgot_password`, `register_school`, `activate_student`, `verify_email`) |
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
- **PostgreSQL Trigger (`trg_audit_logs_immutable`):** `BEFORE UPDATE OR DELETE` raises exception so rows are immutable at DB level.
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
| Assisted reset for student | No (`403`) | **Yes** (own school, audited) | No (`403`) | **Yes** (actively linked child only, audited) | No (`403`) |
| View `AuditLog` | Platform + school audit metadata | **Yes** (own school only) | No (`403`) | No (`403`) | No (`403`) |
| *(Phase 4 Preview)* Mark `Attendance` (`ROSTER` / `CARD_SCAN`) | No (`403`) | **Yes** (own school, audited) | **Yes** (assigned sections, audited) | No (`403`) | No (`403`) |
| *(Phase 4 Preview)* View `Attendance` | No (`403`) | **Yes** (own school) | Assigned sections | **Linked children only** | **Self only** |

---

## 3. School Registration with Admin Verification and `SUPER_ADMIN` Approval

```text
1. [POST /api/v1/auth/register-school]
   -> Validate payload (school name, code, city, admin name, admin email, password)
   -> Single DB transaction:
      a. Insert School (status = PENDING_APPROVAL)
      b. Insert User (role = SCHOOL_ADMIN, school_id = school.id, email_verified_at = NULL, activated_at = now)
      c. Insert EmailVerificationToken (SHA-256 hash, 24h TTL, max_attempts = 5)
      d. Insert AuditLog (action = SCHOOL_REGISTERED)
   -> Send verification email via EmailAdapter (never return/log raw token in production)
   -> Return 201 Created { school_id, status: "PENDING_APPROVAL", verification_required: true }

2. [POST /api/v1/auth/verify-email]
   -> Validate token hash, expiry, attempt_count < 5
   -> Set admin user.email_verified_at = now(), verified_at = now()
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
      -> Update status = REJECTED, rejection_reason, approved_by_id, approved_at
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
  - Stored in `invites.token_hash` / `password_reset_tokens.token_hash` as **`HMAC-SHA256(CODE_HASH_SECRET, f"{user_id}:{normalized_code}")`** so leaked hashes cannot be dictionary-attacked offline.
  - **Attempt limit:** `attempt_count` increments atomically (`SELECT ... FOR UPDATE`) on every wrong guess. At `5` failed attempts (`attempt_count >= max_attempts`), the code is marked revoked (`revoked_at = now()` -> `403 CODE_LOCKED_MAX_ATTEMPTS`).
  - **Expiry:** `7 days` for student activation slip, `2 hours` for assisted reset code.
  - **Single-use:** Marked `accepted_at` / `used_at` inside transaction on success.

### Role Onboarding Summary
- **`SCHOOL_ADMIN` / `TEACHER` / `PARENT` / contact-enabled `STUDENT`:** Invited via `POST /api/v1/school/invites` with `(school_id, email/phone)` uniqueness (`STUDENT` exempt from email/phone uniqueness); 32-byte random URL token stored as SHA-256 hash (`48h` expiry, `5` max attempts) sent via `EmailAdapter`.
- **Contact-less `STUDENT`:** Created by `SCHOOL_ADMIN` with `email = NULL`, `phone = NULL`, `username = admission_number`, random `student_card_code`, and a short `8`-char activation code (`invites.target_user_id = student.id`).
- **Activation Gate:** Student activation (`accept-invite` / `activate-student`) requires latest `ParentConsent` (`DATA_PROCESSING`) == `GRANTED` (`403 CONSENT_REQUIRED` otherwise).

---

## 6. Login, Concurrent Refresh Grace, Token Version, Logout, and Rate Limiting

### Cryptography & Token Policy
- **Password hashing:** Argon2id (`pwdlib[argon2]` / `argon2-cffi`).
- **Access token (JWT):** Signed (`HS256`, `15` min TTL) carrying `sub`, `sid`, `role`, **`tv` (`user.token_version`)**, `type: "access"`, `jti`, `iat`, `exp`.
  - Every authenticated endpoint compares `jwt["tv"] == user.token_version` (from DB). Any password reset, assisted reset, `logout-all`, or school suspension increments `user.token_version`, **invalidating all outstanding access JWTs immediately**.
- **Refresh token:** `secrets.token_urlsafe(32)`, stored SHA-256 hashed in `refresh_tokens` (`14d` web / `30d` mobile).

### Strict Browser `Origin` Rule (Never Return Refresh Token in JSON to Browsers)
- On `POST /api/v1/auth/login` and `POST /api/v1/auth/refresh`:
  - **If HTTP `Origin` header is present:**
    1. Validate `Origin` is in `settings.cors_origins` (`403 CORS_ORIGIN_NOT_ALLOWED` otherwise).
    2. **NEVER include `refresh_token` in the JSON response body** (even if `X-Client-Platform: mobile` or body flag is supplied — reject conflicting mobile headers with `400` or enforce cookie-only).
    3. Set refresh token strictly via `Set-Cookie: schoolsync_refresh=...; HttpOnly; SameSite=Lax; Path=/api/v1/auth; Secure (prod)`.
    4. React Web stores `access_token` in memory only (never `localStorage`).
  - **Only when HTTP `Origin` header is ABSENT and `X-Client-Platform: mobile`:**
    1. Return `{ access_token, refresh_token, expires_in, user, school }` in JSON for Flutter `flutter_secure_storage`.

### Safe Concurrent Refresh (Single-Flight + `10s` Grace Window)
1. **Client Single-Flight:** Both React (`apps/web`) and Flutter (`apps/mobile`) hold a shared in-flight refresh promise/mutex so parallel `401` responses trigger only **one** `/refresh` network request.
2. **Server Short Grace Window (`10` seconds):**
   - Lock `refresh_tokens` row `T1` (`SELECT ... FOR UPDATE`).
   - If `T1.revoked_at IS NULL` and not expired:
     - Generate new `T2` in same `family_id`, seal `T2` temporarily into `T1.grace_sealed_token` (`AES-GCM` using `REFRESH_GRACE_KEY`, `grace_expires_at = now() + 10s`), revoke `T1` (`revoked_reason = 'ROTATED'`), issue `T2` + new access JWT (`tv = user.token_version`).
   - If `T1.revoked_at IS NOT NULL`:
     - **Within grace window (`T1.revoked_reason == 'ROTATED'` AND `now() <= T1.grace_expires_at` AND `T1.grace_replays_used < 2` AND `T2` still unrevoked):**
       - Increment `T1.grace_replays_used += 1` (clear `grace_sealed_token` once max replays or expiry reached), decrypt `T2` from `grace_sealed_token`, and return **the same `T2`** + a fresh access token! *(Idempotent response ensures concurrent Request 1 and Request 2 never race out of sync on Flutter or Web.)*
     - **Outside grace window OR `revoked_reason != 'ROTATED'` OR `T2` already revoked (Replay Theft):**
       - Revoke **all** active tokens in `family_id` (`revoked_reason = 'REUSE_DETECTED'`), insert `AuditLog (TOKEN_REUSE_DETECTED)`, commit, and return `401 TOKEN_REUSE_DETECTED`.
   - Scheduled/opportunistic cleanup nulls out expired `grace_sealed_token` values after `10s`.

### School-Friendly Rate Limiting (`DatabaseRateLimiter`)
Behind a swappable `RateLimiter` protocol (`DatabaseRateLimiter` in Phase 2 -> `RedisRateLimiter` in Phase 7):
- **Login (`POST /api/v1/auth/login`):**
  - **Per-account failed login (`scope = ACCOUNT`):** Only **failed** login attempts increment `attempt_count`; successful login clears it. `5` failed attempts within `15m` -> `15m` temporary lockout (`429 TOO_MANY_REQUESTS` + `Retry-After`).
  - **Per-IP campus safety ceiling (`scope = IP`):** High ceiling (`200` failed attempts / `15m` per IP) so shared school NAT/Wi-Fi labs are not blocked by normal morning login spikes.
- **Refresh (`POST /api/v1/auth/refresh`):**
  - Rate-limited **per session (`scope = SESSION`, keyed by `family_id`)**, **NOT per IP** (e.g., max `12` refreshes / `1m` per session), so hundreds of users behind one school router refresh smoothly.
- **Forgot password / Register school / Verify email / Activate student:**
  - Account/token attempt limits + high campus-safe IP ceiling (`30` / `15m`), temporary cooldown lockouts only (never permanent lockouts).

### Logout and Password Reset (Self-Service & Assisted)
- `POST /api/v1/auth/logout`: Revokes current token family (`LOGOUT`); clears cookie when `Origin` present.
- `POST /api/v1/auth/logout-all`: Revokes all user refresh tokens (`LOGOUT_ALL`) **and increments `users.token_version += 1`**.
- `POST /api/v1/auth/forgot-password` & `/reset-password`: Self-service reset via `EmailAdapter` (`30m` token, `5` attempts, anti-enumeration `200`, increments `token_version`, revokes all refresh tokens, writes `AuditLog`).
- **Assisted Student Reset:**
  - `SCHOOL_ADMIN` (`POST /api/v1/school/students/{student_id}/reset-password`) and actively linked `PARENT` (`POST /api/v1/parent/children/{student_id}/reset-password`) issue a short `8`-char HMAC-hashed reset code (`2h` TTL, `5` attempts), **immediately increment student `token_version += 1`**, **immediately revoke all active student refresh tokens**, and record `AuditLog (ASSISTED_RESET_ISSUED)` in the same transaction.

---

## 7. Email Adapter Safety & Production Guards

- `EmailAdapter` interface with `SMTPEmailAdapter` (production) and `DevConsoleEmailAdapter` / `InMemoryTestEmailAdapter` (dev/test only).
- **Hard Production Guard:** `Settings` validator + `create_app()` refuse to start (`ValueError` / `SystemExit`) if `APP_ENV == "production"` and `EMAIL_BACKEND` is `"dev"` or `"test"`.
- **Zero Token Leakage:** Production endpoints and logs never return or log raw invite tokens, verification tokens, activation codes, or reset codes.

---

## 8. School Isolation, Append-Only Consent & Database Audit Enforcement

- **Composite FKs + Dependency Chain:** Every protected query scopes by server-verified `current_user.school_id`; parent endpoints verify `ACTIVE` `ParentStudent` in `school_id`; cross-school or unlinked-child IDs return `404 Not Found`; `SUPER_ADMIN` receives `403` on school PII routes.
- **Append-Only `parent_consents` & `audit_logs`:** PostgreSQL `BEFORE UPDATE OR DELETE` trigger prevents tampering or deletion at the DB layer.
- **Consent Enforcement & Legal Review Flag:** Missing latest `GRANTED` consent blocks student activation and `CARD_SCAN` attendance (`403 CONSENT_REQUIRED`), while allowing manual `ROSTER` attendance tagged `"consent_pending"`. Flagged as **requiring legal compliance review before onboarding real schools or real student data**.

---

## 9. Security Tests Inside Every Feature PR (Small PR Split Plan)

Security tests ship **in the same PR** as every feature — never deferred to the end:

1. **PR 2A (`feature/auth-db-schema`):**
   - **Code:** All Phase 2 SQLAlchemy 2 models (`schools`, `users`, `student_profiles`, `parent_students`, `parent_consents`, `email_verification_tokens`, `invites`, `refresh_tokens`, `password_reset_tokens`, `auth_rate_limits`, `audit_logs`), initial Alembic migration with composite FKs, partial unique indexes, and PostgreSQL immutability triggers (`audit_logs`, `parent_consents`), plus `AuditLog` helper.
   - **Security Tests in PR 2A:** Verify PostgreSQL rejects cross-school composite FKs (`ParentStudent`, `StudentProfile`, `ParentConsent`), rejects duplicate `(school_id, email)` on non-students while allowing two schools to share an email and allowing two students to share or omit phone/email, and verifies PostgreSQL triggers block `UPDATE`/`DELETE` on `audit_logs` and `parent_consents`.
2. **PR 2B (`feature/super-admin-approval`):**
   - **Code:** Argon2id helper, `bootstrap-super-admin` CLI, `EmailAdapter` + production safety guard, `register-school`, `verify-email`, `SUPER_ADMIN` metadata-only review endpoints (`/platform/schools`, `/approve`, `/reject`, `/suspend`).
   - **Security Tests in PR 2B:** Unverified school admin cannot be approved (`400`), unapproved/rejected/suspended school login blocked (`403`), non-`SUPER_ADMIN` blocked from platform routes (`403`), `SUPER_ADMIN` blocked from school PII routes (`403`), `APP_ENV=production` refuses `dev`/`test` email adapter, no verification tokens leaked in responses/logs, `AuditLog` entries verified.
3. **PR 2C (`feature/auth-tokens-login`):**
   - **Code:** `RateLimiter` interface + `DatabaseRateLimiter`, `token_version` JWT claims, `/login` (`school_code` / `student_card_code` + password), browser `Origin` JSON-refresh block, `/refresh` (`10s` AEAD grace window + replay detection), `/logout`, `/logout-all`, `/me`.
   - **Security Tests in PR 2C:** Role spoofing blocked (`403`), card-code-only login rejected, browser `Origin` never gets `refresh_token` in JSON even with `X-Client-Platform: mobile`, concurrent refresh within `10s` succeeds idempotently while post-grace replay triggers `TOKEN_REUSE_DETECTED`, `logout-all` immediately invalidates existing access JWTs via `token_version`, failed login locks account temporarily (`5` fails) without locking shared school IP on normal traffic, refresh rate limits per session rather than per IP.
4. **PR 2D (`feature/onboarding-password-reset`):**
   - **Code:** `SCHOOL_ADMIN` invites, contact-less student creation with CSPRNG `student_card_code`, HMAC-hashed `8`-char activation & assisted reset codes (`max_attempts=5`), self-service & `SCHOOL_ADMIN`/`PARENT` assisted password resets.
   - **Security Tests in PR 2D:** Activation blocked without `GRANTED` `ParentConsent` (`403 CONSENT_REQUIRED`), `5` wrong activation/reset guesses permanently burn code (`403`), unlinked or `REVOKED` parent assisted reset returns `404`, assisted & self password reset immediately revoke all student refresh tokens and invalidate active access JWTs via `token_version` + record `AuditLog`, generated card codes are non-sequential.
5. **PR 2E (`feature/parent-consent-audit`):**
   - **Code:** `ParentStudent` linking endpoints, append-only `ParentConsent` endpoints (`POST`/`GET`), `AuditLog` query endpoint (`SCHOOL_ADMIN` own school, `SUPER_ADMIN` metadata).
   - **Security Tests in PR 2E:** Cross-school IDOR matrix (`404`), cross-child parent IDOR (`404`), revoking `ParentConsent` inserts new `REVOKED` row (history preserved) and immediately blocks subsequent student activation / card flow, full end-to-end security regression suite, `ruff check .`, `pip-audit`, `CHANGELOG.md`.
