// Modals for teacher section assignment, unassignment confirmation, and student enrolment/transfer/withdrawal.

import { useCallback, useId, useState, type FormEvent } from 'react'
import {
  assignTeacherToSection,
  enrolStudentInSection,
  transferStudentEnrolment,
  unassignTeacherFromSection,
  withdrawStudentEnrolment,
} from '../../api/academicApi'
import { ApiError } from '../../api/client'
import { fetchSchoolStudents, fetchSchoolTeachers } from '../../api/schoolDirectoryApi'
import type {
  SchoolSection,
  SectionEnrolment,
  TeacherAssignment,
  TeacherAssignmentRole,
} from '../../types/academic'
import { formatAcademicErrorMessage } from '../../utils/academicErrors'
import { formatCalendarDate, formatCount, shiftCalendarDate } from '../../utils/labels'
import { Alert, Button, Input, Modal } from '../ui'
import { PeopleSearchPicker, type PickerOption } from './PeopleSearchPicker'

interface AssignTeacherModalProps {
  section: SchoolSection | null
  assignedTeacherIds: ReadonlySet<string>
  onClose: () => void
  onAssigned: (assignment: TeacherAssignment) => void
}

export function AssignTeacherModal({
  section,
  assignedTeacherIds,
  onClose,
  onAssigned,
}: AssignTeacherModalProps) {
  const [selectedTeacherId, setSelectedTeacherId] = useState('')
  const [assignmentRole, setAssignmentRole] = useState<TeacherAssignmentRole>('CLASS_TEACHER')
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [pickerError, setPickerError] = useState<string | null>(null)

  const formId = useId()
  const roleFieldId = useId()
  const pickerErrorId = useId()

  const loadTeacherOptions = useCallback(
    async (query: string, signal: AbortSignal): Promise<PickerOption[]> => {
      const res = await fetchSchoolTeachers({
        q: query,
        isActive: true,
        limit: 20,
        offset: 0,
        signal,
      })
      return res.items.map((teacher) => {
        const alreadyAssigned = assignedTeacherIds.has(teacher.id)
        const needsActivation = !teacher.activated
        const contactParts = [teacher.email, teacher.phone].filter(Boolean)
        const sectionsText = formatCount(teacher.active_section_count, 'section')
        const secondaryLabel =
          contactParts.length > 0
            ? `${contactParts.join(' · ')} · ${sectionsText}`
            : `Assigned to ${sectionsText}`

        return {
          id: teacher.id,
          primaryLabel: teacher.full_name,
          secondaryLabel,
          badgeLabel: alreadyAssigned
            ? 'Already assigned'
            : needsActivation
              ? 'Needs activation'
              : undefined,
          badgeVariant: alreadyAssigned ? 'accent' : needsActivation ? 'warning' : undefined,
          disabled: alreadyAssigned || needsActivation,
          disabledReason: needsActivation
            ? 'Teacher must accept their invitation before assignment.'
            : undefined,
        }
      })
    },
    [assignedTeacherIds],
  )

  if (!section) {
    return null
  }

  async function submitAssignment() {
    if (!section || submitting) {
      return
    }
    setErrorMessage(null)
    setRequestId(null)
    setPickerError(null)

    if (!selectedTeacherId) {
      setPickerError('Select a teacher from the searchable list.')
      return
    }

    setSubmitting(true)
    try {
      const created = await assignTeacherToSection(section.id, {
        teacher_id: selectedTeacherId,
        assignment_role: assignmentRole,
      })
      onAssigned(created)
    } catch (err) {
      setErrorMessage(formatAcademicErrorMessage(err))
      if (err instanceof ApiError) {
        setRequestId(err.requestId)
      }
    } finally {
      setSubmitting(false)
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void submitAssignment()
  }

  return (
    <Modal
      isOpen
      title={`Assign Teacher to ${section.class_name} — ${section.name}`}
      onClose={() => {
        if (!submitting) {
          onClose()
        }
      }}
      footer={
        <>
          <Button variant="secondary" disabled={submitting} onClick={onClose}>
            Cancel
          </Button>
          <Button
            type="submit"
            form={formId}
            variant="primary"
            isLoading={submitting}
            loadingLabel="Assigning..."
          >
            Assign Teacher
          </Button>
        </>
      }
    >
      <div className="vs-stack">
        {errorMessage ? (
          <Alert
            variant="error"
            title="Could not assign teacher"
            message={errorMessage}
            requestId={requestId}
          />
        ) : null}

        <PeopleSearchPicker
          label="Teacher"
          searchPlaceholder="Search active teachers by name or email..."
          emptyMessage="No matching teachers found. Check the teacher directory or invitation status."
          selectedId={selectedTeacherId}
          onSelect={(id) => {
            setSelectedTeacherId(id)
            setPickerError(null)
          }}
          loadOptions={loadTeacherOptions}
          errorId={pickerErrorId}
          requiredError={pickerError}
        />

        <form id={formId} className="vs-stack" onSubmit={handleSubmit} noValidate>
          <div className="vs-field">
            <label htmlFor={roleFieldId} className="vs-field__label">
              <span>Assignment Role</span>
            </label>
            <select
              id={roleFieldId}
              className="vs-select"
              value={assignmentRole}
              onChange={(e) => setAssignmentRole(e.target.value as TeacherAssignmentRole)}
            >
              <option value="CLASS_TEACHER">Class Teacher</option>
              <option value="CO_TEACHER">Co-Teacher</option>
            </select>
          </div>
        </form>
      </div>
    </Modal>
  )
}

interface ConfirmUnassignTeacherModalProps {
  section: SchoolSection | null
  assignment: TeacherAssignment | null
  onClose: () => void
  onUnassigned: (updated: TeacherAssignment) => void
}

export function ConfirmUnassignTeacherModal({
  section,
  assignment,
  onClose,
  onUnassigned,
}: ConfirmUnassignTeacherModalProps) {
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)

  if (!section || !assignment) {
    return null
  }

  async function handleConfirm() {
    if (!section || !assignment || submitting) {
      return
    }
    setSubmitting(true)
    setErrorMessage(null)
    setRequestId(null)
    try {
      const updated = await unassignTeacherFromSection(section.id, assignment.teacher_id)
      onUnassigned(updated)
    } catch (err) {
      setErrorMessage(formatAcademicErrorMessage(err))
      if (err instanceof ApiError) {
        setRequestId(err.requestId)
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal
      isOpen
      title={`Unassign ${assignment.teacher_full_name}?`}
      onClose={() => {
        if (!submitting) {
          onClose()
        }
      }}
      footer={
        <>
          <Button variant="secondary" disabled={submitting} onClick={onClose}>
            Cancel
          </Button>
          <Button
            type="button"
            variant="danger"
            isLoading={submitting}
            loadingLabel="Unassigning..."
            onClick={() => void handleConfirm()}
          >
            Confirm Unassignment
          </Button>
        </>
      }
    >
      <div className="vs-stack">
        <Alert
          variant="warning"
          title="Attendance access removal"
          message={`Unassigning ${assignment.teacher_full_name} removes their teacher access to ${section.class_name} — ${section.name}. Historical attendance entries remain unchanged.`}
        />

        {errorMessage ? (
          <Alert
            variant="error"
            title="Could not unassign teacher"
            message={errorMessage}
            requestId={requestId}
          />
        ) : null}
      </div>
    </Modal>
  )
}

interface EnrolStudentModalProps {
  section: SchoolSection | null
  onClose: () => void
  onEnrolled: (enrolment: SectionEnrolment) => void
}

export function EnrolStudentModal({
  section,
  onClose,
  onEnrolled,
}: EnrolStudentModalProps) {
  const [selectedStudentId, setSelectedStudentId] = useState('')
  const [startDate, setStartDate] = useState('')
  const [rollNumber, setRollNumber] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [pickerError, setPickerError] = useState<string | null>(null)
  const [rollError, setRollError] = useState<string | null>(null)

  const formId = useId()
  const pickerErrorId = useId()

  const loadStudentOptions = useCallback(
    async (query: string, signal: AbortSignal): Promise<PickerOption[]> => {
      if (!section) {
        return []
      }
      const res = await fetchSchoolStudents({
        q: query,
        isActive: true,
        limit: 20,
        offset: 0,
        signal,
      })
      return res.items.map((student) => {
        const gradePart =
          student.grade_level !== null ? `Grade ${student.grade_level}` : 'Grade not set'
        const current = student.current_enrolment
        const sameYearPlacement =
          current && current.academic_year_id === section.academic_year_id ? current : null
        const secondaryParts = [`Adm ${student.admission_number}`, gradePart]
        if (sameYearPlacement) {
          secondaryParts.push(
            `Currently in ${sameYearPlacement.class_name} — ${sameYearPlacement.section_name}`,
          )
        }

        return {
          id: student.id,
          primaryLabel: student.full_name,
          secondaryLabel: secondaryParts.join(' · '),
          badgeLabel: sameYearPlacement ? 'Enrolled' : undefined,
          badgeVariant: sameYearPlacement ? 'warning' : undefined,
        }
      })
    },
    [section],
  )

  if (!section) {
    return null
  }

  async function submitEnrolment() {
    if (!section || submitting) {
      return
    }
    setErrorMessage(null)
    setRequestId(null)
    setPickerError(null)
    setRollError(null)

    if (!selectedStudentId) {
      setPickerError('Select a student from the searchable list.')
      return
    }

    let parsedRoll: number | null = null
    if (rollNumber.trim()) {
      const num = Number(rollNumber.trim())
      if (!Number.isInteger(num) || num <= 0) {
        setRollError('Roll number must be a positive whole number.')
        return
      }
      parsedRoll = num
    }

    setSubmitting(true)
    try {
      const created = await enrolStudentInSection(section.id, {
        student_id: selectedStudentId,
        start_date: startDate || null,
        roll_number: parsedRoll,
      })
      onEnrolled(created)
    } catch (err) {
      setErrorMessage(formatAcademicErrorMessage(err))
      if (err instanceof ApiError) {
        setRequestId(err.requestId)
      }
    } finally {
      setSubmitting(false)
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void submitEnrolment()
  }

  return (
    <Modal
      isOpen
      title={`Enrol Student in ${section.class_name} — ${section.name}`}
      onClose={() => {
        if (!submitting) {
          onClose()
        }
      }}
      footer={
        <>
          <Button variant="secondary" disabled={submitting} onClick={onClose}>
            Cancel
          </Button>
          <Button
            type="submit"
            form={formId}
            variant="primary"
            isLoading={submitting}
            loadingLabel="Enrolling..."
          >
            Enrol Student
          </Button>
        </>
      }
    >
      <div className="vs-stack">
        {errorMessage ? (
          <Alert
            variant="error"
            title="Could not enrol student"
            message={errorMessage}
            requestId={requestId}
          />
        ) : null}

        <PeopleSearchPicker
          label="Student"
          searchPlaceholder="Search active students by name or admission number..."
          emptyMessage="No matching active students found."
          selectedId={selectedStudentId}
          onSelect={(id) => {
            setSelectedStudentId(id)
            setPickerError(null)
          }}
          loadOptions={loadStudentOptions}
          errorId={pickerErrorId}
          requiredError={pickerError}
        />

        <form id={formId} className="vs-stack" onSubmit={handleSubmit} noValidate>
          <div className="vs-grid-2">
            <Input
              label="Start Date"
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              hint="Leave blank to start today in school timezone."
            />
            <Input
              label="Roll Number"
              type="number"
              min={1}
              placeholder="Optional"
              value={rollNumber}
              onChange={(e) => setRollNumber(e.target.value)}
              error={rollError ?? undefined}
            />
          </div>
        </form>
      </div>
    </Modal>
  )
}

interface TransferStudentModalProps {
  currentSection: SchoolSection | null
  enrolment: SectionEnrolment | null
  sameYearSections: readonly SchoolSection[]
  onClose: () => void
  onTransferred: (updated: SectionEnrolment) => void
}

export function TransferStudentModal({
  currentSection,
  enrolment,
  sameYearSections,
  onClose,
  onTransferred,
}: TransferStudentModalProps) {
  const destinationOptions = sameYearSections.filter(
    (item) => currentSection && item.id !== currentSection.id && item.is_active,
  )
  const [targetSectionId, setTargetSectionId] = useState(destinationOptions[0]?.id ?? '')
  const [effectiveDate, setEffectiveDate] = useState('')
  const [rollNumber, setRollNumber] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [sectionError, setSectionError] = useState<string | null>(null)
  const [rollError, setRollError] = useState<string | null>(null)

  const formId = useId()
  const targetFieldId = useId()

  if (!currentSection || !enrolment) {
    return null
  }

  async function submitTransfer() {
    if (!enrolment || submitting) {
      return
    }
    setErrorMessage(null)
    setRequestId(null)
    setSectionError(null)
    setRollError(null)

    if (!targetSectionId) {
      setSectionError('Choose a destination section.')
      return
    }

    let parsedRoll: number | null = null
    if (rollNumber.trim()) {
      const num = Number(rollNumber.trim())
      if (!Number.isInteger(num) || num <= 0) {
        setRollError('Roll number must be a positive whole number.')
        return
      }
      parsedRoll = num
    }

    setSubmitting(true)
    try {
      const res = await transferStudentEnrolment(enrolment.id, {
        target_section_id: targetSectionId,
        effective_date: effectiveDate || null,
        roll_number: parsedRoll,
      })
      onTransferred(res.new_enrolment)
    } catch (err) {
      setErrorMessage(formatAcademicErrorMessage(err))
      if (err instanceof ApiError) {
        setRequestId(err.requestId)
      }
    } finally {
      setSubmitting(false)
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void submitTransfer()
  }

  return (
    <Modal
      isOpen
      title={`Transfer ${enrolment.student_full_name}`}
      onClose={() => {
        if (!submitting) {
          onClose()
        }
      }}
      footer={
        <>
          <Button variant="secondary" disabled={submitting} onClick={onClose}>
            Cancel
          </Button>
          <Button
            type="submit"
            form={formId}
            variant="primary"
            disabled={destinationOptions.length === 0}
            isLoading={submitting}
            loadingLabel="Transferring..."
          >
            Confirm Transfer
          </Button>
        </>
      }
    >
      <form id={formId} className="vs-stack" onSubmit={handleSubmit} noValidate>
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">
            {enrolment.student_full_name} (Adm {enrolment.admission_number})
          </span>
          <span className="vs-cell-sub">
            Current section: {currentSection.class_name} — {currentSection.name} · Enrolled since{' '}
            {formatCalendarDate(enrolment.start_date)}
          </span>
        </div>

        <Alert
          variant="warning"
          title="Transfer date rule"
          message="Your student’s last day in the current section is the day before the effective date. Their placement in the destination section begins on the effective date itself."
        />

        {errorMessage ? (
          <Alert
            variant="error"
            title="Could not transfer student"
            message={errorMessage}
            requestId={requestId}
          />
        ) : null}

        {destinationOptions.length === 0 ? (
          <Alert
            variant="info"
            title="No destination sections available"
            message="Create another active section in this academic year before transferring."
          />
        ) : (
          <div className="vs-field">
            <label htmlFor={targetFieldId} className="vs-field__label">
              <span>Destination Section</span>
              <span className="vs-field__required" aria-hidden="true">
                {' '}
                *
              </span>
            </label>
            <select
              id={targetFieldId}
              className="vs-select"
              value={targetSectionId}
              onChange={(e) => setTargetSectionId(e.target.value)}
            >
              {destinationOptions.map((sec) => (
                <option key={sec.id} value={sec.id}>
                  {sec.class_name} — {sec.name}
                  {sec.room_label ? ` (${sec.room_label})` : ''}
                </option>
              ))}
            </select>
            {sectionError ? (
              <p className="vs-field__error" role="alert">
                {sectionError}
              </p>
            ) : null}
          </div>
        )}

        <div className="vs-grid-2">
          <Input
            label="Effective Date"
            type="date"
            value={effectiveDate}
            onChange={(e) => setEffectiveDate(e.target.value)}
            datePreview={
              effectiveDate
                ? `Chosen date: ${formatCalendarDate(effectiveDate)} — last day in current section: ${formatCalendarDate(shiftCalendarDate(effectiveDate, -1))}; starts new section: ${formatCalendarDate(effectiveDate)}.`
                : null
            }
            hint="Leave blank to use today in your school timezone."
          />
          <Input
            label="New Roll Number"
            type="number"
            min={1}
            placeholder="Optional"
            value={rollNumber}
            onChange={(e) => setRollNumber(e.target.value)}
            error={rollError ?? undefined}
          />
        </div>
      </form>
    </Modal>
  )
}

interface WithdrawStudentModalProps {
  currentSection: SchoolSection | null
  enrolment: SectionEnrolment | null
  onClose: () => void
  onWithdrawn: (updated: SectionEnrolment) => void
}

export function WithdrawStudentModal({
  currentSection,
  enrolment,
  onClose,
  onWithdrawn,
}: WithdrawStudentModalProps) {
  const [effectiveDate, setEffectiveDate] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const formId = useId()

  if (!currentSection || !enrolment) {
    return null
  }

  async function submitWithdrawal() {
    if (!enrolment || submitting) {
      return
    }
    setSubmitting(true)
    setErrorMessage(null)
    setRequestId(null)
    try {
      const updated = await withdrawStudentEnrolment(enrolment.id, {
        effective_date: effectiveDate || null,
      })
      onWithdrawn(updated)
    } catch (err) {
      setErrorMessage(formatAcademicErrorMessage(err))
      if (err instanceof ApiError) {
        setRequestId(err.requestId)
      }
    } finally {
      setSubmitting(false)
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void submitWithdrawal()
  }

  return (
    <Modal
      isOpen
      title={`Withdraw ${enrolment.student_full_name}?`}
      onClose={() => {
        if (!submitting) {
          onClose()
        }
      }}
      footer={
        <>
          <Button variant="secondary" disabled={submitting} onClick={onClose}>
            Cancel
          </Button>
          <Button
            type="submit"
            form={formId}
            variant="danger"
            isLoading={submitting}
            loadingLabel="Withdrawing..."
          >
            Confirm Withdrawal
          </Button>
        </>
      }
    >
      <form id={formId} className="vs-stack" onSubmit={handleSubmit} noValidate>
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">
            {enrolment.student_full_name} (Adm {enrolment.admission_number})
          </span>
          <span className="vs-cell-sub">
            Section: {currentSection.class_name} — {currentSection.name} · Enrolled since{' '}
            {formatCalendarDate(enrolment.start_date)}
          </span>
        </div>

        <Alert
          variant="warning"
          title="Withdrawal date rule"
          message="Your student’s last day in this section is the day before the effective date. They are withdrawn starting on the effective date itself, while past attendance records stay intact."
        />

        {errorMessage ? (
          <Alert
            variant="error"
            title="Could not withdraw student"
            message={errorMessage}
            requestId={requestId}
          />
        ) : null}

        <Input
          label="Effective Date"
          type="date"
          value={effectiveDate}
          onChange={(e) => setEffectiveDate(e.target.value)}
          datePreview={
            effectiveDate
              ? `Chosen date: ${formatCalendarDate(effectiveDate)} — last day in section: ${formatCalendarDate(shiftCalendarDate(effectiveDate, -1))}; withdrawn from ${formatCalendarDate(effectiveDate)}.`
              : null
          }
          hint="Leave blank to use today in your school timezone."
        />
      </form>
    </Modal>
  )
}
