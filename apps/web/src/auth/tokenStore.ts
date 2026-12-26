// Strictly in-memory access token storage and safe double-submit CSRF cookie reader.

export const CSRF_COOKIE_NAME = 'schoolsync_csrf'

let accessToken: string | null = null
let accessTokenExpiresAtMs: number | null = null

export function getAccessToken(): string | null {
  return accessToken
}

export function setAccessToken(token: string, expiresInSeconds: number): void {
  accessToken = token
  accessTokenExpiresAtMs = Date.now() + Math.max(expiresInSeconds, 1) * 1000
}

export function clearAccessToken(): void {
  accessToken = null
  accessTokenExpiresAtMs = null
}

export function isAccessTokenExpiringSoon(windowSeconds = 60): boolean {
  if (!accessToken || accessTokenExpiresAtMs === null) {
    return false
  }
  return Date.now() + windowSeconds * 1000 >= accessTokenExpiresAtMs
}

export function readCookieValue(cookieName: string, rawCookieString?: string): string | null {
  const source =
    rawCookieString !== undefined
      ? rawCookieString
      : typeof document !== 'undefined'
        ? document.cookie
        : ''
  if (!source) {
    return null
  }
  const pairs = source.split(';')
  for (const part of pairs) {
    const eqIdx = part.indexOf('=')
    if (eqIdx === -1) {
      continue
    }
    const name = part.slice(0, eqIdx).trim()
    if (name !== cookieName) {
      continue
    }
    const rawValue = part.slice(eqIdx + 1).trim()
    if (!rawValue) {
      return null
    }
    try {
      return decodeURIComponent(rawValue)
    } catch {
      return rawValue
    }
  }
  return null
}

export function readCsrfToken(rawCookieString?: string): string | null {
  return readCookieValue(CSRF_COOKIE_NAME, rawCookieString)
}
