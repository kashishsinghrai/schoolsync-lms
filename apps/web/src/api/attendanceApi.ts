// Typed School Admin API client for daily attendance reports, roster marking, overrides, and locks.

import type {
  AttendanceRecordResponse,
  AttendanceSessionActionResponse,
  CardScanPayload,
  CorrectAttendancePayload,
  DailyAttendanceReportResponse,
  RosterSavePayload,
  SectionAttendanceResponse,
} from '../types/attendance'
import { apiRequest } from './client'

export function fetchDailyAttendanceReport(
  params: {
    attendanceDate?: string
    academicYearId?: string
    classId?: string
    limit?: number
    offset?: number
    signal?: AbortSignal
  } = {},
): Promise<DailyAttendanceReportResponse> {
  const search = new URLSearchParams()
  if (params.attendanceDate?.trim()) {
    search.set('attendance_date', params.attendanceDate.trim())
  }
  if (params.academicYearId?.trim()) {
    search.set('academic_year_id', params.academicYearId.trim())
  }
  if (params.classId?.trim()) {
    search.set('class_id', params.classId.trim())
  }
  search.set('limit', String(params.limit ?? 20))
  search.set('offset', String(params.offset ?? 0))

  return apiRequest<DailyAttendanceReportResponse>(
    `/api/v1/school/attendance/reports/daily?${search.toString()}`,
    {
      method: 'GET',
      auth: true,
      signal: params.signal,
    },
  )
}

export function fetchSectionAttendance(
  sectionId: string,
  params: {
    attendanceDate?: string
    limit?: number
    offset?: number
    signal?: AbortSignal
  } = {},
): Promise<SectionAttendanceResponse> {
  const search = new URLSearchParams()
  if (params.attendanceDate?.trim()) {
    search.set('attendance_date', params.attendanceDate.trim())
  }
  search.set('limit', String(params.limit ?? 200))
  search.set('offset', String(params.offset ?? 0))

  return apiRequest<SectionAttendanceResponse>(
    `/api/v1/school/sections/${sectionId}/attendance?${search.toString()}`,
    {
      method: 'GET',
      auth: true,
      signal: params.signal,
    },
  )
}

export function saveSectionRosterAttendance(
  sectionId: string,
  payload: RosterSavePayload,
  params: { limit?: number; offset?: number } = {},
): Promise<SectionAttendanceResponse> {
  const search = new URLSearchParams()
  search.set('limit', String(params.limit ?? 200))
  search.set('offset', String(params.offset ?? 0))

  return apiRequest<SectionAttendanceResponse>(
    `/api/v1/school/sections/${sectionId}/attendance/roster?${search.toString()}`,
    {
      method: 'POST',
      body: payload,
      auth: true,
    },
  )
}

export function scanSectionCardAttendance(
  sectionId: string,
  payload: CardScanPayload,
): Promise<AttendanceRecordResponse> {
  return apiRequest<AttendanceRecordResponse>(
    `/api/v1/school/sections/${sectionId}/attendance/card-scan`,
    {
      method: 'POST',
      body: payload,
      auth: true,
    },
  )
}

export function correctAttendanceRecord(
  recordId: string,
  payload: CorrectAttendancePayload,
): Promise<AttendanceRecordResponse> {
  return apiRequest<AttendanceRecordResponse>(`/api/v1/school/attendance/records/${recordId}`, {
    method: 'PATCH',
    body: payload,
    auth: true,
  })
}

export function lockAttendanceSession(
  sessionId: string,
): Promise<AttendanceSessionActionResponse> {
  return apiRequest<AttendanceSessionActionResponse>(
    `/api/v1/school/attendance/sessions/${sessionId}/lock`,
    {
      method: 'POST',
      auth: true,
    },
  )
}

export function unlockAttendanceSession(
  sessionId: string,
): Promise<AttendanceSessionActionResponse> {
  return apiRequest<AttendanceSessionActionResponse>(
    `/api/v1/school/attendance/sessions/${sessionId}/unlock`,
    {
      method: 'POST',
      auth: true,
    },
  )
}
