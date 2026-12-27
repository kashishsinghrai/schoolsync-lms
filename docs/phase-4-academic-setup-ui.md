# Phase 4D: School Admin Academic Setup & Enrolment Operations UI

Branch: `feature/web-academic-setup`
Reference Plan: [phase-4-admin-web-plan.md](file:///E:/coding/schoolsync-lms/docs/phase-4-admin-web-plan.md)
Backend Endpoints Reference: [phase-3-attendance-design.md](file:///E:/coding/schoolsync-lms/docs/phase-3-attendance-design.md), [phase-4-directory-apis.md](file:///E:/coding/schoolsync-lms/docs/phase-4-directory-apis.md)

## 1. Requirements & Acceptance Criteria

1. **Scope Strictly Bounded to Existing Backend APIs:**
   - Implement School Admin web views for:
     - School Timezone & Academic Years (`/academic-years`), displaying active years cleanly (`In use` when set as current)
     - Classes, Sections, Teacher Section Assignments, Student Enrolments, Transfers, and Withdrawals (`/classes`)
   - Follow the Stitch **Classes, Subjects & Teacher Assignment** layout (`node_9887372881656259391`) for class tabs, section card grids, and assignment tables, while omitting unbuilt features (Subjects, Periods/Week, Export Timetable, Academic Calendar Holidays, Fees, Bulk CSV Import) with zero placeholder controls or dead links.
   - Display section cards with active `Class Teacher` name(s) and current active student counts hydrated in a single batched sections query (zero per-card fetches), marking the currently open card with a non-interactive `Selected` badge rather than a button.
   - Enforce consistent `enrol` / `enrolment` spelling across UI labels, show human-readable chosen dates (`1 May 2026`) under every date input, and state exact backend `effective_date` consequences in transfer and withdrawal confirmation dialogs.
   - Display only School Admin sidebar items with implemented screens: `School Workspace` (`/`), `Academic Years` (`/academic-years`), and `Classes & Sections` (`/classes`).

2. **Searchable People Pickers (Never Raw UUID Inputs):**
   - When assigning a teacher to a section, search and pick teachers from live paginated directory results (`GET /api/v1/school/teachers?q=...`). Show full name, email/phone, active section count, and clearly indicate when an account is not yet activated (`!activated`).
   - When enrolling a student into a section, search and pick students from live paginated directory results (`GET /api/v1/school/students?q=...`). Show full name, admission number, grade level, and current active placement badge so administrators do not need to copy or enter raw IDs.
   - When transferring a student, select the destination section from an active same-year section picker (`Class Name — Section Name`), never by typing section IDs.

3. **Explicit Confirmations & Plain-Language Conflict Handling:**
   - Require explicit confirmation dialogs with consequence summaries before switching the current academic year, transferring a student, withdrawing an enrolment, or unassigning a teacher.
   - Keep table row actions restrained with outline buttons (`outlinePrimary`, `outlineDanger`, `secondary`), reserving solid red danger submit styling strictly inside destructive confirmation dialogs (`Withdraw`, `Unassign`).
   - Translate server conflict and validation errors (such as `ENROLMENT_ATTENDANCE_CONFLICT` with `earliest_allowed_date`, `ROLL_NUMBER_TAKEN`, `STUDENT_ALREADY_ENROLLED`, `ENROLMENT_DATE_OVERLAP`, `TEACHER_ALREADY_ASSIGNED`, `ACADEMIC_YEAR_NAME_TAKEN`, `CURRENT_ACADEMIC_YEAR_CONFLICT`, `CLASS_NAME_TAKEN`, `SECTION_NAME_TAKEN`) into plain human words without raw error codes, snake_case field names, API paths, or role enums.

4. **Approval Gate, View States & Accessibility:**
   - Protect `/academic-years` and `/classes` with `<RequireAuth>` and `<RequireRole allowedRoles={['SCHOOL_ADMIN']}>` and lazy-load both views behind `<Suspense>` and `<ErrorBoundary>`.
   - If the signed-in school is not `APPROVED`, explain clearly that academic setup unlocks after school approval instead of firing blocked requests.
   - Every list, card group, and modal provides accessible loading skeletons/spinners, empty states with next actions, retryable error alerts with trace IDs, keyboard Escape closure on dialogs, and mobile-friendly scrolling/wrapping.

## 2. API, Database & Security Impact

- **Backend Addition (Minimal Batched Read Fields):** Extended `SectionResponse` (`GET /api/v1/school/sections`, `PATCH /api/v1/school/sections/{section_id}`) with `class_teacher_names` and `active_student_count` using two batched PostgreSQL queries across the returned sections so the frontend never issues per-card API calls.
- **Existing Endpoints Used:** Phase 3B (`school_academic.py`) and School Directory (`school_directory.py`) endpoints:
  - `GET / PATCH /api/v1/school/settings/timezone`
  - `GET / POST /api/v1/school/academic-years`, `POST /api/v1/school/academic-years/{year_id}/set-current`
  - `GET / POST / PATCH /api/v1/school/classes`
  - `GET / POST / PATCH /api/v1/school/sections`
  - `GET / POST /api/v1/school/sections/{section_id}/teachers`, `POST /api/v1/school/sections/{section_id}/teachers/{teacher_id}/unassign`
  - `GET / POST /api/v1/school/sections/{section_id}/enrolments`
  - `POST /api/v1/school/enrolments/{enrolment_id}/transfer`
  - `POST /api/v1/school/enrolments/{enrolment_id}/withdraw`
  - `GET /api/v1/school/teachers`, `GET /api/v1/school/students`
- **Security Controls:**
  - Server remains the authority for `SCHOOL_ADMIN` authorization, tenant (`school_id`) isolation, PostgreSQL `SELECT ... FOR UPDATE` row locks, overlap exclusion constraints, attendance-bound withdrawal/transfer guards, and `AuditLog` entries.
  - Web client stores access tokens strictly in memory, attaches `X-CSRF-Token` cleanly across refreshes, renders all API strings via escaped React JSX only (zero `dangerouslySetInnerHTML`), and exposes zero secrets or raw internal identifiers in visible controls.

## 3. Automated Verification Plan

- **Vitest + Testing Library:** Test sidebar navigation, timezone update and error handling, academic year creation and current-year confirmation, class/section create/edit flows, searchable teacher/student pickers, confirmation dialogs before transfer/withdrawal/unassignment, plain-language mapping of `409 ENROLMENT_ATTENDANCE_CONFLICT` (`earliest_allowed_date`), and strict absence of unbuilt Subjects/Fees/Calendar modules and raw identifiers.
- **Playwright E2E against Live FastAPI + PostgreSQL:** Seed an approved school with teachers and students, sign in as School Admin, configure timezone/academic years, create classes and sections, assign and unassign a teacher via searchable picker + confirmation, enrol, transfer, and withdraw a student via searchable picker + confirmations, verify a real attendance-bound conflict displays plain-English date guidance, and capture UI screenshots for PR review.
