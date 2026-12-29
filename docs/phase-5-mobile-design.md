# Phase 5 Requirements and Technical Design: Flutter Mobile App (`apps/mobile`)

Status: Proposed for approval before PR 5A implementation.

---

## 1. Overview and Scope

Phase 5 adds a single cross-platform Flutter application under `apps/mobile` supporting **Android and iOS** for three roles:

- **`TEACHER`** (assigned sections, daily attendance roster, card/QR scan, pre-cutoff corrections)
- **`PARENT`** (actively linked children, redacted attendance history, append-only consent controls, assisted child password reset)
- **`STUDENT`** (self-activation, assisted reset redemption, read-only attendance history, campus card code identity)

### Hard Boundaries

1. **Web-only admin roles:** `SCHOOL_ADMIN` and `SUPER_ADMIN` remain strictly on `apps/web`. Mobile role selection offers only Teacher, Parent, and Student. If an admin credential or token is presented to the mobile client, the app clears the local session and explains in plain language that administrators must sign in on the web portal.
2. **Server remains the authority:** Client role tabs, navigation guards, and disabled controls only improve usability. Tenant isolation (`school_id`), section teacher assignment, active parent-child linking, student activation state, consent checks, and attendance cutoff locks are enforced by the FastAPI backend (`apps/api`).
3. **No dead links or placeholder modules:** Stitch screens whose backend APIs do not exist yet must stay completely hidden from navigation bars, quick-action lists, and home cards until their backend PRs ship.
4. **Plain user-facing wording:** Never surface internal terms (PR labels, API route paths, database role codes such as `SCHOOL_ADMIN` or `parent_consents`, or raw server stack/error codes) in visible UI copy.

---

## 2. Functional Requirements

### 2.1 Authentication, Session Lifecycle, and Onboarding

1. **Role-aware login (`POST /api/v1/auth/login`):**
   - **Teacher and Parent (`StaffOrParentLoginRequest`):** Accept `school_code` (uppercased/trimmed), `role` (`TEACHER` or `PARENT`), `identifier_type` (`email` or `phone`), `identifier`, and `password`.
   - **Student (`StudentAdmissionLoginRequest` or `StudentCardLoginRequest`):** Toggle cleanly between `Admission Number` (`school_code`, `admission_number`, `password`) and `Student Card Code` (`student_card_code`, `password`). A card code is strictly an identifier and always requires the student password.
   - All mobile auth requests send `X-Client-Platform: mobile` and never send a browser `Origin` or cookie headers, causing FastAPI to return `{ access_token, token_type, expires_in, refresh_token, user, school }` in JSON.
   - Password fields enforce server minimums on create/reset (`>= 12` chars for `TEACHER`/`PARENT`, `>= 8` chars for `STUDENT`) while login treats invalid credentials uniformly without leaking whether an email, phone, card code, or school code exists (`401 INVALID_CREDENTIALS`).
2. **Cold-start restore and transparent token refresh (`POST /api/v1/auth/refresh`, `GET /api/v1/auth/me`):**
   - Access JWTs live for `15` minutes in memory only; mobile refresh tokens live for `30` days in encrypted OS storage (`flutter_secure_storage`).
   - On launch, foreground resume, or `401` response on a resource endpoint, a single-flight refresh controller exchanges the stored refresh token once, persists the newly rotated `refresh_token`, updates in-memory credentials, and replays queued calls.
   - Concurrent refresh races hitting the backend `10`-second grace window (`409 REFRESH_CONCURRENT_RETRY`) must not treat the session as compromised; see Section 4.4.
3. **Logout (`POST /api/v1/auth/logout`, `POST /api/v1/auth/logout-all`):**
   - Single-device sign-out revokes the active refresh token family (`{ "refresh_token": ... }`) and clears OS secure storage plus all in-memory user/screen state even if the network request fails.
   - Multi-device sign-out (`Sign Out Everywhere`) requires confirmation, calls `POST /api/v1/auth/logout-all` with Bearer auth (`token_version` increment), and wipes local state.
4. **Onboarding and password recovery (reachable from unauthenticated shell):**
   - **Accept Staff/Parent/Email-Student Invite (`POST /api/v1/auth/accept-invite`):** Accepts pasted token or deep-link token (48-hour expiry, `5` attempts max), optional `full_name` (required for `TEACHER`/`PARENT`), and `new_password` (`>= 12` chars for Teacher/Parent; `>= 8` chars for email Student).
   - **Activate Student Account (`POST /api/v1/auth/activate-student`):** Supports admission number + school code or `student_card_code`, the single-use `8`-character unambiguous activation code (`7`-day expiry, `5` attempts lock via `CODE_LOCKED_MAX_ATTEMPTS`), and `new_password` (`>= 8` chars). Server verifies the code before checking parental `DATA_PROCESSING` consent (`403 CONSENT_REQUIRED`); if blocked on consent, show clear instructions telling the student to ask their parent/guardian or school office to record consent without counting the attempt as a failed code.
   - **Self-Service Email Password Reset (`POST /api/v1/auth/forgot-password`, `POST /api/v1/auth/reset-password`):** Available for Teachers, Parents, and Students with a verified school email (`30`-minute expiry). Always display the neutral confirmation notice regardless of whether an account matched.
   - **Redeem Assisted Student Reset (`POST /api/v1/auth/redeem-assisted-reset`):** Redeems the `8`-character reset code (`2`-hour expiry, `5` attempts max) issued by a Parent or School Admin, via admission number or card code, for already-activated students with active `DATA_PROCESSING` consent.

### 2.2 Teacher Requirements (Attendance Slice Active in Phase 5)

