import { defineConfig, devices } from '@playwright/test'

/**
 * Phase 9 browser tests against the production build (`vite build` + `vite preview`),
 * with the backend on :8000 running PAYMENT_PROVIDER=fake (see README.md).
 *
 * NFR11: Chromium (Chrome and Edge), Firefox and WebKit (Safari's engine).
 * NFR6/NFR10: phone, tablet and desktop viewports in e2e/responsive.spec.ts.
 * NFR3: throttled mobile menu load in e2e/performance.spec.ts (Chromium only: it uses CDP).
 */
const BASE_URL = process.env.NFR_BASE_URL ?? 'http://127.0.0.1:4173'

export default defineConfig({
  testDir: './e2e',
  timeout: 60_000,
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [['list'], ['html', { outputFolder: 'playwright-report', open: 'never' }]],
  outputDir: 'test-results',
  use: {
    baseURL: BASE_URL,
    trace: 'retain-on-failure',
  },
  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
    { name: 'firefox', use: { ...devices['Desktop Firefox'] } },
    { name: 'webkit', use: { ...devices['Desktop Safari'] } },
    { name: 'mobile-chromium', use: { ...devices['Pixel 7'] } },
    { name: 'mobile-webkit', use: { ...devices['iPhone 15'] } },
  ],
  webServer: [
    {
      command: 'uvicorn app.main:app --host 127.0.0.1 --port 8000 --env-file ../tests/nfr/loadtest-settings.txt',
      cwd: '../../backend',
      url: 'http://127.0.0.1:8000/health',
      reuseExistingServer: true,
      timeout: 60_000,
    },
    {
      command: 'npm run build && npm run preview -- --host 127.0.0.1 --port 4173 --strictPort',
      cwd: '../../frontend',
      url: BASE_URL,
      reuseExistingServer: true,
      timeout: 180_000,
    },
  ],
})
