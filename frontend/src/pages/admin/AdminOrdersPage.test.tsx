import { fireEvent, screen, waitFor } from '@testing-library/react'
import { describe, expect, test } from 'vitest'
import type { ReconciliationOut, UndeliveredOrderOut } from '../../api/types'
import { adminHandlers, apiError, mockApi, renderAt } from '../../test/api'

function undelivered(overrides: Partial<UndeliveredOrderOut> = {}): UndeliveredOrderOut {
  return {
    order_id: 1042,
    table_number: 4,
    total: '9.30',
    notes: null,
    pos_status: 'pending',
    pos_reference: null,
    pos_attempts: 3,
    pos_last_attempt_at: '2026-12-06T12:04:00Z',
    needs_staff: false,
    created_at: '2026-12-06T12:00:00Z',
    items: [{ name: 'Flat white', quantity: 2, unit_price: '3.40' }],
    ...overrides,
  }
}

function report(overrides: Partial<ReconciliationOut> = {}): ReconciliationOut {
  return {
    generated_at: '2026-12-06T12:10:00Z',
    unresolved_payments: [
      {
        payment_id: 7,
        order_id: 1040,
        table_number: 2,
        amount: '5.60',
        provider_reference: 'cs_test_1',
        created_at: '2026-12-06T11:50:00Z',
      },
    ],
    undelivered_orders: [undelivered()],
    ...overrides,
  }
}

describe('Orders needing attention (FR20, NFR9, UC-15, ui-design §7.5)', () => {
  test('test_fr20_lists_undelivered_orders_and_unresolved_payments', async () => {
    mockApi(adminHandlers({ 'GET /api/admin/reconciliation': { body: report() } }))
    renderAt('/admin/orders')

    expect(await screen.findByText('#1042')).toBeInTheDocument()
    expect(screen.getByText('Table 4')).toBeInTheDocument()
    expect(screen.getByText('£9.30')).toBeInTheDocument()
    expect(screen.getByText(/POS: pending \(3 attempts\)/)).toBeInTheDocument()
    expect(screen.getByText('#1040')).toBeInTheDocument()
    expect(screen.getByText('Table 2')).toBeInTheDocument()
    expect(screen.getByText('Payment: unresolved')).toBeInTheDocument()
  })

  test('test_nfr9_nothing_to_show_says_all_orders_reached_the_pos', async () => {
    mockApi(
      adminHandlers({
        'GET /api/admin/reconciliation': {
          body: report({ undelivered_orders: [], unresolved_payments: [] }),
        },
      }),
    )
    renderAt('/admin/orders')

    expect(await screen.findByText('All paid orders have reached the POS')).toBeInTheDocument()
    expect(screen.getByText('No unresolved payments.')).toBeInTheDocument()
  })

  test('test_fr20_retry_pos_removes_the_order_once_confirmed', async () => {
    const api = mockApi(
      adminHandlers({
        'GET /api/admin/reconciliation': { body: report() },
        'POST /api/admin/orders/1042/pos-retry': {
          body: undelivered({ pos_status: 'confirmed', pos_attempts: 4 }),
        },
      }),
    )
    renderAt('/admin/orders')

    fireEvent.click(await screen.findByRole('button', { name: 'Retry POS for order 1042' }))

    expect(await screen.findByText('Order #1042 reached the POS')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByText('#1042')).not.toBeInTheDocument())
    expect(api.callsTo('POST /api/admin/orders/1042/pos-retry')).toHaveLength(1)
  })

  test('test_fr20_retry_pos_still_pending_updates_the_row', async () => {
    mockApi(
      adminHandlers({
        'GET /api/admin/reconciliation': { body: report() },
        'POST /api/admin/orders/1042/pos-retry': { body: undelivered({ pos_attempts: 4 }) },
      }),
    )
    renderAt('/admin/orders')

    fireEvent.click(await screen.findByRole('button', { name: 'Retry POS for order 1042' }))

    expect(await screen.findByText(/POS: pending \(4 attempts\)/)).toBeInTheDocument()
  })

  test('test_fr20_order_not_paid_shows_an_inline_error', async () => {
    mockApi(
      adminHandlers({
        'GET /api/admin/reconciliation': { body: report() },
        'POST /api/admin/orders/1042/pos-retry': apiError(409, 'order_not_paid'),
      }),
    )
    renderAt('/admin/orders')

    fireEvent.click(await screen.findByRole('button', { name: 'Retry POS for order 1042' }))

    expect(await screen.findByRole('alert')).toHaveTextContent("This order isn't paid")
  })
})
