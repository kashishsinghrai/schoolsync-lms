// Platform Schools directory supporting status filters, pagination, and review workflows.

import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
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
import type { SchoolStatus } from '../types/auth'
import type { PlatformSchoolSummary } from '../types/platform'
import {
  formatSchoolLocation,
  formatSchoolStatusLabel,
  formatShortDate,
} from '../utils/labels'

const PAGE_LIMIT = 20

const STATUS_FILTERS: readonly { label: string; value: SchoolStatus | 'ALL' }[] = [
  { label: 'All Schools', value: 'ALL' },
  { label: 'Pending Review', value: 'PENDING_APPROVAL' },
  { label: 'Approved', value: 'APPROVED' },
  { label: 'Rejected', value: 'REJECTED' },
  { label: 'Suspended', value: 'SUSPENDED' },
]

function parseStatusParam(raw: string | null): SchoolStatus | 'ALL' {
  if (
    raw === 'PENDING_APPROVAL' ||
    raw === 'APPROVED' ||
    raw === 'REJECTED' ||
    raw === 'SUSPENDED'
  ) {
    return raw
  }
  return 'ALL'
}

export default function PlatformSchoolsPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const activeFilter = parseStatusParam(searchParams.get('status'))
  const [offset, setOffset] = useState(0)
  const [schools, setSchools] = useState<PlatformSchoolSummary[]>([])
  const [total, setTotal] = useState(0)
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

    fetchPlatformSchools({
      status: activeFilter === 'ALL' ? null : activeFilter,
      limit: PAGE_LIMIT,
      offset,
      signal: controller.signal,
    })
      .then((res) => {
        if (!active) {
          return
        }
        setSchools(res.items)
        setTotal(res.total)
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
          setErrorMessage('Could not load schools right now. Please try again.')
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
  }, [activeFilter, offset, reloadTick])

  function triggerReload() {
    setLoading(true)
    setErrorMessage(null)
    setRequestId(null)
    setReloadTick((prev) => prev + 1)
  }

  function handleFilterChange(nextFilter: SchoolStatus | 'ALL') {
    setLoading(true)
    setOffset(0)
    setErrorMessage(null)
    setRequestId(null)
    setBannerMessage(null)
    if (nextFilter === 'ALL') {
      setSearchParams({})
    } else {
      setSearchParams({ status: nextFilter })
    }
    setReloadTick((prev) => prev + 1)
  }

  function handlePageChange(nextOffset: number) {
    setLoading(true)
    setErrorMessage(null)
    setRequestId(null)
    setOffset(nextOffset)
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

  const columns: readonly TableColumn<PlatformSchoolSummary>[] = [
    {
      key: 'school',
      header: 'School',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">{row.name}</span>
          <span className="vs-cell-sub tabular-nums">
            {row.code} · {formatSchoolLocation(row)}
          </span>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (row) => {
        const meta = formatSchoolStatusLabel(row.status)
        return (
          <div className="vs-cell-stack">
            <div>
              <Badge variant={meta.variant}>{meta.label}</Badge>
            </div>
            {row.status === 'PENDING_APPROVAL' ? (
              <span className="vs-cell-sub">
                {row.admin_email_verified
                  ? 'Email verified'
                  : row.verification_expired
                    ? 'Verification expired'
                    : 'Awaiting email confirmation'}
              </span>
            ) : null}
          </div>
        )
      },
    },
    {
      key: 'people',
      header: 'Accounts',
      render: (row) => (
        <span className="vs-cell-sub tabular-nums">
          {row.counts.admins} admin · {row.counts.teachers} teachers · {row.counts.students}{' '}
          students
        </span>
      ),
    },
    {
      key: 'created',
      header: 'Registered',
      render: (row) => <span className="tabular-nums">{formatShortDate(row.created_at)}</span>,
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (row) => (
        <div className="vs-row-actions">
          {row.status === 'PENDING_APPROVAL' && !row.verification_expired ? (
            <Button variant="primary" onClick={() => openModal(row, 'approve')}>
              Approve
            </Button>
          ) : null}
          {row.status === 'PENDING_APPROVAL' ? (
            <Button variant="danger" onClick={() => openModal(row, 'reject')}>
              Reject
            </Button>
          ) : null}
          {row.status === 'APPROVED' ? (
            <Button variant="danger" onClick={() => openModal(row, 'suspend')}>
              Suspend
            </Button>
          ) : null}
          <Button variant="secondary" onClick={() => openModal(row, 'details')}>
            Details
          </Button>
        </div>
      ),
    },
  ]

  const rangeStart = total === 0 ? 0 : offset + 1
  const rangeEnd = Math.min(offset + schools.length, total)
  const hasPrevious = offset > 0
  const hasNext = offset + PAGE_LIMIT < total

  return (
    <div className="vs-stack">
      {bannerMessage ? (
        <Alert variant="success" title="School updated" message={bannerMessage} />
      ) : null}

      {errorMessage ? (
        <Alert
          variant="error"
          title="Could not load schools"
          message={errorMessage}
          requestId={requestId}
          onRetry={triggerReload}
        />
      ) : null}

      <Card>
        <CardHeader
          title="Schools"
          subtitle="Manage school registrations, approvals, and account status."
          actions={
            <Button
              variant="secondary"
              isLoading={loading}
              loadingLabel="Refreshing..."
              onClick={triggerReload}
            >
              <Icon name="refresh" size={16} />
              <span>Refresh</span>
            </Button>
          }
        />
        <CardBody>
          <div className="vs-stack">
            <div className="vs-filter-bar">
              <div className="vs-filter-pills" role="group" aria-label="Filter schools by status">
                {STATUS_FILTERS.map((filter) => {
                  const active = activeFilter === filter.value
                  return (
                    <button
                      key={filter.value}
                      type="button"
                      aria-pressed={active}
                      className={`vs-pill-btn${active ? ' vs-pill-btn--active' : ''}`}
                      onClick={() => handleFilterChange(filter.value)}
                    >
                      {filter.label}
                    </button>
                  )
                })}
              </div>
              {!loading ? (
                <p className="vs-muted tabular-nums">
                  {total === 0 ? '0 schools' : `Showing ${rangeStart}–${rangeEnd} of ${total}`}
                </p>
              ) : null}
            </div>

            {loading ? (
              <Skeleton lines={5} label="Loading schools" />
            ) : errorMessage && schools.length === 0 ? null : schools.length === 0 ? (
              <EmptyState
                icon="building"
                title="No matching schools"
                description="No school registrations match the selected status filter."
                action={
                  activeFilter !== 'ALL' ? (
                    <Button variant="secondary" onClick={() => handleFilterChange('ALL')}>
                      Show All Schools
                    </Button>
                  ) : undefined
                }
              />
            ) : (
              <>
                <Table
                  caption="Registered schools directory"
                  columns={columns}
                  rows={schools}
                  getRowKey={(row) => row.id}
                />
                <div className="vs-pagination">
                  <span className="vs-muted tabular-nums">
                    Showing {rangeStart}–{rangeEnd} of {total}
                  </span>
                  <div className="vs-row-actions">
                    <Button
                      variant="secondary"
                      disabled={!hasPrevious}
                      onClick={() => handlePageChange(Math.max(0, offset - PAGE_LIMIT))}
                    >
                      Previous
                    </Button>
                    <Button
                      variant="secondary"
                      disabled={!hasNext}
                      onClick={() => handlePageChange(offset + PAGE_LIMIT)}
                    >
                      Next
                    </Button>
                  </div>
                </div>
              </>
            )}
          </div>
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
