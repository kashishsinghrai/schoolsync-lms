// School Admin console for Parent Concern triage, SLA tracking, and Trust commitment scorecard.

import { useEffect, useId, useState, type FormEvent } from 'react'
import { fetchAcademicYears } from '../api/academicApi'
import { ApiError, buildApiUrl } from '../api/client'
import { fetchSchoolTeachers } from '../api/schoolDirectoryApi'
import {
  fetchSchoolConcernDetail,
  fetchSchoolConcerns,
  fetchSchoolTrustScorecard,
  fetchSchoolTrustSlas,
  updateSchoolConcern,
  updateSchoolTrustSlas,
} from '../api/trustOpsApi'
import { getAccessToken } from '../auth/tokenStore'
import { useAuth } from '../auth/useAuth'
import {
  Alert,
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  EmptyState,
  Icon,
  Input,
  Modal,
  Skeleton,
  Table,
  type TableColumn,
} from '../components/ui'
import type { AcademicYear, TeacherDirectoryItem } from '../types/academic'
import type {
  ConcernCategory,
  ConcernDetailResponse,
  ConcernStatus,
  ConcernSummaryItem,
  SchoolTrustScorecardResponse,
  TrustSlaSettingItem,
} from '../types/trustOps'
import { formatAcademicErrorMessage } from '../utils/academicErrors'
import {
  formatConcernCategoryLabel,
  formatConcernStatusLabel,
  formatCount,
  formatDateTime,
  formatRoleLabel,
  formatSchoolStatusLabel,
  formatTrustSlaStatusLabel,
} from '../utils/labels'

type ConcernsTab = 'CONCERNS' | 'TRUST_SLA'

const PAGE_LIMIT = 20

const CONCERN_STATUS_FILTERS: readonly { value: '' | ConcernStatus; label: string }[] = [
  { value: '', label: 'All statuses' },
  { value: 'OPEN', label: 'Open' },
  { value: 'IN_PROGRESS', label: 'In progress' },
  { value: 'RESOLVED', label: 'Resolved' },
]

const CONCERN_CATEGORY_FILTERS: readonly { value: '' | ConcernCategory; label: string }[] = [
  { value: '', label: 'All categories' },
  { value: 'BUS', label: 'Transport' },
  { value: 'STUDIES', label: 'Academics' },
  { value: 'FEES', label: 'Fees' },
  { value: 'OTHER', label: 'General' },
]

interface ConcernDetailModalProps {
  concernId: string
  teachers: TeacherDirectoryItem[]
  onClose: () => void
  onUpdated: (updated: ConcernDetailResponse) => void
}

