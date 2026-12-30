// Modal dialogs for approving, rejecting, suspending, and inspecting school registrations.

import { useId, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { ApiError } from '../../api/client'
import {
  approvePlatformSchool,
  reactivatePlatformSchool,
  rejectPlatformSchool,
  suspendPlatformSchool,
} from '../../api/platformApi'
import type { PlatformSchoolSummary } from '../../types/platform'
import {
  formatCount,
  formatDateTime,
  formatSchoolLocation,
  formatSchoolStatusLabel,
} from '../../utils/labels'
import { Alert, Badge, Button, Modal } from '../ui'

export type SchoolActionMode = 'approve' | 'reject' | 'suspend' | 'reactivate' | 'details'

interface SchoolActionModalProps {
  school: PlatformSchoolSummary | null
  mode: SchoolActionMode | null
  onClose: () => void
  onCompleted: (updated: PlatformSchoolSummary, message: string) => void
}

interface SchoolDecisionFormProps {
  school: PlatformSchoolSummary
  mode: 'approve' | 'reject' | 'suspend' | 'reactivate'
  onClose: () => void
  onCompleted: (updated: PlatformSchoolSummary, message: string) => void
}

function SchoolDecisionModal({
  school,
  mode,
  onClose,
  onCompleted,
}: SchoolDecisionFormProps) {
  const [noteOrReason, setNoteOrReason] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [fieldError, setFieldError] = useState<string | null>(null)
  const fieldId = useId()

  const requiresOfflineNote = mode === 'approve' && !school.admin_email_verified
  const modalTitle =
    mode === 'approve'
      ? requiresOfflineNote
        ? `Review ${school.name}`
        : `Approve ${school.name}`
      : mode === 'reject'
        ? `Reject ${school.name}`
        : mode === 'reactivate'
          ? `Reactivate ${school.name}`
          : `Suspend ${school.name}`

  async function submitDecision() {
    if (submitting) {
      return
    }

    setErrorMessage(null)
    setRequestId(null)
    setFieldError(null)
    const trimmed = noteOrReason.trim()

    if (mode === 'approve') {
      if (requiresOfflineNote && trimmed.length < 3) {
        setFieldError('Enter an offline verification note of at least 3 characters.')
        return
      }
    } else if (trimmed.length < 3) {
      setFieldError('Please enter a reason of at least 3 characters.')
      return
    }

    setSubmitting(true)
    try {
      let updated: PlatformSchoolSummary
      let successMessage: string
      if (mode === 'approve') {
        updated = await approvePlatformSchool(school.id, {
          identity_verified_note: trimmed || null,
        })
        successMessage = `${updated.name} has been approved.`
      } else if (mode === 'reject') {
        updated = await rejectPlatformSchool(school.id, {
          rejection_reason: trimmed,
        })
        successMessage = `${updated.name} has been rejected.`
      } else if (mode === 'reactivate') {
        updated = await reactivatePlatformSchool(school.id, {
          reason: trimmed,
        })
        successMessage = `${updated.name} has been reactivated.`
      } else {
        updated = await suspendPlatformSchool(school.id, {
          reason: trimmed,
        })
        successMessage = `${updated.name} has been suspended.`
      }
      onCompleted(updated, successMessage)
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMessage(err.message)
        setRequestId(err.requestId)
      } else {
        setErrorMessage('Could not complete this action right now. Please try again.')
      }
    } finally {
      setSubmitting(false)
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void submitDecision()
  }

  const errorId = `${fieldId}-error`

  return (
    <Modal
      isOpen
      title={modalTitle}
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
            variant={mode === 'approve' || mode === 'reactivate' ? 'primary' : 'danger'}
            isLoading={submitting}
            loadingLabel="Saving..."
            onClick={() => void submitDecision()}
          >
            {mode === 'approve'
              ? 'Approve School'
              : mode === 'reject'
                ? 'Reject School'
                : mode === 'reactivate'
                  ? 'Reactivate School'
                  : 'Suspend School'}
          </Button>
        </>
      }
    >
      <form
        id={`${fieldId}-form`}
        className="vs-stack"
        onSubmit={handleSubmit}
        noValidate
      >
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">
            {school.name} ({school.code})
          </span>
          <span className="vs-cell-sub">{formatSchoolLocation(school)}</span>
        </div>

        {mode === 'approve' && requiresOfflineNote ? (
          <Alert
            variant="warning"
            title="Verification note required"
            message="The school administrator has not verified their email yet. Enter a note explaining how you verified their identity before approving."
          />
        ) : null}

        {mode === 'reject' ? (
          <Alert
            variant="info"
            title="School code will be released"
            message="Rejecting frees the school code so the institution can submit a corrected registration later."
          />
        ) : null}

        {mode === 'suspend' ? (
          <Alert
            variant="warning"
            title="Immediate access pause"
            message="Suspending ends all active user sign-ins for this school and blocks access immediately."
          />
        ) : null}

        {mode === 'reactivate' ? (
          <Alert
            variant="info"
            title="Restore school access"
            message="Reactivating allows school members to sign in again. Previously ended sessions remain signed out, so everyone must sign in fresh."
          />
        ) : null}

        {errorMessage ? (
          <Alert
            variant="error"
            title="Action failed"
            message={errorMessage}
            requestId={requestId}
          />
        ) : null}

        <div className="vs-field">
          <label htmlFor={fieldId} className="vs-field__label">
            <span>
              {mode === 'approve'
                ? requiresOfflineNote
                  ? 'Offline Verification Note'
                  : 'Verification Note (Optional)'
                : mode === 'reject'
                  ? 'Rejection Reason'
                  : mode === 'reactivate'
                    ? 'Reactivation Reason'
                    : 'Suspension Reason'}
            </span>
            {mode !== 'approve' || requiresOfflineNote ? (
              <span className="vs-field__required" aria-hidden="true">
                {' '}
                *
              </span>
            ) : null}
          </label>
          <textarea
            id={fieldId}
            className={`vs-textarea${fieldError ? ' vs-input--error' : ''}`}
            value={noteOrReason}
            onChange={(e) => setNoteOrReason(e.target.value)}
            required={mode !== 'approve' || requiresOfflineNote}
            aria-invalid={fieldError ? 'true' : undefined}
            aria-describedby={fieldError ? errorId : undefined}
            placeholder={
              mode === 'approve'
                ? 'Confirmed school leadership credentials by phone or document.'
                : mode === 'reject'
                  ? 'Explain why this registration cannot be approved.'
                  : mode === 'reactivate'
                    ? 'Explain how the compliance or billing issue was resolved.'
                    : 'Explain why this school is being suspended.'
            }
          />
          {fieldError ? (
            <p id={errorId} className="vs-field__error" role="alert">
              {fieldError}
            </p>
          ) : null}
        </div>
      </form>
    </Modal>
  )
}

