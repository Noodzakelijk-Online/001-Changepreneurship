// @ts-check
import { defineConfig, devices } from '@playwright/test'
import path from 'node:path'
import baseConfig from './playwright.config.js'

const authenticatedUse = { storageState: '/tmp/playwright-auth.json' }
const artifactRoot = process.env.PLAYWRIGHT_ARTIFACT_DIR || '../graphify-out/playwright-report'
const resultsRoot = process.env.PLAYWRIGHT_TEST_RESULTS_DIR || '../graphify-out/test-results'

export default defineConfig(baseConfig, {
  testMatch: '**/compat.spec.js',
  reporter: [
    ['list'],
    ['html', { outputFolder: path.join(artifactRoot, 'compat'), open: 'never' }],
  ],
  outputDir: path.join(resultsRoot, 'compat'),
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'], ...authenticatedUse },
    },
    {
      name: 'firefox',
      use: { ...devices['Desktop Firefox'], ...authenticatedUse },
    },
    {
      name: 'webkit',
      use: { ...devices['Desktop Safari'], ...authenticatedUse },
    },
    {
      name: 'webkit-mobile',
      use: { ...devices['iPhone 13'], ...authenticatedUse },
    },
  ],
})
