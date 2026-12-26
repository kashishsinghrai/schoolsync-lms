// HTTP API client with single-flight refresh queue, CSRF attachment, and typed FastAPI error mapping.

import {
  clearAccessToken,
  getAccessToken,
  isAccessTokenExpiringSoon,
  readCsrfToken,
  setAccessToken,
} from '../auth/tokenStore'
import { getWebConfig } from '../config/env'
import type {
  ApiErrorEnvelope,
  FastApiValidationItem,
  TokenSessionResponse,
} from '../types/auth'

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details: unknown
  readonly requestId: string | null
  readonly retryAfterSeconds: number | null

  constructor(params: {
    status: number
    code: string
    message: string
    details?: unknown
    requestId?: string | null
    retryAfterSeconds?: number | null
  }) {
    super(params.message)
    this.name = 'ApiError'
    this.status = params.status
    this.code = params.code
    this.details = params.details ?? null
    this.requestId = params.requestId ?? null
    this.retryAfterSeconds = params.retryAfterSeconds ?? null
  }
}

export function extractFieldErrors(error: unknown): Record<string, string> {
  if (!(error instanceof ApiError) || !Array.isArray(error.details)) {
    return {}
  }
  const map: Record<string, string> = {}
  for (const rawItem of error.details) {
    const item = rawItem as FastApiValidationItem
    if (!item || typeof item.msg !== 'string' || !Array.isArray(item.loc) || item.loc.length === 0) {
      continue
    }
    const fieldName = String(item.loc[item.loc.length - 1])
    if (fieldName && !map[fieldName]) {
      map[fieldName] = item.msg
    }
  }
  return map
}

interface SessionLifecycleHooks {
  onRefreshed?: (session: TokenSessionResponse) => void
  onInvalidated?: (code: string, message: string) => void
}

let lifecycleHooks: SessionLifecycleHooks = {}
let inFlightRefresh: Promise<TokenSessionResponse | null> | null = null
let retryDelayBaseMs = 150

export function setSessionLifecycleHooks(hooks: SessionLifecycleHooks): void {
  lifecycleHooks = hooks
}

export function configureRefreshRetryDelayForTests(delayMs: number): void {
  retryDelayBaseMs = delayMs
}

export function resetApiClientForTests(): void {
  inFlightRefresh = null
  lifecycleHooks = {}
  retryDelayBaseMs = 150
  clearAccessToken()
}

export function buildApiUrl(path: string): string {
  const { apiBaseUrl } = getWebConfig()
  const normalizedPath = path.startsWith('/') ? path : `/${path}`
  return `${apiBaseUrl}${normalizedPath}`
}

async function parseErrorResponse(response: Response): Promise<ApiError> {
  let payload: ApiErrorEnvelope | null
  try {
    payload = (await response.json()) as ApiErrorEnvelope
  } catch {
    payload = null
  }

  const retryHeader = response.headers.get('Retry-After')
  const parsedRetry = retryHeader ? Number.parseInt(retryHeader, 10) : Number.NaN
  const retryAfterSeconds = Number.isFinite(parsedRetry) ? parsedRetry : null

  const code = payload?.error?.code || `HTTP_${response.status}`
  const message =
    payload?.error?.message ||
    (response.status === 429
      ? 'Too many attempts. Please wait briefly before trying again.'
      : 'Request could not be completed.')
  const requestId = payload?.request_id ?? response.headers.get('X-Request-Id')

  return new ApiError({
    status: response.status,
    code,
    message,
    details: payload?.error?.details ?? null,
    requestId,
    retryAfterSeconds,
  })
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => {
    setTimeout(resolve, ms)
  })
}

const TERMINAL_INVALIDATION_CODES = new Set([
  'TOKEN_REUSE_DETECTED',
  'TOKEN_REVOKED',
  'INVALID_REFRESH_TOKEN',
  'REFRESH_TOKEN_EXPIRED',
  'CSRF_VALIDATION_FAILED',
  'CONSENT_REQUIRED',
  'ACCOUNT_INACTIVE',
  'SCHOOL_SUSPENDED',
  'SCHOOL_REJECTED',
])

