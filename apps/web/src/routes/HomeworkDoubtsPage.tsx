// School Admin oversight console for homework submission progress and student doubt SLAs.

import { useEffect, useId, useState, type FormEvent } from 'react'
import { fetchSections } from '../api/academicApi'
import { ApiError } from '../api/client'
import {
  fetchSchoolDoubtsOverview,
  fetchSchoolHomeworkOverview,
} from '../api/homeworkDoubtsApi'
import { fetchSubjects } from '../api/syllabusApi'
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
  Skeleton,
  Table,
  type TableColumn,
} from '../components/ui'
import type { SchoolSection } from '../types/academic'
import type {
  DoubtStatus,
  HomeworkStatus,
  SchoolAdminDoubtItem,
  SchoolDoubtSummary,
  SchoolHomeworkItem,
  SchoolHomeworkSummary,
} from '../types/homeworkDoubts'
import type { SubjectItem } from '../types/syllabus'
import { formatAcademicErrorMessage } from '../utils/academicErrors'
import {
  formatCount,
  formatDateTime,
  formatDoubtStatusLabel,
  formatHomeworkStatusLabel,
  formatSchoolStatusLabel,
  formatShortDate,
} from '../utils/labels'

type OversightTab = 'HOMEWORK' | 'DOUBTS'

const PAGE_LIMIT = 20

const HOMEWORK_STATUS_FILTERS: readonly { value: '' | HomeworkStatus; label: string }[] = [
  { value: '', label: 'All statuses' },
  { value: 'PUBLISHED', label: 'Published' },
  { value: 'DRAFT', label: 'Draft' },
  { value: 'CLOSED', label: 'Closed' },
]

const DOUBT_STATUS_FILTERS: readonly { value: '' | DoubtStatus; label: string }[] = [
  { value: '', label: 'All doubts' },
  { value: 'OPEN', label: 'Open' },
  { value: 'ANSWERED', label: 'Answered' },
  { value: 'RESOLVED', label: 'Resolved' },
]

