// School Admin Audit History viewer scoped to the signed-in school with plain-language summaries.

import { useEffect, useId, useState, type FormEvent } from 'react'
import { ApiError } from '../api/client'
import { fetchSchoolAuditLogs } from '../api/schoolPeopleApi'
import { useAuth } from '../auth/useAuth'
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
import type { SchoolAuditLogItem } from '../types/people'
import {
  formatAuditActionLabel,
  formatAuditDetails,
  formatAuditEntityLabel,
  formatDateTime,
  formatRoleLabel,
  formatSchoolStatusLabel,
} from '../utils/labels'
import { formatOnboardingErrorMessage } from '../utils/onboardingErrors'

const PAGE_LIMIT = 20

const SCHOOL_ACTION_OPTIONS: readonly { value: string; label: string }[] = [
  { value: '', label: 'All events' },
  { value: 'STUDENT_PROVISIONED', label: 'Student added' },
  { value: 'STUDENT_ACTIVATED', label: 'Student account activated' },
  { value: 'STUDENT_ACTIVATION_CODE_REISSUED', label: 'Activation code reissued' },
  { value: 'STUDENT_PROFILE_UPDATED', label: 'Student profile updated' },
  { value: 'PARENT_STUDENT_LINKED', label: 'Parent linked to student' },
  { value: 'PARENT_STUDENT_LINK_REVOKED', label: 'Parent link revoked' },
  { value: 'PARENT_CONSENT_RECORDED', label: 'Consent decision recorded' },
  { value: 'INVITE_CREATED', label: 'Invitation sent' },
  { value: 'INVITE_ACCEPTED', label: 'Invitation accepted' },
  { value: 'TEACHER_PROFILE_UPDATED', label: 'Teacher profile updated' },
  { value: 'PARENT_PROFILE_UPDATED', label: 'Parent profile updated' },
  { value: 'ASSISTED_RESET_ISSUED', label: 'Assisted password reset code issued' },
  { value: 'SCHOOL_TIMEZONE_UPDATED', label: 'School timezone updated' },
  { value: 'ACADEMIC_YEAR_CREATED', label: 'Academic year created' },
  { value: 'CLASS_CREATED', label: 'Class created' },
  { value: 'SECTION_CREATED', label: 'Section created' },
  { value: 'TEACHER_SECTION_ASSIGNED', label: 'Teacher assigned to section' },
  { value: 'STUDENT_ENROLLED', label: 'Student enrolled in section' },
  { value: 'STUDENT_ENROLMENT_TRANSFERRED', label: 'Student transferred between sections' },
  { value: 'STUDENT_ENROLMENT_WITHDRAWN', label: 'Student withdrawn from section' },
  { value: 'ATTENDANCE_MARKED', label: 'Attendance marked' },
  { value: 'ATTENDANCE_ADMIN_LATE_MARK', label: 'Late attendance recorded by admin' },
  { value: 'ATTENDANCE_CORRECTED', label: 'Attendance corrected' },
  { value: 'ATTENDANCE_ADMIN_OVERRIDE', label: 'Attendance overridden by admin' },
  { value: 'ATTENDANCE_SESSION_SUBMITTED', label: 'Attendance saved for section' },
  { value: 'ATTENDANCE_SESSION_LOCKED', label: 'Attendance locked' },
  { value: 'ATTENDANCE_SESSION_UNLOCKED', label: 'Attendance unlocked' },
  { value: 'CARD_SCAN_BLOCKED_CONSENT', label: 'Card scan blocked (missing consent)' },
  { value: 'HOMEWORK_CREATED', label: 'Homework task created' },
  { value: 'HOMEWORK_SUBMITTED', label: 'Homework submitted by student' },
  { value: 'HOMEWORK_GRADED', label: 'Homework reviewed and graded' },
  { value: 'HOMEWORK_REMINDER_SENT', label: 'Homework reminder sent' },
  { value: 'DOUBT_CREATED', label: 'Student doubt asked' },
  { value: 'DOUBT_REPLIED', label: 'Teacher replied to doubt' },
  { value: 'DOUBT_RESOLVED', label: 'Student doubt marked resolved' },
  { value: 'SCHOOL_STUDY_HINTS_UPDATED', label: 'Study Mode hints setting updated' },
  { value: 'QUESTION_PAPER_REVIEWED', label: 'Question paper reviewed' },
  { value: 'ASSESSMENT_PUBLISHED', label: 'Assessment results published' },
  { value: 'MARKS_OVERRIDDEN', label: 'Published marks updated by admin' },
  { value: 'TERM_REPORT_CARD_LOCKED', label: 'Term report cards locked' },
  { value: 'FEE_STRUCTURE_CREATED', label: 'Fee item added' },
  { value: 'FEE_INVOICES_GENERATED', label: 'Fee invoices generated' },
  { value: 'FEE_PAYMENT_RECORDED', label: 'Fee receipt recorded' },
  { value: 'FEE_REMINDER_SENT', label: 'Fee reminder sent' },
  { value: 'CONCERN_RAISED', label: 'Parent concern submitted' },
  { value: 'CONCERN_RESOLVED', label: 'Concern resolved' },
  { value: 'TRUST_SLA_UPDATED', label: 'Trust commitments updated' },
]

