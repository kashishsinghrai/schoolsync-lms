# Phase 3 Technical Design: Attendance and Academic Structure

This document translates [phase-3-attendance-requirements.md](./phase-3-attendance-requirements.md) into PostgreSQL schemas, Alembic migration specifications, API contracts, concurrency and idempotency rules, security controls, and a small-PR build sequence. No application code or migrations are created until approved.

---

## 1. Database Design (PostgreSQL + SQLAlchemy 2 + Alembic Migration `0002`)

### Global Schema Rules (Consistent With Phase 2)
- Primary keys remain `UUID` (`gen_random_uuid()`), timestamps use UTC `TIMESTAMPTZ`, and calendar attendance uses `DATE` evaluated against `schools.timezone`.
- Every academic and attendance table includes `school_id NOT NULL` and `UNIQUE (school_id, id)` on parent tables so child and join tables enforce composite foreign keys `(school_id, *_id) ON DELETE RESTRICT`.
- Alembic runs under `schoolsync_migrator`; runtime `schoolsync_app` receives `SELECT, INSERT, UPDATE, DELETE` only on operational tables while `audit_logs` and `parent_consents` remain `SELECT, INSERT`-only with immutability triggers.

### Schema Addition on `schools`
- Add `timezone VARCHAR(64) NOT NULL DEFAULT 'Asia/Kolkata'` on `schools`.
- Validated at Pydantic / service layer against `zoneinfo.available_timezones()` and `ZoneInfo(tz)` (`422` on unrecognized zone names).

### New PostgreSQL Enums
1. `enrolment_status`: `'ACTIVE'`, `'TRANSFERRED'`, `'WITHDRAWN'`
2. `teacher_assignment_role`: `'CLASS_TEACHER'`, `'CO_TEACHER'`
3. `attendance_session_status`: `'OPEN'`, `'SUBMITTED'`, `'LOCKED'`
4. `attendance_status`: `'PRESENT'`, `'ABSENT'`, `'LATE'`, `'HALF_DAY'`, `'EXCUSED'` *(stored only for marked rows; unrecorded enrolled students have no row and are represented as `"NOT_MARKED"` in read responses)*
5. `attendance_capture_mode`: `'ROSTER'`, `'CARD_SCAN'`
6. `attendance_consent_state`: `'GRANTED'`, `'CONSENT_PENDING'`

### Table Specifications

#### 1.1 `academic_years`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Academic year ID |
| `school_id` | `UUID` | `FK -> schools.id`, `NOT NULL` | Tenant scope |
| `name` | `VARCHAR(32)` | `NOT NULL` (e.g. `2026-2027`) | Year label |
| `start_date` | `DATE` | `NOT NULL` | Start date |
| `end_date` | `DATE` | `NOT NULL` | End date |
| `is_current` | `BOOLEAN` | `NOT NULL`, default `FALSE` | Active default year flag |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- **Constraints & Indexes:**
  - `uq_academic_years_school_id`: `UNIQUE (school_id, id)`
  - `uq_academic_years_school_name`: `UNIQUE (school_id, name)`
  - `ck_academic_years_dates`: `CHECK (end_date > start_date)`
  - `uq_academic_years_one_current`: `UNIQUE (school_id) WHERE is_current = true`

#### 1.2 `classes`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Class ID |
| `school_id` | `UUID` | `FK -> schools.id`, `NOT NULL` | Tenant scope |
| `name` | `VARCHAR(64)` | `NOT NULL` (e.g. `Class 5`) | Class display name |
| `grade_level` | `SMALLINT` | `NOT NULL` (`1..12`) | Canonical grade number |
| `is_active` | `BOOLEAN` | `NOT NULL`, default `TRUE` | Active toggle |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- **Constraints:**
  - `uq_classes_school_id`: `UNIQUE (school_id, id)`
  - `uq_classes_school_name`: `UNIQUE (school_id, name)`
  - `ck_classes_grade_level`: `CHECK (grade_level BETWEEN 1 AND 12)`

