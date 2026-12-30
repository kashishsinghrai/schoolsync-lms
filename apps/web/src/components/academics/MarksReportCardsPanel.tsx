// Exam assessments, versioned marks entry, overrides, term locking, and home-tip notes.

import { useEffect, useId, useState, type FormEvent } from 'react'
import { fetchSectionEnrolments } from '../../api/academicApi'
import { ApiError } from '../../api/client'
import {
  createSchoolAssessment,
  fetchSchoolAssessmentMarks,
  fetchSchoolAssessments,
  lockSchoolAssessment,
  lockTermReportCards,
  overrideSchoolAssessmentMarks,
  publishSchoolAssessment,
  saveSchoolAssessmentMarks,
  upsertSchoolReportCardNote,
} from '../../api/assessmentsApi'
import type { SchoolSection, SectionEnrolment } from '../../types/academic'
import type {
  AssessmentMarksResponse,
  AssessmentSummary,
  AssessmentType,
  MarkEntryPayload,
} from '../../types/assessments'
import type { SubjectItem } from '../../types/syllabus'
import { formatAcademicErrorMessage } from '../../utils/academicErrors'
import {
  formatAssessmentTypeLabel,
  formatCalendarDate,
  formatCount,
  formatPublishStatusLabel,
  formatResultBandLabel,
} from '../../utils/labels'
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
} from '../ui'

interface MarksReportCardsPanelProps {
  sections: readonly SchoolSection[]
  subjects: readonly SubjectItem[]
}

interface EditableMarkRow {
  studentId: string
  fullName: string
  admissionNumber: string | null
  rollNumber: number | null
  marksInput: string
  isAbsent: boolean
  remarks: string
  resultBand: AssessmentMarksResponse['roster'][number]['result_band']
}

