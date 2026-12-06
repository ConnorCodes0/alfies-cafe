import { Outlet } from 'react-router-dom'
import { Toast } from '../components/Toast'
import { AdminAuthProvider } from '../state/AdminAuthProvider'
import { ToastProvider } from '../state/ToastProvider'

/** Providers for every `/admin` page: toast and the manager's admin session. The customer
 * table session and basket are not loaded here. */
export function AdminRoot() {
  return (
    <ToastProvider>
      <AdminAuthProvider>
        <Outlet />
        <Toast />
      </AdminAuthProvider>
    </ToastProvider>
  )
}
