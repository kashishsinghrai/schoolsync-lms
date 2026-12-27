// Authenticated School Admin landing workspace showing directory counts, account, and school summary.

import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ApiError } from '../api/client'
import {
  fetchSchoolDirectoryCounts,
  type SchoolDirectoryCounts,
} from '../api/schoolDirectoryApi'
import { useAuth } from '../auth/useAuth'
import { Alert, Badge, Card, CardBody, CardHeader, Icon, Skeleton } from '../components/ui'
import { formatCount, formatRoleLabel, formatSchoolStatusLabel } from '../utils/labels'

export default function SchoolAdminHomePage() {
  const { user, school } = useAuth()
  const statusMeta = formatSchoolStatusLabel(school?.status)
  const canLoadDirectoryCounts = school?.status === 'APPROVED'

  const [counts, setCounts] = useState<SchoolDirectoryCounts | null>(null)
  const [loadingCounts, setLoadingCounts] = useState(canLoadDirectoryCounts)
  const [countsError, setCountsError] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [reloadTick, setReloadTick] = useState(0)

  useEffect(() => {
    if (!canLoadDirectoryCounts) {
      return
    }
    let active = true
    const controller = new AbortController()

    fetchSchoolDirectoryCounts(controller.signal)
      .then((res) => {
        if (!active) {
          return
        }
        setCounts(res)
        setCountsError(null)
        setRequestId(null)
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        if (err instanceof ApiError) {
          setCountsError(err.message)
          setRequestId(err.requestId)
        } else {
          setCountsError('Could not load school directory counts right now.')
        }
      })
      .finally(() => {
        if (active) {
          setLoadingCounts(false)
        }
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [canLoadDirectoryCounts, reloadTick])

  function handleRetryCounts() {
    setLoadingCounts(true)
    setCountsError(null)
    setRequestId(null)
    setReloadTick((prev) => prev + 1)
  }

  return (
    <div className="vs-stack">
      {school && school.status !== 'APPROVED' ? (
        <Alert
          variant="warning"
          title="School registration status"
          message={`Your school registration is currently ${statusMeta.label.toLowerCase()}. Some features remain unavailable until your school is approved.`}
        />
      ) : null}

      {canLoadDirectoryCounts && countsError ? (
        <Alert
          variant="error"
          title="Could not load directory counts"
          message={countsError}
          requestId={requestId}
          onRetry={handleRetryCounts}
        />
      ) : null}

      {canLoadDirectoryCounts ? (
        loadingCounts && counts === null ? (
          <div className="vs-kpi-grid" aria-label="Loading directory counts">
            {[0, 1, 2].map((idx) => (
              <Card key={idx}>
                <CardBody>
                  <Skeleton lines={2} label="Loading school count" />
                </CardBody>
              </Card>
            ))}
          </div>
        ) : counts ? (
          <div className="vs-kpi-grid" aria-label="School directory summary">
            <Card>
              <CardBody>
                <div className="vs-kpi-card__top">
                  <p className="vs-kpi-card__label">Teachers</p>
                  <span className="vs-kpi-card__icon vs-kpi-icon--success">
                    <Icon name="users" size={18} />
                  </span>
                </div>
                <p className="vs-kpi-card__value tabular-nums">{counts.teachers}</p>
                <p className="vs-kpi-card__hint">
                  {formatCount(counts.teachers, 'teacher')} in directory
                </p>
              </CardBody>
            </Card>

            <Card>
              <CardBody>
                <div className="vs-kpi-card__top">
                  <p className="vs-kpi-card__label">Students</p>
                  <span className="vs-kpi-card__icon vs-kpi-icon--success">
                    <Icon name="classes" size={18} />
                  </span>
                </div>
                <p className="vs-kpi-card__value tabular-nums">{counts.students}</p>
                <p className="vs-kpi-card__hint">
                  {formatCount(counts.students, 'student')} in directory
                </p>
              </CardBody>
            </Card>

            <Card>
              <CardBody>
                <div className="vs-kpi-card__top">
                  <p className="vs-kpi-card__label">Parents</p>
                  <span className="vs-kpi-card__icon vs-kpi-icon--warning">
                    <Icon name="users" size={18} />
                  </span>
                </div>
                <p className="vs-kpi-card__value tabular-nums">{counts.parents}</p>
                <p className="vs-kpi-card__hint">
                  {formatCount(counts.parents, 'parent')} in directory
                </p>
              </CardBody>
            </Card>
          </div>
        ) : null
      ) : null}

      <div className="vs-grid-2">
        <Card>
          <CardHeader
            title="Your Account"
            subtitle="Signed-in administrator profile for this school."
            actions={<Badge variant="success">Active</Badge>}
          />
          <CardBody>
            <ul className="vs-kv-list">
              <li className="vs-kv-row">
                <span>Full Name</span>
                <span>{user?.full_name ?? '—'}</span>
              </li>
              <li className="vs-kv-row">
                <span>Role</span>
                <span>{formatRoleLabel(user?.role)}</span>
              </li>
              <li className="vs-kv-row">
                <span>Email</span>
                <span>{user?.email ?? 'Not set'}</span>
              </li>
            </ul>
          </CardBody>
        </Card>

        <Card>
          <CardHeader
            title="School Details"
            subtitle="Registered school information for your workspace."
            actions={<Badge variant={statusMeta.variant}>{statusMeta.label}</Badge>}
          />
          <CardBody>
            <div className="vs-stack">
              <ul className="vs-kv-list">
                <li className="vs-kv-row">
                  <span>School Name</span>
                  <span>{school?.name ?? '—'}</span>
                </li>
                <li className="vs-kv-row">
                  <span>School Code</span>
                  <span className="tabular-nums">{school?.code ?? '—'}</span>
                </li>
              </ul>

              {canLoadDirectoryCounts ? (
                <div className="vs-row-actions">
                  <Link to="/people" className="vs-btn vs-btn--primary">
                    Students &amp; Teachers
                  </Link>
                  <Link to="/classes" className="vs-btn vs-btn--secondary">
                    Classes &amp; Sections
                  </Link>
                  <Link to="/academic-years" className="vs-btn vs-btn--secondary">
                    Academic Years
                  </Link>
                  <Link to="/audit-logs" className="vs-btn vs-btn--secondary">
                    Audit History
                  </Link>
                </div>
              ) : null}
            </div>
          </CardBody>
        </Card>
      </div>
    </div>
  )
}
