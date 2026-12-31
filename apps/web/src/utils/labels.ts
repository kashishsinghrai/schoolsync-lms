// Plain-language formatting helpers converting internal enum and action identifiers for users.

import type { BadgeVariant } from '../components/ui'
import type { EnrolmentStatus, TeacherAssignmentRole } from '../types/academic'
import type {
  AttendanceCaptureMode,
  AttendanceMarkingStatus,
  AttendanceSessionStatus,
  AttendanceStatus,
} from '../types/attendance'
import type { SchoolStatus, UserRole } from '../types/auth'
import type { CalendarEventType } from '../types/syllabus'
import type { DoubtStatus, HomeworkStatus } from '../types/homeworkDoubts'
import type {
  AssessmentType,
  PaperApprovalStatus,
  PublishStatus,
  QuestionDifficulty,
  QuestionType,
  ResultBand,
} from '../types/assessments'
import type {
  ConsentCaptureChannel,
  ConsentStatus,
  ConsentType,
  InviteStatus,
  RelationshipType,
} from '../types/people'
import type {
  ConcernCategory,
  ConcernStatus,
  FeeCategory,
  InvoiceStatus,
  PaymentMode,
  TrustSlaStatusTag,
} from '../types/trustOps'

const ROLE_LABELS: Record<UserRole, string> = {
  SUPER_ADMIN: 'Platform Admin',
  SCHOOL_ADMIN: 'School Admin',
  TEACHER: 'Teacher',
  PARENT: 'Parent',
  STUDENT: 'Student',
}

const ENROLMENT_STATUS_META: Record<
  EnrolmentStatus,
  { label: string; variant: BadgeVariant }
> = {
  ACTIVE: { label: 'Active', variant: 'success' },
  TRANSFERRED: { label: 'Transferred', variant: 'warning' },
  WITHDRAWN: { label: 'Withdrawn', variant: 'neutral' },
}

const ASSIGNMENT_ROLE_LABELS: Record<TeacherAssignmentRole, string> = {
  CLASS_TEACHER: 'Class Teacher',
  CO_TEACHER: 'Co-Teacher',
}

const SCHOOL_STATUS_META: Record<SchoolStatus, { label: string; variant: BadgeVariant }> = {
  PENDING_APPROVAL: { label: 'Pending review', variant: 'warning' },
  APPROVED: { label: 'Approved', variant: 'success' },
  REJECTED: { label: 'Rejected', variant: 'error' },
  SUSPENDED: { label: 'Suspended', variant: 'error' },
}

