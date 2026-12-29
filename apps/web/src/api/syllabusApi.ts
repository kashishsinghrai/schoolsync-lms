// Typed School Admin API helpers for subjects, section mappings, calendar, and shifts.

import type {
  ApproveSyllabusShiftsPayload,
  ApproveSyllabusShiftsResponse,
  CalendarEventCreateResponse,
  CalendarEventListResponse,
  CreateCalendarEventPayload,
  CreateSubjectPayload,
  SectionSubjectItem,
  SectionSubjectListResponse,
  SubjectItem,
  SubjectListResponse,
  SyllabusShiftPreviewListResponse,
  UpdateSubjectPayload,
  UpsertSectionSubjectPayload,
} from '../types/syllabus'
import { apiRequest } from './client'

export function fetchSubjects(params: {
  includeInactive?: boolean
  search?: string
  limit?: number
  offset?: number
  signal?: AbortSignal
} = {}): Promise<SubjectListResponse> {
  const search = new URLSearchParams()
  if (params.includeInactive) {
    search.set('include_inactive', 'true')
  }
  if (params.search && params.search.trim()) {
    search.set('search', params.search.trim())
  }
  search.set('limit', String(params.limit ?? 50))
  search.set('offset', String(params.offset ?? 0))
  return apiRequest<SubjectListResponse>(`/api/v1/school/subjects?${search.toString()}`, {
    method: 'GET',
    auth: true,
    signal: params.signal,
  })
}

export function createSubject(payload: CreateSubjectPayload): Promise<SubjectItem> {
  return apiRequest<SubjectItem>('/api/v1/school/subjects', {
    method: 'POST',
    body: payload,
    auth: true,
  })
}

export function updateSubject(
  subjectId: string,
  payload: UpdateSubjectPayload,
): Promise<SubjectItem> {
  return apiRequest<SubjectItem>(`/api/v1/school/subjects/${subjectId}`, {
    method: 'PATCH',
    body: payload,
    auth: true,
  })
}

export function fetchSectionSubjects(params: {
  sectionId: string
  includeInactive?: boolean
  limit?: number
  offset?: number
  signal?: AbortSignal
}): Promise<SectionSubjectListResponse> {
  const search = new URLSearchParams()
  if (params.includeInactive) {
    search.set('include_inactive', 'true')
  }
  search.set('limit', String(params.limit ?? 50))
  search.set('offset', String(params.offset ?? 0))
  return apiRequest<SectionSubjectListResponse>(
    `/api/v1/school/sections/${params.sectionId}/subjects?${search.toString()}`,
    {
      method: 'GET',
      auth: true,
      signal: params.signal,
    },
  )
}

export function upsertSectionSubject(
  sectionId: string,
  payload: UpsertSectionSubjectPayload,
): Promise<SectionSubjectItem> {
  return apiRequest<SectionSubjectItem>(`/api/v1/school/sections/${sectionId}/subjects`, {
    method: 'PUT',
    body: payload,
    auth: true,
  })
}

export function fetchCalendarEvents(params: {
  academicYearId?: string | null
  sectionId?: string | null
  fromDate?: string | null
  toDate?: string | null
  limit?: number
  offset?: number
  signal?: AbortSignal
} = {}): Promise<CalendarEventListResponse> {
  const search = new URLSearchParams()
  if (params.academicYearId) {
    search.set('academic_year_id', params.academicYearId)
  }
  if (params.sectionId) {
    search.set('section_id', params.sectionId)
  }
  if (params.fromDate) {
    search.set('from_date', params.fromDate)
  }
  if (params.toDate) {
    search.set('to_date', params.toDate)
  }
  search.set('limit', String(params.limit ?? 30))
  search.set('offset', String(params.offset ?? 0))
  return apiRequest<CalendarEventListResponse>(
    `/api/v1/school/calendar/events?${search.toString()}`,
    {
      method: 'GET',
      auth: true,
      signal: params.signal,
    },
  )
}

export function createCalendarEvent(
  payload: CreateCalendarEventPayload,
): Promise<CalendarEventCreateResponse> {
  return apiRequest<CalendarEventCreateResponse>('/api/v1/school/calendar/events', {
    method: 'POST',
    body: payload,
    auth: true,
  })
}

export function deleteCalendarEvent(eventId: string): Promise<{ deleted: boolean }> {
  return apiRequest<{ deleted: boolean }>(`/api/v1/school/calendar/events/${eventId}`, {
    method: 'DELETE',
    auth: true,
  })
}

export function fetchSyllabusShiftPreviews(params: {
  academicYearId?: string | null
  sectionId?: string | null
  includeApproved?: boolean
  limit?: number
  offset?: number
  signal?: AbortSignal
} = {}): Promise<SyllabusShiftPreviewListResponse> {
  const search = new URLSearchParams()
  if (params.academicYearId) {
    search.set('academic_year_id', params.academicYearId)
  }
  if (params.sectionId) {
    search.set('section_id', params.sectionId)
  }
  if (params.includeApproved) {
    search.set('include_approved', 'true')
  }
  search.set('limit', String(params.limit ?? 30))
  search.set('offset', String(params.offset ?? 0))
  return apiRequest<SyllabusShiftPreviewListResponse>(
    `/api/v1/school/syllabus/shifts/preview?${search.toString()}`,
    {
      method: 'GET',
      auth: true,
      signal: params.signal,
    },
  )
}

export function approveSyllabusShifts(
  payload: ApproveSyllabusShiftsPayload,
): Promise<ApproveSyllabusShiftsResponse> {
  return apiRequest<ApproveSyllabusShiftsResponse>('/api/v1/school/syllabus/shifts/approve', {
    method: 'POST',
    body: payload,
    auth: true,
  })
}
