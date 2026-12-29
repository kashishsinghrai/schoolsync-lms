// Vitest integration tests for School Admin attendance dashboard, marking, overrides, and locks.

import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from '../App'
import { AuthProvider } from '../auth/AuthContext'
import { resetAuthBootstrapForTests } from '../auth/useAuth'
import type {
  AttendanceEntryItem,
  DailyAttendanceReportResponse,
  SectionAttendanceResponse,
} from '../types/attendance'

const SCHOOL_ID = '22222222-2222-2222-2222-222222222222'
const YEAR_ID = '33333333-3333-3333-3333-333333333333'
const CLASS_ID = '44444444-4444-4444-4444-444444444444'
const SEC_A_ID = '55555555-5555-5555-5555-555555555551'
const SEC_B_ID = '55555555-5555-5555-5555-555555555552'
const STU_1_ID = '66666666-6666-6666-6666-666666666661'
const STU_2_ID = '66666666-6666-6666-6666-666666666662'
const REC_1_ID = '77777777-7777-7777-7777-777777777771'
const SESS_A_ID = '88888888-8888-8888-8888-888888888881'
const SESS_B_ID = '88888888-8888-8888-8888-888888888882'

const SCHOOL_ADMIN = {
  id: '11111111-1111-1111-1111-111111111111',
  school_id: SCHOOL_ID,
  role: 'SCHOOL_ADMIN' as const,
  full_name: 'Meera Kulkarni',
  email: 'meera@svm.edu',
  phone: null,
  username: null,
  must_change_password: false,
  email_verified_at: '2026-12-01T09:00:00Z',
  activated_at: '2026-12-01T09:00:00Z',
  last_login_at: '2026-12-29T06:00:00Z',
}

const SCHOOL = {
  id: SCHOOL_ID,
  name: 'Saraswati Vidya Mandir',
  code: 'SVM-PUNE',
  status: 'APPROVED' as const,
}

function jsonResponse(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function renderAttendance(initialPath = '/attendance') {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>,
  )
}

function assertNoInternalJargonOrIds() {
  const bodyText = document.body.textContent ?? ''
  for (const forbidden of [
    'SCHOOL_ADMIN',
    'NOT_MARKED',
    'CONSENT_PENDING',
    'LATE_REASON_REQUIRED',
    'ATTENDANCE_VERSION_CONFLICT',
    'ATTENDANCE_CONFLICT',
    '/api/v1/',
    SEC_A_ID,
    STU_1_ID,
    REC_1_ID,
  ]) {
    expect(bodyText).not.toContain(forbidden)
  }
}

