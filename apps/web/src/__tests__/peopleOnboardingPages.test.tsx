// Integration tests verifying directory tabs, one-time codes, anti-override consent, and audit UI.

import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from '../App'
import { AuthProvider } from '../auth/AuthContext'
import { resetAuthBootstrapForTests } from '../auth/useAuth'
import type {
  ConsentHistoryResponse,
  ConsentRecordResponse,
  InviteDirectoryItem,
  ParentDirectoryItem,
  ParentLinkSummary,
  SchoolAuditLogItem,
  StudentDirectoryItem,
  TeacherDirectoryItem,
} from '../types/people'

const SCHOOL_ID = '11111111-1111-1111-1111-111111111111'
const SCHOOL_ADMIN = {
  id: '22222222-2222-2222-2222-222222222222',
  school_id: SCHOOL_ID,
  role: 'SCHOOL_ADMIN' as const,
  full_name: 'Meera Kulkarni',
  email: 'principal@svm.edu',
  phone: null,
  username: null,
  must_change_password: false,
  email_verified_at: '2026-04-01T00:00:00Z',
  activated_at: '2026-04-01T00:00:00Z',
  last_login_at: '2026-04-02T00:00:00Z',
}
const SCHOOL = {
  id: SCHOOL_ID,
  name: 'Saraswati Vidya Mandir',
  code: 'SVM-PUNE',
  status: 'APPROVED' as const,
}

const STUDENT_1_ID = '33333333-3333-3333-3333-333333333331'
const STUDENT_2_ID = '33333333-3333-3333-3333-333333333332'
const PARENT_1_ID = '44444444-4444-4444-4444-444444444441'
const PARENT_2_ID = '44444444-4444-4444-4444-444444444442'
const TEACHER_1_ID = '55555555-5555-5555-5555-555555555551'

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
    'PARENT_REVOCATION_OVERRIDE_FORBIDDEN',
    'DATA_PROCESSING',
    'ATTENDANCE_CARD',
    'ADMIN_OFFLINE_FORM',
    '/api/v1/',
    'Bulk Import CSV',
    'Fees Management',
  ]) {
    expect(text).not.toContain(forbidden)
  }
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

