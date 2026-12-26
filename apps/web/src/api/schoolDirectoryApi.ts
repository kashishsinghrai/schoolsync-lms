// Typed School Admin directory count and searchable person-picker queries.

import type {
  StudentDirectoryListResponse,
  TeacherDirectoryListResponse,
} from '../types/academic'
import { apiRequest } from './client'

interface PaginatedTotalResponse {
  total: number
}

export interface SchoolDirectoryCounts {
  teachers: number
  students: number
  parents: number
}

export interface ListDirectoryPeopleParams {
  q?: string | null
  isActive?: boolean | null
  limit?: number
  offset?: number
  signal?: AbortSignal
}

export async function fetchSchoolDirectoryCounts(
  signal?: AbortSignal,
): Promise<SchoolDirectoryCounts> {
  const [teachersRes, studentsRes, parentsRes] = await Promise.all([
    apiRequest<PaginatedTotalResponse>('/api/v1/school/teachers?limit=1&offset=0', {
      method: 'GET',
      auth: true,
      signal,
    }),
    apiRequest<PaginatedTotalResponse>('/api/v1/school/students?limit=1&offset=0', {
      method: 'GET',
      auth: true,
      signal,
    }),
    apiRequest<PaginatedTotalResponse>('/api/v1/school/parents?limit=1&offset=0', {
      method: 'GET',
      auth: true,
      signal,
    }),
  ])

  return {
    teachers: teachersRes.total,
    students: studentsRes.total,
    parents: parentsRes.total,
  }
}

export async function fetchSchoolTeachers(
  params: ListDirectoryPeopleParams = {},
): Promise<TeacherDirectoryListResponse> {
  const search = new URLSearchParams()
  if (params.q && params.q.trim()) {
    search.set('q', params.q.trim())
  }
  if (params.isActive !== undefined && params.isActive !== null) {
    search.set('is_active', String(params.isActive))
  }
  search.set('limit', String(params.limit ?? 20))
  search.set('offset', String(params.offset ?? 0))

  return apiRequest<TeacherDirectoryListResponse>(
    `/api/v1/school/teachers?${search.toString()}`,
    {
      method: 'GET',
      auth: true,
      signal: params.signal,
    },
  )
}

export async function fetchSchoolStudents(
  params: ListDirectoryPeopleParams = {},
): Promise<StudentDirectoryListResponse> {
  const search = new URLSearchParams()
  if (params.q && params.q.trim()) {
    search.set('q', params.q.trim())
  }
  if (params.isActive !== undefined && params.isActive !== null) {
    search.set('is_active', String(params.isActive))
  }
  search.set('limit', String(params.limit ?? 20))
  search.set('offset', String(params.offset ?? 0))

  return apiRequest<StudentDirectoryListResponse>(
    `/api/v1/school/students?${search.toString()}`,
    {
      method: 'GET',
      auth: true,
      signal: params.signal,
    },
  )
}
