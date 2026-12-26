// Authenticated SUPER_ADMIN platform landing workspace isolated from school student data.

import { useState } from 'react'
import { fetchCurrentPrincipal } from '../api/authApi'
import { ApiError } from '../api/client'
import { useAuth } from '../auth/useAuth'
import { Alert, Badge, Button, Card, CardBody, CardHeader, Icon } from '../components/ui'

export default function PlatformHomePage() {
  const { user } = useAuth()
  const [checkingMe, setCheckingMe] = useState(false)
  const [meStatus, setMeStatus] = useState<string | null>(null)
  const [meError, setMeError] = useState<string | null>(null)

  async function handleVerifySession() {
    setCheckingMe(true)
    setMeStatus(null)
    setMeError(null)
    try {
      const me = await fetchCurrentPrincipal()
      setMeStatus(`Verified platform operator ${me.user.full_name} (${me.user.role}).`)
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
        title="Platform Administrator Console"
        message="This console is isolated to platform governance (metadata and non-PII platform audit views). School approval queues and platform audit tables arrive in PR 4C."
      />

      {meStatus ? (
        <Alert variant="success" title="Live Session Active" message={meStatus} />
      ) : null}

      {meError ? <Alert variant="error" title="Session Check Failed" message={meError} /> : null}

      <Card>
        <CardHeader
          title="Platform Operator Session"
          subtitle="Authenticated via /api/v1/platform/auth/login with cookie-backed refresh."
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
              <span>Operator Name</span>
              <span>{user?.full_name ?? '—'}</span>
            </li>
            <li className="vs-kv-row">
              <span>Role</span>
              <Badge variant="accent">{user?.role ?? '—'}</Badge>
            </li>
            <li className="vs-kv-row">
              <span>Email</span>
              <span>{user?.email ?? '—'}</span>
            </li>
          </ul>
        </CardBody>
      </Card>
    </div>
  )
}
