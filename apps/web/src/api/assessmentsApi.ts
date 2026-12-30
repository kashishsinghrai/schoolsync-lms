// Typed API helpers for School Admin question bank, quizzes, papers, marks, and report cards.

import type {
  AssessmentListResponse,
  AssessmentMarksResponse,
  AssessmentSummary,
  CreateAssessmentPayload,
  CreateQuestionBankPayload,
  CreateQuizPayload,
  GenerateAIQuizPayload,
  OverrideMarksPayload,
  PaperApprovalStatus,
  QuestionBankItem,
  QuestionBankListResponse,
  QuestionDifficulty,
  QuestionPaperItem,
  QuestionPaperListResponse,
  QuizListResponse,
  QuizStaffItem,
  ReportCardNoteItem,
  ReviewQuestionPaperPayload,
  SaveMarksPayload,
  StudyHintsSettingResponse,
  TermLockPayload,
  TermLockResponse,
  UpdateQuestionBankPayload,
  UpsertReportCardNotePayload,
} from '../types/assessments'
import { apiRequest } from './client'

export function fetchStudyHintsSetting(signal?: AbortSignal): Promise<StudyHintsSettingResponse> {
  return apiRequest<StudyHintsSettingResponse>('/api/v1/school/settings/study-hints', {
    method: 'GET',
    auth: true,
    signal,
  })
}

export function updateStudyHintsSetting(
  enabled: boolean,
): Promise<StudyHintsSettingResponse> {
  return apiRequest<StudyHintsSettingResponse>('/api/v1/school/settings/study-hints', {
    method: 'PUT',
    auth: true,
    body: { ai_study_hints_enabled: enabled },
  })
}

export function fetchSchoolQuestionBank(params: {
  classId?: string
  subjectId?: string
  difficulty?: '' | QuestionDifficulty
  humanVerified?: 'all' | 'verified' | 'unverified'
  limit?: number
  offset?: number
  signal?: AbortSignal
}): Promise<QuestionBankListResponse> {
  const qs = new URLSearchParams()
  if (params.classId) {
    qs.set('class_id', params.classId)
  }
  if (params.subjectId) {
    qs.set('subject_id', params.subjectId)
  }
  if (params.difficulty) {
    qs.set('difficulty', params.difficulty)
  }
  if (params.humanVerified === 'verified') {
    qs.set('human_verified', 'true')
  } else if (params.humanVerified === 'unverified') {
    qs.set('human_verified', 'false')
  }
  qs.set('limit', String(params.limit ?? 20))
  qs.set('offset', String(params.offset ?? 0))
  return apiRequest<QuestionBankListResponse>(
    `/api/v1/school/question-bank?${qs.toString()}`,
    { method: 'GET', auth: true, signal: params.signal },
  )
}

export function createSchoolQuestionBankItem(
  payload: CreateQuestionBankPayload,
): Promise<QuestionBankItem> {
  return apiRequest<QuestionBankItem>('/api/v1/school/question-bank', {
    method: 'POST',
    auth: true,
    body: payload,
  })
}

export function updateSchoolQuestionBankItem(
  itemId: string,
  payload: UpdateQuestionBankPayload,
): Promise<QuestionBankItem> {
  return apiRequest<QuestionBankItem>(
    `/api/v1/school/question-bank/${encodeURIComponent(itemId)}`,
    {
      method: 'PATCH',
      auth: true,
      body: payload,
    },
  )
}

export function fetchSchoolQuizzes(params: {
  sectionId?: string
  subjectId?: string
  limit?: number
  offset?: number
  signal?: AbortSignal
}): Promise<QuizListResponse> {
  const qs = new URLSearchParams()
  if (params.sectionId) {
    qs.set('section_id', params.sectionId)
  }
  if (params.subjectId) {
    qs.set('subject_id', params.subjectId)
  }
  qs.set('limit', String(params.limit ?? 20))
  qs.set('offset', String(params.offset ?? 0))
  return apiRequest<QuizListResponse>(`/api/v1/school/quizzes?${qs.toString()}`, {
    method: 'GET',
    auth: true,
    signal: params.signal,
  })
}

export function createSchoolQuiz(payload: CreateQuizPayload): Promise<QuizStaffItem> {
  return apiRequest<QuizStaffItem>('/api/v1/school/quizzes', {
    method: 'POST',
    auth: true,
    body: payload,
  })
}

export function generateSchoolAiQuiz(
  payload: GenerateAIQuizPayload,
): Promise<QuizStaffItem> {
  return apiRequest<QuizStaffItem>('/api/v1/school/quizzes/ai-generate', {
    method: 'POST',
    auth: true,
    body: payload,
  })
}