#### 1.3 `sections`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Section ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `academic_year_id` | `UUID` | `NOT NULL` | Parent academic year |
| `class_id` | `UUID` | `NOT NULL` | Parent class |
| `name` | `VARCHAR(32)` | `NOT NULL` (e.g. `A`, `B`) | Section identifier |
| `room_label` | `VARCHAR(32)` | `NULL` | Optional room label |
| `capacity` | `SMALLINT` | `NULL` | Optional capacity (`> 0`) |
| `is_active` | `BOOLEAN` | `NOT NULL`, default `TRUE` | Active toggle |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- **Composite FKs & Constraints:**
  - `FOREIGN KEY (school_id, academic_year_id) REFERENCES academic_years (school_id, id) ON DELETE RESTRICT`
  - `FOREIGN KEY (school_id, class_id) REFERENCES classes (school_id, id) ON DELETE RESTRICT`
  - `uq_sections_school_id`: `UNIQUE (school_id, id)`
  - `uq_sections_unique_name`: `UNIQUE (school_id, academic_year_id, class_id, name)`
  - `ck_sections_capacity`: `CHECK (capacity IS NULL OR capacity > 0)`

#### 1.4 `student_enrolments`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Enrolment ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `academic_year_id` | `UUID` | `NOT NULL` | Year reference for single-active-section enforcement |
| `section_id` | `UUID` | `NOT NULL` | Enrolled section |
| `student_id` | `UUID` | `NOT NULL` | Student user ID (`role = STUDENT`) |
| `roll_number` | `INTEGER` | `NULL` | Section roll number (`> 0`) |
| `status` | `enrolment_status` | `NOT NULL`, default `'ACTIVE'` | `ACTIVE`, `TRANSFERRED`, or `WITHDRAWN` |
| `enrolled_by_id` | `UUID` | `NOT NULL` | Acting `SCHOOL_ADMIN` |
| `enrolled_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Start timestamp |
| `ended_at` | `TIMESTAMPTZ` | `NULL` | Populated on transfer/withdrawal |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- **Composite FKs & Partial Unique Indexes:**
  - `FOREIGN KEY (school_id, academic_year_id) REFERENCES academic_years (school_id, id) ON DELETE RESTRICT`
  - `FOREIGN KEY (school_id, section_id) REFERENCES sections (school_id, id) ON DELETE RESTRICT`
  - `FOREIGN KEY (school_id, student_id) REFERENCES users (school_id, id) ON DELETE RESTRICT`
  - `FOREIGN KEY (school_id, enrolled_by_id) REFERENCES users (school_id, id) ON DELETE RESTRICT`
  - `uq_student_enrolments_one_active_per_year`: `UNIQUE (school_id, academic_year_id, student_id) WHERE status = 'ACTIVE'`
  - `uq_student_enrolments_active_roll`: `UNIQUE (school_id, section_id, roll_number) WHERE status = 'ACTIVE' AND roll_number IS NOT NULL`
  - `ck_student_enrolments_roll_positive`: `CHECK (roll_number IS NULL OR roll_number > 0)`
  - `ix_student_enrolments_section_active`: `(school_id, section_id, status)`
  - `ix_student_enrolments_student`: `(school_id, student_id, status)`

#### 1.5 `teacher_section_assignments`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Assignment ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `section_id` | `UUID` | `NOT NULL` | Assigned section |
| `teacher_id` | `UUID` | `NOT NULL` | Assigned `TEACHER` |
| `assignment_role` | `teacher_assignment_role` | `NOT NULL`, default `'CLASS_TEACHER'` | `CLASS_TEACHER` or `CO_TEACHER` |
| `is_active` | `BOOLEAN` | `NOT NULL`, default `TRUE` | Active toggle |
| `assigned_by_id` | `UUID` | `NOT NULL` | Acting `SCHOOL_ADMIN` |
| `assigned_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Assignment timestamp |
| `unassigned_at` | `TIMESTAMPTZ` | `NULL` | Deactivation timestamp |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- **Composite FKs & Partial Unique Index:**
  - `FOREIGN KEY (school_id, section_id) REFERENCES sections (school_id, id) ON DELETE RESTRICT`
  - `FOREIGN KEY (school_id, teacher_id) REFERENCES users (school_id, id) ON DELETE RESTRICT`
  - `FOREIGN KEY (school_id, assigned_by_id) REFERENCES users (school_id, id) ON DELETE RESTRICT`
  - `uq_teacher_section_active`: `UNIQUE (school_id, section_id, teacher_id) WHERE is_active = true`
  - `ix_teacher_assignments_teacher_active`: `(school_id, teacher_id, is_active)`