const AUDIT_ACTION_LABELS: Record<string, string> = {
  SCHOOL_REGISTERED: 'School registered',
  SCHOOL_EMAIL_VERIFIED: 'Admin email verified',
  SCHOOL_APPROVED: 'School approved',
  SCHOOL_REJECTED: 'School rejected',
  SCHOOL_SUSPENDED: 'School suspended',
  SCHOOL_REACTIVATED: 'School reactivated',
  USER_LOGIN: 'Account signed in',
  PLATFORM_LOGIN: 'Platform admin signed in',
  USER_LOGOUT: 'Signed out',
  USER_LOGOUT_ALL: 'Signed out on all devices',
  REFRESH_REUSE_DETECTED: 'Repeated session sign-in blocked',
  PASSWORD_RESET_REQUESTED: 'Password reset requested',
  PASSWORD_RESET_COMPLETED: 'Password updated',
  INVITE_CREATED: 'Invitation sent',
  INVITE_ACCEPTED: 'Invitation accepted',
  STUDENT_PROVISIONED: 'Student added',
  STUDENT_ACTIVATED: 'Student account activated',
  CONSENT_RECORDED: 'Guardian consent updated',
  STUDENT_CONSENT_ACCESS_SUSPENDED: 'Student access paused after consent change',
  TEACHER_PROFILE_UPDATED: 'Teacher profile updated',
  PARENT_PROFILE_UPDATED: 'Parent profile updated',
  STUDENT_PROFILE_UPDATED: 'Student profile updated',
  STUDENT_ACTIVATION_CODE_REISSUED: 'Activation code reissued',
  STUDENT_ACTIVATION_CODE_LOCKED: 'Activation code locked after failed tries',
  PARENT_STUDENT_LINKED: 'Parent linked to student',
  PARENT_STUDENT_LINK_REACTIVATED: 'Parent link reactivated',
  PARENT_STUDENT_LINK_REVOKED: 'Parent link revoked',
  PARENT_CONSENT_RECORDED: 'Consent decision recorded',
  ASSISTED_RESET_ISSUED: 'Assisted password reset code issued',
  ASSISTED_RESET_REDEEMED: 'Assisted password reset used',
  ASSISTED_RESET_CODE_LOCKED: 'Assisted reset code locked after failed tries',
  SCHOOL_TIMEZONE_UPDATED: 'School timezone updated',
  ACADEMIC_YEAR_CREATED: 'Academic year created',
  ACADEMIC_YEAR_SET_CURRENT: 'Current academic year changed',
  CLASS_CREATED: 'Class created',
  CLASS_UPDATED: 'Class updated',
  SECTION_CREATED: 'Section created',
  SECTION_UPDATED: 'Section updated',
  TEACHER_SECTION_ASSIGNED: 'Teacher assigned to section',
  TEACHER_SECTION_UNASSIGNED: 'Teacher unassigned from section',
  STUDENT_ENROLLED: 'Student enrolled in section',
  STUDENT_ENROLMENT_TRANSFERRED: 'Student transferred between sections',
  STUDENT_ENROLMENT_WITHDRAWN: 'Student withdrawn from section',
  ATTENDANCE_MARKED: 'Attendance marked',
  ATTENDANCE_ADMIN_LATE_MARK: 'Late attendance recorded by admin',
  ATTENDANCE_CORRECTED: 'Attendance corrected',
  ATTENDANCE_ADMIN_OVERRIDE: 'Attendance overridden by admin',
  ATTENDANCE_SESSION_SUBMITTED: 'Attendance saved for section',
  ATTENDANCE_SESSION_LOCKED: 'Attendance locked',
  ATTENDANCE_SESSION_UNLOCKED: 'Attendance unlocked',
  CARD_SCAN_BLOCKED_CONSENT: 'Card scan blocked (missing consent)',
  SUBJECT_CREATED: 'Subject added to school catalog',
  SUBJECT_UPDATED: 'Subject updated',
  SECTION_SUBJECT_ASSIGNED: 'Subject assigned to section',
  SECTION_SUBJECT_UPDATED: 'Section subject assignment updated',
  CALENDAR_EVENT_CREATED: 'Calendar event added',
  CALENDAR_EVENT_DELETED: 'Calendar event removed',
  SYLLABUS_SHIFT_APPROVED: 'Syllabus shift approved and shared with parents',
  SYLLABUS_CHAPTER_CREATED: 'Syllabus chapter added',
  SYLLABUS_TOPIC_CREATED: 'Lesson topic added',
  SYLLABUS_TOPIC_MARKED_TAUGHT: 'Lesson marked as taught',
  SYLLABUS_TOPIC_NOTES_UPDATED: 'Lesson notes updated',
  LEARNING_RESOURCE_CREATED: 'Learning resource added',
  LEARNING_RESOURCE_STATUS_UPDATED: 'Learning resource review updated',
  LESSON_CHECK_SUBMITTED: 'Lesson understanding pulse recorded',
  ATTACHMENT_UPLOADED: 'Study file uploaded',
  HOMEWORK_CREATED: 'Homework task created',
  HOMEWORK_UPDATED: 'Homework task updated',
  HOMEWORK_SUBMITTED: 'Homework submitted by student',
  HOMEWORK_GRADED: 'Homework reviewed and graded',
  HOMEWORK_REMINDER_SENT: 'Homework reminder sent',
  DOUBT_CREATED: 'Student doubt asked',
  DOUBT_AI_DRAFT_GENERATED: 'Teacher reply suggestion drafted',
  DOUBT_REPLIED: 'Teacher replied to doubt',
  DOUBT_MESSAGE_ADDED: 'Student added follow-up note',
  DOUBT_RESOLVED: 'Student doubt marked resolved',
  SCHOOL_STUDY_HINTS_UPDATED: 'Study Mode hints setting updated',
  QUESTION_BANK_CREATED: 'Question added to bank',
  QUESTION_BANK_UPDATED: 'Question updated or verified',
  QUIZ_CREATED: 'Quiz drafted',
  QUIZ_AI_DRAFTED: 'Quiz draft generated',
  QUIZ_PUBLISHED: 'Quiz published',
  QUIZ_ATTEMPT_SUBMITTED: 'Student submitted quiz',
  QUESTION_PAPER_CREATED: 'Question paper created',
  QUESTION_PAPER_AI_DRAFTED: 'Question paper draft generated',
  QUESTION_PAPER_SUBMITTED: 'Question paper submitted for approval',
  QUESTION_PAPER_REVIEWED: 'Question paper reviewed',
  ASSESSMENT_CREATED: 'Assessment created',
  MARKS_SAVED: 'Exam marks saved',
  ASSESSMENT_PUBLISHED: 'Assessment results published',
  ASSESSMENT_LOCKED: 'Assessment locked',
  MARKS_OVERRIDDEN: 'Published marks updated by admin',
  TERM_REPORT_CARD_LOCKED: 'Term report cards locked',
  REPORT_CARD_NOTE_SAVED: 'Report card home note saved',
  FEE_STRUCTURE_CREATED: 'Fee structure added',
  FEE_INVOICES_GENERATED: 'Student fee invoices generated',
  FEE_PAYMENT_RECORDED: 'Fee payment recorded',
  FEE_REMINDER_SENT: 'Fee reminder sent',
  CONCERN_RAISED: 'Parent concern submitted',
  CONCERN_UPDATED: 'Concern ticket updated',
  CONCERN_RESOLVED: 'Concern ticket resolved',
  TRUST_SLA_UPDATED: 'Trust SLA commitments updated',
  MIND_MAP_GENERATED: 'Chapter mind map drafted',
  MIND_MAP_UPDATED: 'Chapter mind map updated',
  MIND_MAP_VERIFIED: 'Chapter mind map verified',
  PREDICTION_MODEL_PAPER_GENERATED: 'Prediction model paper drafted',
  PREDICTION_MODEL_PAPER_UPDATED: 'Prediction model paper updated',
  PREDICTION_MODEL_PAPER_VERIFIED: 'Prediction model paper verified',
  USER_LOGGED_IN: 'Signed in',
  ADMIN_EMAIL_VERIFIED: 'Admin email verified',
  LOGOUT: 'Signed out',
  LOGOUT_ALL: 'Signed out on all devices',
  PASSWORD_RESET: 'Password updated',
}

