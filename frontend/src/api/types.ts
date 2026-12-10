/**
 * API types, written to match the backend Pydantic schemas (backend/app/schemas/*).
 *
 * `openapi-typescript` (the planned generator) needs TypeScript 5 and this project uses
 * TypeScript 6, so the types are hand-written. `src/api/types.test.ts` checks every field
 * list against `backend/openapi.json` (regenerate it with `python -m app.export_openapi`),
 * so any drift fails the tests.
 *
 * Money arrives as a two-decimal string ("3.40"). It is only ever displayed (via the
 * `Money` component), never used to calculate anything: totals come from the API.
 */

/** Two-decimal money string from the API, e.g. "12.40". Display only. */
export type MoneyString = string

/** One-decimal average rating string ("4.5") or null when there are no ratings. */
export type RatingString = string | null

// --- Session (FR1, FR2) ---

export interface StartSessionRequest {
  qr_reference: string
}

export interface SessionOut {
  table_number: number
  started_at: string
  expires_at: string
}

// --- Menu (FR3-FR9) ---

export interface ItemSummary {
  item_id: number
  name: string
  price: MoneyString
  image_url: string
  category: string
  average_rating: RatingString
  is_available: boolean
}

export interface ItemDetail extends ItemSummary {
  description: string
}

export interface CategoryOut {
  code: string
  label: string
  items: ItemSummary[]
}

export interface MenuOut {
  menu_name: string
  categories: CategoryOut[]
  result_count: number
  message: string | null
}

export interface PopularOut {
  items: ItemSummary[]
}

// --- Basket (FR10-FR14) ---

export interface AddItemRequest {
  item_id: number
  quantity: number
}

export interface UpdateQuantityRequest {
  quantity: number
}

export interface BasketLineOut {
  item_id: number
  name: string
  unit_price: MoneyString
  quantity: number
  subtotal: MoneyString
  is_available: boolean
}

export interface BasketOut {
  basket_id: number
  items: BasketLineOut[]
  total: MoneyString
  item_count: number
  is_empty: boolean
  /** FR14: decided by the server (not empty, every line available). */
  can_checkout: boolean
}

// --- Checkout, orders, payment (FR14-FR17, client Q1, Q9) ---

export interface BasketProblemOut {
  item_id: number
  name: string
  reason: string
}

export interface CheckoutSummaryOut {
  items: BasketLineOut[]
  total: MoneyString
  item_count: number
  can_checkout: boolean
  problems: BasketProblemOut[]
}

export interface CreateOrderRequest {
  customer_name: string
  customer_email: string
  customer_phone?: string | null
  notes?: string | null
}

export interface CheckoutStartedOut {
  order_id: number
  payment_id: number
  total: MoneyString
  payment_status: string
  checkout_url: string
}

export interface OrderLineOut {
  item_id: number
  name: string
  unit_price: MoneyString
  quantity: number
  subtotal: MoneyString
  is_rated: boolean
}

export type OrderPaymentStatus = 'pending' | 'paid' | 'declined' | 'unresolved'
export type PosStatus = 'pending' | 'sent' | 'confirmed' | 'failed'

export interface OrderOut {
  order_id: number
  total: MoneyString
  payment_status: OrderPaymentStatus | string
  pos_status: PosStatus | string
  status_message: string | null
  can_retry_payment: boolean
  notes: string | null
  created_at: string
  items: OrderLineOut[]
}

export interface RateItemRequest {
  item_id: number
  rating: number
}

// --- Admin: login and menu management (FR18, FR19, NFR7, UC-11 to UC-14) ---

export interface LoginRequest {
  username: string
  password: string
}

export interface ManagerOut {
  username: string
  role: string
}

export interface LoginResponse {
  manager: ManagerOut
  expires_at: string
}

export interface AdminMenuItemOut {
  item_id: number
  name: string
  description: string
  price: MoneyString
  image_url: string
  category: string
  category_label: string
  average_rating: RatingString
  is_available: boolean
}

/** One option for the add/edit form's category select (Open question 20). */
export interface CategoryOptionOut {
  code: string
  label: string
}

export interface AdminMenuItemList {
  items: AdminMenuItemOut[]
  categories: CategoryOptionOut[]
}

/** UC-12. `price` is a decimal string such as "3.50" (never a float). */
export interface MenuItemCreate {
  name: string
  description: string
  price: string
  /** Leave out when a photo is uploaded straight after: the server stores a placeholder. */
  image_url?: string | null
  category: string
  is_available?: boolean
}

/** Open question 13: partial update, only the fields that change. */
export interface MenuItemUpdate {
  name?: string | null
  description?: string | null
  price?: string | null
  image_url?: string | null
  category?: string | null
  is_available?: boolean | null
}

export interface DeleteRequestOut {
  item_id: number
  name: string
  confirmation_token: string
  expires_at: string
}

export interface DeleteConfirm {
  confirmation_token?: string | null
}

// --- Admin: POS delivery and reconciliation (FR20, NFR9, UC-15) ---

export interface AdminOrderLineOut {
  name: string
  quantity: number
  unit_price: MoneyString
}

export interface UndeliveredOrderOut {
  order_id: number
  table_number: number
  total: MoneyString
  notes: string | null
  pos_status: PosStatus | string
  pos_reference: string | null
  pos_attempts: number
  pos_last_attempt_at: string | null
  needs_staff: boolean
  created_at: string
  items: AdminOrderLineOut[]
}

export interface UndeliveredOrderList {
  orders: UndeliveredOrderOut[]
}

export interface UnresolvedPaymentOut {
  payment_id: number
  order_id: number
  table_number: number
  amount: MoneyString
  provider_reference: string | null
  created_at: string | null
}

export interface ReconciliationOut {
  generated_at: string
  unresolved_payments: UnresolvedPaymentOut[]
  undelivered_orders: UndeliveredOrderOut[]
}

// --- Errors: {"detail": {"code", "message", ...extra}} ---

export interface ErrorDetail {
  code: string
  message: string
  problems?: BasketProblemOut[]
  fields?: string[] | { loc: (string | number)[]; msg: string }[]
  order_id?: number
}
