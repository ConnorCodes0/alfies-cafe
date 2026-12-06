import { expect, test } from '@playwright/test'
import { TABLE_QR } from './helpers'

/**
 * NFR3: the menu is usable within 3 s on a throttled mobile connection. Uses the same
 * profile as Lighthouse's "Slow 4G" mobile preset: 150 ms RTT, 1.6 Mbit/s down,
 * 750 kbit/s up, 4× CPU slowdown. Chromium only (CDP). Cold cache, production build.
 * The 3 s is measured from navigation start to the first menu item being visible.
 */
const SLOW_4G = {
  offline: false,
  latency: 150,
  downloadThroughput: (1.6 * 1024 * 1024) / 8,
  uploadThroughput: (750 * 1024) / 8,
}
const LIMIT_MS = 3000

test.skip(({ browserName, isMobile }) => browserName !== 'chromium' || !isMobile, 'CDP mobile only')

test('nfr3 menu loads in under 3 s on throttled mobile (Slow 4G, 4x CPU)', async ({ page }) => {
  const cdp = await page.context().newCDPSession(page)
  await cdp.send('Network.enable')
  await cdp.send('Network.setCacheDisabled', { cacheDisabled: true })
  await cdp.send('Network.emulateNetworkConditions', SLOW_4G)
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 })

  const started = Date.now()
  await page.goto(`/t/${TABLE_QR}`)
  await expect(page).toHaveURL(/\/menu$/, { timeout: 15_000 })
  await expect(page.getByRole('link', { name: /, £\d+\.\d{2}$/ }).first()).toBeVisible({
    timeout: 15_000,
  })
  const elapsed = Date.now() - started

  const lcp = await page.evaluate(
    () =>
      new Promise<number>((resolve) => {
        new PerformanceObserver((list) => {
          const entries = list.getEntries()
          resolve(entries[entries.length - 1]?.startTime ?? -1)
        }).observe({ type: 'largest-contentful-paint', buffered: true })
        setTimeout(() => resolve(-1), 1000)
      }),
  )
  test.info().annotations.push({
    type: 'nfr3',
    description: `menu usable after ${elapsed} ms (LCP ${Math.round(lcp)} ms) on Slow 4G + 4x CPU`,
  })
  console.log(`NFR3: menu usable after ${elapsed} ms, LCP ${Math.round(lcp)} ms`)
  expect(elapsed).toBeLessThan(LIMIT_MS)
})