const AUDIT_ENTITY_LABELS: Record<string, string> = {
  school: 'School',
  user: 'Account',
  invite: 'Invitation',
  parent_consent: 'Guardian consent',
  password_reset_token: 'Password reset',
  email_verification_token: 'Email check',
  student_profile: 'Student profile',
  parent_student: 'Parent link',
  academic_year: 'Academic year',
  school_class: 'Class',
  section: 'Section',
  teacher_section_assignment: 'Teacher assignment',
  student_enrolment: 'Student enrolment',
  attendance_session: 'Attendance session',
  attendance_record: 'Attendance record',
  subject: 'Subject',
  section_subject_assignment: 'Section subject',
  calendar_event: 'Calendar event',
  syllabus_chapter: 'Syllabus chapter',
  syllabus_topic: 'Lesson topic',
  learning_resource: 'Learning resource',
  lesson_check: 'Lesson check',
  attachment: 'Attachment',
  homework_assignment: 'Homework task',
  homework_submission: 'Homework submission',
  doubt_thread: 'Student doubt',
  doubt_message: 'Doubt message',
  question_bank_item: 'Question bank item',
  quiz: 'Quiz',
  quiz_question: 'Quiz question',
  quiz_attempt: 'Quiz attempt',
  question_paper: 'Question paper',
  question_paper_item: 'Question paper item',
  assessment: 'Assessment',
  student_mark: 'Exam marks',
  report_card_note: 'Report card note',
  fee_structure: 'Fee item',
  student_fee_invoice: 'Fee invoice',
  fee_payment: 'Fee payment receipt',
  parent_concern: 'Parent concern',
  concern_update: 'Concern timeline update',
  school_trust_sla: 'Trust SLA commitment',
}

const RELATIONSHIP_LABELS: Record<RelationshipType, string> = {
  MOTHER: 'Mother',
  FATHER: 'Father',
  GUARDIAN: 'Guardian',
  OTHER: 'Other guardian',
}

const INVITE_STATUS_META: Record<InviteStatus, { label: string; variant: BadgeVariant }> = {
  PENDING: { label: 'Pending', variant: 'warning' },
  ACCEPTED: { label: 'Accepted', variant: 'success' },
  EXPIRED: { label: 'Expired', variant: 'neutral' },
  REVOKED: { label: 'Cancelled', variant: 'error' },
}

const CONSENT_TYPE_LABELS: Record<string, string> = {
  DATA_PROCESSING: 'Data processing',
  ATTENDANCE_CARD: 'Attendance card',
  COMMUNICATIONS: 'School updates',
}

const CONSENT_STATUS_LABELS: Record<string, string> = {
  GRANTED: 'Granted',
  REVOKED: 'Withdrawn',
}

const CAPTURE_CHANNEL_LABELS: Record<string, string> = {
  MOBILE_APP: 'Mobile app',
  WEB_PORTAL: 'Web portal',
  ADMIN_OFFLINE_FORM: 'Signed paper form',
}

const ATTENDANCE_STATUS_META: Record<
  AttendanceStatus,
  { label: string; variant: BadgeVariant }
> = {
  PRESENT: { label: 'Present', variant: 'success' },
  ABSENT: { label: 'Absent', variant: 'error' },
  LATE: { label: 'Late', variant: 'warning' },
  HALF_DAY: { label: 'Half day', variant: 'warning' },
  EXCUSED: { label: 'Excused', variant: 'accent' },
}

