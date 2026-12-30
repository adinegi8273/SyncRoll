import { defineConfig } from '@playwright/test'

// Start the app first (python run_all.py), and add the demo data.
export default defineConfig({
  testDir: 'e2e',
  workers: 1,
  use: {
    baseURL: process.env.E2E_URL ?? 'http://127.0.0.1:8000/app/',
    channel: process.env.E2E_CHANNEL,
    screenshot: 'only-on-failure',
  },
})
