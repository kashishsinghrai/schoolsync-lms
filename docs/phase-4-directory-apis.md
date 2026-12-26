# Phase 4 Prerequisite: School Admin Directory & Profile Edit APIs

Status: Ready for Implementation (`feature/directory-apis`)
Scope: Backend APIs required for the `SCHOOL_ADMIN` directory, invite tracker, and profile edit screens in [phase-4-admin-web-plan.md](file:///E:/coding/schoolsync-lms/docs/phase-4-admin-web-plan.md).

## 1. Requirements & Acceptance Criteria

1. **Paginated, Searchable School Directories (`SCHOOL_ADMIN` only):**
   - `GET /api/v1/school/teachers` lists teachers in the caller's school with escaped case-insensitive search (`q` across `full_name`, `email`, `phone`), `is_active` and `section_id` filters, active assigned-section summaries, `total`, `limit` (`1..100`, default `20`), and `offset`.
   - `GET /api/v1/school/students` lists students in the caller's school with escaped search (`q` across `full_name`, `admission_number`, `student_card_code`, `email`, `phone`), `grade_level`, `is_active`, `activated`, `section_id`, `academic_year_id`, and `has_active_parent` filters, active enrolment context, active parent count, and effective consent flags (`data_processing_granted`, `attendance_card_granted`), plus pagination metadata.
   - `GET /api/v1/school/parents` lists parents in the caller's school with escaped search (`q` across `full_name`, `email`, `phone`), `is_active` and `has_linked_students` filters, actively linked student summaries, and pagination metadata.
   - `GET /api/v1/school/invites` lists onboarding invites in the caller's school with escaped search (`q` across `email`, `phone`), derived lifecycle `status` filter (`PENDING`, `ACCEPTED`, `EXPIRED`, `REVOKED`), `role` filter, and pagination metadata without ever returning `token_hash`.

2. **Audited Profile & Contact Edits (`SCHOOL_ADMIN` only):**
   - `PATCH /api/v1/school/teachers/{teacher_id}` updates allowed fields (`full_name`, `email`, `phone`, `is_active`).
   - `PATCH /api/v1/school/parents/{parent_id}` updates allowed fields (`full_name`, `email`, `phone`, `is_active`).
   - `PATCH /api/v1/school/students/{student_id}` updates allowed fields (`full_name`, `grade_level`, `email`, `phone`, `is_active`), leaving `admission_number` and `student_card_code` immutable.
   - Empty PATCH payloads and explicit `null` on non-nullable fields (`full_name`, `is_active`) return `422`.
   - Every profile edit runs inside a locked transaction (`SELECT ... FOR UPDATE`), writes an `AuditLog` (`before_state`, `after_state`), and rejects non-existent, wrong-role, or cross-school IDs with `404`.

3. **Account Integrity & Session Safety:**
   - Removing both `email` and `phone` on a `TEACHER` or `PARENT` is rejected cleanly (`422 LOGIN_IDENTIFIER_REQUIRED`) because non-student accounts have no `username`.
   - `STUDENT` accounts keep `username = admission_number.lower()`, so `email` and `phone` remain optional and clearable.
   - Duplicate non-null `email` or `phone` within `(school_id, role)` returns `409 EMAIL_ALREADY_EXISTS` or `409 PHONE_ALREADY_EXISTS`, including under concurrent updates.
   - Setting `is_active = false` on any user atomically increments `token_version` and revokes active `refresh_tokens` so active web/mobile sessions cannot continue.

## 2. Security & Privacy Controls

- **Authorization & School Isolation:** All directory routes require `require_school_roles(UserRole.SCHOOL_ADMIN)` (`APPROVED` school only). Unauthenticated callers receive `401`; `TEACHER`, `PARENT`, `STUDENT`, and `SUPER_ADMIN` receive `403`; pending/suspended schools receive `403`.
- **No Cross-School Data Leakage:** Every list query filters by `school_id == school_admin.school_id`. Related filters (`section_id`, `academic_year_id`) verify tenant ownership in predicates and return empty sets for foreign UUIDs. Every `PATCH` locks on `(id, school_id, role)` and returns uniform `404` on mismatch.
- **SQL Wildcard Escaping:** User-supplied `q` search strings escape `\`, `%`, and `_` before `ILIKE ... ESCAPE '\'` so punctuation cannot broaden pattern matching.
- **No Platform PII Leakage:** `TEACHER_PROFILE_UPDATED` and `PARENT_PROFILE_UPDATED` audit `entity_type = "user"`, whose PII keys (`full_name`, `email`, `phone`, `is_active`) are stripped by `audit_query.py`'s allowlist before `SUPER_ADMIN` sees any metadata. `STUDENT_PROFILE_UPDATED` audits `entity_type = "student_profile"`, which is excluded from `GET /api/v1/platform/audit-logs`.

## 3. PostgreSQL & Security Test Coverage (`test_directory_apis.py`)

- Role enforcement (`403` for `TEACHER`, `PARENT`, `STUDENT`, `SUPER_ADMIN`, suspended school; `401` unauthenticated).
- Cross-school isolation: School B admin sees zero School A rows across all four directories and gets `404` attempting `PATCH` on School A teachers, parents, students, or mismatched-role IDs.
- Escaped `ILIKE` search (`%` and `_` treated literally), multi-filter combinations, and deterministic pagination (`limit`, `offset`, `total`).
- All four invite states (`PENDING`, `ACCEPTED`, `EXPIRED`, `REVOKED`) filtered accurately and excluding `token_hash`.
- Contact uniqueness (`409` on duplicate email/phone in same role vs allowed same contact in different role/school), teacher/parent `LOGIN_IDENTIFIER_REQUIRED` guard, student optional contact clearing, immutable `student_card_code` rejection (`422 extra_forbidden`), immediate access + refresh revocation on deactivation, and school vs platform audit privacy assertions.
