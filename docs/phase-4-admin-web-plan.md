# Phase 4 Plan: Admin Web Application (`apps/web`)

Status: Approved (decisions locked below for Phase 4 execution)

## 1. Scope and Goals

`apps/web` is the browser administration portal for **SchoolSync LMS** (branded **VidyaSetu** in the UI designs), serving:

- **`SCHOOL_ADMIN`**: Academic setup, student provisioning, onboarding invites, parent links, offline consent capture, daily attendance operations/overrides/reports, and school audit trails.
- **`SUPER_ADMIN`**: Platform registration review (approve, reject, suspend) and non-PII platform governance audit logs.

`TEACHER`, `PARENT`, and `STUDENT` daily workflows will live in the Flutter mobile client in a later phase. If a teacher, parent, or student authenticates on `apps/web`, the web app must refuse admin workspace access cleanly and direct them to the mobile portal rather than exposing partial or stubbed views.

## 2. TypeScript Migration and Visual Foundation

### Keep React + Vite, Move to Strict TypeScript
- Convert [apps/web](file:///E:/coding/schoolsync-lms/apps/web/package.json) from JSX/JS (`App.jsx`, `main.jsx`, `eslint.config.js`) to strict TypeScript (`.ts`/`.tsx`).
- Add `typescript`, root `tsconfig.json`, `tsconfig.app.json` (`"strict": true`, `"noUncheckedIndexedAccess": true`, `"noImplicitOverride": true`, `"isolatedModules": true`), and `tsconfig.node.json` for Vite config.
- Update `index.html` entry point from `/src/main.jsx` to `/src/main.tsx`.
- Upgrade ESLint flat config (`eslint.config.js`) with `typescript-eslint` recommended-type-checked rules plus `react-hooks` and `react-refresh`.

### Design System Alignment (VidyaSetu Design System, Read from Stitch)
Apply the tokens from the **VidyaSetu Design System** (`Trust-Centric School LMS`):
- **Colors:** Warm canvas `#FAFAF9`, pure white cards `#FFFFFF`, subtle `1px` borders `#E7E5E4`, focused indigo accent `#4F46E5` with soft container `#EEF2FF`, primary ink `#18181B`, secondary ink `#6B6B73`. Semantic colors (`#16A34A` success, `#D97706` warning, `#DC2626` error) are paired with explicit text badges/dots—never color-only status indicators, heavy gradients, or drop-shadow clutter.
- **Typography:** Self-hosted **Plus Jakarta Sans** (paired with **Noto Sans Devanagari** where Hindi/Marathi names appear) with `tabular-nums` on counts, dates, and student/roll numbers.
- **Layout & Spacing:** `4px`/`8px` grid, `16px` card radius, `12px` button/input radius, `256px` fixed desktop sidebar (`max-w-[1200px]` main workspace), and calm verb-first labels (`Assign Teacher`, `Save Attendance`, `Issue Reset Code`).

## 3. Stitch Admin Screen Mapping and Gap Analysis

Source inspected read-only via MCP: Stitch project **"Trust-Centric School LMS"** (`projects/11574923330951839070`). Of its screens, 6 are desktop (`1280x1024`) and 23 are mobile (`390px` Teacher/Parent/Student screens reserved for the later Flutter phase).

### 3.1 Stitch Desktop Screens Mapped to Existing FastAPI Endpoints

| Stitch Desktop Screen | Stitch Widgets / Actions | Existing Backend APIs | Status & Adaptation Needed |
|---|---|---|---|
| **Login — Role Selection** (`node_14488352131190843011`) | Role selector (`School Admin`, `Teacher`, `Parent`, `Student`), single Staff ID + password/PIN inputs, `Reset PIN`, `Sign In` | `POST /api/v1/auth/login` (requires `school_code`, `role`, `identifier_type`, `identifier`, `password`), `POST /api/v1/platform/auth/login`, `POST /api/v1/auth/forgot-password`, `POST /api/v1/auth/reset-password` | **Adapt UI for web scope + add `school_code`:** Web sign-in targets `SCHOOL_ADMIN` + dedicated `/platform/login` (`SUPER_ADMIN`), adding `school_code` and `email`/`phone` selector required by `/auth/login`. Replace `"Keep me signed in"` / `"PIN"` copy with accurate session/password wording. Direct `TEACHER`/`PARENT`/`STUDENT` to Flutter mobile. |
| **Admin Dashboard** (`node_6499328631171669647`) | Left nav (`Dashboard`, `Classes & Subjects`, `Students & Teachers`, `Academic Calendar`, `Fees Management`), 4 KPIs (`Total Students`, `Teachers Present`, `Today's Attendance`, `Term 2 Fee Collection`), `Urgent Items` action list | `GET /api/v1/school/attendance/reports/daily`, `GET /api/v1/school/academic-years?is_current=true`, `GET /api/v1/auth/me` | **Partial API coverage:** Build live KPIs from `GET /api/v1/school/attendance/reports/daily` (`totals.total_students`, `present_count`, `not_marked_count`, `marked_count`) and an actionable queue of sections with `not_marked_count > 0` or `OPEN` sessions. Omit/feature-flag Teacher Attendance, Fees KPI, Syllabus Shifts, and Parent Concerns until backend APIs exist. |
| **Classes, Subjects & Teacher Assignment** (`node_9887372881656259391`) | Grade tabs (`Class 7..10`), section cards (teacher name, student count, status badge), `Add Class Section`, Subject-to-Teacher mapping table, `Export Timetable` | `GET/POST /api/v1/school/academic-years`, `POST .../set-current`, `GET/POST/PATCH /api/v1/school/classes`, `GET/POST/PATCH /api/v1/school/sections`, `GET/POST /api/v1/school/sections/{section_id}/teachers`, `POST .../unassign`, `GET /api/v1/school/sections/{section_id}/enrolments` | **Partial API coverage:** Academic year, Class, Section CRUD, and Section Teacher Assignment (`CLASS_TEACHER`/`CO_TEACHER`) work cleanly today. Subjects table, weekly period timetable, and `Export Timetable` have no backend endpoints yet. **Blocker:** assigning a teacher needs a teacher picker endpoint (see missing APIs below). |
| **Student & Teacher Profiles** (`node_10614006199026179593`) | `Students` / `Teachers` tabs, class filter + search, `Bulk Import CSV`, `Add New Profile`, `Edit Profile`, `Resend Link`, `Update Number`, parent verification status | `POST /api/v1/school/students`, `POST /api/v1/school/students/{id}/reissue-activation-code`, `POST /api/v1/school/invites`, `GET/POST /api/v1/school/students/{id}/parents`, `POST .../revoke`, `GET/POST /api/v1/school/students/{id}/consents`, `POST /api/v1/school/students/{id}/reset-password`, `POST /api/v1/school/sections/{id}/enrolments`, `/transfer`, `/withdraw` | **Partial API coverage:** Provisioning students, inviting teachers/parents, parent linking/revocation, offline consents, assisted password resets, and section enrolments/transfers/withdrawals are all ready. **Blockers:** no paginated school directory (`GET /school/students`, `GET /school/teachers`, `GET /school/parents`, `GET /school/invites`), no `Edit Profile` / `Update Number` `PATCH`, and no CSV bulk import endpoint yet. |
| **Academic Calendar & Syllabus Shifts** (`node_16676987456210444496`) | Monthly calendar grid, `Add Holiday or Leave`, Auto-Shifted Syllabus warnings, `Approve & Notify Parents`, `Assign Substitute` | `GET/POST /api/v1/school/academic-years`, `POST .../set-current`, `GET/PATCH /api/v1/school/settings/timezone` | **Not implemented in backend yet:** Holiday calendar, teacher leave, substitute assignments, and syllabus tracking are deferred in [phase-3-attendance-requirements.md](file:///E:/coding/schoolsync-lms/docs/phase-3-attendance-requirements.md). Only Academic Year date ranges and School Timezone settings exist today. |
| **Fees Management** (`node_16829222083215134678`) | Term fee KPIs, ledger filters, `Record Cash / UPI Payment`, `View Receipt`, `Remind Overdue` | None | **Not implemented in backend yet:** Entire Fees & Receipts domain is planned for a later phase; keep hidden or gated in navigation until implemented. |

### 3.2 Missing Backend APIs Needed Before Full Screen Wiring

1. **Paginated, searchable school directory endpoints (High priority for PR 4D/4E):**
   - `GET /api/v1/school/teachers` (list active/invited school teachers for dropdowns & Teachers tab without pasting raw UUIDs)
   - `GET /api/v1/school/students` (search by name/admission/card code, activation status, consent status, current enrolment summary)
   - `GET /api/v1/school/parents` (search active/invited parents for parent-student linking picker)
   - `GET /api/v1/school/invites` (status filter for `Pending` / `Expired` / `Revoked` invitations to power `"Resend"` UX)
2. **Profile & contact updates (Medium priority):** `PATCH` endpoint(s) to edit student grade/name or update parent phone/email safely with `AuditLog` (`Edit Profile`, `Update Number`).
3. **Later-phase feature APIs (Out of scope for Phase 4 v1):** Bulk CSV import, Subjects/Period Timetable, Holidays/Leave/Substitutes, Syllabus tracking, Question Papers, Parent Concerns, and Fees/Receipts.

### 3.3 Existing APIs Missing Stitch Screens (Must Be Designed Using VidyaSetu Components)

All 6 items below already have working FastAPI endpoints and need clean Stitch-styled React views:
1. **School Daily Attendance Operations & Overrides:** Daily attendance report (`/school/attendance/reports/daily`), section roll call & card-scan entry (`/school/sections/{id}/attendance`, `/roster`, `/card-scan`), late/locked `PATCH` override with mandatory reason, and `LOCK`/`UNLOCK` session actions.
2. **Student Activation Slip, Parent Linking & Offline Consent Ledger:** Display one-time activation code after `POST /school/students` / `reissue-activation-code`, manage linked parents (`/parents` + `/revoke`), record signed offline paper forms (`/consents` with clear error handling on `403 PARENT_REVOCATION_OVERRIDE_FORBIDDEN`), and issue assisted student reset codes (`/reset-password`).
3. **Academic Years & Timezone Settings:** Configure IANA `schools.timezone` (`/school/settings/timezone`), create/list academic years, and switch active year (`set-current`).
4. **School Audit Log Explorer:** Filterable, paginated `/school/audit-logs` table rendering action, actor role, entity, timestamp, `request_id`, and safe redacted JSON diffs (`before_state` / `after_state` as formatted text).
5. **Platform `SUPER_ADMIN` Console:** `/platform/login`, pending/approved/rejected/suspended schools table (`/platform/schools`), approval/rejection/suspension confirmation modals, and `/platform/audit-logs` viewer.
6. **Public Registration & Account Recovery Routes:** Register School (`/auth/register-school`), Verify Email (`/auth/verify-email?token=...`), Accept Invite (`/auth/accept-invite?token=...`), Forgot Password (`/auth/forgot-password`), and Reset Password (`/auth/reset-password?token=...`).

## 4. Browser Authentication and Web Security Architecture

### 4.1 Token Storage and Cookie/CSRF Flow
Matches [transport.py](file:///E:/coding/schoolsync-lms/apps/api/app/core/transport.py) and [auth.py](file:///E:/coding/schoolsync-lms/apps/api/app/api/v1/auth.py):
- **Access token in memory only:** Keep `accessToken` and `expiresIn` inside a React auth context / private module closure. **Never** write `access_token` (or any JWT/user PII) to `localStorage`, `sessionStorage`, `document.cookie`, URL params, or IndexedDB.
- **HttpOnly refresh cookie + CSRF:** Browser requests send an `Origin` header automatically, so `/api/v1/auth/login` and `/api/v1/platform/auth/login` omit `refresh_token` from JSON and set:
  - `schoolsync_refresh` (`HttpOnly`, `SameSite=Lax`, `Path=/api/v1/auth`, `Secure` in production)
  - `schoolsync_csrf` (non-`HttpOnly` double-submit token, `Path=/`)
- All credentialed requests use `credentials: 'include'`. Calls to `/api/v1/auth/refresh` and `/api/v1/auth/logout` read the `schoolsync_csrf` cookie via a strict parser (`document.cookie`) and attach `X-CSRF-Token`. Never send `X-Client-Platform: mobile` from web.
- **Session hydration on page reload:** On initial mount (`AppBootstrap`), run one silent refresh (`POST /api/v1/auth/refresh`) only if `schoolsync_csrf` cookie is present (avoiding unnecessary unauthenticated 401 noise on fresh tabs). If refresh returns `200`, hydrate `accessToken` + call `GET /api/v1/auth/me` (or read `user`/`school` from login/refresh response). On `POST /api/v1/auth/logout` or `logout-all`, clear in-memory auth state immediately regardless of network outcome.

### 4.2 Single-Flight Refresh Queue
- Maintain a single shared `refreshPromise: Promise<SessionPayload | null> | null` in the API client layer.
- When multiple concurrent queries hit `401` (or an access token approaches expiry within 60s), callers await the exact same in-flight `refreshPromise`.
- Never execute parallel `/auth/refresh` requests inside the same tab, preventing false-positive reuse conflicts against PR 2C's 10-second `409 REFRESH_CONCURRENT_RETRY` window.
- If cross-tab refresh races return `409 REFRESH_CONCURRENT_RETRY`, wait briefly (150ms–300ms with jitter) so the browser cookie jar receives the winning tab's rotated cookie and retry once; on `401 TOKEN_REUSE_DETECTED`, `TOKEN_REVOKED`, or `403 CONSENT_REQUIRED`, purge in-memory token and redirect to `/login` with a clear session-ended banner.

### 4.3 Client Route Guards (Server Remains Authority)
- Implement `<RequireAuth>` and `<RequireRole allowedRoles={['SCHOOL_ADMIN']} | ['SUPER_ADMIN']>`:
  - Unauthenticated -> redirect to `/login` (or `/platform/login` when under `/platform/*`), validating internal `redirectTo` paths start with single `/` (never `//` or external URLs) to block open redirects.
  - Wrong role -> never render restricted admin UI; show explicit 403/redirect banner (`TEACHER`, `PARENT`, `STUDENT` informed to use mobile app; `SUPER_ADMIN` isolated strictly to `/platform/*` and blocked from `/school/*`).
- Client checks are UX-only: every state mutation and data query relies on server-side JWT validation, role checks, tenant checks, and row locks in FastAPI.

### 4.4 XSS Prevention and Content Security Policy (CSP)
- **Zero unsafe HTML:** Strictly forbid `dangerouslySetInnerHTML`, `innerHTML`, `outerHTML`, `eval`, `new Function`, and unvalidated URL protocols (`javascript:` / `data:` links). Enforce via ESLint rule (`react/no-danger` or custom AST ban) so CI fails on any violation.
- **No external CDN fonts or scripts:** Bundle **Plus Jakarta Sans** and **Noto Sans Devanagari** + Material Symbols icons locally (`@fontsource/*`) so CSP never needs Google Fonts CDN exceptions.
- **Content Security Policy (served as HTTP response headers by static web host / reverse proxy in staging & production; validated in deployment checklist):**
  ```http
  Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self' data:; connect-src 'self' https://api.schoolsync.example; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none';
  X-Content-Type-Options: nosniff
  Referrer-Policy: no-referrer
  Permissions-Policy: geolocation=(), microphone=(), camera=()
  ```
- Keep `vite.config.ts` dev CSP test-friendly (or separate local API origin `http://localhost:4000` cleanly in `connect-src`) without relaxing production rules, and ensure reverse proxies/CDNs send `Cache-Control: no-store` on API responses and never embed user data in HTML.

## 5. UX States, Accessibility, Responsive Layout, and Code Splitting

### 5.1 Required View States (Every Data Screen and Action)
- **Loading state:** Accessible skeleton cards/table rows (`aria-busy="true"`) matching final layout dimensions so views do not jump; inline disabled button spinner (`aria-disabled="true"`) on submitting forms to double as double-tap protection.
- **Empty state:** Factual, plain-English explanation plus primary action button (for example, `"No academic years configured yet — Create 2026–2027"` or `"No pending schools awaiting verification"`).
- **Error state:** Maps structured backend error JSON (`error.code`, `error.message`, `request_id`) cleanly:
  - Validation errors (`422`) bind to specific form inputs via `aria-describedby` / `aria-invalid="true"`.
  - Conflicts (`409 ATT_CONFLICT`, `ATTE_VERSION_CONFLICT`, `PARENT_REVOCATION_OVERRIDE_FORBIDDEN`) explain why and provide safe recovery (`Reload latest roster`, `View conflicting students`).
  - Transient network / 5xx failures display `Retry` and the correlation `request_id` for support.
- **Error boundaries:** Root and route-level `<ErrorBoundary>` components prevent blank screens if a runtime render or chunk-load error occurs.

### 5.2 Accessibility (WCAG 2.1 AA Baseline)
- Semantic landmarks (`<header>`, `<nav aria-label="Main navigation">`, `<main>`, `<th scope="col">`) and a `"Skip to main content"` link at document start.
- Keyboard navigation across sidebar links, modal dialogs (`Esc` closes, focus trapped inside while open and restored to trigger on close), tabs, and form controls, with visible `2px` `#4F46E5` focus outlines.
- Every `<input>` and `<select>` paired with visible `<label>` and hint/error `aria-describedby`; async mutation status and table updates announced via `aria-live="polite"`.
- Minimum `44px` interactive height (`min-h-[44px]`), contrast >= 4.5:1 on body copy (`#18181B` / `#6B6B73` on `#FFFFFF` / `#FAFAF9`), and explicit text labels alongside every status badge (`On Track`, `Not Marked`, `Revoked`).

### 5.3 Mobile-Friendly Layout
- Preserve the VidyaSetu desktop `256px` left sidebar at `>= 1024px`.
- At `< 1024px` (tablet/mobile admin usage), collapse the fixed sidebar into a slide-over drawer triggered by a top-bar menu button (`aria-expanded`), wrap wide tables in horizontal scroll containers (`overflow-x-auto`) or switch dense rows to single-column summary cards below `640px`.

### 5.4 Route-Based Lazy Loading
- Load page modules lazily via `React.lazy()` + `<Suspense>` behind `<ErrorBoundary>`, keeping the initial bundle focused on shell + login (`Login`, `PlatformLogin`, `AcceptInvite`, `VerifyEmail`, `ResetPassword`, `AdminDashboard`, `AcademicSetup`, `AttendanceOperations`, `StudentsOnboardingConsents`, `SchoolAuditLogs`, `SuperAdminConsole`).

## 6. Web Testing, Lint, Type Check, Build, and CI

- **Scripts in `apps/web/package.json`:**
  - `lint`: `eslint .` (zero warnings/errors, enforcing TypeScript rules + ban on unsafe HTML patterns)
  - `typecheck`: `tsc -b --noEmit` (or `tsc --noEmit -p tsconfig.app.json && tsc --noEmit -p tsconfig.node.json`)
  - `test`: `vitest run` (`@testing-library/react`, `@testing-library/user-event`, `@testing-library/jest-dom`)
  - `build`: `vite build`
- **Minimum test coverage required per PR:**
  - Auth token manager unit tests (token stays in memory, zero `localStorage`/`sessionStorage` writes, `X-CSRF-Token` extracted cleanly from cookie, single-flight refresh dedupes parallel 401s, `409 REFRESH_CONCURRENT_RETRY` retries once, `401 TOKEN_REVOKED` clears state).
  - Route guard & role isolation tests (`TEACHER`/`PARENT`/`STUDENT` cannot mount admin routes; `SUPER_ADMIN` isolated to `/platform/*`; open-redirect strings ignored).
  - Form validation, error-state rendering (`403`, `409`, `422`), loading/empty states, and keyboard/accessibility assertions (`getByRole`, `getByLabelText`, `aria-invalid`, live status messages).
  - Add a few Playwright tests in **PR 4B** covering real browser login, cookie refresh, CSRF, and logout against the FastAPI API.
- **CI Integration (`.github/workflows/ci.yml`):**
  - Add `web-checks` job running `actions/checkout@v7`, `actions/setup-node` (Node 22 LTS, npm cache), `npm ci`, `npm run lint`, `npm run typecheck`, `npm test`, and `npm run build` on every pull request and push to `main`. Keep existing `secret-scan` (`gitleaks`) and `api-checks` unchanged.

## 7. Phased Small PR Split

Each PR passes `lint`, `typecheck`, `test`, `vite build`, and secret scan cleanly:

1. **PR 4A — Foundation, TypeScript Setup & Safe Backend Stack Logs (`feature/web-setup-typescript`):**
   - Migrate existing starter shell to TypeScript (`tsconfig`, `main.tsx`, `App.tsx`, `typescript-eslint`), configure Vitest + Testing Library, install self-hosted VidyaSetu fonts/tokens (`@fontsource/plus-jakarta-sans`, `@fontsource/noto-sans-devanagari`), implement accessible AppShell (hiding unbuilt modules) + UI primitives (`Button`, `Card`, `Badge`, `Input`, `Modal`, `Table`, `Alert`, `EmptyState`, `Skeleton`, `ErrorBoundary`) + CSP header template + `web-checks` CI job.
   - Update backend unhandled 500 error logging (`apps/api/app/core/errors.py`) so error logs keep safe stack locations (`file:function:line`) without exception messages or parameter values.
2. **PR 4B — Auth Client, Route Guards, Login, Recovery & Playwright E2E (`feat/web-auth-login`):**
   - Build API fetch client with in-memory token store, `credentials: 'include'`, `X-CSRF-Token` attachment, single-flight refresh queue, `<RequireAuth>` / `<RequireRole>` guards, **School Admin** & **Platform Admin** login screens (with a calm mobile-app notice for Teachers/Parents/Students), `/auth/me` header + Sign Out / Sign Out All Devices, Register School, Verify Email, Accept Invite, Forgot / Reset Password screens, plus targeted Playwright tests for login, refresh, CSRF, and logout.
3. **Backend Prerequisite Directory & Profile Edit PR (After PR 4B, Before PR 4D):**
   - Add paginated, searchable `GET /api/v1/school/teachers`, `GET /api/v1/school/students`, `GET /api/v1/school/parents`, and `GET /api/v1/school/invites` endpoints plus profile/contact `PATCH` with `AuditLog` so PR 4D/4E need zero UUID copy-pasting.
4. **PR 4C — Platform `SUPER_ADMIN` Portal (`feat/web-super-admin`):**
   - Pending/Approved/Rejected/Suspended school management list, Approve / Reject / Suspend modals, and paginated non-PII Platform Audit Log viewer (`/platform/audit-logs`).
5. **PR 4D — School Academic Setup (`feat/web-academic-setup`):**
   - School Timezone & Academic Years (`create`, `list`, `set-current`), Classes & Sections CRUD, Teacher Section Assignment/Unassignment (using the new `/school/teachers` picker), and Section Enrolment / Transfer / Withdrawal flows with `409 ENROLMENT_ATTENDANCE_CONFLICT` earliest-date guidance.
6. **PR 4E — Students Onboarding, Parent Linking, Consents & Audit Logs (`feat/web-onboarding-consents`):**
   - Contact-less/invited Student Provisioning + printable one-time activation slip, reissue activation code, Parent invite & `ParentStudent` linking/revocation, profile edit forms, Offline consent ledger capture (handling `403 PARENT_REVOCATION_OVERRIDE_FORBIDDEN` cleanly), assisted student password reset, and filtered School Audit Log explorer (`/school/audit-logs`).
7. **PR 4F — Admin Dashboard & Daily Attendance Operations (`feat/web-admin-attendance`):**
   - Live Admin Dashboard backed by daily attendance report KPIs + pending section queue, section attendance view (`NOT_MARKED` badges), manual `ROSTER` & `CARD_SCAN` capture, audited late/locked override modal (`expected_version`, mandatory reason), session lock/unlock toggles, and paginated Daily Report table.
8. **Later Phases (Deferred):**
   - Subjects/Period Timetable, Academic Calendar Holidays/Leaves & Syllabus Shifts, Bulk CSV Import, and Fees Management screens stay hidden in navigation until corresponding backend modules are designed and built.

## 8. Locked Decisions

1. **Backend Directory & Profile Edit PR Timing:** Add a dedicated small backend PR providing paginated, searchable `teachers`, `students`, `parents`, and `invites` list endpoints plus profile edits **after PR 4B and before PR 4D**.
2. **Web Login Scope:** Show only **School Admin** and **Platform Admin** sign-in on web, with a short informational note that teachers, parents, and students use the mobile app.
3. **Unbuilt Modules Hidden:** Hide modules without backend APIs yet (`Subjects/Timetable`, `Academic Calendar`, `Fees Management`) from navigation cleanly—no dead or placeholder links.
4. **Fonts:** Self-host **Plus Jakarta Sans** and **Noto Sans Devanagari** via local packages for strict `'self'` CSP with zero external font CDN calls.
5. **Testing Scope:** Use **Vitest + Testing Library** starting in PR 4A (`web-checks` CI), and add focused **Playwright** browser tests in PR 4B for login, cookie refresh, CSRF, and logout.
6. **Safe Error-Log Traceability (PR 4A):** Unhandled 500 error logs preserve compact `file:function:line` stack locations while omitting raw exception messages and parameter values.
