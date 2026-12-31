// Quizzes draft/publish control and teacher-submitted Question Papers review workspace.

import { useEffect, useState, type FormEvent } from 'react'
import { ApiError } from '../../api/client'
import {
  createSchoolQuiz,
  fetchSchoolQuestionBank,
  fetchSchoolQuestionPapers,
  fetchSchoolQuizzes,
  generateSchoolAiQuiz,
  publishSchoolQuiz,
  reviewSchoolQuestionPaper,
} from '../../api/assessmentsApi'
import type { SchoolSection } from '../../types/academic'
import type {
  PaperApprovalStatus,
  QuestionBankItem,
  QuestionPaperItem,
  QuizStaffItem,
  QuizType,
} from '../../types/assessments'
import type { SubjectItem } from '../../types/syllabus'
import { formatAcademicErrorMessage } from '../../utils/academicErrors'
import {
  formatCalendarDate,
  formatCount,
  formatPaperApprovalStatusLabel,
  formatPublishStatusLabel,
  formatQuestionDifficultyLabel,
  formatQuestionTypeLabel,
  formatShortDate,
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

interface QuizzesPapersPanelProps {
  sections: readonly SchoolSection[]
  subjects: readonly SubjectItem[]
}

export function QuizzesPapersPanel({ sections, subjects }: QuizzesPapersPanelProps) {
  const [quizzes, setQuizzes] = useState<QuizStaffItem[]>([])
  const [papers, setPapers] = useState<QuestionPaperItem[]>([])
  const [loadedKey, setLoadedKey] = useState<string | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [banner, setBanner] = useState<string | null>(null)
  const [reloadTick, setReloadTick] = useState(0)
  const [publishingId, setPublishingId] = useState<string | null>(null)

  const [paperFilter, setPaperFilter] = useState<'' | PaperApprovalStatus>('')
  const [reviewTarget, setReviewTarget] = useState<QuestionPaperItem | null>(null)
  const [reviewDecision, setReviewDecision] = useState<'APPROVED' | 'RETURNED' | 'ARCHIVED'>('APPROVED')
  const [reviewNote, setReviewNote] = useState('')
  const [reviewing, setReviewing] = useState(false)

  const [draftOpen, setDraftOpen] = useState(false)
  const [draftSectionId, setDraftSectionId] = useState(() => sections[0]?.id ?? '')
  const [draftSubjectId, setDraftSubjectId] = useState(() => subjects[0]?.id ?? '')
  const [draftTitle, setDraftTitle] = useState('')
  const [draftType, setDraftType] = useState<QuizType>('DAILY_QUIZ')
  const [draftDate, setDraftDate] = useState(new Date().toISOString().slice(0, 10))
  const [draftCount, setDraftCount] = useState('5')
  const [draftError, setDraftError] = useState<string | null>(null)
  const [drafting, setDrafting] = useState(false)

  const [manualOpen, setManualOpen] = useState(false)
  const [manualSectionId, setManualSectionId] = useState(() => sections[0]?.id ?? '')
  const [manualSubjectId, setManualSubjectId] = useState(() => subjects[0]?.id ?? '')
  const [manualTitle, setManualTitle] = useState('')
  const [manualType, setManualType] = useState<QuizType>('DAILY_QUIZ')
  const [manualDate, setManualDate] = useState(new Date().toISOString().slice(0, 10))
  const [manualBankItems, setManualBankItems] = useState<QuestionBankItem[]>([])
  const [loadedManualKey, setLoadedManualKey] = useState<string | null>(null)
  const [selectedQuestionIds, setSelectedQuestionIds] = useState<string[]>([])
  const [manualError, setManualError] = useState<string | null>(null)
  const [manualSaving, setManualSaving] = useState(false)

  const activeDraftSectionId = draftSectionId || sections[0]?.id || ''
  const activeDraftSubjectId = draftSubjectId || subjects[0]?.id || ''
  const activeManualSectionId = manualSectionId || sections[0]?.id || ''
  const activeManualSubjectId = manualSubjectId || subjects[0]?.id || ''
  const activeManualClassId =
    sections.find((s) => s.id === activeManualSectionId)?.class_id ?? ''
  const requestKey = `${paperFilter}|${reloadTick}`
  const loading = loadedKey !== requestKey
  const manualRequestKey =
    manualOpen && activeManualSubjectId
      ? `${activeManualClassId}|${activeManualSubjectId}|${reloadTick}`
      : null
  const loadingManualBank = manualRequestKey !== null && loadedManualKey !== manualRequestKey

  useEffect(() => {
    let active = true
    const controller = new AbortController()
    Promise.all([
      fetchSchoolQuizzes({ limit: 25, offset: 0, signal: controller.signal }),
      fetchSchoolQuestionPapers({
        status: paperFilter || undefined,
        limit: 25,
        offset: 0,
        signal: controller.signal,
      }),
    ])
      .then(([quizRes, paperRes]) => {
        if (!active) {
          return
        }
        setQuizzes(quizRes.items)
        setPapers(paperRes.items)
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
          setErrorMessage('Could not load quizzes and question papers right now.')
        }
        setLoadedKey(requestKey)
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [paperFilter, requestKey])

  useEffect(() => {
    if (!manualRequestKey || !activeManualSubjectId) {
      return
    }
    let active = true
    const controller = new AbortController()
    fetchSchoolQuestionBank({
      classId: activeManualClassId || undefined,
      subjectId: activeManualSubjectId,
      humanVerified: 'verified',
      limit: 50,
      offset: 0,
      signal: controller.signal,
    })
      .then((res) => {
        if (!active) {
          return
        }
        setManualBankItems(res.items)
        setManualError(null)
        setLoadedManualKey(manualRequestKey)
      })
      .catch((err: unknown) => {
        if (!active || (err instanceof DOMException && err.name === 'AbortError')) {
          return
        }
        setManualError(
          formatAcademicErrorMessage(err, 'Could not load verified questions right now.'),
        )
        setLoadedManualKey(manualRequestKey)
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [activeManualClassId, activeManualSubjectId, manualRequestKey])

  async function handlePublishQuiz(quiz: QuizStaffItem) {
    setPublishingId(quiz.id)
    setBanner(null)
    setErrorMessage(null)
    try {
      const updated = await publishSchoolQuiz(quiz.id)
      setBanner(`"${updated.title}" published for students.`)
      setReloadTick((prev) => prev + 1)
    } catch (err) {
      setErrorMessage(formatAcademicErrorMessage(err, 'Could not publish this quiz.'))
    } finally {
      setPublishingId(null)
    }
  }

  async function handleGenerateDraft(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setDraftError(null)
    const count = Number(draftCount)
    if (!activeDraftSectionId || !activeDraftSubjectId || draftTitle.trim().length < 2) {
      setDraftError('Choose a section, subject, and quiz title.')
      return
    }
    if (!Number.isInteger(count) || count < 1 || count > 20) {
      setDraftError('Question count must be between 1 and 20.')
      return
    }
    const easy = Math.max(0, Math.floor(count / 2))
    const hard = count >= 3 ? 1 : 0
    const medium = Math.max(0, count - easy - hard)

    setDrafting(true)
    try {
      const created = await generateSchoolAiQuiz({
        section_id: activeDraftSectionId,
        subject_id: activeDraftSubjectId,
        title: draftTitle.trim(),
        quiz_type: draftType,
        quiz_date: draftDate,
        question_count: count,
        easy_count: easy,
        medium_count: medium,
        hard_count: hard,
        question_types: ['MCQ'],
      })
      setDraftOpen(false)
      setDraftTitle('')
      setBanner(
        `Draft "${created.title}" generated. Review all ${formatCount(created.unverified_count, 'question')} in Question Bank before publishing.`,
      )
      setReloadTick((prev) => prev + 1)
    } catch (err) {
      setDraftError(formatAcademicErrorMessage(err, 'Could not draft quiz questions.'))
    } finally {
      setDrafting(false)
    }
  }

  async function handleManualQuizSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setManualError(null)
    const cleanTitle = manualTitle.trim()
    if (!activeManualSectionId || !activeManualSubjectId || cleanTitle.length < 2) {
      setManualError('Choose a section, subject, and enter a quiz title.')
      return
    }
    if (selectedQuestionIds.length === 0) {
      setManualError('Select at least one verified question from the bank.')
      return
    }
    setManualSaving(true)
    try {
      const created = await createSchoolQuiz({
        section_id: activeManualSectionId,
        subject_id: activeManualSubjectId,
        title: cleanTitle,
        quiz_type: manualType,
        quiz_date: manualDate,
        question_ids: selectedQuestionIds,
      })
      setManualOpen(false)
      setManualTitle('')
      setSelectedQuestionIds([])
      setBanner(`"${created.title}" created from verified bank questions.`)
      setReloadTick((prev) => prev + 1)
    } catch (err) {
      setManualError(formatAcademicErrorMessage(err, 'Could not create quiz.'))
    } finally {
      setManualSaving(false)
    }
  }

  function toggleQuestionSelection(questionId: string) {
    setSelectedQuestionIds((prev) =>
      prev.includes(questionId)
        ? prev.filter((id) => id !== questionId)
        : [...prev, questionId],
    )
  }

  async function handleReviewSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!reviewTarget) {
      return
    }
    setReviewing(true)
    setErrorMessage(null)
    try {
      const updated = await reviewSchoolQuestionPaper(reviewTarget.id, {
        decision: reviewDecision,
        review_note: reviewNote.trim() || null,
      })
      setReviewTarget(null)
      setReviewNote('')
      setBanner(`Question paper "${updated.title}" updated.`)
      setReloadTick((prev) => prev + 1)
    } catch (err) {
      setErrorMessage(formatAcademicErrorMessage(err, 'Could not review question paper.'))
    } finally {
      setReviewing(false)
    }
  }

  const quizColumns: readonly TableColumn<QuizStaffItem>[] = [
    {
      key: 'title',
      header: 'Quiz',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">{row.title}</span>
          <span className="vs-cell-sub">
            {row.class_name} — {row.section_name} · {row.subject_name} ·{' '}
            {formatCalendarDate(row.quiz_date)}
          </span>
        </div>
      ),
    },
    {
      key: 'marks',
      header: 'Questions & Marks',
      noWrap: true,
      render: (row) => (
        <span className="tabular-nums">
          {formatCount(row.questions.length, 'question')} · {formatCount(row.total_marks, 'mark')}
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      noWrap: true,
      render: (row) => {
        const meta = formatPublishStatusLabel(row.status)
        return (
          <div className="vs-row-actions">
            <Badge variant={meta.variant}>{meta.label}</Badge>
            {row.unverified_count > 0 ? (
              <Badge variant="warning">
                {formatCount(row.unverified_count, 'item')} needs review
              </Badge>
            ) : null}
          </div>
        )
      },
    },
    {
      key: 'actions',
      header: 'Actions',
      noWrap: true,
      render: (row) =>
        row.status === 'DRAFT' ? (
          <Button
            variant="outlinePrimary"
            disabled={row.unverified_count > 0}
            isLoading={publishingId === row.id}
            loadingLabel="Publishing..."
            onClick={() => void handlePublishQuiz(row)}
          >
            Publish Quiz
          </Button>
        ) : (
          <span className="vs-muted">
            {row.published_at ? `Published ${formatShortDate(row.published_at)}` : 'Published'}
          </span>
        ),
    },
  ]

  const paperColumns: readonly TableColumn<QuestionPaperItem>[] = [
    {
      key: 'paper',
      header: 'Question Paper',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">{row.title}</span>
          <span className="vs-cell-sub">
            {row.class_name} — {row.section_name} · {row.subject_name} · Created{' '}
            {formatShortDate(row.created_at)}
          </span>
        </div>
      ),
    },
    {
      key: 'split',
      header: 'Marks Blueprint',
      noWrap: true,
      render: (row) => (
        <span className="vs-cell-sub tabular-nums">
          Total {row.total_marks} (Easy {row.easy_marks} · Medium {row.medium_marks} · Hard{' '}
          {row.hard_marks})
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Approval',
      noWrap: true,
      render: (row) => {
        const meta = formatPaperApprovalStatusLabel(row.status)
        return (
          <div className="vs-cell-stack">
            <Badge variant={meta.variant}>{meta.label}</Badge>
            {row.review_note ? <span className="vs-cell-sub">{row.review_note}</span> : null}
          </div>
        )
      },
    },
    {
      key: 'actions',
      header: 'Actions',
      noWrap: true,
      render: (row) =>
        row.status === 'SUBMITTED_FOR_APPROVAL' ? (
          <Button
            variant="outlinePrimary"
            onClick={() => {
              setReviewTarget(row)
              setReviewDecision('APPROVED')
              setReviewNote('')
            }}
          >
            Review Paper
          </Button>
        ) : (
          <span className="vs-muted">{formatCount(row.items.length, 'question')}</span>
        ),
    },
  ]

  return (
    <div className="vs-stack">
      {banner ? <Alert variant="success" title="Updated" message={banner} /> : null}
      {errorMessage ? (
        <Alert
          variant="error"
          title="Could not complete request"
          message={errorMessage}
          requestId={requestId}
          onRetry={() => setReloadTick((prev) => prev + 1)}
        />
      ) : null}

      <Card>
        <CardHeader
          title="Section Quizzes"
          subtitle="Suggested quiz drafts require review in Question Bank before students can take them."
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
              <Button
                variant="secondary"
                onClick={() => {
                  setSelectedQuestionIds([])
                  setManualError(null)
                  setManualOpen(true)
                }}
              >
                <Icon name="check" size={16} />
                <span>Build Verified Quiz</span>
              </Button>
              <Button variant="primary" onClick={() => setDraftOpen(true)}>
                <Icon name="plus" size={16} />
                <span>Draft Quiz</span>
              </Button>
            </div>
          }
        />
        <CardBody>
          {loading ? (
            <Skeleton lines={4} label="Loading quizzes" />
          ) : quizzes.length === 0 ? (
            <EmptyState
              icon="clipboardCheck"
              title="No quizzes yet"
              description="Generate a suggested quiz draft or build one from verified questions."
            />
          ) : (
            <Table
              columns={quizColumns}
              rows={quizzes}
              getRowKey={(row) => row.id}
              caption="Section quizzes"
            />
          )}
        </CardBody>
      </Card>

      <Card>
        <CardHeader
          title="Question Paper Approvals"
          subtitle="Review teacher-submitted exam blueprints and verify marks balance."
          actions={
            <select
              aria-label="Filter question papers by status"
              className="vs-select"
              value={paperFilter}
              onChange={(e) => setPaperFilter(e.target.value as '' | PaperApprovalStatus)}
            >
              <option value="">All papers</option>
              <option value="SUBMITTED_FOR_APPROVAL">Waiting for approval</option>
              <option value="APPROVED">Approved</option>
              <option value="DRAFT">Draft</option>
              <option value="ARCHIVED">Archived</option>
            </select>
          }
        />
        <CardBody>
          {loading ? (
            <Skeleton lines={4} label="Loading question papers" />
          ) : papers.length === 0 ? (
            <EmptyState
              icon="clipboardCheck"
              title="No question papers submitted"
              description="Papers prepared by teachers in the mobile builder appear here for approval."
            />
          ) : (
            <Table
              columns={paperColumns}
              rows={papers}
              getRowKey={(row) => row.id}
              caption="Submitted question papers"
            />
          )}
        </CardBody>
      </Card>

      <Modal
        isOpen={draftOpen}
        title="Draft Quiz Questions"
        onClose={() => !drafting && setDraftOpen(false)}
        footer={
          <>
            <Button variant="secondary" disabled={drafting} onClick={() => setDraftOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" form="draft-quiz-form" variant="primary" isLoading={drafting}>
              Generate Draft
            </Button>
          </>
        }
      >
        <form id="draft-quiz-form" className="vs-stack" onSubmit={handleGenerateDraft} noValidate>
          {draftError ? <Alert variant="error" title="Check quiz fields" message={draftError} /> : null}
          <div className="vs-boundary-row">
            <span className="vs-boundary-pill vs-boundary-pill--ai">
              <Icon name="warning" size={14} />
              <span>Assisted Draft · Review Required</span>
            </span>
          </div>
          <Alert
            variant="info"
            title="Teacher review required"
            message="Generated questions stay in draft until reviewed and marked verified."
          />
          <div className="vs-grid-2">
            <div className="vs-field">
              <label htmlFor="quiz-draft-sec" className="vs-field__label">
                Section *
              </label>
              <select
                id="quiz-draft-sec"
                className="vs-select"
                value={activeDraftSectionId}
                onChange={(e) => setDraftSectionId(e.target.value)}
              >
                {sections.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.class_name} — {s.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="vs-field">
              <label htmlFor="quiz-draft-subj" className="vs-field__label">
                Subject *
              </label>
              <select
                id="quiz-draft-subj"
                className="vs-select"
                value={activeDraftSubjectId}
                onChange={(e) => setDraftSubjectId(e.target.value)}
              >
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <Input
            label="Quiz Title"
            required
            placeholder="Force & Pressure Practice"
            value={draftTitle}
            onChange={(e) => setDraftTitle(e.target.value)}
          />

          <div className="vs-grid-3">
            <div className="vs-field">
              <label htmlFor="quiz-draft-type" className="vs-field__label">
                Quiz Type
              </label>
              <select
                id="quiz-draft-type"
                className="vs-select"
                value={draftType}
                onChange={(e) => setDraftType(e.target.value as QuizType)}
              >
                <option value="DAILY_QUIZ">Daily Quiz</option>
                <option value="LESSON_QUIZ">Lesson Quiz</option>
              </select>
            </div>
            <Input
              label="Quiz Date"
              type="date"
              required
              value={draftDate}
              onChange={(e) => setDraftDate(e.target.value)}
            />
            <Input
              label="Question Count"
              type="number"
              min={1}
              max={20}
              required
              value={draftCount}
              onChange={(e) => setDraftCount(e.target.value)}
            />
          </div>
        </form>
      </Modal>

      <Modal
        isOpen={manualOpen}
        className="vs-modal--wide"
        title="Build Quiz from Verified Bank"
        onClose={() => !manualSaving && setManualOpen(false)}
        footer={
          <>
            <Button
              variant="secondary"
              disabled={manualSaving}
              onClick={() => setManualOpen(false)}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              form="manual-quiz-form"
              variant="primary"
              isLoading={manualSaving}
            >
              Create Verified Quiz
            </Button>
          </>
        }
      >
        <form id="manual-quiz-form" className="vs-stack" onSubmit={handleManualQuizSubmit} noValidate>
          {manualError ? (
            <Alert variant="error" title="Check quiz selections" message={manualError} />
          ) : null}

          <div className="vs-boundary-row">
            <span className="vs-boundary-pill vs-boundary-pill--trust">
              <Icon name="shield" size={14} />
              <span>Verified Bank Questions Only</span>
            </span>
            <span className="vs-muted tabular-nums">
              {formatCount(selectedQuestionIds.length, 'question')} selected
            </span>
          </div>

          <div className="vs-grid-2">
            <div className="vs-field">
              <label htmlFor="quiz-manual-sec" className="vs-field__label">
                Section *
              </label>
              <select
                id="quiz-manual-sec"
                className="vs-select"
                value={activeManualSectionId}
                onChange={(e) => {
                  setManualSectionId(e.target.value)
                  setSelectedQuestionIds([])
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
              <label htmlFor="quiz-manual-subj" className="vs-field__label">
                Subject *
              </label>
              <select
                id="quiz-manual-subj"
                className="vs-select"
                value={activeManualSubjectId}
                onChange={(e) => {
                  setManualSubjectId(e.target.value)
                  setSelectedQuestionIds([])
                }}
              >
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <Input
            label="Quiz Title"
            required
            placeholder="Chapter 1 Verified Practice"
            value={manualTitle}
            onChange={(e) => setManualTitle(e.target.value)}
          />

          <div className="vs-grid-2">
            <div className="vs-field">
              <label htmlFor="quiz-manual-type" className="vs-field__label">
                Quiz Type
              </label>
              <select
                id="quiz-manual-type"
                className="vs-select"
                value={manualType}
                onChange={(e) => setManualType(e.target.value as QuizType)}
              >
                <option value="DAILY_QUIZ">Daily Quiz</option>
                <option value="LESSON_QUIZ">Lesson Quiz</option>
              </select>
            </div>
            <Input
              label="Quiz Date"
              type="date"
              required
              value={manualDate}
              onChange={(e) => setManualDate(e.target.value)}
            />
          </div>

          <div className="vs-stack">
            <span className="vs-field__label">Select Verified Questions</span>
            {loadingManualBank ? (
              <Skeleton lines={4} label="Loading verified questions" />
            ) : manualBankItems.length === 0 ? (
              <EmptyState
                icon="bookOpen"
                title="No verified questions yet"
                description="Mark questions as verified in Question Bank for this class and subject first."
              />
            ) : (
              <ul className="vs-picker-list" aria-label="Verified question choices">
                {manualBankItems.map((q) => {
                  const checked = selectedQuestionIds.includes(q.id)
                  const diffMeta = formatQuestionDifficultyLabel(q.difficulty)
                  return (
                    <li key={q.id}>
                      <label
                        className={`vs-picker-row${checked ? ' vs-picker-row--selected' : ''}`}
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleQuestionSelection(q.id)}
                        />
                        <div className="vs-picker-row__body">
                          <span className="vs-cell-primary">{q.prompt_text}</span>
                          <span className="vs-cell-sub tabular-nums">
                            {formatQuestionTypeLabel(q.question_type)} · {diffMeta.label} ·{' '}
                            {formatCount(q.marks, 'mark')}
                          </span>
                        </div>
                      </label>
                    </li>
                  )
                })}
              </ul>
            )}
          </div>
        </form>
      </Modal>

      <Modal
        isOpen={reviewTarget !== null}
        title={reviewTarget ? `Review ${reviewTarget.title}` : 'Review Question Paper'}
        onClose={() => !reviewing && setReviewTarget(null)}
        footer={
          <>
            <Button
              variant="secondary"
              disabled={reviewing}
              onClick={() => setReviewTarget(null)}
            >
              Cancel
            </Button>
            <Button type="submit" form="review-paper-form" variant="primary" isLoading={reviewing}>
              Save Decision
            </Button>
          </>
        }
      >
        <form id="review-paper-form" className="vs-stack" onSubmit={handleReviewSubmit} noValidate>
          <div className="vs-field">
            <label htmlFor="paper-review-decision" className="vs-field__label">
              Decision
            </label>
            <select
              id="paper-review-decision"
              className="vs-select"
              value={reviewDecision}
              onChange={(e) =>
                setReviewDecision(e.target.value as 'APPROVED' | 'RETURNED' | 'ARCHIVED')
              }
            >
              <option value="APPROVED">Approve Paper</option>
              <option value="RETURNED">Return for Edits</option>
              <option value="ARCHIVED">Archive</option>
            </select>
          </div>
          <Input
            label="Review Note (Optional)"
            placeholder="Feedback for the teacher"
            value={reviewNote}
            onChange={(e) => setReviewNote(e.target.value)}
          />
        </form>
      </Modal>
    </div>
  )
}
