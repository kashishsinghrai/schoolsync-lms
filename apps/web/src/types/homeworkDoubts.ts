// TypeScript contracts for School Admin homework oversight and student doubt monitoring.

export type HomeworkStatus = 'DRAFT' | 'PUBLISHED' | 'CLOSED'

export type DoubtStatus = 'OPEN' | 'ANSWERED' | 'RESOLVED'

export interface AttachmentDescriptor {
  storage_key: string
  mime_type: string
  filename: string
  download_path: string
}

export interface SchoolHomeworkItem {
  id: string
  school_id: string
  section_id: string
  class_name: string
  section_name: string
  subject_id: string
  subject_name: string
  topic_id: string | null
  topic_title: string | null
  title: string
  instructions: string
  due_at: string
  max_marks: number | null
  status: HomeworkStatus
  attachments: AttachmentDescriptor[]
  created_by_id: string
  created_by_name: string
  submitted_count: number
  graded_count: number
  total_enrolled: number
  created_at: string
  updated_at: string
}

export interface SchoolHomeworkSummary {
  total_assignments: number
  published_assignments: number
  draft_assignments: number
  closed_assignments: number
  total_submissions: number
  graded_submissions: number
}

export interface SchoolHomeworkOverviewResponse {
  summary: SchoolHomeworkSummary
  items: SchoolHomeworkItem[]
  total: number
  limit: number
  offset: number
}

export interface SchoolAdminDoubtItem {
  id: string
  section_id: string
  class_name: string
  section_name: string
  subject_id: string
  subject_name: string
  student_id: string
  student_name: string
  assigned_teacher_id: string | null
  assigned_teacher_name: string | null
  title: string
  status: DoubtStatus
  message_count: number
  last_message_at: string | null
  resolved_at: string | null
  created_at: string
  updated_at: string
}

export interface SchoolDoubtSummary {
  total_threads: number
  open_threads: number
  answered_threads: number
  resolved_threads: number
  open_over_24h: number
}

export interface SchoolAdminDoubtListResponse {
  summary: SchoolDoubtSummary
  items: SchoolAdminDoubtItem[]
  total: number
  limit: number
  offset: number
}
