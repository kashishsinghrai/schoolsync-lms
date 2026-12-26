// Integration tests verifying responsive AppShell navigation, sign-out controls, and zero dead links.

import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from '../App'
import { AuthProvider } from '../auth/AuthContext'
import { resetAuthBootstrapForTests } from '../auth/useAuth'

describe('Authenticated Admin AppShell', () => {
  beforeEach(() => {
    resetAuthBootstrapForTests()
    document.cookie = 'schoolsync_csrf=csrf-shell-test; path=/'
    const adminUser = {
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
    }
    const school = {
      id: '22222222-2222-2222-2222-222222222222',
      name: 'Saraswati Vidya Mandir',
      code: 'SVM-PUNE',
      status: 'APPROVED',
    }

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/api/v1/auth/refresh')) {
        return new Response(
          JSON.stringify({
            access_token: 'shell-jwt',
            token_type: 'bearer',
            expires_in: 900,
            user: adminUser,
            school,
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        )
      }
      if (url.endsWith('/api/v1/auth/me')) {
        return new Response(
          JSON.stringify({ user: adminUser, school, student_profile: null }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        )
      }
      if (url.endsWith('/api/v1/auth/logout')) {
        return new Response(JSON.stringify({ logged_out: true }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        })
      }
      throw new Error(`Unexpected fetch URL: ${url}`)
    })
  })

  afterEach(() => {
    vi.restoreAllMocks()
    resetAuthBootstrapForTests()
  })

  it('renders skip link, principal header, sign-out controls, and hides unbuilt modules', async () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    )

    expect(await screen.findByText('School Admin Workspace')).toBeInTheDocument()

    const skipLink = screen.getByRole('link', { name: 'Skip to main content' })
    expect(skipLink).toHaveAttribute('href', '#main-content')

    expect(screen.getAllByText('Meera Kulkarni').length).toBeGreaterThanOrEqual(1)
    expect(screen.getByRole('button', { name: 'Sign Out' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Sign Out All' })).toBeInTheDocument()

    expect(screen.queryByRole('link', { name: /Fees/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Academic Calendar/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Subjects/i })).not.toBeInTheDocument()

    for (const link of screen.getAllByRole('link')) {
      expect(link.getAttribute('href')).not.toBe('#')
    }
  })

  it('toggles mobile navigation drawer cleanly and signs out via CSRF logout', async () => {
    const user = userEvent.setup()

    render(
      <MemoryRouter initialEntries={['/unknown-route']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    )

    await screen.findByText('School Admin Workspace')

    const toggleBtn = screen.getByRole('button', { name: 'Open navigation menu' })
    expect(toggleBtn).toHaveAttribute('aria-expanded', 'false')

    await user.click(toggleBtn)
    const closeBtn = screen.getByRole('button', { name: 'Close navigation menu' })
    expect(closeBtn).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByLabelText('Primary administration navigation')).toHaveClass(
      'vs-sidebar--open',
    )

    await user.keyboard('{Escape}')
    expect(screen.getByRole('button', { name: 'Open navigation menu' })).toHaveAttribute(
      'aria-expanded',
      'false',
    )

    await user.click(screen.getByRole('button', { name: 'Sign Out' }))
    expect(await screen.findByText('Choose admin portal to sign in')).toBeInTheDocument()
  })
})
