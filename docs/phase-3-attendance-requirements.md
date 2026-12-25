# Phase 3 Requirements and Acceptance Criteria: Attendance and Academic Structure

## 1. Purpose and Scope

Phase 3 delivers the first end-to-end operational vertical slice on top of the Phase 2 identity, multi-tenant, parental-consent, and audit-log foundation: school academic structure (academic years, classes 1–12, sections), date-bounded student enrolments, teacher assignments, daily attendance marking (`ROSTER` and `CARD_SCAN`), audited attendance corrections and late admin marking, school reporting, and consent-aware parent and student attendance views.

TypeScript admin web screens and Flutter mobile views consume these REST APIs once Phase 3 backend contracts are approved and built.

### Out of Scope / Deferred to Later Phases
- **Holiday / Non-Working-Day Calendar:** Tracking school holidays, weekly offs, and vacation exclusions in attendance percentages is scheduled as later work.
- **Offline Marking & Sync Queue:** Local offline capture and delayed conflict reconciliation on teacher mobile devices are scheduled as later work.
- **Period / Subject Attendance:** Attendance v1 tracks daily section-level attendance; period-wise sessions come later.

## 2. User Roles and Access Scope

- `SCHOOL_ADMIN`: Creates and manages academic years, classes, sections, student enrolments, teacher assignments, and `schools.timezone` within their own approved school. Can mark, correct, lock, unlock, and review attendance across any section in their school (must provide a reason when marking or editing past the teacher cutoff).
- `TEACHER`: Views only their own actively assigned sections and academic/attendance rosters for those sections (never student email or phone PII). Operates `ROSTER` and `CARD_SCAN` attendance and submits corrections within the teacher edit window strictly for assigned sections (`403 Forbidden` for unassigned sections in own school; `404 Not Found` cross-school).
- `PARENT`: Views dated attendance entries, `"NOT_MARKED"` / marked states, and monthly summaries strictly for their own actively linked children (`parent_students.status = ACTIVE`) in the same school, including while `DATA_PROCESSING` consent is revoked, alongside consent controls. *(Flagged for legal review.)*
- `STUDENT`: Views strictly their own attendance records and monthly summary while `DATA_PROCESSING` consent is active and account is activated.
- `SUPER_ADMIN`: Receives `403 Forbidden` on all academic, enrolment, and attendance endpoints to maintain strict least-privilege separation from school student/parent personal data.

## 3. Functional Requirements and Acceptance Criteria

### FR-A1: Academic Years, Classes (1–12), Sections, and School Timezone
- **Requirement:** Each approved school configures a validated IANA timezone (`default = Asia/Kolkata`) and organizes students into classes (grades 1–12) and named sections scoped to dedicated `academic_years`.
- **Acceptance Criteria:**
  1. `schools.timezone` stores a validated IANA timezone name (default `Asia/Kolkata`); invalid or unrecognized timezone names are rejected with `422`.
  2. `SCHOOL_ADMIN` creates, lists, and switches active `academic_years` (`2026-2027`), with at most one active `is_current = TRUE` year enforced per school in PostgreSQL so yearly promotions preserve historical sections and attendance.
  3. `SCHOOL_ADMIN` creates, lists, and updates classes (`grade_level` `1..12`, unique name per school) and sections under `(academic_year_id, class_id)` (`UNIQUE (school_id, academic_year_id, class_id, name)`).
  4. All queries and composite foreign keys enforce `school_id`; cross-school references return `404 Not Found`.
  5. All setup mutations write `AuditLog` entries inside the same transaction.

