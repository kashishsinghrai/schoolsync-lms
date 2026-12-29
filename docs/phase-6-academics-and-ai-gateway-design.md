# Phase 6 Technical Design: Academics, Trust Operations, and AI Gateway

This document defines the requirements, Stitch screen mapping, PostgreSQL database schema, FastAPI API contracts, plug-and-play AI Gateway architecture, security controls, localization readiness, and vertical PR plan for Phase 6 of VidyaSetu (SchoolSync LMS). No application code or database migrations are written until approved.

---

## 1. Stitch Screen Mapping (Project `11574923330951839070`, Read-Only Audit)

Every Phase 6 screen audited from Stitch maps directly to new backend resources built in PRs 6A through 6D. Modules stay hidden behind feature/route availability until their corresponding PR lands.

### 1.1 School Admin Web Screens (`apps/web`)
| Stitch Screen | Key Observed UI Elements | Planned Web Route & PR | Scope / Simplifications |
| :--- | :--- | :--- | :--- |
| **Classes, Subjects & Teacher Assignment** (`node_9887372881656259391`) | Class filter tabs, section completeness count (`18 Subjects Assigned`), subject-to-section faculty table (`periods/week`, Assign/Change Teacher) | Extend existing `/classes` (`PR 6A`) | Builds on existing `classes` and `sections`; timetable export deferred until full period-slot scheduler |
| **Academic Calendar & Syllabus Shifts** (`node_16676987456210444496`) | Monthly calendar highlighting PTM, Holidays, Teacher Leave; `"Add Holiday or Leave"`; `"Auto-Shifted Syllabus Warnings"` showing `+2 Days` / `+4 Days` deltas, `"Approve & Notify Parents"`, `"Assign Substitute"` | New `/calendar` route (`PR 6A`) | Admin approves shift preview before publishing shifted dates to Parents |
| **Fees Management** (`node_16829222083215134678`) | Term KPI totals (`Collected`, `Due Within 7 Days`, `Overdue Balance`), status filter (`All`, `Paid`, `Due Soon`, `Overdue`), student fee ledger (`₹`, `REC-YYYY-NNNN`), `"Record Cash / UPI Payment"`, `"View Receipt"`, `"Remind Overdue"` | New `/fees` route (`PR 6D`) | Reminder button records audited fee-reminder notice without external SMS blast in v1 unless SMS adapter added |

### 1.2 Teacher Mobile Screens (`apps/mobile`)
| Stitch Screen | Key Observed UI Elements | Planned Mobile Route & PR | Backend Mapping |
| :--- | :--- | :--- | :--- |
| **Teacher — Syllabus Plan** (`node_5964652140043820687`) | Subject/section selector, Planned vs. Taught progress bar, Term summaries, `"Shifted +N Days"` badge, chapter/topic list, `"Mark Topic Taught Today"` | `/teacher/syllabus` (`PR 6A`) | Syllabus & calendar shift endpoints |
| **Teacher — Lesson Page** (`node_12953960478030990543`) | Lesson summary notes (`Shared` / `Edit`), suggested resources (`Approve` / `Skip`), `"Daily Lesson Quiz"` preview & `"Publish Quiz"` | `/teacher/lessons/:topicId` (`PR 6A` notes/resources; `PR 6C` lesson quiz) | Lesson notes, `learning_resources`, AI lesson summary, quiz publish |
| **Teacher — Homework & Submissions** (`node_7765526873491732705`) | Active homework cards (`34/40 Submitted`), `"Create New Homework"`, student submission list (`Submitted`, `Checked 5/5`, `Pending`), `"Check Photo & Grade"`, `"Send Gentle Reminder"` | `/teacher/homework` (`PR 6B`) | Homework assignment, submission inspect, grading, gentle reminder audit |
| **Teacher — Student Doubts** (`node_15124308267964017716`) | `"Needs Reply"` / `"Resolved"` doubt cards, student question text, `"Share Resource"`, reply compose with optional AI draft suggestion, `"Resolve"` | `/teacher/doubts` (`PR 6B`) | Doubt thread messages + teacher-only AI draft slot + `"Schedule Doubt Class"` note |
| **Teacher — Question Paper Builder** (`node_2097854640238415`) | Chapter selector, Total/Easy/Medium/Hard marks split, `"Generate Draft"`, question preview with `"Shuffle Questions"`, `"Approve & Send to Principal"` | `/teacher/question-papers` (`PR 6C`) | Question bank + AI paper draft + Admin/Principal approval workflow |
| **Teacher — Enter Marks** (`node_8542700488862264962`) | Assessment selector (`Unit Test 2`, `Max: 25`), progress counter (`36/40`), per-student numeric marks row (`Pass` / `Needs Help` / `Not Entered`), `"Save & Publish Marks"` | `/teacher/marks` (`PR 6C`) | Assessments & `student_marks` with version checks and audit log |

### 1.3 Parent Mobile Screens (`apps/mobile`)
| Stitch Screen | Key Observed UI Elements | Planned Mobile Route & PR | Backend Mapping |
| :--- | :--- | :--- | :--- |
| **Parent — Homework & Quiz** (`node_3004411541629596014`) | Due/Submitted/Checked homework rows + Daily Quiz latest score & weekly average trend | `/parent/academics` (`PR 6B` homework; `PR 6C` quiz trend) | Parent child homework + quiz summary endpoints |
| **Parent — Report Card** (`node_416568987638924945`) | Term overall percentage, subject score breakdown (`Strong`, `On Track`, `Needs Practice`), `"How You Can Help at Home"` tip, `"Message Class Teacher"` | `/parent/report-card` (`PR 6C`) | Published child assessment results + home activity note + concern link |
| **Parent — Fees & Receipts** (`node_8101113119448682184`) | Due invoices, Pay/Submit Reference action, Paid receipt list (`View Receipt #1042`) | `/parent/fees` (`PR 6D`) | Parent child fee ledger + printable receipt view |
| **Parent — Raise & Track Concern** (`node_6974875792216162721`) | Category chips (`Bus`, `Studies`, `Fees`, `Other`), text/attachment composer, ticket list (`#CON-112`, `In Progress`, `Resolved`) | `/parent/concerns` (`PR 6D`) | Parent concern tickets + timeline |
| **Parent — Trust Dashboard** (`node_15688530582027568040`) | Real promise scorecard (`3/4 Met`, unmet-first sorting): Attendance SLA, Syllabus pace, Homework turnaround, Doubt turnaround, Concern SLA | `/parent/trust` (`PR 6D`) | Computed Trust SLA evaluation against real school logs (`school_trust_slas`) |

