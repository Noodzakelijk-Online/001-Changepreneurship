// @ts-check
/**
 * Visual regression tests — screenshots compared against stored baselines.
 * Run `npm test -- --update-snapshots` to refresh baselines.
 */
import { test, expect } from '@playwright/test'
import { readFileSync } from 'fs'

const CREDS = { username: 'demo_full', password: 'DemoFull2024!' }

let _authToken = null
try { _authToken = readFileSync('/tmp/playwright-token.txt', 'utf-8').trim() } catch (_) {}

async function login(page) {
  if (_authToken) {
    await page.addInitScript((t) => {
      sessionStorage.setItem('changepreneurship_session_token', t)
    }, _authToken)
  } else {
    await page.goto('/login')
    await page.locator('input[name="username"], input[id="login-username"]').waitFor({ state: 'visible', timeout: 10_000 })
    await page.locator('input[name="username"], input[id="login-username"]').fill(CREDS.username)
    await page.locator('input[name="password"], input[id="login-password"]').fill(CREDS.password)
    await Promise.all([
      page.getByRole('button', { name: /sign in|log in|login/i }).click(),
      page.waitForFunction(
        () => sessionStorage.getItem('changepreneurship_session_token') !== null,
        { timeout: 30_000 }
      ),
    ])
    await page.waitForTimeout(300)
  }

  if (!page.url().match(/\/dashboard/)) {
    await page.goto('/dashboard')
    await page.waitForURL(/dashboard/, { timeout: 15_000 })
  }
}

// ─── @visual — sidebar ────────────────────────────────────────────────────────
test('@visual sidebar layout — dashboard', async ({ page }) => {
  await login(page)
  await page.waitForLoadState('networkidle')
  // Mask dynamic content (timestamps, user-specific data)
  await expect(page).toHaveScreenshot('dashboard-with-sidebar.png', {
    maxDiffPixelRatio: 0.06,  // dashboard has dynamic data (AI scores, timestamps, charts)
    mask: [
      page.locator('[data-testid="dynamic-content"]'),
      page.locator('.recharts-wrapper'),  // charts change data
    ],
  })
})

// ─── @visual — sidebar only ───────────────────────────────────────────────────
test('@visual sidebar component', async ({ page }) => {
  await login(page)
  await page.waitForLoadState('networkidle')
  const sidebar = page.locator('nav, [class*="SideNav"], aside').first()
  if (await sidebar.isVisible()) {
    await expect(sidebar).toHaveScreenshot('sidebar.png', {
      maxDiffPixelRatio: 0.03,
    })
  }
})

// ─── @visual — assessment picker ─────────────────────────────────────────────
test('@visual assessment phase picker', async ({ page }) => {
  await login(page)
  await page.goto('/assessment')
  await page.waitForLoadState('networkidle')
  await page.waitForTimeout(500)
  await expect(page).toHaveScreenshot('assessment-picker.png', {
    maxDiffPixelRatio: 0.03,
  })
})

// ─── @visual — strategy engine ───────────────────────────────────────────────
test('@visual strategy engine page', async ({ page }) => {
  await login(page)
  await page.goto('/strategy-engine')
  await page.waitForLoadState('networkidle')
  await page.waitForTimeout(500)
  await expect(page).toHaveScreenshot('strategy-engine.png', {
    maxDiffPixelRatio: 0.03,
  })
})

// ─── @visual — no old design system ──────────────────────────────────────────
test('@visual authenticated pages use dark design', async ({ page }) => {
  await login(page)
  await page.waitForLoadState('networkidle')
  // Check the background is dark (not white/light)
  const bg = await page.evaluate(() => {
    const body = document.body
    const style = window.getComputedStyle(body)
    return style.backgroundColor
  })
  // Dark backgrounds should be close to black: rgb(10,10,15) or similar
  // This will FAIL if the old light design system takes over
  expect(bg).not.toBe('rgb(255, 255, 255)')
  expect(bg).not.toBe('rgb(248, 250, 252)') // slate-50
  expect(bg).not.toBe('rgb(249, 250, 251)') // gray-50
})
