// Modals for editing student, parent, and teacher profiles plus reissuing activation or reset codes.

import { useId, useState, type FormEvent } from 'react'
import { ApiError } from '../../api/client'
import {
  issueAssistedStudentReset,
  reissueStudentActivationCode,
  updateParentProfile,
  updateStudentProfile,
  updateTeacherProfile,
} from '../../api/schoolPeopleApi'
import type {
  ParentDirectoryItem,
  StudentDirectoryItem,
  TeacherDirectoryItem,
} from '../../types/people'
import { formatOnboardingErrorMessage } from '../../utils/onboardingErrors'
import { Alert, Button, Input, Modal } from '../ui'
import type { OneTimeCodeSlip } from './OneTimeCodeModal'

const E164_PHONE_RE = /^\+[1-9]\d{7,14}$/
const SIMPLE_EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/
const GRADE_OPTIONS = Array.from({ length: 12 }, (_, idx) => idx + 1)

interface EditStudentProfileModalProps {
  student: StudentDirectoryItem
  onClose: () => void
  onUpdated: (updated: StudentDirectoryItem) => void
  onOneTimeCodeIssued: (slip: OneTimeCodeSlip) => void
}

export function EditStudentProfileModal({
  student,
  onClose,
  onUpdated,
  onOneTimeCodeIssued,
}: EditStudentProfileModalProps) {
  const [fullName, setFullName] = useState(student.full_name)
  const [gradeLevel, setGradeLevel] = useState(
    student.grade_level !== null ? String(student.grade_level) : '',
  )
  const [email, setEmail] = useState(student.email ?? '')
  const [phone, setPhone] = useState(student.phone ?? '')
  const [isActive, setIsActive] = useState(student.is_active)

  const [submitting, setSubmitting] = useState(false)
  const [codeActionPending, setCodeActionPending] = useState(false)
  const [confirmCodeAction, setConfirmCodeAction] = useState<'reissue' | 'reset' | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [fieldErrors, setFieldErrors] = useState<{
    fullName?: string
    email?: string
    phone?: string
  }>({})

  const formId = useId()
  const gradeSelectId = useId()
  const activeCheckId = useId()

  const busy = submitting || codeActionPending

  function validateForm(): boolean {
    const nextErrors: { fullName?: string; email?: string; phone?: string } = {}
    if (fullName.trim().length < 2) {
      nextErrors.fullName = 'Enter at least 2 characters for student full name.'
    }
    if (email.trim() && !SIMPLE_EMAIL_RE.test(email.trim())) {
      nextErrors.email = 'Enter a valid email address or leave blank.'
    }
    if (phone.trim() && !E164_PHONE_RE.test(phone.trim())) {
      nextErrors.phone = 'Use international format such as +919876543210, or leave blank.'
    }
    setFieldErrors(nextErrors)
    return Object.keys(nextErrors).length === 0
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy || !validateForm()) {
      return
    }
    setSubmitting(true)
    setErrorMessage(null)
    setRequestId(null)
    try {
      const updated = await updateStudentProfile(student.id, {
        full_name: fullName.trim(),
        grade_level: gradeLevel ? Number(gradeLevel) : null,
        email: email.trim() || null,
        phone: phone.trim() || null,
        is_active: isActive,
      })
      onUpdated(updated)
    } catch (err) {
      setErrorMessage(formatOnboardingErrorMessage(err))
      if (err instanceof ApiError) {
        setRequestId(err.requestId)
      }
    } finally {
      setSubmitting(false)
    }
  }

  async function handleRunCodeAction() {
    if (busy || !confirmCodeAction) {
      return
    }
    setCodeActionPending(true)
    setErrorMessage(null)
    setRequestId(null)
    try {
      if (confirmCodeAction === 'reissue') {
        const res = await reissueStudentActivationCode(student.id)
        onOneTimeCodeIssued({
          kind: 'activation',
          studentName: fullName.trim() || student.full_name,
          admissionNumber: student.admission_number,
          cardCode: student.student_card_code,
          code: res.activation_code,
          expiresAt: res.activation_expires_at,
          revokedPreviousCount: res.revoked_previous_codes,
        })
      } else {
        const res = await issueAssistedStudentReset(student.id)
        onOneTimeCodeIssued({
          kind: 'reset',
          studentName: fullName.trim() || student.full_name,
          admissionNumber: student.admission_number,
          cardCode: student.student_card_code,
          code: res.reset_code,
          expiresAt: res.expires_at,
          revokedSessionsCount: res.revoked_sessions,
        })
      }
    } catch (err) {
      setConfirmCodeAction(null)
      setErrorMessage(formatOnboardingErrorMessage(err))
      if (err instanceof ApiError) {
        setRequestId(err.requestId)
      }
    } finally {
      setCodeActionPending(false)
    }
  }

  return (
    <Modal
      isOpen
      title={`Edit ${student.full_name}`}
      onClose={() => {
        if (!busy) {
          onClose()
        }
      }}
      footer={
        <>
          <Button variant="secondary" disabled={busy} onClick={onClose}>
            Cancel
          </Button>
          <Button
            type="submit"
            form={formId}
            variant="primary"
            isLoading={submitting}
            loadingLabel="Saving..."
          >
            Save Student Profile
          </Button>
        </>
      }
    >
      <div className="vs-stack">
        {errorMessage ? (
          <Alert
            variant="error"
            title="Could not update student"
            message={errorMessage}
            requestId={requestId}
          />
        ) : null}

        <ul className="vs-kv-list">
          <li className="vs-kv-row">
            <span>Admission Number</span>
            <span className="tabular-nums">{student.admission_number}</span>
          </li>
          <li className="vs-kv-row">
            <span>Attendance Card Code</span>
            <span className="tabular-nums">{student.student_card_code}</span>
          </li>
        </ul>

        <form id={formId} className="vs-stack" onSubmit={(e) => void handleSubmit(e)} noValidate>
          <Input
            label="Full Name"
            required
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            error={fieldErrors.fullName}
          />

          <div className="vs-grid-2">
            <div className="vs-field">
              <label htmlFor={gradeSelectId} className="vs-field__label">
                Grade Level
              </label>
              <select
                id={gradeSelectId}
                className="vs-select"
                value={gradeLevel}
                onChange={(e) => setGradeLevel(e.target.value)}
              >
                <option value="">Not specified</option>
                {GRADE_OPTIONS.map((grade) => (
                  <option key={grade} value={String(grade)}>
                    Grade {grade}
                  </option>
                ))}
              </select>
            </div>

            <Input
              label="Email (Optional)"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              error={fieldErrors.email}
            />
          </div>

          <Input
            label="Mobile Number (Optional)"
            type="tel"
            placeholder="+919876543210"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            error={fieldErrors.phone}
          />

          <label htmlFor={activeCheckId} className="vs-checkbox-row">
            <input
              id={activeCheckId}
              type="checkbox"
              checked={isActive}
              onChange={(e) => setIsActive(e.target.checked)}
            />
            <span>Student account is active</span>
          </label>
        </form>

        <div className="vs-code-action-box">
          <div className="vs-cell-stack">
            <span className="vs-cell-primary">Account Activation &amp; Recovery</span>
            <span className="vs-cell-sub">
              {student.activated
                ? 'Issue a short-lived password reset code if the student forgot their password.'
                : 'Generate a fresh one-time activation code if the previous slip expired or was lost.'}
            </span>
          </div>

          {confirmCodeAction ? (
            <div className="vs-stack">
              <Alert
                variant="warning"
                title={
                  confirmCodeAction === 'reissue'
                    ? 'Confirm activation code reissue?'
                    : 'Confirm temporary reset code?'
                }
                message={
                  confirmCodeAction === 'reissue'
                    ? 'All earlier unused activation codes for this student will be cancelled immediately.'
                    : 'This will sign out all existing sessions for this student and issue a two-hour one-time reset code.'
                }
              />
              <div className="vs-row-actions">
                <Button
                  variant="secondary"
                  disabled={busy}
                  onClick={() => setConfirmCodeAction(null)}
                >
                  Cancel
                </Button>
                <Button
                  variant="outlinePrimary"
                  isLoading={codeActionPending}
                  loadingLabel="Generating..."
                  onClick={() => void handleRunCodeAction()}
                >
                  {confirmCodeAction === 'reissue'
                    ? 'Confirm Reissue Code'
                    : 'Confirm Issue Reset Code'}
                </Button>
              </div>
            </div>
          ) : (
            <div className="vs-row-actions">
              {student.activated ? (
                <Button
                  variant="outlinePrimary"
                  disabled={busy}
                  onClick={() => setConfirmCodeAction('reset')}
                >
                  Issue Password Reset Code
                </Button>
              ) : (
                <Button
                  variant="outlinePrimary"
                  disabled={busy}
                  onClick={() => setConfirmCodeAction('reissue')}
                >
                  Reissue Activation Code
                </Button>
              )}
            </div>
          )}
        </div>
      </div>
    </Modal>
  )
}

