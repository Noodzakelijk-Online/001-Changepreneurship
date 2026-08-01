// @ts-check
import { defineConfig, devices } from '@playwright/test'

const ARTIFACT_DIR = process.env.PLAYWRIGHT_ARTIFACT_DIR || '../graphify-out/playwright-report/landing'
const TEST_RESULTS_DIR = process.env.PLAYWRIGHT_TEST_RESULTS_DIR || '../graphify-out/test-results/landing'

export default defineConfig({
  testDir: './tests',
  timeout: 45_000,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  workers: 1,

  reporter: [
    ['list'],
    ['html', { outputFolder: ARTIFACT_DIR, open: 'never' }],
  ],

  outputDir: TEST_RESULTS_DIR,

  use: {
    baseURL: process.env.BASE_URL || 'http://127.0.0.1:3000',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
    trace: 'retain-on-failure',
  },

  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
})