### 1.4 Student Mobile Screens (`apps/mobile`)
| Stitch Screen | Key Observed UI Elements | Planned Mobile Route & PR | Backend Mapping |
| :--- | :--- | :--- | :--- |
| **Student — Learning Resources** (`node_12335447206503806517`) | Teacher-approved video/notes/guide cards (`Teacher Approved`, zero ads or unmoderated feeds) | `/student/resources` (`PR 6A`) | Approved `learning_resources` scoped to student's current section |
| **Student — Lesson Check** (`node_6338016071973472619`) | Lesson comprehension pulse (`Yes, I understood clearly`, `Partly, need 1 example`, `Need help with this topic`) + optional tricky note | `/student/lesson-check/:topicId` (`PR 6A`) | `lesson_checks` upsert per lesson |
| **Student — Submit Homework** (`node_10692816595687206342`) | Active homework instructions, due time, camera/gallery attachment list, `"Submit Homework"` | `/student/homework/:id` (`PR 6B`) | `homework_submissions` upload + submit |
| **Student — Ask a Doubt** (`node_7890882808149689201`) | Subject teacher selector, question text + optional image, `"Send Doubt"`, thread status (`Sent`, `Answered`, `Resolved`) | `/student/doubts` (`PR 6B`) | Student doubt threads & teacher replies |
| **Student — Daily Quiz** (`node_4870558605431678158`) | Step-by-step MCQ/fill-blank quiz card (`Q 2 of 5`), instant score upon final submit | `/student/quizzes/:id` (`PR 6C`) | Published `quizzes` + `quiz_attempts` auto-scoring |
| **Student — Results** (`node_4213392919507569452`) | Private term overall score, per-subject badges, `"Next Focus"` link into approved resources | `/student/results` (`PR 6C`) | Published child self-marks + resource recommendation |
| **Student — Study Mode** (`node_5892555726828658808`) | Distraction-free current task card, 25-minute countdown focus timer + hydration break reminder + optional AI study hint drawer | `/student/study-mode` (`PR 6C`) | Reads active homework/topic + `POST /student/study-hint` |

*Note on audio controls:* Stitch parent mockups include a `"Listen"` speaker button (`volume_up`) and a `"Record Voice Message"` button. In Phase 6, screen reader accessibility labels ship across all pages, while audio TTS/voice-note binary pipelines are kept behind clear open questions (Section 8) before storage provisioning.

---

## 2. Database Design (PostgreSQL 16 + SQLAlchemy 2 + Alembic)

### 2.1 Global Schema & Tenant-Isolation Rules (Consistent With Phases 2–3)
- Every table uses `UUID` primary keys (`gen_random_uuid()`), UTC `TIMESTAMPTZ` audit timestamps (`created_at`, `updated_at`), and `DATE` evaluated in `schools.timezone`.
- Every tenant-scoped table carries `school_id NOT NULL` plus a composite `UNIQUE (school_id, id)` target when referenced by child tables.
- Child tables enforce composite foreign keys `FOREIGN KEY (school_id, parent_fk_id) REFERENCES parent_table (school_id, id) ON DELETE RESTRICT`, preventing cross-school linking inside PostgreSQL itself.
- Section-bound academic tables (`section_subject_assignments`, `syllabus_chapters`, `homework_assignments`, `doubt_threads`, `quizzes`, `question_papers`, `assessments`) enforce `FOREIGN KEY (school_id, academic_year_id, section_id) REFERENCES sections (school_id, academic_year_id, id) ON DELETE RESTRICT` so records can never straddle academic years.
- Monetary values (`fee_structures`, `student_fee_invoices`, `fee_payments`) use integer **`BIGINT` paise** (`100` paise = `₹1`) with `CHECK (amount_paise > 0)` rather than floating-point numbers.
- Financial payment rows (`fee_payments`) and timeline histories (`concern_updates`, `audit_logs`) are **append-only** (protected by database grants/triggers; cancellations create reversal/void audit events rather than deleting payment rows).
- Alembic runs under `schoolsync_migrator`; runtime queries execute under `schoolsync_app` (non-owner, non-superuser).

---

### 2.2 New PostgreSQL Enums
1. `calendar_event_type`: `'HOLIDAY'`, `'PTM'`, `'TEACHER_LEAVE'`, `'EXAM_DAY'`
2. `syllabus_status`: `'PLANNED'`, `'IN_PROGRESS'`, `'COMPLETED'`, `'SHIFTED'`
3. `learning_resource_type`: `'VIDEO'`, `'NOTES'`, `'GUIDE'`
4. `resource_approval_status`: `'SUGGESTED'`, `'APPROVED'`, `'SKIPPED'`
5. `lesson_understanding_level`: `'UNDERSTOOD'`, `'PARTLY'`, `'NEEDS_HELP'`
6. `homework_status`: `'DRAFT'`, `'ACTIVE'`, `'CLOSED'`
7. `submission_status`: `'SUBMITTED'`, `'CHECKED'`
8. `doubt_status`: `'OPEN'`, `'ANSWERED'`, `'RESOLVED'`
9. `question_type`: `'MCQ'`, `'SHORT_ANSWER'`, `'FILL_BLANK'`, `'LONG_ANSWER'`
10. `question_difficulty`: `'EASY'`, `'MEDIUM'`, `'HARD'`
11. `quiz_type`: `'DAILY_QUIZ'`, `'LESSON_QUIZ'`
12. `publish_status`: `'DRAFT'`, `'PUBLISHED'`, `'LOCKED'`
13. `paper_approval_status`: `'DRAFT'`, `'SUBMITTED_FOR_APPROVAL'`, `'APPROVED'`, `'ARCHIVED'`
14. `assessment_type`: `'UNIT_TEST'`, `'TERM_EXAM'`, `'LAB'`
15. `fee_category`: `'TUITION'`, `'LAB'`, `'BUS'`, `'EXAM'`, `'OTHER'`
16. `invoice_status`: `'PENDING'`, `'DUE_SOON'`, `'PARTIAL'`, `'PAID'`, `'OVERDUE'`, `'WAIVED'`
17. `payment_mode`: `'CASH'`, `'UPI'`, `'CARD'`, `'BANK_TRANSFER'`
18. `concern_category`: `'BUS'`, `'STUDIES'`, `'FEES'`, `'OTHER'`
19. `concern_status`: `'OPEN'`, `'IN_PROGRESS'`, `'RESOLVED'`
20. `ai_task_type`: `'DOUBT_DRAFT'`, `'QUIZ_GENERATE'`, `'QUESTION_PAPER'`, `'LESSON_SUMMARY'`, `'STUDY_HINT'`

---

### 2.3 Table Specifications

#### Group A: Subjects, Auto-Shifting Syllabus Calendar & Resources (PR 6A)

##### `subjects`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Subject ID |
| `school_id` | `UUID` | `FK -> schools.id`, `NOT NULL` | Tenant boundary |
| `code` | `VARCHAR(24)` | `NOT NULL` (e.g. `SCI`, `MATH`, `MR`) | Short code |
| `name` | `VARCHAR(80)` | `NOT NULL` (e.g. `Science`, `Marathi`) | Subject display name |
| `is_active` | `BOOLEAN` | `NOT NULL`, default `TRUE` | Archive toggle |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- `uq_subjects_school_id`: `UNIQUE (school_id, id)`
- `uq_subjects_school_code`: `UNIQUE (school_id, code)`
- `uq_subjects_school_name`: `UNIQUE (school_id, name)`

