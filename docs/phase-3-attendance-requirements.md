# Phase 3 Requirements and Acceptance Criteria: Attendance and Academic Structure

## 1. Purpose and Scope

Phase 3 delivers the first end-to-end operational vertical slice on top of the Phase 2 identity, multi-tenant, parental-consent, and audit-log foundation: school academic structure (academic years, classes 1–12, sections), student enrolments, teacher assignments, daily attendance marking (`ROSTER` and `CARD_SCAN`), audited attendance corrections, school reporting, and consent-aware parent and student attendance views.

TypeScript admin web screens and Flutter mobile views consume these REST APIs directly once the Phase 3 backend PRs and contracts are approved.

## 2. User Roles and Access Scope

- `SCHOOL_ADMIN`: Creates and manages academic years, classes, sections, student enrolments, and teacher assignments within their own approved school. Can mark, correct, lock, and review attendance across any section in their school.
- `TEACHER`: Views only their own actively assigned sections and the attendance roster for those sections. Can open daily sessions, mark attendance (`ROSTER` and `CARD_SCAN`), and submit corrections within the allowed teacher correction window for assigned sections only.
- `PARENT`: Views daily attendance records and monthly summaries strictly for their own actively linked children (`parent_students.status = ACTIVE`) in the same school, alongside active consent status.
- `STUDENT`: Views strictly their own attendance records and monthly summary while `DATA_PROCESSING` consent is active and account is activated.
- `SUPER_ADMIN`: Receives `403 Forbidden` on all academic, enrolment, and attendance endpoints to maintain strict least-privilege separation from school student/parent personal data.

## 3. Functional Requirements and Acceptance Criteria

### FR-A1: Academic Years, Classes (1–12), and Sections
- **Requirement:** Each approved school organizes students into classes (grades 1–12) and named sections scoped to an academic year without cross-school leakage.
- **Acceptance Criteria:**
  1. `SCHOOL_ADMIN` can create, list, and archive/deactivate academic years (`academic_years`, e.g., `2026-2027`), with at most one active current year (`is_current = TRUE`) enforced at the database level per school.
  2. `SCHOOL_ADMIN` can create, list, and update classes (`grade_level` between `1` and `12`, unique class name per school).
  3. `SCHOOL_ADMIN` can create, list, and update sections under `(academic_year_id, class_id)` with unique section names per `(school_id, academic_year_id, class_id)`.
  4. All queries and foreign keys enforce `school_id`; cross-school references return `404` and are also rejected by PostgreSQL composite foreign keys.
  5. Mutations write `AuditLog` rows inside the same transaction.

### FR-A2: Student Enrolments (Transfer History and Single Active Section Rule)
- **Requirement:** Every student enrolled in an academic year belongs to at most one active section at a time, while preserving prior section transfers and allowing enrolment prior to consent/activation for manual roster marking.
- **Acceptance Criteria:**
  1. `SCHOOL_ADMIN` can enroll any existing `STUDENT` (`users.role = 'STUDENT'`) belonging to the same school into an active section in the current or specified academic year, optionally assigning a positive `roll_number`.
  2. Non-student accounts (`TEACHER`, `PARENT`, `SCHOOL_ADMIN`, `SUPER_ADMIN`) and cross-school users are rejected when enrolling.
  3. Database constraints guarantee at most one `ACTIVE` enrolment per `(school_id, academic_year_id, student_id)` and unique active `roll_number` per `(school_id, section_id)`.
  4. Transferring or withdrawing a student updates the prior enrolment row (`TRANSFERRED` or `WITHDRAWN`, setting `ended_at`) and (for transfers) creates a new `ACTIVE` enrolment atomically in one transaction, preserving historical attendance records in the original section.
  5. Enrolment does **not** require completed `DATA_PROCESSING` consent or account activation, enabling manual `ROSTER` attendance tagged `CONSENT_PENDING` (`FR-9.7` of Phase 2).
  6. Enrolment creation, transfer, and withdrawal write `AuditLog` entries inside the same transaction.

