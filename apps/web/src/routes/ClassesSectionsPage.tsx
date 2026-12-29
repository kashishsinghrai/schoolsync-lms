// School Admin Classes, Sections, Teacher Assignment, and Student Enrolment workspace.

import { useEffect, useId, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  fetchAcademicYears,
  fetchSchoolClasses,
  fetchSectionEnrolments,
  fetchSections,
  fetchSectionTeachers,
} from '../api/academicApi'
import { ApiError } from '../api/client'
import { useAuth } from '../auth/useAuth'
import { ClassFormModal, SectionFormModal } from '../components/academic/ClassSectionModals'
import { SectionSubjectsCard } from '../components/academic/SectionSubjectsCard'
import {
  AssignTeacherModal,
  ConfirmUnassignTeacherModal,
  EnrolStudentModal,
  TransferStudentModal,
  WithdrawStudentModal,
} from '../components/academic/SectionRosterModals'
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
import type {
  AcademicYear,
  EnrolmentStatus,
  SchoolClass,
  SchoolSection,
  SectionEnrolment,
  TeacherAssignment,
} from '../types/academic'
import { formatAcademicErrorMessage } from '../utils/academicErrors'
import {
  formatAssignmentRoleLabel,
  formatCalendarDate,
  formatCount,
  formatEnrolmentStatusLabel,
  formatSchoolStatusLabel,
  formatShortDate,
} from '../utils/labels'

const ENROLMENT_PAGE_LIMIT = 20

const ENROLMENT_STATUS_FILTERS: readonly {
  label: string
  value: EnrolmentStatus | 'ALL'
}[] = [
  { label: 'Active', value: 'ACTIVE' },
  { label: 'Transferred', value: 'TRANSFERRED' },
  { label: 'Withdrawn', value: 'WITHDRAWN' },
  { label: 'All History', value: 'ALL' },
]

