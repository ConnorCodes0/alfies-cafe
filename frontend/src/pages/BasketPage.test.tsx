import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, test } from 'vitest'
import { apiError, basket, EMPTY_BASKET, line, mockApi, renderAt } from '../test/api'
import { EMPTY_CHECKOUT_HINT, UNAVAILABLE_CHECKOUT_HINT } from './BasketPage'

describe('Basket page (FR10-FR14, UC-7, UC-8)', () => {
  test('test_fr13_totals_are_displayed_from_the_api_response_after_a_quantity_change', async () => {
    // The PATCH answer's total deliberately isn't 3 × 3.40: the page must show the API's
    // numbers, not its own arithmetic.
    const api = mockApi({
      'PATCH /api/basket/items/1': {
        body: basket({
          items: [line({ quantity: 3, subtotal: '10.20' })],
          total: '11.11',
          item_count: 3,
        }),
      },
    })
    renderAt('/basket')

    expect(await screen.findByText('Flat white')).toBeInTheDocument()
    expect(screen.getAllByText('£6.80').length).toBeGreaterThan(0)

    fireEvent.click(screen.getByRole('button', { name: 'Increase quantity of Flat white' }))

    expect(await screen.findByText('£11.11')).toBeInTheDocument()
    expect(screen.getByText('£10.20')).toBeInTheDocument()
    expect(screen.getByText('3 items')).toBeInTheDocument()
    expect(api.callsTo('PATCH /api/basket/items/1')[0].body).toEqual({ quantity: 3 })
  })

  test('test_fr11_remove_deletes_the_line_and_shows_the_returned_basket', async () => {
    const api = mockApi({ 'DELETE /api/basket/items/1': { body: EMPTY_BASKET } })
    renderAt('/basket')

    fireEvent.click(await screen.findByRole('button', { name: 'Remove Flat white' }))

    expect(await screen.findByText('Your basket is empty')).toBeInTheDocument()
    expect(api.callsTo('DELETE /api/basket/items/1')).toHaveLength(1)
  })

  test('test_fr12_minus_at_quantity_one_becomes_remove_not_patch_zero', async () => {
    const api = mockApi({
      'GET /api/basket': { body: basket({ items: [line({ quantity: 1, subtotal: '3.40' })] }) },
      'DELETE /api/basket/items/1': { body: EMPTY_BASKET },
    })
    renderAt('/basket')

    const stepper = await screen.findByRole('group', { name: 'Quantity of Flat white' })
    fireEvent.click(within(stepper).getByRole('button', { name: 'Remove Flat white' }))

    await screen.findByText('Your basket is empty')
    expect(api.callsTo('PATCH /api/basket/items/1')).toHaveLength(0)
  })

  test('test_fr14_empty_basket_cannot_checkout', async () => {
    mockApi({ 'GET /api/basket': { body: EMPTY_BASKET } })
    renderAt('/basket')

    expect(await screen.findByText('Your basket is empty')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Checkout' })).toBeDisabled()
    expect(screen.getByText(EMPTY_CHECKOUT_HINT)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Browse menu' })).toHaveAttribute('href', '/menu')
  })

  test('test_fr14_checkout_follows_can_checkout_from_the_api', async () => {
    mockApi()
    renderAt('/basket')

    expect(await screen.findByRole('link', { name: 'Checkout' })).toHaveAttribute(
      'href',
      '/checkout',
    )
  })

  test('test_fr6_unavailable_line_is_explained_in_text_and_blocks_checkout', async () => {
    mockApi({
      'GET /api/basket': {
        body: basket({
          items: [line(), line({ item_id: 2, name: 'Porridge', quantity: 1, is_available: false })],
          can_checkout: false,
        }),
      },
    })
    renderAt('/basket')

    expect(await screen.findByText(/Unavailable — please remove this item/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Increase quantity of Porridge' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Increase quantity of Flat white' })).toBeEnabled()
    expect(screen.getByRole('button', { name: 'Checkout' })).toBeDisabled()
    expect(screen.getByText(UNAVAILABLE_CHECKOUT_HINT)).toBeInTheDocument()
  })

  test('test_fr12_quantity_over_99_shows_inline_maximum', async () => {
    mockApi({
      'PATCH /api/basket/items/1': apiError(422, 'quantity_out_of_range', 'Quantity must be 1-99'),
    })
    renderAt('/basket')

    fireEvent.click(await screen.findByRole('button', { name: 'Increase quantity of Flat white' }))

    expect(await screen.findByText('Maximum 99')).toBeInTheDocument()
  })

  test('test_fr6_conflict_on_increase_shows_the_api_message_and_refetches', async () => {
    const api = mockApi({
      'PATCH /api/basket/items/1': apiError(409, 'item_unavailable', 'Sorry, this item is unavailable.'),
    })
    renderAt('/basket')

    fireEvent.click(await screen.findByRole('button', { name: 'Increase quantity of Flat white' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Sorry, this item is unavailable.')
    await waitFor(() => expect(api.callsTo('GET /api/basket').length).toBeGreaterThan(1))
  })

  test('test_stripe_cancel_return_says_nothing_was_charged', async () => {
    mockApi()
    renderAt('/basket?order=1042')

    expect(await screen.findByText('Payment not completed')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'View order #1042' })).toHaveAttribute(
      'href',
      '/order/1042',
    )
  })
})
