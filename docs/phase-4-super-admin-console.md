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
   - Display three KPI summary cards linking to the filtered Schools view plus an interactive `Oldest Pending Approvals` table limited to the 5 oldest pending schools (`sort=oldest&limit=5`), with an inline link to view all pending schools when `total > 5`.
   - Unverified non-expired pending schools display `Review` and `Verification note needed`, opening a `Review <School Name>` confirmation dialog explaining that an offline verification note is required.
   - Support skeleton loading, empty queue state (`No schools waiting for approval`), and error recovery (`Try again`).

4. **Platform Schools Directory & Review Actions (`/platform/schools`):**
   - Search schools server-side by institution name or code (`q` parameter using escaped SQL `ILIKE`), filter by status (`All`, `Pending review`, `Approved`, `Rejected`, `Suspended`, synced with URL `?status=&q=`), sort cleanly (`newest` default or `oldest`), and paginate (`limit=20`, `offset`).
   - Display compact non-wrapping Status badges, singular/plural Accounts summaries (`1 admin · 0 teachers · 1 parent · 2 students`), and quiet outline table row actions (`outlinePrimary`, `outlineDanger`, `secondary`) while reserving solid red danger buttons strictly for destructive confirmation dialogs.
   - Provide modal workflows backed by row-locked backend endpoints:
     - **Approve / Review (`POST /api/v1/platform/schools/{id}/approve`):** Requires an offline verification note (`identity_verified_note`) whenever the school administrator has not verified email (`!admin_email_verified`), warns when the 24-hour verification window expired, and surfaces server validation/conflict errors inline.
     - **Reject (`POST /api/v1/platform/schools/{id}/reject`):** Requires a non-blank rejection reason (`>= 3` characters) and confirms school code release.
     - **Suspend (`POST /api/v1/platform/schools/{id}/suspend`):** Warns that active school sessions end immediately and requires a non-blank suspension reason (`>= 3` characters).
     - **Reactivate (`POST /api/v1/platform/schools/{id}/reactivate`):** Quiet outline action on `SUSPENDED` rows that requires a non-blank reactivation reason (`>= 3` characters), transitions strictly `SUSPENDED` -> `APPROVED` under a `FOR UPDATE` row lock, records an immutable `SCHOOL_REACTIVATED` audit log, and leaves previously revoked sessions invalidated so users must sign in fresh.
     - **Details:** Displays recorded verification/rejection/suspension notes and links cleanly to filtered school activity.

5. **School Admin Home (`/`) & Persistent Sidebar (`AppShell`):**
   - Render a full-height sticky desktop sidebar footer (`SchoolSync Portal`) alongside responsive mobile drawer navigation.
   - Remove the duplicate `Status` row inside `School Details` (preserving the card-header status badge) and fetch live `Teachers`, `Students`, and `Parents` counts from the school directory endpoints when approved, with skeleton loading and retryable error states.

6. **Platform Audit History (`/platform/audit-logs`):**
   - Filter governance records by action, category (`entity_type`), school context, and UTC date bounds (`from_dt`, `to_dt`) with server-side pagination (`limit=20`).
   - Render plain-English event names, categories, actor role labels, formatted timestamps, and human-readable detail tags derived strictly from the server-redacted `metadata` payload (no raw JSON dumps or PII).

## 2. Security & Quality Impact

- **Authorization & Client Guards:** All `/platform*` routes remain wrapped in `<RequireAuth>` + `<RequireRole allowedRoles={['SUPER_ADMIN']}>` while FastAPI's `SuperAdminUser` dependency enforces authorization on every request.
- **XSS & CSP Compliance:** All metadata, rejection reasons, notes, and error strings render via escaped React JSX text only (`dangerouslySetInnerHTML` and raw HTML APIs remain banned by ESLint).
- **Automated Verification:** Backend pytest checks verify server-side school search with SQL wildcard escaping, `newest`/`oldest` sort order, and `SUSPENDED` -> `APPROVED` reactivation RBAC/session-invalidation/concurrency (`test_pr2b_super_admin_approval.py`); Vitest + Testing Library unit/integration tests cover KPI totals, server-side search, oldest-5 overflow links, quiet outline row actions vs modal danger actions, school suspension and reactivation, singular/plural counts, School Admin directory KPI counts, audit filters, loading/empty/error states, user account menu confirmation, and plain-language labels; Playwright E2E tests verify full real-API search/review/approval/rejection/suspension/reactivation, audit filtering, account-menu `Sign Out All Devices` confirmation, School Admin directory counts, and capture fresh UI screenshots for PR review.
