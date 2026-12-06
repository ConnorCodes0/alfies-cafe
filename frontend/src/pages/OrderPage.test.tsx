import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, test, vi } from 'vitest'
import { redirectToPayment } from '../api/navigation'
import { apiError, mockApi, order, renderAt } from '../test/api'

vi.mock('../api/navigation', () => ({ redirectToPayment: vi.fn() }))

describe('Order confirmation page (FR17, FR20, client Q9, UC-10, diagrams/08)', () => {
  test('test_client_q9_paid_order_shows_number_total_and_receipt_note', async () => {
    mockApi({ 'GET /api/orders/1042': { body: order({ notes: 'No butter please' }) } })
    renderAt('/order/1042?session_id=cs_test_123')

    expect(await screen.findByRole('heading', { name: /Order placed/ })).toBeInTheDocument()
    expect(screen.getByText('Order number #1042')).toBeInTheDocument()
    expect(screen.getByText('£9.30')).toBeInTheDocument()
    expect(screen.getByText('A receipt is on its way to your email.')).toBeInTheDocument()
    expect(screen.getByText('Notes: No butter please')).toBeInTheDocument()
  })

  test('test_diagram08_paid_but_pos_pending_shows_the_status_message', async () => {
    mockApi({
      'GET /api/orders/1042': {
        body: order({
          pos_status: 'pending',
          status_message: 'Payment succeeded, POS processing pending.',
        }),
      },
    })
    renderAt('/order/1042')

    expect(await screen.findByText('Payment succeeded, POS processing pending.')).toBeInTheDocument()
    expect(screen.queryByText('A receipt is on its way to your email.')).toBeNull()
  })

  test('test_uc10_declined_payment_can_be_retried_by_the_customer', async () => {
    const api = mockApi({
      'GET /api/orders/1042': {
        body: order({ payment_status: 'declined', pos_status: 'pending', can_retry_payment: true }),
      },
      'POST /api/orders/1042/payments': {
        status: 201,
        body: {
          order_id: 1042,
          payment_id: 8,
          total: '9.30',
          payment_status: 'pending',
          checkout_url: 'https://checkout.stripe.com/c/pay/cs_test_456',
        },
      },
    })
    renderAt('/order/1042')

    expect(await screen.findByText("Payment declined. You haven't been charged.")).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))

    await waitFor(() =>
      expect(redirectToPayment).toHaveBeenCalledWith('https://checkout.stripe.com/c/pay/cs_test_456'),
    )
    expect(api.callsTo('POST /api/orders/1042/payments')).toHaveLength(1)
  })

  test('test_diagram08_unresolved_payment_has_no_retry_button', async () => {
    mockApi({
      'GET /api/orders/1042': {
        body: order({
          payment_status: 'unresolved',
          pos_status: 'pending',
          status_message: "We couldn't confirm your payment. Please speak to staff.",
        }),
      },
    })
    renderAt('/order/1042')

    expect(
      await screen.findByText("We couldn't confirm your payment. Please speak to staff."),
    ).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Try again' })).toBeNull()
  })

  test('test_pending_payment_is_rechecked_until_paid', async () => {
    let checks = 0
    mockApi({
      'GET /api/orders/1042': () => {
        checks += 1
        return {
          body:
            checks === 1
              ? order({ payment_status: 'pending', pos_status: 'pending' })
              : order(),
        }
      },
    })
    renderAt('/order/1042')

    expect(await screen.findByText("We're confirming your payment")).toBeInTheDocument()
    expect(
      await screen.findByRole('heading', { name: /Order placed/ }, { timeout: 5000 }),
    ).toBeInTheDocument()
  }, 10000)

  test('test_fr5_rate_items_after_a_paid_order', async () => {
    const api = mockApi({
      'GET /api/orders/1042': { body: order() },
      'POST /api/orders/1042/ratings': {
        body: order({
          items: [{ ...order().items[0], is_rated: true }],
        }),
      },
    })
    renderAt('/order/1042')

    const section = (await screen.findByRole('heading', { name: 'Rate your items' })).closest(
      'section',
    ) as HTMLElement
    fireEvent.click(within(section).getByRole('radio', { name: '4 stars' }))
    fireEvent.click(within(section).getByRole('button', { name: 'Send rating' }))

    expect(await screen.findByText(/Thanks for rating Flat white/)).toBeInTheDocument()
    expect(api.callsTo('POST /api/orders/1042/ratings')[0].body).toEqual({ item_id: 1, rating: 4 })
    expect(within(section).queryByRole('button', { name: 'Send rating' })).toBeNull()
  })

  test('test_ratings_hidden_until_paid', async () => {
    mockApi({
      'GET /api/orders/1042': { body: order({ payment_status: 'pending', pos_status: 'pending' }) },
    })
    renderAt('/order/1042')
    await screen.findByText("We're confirming your payment")
    expect(screen.queryByRole('heading', { name: 'Rate your items' })).toBeNull()
  })

  test('test_order_of_another_session_is_not_found', async () => {
    mockApi({ 'GET /api/orders/7': apiError(404, 'order_not_found') })
    renderAt('/order/7')
    expect(await screen.findByText("We couldn't find this order")).toBeInTheDocument()
  })
})
