import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// https://vite.dev/config/
export default defineConfig({
  devtools: {
    // Remove this `apply` property to enable devtools for build as well
    apply: 'serve',
  },
  plugins: [react()],
  server: {
    // Same-origin API in development: the HttpOnly session cookie (path /api,
    // SameSite=Lax) just works and the Origin header stays localhost:5173.
    // /media: uploaded menu item images, served by the API (MEDIA_URL_PREFIX).
    proxy: {
      '/api': 'http://localhost:8000',
      '/media': 'http://localhost:8000',
    },
  },
  // `npm run preview` serves the production build (Phase 9 browser/performance tests)
  // with the same same-origin API proxy.
  preview: {
    proxy: {
      '/api': 'http://127.0.0.1:8000',
      '/media': 'http://127.0.0.1:8000',
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: './src/test/setup.ts',
  },
})
