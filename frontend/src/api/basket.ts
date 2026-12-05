import { apiRequest } from './client'
import type { AddItemRequest, BasketOut, UpdateQuantityRequest } from './types'

/** Every call returns the whole recalculated basket (FR13): the UI shows that, never
 * its own totals. */

export function getBasket(signal?: AbortSignal): Promise<BasketOut> {
  return apiRequest<BasketOut>('/basket', { signal })
}

/** FR10 (FR6: the server refuses unavailable items with 409 `item_unavailable`). */
export function addToBasket(itemId: number, quantity: number): Promise<BasketOut> {
  const body: AddItemRequest = { item_id: itemId, quantity }
  return apiRequest<BasketOut>('/basket/items', { method: 'POST', body })
}

/** FR12 */
export function updateBasketQuantity(itemId: number, quantity: number): Promise<BasketOut> {
  const body: UpdateQuantityRequest = { quantity }
  return apiRequest<BasketOut>(`/basket/items/${itemId}`, { method: 'PATCH', body })
}

/** FR11 */
export function removeFromBasket(itemId: number): Promise<BasketOut> {
  return apiRequest<BasketOut>(`/basket/items/${itemId}`, { method: 'DELETE' })
}
