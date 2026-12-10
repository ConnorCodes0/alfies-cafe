/**
 * Small typed `fetch` wrapper for the customer and admin APIs.
 *
 * - Same-origin `/api` (Vite proxies it in development), cookies included so the
 *   HttpOnly session cookie is sent (FR1, Q14).
 * - Every non-2xx response becomes an `ApiError` built from `{detail: {code, message}}`.
 * - A network failure becomes `ApiError` with status 0 and code `network_error`.
 * - A 401 `session_required` / `session_expired` also notifies the session handler, so
 *   any page can show the "session ended" screen.
 * - A 401 `auth_required` (admin) notifies the admin auth handler, which sends the
 *   manager back to the login page (NFR7). `Retry-After` is kept for the 429 countdown.
 */
import type { ErrorDetail } from './types'

export const API_BASE = '/api'

export const SESSION_ERROR_CODES = new Set(['session_required', 'session_expired'])

/** Admin (Phase 8): 401 `auth_required` means the manager's admin session has ended. */
export const ADMIN_AUTH_ERROR_CODE = 'auth_required'

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly detail: ErrorDetail
  /** Seconds from the `Retry-After` header (429 `too_many_attempts`), if sent. */
  readonly retryAfter: number | null

  constructor(status: number, detail: ErrorDetail, retryAfter: number | null = null) {
    super(detail.message)
    this.name = 'ApiError'
    this.status = status
    this.code = detail.code
    this.detail = detail
    this.retryAfter = retryAfter
  }

  get isAdminAuthError(): boolean {
    return this.status === 401 && this.code === ADMIN_AUTH_ERROR_CODE
  }

  get isForbidden(): boolean {
    return this.status === 403
  }

  get isNetworkError(): boolean {
    return this.status === 0
  }

  get isSessionError(): boolean {
    return this.status === 401 && SESSION_ERROR_CODES.has(this.code)
  }

  get isServerError(): boolean {
    return this.status >= 500
  }
}

export const GENERIC_ERROR_MESSAGE = 'Something went wrong. Please try again.'

type SessionErrorHandler = (error: ApiError) => void
let sessionErrorHandler: SessionErrorHandler | null = null

/** Registered by `SessionProvider`; called on any 401 session error. */
export function setSessionErrorHandler(handler: SessionErrorHandler | null): void {
  sessionErrorHandler = handler
}

let adminAuthErrorHandler: SessionErrorHandler | null = null

/** Registered by `AdminAuthProvider`; called on any 401 `auth_required` (session ended). */
export function setAdminAuthErrorHandler(handler: SessionErrorHandler | null): void {
  adminAuthErrorHandler = handler
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  body?: unknown
  signal?: AbortSignal
  /** Don't notify the session / admin auth handlers on 401 (used by the checks themselves). */
  quietSessionErrors?: boolean
}

function parseRetryAfter(value: string | null): number | null {
  if (!value) return null
  const seconds = Number.parseInt(value, 10)
  return Number.isFinite(seconds) && seconds >= 0 ? seconds : null
}

function toErrorDetail(status: number, payload: unknown): ErrorDetail {
  if (payload && typeof payload === 'object' && 'detail' in payload) {
    const detail = (payload as { detail: unknown }).detail
    if (detail && typeof detail === 'object' && 'code' in detail) {
      return detail as ErrorDetail
    }
    if (typeof detail === 'string') {
      return { code: `http_${status}`, message: detail }
    }
  }
  return { code: `http_${status}`, message: GENERIC_ERROR_MESSAGE }
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, signal, quietSessionErrors = false } = options
  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      credentials: 'include',
      headers: body === undefined ? { Accept: 'application/json' } : {
        Accept: 'application/json',
        'Content-Type': 'application/json',
      },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
    })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ApiError(0, {
      code: 'network_error',
      message: "Can't connect. Check your signal and try again.",
    })
  }

  const text = await response.text()
  let payload: unknown = null
  if (text) {
    try {
      payload = JSON.parse(text)
    } catch {
      payload = null
    }
  }

  if (!response.ok) {
    const error = new ApiError(
      response.status,
      toErrorDetail(response.status, payload),
      parseRetryAfter(response.headers.get('Retry-After')),
    )
    if (!quietSessionErrors) {
      if (error.isSessionError) sessionErrorHandler?.(error)
      if (error.isAdminAuthError) adminAuthErrorHandler?.(error)
    }
    throw error
  }
  return payload as T
}

export function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

/** A customer-friendly message for any error. */
export function errorMessage(error: unknown): string {
  if (error instanceof ApiError && !error.isServerError) return error.message
  return GENERIC_ERROR_MESSAGE
}