### FR-A2: Student Enrolments (Date Bounds, Academic-Year Consistency, Transfers)
- **Requirement:** Every student enrolment tracks `start_date` and optional `end_date`, guarantees the enrolment's `academic_year_id` matches its section's `academic_year_id` via composite FK, allows only one active section per year without overlapping date windows, and permits enrolment prior to consent/activation for manual roster marking.
- **Acceptance Criteria:**
  1. `student_enrolments` includes `start_date` (`NOT NULL`) and `end_date` (`NULL` while `ACTIVE`, `NOT NULL` and `>= start_date` once `TRANSFERRED`/`WITHDRAWN`), both strictly inside `[academic_year.start_date, academic_year.end_date]`.
  2. PostgreSQL composite foreign key `(school_id, academic_year_id, section_id) -> sections(school_id, academic_year_id, id)` guarantees every enrolment uses the exact same `school_id` and `academic_year_id` as its section.
  3. Non-student accounts (`TEACHER`, `PARENT`, `SCHOOL_ADMIN`, `SUPER_ADMIN`) and cross-school users are rejected when enrolling.
  4. PostgreSQL partial unique indexes enforce at most one `ACTIVE` enrolment per `(school_id, academic_year_id, student_id)` and unique active `roll_number` per `(school_id, section_id)`; a PostgreSQL `EXCLUDE USING gist` constraint (`btree_gist` extension) blocks overlapping `[start_date, end_date]` ranges for the same `(school_id, academic_year_id, student_id)` at the database layer.
  5. Transferring or withdrawing sets `end_date = effective_date - 1 day` (ending the prior enrolment before `effective_date`) and (for transfers) inserts the new `ACTIVE` enrolment starting on `effective_date` atomically in one transaction. Both operations **must reject with `409 ENROLMENT_ATTENDANCE_CONFLICT`** if any attendance record already exists in the old section on or after `effective_date` (or if `effective_date <= old_enrolment.start_date`), returning the **earliest allowed `effective_date`** (`max(old_enrolment.start_date, max_attendance_date) + 1 day`) so existing attendance records never fall outside enrolment dates.
  6. Enrolment does **not** require completed `DATA_PROCESSING` consent or portal activation (`activated_at`), supporting manual `ROSTER` attendance tagged `CONSENT_PENDING`.
  7. Enrolment creation, transfer, and withdrawal write `AuditLog` entries in the same transaction.

### FR-A3: Teacher Section Assignments and Roster PII Guard
- **Requirement:** `TEACHER` users can view rosters and mark/correct attendance strictly for sections to which they are actively assigned, without access to personal student contact details.
- **Acceptance Criteria:**
  1. `SCHOOL_ADMIN` assigns an active, activated `TEACHER` in the same school to a section (`CLASS_TEACHER` or `CO_TEACHER`) and may deactivate an assignment (`is_active = FALSE`).
  2. Non-teacher roles and cross-school users are rejected; at most one active assignment per `(school_id, section_id, teacher_id)` is allowed.
  3. A `TEACHER` requesting an unassigned section within their own school receives **`403 Forbidden`** (`TEACHER_NOT_ASSIGNED_TO_SECTION`); requesting a missing or cross-school section ID returns **`404 Not Found`**.
  4. Teacher section rosters and attendance payloads expose academic fields only (`student_id`, `full_name`, `admission_number`, `student_card_code`, `roll_number`, `consent_state`, `attendance_card_granted`) and **never** expose student email or phone PII.
  5. Assignment writes create `AuditLog` entries in the same transaction.

### FR-A4: Daily Attendance Marking (`ROSTER`, `CARD_SCAN`, `NOT_MARKED`, Date-Effective Roster, Uniqueness)
- **Requirement:** Daily v1 attendance binds sessions to their section's academic year and records to their session's section/date via composite FKs, guarantees at most one record per student per date across the whole school, uses enrolment dates for historical rosters/marking inside the academic year, handles post-card-scan roster saves cleanly, and enforces explicit completion on submission.
- **Acceptance Criteria:**
  1. **Session Integrity & Academic-Year / Future Date Guards:**
     - `attendance_sessions` is unique per `(school_id, section_id, attendance_date)` and enforces composite FK `(school_id, academic_year_id, section_id) -> sections(school_id, academic_year_id, id)`.
     - `attendance_date` must fall inside `[academic_year.start_date, academic_year.end_date]` (`400 DATE_OUTSIDE_ACADEMIC_YEAR`) and must not exceed today in `schools.timezone` (`400 FUTURE_ATTENDANCE_FORBIDDEN`).
  2. **Per-Student Daily Uniqueness & Record-Session Integrity:**
     - PostgreSQL enforces `UNIQUE (school_id, student_id, attendance_date)` on `attendance_records` so a student can never have two records on the same calendar date (even across a mid-year or same-day section transfer).
     - PostgreSQL composite FK `(school_id, session_id, section_id, attendance_date) -> attendance_sessions(school_id, id, section_id, attendance_date)` guarantees every record's `section_id` and `attendance_date` match its parent session.
  3. **Date-Effective Enrolment Roster:** Past/current roster views and marking (`ROSTER`, `CARD_SCAN`, and submission completeness checks) determine who belonged to `section_id` on `attendance_date` using enrolment date windows (`enrolment.start_date <= attendance_date AND (enrolment.end_date IS NULL OR enrolment.end_date >= attendance_date)`), not only current `status = ACTIVE`.
  4. **Explicit `NOT_MARKED` vs `ABSENT` Rule:** Any student enrolled on `attendance_date` who has no `attendance_records` row is reported explicitly as **`NOT_MARKED`** (`status = null`), **never** inferred as `"ABSENT"`. Summary counts track `not_marked_count` separately from `absent_count`.
  5. **Atomic Whole-Class Save, Retry Safety, and Card-Scan Coexistence:**
     - Bulk `ROSTER` save executes in one atomic transaction (`attendance_sessions` + new `attendance_records` + `AuditLog` rows).
     - If an existing `attendance_records` row for `(school_id, student_id, attendance_date)` already exists in that section with the **same `status`** (for example, created earlier by a morning `CARD_SCAN`, another co-teacher, or a double-tap/network retry), the server **keeps the existing record untouched** (even if created by another user) and saves the remaining unmarked students cleanly.
     - Only a **different `status`** on an existing record (including a record from another section on the same date) causes a **`409 Conflict`** (`ATTENDANCE_CONFLICT`): the transaction rolls back atomically so neither user silently overwrites the other, and the error returns the exact **`conflicts` list of conflicting students** (with existing vs requested status).
  6. **Submission Completeness Rule (`submit = true`):**
     - Saving with `submit = true` requires **every student enrolled in that section on `attendance_date`** to have a mark (combining existing marks such as card scans with the submitted marks).
     - If any enrolled student would remain `NOT_MARKED`, the server refuses to mark the session `SUBMITTED` (`400 INCOMPLETE_ROSTER_SUBMISSION`, returning `unmarked_student_ids`), and the session stays `OPEN`. Partial saves must use `submit = false`, keeping `session.status = OPEN`.
  7. **Manual Roster Consent Rule (`ROSTER`):** Allowed even when parental consent is missing or revoked; sets `consent_state = GRANTED` or `CONSENT_PENDING`.
  8. **Card Scan (`CARD_SCAN`) Rules:**
     - **Staff-only operation:** Strictly assigned section `TEACHER` or `SCHOOL_ADMIN` (`403 Forbidden` for `STUDENT`, `PARENT`, `SUPER_ADMIN`, or unassigned teachers). No anonymous endpoint exists.
     - **No portal activation required:** Works for any `is_active = TRUE` student enrolled in that section on `attendance_date` even when `activated_at IS NULL`.
     - **Strict dual consent required:** Checks both `DATA_PROCESSING` and `ATTENDANCE_CARD`; if either is missing or `REVOKED`, rejects with **`403 CONSENT_REQUIRED`**, creates **no** attendance row, and logs `CARD_SCAN_BLOCKED_CONSENT` in `AuditLog`.
  9. Every newly saved attendance record writes an `ATTENDANCE_MARKED` row to `AuditLog` in the same transaction.

