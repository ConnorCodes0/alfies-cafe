import { fireEvent, screen, waitFor } from '@testing-library/react'
import { describe, expect, test } from 'vitest'
import type { MenuOut } from '../api/types'
import { item, mockApi, renderAt, type ApiCall } from '../test/api'

const FULL_MENU: MenuOut = {
  menu_name: "Alfie's Menu",
  categories: [
    {
      code: 'hot_drinks',
      label: 'Hot drinks',
      items: [item(), item({ item_id: 2, name: 'Latte', price: '3.20', average_rating: null })],
    },
    {
      code: 'breakfast',
      label: 'Breakfast',
      items: [item({ item_id: 3, name: 'Porridge', price: '4.00', category: 'breakfast', is_available: false })],
    },
    { code: 'desserts', label: 'Desserts', items: [] },
  ],
  result_count: 3,
  message: null,
}

const BREAKFAST_ONLY: MenuOut = { ...FULL_MENU, categories: [FULL_MENU.categories[1]], result_count: 1 }

function menuHandler(call: ApiCall) {
  const params = new URL(call.path, 'http://localhost').searchParams
  if (params.get('category') === 'breakfast') return { body: BREAKFAST_ONLY }
  if (params.get('q') === 'vegan') {
    return {
      body: { ...FULL_MENU, categories: [], result_count: 0, message: "No items match 'vegan'" },
    }
  }
  return { body: FULL_MENU }
}

describe('Menu page (FR3, FR5-FR9, UC-1, UC-4, UC-5)', () => {
  test('test_fr3_shows_items_grouped_by_category_and_hides_empty_ones', async () => {
    mockApi({ 'GET /api/menu': menuHandler })
    renderAt('/menu')

    expect(await screen.findByRole('heading', { name: 'Hot drinks' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Breakfast' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Desserts' })).toBeNull()
    expect(screen.getByRole('link', { name: 'Flat white, £3.40' })).toHaveAttribute('href', '/item/1')
    expect(screen.getByText('Table 4')).toBeInTheDocument()
  })

  test('test_fr6_unavailable_item_stays_visible_with_a_text_badge', async () => {
    mockApi({ 'GET /api/menu': menuHandler })
    renderAt('/menu')

    const card = await screen.findByRole('link', { name: 'Porridge, £4.00, unavailable' })
    expect(card).toHaveTextContent('Unavailable')
  })

  test('test_fr5_cards_show_ratings_or_no_ratings_yet', async () => {
    mockApi({ 'GET /api/menu': menuHandler })
    renderAt('/menu')

    expect(await screen.findAllByRole('img', { name: 'Rated 4.5 out of 5' })).not.toHaveLength(0)
    expect(screen.getByText('No ratings yet')).toBeInTheDocument()
  })

  test('test_fr7_category_chip_filters_the_menu', async () => {
    const api = mockApi({ 'GET /api/menu': menuHandler })
    const { router } = renderAt('/menu')

    fireEvent.click(await screen.findByRole('button', { name: 'Breakfast' }))

    await waitFor(() => expect(screen.queryByRole('heading', { name: 'Hot drinks' })).toBeNull())
    expect(router.state.location.search).toBe('?category=breakfast')
    expect(screen.getByRole('button', { name: 'Breakfast' })).toHaveAttribute('aria-pressed', 'true')
    expect(api.calls.some((c) => c.path === '/api/menu?category=breakfast')).toBe(true)
  })

  test('test_fr8_search_is_debounced_and_shows_the_api_empty_message', async () => {
    const api = mockApi({ 'GET /api/menu': menuHandler })
    renderAt('/menu')
    await screen.findByRole('heading', { name: 'Hot drinks' })

    fireEvent.change(screen.getByLabelText('Search the menu'), { target: { value: 'veg' } })
    fireEvent.change(screen.getByLabelText('Search the menu'), { target: { value: 'vegan' } })

    expect(await screen.findByText("No items match 'vegan'")).toBeInTheDocument()
    expect(api.calls.filter((c) => c.path.startsWith('/api/menu?q='))).toHaveLength(1)

    fireEvent.click(screen.getByRole('button', { name: 'Clear search' }))
    expect(await screen.findByRole('heading', { name: 'Hot drinks' })).toBeInTheDocument()
    expect(screen.getByLabelText('Search the menu')).toHaveValue('')
  })

  test('test_fr7_filtered_url_is_restored_on_reload', async () => {
    mockApi({ 'GET /api/menu': menuHandler })
    renderAt('/menu?category=breakfast')

    expect(await screen.findByRole('heading', { name: 'Breakfast' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Hot drinks' })).toBeNull()
    // Chips still list every non-empty category.
    expect(await screen.findByRole('button', { name: 'Hot drinks' })).toBeInTheDocument()
  })

  test('test_fr9_popular_items_shown_when_available_and_hidden_on_failure', async () => {
    mockApi({
      'GET /api/menu': menuHandler,
      'GET /api/menu/popular': { body: { items: [item({ item_id: 2, name: 'Latte' })] } },
    })
    renderAt('/menu')
    expect(await screen.findByRole('heading', { name: 'Popular right now' })).toBeInTheDocument()
  })

  test('test_fr9_popular_section_hidden_when_the_request_fails', async () => {
    mockApi({
      'GET /api/menu': menuHandler,
      'GET /api/menu/popular': { status: 500, body: {} },
    })
    renderAt('/menu')
    await screen.findByRole('heading', { name: 'Hot drinks' })
    expect(screen.queryByRole('heading', { name: 'Popular right now' })).toBeNull()
  })

  test('test_menu_server_error_shows_retry', async () => {
    let fail = true
    mockApi({
      'GET /api/menu': (call) => (fail ? { status: 500, body: {} } : menuHandler(call)),
    })
    renderAt('/menu')

    expect(await screen.findByText('Something went wrong. Please try again.')).toBeInTheDocument()
    fail = false
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }))
    expect(await screen.findByRole('heading', { name: 'Hot drinks' })).toBeInTheDocument()
  })
})