export default function ClassesSectionsPage() {
  const { school } = useAuth()
  const isApproved = school?.status === 'APPROVED'
  const schoolStatusMeta = formatSchoolStatusLabel(school?.status)

  const yearSelectId = useId()
  const effectiveDateId = useId()

  // Top-level structure state (academic years and K-12 classes)
  const [baseReloadTick, setBaseReloadTick] = useState(0)
  const [baseLoadedKey, setBaseLoadedKey] = useState<string | null>(null)
  const [years, setYears] = useState<AcademicYear[]>([])
  const [classes, setClasses] = useState<SchoolClass[]>([])
  const [baseError, setBaseError] = useState<string | null>(null)
  const [baseRequestId, setBaseRequestId] = useState<string | null>(null)

  const [selectedYearId, setSelectedYearId] = useState<string | null>(null)
  const [selectedClassId, setSelectedClassId] = useState<string>('ALL')
  const [selectedSectionId, setSelectedSectionId] = useState<string | null>(null)

  // Section list for the selected academic year
  const [sectionsReloadTick, setSectionsReloadTick] = useState(0)
  const [sectionsState, setSectionsState] = useState<{
    loadedYearId: string | null
    items: SchoolSection[]
    error: string | null
    requestId: string | null
  }>({ loadedYearId: null, items: [], error: null, requestId: null })

  // Teacher assignments + Enrolments state for the currently focused section
  const [rosterReloadTick, setRosterReloadTick] = useState(0)
  const [enrolmentStatusFilter, setEnrolmentStatusFilter] = useState<EnrolmentStatus | 'ALL'>(
    'ACTIVE',
  )
  const [effectiveDateFilter, setEffectiveDateFilter] = useState('')
  const [enrolmentOffset, setEnrolmentOffset] = useState(0)
  const [rosterState, setRosterState] = useState<{
    key: string | null
    teachers: TeacherAssignment[]
    enrolments: SectionEnrolment[]
    enrolmentsTotal: number
    error: string | null
    requestId: string | null
  }>({
    key: null,
    teachers: [],
    enrolments: [],
    enrolmentsTotal: 0,
    error: null,
    requestId: null,
  })

  // Banner feedback and modals
  const [bannerMessage, setBannerMessage] = useState<string | null>(null)
  const [classModalOpen, setClassModalOpen] = useState(false)
  const [editingClass, setEditingClass] = useState<SchoolClass | null>(null)
  const [sectionModalOpen, setSectionModalOpen] = useState(false)
  const [editingSection, setEditingSection] = useState<SchoolSection | null>(null)

  const [assignTeacherOpen, setAssignTeacherOpen] = useState(false)
  const [unassignTarget, setUnassignTarget] = useState<TeacherAssignment | null>(null)
  const [enrolStudentOpen, setEnrolStudentOpen] = useState(false)
  const [transferTarget, setTransferTarget] = useState<SectionEnrolment | null>(null)
  const [withdrawTarget, setWithdrawTarget] = useState<SectionEnrolment | null>(null)

  const baseFetchKey = isApproved ? `${school?.id ?? ''}:${baseReloadTick}` : null
  const baseLoading = Boolean(baseFetchKey) && baseLoadedKey !== baseFetchKey

  useEffect(() => {
    if (!baseFetchKey) {
      return
    }
    let active = true
    const controller = new AbortController()

    Promise.all([
      fetchAcademicYears({ limit: 50, offset: 0, signal: controller.signal }),
      fetchSchoolClasses({ limit: 50, offset: 0, signal: controller.signal }),
    ])
      .then(([yearsRes, classesRes]) => {
        if (!active) {
          return
        }
        setYears(yearsRes.items)
        setClasses(classesRes.items)
        setBaseError(null)
        setBaseRequestId(null)
        setBaseLoadedKey(baseFetchKey)
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        setBaseError(formatAcademicErrorMessage(err, 'Could not load classes and academic years.'))
        if (err instanceof ApiError) {
          setBaseRequestId(err.requestId)
        }
        setBaseLoadedKey(baseFetchKey)
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [baseFetchKey])

  const defaultYearId = useMemo(
    () => years.find((yr) => yr.is_current)?.id ?? years[0]?.id ?? null,
    [years],
  )
  const effectiveYearId =
    selectedYearId && years.some((yr) => yr.id === selectedYearId)
      ? selectedYearId
      : defaultYearId

  const sectionsFetchKey =
    isApproved && effectiveYearId ? `${effectiveYearId}:${sectionsReloadTick}` : null
  const sectionsLoading =
    Boolean(sectionsFetchKey) &&
    sectionsState.loadedYearId !== effectiveYearId &&
    sectionsState.error === null

  useEffect(() => {
    if (!sectionsFetchKey || !effectiveYearId) {
      return
    }
    let active = true
    const controller = new AbortController()

    fetchSections({
      academicYearId: effectiveYearId,
      limit: 100,
      offset: 0,
      signal: controller.signal,
    })
      .then((res) => {
        if (!active) {
          return
        }
        setSectionsState({
          loadedYearId: effectiveYearId,
          items: res.items,
          error: null,
          requestId: null,
        })
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        setSectionsState({
          loadedYearId: effectiveYearId,
          items: [],
          error: formatAcademicErrorMessage(err, 'Could not load sections for this academic year.'),
          requestId: err instanceof ApiError ? err.requestId : null,
        })
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [sectionsFetchKey, effectiveYearId])

  const yearSections = sectionsState.items
  const visibleSections = useMemo(
    () =>
      selectedClassId === 'ALL'
        ? yearSections
        : yearSections.filter((sec) => sec.class_id === selectedClassId),
    [yearSections, selectedClassId],
  )

  const effectiveSection = useMemo(
    () =>
      visibleSections.find((sec) => sec.id === selectedSectionId) ??
      visibleSections[0] ??
      null,
    [visibleSections, selectedSectionId],
  )

  const rosterFetchKey =
    isApproved && effectiveSection
      ? `${effectiveSection.id}:${enrolmentStatusFilter}:${effectiveDateFilter}:${enrolmentOffset}:${rosterReloadTick}`
      : null
  const rosterLoading =
    Boolean(rosterFetchKey) &&
    rosterState.key !== rosterFetchKey &&
    rosterState.error === null

  useEffect(() => {
    if (!rosterFetchKey || !effectiveSection) {
      return
    }
    let active = true
    const controller = new AbortController()

    Promise.all([
      fetchSectionTeachers({
        sectionId: effectiveSection.id,
        isActive: true,
        limit: 50,
        offset: 0,
        signal: controller.signal,
      }),
      fetchSectionEnrolments({
        sectionId: effectiveSection.id,
        status: enrolmentStatusFilter === 'ALL' ? null : enrolmentStatusFilter,
        effectiveDate: effectiveDateFilter || null,
        limit: ENROLMENT_PAGE_LIMIT,
        offset: enrolmentOffset,
        signal: controller.signal,
      }),
    ])
      .then(([teachersRes, enrolmentsRes]) => {
        if (!active) {
          return
        }
        setRosterState({
          key: rosterFetchKey,
          teachers: teachersRes.items,
          enrolments: enrolmentsRes.items,
          enrolmentsTotal: enrolmentsRes.total,
          error: null,
          requestId: null,
        })
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        setRosterState({
          key: rosterFetchKey,
          teachers: [],
          enrolments: [],
          enrolmentsTotal: 0,
          error: formatAcademicErrorMessage(
            err,
            'Could not load teachers and student enrolments for this section.',
          ),
          requestId: err instanceof ApiError ? err.requestId : null,
        })
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [
    rosterFetchKey,
    effectiveSection,
    enrolmentStatusFilter,
    effectiveDateFilter,
    enrolmentOffset,
  ])

  function reloadBase() {
    setBaseError(null)
    setBaseRequestId(null)
    setBaseReloadTick((prev) => prev + 1)
  }

  function reloadSections() {
    setSectionsState((prev) => ({ ...prev, error: null, requestId: null }))
    setSectionsReloadTick((prev) => prev + 1)
  }

  function reloadRoster() {
    setRosterState((prev) => ({ ...prev, error: null, requestId: null }))
    setRosterReloadTick((prev) => prev + 1)
  }

  if (school && !isApproved) {
    return (
      <Alert
        variant="warning"
        title="School approval required"
        message={`Your school registration is currently ${schoolStatusMeta.label.toLowerCase()}. Classes, sections, and enrolments unlock after approval.`}
      />
    )
  }

  const activeTeacherIds = new Set(
    rosterState.teachers.filter((item) => item.is_active).map((item) => item.teacher_id),
  )
  const selectedClassObj =
    selectedClassId === 'ALL'
      ? null
      : classes.find((cls) => cls.id === selectedClassId) ?? null
  const activeClassCount = classes.filter((cls) => cls.is_active).length

  const teacherColumns: readonly TableColumn<TeacherAssignment>[] = [
    {
      key: 'teacher',
      header: 'Teacher',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">{row.teacher_full_name}</span>
          <span className="vs-cell-sub">{row.teacher_email ?? 'No email on file'}</span>
        </div>
      ),
    },
    {
      key: 'role',
      header: 'Assignment Role',
      noWrap: true,
      render: (row) => (
        <Badge variant={row.assignment_role === 'CLASS_TEACHER' ? 'accent' : 'neutral'}>
          {formatAssignmentRoleLabel(row.assignment_role)}
        </Badge>
      ),
    },
    {
      key: 'assignedAt',
      header: 'Assigned On',
      noWrap: true,
      render: (row) => <span className="tabular-nums">{formatShortDate(row.assigned_at)}</span>,
    },
    {
      key: 'actions',
      header: 'Actions',
      noWrap: true,
      render: (row) =>
        row.is_active ? (
          <Button variant="outlineDanger" onClick={() => setUnassignTarget(row)}>
            Unassign
          </Button>
        ) : (
          <span className="vs-cell-sub">Unassigned</span>
        ),
    },
  ]

  const enrolmentColumns: readonly TableColumn<SectionEnrolment>[] = [
    {
      key: 'roll',
      header: 'Roll No',
      numeric: true,
      noWrap: true,
      render: (row) =>
        row.roll_number !== null ? (
          <span className="tabular-nums">{row.roll_number}</span>
        ) : (
          <span className="vs-cell-sub">—</span>
        ),
    },
    {
      key: 'student',
      header: 'Student',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">{row.student_full_name}</span>
          <span className="vs-cell-sub tabular-nums">Adm {row.admission_number}</span>
        </div>
      ),
    },
    {
      key: 'dates',
      header: 'Enrolment Dates',
      noWrap: true,
      render: (row) => (
        <span className="vs-cell-sub tabular-nums vs-nowrap">
          {formatCalendarDate(row.start_date)} –{' '}
          {row.end_date ? formatCalendarDate(row.end_date) : 'Present'}
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      noWrap: true,
      render: (row) => {
        const meta = formatEnrolmentStatusLabel(row.status)
        return <Badge variant={meta.variant}>{meta.label}</Badge>
      },
    },
    {
      key: 'actions',
      header: 'Actions',
      noWrap: true,
      render: (row) =>
        row.status === 'ACTIVE' ? (
          <div className="vs-row-actions">
            <Button variant="outlinePrimary" onClick={() => setTransferTarget(row)}>
              Transfer
            </Button>
            <Button variant="outlineDanger" onClick={() => setWithdrawTarget(row)}>
              Withdraw
            </Button>
          </div>
        ) : (
          <span className="vs-cell-sub">{formatEnrolmentStatusLabel(row.status).label}</span>
        ),
    },
  ]

  const rangeStart = rosterState.enrolmentsTotal === 0 ? 0 : enrolmentOffset + 1
  const rangeEnd = Math.min(
    enrolmentOffset + rosterState.enrolments.length,
    rosterState.enrolmentsTotal,
  )
  const hasPrevious = enrolmentOffset > 0
  const hasNext = enrolmentOffset + ENROLMENT_PAGE_LIMIT < rosterState.enrolmentsTotal

  return (
    <div className="vs-stack">
      {bannerMessage ? (
        <Alert variant="success" title="Updated" message={bannerMessage} />
      ) : null}

      {baseError ? (
        <Alert
          variant="error"
          title="Could not load classes and years"
          message={baseError}
          requestId={baseRequestId}
          onRetry={reloadBase}
        />
      ) : null}

      <Card>
        <CardHeader
          title="Classes & Sections"
          subtitle="Organize academic year sections, assign teachers, and manage student placements."
          actions={
            <div className="vs-row-actions">
              <Button
                variant="secondary"
                onClick={() => {
                  setEditingClass(null)
                  setClassModalOpen(true)
                }}
              >
                <Icon name="plus" size={16} />
                <span>Add Class</span>
              </Button>
              <Button
                variant="primary"
                disabled={years.length === 0 || activeClassCount === 0}
                onClick={() => {
                  setEditingSection(null)
                  setSectionModalOpen(true)
                }}
              >
                <Icon name="plus" size={16} />
                <span>Add Class Section</span>
              </Button>
            </div>
          }
        />
        <CardBody>
          {baseLoading ? (
            <Skeleton lines={3} label="Loading classes and academic years" />
          ) : years.length === 0 ? (
            <EmptyState
              icon="calendar"
              title="No academic years configured"
              description="Create an academic year before adding sections or enrolling students."
              action={
                <Link to="/academic-years" className="vs-btn vs-btn--primary">
                  Go to Academic Years
                </Link>
              }
            />
          ) : classes.length === 0 ? (
            <EmptyState
              icon="classes"
              title="No classes yet"
              description="Create your first K-12 class (such as Class 8) before adding sections."
              action={
                <Button
                  variant="primary"
                  onClick={() => {
                    setEditingClass(null)
                    setClassModalOpen(true)
                  }}
                >
                  Add Class
                </Button>
              }
            />
          ) : (
            <div className="vs-stack">
              <div className="vs-filter-bar">
                <div className="vs-inline-field">
                  <label htmlFor={yearSelectId} className="vs-field__label">
                    <span>Academic Year</span>
                  </label>
                  <select
                    id={yearSelectId}
                    className="vs-select"
                    value={effectiveYearId ?? ''}
                    onChange={(e) => {
                      setSelectedYearId(e.target.value)
                      setSelectedSectionId(null)
                      setEnrolmentOffset(0)
                    }}
                  >
                    {years.map((yr) => (
                      <option key={yr.id} value={yr.id}>
                        {yr.name}
                        {yr.is_current ? ' (Current)' : ''}
                      </option>
                    ))}
                  </select>
                </div>

                {selectedClassObj ? (
                  <Button
                    variant="secondary"
                    onClick={() => {
                      setEditingClass(selectedClassObj)
                      setClassModalOpen(true)
                    }}
                  >
                    Edit {selectedClassObj.name}
                  </Button>
                ) : null}
              </div>

              <div
                className="vs-filter-pills"
                role="tablist"
                aria-label="Filter sections by class"
              >
                <button
                  type="button"
                  role="tab"
                  aria-selected={selectedClassId === 'ALL'}
                  className={`vs-pill-btn${selectedClassId === 'ALL' ? ' vs-pill-btn--active' : ''}`}
                  onClick={() => {
                    setSelectedClassId('ALL')
                    setSelectedSectionId(null)
                    setEnrolmentOffset(0)
                  }}
                >
                  All Classes
                </button>
                {classes.map((cls) => {
                  const active = selectedClassId === cls.id
                  return (
                    <button
                      key={cls.id}
                      type="button"
                      role="tab"
                      aria-selected={active}
                      className={`vs-pill-btn${active ? ' vs-pill-btn--active' : ''}`}
                      onClick={() => {
                        setSelectedClassId(cls.id)
                        setSelectedSectionId(null)
                        setEnrolmentOffset(0)
                      }}
                    >
                      {cls.name}
                      {!cls.is_active ? ' (Inactive)' : ''}
                    </button>
                  )
                })}
              </div>
            </div>
          )}
        </CardBody>
      </Card>

      {years.length > 0 && classes.length > 0 ? (
        <section aria-label="Class sections grid" className="vs-stack">
          {sectionsState.error ? (
            <Alert
              variant="error"
              title="Could not load sections"
              message={sectionsState.error}
              requestId={sectionsState.requestId}
              onRetry={reloadSections}
            />
          ) : sectionsLoading ? (
            <div className="vs-section-grid">
              {[0, 1, 2].map((idx) => (
                <Card key={idx}>
                  <CardBody>
                    <Skeleton lines={2} label="Loading section card" />
                  </CardBody>
                </Card>
              ))}
            </div>
          ) : visibleSections.length === 0 ? (
            <Card>
              <CardBody>
                <EmptyState
                  icon="classes"
                  title="No sections found"
                  description="Add a class section to start assigning teachers and enrolling students."
                  action={
                    activeClassCount > 0 ? (
                      <Button
                        variant="primary"
                        onClick={() => {
                          setEditingSection(null)
                          setSectionModalOpen(true)
                        }}
                      >
                        Add Class Section
                      </Button>
                    ) : undefined
                  }
                />
              </CardBody>
            </Card>
          ) : (
            <div className="vs-section-grid">
              {visibleSections.map((section) => {
                const selected = effectiveSection?.id === section.id
                return (
                  <article
                    key={section.id}
                    className={`vs-section-card${selected ? ' vs-section-card--selected' : ''}`}
                  >
                    <div className="vs-section-card__top">
                      <div>
                        <h2 className="vs-section-card__title">
                          {section.class_name} — Section {section.name}
                        </h2>
                        <p className="vs-cell-sub">
                          Grade {section.grade_level} · {section.academic_year_name}
                        </p>
                      </div>
                      <Badge variant={section.is_active ? 'success' : 'neutral'}>
                        {section.is_active ? 'Active' : 'Inactive'}
                      </Badge>
                    </div>

                    <p className="vs-cell-sub">
                      Class Teacher:{' '}
                      <strong>
                        {section.class_teacher_names.length > 0
                          ? section.class_teacher_names.join(', ')
                          : 'Not assigned'}
                      </strong>
                    </p>

                    <p className="vs-cell-sub tabular-nums">
                      {formatCount(section.active_student_count, 'student')}
                      {section.room_label ? ` · ${section.room_label}` : ''}
                      {section.capacity !== null ? ` · Capacity ${section.capacity}` : ''}
                    </p>

                    <div className="vs-row-actions">
                      {selected ? (
                        <Badge variant="accent">Selected</Badge>
                      ) : (
                        <Button
                          variant="outlinePrimary"
                          onClick={() => {
                            setSelectedSectionId(section.id)
                            setEnrolmentOffset(0)
                          }}
                        >
                          Manage Roster
                        </Button>
                      )}
                      <Button
                        variant="secondary"
                        onClick={() => {
                          setEditingSection(section)
                          setSectionModalOpen(true)
                        }}
                      >
                        Edit
                      </Button>
                    </div>
                  </article>
                )
              })}
            </div>
          )}
        </section>
      ) : null}

      {effectiveSection ? (
        <div className="vs-stack">
          {rosterState.error ? (
            <Alert
              variant="error"
              title="Could not load section roster"
              message={rosterState.error}
              requestId={rosterState.requestId}
              onRetry={reloadRoster}
            />
          ) : null}

          {!effectiveSection.is_active ? (
            <Alert
              variant="info"
              title="Section is inactive"
              message="Reactivate this section before assigning teachers or adding new enrolments."
            />
          ) : null}

          <Card>
            <CardHeader
              title={`${effectiveSection.class_name} — Section ${effectiveSection.name}: Assigned Teachers`}
              subtitle="Assign teachers to authorize attendance and roster access for this section."
              actions={
                <div className="vs-row-actions">
                  <Button
                    variant="secondary"
                    isLoading={rosterLoading}
                    loadingLabel="Refreshing..."
                    onClick={reloadRoster}
                  >
                    <Icon name="refresh" size={16} />
                    <span>Refresh</span>
                  </Button>
                  <Button
                    variant="primary"
                    disabled={!effectiveSection.is_active}
                    onClick={() => setAssignTeacherOpen(true)}
                  >
                    <Icon name="plus" size={16} />
                    <span>Assign Teacher</span>
                  </Button>
                </div>
              }
            />
            <CardBody>
              {rosterLoading ? (
                <Skeleton lines={3} label="Loading section teachers" />
              ) : rosterState.teachers.length === 0 ? (
                <EmptyState
                  icon="users"
                  title="No teachers assigned yet"
                  description="Search your teacher directory to assign a class teacher or co-teacher."
                  action={
                    effectiveSection.is_active ? (
                      <Button variant="primary" onClick={() => setAssignTeacherOpen(true)}>
                        Assign Teacher
                      </Button>
                    ) : undefined
                  }
                />
              ) : (
                <Table
                  caption={`Assigned teachers for ${effectiveSection.class_name} Section ${effectiveSection.name}`}
                  columns={teacherColumns}
                  rows={rosterState.teachers}
                  getRowKey={(row) => row.id}
                />
              )}
            </CardBody>
          </Card>

          <SectionSubjectsCard section={effectiveSection} onBanner={setBannerMessage} />

          <Card>
            <CardHeader
              title={`${effectiveSection.class_name} — Section ${effectiveSection.name}: Student Enrolments`}
              subtitle="Enrol students, confirm same-year section transfers, and manage withdrawals."
              actions={
                <div className="vs-row-actions">
                  <Button
                    variant="secondary"
                    isLoading={rosterLoading}
                    loadingLabel="Refreshing..."
                    onClick={reloadRoster}
                  >
                    <Icon name="refresh" size={16} />
                    <span>Refresh</span>
                  </Button>
                  <Button
                    variant="primary"
                    disabled={!effectiveSection.is_active}
                    onClick={() => setEnrolStudentOpen(true)}
                  >
                    <Icon name="plus" size={16} />
                    <span>Enrol Student</span>
                  </Button>
                </div>
              }
            />
            <CardBody>
              <div className="vs-stack">
                <div className="vs-filter-bar">
                  <div
                    className="vs-filter-pills"
                    role="group"
                    aria-label="Filter enrolments by status"
                  >
                    {ENROLMENT_STATUS_FILTERS.map((filter) => {
                      const active = enrolmentStatusFilter === filter.value
                      return (
                        <button
                          key={filter.value}
                          type="button"
                          aria-pressed={active}
                          className={`vs-pill-btn${active ? ' vs-pill-btn--active' : ''}`}
                          onClick={() => {
                            setEnrolmentStatusFilter(filter.value)
                            setEnrolmentOffset(0)
                          }}
                        >
                          {filter.label}
                        </button>
                      )
                    })}
                  </div>

                  <div className="vs-date-filter-stack">
                    <div className="vs-inline-field">
                      <label htmlFor={effectiveDateId} className="vs-field__label">
                        <span>As of Date</span>
                      </label>
                      <input
                        id={effectiveDateId}
                        type="date"
                        className="vs-input vs-input--compact"
                        value={effectiveDateFilter}
                        onChange={(e) => {
                          setEffectiveDateFilter(e.target.value)
                          setEnrolmentOffset(0)
                        }}
                      />
                      {effectiveDateFilter ? (
                        <Button
                          variant="ghost"
                          onClick={() => {
                            setEffectiveDateFilter('')
                            setEnrolmentOffset(0)
                          }}
                        >
                          Clear
                        </Button>
                      ) : null}
                    </div>
                    {effectiveDateFilter ? (
                      <p className="vs-field__hint vs-date-preview">
                        Chosen date: {formatCalendarDate(effectiveDateFilter)}
                      </p>
                    ) : null}
                  </div>
                </div>

                {!rosterLoading ? (
                  <p className="vs-muted tabular-nums">
                    {rosterState.enrolmentsTotal === 0
                      ? '0 enrolments match these filters'
                      : `Showing ${rangeStart}–${rangeEnd} of ${formatCount(rosterState.enrolmentsTotal, 'student')}`}
                  </p>
                ) : null}

                {rosterLoading ? (
                  <Skeleton lines={4} label="Loading student enrolments" />
                ) : rosterState.enrolments.length === 0 ? (
                  <EmptyState
                    icon="users"
                    title="No matching enrolments"
                    description="Enrol an active student or adjust your status and date filters."
                    action={
                      enrolmentStatusFilter === 'ACTIVE' &&
                      !effectiveDateFilter &&
                      effectiveSection.is_active ? (
                        <Button variant="primary" onClick={() => setEnrolStudentOpen(true)}>
                          Enrol Student
                        </Button>
                      ) : undefined
                    }
                  />
                ) : (
                  <>
                    <Table
                      caption={`Enrolled students for ${effectiveSection.class_name} Section ${effectiveSection.name}`}
                      columns={enrolmentColumns}
                      rows={rosterState.enrolments}
                      getRowKey={(row) => row.id}
                    />
                    <div className="vs-pagination">
                      <span className="vs-muted tabular-nums">
                        Showing {rangeStart}–{rangeEnd} of {rosterState.enrolmentsTotal}
                      </span>
                      <div className="vs-row-actions">
                        <Button
                          variant="secondary"
                          disabled={!hasPrevious}
                          onClick={() =>
                            setEnrolmentOffset(Math.max(0, enrolmentOffset - ENROLMENT_PAGE_LIMIT))
                          }
                        >
                          Previous
                        </Button>
                        <Button
                          variant="secondary"
                          disabled={!hasNext}
                          onClick={() => setEnrolmentOffset(enrolmentOffset + ENROLMENT_PAGE_LIMIT)}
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
      ) : null}

      {classModalOpen ? (
        <ClassFormModal
          key={editingClass?.id ?? `new-class-${baseReloadTick}`}
          isOpen
          editingClass={editingClass}
          onClose={() => {
            setClassModalOpen(false)
            setEditingClass(null)
          }}
          onSaved={(saved, isEdit) => {
            setClassModalOpen(false)
            setEditingClass(null)
            setBannerMessage(
              isEdit
                ? `${saved.name} updated.`
                : `Class ${saved.name} (Grade ${saved.grade_level}) created.`,
            )
            reloadBase()
            reloadSections()
          }}
        />
      ) : null}

      {sectionModalOpen ? (
        <SectionFormModal
          key={editingSection?.id ?? `new-section-${sectionsReloadTick}`}
          isOpen
          editingSection={editingSection}
          academicYears={years}
          classes={classes}
          defaultYearId={effectiveYearId ?? ''}
          defaultClassId={selectedClassId === 'ALL' ? '' : selectedClassId}
          onClose={() => {
            setSectionModalOpen(false)
            setEditingSection(null)
          }}
          onSaved={(saved, isEdit) => {
            setSectionModalOpen(false)
            setEditingSection(null)
            setSelectedSectionId(saved.id)
            setBannerMessage(
              isEdit
                ? `${saved.class_name} — Section ${saved.name} updated.`
                : `Section ${saved.name} added under ${saved.class_name}.`,
            )
            reloadSections()
          }}
        />
      ) : null}

      {assignTeacherOpen && effectiveSection ? (
        <AssignTeacherModal
          key={`assign-${effectiveSection.id}-${rosterReloadTick}`}
          section={effectiveSection}
          assignedTeacherIds={activeTeacherIds}
          onClose={() => setAssignTeacherOpen(false)}
          onAssigned={(created) => {
            setAssignTeacherOpen(false)
            setBannerMessage(
              `${created.teacher_full_name} assigned to ${effectiveSection.class_name} — Section ${effectiveSection.name}.`,
            )
            reloadRoster()
            reloadSections()
          }}
        />
      ) : null}

      {unassignTarget && effectiveSection ? (
        <ConfirmUnassignTeacherModal
          key={`unassign-${unassignTarget.id}`}
          section={effectiveSection}
          assignment={unassignTarget}
          onClose={() => setUnassignTarget(null)}
          onUnassigned={(updated) => {
            setUnassignTarget(null)
            setBannerMessage(
              `${updated.teacher_full_name} unassigned from ${effectiveSection.class_name} — Section ${effectiveSection.name}.`,
            )
            reloadRoster()
            reloadSections()
          }}
        />
      ) : null}

      {enrolStudentOpen && effectiveSection ? (
        <EnrolStudentModal
          key={`enrol-${effectiveSection.id}-${rosterReloadTick}`}
          section={effectiveSection}
          onClose={() => setEnrolStudentOpen(false)}
          onEnrolled={(created) => {
            setEnrolStudentOpen(false)
            setBannerMessage(
              `${created.student_full_name} enrolled in ${effectiveSection.class_name} — Section ${effectiveSection.name}.`,
            )
            reloadRoster()
            reloadSections()
          }}
        />
      ) : null}

      {transferTarget && effectiveSection ? (
        <TransferStudentModal
          key={`transfer-${transferTarget.id}`}
          currentSection={effectiveSection}
          enrolment={transferTarget}
          sameYearSections={yearSections}
          onClose={() => setTransferTarget(null)}
          onTransferred={(updated) => {
            setTransferTarget(null)
            const dest = yearSections.find((sec) => sec.id === updated.section_id)
            const destLabel = dest ? `${dest.class_name} — Section ${dest.name}` : 'new section'
            setBannerMessage(
              `${updated.student_full_name} transferred to ${destLabel} effective ${formatCalendarDate(updated.start_date)}.`,
            )
            reloadRoster()
            reloadSections()
          }}
        />
      ) : null}

      {withdrawTarget && effectiveSection ? (
        <WithdrawStudentModal
          key={`withdraw-${withdrawTarget.id}`}
          currentSection={effectiveSection}
          enrolment={withdrawTarget}
          onClose={() => setWithdrawTarget(null)}
          onWithdrawn={(updated) => {
            setWithdrawTarget(null)
            setBannerMessage(`${updated.student_full_name} withdrawn from this section.`)
            reloadRoster()
            reloadSections()
          }}
        />
      ) : null}
    </div>
  )
}
