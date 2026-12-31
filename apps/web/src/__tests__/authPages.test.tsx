// Component and routing tests for Login, Verify Email, Password Reset, Session Restore, and Role Guards.

import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from '../App'
import { AuthProvider } from '../auth/AuthContext'
import { resetAuthBootstrapForTests } from '../auth/useAuth'
import { RequireRole } from '../auth/RouteGuards'
import type { AuthSchool, AuthUser, TokenSessionResponse } from '../types/auth'

function buildUser(overrides: Partial<AuthUser> = {}): AuthUser {
  return {
    id: '11111111-1111-1111-1111-111111111111',
    school_id: '22222222-2222-2222-2222-222222222222',
    role: 'SCHOOL_ADMIN',
    full_name: 'Meera Kulkarni',
    email: 'meera@svm.edu',
    phone: null,
    username: null,
    must_change_password: false,
    email_verified_at: '2026-12-20T09:00:00Z',
    activated_at: '2026-12-20T09:00:00Z',
    last_login_at: '2026-12-26T06:00:00Z',
    ...overrides,
  }
}

const SAMPLE_SCHOOL: AuthSchool = {
  id: '22222222-2222-2222-2222-222222222222',
  name: 'Saraswati Vidya Mandir',
  code: 'SVM-PUNE',
  status: 'APPROVED',
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function LocationEcho() {
  const loc = useLocation()
  return (
    <output data-testid="router-location">
      {loc.pathname}
      {loc.search}
    </output>
  )
}

function renderRoutes(initialEntry: string) {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <LocationEcho />
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>,
  )
}

