// Typed School Admin API helpers for homework progress and student doubt oversight.

import type {
  DoubtStatus,
  HomeworkStatus,
  SchoolAdminDoubtListResponse,
  SchoolHomeworkOverviewResponse,
} from '../types/homeworkDoubts'
import { apiRequest } from './client'

export function fetchSchoolHomeworkOverview(params: {
  sectionId?: string | null
  subjectId?: string | null
  status?: HomeworkStatus | null
  search?: string | null
  limit?: number
  offset?: number
  signal?: AbortSignal
} = {}): Promise<SchoolHomeworkOverviewResponse> {
  const search = new URLSearchParams()
  if (params.sectionId) {
    search.set('section_id', params.sectionId)
  }
  if (params.subjectId) {
    search.set('subject_id', params.subjectId)
  }
  if (params.status) {
    search.set('status', params.status)
  }
  if (params.search && params.search.trim()) {
    search.set('search', params.search.trim())
  }
  search.set('limit', String(params.limit ?? 20))
  search.set('offset', String(params.offset ?? 0))

  return apiRequest<SchoolHomeworkOverviewResponse>(
    `/api/v1/school/homework?${search.toString()}`,
    {
      method: 'GET',
      auth: true,
      signal: params.signal,
    },
  )
}

export function fetchSchoolDoubtsOverview(params: {
  status?: DoubtStatus | null
  sectionId?: string | null
  subjectId?: string | null
  search?: string | null
  limit?: number
  offset?: number
  signal?: AbortSignal
} = {}): Promise<SchoolAdminDoubtListResponse> {
  const search = new URLSearchParams()
  if (params.status) {
    search.set('status', params.status)
  }
  if (params.sectionId) {
    search.set('section_id', params.sectionId)
  }
  if (params.subjectId) {
    search.set('subject_id', params.subjectId)
  }
  if (params.search && params.search.trim()) {
    search.set('search', params.search.trim())
  }
  search.set('limit', String(params.limit ?? 20))
  search.set('offset', String(params.offset ?? 0))

  return apiRequest<SchoolAdminDoubtListResponse>(
    `/api/v1/school/doubts?${search.toString()}`,
    {
      method: 'GET',
      auth: true,
      signal: params.signal,
    },
  )
}
