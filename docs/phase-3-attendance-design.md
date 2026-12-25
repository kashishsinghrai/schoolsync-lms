# Phase 3 Technical Design: Attendance and Academic Structure

This document translates [phase-3-attendance-requirements.md](./phase-3-attendance-requirements.md) into PostgreSQL schemas, Alembic migration specifications, API contracts, concurrency and consent rules, per-PR build steps, and open questions for approval before coding.

---

## 1. Database Design (PostgreSQL + SQLAlchemy 2 + Alembic Migration `0002`)

### Global Schema Rules (Consistent With Phase 2)
- Primary keys remain `UUID` (`gen_random_uuid()`), timestamps remain `TIMESTAMPTZ` in UTC (`DATE` for calendar `attendance_date`).
- All academic and attendance tables include `school_id NOT NULL` and `UNIQUE (school_id, id)` on parent tables so child/join tables enforce composite foreign keys `(school_id, *_id) ON DELETE RESTRICT`.
- Alembic runs under `schoolsync_migrator`; runtime `schoolsync_app` receives `SELECT, INSERT, UPDATE, DELETE` on operational tables only. No changes weaken `audit_logs` or `parent_consents` triggers.

### Schema Addition on `schools`
- Add `timezone VARCHAR(64) NOT NULL DEFAULT 'Asia/Kolkata'` to `schools` so the backend computes school-local "today" accurately when rejecting future attendance dates (`attendance_date > local_today`) and enforcing teacher correction cutoffs.

### New Enums
1. `enrolment_status`: `'ACTIVE'`, `'TRANSFERRED'`, `'WITHDRAWN'`
2. `teacher_assignment_role`: `'CLASS_TEACHER'`, `'CO_TEACHER'`
3. `attendance_session_status`: `'OPEN'`, `'SUBMITTED'`, `'LOCKED'`
4. `attendance_status`: `'PRESENT'`, `'ABSENT'`, `'LATE'`, `'HALF_DAY'`, `'EXCUSED'`
5. `attendance_capture_mode`: `'ROSTER'`, `'CARD_SCAN'`
6. `attendance_consent_state`: `'GRANTED'`, `'CONSENT_PENDING'`

### Table Specifications

#### 1.1 `academic_years`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Academic year ID |
| `school_id` | `UUID` | `FK -> schools.id`, `NOT NULL` | Tenant scope |
| `name` | `VARCHAR(32)` | `NOT NULL` (e.g. `2026-2027`) | Year display label |
| `start_date` | `DATE` | `NOT NULL` | Year start date |
| `end_date` | `DATE` | `NOT NULL` | Year end date |
| `is_current` | `BOOLEAN` | `NOT NULL`, default `FALSE` | Active default year flag |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- **Constraints & Indexes:**
  - `UNIQUE (school_id, id)` (`uq_academic_years_school_id`)
  - `UNIQUE (school_id, name)` (`uq_academic_years_school_name`)
  - `CHECK (end_date > start_date)` (`ck_academic_years_dates`)
  - Partial unique index `uq_academic_years_one_current`: `UNIQUE (school_id) WHERE is_current = true`

#### 1.2 `classes`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Class ID |
| `school_id` | `UUID` | `FK -> schools.id`, `NOT NULL` | Tenant scope |
| `name` | `VARCHAR(64)` | `NOT NULL` (e.g. `Class 5`) | Class label |
| `grade_level` | `SMALLINT` | `NOT NULL` (`1..12`) | Canonical K-12 grade level |
| `is_active` | `BOOLEAN` | `NOT NULL`, default `TRUE` | Active class toggle |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- **Constraints & Indexes:**
  - `UNIQUE (school_id, id)` (`uq_classes_school_id`)
  - `UNIQUE (school_id, name)` (`uq_classes_school_name`)
  - `CHECK (grade_level BETWEEN 1 AND 12)` (`ck_classes_grade_level`)

