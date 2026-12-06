import { useEffect, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { Toast } from '../components/Toast'
import { BasketProvider } from '../state/BasketProvider'
import { SessionProvider } from '../state/SessionProvider'
import { ToastProvider } from '../state/ToastProvider'
import { useToast } from '../state/toastContext'

export const OFFLINE_MESSAGE = "You're offline — your basket is saved"

/** Q14: tell the customer when the connection drops. On reconnect `SessionProvider`
 * re-checks the session and `BasketProvider` reloads the basket. */
function ConnectionWatcher() {
  const { showToast } = useToast()
  useEffect(() => {
    const onOffline = () => showToast(OFFLINE_MESSAGE)
    const onOnline = () => showToast("You're back online")
    window.addEventListener('offline', onOffline)
    window.addEventListener('online', onOnline)
    return () => {
      window.removeEventListener('offline', onOffline)
      window.removeEventListener('online', onOnline)
    }
  }, [showToast])
  return null
}

/** App-wide providers: toast, table session and the server-side basket. */
export function RootLayout() {
  // Opened from a QR code: the landing page starts a new session itself, so skip the
  // cookie check (it could otherwise finish last and hide the new session).
  const { pathname } = useLocation()
  const [openedFromQr] = useState(() => pathname.startsWith('/t/'))
  return (
    <ToastProvider>
      <SessionProvider skipInitialCheck={openedFromQr}>
        <BasketProvider>
          <ConnectionWatcher />
          <Outlet />
          <Toast />
        </BasketProvider>
      </SessionProvider>
    </ToastProvider>
  )
}