interface EditContactProfileModalProps {
  role: 'TEACHER' | 'PARENT'
  person: TeacherDirectoryItem | ParentDirectoryItem
  onClose: () => void
  onUpdated: (updated: TeacherDirectoryItem | ParentDirectoryItem) => void
}

export function EditContactProfileModal({
  role,
  person,
  onClose,
  onUpdated,
}: EditContactProfileModalProps) {
  const [fullName, setFullName] = useState(person.full_name)
  const [email, setEmail] = useState(person.email ?? '')
  const [phone, setPhone] = useState(person.phone ?? '')
  const [isActive, setIsActive] = useState(person.is_active)
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [fieldErrors, setFieldErrors] = useState<{
    fullName?: string
    email?: string
    phone?: string
  }>({})

  const formId = useId()
  const activeCheckId = useId()
  const roleTitle = role === 'TEACHER' ? 'Teacher' : 'Parent'

  function validateForm(): boolean {
    const nextErrors: { fullName?: string; email?: string; phone?: string } = {}
    if (fullName.trim().length < 2) {
      nextErrors.fullName = `Enter at least 2 characters for the ${roleTitle.toLowerCase()} name.`
    }
    if (email.trim() && !SIMPLE_EMAIL_RE.test(email.trim())) {
      nextErrors.email = 'Enter a valid email address.'
    }
    if (phone.trim() && !E164_PHONE_RE.test(phone.trim())) {
      nextErrors.phone = 'Use international format such as +919876543210.'
    }
    if (!email.trim() && !phone.trim()) {
      nextErrors.phone = 'Keep at least one email address or mobile number.'
    }
    setFieldErrors(nextErrors)
    return Object.keys(nextErrors).length === 0
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submitting || !validateForm()) {
      return
    }
    setSubmitting(true)
    setErrorMessage(null)
    setRequestId(null)
    const payload = {
      full_name: fullName.trim(),
      email: email.trim() || null,
      phone: phone.trim() || null,
      is_active: isActive,
    }
    try {
      const updated =
        role === 'TEACHER'
          ? await updateTeacherProfile(person.id, payload)
          : await updateParentProfile(person.id, payload)
      onUpdated(updated)
    } catch (err) {
      setErrorMessage(formatOnboardingErrorMessage(err))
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
      title={`Edit ${roleTitle}: ${person.full_name}`}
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
            loadingLabel="Saving..."
          >
            Save Changes
          </Button>
        </>
      }
    >
      <form id={formId} className="vs-stack" onSubmit={(e) => void handleSubmit(e)} noValidate>
        {errorMessage ? (
          <Alert
            variant="error"
            title={`Could not update ${roleTitle.toLowerCase()} profile`}
            message={errorMessage}
            requestId={requestId}
          />
        ) : null}

        <Input
          label="Full Name"
          required
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
          error={fieldErrors.fullName}
        />

        <Input
          label="Email Address"
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          error={fieldErrors.email}
        />

        <Input
          label="Mobile Number"
          type="tel"
          placeholder="+919876543210"
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
          hint="At least one contact method must stay configured."
          error={fieldErrors.phone}
        />

        <label htmlFor={activeCheckId} className="vs-checkbox-row">
          <input
            id={activeCheckId}
            type="checkbox"
            checked={isActive}
            onChange={(e) => setIsActive(e.target.checked)}
          />
          <span>Account is active (unchecking signs out active sessions)</span>
        </label>
      </form>
    </Modal>
  )
}
