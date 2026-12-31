/**
 * Owns the "Mind Maps & Model Papers" studio panel inside the School Admin and Teacher
 * Exams workspace (/exams).
 *
 * Keeps AI drafting explicitly separate from verified student release: every generated item
 * arrives marked "AI Draft · Review Required" and prediction papers carry the fixed
 * "Practice Draft — Teacher Verified" badge so staff always review content before students see it.
 */

import { useEffect, useId, useState, type FormEvent } from 'react'
import { ApiError } from '../../api/client'
import {
  fetchSchoolMindMaps,
  fetchSchoolModelPapers,
  fetchSchoolSyllabusChapters,
  generateSchoolMindMap,
  generateSchoolModelPaper,
  updateSchoolMindMap,
  updateSchoolModelPaper,
} from '../../api/phase7cApi'
import { PAN_INDIA_BOARD_GROUPS } from '../../constants/indianBoards'
import type { SchoolSection } from '../../types/academic'
import type {
  MindMapNodeItem,
  MindMapStaffItem,
  ModelPaperQuestionItem,
  ModelPaperStaffItem,
  SchoolChapterChoiceItem,
} from '../../types/phase7c'
import type { SubjectItem } from '../../types/syllabus'
import { formatAcademicErrorMessage } from '../../utils/academicErrors'
import { formatCount, formatShortDate } from '../../utils/labels'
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

interface MindMapsAndModelPapersPanelProps {
  sections: readonly SchoolSection[]
  subjects: readonly SubjectItem[]
}

/**
 * Renders interactive tables, generation modals, and node/question review drawers for
 * chapter mind maps and prediction-based model papers.
 */
