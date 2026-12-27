// Integration tests verifying AppShell navigation, account menu, and sign-out confirmation.

import { render, screen, within } from '@testing-library/react'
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
      if (url.endsWith('/api/v1/auth/logout-all')) {
        return new Response(JSON.stringify({ logged_out_all: true }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        })
      }
      if (url.includes('/api/v1/school/teachers')) {
        return new Response(JSON.stringify({ items: [], total: 1, limit: 1, offset: 0 }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        })
      }
      if (url.includes('/api/v1/school/students')) {
        return new Response(JSON.stringify({ items: [], total: 25, limit: 1, offset: 0 }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        })
      }
      if (url.includes('/api/v1/school/parents')) {
        return new Response(JSON.stringify({ items: [], total: 18, limit: 1, offset: 0 }), {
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

  it('renders plain-language workspace summary, user menu, and hides unbuilt modules', async () => {
    const user = userEvent.setup()

    render(
      <MemoryRouter initialEntries={['/']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    )

    expect(await screen.findByText('Your Account')).toBeInTheDocument()
    expect(screen.getByText('School Details')).toBeInTheDocument()
    expect(await screen.findByText('1 teacher in directory')).toBeInTheDocument()
    expect(screen.getByText('25 students in directory')).toBeInTheDocument()
    expect(screen.getByText('18 parents in directory')).toBeInTheDocument()

    // Ensure duplicate Status key-value row is removed from School Details card.
    const schoolDetailsCard = screen.getByText('School Details').closest('section')
    expect(schoolDetailsCard).not.toBeNull()
    expect(within(schoolDetailsCard as HTMLElement).queryByText('Status')).not.toBeInTheDocument()

    // Ensure zero developer jargon, PR numbers, API paths, or raw DB enum labels appear.
    const bodyText = document.body.textContent ?? ''
    for (const forbidden of ['PR 4', '/api/v1/', 'SCHOOL_ADMIN', 'SUPER_ADMIN', 'Verify Session']) {
      expect(bodyText).not.toContain(forbidden)
    }

    const skipLink = screen.getByRole('link', { name: 'Skip to main content' })
    expect(skipLink).toHaveAttribute('href', '#main-content')

    // Sign Out All is tucked inside the account menu rather than cluttering the top bar.
    expect(screen.queryByRole('button', { name: 'Sign Out All' })).not.toBeInTheDocument()
    expect(screen.queryByRole('menuitem', { name: 'Sign Out All Devices' })).not.toBeInTheDocument()

    const accountTrigger = screen.getByRole('button', { name: /Meera Kulkarni/i })
    await user.click(accountTrigger)

    const menu = screen.getByRole('menu', { name: 'Account menu' })
    expect(within(menu).getByRole('menuitem', { name: 'Sign Out' })).toBeInTheDocument()
    expect(
      within(menu).getByRole('menuitem', { name: 'Sign Out All Devices' }),
    ).toBeInTheDocument()

    expect(screen.queryByRole('link', { name: /Fees/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Academic Calendar/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Subjects/i })).not.toBeInTheDocument()
    const sidebarNav = within(screen.getByLabelText('Primary administration navigation'))
    expect(sidebarNav.getByRole('link', { name: 'Students & Teachers' })).toHaveAttribute(
      'href',
      '/people',
    )
    expect(sidebarNav.getByRole('link', { name: 'Audit History' })).toHaveAttribute(
      'href',
      '/audit-logs',
    )

    for (const link of screen.getAllByRole('link')) {
      expect(link.getAttribute('href')).not.toBe('#')
    }
  })

  it('toggles mobile drawer cleanly and confirms before signing out all devices', async () => {
    const user = userEvent.setup()

    render(
      <MemoryRouter initialEntries={['/unknown-route']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    )

    await screen.findByText('Your Account')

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

    // Opening Sign Out All Devices opens confirmation modal; Cancel keeps user signed in.
    await user.click(screen.getByRole('button', { name: /Meera Kulkarni/i }))
    await user.click(screen.getByRole('menuitem', { name: 'Sign Out All Devices' }))

    const confirmDialog = screen.getByRole('dialog', { name: 'Sign out on all devices?' })
    await user.click(within(confirmDialog).getByRole('button', { name: 'Cancel' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByText('Your Account')).toBeInTheDocument()

    // Confirming executes logout-all and redirects to login with confirmation notice.
    await user.click(screen.getByRole('button', { name: /Meera Kulkarni/i }))
    await user.click(screen.getByRole('menuitem', { name: 'Sign Out All Devices' }))
    await user.click(screen.getByRole('button', { name: 'Confirm Sign Out All Devices' }))
    expect(await screen.findByText('Choose admin portal to sign in')).toBeInTheDocument()
    expect(screen.getByText('Signed out from all active devices.')).toBeInTheDocument()
  })
})
