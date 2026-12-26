// Integration tests verifying responsive AppShell navigation, scope clarity, and zero dead links.

import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { AppRoutes } from '../App'

describe('Admin AppShell and PR 4A setup route', () => {
  it('renders skip link, admin workspace scope notice, and hides unbuilt modules', async () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <AppRoutes />
      </MemoryRouter>,
    )

    const skipLink = screen.getByRole('link', { name: 'Skip to main content' })
    expect(skipLink).toHaveAttribute('href', '#main-content')

    expect(
      await screen.findByText('School & Platform Admin Web Workspace'),
    ).toBeInTheDocument()
    expect(
      screen.getByText(/Teachers, parents, and students sign in through the mobile app/i),
    ).toBeInTheDocument()

    // Ensure unbuilt future modules have no dead navigation links yet.
    expect(screen.queryByRole('link', { name: /Fees/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Academic Calendar/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Subjects/i })).not.toBeInTheDocument()

    const links = screen.getAllByRole('link')
    for (const link of links) {
      expect(link.getAttribute('href')).not.toBe('#')
    }
  })

  it('toggles mobile navigation drawer with accessible state and Escape support', async () => {
    const user = userEvent.setup()

    render(
      <MemoryRouter initialEntries={['/unknown-route']}>
        <AppRoutes />
      </MemoryRouter>,
    )

    await screen.findByText('Environment Configuration')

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
  })
})
