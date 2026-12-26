// Typed School Admin API client for timezone, academic years, classes, sections, and rosters.

import type {
  AcademicYear,
  AcademicYearListResponse,
  AssignTeacherPayload,
  CreateAcademicYearPayload,
  CreateClassPayload,
  CreateSectionPayload,
  EnrolmentStatus,
  EnrolStudentPayload,
  SchoolClass,
  SchoolClassListResponse,
  SchoolSection,
  SchoolTimezoneResponse,
  SectionEnrolment,
  SectionEnrolmentListResponse,
  SectionListResponse,
  TeacherAssignment,
  TeacherAssignmentListResponse,
  TransferEnrolmentPayload,
  TransferEnrolmentResponse,
  UpdateClassPayload,
  UpdateSchoolTimezonePayload,
  UpdateSectionPayload,
  WithdrawEnrolmentPayload,
} from '../types/academic'
import { apiRequest } from './client'

export function fetchSchoolTimezone(signal?: AbortSignal): Promise<SchoolTimezoneResponse> {
  return apiRequest<SchoolTimezoneResponse>('/api/v1/school/settings/timezone', {
    method: 'GET',
    auth: true,
    signal,
  })
}

export function updateSchoolTimezone(
  payload: UpdateSchoolTimezonePayload,
): Promise<SchoolTimezoneResponse> {
  return apiRequest<SchoolTimezoneResponse>('/api/v1/school/settings/timezone', {
    method: 'PATCH',
    body: payload,
    auth: true,
  })
}

export function fetchAcademicYears(params: {
  isCurrent?: boolean | null
  limit?: number
  offset?: number
  signal?: AbortSignal
} = {}): Promise<AcademicYearListResponse> {
  const search = new URLSearchParams()
  if (params.isCurrent !== undefined && params.isCurrent !== null) {
    search.set('is_current', String(params.isCurrent))
  }
  search.set('limit', String(params.limit ?? 50))
  search.set('offset', String(params.offset ?? 0))

  return apiRequest<AcademicYearListResponse>(
    `/api/v1/school/academic-years?${search.toString()}`,
    {
      method: 'GET',
      auth: true,
      signal: params.signal,
    },
  )
}

export function createAcademicYear(
  payload: CreateAcademicYearPayload,
): Promise<AcademicYear> {
  return apiRequest<AcademicYear>('/api/v1/school/academic-years', {
    method: 'POST',
    body: payload,
    auth: true,
  })
}

export function setCurrentAcademicYear(yearId: string): Promise<AcademicYear> {
  return apiRequest<AcademicYear>(
    `/api/v1/school/academic-years/${encodeURIComponent(yearId)}/set-current`,
    {
      method: 'POST',
      auth: true,
    },
  )
}

export function fetchSchoolClasses(params: {
  isActive?: boolean | null
  gradeLevel?: number | null
  limit?: number
  offset?: number
  signal?: AbortSignal
} = {}): Promise<SchoolClassListResponse> {
  const search = new URLSearchParams()
  if (params.isActive !== undefined && params.isActive !== null) {
    search.set('is_active', String(params.isActive))
  }
  if (params.gradeLevel !== undefined && params.gradeLevel !== null) {
    search.set('grade_level', String(params.gradeLevel))
  }
  search.set('limit', String(params.limit ?? 50))
  search.set('offset', String(params.offset ?? 0))

  return apiRequest<SchoolClassListResponse>(`/api/v1/school/classes?${search.toString()}`, {
    method: 'GET',
    auth: true,
    signal: params.signal,
  })
}

export function createSchoolClass(payload: CreateClassPayload): Promise<SchoolClass> {
  return apiRequest<SchoolClass>('/api/v1/school/classes', {
    method: 'POST',
    body: payload,
    auth: true,
  })
}

export function updateSchoolClass(
  classId: string,
  payload: UpdateClassPayload,
): Promise<SchoolClass> {
  return apiRequest<SchoolClass>(`/api/v1/school/classes/${encodeURIComponent(classId)}`, {
    method: 'PATCH',
    body: payload,
    auth: true,
  })
}