#### 1.3 `sections`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Section ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `academic_year_id` | `UUID` | `NOT NULL` | Parent academic year |
| `class_id` | `UUID` | `NOT NULL` | Parent class |
| `name` | `VARCHAR(32)` | `NOT NULL` (e.g. `A`, `B`) | Section name |
| `room_label` | `VARCHAR(32)` | `NULL` | Optional classroom label |
| `capacity` | `SMALLINT` | `NULL` | Optional max student count (`> 0`) |
| `is_active` | `BOOLEAN` | `NOT NULL`, default `TRUE` | Active section toggle |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- **Composite FKs & Constraints:**
  - `FOREIGN KEY (school_id, academic_year_id) REFERENCES academic_years (school_id, id) ON DELETE RESTRICT`
  - `FOREIGN KEY (school_id, class_id) REFERENCES classes (school_id, id) ON DELETE RESTRICT`
  - `UNIQUE (school_id, id)` (`uq_sections_school_id`)
  - `UNIQUE (school_id, academic_year_id, class_id, name)` (`uq_sections_unique_name`)
  - `CHECK (capacity IS NULL OR capacity > 0)` (`ck_sections_capacity`)

#### 1.4 `student_enrolments`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Enrolment ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `academic_year_id` | `UUID` | `NOT NULL` | Academic year (denormalized cleanly via FK for single-active-per-year uniqueness) |
| `section_id` | `UUID` | `NOT NULL` | Enrolled section |
| `student_id` | `UUID` | `NOT NULL` | Enrolled student (`users.id`) |
| `roll_number` | `INTEGER` | `NULL` | Section roll number (`> 0`) |
| `status` | `enrolment_status` | `NOT NULL`, default `'ACTIVE'` | Lifecycle (`ACTIVE`, `TRANSFERRED`, `WITHDRAWN`) |
| `enrolled_by_id` | `UUID` | `NOT NULL` | `SCHOOL_ADMIN` who created/updated enrolment |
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
  - `ix_student_enrolments_section_active`: `(school_id, section_id, status)`
  - `ix_student_enrolments_student`: `(school_id, student_id, status)`

#### 1.5 `teacher_section_assignments`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Assignment ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `section_id` | `UUID` | `NOT NULL` | Assigned section |
| `teacher_id` | `UUID` | `NOT NULL` | Assigned `TEACHER` (`users.id`) |
| `assignment_role` | `teacher_assignment_role` | `NOT NULL`, default `'CLASS_TEACHER'` | `CLASS_TEACHER` or `CO_TEACHER` |
| `is_active` | `BOOLEAN` | `NOT NULL`, default `TRUE` | Active assignment flag |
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
| `section_id` | `UUID` | `NOT NULL` | Target section |
| `attendance_date` | `DATE` | `NOT NULL` | Calendar date in school timezone |
| `status` | `attendance_session_status` | `NOT NULL`, default `'OPEN'` | `OPEN`, `SUBMITTED`, or `LOCKED` |
| `opened_by_id` | `UUID` | `NOT NULL` | First `TEACHER` or `SCHOOL_ADMIN` who opened session |
| `submitted_by_id` | `UUID` | `NULL` | User who finalized roster submission |
| `submitted_at` | `TIMESTAMPTZ` | `NULL` | Submission timestamp |
| `locked_by_id` | `UUID` | `NULL` | `SCHOOL_ADMIN` who locked session |
| `locked_at` | `TIMESTAMPTZ` | `NULL` | Lock timestamp |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- **Composite FKs & Indexes:**
  - `FOREIGN KEY (school_id, academic_year_id) REFERENCES academic_years (school_id, id) ON DELETE RESTRICT`
  - `FOREIGN KEY (school_id, section_id) REFERENCES sections (school_id, id) ON DELETE RESTRICT`
  - `FOREIGN KEY (school_id, opened_by_id) REFERENCES users (school_id, id) ON DELETE RESTRICT`
  - `UNIQUE (school_id, id)` (`uq_attendance_sessions_school_id`)
  - `UNIQUE (school_id, section_id, attendance_date)` (`uq_attendance_session_section_date`)
  - `ix_attendance_sessions_school_date`: `(school_id, attendance_date DESC, status)`