1. **Today (`Teacher — Today`):**
   - Display teacher name, school local date (`schools.timezone` / formatted `24 Dec 2026`), and paginated list of actively assigned sections (`GET /api/v1/teacher/sections`).
   - Show section class, section name, grade, room label, assignment role (`Class Teacher` / `Co-Teacher`), academic year, and quick attendance action per section.
   - Fetch today's attendance header summary (`GET /api/v1/teacher/sections/{section_id}/attendance`) when opening a section (or batch for visible sections cleanly without unbounded requests) so teachers see `OPEN` / `SUBMITTED` / `LOCKED`, marked vs unmarked counts, and whether the teacher edit window is still open (`past_teacher_cutoff`, `teacher_edit_deadline_at`).
2. **Mark Attendance (`Teacher — Mark Attendance`):**
   - Date picker defaults to school local today and rejects future dates; displays historical dates as read-only once `past_teacher_cutoff == true` or `session_status == "LOCKED"`.
   - Load date-effective section roster (`GET /api/v1/teacher/sections/{section_id}/roster`) and current marks (`GET /api/v1/teacher/sections/{section_id}/attendance`).
   - **Explicit `"Not Marked"` separation:** Enrolled students with `marking_status == "NOT_MARKED"` never appear or submit as `ABSENT`. Summary chips always keep `Present`, `Absent`, `Late`, `Half Day`, `Excused`, and `Not Marked` distinct.
   - **Batch roster save (`POST /api/v1/teacher/sections/{section_id}/attendance/roster`):**
     - Supports saving partial progress (`submit: false`) or finalizing the full class (`submit: true`). Client disables or warns clearly on `Mark Section Complete` (`submit: true`) while any enrolled student remains `NOT_MARKED`, matching server enforcement (`400 INCOMPLETE_ROSTER_SUBMISSION`).
     - Supports all five server statuses (`PRESENT`, `ABSENT`, `LATE`, `HALF_DAY`, `EXCUSED`) and optional short remarks on roster save.
     - Identical already-recorded statuses (for instance earlier `CARD_SCAN` marks matched by roster save) are preserved cleanly by the server; differing statuses return `409 ATTENDANCE_CONFLICT` with conflicting student details for explicit resolution.
   - **ID Card Scan (`POST /api/v1/teacher/sections/{section_id}/attendance/card-scan`):**
     - Accessible from the `Scan Card` header action in `Mark Attendance` (`qr_code_scanner`).
     - Supports toggling scan mode (`PRESENT` or `LATE`), live camera QR/barcode scanning of `student_card_code`, and inline manual card-code entry fallback.
     - Respects multi-parent consent rules surfaced on each roster item (`attendance_card_granted` and `consent_state`): if either `DATA_PROCESSING` or `ATTENDANCE_CARD` consent is missing/revoked, card scan fails cleanly with `403 CONSENT_REQUIRED`; manual roster attendance still works with an explicit `"Consent Pending"` badge.
   - **Pre-cutoff corrections (`PATCH /api/v1/teacher/attendance/records/{record_id}`):**
     - Allows changing an already-marked student's status or remarks only while `session_status != "LOCKED"` and `!past_teacher_cutoff`.
     - Requires a non-blank `correction_reason` (`>= 3` characters) and sends `expected_version` for optimistic concurrency (`409 ATTENDANCE_VERSION_CONFLICT` triggers reload before retry).
   - **Privacy guard:** Teacher views never display or cache student email addresses or phone numbers (omitted by `TeacherRosterStudentItem` and `AttendanceEntryItem`).

### 2.3 Parent Requirements (Child Attendance, Consents, and Recovery Active in Phase 5)

1. **Parent Home (`Parent — Home`):**
   - Load actively linked children (`GET /api/v1/parent/children`). If multiple children are linked, display a clear child selector header at top (`Child Name · Grade · Admission No.`) switching all home, attendance, consent, and reset state safely.
   - Empty state when no active links exist directs the parent to contact their school office to link their child.
   - Today's status card summarizes the active child's attendance state (`Present`, `Absent`, `Late`, `Half Day`, `Excused`, or `Not Marked Yet`), `consent_summary` status chips (`Data Processing`, `ID Card Scan`, `Communications`), and direct navigation cards to `Attendance History`, `Consents & Privacy`, and `Student Password Help`.
2. **Attendance History (`Parent — Attendance History`):**
   - Fetch bounded dated history (`GET /api/v1/parent/children/{student_id}/attendance?from_date=&to_date=&limit=31&offset=0`), enforcing max `93`-day span and `to_date <= school_local_today`.
   - Show period summary counts (`total_days`, `marked_count`, `present_count`, `absent_count`, `late_count`, `half_day_count`, `excused_count`, `not_marked_count`, `consent_pending_count`) and paginated daily cards (`capture_mode`, `consent_state`, `was_corrected` badge with `corrected_at` timestamp).
   - Never expect or display staff names/IDs, internal `remarks`, `late_mark_reason`, or `correction_reason`.
   - When `DATA_PROCESSING` consent is revoked (`consent_summary.data_processing_granted == false` or `any_parent_revoked_data_processing == true`), continue showing the child's attendance history alongside a clear banner noting consent is currently withdrawn (consistent with Phase 3 legal-review policy).
3. **Consents and Child Password Assistance (`Consents & Trust` view adapted from `Parent — Trust Dashboard`):**
   - Display current effective decisions for `DATA_PROCESSING`, `ATTENDANCE_CARD`, and `COMMUNICATIONS`, plus the caller parent's append-only ledger (`GET /api/v1/parent/children/{student_id}/consents`).
   - Toggle decisions (`POST /api/v1/parent/children/{student_id}/consents`) with `captured_via: "MOBILE_APP"`, `consent_version`, and optional `notes`.
   - **Multi-parent veto clarity:** If `any_parent_revoked_*` is true while this parent previously granted consent (or vice versa), display clearly that one linked parent's revocation disables activation/card scanning until that parent personally re-grants.
   - **Confirmation before revoking `DATA_PROCESSING`:** Warn explicitly that withdrawing data-processing consent signs the student out of the student app immediately and pauses ID card scanning until consent is restored.
   - **Assisted child password reset (`POST /api/v1/parent/children/{student_id}/reset-password`):** Allows issuing a single-use `8`-character code (`2`-hour TTL, automatically revoking active student sessions) for an already-activated child. Display the returned code once in an ephemeral non-dismissible dialog (`Outside tap` disabled), never save it to device storage, and clear it from widget state on close.

