import { createContext, useContext } from 'react'
import type { SessionOut } from '../api/types'

/**
 * - `loading`: checking the session cookie
 * - `active`: a valid table session
 * - `expired`: the session ended (401 `session_expired`)
 * - `none`: no session yet (401 `session_required`): scan the QR code
 * - `offline`: couldn't reach the server on the first check
 */
export type SessionStatus = 'loading' | 'active' | 'expired' | 'none' | 'offline'

export interface SessionContextValue {
  status: SessionStatus
  tableNumber: number | null
  /** Increases after every successful session check; data providers reload on change. */
  revision: number
  start: (qrReference: string) => Promise<SessionOut>
  refresh: () => Promise<void>
}

export const SessionContext = createContext<SessionContextValue | null>(null)

export function useSession(): SessionContextValue {
  const value = useContext(SessionContext)
  if (!value) throw new Error('useSession must be used inside SessionProvider')
  return value
}
