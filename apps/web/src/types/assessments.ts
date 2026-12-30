// TypeScript contracts matching FastAPI Phase 6C question bank, quizzes, papers, and marks schemas.

export type QuestionType = 'MCQ' | 'SHORT_ANSWER' | 'FILL_BLANK' | 'LONG_ANSWER'
export type QuestionDifficulty = 'EASY' | 'MEDIUM' | 'HARD'
export type QuizType = 'DAILY_QUIZ' | 'LESSON_QUIZ'
export type PublishStatus = 'DRAFT' | 'PUBLISHED' | 'LOCKED'
export type PaperApprovalStatus = 'DRAFT' | 'SUBMITTED_FOR_APPROVAL' | 'APPROVED' | 'ARCHIVED'
export type AssessmentType = 'UNIT_TEST' | 'TERM_EXAM' | 'LAB'
export type ResultBand = 'PASS' | 'NEEDS_HELP' | 'ABSENT' | 'NOT_ENTERED'

export interface StudyHintsSettingResponse {
  ai_study_hints_enabled: boolean
}

export interface QuestionOptionItem {
  key: string
  text: string
}

export interface QuestionBankItem {
  id: string
  class_id: string
  class_name: string
  subject_id: string
  subject_name: string
  chapter_id: string | null
  chapter_title: string | null
  question_type: QuestionType
  difficulty: QuestionDifficulty
  marks: number
  prompt_text: string
  options: QuestionOptionItem[]
  correct_key: string | null
  explanation_text: string | null
  ai_generated: boolean
  human_verified: boolean
  created_at: string
}

export interface QuestionBankListResponse {
  items: QuestionBankItem[]
  total: number
  limit: number
  offset: number
}

export interface CreateQuestionBankPayload {
  class_id: string
  subject_id: string
  chapter_id?: string | null
  question_type: QuestionType
  difficulty: QuestionDifficulty
  marks: number
  prompt_text: string
  options?: QuestionOptionItem[]
  correct_key?: string | null
  explanation_text?: string | null
}

export interface UpdateQuestionBankPayload {
  difficulty?: QuestionDifficulty
  marks?: number
  prompt_text?: string
  options?: QuestionOptionItem[]
  correct_key?: string | null
  explanation_text?: string | null
  mark_verified?: boolean
}

export interface QuizQuestionStaffItem {
  question_id: string
  sequence_no: number
  marks: number
  question_type: QuestionType
  difficulty: QuestionDifficulty
  prompt_text: string
  options: QuestionOptionItem[]
  correct_key: string | null
  explanation_text: string | null
  ai_generated: boolean
  human_verified: boolean
}

export interface QuizStaffItem {
  id: string
  section_id: string
  class_name: string
  section_name: string
  subject_id: string
  subject_name: string
  topic_id: string | null
  title: string
  quiz_type: QuizType
  quiz_date: string
  status: PublishStatus
  published_at: string | null
  total_marks: number
  unverified_count: number
  questions: QuizQuestionStaffItem[]
}

export interface QuizListResponse {
  items: QuizStaffItem[]
  total: number
  limit: number
  offset: number
}

export interface CreateQuizPayload {
  section_id: string
  subject_id: string
  topic_id?: string | null
  title: string
  quiz_type: QuizType
  quiz_date: string
  question_ids: string[]
}

export interface GenerateAIQuizPayload {
  section_id: string
  subject_id: string
  chapter_id?: string | null
  title: string
  quiz_type: QuizType
  quiz_date: string
  question_count: number
  easy_count: number
  medium_count: number
  hard_count: number
  question_types: ('MCQ' | 'SHORT_ANSWER' | 'FILL_BLANK')[]
}

export interface QuestionPaperItemView {
  question_id: string
  sequence_no: number
  marks: number
  section_label: string | null
  question_type: QuestionType
  difficulty: QuestionDifficulty
  prompt_text: string
  ai_generated: boolean
  human_verified: boolean
}

export interface QuestionPaperItem {
  id: string
  section_id: string
  class_name: string
  section_name: string
  subject_id: string
  subject_name: string
  title: string
  total_marks: number
  easy_marks: number
  medium_marks: number
  hard_marks: number
  status: PaperApprovalStatus
  ai_assisted: boolean
  unverified_count: number
  review_note: string | null
  reviewed_at: string | null
  created_at: string
  items: QuestionPaperItemView[]
}

export interface QuestionPaperListResponse {
  items: QuestionPaperItem[]
  total: number
  limit: number
  offset: number
}

export interface ReviewQuestionPaperPayload {
  decision: 'APPROVED' | 'RETURNED' | 'ARCHIVED'
  review_note?: string | null
}

export interface AssessmentSummary {
  id: string
  section_id: string
  class_name: string
  section_name: string
  subject_id: string
  subject_name: string
  term_label: string
  name: string
  assessment_type: AssessmentType
  assessment_date: string
  max_marks: number | string
  pass_marks: number | string
  status: PublishStatus
  version: number
  entered_count: number
  enrolled_count: number
  published_at: string | null
}

export interface AssessmentListResponse {
  items: AssessmentSummary[]
  total: number
  limit: number
  offset: number
}

export interface StudentMarkRosterItem {
  student_id: string
  full_name: string
  admission_number: string | null
  roll_number: number | null
  marks_obtained: number | string | null
  is_absent: boolean
  result_band: ResultBand
  remarks: string | null
  version: number
}

export interface AssessmentMarksResponse {
  assessment: AssessmentSummary
  roster: StudentMarkRosterItem[]
}

export interface CreateAssessmentPayload {
  section_id: string
  subject_id: string
  term_label: string
  name: string
  assessment_type: AssessmentType
  assessment_date: string
  max_marks: number
  pass_marks: number
}

export interface MarkEntryPayload {
  student_id: string
  marks_obtained: number | null
  is_absent: boolean
  remarks?: string | null
}

export interface SaveMarksPayload {
  expected_version: number
  entries: MarkEntryPayload[]
}

export interface OverrideMarksPayload {
  expected_version: number
  reason: string
  entries: MarkEntryPayload[]
}

export interface TermLockPayload {
  section_id: string
  term_label: string
}

export interface TermLockResponse {
  section_id: string
  term_label: string
  locked_count: number
}

export interface UpsertReportCardNotePayload {
  academic_year_id: string
  student_id: string
  term_label: string
  help_at_home_tip: string
  strength_label?: string | null
}

export interface ReportCardNoteItem {
  term_label: string
  help_at_home_tip: string
  strength_label: string | null
  updated_at: string
}
