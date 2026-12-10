import { apiRequest } from './client'
import type { CheckoutSummaryOut } from './types'

/** FR15: items, quantities, prices, total and any problems. 409 `basket_empty` (FR14). */
export function getCheckoutSummary(signal?: AbortSignal): Promise<CheckoutSummaryOut> {
  return apiRequest<CheckoutSummaryOut>('/checkout/summary', { signal })
}
