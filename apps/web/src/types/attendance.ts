// Shared TypeScript interfaces matching Phase 3 attendance endpoints and reports.

import type { EnrolmentStatus } from './academic'
import type { ConsentSummaryResponse } from './people'

export type AttendanceStatus = 'PRESENT' | 'ABSENT' | 'LATE' | 'HALF_DAY' | 'EXCUSED'

export type AttendanceCaptureMode = 'ROSTER' | 'CARD_SCAN'

export type AttendanceConsentState = 'GRANTED' | 'CONSENT_PENDING'

export type AttendanceSessionStatus = 'OPEN' | 'SUBMITTED' | 'LOCKED'

export type AttendanceMarkingStatus = 'MARKED' | 'NOT_MARKED'

export interface AttendanceSummaryCounts {
  total_students: number
  marked_count: number
  not_marked_count: number
  present_count: number
  absent_count: number
  late_count: number
  half_day_count: number
  excused_count: number
  consent_pending_count: number
}

export interface AttendanceEntryItem {
  marking_status: AttendanceMarkingStatus
  record_id: string | null
  student_id: string
  enrolment_id: string
  full_name: string
  admission_number: string
  student_card_code: string
  roll_number: number | null
  enrolment_status: EnrolmentStatus
  status: AttendanceStatus | null
  capture_mode: AttendanceCaptureMode | null
  consent_state: AttendanceConsentState
  attendance_card_granted: boolean
  remarks: string | null
  late_mark_reason: string | null
  marked_by_id: string | null
  marked_at: string | null
  corrected_by_id: string | null
  corrected_at: string | null
  correction_reason: string | null
  version: number | null
}

export interface SectionAttendanceResponse {
  session_id: string | null
  school_id: string
  academic_year_id: string
  academic_year_name: string
  section_id: string
  section_name: string
  class_id: string
  class_name: string
  grade_level: number
  attendance_date: string
  session_status: AttendanceSessionStatus
  session_version: number
  past_teacher_cutoff: boolean
  teacher_edit_deadline_at: string
  summary: AttendanceSummaryCounts
  entries: AttendanceEntryItem[]
  total: number
  limit: number
  offset: number
}

export interface AttendanceRecordResponse {
  id: string
  school_id: string
  session_id: string
  section_id: string
  student_id: string
  attendance_date: string
  status: AttendanceStatus
  capture_mode: AttendanceCaptureMode
  consent_state: AttendanceConsentState
  remarks: string | null
  late_mark_reason: string | null
  marked_by_id: string
  marked_at: string
  corrected_by_id: string | null
  corrected_at: string | null
  correction_reason: string | null
  version: number
  session_status: AttendanceSessionStatus
  session_version: number
  idempotent_replay: boolean
}

export interface AttendanceSessionActionResponse {
  session_id: string
  school_id: string
  section_id: string
  attendance_date: string
  status: AttendanceSessionStatus
  version: number
  locked_by_id: string | null
  locked_at: string | null
  submitted_by_id: string | null
  submitted_at: string | null
  teacher_edit_deadline_at: string | null
}

export interface DailyReportSectionItem {
  section_id: string
  section_name: string
  class_id: string
  class_name: string
  grade_level: number
  academic_year_id: string
  academic_year_name: string
  session_id: string | null
  session_status: AttendanceSessionStatus | null
  summary: AttendanceSummaryCounts
}

export interface DailyAttendanceReportResponse {
  school_id: string
  attendance_date: string
  totals: AttendanceSummaryCounts
  items: DailyReportSectionItem[]
  total: number
  limit: number
  offset: number
}

export interface RosterEntryInput {
  student_id: string
  status: AttendanceStatus
  remarks?: string | null
}

export interface RosterSavePayload {
  attendance_date: string
  submit: boolean
  client_request_id?: string | null
  reason?: string | null
  entries: RosterEntryInput[]
}

export interface CardScanPayload {
  student_card_code: string
  attendance_date?: string | null
  status?: 'PRESENT' | 'LATE'
  reason?: string | null
}

export interface CorrectAttendancePayload {
  status: AttendanceStatus
  remarks?: string | null
  correction_reason: string
  expected_version?: number | null
}

export type ParentChildConsentReference = ConsentSummaryResponse
