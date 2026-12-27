import { defineConfig } from '@playwright/test'

const target = process.env.RIVER_TEST_URL
if (!target || !/^http:\/\/127\.0\.0\.1:\d+$/.test(target) || !process.env.RIVER_TEST_PASSWORD) {
  throw new Error('Run python scripts/acceptance.py to use the isolated database and temporary owner.')
}
export default defineConfig({
  testDir: './tests',
  timeout: 30000,
  expect: { timeout: 6000 },
  workers: 1,
  retries: 0,
  reporter: 'list',
  use: {
    actionTimeout: 6000,
    baseURL: target,
    browserName: 'chromium',
    channel: process.env.BROWSER_CHANNEL || 'msedge',
    reducedMotion: 'reduce',
    viewport: { width: 1366, height: 850 },
    screenshot: 'only-on-failure'
  }
})