### FR-A3: Teacher Section Assignments
- **Requirement:** `TEACHER` users can view rosters and mark/correct attendance strictly for sections to which they are actively assigned.
- **Acceptance Criteria:**
  1. `SCHOOL_ADMIN` can assign an active, activated `TEACHER` from the same school to a section (`CLASS_TEACHER` or `CO_TEACHER`), and can unassign/deactivate an assignment (`is_active = FALSE`).
  2. Non-teacher roles and cross-school users are rejected.
  3. Only one active assignment row per `(school_id, section_id, teacher_id)` is permitted (`partial unique index`).
  4. A `TEACHER` requesting an unassigned section in their own school receives `403 Forbidden`; requesting a cross-school or missing section ID returns `404 Not Found`.
  5. Teacher assignment rosters expose academic/attendance fields (`student_id`, `full_name`, `admission_number`, `student_card_code`, `roll_number`, `consent_state`) and omit private student email/phone contact fields.
  6. Assignment changes write `AuditLog` entries inside the same transaction.

### FR-A4: Daily Attendance Marking (`ROSTER` and `CARD_SCAN`)
- **Requirement:** Teachers (for assigned sections) and School Admins record daily section attendance via manual roster entry or student ID card scan, enforcing parental consent rules per capture mode.
- **Acceptance Criteria:**
  1. An attendance session is unique per `(school_id, section_id, attendance_date)` and validates that `attendance_date` is not in the future relative to the school's configured timezone (`400 FUTURE_ATTENDANCE_FORBIDDEN`).
  2. Valid attendance statuses are `PRESENT`, `ABSENT`, `LATE`, `HALF_DAY`, and `EXCUSED`.
  3. Only `ACTIVE` enrolled students of that section on the target date can be marked in normal marking requests.
  4. **Manual Roster (`ROSTER`):**
     - Allowed even when parental consent is missing or revoked.
     - Server evaluates current multi-parent `DATA_PROCESSING` consent per student inside the marking transaction: sets `consent_state = GRANTED` when valid, or `CONSENT_PENDING` when missing/revoked.
     - Supports marking the full section roster atomically in one request (`POST /.../roster`) cleanly using row locking (`SELECT ... FOR UPDATE`).
  5. **Card Scan (`CARD_SCAN`):**
     - Identifies the student by `student_card_code` within caller's `school_id` and resolves/validates active enrolment in the target section (`404` if outside caller school or not actively enrolled in the assigned section).
     - Enforces **both** `DATA_PROCESSING` and `ATTENDANCE_CARD` consents across active parent links: if either is missing or `REVOKED`, rejects immediately with `403 CONSENT_REQUIRED`, writes **no** `attendance_records` row, and logs `CARD_SCAN_BLOCKED_CONSENT` in `AuditLog`.
     - If satisfied, marks/records attendance with `capture_mode = CARD_SCAN` and `consent_state = GRANTED`.
  6. Duplicate record creation races for `(school_id, session_id, student_id)` are prevented cleanly via unique constraints and `SELECT ... FOR UPDATE` on the session.
  7. Every newly created record writes an `ATTENDANCE_MARKED` entry to `AuditLog` in the same transaction.

