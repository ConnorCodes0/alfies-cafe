import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { ApiError, setSessionErrorHandler } from '../api/client'
import { getCurrentSession, startSession } from '../api/session'
import type { SessionOut } from '../api/types'
import { SessionContext, type SessionContextValue, type SessionStatus } from './sessionContext'

interface SessionState {
  status: SessionStatus
  tableNumber: number | null
  revision: number
}

function statusForError(error: ApiError): SessionStatus {
  return error.code === 'session_required' ? 'none' : 'expired'
}

interface Props {
  children: ReactNode
  /** Skip the first check (the QR landing page starts the session itself). */
  skipInitialCheck?: boolean
}

/**
 * The customer's table session (FR1, FR2). The session ID lives only in an HttpOnly
 * cookie; this provider only knows whether it is valid and the table number.
 * Q14: re-checked on mount and whenever the browser comes back online.
 */
export function SessionProvider({ children, skipInitialCheck = false }: Props) {
  const [state, setState] = useState<SessionState>({
    status: 'loading',
    tableNumber: null,
    revision: 0,
  })
  // Only the latest request may change the state (a reload check can't undo a new scan).
  const sequence = useRef(0)

  const applySession = useCallback((session: SessionOut) => {
    setState((previous) => ({
      status: 'active',
      tableNumber: session.table_number,
      revision: previous.revision + 1,
    }))
  }, [])

  const refresh = useCallback(async () => {
    const id = ++sequence.current
    try {
      const session = await getCurrentSession()
      if (id === sequence.current) applySession(session)
    } catch (error) {
      if (id !== sequence.current) return
      if (error instanceof ApiError && error.isSessionError) {
        const status = statusForError(error)
        setState((previous) => ({ ...previous, status, tableNumber: null }))
      } else {
        // Network or server problem: keep an active session (the basket is saved on the
        // server); only show the offline screen if we never had one.
        setState((previous) =>
          previous.status === 'active' ? previous : { ...previous, status: 'offline' },
        )
      }
    }
  }, [applySession])

  const start = useCallback(
    async (qrReference: string) => {
      const id = ++sequence.current
      const session = await startSession(qrReference)
      if (id === sequence.current) applySession(session)
      return session
    },
    [applySession],
  )

  useEffect(() => {
    setSessionErrorHandler((error) => {
      sequence.current += 1
      setState((previous) => ({ ...previous, status: statusForError(error), tableNumber: null }))
    })
    return () => setSessionErrorHandler(null)
  }, [])

  useEffect(() => {
    // Syncing with the server: state only changes after the request's `await`.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (!skipInitialCheck) void refresh()
    const onOnline = () => void refresh()
    window.addEventListener('online', onOnline)
    return () => window.removeEventListener('online', onOnline)
  }, [refresh, skipInitialCheck])

  const value = useMemo<SessionContextValue>(
    () => ({ ...state, start, refresh }),
    [state, start, refresh],
  )
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>
}
