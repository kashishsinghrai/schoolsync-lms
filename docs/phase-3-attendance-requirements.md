# Phase 3 Requirements and Acceptance Criteria: Attendance and Academic Structure

## 1. Purpose and Scope

Phase 3 delivers the first end-to-end operational vertical slice on top of the Phase 2 identity, multi-tenant, parental-consent, and audit-log foundation: school academic structure (academic years, classes 1–12, sections), student enrolments, teacher assignments, daily attendance marking (`ROSTER` and `CARD_SCAN`), audited attendance corrections, school reporting, and consent-aware parent and student attendance views.

TypeScript admin web screens and Flutter mobile views consume these REST APIs once Phase 3 backend contracts are approved and built.

### Out of Scope / Deferred to Later Phases
- **Holiday / Non-Working-Day Calendar:** Tracking school holidays, weekly offs, and vacation exclusions in attendance percentages is scheduled as later work.
- **Offline Marking & Sync Queue:** Local offline capture and delayed conflict reconciliation on teacher mobile devices are scheduled as later work.
- **Period / Subject Attendance:** Attendance v1 tracks daily section-level attendance; period-wise sessions come later.

## 2. User Roles and Access Scope

- `SCHOOL_ADMIN`: Creates and manages academic years, classes, sections, student enrolments, teacher assignments, and `schools.timezone` within their own approved school. Can mark, correct, lock, unlock, and review attendance across any section in their school.
- `TEACHER`: Views only their own actively assigned sections and academic/attendance rosters for those sections (never student email or phone PII). Operates `ROSTER` and `CARD_SCAN` attendance and submits corrections within the teacher edit window strictly for assigned sections (`403 Forbidden` for unassigned sections in own school; `404 Not Found` cross-school).
- `PARENT`: Views dated attendance entries, `"NOT_MARKED"` / marked states, and monthly summaries strictly for their own actively linked children (`parent_students.status = ACTIVE`) in the same school, including while `DATA_PROCESSING` consent is revoked, alongside consent controls. *(Flagged for legal review.)*
- `STUDENT`: Views strictly their own attendance records and monthly summary while `DATA_PROCESSING` consent is active and account is activated.
- `SUPER_ADMIN`: Receives `403 Forbidden` on all academic, enrolment, and attendance endpoints to maintain strict least-privilege separation from school student/parent personal data.

## 3. Functional Requirements and Acceptance Criteria

### FR-A1: Academic Years, Classes (1–12), Sections, and School Timezone
- **Requirement:** Each approved school configures a validated IANA timezone (`default = Asia/Kolkata`) and organizes students into classes (grades 1–12) and named sections scoped to dedicated `academic_years`.
- **Acceptance Criteria:**
  1. `schools.timezone` stores a validated IANA timezone name (e.g. `Asia/Kolkata`); invalid or unrecognized timezone names are rejected with `422`.
  2. `SCHOOL_ADMIN` creates, lists, and switches active `academic_years` (`2026-2027`), with at most one active `is_current = TRUE` year enforced per school in PostgreSQL so yearly promotions preserve historical sections and attendance.
  3. `SCHOOL_ADMIN` creates, lists, and updates classes (`grade_level` `1..12`, unique name per school) and sections under `(academic_year_id, class_id)` (`UNIQUE (school_id, academic_year_id, class_id, name)`).
  4. All queries and composite foreign keys enforce `school_id`; cross-school references return `404 Not Found`.
  5. All setup mutations write `AuditLog` entries inside the same transaction.

### FR-A2: Student Enrolments (Transfer History and Single Active Section Rule)
- **Requirement:** Every student enrolled in an academic year belongs to at most one active section at a time, while preserving prior section transfers and allowing enrolment prior to consent/activation for manual roster marking.
- **Acceptance Criteria:**
  1. `SCHOOL_ADMIN` can enroll any existing `STUDENT` (`users.role = 'STUDENT'`) in the same school into an active section, optionally assigning a positive `roll_number`.
  2. Non-student accounts (`TEACHER`, `PARENT`, `SCHOOL_ADMIN`, `SUPER_ADMIN`) and cross-school users are rejected.
  3. PostgreSQL partial unique indexes enforce at most one `ACTIVE` enrolment per `(school_id, academic_year_id, student_id)` and unique active `roll_number` per `(school_id, section_id)`.
  4. Transferring or withdrawing closes the existing enrolment (`TRANSFERRED` or `WITHDRAWN`, setting `ended_at`) and (for transfers) creates the new `ACTIVE` enrolment atomically in one transaction, preserving historical attendance records in the old section.
  5. Enrolment does **not** require completed `DATA_PROCESSING` consent or portal activation (`activated_at`), supporting manual `ROSTER` attendance tagged `CONSENT_PENDING`.
  6. Enrolment creation, transfer, and withdrawal write `AuditLog` entries in the same transaction.

