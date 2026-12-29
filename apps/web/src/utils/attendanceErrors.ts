// Plain-language error formatter translating Phase 3 attendance and override errors for admins.

import { ApiError } from '../api/client'
import { formatIsoDatesInText } from './labels'

function readDetailList(details: unknown, key: string): unknown[] | null {
  if (typeof details !== 'object' || details === null || Array.isArray(details)) {
    return null
  }
  const value = (details as Record<string, unknown>)[key]
  return Array.isArray(value) ? value : null
}

function humanizeAttendanceFields(message: string): string {
  return formatIsoDatesInText(
    message
      .replace(/\battendance_date\b/g, 'attendance date')
      .replace(/\bcorrection_reason\b/g, 'correction reason')
      .replace(/\bstudent_card_code\b/g, 'attendance card code')
      .replace(/\bclient_request_id\b/g, 'submission reference')
      .replace(/\bexpected_version\b/g, 'record state')
      .replace(/\bSCHOOL_ADMIN\b/g, 'School Admin')
      .replace(/\bDATA_PROCESSING\b/g, 'data processing')
      .replace(/\bATTENDANCE_CARD\b/g, 'attendance card'),
  )
}

export function formatAttendanceErrorMessage(
  err: unknown,
  fallback = 'Could not update attendance right now. Please try again.',
): string {
  if (!(err instanceof ApiError)) {
    return fallback
  }

  switch (err.code) {
    case 'LATE_REASON_REQUIRED':
      return 'Enter a reason of at least 3 characters when marking attendance after the teacher window closes or on a locked session.'
    case 'INCOMPLETE_ROSTER_SUBMISSION': {
      const unmarked = readDetailList(err.details, 'unmarked_student_ids')
      if (unmarked && unmarked.length > 0) {
        return `Every enrolled student must be marked before submitting. ${unmarked.length} ${unmarked.length === 1 ? 'student is' : 'students are'} still unmarked.`
      }
      return 'Every enrolled student must be marked before submitting the section, or use Save Draft instead.'
    }
    case 'ATTENDANCE_CONFLICT': {
      const conflicts = readDetailList(err.details, 'conflicts')
      if (conflicts && conflicts.length > 0) {
        return `${conflicts.length} ${conflicts.length === 1 ? 'student already has' : 'students already have'} a different mark recorded for this date. Reload the section and use Correct / Override on already-marked rows.`
      }
      return 'One or more students already have a different saved mark for this date. Reload the section before trying again.'
    }
    case 'ATTENDANCE_VERSION_CONFLICT':
      return 'This attendance mark was updated by another user. Reload the section to view the latest record before saving your change.'
    case 'CONSENT_REQUIRED':
      return 'Card scan requires parental approval for both data processing and attendance card scanning. You can still record manual attendance on the roster.'
    case 'STUDENT_NOT_FOUND':
      return 'No student in your school matched that attendance card code.'
    case 'ACCOUNT_INACTIVE':
      return 'This student account is currently disabled.'
    case 'STUDENT_NOT_ENROLLED_IN_SECTION':
      return 'This student is not enrolled in the selected section on the chosen date.'
    case 'STUDENT_NOT_ENROLLED_ON_DATE':
      return 'One or more selected students were not enrolled in this section on this date.'
    case 'NO_STUDENTS_ENROLLED_ON_DATE':
      return 'No students are enrolled in this section on the selected date.'
    case 'FUTURE_ATTENDANCE_FORBIDDEN':
      return 'Attendance cannot be viewed or recorded for a future date.'
    case 'DATE_OUTSIDE_ACADEMIC_YEAR':
      return 'The selected date falls outside this section’s academic year.'
    case 'SESSION_ALREADY_LOCKED':
      return 'This attendance session is already locked.'
    case 'SESSION_NOT_LOCKED':
      return 'This attendance session is already unlocked.'
    case 'IDEMPOTENCY_CONFLICT':
      return 'This submission conflicted with an earlier saved request. Reload the section to verify the latest marks.'
    case 'SECTION_NOT_FOUND':
      return 'The selected section was not found in your school.'
    case 'ATTENDANCE_RECORD_NOT_FOUND':
      return 'This attendance record could not be found.'
    case 'ATTENDANCE_SESSION_NOT_FOUND':
      return 'No attendance session exists for this section on the selected date yet.'
    default:
      return humanizeAttendanceFields(err.message || fallback)
  }
}