##### `section_subject_assignments`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Assignment ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant boundary |
| `academic_year_id` | `UUID` | `NOT NULL` | Academic year |
| `section_id` | `UUID` | `NOT NULL` | Target section |
| `subject_id` | `UUID` | `NOT NULL` | Assigned subject |
| `teacher_id` | `UUID` | `NULL` *(allows explicit unassigned state)* | Subject teacher |
| `weekly_periods` | `SMALLINT` | `NOT NULL`, `CHECK (weekly_periods BETWEEN 1 AND 40)` | Planned periods per week |
| `is_active` | `BOOLEAN` | `NOT NULL`, default `TRUE` | Active mapping toggle |
| `assigned_by_id` | `UUID` | `NOT NULL` | School Admin actor |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- Composite FKs:
  - `(school_id, academic_year_id, section_id)` -> `sections (school_id, academic_year_id, id)`
  - `(school_id, subject_id)` -> `subjects (school_id, id)`
  - `(school_id, teacher_id)` -> `users (school_id, id)` *(validated in service as active `TEACHER`)*
- Partial unique index: `uq_sec_subj_active` on `(school_id, section_id, subject_id) WHERE is_active = true`.

##### `calendar_events`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Event ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `academic_year_id` | `UUID` | `NOT NULL` | Owning year |
| `event_date` | `DATE` | `NOT NULL` | Local calendar date |
| `event_type` | `calendar_event_type` | `NOT NULL` | Holiday, PTM, Leave, Exam |
| `title` | `VARCHAR(160)` | `NOT NULL` | Human description |
| `section_id` | `UUID` | `NULL` *(NULL = school-wide)* | Optional section scope |
| `teacher_id` | `UUID` | `NULL` *(set for TEACHER_LEAVE)* | Absent faculty member |
| `affects_syllabus` | `BOOLEAN` | `NOT NULL`, default `TRUE` | Triggers shift preview when true |
| `created_by_id` | `UUID` | `NOT NULL` | Admin creator |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- Composite FKs to `academic_years`, `sections` (when present), and `users`.
- Index: `(school_id, academic_year_id, event_date)`.

##### `syllabus_chapters`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Chapter ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `academic_year_id` | `UUID` | `NOT NULL` | Owning year |
| `section_id` | `UUID` | `NOT NULL` | Target section |
| `subject_id` | `UUID` | `NOT NULL` | Target subject |
| `term_label` | `VARCHAR(48)` | `NOT NULL` (e.g. `Term 1`, `Term 2`) | Term grouping |
| `sequence_no` | `SMALLINT` | `NOT NULL`, `CHECK (sequence_no > 0)` | Chapter ordering |
| `title` | `VARCHAR(160)` | `NOT NULL` | Chapter title |
| `planned_periods` | `SMALLINT` | `NOT NULL`, `CHECK (planned_periods > 0)` | Target period budget |
| `planned_start_date` | `DATE` | `NOT NULL` | Baseline start date |
| `planned_end_date` | `DATE` | `NOT NULL` | Baseline completion date |
| `shifted_end_date` | `DATE` | `NULL` | Recalculated realistic date |
| `pending_shift_days` | `SMALLINT` | `NOT NULL`, default `0` | Unapproved calendar delta |
| `approved_shift_days` | `SMALLINT` | `NOT NULL`, default `0` | Published calendar delta |
| `actual_completed_date` | `DATE` | `NULL` | Recorded finish date |
| `status` | `syllabus_status` | `NOT NULL`, default `'PLANNED'` | Chapter progress |
| `substitute_requested` | `BOOLEAN` | `NOT NULL`, default `FALSE` | Recovery workflow flag |
| `parent_notified_at` | `TIMESTAMPTZ` | `NULL` | Last parent shift publish time |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- `uq_syllabus_chapters_school_id`: `UNIQUE (school_id, id)`
- `uq_syllabus_chapters_order`: `UNIQUE (school_id, section_id, subject_id, sequence_no)`
- `ck_syllabus_chapter_dates`: `CHECK (planned_end_date >= planned_start_date)`

##### `syllabus_topics`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Topic / Lesson ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `chapter_id` | `UUID` | `NOT NULL` | Parent chapter |
| `sequence_no` | `SMALLINT` | `NOT NULL` | Order inside chapter |
| `title` | `VARCHAR(160)` | `NOT NULL` | Lesson title (e.g. `9.1 Contact Forces`) |
| `planned_date` | `DATE` | `NOT NULL` | Baseline scheduled date |
| `shifted_date` | `DATE` | `NULL` | Active shifted date |
| `taught_date` | `DATE` | `NULL` | Actual taught date |
| `periods_spent` | `SMALLINT` | `NOT NULL`, default `0` | Periods logged |
| `status` | `syllabus_status` | `NOT NULL`, default `'PLANNED'` | Topic state (`PLANNED`, `IN_PROGRESS`, `COMPLETED`, `SHIFTED`) |
| `summary_notes` | `TEXT` | `NULL` | Teacher lesson summary shown on Lesson Page |
| `summary_shared` | `BOOLEAN` | `NOT NULL`, default `FALSE` | Controls student visibility |
| `marked_by_id` | `UUID` | `NULL` | Teacher who marked taught |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- `uq_syllabus_topics_school_id`: `UNIQUE (school_id, id)`
- Composite FK: `(school_id, chapter_id)` -> `syllabus_chapters (school_id, id)`
- `uq_syllabus_topics_order`: `UNIQUE (school_id, chapter_id, sequence_no)`

##### `learning_resources`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Resource ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `chapter_id` | `UUID` | `NOT NULL` | Owning chapter |
| `topic_id` | `UUID` | `NULL` | Optional specific lesson |
| `resource_type` | `learning_resource_type` | `NOT NULL` | `VIDEO`, `NOTES`, `GUIDE` |
| `title` | `VARCHAR(160)` | `NOT NULL` | Resource title |
| `provider_label` | `VARCHAR(80)` | `NULL` (e.g. `DIKSHA NCERT`, `School Notes`) | Attribution badge |
| `duration_seconds` | `INTEGER` | `NULL` | Optional video duration |
| `content_url` | `VARCHAR(512)` | `NULL` | HTTPS curated link (validated allowlist/scheme) |
| `content_markdown` | `TEXT` | `NULL` | Notes/guide body |
| `approval_status` | `resource_approval_status` | `NOT NULL`, default `'SUGGESTED'` | Requires `APPROVED` for students |
| `ai_generated` | `BOOLEAN` | `NOT NULL`, default `FALSE` | Source provenance |
| `created_by_id` | `UUID` | `NOT NULL` | Creator / Teacher |
| `approved_by_id` | `UUID` | `NULL` | Approving Teacher |
| `approved_at` | `TIMESTAMPTZ` | `NULL` | Approval timestamp |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- `uq_learning_resources_school_id`: `UNIQUE (school_id, id)`
- Index: `(school_id, chapter_id, approval_status)`.

##### `lesson_checks`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Pulse response ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `topic_id` | `UUID` | `NOT NULL` | Target lesson |
| `student_id` | `UUID` | `NOT NULL` | Responding student |
| `understanding_level` | `lesson_understanding_level` | `NOT NULL` | `UNDERSTOOD`, `PARTLY`, `NEEDS_HELP` |
| `tricky_note` | `VARCHAR(500)` | `NULL` | Optional student feedback |
| `submitted_at` | `TIMESTAMPTZ` | `NOT NULL` | Latest submission time |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- `uq_lesson_checks_student_topic`: `UNIQUE (school_id, topic_id, student_id)`.

---

#### Group B: Homework, Submissions & Human-First Doubts (PR 6B)