const SESSION_STATUS_META: Record<
  AttendanceSessionStatus,
  { label: string; variant: BadgeVariant }
> = {
  OPEN: { label: 'Open', variant: 'warning' },
  SUBMITTED: { label: 'Submitted', variant: 'success' },
  LOCKED: { label: 'Locked', variant: 'accent' },
}

const ATTENDANCE_CAPTURE_MODE_LABELS: Record<AttendanceCaptureMode, string> = {
  ROSTER: 'Roster',
  CARD_SCAN: 'Card scan',
}

function humanizeToken(raw: string): string {
  const words = raw.trim().toLowerCase().replace(/_/g, ' ')
  if (!words) {
    return 'Activity'
  }
  return words.charAt(0).toUpperCase() + words.slice(1)
}

const CALENDAR_EVENT_TYPE_META: Record<
  CalendarEventType,
  { label: string; variant: BadgeVariant }
> = {
  HOLIDAY: { label: 'Holiday', variant: 'warning' },
  PTM: { label: 'Parent-Teacher Meeting', variant: 'accent' },
  TEACHER_LEAVE: { label: 'Teacher Leave', variant: 'error' },
  EXAM_DAY: { label: 'Exam Day', variant: 'neutral' },
}

export function formatCalendarEventTypeLabel(eventType: CalendarEventType): {
  label: string
  variant: BadgeVariant
} {
  return CALENDAR_EVENT_TYPE_META[eventType]
}

export function formatRoleLabel(role: UserRole | string | null | undefined): string {
  if (!role) {
    return 'System'
  }
  if (role in ROLE_LABELS) {
    return ROLE_LABELS[role as UserRole]
  }
  return humanizeToken(role)
}

export function formatSchoolStatusLabel(status: SchoolStatus | string | null | undefined): {
  label: string
  variant: BadgeVariant
} {
  if (status && status in SCHOOL_STATUS_META) {
    return SCHOOL_STATUS_META[status as SchoolStatus]
  }
  return { label: status ? humanizeToken(status) : 'Unknown', variant: 'neutral' }
}

export function formatEnrolmentStatusLabel(
  status: EnrolmentStatus | string | null | undefined,
): { label: string; variant: BadgeVariant } {
  if (status && status in ENROLMENT_STATUS_META) {
    return ENROLMENT_STATUS_META[status as EnrolmentStatus]
  }
  return { label: status ? humanizeToken(status) : 'Unknown', variant: 'neutral' }
}

export function formatAssignmentRoleLabel(
  role: TeacherAssignmentRole | string | null | undefined,
): string {
  if (role && role in ASSIGNMENT_ROLE_LABELS) {
    return ASSIGNMENT_ROLE_LABELS[role as TeacherAssignmentRole]
  }
  return role ? humanizeToken(role) : 'Teacher'
}

export function formatAuditActionLabel(action: string): string {
  return AUDIT_ACTION_LABELS[action] ?? humanizeToken(action)
}

export function formatAuditEntityLabel(entityType: string): string {
  const normalized = entityType.trim().toLowerCase()
  return AUDIT_ENTITY_LABELS[normalized] ?? humanizeToken(normalized)
}

export function formatRelationshipLabel(
  relationship: RelationshipType | string | null | undefined,
): string {
  if (relationship && relationship in RELATIONSHIP_LABELS) {
    return RELATIONSHIP_LABELS[relationship as RelationshipType]
  }
  return relationship ? humanizeToken(relationship) : 'Guardian'
}

export function formatInviteStatusLabel(
  status: InviteStatus | string | null | undefined,
): { label: string; variant: BadgeVariant } {
  if (status && status in INVITE_STATUS_META) {
    return INVITE_STATUS_META[status as InviteStatus]
  }
  return { label: status ? humanizeToken(status) : 'Unknown', variant: 'neutral' }
}

export function formatConsentTypeLabel(
  consentType: ConsentType | string | null | undefined,
): string {
  if (!consentType) {
    return 'Consent'
  }
  return CONSENT_TYPE_LABELS[consentType] ?? humanizeToken(consentType)
}

export function formatConsentStatusLabel(
  status: ConsentStatus | string | null | undefined,
): { label: string; variant: BadgeVariant } {
  if (status === 'GRANTED') {
    return { label: 'Granted', variant: 'success' }
  }
  if (status === 'REVOKED') {
    return { label: 'Withdrawn', variant: 'error' }
  }
  return { label: status ? humanizeToken(status) : 'Unknown', variant: 'neutral' }
}

export function formatCaptureChannelLabel(
  channel: ConsentCaptureChannel | string | null | undefined,
): string {
  if (!channel) {
    return 'Unknown'
  }
  return CAPTURE_CHANNEL_LABELS[channel] ?? humanizeToken(channel)
}

