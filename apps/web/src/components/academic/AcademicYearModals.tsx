// Modal dialogs for creating academic years and confirming current academic year switches.

import { useId, useState, type FormEvent } from 'react'
import { createAcademicYear, setCurrentAcademicYear } from '../../api/academicApi'
import { ApiError } from '../../api/client'
import type { AcademicYear } from '../../types/academic'
import { formatAcademicErrorMessage } from '../../utils/academicErrors'
import { formatCalendarDate } from '../../utils/labels'
import { Alert, Button, Input, Modal } from '../ui'

interface CreateAcademicYearModalProps {
  isOpen: boolean
  onClose: () => void
  onCreated: (year: AcademicYear) => void
}

export function CreateAcademicYearModal({
  isOpen,
  onClose,
  onCreated,
}: CreateAcademicYearModalProps) {
  const [name, setName] = useState('')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [isCurrent, setIsCurrent] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [nameError, setNameError] = useState<string | null>(null)
  const [dateError, setDateError] = useState<string | null>(null)
  const formId = useId()
  const checkboxId = useId()

  if (!isOpen) {
    return null
  }

  async function submitYear() {
    if (submitting) {
      return
    }
    setErrorMessage(null)
    setRequestId(null)
    setNameError(null)
    setDateError(null)

    const trimmedName = name.trim()
    if (trimmedName.length < 2) {
      setNameError('Enter an academic year name such as 2026-2027.')
      return
    }
    if (!startDate || !endDate) {
      setDateError('Enter both start and end dates.')
      return
    }
    if (endDate <= startDate) {
      setDateError('End date must be after the start date.')
      return
    }

    setSubmitting(true)
    try {
      const created = await createAcademicYear({
        name: trimmedName,
        start_date: startDate,
        end_date: endDate,
        is_current: isCurrent,
      })
      onCreated(created)
    } catch (err) {
      setErrorMessage(formatAcademicErrorMessage(err))
      if (err instanceof ApiError) {
        setRequestId(err.requestId)
      }
    } finally {
      setSubmitting(false)
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void submitYear()
  }

  return (
    <Modal
      isOpen
      title="Add Academic Year"
      onClose={() => {
        if (!submitting) {
          onClose()
        }
      }}
      footer={
        <>
          <Button variant="secondary" disabled={submitting} onClick={onClose}>
            Cancel
          </Button>
          <Button
            type="submit"
            form={formId}
            variant="primary"
            isLoading={submitting}
            loadingLabel="Creating..."
          >
            Create Academic Year
          </Button>
        </>
      }
    >
      <form id={formId} className="vs-stack" onSubmit={handleSubmit} noValidate>
        {errorMessage ? (
          <Alert
            variant="error"
            title="Could not create academic year"
            message={errorMessage}
            requestId={requestId}
          />
        ) : null}

        <Input
          label="Academic Year Name"
          required
          placeholder="2026-2027"
          value={name}
          onChange={(e) => setName(e.target.value)}
          error={nameError ?? undefined}
        />

        <div className="vs-grid-2">
          <Input
            label="Start Date"
            type="date"
            required
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
          />
          <Input
            label="End Date"
            type="date"
            required
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            error={dateError ?? undefined}
          />
        </div>

        <label htmlFor={checkboxId} className="vs-checkbox-row">
          <input
            id={checkboxId}
            type="checkbox"
            checked={isCurrent}
            onChange={(e) => setIsCurrent(e.target.checked)}
          />
          <span>Mark this academic year as current now</span>
        </label>
      </form>
    </Modal>
  )
}

interface ConfirmCurrentYearModalProps {
  year: AcademicYear | null
  onClose: () => void
  onUpdated: (year: AcademicYear) => void
}

export function ConfirmCurrentYearModal({
  year,
  onClose,
  onUpdated,
}: ConfirmCurrentYearModalProps) {
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)

  if (!year) {
    return null
  }

  async function handleConfirm() {
    if (!year || submitting) {
      return
    }
    setSubmitting(true)
    setErrorMessage(null)
    setRequestId(null)
    try {
      const updated = await setCurrentAcademicYear(year.id)
      onUpdated(updated)
    } catch (err) {
      setErrorMessage(formatAcademicErrorMessage(err))
      if (err instanceof ApiError) {
        setRequestId(err.requestId)
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal
      isOpen
      title={`Set ${year.name} as current?`}
      onClose={() => {
        if (!submitting) {
          onClose()
        }
      }}
      footer={
        <>
          <Button variant="secondary" disabled={submitting} onClick={onClose}>
            Cancel
          </Button>
          <Button
            type="button"
            variant="primary"
            isLoading={submitting}
            loadingLabel="Updating..."
            onClick={() => void handleConfirm()}
          >
            Confirm Current Year
          </Button>
        </>
      }
    >
      <div className="vs-stack">
        <p className="vs-muted">
          Switching the active academic year updates your default sections and enrolment workspace to{' '}
          <strong>{year.name}</strong> ({formatCalendarDate(year.start_date)} to{' '}
          {formatCalendarDate(year.end_date)}).
        </p>

        {errorMessage ? (
          <Alert
            variant="error"
            title="Could not switch academic year"
            message={errorMessage}
            requestId={requestId}
          />
        ) : null}
      </div>
    </Modal>
  )
}