export function fetchSections(params: {
  academicYearId?: string | null
  classId?: string | null
  isActive?: boolean | null
  limit?: number
  offset?: number
  signal?: AbortSignal
} = {}): Promise<SectionListResponse> {
  const search = new URLSearchParams()
  if (params.academicYearId) {
    search.set('academic_year_id', params.academicYearId)
  }
  if (params.classId) {
    search.set('class_id', params.classId)
  }
  if (params.isActive !== undefined && params.isActive !== null) {
    search.set('is_active', String(params.isActive))
  }
  search.set('limit', String(params.limit ?? 100))
  search.set('offset', String(params.offset ?? 0))

  return apiRequest<SectionListResponse>(`/api/v1/school/sections?${search.toString()}`, {
    method: 'GET',
    auth: true,
    signal: params.signal,
  })
}

export function createSection(payload: CreateSectionPayload): Promise<SchoolSection> {
  return apiRequest<SchoolSection>('/api/v1/school/sections', {
    method: 'POST',
    body: payload,
    auth: true,
  })
}

export function updateSection(
  sectionId: string,
  payload: UpdateSectionPayload,
): Promise<SchoolSection> {
  return apiRequest<SchoolSection>(
    `/api/v1/school/sections/${encodeURIComponent(sectionId)}`,
    {
      method: 'PATCH',
      body: payload,
      auth: true,
    },
  )
}

export function fetchSectionTeachers(params: {
  sectionId: string
  isActive?: boolean | null
  limit?: number
  offset?: number
  signal?: AbortSignal
}): Promise<TeacherAssignmentListResponse> {
  const search = new URLSearchParams()
  if (params.isActive !== undefined && params.isActive !== null) {
    search.set('is_active', String(params.isActive))
  }
  search.set('limit', String(params.limit ?? 50))
  search.set('offset', String(params.offset ?? 0))

  return apiRequest<TeacherAssignmentListResponse>(
    `/api/v1/school/sections/${encodeURIComponent(params.sectionId)}/teachers?${search.toString()}`,
    {
      method: 'GET',
      auth: true,
      signal: params.signal,
    },
  )
}

export function assignTeacherToSection(
  sectionId: string,
  payload: AssignTeacherPayload,
): Promise<TeacherAssignment> {
  return apiRequest<TeacherAssignment>(
    `/api/v1/school/sections/${encodeURIComponent(sectionId)}/teachers`,
    {
      method: 'POST',
      body: payload,
      auth: true,
    },
  )
}

export function unassignTeacherFromSection(
  sectionId: string,
  teacherId: string,
): Promise<TeacherAssignment> {
  return apiRequest<TeacherAssignment>(
    `/api/v1/school/sections/${encodeURIComponent(sectionId)}/teachers/${encodeURIComponent(teacherId)}/unassign`,
    {
      method: 'POST',
      auth: true,
    },
  )
}

export function fetchSectionEnrolments(params: {
  sectionId: string
  effectiveDate?: string | null
  status?: EnrolmentStatus | null
  limit?: number
  offset?: number
  signal?: AbortSignal
}): Promise<SectionEnrolmentListResponse> {
  const search = new URLSearchParams()
  if (params.effectiveDate) {
    search.set('effective_date', params.effectiveDate)
  }
  if (params.status) {
    search.set('status', params.status)
  }
  search.set('limit', String(params.limit ?? 20))
  search.set('offset', String(params.offset ?? 0))

  return apiRequest<SectionEnrolmentListResponse>(
    `/api/v1/school/sections/${encodeURIComponent(params.sectionId)}/enrolments?${search.toString()}`,
    {
      method: 'GET',
      auth: true,
      signal: params.signal,
    },
  )
}

export function enrolStudentInSection(
  sectionId: string,
  payload: EnrolStudentPayload,
): Promise<SectionEnrolment> {
  return apiRequest<SectionEnrolment>(
    `/api/v1/school/sections/${encodeURIComponent(sectionId)}/enrolments`,
    {
      method: 'POST',
      body: payload,
      auth: true,
    },
  )
}

export function transferStudentEnrolment(
  enrolmentId: string,
  payload: TransferEnrolmentPayload,
): Promise<TransferEnrolmentResponse> {
  return apiRequest<TransferEnrolmentResponse>(
    `/api/v1/school/enrolments/${encodeURIComponent(enrolmentId)}/transfer`,
    {
      method: 'POST',
      body: payload,
      auth: true,
    },
  )
}

export function withdrawStudentEnrolment(
  enrolmentId: string,
  payload?: WithdrawEnrolmentPayload,
): Promise<SectionEnrolment> {
  return apiRequest<SectionEnrolment>(
    `/api/v1/school/enrolments/${encodeURIComponent(enrolmentId)}/withdraw`,
    {
      method: 'POST',
      body: payload ?? {},
      auth: true,
    },
  )
}
