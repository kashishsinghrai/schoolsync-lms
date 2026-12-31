// Safe post-login redirect validator and role-to-home route helpers.

import type { UserRole } from '../types/auth'

export function isAdminWebRole(role: UserRole): role is 'SCHOOL_ADMIN' | 'SUPER_ADMIN' {
  return role === 'SCHOOL_ADMIN' || role === 'SUPER_ADMIN'
}

export function defaultRouteForRole(role: UserRole): string {
  if (role === 'SUPER_ADMIN') {
    return '/platform'
  }
  if (role === 'SCHOOL_ADMIN') {
    return '/'
  }
  return '/unsupported-role'
}

export function loginRouteForPath(pathname: string): string {
  return pathname.startsWith('/platform') ? '/platform/login' : '/login'
}

export function scopeRedirectPathForRole(
  candidate: string | null | undefined,
  role: UserRole,
): string {
  const fallback = defaultRouteForRole(role)
  const sanitized = sanitizeRedirectPath(candidate, fallback)
  if (role === 'SUPER_ADMIN') {
    return sanitized.startsWith('/platform') ? sanitized : fallback
  }
  if (role === 'SCHOOL_ADMIN') {
    return sanitized.startsWith('/platform') ? fallback : sanitized
  }
  return fallback
}

export function isNextCompatibleWithPortal(
  candidate: string | null | undefined,
  portal: 'SCHOOL_ADMIN' | 'SUPER_ADMIN',
): boolean {
  const sanitized = sanitizeRedirectPath(candidate, '')
  if (!sanitized) {
    return false
  }
  return portal === 'SUPER_ADMIN'
    ? sanitized.startsWith('/platform')
    : !sanitized.startsWith('/platform')
}

/**
 * Only permit relative single-leading-slash paths to prevent open redirects after sign-in.
 */
export function sanitizeRedirectPath(
  candidate: string | null | undefined,
  fallback: string,
): string {
  if (!candidate) {
    return fallback
  }
  const trimmed = candidate.trim()
  if (
    !trimmed.startsWith('/') ||
    trimmed.startsWith('//') ||
    trimmed.startsWith('/\\') ||
    trimmed.includes('\\')
  ) {
    return fallback
  }
  for (let i = 0; i < trimmed.length; i += 1) {
    if (trimmed.charCodeAt(i) < 32) {
      return fallback
    }
  }
  const pathOnly = trimmed.split(/[?#]/, 1)[0] ?? ''
  if (pathOnly.includes(':')) {
    return fallback
  }
  return trimmed
}