#### 1.6 `attendance_sessions`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Daily section session ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `academic_year_id` | `UUID` | `NOT NULL` | Academic year |
| `section_id` | `UUID` | `NOT NULL` | Section |
| `attendance_date` | `DATE` | `NOT NULL` | Calendar date in `schools.timezone` |
| `status` | `attendance_session_status` | `NOT NULL`, default `'OPEN'` | `OPEN`, `SUBMITTED`, or `LOCKED` |
| `version` | `INTEGER` | `NOT NULL`, default `1` | Optimistic concurrency token incremented on every session/record write |
| `opened_by_id` | `UUID` | `NOT NULL` | First `TEACHER` or `SCHOOL_ADMIN` to open session |
| `submitted_by_id` | `UUID` | `NULL` | User who completed roster submission |
| `submitted_at` | `TIMESTAMPTZ` | `NULL` | Submission timestamp |
| `locked_by_id` | `UUID` | `NULL` | `SCHOOL_ADMIN` who locked session |
| `locked_at` | `TIMESTAMPTZ` | `NULL` | Lock timestamp |
| `last_client_request_id` | `UUID` | `NULL` | Last idempotent bulk-save request UUID |
| `last_request_actor_id` | `UUID` | `NULL` | Caller who sent `last_client_request_id` |
| `last_request_hash` | `CHAR(64)` | `NULL` | SHA-256 of canonical bulk payload for safe retry validation |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- **Composite FKs & Indexes:**
  - `FOREIGN KEY (school_id, academic_year_id) REFERENCES academic_years (school_id, id) ON DELETE RESTRICT`
  - `FOREIGN KEY (school_id, section_id) REFERENCES sections (school_id, id) ON DELETE RESTRICT`
  - `FOREIGN KEY (school_id, opened_by_id) REFERENCES users (school_id, id) ON DELETE RESTRICT`
  - `uq_attendance_sessions_school_id`: `UNIQUE (school_id, id)`
  - `uq_attendance_session_section_date`: `UNIQUE (school_id, section_id, attendance_date)`
  - `ix_attendance_sessions_school_date`: `(school_id, attendance_date DESC, status)`

#### 1.7 `attendance_records`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Record ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `session_id` | `UUID` | `NOT NULL` | Parent `attendance_sessions.id` |
| `section_id` | `UUID` | `NOT NULL` | Denormalized section FK for query/index speed |
| `student_id` | `UUID` | `NOT NULL` | Subject `STUDENT` |
| `attendance_date` | `DATE` | `NOT NULL` | Calendar date matching session |
| `status` | `attendance_status` | `NOT NULL` | `PRESENT`, `ABSENT`, `LATE`, `HALF_DAY`, `EXCUSED` |
| `capture_mode` | `attendance_capture_mode` | `NOT NULL` | `ROSTER` or `CARD_SCAN` |
| `consent_state` | `attendance_consent_state` | `NOT NULL` | `GRANTED` or `CONSENT_PENDING` |
| `remarks` | `VARCHAR(255)` | `NULL` | Optional marker remark |
| `marked_by_id` | `UUID` | `NOT NULL` | Initial marker |
| `marked_at` | `TIMESTAMPTZ` | `NOT NULL` | Initial mark timestamp |
| `corrected_by_id` | `UUID` | `NULL` | Latest corrector |
| `corrected_at` | `TIMESTAMPTZ` | `NULL` | Latest correction timestamp |
| `correction_reason` | `TEXT` | `NULL` | Mandatory correction reason |
| `version` | `INTEGER` | `NOT NULL`, default `1` | Optimistic version counter per record |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- **Composite FKs & Indexes:**
  - `FOREIGN KEY (school_id, session_id) REFERENCES attendance_sessions (school_id, id) ON DELETE RESTRICT`
  - `FOREIGN KEY (school_id, section_id) REFERENCES sections (school_id, id) ON DELETE RESTRICT`
  - `FOREIGN KEY (school_id, student_id) REFERENCES users (school_id, id) ON DELETE RESTRICT`
  - `FOREIGN KEY (school_id, marked_by_id) REFERENCES users (school_id, id) ON DELETE RESTRICT`
  - `uq_attendance_record_session_student`: `UNIQUE (school_id, session_id, student_id)`
  - `ix_attendance_records_student_date`: `(school_id, student_id, attendance_date DESC)`
  - `ix_attendance_records_school_date_status`: `(school_id, attendance_date, status, consent_state)`

