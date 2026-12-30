// Typed API calls for platform school governance and system activity history.

import type { SchoolStatus } from '../types/auth'
import type {
  ApproveSchoolPayload,
  PlatformAuditLogListResponse,
  PlatformSchoolListResponse,
  PlatformSchoolSummary,
  ReactivateSchoolPayload,
  RejectSchoolPayload,
  SuspendSchoolPayload,
} from '../types/platform'
import { apiRequest } from './client'

export type SchoolSortOrder = 'newest' | 'oldest'

export interface FetchPlatformSchoolsParams {
  status?: SchoolStatus | null
  q?: string | null
  sort?: SchoolSortOrder
  limit?: number
  offset?: number
  signal?: AbortSignal
}

export function fetchPlatformSchools(
  params: FetchPlatformSchoolsParams = {},
): Promise<PlatformSchoolListResponse> {
  const search = new URLSearchParams()
  if (params.status) {
    search.set('status', params.status)
  }
  if (params.q && params.q.trim()) {
    search.set('q', params.q.trim())
  }
  if (params.sort) {
    search.set('sort', params.sort)
  }
  if (typeof params.limit === 'number') {
    search.set('limit', String(params.limit))
  }
  if (typeof params.offset === 'number') {
    search.set('offset', String(params.offset))
  }
  const query = search.toString()
  const path = query ? `/api/v1/platform/schools?${query}` : '/api/v1/platform/schools'
  return apiRequest<PlatformSchoolListResponse>(path, {
    method: 'GET',
    auth: true,
    signal: params.signal,
  })
}

export function approvePlatformSchool(
  schoolId: string,
  payload: ApproveSchoolPayload,
): Promise<PlatformSchoolSummary> {
  return apiRequest<PlatformSchoolSummary>(
    `/api/v1/platform/schools/${encodeURIComponent(schoolId)}/approve`,
    {
      method: 'POST',
      auth: true,
      body: payload,
    },
  )
}

export function rejectPlatformSchool(
  schoolId: string,
  payload: RejectSchoolPayload,
): Promise<PlatformSchoolSummary> {
  return apiRequest<PlatformSchoolSummary>(
    `/api/v1/platform/schools/${encodeURIComponent(schoolId)}/reject`,
    {
      method: 'POST',
      auth: true,
      body: payload,
    },
  )
}

export function suspendPlatformSchool(
  schoolId: string,
  payload: SuspendSchoolPayload,
): Promise<PlatformSchoolSummary> {
  return apiRequest<PlatformSchoolSummary>(
    `/api/v1/platform/schools/${encodeURIComponent(schoolId)}/suspend`,
    {
      method: 'POST',
      auth: true,
      body: payload,
    },
  )
}

export function reactivatePlatformSchool(
  schoolId: string,
  payload: ReactivateSchoolPayload,
): Promise<PlatformSchoolSummary> {
  return apiRequest<PlatformSchoolSummary>(
    `/api/v1/platform/schools/${encodeURIComponent(schoolId)}/reactivate`,
    {
      method: 'POST',
      auth: true,
      body: payload,
    },
  )
}

export interface FetchPlatformAuditParams {
  limit?: number
  offset?: number
  schoolId?: string | null
  action?: string | null
  entityType?: string | null
  fromDt?: string | null
  toDt?: string | null
  signal?: AbortSignal
}

export function fetchPlatformAuditLogs(
  params: FetchPlatformAuditParams = {},
): Promise<PlatformAuditLogListResponse> {
  const search = new URLSearchParams()
  if (typeof params.limit === 'number') {
    search.set('limit', String(params.limit))
  }
  if (typeof params.offset === 'number') {
    search.set('offset', String(params.offset))
  }
  if (params.schoolId) {
    search.set('school_id', params.schoolId)
  }
  if (params.action) {
    search.set('action', params.action)
  }
  if (params.entityType) {
    search.set('entity_type', params.entityType)
  }
  if (params.fromDt) {
    search.set('from_dt', params.fromDt)
  }
  if (params.toDt) {
    search.set('to_dt', params.toDt)
  }
  const query = search.toString()
  const path = query ? `/api/v1/platform/audit-logs?${query}` : '/api/v1/platform/audit-logs'
  return apiRequest<PlatformAuditLogListResponse>(path, {
    method: 'GET',
    auth: true,
    signal: params.signal,
  })
}
