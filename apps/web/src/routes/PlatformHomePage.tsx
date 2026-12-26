// Platform administration overview displaying live school counts and the 5 oldest pending schools.

import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ApiError } from '../api/client'
import { fetchPlatformSchools } from '../api/platformApi'
import {
  SchoolActionModal,
  type SchoolActionMode,
} from '../components/platform/SchoolActionModals'
import {
  Alert,
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  EmptyState,
  Icon,
  Skeleton,
  Table,
  type TableColumn,
} from '../components/ui'
import type { PlatformSchoolSummary } from '../types/platform'
import { formatSchoolLocation, formatShortDate } from '../utils/labels'

interface OverviewCounts {
  pending: number
  approved: number
  suspended: number
}

export default function PlatformHomePage() {
  const [counts, setCounts] = useState<OverviewCounts | null>(null)
  const [pendingSchools, setPendingSchools] = useState<PlatformSchoolSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [reloadTick, setReloadTick] = useState(0)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [bannerMessage, setBannerMessage] = useState<string | null>(null)

  const [selectedSchool, setSelectedSchool] = useState<PlatformSchoolSummary | null>(null)
  const [actionMode, setActionMode] = useState<SchoolActionMode | null>(null)

  useEffect(() => {
    let active = true
    const controller = new AbortController()

    Promise.all([
      fetchPlatformSchools({
        status: 'PENDING_APPROVAL',
        sort: 'oldest',
        limit: 5,
        offset: 0,
        signal: controller.signal,
      }),
      fetchPlatformSchools({
        status: 'APPROVED',
        limit: 1,
        offset: 0,
        signal: controller.signal,
      }),
      fetchPlatformSchools({
        status: 'SUSPENDED',
        limit: 1,
        offset: 0,
        signal: controller.signal,
      }),
    ])
      .then(([pendingRes, approvedRes, suspendedRes]) => {
        if (!active) {
          return
        }
        setCounts({
          pending: pendingRes.total,
          approved: approvedRes.total,
          suspended: suspendedRes.total,
        })
        setPendingSchools(pendingRes.items)
        setErrorMessage(null)
        setRequestId(null)
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        if (err instanceof ApiError) {
          setErrorMessage(err.message)
          setRequestId(err.requestId)
        } else {
          setErrorMessage('Could not load platform overview. Please try again.')
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false)
        }
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [reloadTick])

  function triggerReload() {
    setLoading(true)
    setErrorMessage(null)
    setRequestId(null)
    setReloadTick((prev) => prev + 1)
  }

  function openModal(school: PlatformSchoolSummary, mode: SchoolActionMode) {
    setSelectedSchool(school)
    setActionMode(mode)
  }

  function closeModal() {
    setSelectedSchool(null)
    setActionMode(null)
  }

  function handleActionCompleted(_updated: PlatformSchoolSummary, message: string) {
    closeModal()
    setBannerMessage(message)
    triggerReload()
  }

  const pendingColumns: readonly TableColumn<PlatformSchoolSummary>[] = [
    {
      key: 'school',
      header: 'School',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">{row.name}</span>
          <span className="vs-cell-sub tabular-nums">{row.code}</span>
        </div>
      ),
    },
    {
      key: 'location',
      header: 'Location',
      render: (row) => <span className="vs-cell-sub">{formatSchoolLocation(row)}</span>,
    },
    {
      key: 'verification',
      header: 'Status',
      noWrap: true,
      render: (row) => (
        <div className="vs-cell-stack">
          {row.admin_email_verified ? (
            <Badge variant="success">Verified</Badge>
          ) : row.verification_expired ? (
            <Badge variant="error">Expired</Badge>
          ) : (
            <Badge variant="warning">Unverified</Badge>
          )}
          {!row.admin_email_verified && !row.verification_expired ? (
            <span className="vs-cell-sub vs-nowrap">Verification note needed</span>
          ) : null}
        </div>
      ),
    },
    {
      key: 'registered',
      header: 'Registered',
      noWrap: true,
      render: (row) => <span className="tabular-nums">{formatShortDate(row.created_at)}</span>,
    },
    {
      key: 'actions',
      header: 'Actions',
      noWrap: true,
      render: (row) => (
        <div className="vs-row-actions">
          {!row.verification_expired ? (
            <Button variant="outlinePrimary" onClick={() => openModal(row, 'approve')}>
              {row.admin_email_verified ? 'Approve' : 'Review'}
            </Button>
          ) : null}
          <Button variant="outlineDanger" onClick={() => openModal(row, 'reject')}>
            Reject
          </Button>
        </div>
      ),
    },
  ]

  return (
    <div className="vs-stack">
      {bannerMessage ? (
        <Alert variant="success" title="School updated" message={bannerMessage} />
      ) : null}

      {errorMessage ? (
        <Alert
          variant="error"
          title="Could not load overview"
          message={errorMessage}
          requestId={requestId}
          onRetry={triggerReload}
        />
      ) : null}

      {loading && counts === null ? (
        <div className="vs-kpi-grid" aria-label="Loading school counts">
          {[0, 1, 2].map((idx) => (
            <Card key={idx}>
              <CardBody>
                <Skeleton lines={2} label="Loading school count" />
              </CardBody>
            </Card>
          ))}
        </div>
      ) : counts ? (
        <div className="vs-kpi-grid" aria-label="School registration summary">
          <Link to="/platform/schools?status=PENDING_APPROVAL" className="vs-kpi-card">
            <div className="vs-kpi-card__top">
              <p className="vs-kpi-card__label">Pending Approval</p>
              <span className="vs-kpi-card__icon vs-kpi-icon--warning">
                <Icon name="warning" size={18} />
              </span>
            </div>
            <p className="vs-kpi-card__value tabular-nums">{counts.pending}</p>
            <p className="vs-kpi-card__hint">Waiting for review</p>
          </Link>

          <Link to="/platform/schools?status=APPROVED" className="vs-kpi-card">
            <div className="vs-kpi-card__top">
              <p className="vs-kpi-card__label">Approved Schools</p>
              <span className="vs-kpi-card__icon vs-kpi-icon--success">
                <Icon name="check" size={18} />
              </span>
            </div>
            <p className="vs-kpi-card__value tabular-nums">{counts.approved}</p>
            <p className="vs-kpi-card__hint">Active on platform</p>
          </Link>

          <Link to="/platform/schools?status=SUSPENDED" className="vs-kpi-card">
            <div className="vs-kpi-card__top">
              <p className="vs-kpi-card__label">Suspended Schools</p>
              <span className="vs-kpi-card__icon vs-kpi-icon--error">
                <Icon name="error" size={18} />
              </span>
            </div>
            <p className="vs-kpi-card__value tabular-nums">{counts.suspended}</p>
            <p className="vs-kpi-card__hint">Access paused</p>
          </Link>
        </div>
      ) : null}

      <Card>
        <CardHeader
          title="Oldest Pending Approvals"
          subtitle="Showing up to 5 schools waiting longest for review."
          actions={
            <div className="vs-row-actions">
              <Button
                variant="secondary"
                isLoading={loading}
                loadingLabel="Refreshing..."
                onClick={triggerReload}
              >
                <Icon name="refresh" size={16} />
                <span>Refresh</span>
              </Button>
              <Link to="/platform/schools?status=PENDING_APPROVAL" className="vs-btn vs-btn--secondary">
                All Pending
              </Link>
              <Link to="/platform/schools" className="vs-btn vs-btn--secondary">
                All Schools
              </Link>
            </div>
          }
        />
        <CardBody>
          {loading ? (
            <Skeleton lines={4} label="Loading pending schools" />
          ) : errorMessage && pendingSchools.length === 0 ? null : pendingSchools.length === 0 ? (
            <EmptyState
              icon="check"
              title="No schools waiting for approval"
              description="All school registration requests have been reviewed."
              action={
                <Link to="/platform/schools" className="vs-btn vs-btn--secondary">
                  View All Schools
                </Link>
              }
            />
          ) : (
            <div className="vs-stack">
              <Table
                caption="Oldest schools awaiting platform approval"
                columns={pendingColumns}
                rows={pendingSchools}
                getRowKey={(row) => row.id}
              />
              {counts && counts.pending > pendingSchools.length ? (
                <p className="vs-muted tabular-nums">
                  Showing the {pendingSchools.length} oldest of {counts.pending} pending schools.{' '}
                  <Link to="/platform/schools?status=PENDING_APPROVAL" className="vs-link">
                    View all pending schools
                  </Link>
                </p>
              ) : null}
            </div>
          )}
        </CardBody>
      </Card>

      <SchoolActionModal
        school={selectedSchool}
        mode={actionMode}
        onClose={closeModal}
        onCompleted={handleActionCompleted}
      />
    </div>
  )
}
