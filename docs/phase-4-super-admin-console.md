# Phase 4C: Platform Administration Console & UI Wording Cleanup

Branch: `feature/web-super-admin`
Reference Plan: [phase-4-admin-web-plan.md](file:///E:/coding/schoolsync-lms/docs/phase-4-admin-web-plan.md)

## 1. Requirements & Acceptance Criteria

1. **Plain-Language Web UI Standard (Applied Across New and Existing Pages):**
   - Zero internal engineering text visible to users anywhere in `apps/web`: no PR numbers, API endpoint paths, raw database role identifiers (`SUPER_ADMIN`, `SCHOOL_ADMIN`, `TEACHER`, `PARENT`, `STUDENT`), raw enum strings (`PENDING_APPROVAL`, `SCHOOL_APPROVED`), or technical jargon (`CSRF`, `in-memory access tokens`, `FastAPI`, `PII`, `tenant`).
   - Remove the placeholder notice, API path subtitle, and `Verify Session` button from both `PlatformHomePage` and `SchoolAdminHomePage`.
   - Map all user roles, school statuses, audit actions, and record types to plain human-readable labels via a shared formatting module (`src/utils/labels.ts`).
   - Keep zero fabricated or hardcoded counts on any dashboard or list screen; load all KPI totals strictly from real API responses with explicit loading, empty, and error retry states.

2. **Account Menu with Confirmed Multi-Device Sign-Out (`AppShell`):**
   - Move `Sign Out All` out of the main header action strip into a top-bar user account menu dropdown (`aria-haspopup="menu"`, `aria-expanded`, `Escape`/outside-click dismissal).
   - Provide `Sign Out` (current browser) and `Sign Out All Devices` inside the account menu.
   - Selecting `Sign Out All Devices` opens a confirmation modal explaining that all active browsers and mobile sessions will end before calling `POST /api/v1/auth/logout-all`.

3. **Platform Overview (`/platform`):**
   - Fetch real counts for Pending review (`status=PENDING_APPROVAL`), Approved (`status=APPROVED`), and Suspended (`status=SUSPENDED`) schools in parallel using `GET /api/v1/platform/schools`.
   - Display three KPI summary cards linking to the filtered Schools view plus an interactive Pending Approval Queue allowing immediate `Approve` and `Reject` actions.
   - Support skeleton loading, empty queue state (`No schools waiting for approval`), and error recovery (`Try again`).

4. **Platform Schools Directory & Review Actions (`/platform/schools`):**
   - Filter schools by status (`All`, `Pending review`, `Approved`, `Rejected`, `Suspended`, synced with URL `?status=`), paginate cleanly (`limit=20`, `offset`), and show school metadata, email verification status, and aggregate user headcounts (`counts`).
   - Provide modal workflows backed by row-locked backend endpoints:
     - **Approve (`POST /api/v1/platform/schools/{id}/approve`):** Requires an offline verification note (`identity_verified_note`) whenever the school administrator has not verified email (`!admin_email_verified`), warns when the 24-hour verification window expired, and surfaces server validation/conflict errors inline.
     - **Reject (`POST /api/v1/platform/schools/{id}/reject`):** Requires a non-blank rejection reason (`>= 3` characters) and confirms school code release.
     - **Suspend (`POST /api/v1/platform/schools/{id}/suspend`):** Warns that active school sessions end immediately and requires a non-blank suspension reason (`>= 3` characters).
     - **Details:** Displays recorded verification/rejection/suspension notes and links cleanly to filtered school activity.

5. **Platform Audit History (`/platform/audit-logs`):**
   - Filter governance records by action, category (`entity_type`), school context, and UTC date bounds (`from_dt`, `to_dt`) with server-side pagination (`limit=20`).
   - Render plain-English event names, categories, actor role labels, formatted timestamps, and human-readable detail tags derived strictly from the server-redacted `metadata` payload (no raw JSON dumps or PII).

## 2. Security & Quality Impact

- **Authorization & Client Guards:** All `/platform*` routes remain wrapped in `<RequireAuth>` + `<RequireRole allowedRoles={['SUPER_ADMIN']}>` while FastAPI's `SuperAdminUser` dependency enforces authorization on every request.
- **XSS & CSP Compliance:** All metadata, rejection reasons, notes, and error strings render via escaped React JSX text only (`dangerouslySetInnerHTML` and raw HTML APIs remain banned by ESLint).
- **Automated Verification:** Vitest + Testing Library unit/integration tests cover KPI totals, school filters, approve/reject/suspend modals, audit filters, loading/empty/error states, user account menu confirmation, and plain-language labels; Playwright E2E tests verify full real-API approval/rejection/suspension, audit filtering, account-menu `Sign Out All Devices` confirmation, and capture UI screenshots for PR review.
