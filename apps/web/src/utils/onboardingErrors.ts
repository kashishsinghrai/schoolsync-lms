// Plain-language error formatter for onboarding, profile updates, parent links, and consent rules.

import { ApiError } from '../api/client'

function humanizeFieldTokens(message: string): string {
  return message
    .replace(/\bfull_name\b/g, 'full name')
    .replace(/\badmission_number\b/g, 'admission number')
    .replace(/\bgrade_level\b/g, 'grade level')
    .replace(/\bparent_id\b/g, 'parent')
    .replace(/\brelationship_type\b/g, 'relationship')
    .replace(/\bconsent_type\b/g, 'consent type')
    .replace(/\bconsent_version\b/g, 'policy version')
    .replace(/\bSCHOOL_ADMIN\b/g, 'School Admin')
    .replace(/\bTEACHER\b/g, 'Teacher')
    .replace(/\bPARENT\b/g, 'Parent')
    .replace(/\bSTUDENT\b/g, 'Student')
}

export function formatOnboardingErrorMessage(
  err: unknown,
  fallback = 'Could not save this change right now. Please try again.',
): string {
  if (!(err instanceof ApiError)) {
    return fallback
  }

  switch (err.code) {
    case 'ADMISSION_NUMBER_TAKEN':
      return 'That admission number is already assigned to another student in your school.'
    case 'USER_ALREADY_EXISTS':
    case 'EMAIL_ALREADY_IN_USE':
      return 'Another account in this role already uses this email address.'
    case 'PHONE_ALREADY_IN_USE':
      return 'Another account in this role already uses this mobile number.'
    case 'LOGIN_IDENTIFIER_REQUIRED':
      return 'At least one contact method (email or mobile number) must remain set.'
    case 'STUDENT_ALREADY_ACTIVATED':
      return 'This student has already activated their account. Issue a password reset code instead if they need access help.'
    case 'STUDENT_NOT_ACTIVATED':
      return 'This student has not activated their account yet. Reissue their activation code instead.'
    case 'PARENT_LINK_ALREADY_EXISTS':
      return 'This parent is already linked to this student.'
    case 'PARENT_LINK_ALREADY_REVOKED':
      return 'This parent link has already been revoked.'
    case 'PARENT_LINK_REVOKED':
      return 'Cannot record consent on a revoked parent link. Reactivate or choose an active parent link.'
    case 'PARENT_REVOCATION_OVERRIDE_FORBIDDEN':
      return 'This parent personally withdrew consent from their own account. An offline form cannot override a parent revocation; only that parent can grant consent again.'
    case 'CONSENT_REQUIRED':
      return 'Parental data processing consent must be granted before issuing a password reset code.'
    case 'STUDENT_INACTIVE':
      return 'This student account is inactive. Reactivate the account before issuing a reset code.'
    case 'RESOURCE_CONFLICT':
    case 'CONSTRAINT_VIOLATION':
      return 'Another update conflicted with this change. Refresh the list and try again.'
    default:
      return humanizeFieldTokens(err.message || fallback)
  }
}