---

## 2. API Design

### 2.1 School Timezone, Academic Structure, Enrolments, and Assignments
- **`SCHOOL_ADMIN` (`require_school_roles(UserRole.SCHOOL_ADMIN)`):**
  - `GET /api/v1/school/settings/timezone` & `PATCH /api/v1/school/settings/timezone` (`timezone`: validated IANA string via `ZoneInfo`, written to `AuditLog`)
  - `POST /api/v1/school/academic-years` & `GET /api/v1/school/academic-years` & `POST /api/v1/school/academic-years/{year_id}/set-current`
  - `POST /api/v1/school/classes` & `GET /api/v1/school/classes` & `PATCH /api/v1/school/classes/{class_id}`
  - `POST /api/v1/school/sections` & `GET /api/v1/school/sections` & `PATCH /api/v1/school/sections/{section_id}`
  - `POST /api/v1/school/sections/{section_id}/enrolments` & `GET /api/v1/school/sections/{section_id}/enrolments`
  - `POST /api/v1/school/enrolments/{enrolment_id}/transfer` (atomic close + create new enrolment in one TX)
  - `POST /api/v1/school/enrolments/{enrolment_id}/withdraw`
  - `POST /api/v1/school/sections/{section_id}/teachers` & `GET /api/v1/school/sections/{section_id}/teachers`
  - `POST /api/v1/school/sections/{section_id}/teachers/{teacher_id}/unassign`
- **`TEACHER` (`require_school_roles(UserRole.TEACHER)`):**
  - `GET /api/v1/teacher/sections` (returns strictly sections with `is_active = TRUE` assignment for caller)
  - `GET /api/v1/teacher/sections/{section_id}/roster`:
    - If `section_id` does not belong to `caller.school_id` -> `404 SECTION_NOT_FOUND`.
    - If `section_id` belongs to `caller.school_id` without active assignment for `caller.id` -> **`403 FORBIDDEN`** (`TEACHER_NOT_ASSIGNED_TO_SECTION`).
    - Returns academic/attendance fields only (`student_id`, `full_name`, `admission_number`, `student_card_code`, `roll_number`, `consent_state`, `attendance_card_granted`); omits `email` and `phone`.

### 2.2 Daily Attendance Rules, Atomic Retry-Safe Marking, Card Scan, and Corrections

#### Shared Date & Authorization Checks
1. **Authorization:**
   - `/teacher/*` routes: verify `section.school_id == caller.school_id` (`404` otherwise), then verify active `TeacherSectionAssignment` (`403 TEACHER_NOT_ASSIGNED_TO_SECTION` otherwise).
   - `/school/*` routes: verify `section.school_id == caller.school_id` (`404` otherwise) and `UserRole.SCHOOL_ADMIN`.
   - `CARD_SCAN` endpoints accept strictly authorized section `TEACHER` or `SCHOOL_ADMIN` (`403 FORBIDDEN` for `STUDENT`, `PARENT`, `SUPER_ADMIN`, or unassigned teachers).
2. **School-Local Date & Teacher Edit Cutoff Check:**
   - Compute `school_local_today = datetime.now(ZoneInfo(school.timezone)).date()`.
   - Reject `attendance_date > school_local_today` with `400 FUTURE_ATTENDANCE_FORBIDDEN` for **all** roles (`TEACHER` and `SCHOOL_ADMIN`).
   - For `TEACHER` writes/corrections:
     - If `session.status == LOCKED` -> `403 ATTENDANCE_LOCKED`.
     - If `school_local_today > attendance_date + timedelta(days=1)` -> **`403 CORRECTION_WINDOW_CLOSED`** (meaning a teacher may mark or correct from `attendance_date` through `23:59:59` of the next local day; on `attendance_date + 2` onward only `SCHOOL_ADMIN` may edit with a reason).