export function publishSchoolQuiz(quizId: string): Promise<QuizStaffItem> {
  return apiRequest<QuizStaffItem>(
    `/api/v1/school/quizzes/${encodeURIComponent(quizId)}/publish`,
    {
      method: 'POST',
      auth: true,
    },
  )
}

export function fetchSchoolQuestionPapers(params: {
  sectionId?: string
  status?: '' | PaperApprovalStatus
  limit?: number
  offset?: number
  signal?: AbortSignal
}): Promise<QuestionPaperListResponse> {
  const qs = new URLSearchParams()
  if (params.sectionId) {
    qs.set('section_id', params.sectionId)
  }
  if (params.status) {
    qs.set('status', params.status)
  }
  qs.set('limit', String(params.limit ?? 20))
  qs.set('offset', String(params.offset ?? 0))
  return apiRequest<QuestionPaperListResponse>(
    `/api/v1/school/question-papers?${qs.toString()}`,
    { method: 'GET', auth: true, signal: params.signal },
  )
}

export function reviewSchoolQuestionPaper(
  paperId: string,
  payload: ReviewQuestionPaperPayload,
): Promise<QuestionPaperItem> {
  return apiRequest<QuestionPaperItem>(
    `/api/v1/school/question-papers/${encodeURIComponent(paperId)}/review`,
    {
      method: 'POST',
      auth: true,
      body: payload,
    },
  )
}

export function fetchSchoolAssessments(params: {
  sectionId?: string
  subjectId?: string
  termLabel?: string
  limit?: number
  offset?: number
  signal?: AbortSignal
}): Promise<AssessmentListResponse> {
  const qs = new URLSearchParams()
  if (params.sectionId) {
    qs.set('section_id', params.sectionId)
  }
  if (params.subjectId) {
    qs.set('subject_id', params.subjectId)
  }
  if (params.termLabel && params.termLabel.trim()) {
    qs.set('term_label', params.termLabel.trim())
  }
  qs.set('limit', String(params.limit ?? 20))
  qs.set('offset', String(params.offset ?? 0))
  return apiRequest<AssessmentListResponse>(
    `/api/v1/school/assessments?${qs.toString()}`,
    { method: 'GET', auth: true, signal: params.signal },
  )
}

export function createSchoolAssessment(
  payload: CreateAssessmentPayload,
): Promise<AssessmentSummary> {
  return apiRequest<AssessmentSummary>('/api/v1/school/assessments', {
    method: 'POST',
    auth: true,
    body: payload,
  })
}

export function fetchSchoolAssessmentMarks(
  assessmentId: string,
  signal?: AbortSignal,
): Promise<AssessmentMarksResponse> {
  return apiRequest<AssessmentMarksResponse>(
    `/api/v1/school/assessments/${encodeURIComponent(assessmentId)}/marks`,
    { method: 'GET', auth: true, signal },
  )
}

export function saveSchoolAssessmentMarks(
  assessmentId: string,
  payload: SaveMarksPayload,
): Promise<AssessmentMarksResponse> {
  return apiRequest<AssessmentMarksResponse>(
    `/api/v1/school/assessments/${encodeURIComponent(assessmentId)}/marks`,
    {
      method: 'PUT',
      auth: true,
      body: payload,
    },
  )
}

export function publishSchoolAssessment(assessmentId: string): Promise<AssessmentSummary> {
  return apiRequest<AssessmentSummary>(
    `/api/v1/school/assessments/${encodeURIComponent(assessmentId)}/publish`,
    {
      method: 'POST',
      auth: true,
    },
  )
}

export function lockSchoolAssessment(assessmentId: string): Promise<AssessmentSummary> {
  return apiRequest<AssessmentSummary>(
    `/api/v1/school/assessments/${encodeURIComponent(assessmentId)}/lock`,
    {
      method: 'POST',
      auth: true,
    },
  )
}

export function overrideSchoolAssessmentMarks(
  assessmentId: string,
  payload: OverrideMarksPayload,
): Promise<AssessmentMarksResponse> {
  return apiRequest<AssessmentMarksResponse>(
    `/api/v1/school/assessments/${encodeURIComponent(assessmentId)}/override-marks`,
    {
      method: 'POST',
      auth: true,
      body: payload,
    },
  )
}

export function lockTermReportCards(payload: TermLockPayload): Promise<TermLockResponse> {
  return apiRequest<TermLockResponse>('/api/v1/school/report-cards/term-lock', {
    method: 'POST',
    auth: true,
    body: payload,
  })
}

export function upsertSchoolReportCardNote(
  payload: UpsertReportCardNotePayload,
): Promise<ReportCardNoteItem> {
  return apiRequest<ReportCardNoteItem>('/api/v1/school/report-card-notes', {
    method: 'PUT',
    auth: true,
    body: payload,
  })
}
