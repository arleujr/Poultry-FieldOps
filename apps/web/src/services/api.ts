import { appConfig } from '@/config/app'
import type { TokenResponse } from '@/types/api'

const ACCESS_KEY = 'fieldops.access'
const REFRESH_KEY = 'fieldops.refresh'

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly details?: unknown,
  ) {
    super(message)
  }
}

function getToken(key: string): string | null {
  return sessionStorage.getItem(key)
}

export function getAccessToken(): string | null {
  return getToken(ACCESS_KEY)
}

export function storeTokens(tokens: TokenResponse): void {
  sessionStorage.setItem(ACCESS_KEY, tokens.access_token)
  sessionStorage.setItem(REFRESH_KEY, tokens.refresh_token)
}

export function clearTokens(): void {
  sessionStorage.removeItem(ACCESS_KEY)
  sessionStorage.removeItem(REFRESH_KEY)
}

async function parseError(response: Response): Promise<ApiError> {
  let details: unknown
  try {
    details = await response.json()
  } catch {
    details = undefined
  }
  const message =
    typeof details === 'object' && details !== null && 'detail' in details
      ? String(details.detail)
      : `Falha na comunicação (${response.status}).`
  return new ApiError(message, response.status, details)
}

export async function refreshSession(): Promise<boolean> {
  const refreshToken = getToken(REFRESH_KEY)
  if (!refreshToken) return false
  const response = await fetch(`${appConfig.apiBaseUrl}/auth/refresh`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh_token: refreshToken }),
  })
  if (!response.ok) {
    clearTokens()
    return false
  }
  storeTokens((await response.json()) as TokenResponse)
  return true
}

export async function apiRequest<T>(
  path: string,
  init: RequestInit = {},
  retry = true,
): Promise<T> {
  const headers = new Headers(init.headers)
  if (!(init.body instanceof FormData)) headers.set('Content-Type', 'application/json')
  const accessToken = getToken(ACCESS_KEY)
  if (accessToken) headers.set('Authorization', `Bearer ${accessToken}`)
  headers.set('X-Correlation-ID', crypto.randomUUID())

  const response = await fetch(`${appConfig.apiBaseUrl}${path}`, { ...init, headers })
  if (response.status === 401 && retry && (await refreshSession())) {
    return apiRequest<T>(path, init, false)
  }
  if (!response.ok) throw await parseError(response)
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

export async function login(email: string, password: string): Promise<TokenResponse> {
  const response = await fetch(`${appConfig.apiBaseUrl}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  })
  if (!response.ok) throw await parseError(response)
  return (await response.json()) as TokenResponse
}
