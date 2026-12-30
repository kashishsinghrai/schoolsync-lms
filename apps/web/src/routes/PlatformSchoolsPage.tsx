// Platform Schools directory supporting server-side search, status filters, pagination, and review workflows.

import { useEffect, useState, type FormEvent } from 'react'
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
  formatCount,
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
  const committedSearch = (searchParams.get('q') ?? '').trim()

  const [draftSearch, setDraftSearch] = useState(committedSearch)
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
      q: committedSearch || null,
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
  }, [activeFilter, committedSearch, offset, reloadTick])

  function updateQueryParams(nextStatus: SchoolStatus | 'ALL', nextQuery: string) {
    const nextParams: Record<string, string> = {}
    if (nextStatus !== 'ALL') {
      nextParams.status = nextStatus
    }
    if (nextQuery) {
      nextParams.q = nextQuery
    }
    setSearchParams(nextParams)
  }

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
    updateQueryParams(nextFilter, committedSearch)
    setReloadTick((prev) => prev + 1)
  }

  function handleSearchSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const normalized = draftSearch.trim()
    setLoading(true)
    setOffset(0)
    setErrorMessage(null)
    setRequestId(null)
    setBannerMessage(null)
    updateQueryParams(activeFilter, normalized)
    setReloadTick((prev) => prev + 1)
  }

  function handleClearSearch() {
    setDraftSearch('')
    setLoading(true)
    setOffset(0)
    setErrorMessage(null)
    setRequestId(null)
    setBannerMessage(null)
    updateQueryParams(activeFilter, '')
    setReloadTick((prev) => prev + 1)
  }

  function handleResetAllFilters() {
    setDraftSearch('')
    setLoading(true)
    setOffset(0)
    setErrorMessage(null)
    setRequestId(null)
    setBannerMessage(null)
    setSearchParams({})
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
      noWrap: true,
      render: (row) => {
        const meta = formatSchoolStatusLabel(row.status)
        return (
          <div className="vs-cell-stack">
            <Badge variant={meta.variant}>{meta.label}</Badge>
            {row.status === 'PENDING_APPROVAL' ? (
              <span className="vs-cell-sub vs-nowrap">
                {row.admin_email_verified
                  ? 'Email verified'
                  : row.verification_expired
                    ? 'Verification expired'
                    : 'Verification note needed'}
              </span>
            ) : null}
          </div>
        )
      },
    },
    {
      key: 'people',
      header: 'Accounts',
      noWrap: true,
      render: (row) => (
        <span className="vs-cell-sub tabular-nums vs-nowrap">
          {formatCount(row.counts.admins, 'admin')} ·{' '}
          {formatCount(row.counts.teachers, 'teacher')} ·{' '}
          {formatCount(row.counts.parents, 'parent')} ·{' '}
          {formatCount(row.counts.students, 'student')}
        </span>
      ),
    },
    {
      key: 'created',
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
          {row.status === 'PENDING_APPROVAL' && !row.verification_expired ? (
            <Button variant="outlinePrimary" onClick={() => openModal(row, 'approve')}>
              {row.admin_email_verified ? 'Approve' : 'Review'}
            </Button>
          ) : null}
          {row.status === 'PENDING_APPROVAL' ? (
            <Button variant="outlineDanger" onClick={() => openModal(row, 'reject')}>
              Reject
            </Button>
          ) : null}
          {row.status === 'APPROVED' ? (
            <Button variant="outlineDanger" onClick={() => openModal(row, 'suspend')}>
              Suspend
            </Button>
          ) : null}
          {row.status === 'SUSPENDED' ? (
            <Button variant="outlinePrimary" onClick={() => openModal(row, 'reactivate')}>
              Reactivate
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
          title="School Registrations"
          subtitle="Search schools, review pending registrations, and manage account status."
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
            <form className="vs-search-form" onSubmit={handleSearchSubmit}>
              <div className="vs-search-input-wrap">
                <Icon name="search" size={16} className="vs-search-icon" />
                <input
                  type="search"
                  aria-label="Search schools by name or code"
                  className="vs-search-input"
                  placeholder="Search by school name or code..."
                  value={draftSearch}
                  onChange={(e) => setDraftSearch(e.target.value)}
                />
              </div>
              <Button type="submit" variant="secondary">
                Search
              </Button>
              {committedSearch || draftSearch ? (
                <Button type="button" variant="ghost" onClick={handleClearSearch}>
                  Clear
                </Button>
              ) : null}
            </form>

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
                  {total === 0
                    ? '0 schools'
                    : `Showing ${rangeStart}–${rangeEnd} of ${formatCount(total, 'school')}`}
                </p>
              ) : null}
            </div>

            {loading ? (
              <Skeleton lines={5} label="Loading schools" />
            ) : errorMessage && schools.length === 0 ? null : schools.length === 0 ? (
              <EmptyState
                icon="building"
                title="No matching schools"
                description="No school registrations match your current search or status filter."
                action={
                  activeFilter !== 'ALL' || committedSearch ? (
                    <Button variant="secondary" onClick={handleResetAllFilters}>
                      Reset Filters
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
