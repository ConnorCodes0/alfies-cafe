/**
 * Test helpers: a fake `fetch` that answers API calls from a table of handlers, plus
 * `renderAt(path)` that renders the real routes in a memory router.
 */
import { render } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router-dom'
import { vi } from 'vitest'
import type {
  AdminMenuItemList,
  AdminMenuItemOut,
  BasketLineOut,
  BasketOut,
  CategoryOptionOut,
  ItemSummary,
  ManagerOut,
  OrderOut,
} from '../api/types'
import { routes } from '../routes'

export interface MockResponse {
  status?: number
  body?: unknown
  headers?: Record<string, string>
}

export interface ApiCall {
  method: string
  path: string
  body: unknown
}

type Handler = MockResponse | ((call: ApiCall) => MockResponse)

/** Keys are "METHOD /api/path" (with the query string, or without it to match any). */
export type Handlers = Record<string, Handler>

export const SESSION = {
  table_number: 4,
  started_at: '2026-12-06T10:00:00Z',
  expires_at: '2026-12-06T13:00:00Z',
}

export function line(overrides: Partial<BasketLineOut> = {}): BasketLineOut {
  return {
    item_id: 1,
    name: 'Flat white',
    unit_price: '3.40',
    quantity: 2,
    subtotal: '6.80',
    is_available: true,
    ...overrides,
  }
}

export function basket(overrides: Partial<BasketOut> = {}): BasketOut {
  const items = overrides.items ?? [line()]
  return {
    basket_id: 1,
    items,
    total: '6.80',
    item_count: items.reduce((count, item) => count + item.quantity, 0),
    is_empty: items.length === 0,
    can_checkout: items.length > 0 && items.every((item) => item.is_available),
    ...overrides,
  }
}

export const EMPTY_BASKET = basket({ items: [], total: '0.00', item_count: 0 })

export function item(overrides: Partial<ItemSummary> = {}): ItemSummary {
  return {
    item_id: 1,
    name: 'Flat white',
    price: '3.40',
    image_url: '/images/flat-white.jpg',
    category: 'hot_drinks',
    average_rating: '4.5',
    is_available: true,
    ...overrides,
  }
}

export function order(overrides: Partial<OrderOut> = {}): OrderOut {
  return {
    order_id: 1042,
    total: '9.30',
    payment_status: 'paid',
    pos_status: 'confirmed',
    status_message: null,
    can_retry_payment: false,
    notes: null,
    created_at: '2026-12-06T10:30:00Z',
    items: [
      {
        item_id: 1,
        name: 'Flat white',
        unit_price: '3.40',
        quantity: 2,
        subtotal: '6.80',
        is_rated: false,
      },
    ],
    ...overrides,
  }
}

// --- Admin (Phase 8) ---

export const MANAGER: ManagerOut = { username: 'sam', role: 'manager' }

export const CATEGORIES: CategoryOptionOut[] = [
  { code: 'breakfast', label: 'Breakfast' },
  { code: 'lunch', label: 'Lunch' },
  { code: 'light_bites', label: 'Light bites' },
  { code: 'drinks', label: 'Drinks' },
  { code: 'cakes_pastries', label: 'Cakes & Pastries' },
  { code: 'merchandise', label: 'Merchandise' },
]

export function adminItem(overrides: Partial<AdminMenuItemOut> = {}): AdminMenuItemOut {
  return {
    item_id: 1,
    name: 'Porridge',
    description: 'Oats, milk, honey',
    price: '4.00',
    image_url: '/images/porridge.jpg',
    category: 'breakfast',
    category_label: 'Breakfast',
    average_rating: '4.0',
    is_available: true,
    ...overrides,
  }
}

export function adminItemList(
  items: AdminMenuItemOut[] = [adminItem()],
  categories: CategoryOptionOut[] = CATEGORIES,
): AdminMenuItemList {
  return { items, categories }
}

/** Logged-in manager and an empty "orders needing attention" list by default. */
export function adminHandlers(handlers: Handlers = {}): Handlers {
  return {
    'GET /api/admin/me': { body: MANAGER },
    'GET /api/admin/orders/undelivered': { body: { orders: [] } },
    ...handlers,
  }
}

export function apiError(status: number, code: string, message = code, extra = {}): MockResponse {
  return { status, body: { detail: { code, message, ...extra } } }
}

/** Replaces `fetch`. The session and basket answer by default; pass handlers to override. */
export function mockApi(handlers: Handlers = {}) {
  const all: Handlers = {
    'GET /api/sessions/current': { body: SESSION },
    'GET /api/basket': { body: basket() },
    'GET /api/menu/popular': { body: { items: [] } },
    ...handlers,
  }
  const calls: ApiCall[] = []
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input), 'http://localhost')
    const method = (init?.method ?? 'GET').toUpperCase()
    const body = typeof init?.body === 'string' ? JSON.parse(init.body) : undefined
    const call: ApiCall = { method, path: `${url.pathname}${url.search}`, body }
    calls.push(call)
    const handler = all[`${method} ${call.path}`] ?? all[`${method} ${url.pathname}`]
    const result: MockResponse =
      handler === undefined
        ? apiError(404, 'not_mocked', `${method} ${call.path} is not mocked`)
        : typeof handler === 'function'
          ? handler(call)
          : handler
    const status = result.status ?? 200
    const text = result.body === undefined ? '' : JSON.stringify(result.body)
    return {
      ok: status >= 200 && status < 300,
      status,
      headers: new Headers(result.headers ?? {}),
      text: async () => text,
    } as Response
  })
  vi.stubGlobal('fetch', fetchMock)
  return {
    calls,
    fetchMock,
    /** Calls matching "METHOD /api/path" (query string ignored). */
    callsTo(key: string) {
      return calls.filter((c) => `${c.method} ${c.path.split('?')[0]}` === key)
    },
  }
}

export function renderAt(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  const view = render(<RouterProvider router={router} />)
  return { router, ...view }
}