const SCHOOL_ENTITY_OPTIONS: readonly { value: string; label: string }[] = [
  { value: '', label: 'All categories' },
  { value: 'student_profile', label: 'Student profile' },
  { value: 'parent_student', label: 'Parent link' },
  { value: 'parent_consent', label: 'Guardian consent' },
  { value: 'invite', label: 'Invitation' },
  { value: 'user', label: 'Account' },
  { value: 'password_reset_token', label: 'Password reset' },
  { value: 'academic_year', label: 'Academic year' },
  { value: 'school_class', label: 'Class' },
  { value: 'section', label: 'Section' },
  { value: 'teacher_section_assignment', label: 'Teacher assignment' },
  { value: 'student_enrolment', label: 'Student enrolment' },
  { value: 'attendance_session', label: 'Attendance session' },
  { value: 'attendance_record', label: 'Attendance record' },
  { value: 'homework_assignment', label: 'Homework task' },
  { value: 'homework_submission', label: 'Homework submission' },
  { value: 'doubt_thread', label: 'Student doubt' },
  { value: 'question_bank_item', label: 'Question bank item' },
  { value: 'quiz', label: 'Quiz' },
  { value: 'question_paper', label: 'Question paper' },
  { value: 'assessment', label: 'Assessment' },
  { value: 'student_mark', label: 'Exam marks' },
  { value: 'report_card_note', label: 'Report card note' },
  { value: 'fee_structure', label: 'Fee item' },
  { value: 'student_fee_invoice', label: 'Fee invoice' },
  { value: 'fee_payment', label: 'Fee receipt' },
  { value: 'parent_concern', label: 'Parent concern' },
  { value: 'school_trust_sla', label: 'Trust SLA' },
  { value: 'school', label: 'School' },
]

