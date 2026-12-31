// Shared auth React context, consumer hook, and boot reset helper separated for React Fast Refresh.

import { createContext, useContext } from 'react'
import { resetApiClientForTests, singleFlightRefresh } from '../api/client'
import { fetchCurrentPrincipal } from '../api/authApi'
import { clearAccessToken, getAccessToken, readCsrfToken } from './tokenStore'
import type {
  AuthSchool,
  AuthUser,
  PlatformAdminLoginPayload,
  SchoolAdminLoginPayload,
} from '../types/auth'

export type AuthStatus = 'booting' | 'authenticated' | 'unauthenticated'

export interface AuthContextValue {
  status: AuthStatus
  user: AuthUser | null
  school: AuthSchool | null
  sessionNotice: string | null
  manualSignOut: boolean
  clearNotice: () => void
  signInSchoolAdmin: (payload: SchoolAdminLoginPayload) => Promise<AuthUser>
  signInPlatformAdmin: (payload: PlatformAdminLoginPayload) => Promise<AuthUser>
  signOut: () => Promise<void>
  signOutAll: () => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | null>(null)

export interface RestoredSession {
  user: AuthUser
  school: AuthSchool | null
}

let inFlightBootRestore: Promise<RestoredSession | null> | null = null

export function clearBootRestoreState(): void {
  inFlightBootRestore = null
}

export function resetAuthBootstrapForTests(): void {
  inFlightBootRestore = null
  resetApiClientForTests()
}

async function restoreSessionOnce(): Promise<RestoredSession | null> {
  if (!readCsrfToken()) {
    clearAccessToken()
    return null
  }
  const refreshed = await singleFlightRefresh()
  if (!refreshed || !getAccessToken()) {
    return null
  }
  try {
    const me = await fetchCurrentPrincipal()
    return {
      user: me.user,
      school: me.school,
    }
  } catch {
    clearAccessToken()
    return null
  }
}

export function getSharedBootRestore(): Promise<RestoredSession | null> {
  if (!inFlightBootRestore) {
    inFlightBootRestore = restoreSessionOnce().finally(() => {
      inFlightBootRestore = null
    })
  }
  return inFlightBootRestore
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used inside AuthProvider.')
  }
  return ctx
}