async function sendRefreshPost(csrfToken: string): Promise<Response> {
  return fetch(buildApiUrl('/api/v1/auth/refresh'), {
    method: 'POST',
    credentials: 'include',
    headers: {
      'X-CSRF-Token': csrfToken,
    },
  })
}

async function executeSingleFlightRefresh(): Promise<TokenSessionResponse | null> {
  const csrfToken = readCsrfToken()
  if (!csrfToken) {
    clearAccessToken()
    return null
  }

  let response: Response
  try {
    response = await sendRefreshPost(csrfToken)
  } catch {
    return null
  }

  // Handle cross-tab 10s rotation grace cleanly: pause briefly so cookie jar updates, then retry once.
  if (response.status === 409) {
    const conflictErr = await parseErrorResponse(response)
    if (conflictErr.code === 'REFRESH_CONCURRENT_RETRY') {
      const jitterMs = retryDelayBaseMs > 0 ? Math.floor(Math.random() * 100) : 0
      await sleep(retryDelayBaseMs + jitterMs)
      const latestCsrf = readCsrfToken()
      if (!latestCsrf) {
        clearAccessToken()
        return null
      }
      try {
        response = await sendRefreshPost(latestCsrf)
      } catch {
        return null
      }
    } else {
      clearAccessToken()
      lifecycleHooks.onInvalidated?.(conflictErr.code, conflictErr.message)
      return null
    }
  }

  if (!response.ok) {
    const err = await parseErrorResponse(response)
    clearAccessToken()
    if (TERMINAL_INVALIDATION_CODES.has(err.code) || response.status === 401) {
      lifecycleHooks.onInvalidated?.(err.code, err.message)
    }
    return null
  }

  const session = (await response.json()) as TokenSessionResponse
  setAccessToken(session.access_token, session.expires_in)
  lifecycleHooks.onRefreshed?.(session)
  return session
}

export function singleFlightRefresh(): Promise<TokenSessionResponse | null> {
  if (!inFlightRefresh) {
    inFlightRefresh = executeSingleFlightRefresh().finally(() => {
      inFlightRefresh = null
    })
  }
  return inFlightRefresh
}

export interface ApiRequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE'
  body?: unknown
  auth?: boolean
  csrf?: boolean
  skipRefreshOn401?: boolean
  signal?: AbortSignal
}

export async function apiRequest<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
  const {
    method = 'GET',
    body,
    auth = false,
    csrf = false,
    skipRefreshOn401 = false,
    signal,
  } = options

  const makeHeaders = (tokenOverride?: string | null): Headers => {
    const headers = new Headers()
    if (body !== undefined) {
      headers.set('Content-Type', 'application/json')
    }
    if (auth) {
      const token = tokenOverride ?? getAccessToken()
      if (token) {
        headers.set('Authorization', `Bearer ${token}`)
      }
    }
    if (csrf) {
      const csrfToken = readCsrfToken()
      if (csrfToken) {
        headers.set('X-CSRF-Token', csrfToken)
      }
    }
    return headers
  }

  if (auth && (!getAccessToken() || isAccessTokenExpiringSoon(60)) && readCsrfToken()) {
    await singleFlightRefresh()
  }

  const serializedBody = body !== undefined ? JSON.stringify(body) : undefined
  let response = await fetch(buildApiUrl(path), {
    method,
    credentials: 'include',
    headers: makeHeaders(),
    body: serializedBody,
    signal,
  })

  if (response.status === 401 && auth && !skipRefreshOn401) {
    const refreshed = await singleFlightRefresh()
    if (refreshed) {
      response = await fetch(buildApiUrl(path), {
        method,
        credentials: 'include',
        headers: makeHeaders(refreshed.access_token),
        body: serializedBody,
        signal,
      })
    }
  }

  if (!response.ok) {
    throw await parseErrorResponse(response)
  }

  if (response.status === 204) {
    return undefined as T
  }
  return (await response.json()) as T
}