function ConcernDetailModal({
  concernId,
  teachers,
  onClose,
  onUpdated,
}: ConcernDetailModalProps) {
  const statusSelectId = useId()
  const assigneeSelectId = useId()
  const noteAreaId = useId()

  const [detail, setDetail] = useState<ConcernDetailResponse | null>(null)
  const [loadedId, setLoadedId] = useState<string | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [loadRequestId, setLoadRequestId] = useState<string | null>(null)

  const [status, setStatus] = useState<ConcernStatus>('IN_PROGRESS')
  const [assignedUserId, setAssignedUserId] = useState('')
  const [noteText, setNoteText] = useState('')
  const [resolutionSummary, setResolutionSummary] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)
  const [saveRequestId, setSaveRequestId] = useState<string | null>(null)
  const [attachmentUrl, setAttachmentUrl] = useState<string | null>(null)

  const loading = loadedId !== concernId

  useEffect(() => {
    let active = true
    const controller = new AbortController()
    fetchSchoolConcernDetail(concernId, controller.signal)
      .then((res) => {
        if (!active) {
          return
        }
        setDetail(res)
        setStatus(res.status)
        setAssignedUserId(res.assigned_to_user_id ?? '')
        setResolutionSummary(res.resolution_summary ?? '')
        setLoadError(null)
        setLoadRequestId(null)
        setLoadedId(concernId)
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        setLoadError(formatAcademicErrorMessage(err, 'Could not load concern details.'))
        setLoadRequestId(err instanceof ApiError ? err.requestId : null)
        setLoadedId(concernId)
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [concernId])

  useEffect(() => {
    if (!detail?.attachment_download_path) {
      return
    }
    let active = true
    let createdUrl: string | null = null
    const token = getAccessToken()
    fetch(buildApiUrl(detail.attachment_download_path), {
      method: 'GET',
      headers: token ? { Authorization: `Bearer ${token}` } : undefined,
      credentials: 'include',
    })
      .then(async (res) => {
        if (!res.ok) {
          return
        }
        const blob = await res.blob()
        if (!active) {
          return
        }
        createdUrl = URL.createObjectURL(blob)
        setAttachmentUrl(createdUrl)
      })
      .catch(() => {
        // Attachment preview falls back gracefully when offline.
      })

    return () => {
      active = false
      if (createdUrl) {
        URL.revokeObjectURL(createdUrl)
      }
    }
  }, [detail?.attachment_download_path])

  async function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!detail) {
      return
    }
    if (status === 'RESOLVED' && resolutionSummary.trim().length < 3) {
      setSaveError('Enter a short resolution summary before closing this concern.')
      return
    }

    setSubmitting(true)
    setSaveError(null)
    setSaveRequestId(null)
    try {
      const updated = await updateSchoolConcern(detail.id, {
        expected_version: detail.version,
        status,
        assigned_to_user_id: assignedUserId || null,
        note_text: noteText.trim() || null,
        resolution_summary:
          status === 'RESOLVED' ? resolutionSummary.trim() : resolutionSummary.trim() || null,
      })
      onUpdated(updated)
    } catch (err: unknown) {
      setSaveError(formatAcademicErrorMessage(err, 'Could not update parent concern.'))
      setSaveRequestId(err instanceof ApiError ? err.requestId : null)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal
      isOpen
      title={detail ? `${detail.ticket_code} · ${detail.subject}` : 'Parent Concern'}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={submitting}>
            Close
          </Button>
          {detail ? (
            <Button
              type="submit"
              form="update-concern-form"
              variant="primary"
              isLoading={submitting}
              loadingLabel="Saving..."
            >
              Save Update
            </Button>
          ) : null}
        </>
      }
    >
      {loading ? (
        <Skeleton lines={6} label="Loading concern timeline" />
      ) : loadError ? (
        <Alert
          variant="error"
          title="Could not open ticket"
          message={loadError}
          requestId={loadRequestId}
        />
      ) : detail ? (
        <div className="vs-stack">
          <div className="vs-card vs-card--subtle">
            <div className="vs-cell-stack">
              <div className="vs-row-actions">
                <Badge variant={formatConcernStatusLabel(detail.status).variant}>
                  {formatConcernStatusLabel(detail.status).label}
                </Badge>
                <Badge variant="neutral">{formatConcernCategoryLabel(detail.category)}</Badge>
                {detail.sla_breached ? <Badge variant="error">SLA Delayed</Badge> : null}
              </div>
              <span className="vs-cell-primary">
                {detail.parent_name} (Parent of {detail.student_name})
              </span>
              <span className="vs-cell-sub">
                Reported {formatDateTime(detail.created_at)} · Target response by{' '}
                {formatDateTime(detail.sla_due_at)}
              </span>
              <p className="vs-body-text">{detail.message_text}</p>
              {attachmentUrl ? (
                <div>
                  <img
                    src={attachmentUrl}
                    alt="Parent concern attachment"
                    style={{ maxWidth: '100%', maxHeight: 220, borderRadius: 8 }}
                  />
                </div>
              ) : null}
            </div>
          </div>

          <div>
            <h3 className="vs-section-subtitle">Updates Timeline</h3>
            {detail.updates.length === 0 ? (
              <p className="vs-cell-sub">No staff responses recorded yet.</p>
            ) : (
              <ul className="vs-stack" style={{ listStyle: 'none', padding: 0, margin: 0 }}>
                {detail.updates.map((entry) => (
                  <li key={entry.id} className="vs-card vs-card--subtle">
                    <div className="vs-cell-stack">
                      <span className="vs-cell-primary">
                        {entry.actor_name} · {formatRoleLabel(entry.actor_role)}
                      </span>
                      <span className="vs-cell-sub">
                        {formatDateTime(entry.created_at)} ·{' '}
                        {formatConcernStatusLabel(entry.status_snapshot).label}
                      </span>
                      <p className="vs-body-text">{entry.note_text}</p>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <form id="update-concern-form" className="vs-stack" onSubmit={handleSave}>
            {saveError ? (
              <Alert
                variant="error"
                title="Update not saved"
                message={saveError}
                requestId={saveRequestId}
              />
            ) : null}

            <div className="vs-field">
              <label htmlFor={statusSelectId} className="vs-field__label">
                Ticket Status
              </label>
              <select
                id={statusSelectId}
                className="vs-input"
                value={status}
                onChange={(e) => setStatus(e.target.value as ConcernStatus)}
              >
                <option value="OPEN">Open</option>
                <option value="IN_PROGRESS">In progress</option>
                <option value="RESOLVED">Resolved</option>
              </select>
            </div>

            <div className="vs-field">
              <label htmlFor={assigneeSelectId} className="vs-field__label">
                Assign Staff Member
              </label>
              <select
                id={assigneeSelectId}
                className="vs-input"
                value={assignedUserId}
                onChange={(e) => setAssignedUserId(e.target.value)}
              >
                <option value="">Unassigned</option>
                {teachers.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.full_name}
                  </option>
                ))}
              </select>
            </div>

            <div className="vs-field">
              <label htmlFor={noteAreaId} className="vs-field__label">
                Reply Note to Parent Timeline
              </label>
              <textarea
                id={noteAreaId}
                className="vs-input"
                rows={3}
                placeholder="Write a clear update shared on the parent ticket timeline..."
                value={noteText}
                onChange={(e) => setNoteText(e.target.value)}
              />
            </div>

            {status === 'RESOLVED' ? (
              <Input
                label="Resolution Summary"
                required
                placeholder="Describe how the issue was settled"
                value={resolutionSummary}
                onChange={(e) => setResolutionSummary(e.target.value)}
              />
            ) : null}
          </form>
        </div>
      ) : null}
    </Modal>
  )
}

interface TrustSlaTargetsModalProps {
  academicYearId: string
  academicYearName: string
  initialItems: TrustSlaSettingItem[]
  onClose: () => void
  onSaved: () => void
}

function TrustSlaTargetsModal({
  academicYearId,
  academicYearName,
  initialItems,
  onClose,
  onSaved,
}: TrustSlaTargetsModalProps) {
  const [draftItems, setDraftItems] = useState<TrustSlaSettingItem[]>(() =>
    initialItems.map((item) => ({ ...item })),
  )
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitting(true)
    setErrorMessage(null)
    setRequestId(null)
    try {
      await updateSchoolTrustSlas({
        academic_year_id: academicYearId,
        items: draftItems.map((item) => ({
          metric_key: item.metric_key,
          display_title: item.display_title.trim(),
          target_value: item.target_value.trim(),
          is_enabled: item.is_enabled,
        })),
      })
      onSaved()
    } catch (err: unknown) {
      setErrorMessage(formatAcademicErrorMessage(err, 'Could not save SLA targets.'))
      setRequestId(err instanceof ApiError ? err.requestId : null)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal
      isOpen
      title={`Trust SLA Commitments · ${academicYearName}`}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button
            type="submit"
            form="edit-trust-slas-form"
            variant="primary"
            isLoading={submitting}
            loadingLabel="Saving..."
          >
            Save Commitments
          </Button>
        </>
      }
    >
      <form id="edit-trust-slas-form" className="vs-stack" onSubmit={handleSubmit}>
        {errorMessage ? (
          <Alert
            variant="error"
            title="Could not update commitments"
            message={errorMessage}
            requestId={requestId}
          />
        ) : null}

        <p className="vs-body-text">
          Targets set here control the live compliance badges shown on staff and parent Trust
          dashboards. Counts always come from real school activity logs.
        </p>

        {draftItems.map((item, idx) => (
          <div key={item.metric_key} className="vs-card vs-card--subtle vs-stack">
            <Input
              label={`Commitment Label`}
              required
              value={item.display_title}
              onChange={(e) => {
                const value = e.target.value
                setDraftItems((prev) =>
                  prev.map((entry, i) =>
                    i === idx ? { ...entry, display_title: value } : entry,
                  ),
                )
              }}
            />
            <div className="vs-filter-form">
              <Input
                label="Target (for example 90% or 24h)"
                required
                value={item.target_value}
                onChange={(e) => {
                  const value = e.target.value
                  setDraftItems((prev) =>
                    prev.map((entry, i) =>
                      i === idx ? { ...entry, target_value: value } : entry,
                    ),
                  )
                }}
              />
              <label className="vs-checkbox-label">
                <input
                  type="checkbox"
                  checked={item.is_enabled}
                  onChange={(e) => {
                    const checked = e.target.checked
                    setDraftItems((prev) =>
                      prev.map((entry, i) =>
                        i === idx ? { ...entry, is_enabled: checked } : entry,
                      ),
                    )
                  }}
                />
                <span>Show on parent dashboard</span>
              </label>
            </div>
          </div>
        ))}
      </form>
    </Modal>
  )
}

export default function ConcernsTrustPage() {
  const { school } = useAuth()
  const isApproved = school?.status === 'APPROVED'
  const schoolStatusMeta = formatSchoolStatusLabel(school?.status)

  const searchInputId = useId()
  const statusFilterId = useId()
  const categoryFilterId = useId()
  const yearFilterId = useId()

  const [activeTab, setActiveTab] = useState<ConcernsTab>('CONCERNS')
  const [statusFilter, setStatusFilter] = useState<'' | ConcernStatus>('')
  const [categoryFilter, setCategoryFilter] = useState<'' | ConcernCategory>('')
  const [draftSearch, setDraftSearch] = useState('')
  const [committedSearch, setCommittedSearch] = useState('')
  const [selectedYearId, setSelectedYearId] = useState('')
  const [offset, setOffset] = useState(0)
  const [reloadTick, setReloadTick] = useState(0)

  const [years, setYears] = useState<AcademicYear[]>([])
  const [teachers, setTeachers] = useState<TeacherDirectoryItem[]>([])

  const [bannerMessage, setBannerMessage] = useState<string | null>(null)
  const [selectedConcernId, setSelectedConcernId] = useState<string | null>(null)
  const [editSlasOpen, setEditSlasOpen] = useState(false)

  const [concernsState, setConcernsState] = useState<{
    loadedKey: string | null
    openCount: number
    inProgressCount: number
    resolvedCount: number
    overdueSlaCount: number
    items: ConcernSummaryItem[]
    total: number
    error: string | null
    requestId: string | null
  }>({
    loadedKey: null,
    openCount: 0,
    inProgressCount: 0,
    resolvedCount: 0,
    overdueSlaCount: 0,
    items: [],
    total: 0,
    error: null,
    requestId: null,
  })

  const [slaState, setSlaState] = useState<{
    loadedKey: string | null
    scorecard: SchoolTrustScorecardResponse | null
    configItems: TrustSlaSettingItem[]
    yearId: string
    yearName: string
    error: string | null
    requestId: string | null
  }>({
    loadedKey: null,
    scorecard: null,
    configItems: [],
    yearId: '',
    yearName: '',
    error: null,
    requestId: null,
  })

  useEffect(() => {
    if (!isApproved) {
      return
    }
    let active = true
    const controller = new AbortController()
    Promise.all([
      fetchAcademicYears({ limit: 50, offset: 0, signal: controller.signal }),
      fetchSchoolTeachers({ isActive: true, limit: 100, offset: 0, signal: controller.signal }),
    ])
      .then(([yearsRes, teachersRes]) => {
        if (!active) {
          return
        }
        setYears(yearsRes.items)
        setTeachers(teachersRes.items.filter((t) => t.activated_at !== null))
      })
      .catch(() => {
        // Primary sections handle connectivity errors clearly.
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [isApproved])

  const concernsKey = isApproved
    ? `concerns:${statusFilter}:${categoryFilter}:${committedSearch}:${offset}:${reloadTick}`
    : null
  const slaKey = isApproved ? `sla:${selectedYearId}:${reloadTick}` : null

  useEffect(() => {
    if (!concernsKey) {
      return
    }
    let active = true
    const controller = new AbortController()
    fetchSchoolConcerns({
      status: statusFilter || undefined,
      category: categoryFilter || undefined,
      search: committedSearch || undefined,
      limit: PAGE_LIMIT,
      offset,
      signal: controller.signal,
    })
      .then((res) => {
        if (!active) {
          return
        }
        setConcernsState({
          loadedKey: concernsKey,
          openCount: res.open_count,
          inProgressCount: res.in_progress_count,
          resolvedCount: res.resolved_count,
          overdueSlaCount: res.overdue_sla_count,
          items: res.items,
          total: res.total,
          error: null,
          requestId: null,
        })
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        setConcernsState((prev) => ({
          ...prev,
          loadedKey: concernsKey,
          error: formatAcademicErrorMessage(err, 'Could not load parent concerns.'),
          requestId: err instanceof ApiError ? err.requestId : null,
        }))
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [concernsKey, statusFilter, categoryFilter, committedSearch, offset])

  useEffect(() => {
    if (!slaKey) {
      return
    }
    let active = true
    const controller = new AbortController()
    Promise.all([
      fetchSchoolTrustScorecard(selectedYearId || undefined, controller.signal),
      fetchSchoolTrustSlas(selectedYearId || undefined, controller.signal),
    ])
      .then(([scorecardRes, cfgRes]) => {
        if (!active) {
          return
        }
        setSlaState({
          loadedKey: slaKey,
          scorecard: scorecardRes,
          configItems: cfgRes.items,
          yearId: cfgRes.academic_year_id,
          yearName: cfgRes.academic_year_name,
          error: null,
          requestId: null,
        })
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        setSlaState((prev) => ({
          ...prev,
          loadedKey: slaKey,
          error: formatAcademicErrorMessage(err, 'Could not load Trust SLA scorecard.'),
          requestId: err instanceof ApiError ? err.requestId : null,
        }))
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [slaKey, selectedYearId])

  if (school && !isApproved) {
    return (
      <Alert
        variant="warning"
        title="School approval required"
        message={`Your school status is currently ${schoolStatusMeta.label.toLowerCase()}. Parent concerns and Trust SLAs unlock once your school registration is approved.`}
      />
    )
  }

  const loadingConcerns = Boolean(concernsKey) && concernsState.loadedKey !== concernsKey
  const loadingSla = Boolean(slaKey) && slaState.loadedKey !== slaKey

  function handleSearchSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setCommittedSearch(draftSearch.trim())
    setOffset(0)
  }

  function handleResetFilters() {
    setStatusFilter('')
    setCategoryFilter('')
    setDraftSearch('')
    setCommittedSearch('')
    setOffset(0)
  }

  const concernColumns: readonly TableColumn<ConcernSummaryItem>[] = [
    {
      key: 'subject',
      header: 'Ticket & Subject',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">{row.subject}</span>
          <span className="vs-cell-sub tabular-nums">
            {row.ticket_code} · {formatConcernCategoryLabel(row.category)}
          </span>
        </div>
      ),
    },
    {
      key: 'family',
      header: 'Student & Parent',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">{row.student_name}</span>
          <span className="vs-cell-sub">{row.parent_name}</span>
        </div>
      ),
    },
    {
      key: 'assignee',
      header: 'Assigned To',
      render: (row) => (
        <span>{row.assigned_to_name ?? 'Unassigned'}</span>
      ),
    },
    {
      key: 'sla',
      header: 'SLA Target',
      noWrap: true,
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="tabular-nums">{formatDateTime(row.sla_due_at)}</span>
          {row.sla_breached ? (
            <Badge variant="error">SLA Delayed</Badge>
          ) : (
            <span className="vs-cell-sub">Within target window</span>
          )}
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      noWrap: true,
      render: (row) => {
        const meta = formatConcernStatusLabel(row.status)
        return <Badge variant={meta.variant}>{meta.label}</Badge>
      },
    },
    {
      key: 'actions',
      header: 'Actions',
      noWrap: true,
      render: (row) => (
        <Button variant="outlinePrimary" onClick={() => setSelectedConcernId(row.id)}>
          Review Ticket
        </Button>
      ),
    },
  ]

  const scorecard = slaState.scorecard
  const rangeStart = concernsState.total === 0 ? 0 : offset + 1
  const rangeEnd = Math.min(offset + concernsState.items.length, concernsState.total)
  const hasPrev = offset > 0
  const hasNext = offset + PAGE_LIMIT < concernsState.total

  return (
    <div className="vs-stack">
      {bannerMessage ? (
        <Alert variant="success" title="Updated" message={bannerMessage} />
      ) : null}

      {concernsState.error ? (
        <Alert
          variant="error"
          title="Could not load parent concerns"
          message={concernsState.error}
          requestId={concernsState.requestId}
          onRetry={() => setReloadTick((prev) => prev + 1)}
        />
      ) : null}

      {slaState.error ? (
        <Alert
          variant="error"
          title="Could not load Trust SLA scorecard"
          message={slaState.error}
          requestId={slaState.requestId}
          onRetry={() => setReloadTick((prev) => prev + 1)}
        />
      ) : null}

      <section className="vs-kpi-grid" aria-label="Concern and Trust SLA summary">
        <div className="vs-kpi-card">
          <div className="vs-kpi-card__top">
            <p className="vs-kpi-card__label">Open Concerns</p>
            <span className="vs-kpi-card__icon vs-kpi-icon--warning">
              <Icon name="lifeBuoy" size={18} />
            </span>
          </div>
          <p className="vs-kpi-card__value tabular-nums">{concernsState.openCount}</p>
          <p className="vs-kpi-card__hint">Awaiting staff review</p>
        </div>

        <div className="vs-kpi-card">
          <div className="vs-kpi-card__top">
            <p className="vs-kpi-card__label">In Progress</p>
            <span className="vs-kpi-card__icon vs-kpi-icon--primary">
              <Icon name="info" size={18} />
            </span>
          </div>
          <p className="vs-kpi-card__value tabular-nums">{concernsState.inProgressCount}</p>
          <p className="vs-kpi-card__hint tabular-nums">
            {formatCount(concernsState.resolvedCount, 'resolved ticket')}
          </p>
        </div>

        <div className="vs-kpi-card">
          <div className="vs-kpi-card__top">
            <p className="vs-kpi-card__label">Delayed SLA</p>
            <span
              className={`vs-kpi-card__icon ${
                concernsState.overdueSlaCount > 0
                  ? 'vs-kpi-icon--error'
                  : 'vs-kpi-icon--neutral'
              }`}
            >
              <Icon name="warning" size={18} />
            </span>
          </div>
          <p className="vs-kpi-card__value tabular-nums">{concernsState.overdueSlaCount}</p>
          <p className="vs-kpi-card__hint">Past first-response deadline</p>
        </div>

        <div className="vs-kpi-card">
          <div className="vs-kpi-card__top">
            <p className="vs-kpi-card__label">Trust Promises Met</p>
            <span className="vs-kpi-card__icon vs-kpi-icon--success">
              <Icon name="check" size={18} />
            </span>
          </div>
          <p className="vs-kpi-card__value tabular-nums">
            {scorecard
              ? `${scorecard.met_count} of ${scorecard.evaluated_count} met`
              : '—'}
          </p>
          <p className="vs-kpi-card__hint">
            {scorecard ? scorecard.academic_year_name : 'Live school activity metrics'}
          </p>
        </div>
      </section>

      <Card>
        <CardHeader
          title="Parent Concerns & Bharosa Trust SLAs"
          subtitle="Respond to family issues on time and track verifiable school service commitments."
          actions={
            <div className="vs-row-actions">
              <Button
                variant="secondary"
                isLoading={loadingConcerns || loadingSla}
                loadingLabel="Refreshing..."
                onClick={() => setReloadTick((prev) => prev + 1)}
              >
                <Icon name="refresh" size={16} />
                <span>Refresh</span>
              </Button>
              {slaState.configItems.length > 0 ? (
                <Button variant="primary" onClick={() => setEditSlasOpen(true)}>
                  Edit SLA Targets
                </Button>
              ) : null}
            </div>
          }
        />
        <CardBody>
          <div className="vs-stack">
            <div className="vs-filter-bar">
              <div
                className="vs-filter-pills"
                role="tablist"
                aria-label="Concerns and Trust SLA tabs"
              >
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === 'CONCERNS'}
                  className={`vs-tab-btn${activeTab === 'CONCERNS' ? ' vs-tab-btn--active' : ''}`}
                  onClick={() => setActiveTab('CONCERNS')}
                >
                  Parent Concerns
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === 'TRUST_SLA'}
                  className={`vs-tab-btn${activeTab === 'TRUST_SLA' ? ' vs-tab-btn--active' : ''}`}
                  onClick={() => setActiveTab('TRUST_SLA')}
                >
                  Trust SLA Scorecard
                </button>
              </div>
            </div>

            {activeTab === 'CONCERNS' ? (
              <>
                <form className="vs-filter-form" onSubmit={handleSearchSubmit}>
                  <div className="vs-field">
                    <label htmlFor={searchInputId} className="vs-label">
                      Search Subject or Ticket
                    </label>
                    <input
                      id={searchInputId}
                      type="search"
                      className="vs-input"
                      placeholder="Ticket code or subject..."
                      value={draftSearch}
                      onChange={(e) => setDraftSearch(e.target.value)}
                    />
                  </div>

                  <div className="vs-field">
                    <label htmlFor={statusFilterId} className="vs-label">
                      Status
                    </label>
                    <select
                      id={statusFilterId}
                      className="vs-input"
                      value={statusFilter}
                      onChange={(e) => {
                        setStatusFilter(e.target.value as '' | ConcernStatus)
                        setOffset(0)
                      }}
                    >
                      {CONCERN_STATUS_FILTERS.map((opt) => (
                        <option key={opt.label} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="vs-field">
                    <label htmlFor={categoryFilterId} className="vs-label">
                      Category
                    </label>
                    <select
                      id={categoryFilterId}
                      className="vs-input"
                      value={categoryFilter}
                      onChange={(e) => {
                        setCategoryFilter(e.target.value as '' | ConcernCategory)
                        setOffset(0)
                      }}
                    >
                      {CONCERN_CATEGORY_FILTERS.map((opt) => (
                        <option key={opt.label} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="vs-row-actions">
                    <Button type="submit" variant="primary">
                      <Icon name="search" size={16} />
                      <span>Filter</span>
                    </Button>
                    <Button type="button" variant="secondary" onClick={handleResetFilters}>
                      Reset
                    </Button>
                  </div>
                </form>

                {loadingConcerns ? (
                  <Skeleton lines={5} label="Loading parent concerns" />
                ) : concernsState.items.length === 0 ? (
                  <EmptyState
                    icon="lifeBuoy"
                    title="No parent concerns found"
                    description="Tickets raised by parents in the mobile portal will appear here with SLA timers."
                  />
                ) : (
                  <Table
                    caption="School parent concern tickets"
                    columns={concernColumns}
                    rows={concernsState.items}
                    getRowKey={(row) => row.id}
                  />
                )}

                <div className="vs-pagination">
                  <span className="vs-cell-sub tabular-nums">
                    {concernsState.total === 0
                      ? 'No matching tickets'
                      : `Showing ${rangeStart}–${rangeEnd} of ${concernsState.total}`}
                  </span>
                  <div className="vs-row-actions">
                    <Button
                      variant="secondary"
                      disabled={!hasPrev || loadingConcerns}
                      onClick={() => setOffset((prev) => Math.max(0, prev - PAGE_LIMIT))}
                    >
                      Previous
                    </Button>
                    <Button
                      variant="secondary"
                      disabled={!hasNext || loadingConcerns}
                      onClick={() => setOffset((prev) => prev + PAGE_LIMIT)}
                    >
                      Next
                    </Button>
                  </div>
                </div>
              </>
            ) : (
              <div className="vs-stack">
                <div className="vs-filter-form">
                  <div className="vs-field">
                    <label htmlFor={yearFilterId} className="vs-label">
                      Academic Year
                    </label>
                    <select
                      id={yearFilterId}
                      className="vs-input"
                      value={selectedYearId}
                      onChange={(e) => setSelectedYearId(e.target.value)}
                    >
                      <option value="">Current academic year</option>
                      {years.map((yr) => (
                        <option key={yr.id} value={yr.id}>
                          {yr.name}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                {loadingSla ? (
                  <Skeleton lines={4} label="Computing live Trust SLA metrics" />
                ) : !scorecard || scorecard.metrics.length === 0 ? (
                  <EmptyState
                    icon="check"
                    title="No active Trust commitments"
                    description="Enable SLA targets to measure school responsiveness from real activity logs."
                  />
                ) : (
                  <div className="vs-stack">
                    {scorecard.metrics.map((metric) => {
                      const statusMeta = formatTrustSlaStatusLabel(metric.status_tag)
                      return (
                        <div key={metric.metric_key} className="vs-card vs-card--subtle">
                          <div className="vs-card-row">
                            <div className="vs-cell-stack">
                              <span className="vs-cell-primary">{metric.display_title}</span>
                              <span className="vs-cell-sub">
                                Target: {metric.target_label} · Actual: {metric.actual_label}
                              </span>
                            </div>
                            <Badge variant={statusMeta.variant}>{statusMeta.label}</Badge>
                          </div>
                        </div>
                      )
                    })}
                  </div>
                )}
              </div>
            )}
          </div>
        </CardBody>
      </Card>

      {selectedConcernId ? (
        <ConcernDetailModal
          key={`concern-${selectedConcernId}-${reloadTick}`}
          concernId={selectedConcernId}
          teachers={teachers}
          onClose={() => setSelectedConcernId(null)}
          onUpdated={(updated) => {
            setSelectedConcernId(null)
            setBannerMessage(
              `Concern ${updated.ticket_code} updated (${formatConcernStatusLabel(updated.status).label}).`,
            )
            setReloadTick((prev) => prev + 1)
          }}
        />
      ) : null}

      {editSlasOpen && slaState.yearId ? (
        <TrustSlaTargetsModal
          key={`sla-edit-${slaState.yearId}-${reloadTick}`}
          academicYearId={slaState.yearId}
          academicYearName={slaState.yearName}
          initialItems={slaState.configItems}
          onClose={() => setEditSlasOpen(false)}
          onSaved={() => {
            setEditSlasOpen(false)
            setBannerMessage('School Trust SLA commitments updated.')
            setReloadTick((prev) => prev + 1)
          }}
        />
      ) : null}
    </div>
  )
}
