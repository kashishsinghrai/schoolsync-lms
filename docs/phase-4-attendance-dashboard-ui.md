# Phase 4F: School Admin Attendance Dashboard, Daily Report & Section Operations UI

Branch: `feature/web-attendance-dashboard`  
Reference Plan: [phase-4-admin-web-plan.md](phase-4-admin-web-plan.md)  
Backend Endpoints Reference: [phase-3-attendance-design.md](phase-3-attendance-design.md)

## 1. Requirements & Acceptance Criteria

1. **Scope Strictly Bounded to Existing Phase 3 Attendance APIs:**
   - Upgrade **School Workspace** (`/` in [SchoolAdminHomePage.tsx](../apps/web/src/routes/SchoolAdminHomePage.tsx)) to match the Stitch **Admin Dashboard** layout (`node_6499328631171669647`):
     - Keep live Teachers, Students, and Parents directory summary cards.
     - Add live Today's Attendance Pulse KPI cards backed strictly by `GET /api/v1/school/attendance/reports/daily` (`total_students`, `present_count`, `absent_count`, `not_marked_count`, `consent_pending_count`) and a **Sections Needing Attention** action list for sections with unmarked students or unlocked sessions, linking directly to `/attendance`.
     - Omit Stitch widgets without backend APIs yet (`Teachers Present`, `Term 2 Fee Collection`, `Syllabus Shifts`, `Question Paper Approval`, `Parent Concerns`, `Substitute Assignment`) with zero mock numbers or dead controls.
   - Add **Attendance** (`/attendance` in [AttendanceDashboardPage.tsx](../apps/web/src/routes/AttendanceDashboardPage.tsx) and sidebar navigation in [AppShell.tsx](../apps/web/src/components/layout/AppShell.tsx)) covering:
     - **Daily School Attendance Report:** Date selector (initialized from the school's server-computed `attendance_date`), Academic Year and Class filters, paginated section summary table (`GET /api/v1/school/attendance/reports/daily`), strict visual separation between **Not marked** (`not_marked_count`) and **Absent** (`absent_count`), and confirmed **Lock Session** / **Unlock Session** controls (`POST /api/v1/school/attendance/sessions/{session_id}/lock`, `/unlock`).
     - **Section Roster & Marking Sheet (`GET /api/v1/school/sections/{section_id}/attendance`):** Date-effective enrolled students showing **Not marked** explicitly (never as `Absent`), capture source (`Roster` / `Card scan`), consent indicators (`Granted` / `Consent pending`), teacher edit window countdown/cutoff state, and section lock/unlock controls.
     - **Manual Roster Save & Submit (`POST /api/v1/school/sections/{section_id}/attendance/roster`):** Allow saving partial drafts (`submit=false`) or full class submissions (`submit=true`), passing an idempotent per-submission `client_request_id` (regenerated when draft edits change) and translating partial submission or differing-status `ATTENDANCE_CONFLICT` errors into plain language.
     - **Card Scan Marking (`POST /api/v1/school/sections/{section_id}/attendance/card-scan`):** Mark `Present` or `Late` by student card code with clear error guidance when parental `DATA_PROCESSING` or `ATTENDANCE_CARD` consent is missing (`403 CONSENT_REQUIRED`), explaining that manual roster marking remains available as `Consent pending`.
     - **Correction & Override Modal (`PATCH /api/v1/school/attendance/records/{record_id}`):** Edit existing marked rows with `expected_version` optimistic locking so concurrent updates return a clear reload prompt on `409 ATTENDANCE_VERSION_CONFLICT`.

2. **Mandatory Reason & Approval Rules:**
   - **Correction / Override:** Always require a non-whitespace reason of at least 3 characters on `PATCH /api/v1/school/attendance/records/{record_id}`.
   - **Past Teacher Cutoff or Locked Session:** When `past_teacher_cutoff` is true or `session_status === 'LOCKED'`, show a prominent warning banner and require a non-whitespace administrative reason of at least 3 characters in the UI before submitting manual roster saves (`reason`) or card scans (`reason`).
   - **Approved School Gate:** Unapproved schools see clear guidance on both `/` and `/attendance` instead of firing restricted attendance API requests.

3. **Plain Copy, Accessibility & View States:**
   - Never expose PR numbers, API routes, raw database roles, internal enum values (`NOT_MARKED`, `CONSENT_PENDING`, `ATTENDANCE_CONFLICT`), or raw UUIDs in visible copy.
   - Use VidyaSetu loading skeletons, empty states with recovery controls, retryable error alerts with trace `requestId`, confirmation dialogs before `Lock Session` / `Unlock Session`, readable calendar dates in words under date inputs, `tabular-nums` alignment on counts/dates, and `<RequireAuth>` + `<RequireRole allowedRoles={['SCHOOL_ADMIN']}>` behind lazy-loaded `<Suspense>` and `<ErrorBoundary>`.

## 2. API, Database & Security Impact

- **Backend Endpoints Consumed (No Backend Schema or Route Changes Required):**
  - `GET /api/v1/school/attendance/reports/daily`
  - `GET /api/v1/school/sections/{section_id}/attendance`
  - `POST /api/v1/school/sections/{section_id}/attendance/roster`
  - `POST /api/v1/school/sections/{section_id}/attendance/card-scan`
  - `PATCH /api/v1/school/attendance/records/{record_id}`
  - `POST /api/v1/school/attendance/sessions/{session_id}/lock`
  - `POST /api/v1/school/attendance/sessions/{session_id}/unlock`
  - `GET /api/v1/school/academic-years`, `GET /api/v1/school/classes` (filter dropdowns)
- **E2E Fixture Addition Only:** Extend local `apps/api/scripts/e2e_auth_seed.py` with an opt-in `--include-attendance-fixtures` flag strictly targeting `SCHOOLSYNC_TEST_DATABASE_URL` to seed a current academic year, two active sections (`Section A` unmarked on school local today plus a historical session past teacher cutoff; `Section B` marked on today), and parent consents without modifying default E2E seed counts.
- **Security Controls:**
  - Server remains sole authority for `SCHOOL_ADMIN` authorization, school isolation, date/year bounds, consent checks on card scans, `SELECT ... FOR UPDATE` row locks, cutoff enforcement, session lock transitions, `expected_version` checks, and `AuditLog` entries.
  - Web client holds JWTs in memory only, sends `X-CSRF-Token` on cookie refresh/logout, validates mandatory reasons before submitting corrections/late marks/locked edits, and never displays staff UUIDs or cross-school data.

## 3. Automated Verification Plan

- **Vitest + Testing Library:**
  - Update `AppShell.test.tsx` to cover the Attendance sidebar link (`href="/attendance"`), live attendance KPI strip separating `Not marked` from `Absent`, and attention section links without breaking directory counts.
  - Add `attendancePages.test.tsx` verifying daily report filters/pagination, strict `Not marked` vs `Absent` separation, partial vs full roster submit, mandatory reason validation past teacher cutoff and on locked sessions, correction modal (`expected_version` + `409 ATTENDANCE_VERSION_CONFLICT` recovery), card scan (`403 CONSENT_REQUIRED` plain message), lock/unlock confirmations, and unapproved school gating.
- **Playwright E2E against Live FastAPI + PostgreSQL:**
  - Seed an approved school with `--include-attendance-fixtures`, inspect `/` attendance pulse cards and urgent section links, navigate to `/attendance`, verify daily report counts (`Not marked` vs `Absent`), exercise consent-gated card scan rejection + valid card scan + manual roster save + mandatory-reason correction + session lock/unlock + past-cutoff mandatory reason save, check plain-English audit log entries in `/audit-logs`, and save review screenshots.