describe('School Admin Attendance Dashboard & Operations UI', () => {
  beforeEach(() => {
    resetAuthBootstrapForTests()
    document.cookie = 'schoolsync_csrf=csrf-att-test; path=/'
  })

  afterEach(() => {
    vi.restoreAllMocks()
    resetAuthBootstrapForTests()
  })

  it(
    'keeps Not Marked separate from Absent, saves draft/submitted roster, handles card-scan consent, corrects with version, and locks session',
    async () => {
      const user = userEvent.setup({ delay: null })

      let secAEntries: AttendanceEntryItem[] = [
        {
          marking_status: 'MARKED',
          record_id: REC_1_ID,
          student_id: STU_1_ID,
          enrolment_id: 'enr-1',
          full_name: 'Aarav Sharma',
          admission_number: 'ADM-101',
          student_card_code: 'CRD-101',
          roll_number: 1,
          enrolment_status: 'ACTIVE',
          status: 'ABSENT',
          capture_mode: 'ROSTER',
          consent_state: 'GRANTED',
          attendance_card_granted: true,
          remarks: null,
          late_mark_reason: null,
          marked_by_id: 'teacher-1',
          marked_at: '2026-12-29T04:00:00Z',
          corrected_by_id: null,
          corrected_at: null,
          correction_reason: null,
          version: 1,
        },
        {
          marking_status: 'NOT_MARKED',
          record_id: null,
          student_id: STU_2_ID,
          enrolment_id: 'enr-2',
          full_name: 'Diya Patel',
          admission_number: 'ADM-102',
          student_card_code: 'CRD-102',
          roll_number: 2,
          enrolment_status: 'ACTIVE',
          status: null,
          capture_mode: null,
          consent_state: 'CONSENT_PENDING',
          attendance_card_granted: false,
          remarks: null,
          late_mark_reason: null,
          marked_by_id: null,
          marked_at: null,
          corrected_by_id: null,
          corrected_at: null,
          correction_reason: null,
          version: null,
        },
      ]
      let secASessionStatus: 'OPEN' | 'SUBMITTED' | 'LOCKED' = 'OPEN'
      let cardScanCalls = 0
      let rosterCalls = 0
      let correctCalls = 0
      let lockCalls = 0

      function computeSecASummary() {
        const marked = secAEntries.filter((e) => e.marking_status === 'MARKED')
        return {
          total_students: secAEntries.length,
          marked_count: marked.length,
          not_marked_count: secAEntries.length - marked.length,
          present_count: marked.filter((e) => e.status === 'PRESENT').length,
          absent_count: marked.filter((e) => e.status === 'ABSENT').length,
          late_count: marked.filter((e) => e.status === 'LATE').length,
          half_day_count: marked.filter((e) => e.status === 'HALF_DAY').length,
          excused_count: marked.filter((e) => e.status === 'EXCUSED').length,
          consent_pending_count: secAEntries.filter((e) => e.consent_state === 'CONSENT_PENDING')
            .length,
        }
      }

      function buildReport(): DailyAttendanceReportResponse {
        const secASummary = computeSecASummary()
        return {
          school_id: SCHOOL_ID,
          attendance_date: '2026-12-29',
          totals: {
            total_students: secASummary.total_students + 2,
            marked_count: secASummary.marked_count + 1,
            not_marked_count: secASummary.not_marked_count + 1,
            present_count: secASummary.present_count + 1,
            absent_count: secASummary.absent_count,
            late_count: secASummary.late_count,
            half_day_count: 0,
            excused_count: secASummary.excused_count,
            consent_pending_count: secASummary.consent_pending_count,
          },
          items: [
            {
              section_id: SEC_A_ID,
              section_name: 'Section A',
              class_id: CLASS_ID,
              class_name: 'Class 8',
              grade_level: 8,
              academic_year_id: YEAR_ID,
              academic_year_name: '2026-2027',
              session_id: SESS_A_ID,
              session_status: secASessionStatus,
              summary: secASummary,
            },
            {
              section_id: SEC_B_ID,
              section_name: 'Section B',
              class_id: CLASS_ID,
              class_name: 'Class 8',
              grade_level: 8,
              academic_year_id: YEAR_ID,
              academic_year_name: '2026-2027',
              session_id: SESS_B_ID,
              session_status: 'OPEN',
              summary: {
                total_students: 2,
                marked_count: 1,
                not_marked_count: 1,
                present_count: 1,
                absent_count: 0,
                late_count: 0,
                half_day_count: 0,
                excused_count: 0,
                consent_pending_count: 0,
              },
            },
          ],
          total: 2,
          limit: 20,
          offset: 0,
        }
      }

      function buildSecAResponse(): SectionAttendanceResponse {
        return {
          session_id: SESS_A_ID,
          school_id: SCHOOL_ID,
          academic_year_id: YEAR_ID,
          academic_year_name: '2026-2027',
          section_id: SEC_A_ID,
          section_name: 'Section A',
          class_id: CLASS_ID,
          class_name: 'Class 8',
          grade_level: 8,
          attendance_date: '2026-12-29',
          session_status: secASessionStatus,
          session_version: 1,
          past_teacher_cutoff: false,
          teacher_edit_deadline_at: '2026-12-30T18:29:59Z',
          summary: computeSecASummary(),
          entries: secAEntries,
          total: secAEntries.length,
          limit: 100,
          offset: 0,
        }
      }

      vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
        const url = String(input)
        const method = init?.method ?? 'GET'
        if (url.endsWith('/api/v1/auth/refresh')) {
          return jsonResponse({
            access_token: 'school-jwt',
            token_type: 'bearer',
            expires_in: 900,
            user: SCHOOL_ADMIN,
            school: SCHOOL,
          })
        }
        if (url.endsWith('/api/v1/auth/me')) {
          return jsonResponse({ user: SCHOOL_ADMIN, school: SCHOOL, student_profile: null })
        }
        if (url.includes('/api/v1/school/academic-years')) {
          return jsonResponse({
            items: [
              {
                id: YEAR_ID,
                school_id: SCHOOL_ID,
                name: '2026-2027',
                start_date: '2026-04-01',
                end_date: '2027-03-31',
                is_current: true,
                created_at: '2026-04-01T00:00:00Z',
                updated_at: '2026-04-01T00:00:00Z',
              },
            ],
            total: 1,
            limit: 50,
            offset: 0,
          })
        }
        if (url.includes('/api/v1/school/classes')) {
          return jsonResponse({
            items: [
              {
                id: CLASS_ID,
                school_id: SCHOOL_ID,
                name: 'Class 8',
                grade_level: 8,
                is_active: true,
                created_at: '2026-04-01T00:00:00Z',
                updated_at: '2026-04-01T00:00:00Z',
              },
            ],
            total: 1,
            limit: 50,
            offset: 0,
          })
        }
        if (url.includes('/api/v1/school/attendance/reports/daily')) {
          return jsonResponse(buildReport())
        }
        if (url.includes(`/api/v1/school/sections/${SEC_A_ID}/attendance/card-scan`) && method === 'POST') {
          cardScanCalls += 1
          return jsonResponse(
            {
              error: {
                code: 'CONSENT_REQUIRED',
                message: 'Missing consent',
              },
              request_id: 'req-card-403',
            },
            403,
          )
        }
        if (url.includes(`/api/v1/school/sections/${SEC_A_ID}/attendance/roster`) && method === 'POST') {
          rosterCalls += 1
          const body = JSON.parse(String(init?.body)) as {
            submit: boolean
            entries: { student_id: string; status: 'PRESENT' | 'ABSENT' | 'LATE' | 'HALF_DAY' | 'EXCUSED'; remarks: string | null }[]
          }
          expect(body.submit).toBe(true)
          secAEntries = secAEntries.map((item) => {
            const match = body.entries.find((e) => e.student_id === item.student_id)
            if (!match) {
              return item
            }
            return {
              ...item,
              marking_status: 'MARKED',
              record_id: '77777777-7777-7777-7777-777777777772',
              status: match.status,
              capture_mode: 'ROSTER',
              remarks: match.remarks,
              marked_at: '2026-12-29T05:00:00Z',
              version: 1,
            }
          })
          secASessionStatus = 'SUBMITTED'
          return jsonResponse(buildSecAResponse())
        }
        if (url.includes(`/api/v1/school/sections/${SEC_A_ID}/attendance?`) && method === 'GET') {
          return jsonResponse(buildSecAResponse())
        }
        if (url.endsWith(`/api/v1/school/attendance/records/${REC_1_ID}`) && method === 'PATCH') {
          correctCalls += 1
          const body = JSON.parse(String(init?.body)) as {
            status: 'PRESENT' | 'ABSENT' | 'LATE' | 'HALF_DAY' | 'EXCUSED'
            remarks: string | null
            correction_reason: string
            expected_version?: number
          }
          expect(body.expected_version).toBe(1)
          if (correctCalls === 1) {
            return jsonResponse(
              {
                error: {
                  code: 'ATTENDANCE_VERSION_CONFLICT',
                  message: 'Stale version',
                },
                request_id: 'req-ver-409',
              },
              409,
            )
          }
          secAEntries = secAEntries.map((item) =>
            item.record_id === REC_1_ID
              ? {
                  ...item,
                  status: body.status,
                  remarks: body.remarks,
                  correction_reason: body.correction_reason,
                  corrected_at: '2026-12-29T06:00:00Z',
                  version: 2,
                }
              : item,
          )
          return jsonResponse({
            id: REC_1_ID,
            school_id: SCHOOL_ID,
            session_id: SESS_A_ID,
            section_id: SEC_A_ID,
            student_id: STU_1_ID,
            attendance_date: '2026-12-29',
            status: body.status,
            capture_mode: 'ROSTER',
            consent_state: 'GRANTED',
            remarks: body.remarks,
            late_mark_reason: null,
            marked_by_id: 'teacher-1',
            marked_at: '2026-12-29T04:00:00Z',
            corrected_by_id: SCHOOL_ADMIN.id,
            corrected_at: '2026-12-29T06:00:00Z',
            correction_reason: body.correction_reason,
            version: 2,
            session_status: secASessionStatus,
            session_version: 2,
            idempotent_replay: false,
          })
        }
        if (url.endsWith(`/api/v1/school/attendance/sessions/${SESS_A_ID}/lock`) && method === 'POST') {
          lockCalls += 1
          secASessionStatus = 'LOCKED'
          return jsonResponse({
            session_id: SESS_A_ID,
            school_id: SCHOOL_ID,
            section_id: SEC_A_ID,
            attendance_date: '2026-12-29',
            status: 'LOCKED',
            version: 3,
            locked_by_id: SCHOOL_ADMIN.id,
            locked_at: '2026-12-29T06:05:00Z',
            submitted_by_id: SCHOOL_ADMIN.id,
            submitted_at: '2026-12-29T05:00:00Z',
            teacher_edit_deadline_at: '2026-12-30T18:29:59Z',
          })
        }
        throw new Error(`Unexpected fetch URL: ${method} ${url}`)
      })

      renderAttendance()

      const metrics = await screen.findByLabelText('Daily attendance summary metrics')
      expect(within(metrics).getByText('4')).toBeInTheDocument()
      expect(within(metrics).getByText('Absent')).toBeInTheDocument()
      expect(within(metrics).getByText('Not Marked')).toBeInTheDocument()
      expect(within(metrics).getByText(/2 sections needing marks/i)).toBeInTheDocument()

      expect(await screen.findByText('Diya Patel')).toBeInTheDocument()
      const sectionTable = screen.getByRole('table', { name: 'Section attendance roster' })
      expect(within(sectionTable).getByText('Consent pending')).toBeInTheDocument()
      const diyaRow = within(sectionTable).getByRole('row', { name: /Diya Patel/i })
      expect(
        within(diyaRow)
          .getAllByRole('status')
          .some((badge) => badge.textContent === 'Not marked'),
      ).toBe(true)
      assertNoInternalJargonOrIds()

      // 1. Submitting whole section while Diya Patel is still unmarked fails client check cleanly.
      await user.click(screen.getByRole('button', { name: /Save & Submit Section/i }))
      expect(
        await screen.findByText(/Mark every student before submitting the section/i),
      ).toBeInTheDocument()
      expect(rosterCalls).toBe(0)

      // 2. Card scan without ATTENDANCE_CARD consent displays plain guidance.
      await user.type(screen.getByLabelText(/Student Card Code/i), 'CRD-102')
      await user.click(screen.getByRole('button', { name: 'Scan Card' }))
      expect(
        await screen.findByText(/You can still record manual attendance on the roster/i),
      ).toBeInTheDocument()
      expect(cardScanCalls).toBe(1)

      // 3. Mark Diya Patel present manually and submit section.
      await user.selectOptions(screen.getByLabelText('Mark status for Diya Patel'), 'PRESENT')
      await user.click(screen.getByRole('button', { name: /Save & Submit Section/i }))
      expect(
        await screen.findByText('Submitted attendance for Class 8 — Section A.'),
      ).toBeInTheDocument()
      expect(rosterCalls).toBe(1)

      // 4. Correct Aarav Sharma: requires non-whitespace reason >= 3 chars, handles 409 version conflict then succeeds.
      const aaravRow = screen.getByRole('row', { name: /Aarav Sharma/i })
      await user.click(within(aaravRow).getByRole('button', { name: 'Correct / Override' }))
      const modal = screen.getByRole('dialog', { name: 'Correct Attendance: Aarav Sharma' })

      await user.selectOptions(within(modal).getByLabelText(/Updated Status/i), 'EXCUSED')
      await user.click(within(modal).getByRole('button', { name: 'Save Correction' }))
      expect(
        await within(modal).findByText('Enter a correction reason of at least 3 characters.'),
      ).toBeInTheDocument()
      expect(correctCalls).toBe(0)

      await user.type(
        within(modal).getByLabelText(/Correction Reason/i),
        'Parent submitted medical certificate',
      )
      await user.click(within(modal).getByRole('button', { name: 'Save Correction' }))
      expect(
        await within(modal).findByText(/updated by another user/i),
      ).toBeInTheDocument()
      expect(correctCalls).toBe(1)

      await user.click(within(modal).getByRole('button', { name: 'Save Correction' }))
      expect(
        await screen.findByText('Updated attendance mark for Aarav Sharma to excused.'),
      ).toBeInTheDocument()
      expect(correctCalls).toBe(2)

      // 5. Lock session with confirmation dialog.
      await user.click(screen.getByRole('button', { name: 'Lock Session' }))
      const lockModal = screen.getByRole('dialog', { name: 'Lock attendance session?' })
      await user.click(within(lockModal).getByRole('button', { name: 'Confirm Lock Session' }))
      expect(
        await screen.findByText('Locked attendance session for Class 8 — Section A.'),
      ).toBeInTheDocument()
      expect(lockCalls).toBe(1)
      assertNoInternalJargonOrIds()
    },
    20_000,
  )

  it(
    'enforces mandatory reason for roster and card scan past teacher cutoff or locked sessions, and gates unapproved schools',
    async () => {
      const user = userEvent.setup({ delay: null })
      let rosterCalls = 0
      let scanCalls = 0

      vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
        const url = String(input)
        const method = init?.method ?? 'GET'
        if (url.endsWith('/api/v1/auth/refresh')) {
          return jsonResponse({
            access_token: 'school-jwt',
            token_type: 'bearer',
            expires_in: 900,
            user: SCHOOL_ADMIN,
            school: SCHOOL,
          })
        }
        if (url.endsWith('/api/v1/auth/me')) {
          return jsonResponse({ user: SCHOOL_ADMIN, school: SCHOOL, student_profile: null })
        }
        if (url.includes('/api/v1/school/academic-years') || url.includes('/api/v1/school/classes')) {
          return jsonResponse({ items: [], total: 0, limit: 50, offset: 0 })
        }
        if (url.includes('/api/v1/school/attendance/reports/daily')) {
          return jsonResponse({
            school_id: SCHOOL_ID,
            attendance_date: '2026-12-20',
            totals: {
              total_students: 1,
              marked_count: 0,
              not_marked_count: 1,
              present_count: 0,
              absent_count: 0,
              late_count: 0,
              half_day_count: 0,
              excused_count: 0,
              consent_pending_count: 0,
            },
            items: [
              {
                section_id: SEC_A_ID,
                section_name: 'Section A',
                class_id: CLASS_ID,
                class_name: 'Class 8',
                grade_level: 8,
                academic_year_id: YEAR_ID,
                academic_year_name: '2026-2027',
                session_id: SESS_A_ID,
                session_status: 'OPEN',
                summary: {
                  total_students: 1,
                  marked_count: 0,
                  not_marked_count: 1,
                  present_count: 0,
                  absent_count: 0,
                  late_count: 0,
                  half_day_count: 0,
                  excused_count: 0,
                  consent_pending_count: 0,
                },
              },
            ],
            total: 1,
            limit: 20,
            offset: 0,
          })
        }
        if (url.includes(`/api/v1/school/sections/${SEC_A_ID}/attendance/roster`) && method === 'POST') {
          rosterCalls += 1
          const body = JSON.parse(String(init?.body)) as { reason: string }
          expect(body.reason).toBe('Register verified past cutoff')
          return jsonResponse({
            session_id: SESS_A_ID,
            school_id: SCHOOL_ID,
            academic_year_id: YEAR_ID,
            academic_year_name: '2026-2027',
            section_id: SEC_A_ID,
            section_name: 'Section A',
            class_id: CLASS_ID,
            class_name: 'Class 8',
            grade_level: 8,
            attendance_date: '2026-12-20',
            session_status: 'SUBMITTED',
            session_version: 2,
            past_teacher_cutoff: true,
            teacher_edit_deadline_at: '2026-12-21T18:29:59Z',
            summary: {
              total_students: 1,
              marked_count: 1,
              not_marked_count: 0,
              present_count: 1,
              absent_count: 0,
              late_count: 0,
              half_day_count: 0,
              excused_count: 0,
              consent_pending_count: 0,
            },
            entries: [
              {
                marking_status: 'MARKED',
                record_id: REC_1_ID,
                student_id: STU_1_ID,
                enrolment_id: 'enr-1',
                full_name: 'Aarav Sharma',
                admission_number: 'ADM-101',
                student_card_code: 'CRD-101',
                roll_number: 1,
                enrolment_status: 'ACTIVE',
                status: 'PRESENT',
                capture_mode: 'ROSTER',
                consent_state: 'GRANTED',
                attendance_card_granted: true,
                remarks: null,
                late_mark_reason: body.reason,
                marked_by_id: SCHOOL_ADMIN.id,
                marked_at: '2026-12-29T07:00:00Z',
                corrected_by_id: null,
                corrected_at: null,
                correction_reason: null,
                version: 1,
              },
            ],
            total: 1,
            limit: 100,
            offset: 0,
          })
        }
        if (url.includes(`/api/v1/school/sections/${SEC_A_ID}/attendance/card-scan`) && method === 'POST') {
          scanCalls += 1
          return jsonResponse({})
        }
        if (url.includes(`/api/v1/school/sections/${SEC_A_ID}/attendance?`) && method === 'GET') {
          return jsonResponse({
            session_id: SESS_A_ID,
            school_id: SCHOOL_ID,
            academic_year_id: YEAR_ID,
            academic_year_name: '2026-2027',
            section_id: SEC_A_ID,
            section_name: 'Section A',
            class_id: CLASS_ID,
            class_name: 'Class 8',
            grade_level: 8,
            attendance_date: '2026-12-20',
            session_status: 'OPEN',
            session_version: 1,
            past_teacher_cutoff: true,
            teacher_edit_deadline_at: '2026-12-21T18:29:59Z',
            summary: {
              total_students: 1,
              marked_count: 0,
              not_marked_count: 1,
              present_count: 0,
              absent_count: 0,
              late_count: 0,
              half_day_count: 0,
              excused_count: 0,
              consent_pending_count: 0,
            },
            entries: [
              {
                marking_status: 'NOT_MARKED',
                record_id: null,
                student_id: STU_1_ID,
                enrolment_id: 'enr-1',
                full_name: 'Aarav Sharma',
                admission_number: 'ADM-101',
                student_card_code: 'CRD-101',
                roll_number: 1,
                enrolment_status: 'ACTIVE',
                status: null,
                capture_mode: null,
                consent_state: 'GRANTED',
                attendance_card_granted: true,
                remarks: null,
                late_mark_reason: null,
                marked_by_id: null,
                marked_at: null,
                corrected_by_id: null,
                corrected_at: null,
                correction_reason: null,
                version: null,
              },
            ],
            total: 1,
            limit: 100,
            offset: 0,
          })
        }
        throw new Error(`Unexpected fetch URL: ${method} ${url}`)
      })

      renderAttendance('/attendance?date=2026-12-20')
      expect(
        await screen.findByText('Past teacher edit window — administrative reason required'),
      ).toBeInTheDocument()

      // Card scan requires reason past teacher cutoff before submitting.
      await user.type(screen.getByLabelText(/Student Card Code/i), 'CRD-101')
      await user.click(screen.getByRole('button', { name: 'Scan Card' }))
      expect(
        await screen.findByText(/at least 3 characters when scanning past cutoff/i),
      ).toBeInTheDocument()
      expect(scanCalls).toBe(0)

      // Roster save requires reason past teacher cutoff before submitting.
      await user.selectOptions(screen.getByLabelText('Mark status for Aarav Sharma'), 'PRESENT')
      await user.click(screen.getByRole('button', { name: /Save & Submit Section/i }))
      expect(
        await screen.findByText(/at least 3 characters before saving past cutoff/i),
      ).toBeInTheDocument()
      expect(rosterCalls).toBe(0)

      await user.type(
        screen.getByLabelText(/Administrative Reason for Roster Entry/i),
        'Register verified past cutoff',
      )
      await user.click(screen.getByRole('button', { name: /Save & Submit Section/i }))
      expect(
        await screen.findByText('Submitted attendance for Class 8 — Section A.'),
      ).toBeInTheDocument()
      expect(rosterCalls).toBe(1)
      assertNoInternalJargonOrIds()
    },
    15_000,
  )

  it('shows approval guidance cleanly for pending schools without firing attendance APIs', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/api/v1/auth/refresh')) {
        return jsonResponse({
          access_token: 'school-jwt',
          token_type: 'bearer',
          expires_in: 900,
          user: SCHOOL_ADMIN,
          school: { ...SCHOOL, status: 'PENDING_APPROVAL' },
        })
      }
      if (url.endsWith('/api/v1/auth/me')) {
        return jsonResponse({
          user: SCHOOL_ADMIN,
          school: { ...SCHOOL, status: 'PENDING_APPROVAL' },
          student_profile: null,
        })
      }
      throw new Error(`Unexpected fetch URL: ${url}`)
    })

    renderAttendance('/attendance')
    expect(await screen.findByText('School approval required')).toBeInTheDocument()
    assertNoInternalJargonOrIds()
  })
})
