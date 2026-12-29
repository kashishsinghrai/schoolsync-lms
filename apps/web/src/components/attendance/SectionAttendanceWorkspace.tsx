// Interactive section attendance workspace covering roster marking, card scans, corrections, and locks.

import { useEffect, useId, useMemo, useRef, useState, type FormEvent } from 'react'
import {
  fetchSectionAttendance,
  lockAttendanceSession,
  saveSectionRosterAttendance,
  scanSectionCardAttendance,
  unlockAttendanceSession,
} from '../../api/attendanceApi'
import { ApiError } from '../../api/client'
import type {
  AttendanceEntryItem,
  AttendanceStatus,
  SectionAttendanceResponse,
} from '../../types/attendance'
import { formatAttendanceErrorMessage } from '../../utils/attendanceErrors'
import {
  formatAttendanceCaptureModeLabel,
  formatAttendanceStatusLabel,
  formatCalendarDate,
  formatDateTime,
  formatSessionStatusLabel,
} from '../../utils/labels'
import { Alert, Badge, Button, Card, CardBody, CardHeader, EmptyState, Icon, Modal, Skeleton, Table, type TableColumn } from '../ui'
import { CorrectAttendanceModal } from './CorrectAttendanceModal'

interface SectionAttendanceWorkspaceProps {
  sectionId: string
  attendanceDate: string
  syncTick?: number
  onReportDataChanged: () => void
}

interface DraftMark {
  status: AttendanceStatus | ''
  remarks: string
}

const SECTION_PAGE_LIMIT = 100

const MARKING_OPTIONS: readonly { value: AttendanceStatus; label: string }[] = [
  { value: 'PRESENT', label: 'Present' },
  { value: 'ABSENT', label: 'Absent' },
  { value: 'LATE', label: 'Late' },
  { value: 'HALF_DAY', label: 'Half day' },
  { value: 'EXCUSED', label: 'Excused' },
]

