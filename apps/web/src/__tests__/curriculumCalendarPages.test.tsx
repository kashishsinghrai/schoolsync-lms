// Integration tests for Subject Catalog, Section Subject Teachers, and Calendar Shift Approval UI.

import { render, screen, within } from '@testing-library/react'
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
  TeacherDirectoryItem,
} from '../types/academic'
import type { AuthUser } from '../types/auth'
import type {
  CalendarEventItem,
  SectionSubjectItem,
  SubjectItem,
  SyllabusShiftPreviewItem,
} from '../types/syllabus'

const SCHOOL_ID = '22222222-2222-2222-2222-222222222222'
const YEAR_ID = '33333333-3333-3333-3333-333333333333'
const CLASS_8_ID = '44444444-4444-4444-4444-444444444444'
const SECTION_A_ID = '55555555-5555-5555-5555-555555555555'
const TEACHER_1_ID = '77777777-7777-7777-7777-777777777777'
const SUBJECT_1_ID = 'aaaa1111-1111-1111-1111-111111111111'
const CHAPTER_1_ID = 'bbbb1111-1111-1111-1111-111111111111'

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

function renderRoute(initialEntry: string) {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>,
  )
}

describe('School Admin Subjects and Academic Calendar Shift UI', () => {
  beforeEach(() => {
    resetAuthBootstrapForTests()
    document.cookie = 'schoolsync_csrf=csrf-pr6a-test; path=/'
  })

  afterEach(() => {
    vi.restoreAllMocks()
    resetAuthBootstrapForTests()
  })

  it('creates catalog subjects and maps section subject teacher via searchable picker', async () => {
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
    const cls: SchoolClass = {
      id: CLASS_8_ID,
      school_id: SCHOOL_ID,
      name: 'Class 8',
      grade_level: 8,
      is_active: true,
      created_at: '2026-04-01T00:00:00Z',
      updated_at: '2026-04-01T00:00:00Z',
    }
    const secA: SchoolSection = {
      id: SECTION_A_ID,
      school_id: SCHOOL_ID,
      academic_year_id: YEAR_ID,
      academic_year_name: '2026-2027',
      class_id: CLASS_8_ID,
      class_name: 'Class 8',
      grade_level: 8,
      name: 'A',
      room_label: 'Room 101',
      capacity: 40,
      is_active: true,
      class_teacher_names: [],
      active_student_count: 0,
      created_at: '2026-04-01T00:00:00Z',
      updated_at: '2026-04-01T00:00:00Z',
    }
    const teacher: TeacherDirectoryItem = {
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
    }

    let catalog: SubjectItem[] = []
    let mappings: SectionSubjectItem[] = []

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
        return jsonResponse({ items: [cls], total: 1, limit: 50, offset: 0 })
      }
      if (url.includes('/api/v1/school/sections?')) {
        return jsonResponse({ items: [secA], total: 1, limit: 100, offset: 0 })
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
      if (url.includes(`/api/v1/school/sections/${SECTION_A_ID}/enrolments?`)) {
        return jsonResponse({
          section_id: SECTION_A_ID,
          effective_date: null,
          items: [],
          total: 0,
          limit: 20,
          offset: 0,
        })
      }
      if (url.includes('/api/v1/school/subjects') && method === 'GET') {
        return jsonResponse({ items: catalog, total: catalog.length, limit: 100, offset: 0 })
      }
      if (url.endsWith('/api/v1/school/subjects') && method === 'POST') {
        const body = JSON.parse(String(init?.body)) as { code: string; name: string }
        const created: SubjectItem = {
          id: SUBJECT_1_ID,
          school_id: SCHOOL_ID,
          code: body.code,
          name: body.name,
          is_active: true,
          created_at: '2026-04-02T00:00:00Z',
          updated_at: '2026-04-02T00:00:00Z',
        }
        catalog = [created]
        return jsonResponse(created, 201)
      }
      if (url.includes(`/api/v1/school/sections/${SECTION_A_ID}/subjects`) && method === 'GET') {
        return jsonResponse({
          section_id: SECTION_A_ID,
          items: mappings,
          total: mappings.length,
          limit: 50,
          offset: 0,
        })
      }
      if (url.endsWith(`/api/v1/school/sections/${SECTION_A_ID}/subjects`) && method === 'PUT') {
        const body = JSON.parse(String(init?.body)) as {
          subject_id: string
          teacher_id: string | null
          weekly_periods: number
        }
        const saved: SectionSubjectItem = {
          id: 'cccc1111-1111-1111-1111-111111111111',
          school_id: SCHOOL_ID,
          academic_year_id: YEAR_ID,
          section_id: SECTION_A_ID,
          subject_id: body.subject_id,
          subject_code: 'SCI',
          subject_name: 'Science',
          teacher_id: body.teacher_id,
          teacher_name: body.teacher_id ? teacher.full_name : null,
          weekly_periods: body.weekly_periods,
          is_active: true,
          updated_at: '2026-04-02T00:00:00Z',
        }
        mappings = [saved]
        return jsonResponse(saved)
      }
      if (url.includes('/api/v1/school/teachers')) {
        return jsonResponse({ items: [teacher], total: 1, limit: 20, offset: 0 })
      }
      throw new Error(`Unexpected fetch URL: ${method} ${url}`)
    })

    renderRoute('/classes')
    expect(
      await screen.findByText('Class 8 — Section A: Subjects & Teachers', {}, { timeout: 10_000 }),
    ).toBeInTheDocument()

    // Open catalog and create Science (SCI).
    await user.click(screen.getByRole('button', { name: 'Subject Catalog' }))
    const catalogModal = screen.getByRole('dialog', { name: 'School Subject Catalog' })
    await user.type(within(catalogModal).getByLabelText(/Subject Code/i), 'SCI')
    await user.type(within(catalogModal).getByLabelText(/Subject Name/i), 'Science')
    await user.click(within(catalogModal).getByRole('button', { name: 'Add Subject' }))
    expect(await within(catalogModal).findByText('Science')).toBeInTheDocument()
    await user.click(within(catalogModal).getByRole('button', { name: 'Done' }))

    // Map Science to Section A with Ananya Deshmukh via PeopleSearchPicker.
    const [addSectionSubjBtn] = screen.getAllByRole('button', { name: 'Add Section Subject' })
    await user.click(addSectionSubjBtn!)
    const mapDialog = screen.getByRole('dialog', { name: /Add Subject to Class 8 — A/i })
    await user.click(await within(mapDialog).findByRole('option', { name: /Ananya Deshmukh/i }))
    await user.click(within(mapDialog).getByRole('button', { name: 'Save Subject Assignment' }))
    expect(
      await screen.findByText('Science saved for Class 8 — Section A.'),
    ).toBeInTheDocument()
    expect(await screen.findByText('5 lessons')).toBeInTheDocument()
  }, 15_000)

  it(
    'adds calendar event, previews syllabus shift, and approves with substitute flag',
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
    const secA: SchoolSection = {
      id: SECTION_A_ID,
      school_id: SCHOOL_ID,
      academic_year_id: YEAR_ID,
      academic_year_name: '2026-2027',
      class_id: CLASS_8_ID,
      class_name: 'Class 8',
      grade_level: 8,
      name: 'A',
      room_label: 'Room 101',
      capacity: 40,
      is_active: true,
      class_teacher_names: [],
      active_student_count: 25,
      created_at: '2026-04-01T00:00:00Z',
      updated_at: '2026-04-01T00:00:00Z',
    }

    let events: CalendarEventItem[] = []
    let shifts: SyllabusShiftPreviewItem[] = []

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
      if (url.includes('/api/v1/school/sections?')) {
        return jsonResponse({ items: [secA], total: 1, limit: 100, offset: 0 })
      }
      if (url.includes('/api/v1/school/calendar/events') && method === 'GET') {
        return jsonResponse({ items: events, total: events.length, limit: 50, offset: 0 })
      }
      if (url.endsWith('/api/v1/school/calendar/events') && method === 'POST') {
        const body = JSON.parse(String(init?.body)) as {
          event_date: string
          event_type: CalendarEventItem['event_type']
          title: string
          affects_syllabus: boolean
        }
        const createdEvt: CalendarEventItem = {
          id: 'evt-1',
          school_id: SCHOOL_ID,
          academic_year_id: YEAR_ID,
          event_date: body.event_date,
          event_type: body.event_type,
          title: body.title,
          section_id: null,
          section_label: null,
          teacher_id: null,
          teacher_name: null,
          affects_syllabus: body.affects_syllabus,
          created_at: '2026-10-01T00:00:00Z',
        }
        const pendingItem: SyllabusShiftPreviewItem = {
          chapter_id: CHAPTER_1_ID,
          academic_year_id: YEAR_ID,
          section_id: SECTION_A_ID,
          class_name: 'Class 8',
          section_name: 'A',
          subject_id: SUBJECT_1_ID,
          subject_name: 'Science',
          teacher_name: 'Ananya Deshmukh',
          term_label: 'Term 1',
          sequence_no: 1,
          chapter_title: 'Force and Pressure',
          planned_end_date: '2026-10-15',
          shifted_end_date: null,
          preview_shifted_end_date: '2026-10-16',
          pending_shift_days: 1,
          approved_shift_days: 0,
          substitute_requested: false,
          parent_notified_at: null,
          trigger_events: ['HOLIDAY: Diwali Break (12 Oct 2026)'],
        }
        events = [createdEvt]
        shifts = [pendingItem]
        return jsonResponse({ event: createdEvt, affected_shifts: [pendingItem] }, 201)
      }
      if (url.includes('/api/v1/school/syllabus/shifts/preview') && method === 'GET') {
        const showApproved = url.includes('include_approved=true')
        const visible = showApproved
          ? shifts
          : shifts.filter((item) => item.pending_shift_days > 0)
        return jsonResponse({ items: visible, total: visible.length, limit: 50, offset: 0 })
      }
      if (url.endsWith('/api/v1/school/syllabus/shifts/approve') && method === 'POST') {
        const body = JSON.parse(String(init?.body)) as {
          chapter_ids: string[]
          request_substitute: boolean
        }
        expect(body.chapter_ids).toEqual([CHAPTER_1_ID])
        expect(body.request_substitute).toBe(true)
        const updated: SyllabusShiftPreviewItem = {
          ...shifts[0]!,
          pending_shift_days: 0,
          approved_shift_days: 1,
          shifted_end_date: '2026-10-16',
          substitute_requested: true,
          parent_notified_at: '2026-10-12T10:00:00Z',
        }
        shifts = [updated]
        return jsonResponse({ approved_count: 1, items: [updated] })
      }
      throw new Error(`Unexpected fetch URL: ${method} ${url}`)
    })

    renderRoute('/calendar')
    expect(
      await screen.findByText(
        'Academic Calendar & Auto-Shifted Syllabus Warnings',
        {},
        { timeout: 10_000 },
      ),
    ).toBeInTheDocument()
    expect(await screen.findByText('No calendar events added yet')).toBeInTheDocument()

    // Add a holiday and verify selected Indian date preview appears cleanly.
    const [addBtn] = screen.getAllByRole('button', { name: 'Add Holiday or Leave' })
    await user.click(addBtn!)
    const addDialog = screen.getByRole('dialog', { name: 'Add Holiday, PTM, Exam, or Leave' })
    await user.type(within(addDialog).getByLabelText(/Event Date/i), '2026-10-12')
    expect(within(addDialog).getByText('Selected date: 12 Oct 2026')).toBeInTheDocument()
    await user.type(within(addDialog).getByLabelText(/Title/i), 'Diwali Break')
    await user.click(within(addDialog).getByRole('button', { name: 'Add Calendar Event' }))

    expect(await screen.findByText('+1 days pending')).toBeInTheDocument()
    expect(screen.getByText(/Force and Pressure/i)).toBeInTheDocument()

    // Select pending chapter and approve with substitute recovery requested.
    const checkbox = screen.getByRole('checkbox', {
      name: /Select Force and Pressure \(Class 8 A\)/i,
    })
    await user.click(checkbox)
    await user.click(screen.getByRole('button', { name: 'Approve & Notify Parents (1)' }))

    const approveDialog = screen.getByRole('dialog', {
      name: 'Approve Syllabus Shifts & Notify Parents?',
    })
    await user.click(
      within(approveDialog).getByRole('checkbox', {
        name: /Flag selected chapters for substitute teacher recovery/i,
      }),
    )
    await user.click(within(approveDialog).getByRole('button', { name: 'Confirm & Publish Shifts' }))

    expect(
      await screen.findByText('1 chapter shift approved and published to parents.'),
    ).toBeInTheDocument()

    // Ensure zero developer jargon appears anywhere on /calendar.
    const bodyText = document.body.textContent ?? ''
    for (const forbidden of ['PR 6A', '/api/v1/', 'SCHOOL_ADMIN', 'TEACHER_LEAVE', 'pending_shift_days']) {
      expect(bodyText).not.toContain(forbidden)
    }
    },
    15_000,
  )
})