##### `homework_assignments`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Assignment ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `academic_year_id` | `UUID` | `NOT NULL` | Owning year |
| `section_id` | `UUID` | `NOT NULL` | Target section |
| `subject_id` | `UUID` | `NOT NULL` | Target subject |
| `chapter_id` | `UUID` | `NULL` | Linked syllabus chapter |
| `title` | `VARCHAR(160)` | `NOT NULL` | Homework title |
| `instructions` | `TEXT` | `NOT NULL` | Task prompt |
| `due_at` | `TIMESTAMPTZ` | `NOT NULL` | Deadline in UTC |
| `max_marks` | `SMALLINT` | `NULL`, `CHECK (max_marks IS NULL OR max_marks > 0)` | Optional points |
| `status` | `homework_status` | `NOT NULL`, default `'ACTIVE'` | Lifecycle status |
| `created_by_id` | `UUID` | `NOT NULL` | Assigning Teacher |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- `uq_homework_school_id`: `UNIQUE (school_id, id)`
- Index: `(school_id, section_id, status, due_at DESC)`.

##### `homework_submissions`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Submission ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `assignment_id` | `UUID` | `NOT NULL` | Parent homework |
| `student_id` | `UUID` | `NOT NULL` | Submitting student |
| `status` | `submission_status` | `NOT NULL`, default `'SUBMITTED'` | `SUBMITTED` or `CHECKED` |
| `note_text` | `VARCHAR(1000)` | `NULL` | Student note |
| `attachment_keys` | `JSONB` | `NOT NULL`, default `'[]'` | Storage keys + MIME + size metadata |
| `score` | `SMALLINT` | `NULL`, `CHECK (score IS NULL OR score >= 0)` | Graded score |
| `teacher_feedback` | `VARCHAR(1000)` | `NULL` | Teacher feedback |
| `submitted_at` | `TIMESTAMPTZ` | `NOT NULL` | Submission timestamp (used for SLA) |
| `checked_at` | `TIMESTAMPTZ` | `NULL` | Grading timestamp (used for SLA) |
| `checked_by_id` | `UUID` | `NULL` | Checking Teacher |
| `reminder_sent_at` | `TIMESTAMPTZ` | `NULL` | Gentle reminder audit timestamp |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- `uq_homework_submission_student`: `UNIQUE (school_id, assignment_id, student_id)`

##### `doubt_threads`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Thread ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `academic_year_id` | `UUID` | `NOT NULL` | Owning year |
| `section_id` | `UUID` | `NOT NULL` | Student section |
| `subject_id` | `UUID` | `NOT NULL` | Target subject |
| `chapter_id` | `UUID` | `NULL` | Optional chapter |
| `student_id` | `UUID` | `NOT NULL` | Asking student |
| `assigned_teacher_id` | `UUID` | `NULL` | Target subject teacher |
| `question_text` | `TEXT` | `NOT NULL` | Student doubt text |
| `attachment_key` | `VARCHAR(256)` | `NULL` | Optional notebook image key |
| `status` | `doubt_status` | `NOT NULL`, default `'OPEN'` | `OPEN -> ANSWERED -> RESOLVED` |
| `ai_draft_suggestion` | `TEXT` | `NULL` | **Teacher-only** unapproved draft preview |
| `ai_draft_generated_at` | `TIMESTAMPTZ` | `NULL` | AI Gateway trace timestamp |
| `first_answered_at` | `TIMESTAMPTZ` | `NULL` | Used for Trust SLA metrics |
| `resolved_at` | `TIMESTAMPTZ` | `NULL` | Closure timestamp |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- `uq_doubt_threads_school_id`: `UNIQUE (school_id, id)`
- Index: `(school_id, section_id, status, created_at DESC)` and `(school_id, student_id, created_at DESC)`.

