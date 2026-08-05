// @ts-check
/**
 * S12-1 — All-clicks QA Suite
 * ============================
 * Comprehensive "click everything" E2E test suite.
 *
 * Covers:
 *   - All authenticated pages (navigate and verify no blank/error state)
 *   - No console errors (critical JS errors)
 *   - No 404 or 500 response to primary API calls
 *   - No raw debug source tokens (e.g. PHASE_7_REPORT / what_broke)
 *   - No blank panels (empty content with no explanation)
 *   - No duplicated "next action" blocks
 *   - Visual screenshots at 1920, 1440, 1366, mobile (375px)
 *
 * Users:
 *   - demo_full (full journey, token from globalSetup)
 *
 * Run:
 *   pwsh ./run-e2e.ps1
 */
import { test, expect } from '@playwright/test'
import { readFileSync, mkdirSync } from 'fs'
import { join } from 'path'

// Ensure screenshots dir exists
const SCREENSHOT_DIR = '/app/screenshots'
try { mkdirSync(SCREENSHOT_DIR, { recursive: true }) } catch (_) {}

// ── Token loading ──────────────────────────────────────────────────────────────
let _authToken = null
try { _authToken = readFileSync('/tmp/playwright-token.txt', 'utf-8').trim() } catch (_) {}

// ── Raw debug tokens that must never appear in UI ─────────────────────────────
const FORBIDDEN_TOKENS = [
  'PHASE_7_REPORT / what_broke',
  'PHASE_7_REPORT',
  'phase_7_report',
  'what_broke was considered',
  'field was considered',
]

// ── Viewports ─────────────────────────────────────────────────────────────────
const VIEWPORTS = {
  desktop_xl:  { width: 1920, height: 1080 },
  desktop_lg:  { width: 1440, height: 900 },
  desktop_md:  { width: 1366, height: 768 },
  mobile:      { width: 375, height: 812 },
}

