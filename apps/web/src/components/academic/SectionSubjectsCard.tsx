// Section Subject Assignments and School Subject Catalog management card for /classes.

import { useCallback, useEffect, useId, useState, type FormEvent } from 'react'
import { fetchSchoolTeachers } from '../../api/schoolDirectoryApi'
import {
  createSubject,
  fetchSectionSubjects,
  fetchSubjects,
  updateSubject,
  upsertSectionSubject,
} from '../../api/syllabusApi'
import { ApiError } from '../../api/client'
import type { SchoolSection } from '../../types/academic'
import type { SectionSubjectItem, SubjectItem } from '../../types/syllabus'
import { formatAcademicErrorMessage } from '../../utils/academicErrors'
import { formatCount } from '../../utils/labels'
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
import { PeopleSearchPicker, type PickerOption } from './PeopleSearchPicker'

interface SectionSubjectsCardProps {
  section: SchoolSection
  onBanner: (message: string) => void
}

export function SectionSubjectsCard({ section, onBanner }: SectionSubjectsCardProps) {
  const [reloadTick, setReloadTick] = useState(0)
  const [subjectsState, setSubjectsState] = useState<{
    loadedKey: string | null
    catalog: SubjectItem[]
    mappings: SectionSubjectItem[]
    error: string | null
    requestId: string | null
  }>({
    loadedKey: null,
    catalog: [],
    mappings: [],
    error: null,
    requestId: null,
  })

  const [catalogModalOpen, setCatalogModalOpen] = useState(false)
  const [assignModalOpen, setAssignModalOpen] = useState(false)
  const [editingMapping, setEditingMapping] = useState<SectionSubjectItem | null>(null)
  const [removeTarget, setRemoveTarget] = useState<SectionSubjectItem | null>(null)
  const [removing, setRemoving] = useState(false)

  const fetchKey = `${section.id}:${reloadTick}`
  const loading = subjectsState.loadedKey !== fetchKey && subjectsState.error === null

  const reload = useCallback(() => {
    setReloadTick((prev) => prev + 1)
  }, [])

  useEffect(() => {
    let active = true
    const controller = new AbortController()

    Promise.all([
      fetchSubjects({ includeInactive: false, limit: 100, offset: 0, signal: controller.signal }),
      fetchSectionSubjects({
        sectionId: section.id,
        includeInactive: false,
        limit: 50,
        offset: 0,
        signal: controller.signal,
      }),
    ])
      .then(([catalogRes, mappingsRes]) => {
        if (!active) {
          return
        }
        setSubjectsState({
          loadedKey: fetchKey,
          catalog: catalogRes.items,
          mappings: mappingsRes.items,
          error: null,
          requestId: null,
        })
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        setSubjectsState((prev) => ({
          ...prev,
          loadedKey: fetchKey,
          error: formatAcademicErrorMessage(
            err,
            'Could not load subject mappings for this section.',
          ),
          requestId: err instanceof ApiError ? err.requestId : null,
        }))
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [fetchKey, section.id])

  async function handleConfirmRemove() {
    if (!removeTarget) {
      return
    }
    setRemoving(true)
    try {
      await upsertSectionSubject(section.id, {
        subject_id: removeTarget.subject_id,
        teacher_id: removeTarget.teacher_id,
        weekly_periods: removeTarget.weekly_periods,
        is_active: false,
      })
      onBanner(
        `${removeTarget.subject_name} removed from ${section.class_name} — Section ${section.name}.`,
      )
      setRemoveTarget(null)
      reload()
    } catch (err: unknown) {
      onBanner(formatAcademicErrorMessage(err, 'Could not remove subject from this section.'))
      setRemoveTarget(null)
    } finally {
      setRemoving(false)
    }
  }

  const columns: TableColumn<SectionSubjectItem>[] = [
    {
      key: 'subject',
      header: 'Subject',
      render: (row) => (
        <div>
          <div className="vs-cell-title">{row.subject_name}</div>
          <div className="vs-cell-sub">{row.subject_code}</div>
        </div>
      ),
    },
    {
      key: 'teacher',
      header: 'Subject Teacher',
      render: (row) =>
        row.teacher_name ? (
          <span>{row.teacher_name}</span>
        ) : (
          <Badge variant="warning">Unassigned</Badge>
        ),
    },
    {
      key: 'periods',
      header: 'Weekly Lessons',
      numeric: true,
      render: (row) => <span className="tabular-nums">{formatCount(row.weekly_periods, 'lesson')}</span>,
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (row) => (
        <div className="vs-row-actions vs-row-actions--end">
          <Button
            variant="secondary"
            disabled={!section.is_active}
            onClick={() => {
              setEditingMapping(row)
              setAssignModalOpen(true)
            }}
          >
            Change Teacher
          </Button>
          <Button
            variant="outlineDanger"
            disabled={!section.is_active}
            onClick={() => setRemoveTarget(row)}
          >
            Remove
          </Button>
        </div>
      ),
    },
  ]

  return (
    <>
      <Card>
        <CardHeader
          title={`${section.class_name} — Section ${section.name}: Subjects & Teachers`}
          subtitle={`${formatCount(subjectsState.mappings.length, 'subject')} assigned · Manage subject catalog and section faculty.`}
          actions={
            <div className="vs-row-actions">
              <Button variant="secondary" onClick={() => setCatalogModalOpen(true)}>
                <span>Subject Catalog</span>
              </Button>
              <Button
                variant="primary"
                disabled={!section.is_active}
                onClick={() => {
                  setEditingMapping(null)
                  setAssignModalOpen(true)
                }}
              >
                <Icon name="plus" size={16} />
                <span>Add Section Subject</span>
              </Button>
            </div>
          }
        />
        <CardBody>
          {subjectsState.error ? (
            <Alert
              variant="error"
              title="Could not load section subjects"
              message={subjectsState.error}
              requestId={subjectsState.requestId}
              onRetry={reload}
            />
          ) : loading ? (
            <Skeleton lines={3} label="Loading section subjects" />
          ) : subjectsState.mappings.length === 0 ? (
            <EmptyState
              icon="classes"
              title="No subjects assigned yet"
              description="Add subjects from your school catalog and pair each one with a teacher for this section."
              action={
                section.is_active ? (
                  <Button
                    variant="primary"
                    onClick={() => {
                      setEditingMapping(null)
                      setAssignModalOpen(true)
                    }}
                  >
                    Add Section Subject
                  </Button>
                ) : undefined
              }
            />
          ) : (
            <Table
              caption={`Subjects taught in ${section.class_name} Section ${section.name}`}
              columns={columns}
              rows={subjectsState.mappings}
              getRowKey={(row) => row.id}
            />
          )}
        </CardBody>
      </Card>

      {catalogModalOpen ? (
        <SubjectCatalogModal
          onClose={() => setCatalogModalOpen(false)}
          onChanged={() => {
            reload()
          }}
        />
      ) : null}

      {assignModalOpen ? (
        <AssignSectionSubjectModal
          section={section}
          catalog={subjectsState.catalog}
          editing={editingMapping}
          onClose={() => {
            setAssignModalOpen(false)
            setEditingMapping(null)
          }}
          onSaved={(saved) => {
            setAssignModalOpen(false)
            setEditingMapping(null)
            onBanner(
              `${saved.subject_name} saved for ${section.class_name} — Section ${section.name}.`,
            )
            reload()
          }}
        />
      ) : null}

      {removeTarget ? (
        <Modal
          isOpen
          onClose={() => setRemoveTarget(null)}
          title={`Remove ${removeTarget.subject_name}?`}
          footer={
            <>
              <Button variant="secondary" disabled={removing} onClick={() => setRemoveTarget(null)}>
                Cancel
              </Button>
              <Button
                variant="danger"
                isLoading={removing}
                loadingLabel="Removing..."
                onClick={handleConfirmRemove}
              >
                Confirm Removal
              </Button>
            </>
          }
        >
          <p className="vs-muted">
            Remove {removeTarget.subject_name} from {section.class_name} — Section {section.name}?
            Existing syllabus records remain archived, and you can add this subject back anytime later.
          </p>
        </Modal>
      ) : null}
    </>
  )
}

interface SubjectCatalogModalProps {
  onClose: () => void
  onChanged: () => void
}

function SubjectCatalogModal({ onClose, onChanged }: SubjectCatalogModalProps) {
  const [reloadTick, setReloadTick] = useState(0)
  const [subjects, setSubjects] = useState<SubjectItem[]>([])
  const [loadedKey, setLoadedKey] = useState<string | null>(null)
  const [code, setCode] = useState('')
  const [name, setName] = useState('')
  const [saving, setSaving] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  const formId = useId()
  const fetchKey = `catalog:${reloadTick}`
  const loading = loadedKey !== fetchKey

  useEffect(() => {
    let active = true
    const controller = new AbortController()
    fetchSubjects({ includeInactive: true, limit: 100, offset: 0, signal: controller.signal })
      .then((res) => {
        if (!active) {
          return
        }
        setSubjects(res.items)
        setLoadedKey(fetchKey)
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        setErrorMessage(formatAcademicErrorMessage(err, 'Could not load subjects catalog.'))
        setLoadedKey(fetchKey)
      })
    return () => {
      active = false
      controller.abort()
    }
  }, [fetchKey])

  async function handleCreateSubject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!code.trim() || !name.trim()) {
      setErrorMessage('Enter both subject code and name.')
      return
    }
    setSaving(true)
    setErrorMessage(null)
    try {
      await createSubject({ code: code.trim().toUpperCase(), name: name.trim() })
      setCode('')
      setName('')
      setReloadTick((prev) => prev + 1)
      onChanged()
    } catch (err: unknown) {
      setErrorMessage(formatAcademicErrorMessage(err, 'Could not add subject.'))
    } finally {
      setSaving(false)
    }
  }

  async function handleToggleActive(item: SubjectItem) {
    try {
      await updateSubject(item.id, { is_active: !item.is_active })
      setReloadTick((prev) => prev + 1)
      onChanged()
    } catch (err: unknown) {
      setErrorMessage(formatAcademicErrorMessage(err, 'Could not update subject status.'))
    }
  }

  return (
    <Modal
      isOpen
      onClose={onClose}
      title="School Subject Catalog"
      footer={
        <Button variant="secondary" onClick={onClose}>
          Done
        </Button>
      }
    >
      <div className="vs-stack">
        <p className="vs-muted">
          Create subjects once for your school and assign them across any grade section.
        </p>
        {errorMessage ? <Alert variant="error" title="Subject notice" message={errorMessage} /> : null}

        <form id={formId} className="vs-form-row" onSubmit={handleCreateSubject} noValidate>
          <Input
            label="Subject Code"
            value={code}
            onChange={(e) => setCode(e.target.value.toUpperCase())}
            placeholder="e.g. SCI"
            maxLength={24}
            required
          />
          <Input
            label="Subject Name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g. Science"
            maxLength={80}
            required
          />
          <div className="vs-field">
            <Button type="submit" variant="primary" isLoading={saving} loadingLabel="Adding...">
              Add Subject
            </Button>
          </div>
        </form>

        {loading ? (
          <Skeleton lines={3} label="Loading subject catalog" />
        ) : subjects.length === 0 ? (
          <p className="vs-muted">No subjects added yet. Add your first subject above.</p>
        ) : (
          <div className="vs-stack">
            {subjects.map((subj) => (
              <div key={subj.id} className="vs-card-row">
                <div>
                  <strong>{subj.name}</strong> <span className="vs-muted">({subj.code})</span>
                </div>
                <div className="vs-row-actions">
                  <Badge variant={subj.is_active ? 'success' : 'neutral'}>
                    {subj.is_active ? 'Active' : 'Archived'}
                  </Badge>
                  <Button variant="secondary" onClick={() => handleToggleActive(subj)}>
                    {subj.is_active ? 'Archive' : 'Activate'}
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </Modal>
  )
}

interface AssignSectionSubjectModalProps {
  section: SchoolSection
  catalog: SubjectItem[]
  editing: SectionSubjectItem | null
  onClose: () => void
  onSaved: (saved: SectionSubjectItem) => void
}

function AssignSectionSubjectModal({
  section,
  catalog,
  editing,
  onClose,
  onSaved,
}: AssignSectionSubjectModalProps) {
  const [subjectId, setSubjectId] = useState(editing?.subject_id ?? catalog[0]?.id ?? '')
  const [teacherId, setTeacherId] = useState(editing?.teacher_id ?? '')
  const [weeklyPeriods, setWeeklyPeriods] = useState(String(editing?.weekly_periods ?? 5))
  const [saving, setSaving] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)

  const formId = useId()
  const subjectSelectId = useId()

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
        disabledReason: t.activated
          ? undefined
          : 'Teacher must accept invite before subject assignment.',
      }))
    },
    [],
  )

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const periodsNum = Number(weeklyPeriods)
    if (!subjectId) {
      setErrorMessage('Select a subject first, or add one in Subject Catalog.')
      return
    }
    if (!Number.isInteger(periodsNum) || periodsNum < 1 || periodsNum > 40) {
      setErrorMessage('Weekly lessons must be a whole number from 1 to 40.')
      return
    }
    setSaving(true)
    setErrorMessage(null)
    setRequestId(null)
    try {
      const saved = await upsertSectionSubject(section.id, {
        subject_id: subjectId,
        teacher_id: teacherId || null,
        weekly_periods: periodsNum,
        is_active: true,
      })
      onSaved(saved)
    } catch (err: unknown) {
      setErrorMessage(formatAcademicErrorMessage(err, 'Could not save subject assignment.'))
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
      title={
        editing
          ? `Update ${editing.subject_name} for ${section.class_name} — ${section.name}`
          : `Add Subject to ${section.class_name} — ${section.name}`
      }
      footer={
        <>
          <Button variant="secondary" disabled={saving} onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" form={formId} variant="primary" isLoading={saving} loadingLabel="Saving...">
            Save Subject Assignment
          </Button>
        </>
      }
    >
      <form id={formId} className="vs-stack" onSubmit={handleSubmit} noValidate>
        <p className="vs-muted">
          Pair a curriculum subject with an active teacher and weekly lesson count.
        </p>
        {errorMessage ? (
          <Alert
            variant="error"
            title="Could not save assignment"
            message={errorMessage}
            requestId={requestId}
          />
        ) : null}

        <div className="vs-field">
          <label htmlFor={subjectSelectId} className="vs-label">
            Subject
          </label>
          <select
            id={subjectSelectId}
            className="vs-input"
            value={subjectId}
            disabled={Boolean(editing)}
            onChange={(e) => setSubjectId(e.target.value)}
          >
            {catalog.length === 0 ? (
              <option value="">No active subjects — open Subject Catalog first</option>
            ) : (
              catalog.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} ({s.code})
                </option>
              ))
            )}
          </select>
        </div>

        <Input
          label="Weekly Lessons"
          type="number"
          min={1}
          max={40}
          value={weeklyPeriods}
          onChange={(e) => setWeeklyPeriods(e.target.value)}
          required
        />

        <PeopleSearchPicker
          label="Subject Teacher (Optional)"
          searchPlaceholder="Search active teachers by name or email..."
          emptyMessage="No active teachers match your search."
          selectedId={teacherId}
          onSelect={setTeacherId}
          loadOptions={loadTeachers}
        />

        {teacherId ? (
          <div>
            <Button variant="secondary" onClick={() => setTeacherId('')}>
              Clear Selected Teacher
            </Button>
          </div>
        ) : null}
      </form>
    </Modal>
  )
}