### 2.4 Student Requirements (Self Attendance and Identity Active in Phase 5)

1. **Student Today (`Student — Today` adapted with Attendance & Identity):**
   - Show student profile summary from `GET /api/v1/auth/me` (`full_name`, `grade_level`, `admission_number`, `student_card_code`, school name) and recent self-attendance snapshot from `GET /api/v1/student/attendance`.
2. **My Attendance (Student Self View):**
   - Reuse the redacted `PersonalAttendanceEntryItem` contract (`GET /api/v1/student/attendance`, bounded `<= 93` days, paginated, explicit `NOT_MARKED` separate from `ABSENT`, `was_corrected` timestamp only, zero staff IDs or internal remarks).
3. **Parental Consent Withdrawal Gate:**
   - If parental `DATA_PROCESSING` consent is revoked while the student is offline/active, the backend revokes student refresh tokens (`token_version` bump) and rejects `/student/attendance` or `/auth/refresh` with `403 CONSENT_REQUIRED` / `401`. The mobile app clears session tokens cleanly and opens a calm dedicated status screen explaining that a parent or guardian must restore portal consent before signing back in.

---

## 3. Stitch Screen Audit and Backend Mapping

All **23 mobile screens** (`390px` width) and `Login — Role Selection` from Stitch project `"Trust-Centric School LMS"` (`projects/11574923330951839070`) were cataloged (read-only). Full HTML source was inspected for **17 mobile screens** (`Teacher` 8/8, `Parent` 7/7, `Student` 2/8: `Today` and `Submit Homework`); metadata (`title`, ID, mobile dimensions) was inspected for the remaining **6 future Student screens** whose HTML download dropped with an MCP HTTP/2 connection error (all 6 map to future unbuilt backend phases and stay hidden in Phase 5).

### 3.1 Auth Entry Mapping

| Stitch Screen | ID | Adaptation for `apps/mobile` | FastAPI Endpoints | Phase 5 Status |
| :--- | :--- | :--- | :--- | :--- |
| `Login — Role Selection` | `node_14488352131190843011` (`1280x1024`) | Refactored for vertical `390px` mobile layout showing strictly **Teacher**, **Parent**, **Student** cards plus links to Student Activation, Accept Invite, Forgot Password, and Assisted Reset Redemption | `POST /api/v1/auth/login`, `/refresh`, `/logout`, `/logout-all`, `GET /api/v1/auth/me`, `/accept-invite`, `/activate-student`, `/forgot-password`, `/reset-password`, `/redeem-assisted-reset` | **Active (PR 5A)** |

### 3.2 Teacher Screens (`8` Stitch Screens)

| # | Stitch Screen Title | Node ID | Inspection Level | Mapped FastAPI Endpoints | Phase 5 Disposition | Adaptation / Hiding Notes |
| :---: | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `Teacher — Today` | `node_8485541556033238318` | HTML + tokens | `GET /api/v1/teacher/sections`, `GET /api/v1/teacher/sections/{id}/attendance` | **Adapted (PR 5B)** | Keep greeting, date pill, and `"Mark <Section> Attendance"` action cards from real sections; hide unbuilt `Approve Lesson Videos`, `Enter Marks`, subject timetable periods, and unbuilt bottom tabs (`Syllabus`, `Homework`, `Doubts`). |
| 2 | `Teacher — Mark Attendance` | `node_2017529099179633375` | HTML + tokens | `GET /roster`, `GET /attendance`, `POST /roster`, `POST /card-scan`, `PATCH /attendance/records/{record_id}` | **Active (PR 5B)** | Matches Stitch header (`arrow_back`, section count, `Re-scan` / `Scan Card`), QR scan chips, and per-student status pills, expanded for all 5 server statuses (`PRESENT`, `ABSENT`, `LATE`, `HALF_DAY`, `EXCUSED`), `NOT_MARKED` indicator, consent state tags, correction modal (`correction_reason`), and lock/cutoff read-only state. |
| 3 | `Teacher — Syllabus Plan` | `node_5964652140043820687` | HTML inspected | None | **Hidden (PR 5D+)** | No `subjects`, `chapters`, or syllabus endpoints exist in `apps/api`. |
| 4 | `Teacher — Lesson Page` | `node_12953960478030990543` | HTML inspected | None | **Hidden (PR 5D+)** | No lesson notes, video approval, or daily quiz publishing APIs exist. |
| 5 | `Teacher — Homework & Submissions` | `node_7765526873491732705` | HTML inspected | None | **Hidden (PR 5D+)** | No homework assignment, photo upload, or submission grading APIs exist. |
| 6 | `Teacher — Student Doubts` | `node_15124308267964017716` | HTML inspected | None | **Hidden (PR 5D+)** | No student doubts or doubt-class scheduling APIs exist. |
| 7 | `Teacher — Question Paper Builder` | `node_2097854640238415` | HTML inspected | None | **Hidden (PR 5D+)** | No question bank or paper approval APIs exist. |
| 8 | `Teacher — Enter Marks` | `node_8542700488862264962` | HTML inspected | None | **Hidden (PR 5D+)** | No exams or marks-entry APIs exist. |

### 3.3 Parent Screens (`7` Stitch Screens)

