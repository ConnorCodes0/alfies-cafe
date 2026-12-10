import { expect, test, type Page } from '@playwright/test'
import { ITEM, expectNoHorizontalScroll, scanTable } from './helpers'

/**
 * NFR6/NFR10: phone (360×800), tablet (768×1024) and desktop (1280×800). No sideways
 * scrolling on any customer page, and tap targets at least 44 px on touch-size screens.
 * Viewport sizes are set here, so this only needs one browser engine.
 */
const VIEWPORTS = [
  { name: 'phone', width: 360, height: 800 },
  { name: 'tablet', width: 768, height: 1024 },
  { name: 'desktop', width: 1280, height: 800 },
]
const MIN_TAP = 44

test.skip(({ browserName, isMobile }) => browserName !== 'chromium' || isMobile, 'one engine is enough')

async function smallTapTargets(page: Page): Promise<string[]> {
  return page.evaluate((min) => {
    const targets = document.querySelectorAll<HTMLElement>(
      'main button, main [role="button"], main input:not([type="hidden"]), main select, main textarea, header a, header button, main a.button',
    )
    const small: string[] = []
    for (const element of targets) {
      const box = element.getBoundingClientRect()
      if (box.width === 0 || box.height === 0) continue // not shown
      if (box.height < min - 0.5 || box.width < min - 0.5) {
        const label = element.getAttribute('aria-label') ?? element.textContent?.trim() ?? element.tagName
        small.push(`${label} (${Math.round(box.width)}×${Math.round(box.height)})`)
      }
    }
    return small
  }, MIN_TAP)
}

for (const viewport of VIEWPORTS) {
  test(`nfr10 ${viewport.name} ${viewport.width}px: no overflow, usable navigation`, async ({ page }) => {
    await page.setViewportSize({ width: viewport.width, height: viewport.height })
    const checkTaps = viewport.width < 1024

    // Menu.
    await scanTable(page)
    await expectNoHorizontalScroll(page)
    if (checkTaps) expect(await smallTapTargets(page), 'menu tap targets').toEqual([])

    // Item.
    await page.getByLabel('Search the menu').fill(ITEM.search)
    await page.getByRole('link', { name: ITEM.name }).first().click()
    await expect(page.getByRole('button', { name: /^Add 1 to basket/ })).toBeVisible()
    await expectNoHorizontalScroll(page)
    if (checkTaps) expect(await smallTapTargets(page), 'item tap targets').toEqual([])
    await page.getByRole('button', { name: /^Add 1 to basket/ }).click()
    await expect(page.getByRole('link', { name: /^Basket, \d+ items?$/ }).first()).toBeVisible()

    // Basket (NFR6: reachable in one tap from the header).
    await page.getByRole('link', { name: /^Basket, \d+ items?$/ }).first().click()
    await expect(page).toHaveURL(/\/basket$/)
    await expectNoHorizontalScroll(page)
    if (checkTaps) expect(await smallTapTargets(page), 'basket tap targets').toEqual([])

    // Checkout.
    await page.getByRole('link', { name: 'Checkout' }).click()
    await expect(page.getByLabel(/^Name/)).toBeVisible()
    await expectNoHorizontalScroll(page)
    if (checkTaps) expect(await smallTapTargets(page), 'checkout tap targets').toEqual([])

    // Privacy notice.
    await page.goto('/privacy')
    await expectNoHorizontalScroll(page)
  })
}
