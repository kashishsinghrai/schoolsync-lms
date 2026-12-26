// Unit tests for in-memory token storage, CSRF parsing, single-flight refresh, and redirect safety.

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  apiRequest,
  configureRefreshRetryDelayForTests,
  resetApiClientForTests,
  setSessionLifecycleHooks,
  singleFlightRefresh,
} from '../api/client'
import { logoutCurrentSession } from '../api/authApi'
import { sanitizeRedirectPath } from '../auth/redirect'
import {
  clearAccessToken,
  getAccessToken,
  readCsrfToken,
  setAccessToken,
} from '../auth/tokenStore'
import type { TokenSessionResponse } from '../types/auth'

function makeSession(accessToken: string, expiresIn = 900): TokenSessionResponse {
  return {
    access_token: accessToken,
    token_type: 'bearer',
    expires_in: expiresIn,
    user: {
      id: '11111111-1111-1111-1111-111111111111',
      school_id: '22222222-2222-2222-2222-222222222222',
      role: 'SCHOOL_ADMIN',
      full_name: 'Asha Deshmukh',
      email: 'asha@school.edu',
      phone: null,
      username: null,
      must_change_password: false,
      email_verified_at: '2026-12-20T10:00:00Z',
      activated_at: '2026-12-20T10:00:00Z',
      last_login_at: '2026-12-26T06:00:00Z',
    },
    school: {
      id: '22222222-2222-2222-2222-222222222222',
      name: 'Saraswati Vidya Mandir',
      code: 'SVM-PUNE',
      status: 'APPROVED',
    },
  }
}