### FR-A5: Audited Corrections, Timezone Cutoff, Late Admin Reason, and Session Locking
- **Requirement:** Changing any already-recorded mark — or first-time admin marking/editing past the teacher cutoff — requires a mandatory reason, row/version locking, and an immutable `AuditLog` entry inside the same transaction.
- **Acceptance Criteria:**
  1. Initial marks record `marked_by_id`, `marked_at`, and `version = 1`.
  2. Modifying any existing record (`PATCH`) requires a non-blank `correction_reason` (`3` to `500` characters) and locks `attendance_sessions -> attendance_records` (`SELECT ... FOR UPDATE`), checking optional `expected_version` (`409 ATTENDANCE_VERSION_CONFLICT` on stale edits).
  3. **Teacher Edit Window:** An assigned `TEACHER` may mark or correct records only while the session is not `LOCKED` and current local date in `schools.timezone` satisfies `school_local_today <= attendance_date + 1 day` (until `23:59:59` of the day after `attendance_date`). Past cutoff or when `LOCKED`, `TEACHER` receives `403 CORRECTION_WINDOW_CLOSED` or `403 ATTENDANCE_LOCKED`.
  4. **Mandatory Reason for Admin Marking or Editing Past Cutoff:** Whenever `school_local_today > attendance_date + 1 day` (or `session.status == LOCKED`), **`SCHOOL_ADMIN` MUST provide a non-blank reason (`3..500` chars) — including for first-time `ROSTER` or `CARD_SCAN` marking as well as `PATCH` edits** (`422` / `400 LATE_REASON_REQUIRED` if omitted). All such records store the reason and write `AuditLog` (`ATTENDANCE_ADMIN_LATE_MARK` or `ATTENDANCE_CORRECTED` / `ATTENDANCE_ADMIN_OVERRIDE`).
  5. `SCHOOL_ADMIN` can lock/unlock sessions (`ATTENDANCE_SESSION_LOCKED` / `UNLOCKED`).
  6. Every correction writes `before_state` and `after_state` (including `correction_reason`) in `AuditLog` inside the same transaction.

