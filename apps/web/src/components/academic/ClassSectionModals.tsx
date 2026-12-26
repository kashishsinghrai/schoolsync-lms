// Modal dialogs for creating and editing school classes and sections.

import { useId, useState, type FormEvent } from 'react'
import {
  createSchoolClass,
  createSection,
  updateSchoolClass,
  updateSection,
} from '../../api/academicApi'
import { ApiError } from '../../api/client'
import type { AcademicYear, SchoolClass, SchoolSection } from '../../types/academic'
import { formatAcademicErrorMessage } from '../../utils/academicErrors'
import { Alert, Button, Input, Modal } from '../ui'

interface ClassModalProps {
  isOpen: boolean
  editingClass: SchoolClass | null
  onClose: () => void
  onSaved: (schoolClass: SchoolClass, isEdit: boolean) => void
}

export function ClassFormModal({
  isOpen,
  editingClass,
  onClose,
  onSaved,
}: ClassModalProps) {
  const [name, setName] = useState(editingClass?.name ?? '')
  const [gradeLevel, setGradeLevel] = useState(
    editingClass ? String(editingClass.grade_level) : '8',
  )
  const [isActive, setIsActive] = useState(editingClass?.is_active ?? true)
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [nameError, setNameError] = useState<string | null>(null)
  const [gradeError, setGradeError] = useState<string | null>(null)

  const formId = useId()
  const gradeId = useId()
  const activeId = useId()

  if (!isOpen) {
    return null
  }

  async function submitClass() {
    if (submitting) {
      return
    }
    setErrorMessage(null)
    setRequestId(null)
    setNameError(null)
    setGradeError(null)

    const trimmedName = name.trim()
    if (!trimmedName) {
      setNameError('Enter a class name such as Class 8.')
      return
    }
    const parsedGrade = Number.parseInt(gradeLevel, 10)
    if (!Number.isInteger(parsedGrade) || parsedGrade < 1 || parsedGrade > 12) {
      setGradeError('Choose a grade level between 1 and 12.')
      return
    }

    setSubmitting(true)
    try {
      if (editingClass) {
        const updated = await updateSchoolClass(editingClass.id, {
          name: trimmedName,
          grade_level: parsedGrade,
          is_active: isActive,
        })
        onSaved(updated, true)
      } else {
        const created = await createSchoolClass({
          name: trimmedName,
          grade_level: parsedGrade,
        })
        onSaved(created, false)
      }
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
    void submitClass()
  }

  return (
    <Modal
      isOpen
      title={editingClass ? `Edit ${editingClass.name}` : 'Add Class'}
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
            loadingLabel="Saving..."
          >
            {editingClass ? 'Save Class' : 'Create Class'}
          </Button>
        </>
      }
    >
      <form id={formId} className="vs-stack" onSubmit={handleSubmit} noValidate>
        {errorMessage ? (
          <Alert
            variant="error"
            title="Could not save class"
            message={errorMessage}
            requestId={requestId}
          />
        ) : null}

        <Input
          label="Class Name"
          required
          placeholder="Class 8"
          value={name}
          onChange={(e) => setName(e.target.value)}
          error={nameError ?? undefined}
        />

        <div className="vs-field">
          <label htmlFor={gradeId} className="vs-field__label">
            <span>Grade Level</span>
            <span className="vs-field__required" aria-hidden="true">
              {' '}
              *
            </span>
          </label>
          <select
            id={gradeId}
            className="vs-select"
            value={gradeLevel}
            onChange={(e) => setGradeLevel(e.target.value)}
          >
            {Array.from({ length: 12 }, (_, idx) => idx + 1).map((grade) => (
              <option key={grade} value={String(grade)}>
                Grade {grade}
              </option>
            ))}
          </select>
          {gradeError ? (
            <p className="vs-field__error" role="alert">
              {gradeError}
            </p>
          ) : null}
        </div>

        {editingClass ? (
          <label htmlFor={activeId} className="vs-checkbox-row">
            <input
              id={activeId}
              type="checkbox"
              checked={isActive}
              onChange={(e) => setIsActive(e.target.checked)}
            />
            <span>Class is active for new sections</span>
          </label>
        ) : null}
      </form>
    </Modal>
  )
}

interface SectionModalProps {
  isOpen: boolean
  editingSection: SchoolSection | null
  academicYears: readonly AcademicYear[]
  classes: readonly SchoolClass[]
  defaultYearId: string
  defaultClassId: string
  onClose: () => void
  onSaved: (section: SchoolSection, isEdit: boolean) => void
}

