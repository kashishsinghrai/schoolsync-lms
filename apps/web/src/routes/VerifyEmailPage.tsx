// Public email verification route redeeming the 24-hour school admin token.

import { useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { verifySchoolAdminEmail } from '../api/authApi'
import { ApiError, extractFieldErrors } from '../api/client'
import { PublicAuthFrame } from '../components/layout/PublicAuthFrame'
import { Alert, Badge, Button, Card, CardBody, CardHeader, Icon, Input } from '../components/ui'
import type { VerifyEmailResponse } from '../types/auth'
import { formatSchoolStatusLabel } from '../utils/labels'

export default function VerifyEmailPage() {
  const [searchParams] = useSearchParams()
  const [token, setToken] = useState(() => (searchParams.get('token') ?? '').trim())
  const [submitting, setSubmitting] = useState(false)
  const [result, setResult] = useState<VerifyEmailResponse | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [tokenError, setTokenError] = useState<string | undefined>(undefined)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submitting) {
      return
    }

    setErrorMessage(null)
    setRequestId(null)
    setTokenError(undefined)

    const trimmed = token.trim()
    if (trimmed.length < 16) {
      setTokenError('Enter the verification token sent to your school admin email.')
      return
    }

    setSubmitting(true)
    try {
      const response = await verifySchoolAdminEmail(trimmed)
      setResult(response)
    } catch (err) {
      if (err instanceof ApiError) {
        const fields = extractFieldErrors(err)
        if (fields.token) {
          setTokenError(fields.token)
        }
        setErrorMessage(err.message)
        setRequestId(err.requestId)
      } else {
        setErrorMessage('Unable to verify email right now. Try again shortly.')
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <PublicAuthFrame>
      <Card>
        <CardHeader
          title="Verify School Admin Email"
          subtitle="Confirm the email address used when registering your school within 24 hours."
          actions={
            result ? <Badge variant="success">Verified</Badge> : <Badge variant="accent">Step 1 of 2</Badge>
          }
        />
        <CardBody>
          <div className="vs-stack">
            {result ? (
              <>
                <Alert
                  variant="success"
                  title="Email Verified"
                  message={`School registration is verified and currently ${formatSchoolStatusLabel(result.status).label.toLowerCase()}. Once a Platform Administrator approves your school, you can sign in to the School Admin portal.`}
                />
                <div className="vs-row-actions">
                  <Link to="/login" className="vs-btn vs-btn--primary">
                    Go to Sign In
                  </Link>
                </div>
              </>
            ) : (
              <>
                {errorMessage ? (
                  <Alert
                    variant="error"
                    title="Verification Failed"
                    message={errorMessage}
                    requestId={requestId}
                  />
                ) : null}

                <form className="vs-stack" onSubmit={(e) => void handleSubmit(e)} noValidate>
                  <Input
                    label="Verification Token"
                    name="token"
                    required
                    value={token}
                    onChange={(e) => setToken(e.target.value)}
                    placeholder="Paste verification token from email link"
                    hint="Email links pre-fill this token automatically. Click verify to complete."
                    error={tokenError}
                    autoComplete="off"
                  />

                  <div className="vs-row-actions">
                    <Button
                      type="submit"
                      variant="primary"
                      isLoading={submitting}
                      loadingLabel="Verifying email..."
                    >
                      <Icon name="mail" size={18} />
                      <span>Verify School Email</span>
                    </Button>
                    <Link to="/login" className="vs-btn vs-btn--secondary">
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