describe('Authentication Flows and Route Guards', () => {
  beforeEach(() => {
    resetAuthBootstrapForTests()
    document.cookie = 'schoolsync_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/'
    localStorage.clear()
    sessionStorage.clear()
  })

  afterEach(() => {
    vi.restoreAllMocks()
    resetAuthBootstrapForTests()
  })

  it('redirects unauthenticated / and /platform cleanly without spurious refresh calls', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch')

    const firstRender = renderRoutes('/')
    expect(await screen.findByText('Choose admin portal to sign in')).toBeInTheDocument()
    expect(
      screen.getByText(/Teachers, parents, and students sign in through the VidyaSetu mobile app/i),
    ).toBeInTheDocument()
    expect(screen.queryByText(/Keep me signed in/i)).not.toBeInTheDocument()
    expect(document.body.textContent ?? '').not.toContain('in-memory')
    expect(document.body.textContent ?? '').not.toContain('CSRF')
    expect(fetchSpy).not.toHaveBeenCalled()

    firstRender.unmount()
    resetAuthBootstrapForTests()
    renderRoutes('/platform')
    expect(
      await screen.findByRole('heading', { name: 'Platform Admin Sign In' }, { timeout: 5000 }),
    ).toBeInTheDocument()
    expect(fetchSpy).not.toHaveBeenCalled()
  })

  it('restores active session cleanly on mount via CSRF cookie refresh and /auth/me', async () => {
    document.cookie = 'schoolsync_csrf=csrf-restored; path=/'
    const adminUser = buildUser()
    const session: TokenSessionResponse = {
      access_token: 'restored-jwt',
      token_type: 'bearer',
      expires_in: 900,
      user: adminUser,
      school: SAMPLE_SCHOOL,
    }

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (url.endsWith('/api/v1/auth/refresh')) {
        const headers = new Headers(init?.headers)
        expect(headers.get('X-CSRF-Token')).toBe('csrf-restored')
        return jsonResponse(session)
      }
      if (url.endsWith('/api/v1/auth/me')) {
        const headers = new Headers(init?.headers)
        expect(headers.get('Authorization')).toBe('Bearer restored-jwt')
        return jsonResponse({ user: adminUser, school: SAMPLE_SCHOOL, student_profile: null })
      }
      if (url.includes('/api/v1/school/teachers')) {
        return jsonResponse({ items: [], total: 4, limit: 1, offset: 0 })
      }
      if (url.includes('/api/v1/school/students')) {
        return jsonResponse({ items: [], total: 42, limit: 1, offset: 0 })
      }
      if (url.includes('/api/v1/school/parents')) {
        return jsonResponse({ items: [], total: 1, limit: 1, offset: 0 })
      }
      throw new Error(`Unexpected URL: ${url}`)
    })

    renderRoutes('/')
    expect(await screen.findByText('Your Account')).toBeInTheDocument()
    expect(await screen.findByText('4 teachers in directory')).toBeInTheDocument()
    expect(screen.getByText('42 students in directory')).toBeInTheDocument()
    expect(screen.getByText('1 parent in directory')).toBeInTheDocument()
    expect(screen.getAllByText('Meera Kulkarni').length).toBeGreaterThanOrEqual(1)
    expect(screen.getByText('SVM-PUNE')).toBeInTheDocument()
    expect(screen.getAllByText('Approved').length).toBeGreaterThanOrEqual(1)
    expect(localStorage.length).toBe(0)
    expect(sessionStorage.length).toBe(0)
  })

  it('authenticates School Admin without storing tokens in browser storage', async () => {
    const user = userEvent.setup()
    const adminUser = buildUser()

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (url.endsWith('/api/v1/auth/login')) {
        const body = JSON.parse(String(init?.body)) as Record<string, string>
        expect(body.school_code).toBe('SVM-PUNE')
        expect(body.role).toBe('SCHOOL_ADMIN')
        expect(body.identifier_type).toBe('email')
        expect(body.identifier).toBe('meera@svm.edu')
        return jsonResponse({
          access_token: 'login-jwt',
          token_type: 'bearer',
          expires_in: 900,
          user: adminUser,
          school: SAMPLE_SCHOOL,
        })
      }
      if (url.includes('/api/v1/school/teachers')) {
        return jsonResponse({ items: [], total: 3, limit: 1, offset: 0 })
      }
      if (url.includes('/api/v1/school/students')) {
        return jsonResponse({ items: [], total: 12, limit: 1, offset: 0 })
      }
      if (url.includes('/api/v1/school/parents')) {
        return jsonResponse({ items: [], total: 0, limit: 1, offset: 0 })
      }
      throw new Error(`Unexpected URL: ${url}`)
    })

    renderRoutes('/login')
    await screen.findByRole('heading', { name: 'School Admin Sign In' })

    await user.type(screen.getByLabelText(/School Code/i), 'svm-pune')
    await user.type(screen.getByLabelText(/Admin Email/i), 'meera@svm.edu')
    await user.type(screen.getByLabelText(/^Password/i), 'StrongPass!123')
    await user.click(screen.getByRole('button', { name: /Sign In to Portal/i }))

    expect(await screen.findByText('Your Account')).toBeInTheDocument()
    expect(await screen.findByText('3 teachers in directory')).toBeInTheDocument()
    expect(localStorage.length).toBe(0)
  })

  it('switches to Platform Admin portal and loads platform overview cleanly', async () => {
    const user = userEvent.setup()
    const superUser = buildUser({
      school_id: null,
      role: 'SUPER_ADMIN',
      full_name: 'Vikram Rao',
      email: 'ops@schoolsync.org',
    })

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/api/v1/platform/auth/login')) {
        return jsonResponse({
          access_token: 'super-jwt',
          token_type: 'bearer',
          expires_in: 900,
          user: superUser,
          school: null,
        })
      }
      if (url.includes('/api/v1/platform/schools')) {
        return jsonResponse({ items: [], total: 0, limit: 20, offset: 0 })
      }
      throw new Error(`Unexpected URL: ${url}`)
    })

    renderRoutes('/login')
    await user.click(await screen.findByRole('radio', { name: /Platform Admin/i }))
    await user.type(screen.getByLabelText(/Platform Admin Email/i), 'ops@schoolsync.org')
    await user.type(screen.getByLabelText(/^Password/i), 'SuperSecret!123')
    await user.click(screen.getByRole('button', { name: /Sign In to Portal/i }))

    expect(await screen.findByText('Oldest Pending Approvals')).toBeInTheDocument()
    expect(screen.getAllByText('Vikram Rao').length).toBeGreaterThanOrEqual(1)
    const rendered = document.body.textContent ?? ''
    expect(rendered).not.toContain('SUPER_ADMIN')
    expect(rendered).not.toContain('PR 4C')
    expect(rendered).not.toContain('Verify Session')
  })

  it('blocks non-admin roles with plain-English role label inside RequireRole', async () => {
    document.cookie = 'schoolsync_csrf=csrf-teacher; path=/'
    const teacherUser = buildUser({ role: 'TEACHER', full_name: 'Ramesh Joshi' })

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/api/v1/auth/refresh')) {
        return jsonResponse({
          access_token: 'teacher-jwt',
          token_type: 'bearer',
          expires_in: 900,
          user: teacherUser,
          school: SAMPLE_SCHOOL,
        })
      }
      if (url.endsWith('/api/v1/auth/me')) {
        return jsonResponse({ user: teacherUser, school: SAMPLE_SCHOOL, student_profile: null })
      }
      throw new Error(`Unexpected URL: ${url}`)
    })

    render(
      <MemoryRouter initialEntries={['/']}>
        <AuthProvider>
          <RequireRole allowedRoles={['SCHOOL_ADMIN']}>
            <p>Secret Admin Content</p>
          </RequireRole>
        </AuthProvider>
      </MemoryRouter>,
    )

    expect(await screen.findByText('Use the VidyaSetu Mobile App')).toBeInTheDocument()
    expect(screen.getByText(/registered as Teacher/i)).toBeInTheDocument()
    expect(document.body.textContent ?? '').not.toContain('TEACHER')
    expect(screen.queryByText('Secret Admin Content')).not.toBeInTheDocument()
  })

  it('prevents SCHOOL_ADMIN from mounting /platform route', async () => {
    document.cookie = 'schoolsync_csrf=csrf-school; path=/'
    const adminUser = buildUser()

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/api/v1/auth/refresh')) {
        return jsonResponse({
          access_token: 'admin-jwt',
          token_type: 'bearer',
          expires_in: 900,
          user: adminUser,
          school: SAMPLE_SCHOOL,
        })
      }
      if (url.endsWith('/api/v1/auth/me')) {
        return jsonResponse({ user: adminUser, school: SAMPLE_SCHOOL, student_profile: null })
      }
      throw new Error(`Unexpected URL: ${url}`)
    })

    renderRoutes('/platform')
    expect(await screen.findByText('Insufficient Role Permissions')).toBeInTheDocument()
    expect(screen.getByText(/signed in as School Admin/i)).toBeInTheDocument()
    expect(document.body.textContent ?? '').not.toContain('SCHOOL_ADMIN')
    expect(screen.queryByText('Oldest Pending Approvals')).not.toBeInTheDocument()
  })

  it('verifies school email with plain-English status upon submission', async () => {
    const user = userEvent.setup()
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      jsonResponse({
        verified: true,
        school_id: SAMPLE_SCHOOL.id,
        status: 'PENDING_APPROVAL',
      }),
    )

    const sampleVerifyToken = 'test_verify_' + 'a'.repeat(12)
    renderRoutes(`/verify-email?token=${sampleVerifyToken}`)
    const tokenInput = await screen.findByLabelText(/Verification Token/i)
    expect(tokenInput).toHaveValue(sampleVerifyToken)
    expect(fetchMock).not.toHaveBeenCalled()

    await user.click(screen.getByRole('button', { name: /Verify School Email/i }))
    expect(await screen.findByText('Email Verified')).toBeInTheDocument()
    expect(screen.getByText(/currently pending review/i)).toBeInTheDocument()
    expect(document.body.textContent ?? '').not.toContain('PENDING_APPROVAL')
  })

  it('submits forgot-password and reset-password with validation guards', async () => {
    const user = userEvent.setup()
    const sampleResetToken = 'test_reset_' + 'b'.repeat(12)
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (url.endsWith('/api/v1/auth/forgot-password')) {
        const payload = JSON.parse(String(init?.body)) as Record<string, unknown>
        expect(payload.role).toBe('SUPER_ADMIN')
        expect(payload.school_code).toBeNull()
        return jsonResponse({
          accepted: true,
          message:
            'If an eligible account matches those details, a password reset link has been dispatched.',
        })
      }
      if (url.endsWith('/api/v1/auth/reset-password')) {
        const payload = JSON.parse(String(init?.body)) as Record<string, string>
        expect(payload.token).toBe(sampleResetToken)
        expect(payload.new_password).toBe('NewStrongPass!99')
        return jsonResponse({ reset: true })
      }
      throw new Error(`Unexpected URL: ${url}`)
    })

    renderRoutes('/forgot-password')
    await user.click(await screen.findByRole('button', { name: 'Platform Admin' }))
    expect(screen.queryByLabelText(/School Code/i)).not.toBeInTheDocument()
    await user.type(screen.getByLabelText(/Email Address/i), 'ops@schoolsync.org')
    await user.click(screen.getByRole('button', { name: /Send Reset Link/i }))
    expect(await screen.findByText('Reset Request Accepted')).toBeInTheDocument()

    renderRoutes(`/reset-password?token=${sampleResetToken}`)
    await user.type(await screen.findByLabelText(/^New Password/i), 'NewStrongPass!99')
    await user.type(screen.getByLabelText(/^Confirm New Password/i), 'MismatchPass!99')
    await user.click(screen.getByRole('button', { name: /Update Password/i }))
    expect(screen.getByText('Passwords do not match.')).toBeInTheDocument()

    await user.clear(screen.getByLabelText(/^Confirm New Password/i))
    await user.type(screen.getByLabelText(/^Confirm New Password/i), 'NewStrongPass!99')
    await user.click(screen.getByRole('button', { name: /Update Password/i }))

    await waitFor(() => {
      expect(screen.getByText('Password Updated')).toBeInTheDocument()
    })
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it('registers a school across Pan-India boards cleanly on /register-school', async () => {
    const user = userEvent.setup()
    let capturedBody: Record<string, unknown> = {}

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (url.endsWith('/api/v1/auth/register-school')) {
        capturedBody = JSON.parse(String(init?.body)) as Record<string, unknown>
        return jsonResponse(
          {
            school_id: SAMPLE_SCHOOL.id,
            school_code: 'NPA-PAT-01',
            status: 'PENDING_APPROVAL',
            verification_required: true,
            email_dispatched: true,
          },
          201,
        )
      }
      throw new Error(`Unexpected URL: ${url}`)
    })

    renderRoutes('/register-school')
    expect(await screen.findByText('Register Your School on VidyaSetu')).toBeInTheDocument()

    // Ensure diverse Pan-India education boards appear equally without regional bias.
    const boardSelect = screen.getByLabelText('Affiliated Education Board')
    expect(boardSelect).toHaveTextContent('CBSE (Central Board of Secondary Education)')
    expect(boardSelect).toHaveTextContent('ICSE / CISCE')
    expect(boardSelect).toHaveTextContent('BSEB (Bihar School Examination Board)')
    expect(boardSelect).toHaveTextContent('KSEAB / DPUE (Karnataka)')
    expect(boardSelect).toHaveTextContent('TNSB (Tamil Nadu State Board)')

    await user.type(screen.getByLabelText(/^School Name/i), 'National Public Academy')
    await user.type(screen.getByLabelText(/^School Code/i), 'npa-pat-01')
    await user.selectOptions(boardSelect, 'BSEB (Bihar School Examination Board)')
    await user.selectOptions(screen.getByLabelText('State or Union Territory'), 'Bihar')
    await user.type(screen.getByLabelText(/City \/ District/i), 'Patna')
    await user.type(screen.getByLabelText(/School Admin Full Name/i), 'Kavita Verma')
    await user.type(screen.getByLabelText(/Official Admin Email/i), 'principal@npa.edu.in')
    await user.type(screen.getByLabelText(/^Administrator Password/i), 'StrongPass!2026')
    await user.type(screen.getByLabelText(/^Confirm Password/i), 'StrongPass!2026')

    await user.click(screen.getByRole('button', { name: /Submit School Registration/i }))
    expect(await screen.findByText('School Registration Recorded')).toBeInTheDocument()
    expect(screen.getByText('NPA-PAT-01')).toBeInTheDocument()
    expect(capturedBody.school_code).toBe('NPA-PAT-01')
    expect(capturedBody.board).toBe('BSEB (Bihar School Examination Board)')
    expect(capturedBody.state).toBe('Bihar')
    expect(document.body.textContent ?? '').not.toContain('PENDING_APPROVAL')
  })

  it('redeems onboarding invitations cleanly on /accept-invite with mobile guidance', async () => {
    const user = userEvent.setup()
    const inviteToken = 'invite_tok_' + 'z'.repeat(16)
    let capturedBody: Record<string, unknown> = {}

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (url.endsWith('/api/v1/auth/accept-invite')) {
        capturedBody = JSON.parse(String(init?.body)) as Record<string, unknown>
        return jsonResponse({
          accepted: true,
          user_id: '88888888-8888-8888-8888-888888888888',
          school_id: SAMPLE_SCHOOL.id,
          role: 'TEACHER',
          activated: true,
        })
      }
      throw new Error(`Unexpected URL: ${url}`)
    })

    renderRoutes(`/accept-invite?token=${inviteToken}`)
    expect(await screen.findByLabelText(/^Invitation Token/i)).toHaveValue(inviteToken)

    await user.type(screen.getByLabelText(/^Full Name/i), 'Rohan Iyer')
    await user.type(screen.getByLabelText(/^Create Password/i), 'TeacherPass!26')
    await user.type(screen.getByLabelText(/^Confirm Password/i), 'TeacherPass!26')
    await user.click(screen.getByRole('button', { name: /Activate Account/i }))

    expect(await screen.findByText('Invitation Accepted')).toBeInTheDocument()
    expect(screen.getByText(/Your Teacher account is activated/i)).toBeInTheDocument()
    expect(capturedBody.full_name).toBe('Rohan Iyer')
    expect(document.body.textContent ?? '').not.toContain('TEACHER')
  })

  it('clears stale cross-portal ?next parameters on sign-out and portal switch', async () => {
    const user = userEvent.setup()
    const superAdmin = buildUser({
      role: 'SUPER_ADMIN',
      school_id: null,
      full_name: 'Platform Lead',
      email: 'ops@vidyasetu.org',
    })

    document.cookie = 'schoolsync_csrf=csrf-platform-next; path=/'
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/api/v1/auth/refresh')) {
        return jsonResponse({
          access_token: 'platform-jwt',
          token_type: 'bearer',
          expires_in: 900,
          user: superAdmin,
          school: null,
        })
      }
      if (url.endsWith('/api/v1/auth/me')) {
        return jsonResponse({ user: superAdmin, school: null, student_profile: null })
      }
      if (url.endsWith('/api/v1/platform/audit-logs?limit=20&offset=0')) {
        return jsonResponse({ items: [], total: 0, limit: 20, offset: 0 })
      }
      if (url.endsWith('/api/v1/auth/logout')) {
        return jsonResponse({ logged_out: true })
      }
      throw new Error(`Unexpected URL: ${url}`)
    })

    const firstRender = renderRoutes('/platform/audit-logs')
    await user.click(await screen.findByRole('button', { name: /Platform Lead/i }))
    await user.click(screen.getByRole('menuitem', { name: /^Sign Out$/ }))

    await waitFor(() => {
      expect(screen.getByTestId('router-location')).toHaveTextContent('/platform/login')
    })
    expect(screen.getByTestId('router-location').textContent).not.toContain('next=')

    firstRender.unmount()
    resetAuthBootstrapForTests()
    document.cookie = 'schoolsync_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/'

    renderRoutes('/platform/login?next=%2Fplatform%2Faudit-logs')
    expect(await screen.findByRole('heading', { name: 'Platform Admin Sign In' })).toBeInTheDocument()
    await user.click(screen.getByRole('radio', { name: /School Admin/i }))

    await waitFor(() => {
      expect(screen.getByTestId('router-location').textContent).not.toContain('next=')
    })
  })
})
