// Unit and integration tests for Platform Overview, Schools directory/review, and Audit History.

import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from '../App'
import { AuthProvider } from '../auth/AuthContext'
import { resetAuthBootstrapForTests } from '../auth/useAuth'
import type { AuthUser } from '../types/auth'
import type { PlatformAuditLogItem, PlatformSchoolSummary } from '../types/platform'

const PLATFORM_OPERATOR: AuthUser = {
  id: '99999999-9999-9999-9999-999999999999',
  school_id: null,
  role: 'SUPER_ADMIN',
  full_name: 'Vikram Rao',
  email: 'ops@schoolsync.org',
  phone: null,
  username: null,
  must_change_password: false,
  email_verified_at: '2026-12-20T09:00:00Z',
  activated_at: '2026-12-20T09:00:00Z',
  last_login_at: '2026-12-26T06:00:00Z',
}

function makeSchool(overrides: Partial<PlatformSchoolSummary> = {}): PlatformSchoolSummary {
  return {
    id: 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
    name: 'Narmada Valley Public School',
    code: 'NVPS-BPL',
    board: 'CBSE',
    city: 'Bhopal',
    state: 'Madhya Pradesh',
    status: 'PENDING_APPROVAL',
    admin_email_verified: true,
    verification_expires_at: '2026-12-27T12:00:00Z',
    verification_expired: false,
    approved_at: null,
    rejection_reason: null,
    identity_verified_note: null,
    created_at: '2026-12-26T08:00:00Z',
    counts: { admins: 1, teachers: 0, parents: 0, students: 0 },
    ...overrides,
  }
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function assertNoInternalStrings() {
  const text = document.body.textContent ?? ''
  for (const forbidden of [
    'PR 4C',
    'SUPER_ADMIN',
    'SCHOOL_ADMIN',
    'PENDING_APPROVAL',
    '/api/v1/',
    'Verify Session',
    'SCHOOL_APPROVED',
    'SCHOOL_REACTIVATED',
    'parent_consent',
  ]) {
    expect(text).not.toContain(forbidden)
  }
}

function renderPlatformRoute(initialEntry: string) {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>,
  )
}