export function MarksReportCardsPanel({ sections, subjects }: MarksReportCardsPanelProps) {
  const [sectionId, setSectionId] = useState(() => sections[0]?.id ?? '')
  const [termFilter, setTermFilter] = useState('Term 1')
  const [assessments, setAssessments] = useState<AssessmentSummary[]>([])
  const [loadedListKey, setLoadedListKey] = useState<string | null>(null)
  const [reloadTick, setReloadTick] = useState(0)

  const [selectedAssessmentId, setSelectedAssessmentId] = useState<string | null>(null)
  const [marksDetail, setMarksDetail] = useState<AssessmentMarksResponse | null>(null)
  const [draftRows, setDraftRows] = useState<EditableMarkRow[]>([])
  const [loadingMarks, setLoadingMarks] = useState(false)
  const [savingMarks, setSavingMarks] = useState(false)

  const [banner, setBanner] = useState<string | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)

  const [createOpen, setCreateOpen] = useState(false)
  const [newSectionId, setNewSectionId] = useState(() => sections[0]?.id ?? '')
  const [newSubjectId, setNewSubjectId] = useState(() => subjects[0]?.id ?? '')
  const [newTerm, setNewTerm] = useState('Term 1')
  const [newName, setNewName] = useState('')
  const [newType, setNewType] = useState<AssessmentType>('UNIT_TEST')
  const [newDate, setNewDate] = useState(new Date().toISOString().slice(0, 10))
  const [newMaxMarks, setNewMaxMarks] = useState('25')
  const [newPassMarks, setNewPassMarks] = useState('9')
  const [createError, setCreateError] = useState<string | null>(null)
  const [creating, setCreating] = useState(false)

  const [overrideOpen, setOverrideOpen] = useState(false)
  const [overrideReason, setOverrideReason] = useState('')
  const [overrideError, setOverrideError] = useState<string | null>(null)

  const [lockTermOpen, setLockTermOpen] = useState(false)
  const [lockingTerm, setLockingTerm] = useState(false)

  const [enrolments, setEnrolments] = useState<SectionEnrolment[]>([])
  const [tipStudentId, setTipStudentId] = useState('')
  const [tipText, setTipText] = useState('')
  const [strengthLabel, setStrengthLabel] = useState('')
  const [savingTip, setSavingTip] = useState(false)

  const secSelectId = useId()
  const termSelectId = useId()

  const activeSectionId = sectionId || sections[0]?.id || ''
  const activeNewSectionId = newSectionId || sections[0]?.id || ''
  const activeNewSubjectId = newSubjectId || subjects[0]?.id || ''
  const visibleEnrolments = activeSectionId ? enrolments : []
  const activeTipStudentId = tipStudentId || visibleEnrolments[0]?.student_id || ''

  const listRequestKey = `${activeSectionId}|${termFilter}|${reloadTick}`
  const loadingList = loadedListKey !== listRequestKey

  useEffect(() => {
    let active = true
    const controller = new AbortController()
    fetchSchoolAssessments({
      sectionId: activeSectionId || undefined,
      termLabel: termFilter || undefined,
      limit: 50,
      offset: 0,
      signal: controller.signal,
    })
      .then((res) => {
        if (!active) {
          return
        }
        setAssessments(res.items)
        setErrorMessage(null)
        setRequestId(null)
        setLoadedListKey(listRequestKey)
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        if (err instanceof ApiError) {
          setErrorMessage(formatAcademicErrorMessage(err))
          setRequestId(err.requestId)
        } else {
          setErrorMessage('Could not load assessments right now.')
        }
        setLoadedListKey(listRequestKey)
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [activeSectionId, termFilter, listRequestKey])

  useEffect(() => {
    if (!activeSectionId) {
      return
    }
    let active = true
    const controller = new AbortController()
    fetchSectionEnrolments({
      sectionId: activeSectionId,
      status: 'ACTIVE',
      limit: 100,
      offset: 0,
      signal: controller.signal,
    })
      .then((res) => {
        if (!active) {
          return
        }
        setEnrolments(res.items)
        const firstItem = res.items[0]
        if (firstItem) {
          setTipStudentId((prev) =>
            res.items.some((item) => item.student_id === prev) ? prev : firstItem.student_id,
          )
        }
      })
      .catch(() => {
        // Silently leave tip picker empty if roster fails while main error banner already reports.
      })
    return () => {
      active = false
      controller.abort()
    }
  }, [activeSectionId])

  function hydrateEditableMarks(res: AssessmentMarksResponse) {
    setMarksDetail(res)
    setDraftRows(
      res.roster.map((item) => ({
        studentId: item.student_id,
        fullName: item.full_name,
        admissionNumber: item.admission_number,
        rollNumber: item.roll_number,
        marksInput:
          item.marks_obtained !== null && item.marks_obtained !== undefined
            ? String(item.marks_obtained)
            : '',
        isAbsent: item.is_absent,
        remarks: item.remarks ?? '',
        resultBand: item.result_band,
      })),
    )
  }

  async function handleSelectAssessment(assessmentId: string) {
    setSelectedAssessmentId(assessmentId)
    setLoadingMarks(true)
    setErrorMessage(null)
    try {
      const res = await fetchSchoolAssessmentMarks(assessmentId)
      hydrateEditableMarks(res)
    } catch (err) {
      setErrorMessage(formatAcademicErrorMessage(err, 'Could not load marks roster.'))
    } finally {
      setLoadingMarks(false)
    }
  }

  function buildMarkEntries(): MarkEntryPayload[] | null {
    if (!marksDetail) {
      return null
    }
    const maxMarks = Number(marksDetail.assessment.max_marks)
    const entries: MarkEntryPayload[] = []
    for (const row of draftRows) {
      if (!row.isAbsent && row.marksInput.trim() === '') {
        continue
      }
      if (row.isAbsent) {
        entries.push({
          student_id: row.studentId,
          marks_obtained: null,
          is_absent: true,
          remarks: row.remarks.trim() || null,
        })
      } else {
        const numeric = Number(row.marksInput)
        if (Number.isNaN(numeric) || numeric < 0 || numeric > maxMarks) {
          setErrorMessage(
            `${row.fullName}'s marks must be between 0 and ${marksDetail.assessment.max_marks}.`,
          )
          return null
        }
        entries.push({
          student_id: row.studentId,
          marks_obtained: numeric,
          is_absent: false,
          remarks: row.remarks.trim() || null,
        })
      }
    }
    if (entries.length === 0) {
      setErrorMessage('Enter marks or mark absent for at least one student before saving.')
      return null
    }
    return entries
  }

  async function handleSaveDraftMarks() {
    if (!marksDetail) {
      return
    }
    setErrorMessage(null)
    const entries = buildMarkEntries()
    if (!entries) {
      return
    }
    setSavingMarks(true)
    try {
      const updated = await saveSchoolAssessmentMarks(marksDetail.assessment.id, {
        expected_version: marksDetail.assessment.version,
        entries,
      })
      hydrateEditableMarks(updated)
      setBanner(`Marks saved for ${updated.assessment.name}.`)
      setReloadTick((prev) => prev + 1)
    } catch (err) {
      setErrorMessage(formatAcademicErrorMessage(err))
    } finally {
      setSavingMarks(false)
    }
  }

  async function handleOverrideSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!marksDetail) {
      return
    }
    setOverrideError(null)
    if (overrideReason.trim().length < 3) {
      setOverrideError('Enter an audit reason of at least 3 characters.')
      return
    }
    const entries = buildMarkEntries()
    if (!entries) {
      return
    }
    setSavingMarks(true)
    try {
      const updated = await overrideSchoolAssessmentMarks(marksDetail.assessment.id, {
        expected_version: marksDetail.assessment.version,
        reason: overrideReason.trim(),
        entries,
      })
      hydrateEditableMarks(updated)
      setOverrideOpen(false)
      setOverrideReason('')
      setBanner(`Updated published marks for ${updated.assessment.name}.`)
      setReloadTick((prev) => prev + 1)
    } catch (err) {
      setOverrideError(formatAcademicErrorMessage(err, 'Could not update marks.'))
    } finally {
      setSavingMarks(false)
    }
  }

  async function handlePublishOrLock(row: AssessmentSummary, action: 'publish' | 'lock') {
    setErrorMessage(null)
    setBanner(null)
    try {
      const updated =
        action === 'publish'
          ? await publishSchoolAssessment(row.id)
          : await lockSchoolAssessment(row.id)
      setBanner(
        action === 'publish'
          ? `"${updated.name}" results published for parents and students.`
          : `"${updated.name}" locked.`,
      )
      if (selectedAssessmentId === row.id) {
        await handleSelectAssessment(row.id)
      }
      setReloadTick((prev) => prev + 1)
    } catch (err) {
      setErrorMessage(formatAcademicErrorMessage(err))
    }
  }

  async function handleCreateAssessment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setCreateError(null)
    const maxVal = Number(newMaxMarks)
    const passVal = Number(newPassMarks)
    if (!activeNewSectionId || !activeNewSubjectId || newName.trim().length < 2) {
      setCreateError('Select a section, subject, and assessment title.')
      return
    }
    if (Number.isNaN(maxVal) || maxVal <= 0 || Number.isNaN(passVal) || passVal < 0 || passVal > maxVal) {
      setCreateError('Pass marks must be between 0 and maximum marks.')
      return
    }
    setCreating(true)
    try {
      const created = await createSchoolAssessment({
        section_id: activeNewSectionId,
        subject_id: activeNewSubjectId,
        term_label: newTerm.trim() || 'Term 1',
        name: newName.trim(),
        assessment_type: newType,
        assessment_date: newDate,
        max_marks: maxVal,
        pass_marks: passVal,
      })
      setCreateOpen(false)
      setNewName('')
      setBanner(`Assessment "${created.name}" created for ${formatCalendarDate(created.assessment_date)}.`)
      setReloadTick((prev) => prev + 1)
      await handleSelectAssessment(created.id)
    } catch (err) {
      setCreateError(formatAcademicErrorMessage(err, 'Could not create assessment.'))
    } finally {
      setCreating(false)
    }
  }

  async function handleLockTerm() {
    if (!activeSectionId) {
      return
    }
    setLockingTerm(true)
    try {
      const res = await lockTermReportCards({
        section_id: activeSectionId,
        term_label: termFilter.trim() || 'Term 1',
      })
      setLockTermOpen(false)
      setBanner(
        `Locked ${formatCount(res.locked_count, 'published assessment')} for ${res.term_label}.`,
      )
      setReloadTick((prev) => prev + 1)
      if (selectedAssessmentId) {
        await handleSelectAssessment(selectedAssessmentId)
      }
    } catch (err) {
      setErrorMessage(formatAcademicErrorMessage(err, 'Could not lock term results.'))
    } finally {
      setLockingTerm(false)
    }
  }

  async function handleSaveHomeTip(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const currentSection = sections.find((s) => s.id === activeSectionId)
    if (!currentSection || !activeTipStudentId || tipText.trim().length < 3) {
      setErrorMessage('Select a student and write at least 3 characters of guidance.')
      return
    }
    setSavingTip(true)
    setErrorMessage(null)
    try {
      await upsertSchoolReportCardNote({
        academic_year_id: currentSection.academic_year_id,
        student_id: activeTipStudentId,
        term_label: termFilter.trim() || 'Term 1',
        help_at_home_tip: tipText.trim(),
        strength_label: strengthLabel.trim() || null,
      })
      setTipText('')
      setStrengthLabel('')
      setBanner('Parent home-support note saved on the term report card.')
    } catch (err) {
      setErrorMessage(formatAcademicErrorMessage(err, 'Could not save report card note.'))
    } finally {
      setSavingTip(false)
    }
  }

  const assessmentColumns: readonly TableColumn<AssessmentSummary>[] = [
    {
      key: 'name',
      header: 'Assessment',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">{row.name}</span>
          <span className="vs-cell-sub">
            {row.class_name} — {row.section_name} · {row.subject_name} ·{' '}
            {formatAssessmentTypeLabel(row.assessment_type)} ·{' '}
            {formatCalendarDate(row.assessment_date)}
          </span>
        </div>
      ),
    },
    {
      key: 'progress',
      header: 'Marks Progress',
      noWrap: true,
      render: (row) => (
        <span className="tabular-nums">
          {row.entered_count}/{row.enrolled_count} entered · Max {row.max_marks}
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Publication',
      noWrap: true,
      render: (row) => {
        const meta = formatPublishStatusLabel(row.status)
        return <Badge variant={meta.variant}>{meta.label}</Badge>
      },
    },
    {
      key: 'actions',
      header: 'Actions',
      noWrap: true,
      render: (row) => (
        <div className="vs-row-actions">
          <Button variant="secondary" onClick={() => void handleSelectAssessment(row.id)}>
            Open Marks
          </Button>
          {row.status === 'DRAFT' ? (
            <Button
              variant="outlinePrimary"
              onClick={() => void handlePublishOrLock(row, 'publish')}
            >
              Publish
            </Button>
          ) : null}
          {row.status === 'PUBLISHED' ? (
            <Button
              variant="outlinePrimary"
              onClick={() => void handlePublishOrLock(row, 'lock')}
            >
              Lock
            </Button>
          ) : null}
        </div>
      ),
    },
  ]

  const isPublishedOrLocked =
    marksDetail !== null && marksDetail.assessment.status !== 'DRAFT'
  const publishedInView = assessments.filter((a) => a.status === 'PUBLISHED').length

  return (
    <div className="vs-stack">
      {banner ? <Alert variant="success" title="Updated" message={banner} /> : null}
      {errorMessage ? (
        <Alert
          variant="error"
          title="Could not complete update"
          message={errorMessage}
          requestId={requestId}
          onRetry={() => setReloadTick((prev) => prev + 1)}
        />
      ) : null}

      <Card>
        <CardHeader
          title="Exam Assessments & Report Card Controls"
          subtitle="Enter marks, publish subject results individually, or lock an entire term."
          actions={
            <div className="vs-row-actions">
              <Button
                variant="secondary"
                disabled={!activeSectionId || publishedInView === 0}
                onClick={() => setLockTermOpen(true)}
              >
                <Icon name="lock" size={16} />
                <span>Lock Term Results</span>
              </Button>
              <Button variant="primary" onClick={() => setCreateOpen(true)}>
                <Icon name="plus" size={16} />
                <span>New Assessment</span>
              </Button>
            </div>
          }
        />
        <CardBody>
          <div className="vs-stack">
            <div className="vs-grid-2">
              <div className="vs-field">
                <label htmlFor={secSelectId} className="vs-field__label">
                  Section
                </label>
                <select
                  id={secSelectId}
                  className="vs-select"
                  value={activeSectionId}
                  onChange={(e) => {
                    setSectionId(e.target.value)
                    setSelectedAssessmentId(null)
                    setMarksDetail(null)
                  }}
                >
                  {sections.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.class_name} — {s.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="vs-field">
                <label htmlFor={termSelectId} className="vs-field__label">
                  Term
                </label>
                <select
                  id={termSelectId}
                  className="vs-select"
                  value={termFilter}
                  onChange={(e) => setTermFilter(e.target.value)}
                >
                  <option value="Term 1">Term 1</option>
                  <option value="Term 2">Term 2</option>
                  <option value="">All terms</option>
                </select>
              </div>
            </div>

            {loadingList ? (
              <Skeleton lines={4} label="Loading assessments" />
            ) : assessments.length === 0 ? (
              <EmptyState
                icon="clipboardCheck"
                title="No assessments found"
                description="Create an assessment to enter marks and publish results for families."
              />
            ) : (
              <Table
                columns={assessmentColumns}
                rows={assessments}
                getRowKey={(row) => row.id}
                caption="Exam assessments"
              />
            )}
          </div>
        </CardBody>
      </Card>

      {loadingMarks ? (
        <Card>
          <CardBody>
            <Skeleton lines={5} label="Loading student marks roster" />
          </CardBody>
        </Card>
      ) : marksDetail ? (
        <Card>
          <CardHeader
            title={`${marksDetail.assessment.name} · ${marksDetail.assessment.subject_name}`}
            subtitle={`Max ${marksDetail.assessment.max_marks} · Pass ${marksDetail.assessment.pass_marks} · Exam Date ${formatCalendarDate(marksDetail.assessment.assessment_date)}`}
            actions={
              isPublishedOrLocked ? (
                <Button variant="outlinePrimary" onClick={() => setOverrideOpen(true)}>
                  Override Marks
                </Button>
              ) : (
                <Button
                  variant="primary"
                  isLoading={savingMarks}
                  loadingLabel="Saving..."
                  onClick={() => void handleSaveDraftMarks()}
                >
                  Save Draft Marks
                </Button>
              )
            }
          />
          <CardBody>
            <div className="vs-stack">
              {draftRows.map((row, idx) => {
                const bandMeta = formatResultBandLabel(row.resultBand)
                return (
                  <div key={row.studentId} className="vs-grid-4">
                    <div className="vs-cell-stack">
                      <span className="vs-cell-primary">
                        {row.rollNumber ? `Roll ${row.rollNumber} · ` : ''}
                        {row.fullName}
                      </span>
                      <span className="vs-cell-sub">{row.admissionNumber ?? 'Student'}</span>
                    </div>
                    <Input
                      label={`Marks (${row.fullName})`}
                      type="number"
                      step="0.5"
                      min={0}
                      max={Number(marksDetail.assessment.max_marks)}
                      disabled={row.isAbsent}
                      value={row.isAbsent ? '' : row.marksInput}
                      onChange={(e) => {
                        const val = e.target.value
                        setDraftRows((prev) =>
                          prev.map((item, i) => (i === idx ? { ...item, marksInput: val } : item)),
                        )
                      }}
                    />
                    <label className="vs-checkbox">
                      <input
                        type="checkbox"
                        checked={row.isAbsent}
                        onChange={(e) => {
                          const checked = e.target.checked
                          setDraftRows((prev) =>
                            prev.map((item, i) =>
                              i === idx
                                ? { ...item, isAbsent: checked, marksInput: checked ? '' : item.marksInput }
                                : item,
                            ),
                          )
                        }}
                      />
                      <span>Absent</span>
                    </label>
                    <div className="vs-row-actions">
                      <Badge variant={bandMeta.variant}>{bandMeta.label}</Badge>
                    </div>
                  </div>
                )
              })}
            </div>
          </CardBody>
        </Card>
      ) : null}

      <Card>
        <CardHeader
          title="Parent Report Card Guidance"
          subtitle="Add positive strength labels and a practical tip families can use at home."
        />
        <CardBody>
          {visibleEnrolments.length === 0 ? (
            <p className="vs-muted">Select a section with active students to add a home-support note.</p>
          ) : (
            <form className="vs-stack" onSubmit={handleSaveHomeTip}>
              <div className="vs-grid-2">
                <div className="vs-field">
                  <label htmlFor="rc-tip-student" className="vs-field__label">
                    Student
                  </label>
                  <select
                    id="rc-tip-student"
                    className="vs-select"
                    value={activeTipStudentId}
                    onChange={(e) => setTipStudentId(e.target.value)}
                  >
                    {visibleEnrolments.map((enr) => (
                      <option key={enr.student_id} value={enr.student_id}>
                        {enr.student_full_name}
                      </option>
                    ))}
                  </select>
                </div>
                <Input
                  label="Strength Badge (Optional)"
                  placeholder="Strong numerical accuracy"
                  value={strengthLabel}
                  onChange={(e) => setStrengthLabel(e.target.value)}
                />
              </div>
              <Input
                label="How Families Can Help at Home"
                required
                placeholder="Practise two word problems together twice a week."
                value={tipText}
                onChange={(e) => setTipText(e.target.value)}
              />
              <div className="vs-form-actions">
                <Button type="submit" variant="primary" isLoading={savingTip}>
                  Save Report Card Note
                </Button>
              </div>
            </form>
          )}
        </CardBody>
      </Card>

      <Modal
        isOpen={createOpen}
        title="New Exam Assessment"
        onClose={() => !creating && setCreateOpen(false)}
        footer={
          <>
            <Button variant="secondary" disabled={creating} onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" form="create-assessment-form" variant="primary" isLoading={creating}>
              Create Assessment
            </Button>
          </>
        }
      >
        <form id="create-assessment-form" className="vs-stack" onSubmit={handleCreateAssessment} noValidate>
          {createError ? <Alert variant="error" title="Check assessment fields" message={createError} /> : null}
          <div className="vs-grid-2">
            <div className="vs-field">
              <label htmlFor="new-ass-sec" className="vs-field__label">
                Section *
              </label>
              <select
                id="new-ass-sec"
                className="vs-select"
                value={activeNewSectionId}
                onChange={(e) => setNewSectionId(e.target.value)}
              >
                {sections.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.class_name} — {s.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="vs-field">
              <label htmlFor="new-ass-subj" className="vs-field__label">
                Subject *
              </label>
              <select
                id="new-ass-subj"
                className="vs-select"
                value={activeNewSubjectId}
                onChange={(e) => setNewSubjectId(e.target.value)}
              >
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div className="vs-grid-2">
            <Input
              label="Assessment Name"
              required
              placeholder="Unit Test 2"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
            />
            <Input
              label="Term"
              required
              placeholder="Term 1"
              value={newTerm}
              onChange={(e) => setNewTerm(e.target.value)}
            />
          </div>
          <div className="vs-grid-3">
            <div className="vs-field">
              <label htmlFor="new-ass-type" className="vs-field__label">
                Type
              </label>
              <select
                id="new-ass-type"
                className="vs-select"
                value={newType}
                onChange={(e) => setNewType(e.target.value as AssessmentType)}
              >
                <option value="UNIT_TEST">Unit Test</option>
                <option value="TERM_EXAM">Term Exam</option>
                <option value="LAB">Practical Lab</option>
              </select>
            </div>
            <Input
              label="Exam Date"
              type="date"
              required
              value={newDate}
              onChange={(e) => setNewDate(e.target.value)}
            />
            <Input
              label="Maximum Marks"
              type="number"
              min={1}
              max={500}
              required
              value={newMaxMarks}
              onChange={(e) => setNewMaxMarks(e.target.value)}
            />
          </div>
          <Input
            label="Pass Marks"
            type="number"
            min={0}
            max={500}
            required
            value={newPassMarks}
            onChange={(e) => setNewPassMarks(e.target.value)}
          />
        </form>
      </Modal>

      <Modal
        isOpen={overrideOpen}
        title="Override Published Marks"
        onClose={() => !savingMarks && setOverrideOpen(false)}
        footer={
          <>
            <Button variant="secondary" disabled={savingMarks} onClick={() => setOverrideOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" form="override-marks-form" variant="danger" isLoading={savingMarks}>
              Confirm Override
            </Button>
          </>
        }
      >
        <form id="override-marks-form" className="vs-stack" onSubmit={handleOverrideSubmit} noValidate>
          <Alert
            variant="warning"
            title="Audit entry recorded"
            message="Every correction to published or locked exam marks is recorded in the school audit trail."
          />
          {overrideError ? <Alert variant="error" title="Reason required" message={overrideError} /> : null}
          <Input
            label="Correction Reason"
            required
            placeholder="Recounted answer sheet page 3"
            value={overrideReason}
            onChange={(e) => setOverrideReason(e.target.value)}
          />
        </form>
      </Modal>

      <Modal
        isOpen={lockTermOpen}
        title={`Lock ${termFilter || 'Term 1'} Results?`}
        onClose={() => !lockingTerm && setLockTermOpen(false)}
        footer={
          <>
            <Button variant="secondary" disabled={lockingTerm} onClick={() => setLockTermOpen(false)}>
              Cancel
            </Button>
            <Button variant="danger" isLoading={lockingTerm} onClick={() => void handleLockTerm()}>
              Lock Published Results
            </Button>
          </>
        }
      >
        <p className="vs-muted">
          Locking prevents teachers from modifying any published marks in this term unless an administrator records an override with a reason.
        </p>
      </Modal>
    </div>
  )
}