### FR-A5: Audited Attendance Corrections and Session Locking
- **Requirement:** Changing any already-recorded attendance mark requires an explicit reason, row-level locking, and an immutable `AuditLog` diff; teachers cannot edit past the correction window or after admin locking.
- **Acceptance Criteria:**
  1. Initial mark submission sets `marked_by_id`, `marked_at`, and `version = 1`.
  2. Updating any existing attendance record (changing `status`, `remarks`, or `capture_mode`) requires a non-blank `correction_reason` (`3` to `500` characters); requests without `correction_reason` fail (`422` / `400 CORRECTION_REASON_REQUIRED`).
  3. Concurrent updates to the same record use `SELECT ... FOR UPDATE` (plus optional `expected_version` optimistic check -> `409 ATTENDANCE_VERSION_CONFLICT`) to prevent lost overwrites.
  4. `TEACHER` users can edit/correct records only on assigned sections while the session is not `LOCKED` and `attendance_date` is within the allowed teacher correction window (default: current date and previous `1` day, up to school-local cutoff; `403 CORRECTION_WINDOW_CLOSED` or `403 ATTENDANCE_LOCKED` outside).
  5. `SCHOOL_ADMIN` can lock/unlock a daily session and perform late/post-lock corrections across their own school, always supplying a mandatory `correction_reason` (`ATTENDANCE_CORRECTED` in `AuditLog`).
  6. Every correction records `before_state` (`status`, `remarks`, `capture_mode`, `consent_state`, `version`) and `after_state` (including `correction_reason`) in `AuditLog` inside the same database transaction.

### FR-A6: Parent View, Student Self View, and School Reports
- **Requirement:** Parents see attendance strictly for actively linked children, students see strictly their own attendance when consented, and admins see school-wide daily/defaulter summaries.
- **Acceptance Criteria:**
  1. `GET /api/v1/parent/children/{student_id}/attendance` verifies `PARENT` role and `ParentStudent.status == ACTIVE` inside `school_id` (`404 CHILD_NOT_FOUND` otherwise, hiding unlinked or revoked links).
  2. Parent view returns dated attendance entries (`date`, `section`, `status`, `capture_mode`, `consent_state`, `corrected_at`, `correction_reason`), aggregate period counts, and current `ConsentSummaryResponse` so parents understand any `CONSENT_PENDING` tag or disabled card-scan status.
  3. `GET /api/v1/student/attendance` requires an activated student with valid `DATA_PROCESSING` consent (enforced globally by `get_current_user`) and returns strictly the authenticated student's own records (`student_id = current_user.id`).
  4. `GET /api/v1/school/attendance/reports/daily` and section register endpoints are restricted to `SCHOOL_ADMIN` (own school only) and assigned `TEACHER` (for assigned sections only via teacher routes).
  5. `SUPER_ADMIN` receives `403 FORBIDDEN` on all student/parent/section attendance endpoints, and no student attendance PII is exposed in `/api/v1/platform/audit-logs`.

## 4. Non-Functional and Security Requirements

- **NFR-A1 (Database Tenant Isolation):** All new academic and attendance tables include `school_id NOT NULL`, composite `UNIQUE (school_id, id)` on parent entities (`academic_years`, `classes`, `sections`, `attendance_sessions`), and composite foreign keys including `school_id` (`ON DELETE RESTRICT`).
- **NFR-A2 (Least-Privilege DB Grants):** Alembic migration `0002` connects as `schoolsync_migrator` and grants `SELECT, INSERT, UPDATE, DELETE` (plus `USAGE` if any sequences) strictly on operational tables to `schoolsync_app`; `audit_logs` and `parent_consents` remain `SELECT, INSERT`-only.
- **NFR-A3 (No Plaintext Card/PII Leaks in Logs):** Structured logs avoid printing student names, card codes, or remarks; `AuditLog` stores state diffs inside the caller transaction.
- **NFR-A4 (Performance & Composite Indexes):** Composite indexes support section daily register queries, parent child calendar date-range queries `(school_id, student_id, attendance_date DESC)`, and school-wide daily summary counts (`EXPLAIN` friendly without sequential scans).
- **NFR-A5 (Security Tests per PR):** Every PR in Phase 3 ships with PostgreSQL integration tests executed as `schoolsync_app` verifying role checks, cross-school IDOR, unassigned-teacher rejection, `CARD_SCAN` dual-consent enforcement, `ROSTER` `CONSENT_PENDING` tagging, mandatory `correction_reason`, concurrency locking, `AuditLog` atomicity, and `pip-audit` + `ruff` + `CHANGELOG.md`.