export function formatAttendanceStatusLabel(
  status: AttendanceStatus | string | null | undefined,
  markingStatus?: AttendanceMarkingStatus,
): { label: string; variant: BadgeVariant } {
  if (markingStatus === 'NOT_MARKED' || !status) {
    return { label: 'Not marked', variant: 'neutral' }
  }
  if (status in ATTENDANCE_STATUS_META) {
    return ATTENDANCE_STATUS_META[status as AttendanceStatus]
  }
  return { label: humanizeToken(status), variant: 'neutral' }
}

export function formatSessionStatusLabel(
  status: AttendanceSessionStatus | string | null | undefined,
): { label: string; variant: BadgeVariant } {
  if (!status) {
    return { label: 'Not started', variant: 'neutral' }
  }
  if (status in SESSION_STATUS_META) {
    return SESSION_STATUS_META[status as AttendanceSessionStatus]
  }
  return { label: humanizeToken(status), variant: 'neutral' }
}

export function formatAttendanceCaptureModeLabel(
  mode: AttendanceCaptureMode | string | null | undefined,
): string {
  if (!mode) {
    return 'Not marked'
  }
  if (mode in ATTENDANCE_CAPTURE_MODE_LABELS) {
    return ATTENDANCE_CAPTURE_MODE_LABELS[mode as AttendanceCaptureMode]
  }
  return humanizeToken(mode)
}

function formatDetailScalar(key: string, value: unknown): string {
  const text = String(value)
  if (key === 'status') {
    if (text in SCHOOL_STATUS_META) {
      return SCHOOL_STATUS_META[text as SchoolStatus].label
    }
    if (text in CONSENT_STATUS_LABELS) {
      return CONSENT_STATUS_LABELS[text] ?? text
    }
    if (text in ATTENDANCE_STATUS_META) {
      return ATTENDANCE_STATUS_META[text as AttendanceStatus].label
    }
    if (text in SESSION_STATUS_META) {
      return SESSION_STATUS_META[text as AttendanceSessionStatus].label
    }
    return humanizeToken(text)
  }
  if (key === 'capture_mode') {
    return formatAttendanceCaptureModeLabel(text)
  }
  if (key === 'consent_state') {
    return text === 'GRANTED' ? 'Granted' : text === 'CONSENT_PENDING' ? 'Consent pending' : humanizeToken(text)
  }
  if (key === 'role') {
    return formatRoleLabel(text)
  }
  if (key === 'consent_type') {
    return CONSENT_TYPE_LABELS[text] ?? humanizeToken(text)
  }
  if (key === 'relationship_type') {
    return formatRelationshipLabel(text)
  }
  if (key === 'assignment_role') {
    return formatAssignmentRoleLabel(text)
  }
  if (key === 'captured_via') {
    return CAPTURE_CHANNEL_LABELS[text] ?? humanizeToken(text)
  }
  if (key === 'delivery_channel') {
    if (text === 'ADMIN_ASSISTED') {
      return 'School office slip'
    }
    if (text === 'PARENT_ASSISTED') {
      return 'Parent app/portal'
    }
    return humanizeToken(text)
  }
  if (key === 'client_platform') {
    return text.toUpperCase() === 'MOBILE' ? 'Mobile app' : 'Web browser'
  }
  if (key === 'start_date' || key === 'end_date' || key === 'attendance_date' || key === 'due_date') {
    return formatCalendarDate(text)
  }
  if (key === 'amount_paise' || key === 'total_amount_paise' || key === 'paid_amount_paise') {
    const parsed = Number(value)
    return Number.isFinite(parsed) ? formatPaiseToInr(parsed) : text
  }
  if (key === 'payment_mode') {
    return formatPaymentModeLabel(text)
  }
  if (key === 'fee_category') {
    return formatFeeCategoryLabel(text)
  }
  if (typeof value === 'boolean') {
    return value ? 'Yes' : 'No'
  }
  return text
}