export function SectionAttendanceWorkspace({
  sectionId,
  attendanceDate,
  syncTick = 0,
  onReportDataChanged,
}: SectionAttendanceWorkspaceProps) {
  const [reloadTick, setReloadTick] = useState(0)
  const [offset, setOffset] = useState(0)
  const [data, setData] = useState<SectionAttendanceResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [loadRequestId, setLoadRequestId] = useState<string | null>(null)

  const [drafts, setDrafts] = useState<Record<string, DraftMark>>({})
  const [rosterReason, setRosterReason] = useState('')
  const [rosterReasonError, setRosterReasonError] = useState<string | null>(null)
  const [submittingRoster, setSubmittingRoster] = useState(false)

  const [cardCode, setCardCode] = useState('')
  const [cardStatus, setCardStatus] = useState<'PRESENT' | 'LATE'>('PRESENT')
  const [cardReason, setCardReason] = useState('')
  const [cardReasonError, setCardReasonError] = useState<string | null>(null)
  const [submittingCard, setSubmittingCard] = useState(false)

  const [bannerMessage, setBannerMessage] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [actionRequestId, setActionRequestId] = useState<string | null>(null)

  const [correctTarget, setCorrectTarget] = useState<AttendanceEntryItem | null>(null)
  const [confirmLockAction, setConfirmLockAction] = useState<'LOCK' | 'UNLOCK' | null>(null)
  const [togglingLock, setTogglingLock] = useState(false)

  // Stable per-edit submission UUID so network retries reuse the same client_request_id safely.
  const rosterRequestIdRef = useRef<string>(crypto.randomUUID())

  const rosterReasonInputId = useId()
  const cardCodeInputId = useId()
  const cardStatusSelectId = useId()
  const cardReasonInputId = useId()

  useEffect(() => {
    let active = true
    const controller = new AbortController()

    fetchSectionAttendance(sectionId, {
      attendanceDate,
      limit: SECTION_PAGE_LIMIT,
      offset,
      signal: controller.signal,
    })
      .then((res) => {
        if (!active) {
          return
        }
        setData(res)
        setLoadError(null)
        setLoadRequestId(null)
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        setLoadError(formatAttendanceErrorMessage(err, 'Could not load section attendance.'))
        if (err instanceof ApiError) {
          setLoadRequestId(err.requestId)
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
  }, [sectionId, attendanceDate, offset, reloadTick, syncTick])

  function reloadSection(resetDrafts = false) {
    setLoading(true)
    setLoadError(null)
    setLoadRequestId(null)
    if (resetDrafts) {
      setDrafts({})
      rosterRequestIdRef.current = crypto.randomUUID()
    }
    setReloadTick((prev) => prev + 1)
  }

  const requiresLateOrLockReason = Boolean(
    data && (data.past_teacher_cutoff || data.session_status === 'LOCKED'),
  )

  const unmarkedRows = useMemo(
    () => (data?.entries ?? []).filter((entry) => entry.marking_status === 'NOT_MARKED'),
    [data],
  )

  const stagedEntries = useMemo(() => {
    const out: { student_id: string; status: AttendanceStatus; remarks: string | null }[] = []
    for (const entry of unmarkedRows) {
      const draft = drafts[entry.student_id]
      if (draft && draft.status) {
        out.push({
          student_id: entry.student_id,
          status: draft.status,
          remarks: draft.remarks.trim() || null,
        })
      }
    }
    return out
  }, [unmarkedRows, drafts])

  function updateDraft(studentId: string, patch: Partial<DraftMark>) {
    rosterRequestIdRef.current = crypto.randomUUID()
    setDrafts((prev) => {
      const existing = prev[studentId] ?? { status: '', remarks: '' }
      return {
        ...prev,
        [studentId]: { ...existing, ...patch },
      }
    })
  }

  function handleMarkAllUnmarkedPresent() {
    rosterRequestIdRef.current = crypto.randomUUID()
    setDrafts((prev) => {
      const next = { ...prev }
      for (const row of unmarkedRows) {
        const existing = next[row.student_id]
        if (!existing?.status) {
          next[row.student_id] = { status: 'PRESENT', remarks: existing?.remarks ?? '' }
        }
      }
      return next
    })
  }

  function handleClearDrafts() {
    rosterRequestIdRef.current = crypto.randomUUID()
    setDrafts({})
    setActionError(null)
    setRosterReasonError(null)
  }

  async function handleSaveRoster(submit: boolean) {
    if (!data || submittingRoster || submittingCard || togglingLock) {
      return
    }
    const cleanedReason = rosterReason.trim()
    if (requiresLateOrLockReason && cleanedReason.length < 3) {
      setRosterReasonError(
        'Enter an administrative reason of at least 3 characters before saving past cutoff or when locked.',
      )
      return
    }

    if (!submit && stagedEntries.length === 0) {
      setActionError('Select a status for at least one unmarked student before saving a draft.')
      return
    }

    const remainingUnmarked = Math.max(data.summary.not_marked_count - stagedEntries.length, 0)
    if (submit && remainingUnmarked > 0) {
      setActionError(
        `Mark every student before submitting the section, or use Save Draft (${remainingUnmarked} ${remainingUnmarked === 1 ? 'student is' : 'students are'} still unmarked).`,
      )
      return
    }

    setRosterReasonError(null)
    setActionError(null)
    setActionRequestId(null)
    setBannerMessage(null)
    setSubmittingRoster(true)

    try {
      const updated = await saveSectionRosterAttendance(sectionId, {
        attendance_date: data.attendance_date,
        submit,
        client_request_id: rosterRequestIdRef.current,
        reason: cleanedReason || null,
        entries: stagedEntries,
      })
      setData(updated)
      setDrafts({})
      setRosterReason('')
      rosterRequestIdRef.current = crypto.randomUUID()
      setBannerMessage(
        submit
          ? `Submitted attendance for ${updated.class_name} — ${updated.section_name}.`
          : `Saved draft attendance for ${updated.class_name} — ${updated.section_name}.`,
      )
      onReportDataChanged()
    } catch (err) {
      setActionError(formatAttendanceErrorMessage(err))
      if (err instanceof ApiError) {
        setActionRequestId(err.requestId)
      }
    } finally {
      setSubmittingRoster(false)
    }
  }

  async function handleCardScan(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!data || submittingCard || submittingRoster || togglingLock) {
      return
    }
    const cleanedCode = cardCode.trim().toUpperCase()
    if (cleanedCode.length < 3) {
      setActionError('Enter a valid student attendance card code.')
      return
    }
    const cleanedReason = cardReason.trim()
    if (requiresLateOrLockReason && cleanedReason.length < 3) {
      setCardReasonError(
        'Enter an administrative reason of at least 3 characters when scanning past cutoff or on a locked session.',
      )
      return
    }

    setCardReasonError(null)
    setActionError(null)
    setActionRequestId(null)
    setBannerMessage(null)
    setSubmittingCard(true)

    try {
      const saved = await scanSectionCardAttendance(sectionId, {
        student_card_code: cleanedCode,
        attendance_date: data.attendance_date,
        status: cardStatus,
        reason: cleanedReason || null,
      })
      setCardCode('')
      setCardReason('')
      const statusMeta = formatAttendanceStatusLabel(saved.status)
      setBannerMessage(
        saved.idempotent_replay
          ? `Card ${cleanedCode} already recorded as ${statusMeta.label}.`
          : `Recorded ${statusMeta.label.toLowerCase()} via card scan for ${cleanedCode}.`,
      )
      reloadSection(false)
      onReportDataChanged()
    } catch (err) {
      setActionError(formatAttendanceErrorMessage(err))
      if (err instanceof ApiError) {
        setActionRequestId(err.requestId)
      }
    } finally {
      setSubmittingCard(false)
    }
  }

  async function handleConfirmLockToggle() {
    if (!data?.session_id || !confirmLockAction || togglingLock) {
      return
    }
    setTogglingLock(true)
    setActionError(null)
    setActionRequestId(null)
    setBannerMessage(null)

    try {
      if (confirmLockAction === 'LOCK') {
        await lockAttendanceSession(data.session_id)
        setBannerMessage(`Locked attendance session for ${data.class_name} — ${data.section_name}.`)
      } else {
        await unlockAttendanceSession(data.session_id)
        setBannerMessage(
          `Unlocked attendance session for ${data.class_name} — ${data.section_name}.`,
        )
      }
      setConfirmLockAction(null)
      reloadSection(false)
      onReportDataChanged()
    } catch (err) {
      setActionError(formatAttendanceErrorMessage(err))
      if (err instanceof ApiError) {
        setActionRequestId(err.requestId)
      }
      setConfirmLockAction(null)
    } finally {
      setTogglingLock(false)
    }
  }

  if (loading && !data) {
    return (
      <Card>
        <CardBody>
          <Skeleton lines={6} label="Loading section attendance roster" />
        </CardBody>
      </Card>
    )
  }

  if (loadError && !data) {
    return (
      <Alert
        variant="error"
        title="Could not load section attendance"
        message={loadError}
        requestId={loadRequestId}
        onRetry={() => reloadSection(false)}
      />
    )
  }

  if (!data) {
    return null
  }

  const sessionMeta = formatSessionStatusLabel(data.session_id ? data.session_status : null)
  const canLock = Boolean(data.session_id) && data.session_status !== 'LOCKED'
  const canUnlock = Boolean(data.session_id) && data.session_status === 'LOCKED'

  const columns: readonly TableColumn<AttendanceEntryItem>[] = [
    {
      key: 'student',
      header: 'Student',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">{row.full_name}</span>
          <span className="vs-cell-sub tabular-nums">
            {row.roll_number !== null ? `Roll ${row.roll_number} · ` : ''}
            Adm {row.admission_number} · Card {row.student_card_code}
          </span>
        </div>
      ),
    },
    {
      key: 'consent',
      header: 'Consent',
      noWrap: true,
      render: (row) => (
        <div className="vs-cell-stack">
          <Badge variant={row.consent_state === 'GRANTED' ? 'success' : 'warning'}>
            {row.consent_state === 'GRANTED' ? 'Granted' : 'Consent pending'}
          </Badge>
          <span className="vs-cell-sub">
            {row.attendance_card_granted ? 'Card scan ready' : 'Manual roster only'}
          </span>
        </div>
      ),
    },
    {
      key: 'mark',
      header: 'Attendance Status',
      render: (row) => {
        if (row.marking_status === 'NOT_MARKED') {
          const draft = drafts[row.student_id] ?? { status: '', remarks: '' }
          return (
            <div className="vs-cell-stack">
              <div>
                <Badge variant="neutral">Not marked</Badge>
              </div>
              <div className="vs-roster-mark-cell">
                <select
                  aria-label={`Mark status for ${row.full_name}`}
                  className="vs-select"
                  value={draft.status}
                  disabled={submittingRoster}
                  onChange={(e) =>
                    updateDraft(row.student_id, {
                      status: e.target.value as AttendanceStatus | '',
                    })
                  }
                >
                  <option value="">Not marked</option>
                  {MARKING_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
                <input
                  type="text"
                  aria-label={`Remarks for ${row.full_name}`}
                  className="vs-input"
                  maxLength={255}
                  placeholder="Optional note"
                  value={draft.remarks}
                  disabled={submittingRoster}
                  onChange={(e) => updateDraft(row.student_id, { remarks: e.target.value })}
                />
              </div>
            </div>
          )
        }

        const markMeta = formatAttendanceStatusLabel(row.status, row.marking_status)
        return (
          <div className="vs-cell-stack">
            <div className="vs-tag-list">
              <Badge variant={markMeta.variant}>{markMeta.label}</Badge>
              {row.capture_mode ? (
                <span className="vs-tag">{formatAttendanceCaptureModeLabel(row.capture_mode)}</span>
              ) : null}
            </div>
            {row.correction_reason ? (
              <span className="vs-cell-sub">Correction note: {row.correction_reason}</span>
            ) : row.late_mark_reason ? (
              <span className="vs-cell-sub">Admin note: {row.late_mark_reason}</span>
            ) : row.remarks ? (
              <span className="vs-cell-sub">Note: {row.remarks}</span>
            ) : null}
          </div>
        )
      },
    },
    {
      key: 'action',
      header: 'Action',
      noWrap: true,
      render: (row) =>
        row.marking_status === 'MARKED' && row.record_id ? (
          <Button variant="outlinePrimary" onClick={() => setCorrectTarget(row)}>
            Correct / Override
          </Button>
        ) : (
          <span className="vs-cell-sub">Mark in roster</span>
        ),
    },
  ]

  const rangeStart = data.total === 0 ? 0 : offset + 1
  const rangeEnd = Math.min(offset + data.entries.length, data.total)

  return (
    <Card>
      <CardHeader
        title={`${data.class_name} — ${data.section_name} (${formatCalendarDate(data.attendance_date)})`}
        subtitle={`${data.academic_year_name} · Teacher edit window ${data.past_teacher_cutoff ? 'closed' : `open until ${formatDateTime(data.teacher_edit_deadline_at)}`}`}
        actions={
          <div className="vs-row-actions">
            <Badge variant={sessionMeta.variant}>{sessionMeta.label}</Badge>
            {canLock ? (
              <Button
                variant="outlinePrimary"
                disabled={submittingRoster || submittingCard}
                onClick={() => setConfirmLockAction('LOCK')}
              >
                <Icon name="lock" size={16} />
                <span>Lock Session</span>
              </Button>
            ) : null}
            {canUnlock ? (
              <Button
                variant="secondary"
                disabled={submittingRoster || submittingCard}
                onClick={() => setConfirmLockAction('UNLOCK')}
              >
                Unlock Session
              </Button>
            ) : null}
            <Button
              variant="secondary"
              isLoading={loading}
              loadingLabel="Refreshing..."
              onClick={() => reloadSection(false)}
            >
              <Icon name="refresh" size={16} />
              <span>Refresh Section</span>
            </Button>
          </div>
        }
      />
      <CardBody>
        <div className="vs-stack">
          {bannerMessage ? <Alert variant="success" title="Attendance updated" message={bannerMessage} /> : null}

          {actionError ? (
            <Alert
              variant="error"
              title="Attendance update could not complete"
              message={actionError}
              requestId={actionRequestId}
              onRetry={() => reloadSection(false)}
            />
          ) : null}

          {requiresLateOrLockReason ? (
            <Alert
              variant="warning"
              title={
                data.session_status === 'LOCKED'
                  ? 'Session locked — administrative reason required'
                  : 'Past teacher edit window — administrative reason required'
              }
              message="Teachers can no longer edit this session. Any new roster marks, card scans, or record corrections saved by a school admin require an explanation of at least 3 characters."
            />
          ) : null}

          <div className="vs-tag-list" aria-label="Section attendance summary counts">
            <span className="vs-tag tabular-nums">Enrolled: {data.summary.total_students}</span>
            <span className="vs-tag tabular-nums">Present: {data.summary.present_count}</span>
            <span className="vs-tag tabular-nums">Absent: {data.summary.absent_count}</span>
            <span className="vs-tag tabular-nums">Late: {data.summary.late_count}</span>
            <span className="vs-tag tabular-nums">Not marked: {data.summary.not_marked_count}</span>
            <span className="vs-tag tabular-nums">
              Consent pending: {data.summary.consent_pending_count}
            </span>
          </div>

          <section className="vs-consent-panel" aria-label="Attendance card scan entry">
            <h3 className="vs-section-subheading">Quick Card Scan Entry</h3>
            <form className="vs-inline-card-scan" onSubmit={(e) => void handleCardScan(e)} noValidate>
              <div className="vs-field">
                <label htmlFor={cardCodeInputId} className="vs-field__label">
                  Student Card Code
                </label>
                <input
                  id={cardCodeInputId}
                  type="text"
                  className="vs-input"
                  value={cardCode}
                  disabled={submittingCard}
                  placeholder="Enter or scan card code"
                  onChange={(e) => setCardCode(e.target.value)}
                />
              </div>

              <div className="vs-field">
                <label htmlFor={cardStatusSelectId} className="vs-field__label">
                  Scan Status
                </label>
                <select
                  id={cardStatusSelectId}
                  className="vs-select"
                  value={cardStatus}
                  disabled={submittingCard}
                  onChange={(e) => setCardStatus(e.target.value as 'PRESENT' | 'LATE')}
                >
                  <option value="PRESENT">Present</option>
                  <option value="LATE">Late</option>
                </select>
              </div>

              {requiresLateOrLockReason ? (
                <div className="vs-field">
                  <label htmlFor={cardReasonInputId} className="vs-field__label">
                    <span>Admin Reason for Card Scan</span>
                    <span className="vs-field__required" aria-hidden="true">
                      {' '}
                      *
                    </span>
                  </label>
                  <input
                    id={cardReasonInputId}
                    type="text"
                    required
                    className={`vs-input${cardReasonError ? ' vs-input--error' : ''}`}
                    value={cardReason}
                    disabled={submittingCard}
                    placeholder="Reason (min 3 characters)"
                    onChange={(e) => {
                      setCardReason(e.target.value)
                      setCardReasonError(null)
                    }}
                  />
                  {cardReasonError ? (
                    <p className="vs-field__error" role="alert">
                      {cardReasonError}
                    </p>
                  ) : null}
                </div>
              ) : null}

              <Button
                type="submit"
                variant="outlinePrimary"
                isLoading={submittingCard}
                loadingLabel="Scanning..."
                disabled={submittingRoster || togglingLock}
              >
                Scan Card
              </Button>
            </form>
          </section>

          {data.entries.length === 0 ? (
            <EmptyState
              icon="users"
              title="No students enrolled on this date"
              description="Enrol students into this section before taking daily attendance."
            />
          ) : (
            <>
              {unmarkedRows.length > 0 ? (
                <div className="vs-attendance-toolbar">
                  <div className="vs-row-actions">
                    <Button
                      type="button"
                      variant="secondary"
                      disabled={submittingRoster}
                      onClick={handleMarkAllUnmarkedPresent}
                    >
                      Set All Unmarked Present
                    </Button>
                    {stagedEntries.length > 0 ? (
                      <Button
                        type="button"
                        variant="ghost"
                        disabled={submittingRoster}
                        onClick={handleClearDrafts}
                      >
                        Clear Staged ({stagedEntries.length})
                      </Button>
                    ) : null}
                  </div>
                  <span className="vs-muted tabular-nums">
                    {stagedEntries.length} staged · {unmarkedRows.length} unmarked in list
                  </span>
                </div>
              ) : null}

              <Table
                caption="Section attendance roster"
                columns={columns}
                rows={data.entries}
                getRowKey={(row) => row.enrolment_id}
              />

              {data.total > SECTION_PAGE_LIMIT ? (
                <div className="vs-pagination">
                  <span className="vs-muted tabular-nums">
                    Showing {rangeStart}–{rangeEnd} of {data.total} students
                  </span>
                  <div className="vs-row-actions">
                    <Button
                      variant="secondary"
                      disabled={offset === 0 || loading}
                      onClick={() => setOffset(Math.max(0, offset - SECTION_PAGE_LIMIT))}
                    >
                      Previous
                    </Button>
                    <Button
                      variant="secondary"
                      disabled={offset + SECTION_PAGE_LIMIT >= data.total || loading}
                      onClick={() => setOffset(offset + SECTION_PAGE_LIMIT)}
                    >
                      Next
                    </Button>
                  </div>
                </div>
              ) : null}

              {unmarkedRows.length > 0 ? (
                <div className="vs-consent-panel">
                  {requiresLateOrLockReason ? (
                    <div className="vs-field">
                      <label htmlFor={rosterReasonInputId} className="vs-field__label">
                        <span>Administrative Reason for Roster Entry</span>
                        <span className="vs-field__required" aria-hidden="true">
                          {' '}
                          *
                        </span>
                      </label>
                      <textarea
                        id={rosterReasonInputId}
                        rows={2}
                        required
                        className={`vs-textarea${rosterReasonError ? ' vs-input--error' : ''}`}
                        maxLength={500}
                        placeholder="Required because the teacher window closed or this session is locked"
                        value={rosterReason}
                        disabled={submittingRoster}
                        onChange={(e) => {
                          setRosterReason(e.target.value)
                          setRosterReasonError(null)
                        }}
                      />
                      {rosterReasonError ? (
                        <p className="vs-field__error" role="alert">
                          {rosterReasonError}
                        </p>
                      ) : null}
                    </div>
                  ) : null}

                  <div className="vs-row-actions">
                    <Button
                      type="button"
                      variant="secondary"
                      isLoading={submittingRoster}
                      loadingLabel="Saving..."
                      disabled={submittingCard || togglingLock}
                      onClick={() => void handleSaveRoster(false)}
                    >
                      Save Draft
                    </Button>
                    <Button
                      type="button"
                      variant="primary"
                      isLoading={submittingRoster}
                      loadingLabel="Submitting..."
                      disabled={submittingCard || togglingLock}
                      onClick={() => void handleSaveRoster(true)}
                    >
                      Save &amp; Submit Section
                    </Button>
                  </div>
                </div>
              ) : null}
            </>
          )}
        </div>
      </CardBody>

      {correctTarget ? (
        <CorrectAttendanceModal
          key={correctTarget.record_id ?? correctTarget.student_id}
          entry={correctTarget}
          attendanceDate={data.attendance_date}
          sessionStatus={data.session_status}
          pastTeacherCutoff={data.past_teacher_cutoff}
          onClose={() => setCorrectTarget(null)}
          onReloadSection={() => reloadSection(false)}
          onSaved={(updated) => {
            const label = formatAttendanceStatusLabel(updated.status).label.toLowerCase()
            setBannerMessage(`Updated attendance mark for ${correctTarget.full_name} to ${label}.`)
            setCorrectTarget(null)
            reloadSection(false)
            onReportDataChanged()
          }}
        />
      ) : null}

      {confirmLockAction ? (
        <Modal
          isOpen
          title={
            confirmLockAction === 'LOCK'
              ? 'Lock attendance session?'
              : 'Unlock attendance session?'
          }
          onClose={() => {
            if (!togglingLock) {
              setConfirmLockAction(null)
            }
          }}
          footer={
            <>
              <Button
                variant="secondary"
                disabled={togglingLock}
                onClick={() => setConfirmLockAction(null)}
              >
                Cancel
              </Button>
              <Button
                variant={confirmLockAction === 'LOCK' ? 'primary' : 'outlinePrimary'}
                isLoading={togglingLock}
                loadingLabel={confirmLockAction === 'LOCK' ? 'Locking...' : 'Unlocking...'}
                onClick={() => void handleConfirmLockToggle()}
              >
                {confirmLockAction === 'LOCK' ? 'Confirm Lock Session' : 'Confirm Unlock Session'}
              </Button>
            </>
          }
        >
          <p className="vs-muted">
            {confirmLockAction === 'LOCK'
              ? `Locking prevents teachers from editing ${data.class_name} — ${data.section_name} on ${formatCalendarDate(data.attendance_date)}. Future changes will require a school admin reason.`
              : `Unlocking restores ${data.class_name} — ${data.section_name} on ${formatCalendarDate(data.attendance_date)} so assigned teachers can make updates while their edit window stays open.`}
          </p>
        </Modal>
      ) : null}
    </Card>
  )
}