export function SectionFormModal({
  isOpen,
  editingSection,
  academicYears,
  classes,
  defaultYearId,
  defaultClassId,
  onClose,
  onSaved,
}: SectionModalProps) {
  const [yearId, setYearId] = useState(
    editingSection?.academic_year_id ?? defaultYearId ?? academicYears[0]?.id ?? '',
  )
  const [classId, setClassId] = useState(
    editingSection?.class_id ?? defaultClassId ?? classes[0]?.id ?? '',
  )
  const [name, setName] = useState(editingSection?.name ?? '')
  const [roomLabel, setRoomLabel] = useState(editingSection?.room_label ?? '')
  const [capacity, setCapacity] = useState(
    editingSection?.capacity !== null && editingSection?.capacity !== undefined
      ? String(editingSection.capacity)
      : '',
  )
  const [isActive, setIsActive] = useState(editingSection?.is_active ?? true)
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [nameError, setNameError] = useState<string | null>(null)
  const [capacityError, setCapacityError] = useState<string | null>(null)

  const formId = useId()
  const yearFieldId = useId()
  const classFieldId = useId()
  const activeFieldId = useId()

  if (!isOpen) {
    return null
  }

  const activeClasses = classes.filter((item) => item.is_active)

  async function submitSection() {
    if (submitting) {
      return
    }
    setErrorMessage(null)
    setRequestId(null)
    setNameError(null)
    setCapacityError(null)

    const trimmedName = name.trim()
    if (!trimmedName) {
      setNameError('Enter a section name such as A or Lotus.')
      return
    }

    let parsedCapacity: number | null = null
    if (capacity.trim()) {
      const num = Number(capacity.trim())
      if (!Number.isInteger(num) || num <= 0 || num > 32767) {
        setCapacityError('Capacity must be a positive whole number.')
        return
      }
      parsedCapacity = num
    }

    if (!editingSection && (!yearId || !classId)) {
      setErrorMessage('Choose both an academic year and an active class.')
      return
    }

    setSubmitting(true)
    try {
      if (editingSection) {
        const updated = await updateSection(editingSection.id, {
          name: trimmedName,
          room_label: roomLabel.trim() || null,
          capacity: parsedCapacity,
          is_active: isActive,
        })
        onSaved(updated, true)
      } else {
        const created = await createSection({
          academic_year_id: yearId,
          class_id: classId,
          name: trimmedName,
          room_label: roomLabel.trim() || null,
          capacity: parsedCapacity,
        })
        onSaved(created, false)
      }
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
    void submitSection()
  }

  return (
    <Modal
      isOpen
      title={
        editingSection
          ? `Edit ${editingSection.class_name} — ${editingSection.name}`
          : 'Add Class Section'
      }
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
            loadingLabel="Saving..."
          >
            {editingSection ? 'Save Section' : 'Create Section'}
          </Button>
        </>
      }
    >
      <form id={formId} className="vs-stack" onSubmit={handleSubmit} noValidate>
        {errorMessage ? (
          <Alert
            variant="error"
            title="Could not save section"
            message={errorMessage}
            requestId={requestId}
          />
        ) : null}

        {!editingSection ? (
          <div className="vs-grid-2">
            <div className="vs-field">
              <label htmlFor={yearFieldId} className="vs-field__label">
                <span>Academic Year</span>
                <span className="vs-field__required" aria-hidden="true">
                  {' '}
                  *
                </span>
              </label>
              <select
                id={yearFieldId}
                className="vs-select"
                value={yearId}
                onChange={(e) => setYearId(e.target.value)}
              >
                {academicYears.map((yr) => (
                  <option key={yr.id} value={yr.id}>
                    {yr.name}
                    {yr.is_current ? ' (Current)' : ''}
                  </option>
                ))}
              </select>
            </div>

            <div className="vs-field">
              <label htmlFor={classFieldId} className="vs-field__label">
                <span>Class</span>
                <span className="vs-field__required" aria-hidden="true">
                  {' '}
                  *
                </span>
              </label>
              <select
                id={classFieldId}
                className="vs-select"
                value={classId}
                onChange={(e) => setClassId(e.target.value)}
              >
                {activeClasses.map((cls) => (
                  <option key={cls.id} value={cls.id}>
                    {cls.name} (Grade {cls.grade_level})
                  </option>
                ))}
              </select>
            </div>
          </div>
        ) : null}

        <Input
          label="Section Name"
          required
          placeholder="A"
          value={name}
          onChange={(e) => setName(e.target.value)}
          error={nameError ?? undefined}
        />

        <div className="vs-grid-2">
          <Input
            label="Room Label"
            placeholder="Room 204 (Optional)"
            value={roomLabel}
            onChange={(e) => setRoomLabel(e.target.value)}
          />
          <Input
            label="Seat Capacity"
            type="number"
            min={1}
            placeholder="40 (Optional)"
            value={capacity}
            onChange={(e) => setCapacity(e.target.value)}
            error={capacityError ?? undefined}
          />
        </div>

        {editingSection ? (
          <label htmlFor={activeFieldId} className="vs-checkbox-row">
            <input
              id={activeFieldId}
              type="checkbox"
              checked={isActive}
              onChange={(e) => setIsActive(e.target.checked)}
            />
            <span>Section is active</span>
          </label>
        ) : null}
      </form>
    </Modal>
  )
}