describe('Platform Admin Screens', () => {
  beforeEach(() => {
    resetAuthBootstrapForTests()
    document.cookie = 'schoolsync_csrf=csrf-platform-test; path=/'
  })

  afterEach(() => {
    vi.restoreAllMocks()
    resetAuthBootstrapForTests()
  })

  it('loads real school counts, pending queue, and handles unverified offline approval note', async () => {
    const user = userEvent.setup()
    const pendingSchool = makeSchool({
      id: '10101010-1010-1010-1010-101010101010',
      name: 'Sunrise Heritage School',
      code: 'SUN-JPR',
      admin_email_verified: false,
      status: 'PENDING_APPROVAL',
    })
    let approvedCount = 4

    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (url.endsWith('/api/v1/auth/refresh')) {
        return jsonResponse({
          access_token: 'plat-jwt',
          token_type: 'bearer',
          expires_in: 900,
          user: PLATFORM_OPERATOR,
          school: null,
        })
      }
      if (url.endsWith('/api/v1/auth/me')) {
        return jsonResponse({ user: PLATFORM_OPERATOR, school: null, student_profile: null })
      }
      if (url.includes('/api/v1/platform/schools?status=PENDING_APPROVAL')) {
        expect(url).toContain('sort=oldest')
        expect(url).toContain('limit=5')
        const list = approvedCount === 4 ? [pendingSchool] : []
        return jsonResponse({ items: list, total: list.length, limit: 5, offset: 0 })
      }
      if (url.includes('/api/v1/platform/schools?status=APPROVED')) {
        return jsonResponse({ items: [], total: approvedCount, limit: 1, offset: 0 })
      }
      if (url.includes('/api/v1/platform/schools?status=SUSPENDED')) {
        return jsonResponse({ items: [], total: 2, limit: 1, offset: 0 })
      }
      if (url.endsWith(`/api/v1/platform/schools/${pendingSchool.id}/approve`)) {
        const payload = JSON.parse(String(init?.body)) as { identity_verified_note: string | null }
        expect(payload.identity_verified_note).toBe('Verified school trust deed over phone.')
        approvedCount = 5
        return jsonResponse(
          makeSchool({
            ...pendingSchool,
            status: 'APPROVED',
            identity_verified_note: payload.identity_verified_note,
          }),
        )
      }
      throw new Error(`Unexpected fetch URL: ${url}`)
    })

    renderPlatformRoute('/platform')

    expect(await screen.findByText('Sunrise Heritage School')).toBeInTheDocument()
    expect(screen.getByText('Verification note needed')).toBeInTheDocument()
    const summaryGrid = screen.getByLabelText('School registration summary')
    expect(summaryGrid).toHaveTextContent('Pending Approval')
    expect(summaryGrid).toHaveTextContent('1')
    expect(summaryGrid).toHaveTextContent('Approved Schools')
    expect(summaryGrid).toHaveTextContent('4')
    expect(summaryGrid).toHaveTextContent('Suspended Schools')
    expect(summaryGrid).toHaveTextContent('2')

    assertNoInternalStrings()

    const reviewBtn = screen.getByRole('button', { name: 'Review' })
    const rejectBtn = screen.getByRole('button', { name: 'Reject' })
    expect(reviewBtn).toHaveClass('vs-btn--outlinePrimary')
    expect(rejectBtn).toHaveClass('vs-btn--outlineDanger')
    expect(rejectBtn).not.toHaveClass('vs-btn--danger')

    // Open Review modal for unverified school and require offline verification note.
    await user.click(reviewBtn)
    const dialog = screen.getByRole('dialog', { name: 'Review Sunrise Heritage School' })
    expect(within(dialog).getByText('Verification note required')).toBeInTheDocument()
    expect(
      within(dialog).getByText(
        /The school administrator has not verified their email yet\. Enter a note explaining how you verified their identity/i,
      ),
    ).toBeInTheDocument()

    await user.click(within(dialog).getByRole('button', { name: 'Approve School' }))
    expect(
      within(dialog).getByText('Enter an offline verification note of at least 3 characters.'),
    ).toBeInTheDocument()

    await user.type(
      within(dialog).getByLabelText(/Offline Verification Note/i),
      'Verified school trust deed over phone.',
    )
    await user.click(within(dialog).getByRole('button', { name: 'Approve School' }))

    expect(
      await screen.findByText('Sunrise Heritage School has been approved.'),
    ).toBeInTheDocument()
    expect(await screen.findByText('No schools waiting for approval')).toBeInTheDocument()
    expect(screen.getByLabelText('School registration summary')).toHaveTextContent('5')
    expect(fetchMock).toHaveBeenCalled()
  })

  it('recovers from Platform Overview API errors with retry button', async () => {
    const user = userEvent.setup()
    let failFirst = true

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/api/v1/auth/refresh')) {
        return jsonResponse({
          access_token: 'plat-jwt',
          token_type: 'bearer',
          expires_in: 900,
          user: PLATFORM_OPERATOR,
          school: null,
        })
      }
      if (url.endsWith('/api/v1/auth/me')) {
        return jsonResponse({ user: PLATFORM_OPERATOR, school: null, student_profile: null })
      }
      if (url.includes('/api/v1/platform/schools')) {
        if (failFirst) {
          return jsonResponse(
            {
              success: false,
              error: { code: 'SERVICE_UNAVAILABLE', message: 'Database temporarily busy.' },
              request_id: 'req-retry-1',
            },
            503,
          )
        }
        return jsonResponse({ items: [], total: 0, limit: 20, offset: 0 })
      }
      throw new Error(`Unexpected fetch URL: ${url}`)
    })

    renderPlatformRoute('/platform')
    expect(await screen.findByText('Could not load overview')).toBeInTheDocument()
    expect(screen.getByText('Database temporarily busy.')).toBeInTheDocument()

    failFirst = false
    await user.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByText('No schools waiting for approval')).toBeInTheDocument()
  })

  it('filters Schools directory, suspends an approved school, and views details', async () => {
    const user = userEvent.setup()
    const approvedSchool = makeSchool({
      id: '20202020-2020-2020-2020-202020202020',
      name: 'Kaveri Public Academy',
      code: 'KPA-MYS',
      status: 'APPROVED',
      approved_at: '2026-12-22T10:00:00Z',
      counts: { admins: 1, teachers: 12, parents: 18, students: 20 },
    })
    let currentList = [approvedSchool]

    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (url.endsWith('/api/v1/auth/refresh')) {
        return jsonResponse({
          access_token: 'plat-jwt',
          token_type: 'bearer',
          expires_in: 900,
          user: PLATFORM_OPERATOR,
          school: null,
        })
      }
      if (url.endsWith('/api/v1/auth/me')) {
        return jsonResponse({ user: PLATFORM_OPERATOR, school: null, student_profile: null })
      }
      if (url.endsWith(`/api/v1/platform/schools/${approvedSchool.id}/suspend`)) {
        const body = JSON.parse(String(init?.body)) as { reason: string }
        expect(body.reason).toBe('Compliance audit requested')
        const updated = makeSchool({
          ...approvedSchool,
          status: 'SUSPENDED',
          rejection_reason: body.reason,
        })
        currentList = [updated]
        return jsonResponse(updated)
      }
      if (url.endsWith(`/api/v1/platform/schools/${approvedSchool.id}/reactivate`)) {
        const body = JSON.parse(String(init?.body)) as { reason: string }
        expect(body.reason).toBe('Compliance audit resolved')
        const updated = makeSchool({
          ...approvedSchool,
          status: 'APPROVED',
          rejection_reason: null,
        })
        currentList = [updated]
        return jsonResponse(updated)
      }
      if (url.includes('/api/v1/platform/schools')) {
        if (url.includes('status=REJECTED')) {
          return jsonResponse({ items: [], total: 0, limit: 20, offset: 0 })
        }
        return jsonResponse({
          items: currentList,
          total: currentList.length,
          limit: 20,
          offset: 0,
        })
      }
      throw new Error(`Unexpected fetch URL: ${url}`)
    })

    renderPlatformRoute('/platform/schools')
    expect(await screen.findByText('Kaveri Public Academy')).toBeInTheDocument()
    expect(screen.getByText('1 admin · 12 teachers · 18 parents · 20 students')).toBeInTheDocument()
    assertNoInternalStrings()

    // Check server-side search sends q parameter and supports clearing cleanly.
    const searchInput = screen.getByLabelText('Search schools by name or code')
    await user.type(searchInput, 'KPA')
    await user.click(screen.getByRole('button', { name: 'Search' }))
    await waitFor(() => {
      expect(
        fetchMock.mock.calls.some(([reqUrl]) => String(reqUrl).includes('q=KPA')),
      ).toBe(true)
    })
    await user.click(screen.getByRole('button', { name: 'Clear' }))
    expect(searchInput).toHaveValue('')

    // Check Details modal renders plain-English status & link to audit history.
    await user.click(screen.getByRole('button', { name: 'Details' }))
    const detailsDialog = screen.getByRole('dialog', { name: 'Kaveri Public Academy' })
    expect(
      within(detailsDialog).getByRole('link', { name: 'View Audit History' }),
    ).toBeInTheDocument()
    await user.click(within(detailsDialog).getByRole('button', { name: 'Close' }))

    // Suspend flow keeps quiet outline action in row and solid danger confirm button inside dialog.
    const rowSuspendBtn = screen.getByRole('button', { name: 'Suspend' })
    expect(rowSuspendBtn).toHaveClass('vs-btn--outlineDanger')
    expect(rowSuspendBtn).not.toHaveClass('vs-btn--danger')
    await user.click(rowSuspendBtn)
    const suspendDialog = screen.getByRole('dialog', { name: 'Suspend Kaveri Public Academy' })
    const modalConfirmBtn = within(suspendDialog).getByRole('button', { name: 'Suspend School' })
    expect(modalConfirmBtn).toHaveClass('vs-btn--danger')
    await user.click(modalConfirmBtn)
    expect(
      within(suspendDialog).getByText('Please enter a reason of at least 3 characters.'),
    ).toBeInTheDocument()

    await user.type(
      within(suspendDialog).getByLabelText(/Suspension Reason/i),
      'Compliance audit requested',
    )
    await user.click(within(suspendDialog).getByRole('button', { name: 'Suspend School' }))

    expect(
      await screen.findByText('Kaveri Public Academy has been suspended.'),
    ).toBeInTheDocument()

    // Reactivate flow keeps quiet outline primary action in row and validates required reason.
    const rowReactivateBtn = await screen.findByRole('button', { name: 'Reactivate' })
    expect(rowReactivateBtn).toHaveClass('vs-btn--outlinePrimary')
    expect(rowReactivateBtn).not.toHaveClass('vs-btn--primary')
    expect(rowReactivateBtn).not.toHaveClass('vs-btn--danger')
    expect(screen.queryByRole('button', { name: 'Suspend' })).not.toBeInTheDocument()
    assertNoInternalStrings()

    await user.click(rowReactivateBtn)
    const reactivateDialog = screen.getByRole('dialog', {
      name: 'Reactivate Kaveri Public Academy',
    })
    expect(within(reactivateDialog).getByText(/must sign in fresh/i)).toBeInTheDocument()
    const reactivateConfirmBtn = within(reactivateDialog).getByRole('button', {
      name: 'Reactivate School',
    })
    await user.click(reactivateConfirmBtn)
    expect(
      within(reactivateDialog).getByText('Please enter a reason of at least 3 characters.'),
    ).toBeInTheDocument()

    await user.type(
      within(reactivateDialog).getByLabelText(/Reactivation Reason/i),
      'Compliance audit resolved',
    )
    await user.click(reactivateConfirmBtn)

    expect(
      await screen.findByText('Kaveri Public Academy has been reactivated.'),
    ).toBeInTheDocument()
    expect(await screen.findByRole('button', { name: 'Suspend' })).toBeInTheDocument()
    assertNoInternalStrings()

    // Empty filter state check.
    await user.click(screen.getByRole('button', { name: 'Rejected' }))
    expect(await screen.findByText('No matching schools')).toBeInTheDocument()
  })

  it('loads and filters Platform Audit History using plain-English labels', async () => {
    const user = userEvent.setup()
    const auditRow: PlatformAuditLogItem = {
      id: '30303030-3030-3030-3030-303030303030',
      school_id: '40404040-4040-4040-4040-404040404040',
      action: 'SCHOOL_APPROVED',
      entity_type: 'school',
      school_entity_id: '40404040-4040-4040-4040-404040404040',
      actor_role: 'SUPER_ADMIN',
      request_id: 'req-audit-1',
      metadata: {
        before: { status: 'PENDING_APPROVAL' },
        after: { status: 'APPROVED', school_code: 'NVPS-BPL' },
      },
      created_at: '2026-12-26T09:15:00Z',
    }

    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/api/v1/auth/refresh')) {
        return jsonResponse({
          access_token: 'plat-jwt',
          token_type: 'bearer',
          expires_in: 900,
          user: PLATFORM_OPERATOR,
          school: null,
        })
      }
      if (url.endsWith('/api/v1/auth/me')) {
        return jsonResponse({ user: PLATFORM_OPERATOR, school: null, student_profile: null })
      }
      if (url.includes('/api/v1/platform/audit-logs')) {
        if (url.includes('action=SCHOOL_REACTIVATED')) {
          return jsonResponse({
            items: [
              {
                ...auditRow,
                id: '31313131-3131-3131-3131-313131313131',
                action: 'SCHOOL_REACTIVATED',
                metadata: {
                  before: { status: 'SUSPENDED' },
                  after: { status: 'APPROVED', reason: 'Compliance resolved' },
                },
              },
            ],
            total: 1,
            limit: 20,
            offset: 0,
          })
        }
        if (url.includes('action=SCHOOL_SUSPENDED')) {
          return jsonResponse({ items: [], total: 0, limit: 20, offset: 0 })
        }
        return jsonResponse({ items: [auditRow], total: 1, limit: 20, offset: 0 })
      }
      throw new Error(`Unexpected fetch URL: ${url}`)
    })

    renderPlatformRoute('/platform/audit-logs')
    expect(await screen.findByText('Status: Pending review to Approved')).toBeInTheDocument()
    expect(screen.getByText('Code: NVPS-BPL')).toBeInTheDocument()
    expect(screen.getAllByText('School approved').length).toBeGreaterThanOrEqual(1)
    assertNoInternalStrings()

    await user.selectOptions(screen.getByLabelText('Event'), 'SCHOOL_SUSPENDED')
    await user.selectOptions(screen.getByLabelText('Category'), 'school')
    await user.click(screen.getByRole('button', { name: 'Apply Filters' }))

    expect(await screen.findByText('No activity recorded')).toBeInTheDocument()
    await waitFor(() => {
      expect(
        fetchMock.mock.calls.some(
          ([reqUrl]) =>
            String(reqUrl).includes('action=SCHOOL_SUSPENDED') &&
            String(reqUrl).includes('entity_type=school'),
        ),
      ).toBe(true)
    })

    await user.selectOptions(screen.getByLabelText('Event'), 'SCHOOL_REACTIVATED')
    await user.click(screen.getByRole('button', { name: 'Apply Filters' }))
    expect(await screen.findByText('Status: Suspended to Approved')).toBeInTheDocument()
    expect(screen.getByText('Reason: Compliance resolved')).toBeInTheDocument()
    assertNoInternalStrings()
  })

  it('shows link to all pending when more than 5 exist and retries School Admin directory errors', async () => {
    const user = userEvent.setup()
    const fiveOldest = Array.from({ length: 5 }, (_, idx) =>
      makeSchool({
        id: `50505050-5050-5050-5050-50505050500${idx}`,
        name: `Oldest School ${idx + 1}`,
        code: `OLD-00${idx + 1}`,
        created_at: `2026-12-20T0${idx}:00:00Z`,
      }),
    )

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/api/v1/auth/refresh')) {
        return jsonResponse({
          access_token: 'plat-jwt',
          token_type: 'bearer',
          expires_in: 900,
          user: PLATFORM_OPERATOR,
          school: null,
        })
      }
      if (url.endsWith('/api/v1/auth/me')) {
        return jsonResponse({ user: PLATFORM_OPERATOR, school: null, student_profile: null })
      }
      if (url.includes('/api/v1/platform/schools?status=PENDING_APPROVAL')) {
        return jsonResponse({ items: fiveOldest, total: 8, limit: 5, offset: 0 })
      }
      if (url.includes('/api/v1/platform/schools?status=APPROVED')) {
        return jsonResponse({ items: [], total: 3, limit: 1, offset: 0 })
      }
      if (url.includes('/api/v1/platform/schools?status=SUSPENDED')) {
        return jsonResponse({ items: [], total: 0, limit: 1, offset: 0 })
      }
      throw new Error(`Unexpected fetch URL: ${url}`)
    })

    renderPlatformRoute('/platform')
    expect(
      await screen.findByText(/Showing the 5 oldest of 8 pending schools\./),
    ).toBeInTheDocument()
    const allPendingLink = screen.getByRole('link', { name: 'View all pending schools' })
    expect(allPendingLink).toHaveAttribute('href', '/platform/schools?status=PENDING_APPROVAL')

    // Verify School Admin Home directory counts recover from transient failure cleanly.
    vi.restoreAllMocks()
    resetAuthBootstrapForTests()
    document.cookie = 'schoolsync_csrf=csrf-school-test; path=/'
    const schoolAdmin: AuthUser = {
      id: '60606060-6060-6060-6060-606060606060',
      school_id: '70707070-7070-7070-7070-707070707070',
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
    const approvedSchool = {
      id: '70707070-7070-7070-7070-707070707070',
      name: 'Saraswati Vidya Mandir',
      code: 'SVM-PUNE',
      status: 'APPROVED',
    }
    let failDirectory = true

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/api/v1/auth/refresh')) {
        return jsonResponse({
          access_token: 'school-jwt',
          token_type: 'bearer',
          expires_in: 900,
          user: schoolAdmin,
          school: approvedSchool,
        })
      }
      if (url.endsWith('/api/v1/auth/me')) {
        return jsonResponse({ user: schoolAdmin, school: approvedSchool, student_profile: null })
      }
      if (failDirectory && url.includes('/api/v1/school/')) {
        return jsonResponse(
          {
            success: false,
            error: { code: 'SERVICE_UNAVAILABLE', message: 'Directory unavailable.' },
            request_id: 'req-dir-1',
          },
          503,
        )
      }
      if (url.includes('/api/v1/school/teachers')) {
        return jsonResponse({ items: [], total: 1, limit: 1, offset: 0 })
      }
      if (url.includes('/api/v1/school/students')) {
        return jsonResponse({ items: [], total: 0, limit: 1, offset: 0 })
      }
      if (url.includes('/api/v1/school/parents')) {
        return jsonResponse({ items: [], total: 2, limit: 1, offset: 0 })
      }
      if (url.includes('/api/v1/school/attendance/reports/daily')) {
        return jsonResponse({
          school_id: approvedSchool.id,
          attendance_date: '2026-12-29',
          totals: {
            total_students: 0,
            marked_count: 0,
            not_marked_count: 0,
            present_count: 0,
            absent_count: 0,
            late_count: 0,
            half_day_count: 0,
            excused_count: 0,
            consent_pending_count: 0,
          },
          items: [],
          total: 0,
          limit: 50,
          offset: 0,
        })
      }
      throw new Error(`Unexpected fetch URL: ${url}`)
    })

    renderPlatformRoute('/')
    expect(await screen.findByText('Could not load directory counts')).toBeInTheDocument()
    failDirectory = false
    await user.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByText('1 teacher in directory')).toBeInTheDocument()
    expect(screen.getByText('0 students in directory')).toBeInTheDocument()
    expect(screen.getByText('2 parents in directory')).toBeInTheDocument()
  })
})
