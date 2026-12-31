// Typed School Admin API helpers for Mind Maps and Prediction-Based Model Papers.

import type {
  GenerateMindMapPayload,
  GenerateModelPaperPayload,
  MindMapStaffItem,
  MindMapStaffListResponse,
  ModelPaperStaffItem,
  ModelPaperStaffListResponse,
  SchoolChapterChoiceListResponse,
  UpdateMindMapPayload,
  UpdateModelPaperPayload,
} from '../types/phase7c'
import { apiRequest } from './client'

export function fetchSchoolSyllabusChapters(params: {
  sectionId?: string
  subjectId?: string
  limit?: number
  offset?: number
  signal?: AbortSignal
} = {}): Promise<SchoolChapterChoiceListResponse> {
  const search = new URLSearchParams()
  if (params.sectionId) {
    search.set('section_id', params.sectionId)
  }
  if (params.subjectId) {
    search.set('subject_id', params.subjectId)
  }
  search.set('limit', String(params.limit ?? 50))
  search.set('offset', String(params.offset ?? 0))
  return apiRequest<SchoolChapterChoiceListResponse>(
    `/api/v1/school/syllabus/chapters?${search.toString()}`,
    {
      method: 'GET',
      auth: true,
      signal: params.signal,
    },
  )
}

export function fetchSchoolMindMaps(params: {
  sectionId?: string
  subjectId?: string
  humanVerified?: 'all' | 'verified' | 'unverified'
  limit?: number
  offset?: number
  signal?: AbortSignal
} = {}): Promise<MindMapStaffListResponse> {
  const search = new URLSearchParams()
  if (params.sectionId) {
    search.set('section_id', params.sectionId)
  }
  if (params.subjectId) {
    search.set('subject_id', params.subjectId)
  }
  if (params.humanVerified === 'verified') {
    search.set('human_verified', 'true')
  } else if (params.humanVerified === 'unverified') {
    search.set('human_verified', 'false')
  }
  search.set('limit', String(params.limit ?? 20))
  search.set('offset', String(params.offset ?? 0))
  return apiRequest<MindMapStaffListResponse>(`/api/v1/school/mind-maps?${search.toString()}`, {
    method: 'GET',
    auth: true,
    signal: params.signal,
  })
}

export function generateSchoolMindMap(
  payload: GenerateMindMapPayload,
): Promise<MindMapStaffItem> {
  return apiRequest<MindMapStaffItem>('/api/v1/school/mind-maps/generate', {
    method: 'POST',
    body: payload,
    auth: true,
  })
}

export function updateSchoolMindMap(
  mindMapId: string,
  payload: UpdateMindMapPayload,
): Promise<MindMapStaffItem> {
  return apiRequest<MindMapStaffItem>(`/api/v1/school/mind-maps/${mindMapId}`, {
    method: 'PATCH',
    body: payload,
    auth: true,
  })
}

export function fetchSchoolModelPapers(params: {
  sectionId?: string
  subjectId?: string
  humanVerified?: 'all' | 'verified' | 'unverified'
  limit?: number
  offset?: number
  signal?: AbortSignal
} = {}): Promise<ModelPaperStaffListResponse> {
  const search = new URLSearchParams()
  if (params.sectionId) {
    search.set('section_id', params.sectionId)
  }
  if (params.subjectId) {
    search.set('subject_id', params.subjectId)
  }
  if (params.humanVerified === 'verified') {
    search.set('human_verified', 'true')
  } else if (params.humanVerified === 'unverified') {
    search.set('human_verified', 'false')
  }
  search.set('limit', String(params.limit ?? 20))
  search.set('offset', String(params.offset ?? 0))
  return apiRequest<ModelPaperStaffListResponse>(
    `/api/v1/school/model-papers?${search.toString()}`,
    {
      method: 'GET',
      auth: true,
      signal: params.signal,
    },
  )
}

export function generateSchoolModelPaper(
  payload: GenerateModelPaperPayload,
): Promise<ModelPaperStaffItem> {
  return apiRequest<ModelPaperStaffItem>('/api/v1/school/model-papers/generate', {
    method: 'POST',
    body: payload,
    auth: true,
  })
}

export function updateSchoolModelPaper(
  paperId: string,
  payload: UpdateModelPaperPayload,
): Promise<ModelPaperStaffItem> {
  return apiRequest<ModelPaperStaffItem>(`/api/v1/school/model-papers/${paperId}`, {
    method: 'PATCH',
    body: payload,
    auth: true,
  })
}