#### 1.7 `attendance_records`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Record ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `session_id` | `UUID` | `NOT NULL` | Parent `attendance_sessions.id` |
| `section_id` | `UUID` | `NOT NULL` | Section denormalized with composite FK for query speed |
| `student_id` | `UUID` | `NOT NULL` | Subject `STUDENT` |
| `attendance_date` | `DATE` | `NOT NULL` | Calendar date matching session |
| `status` | `attendance_status` | `NOT NULL` | `PRESENT`, `ABSENT`, `LATE`, `HALF_DAY`, `EXCUSED` |
| `capture_mode` | `attendance_capture_mode` | `NOT NULL` | `ROSTER` or `CARD_SCAN` |
| `consent_state` | `attendance_consent_state` | `NOT NULL` | `GRANTED` or `CONSENT_PENDING` |
| `remarks` | `VARCHAR(255)` | `NULL` | Optional teacher/admin note |
| `marked_by_id` | `UUID` | `NOT NULL` | Initial marker |
| `marked_at` | `TIMESTAMPTZ` | `NOT NULL` | Initial mark timestamp |
| `corrected_by_id` | `UUID` | `NULL` | Latest editor if corrected |
| `corrected_at` | `TIMESTAMPTZ` | `NULL` | Latest correction timestamp |
| `correction_reason` | `TEXT` | `NULL` | Latest mandatory correction reason |
| `version` | `INTEGER` | `NOT NULL`, default `1` | Incremented atomically on each correction |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- **Composite FKs & Query-Optimized Indexes:**
  - `FOREIGN KEY (school_id, session_id) REFERENCES attendance_sessions (school_id, id) ON DELETE RESTRICT`
  - `FOREIGN KEY (school_id, section_id) REFERENCES sections (school_id, id) ON DELETE RESTRICT`
  - `FOREIGN KEY (school_id, student_id) REFERENCES users (school_id, id) ON DELETE RESTRICT`
  - `FOREIGN KEY (school_id, marked_by_id) REFERENCES users (school_id, id) ON DELETE RESTRICT`
  - `UNIQUE (school_id, session_id, student_id)` (`uq_attendance_record_session_student`)
  - `ix_attendance_records_student_date`: `(school_id, student_id, attendance_date DESC)` *(supports parent/student views without table scan)*
  - `ix_attendance_records_school_date_status`: `(school_id, attendance_date, status, consent_state)` *(supports school daily dashboard reports)*

---

## 2. API Design

### 2.1 Academic Structure, Enrolments, and Teacher Assignments (`SCHOOL_ADMIN` + `TEACHER`)
- **`SCHOOL_ADMIN` (`require_school_roles(UserRole.SCHOOL_ADMIN)`):**
  - `POST /api/v1/school/academic-years` & `GET /api/v1/school/academic-years` & `POST /api/v1/school/academic-years/{year_id}/set-current`
  - `POST /api/v1/school/classes` & `GET /api/v1/school/classes` & `PATCH /api/v1/school/classes/{class_id}`
  - `POST /api/v1/school/sections` & `GET /api/v1/school/sections` & `PATCH /api/v1/school/sections/{section_id}`
  - `POST /api/v1/school/sections/{section_id}/enrolments` (enrol single student cleanly; validate `student.role == STUDENT`)
  - `GET /api/v1/school/sections/{section_id}/enrolments`
  - `POST /api/v1/school/enrolments/{enrolment_id}/transfer` (atomic old-enrolment close + new-enrolment insert inside one TX)
  - `POST /api/v1/school/enrolments/{enrolment_id}/withdraw`
  - `POST /api/v1/school/sections/{section_id}/teachers` (assign active `TEACHER`)
  - `GET /api/v1/school/sections/{section_id}/teachers`
  - `POST /api/v1/school/sections/{section_id}/teachers/{teacher_id}/unassign`
- **`TEACHER` (`require_school_roles(UserRole.TEACHER)`):**
  - `GET /api/v1/teacher/sections` (returns strictly sections with active `teacher_section_assignments` for `current_user.id`)
  - `GET /api/v1/teacher/sections/{section_id}/roster` (verifies active assignment; returns `student_id`, `full_name`, `admission_number`, `student_card_code`, `roll_number`, `consent_state`, `attendance_card_granted`; omits private email/phone PII)

