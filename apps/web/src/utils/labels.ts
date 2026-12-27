// Plain-language formatting helpers converting internal enum and action identifiers for users.

import type { BadgeVariant } from '../components/ui'
import type { EnrolmentStatus, TeacherAssignmentRole } from '../types/academic'
import type { SchoolStatus, UserRole } from '../types/auth'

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
}

const AUDIT_ENTITY_LABELS: Record<string, string> = {
  school: 'School',
  user: 'Account',
  invite: 'Invitation',
  parent_consent: 'Guardian consent',
  password_reset_token: 'Password reset',
  email_verification_token: 'Email check',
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

function humanizeToken(raw: string): string {
  const words = raw.trim().toLowerCase().replace(/_/g, ' ')
  if (!words) {
    return 'Activity'
  }
  return words.charAt(0).toUpperCase() + words.slice(1)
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

function formatDetailScalar(key: string, value: unknown): string {
  const text = String(value)
  if (key === 'status') {
    if (text in SCHOOL_STATUS_META) {
      return SCHOOL_STATUS_META[text as SchoolStatus].label
    }
    if (text in CONSENT_STATUS_LABELS) {
      return CONSENT_STATUS_LABELS[text] ?? text
    }
    return humanizeToken(text)
  }
  if (key === 'role') {
    return formatRoleLabel(text)
  }
  if (key === 'consent_type') {
    return CONSENT_TYPE_LABELS[text] ?? humanizeToken(text)
  }
  if (key === 'captured_via') {
    return CAPTURE_CHANNEL_LABELS[text] ?? humanizeToken(text)
  }
  if (key === 'client_platform') {
    return text.toUpperCase() === 'MOBILE' ? 'Mobile app' : 'Web browser'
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
  role: 'Role',
  client_platform: 'Signed in via',
  consent_type: 'Consent',
  consent_version: 'Policy',
  captured_via: 'Submitted via',
  status: 'Status',
  email_verified: 'Email verified',
  activated: 'Account ready',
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
