// TypeScript contracts matching FastAPI subjects, calendar events, and syllabus shift endpoints.

export type CalendarEventType = 'HOLIDAY' | 'PTM' | 'TEACHER_LEAVE' | 'EXAM_DAY'

export interface SubjectItem {
  id: string
  school_id: string
  code: string
  name: string
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface SubjectListResponse {
  items: SubjectItem[]
  total: number
  limit: number
  offset: number
}

export interface CreateSubjectPayload {
  code: string
  name: string
}

export interface UpdateSubjectPayload {
  code?: string
  name?: string
  is_active?: boolean
}

export interface SectionSubjectItem {
  id: string
  school_id: string
  academic_year_id: string
  section_id: string
  subject_id: string
  subject_code: string
  subject_name: string
  teacher_id: string | null
  teacher_name: string | null
  weekly_periods: number
  is_active: boolean
  updated_at: string
}

export interface SectionSubjectListResponse {
  section_id: string
  items: SectionSubjectItem[]
  total: number
  limit: number
  offset: number
}

export interface UpsertSectionSubjectPayload {
  subject_id: string
  teacher_id: string | null
  weekly_periods: number
  is_active?: boolean
}

export interface CalendarEventItem {
  id: string
  school_id: string
  academic_year_id: string
  event_date: string
  event_type: CalendarEventType
  title: string
  section_id: string | null
  section_label: string | null
  teacher_id: string | null
  teacher_name: string | null
  affects_syllabus: boolean
  created_at: string
}

export interface CalendarEventListResponse {
  items: CalendarEventItem[]
  total: number
  limit: number
  offset: number
}

export interface CreateCalendarEventPayload {
  academic_year_id: string
  event_date: string
  event_type: CalendarEventType
  title: string
  section_id?: string | null
  teacher_id?: string | null
  affects_syllabus: boolean
}

export interface SyllabusShiftPreviewItem {
  chapter_id: string
  academic_year_id: string
  section_id: string
  class_name: string
  section_name: string
  subject_id: string
  subject_name: string
  teacher_name: string | null
  term_label: string
  sequence_no: number
  chapter_title: string
  planned_end_date: string
  shifted_end_date: string | null
  preview_shifted_end_date: string
  pending_shift_days: number
  approved_shift_days: number
  substitute_requested: boolean
  parent_notified_at: string | null
  trigger_events: string[]
}

export interface SyllabusShiftPreviewListResponse {
  items: SyllabusShiftPreviewItem[]
  total: number
  limit: number
  offset: number
}

export interface CalendarEventCreateResponse {
  event: CalendarEventItem
  affected_shifts: SyllabusShiftPreviewItem[]
}

export interface ApproveSyllabusShiftsPayload {
  chapter_ids: string[]
  request_substitute: boolean
}

export interface ApproveSyllabusShiftsResponse {
  approved_count: number
  items: SyllabusShiftPreviewItem[]
}