### 2.2 Attendance Sessions, Marking, Corrections, and Locking
- **Manual Roster Marking (Teacher on assigned sections, or School Admin on any school section):**
  - `POST /api/v1/teacher/sections/{section_id}/attendance/roster`
  - `POST /api/v1/school/sections/{section_id}/attendance/roster`
  - **Payload:** `{ attendance_date, submit: bool = True, entries: [{ student_id, status, remarks? }] }`
  - **Behavior:**
    1. Reject if any entry duplicates `student_id` (`422`), if `attendance_date > school_local_today` (`400 FUTURE_ATTENDANCE_FORBIDDEN`), or if student is not actively enrolled in `section_id` (`400 STUDENT_NOT_ENROLLED_IN_SECTION`).
    2. Lock `School` -> `Section` -> `AttendanceSession` (`INSERT ... ON CONFLICT DO NOTHING` + `SELECT ... FOR UPDATE`).
    3. Reject if `TEACHER` and session is `LOCKED` (`403 ATTENDANCE_LOCKED`) or `attendance_date` is older than correction window (`403 CORRECTION_WINDOW_CLOSED`).
    4. If a record already exists for `(session_id, student_id)` and payload changes `status` or `remarks` (or session is already `SUBMITTED`), reject roster endpoint unless called via explicit correction endpoint (or reject modified existing marks with `409 ATTENDANCE_ALREADY_MARKED`, forcing the correction flow with mandatory `correction_reason` so changes never bypass audit diffing!). Same status/remarks repeated cleanly on idempotent retry leaves version untouched.
    5. For each newly marked student, evaluate `has_valid_consent(db, school_id, student_id, DATA_PROCESSING)` -> `GRANTED` vs `CONSENT_PENDING`, insert `attendance_records`, and write `ATTENDANCE_MARKED` in `AuditLog`.
- **Card-Scan Marking (`CARD_SCAN`):**
  - `POST /api/v1/teacher/sections/{section_id}/attendance/card-scan`
  - `POST /api/v1/school/sections/{section_id}/attendance/card-scan`
  - **Payload:** `{ student_card_code, attendance_date?, status: "PRESENT" | "LATE" = "PRESENT" }`
  - **Behavior:**
    1. Resolve student via `StudentProfile.student_card_code` strictly scoped to caller's `school_id` (`404 STUDENT_NOT_FOUND` otherwise) and verify `ACTIVE` enrolment in `section_id` (`400 STUDENT_NOT_ENROLLED_IN_SECTION` otherwise).
    2. Evaluate **both** `has_valid_consent(DATA_PROCESSING)` AND `has_valid_consent(ATTENDANCE_CARD)` across active linked parents: if **either** is false, record `CARD_SCAN_BLOCKED_CONSENT` in `AuditLog`, commit that audit row, and raise **`403 CONSENT_REQUIRED`**. Do **not** create an `attendance_records` row.
    3. If both consents pass, lock/get daily session and insert/confirm `attendance_records` (`capture_mode = CARD_SCAN`, `consent_state = GRANTED`) + `ATTENDANCE_MARKED` audit log in one TX. If an existing record already exists for that student/date with a different status, require the explicit correction endpoint (`409 ATTENDANCE_ALREADY_MARKED`).
- **Audited Correction Endpoint (`PATCH`):**
  - `PATCH /api/v1/teacher/attendance/records/{record_id}`
  - `PATCH /api/v1/school/attendance/records/{record_id}`
  - **Payload:** `{ status, remarks?, correction_reason (min_length=3, max_length=500), expected_version?: int }`
  - **Behavior:**
    1. Lock `attendance_sessions` -> `attendance_records` (`SELECT ... FOR UPDATE`).
    2. Verify `record.school_id == caller.school_id` (`404` otherwise). If caller is `TEACHER`, verify active assignment on `record.section_id` (`403`), verify `session.status != LOCKED` (`403 ATTENDANCE_LOCKED`), and verify `attendance_date` inside teacher correction window (`403 CORRECTION_WINDOW_CLOSED`).
    3. If `expected_version` provided and `record.version != expected_version`, raise `409 ATTENDANCE_VERSION_CONFLICT`.
    4. Re-evaluate `consent_state` (`GRANTED` / `CONSENT_PENDING`), snapshot `before_state`, update `status`, `remarks`, `corrected_by_id`, `corrected_at`, `correction_reason`, `version += 1`, and append `ATTENDANCE_CORRECTED` (`ATTENDANCE_ADMIN_OVERRIDE` when admin edits post-lock) to `AuditLog` in the same TX.
