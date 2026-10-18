// @ts-check
import { defineConfig, devices } from '@playwright/test'

const ARTIFACT_DIR = process.env.PLAYWRIGHT_ARTIFACT_DIR || '../graphify-out/playwright-report'
const TEST_RESULTS_DIR = process.env.PLAYWRIGHT_TEST_RESULTS_DIR || '../graphify-out/test-results'

/**
 * Playwright config for Changepreneurship E2E + visual tests.
 * In Docker: BASE_URL=http://frontend-e2e (isolated internal Docker network).
 * Locally:   BASE_URL=http://127.0.0.1:3000
 */
export default defineConfig({
  testDir: './tests',
  timeout: 45_000,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  workers: 1,  // serial — single app instance

  reporter: [
    ['list'],
    ['html', { outputFolder: ARTIFACT_DIR, open: 'never' }],
  ],

  outputDir: TEST_RESULTS_DIR,

  use: {
    baseURL: process.env.BASE_URL || 'http://127.0.0.1:3000',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
    trace: 'on-first-retry',
    // Reuse saved session state so each test doesn't re-authenticate
    // (avoids hitting the backend 10/min login rate limit)
    storageState: { cookies: [], origins: [] },
  },

  // Global setup: authenticate once and save session state
  globalSetup: process.env.PLAYWRIGHT_SKIP_GLOBAL_SETUP === 'true' ? undefined : './global-setup.js',

  projects: [
    {
      name: 'chromium',
      use: {
        ...devices['Desktop Chrome'],
        storageState: process.env.PLAYWRIGHT_SKIP_GLOBAL_SETUP === 'true'
          ? { cookies: [], origins: [] }
          : '/tmp/playwright-auth.json',
      },
    },
  ],
})
