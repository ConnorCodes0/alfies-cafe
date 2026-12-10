import { createHmac } from 'node:crypto'
import { expect, type APIRequestContext, type Page } from '@playwright/test'

/** Backend address for the fake-payment webhook (the browser itself uses the preview proxy). */
export const API_URL = process.env.NFR_API_URL ?? 'http://127.0.0.1:8000'
/** Public test-only secret of FakePaymentGateway; valid only with PAYMENT_PROVIDER=fake. */
const WEBHOOK_SECRET = 'whsec_test_fake_gateway_secret'
export const TABLE_QR = 'alfies-table-01'
export const ITEM = { search: 'avocado', name: /^Avocado Toast/ }

interface CheckoutStarted {
  order_id: number
  payment_id: number
  total: string
  checkout_url: string
}

/** Scan the table QR code and wait for the menu (UC-1, FR1-FR3). */
export async function scanTable(page: Page): Promise<void> {
  await page.goto(`/t/${TABLE_QR}`)
  await expect(page).toHaveURL(/\/menu$/)
  await expect(page.getByRole('heading', { name: 'Breakfast' })).toBeVisible()
}

/** Plays Stripe: marks the fake Checkout Session paid with a signed webhook (FR17). */
export async function payWithFakeProvider(
  request: APIRequestContext,
  started: CheckoutStarted,
): Promise<void> {
  const reference = started.checkout_url.split('/').pop() ?? ''
  const body = JSON.stringify({
    id: `evt_e2e_${reference}`,
    object: 'event',
    type: 'checkout.session.completed',
    data: {
      object: {
        id: reference,
        status: 'complete',
        payment_status: 'paid',
        amount_total: Math.round(Number(started.total) * 100),
        currency: 'gbp',
        metadata: { order_id: String(started.order_id), payment_id: String(started.payment_id) },
      },
    },
  })
  const timestamp = Math.floor(Date.now() / 1000)
  const digest = createHmac('sha256', WEBHOOK_SECRET).update(`${timestamp}.${body}`).digest('hex')
  const response = await request.post(`${API_URL}/api/payments/webhook`, {
    data: body,
    headers: { 'Content-Type': 'application/json', 'Stripe-Signature': `t=${timestamp},v1=${digest}` },
  })
  expect(response.ok()).toBeTruthy()
}

/** NFR10: nothing wider than the viewport (no sideways scrolling). */
export async function expectNoHorizontalScroll(page: Page): Promise<void> {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  )
  expect(overflow, 'page scrolls sideways').toBeLessThanOrEqual(1)
}
