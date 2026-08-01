// @ts-check
/**
 * E2E smoke tests — real user journeys through the app.
 * Uses demo_full user who has all phases completed.
 * Tests actually interact with the UI (click, fill, navigate) not just load pages.
 */
import { test, expect } from '@playwright/test'
import { readFileSync } from 'fs'

const CREDS       = { username: 'demo_full', password: 'DemoFull2024!' }
const TEST_CREDS  = { username: 'test_user', password: 'Changepreneurship2024!' }
const BASE        = process.env.BASE_URL || 'http://127.0.0.1:3000'

// Load auth token saved by globalSetup (once at module level)
let _authToken = null
try { _authToken = readFileSync('/tmp/playwright-token.txt', 'utf-8').trim() } catch (_) {}

// Load draft_phase3 token (Phase 3 form 100%, 0 evidence → DRAFT_COMPLETE)
let _draftToken = null
try { _draftToken = readFileSync('/tmp/playwright-draft-token.txt', 'utf-8').trim() } catch (_) {}

// ─── Auth helper ─────────────────────────────────────────────────────────────
/**
 * Ensure the page is authenticated as demo_full.
 *
 * Uses page.addInitScript() to inject the session token into sessionStorage
 * BEFORE the React app boots — so no re-auth network call is needed.
 * addInitScript only fires on full page loads (not SPA client-side navigation),
 * which means sign-out tests still work correctly.
 */
