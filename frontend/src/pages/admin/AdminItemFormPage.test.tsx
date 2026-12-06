import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, test, vi } from 'vitest'
import { adminHandlers, adminItem, adminItemList, apiError, mockApi, renderAt } from '../../test/api'

function change(label: RegExp | string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } })
}

async function fillNewItem() {
  fireEvent.change(await screen.findByLabelText(/^Name/), { target: { value: ' Scone ' } })
  change(/^Description/, 'Fruit scone with jam')
  change(/^Price/, '2.5')
  change(/^Image URL/, '/images/scone.jpg')
  change(/^Category/, 'cakes_pastries')
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('Admin add/edit item form (FR18, UC-12, Open question 13, ui-design §7.3)', () => {
  test('test_uc12_add_item_sends_price_as_a_decimal_string', async () => {
    const api = mockApi(
      adminHandlers({
        'GET /api/admin/menu-items': { body: adminItemList() },
        'POST /api/admin/menu-items': { status: 201, body: adminItem({ item_id: 9, name: 'Scone' }) },
      }),
    )
    const { router } = renderAt('/admin/items/new')

    await fillNewItem()
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/admin'))
    expect(api.callsTo('POST /api/admin/menu-items')[0].body).toEqual({
      name: 'Scone',
      description: 'Fruit scone with jam',
      price: '2.50',
      image_url: '/images/scone.jpg',
      category: 'cakes_pastries',
      is_available: true,
    })
    expect(await screen.findByText('Saved')).toBeInTheDocument()
  })

  test('test_fr18_category_select_lists_the_api_categories', async () => {
    mockApi(adminHandlers({ 'GET /api/admin/menu-items': { body: adminItemList() } }))
    renderAt('/admin/items/new')

    const select = await screen.findByLabelText(/^Category/)
    const labels = Array.from((select as HTMLSelectElement).options).map((option) => option.text)
    expect(labels).toEqual([
      'Select…',
      'Breakfast',
      'Lunch',
      'Light bites',
      'Drinks',
      'Cakes & Pastries',
      'Merchandise',
    ])
  })

  test('test_fr18_category_select_falls_back_to_the_fixed_six', async () => {
    mockApi(adminHandlers({ 'GET /api/admin/menu-items': { body: { items: [] } } }))
    renderAt('/admin/items/new')

    const select = (await screen.findByLabelText(/^Category/)) as HTMLSelectElement
    expect(select.options).toHaveLength(7)
  })

  test('test_uc12_invalid_fields_are_flagged_before_anything_is_sent', async () => {
    const api = mockApi(adminHandlers({ 'GET /api/admin/menu-items': { body: adminItemList() } }))
    renderAt('/admin/items/new')

    fireEvent.change(await screen.findByLabelText(/^Price/), { target: { value: '3.999' } })
    change(/^Image URL/, 'ftp://x')
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(screen.getByText(/Enter a name/)).toBeInTheDocument()
    expect(screen.getByText('Enter a description')).toBeInTheDocument()
    expect(screen.getByText('Price must be 0 or more with up to 2 decimal places')).toBeInTheDocument()
    expect(screen.getByText(/Enter an image URL/)).toBeInTheDocument()
    expect(screen.getByText('Choose a category')).toBeInTheDocument()
    expect(screen.getByLabelText(/^Name/)).toHaveFocus()
    expect(screen.getByLabelText(/^Price/)).toHaveAttribute('aria-invalid', 'true')
    expect(api.callsTo('POST /api/admin/menu-items')).toHaveLength(0)
  })

  test('test_uc12_server_price_error_is_shown_on_the_price_field', async () => {
    mockApi(
      adminHandlers({
        'GET /api/admin/menu-items': { body: adminItemList() },
        'POST /api/admin/menu-items': apiError(
          422,
          'invalid_price',
          'Price must be a number of pounds and pence, zero or more (e.g. 3.50).',
        ),
      }),
    )
    renderAt('/admin/items/new')
    await fillNewItem()
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(await screen.findByText(/Price must be a number of pounds and pence/)).toBeInTheDocument()
    expect(screen.getByLabelText(/^Price/)).toHaveFocus()
  })

  test('test_fr18_edit_loads_the_item_and_patches_only_changed_fields', async () => {
    const api = mockApi(
      adminHandlers({
        'GET /api/admin/menu-items': { body: adminItemList() },
        'PATCH /api/admin/menu-items/1': { body: adminItem({ price: '4.25' }) },
      }),
    )
    const { router } = renderAt('/admin/items/1')

    const price = await screen.findByLabelText(/^Price/)
    expect(price).toHaveValue('4.00')
    expect(screen.getByLabelText(/^Name/)).toHaveValue('Porridge')
    expect(screen.getByLabelText(/^Category/)).toHaveValue('breakfast')

    fireEvent.change(price, { target: { value: '4.25' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/admin'))
    expect(api.callsTo('PATCH /api/admin/menu-items/1')[0].body).toEqual({ price: '4.25' })
  })

  test('test_fr18_edit_unknown_item_shows_no_longer_exists', async () => {
    mockApi(adminHandlers({ 'GET /api/admin/menu-items': { body: adminItemList() } }))
    renderAt('/admin/items/99')

    expect(await screen.findByRole('heading', { name: 'This item no longer exists' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back to items' })).toHaveAttribute('href', '/admin')
  })

  test('test_fr18_cancel_with_unsaved_changes_asks_to_discard', async () => {
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false)
    mockApi(adminHandlers({ 'GET /api/admin/menu-items': { body: adminItemList() } }))
    const { router } = renderAt('/admin/items/1')

    fireEvent.change(await screen.findByLabelText(/^Name/), { target: { value: 'Big porridge' } })
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))

    expect(confirm).toHaveBeenCalledWith('Discard changes?')
    expect(router.state.location.pathname).toBe('/admin/items/1')

    confirm.mockReturnValue(true)
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(router.state.location.pathname).toBe('/admin'))
  })

  test('test_fr18_cancel_without_changes_does_not_ask', async () => {
    const confirm = vi.spyOn(window, 'confirm')
    mockApi(adminHandlers({ 'GET /api/admin/menu-items': { body: adminItemList() } }))
    const { router } = renderAt('/admin/items/1')

    await screen.findByLabelText(/^Name/)
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/admin'))
    expect(confirm).not.toHaveBeenCalled()
  })
})
