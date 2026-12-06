import { act, fireEvent, screen, waitFor } from '@testing-library/react'
import { describe, expect, test } from 'vitest'
import { SESSION_ENDED_TEXT } from './layouts/CustomerLayout'
import { OFFLINE_MESSAGE } from './layouts/RootLayout'
import { apiError, basket, line, mockApi, renderAt, SESSION } from './test/api'

const MENU = { menu_name: 'Menu', categories: [], result_count: 0, message: null }

describe('Routing and table session (FR1, FR2, UC-1, UC-2, Q14)', () => {
  test('test_fr1_qr_landing_starts_a_session_and_replaces_itself_with_the_menu', async () => {
    const api = mockApi({
      'GET /api/sessions/current': apiError(401, 'session_required'),
      'POST /api/sessions': { status: 201, body: { ...SESSION, table_number: 7 } },
      'GET /api/menu': { body: MENU },
    })
    const { router } = renderAt('/t/table-7-abc')

    await waitFor(() => expect(router.state.location.pathname).toBe('/menu'))
    expect(router.state.historyAction).toBe('REPLACE')
    expect(await screen.findByText('Table 7')).toBeInTheDocument()
    expect(api.callsTo('POST /api/sessions')[0].body).toEqual({ qr_reference: 'table-7-abc' })
  })

  test('test_fr1_invalid_qr_code_shows_help', async () => {
    mockApi({
      'GET /api/sessions/current': apiError(401, 'session_required'),
      'POST /api/sessions': apiError(404, 'invalid_qr'),
    })
    renderAt('/t/nope')

    expect(await screen.findByText(/We couldn't recognise this table code/)).toBeInTheDocument()
  })

  test('test_q14_reload_restores_session_and_basket_from_the_server', async () => {
    mockApi({
      'GET /api/basket': {
        body: basket({ items: [line({ name: 'Scone', quantity: 3, subtotal: '7.50' })], total: '7.50' }),
      },
    })
    renderAt('/basket')

    expect(await screen.findByText('Scone')).toBeInTheDocument()
    expect(screen.getByText('Table 4')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Basket, 3 items' })).toBeInTheDocument()
  })

  test('test_q14_expired_session_asks_the_customer_to_rescan', async () => {
    mockApi({ 'GET /api/sessions/current': apiError(401, 'session_expired') })
    renderAt('/menu')

    expect(await screen.findByText(SESSION_ENDED_TEXT)).toBeInTheDocument()
  })

  test('test_q14_session_expiring_mid_visit_shows_the_rescan_screen', async () => {
    mockApi({
      'GET /api/basket': apiError(401, 'session_expired'),
    })
    renderAt('/basket')

    expect(await screen.findByText(SESSION_ENDED_TEXT)).toBeInTheDocument()
  })

  test('test_q14_going_offline_shows_a_toast_and_reconnecting_refetches', async () => {
    const api = mockApi()
    renderAt('/basket')
    await screen.findByText('Flat white')
    const before = api.callsTo('GET /api/basket').length

    act(() => {
      window.dispatchEvent(new Event('offline'))
    })
    expect(await screen.findByText(OFFLINE_MESSAGE)).toBeInTheDocument()

    act(() => {
      window.dispatchEvent(new Event('online'))
    })
    await waitFor(() => expect(api.callsTo('GET /api/basket').length).toBeGreaterThan(before))
    expect(api.callsTo('GET /api/sessions/current').length).toBeGreaterThan(1)
  })

  test('test_first_load_offline_offers_try_again', async () => {
    let offline = true
    mockApi({
      'GET /api/sessions/current': () =>
        offline ? { status: 503, body: {} } : { body: SESSION },
      'GET /api/menu': { body: MENU },
    })
    renderAt('/menu')

    const tryAgain = await screen.findByRole('button', { name: 'Try again' })
    expect(screen.getByText(/Your basket is saved/)).toBeInTheDocument()
    offline = false
    fireEvent.click(tryAgain)
    expect(await screen.findByText('Table 4')).toBeInTheDocument()
  })

  test('unknown routes show a not-found page', async () => {
    mockApi()
    renderAt('/nowhere')
    expect(await screen.findByRole('heading', { name: 'Page not found' })).toBeInTheDocument()
  })
})