### FR-A3: Teacher Section Assignments and Roster PII Guard
- **Requirement:** `TEACHER` users can view rosters and mark/correct attendance strictly for sections to which they are actively assigned, without access to personal student contact details.
- **Acceptance Criteria:**
  1. `SCHOOL_ADMIN` assigns an active, activated `TEACHER` in the same school to a section (`CLASS_TEACHER` or `CO_TEACHER`) and may deactivate an assignment (`is_active = FALSE`).
  2. Non-teacher roles and cross-school users are rejected; at most one active assignment per `(school_id, section_id, teacher_id)` is allowed.
  3. A `TEACHER` requesting an unassigned section within their own school receives **`403 Forbidden`**; requesting a missing or cross-school section ID returns **`404 Not Found`**.
  4. Teacher section rosters and attendance payloads expose academic fields only (`student_id`, `full_name`, `admission_number`, `student_card_code`, `roll_number`, `consent_state`, `attendance_card_granted`) and **never** expose student email or phone PII.
  5. Assignment writes create `AuditLog` entries in the same transaction.

### FR-A4: Daily Attendance Marking (`ROSTER`, `CARD_SCAN`, and `NOT_MARKED` Invariant)
- **Requirement:** Daily v1 attendance distinguishes unrecorded (`NOT_MARKED`) students cleanly from explicit `ABSENT` marks, makes whole-class saves atomic and retry-safe without silent multi-user overwrites, and limits `CARD_SCAN` strictly to authorized staff with dual parental consent.
- **Acceptance Criteria:**
  1. **Daily Granularity & No Future Dates:** One session per `(school_id, section_id, attendance_date)`. Marking any `attendance_date` after today in `schools.timezone` fails with `400 FUTURE_ATTENDANCE_FORBIDDEN`.
  2. **Explicit `NOT_MARKED` vs `ABSENT` Rule:** A student with no `attendance_records` row for a date is always reported as **`NOT_MARKED`** (`status = null`), **never** as `"ABSENT"`. `ABSENT` exists only when explicitly recorded. Summary counts track `not_marked_count` separately from `absent_count`.
  3. **Atomic Whole-Class Save & Retry Safety:** Saving a class roster executes inside one database transaction (`attendance_sessions` + all `attendance_records` + `AuditLog` entries). Retrying an identical request (double tap or network timeout retry with the same `client_request_id` or identical payload by the same caller before external modification) safely returns `200 OK` without duplicate records or duplicate audit entries.
  4. **Anti-Overwrite Between Concurrent Users:** Two users cannot silently overwrite each other when saving the same section. Concurrent or stale conflicting writes (`expected_session_version` mismatch, another user saving first, or differing status/remarks on already-marked students) fail cleanly with **`409 Conflict`** so callers refresh and use explicit corrections instead.
  5. **Manual Roster (`ROSTER`):** Allowed even when parental consent is missing or revoked. Server evaluates multi-parent `DATA_PROCESSING` consent and stores `consent_state = GRANTED` or `CONSENT_PENDING`.
  6. **Card Scan (`CARD_SCAN`) Rules:**
     - **Staff-only operation:** Only a `TEACHER` actively assigned to that section or `SCHOOL_ADMIN` for that school can operate `CARD_SCAN` (`403 Forbidden` for `STUDENT`, `PARENT`, `SUPER_ADMIN`, or unassigned teachers). No anonymous card-scan endpoint exists.
     - **No portal activation required:** Works for any active student (`is_active = TRUE`) actively enrolled in the target section even if `activated_at IS NULL`.
     - **Strict dual consent required:** Server checks both `DATA_PROCESSING` and `ATTENDANCE_CARD` across active parent links; if either is missing or `REVOKED`, rejects with **`403 CONSENT_REQUIRED`**, creates **no** attendance row, and logs `CARD_SCAN_BLOCKED_CONSENT` in `AuditLog`.
  7. Every newly saved attendance record writes an `ATTENDANCE_MARKED` row to `AuditLog` in the same transaction.

### FR-A5: Audited Corrections, Timezone Cutoff, and Session Locking
- **Requirement:** Modifying any already-recorded mark requires a mandatory reason, row/version concurrency protection, and an immutable `AuditLog` diff, within role-specific timezone cutoffs.
- **Acceptance Criteria:**
  1. Initial marks record `marked_by_id`, `marked_at`, and `version = 1`.
  2. Modifying any existing record (`PATCH`) requires a non-blank `correction_reason` (`3` to `500` characters) and locks `attendance_sessions -> attendance_records` (`SELECT ... FOR UPDATE`), optionally checking `expected_version` (`409 ATTENDANCE_VERSION_CONFLICT` on stale edits).
  3. **Teacher Edit Window:** An assigned `TEACHER` may edit/correct records only while the session is not `LOCKED` and current date in `schools.timezone` is on or before `attendance_date + 1 day` (until `23:59:59` of the next local day). Past that cutoff (`school_local_today > attendance_date + 1 day`) or after lock, `TEACHER` receives `403 CORRECTION_WINDOW_CLOSED` or `403 ATTENDANCE_LOCKED`.
  4. `SCHOOL_ADMIN` can lock/unlock sessions and correct any non-future date within their school even after teacher cutoff or lock, always with mandatory `correction_reason` (`AuditLog`: `ATTENDANCE_CORRECTED` or `ATTENDANCE_ADMIN_OVERRIDE`).
  5. Every correction writes `before_state` (`status`, `remarks`, `capture_mode`, `consent_state`, `version`) and `after_state` (including `correction_reason`) in `AuditLog` inside the same transaction.

