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

async function dismissDynamicPlatformAlert(page) {
  const dismiss = page.getByRole('button', { name: 'Dismiss', exact: true })
  if (await dismiss.isVisible().catch(() => false)) {
    await dismiss.click()
    await expect(dismiss).toBeHidden()
  }
}

// ─── @visual — sidebar ────────────────────────────────────────────────────────
test('@visual sidebar layout — dashboard', async ({ page }) => {
  await login(page)
  await page.waitForLoadState('networkidle')
  await dismissDynamicPlatformAlert(page)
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
  await dismissDynamicPlatformAlert(page)
  const sidebar = page.getByRole('navigation', { name: 'Navigation', exact: true })
  await expect(sidebar).toBeVisible()
  await expect(sidebar).toHaveScreenshot('sidebar.png', {
    maxDiffPixelRatio: 0.03,
  })
})

// ─── @visual — assessment picker ─────────────────────────────────────────────
test('@visual assessment phase picker', async ({ page }) => {
  await login(page)
  await page.goto('/assessment')
  await page.waitForLoadState('networkidle')
  await dismissDynamicPlatformAlert(page)
  await expect(page).toHaveScreenshot('assessment-picker.png', {
    maxDiffPixelRatio: 0.03,
  })
})

// ─── @visual — strategy engine ───────────────────────────────────────────────
test('@visual strategy engine page', async ({ page }) => {
  await login(page)
  await page.goto('/strategy-engine')
  await page.waitForLoadState('networkidle')
  await dismissDynamicPlatformAlert(page)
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

// ─── @visual — post-journey pages (P11) ──────────────────────────────────────
test('@visual post-journey cockpit renders for graduated user', async ({ page }) => {
  await login(page)
  await page.goto('/post-journey')
  // Wait for main content to load (decision card or loading state resolves)
  await page.waitForLoadState('networkidle')
  // Page must not be blank or a redirect to /login
  const url = page.url()
  expect(url, 'must stay on post-journey, not redirect to login').not.toContain('/login')
  // Should contain the cockpit heading or a key landmark
  const body = await page.locator('body').innerHTML()
  expect(body, 'page must render post-journey cockpit content').toMatch(
    /Post.?Journey|Graduated|Operating Mode|Cockpit/i
  )
  // Background must still be dark
  const bg = await page.evaluate(() => window.getComputedStyle(document.body).backgroundColor)
  expect(bg).not.toBe('rgb(255, 255, 255)')
})

test('@visual graduation page shows canonical decision for graduated user', async ({ page }) => {
  await login(page)
  await page.goto('/graduation')
  await page.waitForLoadState('networkidle')
  const url = page.url()
  expect(url, 'must stay on graduation page').not.toContain('/login')
  const body = await page.locator('body').innerHTML()
  // Must show the post-journey decision (not raw old criteria as primary verdict)
  expect(body, 'page must show graduation or post-journey decision content').toMatch(
    /Graduated|Post.?Journey|Operating Mode|Graduation/i
  )
  // Old mode/continue and mode/pivot URLs must not be present as primary CTAs
  expect(body, 'must not have old mode/continue CTA').not.toContain('/mode/continue')
  expect(body, 'must not have old mode/pivot CTA').not.toContain('/mode/pivot')
})

test('@visual dashboard hero is post-journey-aware for graduated user', async ({ page }) => {
  await login(page)
  await page.goto('/dashboard')
  await page.waitForLoadState('networkidle')
  await page.waitForTimeout(1000)
  const bodyText = await page.locator('body').innerText()
  // The hero section must reference the cockpit for graduated users
  expect(bodyText, 'dashboard must link to post-journey cockpit for graduated user').toMatch(
    /[Pp]ost.?[Jj]ourney|Graduated|Operating Mode/i
  )
  // Readiness flags must be visible on the dashboard for graduated users
  expect(bodyText, 'dashboard must show readiness flags for graduated user').toMatch(
    /Ops:|Growth:|Funding:|Export:/i
  )
})

test('@visual venture profile explains founder matrix', async ({ page }) => {
  await login(page)
  await page.goto('/venture-profile')
  await page.waitForLoadState('networkidle')
  await page.waitForTimeout(750)

  const bodyText = await page.locator('body').innerText()
  expect(bodyText, 'must show founder matrix').toMatch(/Founder Operating Matrix/i)
  expect(bodyText, 'must show matrix legend').toMatch(/1\s*=\s*Strong/i)
  expect(bodyText, 'must show route impact explanations').toMatch(/Route impact:/i)
  expect(bodyText, 'must show next action explanations').toMatch(/Next action:/i)
})