describe('Auth token store, single-flight refresh, and CSRF client', () => {
  beforeEach(() => {
    resetApiClientForTests()
    configureRefreshRetryDelayForTests(0)
    document.cookie = 'schoolsync_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/'
    localStorage.clear()
    sessionStorage.clear()
  })

  afterEach(() => {
    vi.restoreAllMocks()
    resetApiClientForTests()
  })

  it('keeps access tokens in memory only and never writes to Web Storage', () => {
    const localSetSpy = vi.spyOn(Storage.prototype, 'setItem')
    setAccessToken('mem_access_token_1', 900)

    expect(getAccessToken()).toBe('mem_access_token_1')
    expect(localStorage.length).toBe(0)
    expect(sessionStorage.length).toBe(0)
    expect(localSetSpy).not.toHaveBeenCalled()

    clearAccessToken()
    expect(getAccessToken()).toBeNull()
  })

  it('extracts schoolsync_csrf cleanly from cookie headers', () => {
    expect(
      readCsrfToken('theme=light; schoolsync_csrf=csrf%2Btoken%3Dabc; other=1'),
    ).toBe('csrf+token=abc')
    expect(readCsrfToken('other=value')).toBeNull()
    expect(readCsrfToken('')).toBeNull()
  })

  it('deduplicates concurrent 401 refreshes into one single-flight CSRF POST and retries callers', async () => {
    document.cookie = 'schoolsync_csrf=csrf-live-1; path=/'
    setAccessToken('expired-jwt', 900)

    let protectedCalls = 0
    let refreshCalls = 0

    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (url.endsWith('/api/v1/auth/refresh')) {
        refreshCalls += 1
        const headers = new Headers(init?.headers)
        expect(init?.credentials).toBe('include')
        expect(headers.get('X-CSRF-Token')).toBe('csrf-live-1')
        return new Response(JSON.stringify(makeSession('fresh-jwt')), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        })
      }

      if (url.endsWith('/api/v1/auth/me')) {
        protectedCalls += 1
        const headers = new Headers(init?.headers)
        if (headers.get('Authorization') === 'Bearer expired-jwt') {
          return new Response(
            JSON.stringify({
              success: false,
              error: { code: 'TOKEN_EXPIRED', message: 'Expired access token' },
              request_id: 'req-1',
            }),
            { status: 401, headers: { 'Content-Type': 'application/json' } },
          )
        }
        return new Response(JSON.stringify({ ok: true }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        })
      }

      throw new Error(`Unexpected URL: ${url}`)
    })

    const [resA, resB, resC] = await Promise.all([
      apiRequest<{ ok: boolean }>('/api/v1/auth/me', { auth: true }),
      apiRequest<{ ok: boolean }>('/api/v1/auth/me', { auth: true }),
      apiRequest<{ ok: boolean }>('/api/v1/auth/me', { auth: true }),
    ])

    expect(resA.ok).toBe(true)
    expect(resB.ok).toBe(true)
    expect(resC.ok).toBe(true)
    expect(refreshCalls).toBe(1)
    expect(protectedCalls).toBe(6)
    expect(getAccessToken()).toBe('fresh-jwt')
    expect(fetchMock).toHaveBeenCalledTimes(7)
  })

  it('retries once cleanly when cross-tab refresh returns 409 REFRESH_CONCURRENT_RETRY', async () => {
    document.cookie = 'schoolsync_csrf=csrf-tab-old; path=/'
    let refreshAttempt = 0

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (!url.endsWith('/api/v1/auth/refresh')) {
        throw new Error(`Unexpected URL: ${url}`)
      }
      refreshAttempt += 1
      const headers = new Headers(init?.headers)
      if (refreshAttempt === 1) {
        expect(headers.get('X-CSRF-Token')).toBe('csrf-tab-old')
        document.cookie = 'schoolsync_csrf=csrf-tab-new; path=/'
        return new Response(
          JSON.stringify({
            success: false,
            error: {
              code: 'REFRESH_CONCURRENT_RETRY',
              message: 'Token already rotated; retry with the latest token.',
            },
          }),
          { status: 409, headers: { 'Content-Type': 'application/json' } },
        )
      }
      expect(headers.get('X-CSRF-Token')).toBe('csrf-tab-new')
      return new Response(JSON.stringify(makeSession('recovered-jwt')), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    })

    const session = await singleFlightRefresh()
    expect(session?.access_token).toBe('recovered-jwt')
    expect(getAccessToken()).toBe('recovered-jwt')
    expect(refreshAttempt).toBe(2)
  })

  it('purges memory token and notifies listener on 401 TOKEN_REUSE_DETECTED', async () => {
    document.cookie = 'schoolsync_csrf=csrf-revoked; path=/'
    setAccessToken('stale-jwt', 900)
    const onInvalidated = vi.fn()
    setSessionLifecycleHooks({ onInvalidated })

    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          success: false,
          error: {
            code: 'TOKEN_REUSE_DETECTED',
            message: 'Refresh token reuse detected; session family revoked.',
          },
        }),
        { status: 401, headers: { 'Content-Type': 'application/json' } },
      ),
    )

    const session = await singleFlightRefresh()
    expect(session).toBeNull()
    expect(getAccessToken()).toBeNull()
    expect(onInvalidated).toHaveBeenCalledWith(
      'TOKEN_REUSE_DETECTED',
      'Refresh token reuse detected; session family revoked.',
    )
  })

  it('attaches X-CSRF-Token and credentials on logout', async () => {
    document.cookie = 'schoolsync_csrf=csrf-logout-token; path=/'
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(JSON.stringify({ logged_out: true }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    )

    const res = await logoutCurrentSession()
    expect(res.logged_out).toBe(true)
    const [, init] = fetchSpy.mock.calls[0] ?? []
    expect(init?.credentials).toBe('include')
    const headers = new Headers(init?.headers)
    expect(headers.get('X-CSRF-Token')).toBe('csrf-logout-token')
  })

  it('sanitizes redirect targets to block open redirects', () => {
    expect(sanitizeRedirectPath('/platform', '/')).toBe('/platform')
    expect(sanitizeRedirectPath('/?tab=overview', '/login')).toBe('/?tab=overview')
    expect(sanitizeRedirectPath('//evil.example.com', '/')).toBe('/')
    expect(sanitizeRedirectPath('https://evil.example.com', '/')).toBe('/')
    expect(sanitizeRedirectPath('/\\evil.example.com', '/')).toBe('/')
    expect(sanitizeRedirectPath('http://evil.example.com', '/')).toBe('/')
    expect(sanitizeRedirectPath('/foo:bar', '/')).toBe('/')
    expect(sanitizeRedirectPath('data:text/html,test', '/')).toBe('/')
  })
})
