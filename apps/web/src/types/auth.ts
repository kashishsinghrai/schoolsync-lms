// TypeScript definitions matching FastAPI authentication and session schemas.

export type UserRole =
  | 'SUPER_ADMIN'
  | 'SCHOOL_ADMIN'
  | 'TEACHER'
  | 'PARENT'
  | 'STUDENT'

export type SchoolStatus =
  | 'PENDING_APPROVAL'
  | 'APPROVED'
  | 'REJECTED'
  | 'SUSPENDED'

export type IdentifierType = 'email' | 'phone'

export interface AuthUser {
  id: string
  school_id: string | null
  role: UserRole
  full_name: string
  email: string | null
  phone: string | null
  username: string | null
  must_change_password: boolean
  email_verified_at: string | null
  activated_at: string | null
  last_login_at: string | null
}

export interface AuthSchool {
  id: string
  name: string
  code: string
  status: SchoolStatus
}

export interface StudentProfileSummary {
  admission_number: string
  student_card_code: string
  grade_level: number | null
}

export interface TokenSessionResponse {
  access_token: string
  token_type: 'bearer'
  expires_in: number
  refresh_token?: string | null
  user: AuthUser
  school: AuthSchool | null
}

export interface MeResponse {
  user: AuthUser
  school: AuthSchool | null
  student_profile: StudentProfileSummary | null
}

export interface SchoolAdminLoginPayload {
  school_code: string
  role: 'SCHOOL_ADMIN'
  identifier_type: IdentifierType
  identifier: string
  password: string
}

export interface PlatformAdminLoginPayload {
  email: string
  password: string
}

export interface VerifyEmailResponse {
  verified: boolean
  school_id: string
  status: string
}

export interface ForgotPasswordPayload {
  school_code: string | null
  role: 'SCHOOL_ADMIN' | 'SUPER_ADMIN'
  email: string
}

export interface ForgotPasswordResponse {
  accepted: boolean
  message: string
}

export interface ResetPasswordPayload {
  token: string
  new_password: string
}

export interface ResetPasswordResponse {
  reset: boolean
}

export interface LogoutResponse {
  logged_out: boolean
}

export interface LogoutAllResponse {
  logged_out_all: boolean
  revoked_sessions: number
}

export interface RegisterSchoolPayload {
  school_name: string
  school_code: string
  board?: string | null
  city?: string | null
  state?: string | null
  admin_full_name: string
  admin_email: string
  admin_phone?: string | null
  password: string
}

export interface RegisterSchoolResponse {
  school_id: string
  school_code: string
  status: string
  verification_required: boolean
  email_dispatched: boolean
}

export interface AcceptInvitePayload {
  token: string
  full_name: string
  new_password: string
}

export interface AcceptInviteResponse {
  accepted: boolean
  user_id: string
  school_id: string
  role: UserRole
  activated: boolean
}

export interface FastApiValidationItem {
  loc?: ReadonlyArray<string | number>
  msg?: string
  type?: string
}

export interface ApiErrorEnvelope {
  success?: boolean
  error?: {
    code?: string
    message?: string
    details?: unknown
  }
  request_id?: string | null
}
