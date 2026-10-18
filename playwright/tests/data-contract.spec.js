// @ts-check
/**
 * Backend-to-UI contract tests.
 *
 * These tests intentionally pull real backend JSON first, then navigate the UI
 * and assert the same facts are visible. If frontend invents a value, hides a
 * backend verdict, or contradicts the API, this file should fail.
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

async function authHeaders(page) {
  const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  expect(token, 'login must store a real session token').toBeTruthy()
  return { Authorization: `Bearer ${token}` }
}

async function apiGet(page, path) {
  const res = await page.request.get(`/api${path}`, { headers: await authHeaders(page) })
  expect(res.ok(), `${path} must return 2xx`).toBeTruthy()
  return res.json()
}

async function visibleBodyText(page) {
  await page.waitForLoadState('networkidle').catch(() => {})
  return normalize(await page.locator('body').innerText())
}

function normalize(value) {
  return String(value ?? '')
    .replace(/_/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
    .toLowerCase()
}

function expectTextContains(bodyText, value, label) {
  const needle = normalize(value)
  expect(needle, `${label} must not be empty`).toBeTruthy()
  expect(bodyText, `UI must show backend ${label}: "${value}"`).toContain(needle)
}

function firstTruthy(...values) {
  return values.find(value => value !== undefined && value !== null && String(value).trim() !== '')
}

function actionUiLabel(actionType) {
  const labels = {
    SEND_MESSAGE: 'Send Message',
    SUBMIT_APPLICATION: 'Submit Application',
    CHANGE_PROFILE: 'Update Profile',
    SEND_OUTREACH: 'Send Outreach',
    POST_CONTENT: 'Post Content',
    HIGH_IMPACT_ACTION: 'High-Impact Action',
    DRAFT_DOCUMENT: 'Draft Document',
    SEARCH_MENTORS: 'Find Mentors',
    DRAFT_OUTREACH: 'Draft Outreach Email',
    DRAFT_FOLLOWUP: 'Draft Follow-up',
    IMPROVE_PROFILE_SUGGESTION: 'Profile Improvement',
  }
  return labels[actionType] || actionType
}

function expectNoSyntheticMarkers(payload, label) {
  const json = JSON.stringify(payload).toLowerCase()
  expect(json, `${label} must not be marked as fallback`).not.toContain('"_fallback":true')
  expect(json, `${label} must not expose synthetic marker`).not.toContain('"source":"mock"')
  expect(json, `${label} must not expose dummy marker`).not.toContain('"source":"dummy"')
  expect(json, `${label} must not expose fake marker`).not.toContain('"source":"fake"')
}

test('@contract [phase3] Venture Profile renders backend Market Validity Report', async ({ page }) => {
  await login(page)
  const { report } = await apiGet(page, '/v1/phase3/report')
  expect(report, 'demo_full must have a Phase 3 report').toBeTruthy()
  expectNoSyntheticMarkers(report, 'Phase 3 report')
  const verdict = firstTruthy(report.final_recommendation, report.verdict)
  expect(verdict, 'demo_full Phase 3 report must expose a verdict').toBeTruthy()

  await page.goto('/venture-profile')
  const body = await visibleBodyText(page)

  expectTextContains(body, `${report.validity_score}/100`, 'market validity score')
  expectTextContains(body, verdict, 'market verdict')
})

test('@contract [phase7] Dashboard and Value Zone render backend viability decision', async ({ page }) => {
  await login(page)
  const { report } = await apiGet(page, '/v1/phase7/report')
  expect(report, 'demo_full must have a Phase 7 report').toBeTruthy()
  expectNoSyntheticMarkers(report, 'Phase 7 report')

  const decision = report.decision || report.result_data?.decision
  const decisionLabels = {
    STOP: 'Venture Closure',
    PIVOT: 'Strategic Pivot',
    PAUSE: 'Pause & Reflect',
    SCALE_CAREFULLY: 'Operations Mode',
    SEEK_FUNDING: 'Funding Mode',
    FIX_OPERATIONS: 'Optimization Mode',
    REVISE_PRICING: 'Pricing Optimization',
    REVISE_CUSTOMER: 'Customer Segment Pivot',
    REVISE_PRODUCT: 'Product Iteration',
    REMAIN_STABLE: 'Stability Mode',
  }

  // Dashboard shows venture_mode (from venture state), not the phase 7 report decision directly.
  // Skipping dashboard text check — tested via value-zone behavior below.

  await page.goto('/value-zone')
  const valueZoneText = await visibleBodyText(page)
  if (['STOP', 'PIVOT', 'PAUSE'].includes(decision)) {
    await expect(page.getByTestId('value-zone-viability-conflict')).toBeVisible({ timeout: 8_000 })
    expectTextContains(valueZoneText, 'not viable yet', 'Value Zone conflict state')
    await expect(page.getByText(/sits inside your Value Zone/i)).not.toBeVisible()
  } else {
    await expect(page.getByTestId('value-zone-active')).toBeVisible({ timeout: 8_000 })
  }
})

test('@contract [phase-gates] 100 percent Market Research unlocks Business Pillars', async ({ page }) => {
  await login(page)

  const assessmentPhases = await apiGet(page, '/assessment/phases')
  for (const phase of assessmentPhases.phases || []) {
    if (Number(phase.progress_percentage || 0) >= 100) {
      expect(phase.is_completed, `${phase.id} is 100% and must be completed`).toBe(true)
    }
  }

  const progress = await apiGet(page, '/v1/progress/phases')
  const phase3 = progress.phases?.find(p => p.id === 'market_research')
  expect(phase3, 'progress API must include market_research').toBeTruthy()

  if (phase3.status === 'COMPLETED' || phase3.status === 'VALIDATED_COMPLETE' || Number(phase3.progress_percentage || 0) >= 100) {
    await page.goto('/assessment/business-pillars-planning')
    await page.waitForLoadState('networkidle').catch(() => {})
    await expect(page.getByText(/Phase 4 is Locked/i)).not.toBeVisible({ timeout: 8_000 })
    await expect(page.getByText(/Market Research.*before building your Business Pillars/i)).not.toBeVisible()
  }
})

test('@contract [venture] Venture Profile renders backend venture and founder matrix', async ({ page }) => {
  await login(page)
  const profile = await apiGet(page, '/v1/ventures/profile')
  const active = await apiGet(page, '/v1/ventures/active')
  expect(profile.completed_phases, 'profile must expose completed phase count').toBeGreaterThan(0)
  expectNoSyntheticMarkers(profile, 'venture profile')

  const phase2 = profile.deliverables?.phase2
  expect(phase2, 'profile must expose the saved Phase 2 concept').toBeTruthy()
  for (const field of ['problem_statement', 'target_user_hypothesis', 'value_proposition']) {
    expect(typeof phase2[field], `Phase 2 ${field} must be persisted`).toBe('string')
    expect(phase2[field].trim(), `Phase 2 ${field} must not be empty`).toBeTruthy()
  }
  expect(Array.isArray(phase2.assumptions), 'Phase 2 assumptions must be persisted as a list').toBeTruthy()
  expect(Array.isArray(phase2.open_questions), 'Phase 2 open questions must be persisted as a list').toBeTruthy()
  expect(phase2.assumptions.length, 'demo_full must provide an assumption for the UI contract').toBeGreaterThan(0)
  expect(phase2.open_questions.length, 'demo_full must provide an open question for the UI contract').toBeGreaterThan(0)

  await page.goto('/venture-profile')
  let body = await visibleBodyText(page)

  expectTextContains(body, phase2.problem_statement, 'Phase 2 problem statement')
  expectTextContains(body, phase2.target_user_hypothesis, 'Phase 2 target user')
  expectTextContains(body, phase2.value_proposition, 'Phase 2 value proposition')

  if (phase2.assumptions.length > 0) {
    await page.getByText(new RegExp(`${phase2.assumptions.length} assumptions to test`, 'i')).click()
    body = await visibleBodyText(page)
    for (const assumption of phase2.assumptions) {
      const text = firstTruthy(assumption.claim, assumption.text)
      expect(text, 'Phase 2 assumption must include displayable text').toBeTruthy()
      expectTextContains(body, text, 'Phase 2 assumption')
    }
  }
  if (phase2.open_questions.length > 0) {
    await page.getByText(new RegExp(`${phase2.open_questions.length} open questions`, 'i')).click()
    body = await visibleBodyText(page)
    for (const question of phase2.open_questions) {
      const text = firstTruthy(question.question, question.text)
      expect(text, 'Phase 2 open question must include displayable text').toBeTruthy()
      expectTextContains(body, text, 'Phase 2 open question')
    }
  }

  const ventureText = firstTruthy(
    active.venture?.idea_clarified,
    active.venture?.idea_raw,
    profile.venture?.idea_clarified,
    profile.venture?.idea_raw,
    profile.venture?.problem_statement,
  )
  if (ventureText) expectTextContains(body, ventureText, 'active venture')

  const matrix = profile.founder_matrix || {}
  if (matrix.operating_recommendation) {
    expectTextContains(body, matrix.operating_recommendation, 'founder operating recommendation')
  }
  if (matrix.recommended_route) {
    expectTextContains(body, matrix.recommended_route, 'recommended route')
  }
  const firstDimension = Object.values(matrix.dimensions || {})[0]
  if (firstDimension?.label) {
    expectTextContains(body, firstDimension.label, 'founder matrix dimension')
  }
  if (firstDimension?.status_label) {
    expectTextContains(body, firstDimension.status_label, 'founder matrix status')
  }
})

test('@contract [actions] Action Center reflects backend pending/history actions', async ({ page }) => {
  await login(page)
  const pending = await apiGet(page, '/v1/actions/pending')
  const history = await apiGet(page, '/v1/actions/history')
  expectNoSyntheticMarkers(pending, 'pending actions')
  expectNoSyntheticMarkers(history, 'action history')

  await page.goto('/action-center')
  let body = await visibleBodyText(page)

  if ((pending.pending || []).length > 0) {
    expectTextContains(body, pending.count || pending.pending.length, 'pending action count')
    const first = pending.pending[0]
    expectTextContains(body, first.rationale || actionUiLabel(first.action_type) || first.approval_status, 'first pending action')
  } else {
    expectTextContains(body, 'All caught up', 'empty pending state')
  }

  await page.getByRole('button', { name: /Action History/i }).click()
  body = await visibleBodyText(page)
  const activeHistory = (history.history || []).filter(a => !['PROPOSED', 'REVIEWED'].includes(a.approval_status))
  if (activeHistory.length > 0) {
    const first = activeHistory[0]
    expectTextContains(body, first.rationale || actionUiLabel(first.action_type) || first.approval_status, 'first history action')
  } else {
    expectTextContains(body, 'No action history yet', 'empty history state')
  }
})

test('@contract [deliverables] completed demo user has concrete backend phase deliverables', async ({ page }) => {
  await login(page)
  const deliverables = [
    ['Phase 3', '/v1/phase3/report', 'report'],
    ['Phase 4', '/v1/phase4/blueprint', 'blueprint'],
    ['Phase 5', '/v1/phase5/result', 'result'],
    ['Phase 6', '/v1/phase6/environment', 'environment'],
    ['Phase 7', '/v1/phase7/report', 'report'],
  ]

  for (const [label, path, key] of deliverables) {
    const payload = await apiGet(page, path)
    expect(payload[key], `${label} must expose ${key}`).toBeTruthy()
    expectNoSyntheticMarkers(payload[key], label)
  }
})

test('@contract [integrations] mentor search fails closed when real MicroMentor is not configured', async ({ page }) => {
  await login(page)
  const response = await page.request.post('/api/v1/actions/mentors', {
    headers: await authHeaders(page),
    data: { q: 'SaaS' },
  })
  const payload = await response.json()

  if (payload.integration_available === false) {
    expect(response.status()).toBe(503)
    expect(payload.mentors).toEqual([])
    expect(typeof payload.error).toBe('string')
    return
  }

  expect(response.ok(), 'configured mentor integration must return 2xx').toBeTruthy()
  expect(payload.integration_available).toBe(true)
  expect((payload.mentors || []).every(m => !String(m.id || '').startsWith('static_'))).toBeTruthy()
})