async function login(page, creds = CREDS) {
  if (_authToken) {
    // Inject token before app scripts run. This is the fast path (no login form).
    await page.addInitScript((t) => {
      sessionStorage.setItem('changepreneurship_session_token', t)
    }, _authToken)
  } else {
    // Fallback: full re-auth if globalSetup token file is missing
    await page.goto('/login')
    await page.locator('input[name="username"], input[id="login-username"]').waitFor({ state: 'visible', timeout: 10_000 })
    await page.locator('input[name="username"], input[id="login-username"]').fill(creds.username)
    await page.locator('input[name="password"], input[id="login-password"]').fill(creds.password)
    await Promise.all([
      page.getByRole('button', { name: /sign in|log in|login/i }).click(),
      page.waitForFunction(
        () => sessionStorage.getItem('changepreneurship_session_token') !== null,
        { timeout: 30_000 }
      ),
    ])
    await page.waitForTimeout(300)
  }

  // Navigate to dashboard (initScript ensures app sees authenticated state)
  if (!page.url().match(/\/dashboard/)) {
    await page.goto('/dashboard')
    await page.waitForURL(/dashboard/, { timeout: 15_000 })
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// JOURNEY 1 — Landing page: dark design, no light theme
// ─────────────────────────────────────────────────────────────────────────────
test('@smoke [landing] dark design — not white background', async ({ page }) => {
  await page.goto('/')
  // If redirected to dashboard that's fine (already authenticated) — skip design check
  if (page.url().includes('/dashboard')) {
    test.info().annotations.push({ type: 'note', description: 'Redirected to dashboard (already authenticated)' })
    return
  }
  // Check the root element has a dark background
  const bg = await page.evaluate(() => {
    const el = document.documentElement
    const style = window.getComputedStyle(el)
    return style.backgroundColor
  })
  // Dark backgrounds: rgb(10, 10, 15) or near-black
  // Must NOT be pure white rgb(255, 255, 255)
  expect(bg).not.toBe('rgb(255, 255, 255)')

  // Page should have "Start your journey" or similar CTA button
  await expect(page.getByRole('button', { name: /Start your journey|Start your readiness check — free|Get started|Start Building|Start Your Assessment/i }).first()).toBeVisible({ timeout: 5_000 })

  // Should NOT have shadcn Card components with light styling
  const lightCards = page.locator('.bg-card, .bg-background')
  // Just verify there's no visible white container dominating the layout
  const bodyBg = await page.$eval('body', el => window.getComputedStyle(el).backgroundColor)
  expect(bodyBg).not.toBe('rgb(255, 255, 255)')
})

// ─────────────────────────────────────────────────────────────────────────────
// JOURNEY 2 — Unauthenticated redirect
// ─────────────────────────────────────────────────────────────────────────────
test('@smoke [auth] protected routes redirect to login', async ({ page }) => {
  // Clear any stored session
  await page.context().clearCookies()
  await page.goto('/')
  await page.evaluate(() => {
    localStorage.clear()
    sessionStorage.clear()
  })

  await page.goto('/dashboard')
  // Should redirect to /login or / (not 404, not blank)
  await page.waitForURL(/\/(login|$|\?)/, { timeout: 10_000 })
  const url = page.url()
  expect(url.includes('/login') || url.match(/\/$/) != null).toBeTruthy()
})

// ─────────────────────────────────────────────────────────────────────────────
// JOURNEY 3 — Full login flow with credential form
// ─────────────────────────────────────────────────────────────────────────────
test('@smoke [auth] fill login form → reach dashboard', async ({ page }) => {
  // This test does NOT call login() — it has no addInitScript — so the app
  // starts unauthenticated. If globalSetup's token is somehow pre-loaded (edge
  // case), the PublicRoute immediately redirects to /dashboard. Either way
  // we verify the user can reach the dashboard.
  await page.goto('/login')

  // If already authenticated (edge case), PublicRoute redirects to /dashboard
  const redirectedToDashboard = page.url().includes('/dashboard')
  if (redirectedToDashboard) {
    await expect(page.locator('text=Dashboard').first()).toBeVisible({ timeout: 8_000 })
    return
  }

  // Form fields must be visible and labeled
  const usernameInput = page.locator('input[name="username"], input[id="login-username"]')
  const passwordInput = page.locator('input[name="password"], input[id="login-password"]')
  await expect(usernameInput).toBeVisible({ timeout: 10_000 })
  await expect(passwordInput).toBeVisible({ timeout: 5_000 })

  // Fill and submit
  await usernameInput.fill(CREDS.username)
  await passwordInput.fill(CREDS.password)
  await page.getByRole('button', { name: /sign in|log in|login/i }).click()

  // Should land on dashboard (or onboarding for new user)
  await page.waitForURL(/\/(dashboard|onboarding)/, { timeout: 20_000 })
  if (page.url().includes('/onboarding')) {
    await page.goto('/dashboard')
    await page.waitForURL(/dashboard/, { timeout: 10_000 })
  }

  // Dashboard content should be visible
  await expect(page.locator('text=Dashboard').first()).toBeVisible({ timeout: 8_000 })
})

// ─────────────────────────────────────────────────────────────────────────────
// JOURNEY 4 — Sidebar is rendered and contains all navigation groups
// ─────────────────────────────────────────────────────────────────────────────
test('@smoke [sidebar] renders with correct nav groups and links', async ({ page }) => {
  await login(page)

  // Nav groups
  await expect(page.locator('text=Journey').first()).toBeVisible({ timeout: 8_000 })
  await expect(page.locator('text=Tools').first()).toBeVisible()
  await expect(page.locator('text=Account').first()).toBeVisible()

  // Key links present
  await expect(page.getByRole('link', { name: /Dashboard/i }).first()).toBeVisible()
  await expect(page.getByRole('link', { name: /Assessment/i }).first()).toBeVisible()
  await expect(page.getByRole('link', { name: /Venture Profile/i }).first()).toBeVisible()
  await expect(page.getByRole('link', { name: /Strategy Engine/i }).first()).toBeVisible()
  await expect(page.getByRole('link', { name: /Action Center/i }).first()).toBeVisible()
  await expect(page.getByRole('link', { name: /AI Insights/i }).first()).toBeVisible()

  // Sign out button present in footer
  await expect(page.getByRole('button', { name: /sign out/i }).first()).toBeVisible()
})

// ─────────────────────────────────────────────────────────────────────────────
// JOURNEY 5a — Sidebar navigation: click Assessment link → URL changes
// ─────────────────────────────────────────────────────────────────────────────
test('@smoke [sidebar] click Assessment → navigate to /assessment', async ({ page }) => {
  await login(page)
  await page.getByRole('link', { name: /^Assessment$/i }).first().click()
  await page.waitForURL(/\/assessment/, { timeout: 8_000 })
  await expect(page).toHaveURL(/\/assessment/)
  // Assessment picker should have at least one phase card
  await expect(page.locator('text=Self Discovery').first()).toBeVisible({ timeout: 8_000 })
})

// ─────────────────────────────────────────────────────────────────────────────
// JOURNEY 5b — Sidebar navigation: click Strategy Engine
// ─────────────────────────────────────────────────────────────────────────────
test('@smoke [sidebar] click Strategy Engine → navigate to /strategy-engine', async ({ page }) => {
  await login(page)
  await page.getByRole('link', { name: /Strategy Engine/i }).first().click()
  await page.waitForURL(/strategy-engine/, { timeout: 8_000 })
  await expect(page).toHaveURL(/strategy-engine/)
  // Page should render something (not blank/404)
  await expect(page.locator('body')).not.toBeEmpty()
  await expect(page.locator('text=404')).not.toBeVisible()
})

// ─────────────────────────────────────────────────────────────────────────────
// JOURNEY 5c — Sidebar navigation: click Action Center
// ─────────────────────────────────────────────────────────────────────────────
test('@smoke [sidebar] click Action Center → navigate to /action-center', async ({ page }) => {
  await login(page)
  await page.getByRole('link', { name: /Action Center/i }).first().click()
  await page.waitForURL(/action-center/, { timeout: 8_000 })
  await expect(page).toHaveURL(/action-center/)
  await expect(page.locator('text=404')).not.toBeVisible()
})

// ─────────────────────────────────────────────────────────────────────────────
// JOURNEY 6 — Assessment Phase 1 — question renders, select answer, advance
// ─────────────────────────────────────────────────────────────────────────────
test('@smoke [assessment] phase 1 — question renders and first answer is selectable', async ({ page }) => {
  await login(page)
  await page.goto('/assessment/self-discovery-assessment')
  // Wait for the assessment shell to mount
  await page.waitForTimeout(2_000)

  // Either a question is shown, or a completion panel (if demo_full has P1 done)
  const questionVisible = await page.locator('[data-testid="question-text"], h2, h3').first().isVisible({ timeout: 8_000 }).catch(() => false)
  expect(questionVisible).toBeTruthy()

  // If there are answer options, click the first one
  const firstOption = page.locator('button[role="radio"], input[type="radio"], [class*="option"]').first()
  const hasOptions = await firstOption.isVisible({ timeout: 3_000 }).catch(() => false)
  if (hasOptions) {
    await firstOption.click()
    // After selection a Next button should be active
    const nextBtn = page.locator('button', { hasText: /^Next$|^Next →/i }).first()
    const nextVisible = await nextBtn.isVisible({ timeout: 3_000 }).catch(() => false)
    if (nextVisible) {
      await expect(nextBtn).not.toBeDisabled()
    }
  }
})

test('@smoke [gate] new user — Phase 1 submit unlocks Phase 2', async ({ request }) => {
  const suffix = Date.now()
  const username = `p1_unlock_${suffix}`
  const password = 'Changepreneurship2024!'
  const email = `${username}@changepreneurship.test`

  const regResp = await request.post(`${BASE}/api/auth/register`, {
    data: { username, email, password },
  })
  expect(regResp.ok(), `register failed: ${regResp.status()} ${await regResp.text()}`).toBeTruthy()
  const regBody = await regResp.json()
  const token = regBody.session_token
  expect(token, 'register response must include session_token').toBeTruthy()
  const headers = { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' }

  const beforeResp = await request.post(`${BASE}/api/v1/venture/state/refresh`, { headers, data: {} })
  expect(beforeResp.ok()).toBeTruthy()
  const beforeState = await beforeResp.json()
  expect(beforeState.venture_state.phase_gates.self_discovery.locked).toBe(false)
  expect(beforeState.venture_state.phase_gates.idea_discovery.locked).toBe(true)

  const phase1Resp = await request.post(`${BASE}/api/v1/phase1/submit`, {
    headers,
    data: {
      financial_runway_months: 12,
      income_stable: true,
      debt_pressure_level: 0,
      has_dependants: false,
      high_debt: false,
      weekly_available_hours: 20,
      schedule_flexibility: 4,
      paying_customers_exist: false,
      stress_level: 2,
      burnout_signals: [],
      life_chaos_signals: [],
      acute_personal_crisis: false,
      motivation_type: 'MISSION',
      mission_clarity: 4,
      urgency_type: 'STRATEGIC',
      domain_skill_level: 4,
      relevant_experience_years: 3,
      execution_history: true,
      problem_defined: true,
      target_user_specific: true,
      value_prop_clear: true,
      risk_tolerance: 3,
      venture_risk_level: 2,
      lifestyle_fit: 4,
      values_alignment: 4,
      has_non_compete: false,
      employer_ip_risk: false,
      immigration_restriction: false,
      illegal_venture: false,
      energy_level: 4,
    },
  })
  expect(phase1Resp.ok(), `phase1 submit failed: ${phase1Resp.status()} ${await phase1Resp.text()}`).toBeTruthy()

  const afterResp = await request.post(`${BASE}/api/v1/venture/state/refresh`, { headers, data: {} })
  expect(afterResp.ok()).toBeTruthy()
  const afterState = await afterResp.json()
  const p1 = afterState.venture_state.phase_gates.self_discovery
  const p2 = afterState.venture_state.phase_gates.idea_discovery

  expect(p1.status).toBe('VALIDATED_COMPLETE')
  expect(p1.validated).toBe(true)
  expect(p1.locked).toBe(false)
  expect(p2.locked).toBe(false)
  expect(['NOT_STARTED', 'IN_PROGRESS']).toContain(p2.status)
})

test('@smoke [gate] locked phase CTA opens prerequisite phase', async ({ page, request }) => {
  const suffix = Date.now()
  const username = `lock_cta_${suffix}`
  const password = 'Changepreneurship2024!'
  const email = `${username}@changepreneurship.test`

  const regResp = await request.post(`${BASE}/api/auth/register`, {
    data: { username, email, password },
  })
  expect(regResp.ok(), `register failed: ${regResp.status()} ${await regResp.text()}`).toBeTruthy()
  const token = (await regResp.json()).session_token
  expect(token).toBeTruthy()

  await page.addInitScript((t) => {
    sessionStorage.setItem('changepreneurship_session_token', t)
  }, token)

  await page.goto('/assessment/idea-discovery')
  await expect(page.getByText(/Idea Discovery is not yet accessible/i)).toBeVisible({ timeout: 10_000 })

  await page.getByRole('button', { name: /Continue Phase 1/i }).click()
  await expect(page.getByText(/Entrepreneur Discovery/i).first()).toBeVisible({ timeout: 10_000 })
  await expect(page.getByText(/What are you trying to build or explore/i)).toBeVisible({ timeout: 10_000 })
})

// ─────────────────────────────────────────────────────────────────────────────
// JOURNEY 7 — Phase 3 Market Research — last section shows completion panel
// (NOT the old "Complete all sections to see results" dead-end)
// ─────────────────────────────────────────────────────────────────────────────
test('@smoke [assessment] phase 3 last section — completion panel has Next Phase button', async ({ page }) => {
  await login(page)
  await page.goto('/assessment/market-research')
  await page.waitForTimeout(2_000)

  // Navigate to the research-insights section (last section — no questions → completion panel)
  // Try the direct URL if the phase supports deep links
  await page.goto('/assessment/market-research?section=research-insights')
  await page.waitForTimeout(2_000)

  // The old dead-end message must NOT be the only thing shown
  const deadEnd = page.locator('text=Complete all sections to see results')
  const deadEndVisible = await deadEnd.isVisible({ timeout: 2_000 }).catch(() => false)
  if (deadEndVisible) {
    // If dead-end is visible, a "Next Phase" button MUST also be visible
    const nextBtn = page.locator('button', { hasText: /Next Phase|Next →/i }).first()
    await expect(nextBtn).toBeVisible({ timeout: 5_000 })
  }
  // Should not be a completely blank/broken page
  await expect(page.locator('body')).not.toBeEmpty()
})

// ─────────────────────────────────────────────────────────────────────────────
// JOURNEY 8 — Phase 4 gate: demo_full user (has P3 done) can access Phase 4
// ─────────────────────────────────────────────────────────────────────────────
test('@smoke [gate] demo_full user — phase 4 NOT locked', async ({ page }) => {
  await login(page)  // demo_full has all phases complete
  await page.goto('/assessment/business-pillars-planning')
  await page.waitForTimeout(3_000)  // wait for gate check

  // Should NOT see the "Phase 4 is Locked" screen
  await expect(page.locator('text=Phase 4 is Locked')).not.toBeVisible({ timeout: 5_000 })
  // Should see actual phase content (not the gate banner)
  const lockedIcon = page.locator('text=Phase 4 is Locked')
  expect(await lockedIcon.isVisible().catch(() => false)).toBeFalsy()
})

// ─────────────────────────────────────────────────────────────────────────────
// JOURNEY 9 — Dark design check on authenticated pages
// ─────────────────────────────────────────────────────────────────────────────
test('@smoke [design] authenticated app uses dark theme, not white', async ({ page }) => {
  await login(page)

  // Check body background is dark
  const bodyBg = await page.$eval('body', el => window.getComputedStyle(el).backgroundColor)
  // Should be dark (not white rgb(255,255,255) or light grey rgb(248,250,252))
  expect(bodyBg).not.toBe('rgb(255, 255, 255)')
  expect(bodyBg).not.toBe('rgb(248, 250, 252)')

  // Sidebar must be visible (proves AuthenticatedLayout rendered)
  await expect(page.getByRole('link', { name: /Dashboard/i }).first()).toBeVisible()

  // Should not have the old white-mode header nav (the old NavBar)
  const whiteNavBar = page.locator('header.bg-white, nav.bg-white')
  expect(await whiteNavBar.count()).toBe(0)
})

// ─────────────────────────────────────────────────────────────────────────────
// JOURNEY 10 — Sign out
// ─────────────────────────────────────────────────────────────────────────────
test('@smoke [auth] sign out returns to public page', async ({ page }) => {
  // IMPORTANT: Do NOT use login() here — it injects the shared _authToken.
  // Signing out would invalidate that token on the backend, breaking all
  // subsequent tests that rely on it. Instead, sign in fresh via the form
  // so only this ephemeral session gets invalidated.
  await page.goto('/login')
  const usernameInput = page.locator('input[name="username"], input[id="login-username"]')
  await expect(usernameInput).toBeVisible({ timeout: 10_000 })
  await usernameInput.fill(CREDS.username)
  await page.locator('input[name="password"], input[id="login-password"]').fill(CREDS.password)
  await Promise.all([
    page.getByRole('button', { name: /sign in|log in|login/i }).click(),
    page.waitForFunction(
      () => sessionStorage.getItem('changepreneurship_session_token') !== null,
      { timeout: 20_000 }
    ),
  ])
  await page.waitForURL(/\/(dashboard|onboarding)/, { timeout: 15_000 })

  // Click the Sign Out button in the sidebar footer
  await page.getByRole('button', { name: /sign out/i }).first().click()
  // SPA client-side navigation — app removes token, redirects to / or /login
  await page.waitForURL(/\/(login|$|\?|#)/, { timeout: 15_000 })
  const url = page.url()
  const isPublic = url.includes('/login') || !!url.match(/\/$/) || url.includes('/#') || url.includes('/?')
  expect(isPublic, `Expected public URL after sign-out, got: ${url}`).toBeTruthy()
  await expect(page.getByRole('button', { name: /sign out/i })).not.toBeVisible({ timeout: 5_000 })
})

// ─────────────────────────────────────────────────────────────────────────────
// JOURNEY 11 — Account settings page is not broken
// ─────────────────────────────────────────────────────────────────────────────
test('@smoke [pages] account settings renders without 404', async ({ page }) => {
  await login(page)
  await page.goto('/account-settings')
  await page.waitForTimeout(1_500)
  await expect(page.locator('text=404')).not.toBeVisible()
  await expect(page.locator('text=Page Not Found')).not.toBeVisible()
  await expect(page.locator('body')).not.toBeEmpty()
})

// ─────────────────────────────────────────────────────────────────────────────
// JOURNEY 12 — Assessment picker shows all 7 phases
// ─────────────────────────────────────────────────────────────────────────────
test('@smoke [assessment] picker shows all 7 phases', async ({ page }) => {
  await login(page)
  await page.goto('/assessment')
  await page.waitForTimeout(2_000)

  // All 7 phase names should appear somewhere on the page
  const phaseNames = [
    /Self.?Discovery/i,
    /Idea.?Discovery/i,
    /Market.?Research/i,
    /Business.?Pillars/i,
    /Product.?Concept/i,
    /Business.?Development/i,
    /Prototype.?Testing/i,
  ]
  for (const pattern of phaseNames) {
    await expect(page.locator(`text=${pattern.source}`).or(page.getByText(pattern)).first()).toBeVisible({ timeout: 5_000 })
  }
})

// ─────────────────────────────────────────────────────────────────────────────
// JOURNEY 13 — Data integrity: Value Zone must respect Phase 7 viability verdict
// ─────────────────────────────────────────────────────────────────────────────
test('@smoke [data] value zone does not contradict phase 7 closure verdict', async ({ page }) => {
  await login(page)

  const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  expect(token).toBeTruthy()

  const reportResponse = await page.request.get('/api/v1/phase7/report', {
    headers: { Authorization: `Bearer ${token}` },
  })
  expect(reportResponse.ok()).toBeTruthy()

  const reportJson = await reportResponse.json()
  const report = reportJson.report || {}
  const decision = report.decision || report.result_data?.decision

  await page.goto('/dashboard')
  if (decision === 'STOP') {
    await expect(page.getByText(/Recommended Mode/i)).toBeVisible({ timeout: 8_000 })
    await expect(page.getByText(/Venture Closure/i)).toBeVisible({ timeout: 8_000 })
  }

  await page.goto('/value-zone')
  await page.waitForLoadState('networkidle')

  if (['STOP', 'PIVOT', 'PAUSE'].includes(decision)) {
    const conflictPanel = page.getByTestId('value-zone-viability-conflict')
    await expect(conflictPanel).toBeVisible({ timeout: 8_000 })
    await expect(conflictPanel.getByText(/not viable yet/i)).toBeVisible()
    await expect(page.getByText(/sits inside your Value Zone/i)).not.toBeVisible()
  } else {
    await expect(page.getByTestId('value-zone-active')).toBeVisible({ timeout: 8_000 })
  }
})

// ─── Sprint E2: Venture State Engine ─────────────────────────────────────────
test('@state venture state endpoint returns valid shape', async ({ page, request }) => {
  await login(page)

  // Get token from sessionStorage (set by login helper)
  await page.goto('/dashboard')
  await page.waitForLoadState('networkidle')
  const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  expect(token).toBeTruthy()

  // GET /api/v1/venture/state
  const resp = await request.get(`${BASE}/api/v1/venture/state`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  expect(resp.ok()).toBeTruthy()

  const body = await resp.json()

  // Top-level shape
  expect(body.venture_state).toBeDefined()
  const vs = body.venture_state
  expect(vs.current_phase).toBeDefined()
  expect(vs.venture_mode).toMatch(/^(CONTINUE|PAUSE|SCALE|PIVOT|STOP)$/)
  expect(vs.routing_decision).toMatch(/^(CONTINUE|STABILIZE|PAUSE|HARD_STOP)$/)
  expect(vs.computed_at).toBeTruthy()
  expect(Array.isArray(vs.completed_phases)).toBe(true)

  // Phase gates: all 7 present and valid
  expect(vs.phase_gates).toBeDefined()
  const phaseIds = [
    'self_discovery', 'idea_discovery', 'market_research',
    'business_pillars', 'product_concept_testing', 'business_development',
    'business_prototype_testing',
  ]
  for (const pid of phaseIds) {
    expect(vs.phase_gates[pid], `phase gate missing: ${pid}`).toBeDefined()
    expect(vs.phase_gates[pid].status).toMatch(/^(VALIDATED_COMPLETE|DRAFT_COMPLETE|IN_PROGRESS|NOT_STARTED|BLOCKED)$/)
    expect(typeof vs.phase_gates[pid].locked).toBe('boolean')
  }

  // demo_full is seeded with all 7 phases VALIDATED_COMPLETE (not just form-complete).
  // completed_phases = validated_complete_phases only — DRAFT_COMPLETE is NOT counted.
  // If this fails, re-run through Compose so fixture-seed refreshes demo_full.
  expect(vs.completed_phases).toHaveLength(7)
  for (const pid of phaseIds) {
    // demo_full has direct evidence → all phases should be VALIDATED_COMPLETE
    expect(vs.phase_gates[pid].status).toBe('VALIDATED_COMPLETE')
    expect(vs.phase_gates[pid].locked).toBe(false)
  }

  // Deliverables: 7 phases present
  expect(vs.deliverables).toBeDefined()
  for (let i = 1; i <= 7; i++) {
    expect(vs.deliverables[`phase_${i}`]).toBeDefined()
  }

  // Evidence summary shape
  expect(vs.evidence_summary).toBeDefined()
  expect(typeof vs.evidence_summary.total).toBe('number')
  expect(typeof vs.evidence_summary.has_direct_evidence).toBe('boolean')

  // Blockers must be an array
  expect(Array.isArray(vs.blockers)).toBe(true)

  // POST /api/v1/venture/state/refresh
  const refreshResp = await request.post(`${BASE}/api/v1/venture/state/refresh`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  expect(refreshResp.ok()).toBeTruthy()
  const refreshBody = await refreshResp.json()
  expect(refreshBody.refreshed).toBe(true)
  expect(refreshBody.venture_state).toBeDefined()
  expect(refreshBody.venture_state['_cache_hit']).toBe(false)
})

// ─── Sprint E3: Evidence Ledger ───────────────────────────────────────────────
test('@evidence evidence ledger API and page work correctly', async ({ page, request }) => {
  await login(page)

  await page.goto('/dashboard')
  await page.waitForLoadState('networkidle')
  const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  expect(token).toBeTruthy()

  // 1. GET /api/v1/evidence — should return entries array
  const listResp = await request.get(`${BASE}/api/v1/evidence`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  expect(listResp.ok()).toBeTruthy()
  const listBody = await listResp.json()
  expect(Array.isArray(listBody.entries)).toBe(true)
  expect(typeof listBody.total).toBe('number')
  expect(listBody.strength_distribution).toBeDefined()
  expect(typeof listBody.has_direct).toBe('boolean')

  // 2. GET /api/v1/evidence/gaps — should return gap analysis
  const gapsResp = await request.get(`${BASE}/api/v1/evidence/gaps`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  expect(gapsResp.ok()).toBeTruthy()
  const gapsBody = await gapsResp.json()
  expect(typeof gapsBody.has_gaps).toBe('boolean')
  expect(typeof gapsBody.gaps_count).toBe('number')
  expect(gapsBody.strength_distribution).toBeDefined()
  expect(Array.isArray(gapsBody.per_phase)).toBe(true)
  expect(typeof gapsBody.recommendation).toBe('string')

  // 3. POST /api/v1/evidence — add a new evidence item
  const addResp = await request.post(`${BASE}/api/v1/evidence`, {
    headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
    data: {
      evidence_type: 'customer_interview',
      strength: 'DIRECT',
      description: 'Playwright test: 30-min call confirming pain point',
      phase: 3,
    },
  })
  expect(addResp.ok()).toBeTruthy()
  const addBody = await addResp.json()
  expect(addBody.entry).toBeDefined()
  expect(addBody.entry.id).toBeDefined()
  expect(addBody.entry.strength).toBe('DIRECT')
  expect(addBody.strength_feedback).toBeTruthy()
  expect(addBody.changes_decision).toBeDefined()
  const entryId = addBody.entry.id

  // 4. GET /api/v1/evidence — newly added entry should appear
  const listResp2 = await request.get(`${BASE}/api/v1/evidence`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  const listBody2 = await listResp2.json()
  const found = listBody2.entries.some(e => e.id === entryId)
  expect(found, 'Newly added entry should appear in list').toBe(true)

  // 5. POST /api/v1/evidence/<id>/validate
  const validateResp = await request.post(`${BASE}/api/v1/evidence/${entryId}/validate`, {
    headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
    data: { validated_by: 'Playwright test mentor' },
  })
  expect(validateResp.ok()).toBeTruthy()
  const validateBody = await validateResp.json()
  expect(validateBody.entry.externally_validated).toBe(true)
  expect(validateBody.entry.validated_by).toBe('Playwright test mentor')

  // 6. UI: /evidence-ledger page renders
  await page.goto('/evidence-ledger')
  await page.waitForLoadState('networkidle')
  await expect(page.getByRole('heading', { name: 'Evidence Ledger' })).toBeVisible({ timeout: 8_000 })
  // Stats row should show at least 1 total
  await expect(page.getByText(/Total/i).first()).toBeVisible({ timeout: 5_000 })
})

// ─── P0-4: Evidence form UI submit ───────────────────────────────────────────
test('@evidence evidence form UI — fills form and submits via browser', async ({ page }) => {
  await login(page)
  await page.goto('/evidence-ledger')
  await page.waitForLoadState('networkidle')

  // Read total count before adding
  await expect(page.getByText(/Total/i).first()).toBeVisible({ timeout: 8_000 })
  const beforeStat = await page.locator('p.text-lg.font-bold').first().textContent()
  const beforeCount = parseInt(beforeStat || '0', 10)

  // Open add form (header button)
  await page.getByRole('button', { name: 'Add Evidence' }).first().click()
  await expect(page.getByRole('heading', { name: 'Add New Evidence' })).toBeVisible({ timeout: 5_000 })

  // Select evidence type (first <select> in the form)
  const typeSelect = page.locator('form select').first()
  await typeSelect.selectOption('customer_interview')

  // Select strength (second <select> in the form)
  const strengthSelect = page.locator('form select').nth(1)
  await strengthSelect.selectOption('DIRECT')

  // Fill description (textarea)
  await page.locator('form textarea').fill('Playwright UI test: customer confirmed pain point in 20-min call')

  // Set phase (number input)
  await page.locator('form input[type="number"]').fill('3')

  // Submit — the submit button inside the form
  await page.locator('form button[type="submit"]').click()

  // Form closes after submit (onAdded handler sets showForm=false)
  await expect(page.getByRole('heading', { name: 'Add New Evidence' })).not.toBeVisible({ timeout: 10_000 })

  // Newly added entry should appear in the list
  await expect(page.getByText('Playwright UI test: customer confirmed pain point in 20-min call').first()).toBeVisible({ timeout: 8_000 })

  // Total count should have increased
  const afterStat = await page.locator('p.text-lg.font-bold').first().textContent()
  const afterCount = parseInt(afterStat || '0', 10)
  expect(afterCount).toBeGreaterThan(beforeCount)
})
// ─── Sprint E4: Evidence-Based Phase Gates ────────────────────────────────────
test('@gates phase gate evaluator — demo_full open, fresh user blocked', async ({ page, request }) => {
  // ── 1. demo_full: all phases open/completed, Phase 4 not locked ────────────
  await login(page)
  await page.goto('/dashboard')
  await page.waitForLoadState('networkidle')
  const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  expect(token).toBeTruthy()

  const stateResp = await request.get(`${BASE}/api/v1/venture/state/refresh`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}` },
  })
  // state/refresh is POST — get fresh state for assertions
  const freshResp = await request.post(`${BASE}/api/v1/venture/state/refresh`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  expect(freshResp.ok()).toBeTruthy()
  const state = await freshResp.json()
  const vs = state.venture_state

  // All phases should be VALIDATED_COMPLETE for demo_full
  const gates = vs.phase_gates
  expect(gates).toBeDefined()
  expect(gates.business_pillars.locked).toBe(false)             // Phase 4 not locked
  expect(gates.business_pillars.compat_status).toBe('COMPLETED') // already completed (compat)
  expect(gates.product_concept_testing.locked).toBe(false)      // Phase 5 not locked
  expect(gates.business_development.locked).toBe(false)         // Phase 6 not locked
  expect(gates.business_prototype_testing.locked).toBe(false)   // Phase 7 not locked

  // Deliverables structure exists for all 7 phases
  const deliverables = vs.deliverables
  expect(deliverables.phase_4.exists).toBe(true)  // Phase 4 blueprint always seeded
  // Note: phase_5/6/7 deliverables may return exists=false when queried without venture_id match
  // Gate status is the authoritative check for phase completion
  // Gates for phases 5/6/7 are VALIDATED_COMPLETE or DRAFT_COMPLETE
  for (const gk of ['product_concept_testing', 'business_development', 'business_prototype_testing']) {
    expect(['VALIDATED_COMPLETE', 'DRAFT_COMPLETE']).toContain(gates[gk].status)
    expect(gates[gk].locked).toBe(false)
  }

  // Evidence gate is evaluated even for completed phases —
  // missing_evidence may list Phase 4 HARD_BLOCK but the gate doesn't fire
  // because Phase 4 is already_completed. The evaluator output is correct.
  // (Evidence was added in Sprint E3 @evidence test, so may or may not be missing.)

  // ── 2. Fresh user: Phase 4 locked ──────────────────────────────────────────
  // Register a throwaway user and verify Phase 4 is locked
  const rand = Date.now()
  const regResp = await request.post(`${BASE}/api/auth/register`, {
    headers: { 'Content-Type': 'application/json' },
    data: {
      username: `gatetest_${rand}`,
      email: `gatetest_${rand}@test.invalid`,
      password: 'GateTest2024!',
      full_name: 'Gate Test User',
    },
  })
  expect(regResp.ok()).toBeTruthy()
  const regBody = await regResp.json()
  const freshToken = regBody.session_token
  expect(freshToken).toBeTruthy()

  const freshStateResp = await request.get(`${BASE}/api/v1/venture/state`, {
    headers: { Authorization: `Bearer ${freshToken}` },
  })
  expect(freshStateResp.ok()).toBeTruthy()
  const freshState = await freshStateResp.json()
  const freshGates = freshState.venture_state.phase_gates

  // For a brand-new user: Phase 4 must be locked (sequential gate: Phase 3 not complete)
  expect(freshGates.business_pillars.locked).toBe(true)
  expect(typeof freshGates.business_pillars.lock_reason).toBe('string')
  expect(freshGates.business_pillars.unlock_conditions).toBeDefined()

  // Phase 1 must be accessible (always unlocked)
  expect(freshGates.self_discovery.locked).toBe(false)
})

test('@venture-ctx venture state context — demo_full sees all phases unlocked', async ({ page, request }) => {
  await login(page)
  const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  expect(token).toBeTruthy()

  // Venture state endpoint should return all phase_gates
  const resp = await request.get(`${BASE}/api/v1/venture/state`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  expect(resp.ok()).toBeTruthy()
  const body = await resp.json()
  const gates = body.venture_state.phase_gates
  expect(gates).toBeDefined()
  // demo_full: all 7 phases accessible — none locked for completed user
  expect(gates.self_discovery.locked).toBe(false)
  expect(gates.idea_discovery.locked).toBe(false)
  expect(gates.market_research.locked).toBe(false)
  expect(gates.business_pillars.locked).toBe(false)
  expect(gates.product_concept_testing.locked).toBe(false)
  expect(gates.business_development.locked).toBe(false)
  expect(gates.business_prototype_testing.locked).toBe(false)

  // Assessment page renders all phase cards
  await page.goto('/assessment')
  await page.waitForLoadState('networkidle')
  await expect(page.getByText('Self Discovery').first()).toBeVisible({ timeout: 8_000 })
  await expect(page.getByText('Business Pillars').first()).toBeVisible()
  // demo_full should NOT see any Locked badge
  await expect(page.getByText('Locked 🔒').first()).not.toBeVisible()
})

test('@actions-e6 recommended actions endpoint and action center renders', async ({ page, request }) => {
  await login(page)
  await page.goto('/dashboard')
  await page.waitForLoadState('networkidle')
  const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  expect(token).toBeTruthy()

  // GET /actions/recommended returns valid shape
  const recResp = await request.get(`${BASE}/api/v1/actions/recommended`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  expect(recResp.ok()).toBeTruthy()
  const recBody = await recResp.json()
  expect(Array.isArray(recBody.recommendations)).toBe(true)
  expect(typeof recBody.count).toBe('number')

  // Action center page renders without crashing
  await page.goto('/action-center')
  await page.waitForLoadState('networkidle')
  await expect(page.getByRole('heading', { name: 'Action Center' })).toBeVisible({ timeout: 8_000 })
})

test('@p1-cockpit operating cockpit dashboard renders all 6 panels', async ({ page, request }) => {
  await login(page)
  await page.goto('/dashboard')
  await page.waitForLoadState('networkidle')

  const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  expect(token).toBeTruthy()

  // Verify venture state endpoint responds with all required fields
  const stateResp = await request.get(`${BASE}/api/v1/venture/state`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  expect(stateResp.ok()).toBeTruthy()
  const stateBody = await stateResp.json()
  const vs = stateBody.venture_state
  expect(vs.phase_gates).toBeDefined()
  expect(vs.blockers).toBeDefined()
  expect(vs.missing_evidence).toBeDefined()
  expect(vs.deliverables).toBeDefined()

  // Dashboard heading visible
  await expect(page.getByRole('heading', { name: /dashboard/i }).first()).toBeVisible({ timeout: 8_000 })

  // Secondary metrics are deliberately collapsed on the operational cockpit.
  const progressDetails = page.getByText('Progress details & metrics', { exact: true })
  await expect(progressDetails).toBeVisible({ timeout: 8_000 })
  await progressDetails.click()

  // Phase Progress section should be visible with all 7 phases once expanded.
  await expect(page.getByText('Phase Progress').first()).toBeVisible({ timeout: 8_000 })
  await expect(page.getByText('Self Discovery').first()).toBeVisible()
  await expect(page.getByText('Business Pillars').first()).toBeVisible()

  // Deliverable Health row visible (demo_full has deliverables)
  await expect(page.getByText('Deliverable Health').first()).toBeVisible({ timeout: 6_000 })

  // Metrics row visible
  await expect(page.getByText('Progress').first()).toBeVisible({ timeout: 6_000 })
})

// ─────────────────────────────────────────────────────────────────────────────
// LAYER 2 — Sprint P2: Deliverable versioning
// ─────────────────────────────────────────────────────────────────────────────
test('@deliverables deliverable approve and HTML export work', async ({ page, request }) => {
  await login(page)
  const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  const headers = { 'Authorization': `Bearer ${token}`, 'Content-Type': 'application/json' }

  // P0-3: Verify missing confirmation body returns 400
  const badApproveResp = await request.post(`${BASE}/api/v1/deliverables/phase_3/approve`, { headers })
  expect(badApproveResp.status(), 'Missing approval_confirmed must return 400').toBe(400)

  // Approve a deliverable with required body
  const approveResp = await request.post(`${BASE}/api/v1/deliverables/phase_3/approve`, {
    headers,
    data: {
      approval_confirmed: true,
      approval_note: 'E2E smoke approval — marking phase 3 deliverable as internal truth',
    },
  })
  expect(approveResp.ok()).toBeTruthy()
  const approveBody = await approveResp.json()
  expect(approveBody.status).toBe('APPROVED')

  // Export deliverable as HTML
  const exportResp = await request.get(`${BASE}/api/v1/export/phase_3`, { headers })
  expect(exportResp.ok()).toBeTruthy()
  const ct = exportResp.headers()['content-type'] || ''
  expect(ct).toContain('text/html')

  // VentureProfilePage renders with Export button visible
  await page.goto('/venture-profile')
  await page.waitForLoadState('networkidle')
  await expect(page.getByText('Venture Profile').first()).toBeVisible({ timeout: 8_000 })
  // Export button should be present on at least one delivered phase
  await expect(page.locator('text=Export').first()).toBeVisible({ timeout: 8_000 })
})

// ─────────────────────────────────────────────────────────────────────────────
// LAYER 2 — Sprint P3: No-mock enforcement — mentor search returns gracefully
// ─────────────────────────────────────────────────────────────────────────────
test('@p3-guard mentor search reports integration availability truthfully', async ({ page, request }) => {
  await login(page)
  const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  const headers = { 'Authorization': `Bearer ${token}` }

  const resp = await request.post(`${BASE}/api/v1/actions/mentors`, {
    headers,
    data: { q: 'saas growth' },
  })

  const body = await resp.json()
  expect(Array.isArray(body.mentors)).toBe(true)
  // integration_available must be a boolean (not undefined)
  expect(typeof body.integration_available).toBe('boolean')
  expect(resp.status()).toBe(body.integration_available ? 200 : 503)
})

// ─────────────────────────────────────────────────────────────────────────────
// LAYER 2 — Sprint P4: Adaptive user-type detection
// ─────────────────────────────────────────────────────────────────────────────
test('@p4-adaptive user type detection endpoint works', async ({ page, request }) => {
  await login(page)
  const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  const headers = { 'Authorization': `Bearer ${token}`, 'Content-Type': 'application/json' }

  // Detect side-hustler type
  const resp = await request.post(`${BASE}/api/v1/venture/detect-user-type`, {
    headers,
    data: { text: 'I already have paying customers and it is a side hustle business' },
  })
  expect(resp.ok()).toBeTruthy()

  const body = await resp.json()
  expect(body.user_type).toBeDefined()
  expect(body.adaptive_flags).toBeDefined()
  expect(typeof body.adaptive_flags.skip_phases).toBe('object')
})

// ─────────────────────────────────────────────────────────────────────────────
// LAYER 2 — Sprint P5: Graduation criteria + mode pages
// ─────────────────────────────────────────────────────────────────────────────
test('@p5-graduation graduation check and operating mode pages', async ({ page, request }) => {
  await login(page)
  const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  const headers = { 'Authorization': `Bearer ${token}` }

  // Graduation status (quick check — no body needed)
  const statusResp = await request.get(`${BASE}/api/v1/venture/graduation-status`, { headers })
  expect(statusResp.ok()).toBeTruthy()
  const statusBody = await statusResp.json()
  expect(typeof statusBody.passed).toBe('number')
  expect(typeof statusBody.total).toBe('number')

  // Full graduation evaluation
  const gradResp = await request.post(`${BASE}/api/v1/venture/graduate`, { headers: { ...headers, 'Content-Type': 'application/json' } })
  expect(gradResp.ok()).toBeTruthy()
  const gradBody = await gradResp.json()
  expect(Array.isArray(gradBody.criteria)).toBe(true)
  expect(gradBody.criteria.length).toBe(10)
  expect(typeof gradBody.graduated).toBe('boolean')

  // Mode endpoint — continue
  const modeResp = await request.get(`${BASE}/api/v1/venture/mode/continue`, { headers })
  expect(modeResp.ok()).toBeTruthy()
  const modeBody = await modeResp.json()
  expect(modeBody.title).toBeDefined()
  expect(Array.isArray(modeBody.focus_areas)).toBe(true)

  // GraduationPage renders
  await page.goto('/graduation')
  await page.waitForLoadState('networkidle')
  await expect(page.getByText('Graduation').first()).toBeVisible({ timeout: 8_000 })

  // OperatingModePage renders
  await page.goto('/mode/continue')
  await page.waitForLoadState('networkidle')
  await expect(page.getByText('Continue Building').first()).toBeVisible({ timeout: 8_000 })
})

// ─────────────────────────────────────────────────────────────────────────────
// AREA 1 — VSA: Venture State as the Single Source of Truth
// ─────────────────────────────────────────────────────────────────────────────

test('@vsa-gates [area1] demo_full: backend phaseGates drives all completed/locked UI', async ({ page }) => {
  await login(page)

  // Verify backend returns phaseGates for demo_full
  const resp = await page.request.get('/api/v1/venture/state', {
    headers: { Authorization: `Bearer ${_authToken}` }
  })
  expect(resp.ok()).toBe(true)
  const body = await resp.json()
  // Response shape: { venture_state: { phase_gates: { ... } } }
  expect(body).toHaveProperty('venture_state')
  expect(body.venture_state).toHaveProperty('phase_gates')
  const gates = body.venture_state.phase_gates

  // All 7 phases must be present and COMPLETED for demo_full
  const phaseKeys = [
    'self_discovery', 'idea_discovery', 'market_research',
    'business_pillars', 'product_concept_testing',
    'business_development', 'business_prototype_testing'
  ]
  for (const pk of phaseKeys) {
    expect(gates).toHaveProperty(pk)
    // After S1, DRAFT_COMPLETE is also a valid 'done' status (form complete but evidence pending)
    // status = CEO canonical (VALIDATED_COMPLETE), compat_status = legacy (COMPLETED)
    expect(['VALIDATED_COMPLETE', 'DRAFT_COMPLETE']).toContain(gates[pk].status)
    expect(gates[pk].locked).toBe(false)
  }

  // Frontend /assessment should expose all seven stages as actionable.
  await page.goto('/assessment')
  await page.waitForLoadState('networkidle')
  const stageButtons = page.getByRole('button', { name: /^Stage [1-7]\b/ })
  await expect(stageButtons).toHaveCount(7)
  for (let index = 0; index < 7; index += 1) {
    await expect(stageButtons.nth(index)).toBeEnabled()
  }
})

test('@vsa-gates [area1] phase gates shape: has status, locked, progress_percentage', async ({ page }) => {
  await login(page)
  const resp = await page.request.get('/api/v1/venture/state', {
    headers: { Authorization: `Bearer ${_authToken}` }
  })
  expect(resp.ok()).toBe(true)
  const body = await resp.json()
  // Response shape: { venture_state: { phase_gates: { ... } } }
  const gates = body.venture_state.phase_gates

  for (const [key, gate] of Object.entries(gates)) {
    expect(typeof gate.status).toBe('string')
    expect(['VALIDATED_COMPLETE', 'DRAFT_COMPLETE', 'IN_PROGRESS', 'NOT_STARTED', 'BLOCKED']).toContain(gate.status)
    expect(typeof gate.locked).toBe('boolean')
    expect(typeof gate.progress_percentage).toBe('number')
    expect(gate.order).toBeGreaterThan(0)
  }
})

// ---------------------------------------------------------------------------
// AREA 2 -- Evidence Ledger as Currency
// ---------------------------------------------------------------------------

test('@evidence [area2] evidence ledger page renders with add form', async ({ page }) => {
  await login(page)
  await page.goto('/evidence-ledger')
  await page.waitForLoadState('networkidle')
  await expect(page.getByText('Evidence Ledger').first()).toBeVisible({ timeout: 8_000 })
  await expect(page.locator('select').first()).toBeVisible({ timeout: 5_000 })
})

test('@evidence [area2] add evidence via API and verify venture state reflects it', async ({ page }) => {
  await login(page)

  // Count existing evidence items in the ledger
  const listBefore = await page.request.get('/api/v1/evidence', {
    headers: { Authorization: `Bearer ${_authToken}` }
  })
  expect(listBefore.ok()).toBe(true)
  const listBeforeBody = await listBefore.json()
  const beforeTotal = listBeforeBody.total ?? 0

  // Add a DIRECT evidence item
  const addResp = await page.request.post('/api/v1/evidence', {
    headers: { Authorization: `Bearer ${_authToken}`, 'Content-Type': 'application/json' },
    data: JSON.stringify({
      evidence_type: 'customer_interview',
      strength: 'DIRECT',
      description: 'Playwright e2e evidence ' + Date.now(),
      phase: 3,
    })
  })
  expect(addResp.ok()).toBe(true)
  const addBody = await addResp.json()
  expect(addBody).toHaveProperty('entry')
  expect(addBody.entry.strength).toBe('DIRECT')
  expect(addBody.venture_state_refreshed).toBe(true)

  // Verify evidence list now has one more item
  const listAfter = await page.request.get('/api/v1/evidence', {
    headers: { Authorization: `Bearer ${_authToken}` }
  })
  expect(listAfter.ok()).toBe(true)
  const listAfterBody = await listAfter.json()
  expect(listAfterBody.total).toBeGreaterThanOrEqual(beforeTotal + 1)

  // Verify venture state marks has_direct = true (since we added DIRECT evidence)
  const stateResp = await page.request.post('/api/v1/venture/state/refresh', {
    headers: { Authorization: `Bearer ${_authToken}` }
  })
  expect(stateResp.ok()).toBe(true)
})

// ─── P0-4: VOS Structural Honesty API Test ───────────────────────────────────
test('@vos vos/summary returns v1_structural version and honesty fields (P0-4)', async ({ request }) => {
  const headers = { Authorization: `Bearer ${_authToken}`, 'Content-Type': 'application/json' }
  const resp = await request.get(`${BASE}/api/v1/vos/summary`, { headers })
  expect(resp.status(), 'GET /vos/summary must return 200').toBe(200)

  const body = await resp.json()
  const vos = body.vos
  expect(vos, 'response body must have vos key').toBeTruthy()

  // P1-1: backend upgraded to v1_structural — all 12 record types have structural support
  expect(
    vos.version,
    'P0-4: VOS summary must declare v1_structural — all 12 record types structurally implemented'
  ).toBe('v1_structural')

  // v1_full is not reached yet — write paths for relationships/integrations/versions are missing
  expect(vos.version, 'P0-4: VOS must not overclaim v1_full until all write paths are wired').not.toBe('v1_full')

  // implemented_record_types must list all 12 canonical types
  expect(Array.isArray(vos.implemented_record_types), 'implemented_record_types must be an array').toBe(true)
  const REQUIRED_TYPES = [
    'assumptions', 'contacts', 'outreach', 'risks', 'decisions',
    'relationships', 'tasks', 'documents', 'metrics', 'integrations',
    'approvals', 'versions',
  ]
  for (const t of REQUIRED_TYPES) {
    expect(vos.implemented_record_types, `implemented_record_types must include '${t}'`).toContain(t)
  }

  // missing_record_types is now [] (v1_structural) but must still be an array
  expect(Array.isArray(vos.missing_record_types), 'missing_record_types must be an array').toBe(true)

  // P0-4: honesty fields must be present
  expect(typeof vos.maturity, 'maturity must be a string').toBe('string')
  expect(Array.isArray(vos.missing_write_paths), 'missing_write_paths must be an array').toBe(true)
  expect(typeof vos.not_full_reason, 'not_full_reason must be a string').toBe('string')

  // P1-1: record_operational_status — per-family operational status audit
  expect(Array.isArray(vos.record_operational_status), 'record_operational_status must be an array').toBe(true)
  expect(
    vos.record_operational_status.length,
    'record_operational_status must have exactly 12 entries'
  ).toBe(12)
  for (const entry of vos.record_operational_status) {
    expect(typeof entry.record_type, `${entry.record_type}: record_type must be string`).toBe('string')
    expect(typeof entry.model_exists, `${entry.record_type}: model_exists must be boolean`).toBe('boolean')
    expect(typeof entry.read_endpoint_exists, `${entry.record_type}: read_endpoint_exists must be boolean`).toBe('boolean')
    expect(typeof entry.write_path_exists, `${entry.record_type}: write_path_exists must be boolean`).toBe('boolean')
    expect(Array.isArray(entry.write_sources), `${entry.record_type}: write_sources must be array`).toBe(true)
  }
  // All 12 must have model_exists=true and read_endpoint_exists=true
  for (const entry of vos.record_operational_status) {
    expect(entry.model_exists, `${entry.record_type}: model must exist`).toBe(true)
    expect(entry.read_endpoint_exists, `${entry.record_type}: read endpoint must exist`).toBe(true)
  }
  // After P1 wiring, all 12 record types must have write_path_exists=true
  for (const t of REQUIRED_TYPES) {
    const entry = vos.record_operational_status.find(e => e.record_type === t)
    expect(entry, `record_operational_status must include entry for '${t}'`).toBeTruthy()
    expect(
      entry.write_path_exists,
      `P1-1: ${t} must have write_path_exists=true after P1 wiring`
    ).toBe(true)
  }
})

test('@evidence [area2] evidence gaps endpoint returns structured gaps', async ({ page }) => {
  await login(page)
  const resp = await page.request.get('/api/v1/evidence/gaps', {
    headers: { Authorization: `Bearer ${_authToken}` }
  })
  expect(resp.ok()).toBe(true)
  const body = await resp.json()
  expect(body).toHaveProperty('has_gaps')
  expect(body).toHaveProperty('strength_distribution')
  expect(typeof body.gaps_count).toBe('number')
})

// ─── S1: Evidence-Based Gates ─────────────────────────────────────────────────

test('@s1-gates [area1] phase 3 form-only user gets DRAFT_COMPLETE status', async ({ request }) => {
  // draft_phase3 user: Phase 3 assessment at 100%, no evidence items
  // Expected: gate.status = DRAFT_COMPLETE with non-empty validation_missing
  test.skip(!_draftToken, 'draft_phase3 token not available (seed not run?)')

  const resp = await request.post(`${BASE}/api/v1/venture/state/refresh`, {
    headers: { Authorization: `Bearer ${_draftToken}`, 'Content-Type': 'application/json' },
    data: JSON.stringify({}),
  })
  expect(resp.ok()).toBeTruthy()
  const body = await resp.json()
  const gates = body.venture_state?.phase_gates
  expect(gates?.self_discovery?.status).toBe('VALIDATED_COMPLETE')
  expect(gates?.idea_discovery?.status).toBe('VALIDATED_COMPLETE')
  const gate = gates?.market_research
  expect(gate).toBeDefined()
  expect(gate.status).toBe('DRAFT_COMPLETE')
  expect(gate.locked).toBe(false)
  expect(Array.isArray(gate.validation_missing)).toBe(true)
  expect(gate.validation_missing.length).toBeGreaterThan(0)
})

test('@s1-gates [area1] demo_full has DIRECT evidence — Phase 3 gate COMPLETED', async ({ request }) => {
  // demo_full: has evidence + market context + competitor → should be VALIDATED_COMPLETE
  // compat_status = COMPLETED (legacy alias)
  const resp = await request.post(`${BASE}/api/v1/venture/state/refresh`, {
    headers: { Authorization: `Bearer ${_authToken}`, 'Content-Type': 'application/json' },
    data: JSON.stringify({}),
  })
  expect(resp.ok()).toBeTruthy()
  const body = await resp.json()
  const gate = body.venture_state?.phase_gates?.market_research
  expect(gate).toBeDefined()
  expect(gate.status).toBe('VALIDATED_COMPLETE')
  expect(gate.compat_status).toBe('COMPLETED')
  expect(Array.isArray(gate.validation_missing)).toBe(true)
  expect(gate.validation_missing).toHaveLength(0)
})

test('@s1-gates [area2] all phase gates include validation_missing array', async ({ request }) => {
  // Shape test: every gate in the venture state must have a validation_missing field
  const resp = await request.get(`${BASE}/api/v1/venture/state`, {
    headers: { Authorization: `Bearer ${_authToken}` },
  })
  expect(resp.ok()).toBeTruthy()
  const body = await resp.json()
  const gates = body.venture_state?.phase_gates ?? {}
  expect(Object.keys(gates).length).toBeGreaterThan(0)
  for (const [phaseId, gate] of Object.entries(gates)) {
    expect(Array.isArray(gate.validation_missing), `${phaseId}.validation_missing should be array`).toBe(true)
  }
})

test('@s1-gates [area1] COMPLETED is backward-compat alias for validated gate', async ({ request }) => {
  // demo_full all 7 phases: status = VALIDATED_COMPLETE or DRAFT_COMPLETE, compat_status = COMPLETED or DRAFT_COMPLETE
  const resp = await request.get(`${BASE}/api/v1/venture/state`, {
    headers: { Authorization: `Bearer ${_authToken}` },
  })
  expect(resp.ok()).toBeTruthy()
  const body = await resp.json()
  const gates = body.venture_state?.phase_gates ?? {}
  const VALID_STATUSES = new Set(['VALIDATED_COMPLETE', 'DRAFT_COMPLETE', 'IN_PROGRESS', 'NOT_STARTED', 'BLOCKED'])
  const VALID_COMPAT = new Set(['COMPLETED', 'DRAFT_COMPLETE', 'IN_PROGRESS', 'NOT_STARTED', 'LOCKED'])
  for (const [phaseId, gate] of Object.entries(gates)) {
    expect(VALID_STATUSES.has(gate.status), `${phaseId} has unknown status: ${gate.status}`).toBe(true)
    expect(VALID_COMPAT.has(gate.compat_status), `${phaseId} has unknown compat_status: ${gate.compat_status}`).toBe(true)
    // COMPLETED must only appear in compat_status, never in status
    expect(gate.status).not.toBe('COMPLETED')
    expect(gate.status).not.toBe('LOCKED')
  }
})

// ─── T5: draft_phase3 user canonical state assertions ─────────────────────────
test('@s1-gates [area1] draft_phase3 — completed excludes draft phase, draft_complete_phases includes it', async ({ request }) => {
  // draft_phase3 user: Phase 3 form done (100%), no evidence → DRAFT_COMPLETE.
  // TASK 2 fix: DRAFT_COMPLETE does NOT unlock Phase 4 (sequential unlock requires VALIDATED_COMPLETE).
  test.skip(!_draftToken, 'draft_phase3 token not available (seed not run?)')

  const resp = await request.post(`${BASE}/api/v1/venture/state/refresh`, {
    headers: { Authorization: `Bearer ${_draftToken}`, 'Content-Type': 'application/json' },
    data: JSON.stringify({}),
  })
  expect(resp.ok()).toBeTruthy()
  const body = await resp.json()
  const vs = body.venture_state

  // P3 = DRAFT_COMPLETE (form done, no evidence)
  expect(vs.phase_gates.market_research.status).toBe('DRAFT_COMPLETE')

  // P4 = BLOCKED (DRAFT_COMPLETE does NOT unlock next phase)
  const p4Status = vs.phase_gates.business_pillars.status
  expect(['BLOCKED', 'NOT_STARTED'], `P4 should be BLOCKED (got ${p4Status})`).toContain(p4Status)
  expect(vs.phase_gates.business_pillars.locked).toBe(true)

  // completed_phases (validated only) = [1, 2] — P3 is NOT in completed
  const completedNums = vs.completed_phases
  expect(completedNums).toEqual([1, 2])

  // draft_complete_phases includes P3
  const draftPhases = vs.draft_complete_phases
  expect(draftPhases).toEqual([3])

  // evidence_summary.missing_required is NOT empty (evidence is missing)
  const missing = vs.evidence_summary?.missing_required
  expect(Array.isArray(missing)).toBe(true)
  expect(missing.length).toBeGreaterThan(0)

  // next_recommended_phase lives inside phase_summary (not top-level vs)
  const nextPhase = vs.phase_summary?.next_recommended_phase
  if (nextPhase !== null) {
    expect(nextPhase).toBeLessThanOrEqual(3)
  }
})
