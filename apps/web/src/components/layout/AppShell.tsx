// Responsive admin workspace shell providing keyboard skip navigation and accessible drawer controls.

import { useEffect, useId, useState, type ReactNode } from 'react'
import { NavLink } from 'react-router-dom'
import { Badge, Button, Icon, type IconName } from '../ui'

export interface NavItem {
  to: string
  label: string
  icon: IconName
}

const ADMIN_NAV_ITEMS: readonly NavItem[] = [
  {
    to: '/',
    label: 'Workspace Overview',
    icon: 'dashboard',
  },
]

interface AppShellProps {
  pageTitle: string
  children: ReactNode
}

export function AppShell({ pageTitle, children }: AppShellProps) {
  const [drawerOpen, setDrawerOpen] = useState(false)
  const sidebarId = useId()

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
            <p className="vs-sidebar__brand-name">SchoolSync</p>
            <p className="vs-sidebar__brand-sub">Admin Console</p>
          </div>
        </div>

        <nav className="vs-sidebar__nav">
          {ADMIN_NAV_ITEMS.map((item) => (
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
          <Badge variant="accent">PR 4A Foundation</Badge>
        </header>

        <main id="main-content" tabIndex={-1} className="vs-main">
          {children}
        </main>
      </div>
    </div>
  )
}
