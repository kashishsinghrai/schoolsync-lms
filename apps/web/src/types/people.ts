// Domain contracts matching School Admin directory, onboarding, consent, and audit APIs.

export type {
  StudentCurrentEnrolmentBrief,
  StudentDirectoryItem,
  StudentDirectoryListResponse,
  TeacherDirectoryItem,
  TeacherDirectoryListResponse,
  TeacherSectionAssignmentBrief,
} from './academic'

export type InviteStatus = 'PENDING' | 'ACCEPTED' | 'EXPIRED' | 'REVOKED'
export type InviteRole = 'SCHOOL_ADMIN' | 'TEACHER' | 'PARENT' | 'STUDENT'
export type RelationshipType = 'MOTHER' | 'FATHER' | 'GUARDIAN' | 'OTHER'
export type LinkStatus = 'ACTIVE' | 'REVOKED'
export type ConsentType = 'DATA_PROCESSING' | 'ATTENDANCE_CARD' | 'COMMUNICATIONS'
export type ConsentStatus = 'GRANTED' | 'REVOKED'
export type ConsentCaptureChannel = 'MOBILE_APP' | 'WEB_PORTAL' | 'ADMIN_OFFLINE_FORM'
export type PasswordResetChannel = 'EMAIL' | 'ADMIN_ASSISTED' | 'PARENT_ASSISTED'

export interface ParentLinkedChildBrief {
  link_id: string
  student_id: string
  full_name: string
  admission_number: string
  grade_level: number | null
  relationship_type: RelationshipType
}

export interface ParentDirectoryItem {
  id: string
  school_id: string
  full_name: string
  email: string | null
  phone: string | null
  is_active: boolean
  activated: boolean
  activated_at: string | null
  last_login_at: string | null
  linked_children_count: number
  linked_children: ParentLinkedChildBrief[]
  created_at: string
  updated_at: string
}

export interface ParentDirectoryListResponse {
  items: ParentDirectoryItem[]
  total: number
  limit: number
  offset: number
}

export interface InviteDirectoryItem {
  id: string
  school_id: string
  role: InviteRole
  target_user_id: string | null
  target_student_name: string | null
  target_admission_number: string | null
  email: string | null
  phone: string | null
  status: InviteStatus
  attempt_count: number
  max_attempts: number
  invited_by_id: string | null
  invited_by_name: string | null
  expires_at: string
  accepted_at: string | null
  revoked_at: string | null
  created_at: string
}

export interface InviteDirectoryListResponse {
  items: InviteDirectoryItem[]
  total: number
  limit: number
  offset: number
}

export interface CreateInvitePayload {
  role: InviteRole
  full_name: string
  email: string
  phone?: string | null
  admission_number?: string | null
  grade_level?: number | null
}

export interface CreateInviteResponse {
  invite_id: string
  school_id: string
  role: InviteRole
  target_user_id: string | null
  student_card_code: string | null
  expires_at: string
  email_dispatched: boolean
}

export interface ProvisionStudentPayload {
  full_name: string
  admission_number: string
  grade_level?: number | null
  email?: string | null
  phone?: string | null
}

export interface ProvisionStudentResponse {
  student_id: string
  school_id: string
  full_name: string
  admission_number: string
  student_card_code: string
  grade_level: number | null
  activated: boolean
  activation_code: string
  activation_expires_at: string
}

export interface ReissueActivationCodeResponse {
  student_id: string
  activation_code: string
  activation_expires_at: string
  revoked_previous_codes: number
}

export interface UpdateContactProfilePayload {
  full_name?: string
  email?: string | null
  phone?: string | null
  is_active?: boolean
}

export interface UpdateStudentProfilePayload {
  full_name?: string
  grade_level?: number | null
  email?: string | null
  phone?: string | null
  is_active?: boolean
}

export interface LinkParentPayload {
  parent_id: string
  relationship_type: RelationshipType
}

export interface ParentLinkSummary {
  link_id: string
  school_id: string
  student_id: string
  parent_id: string
  parent_full_name: string
  parent_email: string | null
  parent_phone: string | null
  relationship_type: RelationshipType
  status: LinkStatus
  verified_by_id: string | null
  created_at: string
  updated_at: string
}

export interface StudentParentLinksResponse {
  student_id: string
  links: ParentLinkSummary[]
}

export interface AdminOfflineConsentPayload {
  parent_id: string
  consent_type: ConsentType
  status: ConsentStatus
  consent_version: string
  notes: string
}

export interface ConsentSummaryResponse {
  data_processing_granted: boolean
  attendance_card_granted: boolean
  communications_granted: boolean
  has_active_parent_link: boolean
  any_parent_revoked_data_processing: boolean
  any_parent_revoked_attendance_card: boolean
}

export interface ConsentRecordResponse {
  id: string
  school_id: string
  parent_id: string
  student_id: string
  consent_type: ConsentType
  consent_version: string
  status: ConsentStatus
  captured_via: ConsentCaptureChannel
  recorded_by_id: string
  notes: string | null
  created_at: string
}

export interface ConsentWriteResponse {
  record: ConsentRecordResponse
  summary: ConsentSummaryResponse
}

export interface ConsentHistoryResponse {
  student_id: string
  summary: ConsentSummaryResponse
  records: ConsentRecordResponse[]
}

export interface AssistedResetIssueResponse {
  student_id: string
  reset_code: string
  expires_at: string
  revoked_sessions: number
  delivery_channel: PasswordResetChannel
}

export interface SchoolAuditLogItem {
  id: string
  school_id: string
  actor_user_id: string | null
  actor_role: string | null
  action: string
  entity_type: string
  entity_id: string | null
  student_name: string | null
  parent_name: string | null
  request_id: string | null
  ip_address: string | null
  before_state: Record<string, unknown> | null
  after_state: Record<string, unknown> | null
  created_at: string
}

export interface SchoolAuditLogListResponse {
  items: SchoolAuditLogItem[]
  total: number
  limit: number
  offset: number
}