export function SchoolActionModal({
  school,
  mode,
  onClose,
  onCompleted,
}: SchoolActionModalProps) {
  if (!school || !mode) {
    return null
  }

  if (mode === 'details') {
    const statusMeta = formatSchoolStatusLabel(school.status)
    return (
      <Modal
        isOpen
        title={school.name}
        onClose={onClose}
        footer={
          <>
            <Link
              to={`/platform/audit-logs?school_id=${encodeURIComponent(school.id)}`}
              className="vs-btn vs-btn--secondary"
            >
              View Audit History
            </Link>
            <Button variant="primary" onClick={onClose}>
              Close
            </Button>
          </>
        }
      >
        <div className="vs-stack">
          <ul className="vs-kv-list">
            <li className="vs-kv-row">
              <span>School Code</span>
              <span className="tabular-nums">{school.code}</span>
            </li>
            <li className="vs-kv-row">
              <span>Status</span>
              <Badge variant={statusMeta.variant}>{statusMeta.label}</Badge>
            </li>
            <li className="vs-kv-row">
              <span>Location</span>
              <span>{formatSchoolLocation(school)}</span>
            </li>
            <li className="vs-kv-row">
              <span>Admin Email Verification</span>
              <span>
                {school.admin_email_verified
                  ? 'Verified'
                  : school.verification_expired
                    ? 'Expired'
                    : 'Pending'}
              </span>
            </li>
            <li className="vs-kv-row">
              <span>Registered</span>
              <span className="tabular-nums">{formatDateTime(school.created_at)}</span>
            </li>
            {school.approved_at ? (
              <li className="vs-kv-row">
                <span>Reviewed On</span>
                <span className="tabular-nums">{formatDateTime(school.approved_at)}</span>
              </li>
            ) : null}
            <li className="vs-kv-row">
              <span>People Count</span>
              <span className="tabular-nums">
                {formatCount(school.counts.admins, 'admin')},{' '}
                {formatCount(school.counts.teachers, 'teacher')},{' '}
                {formatCount(school.counts.parents, 'parent')},{' '}
                {formatCount(school.counts.students, 'student')}
              </span>
            </li>
          </ul>

          {school.identity_verified_note ? (
            <Alert
              variant="info"
              title="Verification Note"
              message={school.identity_verified_note}
            />
          ) : null}

          {school.rejection_reason ? (
            <Alert
              variant={school.status === 'SUSPENDED' ? 'warning' : 'error'}
              title={school.status === 'SUSPENDED' ? 'Suspension Reason' : 'Rejection Reason'}
              message={school.rejection_reason}
            />
          ) : null}
        </div>
      </Modal>
    )
  }

  return (
    <SchoolDecisionModal
      key={`${school.id}-${mode}`}
      school={school}
      mode={mode}
      onClose={onClose}
      onCompleted={onCompleted}
    />
  )
}