#### Manual Whole-Class Roster Save (`POST /.../sections/{section_id}/attendance/roster`)
- **Payload:** `{ attendance_date, submit: bool = True, expected_session_version?: int, client_request_id?: UUID, entries: [{ student_id, status, remarks? }] }`
- **Execution in One Atomic Transaction:**
  1. Validate no duplicate `student_id`s in `entries` (`422`), valid school date (`400`), and every `student_id` has `ACTIVE` enrolment in `section_id`.
  2. Lock in global hierarchy order (`schools -> sections -> attendance_sessions`). If no `attendance_sessions` row exists for `(school_id, section_id, attendance_date)`, insert it (`version = 1`) via `ON CONFLICT DO NOTHING` and lock it `FOR UPDATE`.
  3. **Idempotent Retry / Double-Tap Handling (`client_request_id` or identical payload):**
     - Compute `payload_hash = sha256(canonical_entries_and_submit_flag)`.
     - If `client_request_id` matches `session.last_client_request_id`:
       - If `session.last_request_actor_id == caller.id` and `session.last_request_hash == payload_hash`: return **`200 OK`** immediately with current session snapshot (zero duplicate DB writes, zero extra `AuditLog` entries, safe even when `session.version` already incremented on the first request!).
       - If `payload_hash` or actor differs: reject **`409 IDEMPOTENCY_CONFLICT`**.
  4. **Anti-Overwrite Between Concurrent Users:**
     - If `expected_session_version is not None` and `session.version != expected_session_version` -> reject **`409 ATTENDANCE_SESSION_CONFLICT`** (`"Attendance session was updated by another user; refresh and retry"`).
     - Lock existing `attendance_records` for `session.id` (`SELECT ... FOR UPDATE`).
     - For each submitted student entry:
       - If no record exists: evaluate `has_valid_consent(DATA_PROCESSING)` -> `GRANTED` vs `CONSENT_PENDING`, insert `attendance_records` (`version = 1`), stage `ATTENDANCE_MARKED` in `AuditLog`.
       - If a record **already exists**:
         - If same actor (`marked_by_id == caller.id` and `corrected_by_id IS NULL`) submitted identical `(status, remarks)` as a fallback retry without `client_request_id` -> leave unchanged (idempotent).
         - Otherwise (either modified `(status, remarks)` OR written by a different user) -> reject the entire transaction with **`409 ATTENDANCE_ALREADY_MARKED`** (`"Student already has recorded attendance; refresh and use correction endpoint with reason"`), rolling back cleanly so two users never silently overwrite each other.
  5. Update `session.last_client_request_id`, `last_request_actor_id`, `last_request_hash`, bump `session.version += 1` (when changes occurred), set `status = SUBMITTED` if `submit=True`, and `db.commit()`.

#### Card-Scan Marking (`POST /.../sections/{section_id}/attendance/card-scan`)
- **Payload:** `{ student_card_code, attendance_date?, status: "PRESENT" | "LATE" = "PRESENT" }`
- **Behavior:**
  1. Verify caller role (`assigned TEACHER` or `SCHOOL_ADMIN`), school date (`<= school_local_today`), and teacher edit cutoff / lock state.
  2. Resolve student by normalized uppercase `student_card_code` inside `caller.school_id` (`404 STUDENT_NOT_FOUND` otherwise) and verify `student.is_active == True` (`403 ACCOUNT_INACTIVE`) and `ACTIVE` enrolment in `section_id` (`400 STUDENT_NOT_ENROLLED_IN_SECTION`). **Do not require `student.activated_at IS NOT NULL`.**
  3. Enforce **both** `DATA_PROCESSING` AND `ATTENDANCE_CARD` consents across active `ParentStudent` links:
     - If either is missing or `REVOKED`: write `CARD_SCAN_BLOCKED_CONSENT` in `AuditLog`, commit that audit entry, and raise **`403 CONSENT_REQUIRED`**. Never insert `attendance_records`.
  4. Lock/upsert `attendance_sessions` (`FOR UPDATE`), verify no conflicting existing mark for `(session_id, student.id)` (same `(status, capture_mode=CARD_SCAN)` returns idempotent `200`; conflicting status returns `409 ATTENDANCE_ALREADY_MARKED`), insert `attendance_records` (`capture_mode = CARD_SCAN`, `consent_state = GRANTED`), bump `session.version += 1`, stage `ATTENDANCE_MARKED` in `AuditLog`, and commit.

