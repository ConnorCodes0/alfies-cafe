import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, test } from 'vitest'
import { adminHandlers, adminItem, adminItemList, apiError, mockApi, renderAt } from '../../test/api'

const PORRIDGE = adminItem()
const LATTE = adminItem({
  item_id: 2,
  name: 'Latte',
  price: '3.40',
  category: 'drinks',
  category_label: 'Drinks',
  average_rating: null,
  is_available: false,
})

const DELETE_REQUEST = {
  item_id: 1,
  name: 'Porridge',
  confirmation_token: 'token-1',
  expires_at: '2026-12-06T10:05:00Z',
}

function listHandlers(extra = {}) {
  return adminHandlers({ 'GET /api/admin/menu-items': { body: adminItemList([PORRIDGE, LATTE]) }, ...extra })
}

describe('Admin item list (FR6, FR18, UC-14, ui-design §7.2)', () => {
  test('test_fr18_lists_every_item_with_category_price_rating_and_availability', async () => {
    mockApi(listHandlers())
    renderAt('/admin')

    const porridgeRow = (await screen.findByText('Porridge')).closest('tr') as HTMLElement
    expect(within(porridgeRow).getByText('Breakfast')).toBeInTheDocument()
    expect(within(porridgeRow).getByText('£4.00')).toBeInTheDocument()
    expect(within(porridgeRow).getByRole('switch', { name: 'Porridge available' })).toHaveAttribute(
      'aria-checked',
      'true',
    )
    const latteRow = screen.getByText('Latte').closest('tr') as HTMLElement
    expect(within(latteRow).getByRole('switch', { name: 'Latte available' })).toHaveAttribute(
      'aria-checked',
      'false',
    )
    // Not colour alone: the state is written as text too.
    expect(within(latteRow).getByText('Off')).toBeInTheDocument()
    expect(within(latteRow).getByText('Hidden from ordering')).toBeInTheDocument()
  })

  test('test_fr18_category_filter_uses_the_api_categories', async () => {
    mockApi(listHandlers())
    renderAt('/admin')
    await screen.findByText('Porridge')

    fireEvent.change(screen.getByLabelText('Category'), { target: { value: 'drinks' } })

    expect(screen.queryByText('Porridge')).not.toBeInTheDocument()
    expect(screen.getByText('Latte')).toBeInTheDocument()
  })

  test('test_fr18_empty_menu_offers_to_add_the_first_item', async () => {
    mockApi(adminHandlers({ 'GET /api/admin/menu-items': { body: adminItemList([]) } }))
    renderAt('/admin')

    expect(await screen.findByText('No menu items yet')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Add your first item' })).toHaveAttribute(
      'href',
      '/admin/items/new',
    )
  })

  test('test_uc14_disable_toggle_calls_the_api_and_shows_off', async () => {
    const api = mockApi(
      listHandlers({
        'POST /api/admin/menu-items/1/disable': { body: { ...PORRIDGE, is_available: false } },
      }),
    )
    renderAt('/admin')

    fireEvent.click(await screen.findByRole('switch', { name: 'Porridge available' }))

    await waitFor(() =>
      expect(screen.getByRole('switch', { name: 'Porridge available' })).toHaveAttribute(
        'aria-checked',
        'false',
      ),
    )
    expect(api.callsTo('POST /api/admin/menu-items/1/disable')).toHaveLength(1)
  })

  test('test_uc14_enable_toggle_calls_the_enable_route', async () => {
    const api = mockApi(
      listHandlers({ 'POST /api/admin/menu-items/2/enable': { body: { ...LATTE, is_available: true } } }),
    )
    renderAt('/admin')

    fireEvent.click(await screen.findByRole('switch', { name: 'Latte available' }))

    await waitFor(() => expect(api.callsTo('POST /api/admin/menu-items/2/enable')).toHaveLength(1))
    await waitFor(() =>
      expect(screen.getByRole('switch', { name: 'Latte available' })).toHaveAttribute('aria-checked', 'true'),
    )
  })

  test('test_uc14_failed_toggle_keeps_the_old_state_and_shows_an_error', async () => {
    mockApi(listHandlers({ 'POST /api/admin/menu-items/1/disable': apiError(500, 'server_error') }))
    renderAt('/admin')

    fireEvent.click(await screen.findByRole('switch', { name: 'Porridge available' }))

    expect(await screen.findByText(/Couldn't update Porridge/)).toBeInTheDocument()
    expect(screen.getByRole('switch', { name: 'Porridge available' })).toHaveAttribute('aria-checked', 'true')
  })

  test('test_fr20_orders_badge_shows_undelivered_count_and_ignores_errors', async () => {
    mockApi(
      listHandlers({
        'GET /api/admin/orders/undelivered': { body: { orders: [{ order_id: 1 }, { order_id: 2 }] } },
      }),
    )
    renderAt('/admin')
    expect(await screen.findByRole('link', { name: /Orders \(2\)/ })).toHaveAttribute('href', '/admin/orders')
  })

  test('test_nfr7_orders_badge_403_does_not_break_the_list', async () => {
    mockApi(listHandlers({ 'GET /api/admin/orders/undelivered': apiError(403, 'forbidden') }))
    renderAt('/admin')

    expect(await screen.findByText('Porridge')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Orders \(/ })).not.toBeInTheDocument()
  })

  test('test_nfr7_403_on_the_list_shows_not_authorised', async () => {
    mockApi(adminHandlers({ 'GET /api/admin/menu-items': apiError(403, 'forbidden') }))
    renderAt('/admin')

    expect(await screen.findByRole('heading', { name: 'Not authorised' })).toBeInTheDocument()
  })
})

describe('Delete with confirmation (FR19, UC-13, ui-design §7.4)', () => {
  test('test_fr19_delete_asks_for_confirmation_before_deleting', async () => {
    const api = mockApi(
      listHandlers({ 'POST /api/admin/menu-items/1/delete-request': { body: DELETE_REQUEST } }),
    )
    renderAt('/admin')

    fireEvent.click(await screen.findByRole('button', { name: 'Delete Porridge' }))

    const dialog = await screen.findByRole('alertdialog', { name: 'Delete “Porridge”?' })
    expect(within(dialog).getByText(/Past orders keep it/)).toBeInTheDocument()
    expect(api.callsTo('DELETE /api/admin/menu-items/1')).toHaveLength(0)
  })

  test('test_fr19_confirm_sends_the_token_and_removes_the_row', async () => {
    const api = mockApi(
      listHandlers({
        'POST /api/admin/menu-items/1/delete-request': { body: DELETE_REQUEST },
        'DELETE /api/admin/menu-items/1': { status: 204 },
      }),
    )
    renderAt('/admin')
    fireEvent.click(await screen.findByRole('button', { name: 'Delete Porridge' }))

    fireEvent.click(await screen.findByRole('button', { name: 'Delete item' }))

    expect(await screen.findByText('Porridge deleted')).toBeInTheDocument()
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(screen.queryByRole('switch', { name: 'Porridge available' })).not.toBeInTheDocument()
    expect(api.callsTo('DELETE /api/admin/menu-items/1')[0].body).toEqual({ confirmation_token: 'token-1' })
  })

  test('test_fr19_cancel_sends_nothing_and_returns_focus', async () => {
    const api = mockApi(
      listHandlers({ 'POST /api/admin/menu-items/1/delete-request': { body: DELETE_REQUEST } }),
    )
    renderAt('/admin')
    const deleteButton = await screen.findByRole('button', { name: 'Delete Porridge' })
    fireEvent.click(deleteButton)

    const cancel = await screen.findByRole('button', { name: 'Cancel' })
    expect(cancel).toHaveFocus()
    fireEvent.click(cancel)

    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(screen.getByText('Porridge')).toBeInTheDocument()
    expect(api.callsTo('DELETE /api/admin/menu-items/1')).toHaveLength(0)
    expect(screen.getByRole('button', { name: 'Delete Porridge' })).toHaveFocus()
  })

  test('test_fr19_escape_closes_the_dialog_without_deleting', async () => {
    const api = mockApi(
      listHandlers({ 'POST /api/admin/menu-items/1/delete-request': { body: DELETE_REQUEST } }),
    )
    renderAt('/admin')
    fireEvent.click(await screen.findByRole('button', { name: 'Delete Porridge' }))

    fireEvent.keyDown(await screen.findByRole('alertdialog'), { key: 'Escape' })

    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(api.callsTo('DELETE /api/admin/menu-items/1')).toHaveLength(0)
  })

  test('test_fr19_expired_confirmation_requests_a_new_token', async () => {
    let requests = 0
    let deletes = 0
    const api = mockApi(
      listHandlers({
        'POST /api/admin/menu-items/1/delete-request': () => {
          requests += 1
          return { body: { ...DELETE_REQUEST, confirmation_token: `token-${requests}` } }
        },
        'DELETE /api/admin/menu-items/1': () => {
          deletes += 1
          return deletes === 1 ? apiError(409, 'confirmation_invalid') : { status: 204 }
        },
      }),
    )
    renderAt('/admin')
    fireEvent.click(await screen.findByRole('button', { name: 'Delete Porridge' }))

    fireEvent.click(await screen.findByRole('button', { name: 'Delete item' }))
    expect(await screen.findByText('This confirmation expired. Please confirm again.')).toBeInTheDocument()
    await waitFor(() => expect(screen.getByRole('button', { name: 'Delete item' })).toBeEnabled())

    fireEvent.click(screen.getByRole('button', { name: 'Delete item' }))

    expect(await screen.findByText('Porridge deleted')).toBeInTheDocument()
    const deleteCalls = api.callsTo('DELETE /api/admin/menu-items/1')
    expect(deleteCalls[1].body).toEqual({ confirmation_token: 'token-2' })
  })

  test('test_fr19_already_deleted_item_is_removed_from_the_list', async () => {
    mockApi(
      listHandlers({
        'POST /api/admin/menu-items/1/delete-request': { body: DELETE_REQUEST },
        'DELETE /api/admin/menu-items/1': apiError(404, 'item_not_found'),
      }),
    )
    renderAt('/admin')
    fireEvent.click(await screen.findByRole('button', { name: 'Delete Porridge' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Delete item' }))

    expect(await screen.findByText('Porridge was already deleted')).toBeInTheDocument()
    expect(screen.queryByRole('switch', { name: 'Porridge available' })).not.toBeInTheDocument()
  })
})
