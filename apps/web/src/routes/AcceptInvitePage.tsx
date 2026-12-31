// Public invitation acceptance route setting profile name and password from emailed tokens.

import { useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { acceptOnboardingInvite } from '../api/authApi'
import { ApiError, extractFieldErrors } from '../api/client'
import { isAdminWebRole } from '../auth/redirect'
import { PublicAuthFrame } from '../components/layout/PublicAuthFrame'
import { Alert, Badge, Button, Card, CardBody, CardHeader, Icon, Input } from '../components/ui'
import type { AcceptInviteResponse } from '../types/auth'
import { formatRoleLabel } from '../utils/labels'

export default function AcceptInvitePage() {
  const [searchParams] = useSearchParams()
  const [token, setToken] = useState(() => (searchParams.get('token') ?? '').trim())
  const [fullName, setFullName] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [result, setResult] = useState<AcceptInviteResponse | null>(null)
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
    const cleanToken = token.trim()
    const cleanName = fullName.trim()

    if (cleanToken.length < 16) {
      localErrors.token = 'Enter a valid invitation token from your email.'
    }
    if (cleanName.length < 2) {
      localErrors.full_name = 'Enter your full name (at least 2 characters).'
    }
    if (newPassword.length < 8) {
      localErrors.new_password = 'Password must be at least 8 characters (12+ recommended for admins).'
    }
    if (confirmPassword !== newPassword) {
      localErrors.confirm_password = 'Passwords do not match.'
    }

    if (Object.keys(localErrors).length > 0) {
      setFieldErrors(localErrors)
      return
    }

    setSubmitting(true)
    try {
      const response = await acceptOnboardingInvite({
        token: cleanToken,
        full_name: cleanName,
        new_password: newPassword,
      })
      setResult(response)
      setNewPassword('')
      setConfirmPassword('')
    } catch (err) {
      if (err instanceof ApiError) {
        setFieldErrors(extractFieldErrors(err))
        setErrorMessage(err.message)
        setRequestId(err.requestId)
      } else {
        setErrorMessage('Unable to accept invitation right now. Try again shortly.')
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <PublicAuthFrame>
      <Card>
        <CardHeader
          title="Accept School Invitation"
          subtitle="Complete your profile name and set a password to activate your VidyaSetu account."
          actions={
            result ? <Badge variant="success">Activated</Badge> : <Badge variant="accent">Onboarding</Badge>
          }
        />
        <CardBody>
          <div className="vs-stack">
            {result ? (
              <>
                <Alert
                  variant="success"
                  title="Invitation Accepted"
                  message={
                    isAdminWebRole(result.role)
                      ? `Your ${formatRoleLabel(result.role)} account is ready. Sign in to the web portal with your school code.`
                      : `Your ${formatRoleLabel(result.role)} account is activated. Open the VidyaSetu mobile app on your phone to sign in.`
                  }
                />

                {!isAdminWebRole(result.role) ? (
                  <div className="vs-mobile-note" role="note">
                    <Icon name="smartphone" size={18} className="vs-mobile-note__icon" />
                    <span>
                      Teachers, parents, and students sign in through the VidyaSetu mobile app
                      using the password you just set.
                    </span>
                  </div>
                ) : null}

                <div className="vs-row-actions">
                  {isAdminWebRole(result.role) ? (
                    <Link to="/login" className="vs-btn vs-btn--primary">
                      Sign In to Portal
                    </Link>
                  ) : (
                    <Link to="/login" className="vs-btn vs-btn--secondary">
                      Return to Portal Home
                    </Link>
                  )}
                </div>
              </>
            ) : (
              <>
                {errorMessage ? (
                  <Alert
                    variant="error"
                    title="Could Not Activate Invitation"
                    message={errorMessage}
                    requestId={requestId}
                  />
                ) : null}

                <form className="vs-stack" onSubmit={(e) => void handleSubmit(e)} noValidate>
                  <Input
                    label="Invitation Token"
                    name="token"
                    required
                    value={token}
                    onChange={(e) => setToken(e.target.value)}
                    placeholder="Paste invitation token from email link"
                    error={fieldErrors.token}
                    autoComplete="off"
                  />

                  <Input
                    label="Full Name"
                    name="full_name"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Enter your full name"
                    error={fieldErrors.full_name}
                    autoComplete="name"
                  />

                  <Input
                    label="Create Password"
                    name="new_password"
                    type="password"
                    required
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="At least 8 characters (12+ for admins)"
                    autoComplete="new-password"
                    error={fieldErrors.new_password}
                  />

                  <Input
                    label="Confirm Password"
                    name="confirm_password"
                    type="password"
                    required
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="Re-enter password"
                    autoComplete="new-password"
                    error={fieldErrors.confirm_password}
                  />

                  <div className="vs-row-actions">
                    <Button
                      type="submit"
                      variant="primary"
                      isLoading={submitting}
                      loadingLabel="Activating account..."
                    >
                      <Icon name="check" size={18} />
                      <span>Activate Account</span>
                    </Button>
                    <Link to="/login" className="vs-btn vs-btn--ghost">
                      Back to Sign In
                    </Link>
                  </div>
                </form>
              </>
            )}
          </div>
        </CardBody>
      </Card>
    </PublicAuthFrame>
  )
}