export function MindMapsAndModelPapersPanel({
  sections,
  subjects,
}: MindMapsAndModelPapersPanelProps) {
  const [mindMaps, setMindMaps] = useState<MindMapStaffItem[]>([])
  const [modelPapers, setModelPapers] = useState<ModelPaperStaffItem[]>([])
  const [chapters, setChapters] = useState<SchoolChapterChoiceItem[]>([])
  const [loadedKey, setLoadedKey] = useState<string | null>(null)
  const [reloadTick, setReloadTick] = useState(0)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [banner, setBanner] = useState<string | null>(null)

  // Mind map generate state
  const [mmGenOpen, setMmGenOpen] = useState(false)
  const [mmChapterId, setMmChapterId] = useState('')
  const [mmTitle, setMmTitle] = useState('')
  const [mmFocusNotes, setMmFocusNotes] = useState('')
  const [mmGenError, setMmGenError] = useState<string | null>(null)
  const [mmGenerating, setMmGenerating] = useState(false)

  // Mind map review/edit modal state
  const [mmReviewTarget, setMmReviewTarget] = useState<MindMapStaffItem | null>(null)
  const [mmEditTitle, setMmEditTitle] = useState('')
  const [mmEditNodes, setMmEditNodes] = useState<MindMapNodeItem[]>([])
  const [mmReviewError, setMmReviewError] = useState<string | null>(null)
  const [mmSaving, setMmSaving] = useState(false)

  // Prediction model paper generate state
  const [mpGenOpen, setMpGenOpen] = useState(false)
  const [mpSectionId, setMpSectionId] = useState(() => sections[0]?.id ?? '')
  const [mpSubjectId, setMpSubjectId] = useState(() => subjects[0]?.id ?? '')
  const [mpTitle, setMpTitle] = useState('')
  const [mpBoard, setMpBoard] = useState('CBSE (Central Board of Secondary Education)')
  const [mpDuration, setMpDuration] = useState('45')
  const [mpTotalMarks, setMpTotalMarks] = useState('20')
  const [mpFocusNotes, setMpFocusNotes] = useState('')
  const [mpGenError, setMpGenError] = useState<string | null>(null)
  const [mpGenerating, setMpGenerating] = useState(false)

  // Prediction model paper review/edit modal state
  const [mpReviewTarget, setMpReviewTarget] = useState<ModelPaperStaffItem | null>(null)
  const [mpEditTitle, setMpEditTitle] = useState('')
  const [mpEditDuration, setMpEditDuration] = useState('45')
  const [mpEditQuestions, setMpEditQuestions] = useState<ModelPaperQuestionItem[]>([])
  const [mpReviewError, setMpReviewError] = useState<string | null>(null)
  const [mpSaving, setMpSaving] = useState(false)

  const mmChapterSelectId = useId()
  const mpSectionSelectId = useId()
  const mpSubjectSelectId = useId()
  const mpBoardSelectId = useId()

  // Fall back to the first available catalog item until the user picks one manually,
  // avoiding extra effects when async sections/subjects/chapters finish loading.
  const activeMmChapterId = mmChapterId || chapters[0]?.id || ''
  const activeMpSectionId = mpSectionId || sections[0]?.id || ''
  const activeMpSubjectId = mpSubjectId || subjects[0]?.id || ''
  const requestKey = `studio|${reloadTick}`
  const loading = loadedKey !== requestKey

  useEffect(() => {
    // Cancel in-flight fetches on unmount or reload so stale responses never overwrite state.
    let active = true
    const controller = new AbortController()
    Promise.all([
      fetchSchoolMindMaps({ limit: 25, offset: 0, signal: controller.signal }),
      fetchSchoolModelPapers({ limit: 25, offset: 0, signal: controller.signal }),
      fetchSchoolSyllabusChapters({ limit: 50, offset: 0, signal: controller.signal }),
    ])
      .then(([mmRes, mpRes, chapRes]) => {
        if (!active) {
          return
        }
        setMindMaps(mmRes.items)
        setModelPapers(mpRes.items)
        setChapters(chapRes.items)
        setErrorMessage(null)
        setRequestId(null)
        setLoadedKey(requestKey)
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        if (err instanceof ApiError) {
          setErrorMessage(formatAcademicErrorMessage(err))
          setRequestId(err.requestId)
        } else {
          setErrorMessage('Could not load mind maps and model papers right now.')
        }
        setLoadedKey(requestKey)
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [requestKey])

  /** Copies the selected mind map into modal draft state so cancels never mutate table rows. */
  function openMindMapReview(item: MindMapStaffItem) {
    setMmReviewTarget(item)
    setMmEditTitle(item.title)
    setMmEditNodes(item.nodes.map((node) => ({ ...node })))
    setMmReviewError(null)
  }

  /** Copies the selected model paper and question list into modal draft state for review. */
  function openModelPaperReview(item: ModelPaperStaffItem) {
    setMpReviewTarget(item)
    setMpEditTitle(item.title)
    setMpEditDuration(String(item.duration_minutes))
    setMpEditQuestions(item.questions.map((q) => ({ ...q, options: [...q.options] })))
    setMpReviewError(null)
  }

  /** Requests an unverified AI mind map draft for the chosen syllabus chapter. */
  async function handleGenerateMindMap(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setMmGenError(null)
    if (!activeMmChapterId) {
      setMmGenError('Add or select a syllabus chapter before generating a concept mind map.')
      return
    }
    setMmGenerating(true)
    try {
      const created = await generateSchoolMindMap({
        chapter_id: activeMmChapterId,
        title: mmTitle.trim() || null,
        focus_notes: mmFocusNotes.trim(),
      })
      setMmGenOpen(false)
      setMmTitle('')
      setMmFocusNotes('')
      setBanner(
        `Concept mind map "${created.title}" drafted. Review nodes and verify before releasing to students.`,
      )
      setReloadTick((prev) => prev + 1)
    } catch (err) {
      setMmGenError(formatAcademicErrorMessage(err, 'Could not draft chapter mind map.'))
    } finally {
      setMmGenerating(false)
    }
  }

  /** Saves edited node text and optionally flips human_verified to release the map to students. */
  async function handleSaveMindMap(markVerified: boolean) {
    if (!mmReviewTarget) {
      return
    }
    setMmReviewError(null)
    if (mmEditTitle.trim().length < 2) {
      setMmReviewError('Enter a mind map title of at least 2 characters.')
      return
    }
    if (mmEditNodes.some((n) => !n.label.trim() || !n.summary.trim())) {
      setMmReviewError('Each concept node needs both a label and summary.')
      return
    }
    setMmSaving(true)
    try {
      const updated = await updateSchoolMindMap(mmReviewTarget.id, {
        title: mmEditTitle.trim(),
        nodes: mmEditNodes.map((n) => ({
          ...n,
          label: n.label.trim(),
          summary: n.summary.trim(),
        })),
        mark_verified: markVerified,
      })
      setMmReviewTarget(null)
      setBanner(
        updated.human_verified
          ? `"${updated.title}" verified and visible to students in Study Mode.`
          : `Saved draft edits to "${updated.title}".`,
      )
      setReloadTick((prev) => prev + 1)
    } catch (err) {
      setMmReviewError(formatAcademicErrorMessage(err, 'Could not save mind map changes.'))
    } finally {
      setMmSaving(false)
    }
  }

  /** Requests an unverified weighted practice paper draft tailored to the chosen board. */
  async function handleGenerateModelPaper(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setMpGenError(null)
    const duration = Number(mpDuration)
    const marks = Number(mpTotalMarks)
    if (!activeMpSectionId || !activeMpSubjectId) {
      setMpGenError('Select both a section and a subject.')
      return
    }
    if (!Number.isInteger(duration) || duration < 5 || duration > 240) {
      setMpGenError('Duration must be between 5 and 240 minutes.')
      return
    }
    if (!Number.isInteger(marks) || marks < 5 || marks > 500) {
      setMpGenError('Total marks must be between 5 and 500.')
      return
    }
    setMpGenerating(true)
    try {
      const created = await generateSchoolModelPaper({
        section_id: activeMpSectionId,
        subject_id: activeMpSubjectId,
        title: mpTitle.trim() || null,
        board_name: mpBoard.trim() || null,
        duration_minutes: duration,
        total_marks: marks,
        focus_notes: mpFocusNotes.trim(),
      })
      setMpGenOpen(false)
      setMpTitle('')
      setMpFocusNotes('')
      setBanner(
        `Practice model paper "${created.title}" drafted. Review questions before verifying for students.`,
      )
      setReloadTick((prev) => prev + 1)
    } catch (err) {
      setMpGenError(formatAcademicErrorMessage(err, 'Could not generate prediction paper draft.'))
    } finally {
      setMpGenerating(false)
    }
  }

  /** Saves question edits and optionally publishes the verified paper as a student practice set. */
  async function handleSaveModelPaper(markVerified: boolean) {
    if (!mpReviewTarget) {
      return
    }
    setMpReviewError(null)
    const duration = Number(mpEditDuration)
    if (mpEditTitle.trim().length < 2) {
      setMpReviewError('Enter a practice paper title of at least 2 characters.')
      return
    }
    if (!Number.isInteger(duration) || duration < 5 || duration > 240) {
      setMpReviewError('Duration must be between 5 and 240 minutes.')
      return
    }
    setMpSaving(true)
    try {
      const updated = await updateSchoolModelPaper(mpReviewTarget.id, {
        title: mpEditTitle.trim(),
        duration_minutes: duration,
        questions: mpEditQuestions,
        mark_verified: markVerified,
      })
      setMpReviewTarget(null)
      setBanner(
        updated.human_verified
          ? `"${updated.title}" verified as Practice Draft — Teacher Verified for student practice.`
          : `Saved draft changes to "${updated.title}".`,
      )
      setReloadTick((prev) => prev + 1)
    } catch (err) {
      setMpReviewError(formatAcademicErrorMessage(err, 'Could not update practice paper.'))
    } finally {
      setMpSaving(false)
    }
  }

  const mindMapColumns: readonly TableColumn<MindMapStaffItem>[] = [
    {
      key: 'title',
      header: 'Concept Mind Map',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">{row.title}</span>
          <span className="vs-cell-sub">
            {row.class_name} — {row.section_name} · {row.subject_name} · {row.chapter_title} ·{' '}
            {formatShortDate(row.updated_at)}
          </span>
        </div>
      ),
    },
    {
      key: 'nodes',
      header: 'Nodes',
      noWrap: true,
      render: (row) => <span className="tabular-nums">{formatCount(row.nodes.length, 'node')}</span>,
    },
    {
      key: 'review',
      header: 'Review Gate',
      noWrap: true,
      render: (row) => (
        <span
          className={`vs-boundary-pill ${
            row.human_verified ? 'vs-boundary-pill--trust' : 'vs-boundary-pill--ai'
          }`}
        >
          <Icon name={row.human_verified ? 'shield' : 'warning'} size={14} />
          <span>{row.human_verified ? 'Verified for Students' : 'AI Draft · Review Required'}</span>
        </span>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      noWrap: true,
      render: (row) => (
        <Button variant="outlinePrimary" onClick={() => openMindMapReview(row)}>
          {row.human_verified ? 'Edit Map' : 'Review & Verify'}
        </Button>
      ),
    },
  ]

  const modelPaperColumns: readonly TableColumn<ModelPaperStaffItem>[] = [
    {
      key: 'title',
      header: 'Prediction Model Paper',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">{row.title}</span>
          <span className="vs-cell-sub">
            {row.class_name} — {row.section_name} · {row.subject_name} · {row.board_name}
          </span>
          <Badge variant="accent">{row.practice_label}</Badge>
        </div>
      ),
    },
    {
      key: 'meta',
      header: 'Timing & Marks',
      noWrap: true,
      render: (row) => (
        <span className="tabular-nums">
          {row.duration_minutes} mins · {formatCount(row.total_marks, 'mark')}
        </span>
      ),
    },
    {
      key: 'review',
      header: 'Review Gate',
      noWrap: true,
      render: (row) => (
        <span
          className={`vs-boundary-pill ${
            row.human_verified ? 'vs-boundary-pill--trust' : 'vs-boundary-pill--ai'
          }`}
        >
          <Icon name={row.human_verified ? 'shield' : 'warning'} size={14} />
          <span>{row.human_verified ? 'Verified Practice Paper' : 'AI Draft · Review Required'}</span>
        </span>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      noWrap: true,
      render: (row) => (
        <Button variant="outlinePrimary" onClick={() => openModelPaperReview(row)}>
          {row.human_verified ? 'Edit Paper' : 'Review & Verify'}
        </Button>
      ),
    },
  ]

  return (
    <div className="vs-stack">
      {banner ? <Alert variant="success" title="Updated" message={banner} /> : null}
      {errorMessage ? (
        <Alert
          variant="error"
          title="Could not load studio resources"
          message={errorMessage}
          requestId={requestId}
          onRetry={() => setReloadTick((prev) => prev + 1)}
        />
      ) : null}

      <Card>
        <CardHeader
          title="Chapter Mind Maps"
          subtitle="Draft hierarchical concept maps grounded in your syllabus chapters and verify before students view them."
          actions={
            <div className="vs-row-actions">
              <Button
                variant="secondary"
                isLoading={loading}
                loadingLabel="Refreshing..."
                onClick={() => setReloadTick((prev) => prev + 1)}
              >
                <Icon name="refresh" size={16} />
                <span>Refresh</span>
              </Button>
              <Button variant="primary" onClick={() => setMmGenOpen(true)}>
                <Icon name="plus" size={16} />
                <span>Generate Mind Map</span>
              </Button>
            </div>
          }
        />
        <CardBody>
          {loading ? (
            <Skeleton lines={4} label="Loading mind maps" />
          ) : mindMaps.length === 0 ? (
            <EmptyState
              icon="bookOpen"
              title="No mind maps yet"
              description="Generate a concept map from any chapter in your curriculum and verify nodes for student study."
            />
          ) : (
            <Table
              columns={mindMapColumns}
              rows={mindMaps}
              getRowKey={(row) => row.id}
              caption="Chapter mind maps"
            />
          )}
        </CardBody>
      </Card>

      <Card>
        <CardHeader
          title="Prediction-Based Model Papers"
          subtitle="Draft board-neutral practice papers with chapter weightage breakdowns. Teachers verify every paper before release."
          actions={
            <Button variant="primary" onClick={() => setMpGenOpen(true)}>
              <Icon name="plus" size={16} />
              <span>Generate Model Paper</span>
            </Button>
          }
        />
        <CardBody>
          {loading ? (
            <Skeleton lines={4} label="Loading prediction model papers" />
          ) : modelPapers.length === 0 ? (
            <EmptyState
              icon="clipboardCheck"
              title="No prediction model papers yet"
              description="Generate a weighted practice paper draft tailored to any section and subject."
            />
          ) : (
            <Table
              columns={modelPaperColumns}
              rows={modelPapers}
              getRowKey={(row) => row.id}
              caption="Prediction-based model papers"
            />
          )}
        </CardBody>
      </Card>

      <Modal
        isOpen={mmGenOpen}
        title="Generate Chapter Mind Map"
        onClose={() => !mmGenerating && setMmGenOpen(false)}
        footer={
          <>
            <Button variant="secondary" disabled={mmGenerating} onClick={() => setMmGenOpen(false)}>
              Cancel
            </Button>
            <Button
              type="submit"
              form="generate-mindmap-form"
              variant="primary"
              isLoading={mmGenerating}
            >
              Generate Mind Map Draft
            </Button>
          </>
        }
      >
        <form id="generate-mindmap-form" className="vs-stack" onSubmit={handleGenerateMindMap} noValidate>
          {mmGenError ? <Alert variant="error" title="Check details" message={mmGenError} /> : null}
          <div className="vs-boundary-row">
            <span className="vs-boundary-pill vs-boundary-pill--ai">
              <Icon name="warning" size={14} />
              <span>AI Draft · Review Required</span>
            </span>
          </div>
          <div className="vs-field">
            <label htmlFor={mmChapterSelectId} className="vs-field__label">
              Syllabus Chapter *
            </label>
            <select
              id={mmChapterSelectId}
              className="vs-select"
              value={activeMmChapterId}
              onChange={(e) => setMmChapterId(e.target.value)}
            >
              {chapters.length === 0 ? (
                <option value="">No syllabus chapters added yet</option>
              ) : (
                chapters.map((ch) => (
                  <option key={ch.id} value={ch.id}>
                    {ch.class_name} — {ch.section_name} · {ch.subject_name}: {ch.title}
                  </option>
                ))
              )}
            </select>
          </div>
          <Input
            label="Mind Map Title (Optional)"
            placeholder="e.g., Light & Reflection Quick Map"
            value={mmTitle}
            onChange={(e) => setMmTitle(e.target.value)}
          />
          <Input
            label="Focus Guidance (Optional)"
            placeholder="Key concepts or revision emphasis"
            value={mmFocusNotes}
            onChange={(e) => setMmFocusNotes(e.target.value)}
          />
        </form>
      </Modal>

      <Modal
        isOpen={mmReviewTarget !== null}
        className="vs-modal--wide"
        title={mmReviewTarget ? `Review Mind Map: ${mmReviewTarget.title}` : 'Review Mind Map'}
        onClose={() => !mmSaving && setMmReviewTarget(null)}
        footer={
          <>
            <Button variant="secondary" disabled={mmSaving} onClick={() => setMmReviewTarget(null)}>
              Cancel
            </Button>
            <Button
              variant="secondary"
              disabled={mmSaving}
              onClick={() => void handleSaveMindMap(false)}
            >
              Save Draft
            </Button>
            <Button
              variant="primary"
              isLoading={mmSaving}
              onClick={() => void handleSaveMindMap(true)}
            >
              Verify for Students
            </Button>
          </>
        }
      >
        <div className="vs-stack">
          {mmReviewError ? (
            <Alert variant="error" title="Check concept nodes" message={mmReviewError} />
          ) : null}
          <div className="vs-boundary-row">
            <span
              className={`vs-boundary-pill ${
                mmReviewTarget?.human_verified ? 'vs-boundary-pill--trust' : 'vs-boundary-pill--ai'
              }`}
            >
              <Icon name={mmReviewTarget?.human_verified ? 'shield' : 'warning'} size={14} />
              <span>
                {mmReviewTarget?.human_verified
                  ? 'Verified for Students'
                  : 'AI Draft · Review Required'}
              </span>
            </span>
          </div>
          <Input
            label="Mind Map Title"
            value={mmEditTitle}
            onChange={(e) => setMmEditTitle(e.target.value)}
          />
          <div className="vs-stack">
            <span className="vs-field__label">Concept Nodes ({mmEditNodes.length})</span>
            {mmEditNodes.map((node, index) => (
              <div key={node.id} className="vs-credential-box">
                <div className="vs-grid-2">
                  <Input
                    label={`Node ${index + 1} Label`}
                    value={node.label}
                    onChange={(e) =>
                      setMmEditNodes((prev) =>
                        prev.map((item, idx) =>
                          idx === index ? { ...item, label: e.target.value } : item,
                        ),
                      )
                    }
                  />
                  <Input
                    label={`Node ${index + 1} Summary`}
                    value={node.summary}
                    onChange={(e) =>
                      setMmEditNodes((prev) =>
                        prev.map((item, idx) =>
                          idx === index ? { ...item, summary: e.target.value } : item,
                        ),
                      )
                    }
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      </Modal>

      <Modal
        isOpen={mpGenOpen}
        title="Generate Prediction Model Paper"
        onClose={() => !mpGenerating && setMpGenOpen(false)}
        footer={
          <>
            <Button variant="secondary" disabled={mpGenerating} onClick={() => setMpGenOpen(false)}>
              Cancel
            </Button>
            <Button
              type="submit"
              form="generate-model-paper-form"
              variant="primary"
              isLoading={mpGenerating}
            >
              Generate Practice Draft
            </Button>
          </>
        }
      >
        <form
          id="generate-model-paper-form"
          className="vs-stack"
          onSubmit={handleGenerateModelPaper}
          noValidate
        >
          {mpGenError ? <Alert variant="error" title="Check fields" message={mpGenError} /> : null}
          <div className="vs-boundary-row">
            <span className="vs-boundary-pill vs-boundary-pill--ai">
              <Icon name="warning" size={14} />
              <span>AI Draft · Review Required</span>
            </span>
            <Badge variant="accent">Practice Draft — Teacher Verified</Badge>
          </div>
          <div className="vs-grid-2">
            <div className="vs-field">
              <label htmlFor={mpSectionSelectId} className="vs-field__label">
                Section *
              </label>
              <select
                id={mpSectionSelectId}
                className="vs-select"
                value={activeMpSectionId}
                onChange={(e) => setMpSectionId(e.target.value)}
              >
                {sections.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.class_name} — {s.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="vs-field">
              <label htmlFor={mpSubjectSelectId} className="vs-field__label">
                Subject *
              </label>
              <select
                id={mpSubjectSelectId}
                className="vs-select"
                value={activeMpSubjectId}
                onChange={(e) => setMpSubjectId(e.target.value)}
              >
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="vs-field">
            <label htmlFor={mpBoardSelectId} className="vs-field__label">
              Board Blueprint
            </label>
            <select
              id={mpBoardSelectId}
              className="vs-select"
              value={mpBoard}
              onChange={(e) => setMpBoard(e.target.value)}
            >
              {PAN_INDIA_BOARD_GROUPS.map((group) => (
                <optgroup key={group.label} label={group.label}>
                  {group.options.map((b) => (
                    <option key={b} value={b}>
                      {b}
                    </option>
                  ))}
                </optgroup>
              ))}
            </select>
          </div>

          <Input
            label="Practice Paper Title (Optional)"
            placeholder="e.g., Pre-Midterm Predicted Practice Set"
            value={mpTitle}
            onChange={(e) => setMpTitle(e.target.value)}
          />

          <div className="vs-grid-2">
            <Input
              label="Duration (Minutes)"
              type="number"
              min={5}
              max={240}
              required
              value={mpDuration}
              onChange={(e) => setMpDuration(e.target.value)}
            />
            <Input
              label="Total Marks"
              type="number"
              min={5}
              max={500}
              required
              value={mpTotalMarks}
              onChange={(e) => setMpTotalMarks(e.target.value)}
            />
          </div>

          <Input
            label="Focus Chapters or Notes (Optional)"
            placeholder="High-weightage revision notes"
            value={mpFocusNotes}
            onChange={(e) => setMpFocusNotes(e.target.value)}
          />
        </form>
      </Modal>

      <Modal
        isOpen={mpReviewTarget !== null}
        className="vs-modal--wide"
        title={mpReviewTarget ? `Review Paper: ${mpReviewTarget.title}` : 'Review Practice Paper'}
        onClose={() => !mpSaving && setMpReviewTarget(null)}
        footer={
          <>
            <Button variant="secondary" disabled={mpSaving} onClick={() => setMpReviewTarget(null)}>
              Cancel
            </Button>
            <Button
              variant="secondary"
              disabled={mpSaving}
              onClick={() => void handleSaveModelPaper(false)}
            >
              Save Draft
            </Button>
            <Button
              variant="primary"
              isLoading={mpSaving}
              onClick={() => void handleSaveModelPaper(true)}
            >
              Verify &amp; Publish Practice Paper
            </Button>
          </>
        }
      >
        <div className="vs-stack">
          {mpReviewError ? (
            <Alert variant="error" title="Check practice paper" message={mpReviewError} />
          ) : null}
          <div className="vs-boundary-row">
            <span
              className={`vs-boundary-pill ${
                mpReviewTarget?.human_verified ? 'vs-boundary-pill--trust' : 'vs-boundary-pill--ai'
              }`}
            >
              <Icon name={mpReviewTarget?.human_verified ? 'shield' : 'warning'} size={14} />
              <span>
                {mpReviewTarget?.human_verified
                  ? 'Verified Practice Paper'
                  : 'AI Draft · Review Required'}
              </span>
            </span>
            <Badge variant="accent">
              {mpReviewTarget?.practice_label ?? 'Practice Draft — Teacher Verified'}
            </Badge>
          </div>
          <div className="vs-grid-2">
            <Input
              label="Practice Paper Title"
              value={mpEditTitle}
              onChange={(e) => setMpEditTitle(e.target.value)}
            />
            <Input
              label="Duration (Minutes)"
              type="number"
              min={5}
              max={240}
              value={mpEditDuration}
              onChange={(e) => setMpEditDuration(e.target.value)}
            />
          </div>

          {mpReviewTarget && mpReviewTarget.weightage.length > 0 ? (
            <div className="vs-stack">
              <span className="vs-field__label">Predicted Chapter Weightage</span>
              <ul className="vs-kv-list">
                {mpReviewTarget.weightage.map((entry) => (
                  <li key={entry.chapter_title} className="vs-kv-row">
                    <span>
                      <strong>{entry.chapter_title}</strong>
                      <span className="vs-cell-sub"> — {entry.trend_note}</span>
                    </span>
                    <span className="tabular-nums">
                      {entry.weightage_percent}% ({formatCount(entry.predicted_marks, 'mark')})
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}

          <div className="vs-stack">
            <span className="vs-field__label">
              Practice Questions ({mpEditQuestions.length})
            </span>
            {mpEditQuestions.map((q, index) => (
              <div key={q.question_no} className="vs-credential-box">
                <Input
                  label={`Question ${q.question_no} (${formatCount(q.marks, 'mark')})`}
                  value={q.prompt}
                  onChange={(e) =>
                    setMpEditQuestions((prev) =>
                      prev.map((item, idx) =>
                        idx === index ? { ...item, prompt: e.target.value } : item,
                      ),
                    )
                  }
                />
                <Input
                  label={`Q${q.question_no} Answer Explanation`}
                  value={q.explanation}
                  onChange={(e) =>
                    setMpEditQuestions((prev) =>
                      prev.map((item, idx) =>
                        idx === index ? { ...item, explanation: e.target.value } : item,
                      ),
                    )
                  }
                />
              </div>
            ))}
          </div>
        </div>
      </Modal>
    </div>
  )
}