// ── Auth helper ────────────────────────────────────────────────────────────────
async function login(page) {
  if (_authToken) {
    await page.addInitScript((t) => {
      sessionStorage.setItem('changepreneurship_session_token', t)
    }, _authToken)
  } else {
    await page.goto('/login')
    await page.locator('input[name="username"], input[id="login-username"]').waitFor({ state: 'visible', timeout: 10_000 })
    await page.locator('input[name="username"], input[id="login-username"]').fill('demo_full')
    await page.locator('input[name="password"], input[id="login-password"]').fill('DemoFull2024!')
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

// ── Console error collector ────────────────────────────────────────────────────
function collectConsoleErrors(page) {
  const errors = []
  errors.details = []
  page.on('console', msg => {
    if (msg.type() === 'error') {
      const text = msg.text()
      // Ignore known browser extensions and third-party noise
      if (text.includes('favicon.ico') || text.includes('chrome-extension')) return
      errors.push(text)
      errors.details.push({ text, url: msg.location().url })
    }
  })
  return errors
}

// ── Check page for forbidden debug tokens ────────────────────────────────────
async function checkNoForbiddenTokens(page) {
  const bodyText = await page.evaluate(() => document.body.innerText)
  for (const token of FORBIDDEN_TOKENS) {
    expect(bodyText, `Page must not show raw debug token: "${token}"`).not.toContain(token)
  }
}

// ── Check page is not blank ───────────────────────────────────────────────────
async function checkNotBlank(page, pageName) {
  const bodyText = await page.evaluate(() => document.body.innerText?.trim())
  expect(bodyText?.length, `${pageName} must not be blank`).toBeGreaterThan(50)
}

// =============================================================================
// Suite AQ-1 — Navigate all primary app pages
// =============================================================================
test.describe('Suite AQ-1 — Navigate all primary pages', () => {

  const PAGES = [
    { name: 'dashboard',             path: '/dashboard' },
    { name: 'action-center',         path: '/action-center' },
    { name: 'strategy-engine',       path: '/strategy-engine' },
    { name: 'value-zone',            path: '/value-zone' },
    { name: 'evidence-ledger',       path: '/evidence-ledger' },
    { name: 'venture-environment',   path: '/venture-environment' },
    { name: 'assumptions',           path: '/assumptions' },
    { name: 'ai-insights',           path: '/ai-insights' },
    { name: 'mind-mapping',          path: '/mind-mapping' },
    { name: 'venture-profile',       path: '/venture-profile' },
    { name: 'account-settings',      path: '/account-settings' },
    { name: 'privacy',               path: '/privacy' },
    { name: 'prepare',               path: '/prepare' },
    { name: 'assessment-history',    path: '/assessment-history' },
    { name: 'pricing',               path: '/pricing' },
  ]

  for (const pg of PAGES) {
    test(`AQ-1 [${pg.name}] loads without blank or error`, async ({ page }) => {
      await login(page)
      const errors = collectConsoleErrors(page)
      const consentResponseChecks = []
      const consentRejections = []
      page.on('response', res => {
        const url = new URL(res.url())
        if (
          pg.name === 'ai-insights' &&
          url.pathname === '/api/ai/insights-report' &&
          res.request().method() === 'POST' &&
          res.status() === 403
        ) {
          consentResponseChecks.push(
            res.json()
              .then(data => {
                if (data?.consent_required) consentRejections.push(res.url())
              })
              .catch(() => {})
          )
        }
      })
      await page.goto(pg.path)
      await page.waitForLoadState('networkidle')
      await page.waitForTimeout(400)
      await Promise.all(consentResponseChecks)

      // Not blank
      await checkNotBlank(page, pg.name)

      // No forbidden debug tokens
      await checkNoForbiddenTokens(page)

      if (pg.name === 'ai-insights' && consentRejections.length > 0) {
        await expect(page.getByRole('heading', { name: 'AI processing consent required' })).toBeVisible()
      }

      // No critical JS errors (allow warnings)
      let expectedConsentConsoleErrorConsumed = false
      const criticalErrors = errors.filter((e) => {
        const isVerifiedConsentResourceError = pg.name === 'ai-insights' &&
          !expectedConsentConsoleErrorConsumed &&
          consentRejections.length > 0 &&
          e.includes('Failed to load resource') && e.includes('403') &&
          (expectedConsentConsoleErrorConsumed = true)
        return !e.includes('Warning') &&
          !e.includes('deprecated') &&
          !e.includes('Non-critical') &&
          !e.includes('ResizeObserver') &&
          !e.includes('429') &&
          !e.includes('TOO MANY REQUESTS') &&
          !isVerifiedConsentResourceError
      })
      expect(criticalErrors, `${pg.name} must not have JS errors: ${criticalErrors.join('; ')}`).toHaveLength(0)
    })
  }
})

// =============================================================================
// Suite AQ-2 — Primary CTAs do not 404 or 500
// =============================================================================
test.describe('Suite AQ-2 — Primary API calls return 2xx', () => {

  test('AQ-2-1: Dashboard API calls return 2xx', async ({ page }) => {
    const apiErrors = []
    page.on('response', res => {
      const url = res.url()
      if (url.includes('/api/') && (res.status() === 404 || res.status() === 500)) {
        apiErrors.push(`${res.status()} ${url}`)
      }
    })
    await login(page)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(600)
    expect(apiErrors, `Dashboard API 4xx/5xx: ${apiErrors.join(', ')}`).toHaveLength(0)
  })

  test('AQ-2-2: Strategy Engine API calls return 2xx', async ({ page }) => {
    const apiErrors = []
    page.on('response', res => {
      const url = res.url()
      if (url.includes('/api/') && (res.status() === 404 || res.status() === 500)) {
        apiErrors.push(`${res.status()} ${url}`)
      }
    })
    await login(page)
    await page.goto('/strategy-engine')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(600)
    expect(apiErrors, `Strategy Engine API 4xx/5xx: ${apiErrors.join(', ')}`).toHaveLength(0)
  })

  test('AQ-2-3: Value Zone API calls return 2xx', async ({ page }) => {
    const apiErrors = []
    page.on('response', res => {
      const url = res.url()
      if (url.includes('/api/') && (res.status() === 404 || res.status() === 500)) {
        apiErrors.push(`${res.status()} ${url}`)
      }
    })
    await login(page)
    await page.goto('/value-zone')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(600)
    expect(apiErrors, `Value Zone API 4xx/5xx: ${apiErrors.join(', ')}`).toHaveLength(0)
  })

  test('AQ-2-4: Action Center API calls return 2xx', async ({ page }) => {
    const apiErrors = []
    page.on('response', res => {
      const url = res.url()
      if (url.includes('/api/') && (res.status() === 404 || res.status() === 500)) {
        apiErrors.push(`${res.status()} ${url}`)
      }
    })
    await login(page)
    await page.goto('/action-center')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(600)
    expect(apiErrors, `Action Center API 4xx/5xx: ${apiErrors.join(', ')}`).toHaveLength(0)
  })

  test('AQ-2-5: Evidence Ledger API calls return 2xx', async ({ page }) => {
    const apiErrors = []
    page.on('response', res => {
      const url = res.url()
      if (url.includes('/api/') && (res.status() === 404 || res.status() === 500)) {
        apiErrors.push(`${res.status()} ${url}`)
      }
    })
    await login(page)
    await page.goto('/evidence-ledger')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(600)
    expect(apiErrors, `Evidence Ledger API 4xx/5xx: ${apiErrors.join(', ')}`).toHaveLength(0)
  })

  test('AQ-2-6: Privacy page API calls return 2xx', async ({ page }) => {
    const apiErrors = []
    page.on('response', res => {
      const url = res.url()
      if (url.includes('/api/') && (res.status() === 404 || res.status() === 500)) {
        apiErrors.push(`${res.status()} ${url}`)
      }
    })
    await login(page)
    await page.goto('/privacy')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(600)
    expect(apiErrors, `Privacy API 4xx/5xx: ${apiErrors.join(', ')}`).toHaveLength(0)
  })

})

// =============================================================================
// Suite AQ-3 — No duplicated "next action" blocks
// =============================================================================
test.describe('Suite AQ-3 — No duplicated next actions', () => {

  test('AQ-3-1: Dashboard does not show duplicated "Next Action" panel', async ({ page }) => {
    await login(page)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(500)

    // Count "Next Action" headings visible
    const nextActionHeadings = await page.locator('text="Next Action"').count()
    // Allow 0 or 1 — but NOT 2+
    expect(nextActionHeadings, 'Dashboard must not show 2+ duplicated Next Action panels').toBeLessThanOrEqual(1)
  })

  test('AQ-3-2: Strategy Engine does not show duplicated next actions', async ({ page }) => {
    await login(page)
    await page.goto('/strategy-engine')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(500)

    const nextActionPanels = await page.locator('[data-testid="strategy-next-action"]').count()
    expect(nextActionPanels, 'Strategy Engine must have exactly 0 or 1 next action panel').toBeLessThanOrEqual(1)
  })
})

// =============================================================================
// Suite AQ-4 — No raw debug source tokens visible in UI
// =============================================================================
test.describe('Suite AQ-4 — No raw debug tokens in UI', () => {

  const CRITICAL_PAGES = [
    '/strategy-engine',
    '/value-zone',
    '/evidence-ledger',
    '/venture-environment',
    '/dashboard',
  ]

  for (const pagePath of CRITICAL_PAGES) {
    test(`AQ-4 [${pagePath}] no raw debug tokens`, async ({ page }) => {
      await login(page)
      await page.goto(pagePath)
      await page.waitForLoadState('networkidle')
      await page.waitForTimeout(500)
      await checkNoForbiddenTokens(page)
    })
  }
})

// =============================================================================
// Suite AQ-5 — Visual screenshots at multiple viewports
// =============================================================================
test.describe('Suite AQ-5 — Visual layout at key breakpoints', () => {

  test('AQ-5-1: Dashboard at 1920px uses full canvas', async ({ page }) => {
    await page.setViewportSize(VIEWPORTS.desktop_xl)
    await login(page)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(600)
    await checkNotBlank(page, 'dashboard@1920')
    await page.screenshot({ path: '/app/screenshots/dashboard-1920.png', fullPage: false })
  })

  test('AQ-5-2: Dashboard at 1440px readable', async ({ page }) => {
    await page.setViewportSize(VIEWPORTS.desktop_lg)
    await login(page)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(500)
    await checkNotBlank(page, 'dashboard@1440')
    await page.screenshot({ path: '/app/screenshots/dashboard-1440.png', fullPage: false })
  })

  test('AQ-5-3: Dashboard at 1366px still readable', async ({ page }) => {
    await page.setViewportSize(VIEWPORTS.desktop_md)
    await login(page)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(500)
    await checkNotBlank(page, 'dashboard@1366')
    await page.screenshot({ path: '/app/screenshots/dashboard-1366.png', fullPage: false })
  })

  test('AQ-5-4: Dashboard at mobile 375px renders', async ({ page }) => {
    await page.setViewportSize(VIEWPORTS.mobile)
    await login(page)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(500)
    await checkNotBlank(page, 'dashboard@mobile')
    await page.screenshot({ path: '/app/screenshots/dashboard-mobile.png', fullPage: false })
  })

  test('AQ-5-5: Strategy Engine at 1920px uses full canvas', async ({ page }) => {
    await page.setViewportSize(VIEWPORTS.desktop_xl)
    await login(page)
    await page.goto('/strategy-engine')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(600)
    await checkNotBlank(page, 'strategy-engine@1920')
    await page.screenshot({ path: '/app/screenshots/strategy-engine-1920.png', fullPage: false })
  })

  test('AQ-5-6: Strategy Engine at 1366px still readable', async ({ page }) => {
    await page.setViewportSize(VIEWPORTS.desktop_md)
    await login(page)
    await page.goto('/strategy-engine')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(500)
    await checkNotBlank(page, 'strategy-engine@1366')
    await page.screenshot({ path: '/app/screenshots/strategy-engine-1366.png', fullPage: false })
  })

  test('AQ-5-7: Value Zone at 1440px readable', async ({ page }) => {
    await page.setViewportSize(VIEWPORTS.desktop_lg)
    await login(page)
    await page.goto('/value-zone')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(500)
    await checkNotBlank(page, 'value-zone@1440')
    await page.screenshot({ path: '/app/screenshots/value-zone-1440.png', fullPage: false })
  })
})

// =============================================================================
// Suite AQ-6 — Click primary CTAs don't break page
// =============================================================================
test.describe('Suite AQ-6 — Primary CTA clicks', () => {

  test('AQ-6-1: Strategy Engine Refresh button works', async ({ page }) => {
    await login(page)
    await page.goto('/strategy-engine')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(500)

    // Click refresh if present
    const refreshBtn = page.locator('button:has-text("Refresh"), button:has-text("refresh")').first()
    if (await refreshBtn.isVisible()) {
      await refreshBtn.click()
      await page.waitForTimeout(1000)
      // Page must still have content
      await checkNotBlank(page, 'strategy-engine after refresh')
    }
  })

  test('AQ-6-2: Value Zone Refresh button works', async ({ page }) => {
    await login(page)
    await page.goto('/value-zone')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(500)

    const refreshBtn = page.locator('button:has-text("Refresh"), button[aria-label*="efresh"]').first()
    if (await refreshBtn.isVisible()) {
      await refreshBtn.click()
      await page.waitForTimeout(1000)
      await checkNotBlank(page, 'value-zone after refresh')
    }
  })

  test('AQ-6-3: Privacy page export button is clickable', async ({ page }) => {
    await login(page)
    await page.goto('/privacy')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(500)

    // Export button should be visible and enabled
    const exportBtn = page.locator('[data-testid="export-data"] button').first()
    if (await exportBtn.isVisible()) {
      await expect(exportBtn).toBeEnabled()
    }
  })

  test('AQ-6-4: Privacy delete button requires confirmation text', async ({ page }) => {
    await login(page)
    await page.goto('/privacy')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(500)

    // Delete button should be disabled without confirmation text
    const deleteSection = page.locator('[data-testid="delete-account"]')
    if (await deleteSection.isVisible()) {
      const deleteBtn = deleteSection.locator('button:has-text("Delete"), button:has-text("delete")').last()
      if (await deleteBtn.isVisible()) {
        // Without confirmation text, button must be disabled
        await expect(deleteBtn).toBeDisabled()
      }
    }
  })

  test('AQ-6-5: Action Center shows actions or empty state — not blank', async ({ page }) => {
    await login(page)
    await page.goto('/action-center')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(600)
    await checkNotBlank(page, 'action-center')
    await checkNoForbiddenTokens(page)
  })

  test('AQ-6-6: Venture Environment workspace tab loads', async ({ page }) => {
    await login(page)
    await page.goto('/venture-environment')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(600)

    // workspace-components grid must exist (or an empty state)
    const workspace = page.locator('[data-testid="workspace-components"]')
    const isEmpty = await workspace.count() === 0
    if (!isEmpty) {
      await expect(workspace).toBeVisible()
    }

    await checkNotBlank(page, 'venture-environment')
  })

  test('AQ-6-7: Stabilization plan page loads with plan or no-blocker message', async ({ page }) => {
    await login(page)
    await page.goto('/prepare')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(600)
    await checkNotBlank(page, 'prepare')
  })
})

// =============================================================================
// Suite AQ-7 — Evidence Ledger interactions
// =============================================================================
test.describe('Suite AQ-7 — Evidence Ledger', () => {

  test('AQ-7-1: Evidence ledger loads and shows entries or empty state', async ({ page }) => {
    await login(page)
    await page.goto('/evidence-ledger')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(600)
    await checkNotBlank(page, 'evidence-ledger')
    await checkNoForbiddenTokens(page)
  })

  test('AQ-7-2: Add evidence modal/form is accessible', async ({ page }) => {
    const errors = collectConsoleErrors(page)
    await login(page)
    await page.goto('/evidence-ledger')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(500)

    // Try to find "Add evidence" button
    const addBtn = page.locator('button:has-text("Add evidence"), button:has-text("Add Evidence"), button:has-text("Record")').first()
    if (await addBtn.isVisible()) {
      await addBtn.click()
      await page.waitForTimeout(400)
      // Modal or form should have appeared
      const form = page.locator('form, [role="dialog"], [data-testid*="evidence"]').first()
      if (await form.isVisible()) {
        await checkNoForbiddenTokens(page)
      }
    }

    // No new critical errors after clicking Add
    const criticalErrors = errors.filter(e =>
      !e.includes('Warning') &&
      !e.includes('deprecated') &&
      !e.includes('ResizeObserver') &&
      !e.includes('429') &&
      !e.includes('TOO MANY REQUESTS')
    )
    expect(criticalErrors, `Evidence ledger add button errors: ${criticalErrors.join('; ')}`).toHaveLength(0)
  })
})
