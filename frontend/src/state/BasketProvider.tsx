import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import {
  addToBasket,
  getBasket,
  removeFromBasket,
  updateBasketQuantity,
} from '../api/basket'
import type { BasketOut } from '../api/types'
import { BasketContext, type BasketContextValue, type BasketStatus } from './basketContext'
import { useSession } from './sessionContext'

/**
 * The basket lives on the server against the session cookie (Q14). This provider keeps
 * the latest API response and replaces it with each new response: totals, subtotals and
 * `can_checkout` are always the server's (FR13, FR14).
 */
export function BasketProvider({ children }: { children: ReactNode }) {
  const { status: sessionStatus, revision } = useSession()
  const [basket, setBasket] = useState<BasketOut | null>(null)
  const [status, setStatus] = useState<BasketStatus>('idle')
  const sequence = useRef(0)

  const apply = useCallback((next: BasketOut) => {
    sequence.current += 1
    setBasket(next)
    setStatus('ready')
    return next
  }, [])

  const refresh = useCallback(async () => {
    const id = ++sequence.current
    try {
      const next = await getBasket()
      if (id === sequence.current) {
        setBasket(next)
        setStatus('ready')
      }
    } catch {
      if (id === sequence.current) setStatus((previous) => (previous === 'ready' ? previous : 'error'))
    }
  }, [])

  // Load (or reload) whenever the session is (re)confirmed: first load, rescan, reconnect.
  useEffect(() => {
    // Syncing with the server: state only changes after the request's `await`.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (sessionStatus === 'active') void refresh()
  }, [sessionStatus, revision, refresh])

  const add = useCallback(
    async (itemId: number, quantity: number) => apply(await addToBasket(itemId, quantity)),
    [apply],
  )
  const updateQuantity = useCallback(
    async (itemId: number, quantity: number) =>
      apply(await updateBasketQuantity(itemId, quantity)),
    [apply],
  )
  const remove = useCallback(
    async (itemId: number) => apply(await removeFromBasket(itemId)),
    [apply],
  )

  const value = useMemo<BasketContextValue>(
    () => ({
      basket,
      status: sessionStatus === 'active' && status === 'idle' ? 'loading' : status,
      refresh,
      add,
      updateQuantity,
      remove,
    }),
    [basket, status, sessionStatus, refresh, add, updateQuantity, remove],
  )
  return <BasketContext.Provider value={value}>{children}</BasketContext.Provider>
}
