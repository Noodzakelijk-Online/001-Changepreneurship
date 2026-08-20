// @ts-check
/**
 * Global setup: authenticate once as demo_full and save session state.
 * Also fetches tokens for the immutable draft_phase3 contract fixture and the
 * isolated action_lifecycle founder used by state-mutating action tests.
 * Saves the raw session token to /tmp/playwright-token.txt so tests
 * can inject it via page.addInitScript() BEFORE the React app initializes.
 * This avoids repeated logins that trigger the backend rate limit.
 */
import { chromium } from '@playwright/test'
import { writeFileSync } from 'fs'

const CREDS            = { username: 'demo_full', password: 'DemoFull2024!' }
const DRAFT_CREDS      = { username: 'draft_phase3', password: 'DraftPhase32024!' }
const ACTION_CREDS     = { username: 'action_lifecycle', password: 'ActionLifecycle2024!' }
const BASE             = process.env.BASE_URL || 'http://127.0.0.1:3000'
const STATE            = '/tmp/playwright-auth.json'
const TOKEN_FILE       = '/tmp/playwright-token.txt'
const DRAFT_TOKEN_FILE = '/tmp/playwright-draft-token.txt'
const ACTION_TOKEN_FILE = '/tmp/playwright-action-token.txt'

async function saveRequiredApiToken(page, { credentials, label, outputPath }) {
  const response = await page.request.post(`${BASE}/api/auth/login`, {
    data: {
      email: `${credentials.username}@changepreneurship.test`,
      password: credentials.password,
    },
  })
  if (!response.ok()) {
    throw new Error(
      `[globalSetup] required ${label} fixture login failed with HTTP ${response.status()}`
    )
  }
  const body = await response.json()
  if (!body.session_token) {
    throw new Error(`[globalSetup] required ${label} fixture returned no session_token`)
  }
  writeFileSync(outputPath, body.session_token)
  console.log(`[globalSetup] ${label} token saved:`, outputPath)
}

export default async function globalSetup() {
  // The Compose `fixture-seed` service runs all deterministic fixture scripts
  // before this container starts. Do not try to use `docker exec` here: the
  // Playwright container deliberately has no Docker socket or CLI access.
  const browser = await chromium.launch()
  const page    = await browser.newPage({ baseURL: BASE })

  await page.goto('/login')
  await page.locator('input[name="username"], input[id="login-username"]').waitFor({ state: 'visible', timeout: 15_000 })
  await page.locator('input[name="username"], input[id="login-username"]').fill(CREDS.username)
  await page.locator('input[name="password"], input[id="login-password"]').fill(CREDS.password)
  await Promise.all([
    page.getByRole('button', { name: /sign in|log in|login/i }).click(),
    page.waitForFunction(
      () => sessionStorage.getItem('changepreneurship_session_token') !== null,
      { timeout: 30_000 }
    ),
  ])

  // Save raw token so tests can inject via addInitScript (survives app startup)
  const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  writeFileSync(TOKEN_FILE, token)

  // Also save storageState (cookies, etc.)
  await page.context().storageState({ path: STATE })

  // ── Fetch required draft_phase3 fixture token via API ─────────────────────
  await saveRequiredApiToken(page, {
    credentials: DRAFT_CREDS,
    label: 'draft_phase3',
    outputPath: DRAFT_TOKEN_FILE,
  })
  await saveRequiredApiToken(page, {
    credentials: ACTION_CREDS,
    label: 'action_lifecycle',
    outputPath: ACTION_TOKEN_FILE,
  })

  await browser.close()
  console.log('[globalSetup] Done | token file:', TOKEN_FILE)
}