- **Session Read & Admin Lock/Report:**
  - `GET /api/v1/teacher/sections/{section_id}/attendance?attendance_date=YYYY-MM-DD`
  - `GET /api/v1/school/sections/{section_id}/attendance?attendance_date=YYYY-MM-DD`
  - `POST /api/v1/school/attendance/sessions/{session_id}/lock` & `/unlock` (`AuditLog`: `ATTENDANCE_SESSION_LOCKED` / `UNLOCKED`)
  - `GET /api/v1/school/attendance/reports/daily?attendance_date=YYYY-MM-DD` (per-section summary counts, unmarked section list, school totals for `SCHOOL_ADMIN`).

### 2.3 Parent & Student Attendance Views
- **Parent Child Attendance (`PARENT`):**
  - `GET /api/v1/parent/children/{student_id}/attendance?from_date=...&to_date=...`
  - Verifies `ParentStudent.status == ACTIVE` inside `parent.school_id` (`404 CHILD_NOT_FOUND` otherwise).
  - Returns student profile summary, current `ConsentSummaryResponse`, summary counts (`present`, `absent`, `late`, `half_day`, `excused`, `consent_pending_count`), and dated records (excluding internal staff user UUIDs or sensitive metadata; showing section name, date, status, `capture_mode`, `consent_state`, corrected timestamp + `correction_reason` if corrected).
- **Student Self Attendance (`STUDENT`):**
  - `GET /api/v1/student/attendance?from_date=...&to_date=...`
  - Protected automatically by `get_current_user` (`activated_at IS NOT NULL`, `DATA_PROCESSING` consent granted, `school.status == APPROVED`). Returns strictly `student_id == current_user.id` records and summary counts.

---

## 3. Locking Hierarchy, Concurrency, and Security Impact

- **PostgreSQL Lock Order:** `schools -> academic_years -> sections -> users (student/teacher) -> attendance_sessions -> attendance_records`. Following this hierarchy across all services prevents deadlocks between concurrent teachers, admins, and parent consent updates.
- **Consent Race Protection:** When checking `DATA_PROCESSING` and `ATTENDANCE_CARD` inside `CARD_SCAN` or `ROSTER` marking, queries read live `ParentStudent` and `ParentConsent` rows within the transaction after locking `Student` (`users`) so a concurrent consent revocation is ordered cleanly.
- **Cross-Tenant & Cross-Child Isolation:** Every query includes explicit `school_id == current_user.school_id` predicates backed by PostgreSQL composite foreign keys `(school_id, *_id)`. Unassigned teachers and unlinked parents cannot access student or section attendance.

---

## 4. Small PR Build Split (With Security Tests in Every PR)

1. **PR 3A (`feature/attendance-db-schema`):**
   - **Code:** `schools.timezone` column + new Phase 3 enums, models (`AcademicYear`, `SchoolClass`, `Section`, `StudentEnrolment`, `TeacherSectionAssignment`, `AttendanceSession`, `AttendanceRecord`), Alembic migration `0002_attendance_schema` with composite FKs, partial unique indexes, and least-privilege `schoolsync_app` grants.
   - **Tests:** Cross-school composite FK rejections in PostgreSQL, single current `AcademicYear` index, single active enrolment per `(school, year, student)`, unique roll numbers per active section, upgrade -> downgrade -> upgrade migration test as `schoolsync_migrator`, plus runtime assertions as `schoolsync_app`.