| # | Stitch Screen Title | Node ID | Inspection Level | Mapped FastAPI Endpoints | Phase 5 Disposition | Adaptation / Hiding Notes |
| :---: | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `Parent — Home` | `node_11158615070885109996` | HTML + tokens | `GET /api/v1/parent/children`, `GET /api/v1/parent/children/{id}/attendance` | **Adapted (PR 5C)** | Keep child header, date chip, Today's Attendance summary card, and navigation tiles (`Attendance`, `Consents & Privacy`, `Reset Child Password`); hide unbuilt `Homework`, `Report Card`, `School Alert`, and `Fees` items. |
| 2 | `Parent — Trust Dashboard` | `node_15688530582027568040` | HTML inspected | `GET /api/v1/parent/children/{id}/consents`, `POST .../consents`, `POST .../reset-password` | **Adapted as Consents & Trust (PR 5C)** | Mock SLA rows (`SMS by 9:00 AM`, `Syllabus Speed`, `Homework Checking`, `Extra Doubt Help`) have no backend SLA API and stay hidden. Replace screen body with real parental consent toggles, append-only consent audit trail, and child password reset issuance until school SLA metrics exist. |
| 3 | `Parent — Attendance History` | `node_1658377781627300178` | HTML + tokens | `GET /api/v1/parent/children/{id}/attendance` | **Active (PR 5C)** | Matches summary card + reverse-chronological list (`Present`, `Absent`, `Late`, plus `Half Day`, `Excused`, `Not Marked`, `Consent Pending`), 93-day date window picker, pagination, and redacted `was_corrected` timestamp. Note: `"Gate scan: 8:28 AM"` copy uses server `marked_at` timestamp + `capture_mode` (`Card scan` vs `Class roll`). |
| 4 | `Parent — Homework & Quiz` | `node_3004411541629596014` | HTML inspected | None | **Hidden (PR 5D+)** | No homework or quiz APIs exist. |
| 5 | `Parent — Report Card` | `node_416568987638924945` | HTML inspected | None | **Hidden (PR 5D+)** | No marks, report card, or home-activity recommendation APIs exist. |
| 6 | `Parent — Fees & Receipts` | `node_8101113119448682184` | HTML inspected | None | **Hidden (PR 5D+)** | No billing, UPI payment, or receipt APIs exist. Also hide `Fees` tab in bottom nav. |
| 7 | `Parent — Raise & Track Concern` | `node_6974875792216162721` | HTML inspected | None | **Hidden (PR 5D+)** | No parent concern/voice ticket APIs exist. Also hide `Concern` tab in bottom nav. |

### 3.4 Student Screens (`8` Stitch Screens)

| # | Stitch Screen Title | Node ID | Inspection Level | Mapped FastAPI Endpoints | Phase 5 Disposition | Adaptation / Hiding Notes |
| :---: | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `Student — Today` | `node_3911927722712784097` | HTML + tokens | `GET /api/v1/auth/me`, `GET /api/v1/student/attendance` | **Adapted + Attendance Subview (PR 5C)** | Keep student greeting header (`Hi, <FirstName>`, `Class/Grade · Admission No.`) and surface real Identity (`student_card_code`) + Recent Attendance summary + link to full `My Attendance` history; hide `Homework`, `Daily Quiz`, `Lesson Check`, `Quiet Study Mode`, and bottom tabs `Resources`, `Doubt`, `Results`. |
| 2 | `Student — Submit Homework` | `node_10692816595687206342` | HTML inspected | None | **Hidden (PR 5D+)** | No homework attachment/submission upload APIs exist. |
| 3 | `Student — Daily Quiz` | `node_4870558605431678158` | Metadata only (`390x884`) | None | **Hidden (PR 5D+)** | No quiz engine APIs exist. |
| 4 | `Student — Lesson Check` | `node_6338016071973472619` | Metadata only (`390x884`) | None | **Hidden (PR 5D+)** | No lesson feedback APIs exist. |
| 5 | `Student — Ask a Doubt` | `node_7890882808149689201` | Metadata only (`390x884`) | None | **Hidden (PR 5D+)** | No student doubt submission APIs exist. |
| 6 | `Student — Learning Resources` | `node_12335447206503806517` | Metadata only (`390x884`) | None | **Hidden (PR 5D+)** | No resource library APIs exist. |
| 7 | `Student — Results` | `node_4213392919507569452` | Metadata only (`390x884`) | None | **Hidden (PR 5D+)** | No exam/result publication APIs exist. |
| 8 | `Student — Study Mode` | `node_5892555726828658808` | Metadata only (`390x884`) | None | **Hidden (PR 5D+)** | Focus timer / study session feature deferred until lesson/quiz content ships. |

---

## 4. Technical Architecture (`apps/mobile`)

### 4.1 Platform, Dependencies, and Directory Structure

- **Single Codebase Targets:** Android (`minSdkVersion 23`, required for Keystore-backed `flutter_secure_storage` AES encryption and CameraX scanning) and iOS (`13.0+`, Keychain + AVFoundation).
- **Recommended Core Packages (all pinned to exact/compatible audited versions at PR 5A):**
  - Navigation: `go_router`
  - State Management: `flutter_riverpod` (typed `AsyncNotifier` / `Notifier` controllers; cleanly overridable in widget/integration tests without codegen lock-in)
  - Networking: `dio` (custom interceptors for Bearer auth, `X-Client-Platform: mobile`, single-flight refresh, structured error parsing)
  - Secure Persistence: `flutter_secure_storage`
  - Camera QR/Barcode Scanning (PR 5B): `mobile_scanner` + `permission_handler`
  - Date / Localization Formatting: `intl` (and `flutter_localizations` for ARB setup)
- **Package Structure (`apps/mobile/`):**

