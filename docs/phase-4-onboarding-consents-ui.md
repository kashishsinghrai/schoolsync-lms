# Phase 4E: School Admin Directory, Onboarding, Parent Linking, Consents & Audit UI

Branch: `feature/web-onboarding-consents`
Reference Plan: [phase-4-admin-web-plan.md](file:///E:/coding/schoolsync-lms/docs/phase-4-admin-web-plan.md)
Backend Endpoints Reference: [phase-2-auth-design.md](file:///E:/coding/schoolsync-lms/docs/phase-2-auth-design.md), [phase-4-directory-apis.md](file:///E:/coding/schoolsync-lms/docs/phase-4-directory-apis.md)

## 1. Requirements & Acceptance Criteria

1. **Scope Strictly Bounded to Existing Backend APIs:**
   - Implement School Admin web views for:
     - **Students, Parents, Teachers & Invitations Directory (`/people`):** Matching the Stitch **Student & Teacher Profiles** layout (`node_10614006199026179593`) with role tabs (`Students`, `Parents`, `Teachers`, `Invitations`), tabular counts, server-side search, role filters, pagination, and restrained outline actions — omitting unbuilt features (`Bulk Import CSV`, `Subject`, `Weekly Load`, `Holiday Calendar`, `Fees`) with zero placeholder controls or dead links.
     - **School Audit History (`/audit-logs`):** Filterable, paginated audit trail (`GET /api/v1/school/audit-logs`) displaying plain-English events, categories, actor roles, and redacted change summaries with zero raw UUIDs, internal enum codes, or developer jargon.
   - Update School Admin navigation ([AppShell.tsx](file:///E:/coding/schoolsync-lms/apps/web/src/components/layout/AppShell.tsx)) and landing shortcuts ([SchoolAdminHomePage.tsx](file:///E:/coding/schoolsync-lms/apps/web/src/routes/SchoolAdminHomePage.tsx)) to include `Students & Teachers` (`/people`) and `Audit History` (`/audit-logs`).

2. **Onboarding, Profile Edits & One-Time Code Handling:**
   - Support adding pending (contact-less or contacted) students (`POST /api/v1/school/students`), sending/re-sending onboarding invites for `TEACHER`, `PARENT`, `SCHOOL_ADMIN`, or email-enabled `STUDENT` accounts (`POST /api/v1/school/invites`), and editing student, parent, and teacher profiles/contacts (`PATCH /api/v1/school/students/{id}`, `PATCH /api/v1/school/parents/{id}`, `PATCH /api/v1/school/teachers/{id}`).
   - Display returned one-time `activation_code` values (on student creation and `reissue-activation-code`) and assisted `reset_code` values (`POST /api/v1/school/students/{id}/reset-password`) inside a dedicated one-time slip dialog with explicit `"shown once"` guidance.
   - **Zero Persistence / Zero Logging Guarantee:** Keep one-time codes strictly in ephemeral dialog React state, clear them immediately when the dialog closes, and never write them to `localStorage`, `sessionStorage`, URLs, cookies, or browser console logs.

3. **Parent Linking & Anti-Override Parental Consent Safeguards:**
   - Link existing parents to students using a searchable parent picker (`GET /api/v1/school/parents?q=...&is_active=true`, never typing raw UUIDs) with relationship selection (`POST /api/v1/school/students/{id}/parents`) and explicit confirmation before revoking a link (`POST .../revoke`).
   - Display effective consent status (`Data processing`, `Attendance card`, `School updates`) alongside the append-only consent ledger (`GET /api/v1/school/students/{id}/consents`).
   - **Non-Override Enforcement:** When an actively linked parent personally revoked a consent type on `MOBILE_APP` or `WEB_PORTAL`, the offline paper consent form must lock `Grant consent` for that parent and consent type in the UI with a clear explanation (and also map `403 PARENT_REVOCATION_OVERRIDE_FORBIDDEN` cleanly if a concurrent race occurs on submit). Only that parent may re-grant consent personally.

4. **Approval Gate, View States & Plain Copy:**
   - Protect `/people` and `/audit-logs` behind `<RequireAuth>` and `<RequireRole allowedRoles={['SCHOOL_ADMIN']}>` with `<Suspense>` lazy loading and `<ErrorBoundary>`.
   - Gate `APPROVED` school checks cleanly so unapproved schools see status guidance instead of failing API calls.
   - Render accessible loading skeletons, empty states with recovery actions, retryable error alerts with `requestId`, confirmation prompts before destructive/sensitive actions, keyboard Escape modal handling, and plain human English copy everywhere.

## 2. API, Database & Security Impact

- **Minimal Schema Fix (`InviteDirectoryItem.email`):** Updated `InviteDirectoryItem.email` ([directory.py](file:///E:/coding/schoolsync-lms/apps/api/app/schemas/directory.py)) from `str` to `str | None` so `GET /api/v1/school/invites` lists contact-less student activation invites (`email=None`) cleanly alongside emailed invitations (no database migration required).
- **Existing Endpoints Used:** Phase 2D/2E and Directory APIs:
  - `GET / POST / PATCH /api/v1/school/students`, `POST .../reissue-activation-code`, `POST .../reset-password`
  - `GET / POST /api/v1/school/students/{id}/parents`, `POST .../parents/{parent_id}/revoke`
  - `GET / POST /api/v1/school/students/{id}/consents`
  - `GET / PATCH /api/v1/school/teachers`, `GET / PATCH /api/v1/school/parents`
  - `GET / POST /api/v1/school/invites`
  - `GET /api/v1/school/audit-logs`
- **E2E Fixture Addition Only:** Extend local `apps/api/scripts/e2e_auth_seed.py` with an opt-in `--include-onboarding-fixtures` flag strictly targeting `SCHOOLSYNC_TEST_DATABASE_URL` to seed a mobile-revoked consent record and invite rows for live browser verification without altering existing default E2E counts.
- **Security Controls:**
  - Server remains sole authority for `SCHOOL_ADMIN` authorization, tenant isolation, PostgreSQL row locks, append-only `parent_consents` and `audit_logs` ledgers, HMAC code hashing, and consent revocation enforcement.
  - Web client holds JWTs in memory only, sends `X-CSRF-Token` cleanly on cookie refreshes/logout, clears one-time activation/reset codes immediately on dialog dismissal, never logs or persists codes in browser storage, and prevents UI attempts to override personal parent consent revocations.

## 3. Automated Verification Plan

- **Vitest + Testing Library:**
  - Test directory tab navigation (`Students`, `Parents`, `Teachers`, `Invitations`), search & filters, student provisioning + one-time activation code modal (verifying zero storage/console logging and complete DOM cleanup on close), activation code reissue confirmation, parent linking via searchable picker, offline consent recording + UI anti-override block when a parent personally revoked via mobile/web (plus server `403` fallback), profile edits, and School Audit History filtering/pagination with zero raw enums or UUIDs.
  - Update `AppShell.test.tsx` to cover new sidebar links and ensure unbuilt modules stay hidden.
- **Playwright E2E against Live FastAPI + PostgreSQL:**
  - Seed an approved school with `--include-onboarding-fixtures`, test switching directory tabs, searching/filtering, adding a contact-less student and inspecting the one-time activation slip (with storage assertions), reissuing activation code, sending/resending an invitation, editing teacher/parent/student profiles, linking a parent and recording offline consent, verifying that a personally mobile-revoked parent consent blocks `Grant consent` in the UI, revoking a link, verifying plain-language audit history rows, and capturing screenshots for review.
