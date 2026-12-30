// Platform Audit History page displaying paginated system governance records with filters.

import { useEffect, useId, useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ApiError } from '../api/client'
import { fetchPlatformAuditLogs } from '../api/platformApi'
import {
  Alert,
  Button,
  Card,
  CardBody,
  CardHeader,
  EmptyState,
  Icon,
  Input,
  Skeleton,
  Table,
  type TableColumn,
} from '../components/ui'
import type { PlatformAuditLogItem } from '../types/platform'
import {
  formatAuditActionLabel,
  formatAuditDetails,
  formatAuditEntityLabel,
  formatDateTime,
  formatRoleLabel,
} from '../utils/labels'

const PAGE_LIMIT = 20

const ACTION_OPTIONS: readonly { value: string; label: string }[] = [
  { value: '', label: 'All events' },
  { value: 'SCHOOL_REGISTERED', label: 'School registered' },
  { value: 'SCHOOL_EMAIL_VERIFIED', label: 'Admin email verified' },
  { value: 'SCHOOL_APPROVED', label: 'School approved' },
  { value: 'SCHOOL_REJECTED', label: 'School rejected' },
  { value: 'SCHOOL_SUSPENDED', label: 'School suspended' },
  { value: 'SCHOOL_REACTIVATED', label: 'School reactivated' },
  { value: 'USER_LOGIN', label: 'Account signed in' },
  { value: 'PLATFORM_LOGIN', label: 'Platform admin signed in' },
  { value: 'USER_LOGOUT', label: 'Signed out' },
  { value: 'USER_LOGOUT_ALL', label: 'Signed out on all devices' },
  { value: 'PASSWORD_RESET_COMPLETED', label: 'Password updated' },
  { value: 'CONSENT_RECORDED', label: 'Guardian consent updated' },
]

const ENTITY_OPTIONS: readonly { value: string; label: string }[] = [
  { value: '', label: 'All categories' },
  { value: 'school', label: 'School' },
  { value: 'user', label: 'Account' },
  { value: 'invite', label: 'Invitation' },
  { value: 'parent_consent', label: 'Guardian consent' },
  { value: 'password_reset_token', label: 'Password reset' },
]

