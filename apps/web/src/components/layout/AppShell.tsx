// Responsive admin workspace shell providing role-scoped navigation and account menu controls.

import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '../../auth/useAuth'
import { formatRoleLabel } from '../../utils/labels'
import { Badge, Button, Icon, Modal, type IconName } from '../ui'

export interface NavItem {
  to: string
  label: string
  icon: IconName
  exact?: boolean
}

const SCHOOL_ADMIN_NAV: readonly NavItem[] = [
  {
    to: '/',
    label: 'School Workspace',
    icon: 'dashboard',
    exact: true,
  },
  {
    to: '/attendance',
    label: 'Attendance',
    icon: 'attendance',
  },
  {
    to: '/academic-years',
    label: 'Academic Years',
    icon: 'calendar',
  },
  {
    to: '/calendar',
    label: 'Academic Calendar',
    icon: 'calendar',
  },
  {
    to: '/homework',
    label: 'Homework & Doubts',
    icon: 'bookOpen',
  },
  {
    to: '/exams',
    label: 'Exams & Question Bank',
    icon: 'clipboardCheck',
  },
  {
    to: '/classes',
    label: 'Classes & Sections',
    icon: 'classes',
  },
  {
    to: '/people',
    label: 'Students & Teachers',
    icon: 'users',
  },
  {
    to: '/fees',
    label: 'Fees & Receipts',
    icon: 'receipt',
  },
  {
    to: '/concerns',
    label: 'Concerns & Trust SLA',
    icon: 'lifeBuoy',
  },
  {
    to: '/audit-logs',
    label: 'Audit History',
    icon: 'audit',
  },
]

const PLATFORM_ADMIN_NAV: readonly NavItem[] = [
  {
    to: '/platform',
    label: 'Overview',
    icon: 'dashboard',
    exact: true,
  },
  {
    to: '/platform/schools',
    label: 'Schools',
    icon: 'building',
  },
  {
    to: '/platform/audit-logs',
    label: 'Audit History',
    icon: 'audit',
  },
]

interface AppShellProps {
  pageTitle: string
  children: ReactNode
}

export function AppShell({ pageTitle, children }: AppShellProps) {
  const [drawerOpen, setDrawerOpen] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)
  const [confirmSignOutAllOpen, setConfirmSignOutAllOpen] = useState(false)
  const [signingOut, setSigningOut] = useState(false)

  const sidebarId = useId()
  const menuId = useId()
  const menuContainerRef = useRef<HTMLDivElement>(null)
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

  useEffect(() => {
    if (!menuOpen) {
      return
    }
    function handlePointerDown(event: MouseEvent) {
      if (
        menuContainerRef.current &&
        event.target instanceof Node &&
        !menuContainerRef.current.contains(event.target)
      ) {
        setMenuOpen(false)
      }
    }
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setMenuOpen(false)
      }
    }
    document.addEventListener('mousedown', handlePointerDown)
    document.addEventListener('keydown', handleKeyDown)
    return () => {
      document.removeEventListener('mousedown', handlePointerDown)
      document.removeEventListener('keydown', handleKeyDown)
    }
  }, [menuOpen])

  const navItems = user?.role === 'SUPER_ADMIN' ? PLATFORM_ADMIN_NAV : SCHOOL_ADMIN_NAV
  const loginTarget = user?.role === 'SUPER_ADMIN' ? '/platform/login' : '/login'
  const roleLabel = formatRoleLabel(user?.role)

  async function handleSignOut() {
    setMenuOpen(false)
    setSigningOut(true)
    await signOut()
    setSigningOut(false)
    navigate(loginTarget, { replace: true })
  }

  async function handleConfirmSignOutAll() {
    setSigningOut(true)
    await signOutAll()
    setSigningOut(false)
    setConfirmSignOutAllOpen(false)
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
        <div className="vs-sidebar__inner">
          <div className="vs-sidebar__top">
            <div className="vs-sidebar__brand">
              <span className="vs-sidebar__brand-icon">
                <Icon name="shield" size={20} />
              </span>
              <div>
                <p className="vs-sidebar__brand-name">VidyaSetu</p>
                <p className="vs-sidebar__brand-sub">
                  {school ? `${school.name} (${school.code})` : 'Platform Administration'}
                </p>
              </div>
            </div>

            <nav className="vs-sidebar__nav">
              {navItems.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={Boolean(item.exact)}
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
          </div>

          <div className="vs-sidebar__footer">
            <p className="vs-sidebar__footer-label">{roleLabel}</p>
            <p className="vs-sidebar__footer-meta">VidyaSetu Portal</p>
          </div>
        </div>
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
              <div ref={menuContainerRef} className="vs-user-menu">
                <button
                  type="button"
                  className="vs-user-menu__trigger"
                  aria-haspopup="menu"
                  aria-expanded={menuOpen}
                  aria-controls={menuId}
                  disabled={signingOut}
                  onClick={() => setMenuOpen((prev) => !prev)}
                >
                  <Icon name="user" size={16} />
                  <span className="vs-user-chip__name">{user.full_name}</span>
                  <Badge variant="accent">{roleLabel}</Badge>
                  <Icon name="chevronDown" size={16} />
                </button>

                {menuOpen ? (
                  <div
                    id={menuId}
                    role="menu"
                    aria-label="Account menu"
                    className="vs-user-menu__dropdown"
                  >
                    <div className="vs-user-menu__meta">
                      <p className="vs-user-menu__name">{user.full_name}</p>
                      {user.email ? <p className="vs-user-menu__email">{user.email}</p> : null}
                    </div>
                    <button
                      type="button"
                      role="menuitem"
                      className="vs-user-menu__item"
                      disabled={signingOut}
                      onClick={() => void handleSignOut()}
                    >
                      <Icon name="logout" size={16} />
                      <span>Sign Out</span>
                    </button>
                    <button
                      type="button"
                      role="menuitem"
                      className="vs-user-menu__item vs-user-menu__item--danger"
                      disabled={signingOut}
                      onClick={() => {
                        setMenuOpen(false)
                        setConfirmSignOutAllOpen(true)
                      }}
                    >
                      <Icon name="warning" size={16} />
                      <span>Sign Out All Devices</span>
                    </button>
                  </div>
                ) : null}
              </div>
            ) : null}
          </div>
        </header>

        <main id="main-content" tabIndex={-1} className="vs-main">
          {children}
        </main>
      </div>

      <Modal
        isOpen={confirmSignOutAllOpen}
        title="Sign out on all devices?"
        onClose={() => {
          if (!signingOut) {
            setConfirmSignOutAllOpen(false)
          }
        }}
        footer={
          <>
            <Button
              variant="secondary"
              disabled={signingOut}
              onClick={() => setConfirmSignOutAllOpen(false)}
            >
              Cancel
            </Button>
            <Button
              variant="danger"
              isLoading={signingOut}
              loadingLabel="Signing out..."
              onClick={() => void handleConfirmSignOutAll()}
            >
              Confirm Sign Out All Devices
            </Button>
          </>
        }
      >
        <p className="vs-muted">
          This will sign out every active browser and device using your account. You will need to
          sign in again to continue.
        </p>
      </Modal>
    </div>
  )
}
