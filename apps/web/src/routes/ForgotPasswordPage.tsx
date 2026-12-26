// Self-service password reset request page with non-enumerating confirmation feedback.

import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { requestForgotPassword } from '../api/authApi'
import { ApiError, extractFieldErrors } from '../api/client'
import { PublicAuthFrame } from '../components/layout/PublicAuthFrame'
import { Alert, Button, Card, CardBody, CardHeader, Icon, Input } from '../components/ui'

type ResetRole = 'SCHOOL_ADMIN' | 'SUPER_ADMIN'

export default function ForgotPasswordPage() {
  const [role, setRole] = useState<ResetRole>('SCHOOL_ADMIN')
  const [schoolCode, setSchoolCode] = useState('')
  const [email, setEmail] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [confirmationMessage, setConfirmationMessage] = useState<string | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submitting) {
      return
    }

    setErrorMessage(null)
    setRequestId(null)
    setFieldErrors({})

    const localErrors: Record<string, string> = {}
    if (role === 'SCHOOL_ADMIN' && !schoolCode.trim()) {
      localErrors.school_code = 'School code is required for School Admin accounts.'
    }
    if (!email.trim()) {
      localErrors.email = 'Registered email address is required.'
    }
    if (Object.keys(localErrors).length > 0) {
      setFieldErrors(localErrors)
      return
    }

    setSubmitting(true)
    try {
      const response = await requestForgotPassword({
        role,
        school_code: role === 'SCHOOL_ADMIN' ? schoolCode.trim().toUpperCase() : null,
        email: email.trim().toLowerCase(),
      })
      setConfirmationMessage(response.message)
    } catch (err) {
      if (err instanceof ApiError) {
        setFieldErrors(extractFieldErrors(err))
        setErrorMessage(err.message)
        setRequestId(err.requestId)
      } else {
        setErrorMessage('Unable to submit password reset request. Try again shortly.')
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <PublicAuthFrame>
      <Card>
        <CardHeader
          title="Forgot Password"
          subtitle="Request a 30-minute reset link sent to your verified administrator email."
        />
        <CardBody>
          <div className="vs-stack">
            {confirmationMessage ? (
              <Alert
                variant="success"
                title="Reset Request Accepted"
                message={confirmationMessage}
              />
            ) : null}

            {errorMessage ? (
              <Alert
                variant="error"
                title="Could Not Request Reset"
                message={errorMessage}
                requestId={requestId}
              />
            ) : null}

            <form className="vs-stack" onSubmit={(e) => void handleSubmit(e)} noValidate>
              <div className="vs-field">
                <span className="vs-field__label">Account Role</span>
                <div className="vs-segment" role="group" aria-label="Account role for reset">
                  <button
                    type="button"
                    aria-pressed={role === 'SCHOOL_ADMIN'}
                    className={`vs-segment__btn${
                      role === 'SCHOOL_ADMIN' ? ' vs-segment__btn--active' : ''
                    }`}
                    onClick={() => {
                      setRole('SCHOOL_ADMIN')
                      setFieldErrors({})
                    }}
                  >
                    School Admin
                  </button>
                  <button
                    type="button"
                    aria-pressed={role === 'SUPER_ADMIN'}
                    className={`vs-segment__btn${
                      role === 'SUPER_ADMIN' ? ' vs-segment__btn--active' : ''
                    }`}
                    onClick={() => {
                      setRole('SUPER_ADMIN')
                      setFieldErrors({})
                    }}
                  >
                    Platform Admin
                  </button>
                </div>
              </div>

              {role === 'SCHOOL_ADMIN' ? (
                <Input
                  label="School Code"
                  name="school_code"
                  required
                  value={schoolCode}
                  onChange={(e) => setSchoolCode(e.target.value)}
                  placeholder="e.g., SVM-PUNE"
                  error={fieldErrors.school_code}
                />
              ) : null}

              <Input
                label="Email Address"
                name="email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="admin@school.edu"
                autoComplete="email"
                error={fieldErrors.email}
              />

              <div className="vs-row-actions">
                <Button
                  type="submit"
                  variant="primary"
                  isLoading={submitting}
                  loadingLabel="Sending reset link..."
                >
                  <Icon name="mail" size={18} />
                  <span>Send Reset Link</span>
                </Button>
                <Link to="/reset-password" className="vs-btn vs-btn--secondary">
                  Have a Reset Token?
                </Link>
                <Link to="/login" className="vs-btn vs-btn--ghost">
                  Back to Sign In
                </Link>
              </div>
            </form>
          </div>
        </CardBody>
      </Card>
    </PublicAuthFrame>
  )
}
