// School Admin Daily Attendance dashboard, section report table, lock controls, and section sheet.

import { useEffect, useId, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { fetchAcademicYears, fetchSchoolClasses } from '../api/academicApi'
import {
  fetchDailyAttendanceReport,
  lockAttendanceSession,
  unlockAttendanceSession,
} from '../api/attendanceApi'
import { ApiError } from '../api/client'
import { useAuth } from '../auth/useAuth'
import { SectionAttendanceWorkspace } from '../components/attendance/SectionAttendanceWorkspace'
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
import type { AcademicYear, SchoolClass } from '../types/academic'
import type { DailyAttendanceReportResponse, DailyReportSectionItem } from '../types/attendance'
import { formatAttendanceErrorMessage } from '../utils/attendanceErrors'
import {
  formatCalendarDate,
  formatCount,
  formatSchoolStatusLabel,
  formatSessionStatusLabel,
} from '../utils/labels'

const REPORT_PAGE_LIMIT = 20

export default function AttendanceDashboardPage() {
  const { school } = useAuth()
  const [searchParams, setSearchParams] = useSearchParams()
  const isApproved = school?.status === 'APPROVED'
  const statusMeta = formatSchoolStatusLabel(school?.status)

  const initialSectionParam = searchParams.get('sectionId') ?? ''
  const initialDateParam = searchParams.get('date') ?? ''

  const [attendanceDate, setAttendanceDate] = useState(initialDateParam)
  const [academicYearId, setAcademicYearId] = useState('')
  const [classId, setClassId] = useState('')
  const [offset, setOffset] = useState(0)
  const [reloadTick, setReloadTick] = useState(0)
  const [selectedSectionId, setSelectedSectionId] = useState(initialSectionParam)

  const [years, setYears] = useState<AcademicYear[]>([])
  const [classes, setClasses] = useState<SchoolClass[]>([])
  const [report, setReport] = useState<DailyAttendanceReportResponse | null>(null)
  const [loadingReport, setLoadingReport] = useState(Boolean(isApproved))
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [bannerMessage, setBannerMessage] = useState<string | null>(null)

  const [confirmRowLock, setConfirmRowLock] = useState<{
    item: DailyReportSectionItem
    action: 'LOCK' | 'UNLOCK'
  } | null>(null)
  const [togglingLock, setTogglingLock] = useState(false)

  const yearSelectId = useId()
  const classSelectId = useId()

  useEffect(() => {
    if (!isApproved) {
      return
    }
    let active = true
    const controller = new AbortController()

    Promise.all([
      fetchAcademicYears({ limit: 50, offset: 0, signal: controller.signal }),
      fetchSchoolClasses({ isActive: true, limit: 50, offset: 0, signal: controller.signal }),
    ])
      .then(([yearsRes, classesRes]) => {
        if (!active) {
          return
        }
        setYears(yearsRes.items)
        setClasses(classesRes.items)
      })
      .catch(() => {
        // Dropdown options fall back cleanly to report rows when setup lists fail.
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [isApproved])

  useEffect(() => {
    if (!isApproved) {
      return
    }
    let active = true
    const controller = new AbortController()

    fetchDailyAttendanceReport({
      attendanceDate: attendanceDate || undefined,
      academicYearId: academicYearId || undefined,
      classId: classId || undefined,
      limit: REPORT_PAGE_LIMIT,
      offset,
      signal: controller.signal,
    })
      .then((res) => {
        if (!active) {
          return
        }
        setReport(res)
        setErrorMessage(null)
        setRequestId(null)
        setSelectedSectionId((prev) => {
          if (prev && res.items.some((item) => item.section_id === prev)) {
            return prev
          }
          const needsMarking = res.items.find((item) => item.summary.not_marked_count > 0)
          return (needsMarking ?? res.items[0])?.section_id ?? ''
        })
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        setErrorMessage(formatAttendanceErrorMessage(err, 'Could not load daily attendance report.'))
        if (err instanceof ApiError) {
          setRequestId(err.requestId)
        }
      })
      .finally(() => {
        if (active) {
          setLoadingReport(false)
        }
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [isApproved, attendanceDate, academicYearId, classId, offset, reloadTick])

  function reloadReport() {
    setLoadingReport(true)
    setErrorMessage(null)
    setRequestId(null)
    setReloadTick((prev) => prev + 1)
  }

  function handleSelectSection(sectionId: string) {
    setSelectedSectionId(sectionId)
    const nextParams = new URLSearchParams(searchParams)
    nextParams.set('sectionId', sectionId)
    if (attendanceDate) {
      nextParams.set('date', attendanceDate)
    }
    setSearchParams(nextParams, { replace: true })
  }

  async function handleConfirmRowLock() {
    if (!confirmRowLock?.item.session_id || togglingLock) {
      return
    }
    const { item, action } = confirmRowLock
    setTogglingLock(true)
    setBannerMessage(null)
    setErrorMessage(null)
    setRequestId(null)

    try {
      if (action === 'LOCK') {
        await lockAttendanceSession(item.session_id!)
        setBannerMessage(`Locked session for ${item.class_name} — ${item.section_name}.`)
      } else {
        await unlockAttendanceSession(item.session_id!)
        setBannerMessage(`Unlocked session for ${item.class_name} — ${item.section_name}.`)
      }
      setConfirmRowLock(null)
      reloadReport()
    } catch (err) {
      setErrorMessage(formatAttendanceErrorMessage(err))
      if (err instanceof ApiError) {
        setRequestId(err.requestId)
      }
      setConfirmRowLock(null)
    } finally {
      setTogglingLock(false)
    }
  }

  if (school && !isApproved) {
    return (
      <Alert
        variant="warning"
        title="School approval required"
        message={`Your school status is currently ${statusMeta.label.toLowerCase()}. Daily attendance reports and overrides unlock once your school registration is approved.`}
      />
    )
  }

  const effectiveDate = report?.attendance_date ?? attendanceDate
  const totals = report?.totals
  const pendingSectionsCount = (report?.items ?? []).filter(
    (item) => item.summary.not_marked_count > 0,
  ).length

  const columns: readonly TableColumn<DailyReportSectionItem>[] = [
    {
      key: 'section',
      header: 'Class & Section',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">
            {row.class_name} — {row.section_name}
          </span>
          <span className="vs-cell-sub">{row.academic_year_name}</span>
        </div>
      ),
    },
    {
      key: 'session_status',
      header: 'Session Status',
      noWrap: true,
      render: (row) => {
        const meta = formatSessionStatusLabel(row.session_status)
        return <Badge variant={meta.variant}>{meta.label}</Badge>
      },
    },
    {
      key: 'enrolled',
      header: 'Enrolled',
      numeric: true,
      noWrap: true,
      render: (row) => <span className="tabular-nums">{row.summary.total_students}</span>,
    },
    {
      key: 'present',
      header: 'Present',
      numeric: true,
      noWrap: true,
      render: (row) => <span className="tabular-nums">{row.summary.present_count}</span>,
    },
    {
      key: 'absent',
      header: 'Absent',
      numeric: true,
      noWrap: true,
      render: (row) => <span className="tabular-nums">{row.summary.absent_count}</span>,
    },
    {
      key: 'not_marked',
      header: 'Not Marked',
      numeric: true,
      noWrap: true,
      render: (row) =>
        row.summary.not_marked_count > 0 ? (
          <Badge variant="warning" numeric>
            {row.summary.not_marked_count}
          </Badge>
        ) : (
          <span className="tabular-nums">0</span>
        ),
    },
    {
      key: 'consent_pending',
      header: 'Consent Pending',
      numeric: true,
      noWrap: true,
      render: (row) => (
        <span className="tabular-nums">{row.summary.consent_pending_count}</span>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      noWrap: true,
      render: (row) => {
        const isSelected = row.section_id === selectedSectionId
        return (
          <div className="vs-row-actions">
            {isSelected ? (
              <Badge variant="accent">Selected</Badge>
            ) : (
              <Button
                variant="outlinePrimary"
                onClick={() => handleSelectSection(row.section_id)}
              >
                Open Attendance
              </Button>
            )}
            {row.session_id && row.session_status !== 'LOCKED' ? (
              <Button
                variant="secondary"
                onClick={() => setConfirmRowLock({ item: row, action: 'LOCK' })}
              >
                Lock
              </Button>
            ) : null}
            {row.session_id && row.session_status === 'LOCKED' ? (
              <Button
                variant="secondary"
                onClick={() => setConfirmRowLock({ item: row, action: 'UNLOCK' })}
              >
                Unlock
              </Button>
            ) : null}
          </div>
        )
      },
    },
  ]

  const rangeStart = (report?.total ?? 0) === 0 ? 0 : offset + 1
  const rangeEnd = report ? Math.min(offset + report.items.length, report.total) : 0

  return (
    <div className="vs-stack">
      {bannerMessage ? <Alert variant="success" title="Updated" message={bannerMessage} /> : null}

      {errorMessage ? (
        <Alert
          variant="error"
          title="Could not load attendance data"
          message={errorMessage}
          requestId={requestId}
          onRetry={reloadReport}
        />
      ) : null}

      {loadingReport && !report ? (
        <div className="vs-kpi-grid--4" aria-label="Loading daily attendance metrics">
          {[0, 1, 2, 3].map((idx) => (
            <Card key={idx}>
              <CardBody>
                <Skeleton lines={2} label="Loading attendance metric" />
              </CardBody>
            </Card>
          ))}
        </div>
      ) : totals ? (
        <section className="vs-kpi-grid--4" aria-label="Daily attendance summary metrics">
          <div className="vs-kpi-card">
            <div className="vs-kpi-card__top">
              <p className="vs-kpi-card__label">Enrolled Today</p>
              <span className="vs-kpi-card__icon vs-kpi-icon--accent">
                <Icon name="users" size={18} />
              </span>
            </div>
            <p className="vs-kpi-card__value tabular-nums">{totals.total_students}</p>
            <p className="vs-kpi-card__hint tabular-nums">
              {totals.marked_count} of {totals.total_students} marked ({formatCalendarDate(effectiveDate)})
            </p>
          </div>

          <div className="vs-kpi-card">
            <div className="vs-kpi-card__top">
              <p className="vs-kpi-card__label">Present</p>
              <span className="vs-kpi-card__icon vs-kpi-icon--success">
                <Icon name="check" size={18} />
              </span>
            </div>
            <p className="vs-kpi-card__value tabular-nums">{totals.present_count}</p>
            <p className="vs-kpi-card__hint tabular-nums">
              {totals.late_count} late · {totals.half_day_count} half day · {totals.excused_count} excused
            </p>
          </div>

          <div className="vs-kpi-card">
            <div className="vs-kpi-card__top">
              <p className="vs-kpi-card__label">Absent</p>
              <span className="vs-kpi-card__icon vs-kpi-icon--error">
                <Icon name="error" size={18} />
              </span>
            </div>
            <p className="vs-kpi-card__value tabular-nums">{totals.absent_count}</p>
            <p className="vs-kpi-card__hint">Explicitly marked absent</p>
          </div>

          <div className="vs-kpi-card">
            <div className="vs-kpi-card__top">
              <p className="vs-kpi-card__label">Not Marked</p>
              <span
                className={`vs-kpi-card__icon ${
                  totals.not_marked_count > 0 ? 'vs-kpi-icon--warning' : 'vs-kpi-icon--neutral'
                }`}
              >
                <Icon name="warning" size={18} />
              </span>
            </div>
            <p className="vs-kpi-card__value tabular-nums">{totals.not_marked_count}</p>
            <p className="vs-kpi-card__hint tabular-nums">
              Separate from absent · {formatCount(pendingSectionsCount, 'section')} needing marks
            </p>
          </div>
        </section>
      ) : null}

      <Card>
        <CardHeader
          title="Daily Attendance Report"
          subtitle="Section-by-section attendance progress for your school. Students without a saved mark remain Not Marked and are never counted as Absent."
          actions={
            <Button
              variant="secondary"
              isLoading={loadingReport}
              loadingLabel="Refreshing..."
              onClick={reloadReport}
            >
              <Icon name="refresh" size={16} />
              <span>Refresh</span>
            </Button>
          }
        />
        <CardBody>
          <div className="vs-stack">
            <div className="vs-filter-form">
              <Input
                label="Attendance Date"
                type="date"
                value={effectiveDate}
                onChange={(e) => {
                  setAttendanceDate(e.target.value)
                  setOffset(0)
                  setLoadingReport(true)
                  setBannerMessage(null)
                }}
              />

              <div className="vs-field">
                <label htmlFor={yearSelectId} className="vs-field__label">
                  Academic Year
                </label>
                <select
                  id={yearSelectId}
                  className="vs-select"
                  value={academicYearId}
                  onChange={(e) => {
                    setAcademicYearId(e.target.value)
                    setOffset(0)
                    setLoadingReport(true)
                  }}
                >
                  <option value="">All Academic Years</option>
                  {years.map((yr) => (
                    <option key={yr.id} value={yr.id}>
                      {yr.name}
                      {yr.is_current ? ' (In use)' : ''}
                    </option>
                  ))}
                </select>
              </div>

              <div className="vs-field">
                <label htmlFor={classSelectId} className="vs-field__label">
                  Class
                </label>
                <select
                  id={classSelectId}
                  className="vs-select"
                  value={classId}
                  onChange={(e) => {
                    setClassId(e.target.value)
                    setOffset(0)
                    setLoadingReport(true)
                  }}
                >
                  <option value="">All Classes</option>
                  {classes.map((cls) => (
                    <option key={cls.id} value={cls.id}>
                      {cls.name}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {loadingReport && !report ? (
              <Skeleton lines={5} label="Loading daily attendance report" />
            ) : report && report.items.length === 0 ? (
              <EmptyState
                icon="attendance"
                title="No sections active on this date"
                description="Choose another date within an academic year, or configure classes and sections first."
                action={
                  <Link to="/classes" className="vs-btn vs-btn--secondary">
                    Open Classes &amp; Sections
                  </Link>
                }
              />
            ) : report ? (
              <>
                <Table
                  caption="Daily attendance breakdown by class section"
                  columns={columns}
                  rows={report.items}
                  getRowKey={(row) => row.section_id}
                />

                <div className="vs-pagination">
                  <span className="vs-muted tabular-nums">
                    Showing {rangeStart}–{rangeEnd} of {report.total} sections
                  </span>
                  <div className="vs-row-actions">
                    <Button
                      variant="secondary"
                      disabled={offset === 0 || loadingReport}
                      onClick={() => {
                        setOffset(Math.max(0, offset - REPORT_PAGE_LIMIT))
                        setLoadingReport(true)
                      }}
                    >
                      Previous
                    </Button>
                    <Button
                      variant="secondary"
                      disabled={offset + REPORT_PAGE_LIMIT >= report.total || loadingReport}
                      onClick={() => {
                        setOffset(offset + REPORT_PAGE_LIMIT)
                        setLoadingReport(true)
                      }}
                    >
                      Next
                    </Button>
                  </div>
                </div>
              </>
            ) : null}
          </div>
        </CardBody>
      </Card>

      {selectedSectionId && effectiveDate ? (
        <SectionAttendanceWorkspace
          key={`${selectedSectionId}:${effectiveDate}`}
          sectionId={selectedSectionId}
          attendanceDate={effectiveDate}
          syncTick={reloadTick}
          onReportDataChanged={reloadReport}
        />
      ) : null}

      {confirmRowLock ? (
        <Modal
          isOpen
          title={
            confirmRowLock.action === 'LOCK'
              ? 'Lock attendance session?'
              : 'Unlock attendance session?'
          }
          onClose={() => {
            if (!togglingLock) {
              setConfirmRowLock(null)
            }
          }}
          footer={
            <>
              <Button
                variant="secondary"
                disabled={togglingLock}
                onClick={() => setConfirmRowLock(null)}
              >
                Cancel
              </Button>
              <Button
                variant={confirmRowLock.action === 'LOCK' ? 'primary' : 'outlinePrimary'}
                isLoading={togglingLock}
                loadingLabel={confirmRowLock.action === 'LOCK' ? 'Locking...' : 'Unlocking...'}
                onClick={() => void handleConfirmRowLock()}
              >
                {confirmRowLock.action === 'LOCK' ? 'Confirm Lock Session' : 'Confirm Unlock Session'}
              </Button>
            </>
          }
        >
          <p className="vs-muted">
            {confirmRowLock.action === 'LOCK'
              ? `Locking prevents teachers from editing ${confirmRowLock.item.class_name} — ${confirmRowLock.item.section_name} on ${formatCalendarDate(effectiveDate)}. Any later edits require an administrative reason.`
              : `Unlocking restores ${confirmRowLock.item.class_name} — ${confirmRowLock.item.section_name} on ${formatCalendarDate(effectiveDate)} for assigned teachers while their edit window stays open.`}
          </p>
        </Modal>
      ) : null}
    </div>
  )
}