describe('School Admin People Profiles, Consent Anti-Override & Audit UI', () => {
  beforeEach(() => {
    resetAuthBootstrapForTests()
    document.cookie = 'schoolsync_csrf=csrf-people-test; path=/'
  })

  afterEach(() => {
    vi.restoreAllMocks()
    resetAuthBootstrapForTests()
  })

  it(
    'switches directory tabs, shows one-time codes without storage/logging, reissues codes, resends invites, and edits profiles',
    async () => {
      const user = userEvent.setup({ delay: null })

      const setStorageSpy = vi.spyOn(Storage.prototype, 'setItem')
      const consoleLogSpy = vi.spyOn(console, 'log').mockImplementation(() => {})
      const consoleInfoSpy = vi.spyOn(console, 'info').mockImplementation(() => {})

      let students: StudentDirectoryItem[] = [
        {
          id: STUDENT_1_ID,
          school_id: SCHOOL_ID,
          full_name: 'Aarav Sharma',
          admission_number: 'ADM-101',
          student_card_code: 'CRD-101',
          grade_level: 8,
          email: null,
          phone: null,
          is_active: true,
          activated: false,
          activated_at: null,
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
      let parents: ParentDirectoryItem[] = [
        {
          id: PARENT_1_ID,
          school_id: SCHOOL_ID,
          full_name: 'Rajesh Sharma',
          email: 'rajesh@family.test',
          phone: '+919822045120',
          is_active: true,
          activated: true,
          activated_at: '2026-04-01T00:00:00Z',
          last_login_at: '2026-04-05T08:00:00Z',
          linked_children_count: 1,
          linked_children: [
            {
              link_id: '77777777-7777-7777-7777-777777777771',
              student_id: STUDENT_1_ID,
              full_name: 'Aarav Sharma',
              admission_number: 'ADM-101',
              grade_level: 8,
              relationship_type: 'FATHER',
            },
          ],
          created_at: '2026-04-01T00:00:00Z',
          updated_at: '2026-04-01T00:00:00Z',
        },
      ]
      let teachers: TeacherDirectoryItem[] = [
        {
          id: TEACHER_1_ID,
          school_id: SCHOOL_ID,
          full_name: 'Ananya Deshmukh',
          email: 'ananya@svm.edu',
          phone: '+919811122233',
          is_active: true,
          activated: true,
          activated_at: '2026-04-01T00:00:00Z',
          last_login_at: null,
          active_section_count: 0,
          assigned_sections: [],
          created_at: '2026-04-01T00:00:00Z',
          updated_at: '2026-04-01T00:00:00Z',
        },
      ]
      let invites: InviteDirectoryItem[] = [
        {
          id: '88888888-8888-8888-8888-888888888881',
          school_id: SCHOOL_ID,
          role: 'TEACHER',
          target_user_id: null,
          target_student_name: null,
          target_admission_number: null,
          email: 'meera.invite@svm.edu',
          phone: '+919900112233',
          status: 'PENDING',
          attempt_count: 0,
          max_attempts: 5,
          invited_by_id: SCHOOL_ADMIN.id,
          invited_by_name: 'Meera Kulkarni',
          expires_at: '2026-04-15T12:00:00Z',
          accepted_at: null,
          revoked_at: null,
          created_at: '2026-04-10T12:00:00Z',
        },
        {
          id: '88888888-8888-8888-8888-888888888883',
          school_id: SCHOOL_ID,
          role: 'STUDENT',
          target_user_id: STUDENT_1_ID,
          target_student_name: 'Aarav Sharma',
          target_admission_number: 'ADM-101',
          email: null,
          phone: null,
          status: 'PENDING',
          attempt_count: 0,
          max_attempts: 5,
          invited_by_id: SCHOOL_ADMIN.id,
          invited_by_name: 'Meera Kulkarni',
          expires_at: '2026-04-17T12:00:00Z',
          accepted_at: null,
          revoked_at: null,
          created_at: '2026-04-10T12:05:00Z',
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
        if (url.includes('/api/v1/school/students?') && method === 'GET') {
          return jsonResponse({
            items: students,
            total: students.length,
            limit: 20,
            offset: 0,
          })
        }
        if (url.endsWith('/api/v1/school/students') && method === 'POST') {
          const payload = JSON.parse(String(init?.body)) as {
            full_name: string
            admission_number: string
            grade_level: number | null
          }
          const created: StudentDirectoryItem = {
            id: STUDENT_2_ID,
            school_id: SCHOOL_ID,
            full_name: payload.full_name,
            admission_number: payload.admission_number,
            student_card_code: 'CRD-102',
            grade_level: payload.grade_level,
            email: null,
            phone: null,
            is_active: true,
            activated: false,
            activated_at: null,
            active_parent_count: 0,
            data_processing_granted: false,
            data_processing_revoked: false,
            attendance_card_granted: false,
            attendance_card_revoked: false,
            current_enrolment: null,
            created_at: '2026-04-11T08:00:00Z',
            updated_at: '2026-04-11T08:00:00Z',
          }
          students = [...students, created]
          return jsonResponse(
            {
              student_id: created.id,
              school_id: SCHOOL_ID,
              full_name: created.full_name,
              admission_number: created.admission_number,
              student_card_code: created.student_card_code,
              grade_level: created.grade_level,
              activated: false,
              activation_code: 'ONETIME78',
              activation_expires_at: '2026-04-18T08:00:00Z',
            },
            201,
          )
        }
        if (
          url.endsWith(`/api/v1/school/students/${STUDENT_1_ID}/reissue-activation-code`) &&
          method === 'POST'
        ) {
          return jsonResponse({
            student_id: STUDENT_1_ID,
            activation_code: 'REISSUE99',
            activation_expires_at: '2026-04-18T09:00:00Z',
            revoked_previous_codes: 1,
          })
        }
        if (url.endsWith(`/api/v1/school/parents?limit=1&offset=0`) && method === 'GET') {
          return jsonResponse({ items: [], total: parents.length, limit: 1, offset: 0 })
        }
        if (url.includes('/api/v1/school/parents?') && method === 'GET') {
          return jsonResponse({ items: parents, total: parents.length, limit: 20, offset: 0 })
        }
        if (url.endsWith(`/api/v1/school/parents/${PARENT_1_ID}`) && method === 'PATCH') {
          const payload = JSON.parse(String(init?.body)) as { phone?: string | null }
          const updated = { ...parents[0]!, phone: payload.phone ?? null }
          parents = [updated]
          return jsonResponse(updated)
        }
        if (url.includes('/api/v1/school/teachers?') && method === 'GET') {
          return jsonResponse({
            items: teachers,
            total: teachers.length,
            limit: 20,
            offset: 0,
          })
        }
        if (url.endsWith(`/api/v1/school/teachers/${TEACHER_1_ID}`) && method === 'PATCH') {
          const payload = JSON.parse(String(init?.body)) as { full_name?: string }
          const updated = { ...teachers[0]!, full_name: payload.full_name ?? teachers[0]!.full_name }
          teachers = [updated]
          return jsonResponse(updated)
        }
        if (url.includes('/api/v1/school/invites?') && method === 'GET') {
          return jsonResponse({
            items: invites,
            total: invites.length,
            limit: 20,
            offset: 0,
          })
        }
        if (url.endsWith('/api/v1/school/invites') && method === 'POST') {
          const payload = JSON.parse(String(init?.body)) as {
            role: 'TEACHER' | 'PARENT' | 'STUDENT' | 'SCHOOL_ADMIN'
            email: string
            phone: string | null
          }
          const createdInvite: InviteDirectoryItem = {
            id: '88888888-8888-8888-8888-888888888882',
            school_id: SCHOOL_ID,
            role: payload.role,
            target_user_id: null,
            target_student_name: null,
            target_admission_number: null,
            email: payload.email,
            phone: payload.phone,
            status: 'PENDING',
            attempt_count: 0,
            max_attempts: 5,
            invited_by_id: SCHOOL_ADMIN.id,
            invited_by_name: 'Meera Kulkarni',
            expires_at: '2026-04-19T12:00:00Z',
            accepted_at: null,
            revoked_at: null,
            created_at: '2026-04-11T12:00:00Z',
          }
          invites = [createdInvite, { ...invites[0]!, status: 'REVOKED' }]
          return jsonResponse(
            {
              invite_id: createdInvite.id,
              school_id: SCHOOL_ID,
              role: createdInvite.role,
              target_user_id: null,
              student_card_code: null,
              expires_at: createdInvite.expires_at,
              email_dispatched: true,
            },
            201,
          )
        }
        throw new Error(`Unexpected fetch URL: ${method} ${url}`)
      })

      renderRoute('/people')
      expect(await screen.findByText('Aarav Sharma')).toBeInTheDocument()
      expect(await screen.findByRole('tab', { name: 'Students (1)' })).toBeInTheDocument()
      expect(screen.getByRole('tab', { name: 'Parents (1)' })).toBeInTheDocument()
      expect(screen.getByRole('tab', { name: 'Teachers (1)' })).toBeInTheDocument()
      expect(screen.getByRole('tab', { name: 'Invitations (2)' })).toBeInTheDocument()
      assertNoInternalOrUnbuiltText()

      // 1. Add contact-less student -> view one-time code -> close wipes from DOM; never stored/logged.
      await user.click(screen.getByRole('button', { name: 'Add Student' }))
      const addDialog = screen.getByRole('dialog', { name: 'Add Student Profile' })
      await user.type(within(addDialog).getByLabelText(/Student Full Name/i), 'Diya Deshpande')
      await user.type(within(addDialog).getByLabelText(/Admission Number/i), 'ADM-102')
      await user.selectOptions(within(addDialog).getByLabelText(/Grade Level/i), '7')
      await user.click(
        within(addDialog).getByRole('button', { name: /Create Student & Generate Code/i }),
      )

      const slipDialog = await screen.findByRole('dialog', {
        name: 'One-Time Activation Code for Diya Deshpande',
      })
      expect(within(slipDialog).getByText('Shown once — do not lose this code')).toBeInTheDocument()
      expect(within(slipDialog).getByTestId('one-time-code-value')).toHaveTextContent('ONETIME78')
      expect(setStorageSpy).not.toHaveBeenCalled()
      expect(consoleLogSpy).not.toHaveBeenCalled()
      expect(consoleInfoSpy).not.toHaveBeenCalled()

      await user.click(within(slipDialog).getByRole('button', { name: 'Done, Close Slip' }))
      expect(screen.queryByText('ONETIME78')).not.toBeInTheDocument()
      expect(await screen.findByText('Diya Deshpande')).toBeInTheDocument()

      // 2. Reissue activation code from Edit modal requires confirmation and clears on close.
      const aaravRow = screen.getByText('Aarav Sharma').closest('tr')
      if (!aaravRow) {
        throw new Error('Expected Aarav row')
      }
      await user.click(within(aaravRow).getByRole('button', { name: 'Edit' }))
      const editStudentDialog = screen.getByRole('dialog', { name: 'Edit Aarav Sharma' })
      await user.click(
        within(editStudentDialog).getByRole('button', { name: 'Reissue Activation Code' }),
      )
      expect(
        within(editStudentDialog).getByText('Confirm activation code reissue?'),
      ).toBeInTheDocument()
      await user.click(
        within(editStudentDialog).getByRole('button', { name: 'Confirm Reissue Code' }),
      )
      const reissueSlip = await screen.findByRole('dialog', {
        name: 'One-Time Activation Code for Aarav Sharma',
      })
      expect(within(reissueSlip).getByTestId('one-time-code-value')).toHaveTextContent('REISSUE99')
      // Verify backdrop click and Escape do NOT accidentally dismiss the one-time slip.
      await user.keyboard('{Escape}')
      expect(
        screen.getByRole('dialog', { name: 'One-Time Activation Code for Aarav Sharma' }),
      ).toBeInTheDocument()
      const backdrop = document.querySelector('.vs-modal-backdrop')
      expect(backdrop).not.toBeNull()
      if (backdrop) {
        await user.click(backdrop)
      }
      expect(
        screen.getByRole('dialog', { name: 'One-Time Activation Code for Aarav Sharma' }),
      ).toBeInTheDocument()
      await user.click(within(reissueSlip).getByRole('button', { name: 'Done, Close Slip' }))
      expect(screen.queryByText('REISSUE99')).not.toBeInTheDocument()
      expect(setStorageSpy).not.toHaveBeenCalled()

      // 3. Switch to Parents tab and edit phone number cleanly.
      await user.click(screen.getByRole('tab', { name: /Parents/i }))
      expect(await screen.findByText('Rajesh Sharma')).toBeInTheDocument()
      await user.click(screen.getByRole('button', { name: 'Edit Profile' }))
      const editParentDialog = screen.getByRole('dialog', { name: 'Edit Parent: Rajesh Sharma' })
      const phoneInput = within(editParentDialog).getByLabelText(/Mobile Number/i)
      await user.clear(phoneInput)
      await user.type(phoneInput, '+919822099999')
      await user.click(within(editParentDialog).getByRole('button', { name: 'Save Changes' }))
      expect(await screen.findByText(/\+919822099999/)).toBeInTheDocument()

      // 4. Switch to Teachers tab and edit teacher name.
      await user.click(screen.getByRole('tab', { name: /Teachers/i }))
      expect(await screen.findByText('Ananya Deshmukh')).toBeInTheDocument()
      await user.click(screen.getByRole('button', { name: 'Edit Profile' }))
      const editTeacherDialog = screen.getByRole('dialog', {
        name: 'Edit Teacher: Ananya Deshmukh',
      })
      const teacherNameInput = within(editTeacherDialog).getByLabelText(/Full Name/i)
      await user.clear(teacherNameInput)
      await user.type(teacherNameInput, 'Ananya Kulkarni')
      await user.click(within(editTeacherDialog).getByRole('button', { name: 'Save Changes' }))
      expect(await screen.findByText('Ananya Kulkarni')).toBeInTheDocument()

      // 5. Switch to Invitations tab -> contact-less student shows name/admission, resend works.
      await user.click(screen.getByRole('tab', { name: /Invitations/i }))
      expect(await screen.findByText('meera.invite@svm.edu')).toBeInTheDocument()
      expect(screen.getByText('Aarav Sharma')).toBeInTheDocument()
      expect(screen.getByText(/Adm ADM-101 · Contact-less student/)).toBeInTheDocument()
      await user.click(screen.getByRole('button', { name: 'Resend' }))
      const resendDialog = screen.getByRole('dialog', {
        name: 'Resend Onboarding Invitation',
      })
      expect(within(resendDialog).getByLabelText(/Email Address/i)).toHaveValue(
        'meera.invite@svm.edu',
      )
      await user.type(within(resendDialog).getByLabelText(/Full Name/i), 'Meera Joshi')
      await user.click(within(resendDialog).getByRole('button', { name: 'Send Fresh Invitation' }))
      expect(await screen.findByText(/Teacher invitation created/i)).toBeInTheDocument()
      assertNoInternalOrUnbuiltText()
    },
    15_000,
  )

  it(
    'blocks overriding a personal parent revocation in the UI, links parents via search, and records valid paper consents',
    async () => {
      const user = userEvent.setup({ delay: null })

      const students: StudentDirectoryItem[] = [
        {
          id: STUDENT_1_ID,
          school_id: SCHOOL_ID,
          full_name: 'Aarav Sharma',
          admission_number: 'ADM-101',
          student_card_code: 'CRD-101',
          grade_level: 8,
          email: null,
          phone: null,
          is_active: true,
          activated: true,
          activated_at: '2026-04-02T00:00:00Z',
          active_parent_count: 1,
          data_processing_granted: false,
          data_processing_revoked: true,
          attendance_card_granted: false,
          attendance_card_revoked: false,
          current_enrolment: null,
          created_at: '2026-04-01T00:00:00Z',
          updated_at: '2026-04-01T00:00:00Z',
        },
      ]
      const parentsCatalog: ParentDirectoryItem[] = [
        {
          id: PARENT_1_ID,
          school_id: SCHOOL_ID,
          full_name: 'Sneha Sharma',
          email: 'sneha@family.test',
          phone: '+919822000001',
          is_active: true,
          activated: true,
          activated_at: '2026-04-01T00:00:00Z',
          last_login_at: null,
          linked_children_count: 1,
          linked_children: [],
          created_at: '2026-04-01T00:00:00Z',
          updated_at: '2026-04-01T00:00:00Z',
        },
        {
          id: PARENT_2_ID,
          school_id: SCHOOL_ID,
          full_name: 'Manoj Sharma',
          email: 'manoj@family.test',
          phone: '+919822000002',
          is_active: true,
          activated: true,
          activated_at: '2026-04-01T00:00:00Z',
          last_login_at: null,
          linked_children_count: 0,
          linked_children: [],
          created_at: '2026-04-01T00:00:00Z',
          updated_at: '2026-04-01T00:00:00Z',
        },
      ]
      let links: ParentLinkSummary[] = [
        {
          link_id: '77777777-7777-7777-7777-777777777771',
          school_id: SCHOOL_ID,
          student_id: STUDENT_1_ID,
          parent_id: PARENT_1_ID,
          parent_full_name: 'Sneha Sharma',
          parent_email: 'sneha@family.test',
          parent_phone: '+919822000001',
          relationship_type: 'MOTHER',
          status: 'ACTIVE',
          verified_by_id: SCHOOL_ADMIN.id,
          created_at: '2026-04-01T00:00:00Z',
          updated_at: '2026-04-01T00:00:00Z',
        },
      ]
      let consentRecords: ConsentRecordResponse[] = [
        {
          id: '99999999-9999-9999-9999-999999999991',
          school_id: SCHOOL_ID,
          parent_id: PARENT_1_ID,
          student_id: STUDENT_1_ID,
          consent_type: 'DATA_PROCESSING',
          consent_version: 'v1.0',
          status: 'REVOKED',
          captured_via: 'MOBILE_APP',
          recorded_by_id: PARENT_1_ID,
          notes: 'Withdrawn personally on parent app',
          created_at: '2026-04-03T10:00:00Z',
        },
      ]
      let consentPostCalls = 0
      let revokeLinkCalls = 0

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
        if (url.includes('/api/v1/school/students?') && method === 'GET') {
          return jsonResponse({ items: students, total: 1, limit: 20, offset: 0 })
        }
        if (url.includes('/api/v1/school/teachers?')) {
          return jsonResponse({ items: [], total: 0, limit: 1, offset: 0 })
        }
        if (url.includes('/api/v1/school/invites?')) {
          return jsonResponse({ items: [], total: 0, limit: 1, offset: 0 })
        }
        if (url.includes('/api/v1/school/parents?')) {
          const u = new URL(url, 'http://localhost')
          const q = (u.searchParams.get('q') ?? '').toLowerCase()
          const filtered = q
            ? parentsCatalog.filter((p) => p.full_name.toLowerCase().includes(q))
            : parentsCatalog
          return jsonResponse({ items: filtered, total: filtered.length, limit: 20, offset: 0 })
        }
        if (url.endsWith(`/api/v1/school/students/${STUDENT_1_ID}/parents`) && method === 'GET') {
          return jsonResponse({ student_id: STUDENT_1_ID, links })
        }
        if (url.endsWith(`/api/v1/school/students/${STUDENT_1_ID}/parents`) && method === 'POST') {
          const payload = JSON.parse(String(init?.body)) as {
            parent_id: string
            relationship_type: 'MOTHER' | 'FATHER' | 'GUARDIAN' | 'OTHER'
          }
          expect(payload.parent_id).toBe(PARENT_2_ID)
          const created: ParentLinkSummary = {
            link_id: '77777777-7777-7777-7777-777777777772',
            school_id: SCHOOL_ID,
            student_id: STUDENT_1_ID,
            parent_id: PARENT_2_ID,
            parent_full_name: 'Manoj Sharma',
            parent_email: 'manoj@family.test',
            parent_phone: '+919822000002',
            relationship_type: payload.relationship_type,
            status: 'ACTIVE',
            verified_by_id: SCHOOL_ADMIN.id,
            created_at: '2026-04-04T09:00:00Z',
            updated_at: '2026-04-04T09:00:00Z',
          }
          links = [...links, created]
          return jsonResponse(created, 201)
        }
        if (
          url.endsWith(`/api/v1/school/students/${STUDENT_1_ID}/parents/${PARENT_2_ID}/revoke`) &&
          method === 'POST'
        ) {
          revokeLinkCalls += 1
          links = links.map((l) =>
            l.parent_id === PARENT_2_ID ? { ...l, status: 'REVOKED' as const } : l,
          )
          return jsonResponse(links[1])
        }
        if (
          url.endsWith(`/api/v1/school/students/${STUDENT_1_ID}/consents`) &&
          method === 'GET'
        ) {
          const payload: ConsentHistoryResponse = {
            student_id: STUDENT_1_ID,
            summary: {
              data_processing_granted: false,
              attendance_card_granted: consentRecords.some(
                (r) => r.consent_type === 'ATTENDANCE_CARD' && r.status === 'GRANTED',
              ),
              communications_granted: false,
              has_active_parent_link: links.some((l) => l.status === 'ACTIVE'),
              any_parent_revoked_data_processing: true,
              any_parent_revoked_attendance_card: false,
            },
            records: consentRecords,
          }
          return jsonResponse(payload)
        }
        if (
          url.endsWith(`/api/v1/school/students/${STUDENT_1_ID}/consents`) &&
          method === 'POST'
        ) {
          consentPostCalls += 1
          const payload = JSON.parse(String(init?.body)) as {
            parent_id: string
            consent_type: 'DATA_PROCESSING' | 'ATTENDANCE_CARD' | 'COMMUNICATIONS'
            status: 'GRANTED' | 'REVOKED'
            consent_version: string
            notes: string
          }
          if (
            payload.parent_id === PARENT_1_ID &&
            payload.consent_type === 'DATA_PROCESSING' &&
            payload.status === 'GRANTED'
          ) {
            return jsonResponse(
              {
                success: false,
                error: {
                  code: 'PARENT_REVOCATION_OVERRIDE_FORBIDDEN',
                  message: 'Cannot override personal parent revocation.',
                },
                request_id: 'req-override-blocked',
              },
              403,
            )
          }
          const nextRecord: ConsentRecordResponse = {
            id: `99999999-9999-9999-9999-${String(consentRecords.length + 1).padStart(12, '0')}`,
            school_id: SCHOOL_ID,
            parent_id: payload.parent_id,
            student_id: STUDENT_1_ID,
            consent_type: payload.consent_type,
            consent_version: payload.consent_version,
            status: payload.status,
            captured_via: 'ADMIN_OFFLINE_FORM',
            recorded_by_id: SCHOOL_ADMIN.id,
            notes: payload.notes,
            created_at: '2026-04-04T10:00:00Z',
          }
          consentRecords = [nextRecord, ...consentRecords]
          return jsonResponse(
            {
              record: nextRecord,
              summary: {
                data_processing_granted: false,
                attendance_card_granted: true,
                communications_granted: false,
                has_active_parent_link: true,
                any_parent_revoked_data_processing: true,
                any_parent_revoked_attendance_card: false,
              },
            },
            201,
          )
        }
        throw new Error(`Unexpected fetch URL: ${method} ${url}`)
      })

      renderRoute('/people')
      expect(await screen.findByText('Withdrawn')).toBeInTheDocument()
      await user.click(await screen.findByRole('button', { name: 'Parents & Consent' }))
      const modal = await screen.findByRole('dialog', { name: 'Parents & Consent: Aarav Sharma' })

      // 1. Personal mobile revocation blocks "Grant consent" for DATA_PROCESSING cleanly in UI.
      expect(within(modal).getByText('Consent withdrawn by a linked parent')).toBeInTheDocument()
      expect(within(modal).getByText('Cannot override parent decision')).toBeInTheDocument()
      const grantRadio = within(modal).getByLabelText('Grant consent')
      expect(grantRadio).toBeDisabled()
      expect(
        within(modal).getByRole('button', { name: 'Save Paper Consent Record' }),
      ).toBeDisabled()
      expect(consentPostCalls).toBe(0)

      // 1b. Recording an ADMIN_OFFLINE_FORM REVOKED entry must leave "Grant consent" disabled
      // when that same parent personally revoked earlier for DATA_PROCESSING.
      await user.click(within(modal).getByLabelText('Withdraw consent'))
      const paperNoteInput = within(modal).getByLabelText(/Paper Form Reference/i)
      await user.type(paperNoteInput, 'Signed paper withdrawal #399')
      await user.click(within(modal).getByRole('button', { name: 'Save Paper Consent Record' }))
      expect(
        await within(modal).findByText(
          'Recorded offline data processing decision for Sneha Sharma.',
        ),
      ).toBeInTheDocument()
      expect(consentPostCalls).toBe(1)
      expect(within(modal).getByText('Cannot override parent decision')).toBeInTheDocument()
      expect(within(modal).getByLabelText('Grant consent')).toBeDisabled()

      // Switch to Attendance card, select Grant consent, then switch back to Data processing:
      // "Grant consent" and Save button must still stay locked/disabled.
      await user.selectOptions(within(modal).getByLabelText(/Consent Category/i), 'ATTENDANCE_CARD')
      expect(within(modal).getByLabelText('Grant consent')).toBeEnabled()
      await user.click(within(modal).getByLabelText('Grant consent'))
      await user.selectOptions(within(modal).getByLabelText(/Consent Category/i), 'DATA_PROCESSING')
      expect(within(modal).getByLabelText('Grant consent')).toBeDisabled()
      expect(
        within(modal).getByRole('button', { name: 'Save Paper Consent Record' }),
      ).toBeDisabled()

      // 2. Switching to Attendance card allows recording signed paper form for that category.
      await user.selectOptions(within(modal).getByLabelText(/Consent Category/i), 'ATTENDANCE_CARD')
      expect(within(modal).getByLabelText('Grant consent')).toBeEnabled()
      await user.type(
        within(modal).getByLabelText(/Paper Form Reference/i),
        'Signed paper form #402 verified',
      )
      await user.click(within(modal).getByRole('button', { name: 'Save Paper Consent Record' }))
      expect(
        await within(modal).findByText(
          'Recorded offline attendance card decision for Sneha Sharma.',
        ),
      ).toBeInTheDocument()
      expect(consentPostCalls).toBe(2)

      // 3. Link second parent via searchable picker (no raw Parent UUID input) & confirm revoke.
      expect(within(modal).queryByLabelText(/Parent ID/i)).not.toBeInTheDocument()
      await user.type(
        within(modal).getByPlaceholderText(/Search active parents/i),
        'Manoj',
      )
      await user.click(within(modal).getByRole('button', { name: 'Search' }))
      const manojOption = await within(modal).findByRole('option', { name: /Manoj Sharma/i })
      await user.click(manojOption)
      await user.selectOptions(within(modal).getByLabelText(/Relationship/i), 'FATHER')
      await user.click(within(modal).getByRole('button', { name: 'Link Parent' }))
      expect(await within(modal).findByText('Manoj Sharma linked to Aarav Sharma.')).toBeInTheDocument()

      const manojHeading = await within(modal).findByText(/Manoj Sharma · Father/i)
      const manojRow = manojHeading.closest('.vs-link-row')
      if (!manojRow) {
        throw new Error('Expected Manoj link row')
      }
      await user.click(within(manojRow as HTMLElement).getByRole('button', { name: 'Revoke Link' }))
      expect(revokeLinkCalls).toBe(0)
      await user.click(within(modal).getByRole('button', { name: 'Confirm Revoke Link' }))
      expect(
        await within(modal).findByText('Revoked parent link for Manoj Sharma.'),
      ).toBeInTheDocument()
      expect(revokeLinkCalls).toBe(1)

      await waitFor(() => {
        assertNoInternalOrUnbuiltText()
      })
    },
    15_000,
  )

  it('filters and paginates School Audit History with plain-English summaries and date validation', async () => {
    const user = userEvent.setup({ delay: null })

    const logs: SchoolAuditLogItem[] = [
      {
        id: 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1',
        school_id: SCHOOL_ID,
        actor_user_id: SCHOOL_ADMIN.id,
        actor_role: 'SCHOOL_ADMIN',
        action: 'PARENT_CONSENT_RECORDED',
        entity_type: 'parent_consent',
        entity_id: STUDENT_1_ID,
        student_name: 'Aarav Sharma',
        parent_name: 'Rajesh Sharma',
        request_id: 'req-audit-1',
        ip_address: '127.0.0.1',
        before_state: null,
        after_state: {
          consent_type: 'DATA_PROCESSING',
          consent_version: 'v1.0',
          status: 'GRANTED',
          captured_via: 'ADMIN_OFFLINE_FORM',
          student_id: STUDENT_1_ID,
        },
        created_at: '2026-04-12T09:30:00Z',
      },
      {
        id: 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2',
        school_id: SCHOOL_ID,
        actor_user_id: SCHOOL_ADMIN.id,
        actor_role: 'SCHOOL_ADMIN',
        action: 'STUDENT_PROVISIONED',
        entity_type: 'user',
        entity_id: STUDENT_2_ID,
        student_name: 'Diya Patel',
        parent_name: null,
        request_id: 'req-audit-2',
        ip_address: '127.0.0.1',
        before_state: null,
        after_state: {
          admission_number: 'ADM-102',
          activated: false,
        },
        created_at: '2026-04-11T09:30:00Z',
      },
    ]

    const capturedQueries: string[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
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
      if (url.includes('/api/v1/school/audit-logs?')) {
        capturedQueries.push(url)
        const u = new URL(url, 'http://localhost')
        const actionFilter = u.searchParams.get('action')
        const filtered = actionFilter ? logs.filter((l) => l.action === actionFilter) : logs
        return jsonResponse({
          items: filtered,
          total: filtered.length,
          limit: 20,
          offset: 0,
        })
      }
      throw new Error(`Unexpected fetch URL: ${url}`)
    })

    renderRoute('/audit-logs')
    expect(await screen.findByText('Consent: Data processing')).toBeInTheDocument()
    expect(screen.getByText('Aarav Sharma')).toBeInTheDocument()
    expect(screen.getByText('Rajesh Sharma')).toBeInTheDocument()
    expect(screen.getByText('Diya Patel')).toBeInTheDocument()
    expect(screen.getAllByText('Consent decision recorded').length).toBeGreaterThanOrEqual(2)
    expect(screen.getByText('Submitted via: Signed paper form')).toBeInTheDocument()
    expect(screen.getByText('Admission no.: ADM-102')).toBeInTheDocument()
    expect(document.body.textContent ?? '').not.toContain(STUDENT_1_ID)
    assertNoInternalOrUnbuiltText()

    // Invalid date range shows inline validation without firing a request.
    const callsBeforeValidation = capturedQueries.length
    await user.type(screen.getByLabelText(/From Date/i), '2026-05-10')
    await user.type(screen.getByLabelText(/To Date/i), '2026-05-01')
    expect(screen.getByText('Chosen date: 10 May 2026')).toBeInTheDocument()
    expect(screen.getByText('Chosen date: 1 May 2026')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Apply Filters' }))
    expect(
      await screen.findByText('End date must be on or after start date.'),
    ).toBeInTheDocument()
    expect(capturedQueries.length).toBe(callsBeforeValidation)

    // Clear filters, choose specific event, and apply cleanly.
    await user.click(screen.getByRole('button', { name: 'Clear' }))
    await user.selectOptions(screen.getByLabelText('Event'), 'STUDENT_PROVISIONED')
    await user.click(screen.getByRole('button', { name: 'Apply Filters' }))

    expect(await screen.findByText('Showing 1–1 of 1')).toBeInTheDocument()
    expect(capturedQueries.some((q) => q.includes('action=STUDENT_PROVISIONED'))).toBe(true)
    assertNoInternalOrUnbuiltText()
  })

  it('opens Platinum Student Identity Pass from directory without exposing codes to storage', async () => {
    const user = userEvent.setup({ delay: null })
    const setStorageSpy = vi.spyOn(Storage.prototype, 'setItem')

    const studentRow: StudentDirectoryItem = {
      id: STUDENT_1_ID,
      school_id: SCHOOL_ID,
      full_name: 'Aarav Sharma',
      admission_number: 'ADM-2026-001',
      student_card_code: 'CRD-884122',
      grade_level: 8,
      email: null,
      phone: null,
      is_active: true,
      activated: true,
      activated_at: '2026-04-02T00:00:00Z',
      active_parent_count: 1,
      data_processing_granted: true,
      data_processing_revoked: false,
      attendance_card_granted: true,
      attendance_card_revoked: false,
      current_enrolment: {
        enrolment_id: 'enr-1',
        academic_year_id: 'yr-1',
        academic_year_name: '2026-27',
        section_id: 'sec-1',
        section_name: 'A',
        class_id: 'cls-1',
        class_name: 'Class 8',
        grade_level: 8,
        roll_number: 4,
        start_date: '2026-04-01',
      },
      created_at: '2026-04-01T00:00:00Z',
      updated_at: '2026-04-02T00:00:00Z',
    }

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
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
      if (url.includes('/api/v1/school/students')) {
        return jsonResponse({ items: [studentRow], total: 1, limit: 20, offset: 0 })
      }
      if (url.includes('/api/v1/school/parents')) {
        return jsonResponse({ items: [], total: 0, limit: 1, offset: 0 })
      }
      if (url.includes('/api/v1/school/teachers')) {
        return jsonResponse({ items: [], total: 0, limit: 1, offset: 0 })
      }
      if (url.includes('/api/v1/school/invites')) {
        return jsonResponse({ items: [], total: 0, limit: 1, offset: 0 })
      }
      throw new Error(`Unexpected fetch URL: ${url}`)
    })

    renderRoute('/people')
    expect(await screen.findByText('Aarav Sharma')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /^Pass$/ }))
    const dialog = await screen.findByRole('dialog', { name: 'Student Identity Pass: Aarav Sharma' })
    expect(within(dialog).getByText('PLATINUM STUDENT IDENTITY')).toBeInTheDocument()
    expect(within(dialog).getByText('ADM-2026-001')).toBeInTheDocument()
    expect(within(dialog).getByText('CRD-884122')).toBeInTheDocument()
    expect(within(dialog).getByText('Pass Activated')).toBeInTheDocument()
    expect(within(dialog).getByText('Card Scan Ready')).toBeInTheDocument()

    await user.click(within(dialog).getByRole('button', { name: 'Inspect Pass' }))
    expect(within(dialog).getByRole('button', { name: 'Reset Tilt' })).toHaveAttribute(
      'aria-pressed',
      'true',
    )

    expect(setStorageSpy).not.toHaveBeenCalled()
    assertNoInternalOrUnbuiltText()
  })
})
