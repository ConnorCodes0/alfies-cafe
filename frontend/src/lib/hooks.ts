import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

const APP_NAME = "Alfie's Café"

/** Each page sets a unique document title (WCAG 2.4.2). */
export function useDocumentTitle(title: string): void {
  useEffect(() => {
    document.title = title ? `${title} · ${APP_NAME}` : APP_NAME
  }, [title])
}

/** The value, but only after it has stopped changing for `delayMs` (search, 300 ms). */
export function useDebouncedValue<T>(value: T, delayMs: number): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(value), delayMs)
    return () => window.clearTimeout(timer)
  }, [value, delayMs])
  return debounced
}

/**
 * Back to the previous page when it was inside the app (so the menu keeps its filters),
 * otherwise to `fallback`.
 */
export function useGoBack(fallback: string): () => void {
  const navigate = useNavigate()
  const location = useLocation()
  return () => {
    if (location.key !== 'default') navigate(-1)
    else navigate(fallback)
  }
}
