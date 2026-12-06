import { expect, test } from '@playwright/test'
import { ITEM, payWithFakeProvider, scanTable } from './helpers'

/**
 * NFR11 cross-browser core flow (runs in every project: Chromium, Firefox, WebKit and the
 * two mobile devices): scan → browse → search → item → add → basket → update quantity →
 * checkout → (fake) payment → confirmation. UC-1 to UC-10.
 */
test('nfr11 core order flow works end to end', async ({ page, request }) => {
  await scanTable(page)

  // FR7 search, FR4 item details.
  await page.getByLabel('Search the menu').fill(ITEM.search)
  // The item can also be in "Popular right now"; both cards open the same page.
  const itemLink = page.getByRole('link', { name: ITEM.name }).first()
  await expect(itemLink).toBeVisible()
  await itemLink.click()
  await expect(page).toHaveURL(/\/item\/\d+$/)

  // FR10 add to basket.
  await page.getByRole('button', { name: /^Add 1 to basket/ }).click()
  await expect(page.getByRole('link', { name: /^Basket, 1 item$/ })).toBeVisible()

  // FR11/FR13 update quantity; the API recalculates the total.
  await page.getByRole('link', { name: /^Basket, 1 item$/ }).click()
  await expect(page).toHaveURL(/\/basket$/)
  await page.getByRole('button', { name: /^Increase quantity of Avocado Toast/ }).click()
  await expect(page.getByRole('link', { name: /^Basket, 2 items$/ })).toBeVisible()
  await expect(page.getByText('£14.50').first()).toBeVisible()

  // FR15/FR16 checkout.
  await page.getByRole('link', { name: 'Checkout' }).click()
  await expect(page).toHaveURL(/\/checkout$/)
  await expect(page.getByRole('link', { name: 'Privacy notice' })).toBeVisible() // NFR12
  await page.getByLabel(/^Name/).fill('Browser Test')
  await page.getByLabel(/^Email/).fill('browser-test@example.com')

  // The fake provider's hosted page doesn't exist: stop the redirect, pay by webhook.
  await page.route('https://checkout.stripe.test/**', (route) =>
    route.fulfill({ status: 200, contentType: 'text/html', body: '<p>Fake Stripe</p>' }),
  )
  // Capture the order response before the page redirects away (Chromium drops the body).
  let resolveStarted: (value: { order_id: number; payment_id: number; total: string; checkout_url: string }) => void
  const startedPromise = new Promise<Parameters<typeof resolveStarted>[0]>((resolve) => {
    resolveStarted = resolve
  })
  await page.route('**/api/orders', async (route) => {
    if (route.request().method() !== 'POST') return route.continue()
    const response = await route.fetch()
    resolveStarted(await response.json())
    await route.fulfill({ response })
  })
  await page.getByRole('button', { name: /^Pay £14\.50 by card/ }).click()
  const started = await startedPromise
  expect(started.total).toBe('14.50')
  await payWithFakeProvider(request, started)

  // Client Q9 confirmation (Stripe's success_url lands here).
  await page.goto(`/order/${started.order_id}`)
  await expect(page.getByRole('heading', { name: /Order placed/ })).toBeVisible()
  await expect(page.getByText(`Order number #${started.order_id}`)).toBeVisible()
})

test('nfr12 privacy notice is reachable without a table session', async ({ page }) => {
  await page.goto('/privacy')
  await expect(page.getByRole('heading', { level: 1, name: 'Privacy notice' })).toBeVisible()
  await expect(page.getByText(/12 months after your order/)).toBeVisible()
})
