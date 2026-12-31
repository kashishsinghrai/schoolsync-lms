// Client-side authentication and role guards; FastAPI remains the server-side authority.

import type { ReactNode } from 'react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { Alert, Button, Card, CardBody, CardHeader, Skeleton } from '../components/ui'
import type { UserRole } from '../types/auth'
import { formatRoleLabel } from '../utils/labels'
import { useAuth } from './useAuth'
import {
  defaultRouteForRole,
  isAdminWebRole,
  loginRouteForPath,
  sanitizeRedirectPath,
  scopeRedirectPathForRole,
} from './redirect'

function AuthBootScreen() {
  return (
    <div className="vs-auth-loading" aria-label="Restoring authenticated session">
      <Card>
        <CardBody>
          <Skeleton lines={4} label="Checking active session" />
        </CardBody>
      </Card>
    </div>
  )
}

export function RequireAuth({ children }: { children: ReactNode }) {
  const { status, user, manualSignOut } = useAuth()
  const location = useLocation()

  if (status === 'booting') {
    return <AuthBootScreen />
  }

  if (status !== 'authenticated' || !user) {
    const loginPath = loginRouteForPath(location.pathname)
    // Skip ?next restoration right after an explicit user sign-out so the next login starts cleanly.
    if (manualSignOut) {
      return <Navigate to={loginPath} replace />
    }
    const requestedPath = sanitizeRedirectPath(
      `${location.pathname}${location.search}`,
      '/',
    )
    return (
      <Navigate
        to={`${loginPath}?next=${encodeURIComponent(requestedPath)}`}
        replace
      />
    )
  }

  return <>{children}</>
}

interface RequireRoleProps {
  allowedRoles: readonly UserRole[]
  children: ReactNode
}

export function RequireRole({ allowedRoles, children }: RequireRoleProps) {
  const { status, user, signOut } = useAuth()

  if (status === 'booting') {
    return <AuthBootScreen />
  }

  if (!user) {
    return null
  }

  if (!isAdminWebRole(user.role)) {
    return (
      <div className="vs-boundary-fallback">
        <Card>
          <CardHeader
            title="Mobile App Required"
            subtitle="The web workspace is reserved for School Administrators and Platform Administrators."
          />
          <CardBody>
            <div className="vs-stack">
              <Alert
                variant="warning"
                title="Use the VidyaSetu Mobile App"
                message={`Your account is registered as ${formatRoleLabel(user.role)}. Teachers, parents, and students sign in through the mobile app.`}
              />
              <div>
                <Button variant="secondary" onClick={() => void signOut()}>
                  Sign Out
                </Button>
              </div>
            </div>
          </CardBody>
        </Card>
      </div>
    )
  }

  if (!allowedRoles.includes(user.role)) {
    const targetHome = defaultRouteForRole(user.role)
    return (
      <div className="vs-boundary-fallback">
        <Card>
          <CardHeader
            title="Access Restricted"
            subtitle="This console section belongs to a different administrative role."
          />
          <CardBody>
            <div className="vs-stack">
              <Alert
                variant="error"
                title="Insufficient Role Permissions"
                message={`You are signed in as ${formatRoleLabel(user.role)} and do not have access to this workspace.`}
              />
              <div className="vs-row-actions">
                <Link to={targetHome} className="vs-btn vs-btn--primary">
                  Go to Your Workspace
                </Link>
                <Button variant="secondary" onClick={() => void signOut()}>
                  Sign Out
                </Button>
              </div>
            </div>
          </CardBody>
        </Card>
      </div>
    )
  }

  return <>{children}</>
}

export function RedirectIfAuthenticated({ children }: { children: ReactNode }) {
  const { status, user } = useAuth()
  const location = useLocation()

  if (status === 'booting') {
    return <AuthBootScreen />
  }

  if (status === 'authenticated' && user) {
    const search = new URLSearchParams(location.search)
    const safeTarget = scopeRedirectPathForRole(search.get('next'), user.role)
    return <Navigate to={safeTarget} replace />
  }

  return <>{children}</>
}
