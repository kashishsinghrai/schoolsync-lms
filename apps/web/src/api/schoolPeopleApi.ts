// Typed School Admin API calls for provisioning, invites, parent links, consents, and audit logs.

import type {
  AdminOfflineConsentPayload,
  AssistedResetIssueResponse,
  ConsentHistoryResponse,
  ConsentWriteResponse,
  CreateInvitePayload,
  CreateInviteResponse,
  LinkParentPayload,
  ParentDirectoryItem,
  ParentLinkSummary,
  ProvisionStudentPayload,
  ProvisionStudentResponse,
  ReissueActivationCodeResponse,
  SchoolAuditLogListResponse,
  StudentDirectoryItem,
  StudentParentLinksResponse,
  TeacherDirectoryItem,
  UpdateContactProfilePayload,
  UpdateStudentProfilePayload,
} from '../types/people'
import { apiRequest } from './client'

export interface ListSchoolAuditLogsParams {
  limit?: number
  offset?: number
  action?: string | null
  entityType?: string | null
  fromDt?: string | null
  toDt?: string | null
  signal?: AbortSignal
}

export function createInvite(payload: CreateInvitePayload): Promise<CreateInviteResponse> {
  return apiRequest<CreateInviteResponse>('/api/v1/school/invites', {
    method: 'POST',
    auth: true,
    body: payload,
  })
}

export function provisionStudent(
  payload: ProvisionStudentPayload,
): Promise<ProvisionStudentResponse> {
  return apiRequest<ProvisionStudentResponse>('/api/v1/school/students', {
    method: 'POST',
    auth: true,
    body: payload,
  })
}

export function reissueStudentActivationCode(
  studentId: string,
): Promise<ReissueActivationCodeResponse> {
  return apiRequest<ReissueActivationCodeResponse>(
    `/api/v1/school/students/${studentId}/reissue-activation-code`,
    {
      method: 'POST',
      auth: true,
    },
  )
}

export function issueAssistedStudentReset(
  studentId: string,
): Promise<AssistedResetIssueResponse> {
  return apiRequest<AssistedResetIssueResponse>(
    `/api/v1/school/students/${studentId}/reset-password`,
    {
      method: 'POST',
      auth: true,
    },
  )
}

export function updateTeacherProfile(
  teacherId: string,
  payload: UpdateContactProfilePayload,
): Promise<TeacherDirectoryItem> {
  return apiRequest<TeacherDirectoryItem>(`/api/v1/school/teachers/${teacherId}`, {
    method: 'PATCH',
    auth: true,
    body: payload,
  })
}

export function updateParentProfile(
  parentId: string,
  payload: UpdateContactProfilePayload,
): Promise<ParentDirectoryItem> {
  return apiRequest<ParentDirectoryItem>(`/api/v1/school/parents/${parentId}`, {
    method: 'PATCH',
    auth: true,
    body: payload,
  })
}

export function updateStudentProfile(
  studentId: string,
  payload: UpdateStudentProfilePayload,
): Promise<StudentDirectoryItem> {
  return apiRequest<StudentDirectoryItem>(`/api/v1/school/students/${studentId}`, {
    method: 'PATCH',
    auth: true,
    body: payload,
  })
}

export function fetchStudentParentLinks(
  studentId: string,
  signal?: AbortSignal,
): Promise<StudentParentLinksResponse> {
  return apiRequest<StudentParentLinksResponse>(
    `/api/v1/school/students/${studentId}/parents`,
    {
      method: 'GET',
      auth: true,
      signal,
    },
  )
}

export function linkParentToStudent(
  studentId: string,
  payload: LinkParentPayload,
): Promise<ParentLinkSummary> {
  return apiRequest<ParentLinkSummary>(`/api/v1/school/students/${studentId}/parents`, {
    method: 'POST',
    auth: true,
    body: payload,
  })
}

export function revokeParentStudentLink(
  studentId: string,
  parentId: string,
): Promise<ParentLinkSummary> {
  return apiRequest<ParentLinkSummary>(
    `/api/v1/school/students/${studentId}/parents/${parentId}/revoke`,
    {
      method: 'POST',
      auth: true,
    },
  )
}

export function fetchStudentConsentHistory(
  studentId: string,
  signal?: AbortSignal,
): Promise<ConsentHistoryResponse> {
  return apiRequest<ConsentHistoryResponse>(
    `/api/v1/school/students/${studentId}/consents`,
    {
      method: 'GET',
      auth: true,
      signal,
    },
  )
}

export function recordOfflineConsent(
  studentId: string,
  payload: AdminOfflineConsentPayload,
): Promise<ConsentWriteResponse> {
  return apiRequest<ConsentWriteResponse>(
    `/api/v1/school/students/${studentId}/consents`,
    {
      method: 'POST',
      auth: true,
      body: payload,
    },
  )
}

export function fetchSchoolAuditLogs(
  params: ListSchoolAuditLogsParams = {},
): Promise<SchoolAuditLogListResponse> {
  const search = new URLSearchParams()
  search.set('limit', String(params.limit ?? 20))
  search.set('offset', String(params.offset ?? 0))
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
  return apiRequest<SchoolAuditLogListResponse>(
    `/api/v1/school/audit-logs?${search.toString()}`,
    {
      method: 'GET',
      auth: true,
      signal: params.signal,
    },
  )
}
