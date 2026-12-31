// Calm shared frame for unauthenticated verification and password-recovery routes.

import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Icon } from '../ui'

interface PublicAuthFrameProps {
  children: ReactNode
  wide?: boolean
}

export function PublicAuthFrame({ children, wide = false }: PublicAuthFrameProps) {
  return (
    <div className="vs-auth-page">
      <a href="#main-content" className="vs-skip-link">
        Skip to main content
      </a>

      <header className="vs-auth-topbar">
        <Link to="/login" className="vs-auth-brand">
          <span className="vs-auth-brand__badge">
            <Icon name="shield" size={20} />
          </span>
          <span>
            <span className="vs-auth-brand__title">VidyaSetu</span>
            <span className="vs-auth-brand__sub">Admin Portal</span>
          </span>
        </Link>

        <div className="vs-status-pill">
          <span className="vs-status-pill__dot" aria-hidden="true" />
          <span>Session &amp; Audit Protected</span>
        </div>
      </header>

      <main
        id="main-content"
        tabIndex={-1}
        className={`vs-auth-single-main${wide ? ' vs-auth-single-main--wide' : ''}`}
      >
        {children}
      </main>

      <footer className="vs-auth-footer">
        <p>VidyaSetu · Trust Ledger</p>
        <p>All approvals, consents, and attendance actions are audit-logged.</p>
      </footer>
    </div>
  )
}
