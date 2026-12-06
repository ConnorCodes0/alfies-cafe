import { fireEvent, screen, waitFor } from '@testing-library/react'
import { describe, expect, test, vi } from 'vitest'
import { redirectToPayment } from '../api/navigation'
import type { CheckoutSummaryOut } from '../api/types'
import { apiError, line, mockApi, renderAt } from '../test/api'

vi.mock('../api/navigation', () => ({ redirectToPayment: vi.fn() }))

const SUMMARY: CheckoutSummaryOut = {
  items: [line(), line({ item_id: 2, name: 'Scone', quantity: 1, unit_price: '2.50', subtotal: '2.50' })],
  total: '9.30',
  item_count: 3,
  can_checkout: true,
  problems: [],
}

const STARTED = {
  order_id: 1042,
  payment_id: 7,
  total: '9.30',
  payment_status: 'pending',
  checkout_url: 'https://checkout.stripe.com/c/pay/cs_test_123',
}

function fillDetails() {
  fireEvent.change(screen.getByLabelText(/^Name/), { target: { value: '  Sam Taylor ' } })
  fireEvent.change(screen.getByLabelText(/^Email/), { target: { value: 'sam@example.com' } })
}

describe('Checkout page (FR14-FR17, UC-9, NFR8, NFR12)', () => {
  test('test_fr15_shows_items_quantities_and_the_api_total', async () => {
    mockApi({ 'GET /api/checkout/summary': { body: SUMMARY } })
    renderAt('/checkout')

    expect(await screen.findByText('2 × Flat white')).toBeInTheDocument()
    expect(screen.getByText('1 × Scone')).toBeInTheDocument()
    expect(screen.getByText('£9.30')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Pay £9.30 by card/ })).toBeEnabled()
  })

  test('test_fr14_empty_basket_redirects_to_the_basket', async () => {
    mockApi({
      'GET /api/checkout/summary': apiError(409, 'basket_empty', 'Your basket is empty.'),
      'GET /api/basket': {
        body: { basket_id: 1, items: [], total: '0.00', item_count: 0, is_empty: true, can_checkout: false },
      },
    })
    const { router } = renderAt('/checkout')

    await waitFor(() => expect(router.state.location.pathname).toBe('/basket'))
    expect(await screen.findByText('Your basket is empty')).toBeInTheDocument()
  })

  test('test_client_q1_name_and_email_are_required_before_anything_is_sent', async () => {
    const api = mockApi({ 'GET /api/checkout/summary': { body: SUMMARY } })
    renderAt('/checkout')

    fireEvent.click(await screen.findByRole('button', { name: /Pay £9.30 by card/ }))

    expect(await screen.findByText('Enter your name')).toBeInTheDocument()
    expect(screen.getByText('Enter a valid email address')).toBeInTheDocument()
    expect(screen.getByLabelText(/^Name/)).toHaveFocus()
    expect(screen.getByLabelText(/^Name/)).toHaveAttribute('aria-invalid', 'true')
    expect(api.callsTo('POST /api/orders')).toHaveLength(0)
  })

  test('test_fr16_fr17_submits_details_and_notes_then_redirects_to_stripe', async () => {
    const api = mockApi({
      'GET /api/checkout/summary': { body: SUMMARY },
      'POST /api/orders': { status: 201, body: STARTED },
    })
    renderAt('/checkout')
    await screen.findByText('2 × Flat white')

    fillDetails()
    fireEvent.change(screen.getByLabelText(/^Notes for the kitchen/), {
      target: { value: 'No butter please' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Pay £9.30 by card/ }))

    await waitFor(() => expect(redirectToPayment).toHaveBeenCalledWith(STARTED.checkout_url))
    expect(api.callsTo('POST /api/orders')[0].body).toEqual({
      customer_name: 'Sam Taylor',
      customer_email: 'sam@example.com',
      customer_phone: null,
      notes: 'No butter please',
    })
    // Still disabled while leaving for Stripe (no double submit).
    expect(screen.getByRole('button', { name: /Taking you to secure payment/ })).toBeDisabled()
  })

  test('test_nfr8_checkout_has_no_card_fields', async () => {
    mockApi({ 'GET /api/checkout/summary': { body: SUMMARY } })
    const { container } = renderAt('/checkout')
    await screen.findByText('2 × Flat white')

    expect(container.querySelector('[autocomplete^="cc-"]')).toBeNull()
    expect(screen.queryByLabelText(/card number|cvc|expiry/i)).toBeNull()
  })

  test('test_diagram03_problems_from_the_final_check_block_payment', async () => {
    mockApi({
      'GET /api/checkout/summary': { body: SUMMARY },
      'POST /api/orders': apiError(409, 'basket_invalid', 'Some items cannot be ordered.', {
        problems: [{ item_id: 2, name: 'Scone', reason: 'unavailable' }],
      }),
    })
    renderAt('/checkout')
    await screen.findByText('2 × Flat white')

    fillDetails()
    fireEvent.click(screen.getByRole('button', { name: /Pay £9.30 by card/ }))

    expect(await screen.findByText('Scone is no longer available')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back to basket' })).toHaveAttribute('href', '/basket')
    expect(screen.getByRole('button', { name: /Pay £9.30 by card/ })).toBeDisabled()
    expect(redirectToPayment).not.toHaveBeenCalled()
  })

  test('test_summary_problems_disable_pay_on_load', async () => {
    mockApi({
      'GET /api/checkout/summary': {
        body: {
          ...SUMMARY,
          can_checkout: false,
          problems: [{ item_id: 1, name: 'Flat white', reason: 'unavailable' }],
        },
      },
    })
    renderAt('/checkout')

    expect(await screen.findByText('Flat white is no longer available')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Pay £9.30 by card/ })).toBeDisabled()
  })

  test('test_diagram08_payment_in_progress_warns_not_to_pay_again', async () => {
    mockApi({
      'GET /api/checkout/summary': { body: SUMMARY },
      'POST /api/orders': apiError(409, 'payment_in_progress', 'Still processing.'),
    })
    renderAt('/checkout')
    await screen.findByText('2 × Flat white')

    fillDetails()
    fireEvent.click(screen.getByRole('button', { name: /Pay £9.30 by card/ }))

    expect(await screen.findByText("We're still confirming a previous payment")).toBeInTheDocument()
    expect(screen.getByText("Please don't pay again.")).toBeInTheDocument()
  })

  test('test_server_field_errors_are_shown_inline', async () => {
    mockApi({
      'GET /api/checkout/summary': { body: SUMMARY },
      'POST /api/orders': apiError(422, 'invalid_customer_details', 'Check your details', {
        fields: ['customer_email'],
      }),
    })
    renderAt('/checkout')
    await screen.findByText('2 × Flat white')

    fillDetails()
    fireEvent.click(screen.getByRole('button', { name: /Pay £9.30 by card/ }))

    expect(await screen.findByText('Enter a valid email address')).toBeInTheDocument()
    expect(screen.getByLabelText(/^Email/)).toHaveFocus()
  })

  test('test_order_already_paid_goes_to_the_confirmation', async () => {
    mockApi({
      'GET /api/checkout/summary': { body: SUMMARY },
      'POST /api/orders': apiError(409, 'order_already_paid', 'Already paid', { order_id: 1042 }),
      'GET /api/orders/1042': {
        body: {
          order_id: 1042,
          total: '9.30',
          payment_status: 'paid',
          pos_status: 'confirmed',
          status_message: null,
          can_retry_payment: false,
          notes: null,
          created_at: '2026-12-06T10:30:00Z',
          items: [],
        },
      },
    })
    const { router } = renderAt('/checkout')
    await screen.findByText('2 × Flat white')

    fillDetails()
    fireEvent.click(screen.getByRole('button', { name: /Pay £9.30 by card/ }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/order/1042'))
  })
})
