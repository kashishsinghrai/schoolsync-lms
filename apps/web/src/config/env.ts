// Environment configuration reader with safe local API origin default.

export interface WebConfig {
  apiBaseUrl: string
}

export function getWebConfig(): WebConfig {
  const configured = (import.meta.env.VITE_API_BASE_URL ?? '').trim().replace(/\/+$/, '')
  return {
    // Empty string lets Vite dev proxy handle /api on same origin when no override is set.
    apiBaseUrl: configured,
  }
}
