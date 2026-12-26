// Self-service password reset completion page redeeming emailed 30-minute tokens.

import { useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { resetPasswordWithToken } from '../api/authApi'
import { ApiError, extractFieldErrors } from '../api/client'
import { PublicAuthFrame } from '../components/layout/PublicAuthFrame'
import { Alert, Button, Card, CardBody, CardHeader, Icon, Input } from '../components/ui'

export default function ResetPasswordPage() {
  const [searchParams] = useSearchParams()
  const [token, setToken] = useState(() => (searchParams.get('token') ?? '').trim())
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [completed, setCompleted] = useState(false)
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
    if (token.trim().length < 16) {
      localErrors.token = 'Enter a valid password reset token from your email.'
    }
    if (newPassword.length < 12) {
      localErrors.new_password = 'Administrator passwords must be at least 12 characters.'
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
      await resetPasswordWithToken({
        token: token.trim(),
        new_password: newPassword,
      })
      setCompleted(true)
      setNewPassword('')
      setConfirmPassword('')
    } catch (err) {
      if (err instanceof ApiError) {
        setFieldErrors(extractFieldErrors(err))
        setErrorMessage(err.message)
        setRequestId(err.requestId)
      } else {
        setErrorMessage('Unable to reset password right now. Try again shortly.')
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <PublicAuthFrame>
      <Card>
        <CardHeader
          title="Reset Password"
          subtitle="Set a new password. All existing sessions will be signed out immediately."
        />
        <CardBody>
          <div className="vs-stack">
            {completed ? (
              <>
                <Alert
                  variant="success"
                  title="Password Updated"
                  message="Your password has been updated and all prior sessions were revoked."
                />
                <div className="vs-row-actions">
                  <Link to="/login" className="vs-btn vs-btn--primary">
                    Sign In with New Password
                  </Link>
                </div>
              </>
            ) : (
              <>
                {errorMessage ? (
                  <Alert
                    variant="error"
                    title="Password Reset Failed"
                    message={errorMessage}
                    requestId={requestId}
                  />
                ) : null}

                <form className="vs-stack" onSubmit={(e) => void handleSubmit(e)} noValidate>
                  <Input
                    label="Reset Token"
                    name="token"
                    required
                    value={token}
                    onChange={(e) => setToken(e.target.value)}
                    placeholder="Paste password reset token"
                    error={fieldErrors.token}
                    autoComplete="off"
                  />

                  <Input
                    label="New Password"
                    name="new_password"
                    type="password"
                    required
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="Minimum 12 characters"
                    hint="Use at least 12 characters; avoid reusing recent passwords."
                    autoComplete="new-password"
                    error={fieldErrors.new_password}
                  />

                  <Input
                    label="Confirm New Password"
                    name="confirm_password"
                    type="password"
                    required
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="Re-enter your new password"
                    autoComplete="new-password"
                    error={fieldErrors.confirm_password}
                  />

                  <div className="vs-row-actions">
                    <Button
                      type="submit"
                      variant="primary"
                      isLoading={submitting}
                      loadingLabel="Updating password..."
                    >
                      <Icon name="lock" size={18} />
                      <span>Update Password</span>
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
