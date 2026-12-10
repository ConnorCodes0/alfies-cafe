/**
 * Keeps the hand-written API types in step with the backend (see types.ts). Each entry
 * below is a `Record<keyof T, true>`, so TypeScript fails the build if a key is missing
 * or extra on the TS side, and this test fails if the OpenAPI schema differs.
 * Regenerate the schema with `python -m app.export_openapi` (from backend/).
 */
/// <reference types="node" />
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, test } from 'vitest'
import type * as T from './types'

type Keys<X> = Record<keyof X, true>

const EXPECTED = {
  StartSessionRequest: { qr_reference: true } satisfies Keys<T.StartSessionRequest>,
  SessionOut: { table_number: true, started_at: true, expires_at: true } satisfies Keys<T.SessionOut>,
  ItemSummary: {
    item_id: true,
    name: true,
    price: true,
    image_url: true,
    category: true,
    average_rating: true,
    is_available: true,
  } satisfies Keys<T.ItemSummary>,
  ItemDetail: {
    item_id: true,
    name: true,
    price: true,
    image_url: true,
    category: true,
    average_rating: true,
    is_available: true,
    description: true,
  } satisfies Keys<T.ItemDetail>,
  CategoryOut: { code: true, label: true, items: true } satisfies Keys<T.CategoryOut>,
  MenuOut: {
    menu_name: true,
    categories: true,
    result_count: true,
    message: true,
  } satisfies Keys<T.MenuOut>,
  PopularOut: { items: true } satisfies Keys<T.PopularOut>,
  AddItemRequest: { item_id: true, quantity: true } satisfies Keys<T.AddItemRequest>,
  UpdateQuantityRequest: { quantity: true } satisfies Keys<T.UpdateQuantityRequest>,
  BasketLineOut: {
    item_id: true,
    name: true,
    unit_price: true,
    quantity: true,
    subtotal: true,
    is_available: true,
  } satisfies Keys<T.BasketLineOut>,
  BasketOut: {
    basket_id: true,
    items: true,
    total: true,
    item_count: true,
    is_empty: true,
    can_checkout: true,
  } satisfies Keys<T.BasketOut>,
  BasketProblemOut: { item_id: true, name: true, reason: true } satisfies Keys<T.BasketProblemOut>,
  CheckoutSummaryOut: {
    items: true,
    total: true,
    item_count: true,
    can_checkout: true,
    problems: true,
  } satisfies Keys<T.CheckoutSummaryOut>,
  CreateOrderRequest: {
    customer_name: true,
    customer_email: true,
    customer_phone: true,
    notes: true,
  } satisfies Keys<T.CreateOrderRequest>,
  CheckoutStartedOut: {
    order_id: true,
    payment_id: true,
    total: true,
    payment_status: true,
    checkout_url: true,
  } satisfies Keys<T.CheckoutStartedOut>,
  OrderLineOut: {
    item_id: true,
    name: true,
    unit_price: true,
    quantity: true,
    subtotal: true,
    is_rated: true,
  } satisfies Keys<T.OrderLineOut>,
  OrderOut: {
    order_id: true,
    total: true,
    payment_status: true,
    pos_status: true,
    status_message: true,
    can_retry_payment: true,
    notes: true,
    created_at: true,
    items: true,
  } satisfies Keys<T.OrderOut>,
  RateItemRequest: { item_id: true, rating: true } satisfies Keys<T.RateItemRequest>,
  // Admin (Phase 8)
  LoginRequest: { username: true, password: true } satisfies Keys<T.LoginRequest>,
  ManagerOut: { username: true, role: true } satisfies Keys<T.ManagerOut>,
  LoginResponse: { manager: true, expires_at: true } satisfies Keys<T.LoginResponse>,
  AdminMenuItemOut: {
    item_id: true,
    name: true,
    description: true,
    price: true,
    image_url: true,
    category: true,
    category_label: true,
    average_rating: true,
    is_available: true,
  } satisfies Keys<T.AdminMenuItemOut>,
  CategoryOptionOut: { code: true, label: true } satisfies Keys<T.CategoryOptionOut>,
  AdminMenuItemList: { items: true, categories: true } satisfies Keys<T.AdminMenuItemList>,
  MenuItemCreate: {
    name: true,
    description: true,
    price: true,
    image_url: true,
    category: true,
    is_available: true,
  } satisfies Keys<T.MenuItemCreate>,
  MenuItemUpdate: {
    name: true,
    description: true,
    price: true,
    image_url: true,
    category: true,
    is_available: true,
  } satisfies Keys<T.MenuItemUpdate>,
  DeleteRequestOut: {
    item_id: true,
    name: true,
    confirmation_token: true,
    expires_at: true,
  } satisfies Keys<T.DeleteRequestOut>,
  DeleteConfirm: { confirmation_token: true } satisfies Keys<T.DeleteConfirm>,
  AdminOrderLineOut: { name: true, quantity: true, unit_price: true } satisfies Keys<T.AdminOrderLineOut>,
  UndeliveredOrderOut: {
    order_id: true,
    table_number: true,
    total: true,
    notes: true,
    pos_status: true,
    pos_reference: true,
    pos_attempts: true,
    pos_last_attempt_at: true,
    needs_staff: true,
    created_at: true,
    items: true,
  } satisfies Keys<T.UndeliveredOrderOut>,
  UndeliveredOrderList: { orders: true } satisfies Keys<T.UndeliveredOrderList>,
  UnresolvedPaymentOut: {
    payment_id: true,
    order_id: true,
    table_number: true,
    amount: true,
    provider_reference: true,
    created_at: true,
  } satisfies Keys<T.UnresolvedPaymentOut>,
  ReconciliationOut: {
    generated_at: true,
    unresolved_payments: true,
    undelivered_orders: true,
  } satisfies Keys<T.ReconciliationOut>,
}

interface OpenApi {
  components: { schemas: Record<string, { properties?: Record<string, unknown> }> }
}

const openapi = JSON.parse(
  readFileSync(resolve(process.cwd(), '../backend/openapi.json'), 'utf-8'),
) as OpenApi

describe('API types match backend/openapi.json', () => {
  test.each(Object.entries(EXPECTED))('%s', (schemaName, keys) => {
    const schema = openapi.components.schemas[schemaName]
    expect(schema, `${schemaName} is missing from openapi.json`).toBeDefined()
    expect(Object.keys(schema.properties ?? {}).sort()).toEqual(Object.keys(keys).sort())
  })
})
