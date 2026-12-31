// Tests for School Admin Exams, Question Bank, Quizzes, Papers, Marks, and Study Hints UI.

import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from '../App'
import { AuthProvider } from '../auth/AuthContext'
import { resetAuthBootstrapForTests } from '../auth/useAuth'
import type {
  AssessmentSummary,
  QuestionBankItem,
  QuestionPaperItem,
  QuizStaffItem,
  StudentMarkRosterItem,
} from '../types/assessments'
import type { AuthUser } from '../types/auth'
import type { MindMapStaffItem, ModelPaperStaffItem } from '../types/phase7c'

const SCHOOL_ID = '22222222-2222-2222-2222-222222222222'
const YEAR_ID = '33333333-3333-3333-3333-333333333333'
const CLASS_ID = '44444444-4444-4444-4444-444444444444'
const SECTION_ID = '55555555-5555-5555-5555-555555555555'
const SUBJECT_ID = '66666666-6666-6666-6666-666666666666'
const STUDENT_ID = '77777777-7777-7777-7777-777777777777'

const SCHOOL_ADMIN: AuthUser = {
  id: '11111111-1111-1111-1111-111111111111',
  school_id: SCHOOL_ID,
  role: 'SCHOOL_ADMIN',
  full_name: 'Meera Kulkarni',
  email: 'meera@svm.edu',
  phone: null,
  username: null,
  must_change_password: false,
  email_verified_at: '2026-12-20T09:00:00Z',
  activated_at: '2026-12-20T09:00:00Z',
  last_login_at: '2026-12-30T06:00:00Z',
}

const SCHOOL = {
  id: SCHOOL_ID,
  name: 'Saraswati Vidya Mandir',
  code: 'SVM-PUNE',
  status: 'APPROVED' as const,
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function renderRoute(initialEntry: string) {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>,
  )
}

function assertPlainLanguageOnly() {
  const textContent = document.body.textContent ?? ''
  for (const forbidden of [
    'PR 6',
    '/api/v1/',
    'SCHOOL_ADMIN',
    'ai_draft',
    'human_verified',
    'NOT_ENTERED',
  ]) {
    expect(textContent).not.toContain(forbidden)
  }
}

