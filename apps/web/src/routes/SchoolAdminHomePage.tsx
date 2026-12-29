// Authenticated School Admin landing workspace showing directory counts, account, and school summary.

import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { fetchDailyAttendanceReport } from '../api/attendanceApi'
import { ApiError } from '../api/client'
import {
  fetchSchoolDirectoryCounts,
  type SchoolDirectoryCounts,
} from '../api/schoolDirectoryApi'
import { useAuth } from '../auth/useAuth'
import { Alert, Badge, Card, CardBody, CardHeader, Icon, Skeleton } from '../components/ui'
import type { DailyAttendanceReportResponse } from '../types/attendance'
import { formatAttendanceErrorMessage } from '../utils/attendanceErrors'
import {
  formatCalendarDate,
  formatCount,
  formatRoleLabel,
  formatSchoolStatusLabel,
  formatSessionStatusLabel,
} from '../utils/labels'

export default function SchoolAdminHomePage() {
  const { user, school } = useAuth()
  const statusMeta = formatSchoolStatusLabel(school?.status)
  const canLoadDirectoryCounts = school?.status === 'APPROVED'

  const [counts, setCounts] = useState<SchoolDirectoryCounts | null>(null)
  const [loadingCounts, setLoadingCounts] = useState(canLoadDirectoryCounts)
  const [countsError, setCountsError] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [reloadTick, setReloadTick] = useState(0)

  const [dailyReport, setDailyReport] = useState<DailyAttendanceReportResponse | null>(null)
  const [loadingAttendance, setLoadingAttendance] = useState(canLoadDirectoryCounts)
  const [attendanceError, setAttendanceError] = useState<string | null>(null)
  const [attendanceRequestId, setAttendanceRequestId] = useState<string | null>(null)
  const [attendanceReloadTick, setAttendanceReloadTick] = useState(0)

  useEffect(() => {
    if (!canLoadDirectoryCounts) {
      return
    }
    let active = true
    const controller = new AbortController()

    fetchSchoolDirectoryCounts(controller.signal)
      .then((res) => {
        if (!active) {
          return
        }
        setCounts(res)
        setCountsError(null)
        setRequestId(null)
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        if (err instanceof ApiError) {
          setCountsError(err.message)
          setRequestId(err.requestId)
        } else {
          setCountsError('Could not load school directory counts right now.')
        }
      })
      .finally(() => {
        if (active) {
          setLoadingCounts(false)
        }
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [canLoadDirectoryCounts, reloadTick])

  useEffect(() => {
    if (!canLoadDirectoryCounts) {
      return
    }
    let active = true
    const controller = new AbortController()

    fetchDailyAttendanceReport({ limit: 50, offset: 0, signal: controller.signal })
      .then((res) => {
        if (!active) {
          return
        }
        setDailyReport(res)
        setAttendanceError(null)
        setAttendanceRequestId(null)
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        setAttendanceError(
          formatAttendanceErrorMessage(err, 'Could not load daily attendance summary right now.'),
        )
        if (err instanceof ApiError) {
          setAttendanceRequestId(err.requestId)
        }
      })
      .finally(() => {
        if (active) {
          setLoadingAttendance(false)
        }
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [canLoadDirectoryCounts, attendanceReloadTick])

  function handleRetryCounts() {
    setLoadingCounts(true)
    setCountsError(null)
    setRequestId(null)
    setReloadTick((prev) => prev + 1)
  }

  function handleRetryAttendance() {
    setLoadingAttendance(true)
    setAttendanceError(null)
    setAttendanceRequestId(null)
    setAttendanceReloadTick((prev) => prev + 1)
  }

  const attentionSections = (dailyReport?.items ?? [])
    .filter(
      (item) =>
        item.summary.not_marked_count > 0 ||
        item.session_status === 'OPEN' ||
        item.session_status === null,
    )
    .slice(0, 5)

  return (
    <div className="vs-stack">
      {school && school.status !== 'APPROVED' ? (
        <Alert
          variant="warning"
          title="School registration status"
          message={`Your school registration is currently ${statusMeta.label.toLowerCase()}. Some features remain unavailable until your school is approved.`}
        />
      ) : null}

      {canLoadDirectoryCounts && countsError ? (
        <Alert
          variant="error"
          title="Could not load directory counts"
          message={countsError}
          requestId={requestId}
          onRetry={handleRetryCounts}
        />
      ) : null}

      {canLoadDirectoryCounts ? (
        loadingCounts && counts === null ? (
          <div className="vs-kpi-grid" aria-label="Loading directory counts">
            {[0, 1, 2].map((idx) => (
              <Card key={idx}>
                <CardBody>
                  <Skeleton lines={2} label="Loading school count" />
                </CardBody>
              </Card>
            ))}
          </div>
        ) : counts ? (
          <div className="vs-kpi-grid" aria-label="School directory summary">
            <Card>
              <CardBody>
                <div className="vs-kpi-card__top">
                  <p className="vs-kpi-card__label">Teachers</p>
                  <span className="vs-kpi-card__icon vs-kpi-icon--success">
                    <Icon name="users" size={18} />
                  </span>
                </div>
                <p className="vs-kpi-card__value tabular-nums">{counts.teachers}</p>
                <p className="vs-kpi-card__hint">
                  {formatCount(counts.teachers, 'teacher')} in directory
                </p>
              </CardBody>
            </Card>

            <Card>
              <CardBody>
                <div className="vs-kpi-card__top">
                  <p className="vs-kpi-card__label">Students</p>
                  <span className="vs-kpi-card__icon vs-kpi-icon--success">
                    <Icon name="classes" size={18} />
                  </span>
                </div>
                <p className="vs-kpi-card__value tabular-nums">{counts.students}</p>
                <p className="vs-kpi-card__hint">
                  {formatCount(counts.students, 'student')} in directory
                </p>
              </CardBody>
            </Card>

            <Card>
              <CardBody>
                <div className="vs-kpi-card__top">
                  <p className="vs-kpi-card__label">Parents</p>
                  <span className="vs-kpi-card__icon vs-kpi-icon--warning">
                    <Icon name="users" size={18} />
                  </span>
                </div>
                <p className="vs-kpi-card__value tabular-nums">{counts.parents}</p>
                <p className="vs-kpi-card__hint">
                  {formatCount(counts.parents, 'parent')} in directory
                </p>
              </CardBody>
            </Card>
          </div>
        ) : null
      ) : null}

      {canLoadDirectoryCounts && attendanceError ? (
        <Alert
          variant="error"
          title="Could not load today’s attendance pulse"
          message={attendanceError}
          requestId={attendanceRequestId}
          retryLabel="Retry attendance"
          onRetry={handleRetryAttendance}
        />
      ) : null}

      {canLoadDirectoryCounts ? (
        loadingAttendance && dailyReport === null ? (
          <div className="vs-kpi-grid--4" aria-label="Loading daily attendance summary">
            {[0, 1, 2, 3].map((idx) => (
              <Card key={idx}>
                <CardBody>
                  <Skeleton lines={2} label="Loading attendance card" />
                </CardBody>
              </Card>
            ))}
          </div>
        ) : dailyReport ? (
          <div className="vs-stack">
            <div className="vs-kpi-grid--4" aria-label="Today's attendance pulse">
              <div className="vs-kpi-card">
                <div className="vs-kpi-card__top">
                  <p className="vs-kpi-card__label">Enrolled Today</p>
                  <span className="vs-kpi-card__icon vs-kpi-icon--accent">
                    <Icon name="attendance" size={18} />
                  </span>
                </div>
                <p className="vs-kpi-card__value tabular-nums">
                  {dailyReport.totals.total_students}
                </p>
                <p className="vs-kpi-card__hint tabular-nums">
                  {formatCalendarDate(dailyReport.attendance_date)} ·{' '}
                  {formatCount(dailyReport.total, 'active section')}
                </p>
              </div>

              <div className="vs-kpi-card">
                <div className="vs-kpi-card__top">
                  <p className="vs-kpi-card__label">Present Today</p>
                  <span className="vs-kpi-card__icon vs-kpi-icon--success">
                    <Icon name="check" size={18} />
                  </span>
                </div>
                <p className="vs-kpi-card__value tabular-nums">
                  {dailyReport.totals.present_count}
                </p>
                <p className="vs-kpi-card__hint tabular-nums">
                  {dailyReport.totals.marked_count} total marked ({dailyReport.totals.late_count}{' '}
                  late)
                </p>
              </div>

              <div className="vs-kpi-card">
                <div className="vs-kpi-card__top">
                  <p className="vs-kpi-card__label">Absent Today</p>
                  <span className="vs-kpi-card__icon vs-kpi-icon--error">
                    <Icon name="error" size={18} />
                  </span>
                </div>
                <p className="vs-kpi-card__value tabular-nums">
                  {dailyReport.totals.absent_count}
                </p>
                <p className="vs-kpi-card__hint">Explicitly marked absent</p>
              </div>

              <div className="vs-kpi-card">
                <div className="vs-kpi-card__top">
                  <p className="vs-kpi-card__label">Not Marked Today</p>
                  <span
                    className={`vs-kpi-card__icon ${
                      dailyReport.totals.not_marked_count > 0
                        ? 'vs-kpi-icon--warning'
                        : 'vs-kpi-icon--neutral'
                    }`}
                  >
                    <Icon name="warning" size={18} />
                  </span>
                </div>
                <p className="vs-kpi-card__value tabular-nums">
                  {dailyReport.totals.not_marked_count}
                </p>
                <p className="vs-kpi-card__hint">Separate from absent</p>
              </div>
            </div>

            <Card>
              <CardHeader
                title="Sections Needing Attention"
                subtitle="Sections with unmarked students or open attendance sessions for today."
                actions={
                  <div className="vs-row-actions">
                    <Badge
                      variant={attentionSections.length > 0 ? 'warning' : 'success'}
                      numeric
                    >
                      {attentionSections.length > 0
                        ? `${attentionSections.length} Pending`
                        : 'All Clear'}
                    </Badge>
                    <Link to="/attendance" className="vs-btn vs-btn--secondary">
                      View Daily Report
                    </Link>
                  </div>
                }
              />
              <CardBody>
                {dailyReport.total === 0 ? (
                  <p className="vs-muted">
                    No classes or sections are active for today’s date yet.{' '}
                    <Link to="/classes">Set up classes and sections</Link>.
                  </p>
                ) : attentionSections.length === 0 ? (
                  <p className="vs-muted">
                    Every active section has completed today’s attendance marking.
                  </p>
                ) : (
                  <div className="vs-attention-list">
                    {attentionSections.map((item) => {
                      const sessionMeta = formatSessionStatusLabel(item.session_status)
                      return (
                        <div key={item.section_id} className="vs-attention-item">
                          <div className="vs-attention-item__main">
                            <div className="vs-tag-list">
                              <p className="vs-attention-item__title">
                                {item.class_name} — {item.section_name}
                              </p>
                              <Badge variant={sessionMeta.variant}>{sessionMeta.label}</Badge>
                            </div>
                            <p className="vs-cell-sub tabular-nums">
                              {item.summary.not_marked_count} not marked ·{' '}
                              {item.summary.present_count} present · {item.summary.absent_count}{' '}
                              absent of {item.summary.total_students} enrolled
                            </p>
                          </div>
                          <Link
                            to={`/attendance?sectionId=${encodeURIComponent(item.section_id)}&date=${encodeURIComponent(dailyReport.attendance_date)}`}
                            className="vs-btn vs-btn--outline-primary"
                          >
                            Open Attendance
                          </Link>
                        </div>
                      )
                    })}
                  </div>
                )}
              </CardBody>
            </Card>
          </div>
        ) : null
      ) : null}

      <div className="vs-grid-2">
        <Card>
          <CardHeader
            title="Your Account"
            subtitle="Signed-in administrator profile for this school."
            actions={<Badge variant="success">Active</Badge>}
          />
          <CardBody>
            <ul className="vs-kv-list">
              <li className="vs-kv-row">
                <span>Full Name</span>
                <span>{user?.full_name ?? '—'}</span>
              </li>
              <li className="vs-kv-row">
                <span>Role</span>
                <span>{formatRoleLabel(user?.role)}</span>
              </li>
              <li className="vs-kv-row">
                <span>Email</span>
                <span>{user?.email ?? 'Not set'}</span>
              </li>
            </ul>
          </CardBody>
        </Card>

        <Card>
          <CardHeader
            title="School Details"
            subtitle="Registered school information for your workspace."
            actions={<Badge variant={statusMeta.variant}>{statusMeta.label}</Badge>}
          />
          <CardBody>
            <div className="vs-stack">
              <ul className="vs-kv-list">
                <li className="vs-kv-row">
                  <span>School Name</span>
                  <span>{school?.name ?? '—'}</span>
                </li>
                <li className="vs-kv-row">
                  <span>School Code</span>
                  <span className="tabular-nums">{school?.code ?? '—'}</span>
                </li>
              </ul>

              {canLoadDirectoryCounts ? (
                <div className="vs-row-actions">
                  <Link to="/attendance" className="vs-btn vs-btn--primary">
                    Daily Attendance
                  </Link>
                  <Link to="/people" className="vs-btn vs-btn--secondary">
                    Students &amp; Teachers
                  </Link>
                  <Link to="/classes" className="vs-btn vs-btn--secondary">
                    Classes &amp; Sections
                  </Link>
                  <Link to="/academic-years" className="vs-btn vs-btn--secondary">
                    Academic Years
                  </Link>
                  <Link to="/audit-logs" className="vs-btn vs-btn--secondary">
                    Audit History
                  </Link>
                </div>
              ) : null}
            </div>
          </CardBody>
        </Card>
      </div>
    </div>
  )
}