```text
apps/mobile/
  pubspec.yaml
  analysis_options.yaml
  assets/
    fonts/
      PlusJakartaSans-Regular.ttf
      PlusJakartaSans-Medium.ttf
      PlusJakartaSans-SemiBold.ttf
      PlusJakartaSans-Bold.ttf
      NotoSansDevanagari-Regular.ttf
      NotoSansDevanagari-Medium.ttf
      NotoSansDevanagari-SemiBold.ttf
      NotoSansDevanagari-Bold.ttf
  lib/
    main.dart
    app.dart
    core/
      config/
        app_config.dart          # --dart-define API_BASE_URL + release HTTPS enforcement
      theme/
        vidya_tokens.dart        # Color, radius, spacing constants matching Stitch
        vidya_theme.dart         # Material 3 ThemeData (elevation 0, 1px borders)
      network/
        api_client.dart          # Dio factory + timeout settings + no-secret SafeLogger
        auth_interceptor.dart    # Bearer header + single-flight refresh + 409 grace retry
        api_error.dart           # Parsed FastAPI error codes -> plain user messages
      storage/
        token_store.dart         # In-memory access token + flutter_secure_storage refresh token
      permissions/
        camera_permission.dart   # Rationale check + denied/settings recovery state
    features/
      auth/                      # Login (Teacher/Parent/Student), Invite, Activate, Reset, Wrong-Role notice
      teacher/                   # Assigned sections, Today, Roster marking, Card/QR scan, Corrections
      parent/                    # Child switcher, Home, Attendance history, Consents, Assisted child reset
      student/                   # Student Today, Self attendance, Consent-required screen
      account/                   # Shared profile (/me), Sign out, Sign out all devices
    routing/
      app_router.dart            # go_router role-gated shell and deep-link validation
  test/                          # Unit, interceptor concurrency, repository, and widget tests
```

### 4.2 Design Tokens and UI Rules (VidyaSetu Stitch Parity)

Matches the VidyaSetu design system extracted directly from Stitch mobile HTML (`steps/5467` et al.) and aligns with `apps/web`:

- **Light-First Surface & Color Tokens:**
  - Canvas background: `#FAFAF9` (`background` / `surfaceContainerLow`)
  - Card & input surface: `#FFFFFF` (`surface`)
  - Borders & dividers: `1px` `#E7E5E4` (`outlineVariant`), muted border/icon ink `#6B6B73` (`outline` / `onSurfaceVariant`), active focus/period border `2px` `#4F46E5`
  - Text ink: `#18181B` (`onSurface`), secondary text `#6B6B73`
  - Primary action: `#4F46E5` (`primary`), text on primary `#FFFFFF`, soft highlight container `#EEF2FF` (`primaryContainer`) with `#4F46E5` text
  - Semantic status indicators (dots, outline pills, icon accents paired with text labels — never solid full-bleed color cards or color-only dots):
    - Present / Granted / Met: `#16A34A`
    - Late / Half Day / Consent Pending / Warning: `#D97706`
    - Absent / Revoked / Error: `#DC2626`
- **Elevation & Geometry:**
  - Zero drop shadows (`elevation: 0`, `surfaceTintColor: Colors.transparent` on `AppBar`, `Card`, `NavigationBar`, `Dialog`). Structure comes from `#FAFAF9` canvas vs `#FFFFFF` bordered cards (`1px` `#E7E5E4`).
  - Corner radii: `8dp` (`sm`), `12dp` (`md`: buttons, inputs, nav pills), `16dp` (`lg`: cards, sheets), `9999dp` (status pills & icon buttons).
  - Minimum interactive height: `48dp` for all primary/secondary buttons, roster toggles, and bottom-nav destinations.
- **Typography:**
  - Bundle `Plus Jakarta Sans` (`400`, `500`, `600`, `700`) with `fontFamilyFallback: ['Noto Sans Devanagari']` as local font assets under `assets/fonts/`. Never fetch Google Fonts at runtime so offline devices render cleanly and leak no telemetry to external CDNs.
  - Scale mapping from Stitch: `display-lg-mobile` (`32/40 w700`), `headline-md` (`24/32 w600`), `title-lg` (`18/26 w600`), `title-md` (`16/24 w600`), `body-lg` (`17/26 w400`), `body-md` (`16/24 w400`), `label-lg` (`15/20 w600`), `label-md` (`14/20 w600`), `label-sm` (`13/18 w500`).
  - Set `FontFeature.tabularFigures()` on attendance counts, roll numbers, dates, and timers so counters never jitter when toggled.

### 4.3 Role-Based Navigation (`go_router`)

Every authenticated session reads `user.role` from the validated `/login` or `/me` payload stored in `AuthState`:

- **Unauthenticated Routes (`/auth/*`):**
  - `/login` (role switcher: `Teacher` / `Parent` / `Student`; Student mode supports Admission No. vs Card Code toggle)
  - `/activate-student`
  - `/accept-invite` (supports deep-link query/route param prefill cleanly without writing token to logs)
  - `/forgot-password`, `/reset-password`, `/redeem-assisted-reset`
- **Wrong-Role Guard (`/web-portal-required`):**
  - If `user.role` is `SCHOOL_ADMIN` or `SUPER_ADMIN`, clear local tokens (`POST /auth/logout` best-effort + wipe `TokenStore`), block entry to any shell, and display a plain notice directing the user to sign in on the web portal.