const DETAIL_KEY_LABELS: Record<string, string> = {
  school_code: 'Code',
  identity_verified_note: 'Verification note',
  rejection_reason: 'Reason',
  reason: 'Reason',
  correction_reason: 'Correction note',
  role: 'Role',
  client_platform: 'Signed in via',
  consent_type: 'Consent',
  consent_version: 'Policy',
  captured_via: 'Submitted via',
  relationship_type: 'Relationship',
  assignment_role: 'Assignment role',
  delivery_channel: 'Delivery',
  status: 'Status',
  email_verified: 'Email verified',
  activated: 'Account ready',
  is_active: 'Account active',
  is_current: 'Current year',
  full_name: 'Name',
  admission_number: 'Admission no.',
  student_card_code: 'Card code',
  grade_level: 'Grade',
  name: 'Name',
  timezone: 'Timezone',
  roll_number: 'Roll no.',
  start_date: 'Start date',
  end_date: 'End date',
  attendance_date: 'Date',
  capture_mode: 'Marked via',
  consent_state: 'Consent state',
  late_mark_reason: 'Late entry note',
  revoked_sessions: 'Sessions signed out',
  revoked_previous_codes: 'Prior codes cancelled',
  ai_study_hints_enabled: 'Study hints enabled',
  term_label: 'Term',
  entered_count: 'Marks entered',
  locked_count: 'Locked assessments',
  updated_count: 'Updated records',
  receipt_number: 'Receipt no.',
  ticket_code: 'Ticket',
  fee_category: 'Fee category',
  payment_mode: 'Payment mode',
  amount_paise: 'Amount',
  total_amount_paise: 'Total fee',
  paid_amount_paise: 'Paid amount',
  due_date: 'Due date',
  metrics_updated: 'Commitments updated',
}

export function formatAuditDetails(metadata: Record<string, unknown> | null): string[] {
  if (!metadata) {
    return []
  }

  const before =
    typeof metadata.before === 'object' && metadata.before !== null
      ? (metadata.before as Record<string, unknown>)
      : {}
  const after =
    typeof metadata.after === 'object' && metadata.after !== null
      ? (metadata.after as Record<string, unknown>)
      : {}

  const details: string[] = []
  const handledKeys = new Set<string>()

  if (before.status !== undefined && after.status !== undefined && before.status !== after.status) {
    details.push(
      `Status: ${formatDetailScalar('status', before.status)} to ${formatDetailScalar('status', after.status)}`,
    )
    handledKeys.add('status')
  }

  for (const [key, rawValue] of Object.entries(after)) {
    if (handledKeys.has(key) || rawValue === null || rawValue === undefined) {
      continue
    }
    const label = DETAIL_KEY_LABELS[key]
    if (!label) {
      continue
    }
    details.push(`${label}: ${formatDetailScalar(key, rawValue)}`)
    handledKeys.add(key)
  }

  for (const [key, rawValue] of Object.entries(before)) {
    if (handledKeys.has(key) || rawValue === null || rawValue === undefined) {
      continue
    }
    const label = DETAIL_KEY_LABELS[key]
    if (!label) {
      continue
    }
    details.push(`Previous ${label.toLowerCase()}: ${formatDetailScalar(key, rawValue)}`)
  }

  return details
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) {
    return '—'
  }
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) {
    return '—'
  }
  return new Intl.DateTimeFormat('en-IN', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date)
}

export function formatShortDate(iso: string | null | undefined): string {
  if (!iso) {
    return '—'
  }
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) {
    return '—'
  }
  return new Intl.DateTimeFormat('en-IN', {
    dateStyle: 'medium',
  }).format(date)
}

export function formatCalendarDate(isoDate: string | null | undefined): string {
  if (!isoDate) {
    return '—'
  }
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(isoDate.trim())
  if (!match) {
    return formatShortDate(isoDate)
  }
  const year = Number(match[1])
  const month = Number(match[2])
  const day = Number(match[3])
  const utcDate = new Date(Date.UTC(year, month - 1, day))
  if (Number.isNaN(utcDate.getTime())) {
    return '—'
  }
  return new Intl.DateTimeFormat('en-IN', {
    dateStyle: 'medium',
    timeZone: 'UTC',
  }).format(utcDate)
}

// Rewrites embedded YYYY-MM-DD backend dates in alert/error text into Indian medium dates.
export function formatIsoDatesInText(text: string): string {
  return text.replace(/\b\d{4}-\d{2}-\d{2}\b/g, (raw) => formatCalendarDate(raw))
}