##### `doubt_messages`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Message ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `thread_id` | `UUID` | `NOT NULL` | Parent doubt thread |
| `sender_user_id` | `UUID` | `NOT NULL` | Human sender (`TEACHER` or `STUDENT`) |
| `sender_role` | `VARCHAR(24)` | `NOT NULL` | Role at time of send |
| `body_text` | `TEXT` | `NOT NULL` | Human-reviewed message text |
| `shared_resource_id` | `UUID` | `NULL` | Optional approved `learning_resources` attachment |
| `ai_assisted_edit` | `BOOLEAN` | `NOT NULL`, default `FALSE` | True only if Teacher used and approved AI draft |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL` | Creation timestamp (append-only) |
- Composite FK: `(school_id, thread_id)` -> `doubt_threads (school_id, id)`
- Composite FK: `(school_id, shared_resource_id)` -> `learning_resources (school_id, id)`

---

#### Group C: Question Bank, Quizzes, Question Papers, Marks & Report Cards (PR 6C)

##### `question_bank_items`
| Column | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | Question ID |
| `school_id` | `UUID` | `NOT NULL` | Tenant scope |
| `class_id` | `UUID` | `NOT NULL` | Target grade/class |
| `subject_id` | `UUID` | `NOT NULL` | Subject |
| `chapter_id` | `UUID` | `NULL` | Optional chapter |
| `question_type` | `question_type` | `NOT NULL` | `MCQ`, `SHORT_ANSWER`, `FILL_BLANK`, `LONG_ANSWER` |
| `difficulty` | `question_difficulty` | `NOT NULL` | `EASY`, `MEDIUM`, `HARD` |
| `marks` | `SMALLINT` | `NOT NULL`, `CHECK (marks > 0)` | Default marks weight |
| `prompt_text` | `TEXT` | `NOT NULL` | Question stem |
| `options_json` | `JSONB` | `NULL` | MCQ options array (`[{"key":"A","text":"..."}]`) |
| `correct_answer_json` | `JSONB` | `NULL` | Canonical answer key (redacted until quiz submitted) |
| `explanation_text` | `TEXT` | `NULL` | Post-submission feedback |
| `ai_generated` | `BOOLEAN` | `NOT NULL`, default `FALSE` | AI provenance flag |
| `human_verified` | `BOOLEAN` | `NOT NULL`, default `TRUE` | `FALSE` on raw AI drafts until Teacher edits/approves |
| `created_by_id` | `UUID` | `NOT NULL` | Teacher / creator |
| `verified_by_id` | `UUID` | `NULL` | Verifying Teacher |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Audit timestamps |
- `uq_question_bank_school_id`: `UNIQUE (school_id, id)`
- Index: `(school_id, class_id, subject_id, difficulty, human_verified)`.

##### `quizzes` & `quiz_questions` & `quiz_attempts`
- `quizzes`: `id`, `school_id`, `academic_year_id`, `section_id`, `subject_id`, `topic_id` nullable, `title` (`VARCHAR(160)`), `quiz_type` (`DAILY_QUIZ` / `LESSON_QUIZ`), `quiz_date` (`DATE`), `status` (`publish_status`), `created_by_id`, `published_at`, timestamps.
- `quiz_questions`: `(school_id, quiz_id, question_id)` composite FKs + `sequence_no`, `marks_override` nullable (`UNIQUE (school_id, quiz_id, sequence_no)` and `UNIQUE (school_id, quiz_id, question_id)`).
- `quiz_attempts`: `(school_id, quiz_id, student_id)` composite FKs, `answers_json` (`JSONB`), `auto_score` (`NUMERIC(6,2)`), `max_score` (`NUMERIC(6,2)`), `status` (`IN_PROGRESS` / `SUBMITTED`), `submitted_at`, `client_request_id` nullable (`UNIQUE (school_id, quiz_id, student_id)`).

##### `question_papers` & `question_paper_items`
- `question_papers`: `id`, `school_id`, `academic_year_id`, `section_id`, `subject_id`, `title`, `total_marks`, `easy_marks`, `medium_marks`, `hard_marks`, `status` (`paper_approval_status`), `ai_assisted`, `created_by_id`, `reviewed_by_id` nullable, `reviewed_at` nullable, `review_note` nullable, timestamps. Check: `easy_marks + medium_marks + hard_marks = total_marks AND total_marks > 0`.
- `question_paper_items`: `(school_id, paper_id, question_id)`, `sequence_no`, `marks` (`> 0`).

##### `assessments` & `student_marks`
- `assessments`: `id`, `school_id`, `academic_year_id`, `section_id`, `subject_id`, `term_label` (`Term 1`, `Term 2`), `name` (`Unit Test 2`), `assessment_type` (`assessment_type`), `assessment_date` (`DATE`), `max_marks` (`NUMERIC(6,2) > 0`), `pass_marks` (`NUMERIC(6,2) >= 0`), `status` (`publish_status`), `created_by_id`, `published_by_id` nullable, `published_at` nullable, `version` (`INT NOT NULL DEFAULT 1`), timestamps.
  - `uq_assessments_school_id`: `UNIQUE (school_id, id)`
  - `uq_assessments_name`: `UNIQUE (school_id, academic_year_id, section_id, subject_id, name)`
- `student_marks`: `id`, `school_id`, `assessment_id`, `student_id`, `marks_obtained` (`NUMERIC(6,2)` nullable when `is_absent = true`), `is_absent` (`BOOLEAN NOT NULL DEFAULT FALSE`), `remarks` (`VARCHAR(300)`), `entered_by_id`, `updated_by_id`, `version` (`INT NOT NULL DEFAULT 1`), timestamps.
  - Composite FKs to `assessments (school_id, id)` and `users`.
  - `uq_student_marks_unique`: `UNIQUE (school_id, assessment_id, student_id)`
  - `ck_student_marks_absent_or_score`: `CHECK ((is_absent = true AND marks_obtained IS NULL) OR (is_absent = false AND marks_obtained >= 0))` (upper bound `<= assessments.max_marks` enforced in service under `FOR UPDATE`).
- `report_card_notes`: Optional teacher home-activity guidance attached per `(school_id, academic_year_id, student_id, term_label)` (`help_at_home_tip`, `strength_label`, `author_teacher_id`) backing `"How You Can Help at Home"` on Stitch `Parent — Report Card`.

---

#### Group D: Fees, Concerns & Bharosa Trust Dashboard SLAs (PR 6D)

##### `fee_structures`
- `id`, `school_id`, `academic_year_id`, `class_id` nullable (`NULL = school-wide`), `title` (`Term 2 School Fee`, `Bus Fee January`), `category` (`fee_category`), `amount_paise` (`BIGINT NOT NULL CHECK (amount_paise > 0)`), `due_date` (`DATE`), `is_active`, `created_by_id`, timestamps.

##### `student_fee_invoices`
- `id`, `school_id`, `academic_year_id`, `student_id`, `fee_structure_id`, `title`, `amount_paise`, `paid_paise` (`BIGINT NOT NULL DEFAULT 0`), `due_date` (`DATE`), `status` (`invoice_status`), `last_reminded_at` nullable, `version` (`INT NOT NULL DEFAULT 1`), timestamps.
- `uq_fee_invoices_school_id`: `UNIQUE (school_id, id)`
- `uq_fee_invoices_student_structure`: `UNIQUE (school_id, student_id, fee_structure_id)`
- `ck_fee_invoices_amounts`: `CHECK (paid_paise >= 0 AND paid_paise <= amount_paise)`

##### `fee_payments` (Append-Only Financial Ledger)
- `id`, `school_id`, `invoice_id`, `student_id`, `amount_paise` (`BIGINT NOT NULL CHECK (amount_paise > 0)`), `payment_mode` (`payment_mode`), `receipt_number` (`VARCHAR(40)` `NOT NULL`), `external_reference` nullable (`VARCHAR(128)`), `notes` nullable, `recorded_by_id`, `paid_at` (`TIMESTAMPTZ`), `client_request_id` (`VARCHAR(64)`), `created_at`.
- `uq_fee_payments_receipt`: `UNIQUE (school_id, receipt_number)`
- `uq_fee_payments_idempotency`: `UNIQUE (school_id, client_request_id) WHERE client_request_id IS NOT NULL`

##### `parent_concerns` & `concern_updates`
- `parent_concerns`: `id`, `school_id`, `student_id`, `raised_by_parent_id`, `ticket_code` (`VARCHAR(24)`), `category` (`concern_category`), `subject` (`VARCHAR(160)`), `message_text` (`TEXT`), `attachment_key` nullable, `status` (`concern_status` default `'OPEN'`), `assigned_to_user_id` nullable, `sla_due_at` (`TIMESTAMPTZ`), `first_responded_at` nullable, `resolved_at` nullable, `resolution_summary` nullable, `version` (`INT NOT NULL DEFAULT 1`), timestamps.
  - Composite FK `(school_id, raised_by_parent_id, student_id)` -> `parent_students (school_id, parent_id, student_id)` (`ON DELETE RESTRICT`) ensuring only linked parents file concerns for their child.
  - `uq_concerns_school_ticket`: `UNIQUE (school_id, ticket_code)`
- `concern_updates` (append-only): `id`, `school_id`, `concern_id`, `actor_user_id`, `actor_role`, `status_snapshot`, `note_text`, `created_at`.

##### `school_trust_slas`
- `id`, `school_id`, `academic_year_id`, `metric_key` (`VARCHAR(48)`), `display_title` (`VARCHAR(120)`), `target_value` (`VARCHAR(64)`), `is_enabled` (`BOOLEAN DEFAULT TRUE`), `updated_by_id`, timestamps.
- `uq_school_trust_sla_metric`: `UNIQUE (school_id, academic_year_id, metric_key)`.

##### `ai_generation_logs`
- `id`, `school_id`, `actor_user_id`, `actor_role`, `task_type` (`ai_task_type`), `provider_name` (`VARCHAR(32)`), `model_name` (`VARCHAR(64)`), `status` (`SUCCESS` / `FALLBACK` / `REJECTED`), `latency_ms` (`INTEGER`), `pii_stripped_fields` (`INTEGER`), `request_id` (`VARCHAR(64)`), `created_at`.
- Strictly **never stores student names, admission numbers, phone numbers, emails, card codes, or raw student prompt strings containing PII**.

---

## 3. Roles & Permission Matrix

| Capability | `SCHOOL_ADMIN` | Assigned `TEACHER` | Linked `PARENT` | Consented `STUDENT` |
| :--- | :--- | :--- | :--- | :--- |
| Manage Subjects & Section Subject Teachers | Full CRUD (`404` cross-school) | Read own assignments | Read child's subject faculty | Read own section subjects |
| Calendar Events & Syllabus Shift Approval | Full CRUD + Approve/Publish | Read + Mark topics taught + Submit shift | Read published child syllabus speed | Read own section topics & notes |
| Learning Resources (`APPROVE` / `SKIP`) | Audit / Read | Create, AI summary draft, Approve/Skip | Read approved chapter links | Read **`APPROVED` only** |
| Lesson Check Pulse | Aggregate school stats | View section aggregate & tricky notes | Not exposed (student feedback) | Upsert own pulse per topic |
| Homework & Submissions | Read school reports | Create, view section submissions, Grade (`score` + feedback) | Read child due/submitted/checked status | View active homework, Upload & Submit own |
| Student Doubts | Escalated audit read | View assigned/section doubts, request **AI draft**, Reply, Resolve | View child doubt status summary | Create doubt, view **teacher human replies** only |
| Question Bank & Question Papers | Review & Approve/Reject submitted papers | Create, AI draft/generate (`human_verified=false`), Verify, Submit paper | Not exposed (`403`) | Never exposed directly (`403`) |
| Daily / Lesson Quizzes | Read summary | Create, AI draft questions, Verify, Publish quiz | View child scores & average trend | Take `PUBLISHED` quizzes, view own score + explanation **after submit** |
| Assessments & Marks Entry | Override locked marks (with reason) | Enter & publish marks for assigned subjects/sections | View `PUBLISHED` child Report Card + home tip | View own `PUBLISHED` Results (no peer ranks) |
| Fees Structures, Invoices & Receipts | Create structures, generate invoices, record payments (`CASH`/`UPI`/`CARD`), reminders | No access (`403`) | View own linked child's invoices & receipts | No access (`403`) |
| Parent Concerns (`CON-...`) | View all, Assign staff, Update & Resolve | View & reply to assigned concerns only | Raise & view own child's concerns | No access (`403`) |
| Trust Dashboard SLA Metrics | Configure SLA targets & review compliance | View own teaching SLA status | View computed child-scoped Trust SLA metrics | No access (`403`) |

*Unassigned Teacher Isolation:* Teachers receive `403 TEACHER_NOT_ASSIGNED_TO_SECTION` for sections where they hold neither an active `teacher_section_assignment` nor an active `section_subject_assignment` for that subject, and `404` on cross-school IDs.

*Student Consent Isolation:* All Student Phase 6 endpoints enforce `DATA_PROCESSING` consent via active `ParentStudent` evaluation (`403 CONSENT_REQUIRED`), triggering immediate mobile session wipe on revocation.

---

## 4. Plug-and-Play AI Gateway (`apps/api/app/services/ai_gateway.py`)

### 4.1 Configuration (`apps/api/app/core/config.py`)
```python
ai_provider: Literal["mock", "custom_llm"] = "mock"
custom_llm_url: str | None = None
custom_llm_api_key: SecretStr | None = None
custom_llm_model: str = "qwen2.5:7b-instruct"
ai_request_timeout_seconds: int = Field(default=20, gt=0, le=120)
```
- Startup validation requires `custom_llm_url` when `AI_PROVIDER=custom_llm`, blocks non-HTTPS URLs in `APP_ENV=production` (SSRF / cleartext guard), and prevents startup crashes cleanly when `AI_PROVIDER=mock` (the default).
- Add placeholders to `apps/api/.env.example`; never log `custom_llm_api_key`.

### 4.2 Abstract Provider Interface & Strict Schemas
`AIGatewayProvider` defines five strict async/sync domain methods returning validated Pydantic v2 schemas:

| Method | Input Schema (PII-Stripped) | Strict Structured Output Schema | Primary Consumer |
| :--- | :--- | :--- | :--- |
| `draft_doubt_answer` | `grade_level`, `subject_name`, `chapter_title`, `lesson_summary`, `sanitized_question` | `draft_answer: str`, `explanation_steps: list[str]`, `suggested_keywords: list[str]`, `requires_teacher_review: Literal[True]` | Teacher Doubts drawer (`POST /teacher/doubts/{id}/ai-draft`) |
| `generate_quiz_questions` | `grade_level`, `subject_name`, `chapter_title`, `question_count`, `difficulty_mix`, `question_types` | `items: list[GeneratedQuestionItem]` (`prompt`, `options`, `correct_key`, `explanation`, `difficulty`, `human_verified: Literal[False]`) | Teacher Quiz / Bank generator (`POST /teacher/quizzes/ai-generate`) |
| `build_question_paper` | `grade_level`, `subject_name`, `chapter_titles`, `total_marks`, `easy_marks`, `medium_marks`, `hard_marks`, `available_bank_items` | `selected_items: list[PaperItemSelection]`, `supplemental_drafts: list[GeneratedQuestionItem]`, `total_marks: int` | Teacher Question Paper Builder (`POST /teacher/question-papers/ai-draft`) |
| `summarize_lesson` | `grade_level`, `subject_name`, `chapter_title`, `topic_title`, `raw_outline` | `key_concepts: list[str]`, `simple_summary: str`, `real_world_example: str`, `check_prompt: str` | Teacher Lesson Page (`POST /teacher/topics/{id}/ai-summary`) |
| `generate_study_hint` | `grade_level`, `subject_name`, `chapter_title`, `sanitized_task_title` | `socratic_hint: str`, `steps: list[str]`, `disclaimer: str` | Student Study Mode (`POST /student/study-mode/hint`) |

### 4.3 `MockAIProvider` vs. `CustomLLMProvider`
- **`MockAIProvider` (`AI_PROVIDER=mock`, default):** Returns deterministic, schema-valid curriculum examples referencing the supplied grade, subject, and chapter/topic with zero network calls. Allows UI workflows, loading indicators, error handling, `"Approve & Save"` verification flags, and `ai_generation_logs` auditing to work end to end in development and CI.
- **`CustomLLMProvider` (`AI_PROVIDER=custom_llm`):** Posts sanitized prompts with JSON-schema response instructions to `{CUSTOM_LLM_URL}/v1/chat/completions` (compatible with OpenAI-API servers such as vLLM or Ollama) with Bearer key, explicit timeout, strict Pydantic validation on the model output, and clean `503 AI_PROVIDER_UNAVAILABLE` error envelope on network/schema failures so UI falls back to manual authoring seamlessly.

### 4.4 Privacy & Safety Rules (Mandatory)
1. **PII Stripping Gateway (`sanitize_prompt_inputs`):** Before calling any `AIGatewayProvider`, strip user names, parent names, admission numbers, emails, phone numbers, and card codes (regex + allowlisted metadata fields only) and record `pii_stripped_fields` in `ai_generation_logs`.
2. **Human Verification Gate:** Every AI-generated question (`human_verified = false`), lesson summary, and doubt draft requires explicit Teacher review and submission before Students or Parents can see it on Quizzes, Question Papers, Resources, or Doubt replies.
3. **Clear Labeling on Student Study Hints:** `generate_study_hint` in Student Study Mode only returns Socratic step hints (never homework answers verbatim), respects `DATA_PROCESSING` consent, and carries a fixed disclaimer badge in the UI.

---

## 5. FastAPI API Contracts (Paginated, Audited, Versioned)

### 5.1 Academic Structure, Syllabus & Lessons (PR 6A)
| Method & Path | Role | Purpose / Contract |
| :--- | :--- | :--- |
| `GET/POST /api/v1/school/subjects`, `PATCH /api/v1/school/subjects/{id}` | `SCHOOL_ADMIN` | Subject CRUD (paginated `limit`/`offset`, audited) |
| `GET/PUT /api/v1/school/sections/{section_id}/subjects` | `SCHOOL_ADMIN` | Assign subject teacher & weekly periods (`409` on inactive class/teacher) |
| `GET/POST/DELETE /api/v1/school/calendar/events` | `SCHOOL_ADMIN` | Add holiday / PTM / teacher leave; returns shift preview list |
| `POST /api/v1/school/syllabus/shifts/approve` | `SCHOOL_ADMIN` | Commits `pending_shift_days` into `shifted_end_date` / `shifted_date` & sets `parent_notified_at` |
| `GET /api/v1/teacher/sections/{id}/syllabus` | `TEACHER` | Subject/chapter/topic plan (`planned_date`, `shifted_date`, `status`, progress %) |
| `POST /api/v1/teacher/topics/{topic_id}/mark-taught` | `TEACHER` | Marks topic taught on school local date (`<= today`), recalculates completion |
| `PATCH /api/v1/teacher/topics/{topic_id}/notes` | `TEACHER` | Updates `summary_notes` & `summary_shared` |
| `POST /api/v1/teacher/topics/{topic_id}/ai-summary` | `TEACHER` | Invokes `AIGatewayProvider.summarize_lesson` for editable draft |
| `GET /api/v1/teacher/chapters/{id}/resources`, `POST .../resources`, `PATCH /api/v1/teacher/resources/{id}` | `TEACHER` | Create / `APPROVE` / `SKIP` curated learning resources |
| `GET /api/v1/student/resources` | `STUDENT` | Paginated `APPROVED` resources for student's active section |
| `PUT /api/v1/student/topics/{topic_id}/lesson-check` | `STUDENT` | Submits/updates `UNDERSTOOD` / `PARTLY` / `NEEDS_HELP` + optional note |

### 5.2 Homework & Doubts (PR 6B)
| Method & Path | Role | Purpose / Contract |
| :--- | :--- | :--- |
| `GET/POST /api/v1/teacher/sections/{id}/homework`, `PATCH /api/v1/teacher/homework/{id}` | `TEACHER` | List paginated homework (`submitted_count`/`enrolled_count`), create/close |
| `GET /api/v1/teacher/homework/{id}/submissions` | `TEACHER` | Student submissions (`SUBMITTED`, `CHECKED`, `PENDING`) scoped cleanly to enrolled roster |
| `PATCH /api/v1/teacher/homework-submissions/{id}/grade` | `TEACHER` | Records `score` (`<= max_marks`), `teacher_feedback`, `status='CHECKED'` |
| `POST /api/v1/teacher/homework/{id}/remind/{student_id}` | `TEACHER` | Logs gentle reminder timestamp & `AuditLog` |
| `GET /api/v1/student/homework`, `POST /api/v1/student/homework/{id}/submit` | `STUDENT` | Lists active homework & submits note + validated attachment keys |
| `GET /api/v1/parent/children/{id}/academics` | `PARENT` | Paginated child homework status (`Due`, `Submitted`, `Checked score`) + later quiz summary |
| `GET /api/v1/teacher/doubts`, `POST /api/v1/teacher/doubts/{id}/ai-draft`, `POST /api/v1/teacher/doubts/{id}/reply`, `POST /api/v1/teacher/doubts/{id}/resolve` | `TEACHER` | Doubt queue, **teacher-only** AI draft generator, human reply with optional resource share, resolve |
| `GET/POST /api/v1/student/doubts`, `GET /api/v1/student/doubts/{id}` | `STUDENT` | Create doubt, view own thread & human teacher replies (**never** returns `ai_draft_suggestion`) |

### 5.3 Question Bank, Quizzes, Question Papers & Marks (PR 6C)
| Method & Path | Role | Purpose / Contract |
| :--- | :--- | :--- |
| `GET/POST /api/v1/teacher/question-bank` | `TEACHER` | Filterable question bank (`human_verified`, chapter, difficulty) |
| `POST /api/v1/teacher/quizzes`, `POST .../quizzes/ai-generate`, `POST /api/v1/teacher/quizzes/{id}/publish` | `TEACHER` | Build quiz, AI-draft questions (`human_verified=false`), publish after teacher verification |
| `GET/POST /api/v1/teacher/question-papers`, `POST .../question-papers/ai-draft`, `POST .../question-papers/{id}/submit` | `TEACHER` | Assemble difficulty-weighted paper, AI supplement, submit for admin review |
| `POST /api/v1/school/question-papers/{id}/review` | `SCHOOL_ADMIN` | Approve or return question paper |
| `GET/POST /api/v1/teacher/assessments`, `PUT /api/v1/teacher/assessments/{id}/marks`, `POST .../publish` | `TEACHER` | Create assessment, bulk save marks with `expected_version` (`409` on race), publish |
| `POST /api/v1/school/assessments/{id}/override-marks` | `SCHOOL_ADMIN` | Audited post-publish marks correction with mandatory reason (`>= 3` chars) |
| `GET /api/v1/student/quizzes/{id}`, `POST /api/v1/student/quizzes/{id}/submit` | `STUDENT` | Read questions (`correct_answer_json` omitted!), idempotent auto-scoring submit |
| `GET /api/v1/student/results`, `POST /api/v1/student/study-mode/hint` | `STUDENT` | Published results + Study Mode Socratic AI hint |
| `GET /api/v1/parent/children/{id}/report-card` | `PARENT` | Published assessment summary + subject breakdown + `help_at_home_tip` |

### 5.4 Fees, Concerns & Trust SLA Dashboard (PR 6D)
| Method & Path | Role | Purpose / Contract |
| :--- | :--- | :--- |
| `GET/POST /api/v1/school/fee-structures`, `POST /api/v1/school/fee-structures/{id}/generate-invoices` | `SCHOOL_ADMIN` | Define class/school fees (integer paise) and issue section/class invoices |
| `GET /api/v1/school/fee-ledger`, `POST /api/v1/school/fee-invoices/{id}/payments`, `POST .../remind` | `SCHOOL_ADMIN` | Filter ledger (`PAID`/`DUE_SOON`/`OVERDUE`), record idempotent payment (`409` on overpayment), generate unique `REC-YYYY-NNNN` |
| `GET /api/v1/parent/children/{id}/fees`, `GET /api/v1/parent/fee-payments/{id}/receipt` | `PARENT` | Linked child fee ledger & itemized receipt payload |
| `GET/POST /api/v1/parent/children/{id}/concerns`, `GET /api/v1/parent/concerns/{id}` | `PARENT` | Raise & track child concerns with computed `sla_due_at` |
| `GET /api/v1/school/concerns`, `PATCH /api/v1/school/concerns/{id}` | `SCHOOL_ADMIN` / Assigned `TEACHER` | Assign, respond, transition status (`OPEN -> IN_PROGRESS -> RESOLVED`) with `expected_version` |
| `GET/PUT /api/v1/school/trust-slas` | `SCHOOL_ADMIN` | Configure school SLA policy thresholds |
| `GET /api/v1/parent/children/{id}/trust-dashboard` | `PARENT` | Real computed SLA scorecard (`Met` / `Delayed` %, sorting unmet items first) derived strictly from Attendance, Syllabus, Homework, Doubt, and Concern logs |

---

## 6. Localization Readiness (`apps/mobile`)

- All new UI labels, tabs, validation messages, status badges, and dialog copy MUST use `AppLocalizations` keys added to `app_en.arb` alongside updated draft translations in `app_hi.arb` and `app_mr.arb` registered in `LocaleRegistry`.
- Dynamic user-entered strings (teacher homework instructions, lesson summary notes, doubt replies, concern messages, notice descriptions) are wrapped cleanly behind a lightweight `DynamicTextTranslator` interface:
  ```dart
  abstract interface class DynamicTextTranslator {
    Future<TranslatedTextResult> translateIfNeeded({
      required String text,
      required String targetLanguageCode,
    });
  }
  ```
  - PR 6A–6D ship `PassThroughDynamicTextTranslator` (zero external runtime network calls) so widgets cleanly reserve `"Translate"` / `"Show original"` slots without blocking on ML model downloads.
  - A future on-device `MlKitDynamicTextTranslator` (`google_mlkit_translation`) swaps behind the same provider without sending student or teacher text to third-party cloud APIs.

---

## 7. Incremental PR Split & Testing Strategy

Each PR delivers backend schema + API + UI + unit/widget/PostgreSQL security tests together cleanly on small reviewable branches:

1. **PR 6A (`feature/phase6a-ai-gateway-syllabus`) — AI Gateway + Subjects, Calendar Shifts, Lessons & Resources:**
   - Alembic migration `0004`: `subjects`, `section_subject_assignments`, `calendar_events`, `syllabus_chapters`, `syllabus_topics`, `learning_resources`, `lesson_checks`, `ai_generation_logs`.
   - `ai_gateway.py` (`MockAIProvider` + `CustomLLMProvider` scaffold + `strip_pii` tests).
   - Admin Web `/classes` (subject mapping) & `/calendar` (holidays/leaves + syllabus shift publish); Mobile Teacher Syllabus Plan & Lesson Page; Student Learning Resources & Lesson Check + ARB keys.
   - Tests: cross-school & unassigned-teacher checks, shift recalculation math, non-approved resource hidden from students, PII-stripper tests, Flutter widget tests.

2. **PR 6B (`feature/phase6b-homework-doubts`) — Homework, Submissions, Student Doubts & Parent Academics:**
   - Alembic migration `0005`: `homework_assignments`, `homework_submissions`, `doubt_threads`, `doubt_messages`.
   - Attachment metadata/MIME/size validator; Student & Teacher endpoints ensuring `ai_draft_suggestion` is strictly omitted from Student & Parent serializers.
   - Mobile Teacher Homework & Student Doubts (AI draft button), Student Submit Homework & Ask a Doubt, Parent Homework view + ARB keys.
   - Tests: cross-section homework IDOR checks, `ai_draft_suggestion` redaction proof on student/parent responses, student `403 CONSENT_REQUIRED`, Flutter widget tests.

3. **PR 6C (`feature/phase6c-quizzes-marks-results`) — Question Bank, Quizzes, Question Papers, Marks Entry, Report Cards & Study Mode:**
   - Alembic migration `0006`: `question_bank_items`, `quizzes`, `quiz_questions`, `quiz_attempts`, `question_papers`, `question_paper_items`, `assessments`, `student_marks`, `report_card_notes`.
   - Quiz answer-key redaction prior to submission; `expected_version` optimistic locking + audit on marks; `human_verified=false` guard on AI-generated quiz/paper items.
   - Mobile Teacher Question Paper Builder & Enter Marks; Student Daily Quiz, Results & Study Mode (25-minute timer + Socratic hint); Parent Report Card & Quiz summary + ARB keys.
   - Tests: answer-key non-leak test, marks bounds & concurrent `409` optimistic-lock test, cross-child report-card IDOR test, Flutter widget tests.

4. **PR 6D (`feature/phase6d-fees-concerns-trust`) — Fees & Receipts, Concerns & Bharosa Trust Dashboard SLA:**
   - Alembic migration `0007`: `fee_structures`, `student_fee_invoices`, `fee_payments`, `parent_concerns`, `concern_updates`, `school_trust_slas`.
   - Integer-paise checks, `fee_payments` append-only immutability triggers (`schoolsync_app` cannot `UPDATE`/`DELETE` receipts), Trust SLA computation engine backed by real database timestamps.
   - Admin Web `/fees` & Concerns console; Mobile Parent Fees & Receipts, Raise & Track Concern, and Trust Dashboard SLA + ARB keys.
   - Tests: negative/overpayment rejection, receipt immutability trigger proof, parent-child ownership isolation on receipts & concerns, SLA calculation accuracy tests, Flutter/Web E2E updates.

---

## 8. Open Questions Requiring Approval Before PR 6A

1. **Homework & Concern Attachment Storage (`PR 6B` / `6D`):** Should v1 store validated student homework photos and concern attachments on the API host/Docker volume served via authenticated FastAPI endpoints (`max 5 MB`, JPEG/PNG/PDF), or require S3/MinIO object storage from the start? *(Recommended: local volume storage behind an `AttachmentStorageAdapter` interface so S3/MinIO can swap in later.)*
2. **Syllabus Shift Publish Behavior (`PR 6A`):** When School Admin adds a holiday or teacher leave, should syllabus target dates enter a **pending shift preview** waiting for `"Approve & Notify Parents"`, or immediately update what parents see? *(Recommended: pending shift preview + explicit approval to prevent noisy updates while admins edit the calendar.)*
3. **Report Card Publication Timing (`PR 6C`):** Should parents and students see subject scores as soon as a Teacher publishes each individual `assessment`, or only after School Admin / Class Teacher marks an entire Term Report Card published? *(Recommended: per-assessment `PUBLISHED` status with optional Term lock by Class Teacher/Admin.)*
4. **Online Fee Payments (`PR 6D`):** Should v1 `Parent — Fees & Receipts` show `"Pay at school / UPI instructions"` and display digital receipts for payments recorded by School Admin in `Fees Management`, deferring live Razorpay/Cashfree webhook settlement to a follow-up integration PR? *(Recommended: yes, manual Cash/UPI/Card receipt ledger first so there are zero unverified payment states.)*
5. **Voice Concerns & Audio Listen (`PR 6D`):** Stitch includes `"Record Voice Message"` on Concerns and `"Listen"` audio playback on Parent screens. Should Phase 6 ship text + photo attachments cleanly in `6B`/`6D` alongside full screen-reader accessibility labels and defer binary audio recording/TTS until storage quotas and STT/TTS adapters are decided? *(Recommended: yes, text + image first.)*
6. **Student Study Mode AI Hint Gating (`PR 6C`):** Should Student `generate_study_hint` require an explicit per-school `ai_study_hints_enabled` setting (`school_trust_slas` / school settings) in addition to parental `DATA_PROCESSING` consent? *(Recommended: yes, per-school opt-in plus parental consent.)*
