// Typed authentication, verification, session, and password-reset API calls.

import type {
  AcceptInvitePayload,
  AcceptInviteResponse,
  ForgotPasswordPayload,
  ForgotPasswordResponse,
  LogoutAllResponse,
  LogoutResponse,
  MeResponse,
  PlatformAdminLoginPayload,
  RegisterSchoolPayload,
  RegisterSchoolResponse,
  ResetPasswordPayload,
  ResetPasswordResponse,
  SchoolAdminLoginPayload,
  TokenSessionResponse,
  VerifyEmailResponse,
} from '../types/auth'
import { apiRequest } from './client'

export function loginSchoolAdmin(payload: SchoolAdminLoginPayload): Promise<TokenSessionResponse> {
  return apiRequest<TokenSessionResponse>('/api/v1/auth/login', {
    method: 'POST',
    body: payload,
  })
}

export function loginPlatformAdmin(
  payload: PlatformAdminLoginPayload,
): Promise<TokenSessionResponse> {
  return apiRequest<TokenSessionResponse>('/api/v1/platform/auth/login', {
    method: 'POST',
    body: payload,
  })
}

export function fetchCurrentPrincipal(): Promise<MeResponse> {
  return apiRequest<MeResponse>('/api/v1/auth/me', {
    method: 'GET',
    auth: true,
  })
}

export function logoutCurrentSession(): Promise<LogoutResponse> {
  return apiRequest<LogoutResponse>('/api/v1/auth/logout', {
    method: 'POST',
    csrf: true,
  })
}

export function logoutAllSessions(): Promise<LogoutAllResponse> {
  return apiRequest<LogoutAllResponse>('/api/v1/auth/logout-all', {
    method: 'POST',
    auth: true,
  })
}

export function verifySchoolAdminEmail(token: string): Promise<VerifyEmailResponse> {
  return apiRequest<VerifyEmailResponse>('/api/v1/auth/verify-email', {
    method: 'POST',
    body: { token },
  })
}

export function requestForgotPassword(
  payload: ForgotPasswordPayload,
): Promise<ForgotPasswordResponse> {
  return apiRequest<ForgotPasswordResponse>('/api/v1/auth/forgot-password', {
    method: 'POST',
    body: payload,
  })
}

export function resetPasswordWithToken(
  payload: ResetPasswordPayload,
): Promise<ResetPasswordResponse> {
  return apiRequest<ResetPasswordResponse>('/api/v1/auth/reset-password', {
    method: 'POST',
    body: payload,
  })
}

export function registerSchool(
  payload: RegisterSchoolPayload,
): Promise<RegisterSchoolResponse> {
  return apiRequest<RegisterSchoolResponse>('/api/v1/auth/register-school', {
    method: 'POST',
    body: payload,
  })
}

export function acceptOnboardingInvite(
  payload: AcceptInvitePayload,
): Promise<AcceptInviteResponse> {
  return apiRequest<AcceptInviteResponse>('/api/v1/auth/accept-invite', {
    method: 'POST',
    body: payload,
  })
}