2. **PR 3B (`feature/academic-setup-apis`):**
   - **Code:** `SCHOOL_ADMIN` endpoints for academic years, classes, sections, student enrolments (including atomic transfer & withdrawal), teacher assignments, plus `TEACHER` `/teacher/sections` and `/teacher/sections/{section_id}/roster` endpoints, with `AuditLog` tracking.
   - **Tests:** Role matrix (`403` for non-admin/unassigned teacher/`SUPER_ADMIN`), cross-school `404` IDOR, rejecting non-student enrolment and non-teacher assignment, atomic transfer preserving history, and confirming private student email/phone omission from teacher rosters.
3. **PR 3C (`feature/attendance-marking-audit`):**
   - **Code:** `ROSTER` bulk marking (`CONSENT_PENDING` when unconsented), `CARD_SCAN` marking (`403 CONSENT_REQUIRED` if `DATA_PROCESSING` or `ATTENDANCE_CARD` missing/revoked + `CARD_SCAN_BLOCKED_CONSENT` audit), `PATCH` correction endpoint (mandatory `correction_reason`, version conflict check, teacher cutoff window, session lock/unlock), and `SCHOOL_ADMIN` daily report.
   - **Tests:** `CARD_SCAN` blocked on missing `DATA_PROCESSING`, missing `ATTENDANCE_CARD`, multi-parent conflict, or revoked parent link while `ROSTER` succeeds with `CONSENT_PENDING`; future date rejection; unassigned teacher `403`; mandatory `correction_reason`; teacher post-lock / post-cutoff `403` vs admin override; concurrent roster/correction threads verifying `SELECT ... FOR UPDATE` and `AuditLog` diff integrity.
4. **PR 3D (`feature/attendance-parent-student-views`):**
   - **Code:** `GET /api/v1/parent/children/{student_id}/attendance` and `GET /api/v1/student/attendance`, plus smoke test extension (`smoke_test.py`) covering academic setup -> teacher roster mark (`CONSENT_PENDING` -> grant `ATTENDANCE_CARD` -> `CARD_SCAN`) -> audited correction -> parent view, and `CHANGELOG.md`.
   - **Tests:** Cross-child and revoked-link parent `404` IDOR tests, parent viewing `CONSENT_PENDING` child attendance, student self-only view + `403 CONSENT_REQUIRED` block when `DATA_PROCESSING` is revoked, and `SUPER_ADMIN` `403` isolation across all Phase 3 routes.

---

## 5. Open Questions for Approval

1. **Academic years table vs plain label:** Should we include a dedicated `academic_years` table (`is_current` per school, shown in §1.1) so year-end student promotions keep previous years' attendance untouched, or store only a string label like `2026-27` for v1? *(Recommended: dedicated `academic_years` table.)*
2. **Daily attendance granularity:** Is one daily record per student per section per date sufficient for v1, leaving period/subject-wise attendance for later? *(Recommended: daily attendance for v1.)*
3. **Teacher correction window & cutoff:** How long after `attendance_date` may a `TEACHER` correct attendance before only `SCHOOL_ADMIN` can edit? *(Recommended: same day + 24 hours unless locked earlier by admin, plus blocking future dates in school timezone.)*
4. **Card-scan (`CARD_SCAN`) for unactivated students:** When both `DATA_PROCESSING` and `ATTENDANCE_CARD` consents are granted and the student is actively enrolled in a section, should `CARD_SCAN` succeed even if the student has not activated a portal password (`activated_at IS NULL`)? *(Recommended: Yes, allow `CARD_SCAN` once active enrolment + both consents hold.)*
5. **Teacher unassigned section error & PII boundary:** Should an unassigned `TEACHER` inside the same school receive `403 Forbidden` (with `404` for cross-school IDs), and should teacher rosters omit student email/phone contacts? *(Recommended: Yes.)*
6. **Parent view when `DATA_PROCESSING` consent is revoked:** Should an actively linked `PARENT` still view attendance records marked as `CONSENT_PENDING` alongside their consent controls while the student's login remains paused? *(Recommended: Yes.)*
7. **School timezone column:** Approve adding `timezone` (`DEFAULT 'Asia/Kolkata'`) to `schools` in PR 3A so "today" checks are timezone-accurate? *(Recommended: Yes.)*
