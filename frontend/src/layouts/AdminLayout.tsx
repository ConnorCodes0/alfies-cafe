import { useEffect, useRef, useState } from 'react'
import { Navigate, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { FullPageMessage } from '../components/FullPageMessage'
import { NotAuthorised } from '../components/NotAuthorised'
import { Spinner } from '../components/Spinner'
import { useAdminAuth } from '../state/adminAuthContext'

/**
 * Guard and header for every logged-in admin page (NFR7, ui-design §7).
 * - checking → spinner; not logged in / session ended → `/admin/login`;
 *   403 → "Not authorised"; can't connect → retry.
 */
export function AdminLayout() {
  const { status, manager, reason, logout, refresh } = useAdminAuth()
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const [loggingOut, setLoggingOut] = useState(false)
  const mainRef = useRef<HTMLElement>(null)
  const firstRender = useRef(true)

  // Move focus to the new page's content after client-side navigation (screen readers).
  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false
      return
    }
    mainRef.current?.focus()
  }, [pathname])

  if (status === 'loading') {
    return (
      <div className="page-loading">
        <Spinner label="Loading…" />
      </div>
    )
  }
  if (status === 'anon') {
    return <Navigate to="/admin/login" replace state={{ reason, from: pathname }} />
  }
  if (status === 'forbidden') {
    return (
      <main className="app-main">
        <NotAuthorised />
      </main>
    )
  }
  if (status === 'offline') {
    return (
      <main className="app-main">
        <FullPageMessage
          icon="📶"
          heading="Can't connect"
          action={
            <button type="button" className="button" onClick={() => void refresh()}>
              Try again
            </button>
          }
        >
          <p>We couldn&apos;t reach the server. Check the connection and try again.</p>
        </FullPageMessage>
      </main>
    )
  }

  const handleLogout = async () => {
    setLoggingOut(true)
    try {
      await logout()
    } catch {
      // The local state is cleared anyway; the login page says "You've logged out".
    }
    navigate('/admin/login', { replace: true, state: { reason: 'logged_out' } })
  }

  return (
    <div className="app-shell admin-shell">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <header className="app-header">
        <div className="app-header__inner">
          <span className="app-header__brand">Alfie&apos;s Café — Admin</span>
          <nav aria-label="Admin" className="admin-nav">
            <NavLink to="/admin" end className="admin-nav__link">
              Items
            </NavLink>
            <NavLink to="/admin/orders" className="admin-nav__link">
              Orders
            </NavLink>
          </nav>
          <span className="admin-header__user">{manager?.username}</span>
          <button
            type="button"
            className="button button--secondary button--small"
            onClick={() => void handleLogout()}
            disabled={loggingOut}
          >
            {loggingOut ? <Spinner label="Logging out…" /> : 'Log out'}
          </button>
        </div>
      </header>
      <main id="main" ref={mainRef} tabIndex={-1} className="app-main">
        <div className="app-content">
          <Outlet />
        </div>
      </main>
    </div>
  )
}