#### Audited Correction (`PATCH /.../attendance/records/{record_id}`)
- **Payload:** `{ status, remarks?, correction_reason (min_length=3, max_length=500), expected_version?: int }`
- **Behavior:**
  1. Lock `schools -> attendance_sessions -> attendance_records` (`SELECT ... FOR UPDATE`). Verify `record.school_id == caller.school_id` (`404` otherwise).
  2. Check role & cutoff: `TEACHER` must hold active assignment on `record.section_id` (`403`), `session.status != LOCKED` (`403 ATTENDANCE_LOCKED`), and `school_local_today <= record.attendance_date + timedelta(days=1)` (`403 CORRECTION_WINDOW_CLOSED`). `SCHOOL_ADMIN` may correct any school record for `attendance_date <= school_local_today`, with mandatory `correction_reason`.
  3. If `expected_version is not None` and `record.version != expected_version` -> raise **`409 ATTENDANCE_VERSION_CONFLICT`**.
  4. Re-evaluate `consent_state` (`GRANTED` vs `CONSENT_PENDING`), update `status`, `remarks`, `corrected_by_id = caller.id`, `corrected_at = now()`, `correction_reason`, `record.version += 1`, `session.version += 1`, and append `ATTENDANCE_CORRECTED` (or `ATTENDANCE_ADMIN_OVERRIDE` when admin edits post-lock/post-cutoff) with full `before_state` & `after_state` into `AuditLog` inside the same TX.

#### Read & Report Endpoints (Explicit `NOT_MARKED` Representation)
- `GET /api/v1/teacher/sections/{section_id}/attendance?attendance_date=YYYY-MM-DD`
- `GET /api/v1/school/sections/{section_id}/attendance?attendance_date=YYYY-MM-DD`
  - Combines active enrolled students in `section_id` (plus any withdrawn/transferred students who actually have a historical record on `attendance_date`) with `attendance_records` for that date (`LEFT JOIN`).
  - Students without an `attendance_records` row have **`marking_status = "NOT_MARKED"`** and **`status = null`**, never `"ABSENT"`.
  - Returns `session_version`, `session_status`, `teacher_edit_deadline_at`, and summary counts (`total_students`, `marked_count`, `not_marked_count`, `present_count`, `absent_count`, `late_count`, `half_day_count`, `excused_count`, `consent_pending_count`).
- `POST /api/v1/school/attendance/sessions/{session_id}/lock` & `/unlock`
- `GET /api/v1/school/attendance/reports/daily?attendance_date=YYYY-MM-DD`

### 2.3 Parent and Student Attendance Views
- **`GET /api/v1/parent/children/{student_id}/attendance?from_date=...&to_date=...`:**
  - Restricted to `UserRole.PARENT` in `school_id`; checks `ParentStudent.status == ACTIVE` (`404 CHILD_NOT_FOUND` otherwise).
  - **Accessible even while `DATA_PROCESSING` consent is `REVOKED`**, returning current `ConsentSummaryResponse`, summary counts (`marked_days`, `present`, `absent`, `late`, `half_day`, `excused`, `consent_pending_days`), and recorded attendance rows (`marking_status = "MARKED"` with `date`, `section_name`, `status`, `capture_mode`, `consent_state`, `corrected_at`, `correction_reason`), never showing internal staff UUIDs or inferring `ABSENT` on unrecorded dates. *(Flagged for legal review.)*
- **`GET /api/v1/student/attendance?from_date=...&to_date=...`:**
  - Requires `UserRole.STUDENT`, `activated_at IS NOT NULL`, and valid `DATA_PROCESSING` consent (enforced globally by `get_current_user` -> `403 CONSENT_REQUIRED` if revoked). Returns strictly `student_id == current_user.id` records.

---

## 3. Concurrency, Locking Order, and Security Impact

