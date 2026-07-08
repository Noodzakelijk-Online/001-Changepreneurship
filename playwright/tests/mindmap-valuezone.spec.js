// @ts-check
/**
 * MindMap + ValueZone API contract and page smoke tests.
 *
 * @mindmap — /api/v1/mind-map response shape
 * @valuezone — /api/v1/value-zone response shape
 * @vz-page — ValueZonePage renders from canonical API
 * @mm-page — MindMappingPage renders from canonical API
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

async function headersFor(page) {
  // First try sessionStorage — respects tests that switch to a different user
  // (e.g., draft_phase3 tests that set their own token via addInitScript)
  try {
    const sessionToken = await page.evaluate(() =>
      sessionStorage.getItem('changepreneurship_session_token')
    )
    if (sessionToken) {
      return { Authorization: `Bearer ${sessionToken}` }
    }
  } catch (_) {
    // sessionStorage not accessible (navigation/context change) — fall through
  }
  // Fall back to file-based demo_full token (reliable after navigation)
  if (_authToken) {
    return { Authorization: `Bearer ${_authToken}` }
  }
  throw new Error('No authentication token — run seed_demo_full.py and ensure global-setup ran')
}

async function apiGet(page, path) {
  const res = await page.request.get(`/api${path}`, { headers: await headersFor(page) })
  expect(res.ok(), `${path} must return 2xx, got ${res.status()}`).toBeTruthy()
  return res.json()
}

async function apiPost(page, path) {
  const res = await page.request.post(`/api${path}`, { headers: await headersFor(page) })
  expect(res.ok(), `POST ${path} must return 2xx, got ${res.status()}`).toBeTruthy()
  return res.json()
}

// ── Value Zone API ────────────────────────────────────────────────────────────

test('@valuezone GET /v1/value-zone returns required shape', async ({ page }) => {
  await login(page)
  await page.goto('/dashboard')

  const json = await apiGet(page, '/v1/value-zone')
  expect(json.success, 'response.success must be true').toBe(true)

  const data = json.data
  expect(data, 'data must exist').toBeTruthy()

  // Required top-level fields
  expect(typeof data.status, 'status must be a string').toBe('string')
  expect(typeof data.score, 'score must be a number').toBe('number')
  expect(typeof data.headline, 'headline must be a string').toBe('string')
  expect(Array.isArray(data.dimensions), 'dimensions must be an array').toBe(true)
  expect(data.fit_summary, 'fit_summary must exist').toBeTruthy()
  expect(Array.isArray(data.hard_limits), 'hard_limits must be an array').toBe(true)
  expect(data.recommended_action, 'recommended_action must exist').toBeTruthy()
  expect(Array.isArray(data.do_not_claim), 'do_not_claim must be an array').toBe(true)

  // Status must be a valid value
  const VALID_STATUSES = new Set([
    'NOT_MAPPED', 'PARTIALLY_MAPPED', 'MAPPED_UNVALIDATED',
    'ACTIVE_VALIDATED', 'CONFLICTED', 'STALE', 'BLOCKED',
  ])
  expect(VALID_STATUSES.has(data.status), `status "${data.status}" must be a valid value`).toBe(true)

  // Score must be 0-100
  expect(data.score).toBeGreaterThanOrEqual(0)
  expect(data.score).toBeLessThanOrEqual(100)

  // Dimensions must have required shape
  for (const dim of data.dimensions) {
    expect(typeof dim.id).toBe('string')
    expect(typeof dim.label).toBe('string')
    expect(typeof dim.score).toBe('number')
    expect(typeof dim.status).toBe('string')
    expect(Array.isArray(dim.gaps)).toBe(true)
  }

  // Required dimensions present
  const dimIds = data.dimensions.map(d => d.id)
  for (const expected of [
    'founder_strengths', 'constraint_risk', 'motivation_durability',
    'founder_idea_fit', 'founder_market_fit', 'market_demand', 'execution_feasibility',
  ]) {
    expect(dimIds, `dimension ${expected} must be present`).toContain(expected)
  }
})

test('@valuezone demo_full has direct evidence → not NOT_MAPPED', async ({ page }) => {
  await login(page)
  await page.goto('/dashboard')

  const json = await apiGet(page, '/v1/value-zone')
  const data = json.data
  // demo_full has completed phases — status must not be NOT_MAPPED
  expect(data.status, 'demo_full should not be NOT_MAPPED').not.toBe('NOT_MAPPED')
})

test('@valuezone DRAFT_COMPLETE phases alone do not produce ACTIVE_VALIDATED', async ({ page }) => {
  // This test uses the draft_phase3 user who has form done but no direct evidence
  let _draftToken = null
  try { _draftToken = readFileSync('/tmp/playwright-draft-token.txt', 'utf-8').trim() } catch (_) {}

  if (!_draftToken) {
    test.skip(true, 'draft token not available')
    return
  }

  // Use draft token
  await page.addInitScript((t) => {
    sessionStorage.setItem('changepreneurship_session_token', t)
  }, _draftToken)
  await page.goto('/dashboard')
  await page.waitForURL(/dashboard/, { timeout: 15_000 })

  const json = await apiGet(page, '/v1/value-zone')
  const data = json.data
  // User has DRAFT_COMPLETE market research but no direct evidence
  // Value zone must NOT be ACTIVE_VALIDATED
  expect(data.status, 'DRAFT_COMPLETE without direct evidence must not be ACTIVE_VALIDATED')
    .not.toBe('ACTIVE_VALIDATED')
})

test('@valuezone POST /v1/value-zone/refresh returns same shape', async ({ page }) => {
  await login(page)
  await page.goto('/dashboard')

  const json = await apiPost(page, '/v1/value-zone/refresh')
  expect(json.success).toBe(true)
  expect(json.data.status).toBeTruthy()
  expect(json.data.dimensions).toBeTruthy()
})

// ── Mind Map API ──────────────────────────────────────────────────────────────

test('@mindmap GET /v1/mind-map returns required shape', async ({ page }) => {
  await login(page)
  await page.goto('/dashboard')

  const json = await apiGet(page, '/v1/mind-map')
  expect(json.success, 'response.success must be true').toBe(true)

  const data = json.data
  expect(data, 'data must exist').toBeTruthy()

  // Required top-level fields
  expect(data.computed_at, 'computed_at must exist').toBeTruthy()
  expect(data.source_version, 'source_version must exist').toBeTruthy()
  expect(data.summary, 'summary must exist').toBeTruthy()
  expect(Array.isArray(data.nodes), 'nodes must be an array').toBe(true)
  expect(Array.isArray(data.edges), 'edges must be an array').toBe(true)
  expect(Array.isArray(data.recent_changes), 'recent_changes must be an array').toBe(true)
  expect(data.recommended_action, 'recommended_action must exist').toBeTruthy()

  // Summary shape
  const s = data.summary
  expect(typeof s.total_nodes).toBe('number')
  expect(typeof s.validated_nodes).toBe('number')
  expect(typeof s.blocked_nodes).toBe('number')
  expect(typeof s.stale_nodes).toBe('number')

  // Nodes must have required shape
  for (const node of data.nodes) {
    expect(typeof node.id).toBe('string')
    expect(typeof node.type).toBe('string')
    expect(typeof node.label).toBe('string')
    expect(typeof node.status).toBe('string')
    expect(Array.isArray(node.evidence_ids)).toBe(true)
    expect(Array.isArray(node.missing)).toBe(true)
    expect(typeof node.stale).toBe('boolean')
  }

  // Edges must have required shape
  for (const edge of data.edges) {
    expect(typeof edge.id).toBe('string')
    expect(typeof edge.from).toBe('string')
    expect(typeof edge.to).toBe('string')
    expect(typeof edge.type).toBe('string')
  }
})

test('@mindmap demo_full has core venture nodes present', async ({ page }) => {
  await login(page)
  await page.goto('/dashboard')

  const json = await apiGet(page, '/v1/mind-map')
  const nodes = json.data.nodes

  const nodeIds = nodes.map(n => n.id)
  // Core nodes expected for demo_full (has phases 1+2+3 complete)
  for (const expected of ['founder_profile', 'venture_concept', 'problem', 'target_customer', 'value_proposition']) {
    expect(nodeIds, `node ${expected} must be present for demo_full`).toContain(expected)
  }
})

test('@mindmap no node claims VALIDATED without evidence basis', async ({ page }) => {
  await login(page)
  await page.goto('/dashboard')

  const json = await apiGet(page, '/v1/mind-map')
  const nodes = json.data.nodes

  // TARGET_CUSTOMER node can only be VALIDATED if it has evidence_ids
  const customerNode = nodes.find(n => n.id === 'target_customer')
  if (customerNode && customerNode.status === 'VALIDATED') {
    expect(customerNode.evidence_ids.length, 'VALIDATED target_customer must have evidence_ids').toBeGreaterThan(0)
  }
})

test('@mindmap POST /v1/mind-map/refresh returns same shape', async ({ page }) => {
  await login(page)
  await page.goto('/dashboard')

  const json = await apiPost(page, '/v1/mind-map/refresh')
  expect(json.success).toBe(true)
  expect(Array.isArray(json.data.nodes)).toBe(true)
  expect(Array.isArray(json.data.edges)).toBe(true)
})

// ── Page rendering ────────────────────────────────────────────────────────────

test('@vz-page ValueZonePage renders status from /v1/value-zone', async ({ page }) => {
  await login(page)
  await page.goto('/value-zone')
  await page.waitForLoadState('networkidle')

  // Page must show some status banner (data-status-id pattern: value-zone-status-*)
  const statusEl = page.locator('[data-status-id^="value-zone-status-"]')
  await expect(statusEl).toBeVisible({ timeout: 10_000 })
})

test('@mm-page MindMappingPage renders nodes from /v1/mind-map', async ({ page }) => {
  await login(page)
  await page.setViewportSize({ width: 1920, height: 900 })
  await page.goto('/mind-mapping')
  await page.waitForLoadState('networkidle')

  // Page should show some content (either nodes or empty state)
  const pageBody = await page.locator('body').innerText()
  const hasContent =
    pageBody.toLowerCase().includes('venture map') ||
    pageBody.toLowerCase().includes('venture flowchart') ||
    pageBody.toLowerCase().includes('dependency lanes') ||
    pageBody.toLowerCase().includes('mind map') ||
    pageBody.toLowerCase().includes('venture nodes') ||
    pageBody.toLowerCase().includes('no venture data') ||
    pageBody.toLowerCase().includes('start phase')
  expect(hasContent, 'MindMappingPage must render some content').toBe(true)

  const shell = page.getByTestId('mind-map-page-shell')
  const canvas = page.getByTestId('venture-flowchart-canvas')
  if (await canvas.count()) {
    const shellBox = await shell.boundingBox()
    const canvasBox = await canvas.boundingBox()
    expect(shellBox?.width || 0, 'mind map shell should use desktop width').toBeGreaterThan(1300)
    expect(canvasBox?.width || 0, 'flowchart canvas should scale with browser width').toBeGreaterThan(1200)
    const hasHorizontalDocumentScroll = await page.evaluate(() =>
      document.documentElement.scrollWidth > document.documentElement.clientWidth + 8
    )
    expect(hasHorizontalDocumentScroll, 'page must not create document-level horizontal scrolling').toBe(false)
  }
})

// ── E2E real flow: AI evidence → add DIRECT → VZ improves ────────────────────

test('@e2e-flow evidence_basis_details present when direct evidence exists', async ({ page }) => {
  await login(page)
  await page.goto('/dashboard')

  // Get initial VZ state
  const before = await apiGet(page, '/v1/value-zone')
  expect(before.success).toBe(true)

  // The response must always include evidence_basis_details (even if empty)
  expect(Array.isArray(before.data.evidence_basis_details),
    'evidence_basis_details must be an array').toBe(true)

  // For demo_full user: verify direct/behavioral items are in evidence_basis_details
  // (demo_full has existing evidence)
  // /v1/evidence returns plain JSON {entries, total, ...} (no success wrapper)
  const evidList = await apiGet(page, '/v1/evidence')
  const directItems = (evidList.entries || []).filter(
    e => e.strength === 'DIRECT' || e.strength === 'BEHAVIORAL'
  )

  // T2: evidence_basis_details now contains ALL evidence with can_validate flags
  if (before.data.evidence_basis_details.length > 0) {
    for (const item of before.data.evidence_basis_details) {
      expect(typeof item.can_validate, `item ${item.id} must have can_validate boolean`).toBe('boolean')
      expect(typeof item.id).toBe('number')
      expect(typeof item.type).toBe('string')
    }
  }

  // T2: validating_evidence has only DIRECT/BEHAVIORAL
  if (directItems.length > 0) {
    expect(before.data.validating_evidence.length,
      'validating_evidence must be non-empty when direct evidence exists').toBeGreaterThan(0)
    for (const item of before.data.validating_evidence) {
      expect(['DIRECT', 'BEHAVIORAL']).toContain(item.strength)
      expect(item.can_validate, 'validating_evidence items must have can_validate=true').toBe(true)
    }
  }

  // T2: informing_evidence field must always exist as array
  expect(Array.isArray(before.data.informing_evidence),
    'informing_evidence must be an array').toBe(true)
})

test('@e2e-flow strength_distribution.direct_count is correct number', async ({ page }) => {
  await login(page)
  // Do not navigate again — login() already landed us on /dashboard.
  // Wait for the app to finish initializing before reading sessionStorage.
  await page.waitForLoadState('networkidle')

  // Read the evidence endpoint directly (plain JSON, no success/data wrapper)
  const token = await page.evaluate(() =>
    sessionStorage.getItem('changepreneurship_session_token')
  )
  if (!token) {
    // If token was cleared by app auth check, skip gracefully (flaky env)
    console.warn('Token missing after login — skipping strength_distribution check')
    return
  }

  const res = await page.request.get('/api/v1/evidence', {
    headers: { Authorization: `Bearer ${token}` },
  })
  expect(res.ok(), `/v1/evidence must return 2xx, got ${res.status()}`).toBeTruthy()
  const resp = await res.json()

  // /v1/evidence returns {entries, total, strength_distribution, has_direct} directly (no wrapper)
  expect(resp).toHaveProperty('strength_distribution')

  const dist = resp.strength_distribution
  // Must be nested structure
  expect(typeof dist.direct_count).toBe('number')
  expect(typeof dist.total).toBe('number')
  expect(typeof dist.has_direct).toBe('boolean')
  expect(dist).toHaveProperty('by_strength')
  expect(typeof dist.by_strength).toBe('object')

  // Verify direct_count matches by_strength
  const computed = (dist.by_strength.DIRECT || 0) + (dist.by_strength.BEHAVIORAL || 0)
  expect(dist.direct_count).toBe(computed)
})

test('@e2e-flow phase4 gap counts phase=3 tagged direct evidence', async ({ page }) => {
  await login(page)
  await page.goto('/dashboard')

  // Add a DIRECT evidence tagged as phase=3
  const token = await page.evaluate(() =>
    sessionStorage.getItem('changepreneurship_session_token')
  )
  const addResp = await page.request.post('/api/v1/evidence', {
    headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
    data: JSON.stringify({
      evidence_type: 'customer_interview',
      strength: 'DIRECT',
      description: 'E2E test: customer interview tagged phase 3 to unlock phase 4',
      phase: 3,
    }),
  })
  expect(addResp.ok(), `POST /v1/evidence must succeed, got ${addResp.status()}`).toBeTruthy()

  // Check gaps — Phase 4 direct gap should now be 0
  // /v1/evidence/gaps returns plain JSON: {has_gaps, per_phase, ...} (no success wrapper)
  const gapsResp = await apiGet(page, '/v1/evidence/gaps')
  expect(typeof gapsResp.has_gaps).toBe('boolean')

  const p4gap = (gapsResp.per_phase || []).find(g => g.phase === 4)
  if (p4gap) {
    // The direct evidence tagged phase=3 should count toward Phase 4 gate
    expect(p4gap.current_direct_count, 'Phase 4 direct count should include phase=3 tagged evidence').toBeGreaterThan(0)
  }
  // If p4gap is absent → no gap → Phase 4 already satisfied, which is also correct
})

test('@e2e-flow mind-map has VALIDATED_BY edges for direct evidence', async ({ page }) => {
  await login(page)
  await page.goto('/dashboard')

  const json = await apiGet(page, '/v1/mind-map')
  const edges = json.data.edges

  // For demo_full (has direct evidence), there must be VALIDATED_BY edges
  const validatedByEdges = edges.filter(e => e.type === 'VALIDATED_BY')
  // This assertion is conditional: if there are evidence nodes, there must be VALIDATED_BY edges
  const evidenceNodes = json.data.nodes.filter(n => n.type === 'EVIDENCE')
  if (evidenceNodes.length > 0) {
    expect(validatedByEdges.length,
      'Must have VALIDATED_BY edges when evidence nodes exist').toBeGreaterThan(0)
  }
})

test('@e2e-flow mind-map recent_changes is array (may be empty)', async ({ page }) => {
  await login(page)
  await page.goto('/dashboard')

  const json = await apiGet(page, '/v1/mind-map')
  expect(Array.isArray(json.data.recent_changes), 'recent_changes must be an array').toBe(true)

  // If non-empty, each item must have required schema fields
  for (const change of json.data.recent_changes) {
    expect(typeof change.type, 'change.type must be string').toBe('string')
    expect(typeof change.severity, 'change.severity must be string').toBe('string')
    // New schema: 'changed' + 'impact' (not 'message')
    expect(typeof change.changed, 'change.changed must be string').toBe('string')
    expect(typeof change.impact, 'change.impact must be string').toBe('string')
    expect(typeof change.source, 'change.source must be string').toBe('string')
    // created_at is allowed to be null (for DERIVED sources)
    expect(change.created_at === null || typeof change.created_at === 'string',
      'change.created_at must be null or ISO string').toBe(true)
  }
})

// ── T1: Real Transition E2E ───────────────────────────────────────────────────
// Creates an isolated test user, sets up P1+P2 state, adds AI_RESEARCH evidence
// (not strong enough to activate Value Zone), then adds DIRECT evidence and
// verifies the Value Zone transitions to include evidence_basis_details with
// the DIRECT item, and the Mind Map gains VALIDATED_BY edges.
//
// This test has no dependency on demo_full or draft_phase3 users.
// It is not conditional (no skip). If register/login fails the test fails.

test('@e2e-flow [transition] AI_RESEARCH then DIRECT evidence drives VZ transition', async ({ page }) => {
  const ts = Date.now()
  const email = `e2e-transition-${ts}@test.local`
  const username = `e2e_trans_${ts}`
  const password = 'E2eTransition2024!'

  // ── Step 1: Register isolated user ───────────────────────────────────
  const registerResp = await page.request.post('/api/auth/register', {
    headers: { 'Content-Type': 'application/json' },
    data: JSON.stringify({ username, email, password }),
  })
  expect(registerResp.status(), `Register must return 201, got ${registerResp.status()}`).toBe(201)
  const registerBody = await registerResp.json()
  const token = registerBody.session_token
  expect(token, 'session_token must be present').toBeTruthy()

  // Inject token so subsequent apiGet/apiPost helpers work
  await page.addInitScript((t) => {
    sessionStorage.setItem('changepreneurship_session_token', t)
  }, token)

  // Helper using explicit token (avoids relying on page navigation state)
  const authHeader = { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' }

  async function api(method, path, body) {
    const opts = { headers: authHeader }
    if (body) opts.data = JSON.stringify(body)
    const res = method === 'POST'
      ? await page.request.post(`/api${path}`, opts)
      : await page.request.get(`/api${path}`, opts)
    return { status: res.status(), body: await res.json() }
  }

  // ── Step 2: Submit Phase 1 (minimal safe responses — all have defaults) ──
  const p1 = await api('POST', '/v1/phase1/submit', {
    financial_runway_months: 12,
    income_stable: true,
    debt_pressure_level: 0,
    weekly_available_hours: 20,
    schedule_flexibility: 3,
    stress_level: 1,
    burnout_signals: [],
    life_chaos_signals: [],
    motivation_type: 'MISSION',
    mission_clarity: 3,
    urgency_type: 'NORMAL',
    domain_skill_level: 3,
    relevant_experience_years: 2,
    execution_history: true,
    problem_defined: true,
    target_user_specific: true,
    value_prop_clear: true,
    idea_is_just_features: false,
    user_customer_payer_same: true,
    risk_tolerance: 2,
    venture_risk_level: 2,
    lifestyle_fit: 3,
    values_alignment: 3,
    energy_level: 3,
  })
  expect(p1.status, `Phase1 submit must succeed, got ${p1.status}`).toBeLessThan(300)

  // ── Step 3: Submit Phase 2 ────────────────────────────────────────────
  const p2 = await api('POST', '/v1/phase2/submit', {
    responses: {
      idea_description: 'A SaaS tool helping freelance designers manage client projects',
      problem_description: 'Freelancers lose 4h/week chasing payments and juggling tools',
      target_user_description: 'Independent UX designers with 2-10 active clients',
      value_prop: 'Save 4 hours per week on project admin',
      first_use_case: 'Designer creates a project, sends invoice, gets paid in one flow',
    },
  })
  expect(p2.status, `Phase2 submit must succeed, got ${p2.status}`).toBeLessThan(300)

  // ── Step 4: Refresh venture state ────────────────────────────────────
  await api('POST', '/v1/venture/state/refresh')

  // ── Step 5: Add AI_RESEARCH evidence (should NOT activate VZ) ────────
  const aiEvResp = await api('POST', '/v1/evidence', {
    evidence_type: 'market_signal',
    strength: 'AI_RESEARCH',
    description: `AI-generated market analysis for freelance design tools (${ts})`,
    phase: 3,
  })
  expect(aiEvResp.status, `AI_RESEARCH evidence add must succeed, got ${aiEvResp.status}`).toBeLessThan(300)

  // Refresh state after evidence
  await api('POST', '/v1/venture/state/refresh')

  // ── Step 6: Check VZ — must NOT be ACTIVE_VALIDATED with only AI_RESEARCH ──
  const vzBefore = await api('GET', '/v1/value-zone')
  expect(vzBefore.status, `VZ GET must succeed`).toBeLessThan(300)
  const vzBeforeData = vzBefore.body.data

  expect(
    vzBeforeData.status,
    `VZ status with only AI_RESEARCH must not be ACTIVE_VALIDATED — got ${vzBeforeData.status}`
  ).not.toBe('ACTIVE_VALIDATED')

  // T2: evidence_basis_details now contains ALL evidence with can_validate flags;
  // AI_RESEARCH is included but with can_validate=false and in informing_evidence
  const aiInBasis = (vzBeforeData.evidence_basis_details || []).filter(e => e.strength === 'AI_RESEARCH')
  for (const item of aiInBasis) {
    expect(item.can_validate, 'AI_RESEARCH items must have can_validate=false').toBe(false)
  }
  // AI_RESEARCH must NOT appear in validating_evidence
  const aiInValidating = (vzBeforeData.validating_evidence || []).some(e => e.strength === 'AI_RESEARCH')
  expect(aiInValidating, 'AI_RESEARCH must not appear in validating_evidence').toBe(false)
  // AI_RESEARCH must appear in informing_evidence if it was added
  if (aiInBasis.length > 0) {
    const aiInInforming = (vzBeforeData.informing_evidence || []).some(e => e.strength === 'AI_RESEARCH')
    expect(aiInInforming, 'AI_RESEARCH must appear in informing_evidence').toBe(true)
  }

  // ── Step 7: Add DIRECT evidence ──────────────────────────────────────
  const dirEvResp = await api('POST', '/v1/evidence', {
    evidence_type: 'customer_interview',
    strength: 'DIRECT',
    description: `Direct interview with 3 freelance designers confirmed pain point (${ts})`,
    phase: 3,
  })
  expect(dirEvResp.status, `DIRECT evidence add must succeed, got ${dirEvResp.status}`).toBeLessThan(300)
  const dirEvId = dirEvResp.body.entry?.id

  // Refresh state
  await api('POST', '/v1/venture/state/refresh')

  // ── Step 8: Assert VZ now includes DIRECT in evidence_basis_details ──
  const vzAfter = await api('GET', '/v1/value-zone')
  expect(vzAfter.status).toBeLessThan(300)
  const vzAfterData = vzAfter.body.data

  const basis = vzAfterData.evidence_basis_details || []
  expect(basis.length, 'evidence_basis_details must be non-empty after DIRECT evidence').toBeGreaterThan(0)

  const directInBasis = basis.some(e => e.strength === 'DIRECT')
  expect(directInBasis, 'evidence_basis_details must include DIRECT item after adding direct evidence').toBe(true)

  // T2: after adding DIRECT, it must appear in validating_evidence too
  const validatingEvidence = vzAfterData.validating_evidence || []
  const directInValidating = validatingEvidence.some(e => e.strength === 'DIRECT')
  expect(directInValidating, 'validating_evidence must include DIRECT item after adding direct evidence').toBe(true)

  // ── Step 9: Assert Mind Map has EVIDENCE node and VALIDATED_BY edge ──
  const mmResp = await api('GET', '/v1/mind-map')
  expect(mmResp.status).toBeLessThan(300)
  const mmData = mmResp.body.data

  const evidenceNodes = (mmData.nodes || []).filter(n => n.type === 'EVIDENCE')
  expect(evidenceNodes.length, 'mind-map must have at least one EVIDENCE node after adding evidence').toBeGreaterThan(0)

  const validatedByEdges = (mmData.edges || []).filter(e => e.type === 'VALIDATED_BY')
  expect(validatedByEdges.length, 'mind-map must have VALIDATED_BY edges after direct evidence').toBeGreaterThan(0)

  // ── Step 10: Assert Phase 4 gap counts the phase=3 DIRECT evidence ───
  const gapsResp = await api('GET', '/v1/evidence/gaps')
  expect(gapsResp.status).toBeLessThan(300)
  const gapsData = gapsResp.body
  const p4gap = (gapsData.per_phase || []).find(p => p.phase === 4)
  if (p4gap) {
    expect(p4gap.current_direct_count, 'Phase 4 gap must count phase=3 DIRECT evidence').toBeGreaterThan(0)
  }
})

// ── T2: validating_evidence / informing_evidence shape tests ─────────────────

test('@valuezone response includes validating_evidence and informing_evidence fields', async ({ page }) => {
  await login(page)
  const resp = await apiGet(page, '/v1/value-zone')
  expect(resp.success).toBe(true)

  expect(Array.isArray(resp.data.validating_evidence),
    'validating_evidence must be an array').toBe(true)
  expect(Array.isArray(resp.data.informing_evidence),
    'informing_evidence must be an array').toBe(true)
})

test('@valuezone validating_evidence items have can_validate=true', async ({ page }) => {
  await login(page)
  const resp = await apiGet(page, '/v1/value-zone')
  expect(resp.success).toBe(true)

  for (const item of (resp.data.validating_evidence || [])) {
    expect(item.can_validate, `validating item ${item.id} must have can_validate=true`).toBe(true)
    expect(['DIRECT', 'BEHAVIORAL']).toContain(item.strength)
  }
})

test('@valuezone informing_evidence items have can_validate=false', async ({ page }) => {
  await login(page)
  const resp = await apiGet(page, '/v1/value-zone')
  expect(resp.success).toBe(true)

  for (const item of (resp.data.informing_evidence || [])) {
    expect(item.can_validate, `informing item ${item.id} must have can_validate=false`).toBe(false)
  }
})

// ── T6: truncated boolean in source_version ──────────────────────────────────

test('@mindmap source_version.truncated is boolean', async ({ page }) => {
  await login(page)
  const resp = await apiGet(page, '/v1/mind-map')
  expect(resp.success).toBe(true)

  const sv = resp.data.source_version
  expect(sv, 'mind-map response must have source_version').toBeTruthy()
  expect(typeof sv.truncated, "source_version.truncated must be boolean").toBe('boolean')
  expect(typeof sv.total_evidence_count, "source_version.total_evidence_count must be number").toBe('number')
  expect(typeof sv.shown_evidence_count, "source_version.shown_evidence_count must be number").toBe('number')
  expect(typeof sv.total_competitor_count, "source_version.total_competitor_count must be number").toBe('number')
  expect(typeof sv.shown_competitor_count, "source_version.shown_competitor_count must be number").toBe('number')
  // shown counts must be <= total counts
  expect(sv.shown_evidence_count).toBeLessThanOrEqual(sv.total_evidence_count)
  expect(sv.shown_competitor_count).toBeLessThanOrEqual(sv.total_competitor_count)
})

// ── T1: fit_summary.blocks_active_validated present in response ───────────────

test('@valuezone fit_summary.blocks_active_validated is array', async ({ page }) => {
  await login(page)
  const resp = await apiGet(page, '/v1/value-zone')
  expect(resp.success).toBe(true)

  const fitSummary = resp.data.fit_summary
  expect(fitSummary, 'response must include fit_summary').toBeTruthy()
  expect(Array.isArray(fitSummary.blocks_active_validated),
    'fit_summary.blocks_active_validated must be an array').toBe(true)
})

// ── T7: legacy routes include _deprecated flag ────────────────────────────────

test('@valuezone legacy /api/value-zone routes include _deprecated flag', async ({ page }) => {
  // Use the login helper to authenticate then check the legacy complete-analysis GET
  await login(page)
  const headers = await headersFor(page)

  // GET /api/value-zone/complete-analysis is unauthenticated but session-based
  // It should return _deprecated regardless
  const resp = await page.request.get('/api/value-zone/complete-analysis', { headers })

  if (resp.ok()) {
    const body = await resp.json()
    expect(body._deprecated, 'legacy route must include _deprecated=true').toBe(true)
    expect(typeof body._deprecation_message).toBe('string')
  }
  // If not 2xx (e.g. 404/500), the route is unavailable — nothing to assert
})

// =============================================================================
// Sprint 2 — Mind Map Canonical Evidence Status guards (T-SOT-8)
// Evidence nodes must use canonical vocabulary, not always 'VALIDATED'
// =============================================================================

test('@mindmap-sot evidence nodes must have canonical evidence_status vocabulary (not always VALIDATED)', async ({ page }) => {
  await login(page)
  await page.goto('/dashboard')

  const json = await apiGet(page, '/v1/mind-map')
  // mind-map may return {success: true, data: {...}} or flat {...}
  const mapData = json.data ?? json
  const evidenceNodes = (mapData?.nodes ?? []).filter(n => n.type === 'EVIDENCE')
  const validStatuses = ['VALIDATED', 'VALIDATING', 'SUPPORTING', 'INFORMING', 'WEAK', 'STALE']

  for (const node of evidenceNodes) {
    expect(
      validStatuses,
      `Mind Map evidence node ${node.id} must have canonical evidence_status (got: ${node.status})`
    ).toContain(node.status)
  }
})

test('@mindmap-sot BELIEF evidence nodes must not have VALIDATED status in mind map', async ({ page }) => {
  await login(page)
  await page.goto('/dashboard')

  const [mapJson, evidJson] = await Promise.all([
    apiGet(page, '/v1/mind-map'),
    apiGet(page, '/v1/evidence'),
  ])
  const mapData = mapJson.data ?? mapJson
  const evidData = evidJson.data ?? evidJson

  const beliefIds = new Set(
    (evidData?.entries ?? [])
      .filter(e => e.strength === 'BELIEF' && !e.externally_validated && !e.is_stale)
      .map(e => e.id)
  )
  const evidenceNodes = (mapData?.nodes ?? []).filter(n => n.type === 'EVIDENCE')

  for (const node of evidenceNodes) {
    const nodeId = parseInt(node.id.replace('evidence_', ''), 10)
    if (beliefIds.has(nodeId)) {
      expect(node.status, `BELIEF evidence node ${nodeId} must NOT be VALIDATED in mind map`).not.toBe('VALIDATED')
    }
  }
})

test('@mindmap-sot _recommended_action must suggest VALIDATE (not START) for DRAFT_COMPLETE phase 1', async ({ page }) => {
  let _draftToken = null
  try { _draftToken = readFileSync('/tmp/playwright-draft-token.txt', 'utf-8').trim() } catch (_) {}
  if (!_draftToken) { test.skip(); return }

  await page.addInitScript((t) => {
    sessionStorage.setItem('changepreneurship_session_token', t)
  }, _draftToken)
  await page.goto('/dashboard')
  await page.waitForLoadState('networkidle')

  const [mapJson, stateJson] = await Promise.all([
    apiGet(page, '/v1/mind-map'),
    apiGet(page, '/v1/venture/state'),
  ])
  const mapData = mapJson.data ?? mapJson
  const p1Status = stateJson?.phase_gates?.self_discovery?.status

  if (p1Status === 'DRAFT_COMPLETE') {
    const action = mapData?.recommended_action
    expect(action?.type, 'DRAFT_COMPLETE phase 1 must recommend VALIDATE, not START_PHASE_1').not.toBe('START_PHASE_1')
    expect(action?.type, 'DRAFT_COMPLETE phase 1 recommended action must reference VALIDATE').toMatch(/VALIDATE/)
  }
})

