import { apiRequest } from './client'
import type { SessionOut, StartSessionRequest } from './types'

/** FR1, FR2: turn the QR reference into a table session (sets the HttpOnly cookie). */
export function startSession(qrReference: string): Promise<SessionOut> {
  const body: StartSessionRequest = { qr_reference: qrReference }
  return apiRequest<SessionOut>('/sessions', { method: 'POST', body, quietSessionErrors: true })
}

/** Q14: restore the session after a reload or reconnect. */
export function getCurrentSession(): Promise<SessionOut> {
  return apiRequest<SessionOut>('/sessions/current', { quietSessionErrors: true })
}
