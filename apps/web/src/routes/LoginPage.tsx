// Stitch-aligned login screen supporting School Admin and Platform Admin web authentication.

import { useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { ApiError, extractFieldErrors } from '../api/client'
import { useAuth } from '../auth/useAuth'
import {
  isNextCompatibleWithPortal,
  scopeRedirectPathForRole,
} from '../auth/redirect'
import { Alert, Button, Icon, Input } from '../components/ui'
import type { IdentifierType } from '../types/auth'

type WebPortalRole = 'SCHOOL_ADMIN' | 'SUPER_ADMIN'

interface LoginPageProps {
  defaultPortal?: WebPortalRole
}

function formatLoginErrorMessage(err: ApiError): string {
  if (err.code === 'RATE_LIMITED' && err.retryAfterSeconds) {
    return `${err.message} Retry after ${err.retryAfterSeconds} seconds.`
  }
  return err.message
}

export default function LoginPage({ defaultPortal = 'SCHOOL_ADMIN' }: LoginPageProps) {
  const [portal, setPortal] = useState<WebPortalRole>(defaultPortal)
  const [schoolCode, setSchoolCode] = useState('')
  const [identifierType, setIdentifierType] = useState<IdentifierType>('email')
  const [identifier, setIdentifier] = useState('')
  const [platformEmail, setPlatformEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})

  const { signInSchoolAdmin, signInPlatformAdmin, sessionNotice, clearNotice } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()

  function handlePortalSwitch(nextPortal: WebPortalRole) {
    setPortal(nextPortal)
    setFormError(null)
    setRequestId(null)
    setFieldErrors({})
    const search = new URLSearchParams(location.search)
    const nextParam = search.get('next')
    if (nextParam && !isNextCompatibleWithPortal(nextParam, nextPortal)) {
      search.delete('next')
      const cleaned = search.toString()
      navigate(`${location.pathname}${cleaned ? `?${cleaned}` : ''}`, { replace: true })
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submitting) {
      return
    }

    clearNotice()
    setFormError(null)
    setRequestId(null)
    setFieldErrors({})

    const localErrors: Record<string, string> = {}
    if (portal === 'SCHOOL_ADMIN') {
      if (!schoolCode.trim()) {
        localErrors.school_code = 'School code is required.'
      }
      if (!identifier.trim()) {
        localErrors.identifier =
          identifierType === 'email'
            ? 'Admin email address is required.'
            : 'Admin phone number is required.'
      }
    } else if (!platformEmail.trim()) {
      localErrors.email = 'Platform administrator email is required.'
    }

    if (!password) {
      localErrors.password = 'Password is required.'
    }

    if (Object.keys(localErrors).length > 0) {
      setFieldErrors(localErrors)
      return
    }

    setSubmitting(true)
    try {
      const signedInUser =
        portal === 'SCHOOL_ADMIN'
          ? await signInSchoolAdmin({
              school_code: schoolCode.trim().toUpperCase(),
              role: 'SCHOOL_ADMIN',
              identifier_type: identifierType,
              identifier: identifier.trim(),
              password,
            })
          : await signInPlatformAdmin({
              email: platformEmail.trim().toLowerCase(),
              password,
            })

      const search = new URLSearchParams(location.search)
      const scopedTarget = scopeRedirectPathForRole(search.get('next'), signedInUser.role)
      navigate(scopedTarget, { replace: true })
    } catch (err) {
      if (err instanceof ApiError) {
        setFieldErrors(extractFieldErrors(err))
        setFormError(formatLoginErrorMessage(err))
        setRequestId(err.requestId)
      } else {
        setFormError('Unable to reach authentication service. Check connection and try again.')
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="vs-auth-page">
      <a href="#main-content" className="vs-skip-link">
        Skip to main content
      </a>

      <header className="vs-auth-topbar">
        <div className="vs-auth-brand">
          <span className="vs-auth-brand__badge">
            <Icon name="shield" size={20} />
          </span>
          <div>
            <p className="vs-auth-brand__title">VidyaSetu</p>
            <p className="vs-auth-brand__sub">Admin Console</p>
          </div>
        </div>

        <div className="vs-status-pill">
          <span className="vs-status-pill__dot" aria-hidden="true" />
          <span>Session &amp; Audit Protected</span>
        </div>
      </header>

      <main id="main-content" tabIndex={-1} className="vs-login-card">
        <section className="vs-login-aside" aria-label="School portal trust overview">
          <div className="vs-stack">
            <span className="vs-promise-pill">
              <Icon name="shield" size={16} />
              <span>Trust-First Admin Portal</span>
            </span>
            <h1 className="vs-login-headline">
              Every school record backed by verified proof.
            </h1>
            <p className="vs-login-lead">
              Manage school onboarding, academic setup, guardian consents, and daily attendance
              audits in one calm administrative workspace.
            </p>
          </div>

          <ul className="vs-promise-list">
            <li className="vs-promise-list__item">
              <Icon name="check" size={20} className="vs-promise-list__icon" />
              <span>Separate workspaces for school and platform administrators</span>
            </li>
            <li className="vs-promise-list__item">
              <Icon name="check" size={20} className="vs-promise-list__icon" />
              <span>Protected sign-in and account security across devices</span>
            </li>
            <li className="vs-promise-list__item">
              <Icon name="check" size={20} className="vs-promise-list__icon" />
              <span>Complete activity records for approvals, consents, and attendance</span>
            </li>
          </ul>
        </section>

        <div className="vs-login-body">
          <section className="vs-stack" aria-labelledby="portal-role-heading">
            <h2 id="portal-role-heading" className="vs-section-heading">
              Choose admin portal to sign in
            </h2>

            <div
              className="vs-role-grid"
              role="radiogroup"
              aria-label="Select administrator portal"
            >
              <button
                type="button"
                role="radio"
                aria-checked={portal === 'SCHOOL_ADMIN'}
                onClick={() => handlePortalSwitch('SCHOOL_ADMIN')}
                className={`vs-role-card${portal === 'SCHOOL_ADMIN' ? ' vs-role-card--active' : ''}`}
              >
                <span className="vs-role-card__icon">
                  <Icon name="building" size={20} />
                </span>
                <span className="vs-role-card__text">
                  <span className="vs-role-card__title">School Admin</span>
                  <span className="vs-role-card__sub">Setup, consents &amp; attendance</span>
                </span>
                <Icon
                  name={portal === 'SCHOOL_ADMIN' ? 'check' : 'info'}
                  size={20}
                  className="vs-role-card__state"
                />
              </button>

              <button
                type="button"
                role="radio"
                aria-checked={portal === 'SUPER_ADMIN'}
                onClick={() => handlePortalSwitch('SUPER_ADMIN')}
                className={`vs-role-card${portal === 'SUPER_ADMIN' ? ' vs-role-card--active' : ''}`}
              >
                <span className="vs-role-card__icon">
                  <Icon name="shield" size={20} />
                </span>
                <span className="vs-role-card__text">
                  <span className="vs-role-card__title">Platform Admin</span>
                  <span className="vs-role-card__sub">Approvals &amp; platform audit</span>
                </span>
                <Icon
                  name={portal === 'SUPER_ADMIN' ? 'check' : 'info'}
                  size={20}
                  className="vs-role-card__state"
                />
              </button>
            </div>

            <div className="vs-mobile-note" role="note">
              <Icon name="smartphone" size={18} className="vs-mobile-note__icon" />
              <span>
                Teachers, parents, and students sign in through the VidyaSetu mobile app.
              </span>
            </div>
          </section>

          <section className="vs-credential-box" aria-label="Sign in credentials">
            <div className="vs-credential-box__header">
              <h3 className="vs-credential-box__title">
                {portal === 'SCHOOL_ADMIN' ? 'School Admin Sign In' : 'Platform Admin Sign In'}
              </h3>
              <span className="vs-secure-tag">
                <Icon name="lock" size={14} />
                <span>Secure Login</span>
              </span>
            </div>

            {sessionNotice ? (
              <Alert variant="info" title="Session Notice" message={sessionNotice} />
            ) : null}

            {formError ? (
              <Alert
                variant="error"
                title="Sign In Failed"
                message={formError}
                requestId={requestId}
              />
            ) : null}

            <form className="vs-stack" onSubmit={(e) => void handleSubmit(e)} noValidate>
              {portal === 'SCHOOL_ADMIN' ? (
                <>
                  <Input
                    label="School Code"
                    name="school_code"
                    required
                    value={schoolCode}
                    onChange={(e) => setSchoolCode(e.target.value)}
                    placeholder="e.g., SVM-PUNE"
                    hint="Short school code provided when your school registered."
                    error={fieldErrors.school_code}
                    autoComplete="organization"
                  />

                  <div className="vs-field">
                    <span className="vs-field__label">Sign In Identifier</span>
                    <div className="vs-segment" role="group" aria-label="Identifier type">
                      <button
                        type="button"
                        aria-pressed={identifierType === 'email'}
                        className={`vs-segment__btn${
                          identifierType === 'email' ? ' vs-segment__btn--active' : ''
                        }`}
                        onClick={() => {
                          setIdentifierType('email')
                          setIdentifier('')
                          setFieldErrors({})
                        }}
                      >
                        Email
                      </button>
                      <button
                        type="button"
                        aria-pressed={identifierType === 'phone'}
                        className={`vs-segment__btn${
                          identifierType === 'phone' ? ' vs-segment__btn--active' : ''
                        }`}
                        onClick={() => {
                          setIdentifierType('phone')
                          setIdentifier('')
                          setFieldErrors({})
                        }}
                      >
                        Phone
                      </button>
                    </div>
                  </div>

                  <Input
                    label={identifierType === 'email' ? 'Admin Email' : 'Admin Phone'}
                    name="identifier"
                    type={identifierType === 'email' ? 'email' : 'tel'}
                    required
                    value={identifier}
                    onChange={(e) => setIdentifier(e.target.value)}
                    placeholder={
                      identifierType === 'email' ? 'principal@school.edu' : '+919876543210'
                    }
                    autoComplete={identifierType === 'email' ? 'username' : 'tel'}
                    error={fieldErrors.identifier}
                  />
                </>
              ) : (
                <Input
                  label="Platform Admin Email"
                  name="email"
                  type="email"
                  required
                  value={platformEmail}
                  onChange={(e) => setPlatformEmail(e.target.value)}
                  placeholder="ops@schoolsync.org"
                  autoComplete="username"
                  error={fieldErrors.email}
                />
              )}

              <div className="vs-password-wrap">
                <Input
                  label="Password"
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  autoComplete="current-password"
                  error={fieldErrors.password}
                />
                <Button
                  variant="ghost"
                  className="vs-password-toggle"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  onClick={() => setShowPassword((prev) => !prev)}
                >
                  <Icon name={showPassword ? 'eyeOff' : 'eye'} size={18} />
                </Button>
              </div>

              <div className="vs-login-links">
                <Link to="/register-school" className="vs-link">
                  Register school
                </Link>
                <Link to="/verify-email" className="vs-link">
                  Verify school email
                </Link>
                <Link to="/accept-invite" className="vs-link">
                  Accept invite
                </Link>
                <Link to="/forgot-password" className="vs-link">
                  Forgot password?
                </Link>
              </div>

              <Button
                type="submit"
                variant="primary"
                className="vs-btn--full"
                isLoading={submitting}
                loadingLabel="Signing in..."
              >
                <span>Sign In to Portal</span>
                <Icon name="arrowRight" size={18} />
              </Button>
            </form>
          </section>
        </div>
      </main>

      <footer className="vs-auth-footer">
        <p>VidyaSetu · Trust Ledger</p>
        <p>All approvals, consents, and attendance actions are audit-logged.</p>
      </footer>
    </div>
  )
}
