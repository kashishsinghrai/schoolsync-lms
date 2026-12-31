// Plain-language error formatter translating academic setup and enrolment API conflicts for admins.

import { ApiError } from '../api/client'
import { formatCalendarDate, formatIsoDatesInText } from './labels'

function getDetailDate(details: unknown, key: string): string | null {
  if (typeof details !== 'object' || details === null || Array.isArray(details)) {
    return null
  }
  const raw = (details as Record<string, unknown>)[key]
  return typeof raw === 'string' && raw.trim() ? raw.trim() : null
}

function humanizeFieldNames(message: string): string {
  return formatIsoDatesInText(
    message
      .replace(/\bstart_date\b/g, 'start date')
      .replace(/\bend_date\b/g, 'end date')
      .replace(/\beffective_date\b/g, 'effective date')
      .replace(/\bgrade_level\b/g, 'grade level')
      .replace(/\broll_number\b/g, 'roll number')
      .replace(/\broom_label\b/g, 'room label')
      .replace(/\bacademic_year_id\b/g, 'academic year')
      .replace(/\btarget_section_id\b/g, 'destination section')
      .replace(/\bclass_id\b/g, 'class'),
  )
}

export function formatAcademicErrorMessage(
  err: unknown,
  fallback = 'Could not save this change right now. Please try again.',
): string {
  if (!(err instanceof ApiError)) {
    return fallback
  }

  switch (err.code) {
    case 'ACADEMIC_YEAR_NAME_TAKEN':
      return 'An academic year with this name already exists in your school.'
    case 'CURRENT_ACADEMIC_YEAR_CONFLICT':
      return 'Another academic year is currently active. Switch the current year from the list instead.'
    case 'ACADEMIC_YEAR_ALREADY_CURRENT':
      return 'This academic year is already set as your school’s current year.'
    case 'CLASS_NAME_TAKEN':
      return 'A class with this name already exists in your school.'
    case 'CLASS_INACTIVE':
      return 'This class is inactive. Activate the class before adding sections.'
    case 'SECTION_NAME_TAKEN':
      return 'A section with this name already exists for the selected class and academic year.'
    case 'SECTION_INACTIVE':
      return 'This section is inactive. Reactivate it before making roster or teacher changes.'
    case 'TEACHER_ALREADY_ASSIGNED':
      return 'This teacher is already assigned to the selected section.'
    case 'TEACHER_INACTIVE_OR_UNACTIVATED':
      return 'This teacher must accept their invitation and have an active account before section assignment.'
    case 'TEACHER_ASSIGNMENT_ALREADY_INACTIVE':
      return 'This teacher has already been removed from this section.'
    case 'STUDENT_ALREADY_ENROLLED':
      return 'This student already has an active placement in this academic year. Transfer them from their current section instead.'
    case 'ROLL_NUMBER_TAKEN':
      return 'That roll number is already taken by another student in this section.'
    case 'ENROLMENT_DATE_OVERLAP':
      return 'The chosen start date overlaps an earlier placement for this student in the same academic year.'
    case 'ENROLMENT_ATTENDANCE_CONFLICT': {
      const earliest = getDetailDate(err.details, 'earliest_allowed_date')
      const maxAtt = getDetailDate(err.details, 'max_attendance_date')
      if (earliest && maxAtt) {
        return `Attendance was already recorded through ${formatCalendarDate(maxAtt)} in the current section. Choose ${formatCalendarDate(earliest)} or later as the effective date.`
      }
      if (earliest) {
        return `Attendance already exists in the current section. Earliest allowed effective date is ${formatCalendarDate(earliest)}.`
      }
      return 'Attendance already exists for that date in the current section. Choose a later effective date.'
    }
    case 'INVALID_EFFECTIVE_DATE': {
      const earliest = getDetailDate(err.details, 'earliest_allowed_date')
      const start = getDetailDate(err.details, 'enrolment_start_date')
      if (earliest && start) {
        return `Effective date must be after the enrolment start date (${formatCalendarDate(start)}). Earliest allowed effective date is ${formatCalendarDate(earliest)}.`
      }
      if (earliest) {
        return `Earliest allowed effective date is ${formatCalendarDate(earliest)}.`
      }
      return humanizeFieldNames(err.message)
    }
    case 'DATE_OUTSIDE_ACADEMIC_YEAR':
      return humanizeFieldNames(err.message)
    case 'SAME_SECTION_TRANSFER':
      return 'Select a different destination section from the student’s current section.'
    case 'CROSS_YEAR_TRANSFER_FORBIDDEN':
      return 'Students can only transfer to another section within the same academic year.'
    case 'ENROLMENT_NOT_ACTIVE':
      return 'This student placement is already closed. Refresh the roster to see the latest status.'
    case 'SUBJECT_CODE_TAKEN':
      return 'Another subject in your school already uses this code.'
    case 'SUBJECT_NAME_TAKEN':
      return 'Another subject in your school already has this name.'
    case 'SECTION_SUBJECT_ALREADY_ASSIGNED':
      return 'This subject is already assigned to this section.'
    case 'SYLLABUS_CHAPTER_ORDER_CONFLICT':
      return 'Another chapter already uses that sequence number in this subject.'
    case 'SYLLABUS_TOPIC_ORDER_CONFLICT':
      return 'Another lesson already uses that sequence number in this chapter.'
    case 'INVALID_TEACHER':
      return 'Select an active teacher who has accepted their invitation.'
    case 'UNVERIFIED_QUESTIONS_PRESENT':
      return 'Review and verify every AI-drafted question before publishing.'
    case 'QUIZ_EMPTY':
      return 'Add at least one verified question before publishing this quiz.'
    case 'CHAPTER_NOT_FOUND':
      return 'Select an existing syllabus chapter in this school.'
    case 'MIND_MAP_NOT_FOUND':
      return 'This concept mind map could not be found.'
    case 'INVALID_MIND_MAP_EDGE':
      return 'Every concept connection must link two valid nodes in this mind map.'
    case 'EMPTY_MIND_MAP':
      return 'Add at least one concept node before verifying this mind map.'
    case 'MODEL_PAPER_NOT_FOUND':
      return 'This practice model paper could not be found.'
    case 'EMPTY_MODEL_PAPER':
      return 'Add at least one practice question before verifying this model paper.'
    case 'INVALID_MCQ_OPTIONS':
      return 'Multiple-choice questions require at least two options matching the answer key.'
    case 'MARKS_MISMATCH':
      return 'Total marks of selected questions must match the paper total marks.'
    case 'INVALID_PAPER_STATUS':
      return 'This question paper cannot be changed from its current review status.'
    case 'DUPLICATE_ASSESSMENT':
      return 'An assessment with this name already exists for this section and subject.'
    case 'ASSESSMENT_VERSION_CONFLICT':
      return 'Marks were updated by someone else. Refresh the roster and try saving again.'
    case 'ASSESSMENT_LOCKED':
      return 'Published assessments cannot be edited directly. Use the admin override control with a reason.'
    case 'NO_MARKS_ENTERED':
      return 'Enter at least one student mark or absence before publishing results.'
    case 'FEE_OVERPAYMENT':
      return 'Payment amount exceeds the remaining invoice balance.'
    case 'INVOICE_ALREADY_PAID':
      return 'This invoice has already been paid in full.'
    case 'INVOICE_WAIVED':
      return 'Payments cannot be recorded against a waived invoice.'
    case 'FEE_PAYMENT_IDEMPOTENCY_CONFLICT':
      return 'A payment submission was already recorded with different amounts or details.'
    case 'FEE_INVOICE_SETTLED':
      return 'Reminders apply only to invoices with a remaining balance.'
    case 'CONCERN_VERSION_CONFLICT':
      return 'This ticket was updated by another staff member. Refresh before saving.'
    case 'INVALID_CONCERN_ATTACHMENT':
      return 'Support concerns accept JPEG or PNG image attachments only.'
    case 'MARKS_OUT_OF_RANGE':
      return humanizeFieldNames(err.message)
    case 'RESOURCE_CONFLICT':
    case 'CONSTRAINT_VIOLATION':
      return 'Another change conflicted with this update. Refresh the page and try again.'
    default:
      return humanizeFieldNames(err.message || fallback)
  }
}
