/**
 * Admin API (FR18, FR19, FR20, NFR7, UC-11 to UC-15). The admin session lives only in
 * the HttpOnly `alfies_admin` cookie; this module never sees the token.
 */
import { apiRequest } from './client'
import type {
  AdminMenuItemList,
  AdminMenuItemOut,
  DeleteConfirm,
  DeleteRequestOut,
  LoginRequest,
  LoginResponse,
  ManagerOut,
  MenuItemCreate,
  MenuItemUpdate,
  ReconciliationOut,
  UndeliveredOrderList,
  UndeliveredOrderOut,
} from './types'

const ADMIN = '/admin'

// --- UC-11: log in / out ---

export function login(username: string, password: string): Promise<LoginResponse> {
  const body: LoginRequest = { username, password }
  return apiRequest<LoginResponse>(`${ADMIN}/login`, { method: 'POST', body })
}

export function logout(): Promise<void> {
  return apiRequest<void>(`${ADMIN}/logout`, { method: 'POST', body: {} })
}

/** Who is logged in. Quiet: the auth provider handles its own 401. */
export function getCurrentManager(signal?: AbortSignal): Promise<ManagerOut> {
  return apiRequest<ManagerOut>(`${ADMIN}/me`, { signal, quietSessionErrors: true })
}

// --- Menu management (FR18, FR19, UC-12 to UC-14) ---

export function listMenuItems(signal?: AbortSignal): Promise<AdminMenuItemList> {
  return apiRequest<AdminMenuItemList>(`${ADMIN}/menu-items`, { signal })
}

export function createMenuItem(item: MenuItemCreate): Promise<AdminMenuItemOut> {
  return apiRequest<AdminMenuItemOut>(`${ADMIN}/menu-items`, { method: 'POST', body: item })
}

export function updateMenuItem(itemId: number, changes: MenuItemUpdate): Promise<AdminMenuItemOut> {
  return apiRequest<AdminMenuItemOut>(`${ADMIN}/menu-items/${itemId}`, {
    method: 'PATCH',
    body: changes,
  })
}

/** UC-14: enable or disable ordering (FR6); customers still see a disabled item. */
export function setItemAvailability(itemId: number, available: boolean): Promise<AdminMenuItemOut> {
  const action = available ? 'enable' : 'disable'
  return apiRequest<AdminMenuItemOut>(`${ADMIN}/menu-items/${itemId}/${action}`, {
    method: 'POST',
    body: {},
  })
}

/** UC-13 step 1 (FR19): nothing is deleted; returns a short-lived confirmation token. */
export function requestDelete(itemId: number): Promise<DeleteRequestOut> {
  return apiRequest<DeleteRequestOut>(`${ADMIN}/menu-items/${itemId}/delete-request`, {
    method: 'POST',
    body: {},
  })
}

/** UC-13 step 2 (FR19): delete with the token from `requestDelete`. */
export function deleteMenuItem(itemId: number, confirmationToken: string): Promise<void> {
  const body: DeleteConfirm = { confirmation_token: confirmationToken }
  return apiRequest<void>(`${ADMIN}/menu-items/${itemId}`, { method: 'DELETE', body })
}

// --- POS delivery and reconciliation (FR20, NFR9, UC-15) ---

export function listUndeliveredOrders(signal?: AbortSignal): Promise<UndeliveredOrderList> {
  return apiRequest<UndeliveredOrderList>(`${ADMIN}/orders/undelivered`, { signal })
}

export function retryPosDelivery(orderId: number): Promise<UndeliveredOrderOut> {
  return apiRequest<UndeliveredOrderOut>(`${ADMIN}/orders/${orderId}/pos-retry`, {
    method: 'POST',
    body: {},
  })
}

export function getReconciliation(signal?: AbortSignal): Promise<ReconciliationOut> {
  return apiRequest<ReconciliationOut>(`${ADMIN}/reconciliation`, { signal })
}
