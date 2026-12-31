// React authentication provider component managing boot session restore, memory tokens, and logout.

import { useCallback, useEffect, useState, type ReactNode } from 'react'
import {
  loginPlatformAdmin,
  loginSchoolAdmin,
  logoutAllSessions,
  logoutCurrentSession,
} from '../api/authApi'
import { setSessionLifecycleHooks } from '../api/client'
import type {
  AuthSchool,
  AuthUser,
  PlatformAdminLoginPayload,
  SchoolAdminLoginPayload,
} from '../types/auth'
import { clearAccessToken, setAccessToken } from './tokenStore'
import {
  AuthContext,
  clearBootRestoreState,
  getSharedBootRestore,
  type AuthStatus,
} from './useAuth'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>('booting')
  const [user, setUser] = useState<AuthUser | null>(null)
  const [school, setSchool] = useState<AuthSchool | null>(null)
  const [sessionNotice, setSessionNotice] = useState<string | null>(null)
  const [manualSignOut, setManualSignOut] = useState(false)

  useEffect(() => {
    let active = true

    setSessionLifecycleHooks({
      onRefreshed: (session) => {
        if (!active) {
          return
        }
        setUser(session.user)
        setSchool(session.school)
        setStatus('authenticated')
      },
      onInvalidated: (_code, message) => {
        if (!active) {
          return
        }
        setUser(null)
        setSchool(null)
        setStatus('unauthenticated')
        setSessionNotice(message || 'Your session ended. Please sign in again.')
      },
    })

    // Share one boot restore promise so React StrictMode double-mounts never trigger duplicate refreshes.
    void getSharedBootRestore().then((restored) => {
      if (!active) {
        return
      }
      if (restored) {
        setUser(restored.user)
        setSchool(restored.school)
        setManualSignOut(false)
        setStatus('authenticated')
      } else {
        setUser(null)
        setSchool(null)
        setStatus('unauthenticated')
      }
    })

    return () => {
      active = false
      setSessionLifecycleHooks({})
    }
  }, [])

  const clearNotice = useCallback(() => {
    setSessionNotice(null)
  }, [])

  const signInSchoolAdmin = useCallback(async (payload: SchoolAdminLoginPayload) => {
    const session = await loginSchoolAdmin(payload)
    setAccessToken(session.access_token, session.expires_in)
    setUser(session.user)
    setSchool(session.school)
    setSessionNotice(null)
    setManualSignOut(false)
    setStatus('authenticated')
    return session.user
  }, [])

  const signInPlatformAdmin = useCallback(async (payload: PlatformAdminLoginPayload) => {
    const session = await loginPlatformAdmin(payload)
    setAccessToken(session.access_token, session.expires_in)
    setUser(session.user)
    setSchool(session.school)
    setSessionNotice(null)
    setManualSignOut(false)
    setStatus('authenticated')
    return session.user
  }, [])

  const signOut = useCallback(async () => {
    setManualSignOut(true)
    try {
      await logoutCurrentSession()
    } catch {
      // Clear local session even if the network request fails.
    } finally {
      clearAccessToken()
      clearBootRestoreState()
      setUser(null)
      setSchool(null)
      setStatus('unauthenticated')
    }
  }, [])

  const signOutAll = useCallback(async () => {
    setManualSignOut(true)
    try {
      await logoutAllSessions()
    } catch {
      // Always purge local memory tokens after user-initiated sign out.
    } finally {
      clearAccessToken()
      clearBootRestoreState()
      setUser(null)
      setSchool(null)
      setSessionNotice('Signed out from all active devices.')
      setStatus('unauthenticated')
    }
  }, [])

  return (
    <AuthContext.Provider
      value={{
        status,
        user,
        school,
        sessionNotice,
        manualSignOut,
        clearNotice,
        signInSchoolAdmin,
        signInPlatformAdmin,
        signOut,
        signOutAll,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}
