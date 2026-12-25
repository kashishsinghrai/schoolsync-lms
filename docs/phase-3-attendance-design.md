# Phase 3 Technical Design: Attendance and Academic Structure

This document translates [phase-3-attendance-requirements.md](./phase-3-attendance-requirements.md) into PostgreSQL schemas, composite foreign keys, Alembic migration specifications, API contracts, concurrency and idempotency rules, security controls, and a small-PR build sequence. No application code or migrations are created until approved.

---

## 1. Database Design (PostgreSQL + SQLAlchemy 2 + Alembic Migration `0002`)

### Global Schema Rules (Consistent With Phase 2)
- Primary keys remain `UUID` (`gen_random_uuid()`), timestamps use UTC `TIMESTAMPTZ`, and calendar attendance / enrolment bounds use `DATE` evaluated against `schools.timezone`.
- Every academic and attendance table includes `school_id NOT NULL` and composite unique keys so child and join tables enforce multi-column foreign keys (`ON DELETE RESTRICT`) inside PostgreSQL itself.
- Migration `0002` enables the trusted `btree_gist` PostgreSQL extension idempotently (`CREATE EXTENSION IF NOT EXISTS btree_gist;`) as `schoolsync_migrator` (table/schema owner with DB `CREATE` privileges — verified working on local Docker and CI `postgres:16-alpine` without superuser) so `student_enrolments` enforces a database-level `EXCLUDE USING gist` constraint preventing overlapping enrolment dates per `(school_id, academic_year_id, student_id)`.
- Alembic runs under `schoolsync_migrator`; runtime `schoolsync_app` receives `SELECT, INSERT, UPDATE, DELETE` only on operational tables while `audit_logs` and `parent_consents` remain `SELECT, INSERT`-only with immutability triggers.

### Schema Addition on `schools`
- Add `timezone VARCHAR(64) NOT NULL DEFAULT 'Asia/Kolkata'` on `schools`.
- Validated against IANA timezone identifiers (`zoneinfo.available_timezones()` and `ZoneInfo(tz)`), returning `422` on invalid zones.

### New PostgreSQL Enums
1. `enrolment_status`: `'ACTIVE'`, `'TRANSFERRED'`, `'WITHDRAWN'`
2. `teacher_assignment_role`: `'CLASS_TEACHER'`, `'CO_TEACHER'`
3. `attendance_session_status`: `'OPEN'`, `'SUBMITTED'`, `'LOCKED'`
4. `attendance_status`: `'PRESENT'`, `'ABSENT'`, `'LATE'`, `'HALF_DAY'`, `'EXCUSED'` *(stored only on marked rows; unrecorded enrolled students have no row and read as `"NOT_MARKED"`)*
5. `attendance_capture_mode`: `'ROSTER'`, `'CARD_SCAN'`
6. `attendance_consent_state`: `'GRANTED'`, `'CONSENT_PENDING'`

### Table Specifications

