// @ts-check
/**
 * Global setup: authenticate once as demo_full and save session state.
 * Also fetches a token for draft_phase3 test user (Phase 3 form 100%, 0 evidence → DRAFT_COMPLETE).
 * Saves the raw session token to /tmp/playwright-token.txt so tests
 * can inject it via page.addInitScript() BEFORE the React app initializes.
 * This avoids repeated logins that trigger the backend rate limit.
 */
import { chromium } from '@playwright/test'
import { writeFileSync } from 'fs'

const CREDS            = { username: 'demo_full', password: 'DemoFull2024!' }
const DRAFT_CREDS      = { username: 'draft_phase3', password: 'DraftPhase32024!' }
const BASE             = process.env.BASE_URL || 'http://127.0.0.1:3000'
const STATE            = '/tmp/playwright-auth.json'
const TOKEN_FILE       = '/tmp/playwright-token.txt'
const DRAFT_TOKEN_FILE = '/tmp/playwright-draft-token.txt'

export default async function globalSetup() {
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

  // ── Seed draft_phase3 user (deterministic action-lifecycle fixture) ──────
  try {
    const { execSync } = await import('child_process')
    execSync('docker exec changepreneurship-backend python /app/seed_draft_phase3.py', { stdio: 'inherit' })
    console.log('[globalSetup] draft_phase3 seed complete')
  } catch (err) {
    console.warn('[globalSetup] draft_phase3 seed failed (non-fatal):', err.message)
  }

  // ── Fetch draft_phase3 token via API ──────────────────────────────────────
  try {
    const apiResp = await page.request.post(`${BASE}/api/auth/login`, {
      data: { email: DRAFT_CREDS.username + '@changepreneurship.test', password: DRAFT_CREDS.password },
    })
    if (apiResp.ok()) {
      const body = await apiResp.json()
      const draftToken = body.session_token
      if (draftToken) {
        writeFileSync(DRAFT_TOKEN_FILE, draftToken)
        console.log('[globalSetup] draft_phase3 token saved:', DRAFT_TOKEN_FILE)
      } else {
        console.warn('[globalSetup] draft_phase3 login returned no session_token')
      }
    } else {
      console.warn('[globalSetup] draft_phase3 login failed:', apiResp.status())
    }
  } catch (err) {
    console.warn('[globalSetup] draft_phase3 login error:', err.message)
  }

  await browser.close()
  console.log('[globalSetup] Done | token file:', TOKEN_FILE)
}

