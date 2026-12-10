import { apiRequest } from './client'
import type { ItemDetail, MenuOut, PopularOut } from './types'

export interface MenuQuery {
  q?: string
  category?: string
}

/** FR3, FR7, FR8: the menu, optionally filtered by search text and category. */
export function getMenu(query: MenuQuery = {}, signal?: AbortSignal): Promise<MenuOut> {
  const params = new URLSearchParams()
  if (query.q) params.set('q', query.q)
  if (query.category) params.set('category', query.category)
  const search = params.toString()
  return apiRequest<MenuOut>(`/menu${search ? `?${search}` : ''}`, { signal })
}

/** FR9 (could): popular items. */
export function getPopular(limit = 5, signal?: AbortSignal): Promise<PopularOut> {
  return apiRequest<PopularOut>(`/menu/popular?limit=${limit}`, { signal })
}

/** FR4, FR5: one item's details and average rating. */
export function getItem(itemId: number, signal?: AbortSignal): Promise<ItemDetail> {
  return apiRequest<ItemDetail>(`/menu/items/${itemId}`, { signal })
}
