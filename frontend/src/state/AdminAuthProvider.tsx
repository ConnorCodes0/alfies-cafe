import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import * as adminApi from '../api/admin'
import { ApiError, setAdminAuthErrorHandler } from '../api/client'
import type { ManagerOut } from '../api/types'
import {
  AdminAuthContext,
  type AdminAuthContextValue,
  type AdminAuthStatus,
  type AdminLoginReason,
} from './adminAuthContext'

interface AuthState {
  status: AdminAuthStatus
  manager: ManagerOut | null
  reason: AdminLoginReason | null
}

/**
 * The manager's admin session (NFR7, UC-11). Separate from the customer table session.
 * The token lives only in the HttpOnly `alfies_admin` cookie; this provider asks
 * `GET /api/admin/me` who is logged in. The server decides when the session ends (8 h
 * absolute / 30 min idle): any 401 `auth_required` ends it here, with a message on the
 * login page. There is no silent client-side timer (ui-design §8 "Timeouts").
 */
export function AdminAuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({ status: 'loading', manager: null, reason: null })
  // Only the latest request may change the state (a slow /me can't undo a login).
  const sequence = useRef(0)

  const refresh = useCallback(async () => {
    const id = ++sequence.current
    try {
      const manager = await adminApi.getCurrentManager()
      if (id === sequence.current) setState({ status: 'authed', manager, reason: null })
    } catch (error) {
      if (id !== sequence.current) return
      if (error instanceof ApiError && error.status === 401) {
        setState((previous) => ({ ...previous, status: 'anon', manager: null }))
      } else if (error instanceof ApiError && error.isForbidden) {
        setState((previous) => ({ ...previous, status: 'forbidden', manager: null }))
      } else {
        setState((previous) => ({ ...previous, status: 'offline' }))
      }
    }
  }, [])

  const login = useCallback(async (username: string, password: string) => {
    const id = ++sequence.current
    const result = await adminApi.login(username, password)
    if (id === sequence.current) setState({ status: 'authed', manager: result.manager, reason: null })
    return result.manager
  }, [])

  const logout = useCallback(async () => {
    sequence.current += 1
    try {
      await adminApi.logout()
    } finally {
      // Even if the request failed, forget the manager here; the cookie is HttpOnly.
      setState({ status: 'anon', manager: null, reason: 'logged_out' })
    }
  }, [])

  useEffect(() => {
    setAdminAuthErrorHandler(() => {
      sequence.current += 1
      setState((previous) =>
        previous.status === 'authed'
          ? { status: 'anon', manager: null, reason: 'expired' }
          : { ...previous, status: 'anon', manager: null },
      )
    })
    return () => setAdminAuthErrorHandler(null)
  }, [])

  useEffect(() => {
    // Syncing with the server: state only changes after the request's `await`.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void refresh()
  }, [refresh])

  const value = useMemo<AdminAuthContextValue>(
    () => ({ ...state, login, logout, refresh }),
    [state, login, logout, refresh],
  )
  return <AdminAuthContext.Provider value={value}>{children}</AdminAuthContext.Provider>
}
