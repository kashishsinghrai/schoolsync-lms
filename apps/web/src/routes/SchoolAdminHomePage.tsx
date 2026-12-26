// Authenticated School Admin landing workspace backed by live /auth/me session state.

import { useState } from 'react'
import { fetchCurrentPrincipal } from '../api/authApi'
import { ApiError } from '../api/client'
import { useAuth } from '../auth/useAuth'
import { Alert, Badge, Button, Card, CardBody, CardHeader, Icon } from '../components/ui'

export default function SchoolAdminHomePage() {
  const { user, school } = useAuth()
  const [checkingMe, setCheckingMe] = useState(false)
  const [meStatus, setMeStatus] = useState<string | null>(null)
  const [meError, setMeError] = useState<string | null>(null)

  async function handleVerifySession() {
    setCheckingMe(true)
    setMeStatus(null)
    setMeError(null)
    try {
      const me = await fetchCurrentPrincipal()
      setMeStatus(
        `Verified session for ${me.user.full_name} (${me.user.role})${me.school ? ` at ${me.school.code}` : ''}.`,
      )
    } catch (err) {
      setMeError(
        err instanceof ApiError ? err.message : 'Unable to verify session with API server.',
      )
    } finally {
      setCheckingMe(false)
    }
  }

  return (
    <div className="vs-stack">
      <Alert
        variant="info"
        title="School Admin Workspace"
        message="You are signed in with in-memory access tokens and CSRF-protected cookie session refresh. Academic setup, onboarding, consents, and daily attendance views will populate here in PR 4D–4F."
      />

      {meStatus ? (
        <Alert variant="success" title="Live Session Active" message={meStatus} />
      ) : null}

      {meError ? <Alert variant="error" title="Session Check Failed" message={meError} /> : null}

      <div className="vs-grid-2">
        <Card>
          <CardHeader
            title="Authenticated Principal"
            subtitle="Resolved directly from the FastAPI authentication service."
            actions={<Badge variant="success">Authenticated</Badge>}
          />
          <CardBody>
            <ul className="vs-kv-list">
              <li className="vs-kv-row">
                <span>Full Name</span>
                <span>{user?.full_name ?? '—'}</span>
              </li>
              <li className="vs-kv-row">
                <span>Role</span>
                <span>{user?.role ?? '—'}</span>
              </li>
              <li className="vs-kv-row">
                <span>Email</span>
                <span>{user?.email ?? '—'}</span>
              </li>
            </ul>
          </CardBody>
        </Card>

        <Card>
          <CardHeader
            title="School Tenant"
            subtitle="Server-enforced school isolation scope for all admin actions."
            actions={
              <Button
                variant="secondary"
                isLoading={checkingMe}
                loadingLabel="Verifying..."
                onClick={() => void handleVerifySession()}
              >
                <Icon name="refresh" size={16} />
                <span>Verify Session</span>
              </Button>
            }
          />
          <CardBody>
            <ul className="vs-kv-list">
              <li className="vs-kv-row">
                <span>School Name</span>
                <span>{school?.name ?? '—'}</span>
              </li>
              <li className="vs-kv-row">
                <span>School Code</span>
                <span className="tabular-nums">{school?.code ?? '—'}</span>
              </li>
              <li className="vs-kv-row">
                <span>Approval Status</span>
                <Badge variant={school?.status === 'APPROVED' ? 'success' : 'warning'}>
                  {school?.status ?? '—'}
                </Badge>
              </li>
            </ul>
          </CardBody>
        </Card>
      </div>
    </div>
  )
}
