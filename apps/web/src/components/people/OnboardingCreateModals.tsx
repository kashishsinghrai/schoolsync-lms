// Modals for provisioning new students (contact-less supported) and sending onboarding invites.

import { useId, useState, type FormEvent } from 'react'
import { ApiError } from '../../api/client'
import { createInvite, provisionStudent } from '../../api/schoolPeopleApi'
import type {
  CreateInviteResponse,
  InviteRole,
  ProvisionStudentResponse,
} from '../../types/people'
import { formatRoleLabel } from '../../utils/labels'
import { formatOnboardingErrorMessage } from '../../utils/onboardingErrors'
import { Alert, Button, Input, Modal } from '../ui'

const E164_PHONE_RE = /^\+[1-9]\d{7,14}$/
const SIMPLE_EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/

const GRADE_OPTIONS = Array.from({ length: 12 }, (_, idx) => idx + 1)

interface ProvisionStudentModalProps {
  onClose: () => void
  onProvisioned: (created: ProvisionStudentResponse) => void
}

export function ProvisionStudentModal({ onClose, onProvisioned }: ProvisionStudentModalProps) {
  const [fullName, setFullName] = useState('')
  const [admissionNumber, setAdmissionNumber] = useState('')
  const [gradeLevel, setGradeLevel] = useState('')
  const [email, setEmail] = useState('')
  const [phone, setPhone] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [fieldErrors, setFieldErrors] = useState<{
    fullName?: string
    admissionNumber?: string
    email?: string
    phone?: string
  }>({})

  const formId = useId()
  const gradeSelectId = useId()

  function validateForm(): boolean {
    const nextErrors: {
      fullName?: string
      admissionNumber?: string
      email?: string
      phone?: string
    } = {}
    if (fullName.trim().length < 2) {
      nextErrors.fullName = 'Enter at least 2 characters for the student name.'
    }
    if (!admissionNumber.trim()) {
      nextErrors.admissionNumber = 'Admission number is required.'
    }
    if (email.trim() && !SIMPLE_EMAIL_RE.test(email.trim())) {
      nextErrors.email = 'Enter a valid email address or leave this field blank.'
    }
    if (phone.trim() && !E164_PHONE_RE.test(phone.trim())) {
      nextErrors.phone = 'Use international format such as +919876543210, or leave blank.'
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
    try {
      const created = await provisionStudent({
        full_name: fullName.trim(),
        admission_number: admissionNumber.trim(),
        grade_level: gradeLevel ? Number(gradeLevel) : null,
        email: email.trim() || null,
        phone: phone.trim() || null,
      })
      onProvisioned(created)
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
      title="Add Student Profile"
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
            Create Student &amp; Generate Code
          </Button>
        </>
      }
    >
      <form id={formId} className="vs-stack" onSubmit={(e) => void handleSubmit(e)} noValidate>
        <Alert
          variant="info"
          title="Contact-less onboarding supported"
          message="Email and mobile number are optional. An attendance card code and one-time activation code are generated immediately for printed slip handoff."
        />

        {errorMessage ? (
          <Alert
            variant="error"
            title="Could not add student"
            message={errorMessage}
            requestId={requestId}
          />
        ) : null}

        <Input
          label="Student Full Name"
          required
          placeholder="e.g. Ananya Kulkarni"
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
          error={fieldErrors.fullName}
        />

        <div className="vs-grid-2">
          <Input
            label="Admission Number"
            required
            placeholder="e.g. ADM-2026-042"
            value={admissionNumber}
            onChange={(e) => setAdmissionNumber(e.target.value)}
            error={fieldErrors.admissionNumber}
          />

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
        </div>

        <div className="vs-grid-2">
          <Input
            label="Email (Optional)"
            type="email"
            placeholder="student@school.edu"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            error={fieldErrors.email}
          />

          <Input
            label="Mobile Number (Optional)"
            type="tel"
            placeholder="+919876543210"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            hint="Use +country code format if provided."
            error={fieldErrors.phone}
          />
        </div>
      </form>
    </Modal>
  )
}

export interface InviteDraft {
  role: InviteRole
  email: string
  phone: string
}

interface InvitePersonModalProps {
  initialDraft?: InviteDraft | null
  isResend?: boolean
  onClose: () => void
  onInvited: (created: CreateInviteResponse, recipientEmail: string, roleLabel: string) => void
}

export function InvitePersonModal({
  initialDraft,
  isResend = false,
  onClose,
  onInvited,
}: InvitePersonModalProps) {
  const [role, setRole] = useState<InviteRole>(initialDraft?.role ?? 'TEACHER')
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState(initialDraft?.email ?? '')
  const [phone, setPhone] = useState(initialDraft?.phone ?? '')
  const [admissionNumber, setAdmissionNumber] = useState('')
  const [gradeLevel, setGradeLevel] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [fieldErrors, setFieldErrors] = useState<{
    fullName?: string
    email?: string
    phone?: string
    admissionNumber?: string
  }>({})

  const formId = useId()
  const roleSelectId = useId()
  const gradeSelectId = useId()

  function validateForm(): boolean {
    const nextErrors: {
      fullName?: string
      email?: string
      phone?: string
      admissionNumber?: string
    } = {}
    if (fullName.trim().length < 2) {
      nextErrors.fullName = 'Enter at least 2 characters for full name.'
    }
    if (!email.trim() || !SIMPLE_EMAIL_RE.test(email.trim())) {
      nextErrors.email = 'Enter a valid email address.'
    }
    if (phone.trim() && !E164_PHONE_RE.test(phone.trim())) {
      nextErrors.phone = 'Use international format such as +919876543210, or leave blank.'
    }
    if (role === 'STUDENT' && !admissionNumber.trim()) {
      nextErrors.admissionNumber = 'Admission number is required for email-invited students.'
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
    try {
      const normalizedEmail = email.trim().toLowerCase()
      const res = await createInvite({
        role,
        full_name: fullName.trim(),
        email: normalizedEmail,
        phone: phone.trim() || null,
        admission_number: role === 'STUDENT' ? admissionNumber.trim() : undefined,
        grade_level: role === 'STUDENT' && gradeLevel ? Number(gradeLevel) : undefined,
      })
      onInvited(res, normalizedEmail, formatRoleLabel(role))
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
      title={isResend ? 'Resend Onboarding Invitation' : 'Send Onboarding Invitation'}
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
            loadingLabel="Sending..."
          >
            {isResend ? 'Send Fresh Invitation' : 'Send Invitation'}
          </Button>
        </>
      }
    >
      <form id={formId} className="vs-stack" onSubmit={(e) => void handleSubmit(e)} noValidate>
        {isResend ? (
          <Alert
            variant="info"
            title="Re-issuing invitation"
            message="Sending a new invite automatically cancels any older unaccepted invitation for this role and email address."
          />
        ) : null}

        {errorMessage ? (
          <Alert
            variant="error"
            title="Could not send invitation"
            message={errorMessage}
            requestId={requestId}
          />
        ) : null}

        <div className="vs-field">
          <label htmlFor={roleSelectId} className="vs-field__label">
            Account Role
          </label>
          <select
            id={roleSelectId}
            className="vs-select"
            value={role}
            disabled={isResend}
            onChange={(e) => {
              setRole(e.target.value as InviteRole)
              setFieldErrors({})
            }}
          >
            <option value="TEACHER">Teacher</option>
            <option value="PARENT">Parent</option>
            <option value="STUDENT">Student (with email)</option>
            <option value="SCHOOL_ADMIN">School Admin</option>
          </select>
        </div>

        <Input
          label="Full Name"
          required
          placeholder="e.g. Rajesh Kulkarni"
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
          error={fieldErrors.fullName}
        />

        <div className="vs-grid-2">
          <Input
            label="Email Address"
            type="email"
            required
            placeholder="person@school.edu"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            error={fieldErrors.email}
          />

          <Input
            label="Mobile Number (Optional)"
            type="tel"
            placeholder="+919876543210"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            error={fieldErrors.phone}
          />
        </div>

        {role === 'STUDENT' ? (
          <div className="vs-grid-2">
            <Input
              label="Admission Number"
              required
              placeholder="e.g. ADM-2026-088"
              value={admissionNumber}
              onChange={(e) => setAdmissionNumber(e.target.value)}
              error={fieldErrors.admissionNumber}
            />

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
          </div>
        ) : null}
      </form>
    </Modal>
  )
}
