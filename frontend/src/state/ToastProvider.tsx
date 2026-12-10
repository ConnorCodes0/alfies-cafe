import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { ToastContext, type ToastContextValue, type ToastMessage } from './toastContext'

export const TOAST_DURATION_MS = 4000

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<ToastMessage | null>(null)
  const nextId = useRef(0)

  const showToast = useCallback((text: string) => {
    nextId.current += 1
    setToast({ id: nextId.current, text })
  }, [])
  const dismissToast = useCallback(() => setToast(null), [])

  // Auto-hide after 4 s (ui-design §4).
  useEffect(() => {
    if (!toast) return
    const timer = window.setTimeout(() => setToast(null), TOAST_DURATION_MS)
    return () => window.clearTimeout(timer)
  }, [toast])

  const value = useMemo<ToastContextValue>(
    () => ({ toast, showToast, dismissToast }),
    [toast, showToast, dismissToast],
  )
  return <ToastContext.Provider value={value}>{children}</ToastContext.Provider>
}
