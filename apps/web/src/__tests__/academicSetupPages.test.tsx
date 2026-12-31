// Unit and integration tests for School Admin academic years, timezone, classes, sections, and rosters.

import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from '../App'
import { AuthProvider } from '../auth/AuthContext'
import { resetAuthBootstrapForTests } from '../auth/useAuth'
import type {
  AcademicYear,
  SchoolClass,
  SchoolSection,
  SectionEnrolment,
  StudentDirectoryItem,
  TeacherAssignment,
  TeacherDirectoryItem,
} from '../types/academic'
import type { AuthUser } from '../types/auth'

const SCHOOL_ID = '22222222-2222-2222-2222-222222222222'
const YEAR_ID = '33333333-3333-3333-3333-333333333333'
const CLASS_8_ID = '44444444-4444-4444-4444-444444444444'
const SECTION_A_ID = '55555555-5555-5555-5555-555555555555'
const SECTION_B_ID = '66666666-6666-6666-6666-666666666666'
const TEACHER_1_ID = '77777777-7777-7777-7777-777777777777'
const TEACHER_2_ID = '77777777-7777-7777-7777-777777777778'
const STUDENT_1_ID = '88888888-8888-8888-8888-888888888888'
const ENROLMENT_1_ID = '99999999-9999-9999-9999-999999999999'

const SCHOOL_ADMIN: AuthUser = {
  id: '11111111-1111-1111-1111-111111111111',
  school_id: SCHOOL_ID,
  role: 'SCHOOL_ADMIN',
  full_name: 'Meera Kulkarni',
  email: 'meera@svm.edu',
  phone: null,
  username: null,
  must_change_password: false,
  email_verified_at: '2026-12-20T09:00:00Z',
  activated_at: '2026-12-20T09:00:00Z',
  last_login_at: '2026-12-26T06:00:00Z',
}

const SCHOOL = {
  id: SCHOOL_ID,
  name: 'Saraswati Vidya Mandir',
  code: 'SVM-PUNE',
  status: 'APPROVED' as const,
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function assertNoInternalOrUnbuiltText() {
  const text = document.body.textContent ?? ''
  for (const forbidden of [
    'SCHOOL_ADMIN',
    'CLASS_TEACHER',
    'CO_TEACHER',
    'ENROLMENT_ATTENDANCE_CONFLICT',
    'ROLL_NUMBER_TAKEN',
    'earliest_allowed_date',
    '/api/v1/',
    'Periods / Week',
    'Export Timetable',
    'Fees Management',
    'Active default',
    'Enroll students',
  ]) {
    expect(text).not.toContain(forbidden)
  }
  expect(screen.queryByRole('link', { name: /Transport/i })).not.toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'Fees & Receipts' })).toHaveAttribute('href', '/fees')
}

function renderSchoolRoute(initialEntry: string) {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>,
  )
}

