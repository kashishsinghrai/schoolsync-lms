// School Admin Academic Calendar & Pending Syllabus Shift Review workspace.

import { useCallback, useEffect, useId, useMemo, useState, type FormEvent } from 'react'
import { fetchAcademicYears, fetchSections } from '../api/academicApi'
import { fetchSchoolTeachers } from '../api/schoolDirectoryApi'
import {
  approveSyllabusShifts,
  createCalendarEvent,
  deleteCalendarEvent,
  fetchCalendarEvents,
  fetchSyllabusShiftPreviews,
} from '../api/syllabusApi'
import { ApiError } from '../api/client'
import { useAuth } from '../auth/useAuth'
import { PeopleSearchPicker, type PickerOption } from '../components/academic/PeopleSearchPicker'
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
import type { AcademicYear, SchoolSection } from '../types/academic'
import type {
  CalendarEventItem,
  CalendarEventType,
  SyllabusShiftPreviewItem,
} from '../types/syllabus'
import { formatAcademicErrorMessage } from '../utils/academicErrors'
import {
  formatCalendarDate,
  formatCalendarEventTypeLabel,
  formatCount,
  formatSchoolStatusLabel,
  formatShortDate,
} from '../utils/labels'

const EVENT_TYPE_OPTIONS: readonly { label: string; value: CalendarEventType }[] = [
  { label: 'School Holiday', value: 'HOLIDAY' },
  { label: 'Parent-Teacher Meeting', value: 'PTM' },
  { label: 'Teacher Leave', value: 'TEACHER_LEAVE' },
  { label: 'Exam Day', value: 'EXAM_DAY' },
]