- **Role Shells (only active backend destinations visible):**
  - **`TEACHER` Bottom Bar:** `Today` (`/teacher/today`) | `Attendance` (`/teacher/attendance` section picker) | `Account` (`/account`). Dedicated full-screen marking flow (`/teacher/sections/:sectionId/attendance`, matching Stitch `Nav: []`) pushes over the shell so accidental tab switches cannot discard unsaved roster edits.
  - **`PARENT` Bottom Bar:** `Home` (`/parent/home`) | `Attendance` (`/parent/attendance`) | `Consents` (`/parent/consents`) | `Account` (`/account`). Assisted child password reset opens cleanly from `Consents` or the child card on `Home`.
  - **`STUDENT` Bottom Bar:** `Today` (`/student/today`) | `Attendance` (`/student/attendance`) | `Account` (`/account`).
  - If Parental `DATA_PROCESSING` consent is inactive/revoked (`403 CONSENT_REQUIRED`), student navigates to `/consent-locked` with sign-out option and clear guardian instructions.

### 4.4 Secure Token Storage and Single-Flight Refresh Rotation

```text
  API Request ──▶ 401 UNAUTHORIZED (expired access JWT)
                        │
                        ▼
               [AuthInterceptor]
          Is _refreshCompleter active?
           ├── YES ──▶ await _refreshCompleter.future
           └── NO  ──▶ create Completer, read refresh_token from flutter_secure_storage
                        │
                        ▼
            POST /api/v1/auth/refresh
            Headers: { X-Client-Platform: mobile }   (NO Origin header, NO Cookie)
            Body:    { refresh_token: "..." }
             │
             ├── 200 OK ──▶ Store new refresh_token in flutter_secure_storage
             │              Update access_token + user/school in memory
             │              Complete future(true) ──▶ Replay failed request ONCE
             │
             ├── 409 REFRESH_CONCURRENT_RETRY (inside server 10s grace window)
             │          ──▶ Do NOT revoke/wipe storage. Wait 200ms, re-read
             │              flutter_secure_storage (retry once cleanly; max 2 attempts)
             │
             └── 401 TOKEN_REUSE_DETECTED / INVALID_REFRESH_TOKEN
                 or 403 ACCOUNT_INACTIVE / CONSENT_REQUIRED
                        ──▶ Wipe memory + flutter_secure_storage,
                            complete future(false), route to /login or /consent-locked
```

Key design rules matching `apps/api/app/core/transport.py` and `apps/api/app/services/auth_sessions.py`:

1. **`access_token` stays in memory only** inside `TokenStore` (`15`-minute server lifetime), never persisted to disk, `SharedPreferences`, or SQLite.
2. **`refresh_token` is stored in `flutter_secure_storage`:**
   - Android: `EncryptedSharedPreferences` backed by Android Keystore (`resetOnError: true` so corrupted keystore keys degrade safely to re-login rather than crashing on startup). Also set `android:allowBackup="false"` and exclude `FlutterSecureStorage` files from Android Auto Backup / `dataExtractionRules` so refresh tokens are never backed up unencrypted or across devices.
   - iOS: Keychain (`KeychainAccessibility.first_unlock_this_device`) so tokens remain excluded from unencrypted backups while usable across foreground/resume.
3. **Never combine Cookie and Mobile JSON transports:** Never send cookies or browser `Origin` headers; always attach `X-Client-Platform: mobile` (`_validate_client_platform_header` + `resolve_login_transport`).
4. **Proactive background-resume check:** When `AppLifecycleState.resumed` triggers after idle time and in-memory `access_token` is missing or within `60` seconds of expiry, acquire the same `_refreshCompleter` single-flight lock before dashboard widgets fire parallel API calls.
5. **Bounded `409` grace retries:** `REFRESH_SESSION_RULE` enforces `12` requests per `60` seconds per token family (`RateLimiter`). Capping concurrent retry follow-ups avoids hitting `429` lockouts during transient concurrency.

---

## 5. Security, Privacy, Permissions, and Offline/Conflict Handling

### 5.1 Transport, Secrets, and Zero-PII Logging

1. **TLS Enforcement in Release Builds:** Inject `API_BASE_URL` via `--dart-define`. `AppConfig.validate()` allows `http://localhost:*` or `http://10.0.2.2:*` (Android emulator loopback) only when `!kReleaseMode` (`dart.vm.product == false`). Any non-HTTPS URL in release builds fails startup cleanly, and Android `usesCleartextTraffic` must stay `false` in release manifests (using an explicit debug-only `network_security_config.xml` if needed for local development).
2. **Strict No-Secret / No-PII Logs:** Never use `print()` or log request/response JSON bodies, `Authorization` headers, `refresh_token`, `access_token`, passwords, `activation_code`, `reset_code`, `student_card_code`, emails, phone numbers, or child full names in console logs or future crash reporters. Safe HTTP telemetry records only HTTP method, anonymized route pattern (with UUIDs masked or excluded), HTTP status code, elapsed milliseconds, and response `X-Request-Id`.
3. **Keyboard & Form Hygiene:** Set `autocorrect: false`, `enableSuggestions: false`, and `obscureText: true` on passwords; disable predictive text/spellcheck (`enableSuggestions: false`, `autocorrect: false`) on `school_code`, `activation_code`, `reset_code`, and `student_card_code` inputs so third-party IME keyboards do not cache school identifiers or codes.
4. **Ephemeral One-Time Code Handling:** Activation codes (if tested/entered) and Parent-issued child `reset_code` displays hold the code in local modal widget state only, never persist to preferences or state caches, clear controller buffers when closed or backgrounded, disable outside-tap dismissal on the issued reset-code sheet, and remind parents verbally/visually that the code expires in `2` hours.

### 5.2 Camera / QR Scanning Permission and Fallback (`PR 5B`)

