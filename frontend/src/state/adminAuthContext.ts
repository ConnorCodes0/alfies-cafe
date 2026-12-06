import { createContext, useContext } from 'react'
import type { ManagerOut } from '../api/types'

/**
 * - `loading`: asking the server who is logged in (`GET /api/admin/me`)
 * - `authed`: a manager is logged in
 * - `anon`: not logged in, or the session ended (401 `auth_required`)
 * - `forbidden`: logged in, but not allowed into the admin area (403)
 * - `offline`: couldn't reach the server for the first check
 */
export type AdminAuthStatus = 'loading' | 'authed' | 'anon' | 'forbidden' | 'offline'

/** Why the manager is on the login page: shown as a message there. */
export type AdminLoginReason = 'expired' | 'logged_out'

export interface AdminAuthContextValue {
  status: AdminAuthStatus
  manager: ManagerOut | null
  reason: AdminLoginReason | null
  login: (username: string, password: string) => Promise<ManagerOut>
  logout: () => Promise<void>
  refresh: () => Promise<void>
}

export const AdminAuthContext = createContext<AdminAuthContextValue | null>(null)

export function useAdminAuth(): AdminAuthContextValue {
  const value = useContext(AdminAuthContext)
  if (!value) throw new Error('useAdminAuth must be used inside AdminAuthProvider')
  return value
}