- **Deterministic Lock Hierarchy:** `schools -> academic_years -> classes -> sections -> users -> attendance_sessions -> attendance_records`. Acquiring `SELECT ... FOR UPDATE` in this fixed order prevents deadlocks across concurrent marking, corrections, transfers, and consent changes.
- **Zero-Default Absence Integrity:** No job or query defaults unmarked students to `ABSENT`; `NOT_MARKED` is explicit in API schemas and reports.
- **Tenant & Privacy Enforcement:** Composite foreign keys block cross-school rows in PostgreSQL; teacher endpoints enforce section assignment (`403` own school / `404` cross-school) and never expose student email or phone; `SUPER_ADMIN` gets `403` across all Phase 3 endpoints.

---

## 4. Small PR Build Split (With Security Tests in Every PR)

1. **PR 3A (`feature/attendance-db-schema`):**
   - **Code:** Validated `schools.timezone` (`DEFAULT 'Asia/Kolkata'`), new Phase 3 enums and ORM models (`AcademicYear`, `SchoolClass`, `Section`, `StudentEnrolment`, `TeacherSectionAssignment`, `AttendanceSession`, `AttendanceRecord`), Alembic migration `0002_attendance_schema` with composite FKs, partial unique indexes, indexes, and `schoolsync_app` grants.
   - **Tests:** Cross-school composite FK rejections in PostgreSQL, single current `AcademicYear` index, single active enrolment per `(school, year, student)`, unique active `roll_number` per section, upgrade -> downgrade -> upgrade migration verification as `schoolsync_migrator`, plus runtime checks as `schoolsync_app`.
2. **PR 3B (`feature/academic-setup-apis`):**
   - **Code:** `SCHOOL_ADMIN` timezone update (`PATCH`), academic years, classes, sections, enrolments (single/transfer/withdraw without consent prerequisite), teacher assignments, and teacher `/teacher/sections` + `/teacher/sections/{section_id}/roster` endpoints with `AuditLog`.
   - **Tests:** Invalid IANA timezone `422`; teacher `403` on own-school unassigned section vs `404` cross-school; confirming student email/phone omitted from teacher rosters; rejecting non-student enrolments and non-teacher assignments; atomic transfer rollback/commit verification.
3. **PR 3C (`feature/attendance-marking-audit`):**
   - **Code:** `ROSTER` whole-class atomic save with idempotency (`client_request_id` + identical-payload retry) and anti-overwrite (`expected_session_version` + `409`), `NOT_MARKED` explicit read state, staff-only `CARD_SCAN` (works with `activated_at IS NULL` when both `DATA_PROCESSING` + `ATTENDANCE_CARD` hold, blocked `403` otherwise + `CARD_SCAN_BLOCKED_CONSENT` audit), `PATCH` audited corrections with mandatory `correction_reason`, next-day `23:59:59` `schools.timezone` teacher cutoff, admin lock/unlock, and daily report.
   - **Tests:** `NOT_MARKED` never returned as `ABSENT`; double-tap / retry `200` with zero duplicate rows/audit entries; concurrent two-user race on same section returning `409` without silent overwrite (threads); `CARD_SCAN` on unactivated dual-consented student passes (`200`), fails `403` when `ATTENDANCE_CARD` or `DATA_PROCESSING` is missing/revoked, and fails `403` for `STUDENT`/`PARENT`/`SUPER_ADMIN`/unassigned teacher; `TEACHER` edit succeeds at `23:59:59` on `attendance_date + 1 day` in `schools.timezone` and fails `403` immediately after cutoff while `SCHOOL_ADMIN` succeeds with reason + `AuditLog`.
4. **PR 3D (`feature/attendance-parent-student-views`):**
   - **Code:** `GET /api/v1/parent/children/{student_id}/attendance` (accessible when linked even with revoked consent), `GET /api/v1/student/attendance`, end-to-end `scripts/smoke_test.py` extension, and `CHANGELOG.md`.
   - **Tests:** Cross-child and revoked-link parent `404` IDOR tests; linked parent viewing `CONSENT_PENDING` attendance while `DATA_PROCESSING` is revoked; student self view blocked (`403 CONSENT_REQUIRED`) when consent is revoked; `SUPER_ADMIN` `403` checks.