1. **Just-in-time permission request:** Request `Permission.camera` strictly when a Teacher opens the `Scan Card` sheet, never on login or Teacher Home.
2. **Clear rationale dialog:** Before triggering the OS prompt, explain briefly: `"Camera access lets you scan student ID cards for attendance. Images stay on your device and are never saved."`
3. **Permanent denial & broken-camera fallback:**
   - If denied permanently, offer an `Open Settings` button (`openAppSettings()`) plus an inline `Type Card Code` text input on the exact same sheet so attendance marking works without camera access.
   - Normalize typed or scanned `student_card_code` with trim + uppercase matching server lookup (`StudentProfile.student_card_code`).
4. **Lifecycle safety & scan throttling:**
   - Immediately stop/pause the camera controller on `AppLifecycleState.inactive` / `paused`, tab switch, or modal close (`dispose()`).
   - Never persist captured camera frames to disk or photo library.
   - Apply a per-card client debounce (`2` seconds per scanned code + disable duplicate simultaneous requests) so holding a printed card steady does not spam `POST /card-scan`.

### 5.3 Server-Enforced Isolation and Consent Enforcement

1. **Tenant (`school_id`) & Section Isolation:** Teachers see only sections actively assigned to them (`GET /api/v1/teacher/sections`). Guessing another section UUID or school ID returns `403`/`404` from the server; the mobile app handles `403`/`404` gracefully by popping back to Today with a plain message rather than caching empty/stale shells.
2. **Student PII Omission for Teachers:** Teacher roster and attendance endpoints omit student email and phone numbers; Teacher models do not define email/phone properties.
3. **Parent-Child Isolation & Redacted History:** `GET /api/v1/parent/children` and `/attendance` isolate strictly to `LinkStatus.ACTIVE` links in the caller's school. Both Parent and Student attendance views receive redacted `PersonalAttendanceEntryItem` objects (zero staff IDs, zero internal remarks, zero `correction_reason` text — showing only `was_corrected` + `corrected_at`).
4. **Consent Enforcement:**
   - Student activation requires `DATA_PROCESSING`; student self-view requires active `DATA_PROCESSING`.
   - Teacher card scan (`POST /card-scan`) requires both `DATA_PROCESSING` and `ATTENDANCE_CARD`; if either is missing/revoked, `403 CONSENT_REQUIRED` explains plainly that card scanning is disabled until parental consent is active, prompting manual roster attendance (`CONSENT_PENDING`) instead.
   - Parent `Consents` UI prevents optimistic state faking by always reloading `ConsentSummaryResponse` from the server after every `POST /consents` write (`captured_via: "MOBILE_APP"`).

### 5.4 Unstable Network, Retries, and Concurrent Conflict Resolution

Classroom Wi-Fi and cellular links drop frequently; Phase 5 handles retries safely **without silent overwrites** and without introducing a multi-day offline local queue yet (multi-day offline sync stays deferred per the Phase 3 roadmap):

1. **Roster Batch Save (`POST /api/v1/teacher/sections/{section_id}/attendance/roster`):**
   - Generate one UUID v4 `client_request_id` per unchanged draft state.
   - If a request fails due to timeout or connection drop, retain unsaved changes in local screen state and keep the **same `client_request_id`** so tapping **Retry Save** hits server idempotency cleanly (`200` idempotent replay if the original write actually committed).
   - If the teacher changes any student status, remark, `submit` flag, or date after an attempt, mint a new `client_request_id` immediately so the client never collides unintentionally. If `409 IDEMPOTENCY_CONFLICT` still occurs, prompt the user to reload latest attendance.
   - **Conflicting mark resolution (`409 ATTENDANCE_CONFLICT`):** When two teachers save or card scans arrive between page load and submit, the server returns `details.conflicts` listing `{ student_id, existing_record_id, existing_status, existing_version, requested_status }` without saving inconsistent rows. The UI highlights conflicted students side by side (`Saved on server: Late` vs `Your selection: Present`) so the teacher explicitly chooses either **Adopt Server Marks & Retry Rest** or opens individual **Correct Mark** dialogs (when pre-cutoff & unlocked) with a mandatory `correction_reason`.
2. **Card Scan Idempotency & Conflict (`POST /api/v1/teacher/sections/{section_id}/attendance/card-scan`):**
   - Re-scanning the same card with identical section, date, and status (`PRESENT` or `LATE`) succeeds idempotently (`idempotent_replay: true`, subtle `"Already marked Present"` feedback).
   - Scanning a card whose student already has a different status on that date returns `409 ATTENDANCE_CONFLICT` — show an immediate banner (`"Already marked Absent today"`), never silently overwrite, and offer a `Correct Status` shortcut (requiring reason) if allowed before cutoff.
3. **Correction Optimistic Locking (`PATCH /api/v1/teacher/attendance/records/{record_id}`):**
   - Always submit `expected_version` from the currently displayed `AttendanceEntryItem.version`.
   - On `409 ATTENDANCE_VERSION_CONFLICT`, show `"Updated by another staff member — reloading latest record"` instead of overwriting their change.
4. **Lock and Cutoff Enforcement:**
   - When `session_status == "LOCKED"` (`403 ATTENDANCE_LOCKED`) or `past_teacher_cutoff == true` (`403 CORRECTION_WINDOW_CLOSED`), switch the UI immediately to read-only mode with a clear notice (`"Edit window closed — ask a School Admin to make changes"`).
5. **Rate-Limit UX (`429` with `Retry-After`):**
   - Parse `Retry-After` header seconds on auth and activation lockouts and show a calm countdown (`"Too many tries. Please wait N seconds before trying again."`) while disabling repeated button taps.

---

## 6. Phased PR Split and Verification Plan

