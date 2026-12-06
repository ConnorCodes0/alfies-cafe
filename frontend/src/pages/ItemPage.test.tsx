import { fireEvent, screen, waitFor } from '@testing-library/react'
import { describe, expect, test } from 'vitest'
import type { ItemDetail } from '../api/types'
import { apiError, basket, item, line, mockApi, renderAt } from '../test/api'
import { JUST_UNAVAILABLE } from './ItemPage'

const DETAIL: ItemDetail = { ...item(), description: 'Double shot of espresso with steamed milk.' }

describe('Item detail page (FR4, FR5, FR6, FR10, UC-3, UC-6)', () => {
  test('test_fr4_fr5_shows_details_and_star_rating', async () => {
    mockApi({ 'GET /api/menu/items/1': { body: DETAIL } })
    renderAt('/item/1')

    expect(await screen.findByRole('heading', { name: 'Flat white' })).toBeInTheDocument()
    expect(screen.getByRole('img', { name: 'Rated 4.5 out of 5' })).toBeInTheDocument()
    expect(screen.getByText('£3.40')).toBeInTheDocument()
    expect(screen.getByText(DETAIL.description)).toBeInTheDocument()
  })

  test('test_fr5_no_ratings_yet', async () => {
    mockApi({ 'GET /api/menu/items/1': { body: { ...DETAIL, average_rating: null } } })
    renderAt('/item/1')
    expect(await screen.findByText('No ratings yet')).toBeInTheDocument()
  })

  test('test_fr10_add_to_basket_sends_quantity_and_updates_the_badge_from_the_api', async () => {
    const api = mockApi({
      'GET /api/menu/items/1': { body: DETAIL },
      'GET /api/basket': { body: basket({ items: [], total: '0.00', item_count: 0 }) },
      'POST /api/basket/items': {
        body: basket({ items: [line({ quantity: 2 })], total: '6.80', item_count: 2 }),
      },
    })
    renderAt('/item/1')

    fireEvent.click(await screen.findByRole('button', { name: 'Increase quantity of Flat white' }))
    fireEvent.click(screen.getByRole('button', { name: 'Add 2 to basket' }))

    expect(await screen.findByText('Added to basket')).toBeInTheDocument()
    expect(api.callsTo('POST /api/basket/items')[0].body).toEqual({ item_id: 1, quantity: 2 })
    await waitFor(() =>
      expect(screen.getByRole('link', { name: 'Basket, 2 items' })).toBeInTheDocument(),
    )
  })

  test('test_fr6_unavailable_item_cannot_be_added', async () => {
    mockApi({ 'GET /api/menu/items/1': { body: { ...DETAIL, is_available: false } } })
    renderAt('/item/1')

    const button = await screen.findByRole('button', { name: 'Currently unavailable' })
    expect(button).toHaveAttribute('aria-disabled', 'true')
    expect(screen.getAllByText('Unavailable').length).toBeGreaterThan(0)
    expect(screen.queryByRole('group', { name: 'Quantity of Flat white' })).toBeNull()
  })

  test('test_fr6_item_that_just_became_unavailable_shows_banner_and_refetches', async () => {
    let available = true
    mockApi({
      'GET /api/menu/items/1': () => ({ body: { ...DETAIL, is_available: available } }),
      'POST /api/basket/items': () => {
        available = false
        return apiError(409, 'item_unavailable', 'Sorry, this item is currently unavailable.')
      },
    })
    renderAt('/item/1')

    fireEvent.click(await screen.findByRole('button', { name: 'Add 1 to basket' }))

    expect(await screen.findByText(JUST_UNAVAILABLE)).toBeInTheDocument()
    expect(await screen.findByRole('button', { name: 'Currently unavailable' })).toBeInTheDocument()
  })

  test('test_item_not_found_message', async () => {
    mockApi({ 'GET /api/menu/items/99': apiError(404, 'item_not_found') })
    renderAt('/item/99')

    expect(await screen.findByText('This item is no longer on the menu')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back to menu' })).toHaveAttribute('href', '/menu')
  })
})