export default function PlatformAuditPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const schoolIdFilter = searchParams.get('school_id')

  const [draftAction, setDraftAction] = useState('')
  const [draftEntity, setDraftEntity] = useState('')
  const [draftFromDate, setDraftFromDate] = useState('')
  const [draftToDate, setDraftToDate] = useState('')

  const [appliedFilters, setAppliedFilters] = useState({
    action: '',
    entityType: '',
    fromDate: '',
    toDate: '',
  })
  const [offset, setOffset] = useState(0)
  const [reloadTick, setReloadTick] = useState(0)
  const [items, setItems] = useState<PlatformAuditLogItem[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)

  const actionSelectId = useId()
  const categorySelectId = useId()

  useEffect(() => {
    let active = true
    const controller = new AbortController()
    const fromDt = appliedFilters.fromDate ? `${appliedFilters.fromDate}T00:00:00Z` : null
    const toDt = appliedFilters.toDate ? `${appliedFilters.toDate}T23:59:59Z` : null

    fetchPlatformAuditLogs({
      limit: PAGE_LIMIT,
      offset,
      schoolId: schoolIdFilter || null,
      action: appliedFilters.action || null,
      entityType: appliedFilters.entityType || null,
      fromDt,
      toDt,
      signal: controller.signal,
    })
      .then((res) => {
        if (!active) {
          return
        }
        setItems(res.items)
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
          setErrorMessage('Could not load audit history right now. Please try again.')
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
  }, [appliedFilters, offset, schoolIdFilter, reloadTick])

  function triggerReload() {
    setLoading(true)
    setErrorMessage(null)
    setRequestId(null)
    setReloadTick((prev) => prev + 1)
  }

  function handleApplyFilters(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setLoading(true)
    setErrorMessage(null)
    setRequestId(null)
    setOffset(0)
    setAppliedFilters({
      action: draftAction,
      entityType: draftEntity,
      fromDate: draftFromDate,
      toDate: draftToDate,
    })
    setReloadTick((prev) => prev + 1)
  }

  function handleClearFilters() {
    setLoading(true)
    setErrorMessage(null)
    setRequestId(null)
    setDraftAction('')
    setDraftEntity('')
    setDraftFromDate('')
    setDraftToDate('')
    setOffset(0)
    setAppliedFilters({
      action: '',
      entityType: '',
      fromDate: '',
      toDate: '',
    })
    if (schoolIdFilter) {
      setSearchParams({})
    }
    setReloadTick((prev) => prev + 1)
  }

  function handlePageChange(nextOffset: number) {
    setLoading(true)
    setErrorMessage(null)
    setRequestId(null)
    setOffset(nextOffset)
  }

  const columns: readonly TableColumn<PlatformAuditLogItem>[] = [
    {
      key: 'created_at',
      header: 'When',
      render: (row) => <span className="tabular-nums">{formatDateTime(row.created_at)}</span>,
    },
    {
      key: 'action',
      header: 'Event',
      render: (row) => (
        <span className="vs-cell-primary">{formatAuditActionLabel(row.action)}</span>
      ),
    },
    {
      key: 'entity',
      header: 'Category',
      render: (row) => <span>{formatAuditEntityLabel(row.entity_type)}</span>,
    },
    {
      key: 'actor',
      header: 'Performed By',
      render: (row) => <span>{formatRoleLabel(row.actor_role)}</span>,
    },
    {
      key: 'details',
      header: 'Summary',
      render: (row) => {
        const details = formatAuditDetails(row.metadata)
        if (details.length === 0) {
          return <span className="vs-cell-sub">—</span>
        }
        return (
          <div className="vs-tag-list">
            {details.map((line) => (
              <span key={line} className="vs-tag">
                {line}
              </span>
            ))}
          </div>
        )
      },
    },
  ]

  const rangeStart = total === 0 ? 0 : offset + 1
  const rangeEnd = Math.min(offset + items.length, total)
  const hasPrevious = offset > 0
  const hasNext = offset + PAGE_LIMIT < total

  return (
    <div className="vs-stack">
      {schoolIdFilter ? (
        <Alert
          variant="info"
          title="Filtered to selected school"
          message="Showing recorded activity for one selected school."
          onRetry={() => {
            setLoading(true)
            setOffset(0)
            setSearchParams({})
          }}
          retryLabel="Show all schools"
        />
      ) : null}

      {errorMessage ? (
        <Alert
          variant="error"
          title="Could not load audit history"
          message={errorMessage}
          requestId={requestId}
          onRetry={triggerReload}
        />
      ) : null}

      <Card>
        <CardHeader
          title="Audit History"
          subtitle="Recorded platform governance, school review, and security events."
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
            <form className="vs-filter-form" onSubmit={(e) => handleApplyFilters(e)}>
              <div className="vs-field">
                <label htmlFor={actionSelectId} className="vs-field__label">
                  Event
                </label>
                <select
                  id={actionSelectId}
                  className="vs-select"
                  value={draftAction}
                  onChange={(e) => setDraftAction(e.target.value)}
                >
                  {ACTION_OPTIONS.map((opt) => (
                    <option key={opt.value || 'all'} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>

              <div className="vs-field">
                <label htmlFor={categorySelectId} className="vs-field__label">
                  Category
                </label>
                <select
                  id={categorySelectId}
                  className="vs-select"
                  value={draftEntity}
                  onChange={(e) => setDraftEntity(e.target.value)}
                >
                  {ENTITY_OPTIONS.map((opt) => (
                    <option key={opt.value || 'all'} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>

              <Input
                label="From Date"
                name="from_date"
                type="date"
                value={draftFromDate}
                onChange={(e) => setDraftFromDate(e.target.value)}
              />

              <Input
                label="To Date"
                name="to_date"
                type="date"
                value={draftToDate}
                onChange={(e) => setDraftToDate(e.target.value)}
              />

              <div className="vs-row-actions">
                <Button type="submit" variant="primary">
                  Apply Filters
                </Button>
                <Button type="button" variant="secondary" onClick={handleClearFilters}>
                  Clear
                </Button>
              </div>
            </form>

            {loading ? (
              <Skeleton lines={5} label="Loading audit history" />
            ) : errorMessage && items.length === 0 ? null : items.length === 0 ? (
              <EmptyState
                icon="audit"
                title="No activity recorded"
                description="No platform events match your current filters."
                action={
                  appliedFilters.action ||
                  appliedFilters.entityType ||
                  appliedFilters.fromDate ||
                  appliedFilters.toDate ||
                  schoolIdFilter ? (
                    <Button variant="secondary" onClick={handleClearFilters}>
                      Reset Filters
                    </Button>
                  ) : undefined
                }
              />
            ) : (
              <>
                <Table
                  caption="Platform activity and governance log"
                  columns={columns}
                  rows={items}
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
    </div>
  )
}