export default function AcademicCalendarPage() {
  const { school } = useAuth()
  const isApproved = school?.status === 'APPROVED'
  const schoolStatusMeta = formatSchoolStatusLabel(school?.status)

  const yearSelectId = useId()
  const sectionSelectId = useId()

  const [yearsLoadedKey, setYearsLoadedKey] = useState<string | null>(null)
  const [years, setYears] = useState<AcademicYear[]>([])
  const [selectedYearId, setSelectedYearId] = useState<string | null>(null)
  const [selectedSectionId, setSelectedSectionId] = useState('')
  const [includeApproved, setIncludeApproved] = useState(false)
  const [reloadTick, setReloadTick] = useState(0)

  const [dataState, setDataState] = useState<{
    loadedKey: string | null
    sections: SchoolSection[]
    events: CalendarEventItem[]
    shifts: SyllabusShiftPreviewItem[]
    error: string | null
    requestId: string | null
  }>({
    loadedKey: null,
    sections: [],
    events: [],
    shifts: [],
    error: null,
    requestId: null,
  })

  const [bannerMessage, setBannerMessage] = useState<string | null>(null)
  const [addEventOpen, setAddEventOpen] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<CalendarEventItem | null>(null)
  const [deleting, setDeleting] = useState(false)

  const [selectedChapterIds, setSelectedChapterIds] = useState<ReadonlySet<string>>(new Set())
  const [approveModalOpen, setApproveModalOpen] = useState(false)
  const [requestSubstitute, setRequestSubstitute] = useState(false)
  const [approving, setApproving] = useState(false)

  const baseKey = isApproved ? `${school?.id ?? ''}` : null
  useEffect(() => {
    if (!baseKey) {
      return
    }
    let active = true
    const controller = new AbortController()
    fetchAcademicYears({ limit: 50, offset: 0, signal: controller.signal })
      .then((res) => {
        if (!active) {
          return
        }
        setYears(res.items)
        setYearsLoadedKey(baseKey)
      })
      .catch(() => {
        if (active) {
          setYearsLoadedKey(baseKey)
        }
      })
    return () => {
      active = false
      controller.abort()
    }
  }, [baseKey])

  const defaultYearId = useMemo(
    () => years.find((yr) => yr.is_current)?.id ?? years[0]?.id ?? null,
    [years],
  )
  const effectiveYearId =
    selectedYearId && years.some((yr) => yr.id === selectedYearId)
      ? selectedYearId
      : defaultYearId

  const fetchKey =
    isApproved && effectiveYearId
      ? `${effectiveYearId}:${selectedSectionId}:${includeApproved}:${reloadTick}`
      : null
  const loading =
    (Boolean(baseKey) && yearsLoadedKey !== baseKey) ||
    (Boolean(fetchKey) && dataState.loadedKey !== fetchKey && dataState.error === null)

  const reload = useCallback(() => {
    setReloadTick((prev) => prev + 1)
  }, [])

  useEffect(() => {
    if (!fetchKey || !effectiveYearId) {
      return
    }
    let active = true
    const controller = new AbortController()

    Promise.all([
      fetchSections({
        academicYearId: effectiveYearId,
        isActive: true,
        limit: 100,
        offset: 0,
        signal: controller.signal,
      }),
      fetchCalendarEvents({
        academicYearId: effectiveYearId,
        sectionId: selectedSectionId || null,
        limit: 50,
        offset: 0,
        signal: controller.signal,
      }),
      fetchSyllabusShiftPreviews({
        academicYearId: effectiveYearId,
        sectionId: selectedSectionId || null,
        includeApproved,
        limit: 50,
        offset: 0,
        signal: controller.signal,
      }),
    ])
      .then(([secRes, evtRes, shiftRes]) => {
        if (!active) {
          return
        }
        setDataState({
          loadedKey: fetchKey,
          sections: secRes.items,
          events: evtRes.items,
          shifts: shiftRes.items,
          error: null,
          requestId: null,
        })
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        setDataState((prev) => ({
          ...prev,
          loadedKey: fetchKey,
          error: formatAcademicErrorMessage(err, 'Could not load calendar events and shifts.'),
          requestId: err instanceof ApiError ? err.requestId : null,
        }))
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [effectiveYearId, fetchKey, includeApproved, selectedSectionId])

  const pendingShiftRows = useMemo(
    () => dataState.shifts.filter((row) => row.pending_shift_days > 0),
    [dataState.shifts],
  )

  function toggleChapterSelection(chapterId: string) {
    setSelectedChapterIds((prev) => {
      const next = new Set(prev)
      if (next.has(chapterId)) {
        next.delete(chapterId)
      } else {
        next.add(chapterId)
      }
      return next
    })
  }

  async function handleConfirmDeleteEvent() {
    if (!deleteTarget) {
      return
    }
    setDeleting(true)
    try {
      await deleteCalendarEvent(deleteTarget.id)
      setBannerMessage(`Removed "${deleteTarget.title}" and recalculated pending syllabus dates.`)
      setDeleteTarget(null)
      reload()
    } catch (err: unknown) {
      setBannerMessage(formatAcademicErrorMessage(err, 'Could not delete calendar event.'))
      setDeleteTarget(null)
    } finally {
      setDeleting(false)
    }
  }

  async function handleConfirmApproveShifts() {
    const targetIds = Array.from(selectedChapterIds)
    if (targetIds.length === 0) {
      return
    }
    setApproving(true)
    try {
      const res = await approveSyllabusShifts({
        chapter_ids: targetIds,
        request_substitute: requestSubstitute,
      })
      setApproveModalOpen(false)
      setRequestSubstitute(false)
      setSelectedChapterIds(new Set())
      setBannerMessage(
        `${formatCount(res.approved_count, 'chapter shift')} approved and published to parents.`,
      )
      reload()
    } catch (err: unknown) {
      setApproveModalOpen(false)
      setBannerMessage(formatAcademicErrorMessage(err, 'Could not approve syllabus shifts.'))
    } finally {
      setApproving(false)
    }
  }

  if (!isApproved) {
    return (
      <Card>
        <CardHeader title="Academic Calendar & Syllabus Shifts" />
        <CardBody>
          <EmptyState
            icon="calendar"
            title="School approval required"
            description={`Your school status is "${schoolStatusMeta.label}". Calendar and syllabus approvals unlock once approved.`}
          />
        </CardBody>
      </Card>
    )
  }

  const eventColumns: TableColumn<CalendarEventItem>[] = [
    {
      key: 'date',
      header: 'Date',
      render: (row) => (
        <span className="tabular-nums">{formatCalendarDate(row.event_date)}</span>
      ),
    },
    {
      key: 'type',
      header: 'Event Type',
      render: (row) => {
        const meta = formatCalendarEventTypeLabel(row.event_type)
        return <Badge variant={meta.variant}>{meta.label}</Badge>
      },
    },
    {
      key: 'title',
      header: 'Title & Scope',
      render: (row) => (
        <div>
          <div className="vs-cell-title">{row.title}</div>
          <div className="vs-cell-sub">
            {row.section_label ?? 'All school sections'}
            {row.teacher_name ? ` · ${row.teacher_name}` : ''}
          </div>
        </div>
      ),
    },
    {
      key: 'impact',
      header: 'Syllabus Impact',
      render: (row) => (
        <Badge variant={row.affects_syllabus ? 'warning' : 'neutral'}>
          {row.affects_syllabus ? 'Shifts schedule' : 'Informational'}
        </Badge>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (row) => (
        <Button variant="outlineDanger" onClick={() => setDeleteTarget(row)}>
          Remove
        </Button>
      ),
    },
  ]

  const shiftColumns: TableColumn<SyllabusShiftPreviewItem>[] = [
    {
      key: 'select',
      header: 'Select',
      render: (row) =>
        row.pending_shift_days > 0 ? (
          <input
            type="checkbox"
            aria-label={`Select ${row.chapter_title} (${row.class_name} ${row.section_name})`}
            checked={selectedChapterIds.has(row.chapter_id)}
            onChange={() => toggleChapterSelection(row.chapter_id)}
          />
        ) : (
          <Badge variant="success">Published</Badge>
        ),
    },
    {
      key: 'chapter',
      header: 'Class, Subject & Chapter',
      render: (row) => (
        <div>
          <div className="vs-cell-title">
            {row.class_name} — {row.section_name} · {row.subject_name}
          </div>
          <div className="vs-cell-sub">
            Ch {row.sequence_no}: {row.chapter_title}
            {row.teacher_name ? ` · ${row.teacher_name}` : ''}
          </div>
        </div>
      ),
    },
    {
      key: 'dates',
      header: 'Planned -> Shifted End',
      render: (row) => (
        <div>
          <div className="tabular-nums">
            {formatCalendarDate(row.planned_end_date)} →{' '}
            <strong>{formatCalendarDate(row.preview_shifted_end_date)}</strong>
          </div>
          <div className="vs-cell-sub">
            {row.parent_notified_at
              ? `Parents notified ${formatShortDate(row.parent_notified_at)}`
              : 'Not yet published to parents'}
          </div>
        </div>
      ),
    },
    {
      key: 'delta',
      header: 'Shift Delta',
      render: (row) => (
        <div className="vs-stack">
          {row.pending_shift_days > 0 ? (
            <Badge variant="warning">+{row.pending_shift_days} days pending</Badge>
          ) : (
            <Badge variant="success">+{row.approved_shift_days} days approved</Badge>
          )}
          {row.substitute_requested ? <Badge variant="accent">Substitute requested</Badge> : null}
        </div>
      ),
    },
    {
      key: 'triggers',
      header: 'Reasons',
      render: (row) => (
        <div className="vs-cell-sub">
          {row.trigger_events.length > 0 ? row.trigger_events.join('; ') : 'Approved calendar adjustment'}
        </div>
      ),
    },
  ]

  return (
    <div className="vs-stack">
      {bannerMessage ? (
        <Alert variant="success" title="Updated" message={bannerMessage} />
      ) : null}

      <Card>
        <CardHeader
          title="Academic Calendar & Auto-Shifted Syllabus Warnings"
          subtitle="Holidays and teacher leaves calculate a pending syllabus preview first. Review impacted chapters before publishing shifted dates to parents."
          actions={
            <div className="vs-row-actions">
              <Button variant="secondary" isLoading={loading} loadingLabel="Refreshing..." onClick={reload}>
                <Icon name="refresh" size={16} />
                <span>Refresh</span>
              </Button>
              <Button
                variant="primary"
                disabled={!effectiveYearId}
                onClick={() => setAddEventOpen(true)}
              >
                <Icon name="plus" size={16} />
                <span>Add Holiday or Leave</span>
              </Button>
            </div>
          }
        />
        <CardBody>
          <div className="vs-form-row">
            <div className="vs-field">
              <label htmlFor={yearSelectId} className="vs-label">
                Academic Year
              </label>
              <select
                id={yearSelectId}
                className="vs-input"
                value={effectiveYearId ?? ''}
                onChange={(e) => setSelectedYearId(e.target.value)}
              >
                {years.map((yr) => (
                  <option key={yr.id} value={yr.id}>
                    {yr.name}
                    {yr.is_current ? ' (Current)' : ''}
                  </option>
                ))}
              </select>
            </div>

            <div className="vs-field">
              <label htmlFor={sectionSelectId} className="vs-label">
                Filter by Section
              </label>
              <select
                id={sectionSelectId}
                className="vs-input"
                value={selectedSectionId}
                onChange={(e) => setSelectedSectionId(e.target.value)}
              >
                <option value="">All sections</option>
                {dataState.sections.map((sec) => (
                  <option key={sec.id} value={sec.id}>
                    {sec.class_name} — Section {sec.name}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </CardBody>
      </Card>

      {dataState.error ? (
        <Alert
          variant="error"
          title="Could not load calendar workspace"
          message={dataState.error}
          requestId={dataState.requestId}
          onRetry={reload}
        />
      ) : null}

      <Card>
        <CardHeader
          title="Syllabus Shift Review & Parent Notification"
          subtitle={
            pendingShiftRows.length > 0
              ? `${formatCount(pendingShiftRows.length, 'chapter')} pending review before parent dates update.`
              : 'No unapproved syllabus delays right now.'
          }
          actions={
            <div className="vs-row-actions">
              <label className="vs-muted">
                <input
                  type="checkbox"
                  checked={includeApproved}
                  onChange={(e) => setIncludeApproved(e.target.checked)}
                />{' '}
                Show already notified
              </label>
              {pendingShiftRows.length > 0 ? (
                <Button
                  variant="secondary"
                  onClick={() =>
                    setSelectedChapterIds(new Set(pendingShiftRows.map((row) => row.chapter_id)))
                  }
                >
                  Select All Pending
                </Button>
              ) : null}
              <Button
                variant="primary"
                disabled={selectedChapterIds.size === 0}
                onClick={() => setApproveModalOpen(true)}
              >
                Approve & Notify Parents ({selectedChapterIds.size})
              </Button>
            </div>
          }
        />
        <CardBody>
          {loading ? (
            <Skeleton lines={4} label="Loading syllabus shift previews" />
          ) : dataState.shifts.length === 0 ? (
            <EmptyState
              icon="calendar"
              title="No pending syllabus shifts"
              description="When a holiday or teacher leave impacts active chapters, they will appear here for review before parents are notified."
            />
          ) : (
            <Table
              caption="Impacted chapters awaiting shift approval or already published"
              columns={shiftColumns}
              rows={dataState.shifts}
              getRowKey={(row) => row.chapter_id}
            />
          )}
        </CardBody>
      </Card>

      <Card>
        <CardHeader
          title="Scheduled Calendar Events"
          subtitle={`${formatCount(dataState.events.length, 'event')} listed for the selected academic year.`}
        />
        <CardBody>
          {loading ? (
            <Skeleton lines={4} label="Loading calendar events" />
          ) : dataState.events.length === 0 ? (
            <EmptyState
              icon="calendar"
              title="No calendar events added yet"
              description="Add school holidays, parent-teacher meetings, exams, or teacher leave dates to keep classroom pace accurate."
              action={
                effectiveYearId ? (
                  <Button variant="primary" onClick={() => setAddEventOpen(true)}>
                    Add Holiday or Leave
                  </Button>
                ) : undefined
              }
            />
          ) : (
            <Table
              caption="School holidays, PTM, exam days, and teacher leave entries"
              columns={eventColumns}
              rows={dataState.events}
              getRowKey={(row) => row.id}
            />
          )}
        </CardBody>
      </Card>

      {addEventOpen && effectiveYearId ? (
        <AddCalendarEventModal
          academicYearId={effectiveYearId}
          sections={dataState.sections}
          onClose={() => setAddEventOpen(false)}
          onCreated={(res) => {
            setAddEventOpen(false)
            setBannerMessage(
              res.affected_shifts.length > 0
                ? `"${res.event.title}" added. ${formatCount(res.affected_shifts.length, 'chapter')} queued in Pending Syllabus Shifts.`
                : `"${res.event.title}" added to academic calendar.`,
            )
            reload()
          }}
        />
      ) : null}

      {deleteTarget ? (
        <Modal
          isOpen
          onClose={() => setDeleteTarget(null)}
          title={`Remove "${deleteTarget.title}"?`}
          footer={
            <>
              <Button variant="secondary" disabled={deleting} onClick={() => setDeleteTarget(null)}>
                Cancel
              </Button>
              <Button
                variant="danger"
                isLoading={deleting}
                loadingLabel="Removing..."
                onClick={handleConfirmDeleteEvent}
              >
                Confirm Removal
              </Button>
            </>
          }
        >
          <p className="vs-muted">
            Removing this event from {formatCalendarDate(deleteTarget.event_date)} will recalculate
            any unapproved syllabus shifts automatically. Already notified parent dates stay
            unchanged.
          </p>
        </Modal>
      ) : null}

      {approveModalOpen ? (
        <Modal
          isOpen
          onClose={() => setApproveModalOpen(false)}
          title="Approve Syllabus Shifts & Notify Parents?"
          footer={
            <>
              <Button
                variant="secondary"
                disabled={approving}
                onClick={() => setApproveModalOpen(false)}
              >
                Cancel
              </Button>
              <Button
                variant="primary"
                isLoading={approving}
                loadingLabel="Publishing..."
                onClick={handleConfirmApproveShifts}
              >
                Confirm & Publish Shifts
              </Button>
            </>
          }
        >
          <div className="vs-stack">
            <p className="vs-muted">
              Publish adjusted completion dates for {formatCount(selectedChapterIds.size, 'chapter')}{' '}
              to linked parents.
            </p>
            <label className="vs-label">
              <input
                type="checkbox"
                checked={requestSubstitute}
                onChange={(e) => setRequestSubstitute(e.target.checked)}
              />{' '}
              Flag selected chapters for substitute teacher recovery
            </label>
          </div>
        </Modal>
      ) : null}
    </div>
  )
}

interface AddCalendarEventModalProps {
  academicYearId: string
  sections: SchoolSection[]
  onClose: () => void
  onCreated: (res: { event: CalendarEventItem; affected_shifts: SyllabusShiftPreviewItem[] }) => void
}

function AddCalendarEventModal({
  academicYearId,
  sections,
  onClose,
  onCreated,
}: AddCalendarEventModalProps) {
  const [eventDate, setEventDate] = useState('')
  const [eventType, setEventType] = useState<CalendarEventType>('HOLIDAY')
  const [title, setTitle] = useState('')
  const [sectionId, setSectionId] = useState('')
  const [teacherId, setTeacherId] = useState('')
  const [affectsSyllabus, setAffectsSyllabus] = useState(true)
  const [saving, setSaving] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)

  const formId = useId()
  const typeFieldId = useId()
  const secFieldId = useId()

  const loadTeachers = useCallback(
    async (query: string, signal: AbortSignal): Promise<PickerOption[]> => {
      const res = await fetchSchoolTeachers({
        q: query,
        isActive: true,
        limit: 20,
        offset: 0,
        signal,
      })
      return res.items.map((t) => ({
        id: t.id,
        primaryLabel: t.full_name,
        secondaryLabel: [t.email, t.phone].filter(Boolean).join(' · ') || 'No contact on file',
        badgeLabel: t.activated ? 'Active' : 'Invite pending',
        badgeVariant: t.activated ? 'success' : 'warning',
        disabled: !t.activated,
      }))
    },
    [],
  )

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!eventDate || !title.trim()) {
      setErrorMessage('Enter both an event date and a title.')
      return
    }
    if (eventType === 'TEACHER_LEAVE' && !teacherId) {
      setErrorMessage('Select the teacher on leave.')
      return
    }
    setSaving(true)
    setErrorMessage(null)
    setRequestId(null)
    try {
      const res = await createCalendarEvent({
        academic_year_id: academicYearId,
        event_date: eventDate,
        event_type: eventType,
        title: title.trim(),
        section_id: sectionId || null,
        teacher_id: eventType === 'TEACHER_LEAVE' ? teacherId || null : null,
        affects_syllabus: affectsSyllabus,
      })
      onCreated(res)
    } catch (err: unknown) {
      setErrorMessage(formatAcademicErrorMessage(err, 'Could not add calendar event.'))
      if (err instanceof ApiError) {
        setRequestId(err.requestId)
      }
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      isOpen
      onClose={onClose}
      title="Add Holiday, PTM, Exam, or Leave"
      footer={
        <>
          <Button variant="secondary" disabled={saving} onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" form={formId} variant="primary" isLoading={saving} loadingLabel="Saving...">
            Add Calendar Event
          </Button>
        </>
      }
    >
      <form id={formId} className="vs-stack" onSubmit={handleSubmit} noValidate>
        <p className="vs-muted">
          Events marked as shifting the syllabus calculate pending delays for admin review first.
        </p>
        {errorMessage ? (
          <Alert
            variant="error"
            title="Could not save calendar event"
            message={errorMessage}
            requestId={requestId}
          />
        ) : null}

        <div className="vs-field">
          <Input
            label="Event Date"
            type="date"
            value={eventDate}
            onChange={(e) => setEventDate(e.target.value)}
            required
          />
          {eventDate ? (
            <p className="vs-cell-sub">Selected date: {formatCalendarDate(eventDate)}</p>
          ) : null}
        </div>

        <div className="vs-field">
          <label htmlFor={typeFieldId} className="vs-label">
            Event Type
          </label>
          <select
            id={typeFieldId}
            className="vs-input"
            value={eventType}
            onChange={(e) => setEventType(e.target.value as CalendarEventType)}
          >
            {EVENT_TYPE_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <Input
          label="Title"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="e.g. Founders Day Holiday"
          maxLength={160}
          required
        />

        <div className="vs-field">
          <label htmlFor={secFieldId} className="vs-label">
            Section Scope (Optional)
          </label>
          <select
            id={secFieldId}
            className="vs-input"
            value={sectionId}
            onChange={(e) => setSectionId(e.target.value)}
          >
            <option value="">All sections in this academic year</option>
            {sections.map((sec) => (
              <option key={sec.id} value={sec.id}>
                {sec.class_name} — Section {sec.name}
              </option>
            ))}
          </select>
        </div>

        {eventType === 'TEACHER_LEAVE' ? (
          <PeopleSearchPicker
            label="Teacher on Leave"
            searchPlaceholder="Search active teachers..."
            emptyMessage="No active teachers found."
            selectedId={teacherId}
            onSelect={setTeacherId}
            loadOptions={loadTeachers}
          />
        ) : null}

        <label className="vs-label">
          <input
            type="checkbox"
            checked={affectsSyllabus}
            onChange={(e) => setAffectsSyllabus(e.target.checked)}
          />{' '}
          Calculate pending syllabus schedule shift from this event
        </label>
      </form>
    </Modal>
  )
}
