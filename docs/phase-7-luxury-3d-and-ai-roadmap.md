# Phase 7 Design & Delivery Roadmap — Pan-India Luxury 3D UI, Platinum Identity & Follow-up AI Slices

## 1. Purpose & Design Authority
This specification maps the approved Google Stitch design system (`projects/8371392186948069119`, asset `assets/4463816425395198891`) onto the VidyaSetu Admin Web client (`apps/web`) and Flutter Mobile application (`apps/mobile`) while keeping every Phase 2–6 backend database invariant untouched.

- **Board & Regional Neutrality:** VidyaSetu supports CBSE, ICSE/CISCE, NCERT, IB, Cambridge, and all Indian State and Union Territory Education Boards equally with zero hardcoded state bias.
- **Tactile Light-First Luxury Material System:**
  - **Canvas (`#F7F6F2`):** Warm institutional ivory for glare-free extended administration and study sessions.
  - **Elevated Porcelain Surfaces (`#FFFFFF`):** Top specular bevel (`1px` inset light), `#E6E2D8` warm stone border, and soft layered ambient shadow.
  - **Recessed Surface Wells (`#EFECE4`):** Inset tab tracks, filter wells, and summary strips.
  - **Primary Brand Accent (`#2E3A8C`):** Royal Sapphire Indigo (`#232D72` hover, `#EEF0FA` soft wash) paired with Burnished Champagne Gold (`#B4832C`, hairline `#E5CFA0`) for institutional crests and seals.
  - **Deterministic vs AI Boundary Badges:**
    - **Deterministic Authority (`#0D7A5F` Emerald Trust Green):** Used on append-only audit ledgers, DPDP parental consent status, `BIGINT` paise receipts (`REC-YYYY-NNNN`), attendance locks, and verified question banks.
    - **AI-Assisted Draft (`#B45309` Amber Review Gate):** Explicit pill badge (`AI Draft — Review Required`) marking every model-generated artifact that requires Teacher or School Admin approval before students see it.
  - **Platinum Student Identity & Pass Card (`#0F172A -> #1E293B -> #111827`):** Brushed titanium dark metallic card surface with specular sheen, subtle 3D tilt/shimmer interaction (respecting `prefers-reduced-motion` on web and battery/accessibility settings on mobile), admission/card identifiers in tabular monospace figures, and live attendance/consent seals.

## 2. Preserved Backend & Security Invariants (Zero Breaking Schema Changes in PR A / PR B)
Neither PR A nor PR B alters PostgreSQL tables, Alembic revisions, or deterministic server guards:
1. Strict multi-tenant isolation by `school_id` and composite foreign keys.
2. Financial integrity using integer `BIGINT` paise and sequential school-locked `REC-YYYY-NNNN` receipts.
3. Append-only `audit_logs`, `parent_consents`, `fee_payments`, `concern_updates`, and `doubt_messages` triggers.
4. Parental `DATA_PROCESSING` and `ATTENDANCE_CARD` consent gating enforced at FastAPI endpoints; admin offline consent forms never override personal parent revocations.
5. `AIGatewayProvider` boundary stripping PII before prompts leave the server and tagging AI outputs with `human_verified=false`.
6. Self-hosted typography on Web (`font-src 'self'` CSP unchanged; no external font CDNs) and bundled fonts on Mobile (`PlusJakartaSans` + `NotoSansDevanagari`).

## 3. Small, Reviewable PR Split

### PR A — `feature/web-luxury-3d-ui` (Web Design Tokens, Onboarding Routes & Exams Polish)
**Scope (`apps/web` + `docs/` + `CHANGELOG.md`):**
1. **Design Tokens & Tactile 3D Surface System:** Update `apps/web/src/styles/tokens.css`, `apps/web/src/index.css`, and boundary/table/card styling to the Warm Ivory / Royal Indigo / Champagne Gold / Emerald Trust palette with reduced-motion support.
2. **Platinum Student Pass Card Preview (`PlatinumStudentCard.tsx`):** Reusable luxury brushed-titanium student card component showing Student Name, School Name/Code, Board badge, Admission Number, Attendance Card Code, Class/Section placement, and live `DATA_PROCESSING` / `ATTENDANCE_CARD` seals, accessible directly from the `/people` Student Directory row (`Student Pass` modal) without touching stored credentials or exposing one-time activation/reset codes outside `OneTimeCodeModal`.
3. **Question Bank Option D Fix (`QuestionBankPanel.tsx`):** Add optional `Option D` input alongside `Options A, B, C` and include `D` in the MCQ options payload and answer key guidance when populated (`POST /api/v1/school/question-bank` already supports up to 6 options).
4. **Manual Verified-Question Picker in Quizzes & Papers (`QuizzesPapersPanel.tsx`):** Add a dedicated `Build Verified Quiz` workflow wired to existing `POST /api/v1/school/quizzes` where admins/teachers pick only verified (`human_verified=true`) bank questions filtered by class/subject alongside the existing `Draft Quiz` AI generator (`POST /api/v1/school/quizzes/ai-generate`).
5. **Public Onboarding Routes (`/register-school` and `/accept-invite`):**
   - `/register-school`: Public self-registration form posting to `POST /api/v1/auth/register-school` with an All-India Board selector (CBSE, ICSE/CISCE, NCERT, IB/Cambridge, and all 28 State & UT Boards), school code normalization, 12-character password enforcement, and clear next-step guidance (`Verify Email -> Platform Approval`).
   - `/accept-invite`: Public activation page reading `?token=` and posting to `POST /api/v1/auth/accept-invite`, enforcing required full name (`>= 2` chars) and password (`>= 8` chars for invited users / `>= 12` recommended for school admins).
   - Link `/register-school` and `/accept-invite` cleanly from the login experience while keeping existing routes (`/login`, `/platform/login`, `/verify-email`, `/forgot-password`, `/reset-password`) and plain-language rules intact.
