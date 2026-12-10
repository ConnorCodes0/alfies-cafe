import { act, fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, test, vi } from 'vitest'
import { adminHandlers, adminItemList, apiError, MANAGER, mockApi, renderAt } from '../../test/api'

async function fillLogin(username = 'sam', password = 'secret') {
  fireEvent.change(await screen.findByLabelText('Username'), { target: { value: username } })
  fireEvent.change(screen.getByLabelText('Password'), { target: { value: password } })
}

const LOGGED_OUT = { 'GET /api/admin/me': apiError(401, 'auth_required') }

afterEach(() => {
  vi.useRealTimers()
})

describe('Admin login and auth guard (FR18, NFR7, UC-11)', () => {
  test('test_nfr7_admin_page_redirects_to_login_when_not_logged_in', async () => {
    mockApi(LOGGED_OUT)
    const { router } = renderAt('/admin')

    await waitFor(() => expect(router.state.location.pathname).toBe('/admin/login'))
    expect(await screen.findByRole('heading', { name: /Admin/ })).toBeInTheDocument()
    expect(screen.queryByText(/session has ended/)).not.toBeInTheDocument()
  })

  test('test_uc11_successful_login_opens_the_item_list', async () => {
    const api = mockApi({
      ...LOGGED_OUT,
      'POST /api/admin/login': { body: { manager: MANAGER, expires_at: '2026-12-06T18:00:00Z' } },
      'GET /api/admin/menu-items': { body: adminItemList() },
      'GET /api/admin/orders/undelivered': { body: { orders: [] } },
    })
    const { router } = renderAt('/admin/login')

    await fillLogin('  sam ', 'secret')
    fireEvent.click(await screen.findByRole('button', { name: 'Log in' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/admin'))
    expect(api.callsTo('POST /api/admin/login')[0].body).toEqual({ username: 'sam', password: 'secret' })
    expect(await screen.findByText('Porridge')).toBeInTheDocument()
    expect(screen.getByText('sam')).toBeInTheDocument()
  })

  test('test_uc11_wrong_password_shows_generic_error_and_clears_password', async () => {
    mockApi({
      ...LOGGED_OUT,
      'POST /api/admin/login': apiError(401, 'invalid_credentials', 'Invalid username or password.'),
    })
    renderAt('/admin/login')

    await fillLogin()
    fireEvent.click(await screen.findByRole('button', { name: 'Log in' }))

    expect(await screen.findByText('Username or password is incorrect')).toBeInTheDocument()
    const password = screen.getByLabelText('Password')
    expect(password).toHaveValue('')
    expect(password).toHaveFocus()
  })

  test('test_nfr7_empty_fields_are_flagged_before_anything_is_sent', async () => {
    const api = mockApi(LOGGED_OUT)
    renderAt('/admin/login')

    fireEvent.click(await screen.findByRole('button', { name: 'Log in' }))

    expect(screen.getByText('Enter your username')).toBeInTheDocument()
    expect(screen.getByText('Enter your password')).toBeInTheDocument()
    expect(api.callsTo('POST /api/admin/login')).toHaveLength(0)
  })

  test('test_nfr7_too_many_attempts_shows_countdown_and_disables_login', async () => {
    mockApi({
      ...LOGGED_OUT,
      'POST /api/admin/login': {
        ...apiError(429, 'too_many_attempts'),
        headers: { 'Retry-After': '65' },
      },
    })
    renderAt('/admin/login')

    await fillLogin()
    fireEvent.click(await screen.findByRole('button', { name: 'Log in' }))

    expect(await screen.findByText('Too many attempts. Try again in 1:05')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Log in' })).toBeDisabled()
  })

  test('test_nfr7_countdown_ticks_down_and_reenables_login', async () => {
    mockApi({
      ...LOGGED_OUT,
      'POST /api/admin/login': { ...apiError(429, 'too_many_attempts'), headers: { 'Retry-After': '2' } },
    })
    vi.useFakeTimers({ shouldAdvanceTime: true })
    renderAt('/admin/login')
    await fillLogin()
    fireEvent.click(await screen.findByRole('button', { name: 'Log in' }))
    expect(await screen.findByText('Too many attempts. Try again in 0:02')).toBeInTheDocument()

    await act(async () => {
      vi.advanceTimersByTime(1000)
    })
    expect(screen.getByText('Too many attempts. Try again in 0:01')).toBeInTheDocument()
    await act(async () => {
      vi.advanceTimersByTime(1000)
    })
    expect(screen.queryByText(/Too many attempts/)).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Log in' })).toBeEnabled()
  })

  test('test_uc11_already_logged_in_manager_is_sent_to_the_item_list', async () => {
    mockApi(adminHandlers({ 'GET /api/admin/menu-items': { body: adminItemList() } }))
    const { router } = renderAt('/admin/login')

    await waitFor(() => expect(router.state.location.pathname).toBe('/admin'))
  })

  test('test_nfr7_forbidden_manager_sees_not_authorised', async () => {
    mockApi({ 'GET /api/admin/me': apiError(403, 'forbidden') })
    renderAt('/admin')

    expect(await screen.findByRole('heading', { name: 'Not authorised' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back to login' })).toHaveAttribute('href', '/admin/login')
  })

  test('test_uc11_logout_ends_the_session_and_shows_logged_out', async () => {
    const api = mockApi(
      adminHandlers({
        'GET /api/admin/menu-items': { body: adminItemList() },
        'POST /api/admin/logout': { status: 204 },
      }),
    )
    const { router } = renderAt('/admin')

    fireEvent.click(await screen.findByRole('button', { name: 'Log out' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/admin/login'))
    expect(await screen.findByText("You've logged out")).toBeInTheDocument()
    expect(api.callsTo('POST /api/admin/logout')).toHaveLength(1)
  })

  test('test_nfr7_session_expiry_mid_use_redirects_to_login_with_message', async () => {
    mockApi(
      adminHandlers({
        'GET /api/admin/menu-items': { body: adminItemList() },
        'POST /api/admin/menu-items/1/disable': apiError(401, 'auth_required'),
      }),
    )
    const { router } = renderAt('/admin')

    fireEvent.click(await screen.findByRole('switch', { name: 'Porridge available' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/admin/login'))
    expect(await screen.findByText('Your session has ended, please log in again')).toBeInTheDocument()
  })

  test('test_nfr7_admin_pages_do_not_load_the_customer_session', async () => {
    const api = mockApi(adminHandlers({ 'GET /api/admin/menu-items': { body: adminItemList() } }))
    renderAt('/admin')

    expect(await screen.findByText('Porridge')).toBeInTheDocument()
    expect(api.callsTo('GET /api/sessions/current')).toHaveLength(0)
    expect(api.callsTo('GET /api/basket')).toHaveLength(0)
  })
})
