// Typed School Admin directory count queries backed by paginated backend endpoints.

import { apiRequest } from './client'

interface PaginatedTotalResponse {
  total: number
}

export interface SchoolDirectoryCounts {
  teachers: number
  students: number
  parents: number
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