### FR-A6: Parent View, Student Self View, and School Reports
- **Requirement:** Parents see attendance for actively linked children even during revoked consent (`CONSENT_PENDING`), students see their own attendance when consented, and school admins see section/school daily reports distinguishing `"not marked"` from `"absent"`.
- **Acceptance Criteria:**
  1. `GET /api/v1/parent/children/{student_id}/attendance` checks `ParentStudent.status == ACTIVE` inside `school_id` (`404 CHILD_NOT_FOUND` otherwise).
  2. **Parent View During Revoked Consent:** Actively linked parents **continue** viewing dated attendance entries (`GRANTED` and `CONSENT_PENDING` manual roster records), summary counts, and current `ConsentSummaryResponse`, while student portal login remains paused when `DATA_PROCESSING` is revoked. *(Flagged for formal legal compliance review prior to live student data.)*
  3. `GET /api/v1/student/attendance` enforces active `DATA_PROCESSING` consent via `get_current_user` (`403 CONSENT_REQUIRED` if revoked) and returns strictly `current_user.id` records.
  4. `GET /api/v1/school/attendance/reports/daily` and section views are restricted to `SCHOOL_ADMIN` (and assigned `TEACHER` on teacher routes), always reporting `not_marked` separately from `absent`.
  5. `SUPER_ADMIN` receives `403 FORBIDDEN` across all Phase 3 endpoints, and platform audit logs never expose student attendance PII.

## 4. Non-Functional and Security Requirements

- **NFR-A1 (Tenant Isolation):** All new tables include `school_id NOT NULL`, parent `UNIQUE (school_id, id)` keys, and composite foreign keys `(school_id, *_id) ON DELETE RESTRICT`.
- **NFR-A2 (Database Grants):** Migration `0002` runs under `schoolsync_migrator` and grants operational DML strictly to `schoolsync_app`; `audit_logs` and `parent_consents` remain `SELECT, INSERT`-only.
- **NFR-A3 (Audit & No PII Logging):** Every mark, blocked card scan, correction, lock/unlock, setup mutation, enrolment change, and teacher assignment writes `AuditLog` co-transactionally without printing student PII/cards to application logs.
- **NFR-A4 (Query Indexes):** Composite indexes support section daily registers, student/parent date-range views `(school_id, student_id, attendance_date DESC)`, and school daily aggregation queries.
- **NFR-A5 (Legal Review Flag):** Manual `ROSTER` attendance flagged `CONSENT_PENDING` before consent and linked parent visibility into attendance records while `DATA_PROCESSING` consent is revoked remain flagged for formal legal/privacy review prior to onboarding real schools.
- **NFR-A6 (Per-PR Security Tests):** Every Phase 3 PR ships with PostgreSQL tests as `schoolsync_app`, `ruff check .`, `pip-audit`, smoke test coverage, and `CHANGELOG.md` updates.

## 5. Locked Decisions Summary

1. **Academic Years:** Dedicated `academic_years` table with at most one `is_current = TRUE` year per school.
2. **Granularity:** Daily section attendance for v1 (`NOT_MARKED` when unrecorded, never defaulted to `ABSENT`).
3. **Edit Window & Timezone:** Validated `schools.timezone` (default `Asia/Kolkata`); no future dates; `TEACHER` editable until `23:59:59` of `attendance_date + 1 day` in `schools.timezone` unless `LOCKED`; `SCHOOL_ADMIN` anytime with mandatory `correction_reason`.
4. **Card Scan (`CARD_SCAN`):** Authorized `TEACHER` (assigned section) or `SCHOOL_ADMIN` only; works without student portal activation (`activated_at IS NULL`), strictly requiring both `DATA_PROCESSING` and `ATTENDANCE_CARD` consents.
5. **Teacher Access & Privacy:** `403` on unassigned section in own school, `404` cross-school, zero student email/phone returned to teachers.
6. **Atomic & Conflict-Safe Saves:** Atomic bulk roster transaction with safe idempotent retries (`client_request_id` / unchanged same-actor replay) and `409 Conflict` blocking silent overwrites between concurrent users.
7. **Parent Visibility:** Linked parent retains view access while `DATA_PROCESSING` consent is revoked *(flagged for legal review)*.
8. **Deferred Scope:** Holiday calendar and offline mobile marking/sync are deferred to later phases.
