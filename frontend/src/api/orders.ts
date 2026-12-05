import { apiRequest } from './client'
import type { CheckoutStartedOut, CreateOrderRequest, OrderOut, RateItemRequest } from './types'

/** UC-9, FR16, FR17: create the order and open Stripe's hosted checkout (`checkout_url`). */
export function createOrder(details: CreateOrderRequest): Promise<CheckoutStartedOut> {
  return apiRequest<CheckoutStartedOut>('/orders', { method: 'POST', body: details })
}

/** UC-10: pay again after a decline (a new payment attempt; never automatic). */
export function retryPayment(orderId: number): Promise<CheckoutStartedOut> {
  return apiRequest<CheckoutStartedOut>(`/orders/${orderId}/payments`, { method: 'POST' })
}

/** Client Q9: the order's number, total and payment/POS status. */
export function getOrder(orderId: number, signal?: AbortSignal): Promise<OrderOut> {
  return apiRequest<OrderOut>(`/orders/${orderId}`, { signal })
}

/** Ratings (Open question 19): paid orders only, one per line. */
export function rateItem(orderId: number, itemId: number, rating: number): Promise<OrderOut> {
  const body: RateItemRequest = { item_id: itemId, rating }
  return apiRequest<OrderOut>(`/orders/${orderId}/ratings`, { method: 'POST', body })
}
