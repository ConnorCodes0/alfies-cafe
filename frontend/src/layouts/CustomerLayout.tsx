import { useEffect, useRef } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { AppHeader } from '../components/AppHeader'
import { BasketBar } from '../components/BasketBar'
import { BasketPanel } from '../components/BasketPanel'
import { FullPageMessage } from '../components/FullPageMessage'
import { Spinner } from '../components/Spinner'
import { useSession } from '../state/sessionContext'

export const SESSION_ENDED_TEXT =
  'Your table session has ended. Please rescan the QR code on your table.'

/** Pages that show the basket bar (phone/tablet) and side panel (desktop). */
function showsBasketUi(pathname: string): boolean {
  return pathname === '/menu' || pathname.startsWith('/item/')
}

/**
 * Header, main region and basket UI for every customer page that needs a table session.
 * Handles the global session states (ui-design §4): checking, ended, missing, offline.
 */
export function CustomerLayout() {
  const { status, refresh } = useSession()
  const { pathname } = useLocation()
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
  if (status === 'expired' || status === 'none') {
    return (
      <main className="app-main">
        <FullPageMessage icon="⌛" heading={status === 'expired' ? 'Session ended' : 'Scan to order'}>
          <p>
            {status === 'expired'
              ? SESSION_ENDED_TEXT
              : 'Please scan the QR code on your table to start ordering.'}
          </p>
        </FullPageMessage>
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
          <p>Check your signal and try again. Your basket is saved.</p>
        </FullPageMessage>
      </main>
    )
  }

  const withBasket = showsBasketUi(pathname)
  return (
    <div className="app-shell">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <AppHeader />
      <main
        id="main"
        ref={mainRef}
        tabIndex={-1}
        className={`app-main${withBasket ? ' app-main--with-panel' : ''}`}
      >
        <div className="app-content">
          <Outlet />
        </div>
        {withBasket && <BasketPanel />}
      </main>
      {withBasket && <BasketBar />}
    </div>
  )
}
