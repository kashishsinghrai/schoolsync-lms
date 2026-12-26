// Responsive admin workspace shell providing role-scoped nav, identity header, and sign out controls.

import { useEffect, useId, useState, type ReactNode } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '../../auth/useAuth'
import { Badge, Button, Icon, type IconName } from '../ui'

export interface NavItem {
  to: string
  label: string
  icon: IconName
}

const SCHOOL_ADMIN_NAV: readonly NavItem[] = [
  {
    to: '/',
    label: 'School Workspace',
    icon: 'dashboard',
  },
]

const PLATFORM_ADMIN_NAV: readonly NavItem[] = [
  {
    to: '/platform',
    label: 'Platform Console',
    icon: 'shield',
  },
]

interface AppShellProps {
  pageTitle: string
  children: ReactNode
}

export function AppShell({ pageTitle, children }: AppShellProps) {
  const [drawerOpen, setDrawerOpen] = useState(false)
  const [signingOut, setSigningOut] = useState(false)
  const sidebarId = useId()
  const navigate = useNavigate()
  const { user, school, signOut, signOutAll } = useAuth()

  useEffect(() => {
    if (!drawerOpen) {
      return
    }
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setDrawerOpen(false)
      }
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => {
      document.removeEventListener('keydown', handleKeyDown)
    }
  }, [drawerOpen])

  const navItems = user?.role === 'SUPER_ADMIN' ? PLATFORM_ADMIN_NAV : SCHOOL_ADMIN_NAV
  const loginTarget = user?.role === 'SUPER_ADMIN' ? '/platform/login' : '/login'
  const roleLabel = user?.role === 'SUPER_ADMIN' ? 'Platform Admin' : 'School Admin'

  async function handleSignOut() {
    setSigningOut(true)
    await signOut()
    setSigningOut(false)
    navigate(loginTarget, { replace: true })
  }

  async function handleSignOutAll() {
    setSigningOut(true)
    await signOutAll()
    setSigningOut(false)
    navigate(loginTarget, { replace: true })
  }

  return (
    <div className="vs-shell">
      <a href="#main-content" className="vs-skip-link">
        Skip to main content
      </a>

      {drawerOpen ? (
        <div
          className="vs-backdrop"
          aria-hidden="true"
          onClick={() => setDrawerOpen(false)}
        />
      ) : null}

      <aside
        id={sidebarId}
        aria-label="Primary administration navigation"
        className={`vs-sidebar${drawerOpen ? ' vs-sidebar--open' : ''}`}
      >
        <div className="vs-sidebar__brand">
          <span className="vs-sidebar__brand-icon">
            <Icon name="shield" size={20} />
          </span>
          <div>
            <p className="vs-sidebar__brand-name">VidyaSetu</p>
            <p className="vs-sidebar__brand-sub">
              {school ? `${school.name} (${school.code})` : 'SchoolSync Platform'}
            </p>
          </div>
        </div>

        <nav className="vs-sidebar__nav">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end
              onClick={() => setDrawerOpen(false)}
              className={({ isActive }) =>
                `vs-nav-link${isActive ? ' vs-nav-link--active' : ''}`
              }
            >
              <Icon name={item.icon} size={18} />
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>
      </aside>

      <div className="vs-shell__body">
        <header className="vs-topbar">
          <div className="vs-topbar__left">
            <Button
              variant="ghost"
              className="vs-menu-btn"
              aria-label={drawerOpen ? 'Close navigation menu' : 'Open navigation menu'}
              aria-expanded={drawerOpen}
              aria-controls={sidebarId}
              onClick={() => setDrawerOpen((prev) => !prev)}
            >
              <Icon name={drawerOpen ? 'close' : 'menu'} size={20} />
            </Button>
            <h1 className="vs-topbar__title">{pageTitle}</h1>
          </div>

          <div className="vs-topbar__actions">
            {user ? (
              <div className="vs-user-chip">
                <span className="vs-user-chip__name">{user.full_name}</span>
                <Badge variant="accent">{roleLabel}</Badge>
              </div>
            ) : null}
            <Button
              variant="secondary"
              disabled={signingOut}
              onClick={() => void handleSignOut()}
            >
              <Icon name="logout" size={16} />
              <span>Sign Out</span>
            </Button>
            <Button
              variant="ghost"
              disabled={signingOut}
              onClick={() => void handleSignOutAll()}
            >
              Sign Out All
            </Button>
          </div>
        </header>

        <main id="main-content" tabIndex={-1} className="vs-main">
          {children}
        </main>
      </div>
    </div>
  )
}
