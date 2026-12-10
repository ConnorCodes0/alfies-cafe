/**
 * Admin API (FR18, FR19, FR20, NFR7, UC-11 to UC-15). The admin session lives only in
 * the HttpOnly `alfies_admin` cookie; this module never sees the token.
 */
import { API_BASE, ApiError, apiErrorFrom, apiRequest, NETWORK_ERROR_DETAIL, parseJson } from './client'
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

/** Image types the server accepts (it checks the file's real content, not this). */
export const IMAGE_UPLOAD_TYPES = ['image/jpeg', 'image/png', 'image/webp'] as const
/** Matches the server's default `MAX_UPLOAD_MB`; the server's limit is the one that counts. */
export const MAX_IMAGE_UPLOAD_MB = 5

const TOO_LARGE_MESSAGE = `That image is too large. The limit is ${MAX_IMAGE_UPLOAD_MB} MB.`

/**
 * Upload a photo for an existing item (FR18): multipart `file`, JPEG/PNG/WebP. The server
 * re-encodes it (removing EXIF/GPS) and returns the item with its new `image_url`.
 * Uses XMLHttpRequest because `fetch` can't report upload progress; errors are the same
 * `ApiError`s as every other call. `X-Requested-With` is required by the server (CSRF).
 */
export function uploadMenuItemImage(
  itemId: number,
  file: File,
  onProgress?: (fraction: number) => void,
): Promise<AdminMenuItemOut> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', `${API_BASE}${ADMIN}/menu-items/${itemId}/image`)
    xhr.withCredentials = true
    xhr.setRequestHeader('Accept', 'application/json')
    xhr.setRequestHeader('X-Requested-With', 'XMLHttpRequest')
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && event.total > 0) onProgress?.(event.loaded / event.total)
    }
    xhr.onload = () => {
      const payload = parseJson(xhr.responseText)
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(payload as AdminMenuItemOut)
        return
      }
      const error = apiErrorFrom(xhr.status, payload, xhr.getResponseHeader('Retry-After'))
      // A proxy in front of the API may answer 413 with its own (non-JSON) page.
      if (xhr.status === 413 && error.code === 'http_413') {
        reject(new ApiError(413, { code: 'image_too_large', message: TOO_LARGE_MESSAGE }))
        return
      }
      reject(error)
    }
    xhr.onerror = () => reject(new ApiError(0, NETWORK_ERROR_DETAIL))
    const form = new FormData()
    form.append('file', file)
    xhr.send(form)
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