export function shiftCalendarDate(
  isoDate: string | null | undefined,
  deltaDays: number,
): string | null {
  if (!isoDate) {
    return null
  }
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(isoDate.trim())
  if (!match) {
    return null
  }
  const year = Number(match[1])
  const month = Number(match[2])
  const day = Number(match[3])
  const utcDate = new Date(Date.UTC(year, month - 1, day + deltaDays))
  if (Number.isNaN(utcDate.getTime())) {
    return null
  }
  const y = utcDate.getUTCFullYear()
  const m = String(utcDate.getUTCMonth() + 1).padStart(2, '0')
  const d = String(utcDate.getUTCDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

export function formatCount(count: number, singular: string, plural?: string): string {
  const pluralLabel = plural ?? `${singular}s`
  return `${count} ${count === 1 ? singular : pluralLabel}`
}

const HOMEWORK_STATUS_META: Record<HomeworkStatus, { label: string; variant: BadgeVariant }> = {
  DRAFT: { label: 'Draft', variant: 'neutral' },
  PUBLISHED: { label: 'Published', variant: 'success' },
  CLOSED: { label: 'Closed', variant: 'accent' },
}

const DOUBT_STATUS_META: Record<DoubtStatus, { label: string; variant: BadgeVariant }> = {
  OPEN: { label: 'Open', variant: 'warning' },
  ANSWERED: { label: 'Answered', variant: 'accent' },
  RESOLVED: { label: 'Resolved', variant: 'success' },
}

export function formatHomeworkStatusLabel(
  status: HomeworkStatus | string | null | undefined,
): { label: string; variant: BadgeVariant } {
  if (status && status in HOMEWORK_STATUS_META) {
    return HOMEWORK_STATUS_META[status as HomeworkStatus]
  }
  return { label: status ?? 'Unknown', variant: 'neutral' }
}

export function formatDoubtStatusLabel(
  status: DoubtStatus | string | null | undefined,
): { label: string; variant: BadgeVariant } {
  if (status && status in DOUBT_STATUS_META) {
    return DOUBT_STATUS_META[status as DoubtStatus]
  }
  return { label: status ?? 'Unknown', variant: 'neutral' }
}

const PUBLISH_STATUS_META: Record<PublishStatus, { label: string; variant: BadgeVariant }> = {
  DRAFT: { label: 'Draft', variant: 'neutral' },
  PUBLISHED: { label: 'Published', variant: 'success' },
  LOCKED: { label: 'Locked', variant: 'accent' },
}

const PAPER_STATUS_META: Record<
  PaperApprovalStatus,
  { label: string; variant: BadgeVariant }
> = {
  DRAFT: { label: 'Draft', variant: 'neutral' },
  SUBMITTED_FOR_APPROVAL: { label: 'Waiting for approval', variant: 'warning' },
  APPROVED: { label: 'Approved', variant: 'success' },
  ARCHIVED: { label: 'Archived', variant: 'neutral' },
}

const ASSESSMENT_TYPE_LABELS: Record<AssessmentType, string> = {
  UNIT_TEST: 'Unit Test',
  TERM_EXAM: 'Term Exam',
  LAB: 'Practical Lab',
}

const QUESTION_DIFFICULTY_META: Record<
  QuestionDifficulty,
  { label: string; variant: BadgeVariant }
> = {
  EASY: { label: 'Easy', variant: 'success' },
  MEDIUM: { label: 'Medium', variant: 'warning' },
  HARD: { label: 'Hard', variant: 'error' },
}

const QUESTION_TYPE_LABELS: Record<QuestionType, string> = {
  MCQ: 'Multiple choice',
  SHORT_ANSWER: 'Short answer',
  FILL_BLANK: 'Fill in the blank',
  LONG_ANSWER: 'Long answer',
}

const RESULT_BAND_META: Record<ResultBand, { label: string; variant: BadgeVariant }> = {
  PASS: { label: 'Pass', variant: 'success' },
  NEEDS_HELP: { label: 'Needs help', variant: 'warning' },
  ABSENT: { label: 'Absent', variant: 'neutral' },
  NOT_ENTERED: { label: 'Not entered', variant: 'neutral' },
}

export function formatPublishStatusLabel(
  status: PublishStatus | string | null | undefined,
): { label: string; variant: BadgeVariant } {
  if (status && status in PUBLISH_STATUS_META) {
    return PUBLISH_STATUS_META[status as PublishStatus]
  }
  return { label: status ? humanizeToken(status) : 'Draft', variant: 'neutral' }
}

export function formatPaperApprovalStatusLabel(
  status: PaperApprovalStatus | string | null | undefined,
): { label: string; variant: BadgeVariant } {
  if (status && status in PAPER_STATUS_META) {
    return PAPER_STATUS_META[status as PaperApprovalStatus]
  }
  return { label: status ? humanizeToken(status) : 'Draft', variant: 'neutral' }
}

export function formatAssessmentTypeLabel(
  kind: AssessmentType | string | null | undefined,
): string {
  if (kind && kind in ASSESSMENT_TYPE_LABELS) {
    return ASSESSMENT_TYPE_LABELS[kind as AssessmentType]
  }
  return kind ? humanizeToken(kind) : 'Assessment'
}

export function formatQuestionDifficultyLabel(
  difficulty: QuestionDifficulty | string | null | undefined,
): { label: string; variant: BadgeVariant } {
  if (difficulty && difficulty in QUESTION_DIFFICULTY_META) {
    return QUESTION_DIFFICULTY_META[difficulty as QuestionDifficulty]
  }
  return { label: difficulty ? humanizeToken(difficulty) : 'Medium', variant: 'neutral' }
}

export function formatQuestionTypeLabel(
  kind: QuestionType | string | null | undefined,
): string {
  if (kind && kind in QUESTION_TYPE_LABELS) {
    return QUESTION_TYPE_LABELS[kind as QuestionType]
  }
  return kind ? humanizeToken(kind) : 'Question'
}

export function formatResultBandLabel(
  band: ResultBand | string | null | undefined,
): { label: string; variant: BadgeVariant } {
  if (band && band in RESULT_BAND_META) {
    return RESULT_BAND_META[band as ResultBand]
  }
  return { label: band ? humanizeToken(band) : 'Not entered', variant: 'neutral' }
}

export function formatSchoolLocation(school: {
  city: string | null
  state: string | null
  board: string | null
}): string {
  const parts = [school.city, school.state].filter(Boolean)
  if (parts.length > 0 && school.board) {
    return `${parts.join(', ')} · ${school.board}`
  }
  if (parts.length > 0) {
    return parts.join(', ')
  }
  return school.board ?? 'Location not provided'
}

export function formatPaiseToInr(paise: number): string {
  const rupees = paise / 100
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    minimumFractionDigits: paise % 100 === 0 ? 0 : 2,
    maximumFractionDigits: 2,
  }).format(rupees)
}