### FR-A6: Parent View, Student Self View, and School Reports
- **Requirement:** Parents see attendance for actively linked children even during revoked consent (`CONSENT_PENDING`), students see their own attendance when consented, and school admins see section/school daily reports distinguishing `"not marked"` from `"absent"`.
- **Acceptance Criteria:**
  1. `GET /api/v1/parent/children/{student_id}/attendance` checks `ParentStudent.status == ACTIVE` inside `school_id` (`404 CHILD_NOT_FOUND` otherwise).
  2. **Parent View During Revoked Consent:** Actively linked parents **continue** viewing dated attendance entries (`GRANTED` and `CONSENT_PENDING` manual roster records), summary counts, and current `ConsentSummaryResponse`, while student portal login remains paused when `DATA_PROCESSING` is revoked. *(Flagged for formal legal compliance review prior to live student data.)*
  3. `GET /api/v1/student/attendance` enforces active `DATA_PROCESSING` consent via `get_current_user` (`403 CONSENT_REQUIRED` if revoked) and returns strictly `current_user.id` records.
  4. `GET /api/v1/school/attendance/reports/daily` and section views are restricted to `SCHOOL_ADMIN` (and assigned `TEACHER` on teacher routes), using date-effective enrolments and always reporting `not_marked` separately from `absent`.
  5. `SUPER_ADMIN` receives `403 FORBIDDEN` across all Phase 3 endpoints, and platform audit logs never expose student attendance PII.

## 4. Non-Functional and Security Requirements

- **NFR-A1 (Database Integrity):** All new tables include `school_id NOT NULL`, composite FKs enforcing same-school, same-academic-year `(school_id, academic_year_id, section_id)`, same-session `(school_id, session_id, section_id, attendance_date)`, PostgreSQL `EXCLUDE USING gist` blocking overlapping `(school_id, academic_year_id, student_id, daterange)` enrolments, and per-student per-date uniqueness `UNIQUE (school_id, student_id, attendance_date)`.
- **NFR-A2 (Database Grants):** Migration `0002` runs under `schoolsync_migrator` and grants operational DML strictly to `schoolsync_app`; `audit_logs` and `parent_consents` remain `SELECT, INSERT`-only.
- **NFR-A3 (Audit & No PII Logging):** Every mark, blocked card scan, late admin mark, correction, lock/unlock, setup mutation, enrolment change, and teacher assignment writes `AuditLog` co-transactionally without printing student PII/cards to logs.
- **NFR-A4 (Query Indexes):** Composite indexes support date-effective enrolment queries, student/parent date-range views `(school_id, student_id, attendance_date DESC)`, and school daily summaries.
- **NFR-A5 (Legal Review Flag):** Manual `ROSTER` attendance flagged `CONSENT_PENDING` before consent and linked parent visibility into attendance records while `DATA_PROCESSING` consent is revoked remain flagged for formal legal/privacy review prior to onboarding real schools.
- **NFR-A6 (Per-PR Security Tests):** Every Phase 3 PR ships with PostgreSQL tests as `schoolsync_app`, `ruff check .`, `pip-audit`, smoke test coverage, and `CHANGELOG.md` updates.

## 5. Locked Decisions Summary

1. **Academic Years:** Dedicated `academic_years` table (`is_current = TRUE` unique per school), enforced across sections, enrolments, and sessions by composite FKs.
2. **Enrolment Dates & Eligibility:** `student_enrolments` carries `start_date` and `end_date` inside the academic year; past rosters, marking, and `submit=true` completeness use students enrolled on `attendance_date`, with `attendance_date` inside `[academic_year.start_date, academic_year.end_date]`.
3. **Daily Granularity & `"NOT_MARKED"`:** Daily v1 attendance with explicit `NOT_MARKED` for unrecorded students; PostgreSQL enforces `UNIQUE (school_id, student_id, attendance_date)`.
4. **Roster Save After Card Scans & Conflicts:** Identical existing statuses are preserved untouched (even if marked by another user or `CARD_SCAN`), saving the remaining students cleanly; any differing status triggers an atomic `409 Conflict` returning the conflicting students list.
5. **Strict Complete Submission:** `submit=true` requires every enrolled student on `attendance_date` to have a mark; otherwise the session stays `OPEN`.
6. **Timezone Cutoff & Admin Late Reason:** Validated `schools.timezone` (default `Asia/Kolkata`); no future dates; teacher edits allowed until `23:59:59` of `attendance_date + 1 day` unless `LOCKED`; `SCHOOL_ADMIN` marking or editing past teacher cutoff always requires a reason (including first-time marking).
7. **Card Scan & Teacher Isolation:** Restricted to assigned `TEACHER` or `SCHOOL_ADMIN`; works without portal activation only with both consents; `403` unassigned own-school section, `404` cross-school, no student email/phone for teachers.
8. **Parent View & Deferred Scope:** Linked parent views records during revoked consent *(flagged for legal review)*; holiday calendar, offline sync, and period attendance are deferred to later phases.
