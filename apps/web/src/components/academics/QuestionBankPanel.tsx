// Question bank curation panel with class/subject filters, authoring modal, and AI draft verification.

import { useEffect, useId, useState, type FormEvent } from 'react'
import { ApiError } from '../../api/client'
import {
  createSchoolQuestionBankItem,
  fetchSchoolQuestionBank,
  updateSchoolQuestionBankItem,
} from '../../api/assessmentsApi'
import type { SchoolClass } from '../../types/academic'
import type {
  QuestionBankItem,
  QuestionDifficulty,
  QuestionType,
} from '../../types/assessments'
import type { SubjectItem } from '../../types/syllabus'
import { formatAcademicErrorMessage } from '../../utils/academicErrors'
import {
  formatCount,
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

interface QuestionBankPanelProps {
  classes: readonly SchoolClass[]
  subjects: readonly SubjectItem[]
}

const PAGE_LIMIT = 15

export function QuestionBankPanel({ classes, subjects }: QuestionBankPanelProps) {
  const [classId, setClassId] = useState('')
  const [subjectId, setSubjectId] = useState('')
  const [difficulty, setDifficulty] = useState<'' | QuestionDifficulty>('')
  const [verificationFilter, setVerificationFilter] = useState<'all' | 'verified' | 'unverified'>('all')
  const [offset, setOffset] = useState(0)
  const [reloadTick, setReloadTick] = useState(0)

  const [items, setItems] = useState<QuestionBankItem[]>([])
  const [total, setTotal] = useState(0)
  const [loadedKey, setLoadedKey] = useState<string | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [banner, setBanner] = useState<string | null>(null)
  const [verifyingId, setVerifyingId] = useState<string | null>(null)

  const [createOpen, setCreateOpen] = useState(false)
  const [formClassId, setFormClassId] = useState(() => classes[0]?.id ?? '')
  const [formSubjectId, setFormSubjectId] = useState(() => subjects[0]?.id ?? '')
  const [formType, setFormType] = useState<QuestionType>('MCQ')
  const [formDifficulty, setFormDifficulty] = useState<QuestionDifficulty>('MEDIUM')
  const [formMarks, setFormMarks] = useState('1')
  const [formPrompt, setFormPrompt] = useState('')
  const [optA, setOptA] = useState('')
  const [optB, setOptB] = useState('')
  const [optC, setOptC] = useState('')
  const [optD, setOptD] = useState('')
  const [formCorrectKey, setFormCorrectKey] = useState('A')
  const [formExplanation, setFormExplanation] = useState('')
  const [formError, setFormError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  const classFilterId = useId()
  const subjFilterId = useId()
  const diffFilterId = useId()
  const verifyFilterId = useId()

  const activeFormClassId = formClassId || classes[0]?.id || ''
  const activeFormSubjectId = formSubjectId || subjects[0]?.id || ''
  const requestKey = `${classId}|${subjectId}|${difficulty}|${verificationFilter}|${offset}|${reloadTick}`
  const loading = loadedKey !== requestKey

  useEffect(() => {
    let active = true
    const controller = new AbortController()
    fetchSchoolQuestionBank({
      classId: classId || undefined,
      subjectId: subjectId || undefined,
      difficulty: difficulty || undefined,
      humanVerified: verificationFilter,
      limit: PAGE_LIMIT,
      offset,
      signal: controller.signal,
    })
      .then((res) => {
        if (!active) {
          return
        }
        setItems(res.items)
        setTotal(res.total)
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
          setErrorMessage('Could not load question bank items right now.')
        }
        setLoadedKey(requestKey)
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [classId, subjectId, difficulty, verificationFilter, offset, requestKey])

  async function handleVerify(item: QuestionBankItem) {
    setVerifyingId(item.id)
    setBanner(null)
    try {
      await updateSchoolQuestionBankItem(item.id, { mark_verified: true })
      setBanner('Question marked verified and ready for quizzes or papers.')
      setReloadTick((prev) => prev + 1)
    } catch (err) {
      setErrorMessage(formatAcademicErrorMessage(err, 'Could not verify this question.'))
    } finally {
      setVerifyingId(null)
    }
  }

  async function handleCreateSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)
    const parsedMarks = Number(formMarks)
    if (!activeFormClassId || !activeFormSubjectId) {
      setFormError('Select both a class and a subject.')
      return
    }
    if (!Number.isInteger(parsedMarks) || parsedMarks < 1 || parsedMarks > 50) {
      setFormError('Enter whole marks between 1 and 50.')
      return
    }
    const cleanPrompt = formPrompt.trim()
    if (cleanPrompt.length < 3) {
      setFormError('Enter question text of at least 3 characters.')
      return
    }

    const options =
      formType === 'MCQ'
        ? [
            { key: 'A', text: optA.trim() },
            { key: 'B', text: optB.trim() },
            ...(optC.trim() ? [{ key: 'C', text: optC.trim() }] : []),
            ...(optD.trim() ? [{ key: 'D', text: optD.trim() }] : []),
          ].filter((o) => o.text.length > 0)
        : []

    if (formType === 'MCQ' && options.length < 2) {
      setFormError('Multiple-choice questions need at least Option A and Option B.')
      return
    }
    const normalizedKey = formCorrectKey.trim().toUpperCase()
    if (formType === 'MCQ' && normalizedKey) {
      const enteredKeys = new Set(options.map((o) => o.key))
      if (!enteredKeys.has(normalizedKey)) {
        setFormError('Correct option key must match one of the filled options (A, B, C, or D).')
        return
      }
    }

    setSaving(true)
    try {
      await createSchoolQuestionBankItem({
        class_id: activeFormClassId,
        subject_id: activeFormSubjectId,
        question_type: formType,
        difficulty: formDifficulty,
        marks: parsedMarks,
        prompt_text: cleanPrompt,
        options,
        correct_key:
          (formType === 'MCQ' ? normalizedKey : formCorrectKey.trim()) || null,
        explanation_text: formExplanation.trim() || null,
      })
      setCreateOpen(false)
      setFormPrompt('')
      setOptA('')
      setOptB('')
      setOptC('')
      setOptD('')
      setFormCorrectKey('A')
      setFormExplanation('')
      setBanner('Question added to the school bank.')
      setOffset(0)
      setReloadTick((prev) => prev + 1)
    } catch (err) {
      setFormError(formatAcademicErrorMessage(err, 'Could not save question.'))
    } finally {
      setSaving(false)
    }
  }

  const columns: readonly TableColumn<QuestionBankItem>[] = [
    {
      key: 'question',
      header: 'Question',
      render: (row) => (
        <div className="vs-cell-stack">
          <span className="vs-cell-primary">{row.prompt_text}</span>
          <span className="vs-cell-sub">
            {row.class_name} · {row.subject_name}
            {row.chapter_title ? ` · ${row.chapter_title}` : ''} ·{' '}
            {formatQuestionTypeLabel(row.question_type)} · {formatShortDate(row.created_at)}
          </span>
        </div>
      ),
    },
    {
      key: 'difficulty',
      header: 'Difficulty & Marks',
      noWrap: true,
      render: (row) => {
        const meta = formatQuestionDifficultyLabel(row.difficulty)
        return (
          <div className="vs-row-actions">
            <Badge variant={meta.variant}>{meta.label}</Badge>
            <span className="vs-cell-sub tabular-nums">{formatCount(row.marks, 'mark')}</span>
          </div>
        )
      },
    },
    {
      key: 'review',
      header: 'Review State',
      noWrap: true,
      render: (row) => (
        <div className="vs-row-actions">
          <Badge variant={row.human_verified ? 'success' : 'warning'}>
            {row.human_verified ? 'Verified' : 'Needs review'}
          </Badge>
          {row.ai_generated ? <Badge variant="accent">Suggested draft</Badge> : null}
        </div>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      noWrap: true,
      render: (row) =>
        !row.human_verified ? (
          <Button
            variant="outlinePrimary"
            isLoading={verifyingId === row.id}
            loadingLabel="Saving..."
            onClick={() => void handleVerify(row)}
          >
            Mark Verified
          </Button>
        ) : (
          <span className="vs-muted">Ready</span>
        ),
    },
  ]

  const hasPrevious = offset > 0
  const hasNext = offset + PAGE_LIMIT < total

  return (
    <div className="vs-stack">
      {banner ? <Alert variant="success" title="Updated" message={banner} /> : null}
      {errorMessage ? (
        <Alert
          variant="error"
          title="Could not load question bank"
          message={errorMessage}
          requestId={requestId}
          onRetry={() => setReloadTick((prev) => prev + 1)}
        />
      ) : null}

      <Card>
        <CardHeader
          title="School Question Bank"
          subtitle="Manage reusable questions and review suggested drafts before publishing quizzes or exam papers."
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
              <Button variant="primary" onClick={() => setCreateOpen(true)}>
                <Icon name="plus" size={16} />
                <span>Add Question</span>
              </Button>
            </div>
          }
        />
        <CardBody>
          <div className="vs-stack">
            <div className="vs-grid-4">
              <div className="vs-field">
                <label htmlFor={classFilterId} className="vs-field__label">
                  Class
                </label>
                <select
                  id={classFilterId}
                  className="vs-select"
                  value={classId}
                  onChange={(e) => {
                    setClassId(e.target.value)
                    setOffset(0)
                  }}
                >
                  <option value="">All classes</option>
                  {classes.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="vs-field">
                <label htmlFor={subjFilterId} className="vs-field__label">
                  Subject
                </label>
                <select
                  id={subjFilterId}
                  className="vs-select"
                  value={subjectId}
                  onChange={(e) => {
                    setSubjectId(e.target.value)
                    setOffset(0)
                  }}
                >
                  <option value="">All subjects</option>
                  {subjects.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="vs-field">
                <label htmlFor={diffFilterId} className="vs-field__label">
                  Difficulty
                </label>
                <select
                  id={diffFilterId}
                  className="vs-select"
                  value={difficulty}
                  onChange={(e) => {
                    setDifficulty(e.target.value as '' | QuestionDifficulty)
                    setOffset(0)
                  }}
                >
                  <option value="">All difficulties</option>
                  <option value="EASY">Easy</option>
                  <option value="MEDIUM">Medium</option>
                  <option value="HARD">Hard</option>
                </select>
              </div>
              <div className="vs-field">
                <label htmlFor={verifyFilterId} className="vs-field__label">
                  Review Status
                </label>
                <select
                  id={verifyFilterId}
                  className="vs-select"
                  value={verificationFilter}
                  onChange={(e) => {
                    setVerificationFilter(e.target.value as 'all' | 'verified' | 'unverified')
                    setOffset(0)
                  }}
                >
                  <option value="all">All items</option>
                  <option value="unverified">Needs review</option>
                  <option value="verified">Verified only</option>
                </select>
              </div>
            </div>

            {loading ? (
              <Skeleton lines={5} label="Loading question bank" />
            ) : items.length === 0 ? (
              <EmptyState
                icon="bookOpen"
                title="No questions found"
                description="Add a question directly or generate a quiz draft to begin reviewing items."
              />
            ) : (
              <Table
                columns={columns}
                rows={items}
                getRowKey={(row) => row.id}
                caption="School question bank items"
              />
            )}

            {total > 0 ? (
              <div className="vs-pagination">
                <span className="vs-muted tabular-nums">
                  {formatCount(total, 'question')} total
                </span>
                <div className="vs-row-actions">
                  <Button
                    variant="secondary"
                    disabled={!hasPrevious || loading}
                    onClick={() => setOffset(Math.max(0, offset - PAGE_LIMIT))}
                  >
                    Previous
                  </Button>
                  <Button
                    variant="secondary"
                    disabled={!hasNext || loading}
                    onClick={() => setOffset(offset + PAGE_LIMIT)}
                  >
                    Next
                  </Button>
                </div>
              </div>
            ) : null}
          </div>
        </CardBody>
      </Card>

      <Modal
        isOpen={createOpen}
        title="Add Question to Bank"
        onClose={() => !saving && setCreateOpen(false)}
        footer={
          <>
            <Button variant="secondary" disabled={saving} onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" form="add-bank-question-form" variant="primary" isLoading={saving}>
              Save Question
            </Button>
          </>
        }
      >
        <form id="add-bank-question-form" className="vs-stack" onSubmit={handleCreateSubmit} noValidate>
          {formError ? <Alert variant="error" title="Check question details" message={formError} /> : null}
          <div className="vs-grid-2">
            <div className="vs-field">
              <label htmlFor="qb-form-class" className="vs-field__label">
                Class *
              </label>
              <select
                id="qb-form-class"
                className="vs-select"
                value={activeFormClassId}
                onChange={(e) => setFormClassId(e.target.value)}
              >
                {classes.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="vs-field">
              <label htmlFor="qb-form-subject" className="vs-field__label">
                Subject *
              </label>
              <select
                id="qb-form-subject"
                className="vs-select"
                value={activeFormSubjectId}
                onChange={(e) => setFormSubjectId(e.target.value)}
              >
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="vs-grid-3">
            <div className="vs-field">
              <label htmlFor="qb-form-type" className="vs-field__label">
                Question Type
              </label>
              <select
                id="qb-form-type"
                className="vs-select"
                value={formType}
                onChange={(e) => setFormType(e.target.value as QuestionType)}
              >
                <option value="MCQ">Multiple choice</option>
                <option value="FILL_BLANK">Fill in the blank</option>
                <option value="SHORT_ANSWER">Short answer</option>
                <option value="LONG_ANSWER">Long answer</option>
              </select>
            </div>
            <div className="vs-field">
              <label htmlFor="qb-form-difficulty" className="vs-field__label">
                Difficulty
              </label>
              <select
                id="qb-form-difficulty"
                className="vs-select"
                value={formDifficulty}
                onChange={(e) => setFormDifficulty(e.target.value as QuestionDifficulty)}
              >
                <option value="EASY">Easy</option>
                <option value="MEDIUM">Medium</option>
                <option value="HARD">Hard</option>
              </select>
            </div>
            <Input
              label="Marks"
              type="number"
              min={1}
              max={50}
              required
              value={formMarks}
              onChange={(e) => setFormMarks(e.target.value)}
            />
          </div>

          <Input
            label="Question Prompt"
            required
            placeholder="Write the question clearly for students"
            value={formPrompt}
            onChange={(e) => setFormPrompt(e.target.value)}
          />

          {formType === 'MCQ' ? (
            <div className="vs-stack">
              <div className="vs-grid-2">
                <Input
                  label="Option A"
                  required
                  value={optA}
                  onChange={(e) => setOptA(e.target.value)}
                />
                <Input
                  label="Option B"
                  required
                  value={optB}
                  onChange={(e) => setOptB(e.target.value)}
                />
              </div>
              <div className="vs-grid-2">
                <Input
                  label="Option C (Optional)"
                  value={optC}
                  onChange={(e) => setOptC(e.target.value)}
                />
                <Input
                  label="Option D (Optional)"
                  value={optD}
                  onChange={(e) => setOptD(e.target.value)}
                />
              </div>
              <Input
                label="Correct Option Key"
                required
                placeholder="A, B, C, or D"
                hint="Enter the letter of the verified answer among your options above."
                value={formCorrectKey}
                onChange={(e) => setFormCorrectKey(e.target.value)}
              />
            </div>
          ) : (
            <Input
              label="Expected Answer"
              placeholder="Answer key used after quiz submission"
              value={formCorrectKey}
              onChange={(e) => setFormCorrectKey(e.target.value)}
            />
          )}

          <Input
            label="Explanation (Optional)"
            placeholder="Shown to students only after they submit"
            value={formExplanation}
            onChange={(e) => setFormExplanation(e.target.value)}
          />
        </form>
      </Modal>
    </div>
  )
}