export default function SchoolAuditPage() {
  const { school } = useAuth()
  const isApproved = school?.status === 'APPROVED'
  const statusMeta = formatSchoolStatusLabel(school?.status)

  const [draftAction, setDraftAction] = useState('')
  const [draftEntity, setDraftEntity] = useState('')
  const [draftFromDate, setDraftFromDate] = useState('')
  const [draftToDate, setDraftToDate] = useState('')
  const [filterValidationError, setFilterValidationError] = useState<string | null>(null)

  const [appliedFilters, setAppliedFilters] = useState({
    action: '',
    entityType: '',
    fromDate: '',
    toDate: '',
  })
  const [offset, setOffset] = useState(0)
  const [reloadTick, setReloadTick] = useState(0)
  const [items, setItems] = useState<SchoolAuditLogItem[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(Boolean(isApproved))
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)

  const actionSelectId = useId()
  const categorySelectId = useId()

  useEffect(() => {
    if (!isApproved) {
      return
    }
    let active = true
    const controller = new AbortController()
    const fromDt = appliedFilters.fromDate ? `${appliedFilters.fromDate}T00:00:00Z` : null
    const toDt = appliedFilters.toDate ? `${appliedFilters.toDate}T23:59:59Z` : null

    fetchSchoolAuditLogs({
      limit: PAGE_LIMIT,
      offset,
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
        setErrorMessage(formatOnboardingErrorMessage(err, 'Could not load school audit logs.'))
        if (err instanceof ApiError) {
          setRequestId(err.requestId)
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
  }, [isApproved, appliedFilters, offset, reloadTick])

  function triggerReload() {
    setLoading(true)
    setErrorMessage(null)
    setRequestId(null)
    setReloadTick((prev) => prev + 1)
  }

  function handleApplyFilters(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (draftFromDate && draftToDate && draftFromDate > draftToDate) {
      setFilterValidationError('End date must be on or after start date.')
      return
    }
    setFilterValidationError(null)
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
    setFilterValidationError(null)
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
    setReloadTick((prev) => prev + 1)
  }

  function handlePageChange(nextOffset: number) {
    setLoading(true)
    setErrorMessage(null)
    setRequestId(null)
    setOffset(nextOffset)
  }

  if (school && !isApproved) {
    return (
      <Alert
        variant="warning"
        title="School approval required"
        message={`Your school status is currently ${statusMeta.label.toLowerCase()}. School activity logs unlock after your registration is approved.`}
      />
    )
  }

  const columns: readonly TableColumn<SchoolAuditLogItem>[] = [
    {
      key: 'created_at',
      header: 'When',
      noWrap: true,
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
      key: 'student_name',
      header: 'Student',
      render: (row) =>
        row.student_name ? (
          <span className="vs-cell-primary">{row.student_name}</span>
        ) : (
          <span className="vs-cell-sub">—</span>
        ),
    },
    {
      key: 'parent_name',
      header: 'Parent',
      render: (row) =>
        row.parent_name ? (
          <span>{row.parent_name}</span>
        ) : (
          <span className="vs-cell-sub">—</span>
        ),
    },
    {
      key: 'entity',
      header: 'Category',
      noWrap: true,
      render: (row) => <span>{formatAuditEntityLabel(row.entity_type)}</span>,
    },
    {
      key: 'actor',
      header: 'Performed By',
      noWrap: true,
      render: (row) => <span>{formatRoleLabel(row.actor_role)}</span>,
    },
    {
      key: 'details',
      header: 'Summary',
      render: (row) => {
        const details = formatAuditDetails({
          before: row.before_state,
          after: row.after_state,
        })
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
          title="School Audit History"
          subtitle="Immutable activity log covering onboarding, parent links, consent choices, and academic updates for your school."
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
                  {SCHOOL_ACTION_OPTIONS.map((opt) => (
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
                  {SCHOOL_ENTITY_OPTIONS.map((opt) => (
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
                onChange={(e) => {
                  setDraftFromDate(e.target.value)
                  setFilterValidationError(null)
                }}
              />

              <Input
                label="To Date"
                name="to_date"
                type="date"
                value={draftToDate}
                onChange={(e) => {
                  setDraftToDate(e.target.value)
                  setFilterValidationError(null)
                }}
                error={filterValidationError ?? undefined}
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
              <Skeleton lines={5} label="Loading school audit history" />
            ) : errorMessage && items.length === 0 ? null : items.length === 0 ? (
              <EmptyState
                icon="audit"
                title="No activity recorded"
                description="No school activity logs match your current filters."
                action={
                  appliedFilters.action ||
                  appliedFilters.entityType ||
                  appliedFilters.fromDate ||
                  appliedFilters.toDate ? (
                    <Button variant="secondary" onClick={handleClearFilters}>
                      Reset Filters
                    </Button>
                  ) : undefined
                }
              />
            ) : (
              <>
                <Table
                  caption="School audit activity ledger"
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
