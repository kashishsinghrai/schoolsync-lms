// Accessibility and behavior tests for VidyaSetu UI primitives.

import { useState } from 'react'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  Alert,
  Badge,
  Button,
  EmptyState,
  ErrorBoundary,
  Input,
  Modal,
  Skeleton,
  Table,
} from '../components/ui'
import { formatCalendarDate, formatIsoDatesInText } from '../utils/labels'

describe('VidyaSetu UI primitives', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('links Input labels, hints, and error messages with aria attributes', () => {
    render(
      <Input
        label="School Code"
        required
        hint="Use uppercase letters and digits."
        error="School code is required."
      />,
    )

    const input = screen.getByLabelText(/School Code/i)
    expect(input).toHaveAttribute('aria-invalid', 'true')
    const describedBy = input.getAttribute('aria-describedby')
    expect(describedBy).toBeTruthy()
    const descIds = describedBy?.split(' ') ?? []
    expect(descIds).toHaveLength(2)
    expect(screen.getByText('Use uppercase letters and digits.')).toHaveAttribute('id', descIds[0])
    expect(screen.getByRole('alert')).toHaveAttribute('id', descIds[1])
  })

  it('shows formatted chosen date words below date inputs and supports custom date previews', () => {
    const { rerender } = render(
      <Input
        label="Start Date"
        type="date"
        value="2026-05-01"
        onChange={() => undefined}
      />,
    )

    expect(screen.getByText('Chosen date: 1 May 2026')).toBeInTheDocument()

    rerender(
      <Input
        label="Effective Date"
        type="date"
        value="2026-05-01"
        datePreview="Chosen date: 1 May 2026 — last day in section: 30 Apr 2026."
        onChange={() => undefined}
      />,
    )

    expect(
      screen.getByText('Chosen date: 1 May 2026 — last day in section: 30 Apr 2026.'),
    ).toBeInTheDocument()
  })

  it('sets Button disabled and aria-busy while loading', () => {
    render(
      <Button isLoading loadingLabel="Saving setup...">
        Save
      </Button>,
    )

    const btn = screen.getByRole('button', { name: 'Saving setup...' })
    expect(btn).toBeDisabled()
    expect(btn).toHaveAttribute('aria-busy', 'true')
  })

  it('renders Alert trace reference and calls retry handler', async () => {
    const user = userEvent.setup()
    const onRetry = vi.fn()

    render(
      <Alert
        variant="error"
        title="Unable to reach server"
        message="Please retry in a moment."
        requestId="req-abc-123"
        onRetry={onRetry}
      />,
    )

    expect(screen.getByRole('alert')).toHaveTextContent('Reference ID: req-abc-123')
    await user.click(screen.getByRole('button', { name: 'Try again' }))
    expect(onRetry).toHaveBeenCalledTimes(1)
  })

  it('renders Skeleton and EmptyState with accessible status semantics', () => {
    render(
      <>
        <Skeleton lines={2} label="Loading table rows" />
        <EmptyState
          title="No sections created"
          description="Create an academic year and section first."
          action={<Button>New Section</Button>}
        />
        <Badge variant="success">Approved</Badge>
      </>,
    )

    expect(screen.getByLabelText('Loading table rows')).toHaveAttribute('aria-busy', 'true')
    expect(screen.getByRole('heading', { name: 'No sections created' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'New Section' })).toBeInTheDocument()
    expect(screen.getByText('Approved')).toBeInTheDocument()
  })

  it('closes Modal on Escape and restores focus to trigger element', async () => {
    const user = userEvent.setup()

    function ModalHarness() {
      const [open, setOpen] = useState(false)
      return (
        <>
          <Button onClick={() => setOpen(true)}>Open Dialog</Button>
          <Modal isOpen={open} title="Confirm Action" onClose={() => setOpen(false)}>
            <p>Modal content body</p>
          </Modal>
        </>
      )
    }

    render(<ModalHarness />)
    const trigger = screen.getByRole('button', { name: 'Open Dialog' })
    await user.click(trigger)

    const dialog = screen.getByRole('dialog', { name: 'Confirm Action' })
    expect(dialog).toBeInTheDocument()

    await user.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(trigger).toHaveFocus()
  })

  it('renders Table with scoped column headers and numeric alignment', () => {
    interface RowData {
      id: string
      name: string
      count: number
    }
    const rows: readonly RowData[] = [{ id: '1', name: 'Grade 6-A', count: 32 }]

    render(
      <Table
        caption="Section summary"
        getRowKey={(r) => r.id}
        columns={[
          { key: 'name', header: 'Section', render: (r) => r.name },
          { key: 'count', header: 'Students', numeric: true, render: (r) => r.count },
        ]}
        rows={rows}
      />,
    )

    expect(screen.getByRole('table', { name: 'Section summary' })).toBeInTheDocument()
    expect(screen.getByRole('columnheader', { name: 'Section' })).toHaveAttribute('scope', 'col')
    expect(screen.getByRole('cell', { name: '32' })).toHaveClass('tabular-nums')
  })

  it('recovers cleanly via ErrorBoundary when a child throws', async () => {
    const user = userEvent.setup()
    vi.spyOn(console, 'error').mockImplementation(() => undefined)

    let shouldThrow = true
    function FlakyWidget() {
      if (shouldThrow) {
        throw new Error('Synthetic render failure')
      }
      return <p>Recovered widget</p>
    }

    render(
      <ErrorBoundary>
        <FlakyWidget />
      </ErrorBoundary>,
    )

    expect(screen.getByRole('alert')).toHaveTextContent('Unable to display this view')
    shouldThrow = false
    await user.click(screen.getByRole('button', { name: 'Reload view' }))
    expect(screen.getByText('Recovered widget')).toBeInTheDocument()
  })

  it('formats calendar and embedded error dates in consistent Indian medium format', () => {
    expect(formatCalendarDate('2026-12-29')).toBe('29 Dec 2026')
    expect(formatIsoDatesInText('Date 2026-12-29 is outside 2026-04-01 to 2027-03-31.')).toBe(
      'Date 29 Dec 2026 is outside 1 Apr 2026 to 31 Mar 2027.',
    )
  })
})