6. **`?next` Sign-Out & Cross-Portal Scoping Fix (`AuthContext.tsx`, `RouteGuards.tsx`, `redirect.ts`, `LoginPage.tsx`):**
   - Clicking `Sign Out` or `Sign Out All Devices` sets an explicit sign-out flag so `<RequireAuth>` redirects cleanly to `/login` or `/platform/login` without appending `?next=<signed-out-path>`.
   - `RedirectIfAuthenticated`, `LoginPage`, and portal role switches strip or ignore cross-portal `?next` paths (for example `/platform/*` is ignored when signing in via School Admin, and school routes are ignored when signing in via Platform Admin).

### PR B — `feature/mobile-luxury-3d-ui` (Flutter Luxury 3D Tokens, Platinum Pass & Multi-Locale Polish)
**Scope (`apps/mobile` + `CHANGELOG.md`):**
1. **Mobile Luxury 3D Design System (`vidya_tokens.dart`, `vidya_theme.dart`, `vidya_components.dart`):** Apply the matching Warm Ivory (`#F7F6F2`), Royal Sapphire (`#2E3A8C`), Champagne Gold (`#B4832C`), Emerald Trust (`#0D7A5F`), tabular numeric styling, beveled elevated cards, and explicit `AI Draft — Review` vs `Verified Trust` chips.
2. **Flagship Platinum Student Identity Card (`student_today_screen.dart`):** Render the tactile titanium-obsidian Student Pass with subtle shimmer/tilt interaction, board-agnostic institutional header, Admission & Attendance Card identifiers (preserving text-only card identity with zero spoofable client QR generation), and live parental consent status seals.
3. **Role Workspace Surface Polish & Localization (`en` / `hi` / `mr`):** Refresh Teacher (`Today`, `Homework`, `Doubts`, `Paper Builder`, `Marks`, `Concerns`), Student (`Today`, `Attendance`, `Resources`, `Quiz`, `Results`, `Study Mode`), and Parent (`Home`, `Attendance`, `Consents`, `Fees`, `Concerns`, `Trust Dashboard`) surfaces with consistent elevation, Indian date/rupee alignment, and updated ARB keys across English, Hindi, and Marathi.

## 4. Explicit Follow-Up Slices (Deferred Beyond PR A / PR B)

The two advanced AI-assisted features previewed in the Stitch concept **require new database tables, migrations, and `AIGatewayProvider` methods**, so they are intentionally scheduled as **PR 7C (Backend Schema + AI Gateway + Web/Mobile UI)** after PR A and PR B:

| Feature | Why Deferred From PR A / PR B | Planned PR 7C Scope |
| :--- | :--- | :--- |
| **Mind Map Generator** | Current schema (`0007`) has syllabus chapters/topics and lesson summaries but no persistence model for structured mind-map graphs or approval state. | Add `mind_maps` table (`school_id`, `chapter_id`, `nodes_json`, `edges_json`, `ai_generated`, `human_verified`), `AIGatewayProvider.generate_mind_map`, PII scrubber hook, teacher verify/publish gate, and interactive SVG/canvas viewer in Teacher & Student Study Mode. |
| **Prediction-Based Model Paper (Teacher-Verified Practice Draft)** | Current `question_papers` schema models fixed blueprint selections; weighted historical trend analysis + exam-prediction metadata requires dedicated storage and disclaimers. | Add `prediction_model_papers` and weightage analysis fields, `AIGatewayProvider.generate_prediction_model_paper`, explicit `"Practice Draft — Teacher Verified"` watermark, mandatory teacher review (`human_verified=false -> true`) before student visibility, and Web/Mobile builder/viewer flows. |

## 5. LLM Gateway Rollout & Free-Tier Testing Strategy (Non-Breaking)
- **Local & CI Default (`AI_PROVIDER=mock`):** Deterministic responses verify every draft, quiz, paper blueprint, and Study Mode UI flow without external API keys or network calls.
- **Free-Tier Smoke Testing (`AI_PROVIDER=custom_llm`):** Point `CUSTOM_LLM_URL` to an OpenAI-compatible proxy or free-tier Gemini AI Studio / Gemma / OpenRouter staging adapter with `APP_ENV=staging`, verifying JSON schema validation, timeout fallbacks, and PII scrubbing before enabling teacher-assisted drafting in pilot schools.
- **Future Custom Model Swap:** Replace `CUSTOM_LLM_URL` with VidyaSetu's fine-tuned Indian-curriculum RAG/LLM inference service inside `apps/api/app/services/ai_gateway.py` with zero changes to FastAPI routes, PostgreSQL constraints, or Web/Mobile clients.

## 6. Acceptance & Security Verification Matrix
- **PR A Checks (`apps/web`):** `npm run lint`, `npm run typecheck`, `npx vitest run --fileParallelism=false` (including new tests for `PlatinumStudentCard`, Question Bank Option D, manual verified quiz picker, `/register-school`, `/accept-invite`, and `?next` sign-out scoping), `npm run build`, `npm audit --omit=dev`, `gitleaks`, and full GitHub Actions CI green.
- **PR B Checks (`apps/mobile`):** `flutter gen-l10n`, `flutter analyze --no-pub --fatal-infos`, `flutter test -r expanded` (verifying Luxury tokens, Platinum Student Card widget, consent gate presentation, and `en`/`hi`/`mr` localization switch persistence), `gitleaks`, and full GitHub Actions CI green.