| PR | Branch Name | Scope | Required Tests & Checks |
| :--- | :--- | :--- | :--- |
| **PR 5A** | `feature/mobile-auth-setup` | Scaffold `apps/mobile` (Android + iOS); bundle self-hosted Plus Jakarta Sans + Noto Sans Devanagari; VidyaSetu `ThemeData`; `AppConfig` TLS guard; `flutter_secure_storage` + memory token store; `Dio` `AuthInterceptor` (`X-Client-Platform: mobile`, single-flight refresh, `409` grace retry, `TOKEN_REUSE_DETECTED` cleanup); role login UI (Teacher, Parent, Student admission & card code); wrong-role web redirect guard; Accept Invite, Activate Student, Forgot/Reset Password, Redeem Assisted Reset; Account & Logout/Logout All; CI workflow (`flutter analyze`, `flutter test`, Android debug/release compile verify, gitleaks). | Unit tests for single-flight lock (5 concurrent `401`s -> 1 `/refresh`), `409` bounded retry without wipe, `401` reuse cleanup, release HTTPS enforcement; widget tests for role forms, activation/reset validators, wrong-role block, zero secret logging. |
| **PR 5B** | `feature/mobile-teacher-attendance` | Teacher `Today` assigned sections (`GET /teacher/sections`); `Mark Attendance` screen (`GET /roster`, `GET /attendance`); `NOT_MARKED` separation + partial save (`submit: false`) vs complete submit (`submit: true`); `client_request_id` retry + `409 ATTENDANCE_CONFLICT` diff modal; live QR/barcode card scan (`mobile_scanner` + `permission_handler` + manual `student_card_code` fallback + `403 CONSENT_REQUIRED` banner); pre-cutoff `PATCH /attendance/records/{id}` correction modal (`expected_version`, `correction_reason >= 3`, `409 ATTENDANCE_VERSION_CONFLICT` reload); read-only lock/cutoff states. | Repository & widget tests verifying `NOT_MARKED` never converts to `ABSENT`, `submit: true` disabled when unmarked students remain, `client_request_id` preserved on network retry & rotated on edit, `409` conflict diff rendering, camera denied fallback to manual entry, lock/cutoff read-only UI, no email/phone fields in Teacher models/views. |
| **PR 5C** | `feature/mobile-parent-student-views` | Parent `Home` (multi-child switcher + consent pills + today's snapshot); `Parent — Attendance History` (bounded `<= 93` day window, pagination, redacted items with `was_corrected`, works when consent revoked with banner); `Consents & Trust` view (`GET`/`POST /consents` via `MOBILE_APP`, revocation confirmation modal, single-use 8-char `reset-password` modal with non-persistent state & Android `FLAG_SECURE` option); Student `Today` + `My Attendance` (`GET /auth/me`, `GET /student/attendance`, `CONSENT_REQUIRED` lock view); `CHANGELOG.md` update. | Widget & repository tests verifying child switching updates all panels, 93-day bound checks, consent revocation warning & post-revocation notice, ephemeral child reset code cleared on close, no staff IDs or `correction_reason` rendered in parent/student UI, zero unbuilt tabs (`Syllabus`, `Fees`, `Homework`, `Doubts`, etc.). |
| **PR 5D+** | Future PRs (gated) | Incrementally unhide Stitch Teacher (`Syllabus`, `Lesson Page`, `Homework`, `Doubts`, `Question Paper`, `Marks`), Parent (`Homework & Quiz`, `Report Card`, `Fees`, `Concerns`), and Student (`Homework`, `Daily Quiz`, `Lesson Check`, `Doubt`, `Resources`, `Results`, `Study Mode`) screens only as corresponding FastAPI backend phases merge. | End-to-end API integration and Flutter widget tests per module before enabling its route/tab. |

---

## 7. Open Questions for Approval

Please confirm or adjust these decisions before PR 5A starts:

1. **Parent bottom navigation tabs before Fees / Concerns / Trust SLA APIs exist:** Stitch shows `Home | Trust | Fees | Concern`. Should PR 5C render `Home | Attendance | Consents | Account` with zero dead tabs, and rename/add `Fees`, `Concerns`, and SLA metrics later when their backend APIs ship? *(Recommended: Yes — keeps every tab backed by live APIs with zero dead links.)*
2. **Parent language selector (`EN | हिं | मरा`) and `Listen` read-aloud button:** Should PR 5A–5C wire Flutter `intl`/ARB localization architecture while shipping verified English copy first, then add full reviewed Hindi/Marathi translations and optional device TTS (`flutter_tts`) in a dedicated localization PR? *(Recommended: Yes — avoids mixed English/machine-translated parent trust screens during initial rollout.)*
3. **Android screenshot prevention (`FLAG_SECURE`) scope:** Should Android `FLAG_SECURE` be enabled specifically while the parent assisted reset code modal (or invite/activation secret entry) is open, rather than app-wide, so parents can still screenshot or save monthly attendance summaries if they wish? *(Recommended: Scope `FLAG_SECURE` to one-time reset/activation code screens only.)*
4. **Student card code display on `Student — Today`:** Should `Student — Today` display `student_card_code` as readable text (or toggleable text + on-screen QR) for classroom check-in when a printed ID card is lost/forgotten, or stay text-only if campus policy restricts phone use during roll call? *(Recommended: Display `student_card_code` text inside Student Identity card in PR 5C; add on-screen QR rendering only if school operations approve phone-screen scanning.)*
5. **Flutter state management and scanner stack:** Approve `flutter_riverpod` + `go_router` + `dio` + `flutter_secure_storage` + `mobile_scanner` + `permission_handler`, targeting Android `minSdkVersion 23` and iOS `13.0+`. *(Recommended: Yes — well-maintained packages with straightforward testing and clean separation.)*
6. **GitHub Actions CI for Flutter in PR 5A:** Approve running `flutter analyze`, `flutter test`, and Android APK build verification on Ubuntu CI runners alongside existing backend/web/gitleaks checks (deferring macOS iOS archive builds until Apple signing/macOS runners are needed). *(Recommended: Yes — fast Ubuntu CI coverage without runner cost overhead.)*