describe('School Admin Academic Setup & Enrolment UI', () => {
  beforeEach(() => {
    resetAuthBootstrapForTests()
    document.cookie = 'schoolsync_csrf=csrf-academic-test; path=/'
  })

  afterEach(() => {
    vi.restoreAllMocks()
    resetAuthBootstrapForTests()
  })

  it(
    'updates timezone, creates academic year, confirms current-year switch, and maps duplicates plainly',
    async () => {
      const user = userEvent.setup({ delay: null })
    let currentTz = 'Asia/Kolkata'
    let years: AcademicYear[] = [
      {
        id: YEAR_ID,
        school_id: SCHOOL_ID,
        name: '2025-2026',
        start_date: '2025-04-01',
        end_date: '2026-03-31',
        is_current: true,
        created_at: '2025-04-01T00:00:00Z',
        updated_at: '2025-04-01T00:00:00Z',
      },
    ]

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
      if (url.endsWith('/api/v1/school/settings/timezone')) {
        if (method === 'PATCH') {
          const payload = JSON.parse(String(init?.body)) as { timezone: string }
          currentTz = payload.timezone
        }
        return jsonResponse({ school_id: SCHOOL_ID, timezone: currentTz })
      }
      if (url.includes('/api/v1/school/academic-years?') && method === 'GET') {
        return jsonResponse({ items: years, total: years.length, limit: 50, offset: 0 })
      }
      if (url.endsWith('/api/v1/school/academic-years') && method === 'POST') {
        const payload = JSON.parse(String(init?.body)) as {
          name: string
          start_date: string
          end_date: string
          is_current: boolean
        }
        if (years.some((yr) => yr.name === payload.name)) {
          return jsonResponse(
            {
              success: false,
              error: {
                code: 'ACADEMIC_YEAR_NAME_TAKEN',
                message: 'An academic year with that name already exists in this school.',
              },
              request_id: 'req-dup-yr',
            },
            409,
          )
        }
        const created: AcademicYear = {
          id: '33333333-3333-3333-3333-333333333339',
          school_id: SCHOOL_ID,
          name: payload.name,
          start_date: payload.start_date,
          end_date: payload.end_date,
          is_current: false,
          created_at: '2026-04-01T00:00:00Z',
          updated_at: '2026-04-01T00:00:00Z',
        }
        years = [created, ...years]
        return jsonResponse(created, 201)
      }
      if (url.endsWith('/set-current') && method === 'POST') {
        const parts = url.split('/')
        const targetId = parts[parts.length - 2]
        years = years.map((yr) => ({ ...yr, is_current: yr.id === targetId }))
        const target = years.find((yr) => yr.id === targetId)
        return jsonResponse(target)
      }
      throw new Error(`Unexpected fetch URL: ${method} ${url}`)
    })

    renderSchoolRoute('/academic-years')
    expect(await screen.findByText('2025-2026')).toBeInTheDocument()
    assertNoInternalOrUnbuiltText()

    // Update school timezone cleanly.
    await user.selectOptions(screen.getByLabelText('Timezone Region'), 'UTC')
    await user.click(screen.getByRole('button', { name: 'Save Timezone' }))
    expect(await screen.findByText('School timezone saved as UTC.')).toBeInTheDocument()

    // Open Add Academic Year modal, trigger 409 duplicate name, then create valid 2026-2027 year.
    await user.click(screen.getByRole('button', { name: 'Add Academic Year' }))
    const createDialog = screen.getByRole('dialog', { name: 'Add Academic Year' })
    await user.type(within(createDialog).getByLabelText(/Academic Year Name/i), '2025-2026')
    await user.type(within(createDialog).getByLabelText(/Start Date/i), '2026-04-01')
    await user.type(within(createDialog).getByLabelText(/End Date/i), '2027-03-31')
    expect(within(createDialog).getByText('Chosen date: 1 Apr 2026')).toBeInTheDocument()
    expect(within(createDialog).getByText('Chosen date: 31 Mar 2027')).toBeInTheDocument()
    await user.click(within(createDialog).getByRole('button', { name: 'Create Academic Year' }))
    expect(
      await within(createDialog).findByText(
        'An academic year with this name already exists in your school.',
      ),
    ).toBeInTheDocument()

    await user.clear(within(createDialog).getByLabelText(/Academic Year Name/i))
    await user.type(within(createDialog).getByLabelText(/Academic Year Name/i), '2026-2027')
    await user.click(within(createDialog).getByRole('button', { name: 'Create Academic Year' }))
    expect(await screen.findByText('Academic year 2026-2027 created.')).toBeInTheDocument()

    // Switching current year asks for explicit confirmation first.
    await user.click(await screen.findByRole('button', { name: 'Set as Current' }))
    const confirmDialog = screen.getByRole('dialog', { name: 'Set 2026-2027 as current?' })
    await user.click(within(confirmDialog).getByRole('button', { name: 'Confirm Current Year' }))
    expect(
      await screen.findByText('2026-2027 is now set as your current academic year.'),
    ).toBeInTheDocument()
    expect(await screen.findByText('Current Year')).toBeInTheDocument()
    expect(screen.getByText('In use')).toBeInTheDocument()
  }, 15_000)

  it(
    'picks teachers and students from searchable lists, confirms actions, and shows plain conflict dates',
    async () => {
      const user = userEvent.setup({ delay: null })

    const year: AcademicYear = {
      id: YEAR_ID,
      school_id: SCHOOL_ID,
      name: '2026-2027',
      start_date: '2026-04-01',
      end_date: '2027-03-31',
      is_current: true,
      created_at: '2026-04-01T00:00:00Z',
      updated_at: '2026-04-01T00:00:00Z',
    }
    const classes: SchoolClass[] = [
      {
        id: CLASS_8_ID,
        school_id: SCHOOL_ID,
        name: 'Class 8',
        grade_level: 8,
        is_active: true,
        created_at: '2026-04-01T00:00:00Z',
        updated_at: '2026-04-01T00:00:00Z',
      },
    ]
    const sectionA: SchoolSection = {
      id: SECTION_A_ID,
      school_id: SCHOOL_ID,
      academic_year_id: YEAR_ID,
      academic_year_name: '2026-2027',
      class_id: CLASS_8_ID,
      class_name: 'Class 8',
      grade_level: 8,
      name: 'A',
      room_label: 'Room 204',
      capacity: 40,
      is_active: true,
      class_teacher_names: [],
      active_student_count: 0,
      created_at: '2026-04-01T00:00:00Z',
      updated_at: '2026-04-01T00:00:00Z',
    }
    const sectionB: SchoolSection = {
      ...sectionA,
      id: SECTION_B_ID,
      name: 'B',
      room_label: 'Room 205',
      class_teacher_names: [],
      active_student_count: 0,
    }
    const sections = [sectionA, sectionB]
    const teachersCatalog: TeacherDirectoryItem[] = [
      {
        id: TEACHER_1_ID,
        school_id: SCHOOL_ID,
        full_name: 'Ananya Deshmukh',
        email: 'ananya@svm.edu',
        phone: null,
        is_active: true,
        activated: true,
        activated_at: '2026-04-01T00:00:00Z',
        last_login_at: null,
        active_section_count: 0,
        assigned_sections: [],
        created_at: '2026-04-01T00:00:00Z',
        updated_at: '2026-04-01T00:00:00Z',
      },
      {
        id: TEACHER_2_ID,
        school_id: SCHOOL_ID,
        full_name: 'Rohan Invited',
        email: 'rohan@svm.edu',
        phone: null,
        is_active: true,
        activated: false,
        activated_at: null,
        last_login_at: null,
        active_section_count: 0,
        assigned_sections: [],
        created_at: '2026-04-01T00:00:00Z',
        updated_at: '2026-04-01T00:00:00Z',
      },
    ]
    const studentsCatalog: StudentDirectoryItem[] = [
      {
        id: STUDENT_1_ID,
        school_id: SCHOOL_ID,
        full_name: 'Aarav Sharma',
        admission_number: 'ADM-801',
        student_card_code: 'CRD-801',
        grade_level: 8,
        email: null,
        phone: null,
        is_active: true,
        activated: true,
        activated_at: '2026-04-01T00:00:00Z',
        active_parent_count: 1,
        data_processing_granted: true,
        data_processing_revoked: false,
        attendance_card_granted: true,
        attendance_card_revoked: false,
        current_enrolment: null,
        created_at: '2026-04-01T00:00:00Z',
        updated_at: '2026-04-01T00:00:00Z',
      },
    ]

    let assignments: TeacherAssignment[] = []
    let enrolments: SectionEnrolment[] = []
    let unassignCalls = 0
    let withdrawCalls = 0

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
        return jsonResponse({ items: [year], total: 1, limit: 50, offset: 0 })
      }
      if (url.includes('/api/v1/school/classes') && method === 'GET') {
        return jsonResponse({ items: classes, total: classes.length, limit: 50, offset: 0 })
      }
      if (url.includes('/api/v1/school/sections?') && method === 'GET') {
        const hydrated = sections.map((sec) => {
          if (sec.id !== SECTION_A_ID) {
            return sec
          }
          return {
            ...sec,
            class_teacher_names: assignments
              .filter((row) => row.is_active && row.assignment_role === 'CLASS_TEACHER')
              .map((row) => row.teacher_full_name),
            active_student_count: enrolments.filter((row) => row.status === 'ACTIVE').length,
          }
        })
        return jsonResponse({ items: hydrated, total: hydrated.length, limit: 100, offset: 0 })
      }
      if (url.includes('/api/v1/school/teachers')) {
        const u = new URL(url, 'http://localhost')
        const q = (u.searchParams.get('q') ?? '').toLowerCase()
        const filtered = q
          ? teachersCatalog.filter((t) => t.full_name.toLowerCase().includes(q))
          : teachersCatalog
        return jsonResponse({ items: filtered, total: filtered.length, limit: 20, offset: 0 })
      }
      if (url.includes('/api/v1/school/students')) {
        const u = new URL(url, 'http://localhost')
        const q = (u.searchParams.get('q') ?? '').toLowerCase()
        const filtered = q
          ? studentsCatalog.filter((s) => s.full_name.toLowerCase().includes(q))
          : studentsCatalog
        return jsonResponse({ items: filtered, total: filtered.length, limit: 20, offset: 0 })
      }
      if (url.includes(`/api/v1/school/sections/${SECTION_A_ID}/teachers?`)) {
        return jsonResponse({
          section_id: SECTION_A_ID,
          items: assignments,
          total: assignments.length,
          limit: 50,
          offset: 0,
        })
      }
      if (url.includes('/api/v1/school/subjects')) {
        return jsonResponse({ items: [], total: 0, limit: 100, offset: 0 })
      }
      if (url.includes(`/api/v1/school/sections/${SECTION_A_ID}/subjects`)) {
        return jsonResponse({
          section_id: SECTION_A_ID,
          items: [],
          total: 0,
          limit: 50,
          offset: 0,
        })
      }
      if (url.endsWith(`/api/v1/school/sections/${SECTION_A_ID}/teachers`) && method === 'POST') {
        const payload = JSON.parse(String(init?.body)) as {
          teacher_id: string
          assignment_role: 'CLASS_TEACHER' | 'CO_TEACHER'
        }
        expect(payload.teacher_id).toBe(TEACHER_1_ID)
        const created: TeacherAssignment = {
          id: 'aaaa1111-1111-1111-1111-111111111111',
          school_id: SCHOOL_ID,
          section_id: SECTION_A_ID,
          teacher_id: TEACHER_1_ID,
          teacher_full_name: 'Ananya Deshmukh',
          teacher_email: 'ananya@svm.edu',
          assignment_role: payload.assignment_role,
          is_active: true,
          assigned_by_id: SCHOOL_ADMIN.id,
          assigned_at: '2026-04-02T09:00:00Z',
          unassigned_at: null,
        }
        assignments = [created]
        return jsonResponse(created, 201)
      }
      if (url.endsWith(`/teachers/${TEACHER_1_ID}/unassign`) && method === 'POST') {
        unassignCalls += 1
        const updated = {
          ...assignments[0],
          is_active: false,
          unassigned_at: '2026-06-01T09:00:00Z',
        }
        assignments = []
        return jsonResponse(updated)
      }
      if (url.includes(`/api/v1/school/sections/${SECTION_A_ID}/enrolments?`)) {
        return jsonResponse({
          section_id: SECTION_A_ID,
          effective_date: null,
          items: enrolments,
          total: enrolments.length,
          limit: 20,
          offset: 0,
        })
      }
      if (
        url.endsWith(`/api/v1/school/sections/${SECTION_A_ID}/enrolments`) &&
        method === 'POST'
      ) {
        const payload = JSON.parse(String(init?.body)) as {
          student_id: string
          start_date: string | null
          roll_number: number | null
        }
        if (payload.roll_number === 99) {
          return jsonResponse(
            {
              success: false,
              error: {
                code: 'ROLL_NUMBER_TAKEN',
                message: 'Roll number is already assigned to another active student in this section.',
              },
              request_id: 'req-roll-dup',
            },
            409,
          )
        }
        const created: SectionEnrolment = {
          id: ENROLMENT_1_ID,
          school_id: SCHOOL_ID,
          academic_year_id: YEAR_ID,
          section_id: SECTION_A_ID,
          student_id: STUDENT_1_ID,
          student_full_name: 'Aarav Sharma',
          admission_number: 'ADM-801',
          student_card_code: 'CRD-801',
          roll_number: payload.roll_number,
          status: 'ACTIVE',
          start_date: payload.start_date ?? '2026-04-10',
          end_date: null,
          enrolled_by_id: SCHOOL_ADMIN.id,
          enrolled_at: '2026-04-10T08:00:00Z',
          ended_at: null,
          created_at: '2026-04-10T08:00:00Z',
          updated_at: '2026-04-10T08:00:00Z',
        }
        enrolments = [created]
        return jsonResponse(created, 201)
      }
      if (url.endsWith(`/api/v1/school/enrolments/${ENROLMENT_1_ID}/transfer`) && method === 'POST') {
        const payload = JSON.parse(String(init?.body)) as {
          target_section_id: string
          effective_date: string | null
        }
        if (payload.effective_date === '2026-12-10') {
          return jsonResponse(
            {
              success: false,
              error: {
                code: 'ENROLMENT_ATTENDANCE_CONFLICT',
                message: 'Attendance conflict.',
                details: {
                  earliest_allowed_date: '2026-12-16',
                  max_attendance_date: '2026-12-15',
                  enrolment_start_date: '2026-04-10',
                },
              },
              request_id: 'req-att-conflict',
            },
            409,
          )
        }
        const baseEnrolment = enrolments[0]
        if (!baseEnrolment) {
          throw new Error('Expected active enrolment before transfer')
        }
        const closedPrev: SectionEnrolment = {
          ...baseEnrolment,
          status: 'TRANSFERRED',
          end_date: '2026-12-15',
          ended_at: '2026-12-16T08:00:00Z',
        }
        const nextEnr: SectionEnrolment = {
          ...baseEnrolment,
          id: '99999999-9999-9999-9999-999999999990',
          section_id: payload.target_section_id,
          start_date: payload.effective_date ?? '2026-12-16',
        }
        enrolments = [closedPrev]
        return jsonResponse({ previous_enrolment: closedPrev, new_enrolment: nextEnr })
      }
      if (url.endsWith(`/api/v1/school/enrolments/${ENROLMENT_1_ID}/withdraw`) && method === 'POST') {
        withdrawCalls += 1
        const baseEnrolment = enrolments[0]
        if (!baseEnrolment) {
          throw new Error('Expected active enrolment before withdraw')
        }
        const closed: SectionEnrolment = {
          ...baseEnrolment,
          status: 'WITHDRAWN',
          end_date: '2026-12-19',
          ended_at: '2026-12-20T08:00:00Z',
        }
        enrolments = []
        return jsonResponse(closed)
      }
      throw new Error(`Unexpected fetch URL: ${method} ${url}`)
    })

    renderSchoolRoute('/classes')
    const sectionATitle = await screen.findByText('Class 8 — Section A')
    const sectionACard = sectionATitle.closest('article')
    if (!sectionACard) {
      throw new Error('Expected Section A card article')
    }
    expect(within(sectionACard).getByText('Selected')).toBeInTheDocument()
    expect(within(sectionACard).queryByRole('button', { name: 'Selected' })).not.toBeInTheDocument()
    expect(within(sectionACard).getByText('Not assigned')).toBeInTheDocument()
    expect(within(sectionACard).getByText(/0 students/)).toBeInTheDocument()
    assertNoInternalOrUnbuiltText()

    // 1. Assign teacher via searchable list (never typing a UUID).
    const [assignTeacherBtn] = screen.getAllByRole('button', { name: 'Assign Teacher' })
    if (!assignTeacherBtn) {
      throw new Error('Expected Assign Teacher button')
    }
    await user.click(assignTeacherBtn)
    const assignDialog = screen.getByRole('dialog', {
      name: 'Assign Teacher to Class 8 — A',
    })
    expect(within(assignDialog).queryByLabelText(/Teacher ID/i)).not.toBeInTheDocument()
    const invitedBtn = await within(assignDialog).findByRole('option', {
      name: /Rohan Invited/i,
    })
    expect(invitedBtn).toBeDisabled()

    await user.type(
      within(assignDialog).getByPlaceholderText(/Search active teachers/i),
      'Ananya',
    )
    await user.click(within(assignDialog).getByRole('button', { name: 'Search' }))
    const ananyaOption = await within(assignDialog).findByRole('option', {
      name: /Ananya Deshmukh/i,
    })
    await user.click(ananyaOption)
    await user.click(within(assignDialog).getByRole('button', { name: 'Assign Teacher' }))
    expect(
      await screen.findByText('Ananya Deshmukh assigned to Class 8 — Section A.'),
    ).toBeInTheDocument()
    expect(await within(sectionACard).findByText('Ananya Deshmukh')).toBeInTheDocument()

    // Unassigning requires explicit confirmation dialog before API POST runs.
    await user.click(await screen.findByRole('button', { name: 'Unassign' }))
    expect(unassignCalls).toBe(0)
    const unassignDialog = screen.getByRole('dialog', { name: 'Unassign Ananya Deshmukh?' })
    await user.click(within(unassignDialog).getByRole('button', { name: 'Confirm Unassignment' }))
    expect(
      await screen.findByText('Ananya Deshmukh unassigned from Class 8 — Section A.'),
    ).toBeInTheDocument()
    expect(unassignCalls).toBe(1)
    expect(await within(sectionACard).findByText('Not assigned')).toBeInTheDocument()

    // 2. Enrol student via searchable picker and verify 409 roll conflict translates cleanly.
    const [enrolStudentBtn] = screen.getAllByRole('button', { name: 'Enrol Student' })
    if (!enrolStudentBtn) {
      throw new Error('Expected Enrol Student button')
    }
    await user.click(enrolStudentBtn)
    const enrolDialog = screen.getByRole('dialog', { name: 'Enrol Student in Class 8 — A' })
    expect(within(enrolDialog).queryByLabelText(/Student ID/i)).not.toBeInTheDocument()
    const aaravOption = await within(enrolDialog).findByRole('option', {
      name: /Aarav Sharma/i,
    })
    await user.click(aaravOption)
    await user.type(within(enrolDialog).getByLabelText(/Roll Number/i), '99')
    await user.click(within(enrolDialog).getByRole('button', { name: 'Enrol Student' }))
    expect(
      await within(enrolDialog).findByText(
        'That roll number is already taken by another student in this section.',
      ),
    ).toBeInTheDocument()

    await user.clear(within(enrolDialog).getByLabelText(/Roll Number/i))
    await user.type(within(enrolDialog).getByLabelText(/Roll Number/i), '1')
    await user.click(within(enrolDialog).getByRole('button', { name: 'Enrol Student' }))
    expect(
      await screen.findByText('Aarav Sharma enrolled in Class 8 — Section A.'),
    ).toBeInTheDocument()
    expect(await within(sectionACard).findByText(/1 student\b/)).toBeInTheDocument()

    // 3. Withdraw button opens confirmation modal without immediate mutation.
    await user.click(await screen.findByRole('button', { name: 'Withdraw' }))
    expect(withdrawCalls).toBe(0)
    const withdrawDialog = screen.getByRole('dialog', { name: 'Withdraw Aarav Sharma?' })
    await user.click(within(withdrawDialog).getByRole('button', { name: 'Cancel' }))
    expect(withdrawCalls).toBe(0)

    // 4. Transfer modal shows confirmation copy and formats 409 attendance conflict dates plainly.
    await user.click(screen.getByRole('button', { name: 'Transfer' }))
    const transferDialog = screen.getByRole('dialog', { name: 'Transfer Aarav Sharma' })
    expect(within(transferDialog).getByText('Transfer date rule')).toBeInTheDocument()
    expect(
      within(transferDialog).getByText(
        /last day in the current section is the day before the effective date/i,
      ),
    ).toBeInTheDocument()
    await user.type(within(transferDialog).getByLabelText(/Effective Date/i), '2026-12-10')
    await user.click(within(transferDialog).getByRole('button', { name: 'Confirm Transfer' }))

    expect(
      await within(transferDialog).findByText(
        /Attendance was already recorded through 15 Dec 2026 in the current section\. Choose 16 Dec 2026 or later as the effective date\./i,
      ),
    ).toBeInTheDocument()
    assertNoInternalOrUnbuiltText()

    await user.clear(within(transferDialog).getByLabelText(/Effective Date/i))
    await user.type(within(transferDialog).getByLabelText(/Effective Date/i), '2026-12-16')
    expect(
      within(transferDialog).getByText(
        'Chosen date: 16 Dec 2026 — last day in current section: 15 Dec 2026; starts new section: 16 Dec 2026.',
      ),
    ).toBeInTheDocument()
    await user.click(within(transferDialog).getByRole('button', { name: 'Confirm Transfer' }))
    expect(
      await screen.findByText(
        'Aarav Sharma transferred to Class 8 — Section B effective 16 Dec 2026.',
      ),
    ).toBeInTheDocument()

    // 5. Ensure no unbuilt or internal labels exist after operations.
    await waitFor(() => {
      assertNoInternalOrUnbuiltText()
    })
  }, 15_000)

  it('confirms withdrawal cleanly and formats server attendance conflict dates', async () => {
    const user = userEvent.setup()

    const year: AcademicYear = {
      id: YEAR_ID,
      school_id: SCHOOL_ID,
      name: '2026-2027',
      start_date: '2026-04-01',
      end_date: '2027-03-31',
      is_current: true,
      created_at: '2026-04-01T00:00:00Z',
      updated_at: '2026-04-01T00:00:00Z',
    }
    const classes: SchoolClass[] = [
      {
        id: CLASS_8_ID,
        school_id: SCHOOL_ID,
        name: 'Class 8',
        grade_level: 8,
        is_active: true,
        created_at: '2026-04-01T00:00:00Z',
        updated_at: '2026-04-01T00:00:00Z',
      },
    ]
    const sectionA: SchoolSection = {
      id: SECTION_A_ID,
      school_id: SCHOOL_ID,
      academic_year_id: YEAR_ID,
      academic_year_name: '2026-2027',
      class_id: CLASS_8_ID,
      class_name: 'Class 8',
      grade_level: 8,
      name: 'A',
      room_label: 'Room 204',
      capacity: 40,
      is_active: true,
      class_teacher_names: [],
      active_student_count: 1,
      created_at: '2026-04-01T00:00:00Z',
      updated_at: '2026-04-01T00:00:00Z',
    }
    const activeEnrolment: SectionEnrolment = {
      id: ENROLMENT_1_ID,
      school_id: SCHOOL_ID,
      academic_year_id: YEAR_ID,
      section_id: SECTION_A_ID,
      student_id: STUDENT_1_ID,
      student_full_name: 'Aarav Sharma',
      admission_number: 'ADM-801',
      student_card_code: 'CRD-801',
      roll_number: 1,
      status: 'ACTIVE',
      start_date: '2026-04-10',
      end_date: null,
      enrolled_by_id: SCHOOL_ADMIN.id,
      enrolled_at: '2026-04-10T08:00:00Z',
      ended_at: null,
      created_at: '2026-04-10T08:00:00Z',
      updated_at: '2026-04-10T08:00:00Z',
    }
    let currentEnrolments: SectionEnrolment[] = [activeEnrolment]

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
        return jsonResponse({ items: [year], total: 1, limit: 50, offset: 0 })
      }
      if (url.includes('/api/v1/school/classes')) {
        return jsonResponse({ items: classes, total: 1, limit: 50, offset: 0 })
      }
      if (url.includes('/api/v1/school/sections?')) {
        return jsonResponse({ items: [sectionA], total: 1, limit: 100, offset: 0 })
      }
      if (url.includes(`/api/v1/school/sections/${SECTION_A_ID}/teachers?`)) {
        return jsonResponse({
          section_id: SECTION_A_ID,
          items: [],
          total: 0,
          limit: 50,
          offset: 0,
        })
      }
      if (url.includes('/api/v1/school/subjects')) {
        return jsonResponse({ items: [], total: 0, limit: 100, offset: 0 })
      }
      if (url.includes(`/api/v1/school/sections/${SECTION_A_ID}/subjects`)) {
        return jsonResponse({
          section_id: SECTION_A_ID,
          items: [],
          total: 0,
          limit: 50,
          offset: 0,
        })
      }
      if (url.includes(`/api/v1/school/sections/${SECTION_A_ID}/enrolments?`)) {
        return jsonResponse({
          section_id: SECTION_A_ID,
          effective_date: null,
          items: currentEnrolments,
          total: currentEnrolments.length,
          limit: 20,
          offset: 0,
        })
      }
      if (url.endsWith(`/api/v1/school/enrolments/${ENROLMENT_1_ID}/withdraw`) && method === 'POST') {
        const payload = JSON.parse(String(init?.body)) as { effective_date: string | null }
        if (payload.effective_date === '2026-05-01') {
          return jsonResponse(
            {
              success: false,
              error: {
                code: 'ENROLMENT_ATTENDANCE_CONFLICT',
                message: 'Attendance conflict.',
                details: {
                  earliest_allowed_date: '2026-05-02',
                  max_attendance_date: '2026-05-01',
                },
              },
              request_id: 'req-wd-conflict',
            },
            409,
          )
        }
        const closed: SectionEnrolment = {
          ...activeEnrolment,
          status: 'WITHDRAWN',
          end_date: '2026-05-01',
          ended_at: '2026-05-02T08:00:00Z',
        }
        currentEnrolments = []
        return jsonResponse(closed)
      }
      throw new Error(`Unexpected fetch URL: ${method} ${url}`)
    })

    renderSchoolRoute('/classes')
    expect(await screen.findByText('Aarav Sharma')).toBeInTheDocument()

    const rowWithdrawBtn = screen.getByRole('button', { name: 'Withdraw' })
    expect(rowWithdrawBtn).toHaveClass('vs-btn--outlineDanger')
    expect(rowWithdrawBtn).not.toHaveClass('vs-btn--danger')
    await user.click(rowWithdrawBtn)

    const withdrawDialog = screen.getByRole('dialog', { name: 'Withdraw Aarav Sharma?' })
    expect(within(withdrawDialog).getByText('Withdrawal date rule')).toBeInTheDocument()
    expect(
      within(withdrawDialog).getByText(
        /last day in this section is the day before the effective date/i,
      ),
    ).toBeInTheDocument()
    const confirmBtn = within(withdrawDialog).getByRole('button', { name: 'Confirm Withdrawal' })
    expect(confirmBtn).toHaveClass('vs-btn--danger')

    await user.type(within(withdrawDialog).getByLabelText(/Effective Date/i), '2026-05-01')
    await user.click(confirmBtn)
    expect(
      await within(withdrawDialog).findByText(
        /Attendance was already recorded through 1 May 2026 in the current section\. Choose 2 May 2026 or later as the effective date\./i,
      ),
    ).toBeInTheDocument()

    await user.clear(within(withdrawDialog).getByLabelText(/Effective Date/i))
    await user.type(within(withdrawDialog).getByLabelText(/Effective Date/i), '2026-05-02')
    expect(
      within(withdrawDialog).getByText(
        'Chosen date: 2 May 2026 — last day in section: 1 May 2026; withdrawn from 2 May 2026.',
      ),
    ).toBeInTheDocument()
    await user.click(confirmBtn)
    expect(
      await screen.findByText('Aarav Sharma withdrawn from this section.'),
    ).toBeInTheDocument()
  })
})