#### 1.1 `academic_years`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Academic year ID |
| `school_id` | `UUID` | `FK -> schools.id`, `NOT NULL` | Tenant scope |
| `name` | `VARCHAR(32)` | `NOT NULL` (e.g. `2026-2027`) | Year label |
| `start_date` | `DATE` | `NOT NULL` | Year inclusive start date |
| `end_date` | `DATE` | `NOT NULL` | Year inclusive end date |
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
| `grade_level` | `SMALLINT` | `NOT NULL` (`1..12`) | Canonical K-12 grade |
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
- **Composite FKs & Unique Keys:**
  - `fk_sections_school_year`: `FOREIGN KEY (school_id, academic_year_id) REFERENCES academic_years (school_id, id) ON DELETE RESTRICT`
  - `fk_sections_school_class`: `FOREIGN KEY (school_id, class_id) REFERENCES classes (school_id, id) ON DELETE RESTRICT`
  - `uq_sections_school_id`: `UNIQUE (school_id, id)` *(for teacher assignments)*
  - **`uq_sections_school_year_id`**: `UNIQUE (school_id, academic_year_id, id)` *(composite target ensuring enrolments and sessions use the section's exact `academic_year_id`)*
  - `uq_sections_unique_name`: `UNIQUE (school_id, academic_year_id, class_id, name)`
  - `ck_sections_capacity`: `CHECK (capacity IS NULL OR capacity > 0)`

#### 1.4 `student_enrolments`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Enrolment ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `academic_year_id` | `UUID` | `NOT NULL` | Must match `sections.academic_year_id` via composite FK |
| `section_id` | `UUID` | `NOT NULL` | Enrolled section |
| `student_id` | `UUID` | `NOT NULL` | Student user ID (`role = STUDENT`) |
| `roll_number` | `INTEGER` | `NULL` | Section roll number (`> 0`) |
| `status` | `enrolment_status` | `NOT NULL`, default `'ACTIVE'` | `ACTIVE`, `TRANSFERRED`, or `WITHDRAWN` |
| `start_date` | `DATE` | `NOT NULL` | Inclusive first enrolment date in this section |
| `end_date` | `DATE` | `NULL` | Inclusive last enrolment date (`NULL` while `ACTIVE`; set on transfer/withdraw) |
| `enrolled_by_id` | `UUID` | `NOT NULL` | Acting `SCHOOL_ADMIN` |
| `enrolled_at` | `TIMESTAMPTZ` | `NOT NULL`, `now()` | Record creation timestamp |
| `ended_at` | `TIMESTAMPTZ` | `NULL` | Close timestamp on transfer/withdraw |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- **Composite FKs, Check Constraints & Indexes:**
  - **`fk_enrolments_school_year_section`**: `FOREIGN KEY (school_id, academic_year_id, section_id) REFERENCES sections (school_id, academic_year_id, id) ON DELETE RESTRICT` *(PostgreSQL guarantees `academic_year_id` matches the section)*
  - `fk_enrolments_school_student`: `FOREIGN KEY (school_id, student_id) REFERENCES users (school_id, id) ON DELETE RESTRICT`
  - `fk_enrolments_school_actor`: `FOREIGN KEY (school_id, enrolled_by_id) REFERENCES users (school_id, id) ON DELETE RESTRICT`
  - `ck_student_enrolments_dates`: `CHECK ((status = 'ACTIVE' AND end_date IS NULL) OR (status <> 'ACTIVE' AND end_date IS NOT NULL AND end_date >= start_date))`
  - `ck_student_enrolments_roll_positive`: `CHECK (roll_number IS NULL OR roll_number > 0)`
  - `uq_student_enrolments_one_active_per_year`: `UNIQUE (school_id, academic_year_id, student_id) WHERE status = 'ACTIVE'`
  - `uq_student_enrolments_active_roll`: `UNIQUE (school_id, section_id, roll_number) WHERE status = 'ACTIVE' AND roll_number IS NOT NULL`
  - **`ex_student_enrolments_no_overlap`**: `EXCLUDE USING gist (school_id WITH =, academic_year_id WITH =, student_id WITH =, daterange(start_date, end_date, '[]') WITH &&)` *(uses PostgreSQL inclusive bounds `[]` where `end_date IS NULL` natively represents an unbounded ongoing interval `[start_date, )`; consecutive non-overlapping next-day ranges `[start, d)` and `[d + 1, ...]` succeed while any shared day is rejected by PostgreSQL)*
  - `ix_student_enrolments_section_dates`: `(school_id, section_id, start_date, end_date)` *(fast date-effective roster lookup)*
  - `ix_student_enrolments_student_year`: `(school_id, academic_year_id, student_id, start_date)`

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
| `academic_year_id` | `UUID` | `NOT NULL` | Must match `sections.academic_year_id` via composite FK |
| `section_id` | `UUID` | `NOT NULL` | Section |
| `attendance_date` | `DATE` | `NOT NULL` | Calendar date in `schools.timezone` (inside academic year) |
| `status` | `attendance_session_status` | `NOT NULL`, default `'OPEN'` | `OPEN`, `SUBMITTED`, or `LOCKED` |
| `version` | `INTEGER` | `NOT NULL`, default `1` | Incremented on every session/record write |
| `opened_by_id` | `UUID` | `NOT NULL` | First `TEACHER` or `SCHOOL_ADMIN` to open session |
| `submitted_by_id` | `UUID` | `NULL` | User who completed full-roster submission |
| `submitted_at` | `TIMESTAMPTZ` | `NULL` | Submission timestamp |
| `locked_by_id` | `UUID` | `NULL` | `SCHOOL_ADMIN` who locked session |
| `locked_at` | `TIMESTAMPTZ` | `NULL` | Lock timestamp |
| `last_client_request_id` | `UUID` | `NULL` | Last idempotent bulk-save request UUID |
| `last_request_actor_id` | `UUID` | `NULL` | Caller who sent `last_client_request_id` |
| `last_request_hash` | `CHAR(64)` | `NULL` | SHA-256 of canonical bulk payload for safe retry replay |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- **Composite FKs & Unique Keys:**
  - **`fk_sessions_school_year_section`**: `FOREIGN KEY (school_id, academic_year_id, section_id) REFERENCES sections (school_id, academic_year_id, id) ON DELETE RESTRICT` *(PostgreSQL guarantees `academic_year_id` matches the section)*
  - `fk_sessions_school_opener`: `FOREIGN KEY (school_id, opened_by_id) REFERENCES users (school_id, id) ON DELETE RESTRICT`
  - `uq_attendance_session_section_date`: `UNIQUE (school_id, section_id, attendance_date)`
  - **`uq_attendance_sessions_identity_match`**: `UNIQUE (school_id, id, section_id, attendance_date)` *(composite target forcing child `attendance_records` to match `section_id` and `attendance_date`)*
  - `ix_attendance_sessions_school_date`: `(school_id, attendance_date DESC, status)`

#### 1.7 `attendance_records`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Record ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `session_id` | `UUID` | `NOT NULL` | Parent `attendance_sessions.id` |
| `section_id` | `UUID` | `NOT NULL` | Must match session `section_id` via composite FK |
| `student_id` | `UUID` | `NOT NULL` | Subject `STUDENT` |
| `attendance_date` | `DATE` | `NOT NULL` | Must match session `attendance_date` via composite FK |
| `status` | `attendance_status` | `NOT NULL` | `PRESENT`, `ABSENT`, `LATE`, `HALF_DAY`, `EXCUSED` |
| `capture_mode` | `attendance_capture_mode` | `NOT NULL` | `ROSTER` or `CARD_SCAN` |
| `consent_state` | `attendance_consent_state` | `NOT NULL` | `GRANTED` or `CONSENT_PENDING` |
| `remarks` | `VARCHAR(255)` | `NULL` | Optional marker note |
| `late_mark_reason` | `TEXT` | `NULL` | Mandatory reason when `SCHOOL_ADMIN` creates first-time mark past teacher cutoff |
| `marked_by_id` | `UUID` | `NOT NULL` | Initial marker |
| `marked_at` | `TIMESTAMPTZ` | `NOT NULL` | Initial mark timestamp |
| `corrected_by_id` | `UUID` | `NULL` | Latest editor |
| `corrected_at` | `TIMESTAMPTZ` | `NULL` | Latest correction timestamp |
| `correction_reason` | `TEXT` | `NULL` | Mandatory correction reason |
| `version` | `INTEGER` | `NOT NULL`, default `1` | Optimistic version counter per record |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- **Composite FKs, Unique Constraints & Query Indexes:**
  - **`fk_attendance_records_session_match`**: `FOREIGN KEY (school_id, session_id, section_id, attendance_date) REFERENCES attendance_sessions (school_id, id, section_id, attendance_date) ON DELETE RESTRICT` *(enforces matching `school_id`, `section_id`, and `attendance_date` in PostgreSQL)*
  - `fk_attendance_records_student`: `FOREIGN KEY (school_id, student_id) REFERENCES users (school_id, id) ON DELETE RESTRICT`
  - `fk_attendance_records_marker`: `FOREIGN KEY (school_id, marked_by_id) REFERENCES users (school_id, id) ON DELETE RESTRICT`
  - **`uq_attendance_record_student_date`**: `UNIQUE (school_id, student_id, attendance_date)` *(one record per student per calendar day across the school, preventing duplicates on section transfer)*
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
  - `POST /api/v1/school/sections/{section_id}/enrolments`:
    - Payload includes `student_id`, `start_date` (defaults to school local today, required inside `[academic_year.start_date, academic_year.end_date]`), optional `roll_number`.
    - Derives `academic_year_id = section.academic_year_id` directly so enrolment matches section year.
    - Locks `student (users)` and verifies no other `ACTIVE` enrolment or overlapping `[start_date, end_date]` window exists for that student in that academic year.
  - `GET /api/v1/school/sections/{section_id}/enrolments?effective_date=YYYY-MM-DD`:
    - When `effective_date` is omitted, lists active/history rows; when `effective_date` is provided, filters to enrolments covering `effective_date` (`start_date <= effective_date AND (end_date IS NULL OR end_date >= effective_date)`).
  - `POST /api/v1/school/enrolments/{enrolment_id}/transfer`:
    - Payload: `{ target_section_id, effective_date?, roll_number? }` (target section must belong to the **same** `academic_year_id` and `school_id`; `effective_date` defaults to school local today and must lie within `[academic_year.start_date, academic_year.end_date]`).
    - Precondition protecting historical attendance: lock the student (`users`) and enrolment (`SELECT ... FOR UPDATE`), compute `max_attendance_date = MAX(attendance_date)` from `attendance_records` where `school_id = school.id AND student_id = student.id AND section_id = old_enrolment.section_id AND attendance_date >= old_enrolment.start_date`. Because closing the old enrolment sets `old_enrolment.end_date = effective_date - 1 day`, **reject with `409 ENROLMENT_ATTENDANCE_CONFLICT`** if `max_attendance_date IS NOT NULL AND max_attendance_date >= effective_date` (or `400` if `effective_date <= old_enrolment.start_date`), returning **`earliest_allowed_date = max(old_enrolment.start_date, max_attendance_date) + 1 day`** in both the error message and `error.details`.
    - Atomic flush order for `ex_student_enrolments_no_overlap`: update `old_enrolment` (`status = TRANSFERRED`, `end_date = effective_date - 1 day`, `ended_at = now()`), `db.flush()` so PostgreSQL updates the GiST index immediately, then insert `new_enrolment` (`status = ACTIVE`, `start_date = effective_date`) and `AuditLog` in one transaction.
  - `POST /api/v1/school/enrolments/{enrolment_id}/withdraw`:
    - Sets `status = WITHDRAWN`, `end_date = effective_date - 1 day` inside `[old_enrolment.start_date, academic_year.end_date]`, applying the **exact same `max_attendance_date >= effective_date` check** (`409 ENROLMENT_ATTENDANCE_CONFLICT` returning `earliest_allowed_date`) so existing attendance records never fall outside `[start_date, end_date]`.
  - `POST /api/v1/school/sections/{section_id}/teachers` & `GET /api/v1/school/sections/{section_id}/teachers`
  - `POST /api/v1/school/sections/{section_id}/teachers/{teacher_id}/unassign`
- **`TEACHER` (`require_school_roles(UserRole.TEACHER)`):**
  - `GET /api/v1/teacher/sections`
  - `GET /api/v1/teacher/sections/{section_id}/roster?attendance_date=YYYY-MM-DD`:
    - Cross-school / missing `section_id` -> `404 SECTION_NOT_FOUND`.
    - Same school without active assignment -> **`403 FORBIDDEN`** (`TEACHER_NOT_ASSIGNED_TO_SECTION`).
    - Uses `effective_date = attendance_date or school_local_today` to return students enrolled on that date (`start_date <= effective_date AND (end_date IS NULL OR end_date >= effective_date)`), exposing academic fields only and omitting `email` and `phone`.

### 2.2 Daily Attendance Rules, Atomic Saves, Card Scan, and Audited Corrections

#### Shared Date, Cutoff, and Authorization Checks
1. **Authorization:**
   - `/teacher/*`: `section.school_id == caller.school_id` (`404` otherwise), then active `TeacherSectionAssignment` (`403 TEACHER_NOT_ASSIGNED_TO_SECTION` otherwise).
   - `/school/*`: `section.school_id == caller.school_id` (`404` otherwise) and `UserRole.SCHOOL_ADMIN`.
   - `CARD_SCAN` allowed strictly for assigned section `TEACHER` or `SCHOOL_ADMIN` (`403` for `STUDENT`, `PARENT`, `SUPER_ADMIN`, or unassigned teachers).
2. **Academic Year Bounds, Future Date Block, & Teacher Cutoff:**
   - Compute `school_local_today = datetime.now(ZoneInfo(school.timezone)).date()`.
   - Verify `academic_year.start_date <= attendance_date <= academic_year.end_date` (`400 DATE_OUTSIDE_ACADEMIC_YEAR`).
   - Verify `attendance_date <= school_local_today` (`400 FUTURE_ATTENDANCE_FORBIDDEN`).
   - **Monotonic Teacher Edit Cutoff Rule (Migration `0003`):**
     - Each session's teacher edit window ends at `(attendance_date + 2 days) @ 00:00:00` in the active school timezone (23:59:59 of the day after `attendance_date`), frozen onto `attendance_sessions.teacher_edit_deadline_at` (`TIMESTAMPTZ`).
     - When `schools.timezone` changes (`old_tz` -> `new_tz`), `schools.teacher_cutoff_floor_date` monotonically latches `max(existing_floor, old_local_today - 2 days)` so already-closed dates cannot reopen even if no session existed yet, and all existing sessions in that school clamp `teacher_edit_deadline_at = LEAST(teacher_edit_deadline_at, new_deadline_utc)` so switching westward never reopens or extends existing edit windows.
     - `past_teacher_cutoff` evaluates `True` whenever `now_utc >= current_tz_deadline(attendance_date)`, `attendance_date <= school.teacher_cutoff_floor_date`, OR `now_utc >= session.teacher_edit_deadline_at`.
   - If caller is `TEACHER`:
     - Reject `session.status == LOCKED` (`403 ATTENDANCE_LOCKED`).
     - Reject `past_teacher_cutoff` (`403 CORRECTION_WINDOW_CLOSED`).
   - If caller is `SCHOOL_ADMIN` and (`past_teacher_cutoff` or `session.status == LOCKED`):
     - Require non-blank `reason` (`3..500` chars) on **every write — including first-time marking (`ROSTER` or `CARD_SCAN`) as well as `PATCH` edits** (`422` / `400 LATE_REASON_REQUIRED` if missing or blank).

#### Manual Whole-Class Roster Save (`POST /.../sections/{section_id}/attendance/roster`)
- **Payload:** `{ attendance_date, submit: bool = True, client_request_id?: UUID, reason?: str, entries: [{ student_id, status, remarks? }] }`
- **Execution in One Atomic Transaction:**
  1. Reject duplicate `student_id`s in `entries` (`422`). Validate academic-year date bounds, non-future date, cutoff/admin-reason requirement, and confirm every submitted `student_id` has an enrolment in `section_id` covering `attendance_date` (`start_date <= attendance_date AND (end_date IS NULL OR end_date >= attendance_date)` -> `400 STUDENT_NOT_ENROLLED_ON_DATE` otherwise).
  2. Lock hierarchy `schools -> sections -> academic_years -> attendance_sessions`. Upsert `attendance_sessions` for `(school.id, section.id, attendance_date)` using `section.academic_year_id` (`INSERT ... ON CONFLICT DO NOTHING`) and lock `FOR UPDATE`.
  3. **Idempotent Retry (`client_request_id`):**
     - If `client_request_id` is sent and matches `session.last_client_request_id`:
       - If `session.last_request_actor_id == caller.id` and `session.last_request_hash == payload_hash`: return **`200 OK`** immediately with current session state (zero duplicate inserts or audit logs).
       - Else reject **`409 IDEMPOTENCY_CONFLICT`**.
  4. **Load & Lock All Same-Date Existing Records for Submitted Students:**
     - Query `attendance_records` where `school_id == school.id`, `attendance_date == attendance_date`, and `student_id IN (submitted_ids)` (`WITH FOR UPDATE`, locking both records in `session.id` and any record on `attendance_date` in another section).
     - Compare each entry against any existing record for `(student_id, attendance_date)`:
       - **Record exists in THIS section with the SAME `status` (`existing.status == entry.status`):** Keep `existing` completely unchanged (preserving original `marked_by_id`, `capture_mode = CARD_SCAN` or `ROSTER`, `remarks`, `version`), even when another user created it. Write no new row or `AuditLog` for this student.
       - **Record exists with a DIFFERENT `status` (`existing.status != entry.status`), OR exists in ANOTHER section on `attendance_date` (`existing.section_id != section.id`):** Collect into `conflicts`:
         `{ student_id, existing_status, requested_status, existing_record_id, existing_version, existing_section_id }`.
     - If `conflicts` is non-empty: raise **`409 Conflict` (`ATTENDANCE_CONFLICT`)** with `details = {"conflicts": conflicts}`, rolling back the whole transaction so zero partial changes apply and no silent overwrite occurs.
  5. **Strict Completeness Check When `submit = true`:**
     - Query all `student_id`s enrolled in `section_id` covering `attendance_date`.
     - Compute `covered_ids = {existing records in session_id for enrolled students} | {entry.student_id for entry in entries}`.
     - Compute `unmarked_ids = sorted(enrolled_ids - covered_ids)`.
     - If `submit == True` and `unmarked_ids` is non-empty: raise **`400 INCOMPLETE_ROSTER_SUBMISSION`** with `details = {"unmarked_student_ids": unmarked_ids}`, rolling back so the session remains **`OPEN`** (and no partial state flips `status` to `SUBMITTED`).
  6. **Insert All Newly Marked Students & Commit Atomically:**
     - For each submitted student without an existing record in `session_id`: evaluate `has_valid_consent(DATA_PROCESSING)` -> `GRANTED` vs `CONSENT_PENDING`, insert `attendance_records` (setting `late_mark_reason = payload.reason` when admin marks past cutoff), and stage `ATTENDANCE_MARKED` (or `ATTENDANCE_ADMIN_LATE_MARK` when past cutoff, including `reason`) in `AuditLog`.
     - Update `session.last_client_request_id`, `last_request_actor_id`, `last_request_hash`, bump `session.version += 1` (if any rows inserted or state transitioned to `SUBMITTED`), set `session.status = SUBMITTED` (`submitted_by_id`, `submitted_at`) only when `submit == True`, and `db.commit()`.

#### Card-Scan Marking (`POST /.../sections/{section_id}/attendance/card-scan`)
- **Payload:** `{ student_card_code, attendance_date?, status: "PRESENT" | "LATE" = "PRESENT", reason?: str }`
- **Behavior:**
  1. Enforce caller role (`assigned TEACHER` or `SCHOOL_ADMIN`), academic-year bounds, non-future date, teacher cutoff / mandatory admin `reason` when past cutoff or locked.
  2. Resolve student by normalized uppercase `student_card_code` inside `caller.school_id` (`404 STUDENT_NOT_FOUND` otherwise), require `student.is_active == True` (`403 ACCOUNT_INACTIVE`) and enrolment in `section_id` covering `attendance_date` (`400 STUDENT_NOT_ENROLLED_ON_DATE`). **Portal activation (`activated_at`) is NOT required.**
  3. Enforce **both** `DATA_PROCESSING` and `ATTENDANCE_CARD` consents across active `ParentStudent` links: if either is missing or `REVOKED`, commit `CARD_SCAN_BLOCKED_CONSENT` in `AuditLog` and raise **`403 CONSENT_REQUIRED`** without touching `attendance_records`.
  4. Lock/upsert `attendance_sessions` (`FOR UPDATE`), lock any existing `attendance_records` row for `(school.id, student.id, attendance_date)`:
     - Same `section_id` and same `status` -> return `200 OK` idempotently.
     - Existing record with differing status or different section -> raise `409 ATTENDANCE_CONFLICT` with conflict detail.
     - Unmarked -> insert `attendance_records` (`capture_mode = CARD_SCAN`, `consent_state = GRANTED`, `late_mark_reason = payload.reason` if late admin mark), bump `session.version += 1`, stage `ATTENDANCE_MARKED` / `ATTENDANCE_ADMIN_LATE_MARK` in `AuditLog`, and `db.commit()`.

#### Audited Correction (`PATCH /.../attendance/records/{record_id}`)
- **Payload:** `{ status, remarks?, correction_reason (min_length=3, max_length=500), expected_version?: int }`
- **Behavior:**
  1. Lock `schools -> attendance_sessions -> attendance_records` (`SELECT ... FOR UPDATE`). Verify `record.school_id == caller.school_id` (`404` otherwise).
  2. Role & cutoff checks: `TEACHER` requires active assignment (`403`), `session.status != LOCKED` (`403`), and `school_local_today <= record.attendance_date + timedelta(days=1)` (`403 CORRECTION_WINDOW_CLOSED`). `SCHOOL_ADMIN` can edit any non-future date within school with mandatory `correction_reason`.
  3. Check `expected_version` (`409 ATTENDANCE_VERSION_CONFLICT` if stale).
  4. Re-evaluate `consent_state` (`GRANTED` vs `CONSENT_PENDING`), update fields, bump `record.version += 1` & `session.version += 1`, append `ATTENDANCE_CORRECTED` (`ATTENDANCE_ADMIN_OVERRIDE` when post-cutoff or locked) with `before_state` & `after_state` into `AuditLog`, and `db.commit()`.

#### Read & Report Endpoints (Explicit `NOT_MARKED` & Date-Effective Roster)
- `GET /api/v1/teacher/sections/{section_id}/attendance?attendance_date=YYYY-MM-DD`
- `GET /api/v1/school/sections/{section_id}/attendance?attendance_date=YYYY-MM-DD`
  - Requires `attendance_date` inside `[academic_year.start_date, academic_year.end_date]` (`400 DATE_OUTSIDE_ACADEMIC_YEAR`).
  - Queries enrolled students on `attendance_date` (`start_date <= attendance_date AND (end_date IS NULL OR end_date >= attendance_date)`) joined with `attendance_records` for `session_id`.
  - Enrolled students with no record return **`marking_status = "NOT_MARKED"`** and **`status = null`**, never `"ABSENT"`.
  - Summary includes `total_students`, `marked_count`, `not_marked_count`, `present_count`, `absent_count`, `late_count`, `half_day_count`, `excused_count`, `consent_pending_count`, `session_status`, `session_version`, and `past_teacher_cutoff`.
- `POST /api/v1/school/attendance/sessions/{session_id}/lock` & `/unlock`
- `GET /api/v1/school/attendance/reports/daily?attendance_date=YYYY-MM-DD` (computes per-section counts using date-effective enrolments, explicitly reporting `not_marked_count` alongside status totals).

### 2.3 Parent and Student Attendance Views
- **`GET /api/v1/parent/children?limit=20&offset=0`:**
  - Paginated (`limit` `1..100`, `offset >= 0`) list returning strictly actively linked children (`parent_students.status = ACTIVE`) inside `parent.school_id`.
- **`GET /api/v1/parent/children/{student_id}/attendance?from_date=...&to_date=...&limit=31&offset=0`:**
  - Restricted to `UserRole.PARENT`; checks `ParentStudent.status == ACTIVE` inside `school_id` (`404 CHILD_NOT_FOUND` otherwise).
  - Accessible even while `DATA_PROCESSING` consent is `REVOKED` *(flagged for legal review)*, returning `ConsentSummaryResponse`, full-window `PersonalAttendanceSummary` counts, and paginated attendance entries (`attendance_date DESC`), never fabricating `ABSENT` on unrecorded dates.
- **`GET /api/v1/student/attendance?from_date=...&to_date=...&limit=31&offset=0`:**
  - Protected globally by `get_current_user` (`activated_at IS NOT NULL`, active `DATA_PROCESSING` consent -> `403 CONSENT_REQUIRED` / `401 TOKEN_REVOKED` if revoked) plus service-level consent defense-in-depth; returns strictly caller's own records (`current_user.id`) with zero `student_id` parameter.
- **Date Range Validation & Bounds (Both Views):**
  - Default `to_date = school_local_today(school)` and default `from_date = to_date.replace(day=1)` (current month to date).
  - Reject dates in the school's future (`> school_local_today`) -> `400 FUTURE_ATTENDANCE_FORBIDDEN`; reject `from_date > to_date` -> `400 INVALID_DATE_RANGE`; limit inclusive window span to **`93` days** (~1 term / 3 months) -> `400 DATE_RANGE_TOO_LARGE`.
  - Unrecorded dates where the student had an enrolment covering an existing section `AttendanceSession` are surfaced explicitly as `marking_status = "NOT_MARKED"` (`status = null`), never `"ABSENT"`; dates without any section session are not fabricated as absent.
- **Field Privacy & `correction_reason` Decision:**
  - Parent and student responses omit all staff UUIDs (`marked_by_id`, `corrected_by_id`, `opened_by_id`, `submitted_by_id`, `locked_by_id`), internal record/session UUIDs, internal `remarks`, `late_mark_reason`, and any other student's data.
  - **`correction_reason` is withheld from parent and student views:** `correction_reason` is an unmoderated internal audit string (`FR-A5`) that may reference another student during mix-up fixes, staff leave/operational context, or pastoral notes. Responses expose only `was_corrected: bool` and `corrected_at` timestamp instead, keeping free-text staff notes confined to school admin endpoints and `AuditLog`.

---

## 3. Small PR Build Split (With Security & Integrity Tests in Every PR)

1. **PR 3A (`feature/attendance-db-schema`):**
   - **Code:** Validated `schools.timezone` (`DEFAULT 'Asia/Kolkata'`), Phase 3 enums and ORM models, Alembic migration `0002_phase3_attendance_schema` with `CREATE EXTENSION IF NOT EXISTS btree_gist`, `ex_student_enrolments_no_overlap`, `uq_sections_school_year_id`, `uq_attendance_sessions_identity_match`, composite FKs `(school_id, academic_year_id, section_id)` and `(school_id, session_id, section_id, attendance_date)`, `UNIQUE (school_id, student_id, attendance_date)`, `start_date`/`end_date` check constraints on `student_enrolments`, and `schoolsync_app` runtime grants.
   - **Tests:** PostgreSQL rejects cross-school FKs, cross-year enrolment/session mismatches (`sections.academic_year_id` vs `enrolment`/`session.academic_year_id`), mismatched `(session_id, section_id, attendance_date)` on `attendance_records`, duplicate `(school_id, student_id, attendance_date)` across sections, overlapping enrolment date ranges (`ex_student_enrolments_no_overlap`) including same-boundary day, invalid enrolment dates, and upgrade/downgrade/upgrade migration under `schoolsync_migrator` + runtime checks under `schoolsync_app`.
2. **PR 3B (`feature/academic-setup-apis`):**
   - **Code:** Validated `schools.timezone` update, academic years, classes, sections, date-bounded enrolments/transfers/withdrawals (enforcing `max_attendance_date < effective_date` and returning `earliest_allowed_date` in `409 ENROLMENT_ATTENDANCE_CONFLICT` when attendance exists on or after `effective_date`, flushing old close before new insert), teacher assignments, and date-effective `/teacher/sections/{section_id}/roster` omitting student email/phone.
   - **Tests:** Invalid timezone `422`; overlapping enrolment windows blocked; transfer/withdrawal blocked (`409 ENROLMENT_ATTENDANCE_CONFLICT` with `earliest_allowed_date`) whenever attendance exists on or after `effective_date` in the old section, succeeding on `earliest_allowed_date`; historical `effective_date` roster shows student prior to transfer and excludes future joiners; teacher `403` own school unassigned vs `404` cross-school; zero student email/phone returned to teachers.
3. **PR 3C (`feature/attendance-marking-audit`):**
   - **Code:** Atomic whole-class `ROSTER` save keeping same-status existing records untouched (even across users or after `CARD_SCAN`) while returning `409` + `conflicts` list on differing status, `submit = true` requiring full date-effective roster completion (`OPEN` otherwise), `NOT_MARKED` explicit read state, staff-only `CARD_SCAN` (unactivated student allowed with both consents, blocked `403` otherwise + audit), timezone cutoff (`23:59:59` next day), mandatory `reason` for admin marking/editing past cutoff (including first-time mark), `PATCH` corrections with `AuditLog`, locking, and daily report.
   - **Tests:**
     - `ROSTER` after `CARD_SCAN` keeps identical `CARD_SCAN` rows (`PRESENT`) untouched and saves remaining students cleanly; conflicting status rolls back all changes with `409` and returns conflicting student list (`details.conflicts`); concurrent two-user save tests.
     - `submit=true` with unmarked enrolled student fails (`400 INCOMPLETE_ROSTER_SUBMISSION`) and leaves `status == OPEN`; adding final student allows `SUBMITTED`.
     - Past roster/marking enforces `[academic_year.start_date, end_date]` and enrolment dates on `attendance_date`; `NOT_MARKED` never returned as `ABSENT`.
     - `CARD_SCAN` works when `activated_at IS NULL` + both consents, blocks `403` on missing `DATA_PROCESSING`/`ATTENDANCE_CARD`, and blocks `403` for `STUDENT`/`PARENT`/`SUPER_ADMIN`/unassigned teacher.
     - Teacher succeeds up to `23:59:59` of `attendance_date + 1 day` in `schools.timezone`, fails `403` right after cutoff; `SCHOOL_ADMIN` fails without `reason` on both first-time late marking and late edits, succeeds with `reason` + `AuditLog`.
4. **PR 3D (`feature/attendance-parent-student-views`):**
   - **Code:** Paginated `GET /api/v1/parent/children`, `GET /api/v1/parent/children/{student_id}/attendance`, and `GET /api/v1/student/attendance` with validated bounded date ranges (max `93` days, default current month to school local today, no future dates), explicit `NOT_MARKED` open-session entries, privacy filtering (omitting staff IDs, internal `remarks`, `late_mark_reason`, `correction_reason`, and peer data; keeping `was_corrected` + `corrected_at`), extended `scripts/smoke_test.py`, and `CHANGELOG.md`.
   - **Tests:** Cross-child/revoked-link `404` IDOR; paginated child & attendance lists; bounded date-range validation (`400`); linked parent reads `CONSENT_PENDING` attendance when `DATA_PROCESSING` is revoked; student blocked (`403 CONSENT_REQUIRED` / `401 TOKEN_REVOKED`) when revoked; zero staff ID/remark/`correction_reason`/peer leak check; `SUPER_ADMIN`/`TEACHER`/`SCHOOL_ADMIN` role isolation.