export default function HomeworkDoubtsPage() {
  const { school } = useAuth()
  const isApproved = school?.status === 'APPROVED'
  const schoolStatusMeta = formatSchoolStatusLabel(school?.status)

  const searchInputId = useId()
  const sectionFilterId = useId()
  const subjectFilterId = useId()
  const statusFilterId = useId()

  const [activeTab, setActiveTab] = useState<OversightTab>('HOMEWORK')
  const [sectionId, setSectionId] = useState('')
  const [subjectId, setSubjectId] = useState('')
  const [homeworkStatus, setHomeworkStatus] = useState<'' | HomeworkStatus>('')
  const [doubtStatus, setDoubtStatus] = useState<'' | DoubtStatus>('')
  const [draftSearch, setDraftSearch] = useState('')
  const [committedSearch, setCommittedSearch] = useState('')
  const [offset, setOffset] = useState(0)
  const [reloadTick, setReloadTick] = useState(0)

  const [sections, setSections] = useState<SchoolSection[]>([])
  const [subjects, setSubjects] = useState<SubjectItem[]>([])

  const [hwState, setHwState] = useState<{
    loadedKey: string | null
    summary: SchoolHomeworkSummary | null
    items: SchoolHomeworkItem[]
    total: number
    error: string | null
    requestId: string | null
  }>({
    loadedKey: null,
    summary: null,
    items: [],
    total: 0,
    error: null,
    requestId: null,
  })

  const [doubtState, setDoubtState] = useState<{
    loadedKey: string | null
    summary: SchoolDoubtSummary | null
    items: SchoolAdminDoubtItem[]
    total: number
    error: string | null
    requestId: string | null
  }>({
    loadedKey: null,
    summary: null,
    items: [],
    total: 0,
    error: null,
    requestId: null,
  })

  const baseFilterKey = isApproved ? `${school?.id ?? ''}` : null
  useEffect(() => {
    if (!baseFilterKey) {
      return
    }
    let active = true
    const controller = new AbortController()
    Promise.all([
      fetchSections({ isActive: true, limit: 100, offset: 0, signal: controller.signal }),
      fetchSubjects({ includeInactive: false, limit: 100, offset: 0, signal: controller.signal }),
    ])
      .then(([secRes, subjRes]) => {
        if (!active) {
          return
        }
        setSections(secRes.items)
        setSubjects(subjRes.items)
      })
      .catch(() => {
        // Dropdown options remain optional so oversight views stay usable if setup lists fail.
      })
    return () => {
      active = false
      controller.abort()
    }
  }, [baseFilterKey])

  const hwFetchKey =
    isApproved && activeTab === 'HOMEWORK'
      ? `${school?.id ?? ''}|${sectionId}|${subjectId}|${homeworkStatus}|${committedSearch}|${offset}|${reloadTick}`
      : null

  const doubtFetchKey =
    isApproved && activeTab === 'DOUBTS'
      ? `${school?.id ?? ''}|${sectionId}|${subjectId}|${doubtStatus}|${committedSearch}|${offset}|${reloadTick}`
      : null

  useEffect(() => {
    if (!hwFetchKey) {
      return
    }
    let active = true
    const controller = new AbortController()
    fetchSchoolHomeworkOverview({
      sectionId: sectionId || null,
      subjectId: subjectId || null,
      status: homeworkStatus || null,
      search: committedSearch || null,
      limit: PAGE_LIMIT,
      offset,
      signal: controller.signal,
    })
      .then((res) => {
        if (!active) {
          return
        }
        setHwState({
          loadedKey: hwFetchKey,
          summary: res.summary,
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
        setHwState((prev) => ({
          ...prev,
          loadedKey: hwFetchKey,
          error: formatAcademicErrorMessage(err, 'Could not load homework overview.'),
          requestId: err instanceof ApiError ? err.requestId : null,
        }))
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [hwFetchKey, sectionId, subjectId, homeworkStatus, committedSearch, offset])

  useEffect(() => {
    if (!doubtFetchKey) {
      return
    }
    let active = true
    const controller = new AbortController()
    fetchSchoolDoubtsOverview({
      sectionId: sectionId || null,
      subjectId: subjectId || null,
      status: doubtStatus || null,
      search: committedSearch || null,
      limit: PAGE_LIMIT,
      offset,
      signal: controller.signal,
    })
      .then((res) => {
        if (!active) {
          return
        }
        setDoubtState({
          loadedKey: doubtFetchKey,
          summary: res.summary,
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
        setDoubtState((prev) => ({
          ...prev,
          loadedKey: doubtFetchKey,
          error: formatAcademicErrorMessage(err, 'Could not load student doubts.'),
          requestId: err instanceof ApiError ? err.requestId : null,
        }))
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [doubtFetchKey, sectionId, subjectId, doubtStatus, committedSearch, offset])

  if (school && !isApproved) {
    return (
      <Alert
        variant="warning"
        title="School approval required"
        message={`Your school status is currently ${schoolStatusMeta.label.toLowerCase()}. Homework and doubt monitoring unlocks once your school registration is approved.`}
      />
    )
  }

  const loading =
    activeTab === 'HOMEWORK'
      ? Boolean(hwFetchKey) && hwState.loadedKey !== hwFetchKey
      : Boolean(doubtFetchKey) && doubtState.loadedKey !== doubtFetchKey

  const activeError = activeTab === 'HOMEWORK' ? hwState.error : doubtState.error
  const activeRequestId = activeTab === 'HOMEWORK' ? hwState.requestId : doubtState.requestId
  const activeTotal = activeTab === 'HOMEWORK' ? hwState.total : doubtState.total
  const activeCount = activeTab === 'HOMEWORK' ? hwState.items.length : doubtState.items.length

  function handleTabChange(nextTab: OversightTab) {
    if (nextTab === activeTab) {
      return
    }
    setActiveTab(nextTab)
    setDraftSearch('')
    setCommittedSearch('')
    setOffset(0)
  }

  function handleSearchSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setCommittedSearch(draftSearch.trim())
    setOffset(0)
  }

  function handleResetFilters() {
    setSectionId('')
    setSubjectId('')
    setHomeworkStatus('')
    setDoubtStatus('')
    setDraftSearch('')
    setCommittedSearch('')
    setOffset(0)
  }

  const homeworkColumns: readonly TableColumn<SchoolHomeworkItem>[] = [
    {
      key: 'title',
      header: 'Homework & Class',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">{row.title}</span>
          <span className="vs-cell-sub">
            {row.class_name} — {row.section_name} · {row.subject_name}
            {row.topic_title ? ` · ${row.topic_title}` : ''}
          </span>
        </div>
      ),
    },
    {
      key: 'due_at',
      header: 'Due Date',
      noWrap: true,
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="tabular-nums">{formatShortDate(row.due_at)}</span>
          <span className="vs-cell-sub">
            {row.max_marks ? `${row.max_marks} marks` : 'Ungraded check'}
          </span>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      noWrap: true,
      render: (row) => {
        const meta = formatHomeworkStatusLabel(row.status)
        return <Badge variant={meta.variant}>{meta.label}</Badge>
      },
    },
    {
      key: 'progress',
      header: 'Submissions & Grading',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="tabular-nums">
            {row.submitted_count} of {row.total_enrolled} submitted
          </span>
          <span className="vs-cell-sub tabular-nums">
            {formatCount(row.graded_count, 'submission')} graded
          </span>
        </div>
      ),
    },
    {
      key: 'teacher',
      header: 'Assigned By',
      render: (row) => (
        <div className="vs-cell-stack">
          <span>{row.created_by_name}</span>
          <span className="vs-cell-sub">
            {row.attachments.length > 0
              ? formatCount(row.attachments.length, 'attached file')
              : 'No attachments'}
          </span>
        </div>
      ),
    },
  ]

  const doubtColumns: readonly TableColumn<SchoolAdminDoubtItem>[] = [
    {
      key: 'question',
      header: 'Doubt & Subject',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">{row.title}</span>
          <span className="vs-cell-sub">
            {row.class_name} — {row.section_name} · {row.subject_name}
          </span>
        </div>
      ),
    },
    {
      key: 'participants',
      header: 'Student & Teacher',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">{row.student_name}</span>
          <span className="vs-cell-sub">
            {row.assigned_teacher_name
              ? `Teacher: ${row.assigned_teacher_name}`
              : 'Awaiting teacher pickup'}
          </span>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      noWrap: true,
      render: (row) => {
        const meta = formatDoubtStatusLabel(row.status)
        return <Badge variant={meta.variant}>{meta.label}</Badge>
      },
    },
    {
      key: 'activity',
      header: 'Replies & Asked On',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="tabular-nums">{formatCount(row.message_count, 'message')}</span>
          <span className="vs-cell-sub tabular-nums">
            Asked {formatShortDate(row.created_at)}
          </span>
        </div>
      ),
    },
    {
      key: 'sla',
      header: 'Resolution',
      noWrap: true,
      render: (row) => (
        <span className="tabular-nums">
          {row.resolved_at
            ? `Resolved ${formatShortDate(row.resolved_at)}`
            : row.last_message_at
              ? `Active ${formatDateTime(row.last_message_at)}`
              : 'Waiting'}
        </span>
      ),
    },
  ]

  const rangeStart = activeTotal === 0 ? 0 : offset + 1
  const rangeEnd = Math.min(offset + activeCount, activeTotal)
  const hasPrev = offset > 0
  const hasNext = offset + PAGE_LIMIT < activeTotal

  return (
    <div className="vs-stack">
      {activeError ? (
        <Alert
          variant="error"
          title="Could not load academic activity"
          message={activeError}
          requestId={activeRequestId}
          onRetry={() => setReloadTick((prev) => prev + 1)}
        />
      ) : null}

      {activeTab === 'HOMEWORK' && hwState.summary ? (
        <section className="vs-kpi-grid--4" aria-label="School homework summary metrics">
          <div className="vs-kpi-card">
            <div className="vs-kpi-card__top">
              <p className="vs-kpi-card__label">Total Assignments</p>
              <span className="vs-kpi-card__icon vs-kpi-icon--accent">
                <Icon name="bookOpen" size={18} />
              </span>
            </div>
            <p className="vs-kpi-card__value tabular-nums">
              {hwState.summary.total_assignments}
            </p>
            <p className="vs-kpi-card__hint tabular-nums">
              {hwState.summary.draft_assignments} draft saved
            </p>
          </div>
          <div className="vs-kpi-card">
            <div className="vs-kpi-card__top">
              <p className="vs-kpi-card__label">Published Tasks</p>
              <span className="vs-kpi-card__icon vs-kpi-icon--success">
                <Icon name="check" size={18} />
              </span>
            </div>
            <p className="vs-kpi-card__value tabular-nums">
              {hwState.summary.published_assignments}
            </p>
            <p className="vs-kpi-card__hint tabular-nums">
              {hwState.summary.closed_assignments} closed
            </p>
          </div>
          <div className="vs-kpi-card">
            <div className="vs-kpi-card__top">
              <p className="vs-kpi-card__label">Submissions Received</p>
              <span className="vs-kpi-card__icon vs-kpi-icon--accent">
                <Icon name="users" size={18} />
              </span>
            </div>
            <p className="vs-kpi-card__value tabular-nums">
              {hwState.summary.total_submissions}
            </p>
            <p className="vs-kpi-card__hint">Across active classes</p>
          </div>
          <div className="vs-kpi-card">
            <div className="vs-kpi-card__top">
              <p className="vs-kpi-card__label">Reviewed & Graded</p>
              <span className="vs-kpi-card__icon vs-kpi-icon--success">
                <Icon name="attendance" size={18} />
              </span>
            </div>
            <p className="vs-kpi-card__value tabular-nums">
              {hwState.summary.graded_submissions}
            </p>
            <p className="vs-kpi-card__hint">Teacher feedback saved</p>
          </div>
        </section>
      ) : null}

      {activeTab === 'DOUBTS' && doubtState.summary ? (
        <section className="vs-kpi-grid--4" aria-label="Student doubt response metrics">
          <div className="vs-kpi-card">
            <div className="vs-kpi-card__top">
              <p className="vs-kpi-card__label">Total Doubts</p>
              <span className="vs-kpi-card__icon vs-kpi-icon--accent">
                <Icon name="bookOpen" size={18} />
              </span>
            </div>
            <p className="vs-kpi-card__value tabular-nums">
              {doubtState.summary.total_threads}
            </p>
            <p className="vs-kpi-card__hint">Across all sections</p>
          </div>
          <div className="vs-kpi-card">
            <div className="vs-kpi-card__top">
              <p className="vs-kpi-card__label">Awaiting Reply</p>
              <span className="vs-kpi-card__icon vs-kpi-icon--warning">
                <Icon name="warning" size={18} />
              </span>
            </div>
            <p className="vs-kpi-card__value tabular-nums">
              {doubtState.summary.open_threads}
            </p>
            <p className="vs-kpi-card__hint">Needs teacher answer</p>
          </div>
          <div className="vs-kpi-card">
            <div className="vs-kpi-card__top">
              <p className="vs-kpi-card__label">Answered & Resolved</p>
              <span className="vs-kpi-card__icon vs-kpi-icon--success">
                <Icon name="check" size={18} />
              </span>
            </div>
            <p className="vs-kpi-card__value tabular-nums">
              {doubtState.summary.answered_threads + doubtState.summary.resolved_threads}
            </p>
            <p className="vs-kpi-card__hint tabular-nums">
              {doubtState.summary.resolved_threads} resolved
            </p>
          </div>
          <div className="vs-kpi-card">
            <div className="vs-kpi-card__top">
              <p className="vs-kpi-card__label">Open Over 24 Hours</p>
              <span
                className={`vs-kpi-card__icon ${
                  doubtState.summary.open_over_24h > 0
                    ? 'vs-kpi-icon--warning'
                    : 'vs-kpi-icon--neutral'
                }`}
              >
                <Icon name="info" size={18} />
              </span>
            </div>
            <p className="vs-kpi-card__value tabular-nums">
              {doubtState.summary.open_over_24h}
            </p>
            <p className="vs-kpi-card__hint">Older unanswered doubts</p>
          </div>
        </section>
      ) : null}

      <Card>
        <CardHeader
          title="Homework & Student Doubts Oversight"
          subtitle="Monitor class assignment completion and check that student doubts receive timely teacher replies."
          actions={
            <Button
              variant="secondary"
              isLoading={loading}
              loadingLabel="Refreshing..."
              onClick={() => setReloadTick((prev) => prev + 1)}
            >
              <Icon name="refresh" size={16} />
              <span>Refresh</span>
            </Button>
          }
        />
        <CardBody>
          <div className="vs-stack">
            <div className="vs-filter-bar">
              <div className="vs-filter-pills" role="tablist" aria-label="Academic monitoring tabs">
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === 'HOMEWORK'}
                  className={`vs-tab-btn${activeTab === 'HOMEWORK' ? ' vs-tab-btn--active' : ''}`}
                  onClick={() => handleTabChange('HOMEWORK')}
                >
                  Homework Oversight
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === 'DOUBTS'}
                  className={`vs-tab-btn${activeTab === 'DOUBTS' ? ' vs-tab-btn--active' : ''}`}
                  onClick={() => handleTabChange('DOUBTS')}
                >
                  Student Doubts
                </button>
              </div>
            </div>

            <form className="vs-filter-form" onSubmit={handleSearchSubmit}>
              <div className="vs-field">
                <label htmlFor={searchInputId} className="vs-label">
                  Search Title
                </label>
                <input
                  id={searchInputId}
                  type="search"
                  className="vs-input"
                  value={draftSearch}
                  placeholder={
                    activeTab === 'HOMEWORK'
                      ? 'Search homework title...'
                      : 'Search doubt question...'
                  }
                  onChange={(e) => setDraftSearch(e.target.value)}
                />
              </div>

              <div className="vs-field">
                <label htmlFor={sectionFilterId} className="vs-label">
                  Section
                </label>
                <select
                  id={sectionFilterId}
                  className="vs-input"
                  value={sectionId}
                  onChange={(e) => {
                    setSectionId(e.target.value)
                    setOffset(0)
                  }}
                >
                  <option value="">All sections</option>
                  {sections.map((sec) => (
                    <option key={sec.id} value={sec.id}>
                      {sec.class_name} — {sec.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="vs-field">
                <label htmlFor={subjectFilterId} className="vs-label">
                  Subject
                </label>
                <select
                  id={subjectFilterId}
                  className="vs-input"
                  value={subjectId}
                  onChange={(e) => {
                    setSubjectId(e.target.value)
                    setOffset(0)
                  }}
                >
                  <option value="">All subjects</option>
                  {subjects.map((subj) => (
                    <option key={subj.id} value={subj.id}>
                      {subj.name} ({subj.code})
                    </option>
                  ))}
                </select>
              </div>

              <div className="vs-field">
                <label htmlFor={statusFilterId} className="vs-label">
                  Status
                </label>
                {activeTab === 'HOMEWORK' ? (
                  <select
                    id={statusFilterId}
                    className="vs-input"
                    value={homeworkStatus}
                    onChange={(e) => {
                      setHomeworkStatus(e.target.value as '' | HomeworkStatus)
                      setOffset(0)
                    }}
                  >
                    {HOMEWORK_STATUS_FILTERS.map((opt) => (
                      <option key={opt.label} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                ) : (
                  <select
                    id={statusFilterId}
                    className="vs-input"
                    value={doubtStatus}
                    onChange={(e) => {
                      setDoubtStatus(e.target.value as '' | DoubtStatus)
                      setOffset(0)
                    }}
                  >
                    {DOUBT_STATUS_FILTERS.map((opt) => (
                      <option key={opt.label} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                )}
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

            {loading ? (
              <Skeleton lines={5} label="Loading records" />
            ) : activeTab === 'HOMEWORK' ? (
              hwState.items.length === 0 ? (
                <EmptyState
                  icon="bookOpen"
                  title="No homework tasks found"
                  description="Homework created by teachers in the mobile portal will appear here for school-wide tracking."
                />
              ) : (
                <Table
                  caption="School homework oversight list"
                  columns={homeworkColumns}
                  rows={hwState.items}
                  getRowKey={(row) => row.id}
                />
              )
            ) : doubtState.items.length === 0 ? (
              <EmptyState
                icon="info"
                title="No student doubts found"
                description="Student questions and teacher response timelines appear here once students start asking doubts."
              />
            ) : (
              <Table
                caption="Student doubts oversight list"
                columns={doubtColumns}
                rows={doubtState.items}
                getRowKey={(row) => row.id}
              />
            )}

            <div className="vs-pagination">
              <span className="vs-cell-sub tabular-nums">
                {activeTotal === 0
                  ? 'No matching records'
                  : `Showing ${rangeStart}–${rangeEnd} of ${activeTotal}`}
              </span>
              <div className="vs-row-actions">
                <Button
                  variant="secondary"
                  disabled={!hasPrev || loading}
                  onClick={() => setOffset((prev) => Math.max(0, prev - PAGE_LIMIT))}
                >
                  Previous
                </Button>
                <Button
                  variant="secondary"
                  disabled={!hasNext || loading}
                  onClick={() => setOffset((prev) => prev + PAGE_LIMIT)}
                >
                  Next
                </Button>
              </div>
            </div>
          </div>
        </CardBody>
      </Card>
    </div>
  )
}