const FEE_CATEGORY_LABELS: Record<FeeCategory, string> = {
  TUITION: 'Tuition',
  LAB: 'Laboratory',
  BUS: 'School Bus',
  EXAM: 'Examination',
  OTHER: 'Other',
}

const INVOICE_STATUS_META: Record<InvoiceStatus, { label: string; variant: BadgeVariant }> = {
  PENDING: { label: 'Pending', variant: 'neutral' },
  DUE_SOON: { label: 'Due within 7 days', variant: 'warning' },
  PARTIAL: { label: 'Partial', variant: 'accent' },
  PAID: { label: 'Paid', variant: 'success' },
  OVERDUE: { label: 'Overdue', variant: 'error' },
  WAIVED: { label: 'Waived', variant: 'neutral' },
}

const PAYMENT_MODE_LABELS: Record<PaymentMode, string> = {
  CASH: 'Cash',
  UPI: 'UPI',
  CARD: 'Card',
  BANK_TRANSFER: 'Bank Transfer',
}

const CONCERN_CATEGORY_LABELS: Record<ConcernCategory, string> = {
  BUS: 'Transport',
  STUDIES: 'Academics',
  FEES: 'Fees',
  OTHER: 'General',
}

const CONCERN_STATUS_META: Record<ConcernStatus, { label: string; variant: BadgeVariant }> = {
  OPEN: { label: 'Open', variant: 'warning' },
  IN_PROGRESS: { label: 'In progress', variant: 'accent' },
  RESOLVED: { label: 'Resolved', variant: 'success' },
}

const SLA_STATUS_META: Record<TrustSlaStatusTag, { label: string; variant: BadgeVariant }> = {
  MET: { label: 'On track', variant: 'success' },
  DELAYED: { label: 'Delayed', variant: 'error' },
  NO_DATA: { label: 'No activity yet', variant: 'neutral' },
}

export function formatFeeCategoryLabel(category: FeeCategory | string): string {
  return category in FEE_CATEGORY_LABELS
    ? FEE_CATEGORY_LABELS[category as FeeCategory]
    : humanizeToken(category)
}

export function formatInvoiceStatusLabel(
  status: InvoiceStatus | string | null | undefined,
): { label: string; variant: BadgeVariant } {
  if (status && status in INVOICE_STATUS_META) {
    return INVOICE_STATUS_META[status as InvoiceStatus]
  }
  return { label: status ? humanizeToken(status) : 'Pending', variant: 'neutral' }
}

export function formatPaymentModeLabel(mode: PaymentMode | string): string {
  return mode in PAYMENT_MODE_LABELS
    ? PAYMENT_MODE_LABELS[mode as PaymentMode]
    : humanizeToken(mode)
}

export function formatConcernCategoryLabel(category: ConcernCategory | string): string {
  return category in CONCERN_CATEGORY_LABELS
    ? CONCERN_CATEGORY_LABELS[category as ConcernCategory]
    : humanizeToken(category)
}

export function formatConcernStatusLabel(
  status: ConcernStatus | string | null | undefined,
): { label: string; variant: BadgeVariant } {
  if (status && status in CONCERN_STATUS_META) {
    return CONCERN_STATUS_META[status as ConcernStatus]
  }
  return { label: status ? humanizeToken(status) : 'Open', variant: 'neutral' }
}

export function formatTrustSlaStatusLabel(
  tag: TrustSlaStatusTag | string,
): { label: string; variant: BadgeVariant } {
  if (tag in SLA_STATUS_META) {
    return SLA_STATUS_META[tag as TrustSlaStatusTag]
  }
  return { label: humanizeToken(tag), variant: 'neutral' }
}