describe('School Admin Exams, Question Bank, and Marks UI', () => {
  beforeEach(() => {
    resetAuthBootstrapForTests()
    document.cookie = 'schoolsync_csrf=csrf-pr6c-test; path=/'
  })

  afterEach(() => {
    vi.restoreAllMocks()
    resetAuthBootstrapForTests()
  })

  it('toggles Study Mode hints, verifies AI draft questions, drafts quizzes, approves papers, and manages marks cleanly', async () => {
    const user = userEvent.setup({ delay: null })

    let studyHintsEnabled = false
    let bankItems: QuestionBankItem[] = [
      {
        id: 'qb-ai-1',
        class_id: CLASS_ID,
        class_name: 'Class 8',
        subject_id: SUBJECT_ID,
        subject_name: 'Mathematics',
        chapter_id: null,
        chapter_title: 'Linear Equations',
        question_type: 'MCQ',
        difficulty: 'MEDIUM',
        marks: 1,
        prompt_text: 'Solve x + 5 = 12',
        options: [
          { key: 'A', text: '7' },
          { key: 'B', text: '5' },
        ],
        correct_key: 'A',
        explanation_text: 'Subtract 5 from both sides.',
        ai_generated: true,
        human_verified: false,
        created_at: '2026-12-30T07:00:00Z',
      },
    ]

    let quizzes: QuizStaffItem[] = [
      {
        id: 'quiz-draft-1',
        section_id: SECTION_ID,
        class_name: 'Class 8',
        section_name: 'A',
        subject_id: SUBJECT_ID,
        subject_name: 'Mathematics',
        topic_id: null,
        title: 'Algebra Readiness Check',
        quiz_type: 'DAILY_QUIZ',
        quiz_date: '2026-12-30',
        status: 'DRAFT',
        published_at: null,
        total_marks: 1,
        unverified_count: 0,
        questions: [
          {
            question_id: 'qb-ai-1',
            sequence_no: 1,
            marks: 1,
            question_type: 'MCQ',
            difficulty: 'MEDIUM',
            prompt_text: 'Solve x + 5 = 12',
            options: [
              { key: 'A', text: '7' },
              { key: 'B', text: '5' },
            ],
            correct_key: 'A',
            explanation_text: 'Subtract 5 from both sides.',
            ai_generated: false,
            human_verified: true,
          },
        ],
      },
    ]

    let papers: QuestionPaperItem[] = [
      {
        id: 'paper-1',
        section_id: SECTION_ID,
        class_name: 'Class 8',
        section_name: 'A',
        subject_id: SUBJECT_ID,
        subject_name: 'Mathematics',
        title: 'Midterm Algebra Blueprint',
        total_marks: 20,
        easy_marks: 8,
        medium_marks: 8,
        hard_marks: 4,
        status: 'SUBMITTED_FOR_APPROVAL',
        ai_assisted: true,
        unverified_count: 0,
        review_note: null,
        reviewed_at: null,
        created_at: '2026-12-30T07:30:00Z',
        items: [
          {
            question_id: 'qb-ai-1',
            sequence_no: 1,
            marks: 1,
            section_label: 'Section A',
            question_type: 'MCQ',
            difficulty: 'MEDIUM',
            prompt_text: 'Solve x + 5 = 12',
            ai_generated: true,
            human_verified: true,
          },
        ],
      },
    ]

    let assessment: AssessmentSummary = {
      id: 'ass-1',
      section_id: SECTION_ID,
      class_name: 'Class 8',
      section_name: 'A',
      subject_id: SUBJECT_ID,
      subject_name: 'Mathematics',
      term_label: 'Term 1',
      name: 'Unit Test 1',
      assessment_type: 'UNIT_TEST',
      assessment_date: '2026-12-30',
      max_marks: 25,
      pass_marks: 10,
      status: 'DRAFT',
      version: 1,
      entered_count: 0,
      enrolled_count: 1,
      published_at: null,
    }

    let studentMarkRow: StudentMarkRosterItem = {
      student_id: STUDENT_ID,
      full_name: 'Aarav Kulkarni',
      admission_number: 'ADM-801',
      roll_number: 1,
      marks_obtained: null,
      is_absent: false,
      result_band: 'NOT_ENTERED',
      remarks: null,
      version: 1,
    }

    let savedOverrideReason = ''
    let savedNoteTip = ''

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString()
      const method = (init?.method ?? 'GET').toUpperCase()
      const rawBody = typeof init?.body === 'string' ? JSON.parse(init.body) : null

      if (url.endsWith('/api/v1/auth/refresh')) {
        return jsonResponse({
          access_token: 'mock-access-token',
          token_type: 'bearer',
          expires_in: 900,
          user: SCHOOL_ADMIN,
          school: SCHOOL,
        })
      }

      if (url.endsWith('/api/v1/auth/me')) {
        return jsonResponse({ user: SCHOOL_ADMIN, school: SCHOOL, student_profile: null })
      }

      if (url.includes('/api/v1/school/classes')) {
        return jsonResponse({
          items: [{ id: CLASS_ID, name: 'Class 8', grade_level: 8 }],
          total: 1,
          limit: 100,
          offset: 0,
        })
      }

      if (url.includes('/enrolments')) {
        return jsonResponse({
          items: [
            {
              id: 'enr-1',
              school_id: SCHOOL_ID,
              academic_year_id: YEAR_ID,
              section_id: SECTION_ID,
              student_id: STUDENT_ID,
              student_full_name: 'Aarav Kulkarni',
              admission_number: 'ADM-801',
              student_card_code: 'SS-801',
              roll_number: 1,
              start_date: '2026-04-01',
              end_date: null,
              status: 'ACTIVE',
            },
          ],
          total: 1,
          limit: 100,
          offset: 0,
        })
      }

      if (url.includes('/api/v1/school/sections')) {
        return jsonResponse({
          items: [
            {
              id: SECTION_ID,
              academic_year_id: YEAR_ID,
              academic_year_name: '2026-2027',
              class_id: CLASS_ID,
              class_name: 'Class 8',
              grade_level: 8,
              name: 'A',
              capacity: 40,
              is_active: true,
            },
          ],
          total: 1,
          limit: 100,
          offset: 0,
        })
      }

      if (url.includes('/api/v1/school/subjects')) {
        return jsonResponse({
          items: [
            {
              id: SUBJECT_ID,
              school_id: SCHOOL_ID,
              code: 'MATH',
              name: 'Mathematics',
              is_active: true,
              created_at: '2026-04-01T00:00:00Z',
              updated_at: '2026-04-01T00:00:00Z',
            },
          ],
          total: 1,
          limit: 100,
          offset: 0,
        })
      }

      if (url.endsWith('/api/v1/school/settings/study-hints')) {
        if (method === 'PUT') {
          studyHintsEnabled = Boolean(rawBody?.ai_study_hints_enabled)
        }
        return jsonResponse({ ai_study_hints_enabled: studyHintsEnabled })
      }

      if (url.includes('/api/v1/school/question-bank/qb-ai-1') && method === 'PATCH') {
        bankItems = bankItems.map((item) =>
          item.id === 'qb-ai-1' ? { ...item, human_verified: Boolean(rawBody?.mark_verified) } : item,
        )
        return jsonResponse(bankItems[0])
      }

      if (url.includes('/api/v1/school/question-bank') && method === 'POST') {
        const created: QuestionBankItem = {
          id: 'qb-manual-2',
          class_id: CLASS_ID,
          class_name: 'Class 8',
          subject_id: SUBJECT_ID,
          subject_name: 'Mathematics',
          chapter_id: null,
          chapter_title: null,
          question_type: rawBody.question_type,
          difficulty: rawBody.difficulty,
          marks: rawBody.marks,
          prompt_text: rawBody.prompt_text,
          options: rawBody.options ?? [],
          correct_key: rawBody.correct_key ?? null,
          explanation_text: rawBody.explanation_text ?? null,
          ai_generated: false,
          human_verified: true,
          created_at: '2026-12-30T08:00:00Z',
        }
        bankItems = [created, ...bankItems]
        return jsonResponse(created, 201)
      }

      if (url.includes('/api/v1/school/question-bank')) {
        return jsonResponse({
          items: bankItems,
          total: bankItems.length,
          limit: 15,
          offset: 0,
        })
      }

      if (url.endsWith('/api/v1/school/quizzes/ai-generate') && method === 'POST') {
        const generated: QuizStaffItem = {
          id: 'quiz-draft-2',
          section_id: SECTION_ID,
          class_name: 'Class 8',
          section_name: 'A',
          subject_id: SUBJECT_ID,
          subject_name: 'Mathematics',
          topic_id: null,
          title: rawBody.title,
          quiz_type: rawBody.quiz_type,
          quiz_date: rawBody.quiz_date,
          status: 'DRAFT',
          published_at: null,
          total_marks: 5,
          unverified_count: 1,
          questions: [],
        }
        quizzes = [generated, ...quizzes]
        return jsonResponse(generated, 201)
      }

      if (url.endsWith('/api/v1/school/quizzes/quiz-draft-1/publish') && method === 'POST') {
        quizzes = quizzes.map((q) =>
          q.id === 'quiz-draft-1'
            ? { ...q, status: 'PUBLISHED', published_at: '2026-12-30T08:30:00Z' }
            : q,
        )
        return jsonResponse(quizzes.find((q) => q.id === 'quiz-draft-1'))
      }

      if (url.endsWith('/api/v1/school/quizzes') && method === 'POST') {
        const createdManual: QuizStaffItem = {
          id: 'quiz-manual-3',
          section_id: SECTION_ID,
          class_name: 'Class 8',
          section_name: 'A',
          subject_id: SUBJECT_ID,
          subject_name: 'Mathematics',
          topic_id: null,
          title: rawBody.title,
          quiz_type: rawBody.quiz_type,
          quiz_date: rawBody.quiz_date,
          status: 'DRAFT',
          published_at: null,
          total_marks: 1,
          unverified_count: 0,
          questions: [],
        }
        quizzes = [createdManual, ...quizzes]
        return jsonResponse(createdManual, 201)
      }

      if (url.includes('/api/v1/school/quizzes')) {
        return jsonResponse({
          items: quizzes,
          total: quizzes.length,
          limit: 20,
          offset: 0,
        })
      }

      if (url.endsWith('/api/v1/school/question-papers/paper-1/review') && method === 'POST') {
        papers = papers.map((p) =>
          p.id === 'paper-1'
            ? {
                ...p,
                status: rawBody.decision === 'APPROVED' ? 'APPROVED' : 'DRAFT',
                review_note: rawBody.review_note ?? null,
                reviewed_at: '2026-12-30T08:40:00Z',
              }
            : p,
        )
        return jsonResponse(papers[0])
      }

      if (url.includes('/api/v1/school/question-papers')) {
        return jsonResponse({
          items: papers,
          total: papers.length,
          limit: 20,
          offset: 0,
        })
      }

      if (url.endsWith('/api/v1/school/assessments/ass-1/marks')) {
        if (method === 'PUT') {
          const entry = rawBody.entries[0]
          assessment = { ...assessment, version: assessment.version + 1, entered_count: 1 }
          studentMarkRow = {
            ...studentMarkRow,
            marks_obtained: entry.marks_obtained,
            is_absent: entry.is_absent,
            result_band: Number(entry.marks_obtained ?? 0) >= 10 ? 'PASS' : 'NEEDS_HELP',
            version: studentMarkRow.version + 1,
          }
        }
        return jsonResponse({ assessment, roster: [studentMarkRow] })
      }

      if (url.endsWith('/api/v1/school/assessments/ass-1/publish') && method === 'POST') {
        assessment = {
          ...assessment,
          status: 'PUBLISHED',
          published_at: '2026-12-30T09:00:00Z',
        }
        return jsonResponse(assessment)
      }

      if (url.endsWith('/api/v1/school/assessments/ass-1/override-marks') && method === 'POST') {
        savedOverrideReason = rawBody.reason
        const entry = rawBody.entries[0]
        assessment = { ...assessment, version: assessment.version + 1 }
        studentMarkRow = {
          ...studentMarkRow,
          marks_obtained: entry.marks_obtained,
          result_band: 'PASS',
          version: studentMarkRow.version + 1,
        }
        return jsonResponse({ assessment, roster: [studentMarkRow] })
      }

      if (url.endsWith('/api/v1/school/report-cards/term-lock') && method === 'POST') {
        assessment = { ...assessment, status: 'LOCKED' }
        return jsonResponse({ section_id: SECTION_ID, term_label: 'Term 1', locked_count: 1 })
      }

      if (url.endsWith('/api/v1/school/report-card-notes') && method === 'PUT') {
        savedNoteTip = rawBody.help_at_home_tip
        return jsonResponse({
          term_label: rawBody.term_label,
          help_at_home_tip: rawBody.help_at_home_tip,
          strength_label: rawBody.strength_label,
          updated_at: '2026-12-30T09:15:00Z',
        })
      }

      if (url.includes('/api/v1/school/assessments')) {
        return jsonResponse({
          items: [assessment],
          total: 1,
          limit: 20,
          offset: 0,
        })
      }

      return jsonResponse({ error: { message: `Unhandled URL ${url}` } }, 404)
    })

    renderRoute('/exams')

    // 1. Toggle Study Mode hints opt-in
    expect(await screen.findByText('Solve x + 5 = 12', {}, { timeout: 5000 })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Enable Study Hints' }))
    expect(
      await screen.findByText(
        'Student Study Mode hints enabled for families with active data processing consent.',
      ),
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Disable Study Hints' })).toBeInTheDocument()

    // 2. Verify AI draft question and add a manual question
    await user.click(screen.getByRole('button', { name: 'Mark Verified' }))
    expect(
      await screen.findByText('Question marked verified and ready for quizzes or papers.'),
    ).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Add Question' }))
    const addDialog = await screen.findByRole('dialog', { name: 'Add Question to Bank' })
    await user.type(within(addDialog).getByLabelText(/Question Prompt/i), 'What is 8 x 7?')
    await user.type(within(addDialog).getByLabelText(/Option A/i), '56')
    await user.type(within(addDialog).getByLabelText(/Option B/i), '54')
    await user.type(within(addDialog).getByLabelText(/Option C/i), '48')
    await user.type(within(addDialog).getByLabelText(/Option D/i), '64')
    const keyInput = within(addDialog).getByLabelText(/Correct Option Key/i)
    await user.clear(keyInput)
    await user.type(keyInput, 'C')
    await user.click(within(addDialog).getByRole('button', { name: 'Save Question' }))
    expect(await screen.findByText('Question added to the school bank.')).toBeInTheDocument()
    expect(await screen.findByText('What is 8 x 7?')).toBeInTheDocument()
    assertPlainLanguageOnly()

    // 3. Switch to Quizzes & Papers tab: publish verified quiz, draft AI quiz, build manual verified quiz, approve paper
    const tablist = screen.getByRole('tablist', { name: 'Exam management views' })
    await user.click(within(tablist).getByRole('tab', { name: 'Quizzes & Papers' }))

    expect(await screen.findByText('Algebra Readiness Check')).toBeInTheDocument()
    expect(screen.getAllByText(/30 Dec 2026/).length).toBeGreaterThanOrEqual(1)
    await user.click(screen.getByRole('button', { name: 'Publish Quiz' }))
    expect(
      await screen.findByText('"Algebra Readiness Check" published for students.'),
    ).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Build Verified Quiz' }))
    const manualDialog = await screen.findByRole('dialog', {
      name: 'Build Quiz from Verified Bank',
    })
    await user.type(
      within(manualDialog).getByLabelText(/Quiz Title/i),
      'Verified Multiplication Drill',
    )
    const manualChoice = within(manualDialog).getByRole('checkbox', {
      name: /What is 8 x 7\?/i,
    })
    await user.click(manualChoice)
    await user.click(within(manualDialog).getByRole('button', { name: 'Create Verified Quiz' }))
    expect(
      await screen.findByText('"Verified Multiplication Drill" created from verified bank questions.'),
    ).toBeInTheDocument()
    expect(await screen.findByText('Verified Multiplication Drill')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Draft Quiz' }))
    const draftDialog = await screen.findByRole('dialog', { name: 'Draft Quiz Questions' })
    await user.type(within(draftDialog).getByLabelText(/Quiz Title/i), 'Fractions Daily Practice')
    await user.click(within(draftDialog).getByRole('button', { name: 'Generate Draft' }))
    expect(
      await screen.findByText(
        'Draft "Fractions Daily Practice" generated. Review all 1 question in Question Bank before publishing.',
      ),
    ).toBeInTheDocument()
    expect(await screen.findByText('Fractions Daily Practice')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Review Paper' }))
    const reviewDialog = await screen.findByRole('dialog', {
      name: 'Review Midterm Algebra Blueprint',
    })
    await user.type(within(reviewDialog).getByLabelText(/Review Note/i), 'Balanced marks blueprint.')
    await user.click(within(reviewDialog).getByRole('button', { name: 'Save Decision' }))
    expect(
      await screen.findByText('Question paper "Midterm Algebra Blueprint" updated.'),
    ).toBeInTheDocument()
    assertPlainLanguageOnly()

    // 4. Switch to Exam Marks & Report Cards tab: enter marks, publish, override with reason, lock term, save home tip
    await user.click(within(tablist).getByRole('tab', { name: 'Exam Marks & Report Cards' }))
    expect(await screen.findByText('Unit Test 1')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Open Marks' }))
    const marksInput = await screen.findByLabelText(/Marks \(Aarav Kulkarni\)/i)
    await user.clear(marksInput)
    await user.type(marksInput, '22')
    await user.click(screen.getByRole('button', { name: 'Save Draft Marks' }))
    expect(await screen.findByText('Marks saved for Unit Test 1.')).toBeInTheDocument()

    await user.click(await screen.findByRole('button', { name: 'Publish' }))
    expect(
      await screen.findByText('"Unit Test 1" results published for parents and students.'),
    ).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Override Marks' }))
    const overrideDialog = await screen.findByRole('dialog', { name: 'Override Published Marks' })
    await user.type(
      within(overrideDialog).getByLabelText(/Correction Reason/i),
      'Recounted page 2',
    )
    await user.click(within(overrideDialog).getByRole('button', { name: 'Confirm Override' }))
    expect(await screen.findByText('Updated published marks for Unit Test 1.')).toBeInTheDocument()
    expect(savedOverrideReason).toBe('Recounted page 2')

    await user.click(screen.getByRole('button', { name: 'Lock Term Results' }))
    const lockDialog = await screen.findByRole('dialog', { name: /Lock Term 1 Results\?/i })
    await user.click(within(lockDialog).getByRole('button', { name: 'Lock Published Results' }))
    expect(
      await screen.findByText('Locked 1 published assessment for Term 1.'),
    ).toBeInTheDocument()

    await user.type(
      screen.getByLabelText(/How Families Can Help at Home/i),
      'Practise two algebra sums each evening.',
    )
    await user.click(screen.getByRole('button', { name: 'Save Report Card Note' }))
    expect(
      await screen.findByText('Parent home-support note saved on the term report card.'),
    ).toBeInTheDocument()
    expect(savedNoteTip).toBe('Practise two algebra sums each evening.')
    assertPlainLanguageOnly()
  }, 20000)

  it('generates, edits, and verifies Mind Maps and Prediction Model Papers with clear review pills', async () => {
    const user = userEvent.setup({ delay: null })

    let mindMaps: MindMapStaffItem[] = []
    let modelPapers: ModelPaperStaffItem[] = []

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString()
      const method = (init?.method ?? 'GET').toUpperCase()
      const rawBody = typeof init?.body === 'string' ? JSON.parse(init.body) : null

      if (url.endsWith('/api/v1/auth/refresh')) {
        return jsonResponse({
          access_token: 'mock-access-token',
          token_type: 'bearer',
          expires_in: 900,
          user: SCHOOL_ADMIN,
          school: SCHOOL,
        })
      }
      if (url.endsWith('/api/v1/auth/me')) {
        return jsonResponse({ user: SCHOOL_ADMIN, school: SCHOOL, student_profile: null })
      }
      if (url.includes('/api/v1/school/classes')) {
        return jsonResponse({
          items: [{ id: CLASS_ID, name: 'Class 8', grade_level: 8 }],
          total: 1,
          limit: 100,
          offset: 0,
        })
      }
      if (url.includes('/api/v1/school/sections')) {
        return jsonResponse({
          items: [
            {
              id: SECTION_ID,
              academic_year_id: YEAR_ID,
              academic_year_name: '2026-2027',
              class_id: CLASS_ID,
              class_name: 'Class 8',
              grade_level: 8,
              name: 'A',
              capacity: 40,
              is_active: true,
            },
          ],
          total: 1,
          limit: 100,
          offset: 0,
        })
      }
      if (url.includes('/api/v1/school/subjects')) {
        return jsonResponse({
          items: [
            {
              id: SUBJECT_ID,
              school_id: SCHOOL_ID,
              code: 'MATH',
              name: 'Mathematics',
              is_active: true,
              created_at: '2026-04-01T00:00:00Z',
              updated_at: '2026-04-01T00:00:00Z',
            },
          ],
          total: 1,
          limit: 100,
          offset: 0,
        })
      }
      if (url.includes('/api/v1/school/settings/study-hints')) {
        return jsonResponse({ ai_study_hints_enabled: true })
      }
      if (url.includes('/api/v1/school/question-bank')) {
        return jsonResponse({ items: [], total: 0, limit: 15, offset: 0 })
      }
      if (url.includes('/api/v1/school/syllabus/chapters')) {
        return jsonResponse({
          items: [
            {
              id: 'chap-1',
              section_id: SECTION_ID,
              subject_id: SUBJECT_ID,
              class_name: 'Class 8',
              section_name: 'A',
              subject_name: 'Mathematics',
              title: 'Linear Equations',
              sequence_no: 1,
            },
          ],
          total: 1,
          limit: 50,
          offset: 0,
        })
      }
      if (url.endsWith('/api/v1/school/mind-maps/generate') && method === 'POST') {
        const created: MindMapStaffItem = {
          id: 'mm-1',
          section_id: SECTION_ID,
          class_name: 'Class 8',
          section_name: 'A',
          subject_id: SUBJECT_ID,
          subject_name: 'Mathematics',
          chapter_id: rawBody.chapter_id,
          chapter_title: 'Linear Equations',
          title: rawBody.title || 'Linear Equations Concept Map',
          nodes: [
            {
              id: 'n_root',
              label: 'Linear Equations',
              summary: 'Overview of variables and balancing expressions.',
              parent_id: null,
              level: 0,
            },
          ],
          edges: [],
          ai_generated: true,
          human_verified: false,
          verified_at: null,
          created_at: '2026-12-31T08:00:00Z',
          updated_at: '2026-12-31T08:00:00Z',
        }
        mindMaps = [created]
        return jsonResponse(created, 201)
      }
      if (url.endsWith('/api/v1/school/mind-maps/mm-1') && method === 'PATCH') {
        mindMaps = mindMaps.map((m) =>
          m.id === 'mm-1'
            ? {
                ...m,
                title: rawBody.title ?? m.title,
                nodes: rawBody.nodes ?? m.nodes,
                human_verified: Boolean(rawBody.mark_verified),
                verified_at: rawBody.mark_verified ? '2026-12-31T09:00:00Z' : null,
              }
            : m,
        )
        return jsonResponse(mindMaps[0])
      }
      if (url.includes('/api/v1/school/mind-maps')) {
        return jsonResponse({ items: mindMaps, total: mindMaps.length, limit: 25, offset: 0 })
      }
      if (url.endsWith('/api/v1/school/model-papers/generate') && method === 'POST') {
        const created: ModelPaperStaffItem = {
          id: 'mp-1',
          section_id: SECTION_ID,
          class_name: 'Class 8',
          section_name: 'A',
          subject_id: SUBJECT_ID,
          subject_name: 'Mathematics',
          title: rawBody.title || 'Mathematics Prediction Practice Paper',
          board_name: rawBody.board_name || 'CBSE',
          duration_minutes: rawBody.duration_minutes ?? 45,
          total_marks: rawBody.total_marks ?? 20,
          practice_label: 'Practice Draft — Teacher Verified',
          weightage: [
            {
              chapter_title: 'Linear Equations',
              weightage_percent: 100,
              predicted_marks: 20,
              trend_note: 'Core balancing word problems',
            },
          ],
          instructions: ['Practice Draft — Teacher Verified'],
          questions: [
            {
              question_no: 1,
              prompt: 'Solve 2x = 14',
              question_type: 'MCQ',
              difficulty: 'EASY',
              marks: 20,
              options: [
                { key: 'A', text: '7' },
                { key: 'B', text: '12' },
              ],
              correct_key: 'A',
              explanation: 'Divide both sides by 2.',
              chapter_title: 'Linear Equations',
            },
          ],
          ai_generated: true,
          human_verified: false,
          verified_at: null,
          created_at: '2026-12-31T08:15:00Z',
          updated_at: '2026-12-31T08:15:00Z',
        }
        modelPapers = [created]
        return jsonResponse(created, 201)
      }
      if (url.endsWith('/api/v1/school/model-papers/mp-1') && method === 'PATCH') {
        modelPapers = modelPapers.map((p) =>
          p.id === 'mp-1'
            ? {
                ...p,
                title: rawBody.title ?? p.title,
                duration_minutes: rawBody.duration_minutes ?? p.duration_minutes,
                questions: rawBody.questions ?? p.questions,
                human_verified: Boolean(rawBody.mark_verified),
                verified_at: rawBody.mark_verified ? '2026-12-31T09:10:00Z' : null,
              }
            : p,
        )
        return jsonResponse(modelPapers[0])
      }
      if (url.includes('/api/v1/school/model-papers')) {
        return jsonResponse({ items: modelPapers, total: modelPapers.length, limit: 25, offset: 0 })
      }
      return jsonResponse({ error: { message: `Unhandled URL ${url}` } }, 404)
    })

    renderRoute('/exams')
    const tablist = await screen.findByRole('tablist', { name: 'Exam management views' })
    await user.click(within(tablist).getByRole('tab', { name: /Mind Maps & Model Papers/i }))

    expect(await screen.findByText('Chapter Mind Maps')).toBeInTheDocument()

    // 1. Draft, edit, and verify Mind Map.
    await user.click(screen.getByRole('button', { name: 'Generate Mind Map' }))
    const mmDialog = await screen.findByRole('dialog', { name: 'Generate Chapter Mind Map' })
    await user.type(within(mmDialog).getByLabelText(/Mind Map Title/i), 'Equations Visual Map')
    await user.click(within(mmDialog).getByRole('button', { name: 'Generate Mind Map Draft' }))

    expect(await screen.findByText('Equations Visual Map')).toBeInTheDocument()
    expect(screen.getByText('AI Draft · Review Required')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Review & Verify' }))
    const mmReview = await screen.findByRole('dialog', {
      name: 'Review Mind Map: Equations Visual Map',
    })
    const nodeSummary = within(mmReview).getByLabelText(/Node 1 Summary/i)
    await user.clear(nodeSummary)
    await user.type(nodeSummary, 'Teacher verified node summary.')
    await user.click(within(mmReview).getByRole('button', { name: 'Verify for Students' }))
    expect(await screen.findByText('Verified for Students')).toBeInTheDocument()

    // 2. Draft, edit, and verify Prediction Model Paper.
    await user.click(screen.getByRole('button', { name: 'Generate Model Paper' }))
    const mpDialog = await screen.findByRole('dialog', {
      name: 'Generate Prediction Model Paper',
    })
    await user.type(
      within(mpDialog).getByLabelText(/Practice Paper Title/i),
      'Term 1 Predicted Math Set',
    )
    await user.click(within(mpDialog).getByRole('button', { name: 'Generate Practice Draft' }))

    expect(await screen.findByText('Term 1 Predicted Math Set')).toBeInTheDocument()
    expect(screen.getByText('Practice Draft — Teacher Verified')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Review & Verify' }))
    const mpReview = await screen.findByRole('dialog', {
      name: 'Review Paper: Term 1 Predicted Math Set',
    })
    expect(within(mpReview).getByText('Predicted Chapter Weightage')).toBeInTheDocument()
    await user.click(
      within(mpReview).getByRole('button', { name: 'Verify & Publish Practice Paper' }),
    )
    expect(await screen.findByText('Verified Practice Paper')).toBeInTheDocument()
    assertPlainLanguageOnly()
  }, 20000)
})
