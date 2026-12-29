// Typed School Admin directory count, searchable picker, parent, and invite list queries.

import type {
  StudentDirectoryListResponse,
  TeacherDirectoryListResponse,
} from '../types/academic'
import type {
  InviteDirectoryListResponse,
  InviteRole,
  InviteStatus,
  ParentDirectoryListResponse,
} from '../types/people'
import { apiRequest } from './client'

interface PaginatedTotalResponse {
  total: number
}

export interface SchoolDirectoryCounts {
  teachers: number
  students: number
  parents: number
  invites?: number
}

export interface ListDirectoryPeopleParams {
  q?: string | null
  isActive?: boolean | null
  gradeLevel?: number | null
  activated?: boolean | null
  hasActiveParent?: boolean | null
  hasLinkedStudents?: boolean | null
  limit?: number
  offset?: number
  signal?: AbortSignal
}

export interface ListInvitesParams {
  q?: string | null
  status?: InviteStatus | null
  role?: InviteRole | null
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

export async function fetchPeopleDirectoryTabCounts(
  signal?: AbortSignal,
): Promise<{ students: number; parents: number; teachers: number; invites: number }> {
  const [baseCounts, invitesRes] = await Promise.all([
    fetchSchoolDirectoryCounts(signal),
    apiRequest<PaginatedTotalResponse>('/api/v1/school/invites?limit=1&offset=0', {
      method: 'GET',
      auth: true,
      signal,
    }),
  ])

  return {
    students: baseCounts.students,
    parents: baseCounts.parents,
    teachers: baseCounts.teachers,
    invites: invitesRes.total,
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
  if (params.gradeLevel !== undefined && params.gradeLevel !== null) {
    search.set('grade_level', String(params.gradeLevel))
  }
  if (params.isActive !== undefined && params.isActive !== null) {
    search.set('is_active', String(params.isActive))
  }
  if (params.activated !== undefined && params.activated !== null) {
    search.set('activated', String(params.activated))
  }
  if (params.hasActiveParent !== undefined && params.hasActiveParent !== null) {
    search.set('has_active_parent', String(params.hasActiveParent))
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

export async function fetchSchoolParents(
  params: ListDirectoryPeopleParams = {},
): Promise<ParentDirectoryListResponse> {
  const search = new URLSearchParams()
  if (params.q && params.q.trim()) {
    search.set('q', params.q.trim())
  }
  if (params.isActive !== undefined && params.isActive !== null) {
    search.set('is_active', String(params.isActive))
  }
  if (params.hasLinkedStudents !== undefined && params.hasLinkedStudents !== null) {
    search.set('has_linked_students', String(params.hasLinkedStudents))
  }
  search.set('limit', String(params.limit ?? 20))
  search.set('offset', String(params.offset ?? 0))

  return apiRequest<ParentDirectoryListResponse>(
    `/api/v1/school/parents?${search.toString()}`,
    {
      method: 'GET',
      auth: true,
      signal: params.signal,
    },
  )
}

export async function fetchSchoolInvites(
  params: ListInvitesParams = {},
): Promise<InviteDirectoryListResponse> {
  const search = new URLSearchParams()
  if (params.q && params.q.trim()) {
    search.set('q', params.q.trim())
  }
  if (params.status) {
    search.set('status', params.status)
  }
  if (params.role) {
    search.set('role', params.role)
  }
  search.set('limit', String(params.limit ?? 20))
  search.set('offset', String(params.offset ?? 0))

  return apiRequest<InviteDirectoryListResponse>(
    `/api/v1/school/invites?${search.toString()}`,
    {
      method: 'GET',
      auth: true,
      signal: params.signal,
    },
  )
}
