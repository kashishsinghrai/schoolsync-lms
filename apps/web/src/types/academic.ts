// TypeScript definitions matching FastAPI academic setup and school directory schemas.

export type TeacherAssignmentRole = 'CLASS_TEACHER' | 'CO_TEACHER'

export type EnrolmentStatus = 'ACTIVE' | 'TRANSFERRED' | 'WITHDRAWN'

export interface SchoolTimezoneResponse {
  school_id: string
  timezone: string
}

export interface UpdateSchoolTimezonePayload {
  timezone: string
}

export interface AcademicYear {
  id: string
  school_id: string
  name: string
  start_date: string
  end_date: string
  is_current: boolean
  created_at: string
  updated_at: string
}

export interface AcademicYearListResponse {
  items: AcademicYear[]
  total: number
  limit: number
  offset: number
}

export interface CreateAcademicYearPayload {
  name: string
  start_date: string
  end_date: string
  is_current?: boolean
}

export interface SchoolClass {
  id: string
  school_id: string
  name: string
  grade_level: number
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface SchoolClassListResponse {
  items: SchoolClass[]
  total: number
  limit: number
  offset: number
}

export interface CreateClassPayload {
  name: string
  grade_level: number
}

export interface UpdateClassPayload {
  name?: string
  grade_level?: number
  is_active?: boolean
}

export interface SchoolSection {
  id: string
  school_id: string
  academic_year_id: string
  academic_year_name: string
  class_id: string
  class_name: string
  grade_level: number
  name: string
  room_label: string | null
  capacity: number | null
  is_active: boolean
  class_teacher_names: string[]
  active_student_count: number
  created_at: string
  updated_at: string
}

export interface SectionListResponse {
  items: SchoolSection[]
  total: number
  limit: number
  offset: number
}

export interface CreateSectionPayload {
  academic_year_id: string
  class_id: string
  name: string
  room_label?: string | null
  capacity?: number | null
}

export interface UpdateSectionPayload {
  name?: string
  room_label?: string | null
  capacity?: number | null
  is_active?: boolean
}

export interface TeacherAssignment {
  id: string
  school_id: string
  section_id: string
  teacher_id: string
  teacher_full_name: string
  teacher_email: string | null
  assignment_role: TeacherAssignmentRole
  is_active: boolean
  assigned_by_id: string
  assigned_at: string
  unassigned_at: string | null
}

export interface TeacherAssignmentListResponse {
  section_id: string
  items: TeacherAssignment[]
  total: number
  limit: number
  offset: number
}

export interface AssignTeacherPayload {
  teacher_id: string
  assignment_role: TeacherAssignmentRole
}

export interface SectionEnrolment {
  id: string
  school_id: string
  academic_year_id: string
  section_id: string
  student_id: string
  student_full_name: string
  admission_number: string
  student_card_code: string
  roll_number: number | null
  status: EnrolmentStatus
  start_date: string
  end_date: string | null
  enrolled_by_id: string
  enrolled_at: string
  ended_at: string | null
  created_at: string
  updated_at: string
}

export interface SectionEnrolmentListResponse {
  section_id: string
  effective_date: string | null
  items: SectionEnrolment[]
  total: number
  limit: number
  offset: number
}

export interface EnrolStudentPayload {
  student_id: string
  start_date?: string | null
  roll_number?: number | null
}

export interface TransferEnrolmentPayload {
  target_section_id: string
  effective_date?: string | null
  roll_number?: number | null
}

export interface TransferEnrolmentResponse {
  previous_enrolment: SectionEnrolment
  new_enrolment: SectionEnrolment
}

export interface WithdrawEnrolmentPayload {
  effective_date?: string | null
}

export interface TeacherSectionAssignmentBrief {
  assignment_id: string
  section_id: string
  section_name: string
  class_id: string
  class_name: string
  grade_level: number
  academic_year_id: string
  academic_year_name: string
  assignment_role: TeacherAssignmentRole
}

export interface TeacherDirectoryItem {
  id: string
  school_id: string
  full_name: string
  email: string | null
  phone: string | null
  is_active: boolean
  activated: boolean
  activated_at: string | null
  last_login_at: string | null
  active_section_count: number
  assigned_sections: TeacherSectionAssignmentBrief[]
  created_at: string
  updated_at: string
}

export interface TeacherDirectoryListResponse {
  items: TeacherDirectoryItem[]
  total: number
  limit: number
  offset: number
}

export interface StudentCurrentEnrolmentBrief {
  enrolment_id: string
  academic_year_id: string
  academic_year_name: string
  section_id: string
  section_name: string
  class_id: string
  class_name: string
  grade_level: number
  roll_number: number | null
  start_date: string
}

export interface StudentDirectoryItem {
  id: string
  school_id: string
  full_name: string
  admission_number: string
  student_card_code: string
  grade_level: number | null
  email: string | null
  phone: string | null
  is_active: boolean
  activated: boolean
  activated_at: string | null
  active_parent_count: number
  data_processing_granted: boolean
  data_processing_revoked: boolean
  attendance_card_granted: boolean
  attendance_card_revoked: boolean
  current_enrolment: StudentCurrentEnrolmentBrief | null
  created_at: string
  updated_at: string
}

export interface StudentDirectoryListResponse {
  items: StudentDirectoryItem[]
  total: number
  limit: number
  offset: number
}
