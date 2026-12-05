import { createContext, useContext } from 'react'
import type { BasketOut } from '../api/types'

export type BasketStatus = 'idle' | 'loading' | 'ready' | 'error'

export interface BasketContextValue {
  /** The latest basket from the API. Never edited locally (no optimistic totals). */
  basket: BasketOut | null
  status: BasketStatus
  refresh: () => Promise<void>
  add: (itemId: number, quantity: number) => Promise<BasketOut>
  updateQuantity: (itemId: number, quantity: number) => Promise<BasketOut>
  remove: (itemId: number) => Promise<BasketOut>
}

export const BasketContext = createContext<BasketContextValue | null>(null)

export function useBasket(): BasketContextValue {
  const value = useContext(BasketContext)
  if (!value) throw new Error('useBasket must be used inside BasketProvider')
  return value
}
