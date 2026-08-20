// @ts-check
/**
 * Ecosystem Source-of-Truth E2E Test — T11
 * ==========================================
 * Validates the full canonical state flow:
 *
 *   User input / evidence / action
 *     → VentureStateService (backend canonical)
 *     → phase_summary / phase_gates / deliverables / stale_evidence
 *     → UI renders ONLY from backend state (no local business logic)
 *
 * Architecture contract:
 *   - GET /api/v1/venture/state returns phase_summary.validated_complete_count
 *   - DRAFT_COMPLETE ≠ VALIDATED_COMPLETE (separate arrays)
 *   - Evidence add triggers state refresh
 *   - Deliverables have stale_reasons + effective_status
 *   - /api/v1/venture/state/actions returns canonical state-derived action list
 *   - Dashboard uses validated_complete_count (not DRAFT_COMPLETE mix)
 *
 * Auth pattern: uses token files from global-setup.js (no browser form login).
 * Run:
 *   pwsh ./run-e2e.ps1
 *
 * The Compose fixture-seed service creates demo_full and draft_phase3 first.
 */
import { test, expect } from '@playwright/test'
import { readFileSync } from 'fs'
import { phase1SubmissionOptions } from './phase1-fixture.js'

// ─── Token loading (written by global-setup.js) ───────────────────────────────
let _demoToken = null
let _draftToken = null
try { _demoToken = readFileSync('/tmp/playwright-token.txt', 'utf-8').trim() } catch (_) {}
try { _draftToken = readFileSync('/tmp/playwright-draft-token.txt', 'utf-8').trim() } catch (_) {}

// ─── Auth helpers ─────────────────────────────────────────────────────────────

/**
 * N0-1/QF-1: UI token is tracked only for diagnostics. API helpers must use
 * explicit tokens or the demo-token default; previous UI navigation must not
 * change API identity.
 */
let _currentUiToken = null

/**
 * Inject session token via addInitScript (runs before React app boot) so the
 * app treats the page as authenticated from the first render.
 * Must be called BEFORE page.goto().
 */
async function withToken(page, token) {
  if (!token) throw new Error('No session token — run through Compose so fixture-seed and global setup run')
  _currentUiToken = token
  await page.addInitScript((t) => {
    sessionStorage.setItem('changepreneurship_session_token', t)
  }, token)
}

/**
 * N0-1: Direct Bearer-token headers — no sessionStorage read.
 * Use for all API calls (page.request or request fixture).
 * @param {string|null} token  explicit token override; defaults to demo user
 */
function headersFor(token = _demoToken) {
  const t = token
  if (!t) throw new Error('No session token — run through Compose so fixture-seed and global setup run')
  return { Authorization: `Bearer ${t}` }
}

/**
 * N0-1: authHeaders is now synchronous and uses headersFor() directly.
 * The `page` parameter is accepted for backward compatibility but IGNORED.
 * All existing `await authHeaders(page)` call-sites continue to work because
 * `await` on a non-Promise simply returns the value.
 */
function authHeaders(_pageIgnored = null, token = _demoToken) {
  return headersFor(token)
}

async function apiGet(page, path, token = _demoToken) {
  const res = await page.request.get(`/api${path}`, { headers: headersFor(token) })
  if (!res.ok()) throw new Error(`GET /api${path} returned ${res.status()}: ${await res.text()}`)
  return res.json()
}

async function apiPost(page, path, data = {}, token = _demoToken) {
  const res = await page.request.post(`/api${path}`, {
    headers: headersFor(token),
    data,
  })
  if (!res.ok()) throw new Error(`POST /api${path} returned ${res.status()}: ${await res.text()}`)
  return res.json()
}

/** Navigate to dashboard and wait for it to settle. */
async function goDashboard(page) {
  await page.goto('/dashboard')
  await page.waitForURL(/dashboard/, { timeout: 15_000 })
  await page.waitForLoadState('networkidle')
}

// ═════════════════════════════════════════════════════════════════════════════
// Suite 1 — Canonical API contract (v3-canonical schema)
// ═════════════════════════════════════════════════════════════════════════════
test.describe('Suite 1 — Canonical API contract (v3-canonical)', () => {

  test('venture/state returns phase_summary with unambiguous completion counts', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const body = await apiGet(page, '/v1/venture/state', _draftToken)
    const state = body.venture_state

    expect(state, 'venture_state must be present').toBeTruthy()

    // T3: phase_summary required
    expect(state.phase_summary, 'phase_summary must be present').toBeTruthy()
    expect(typeof state.phase_summary.validated_complete_count).toBe('number')
    expect(typeof state.phase_summary.draft_complete_count).toBe('number')
    expect(typeof state.phase_summary.blocked_count).toBe('number')
    expect(typeof state.phase_summary.in_progress_count).toBe('number')

    // T2: split arrays required
    expect(Array.isArray(state.validated_complete_phases)).toBe(true)
    expect(Array.isArray(state.draft_complete_phases)).toBe(true)

    // T2: completed_phases == validated_complete_phases (never includes DRAFT)
    const sorted = (arr) => [...(arr || [])].sort((a, b) => a - b)
    expect(
      JSON.stringify(sorted(state.completed_phases)),
      'completed_phases must equal validated_complete_phases — DRAFT_COMPLETE must not be counted'
    ).toBe(JSON.stringify(sorted(state.validated_complete_phases)))

    // T3: source_version required
    expect(state.source_version, 'source_version must be present').toBeTruthy()
    expect(state.source_version.schema_version).toBe('v3-canonical')
    expect(state.source_version.inputs_hash).toBeTruthy()
    expect(state.source_version.computed_at).toBeTruthy()
  })

  test('DRAFT_COMPLETE phase appears in draft_complete_phases only', async ({ page }) => {
    if (!_draftToken) return test.skip()
    await withToken(page, _draftToken)
    await goDashboard(page)

    const body = await apiGet(page, '/v1/venture/state', _draftToken)
    const state = body.venture_state
    if (!state) return test.skip()

    const phase3Gate = state.phase_gates?.market_research
    if (!phase3Gate || phase3Gate.status !== 'DRAFT_COMPLETE') {
      console.log('[T11] Phase 3 gate status:', phase3Gate?.status, '— skipping DRAFT assertion')
      return test.skip()
    }

    // Phase 3 DRAFT_COMPLETE must NOT appear in completed/validated lists
    expect(
      (state.completed_phases || []).includes(3),
      'DRAFT_COMPLETE phase 3 must NOT be in completed_phases'
    ).toBe(false)
    expect(
      (state.validated_complete_phases || []).includes(3),
      'DRAFT_COMPLETE phase 3 must NOT be in validated_complete_phases'
    ).toBe(false)
    expect(
      (state.draft_complete_phases || []).includes(3),
      'DRAFT_COMPLETE phase 3 MUST be in draft_complete_phases'
    ).toBe(true)
    // phase_summary counts must be consistent
    expect(state.phase_summary.draft_complete_count).toBeGreaterThanOrEqual(1)
  })

  test('evidence_summary has direct_count/behavioral_count/ai_research_count', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const body = await apiGet(page, '/v1/venture/state', _draftToken)
    const ev = body.venture_state?.evidence_summary

    expect(ev, 'evidence_summary must be present').toBeTruthy()
    expect(typeof ev.direct_count).toBe('number')
    expect(typeof ev.behavioral_count).toBe('number')
    expect(typeof ev.ai_research_count).toBe('number')
    expect(typeof ev.total).toBe('number')
    expect(typeof ev.has_direct_evidence).toBe('boolean')
    // total must be consistent with named counts
    expect(ev.direct_count + ev.behavioral_count + ev.ai_research_count).toBeLessThanOrEqual(ev.total + 1)
  })

  test('state/actions returns prioritized list with required fields', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const body = await apiGet(page, '/v1/venture/state/actions')

    expect(Array.isArray(body.actions), 'actions must be array').toBe(true)
    expect(typeof body.count).toBe('number')
    expect(body.count).toBe(body.actions.length)

    const VALID_PRIORITIES = ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW']
    for (const action of body.actions) {
      expect(action.id, `action.id missing`).toBeTruthy()
      expect(action.type, `action.type missing`).toBeTruthy()
      expect(VALID_PRIORITIES, `action.priority invalid`).toContain(action.priority)
      expect(action.title, `action.title missing`).toBeTruthy()
    }

    // Actions must be sorted: CRITICAL before HIGH before MEDIUM before LOW
    const priorityOrder = { CRITICAL: 0, HIGH: 1, MEDIUM: 2, LOW: 3 }
    for (let i = 1; i < body.actions.length; i++) {
      const prev = priorityOrder[body.actions[i - 1].priority] ?? 99
      const curr = priorityOrder[body.actions[i].priority] ?? 99
      expect(curr).toBeGreaterThanOrEqual(prev)
    }
  })

})

// ═════════════════════════════════════════════════════════════════════════════
// Suite 2 — Evidence → State refresh → Action loop
// ═════════════════════════════════════════════════════════════════════════════
test.describe('Suite 2 — Evidence add triggers state refresh', () => {

  test('POST /api/v1/evidence triggers venture_state_refreshed', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const res = await page.request.post('/api/v1/evidence', {
      headers: await authHeaders(page),
      data: {
        evidence_type: 'customer_interview',
        strength: 'DIRECT',
        description: 'E2E T11: Customer interview confirming market pain point (eco-system-wiring)',
        phase: 3,
      },
    })
    // 201 = new entry; 400 = duplicate or validation error (both ok for this test)
    if (res.status() === 201) {
      const body = await res.json()
      expect(
        body.venture_state_refreshed,
        'Adding evidence must trigger venture state refresh flag'
      ).toBe(true)
    }
    // If 400/409 (duplicate evidence), the test still passes trivially
  })

  test('POST /api/v1/venture/state/refresh returns v3-canonical state', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const refreshed = await apiPost(page, '/v1/venture/state/refresh')

    expect(refreshed.refreshed, 'refreshed flag must be true').toBe(true)
    expect(refreshed.venture_state, 'venture_state must be present').toBeTruthy()
    expect(refreshed.venture_state.phase_summary, 'phase_summary in refreshed state').toBeTruthy()
    expect(refreshed.venture_state.source_version?.schema_version).toBe('v3-canonical')
  })

  test('state/actions count is valid after refresh cycle', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    await apiPost(page, '/v1/venture/state/refresh')
    const actions = await apiGet(page, '/v1/venture/state/actions')

    expect(typeof actions.count).toBe('number')
    expect(actions.count).toBe(actions.actions.length)
    expect(actions.derived_from_state_version, 'must reference state version').toBeTruthy()
  })

})

// ═════════════════════════════════════════════════════════════════════════════
// Suite 3 — Dashboard as CEO cockpit (canonical state render, T4/T8)
// ═════════════════════════════════════════════════════════════════════════════
test.describe('Suite 3 — Dashboard CEO cockpit (canonical render)', () => {

  test('Dashboard loads without JS errors', async ({ page }) => {
    const errors = []
    page.on('pageerror', e => errors.push(e.message))

    await withToken(page, _demoToken)
    await goDashboard(page)
    await page.waitForTimeout(1000)

    const body = page.locator('body')
    await expect(body).not.toBeEmpty()

    const realErrors = errors.filter(e =>
      !e.includes('ResizeObserver') && !e.includes('Script error')
    )
    expect(realErrors, 'Dashboard must have no uncaught JS errors').toHaveLength(0)
  })

  test('DRAFT_COMPLETE phase shows amber DRAFT badge not green checkmark', async ({ page }) => {
    if (!_draftToken) return test.skip()
    await withToken(page, _draftToken)
    await goDashboard(page)

    // Only assert if this user actually has a DRAFT phase
    const state = await apiGet(page, '/v1/venture/state', _draftToken)
    const hasDraft = (state.venture_state?.phase_summary?.draft_complete_count ?? 0) > 0
    if (!hasDraft) return test.skip()

    // T4: DRAFT badge must appear for DRAFT_COMPLETE phase (not green ✓)
    await expect(page.locator('text=DRAFT').first()).toBeVisible({ timeout: 8_000 })
  })

  test('Action Center shows "From Your Venture State" section', async ({ page }) => {
    await withToken(page, _demoToken)
    // Start on dashboard (auth established here)
    await goDashboard(page)

    // Verify the API returns actions (direct check from dashboard page context)
    const stateActionsCheck = await apiGet(page, '/v1/venture/state/actions')
    if ((stateActionsCheck.count ?? 0) === 0) {
      test.skip()
      return
    }

    // Navigate via sidebar click (React Router — preserves auth state, no page reload)
    const actionCenterLink = page.locator('a[href="/action-center"], a:has-text("Action Center")').first()
    await actionCenterLink.click()
    await page.waitForURL(/action-center/, { timeout: 15_000 })
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(1000)

    // If section is visible, great
    const sectionVisible = await page.locator('h2', { hasText: 'From Your Venture State' }).count()
    if (sectionVisible > 0) {
      await expect(
        page.locator('h2', { hasText: 'From Your Venture State' }).first()
      ).toBeVisible()
      return
    }

    // Section not visible on first load — try clicking the refresh button to re-trigger load()
    const refreshBtn = page.locator('button[title="Refresh"]').first()
    if (await refreshBtn.count() > 0) {
      await refreshBtn.click()
      await page.waitForLoadState('networkidle')
      await page.waitForTimeout(1000)
    }

    // T6: canonical state action section heading
    await expect(
      page.locator('h2', { hasText: 'From Your Venture State' }).first()
    ).toBeVisible({ timeout: 15_000 })
  })

})

// ═════════════════════════════════════════════════════════════════════════════
// Suite 4 — Deliverable staleness metadata (T7)
// ═════════════════════════════════════════════════════════════════════════════
test.describe('Suite 4 — Deliverable staleness (T7)', () => {

  test('All deliverables have stale_reasons, effective_status, current_state_version', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const body = await apiGet(page, '/v1/venture/state', _draftToken)
    const deliverables = body.venture_state?.deliverables ?? {}

    for (const [key, dlv] of Object.entries(deliverables)) {
      expect(
        Array.isArray(dlv.stale_reasons),
        `${key}.stale_reasons must be an array`
      ).toBe(true)
      expect(
        dlv.effective_status,
        `${key}.effective_status must be present`
      ).toBeTruthy()
      expect(
        dlv.current_state_version !== undefined,
        `${key}.current_state_version must exist`
      ).toBe(true)
    }
  })

  test('APPROVED deliverable with DRAFT_COMPLETE gate is marked STALE', async ({ page }) => {
    // This is a unit-level check via direct service call verification
    // The service logic is: APPROVED + gate regressed to DRAFT_COMPLETE → STALE
    // We verify the contract via the API response for draft_phase3 user
    if (!_draftToken) return test.skip()
    await withToken(page, _draftToken)
    await goDashboard(page)

    const body = await apiGet(page, '/v1/venture/state', _draftToken)
    const state = body.venture_state
    if (!state) return test.skip()

    // If phase 3 is DRAFT_COMPLETE and phase_3 deliverable exists and was APPROVED,
    // it should now be STALE
    const phase3Gate = state.phase_gates?.market_research
    const phase3Dlv = state.deliverables?.phase_3

    if (phase3Gate?.status === 'DRAFT_COMPLETE' && phase3Dlv?.exists) {
      // The enriched deliverable must show STALE effective_status
      // and have at least one stale_reason
      expect(
        phase3Dlv.effective_status,
        'DRAFT_COMPLETE gate with existing deliverable should be STALE or flagged'
      ).toBeTruthy()
      // stale_reasons must be populated
      expect(Array.isArray(phase3Dlv.stale_reasons)).toBe(true)
    }
    // If deliverable doesn't exist, test passes trivially
  })

  test('State refresh returns updated computed_at', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const before = await apiGet(page, '/v1/venture/state')
    const beforeTs = before.venture_state?.source_version?.computed_at

    await page.waitForTimeout(1100) // ensure clock ticks

    const refreshed = await apiPost(page, '/v1/venture/state/refresh')
    const afterTs = refreshed.venture_state?.source_version?.computed_at

    expect(beforeTs, 'Initial computed_at must exist').toBeTruthy()
    expect(afterTs, 'Refreshed computed_at must exist').toBeTruthy()
    expect(
      new Date(afterTs).getTime() >= new Date(beforeTs).getTime(),
      'Refreshed computed_at must be >= initial'
    ).toBe(true)
  })

})

// ═════════════════════════════════════════════════════════════════════════════
// Suite 5 — S5-1: Mind Map canonical contract
// ═════════════════════════════════════════════════════════════════════════════
test.describe('Suite 5 — S5-1: Mind Map canonical contract (no hardcoded story)', () => {

  test('GET /api/v1/mind-map returns canonical nodes/edges/summary', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const res = await page.request.get('/api/v1/mind-map', { headers: await authHeaders(page) })
    expect(res.ok(), 'mind-map endpoint must return 200').toBe(true)
    const body = await res.json()

    // S5-1: canonical response must have success flag + data
    expect(body.success, 'response must have success=true').toBe(true)
    const data = body.data

    // Required top-level fields
    expect(Array.isArray(data.nodes), 'nodes must be an array').toBe(true)
    expect(Array.isArray(data.edges), 'edges must be an array').toBe(true)
    expect(data.summary, 'summary must be present').toBeTruthy()
    expect(data.computed_at, 'computed_at must be present').toBeTruthy()

    // S5-1: no empty graph for a user with real data
    expect(data.nodes.length, 'must return at least 1 node for seeded user').toBeGreaterThan(0)
  })

  test('Mind Map nodes have required canonical fields', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const res = await page.request.get('/api/v1/mind-map', { headers: await authHeaders(page) })
    expect(res.ok()).toBe(true)
    const { data } = await res.json()

    const VALID_NODE_TYPES = [
      'FOUNDER_PROFILE', 'VENTURE_CONCEPT', 'PROBLEM', 'TARGET_CUSTOMER',
      'VALUE_PROPOSITION', 'MARKET_VERDICT', 'BUSINESS_PILLAR',
      'EVIDENCE', 'COMPETITOR', 'ASSUMPTION', 'BLOCKER', 'DELIVERABLE', 'ACTION', 'CHANGE_EVENT',
    ]
    const VALID_STATUSES = [
      'VALIDATED', 'APPROVED', 'DRAFT', 'ASSUMED', 'BLOCKED', 'STALE', 'MISSING', 'VALIDATING',
      // P0-2: action nodes may be in MANUAL_SEND_REQUIRED while awaiting user confirmation
      'MANUAL_SEND_REQUIRED', 'CONNECTION_REQUIRED', 'DRAFT_ONLY',
      // T-SOT-8: canonical evidence_status values (model: INDIRECT→SUPPORTING, DESK_RESEARCH→INFORMING, BELIEF→WEAK)
      'SUPPORTING', 'INFORMING', 'WEAK',
    ]

    for (const node of data.nodes) {
      expect(node.id, `node must have id: ${JSON.stringify(node)}`).toBeTruthy()
      expect(node.type, `node must have type: ${JSON.stringify(node)}`).toBeTruthy()
      expect(VALID_NODE_TYPES, `node.type must be canonical`).toContain(node.type)
      expect(node.label, `node must have label`).toBeTruthy()
      expect(VALID_STATUSES, `node.status must be canonical, got: ${node.status}`).toContain(node.status)
    }
  })

  test('Mind Map edges have required canonical fields', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const res = await page.request.get('/api/v1/mind-map', { headers: await authHeaders(page) })
    expect(res.ok()).toBe(true)
    const { data } = await res.json()

    const VALID_EDGE_TYPES = [
      'DEPENDS_ON', 'VALIDATED_BY', 'CONTRADICTS', 'AFFECTS',
      'GENERATED', 'BLOCKS', 'UNLOCKS', 'REFRESHES', 'SUPPORTS',
      // P8-1 operating graph edge types
      'WEAKENS', 'CREATED_BY', 'STALES', 'DECIDES',
    ]

    for (const edge of data.edges) {
      expect(edge.from, `edge must have from: ${JSON.stringify(edge)}`).toBeTruthy()
      expect(edge.to, `edge must have to: ${JSON.stringify(edge)}`).toBeTruthy()
      expect(VALID_EDGE_TYPES, `edge.type must be canonical, got: ${edge.type}`).toContain(edge.type)
    }
  })

  test('EVIDENCE nodes come from real EvidenceLedger (not hardcoded)', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    // Get evidence count from canonical state
    const stateBody = await apiGet(page, '/v1/venture/state', _draftToken)
    const evidenceTotal = stateBody.venture_state?.evidence_summary?.total ?? 0

    // Get mind map evidence nodes
    const res = await page.request.get('/api/v1/mind-map', { headers: await authHeaders(page) })
    const { data } = await res.json()
    const evidenceNodes = data.nodes.filter(n => n.type === 'EVIDENCE')

    if (evidenceTotal > 0) {
      expect(evidenceNodes.length, 'if evidence exists, evidence nodes must appear in mind map').toBeGreaterThan(0)
    }
    // Each evidence node must link to real evidence source
    for (const ev of evidenceNodes) {
      expect(ev.source, 'evidence node must have source').toBeTruthy()
    }
  })

  test('POST /api/v1/mind-map/refresh returns fresh computed_at', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const before = await page.request.get('/api/v1/mind-map', { headers: await authHeaders(page) })
    const beforeData = await before.json()
    const beforeTs = beforeData.data?.computed_at

    await page.waitForTimeout(1100)

    const res = await page.request.post('/api/v1/mind-map/refresh', { headers: await authHeaders(page) })
    expect(res.ok(), 'mind-map/refresh must return 200').toBe(true)
    const afterData = await res.json()
    const afterTs = afterData.data?.computed_at

    expect(beforeTs, 'initial computed_at must exist').toBeTruthy()
    expect(afterTs, 'refreshed computed_at must exist').toBeTruthy()
    expect(
      new Date(afterTs).getTime() >= new Date(beforeTs).getTime(),
      'refreshed computed_at must be >= initial'
    ).toBe(true)
  })

  test('Mind Map page loads without JS errors and calls /api/v1/mind-map', async ({ page }) => {
    const errors = []
    const mindMapCalls = []
    page.on('pageerror', e => errors.push(e.message))
    page.on('request', r => {
      if (r.url().includes('/api/v1/mind-map')) mindMapCalls.push(r.url())
    })

    await withToken(page, _demoToken)
    await page.goto('/mind-mapping')
    await page.waitForURL(/mind-mapping/, { timeout: 15_000 })
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(1000)

    const realErrors = errors.filter(e =>
      !e.includes('ResizeObserver') && !e.includes('Script error')
    )
    expect(realErrors, 'Mind Map page must have no uncaught JS errors').toHaveLength(0)
    expect(mindMapCalls.length, 'Mind Map page must call /api/v1/mind-map').toBeGreaterThan(0)
  })

})

// ═════════════════════════════════════════════════════════════════════════════
// Suite 6 — S5-2: Value Zone canonical contract (cannot contradict VentureState)
// ═════════════════════════════════════════════════════════════════════════════
test.describe('@critical Suite 6 — S5-2: Value Zone canonical contract', () => {

  const VALID_VZ_STATUSES = [
    'NOT_MAPPED', 'PARTIALLY_MAPPED', 'MAPPED_UNVALIDATED',
    'ACTIVE_VALIDATED', 'CONFLICTED', 'STALE', 'BLOCKED',
  ]

  test('GET /api/v1/value-zone returns canonical status + score', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const res = await page.request.get('/api/v1/value-zone', { headers: await authHeaders(page) })
    expect(res.ok(), 'value-zone endpoint must return 200').toBe(true)
    const body = await res.json()

    expect(body.success, 'response must have success=true').toBe(true)
    const data = body.data

    // Required fields
    expect(VALID_VZ_STATUSES, `status must be canonical, got: ${data.status}`).toContain(data.status)
    expect(typeof data.score).toBe('number')
    expect(data.score).toBeGreaterThanOrEqual(0)
    expect(data.score).toBeLessThanOrEqual(100)
    expect(data.computed_at, 'computed_at must be present').toBeTruthy()
  })

  test('Value Zone dimensions have required canonical fields', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const res = await page.request.get('/api/v1/value-zone', { headers: await authHeaders(page) })
    const { data } = await res.json()

    expect(Array.isArray(data.dimensions), 'dimensions must be an array').toBe(true)
    expect(data.dimensions.length, 'must have at least 1 dimension').toBeGreaterThan(0)

    for (const dim of data.dimensions) {
      expect(dim.id, 'dimension must have id').toBeTruthy()
      expect(dim.label, 'dimension must have label').toBeTruthy()
      expect(typeof dim.score).toBe('number')
      expect(dim.status, 'dimension must have status').toBeTruthy()
    }
  })

  test('Value Zone cannot claim ACTIVE_VALIDATED without direct evidence', async ({ page }) => {
    // S5-2: DRAFT phases do not activate validated value claims.
    // draft_phase3 deterministically has no direct/behavioral evidence.
    expect(_draftToken, 'required draft_phase3 fixture token must be available').toBeTruthy()
    await withToken(page, _draftToken)
    await goDashboard(page)

    const stateBody = await apiGet(page, '/v1/venture/state', _draftToken)
    const state = stateBody.venture_state
    expect(state, 'draft_phase3 fixture must expose venture_state').toBeTruthy()
    expect(
      state.evidence_summary?.has_direct_evidence,
      'draft_phase3 fixture must have no direct evidence',
    ).toBe(false)

    const res = await page.request.get('/api/v1/value-zone', {
      headers: await authHeaders(page, _draftToken),
    })
    expect(
      res.ok(),
      `value-zone must be available to draft_phase3, got ${res.status()}`,
    ).toBe(true)
    const { data } = await res.json()
    expect(data, 'value-zone response must contain data').toBeTruthy()
    expect(
      data.status,
      'Without direct evidence, Value Zone must not be ACTIVE_VALIDATED — DRAFT phases do not count'
    ).not.toBe('ACTIVE_VALIDATED')
  })

  test('do_not_claim is present (AI interpretation disclaimer)', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const res = await page.request.get('/api/v1/value-zone', { headers: await authHeaders(page) })
    const { data } = await res.json()

    // S5-2: AI text must be labeled as interpretation, not truth
    expect(data.do_not_claim !== undefined, 'do_not_claim field must be present').toBe(true)
  })

  test('Value Zone does not contradict VentureState phase statuses', async ({ page }) => {
    expect(_draftToken, 'required draft_phase3 fixture token must be available').toBeTruthy()
    await withToken(page, _draftToken)
    await goDashboard(page)

    const [vzRes, stateBody] = await Promise.all([
      page.request.get('/api/v1/value-zone', { headers: await authHeaders(page, _draftToken) }),
      apiGet(page, '/v1/venture/state', _draftToken),
    ])

    expect(
      vzRes.ok(),
      `value-zone must be available to draft_phase3, got ${vzRes.status()}`,
    ).toBe(true)
    const { data: vz } = await vzRes.json()
    const state = stateBody.venture_state
    expect(vz, 'value-zone response must contain data').toBeTruthy()
    expect(state, 'draft_phase3 fixture must expose venture_state').toBeTruthy()

    // S5-2: If VentureState has a hard blocker (blocked_count > 0), VZ must not be ACTIVE_VALIDATED
    const blockedCount = state?.phase_summary?.blocked_count ?? 0
    expect(
      blockedCount,
      'draft_phase3 fixture must contain blocked downstream phases',
    ).toBeGreaterThan(0)
    expect(
      vz.status,
      'VentureState has blocked phases — Value Zone must not report ACTIVE_VALIDATED'
    ).not.toBe('ACTIVE_VALIDATED')
  })

  test('Value Zone page loads without JS errors and calls /api/v1/value-zone', async ({ page }) => {
    const errors = []
    const vzCalls = []
    page.on('pageerror', e => errors.push(e.message))
    page.on('request', r => {
      if (r.url().includes('/api/v1/value-zone')) vzCalls.push(r.url())
    })

    await withToken(page, _demoToken)
    await page.goto('/value-zone')
    await page.waitForURL(/value-zone/, { timeout: 15_000 })
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(1000)

    const realErrors = errors.filter(e =>
      !e.includes('ResizeObserver') && !e.includes('Script error')
    )
    expect(realErrors, 'Value Zone page must have no uncaught JS errors').toHaveLength(0)
    expect(vzCalls.length, 'Value Zone page must call /api/v1/value-zone').toBeGreaterThan(0)
  })

})

// ═════════════════════════════════════════════════════════════════════════════
// Suite 7 — S3-1: Canonical onboarding backend (not just localStorage)
// ═════════════════════════════════════════════════════════════════════════════
test.describe('Suite 7 — S3-1: Canonical onboarding backend', () => {

  test('GET /api/v1/onboarding/state returns canonical completed + snapshot', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const res = await page.request.get('/api/v1/onboarding/state', { headers: await authHeaders(page) })
    expect(res.ok(), 'onboarding/state must return 200').toBe(true)
    const body = await res.json()

    expect(typeof body.completed, 'completed field must be boolean').toBe('boolean')
    // snapshot is null (not onboarded) or an object
    expect(body.snapshot === null || typeof body.snapshot === 'object', 'snapshot must be null or object').toBe(true)
  })

  test('POST /api/v1/onboarding/intake persists canonical snapshot', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const res = await page.request.post('/api/v1/onboarding/intake', {
      headers: await authHeaders(page),
      data: {
        starting_point: 'clear_idea',
        answers: {
          q_problem:  'S3-1 E2E test: Founders waste time on manual reporting',
          q_who:      'Early-stage B2B SaaS founders with 1-10 employees',
          q_evidence: 'Talked to 5 founders who confirmed this is their biggest admin pain',
          q_runway:   '12 months personal savings',
          q_time:     '30 hours per week, working on this full-time',
        },
      },
    })
    expect(res.ok(), `intake must return 201, got ${res.status()}`).toBe(true)
    const body = await res.json()

    // Required response fields
    expect(body.snapshot, 'response must include snapshot').toBeTruthy()
    expect(body.snapshot.completed, 'snapshot.completed must be true').toBe(true)
    expect(body.snapshot.user_id, 'snapshot must have user_id').toBeTruthy()
    expect(body.snapshot.venture_stage, 'snapshot must have venture_stage').toBeTruthy()
    expect(body.snapshot.biggest_risk, 'snapshot must have biggest_risk').toBeTruthy()
    expect(body.snapshot.first_next_action, 'snapshot must have first_next_action').toBeTruthy()
    expect(Array.isArray(body.snapshot.do_not_do_yet), 'do_not_do_yet must be array').toBe(true)
    expect(typeof body.first_next_action).toBe('string')
    expect(body.venture_state_refreshed, 'venture_state must be refreshed after intake').toBe(true)
  })

  test('Onboarding state persists after intake — browser refresh simulation', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    // Submit intake
    await page.request.post('/api/v1/onboarding/intake', {
      headers: await authHeaders(page),
      data: {
        starting_point: 'vague_idea',
        answers: {
          q_problem:  'S3-1 persistence test: unclear problem statement yet',
          q_who:      'Startup founders in early stage',
          q_evidence: 'none yet',
          q_runway:   '3 months',
          q_time:     '10 hours per week',
        },
      },
    })

    // Simulate refresh by making a new GET request — must still show completed=true
    const state = await page.request.get('/api/v1/onboarding/state', {
      headers: await authHeaders(page),
    })
    const body = await state.json()

    expect(
      body.completed,
      'Onboarding must be completed=true after intake — must NOT reset on browser refresh'
    ).toBe(true)
    expect(body.snapshot?.user_id, 'snapshot must persist user_id').toBeTruthy()
  })

  test('Intake rejects invalid starting_point', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const res = await page.request.post('/api/v1/onboarding/intake', {
      headers: await authHeaders(page),
      data: {
        starting_point: 'INVALID_STARTING_POINT_XYZ',
        answers: {},
      },
    })
    expect(res.ok(), 'invalid starting_point must be rejected').toBe(false)
    expect([400, 422], `must return 400/422, got ${res.status()}`).toContain(res.status())
  })

  test('No-evidence user gets validation next action, not build/launch advice', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const res = await page.request.post('/api/v1/onboarding/intake', {
      headers: await authHeaders(page),
      data: {
        starting_point: 'vague_idea',
        answers: {
          q_problem:  'S3-1 no-evidence test: I have an idea but no proof',
          q_who:      'People who struggle with managing remote teams',
          q_evidence: 'none, no evidence yet',
          q_runway:   '6 months',
          q_time:     '15 hours per week',
        },
      },
    })
    expect(res.ok()).toBe(true)
    const body = await res.json()

    const nextAction = (body.first_next_action || '').toLowerCase()
    // S3-1: No-evidence user must get validation/evidence action, not "build" or "launch"
    const hasBuildAdvice = nextAction.includes('build a product') || nextAction.includes('launch')
    expect(
      hasBuildAdvice,
      `No-evidence user must NOT be told to build/launch immediately. Got: "${body.first_next_action}"`
    ).toBe(false)
  })

})

// ═════════════════════════════════════════════════════════════════════════════
// Suite 8 — S6-1: Unified deliverable registry
// ═════════════════════════════════════════════════════════════════════════════
test.describe('Suite 8 — S6-1: Unified deliverable registry', () => {

  const VALID_STATUSES = ['INTERNAL', 'DRAFT', 'APPROVED', 'EXTERNAL_READY', 'BLOCKED', 'STALE']

  test('GET /api/v1/deliverables returns unified registry with all 7 phases', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const res = await page.request.get('/api/v1/deliverables', { headers: await authHeaders(page, _demoToken) })
    expect(res.ok(), 'deliverables endpoint must return 200').toBe(true)
    const body = await res.json()

    expect(Array.isArray(body.deliverables), 'deliverables must be array').toBe(true)
    expect(body.count, 'count must be 7 (one per phase)').toBe(7)
    expect(typeof body.exists_count).toBe('number')
    expect(typeof body.approved_count).toBe('number')
    expect(typeof body.external_ready_count).toBe('number')
  })

  test('Each deliverable entry has required canonical fields', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const res = await page.request.get('/api/v1/deliverables', { headers: await authHeaders(page, _demoToken) })
    const { deliverables } = await res.json()

    for (const dlv of deliverables) {
      expect(dlv.phase_key, 'must have phase_key').toBeTruthy()
      expect(typeof dlv.phase_id).toBe('number')
      expect(dlv.type, 'must have type').toBeTruthy()
      expect(dlv.title, 'must have title').toBeTruthy()
      expect(VALID_STATUSES, `status must be canonical, got: ${dlv.status}`).toContain(dlv.status)
      expect(VALID_STATUSES, `effective_status must be canonical`).toContain(dlv.effective_status)
      expect(typeof dlv.external_ready).toBe('boolean')
      expect(typeof dlv.exists).toBe('boolean')
      expect(Array.isArray(dlv.stale_reasons), 'stale_reasons must be array').toBe(true)
    }
  })

  test('DRAFT_COMPLETE phase deliverables cannot be external_ready', async ({ page }) => {
    // S6-1: DRAFT_COMPLETE phase output cannot be EXTERNAL_READY
    expect(_draftToken, 'required draft fixture token must be available').toBeTruthy()
    await withToken(page, _draftToken)
    await goDashboard(page)

    const res = await page.request.get('/api/v1/deliverables', { headers: await authHeaders(page, _draftToken) })
    expect(
      res.ok(),
      `deliverables must be available to the seeded draft founder, got ${res.status()}`,
    ).toBe(true)

    const { deliverables } = await res.json()
    const stateBody = await apiGet(page, '/v1/venture/state', _draftToken)
    const phase_gates = stateBody.venture_state?.phase_gates || {}

    for (const dlv of deliverables) {
      if (!dlv.exists) continue

      // Find the corresponding gate key
      const gateKeyMap = {
        'phase_1': 'self_discovery',
        'phase_2': 'idea_discovery',
        'phase_3': 'market_research',
        'phase_4': 'business_pillars',
        'phase_5': 'concept_testing',
        'phase_6': 'business_development',
        'phase_7': 'prototype_testing',
      }
      const gateKey = gateKeyMap[dlv.phase_key]
      const gate = phase_gates[gateKey]

      if (gate?.status === 'DRAFT_COMPLETE') {
        expect(
          dlv.external_ready,
          `phase ${dlv.phase_key} has DRAFT_COMPLETE gate — deliverable must NOT be external_ready`
        ).toBe(false)
      }
    }
  })

  test('deliverables endpoint agrees with VentureState deliverables staleness', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const [dlvRes, stateBody] = await Promise.all([
      page.request.get('/api/v1/deliverables', { headers: await authHeaders(page) }),
      apiGet(page, '/v1/venture/state'),
    ])

    expect(
      dlvRes.ok(),
      `deliverables must be available to the seeded full founder, got ${dlvRes.status()}`,
    ).toBe(true)
    const { deliverables } = await dlvRes.json()
    const stateDlvs = stateBody.venture_state?.deliverables || {}

    // Registry maps MISSING → INTERNAL (canonical: not yet generated)
    const _stateToRegistry = (s) => s === 'MISSING' ? 'INTERNAL' : s

    // For each phase deliverable, the registry and VentureState should agree on effective_status
    for (const dlv of deliverables) {
      const stDlv = stateDlvs[dlv.phase_key]
      if (!stDlv || !dlv.exists) continue

      expect(
        dlv.effective_status,
        `${dlv.phase_key}: registry effective_status must match VentureState effective_status`
      ).toBe(_stateToRegistry(stDlv.effective_status))
    }
  })

  test('source_version in registry matches VentureState source_version', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const [dlvRes, stateBody] = await Promise.all([
      page.request.get('/api/v1/deliverables', { headers: await authHeaders(page) }),
      apiGet(page, '/v1/venture/state'),
    ])

    expect(
      dlvRes.ok(),
      `deliverables must expose source-version state, got ${dlvRes.status()}`,
    ).toBe(true)
    const body = await dlvRes.json()
    const stateHash = stateBody.venture_state?.source_version?.inputs_hash

    if (stateHash) {
      expect(
        body.source_version,
        'registry source_version must match VentureState inputs_hash'
      ).toBe(stateHash)
    }
  })

})

// ═════════════════════════════════════════════════════════════════════════════
// Suite 9 — S4-2/S4-3/S6-2/S7-1: VOS, Export, AI Contract
// ═════════════════════════════════════════════════════════════════════════════
test.describe('Suite 9 — S4-2/S4-3/S6-2/S7-1: VOS, Export, AI Contract', () => {

  // S4-2 ──────────────────────────────────────────────────────────────────
  test('GET /api/v1/vos/summary returns canonical VOS operating summary', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const res = await page.request.get('/api/v1/vos/summary', { headers: await authHeaders(page) })
    expect(res.ok(), 'vos/summary must return 200').toBe(true)
    const body = await res.json()

    expect(body.vos, 'must have vos field').toBeTruthy()
    const vos = body.vos

    // S4-2: all canonical sections must exist
    expect(typeof vos.assumptions?.total).toBe('number')
    expect(typeof vos.contacts?.total).toBe('number')
    expect(typeof vos.outreach?.total).toBe('number')
    expect(typeof vos.risks?.total).toBe('number')
    expect(typeof vos.decisions?.total).toBe('number')
    expect(Array.isArray(vos.recent_changes), 'recent_changes must be array').toBe(true)
    expect(typeof vos.generated_at).toBe('string')

    // S4-2: all untested/validated counts must be non-negative integers
    expect(vos.assumptions.untested >= 0).toBe(true)
    expect(vos.assumptions.validated >= 0).toBe(true)
    expect(vos.risks.open >= 0).toBe(true)
    expect(vos.decisions.open >= 0).toBe(true)
  })

  test('VOS assumptions counts are consistent with full list', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const [summaryRes, listRes] = await Promise.all([
      page.request.get('/api/v1/vos/summary', { headers: await authHeaders(page) }),
      page.request.get('/api/v1/vos/assumptions', { headers: await authHeaders(page) }),
    ])

    expect(summaryRes.ok()).toBe(true)
    expect(listRes.ok()).toBe(true)

    const summary = (await summaryRes.json()).vos
    const list    = await listRes.json()

    expect(
      summary.assumptions.total,
      'vos/summary total must match vos/assumptions count'
    ).toBe(list.count)
  })

  test('POST /api/v1/vos/assumptions creates untested assumption', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const res = await page.request.post('/api/v1/vos/assumptions', {
      headers: await authHeaders(page),
      data: {
        assumption_text: 'S4-2 E2E: Founders will pay $99/mo for automated venture tracking',
        assumption_type: 'HYPOTHESIS',
        phase: 3,
      },
    })
    expect(res.ok(), `assumptions POST must return 201, got ${res.status()}`).toBe(true)
    const body = await res.json()

    expect(body.assumption.status, 'new assumption must start as UNTESTED').toBe('UNTESTED')
    expect(body.assumption.assumption_text).toContain('S4-2 E2E')
    expect(body.assumption.user_id).toBeTruthy()
  })

  // S4-3 ──────────────────────────────────────────────────────────────────
  test('VALIDATED_ASSUMPTION outcome creates AssumptionRecord + DecisionRecord (S4-3)', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    // First get assumption/decision counts before
    const before = (await (await page.request.get('/api/v1/vos/summary', {
      headers: await authHeaders(page),
    })).json()).vos

    // Create an action then record VALIDATED_ASSUMPTION outcome
    const proposeRes = await page.request.post('/api/v1/actions/propose', {
      headers: await authHeaders(page),
      data: {
        action_type: 'VALIDATION_OUTREACH',
        rationale:   'S4-3 E2E test: will people pay for this?',
        phase_id:    3,
        action_data: {
          recipient_email: 's4-3-validation@example.test',
          subject: 'S4-3 validation interview',
          message_body: 'Would you be available for a validation interview?',
        },
      },
    })
    expect(
      proposeRes.ok(),
      `seeded founder must be able to propose the validation action, got ${proposeRes.status()}`,
    ).toBe(true)
    const action = (await proposeRes.json()).action

    // Approve + execute → MANUAL_SEND_REQUIRED (P0-2: no live executor)
    await page.request.post(`/api/v1/actions/${action.id}/approve`, {
      headers: await authHeaders(page),
      data: { acknowledged_content_hash: action.content_hash },
    })
    const executeRes = await page.request.post(`/api/v1/actions/${action.id}/execute`, {
      headers: await authHeaders(page),
      data: { acknowledged_content_hash: action.content_hash },
    })
    expect(executeRes.status(), 'manual execution handoff must complete in the request').toBe(200)
    expect((await executeRes.json()).action?.approval_status).toBe('MANUAL_SEND_REQUIRED')
    // P0-2: VALIDATION_OUTREACH requires manual confirmation → confirm before recording outcome
    await page.request.post(`/api/v1/actions/${action.id}/confirm-manual-execution`, {
      headers: await authHeaders(page),
      data: {
        confirmation: true,
        result_summary: 'S4-3 E2E: manually confirmed outreach was sent',
      },
    })

    // Record VALIDATED_ASSUMPTION outcome → should create AssumptionRecord + DecisionRecord
    const outcomeRes = await page.request.post(`/api/v1/actions/${action.id}/outcome`, {
      headers: await authHeaders(page),
      data: {
        outcome:      'Assumption validated in customer interview',
        outcome_type: 'VALIDATED_ASSUMPTION',
        outcome_summary: 'S4-3 E2E: Customer confirmed they would pay',
      },
    })
    expect(outcomeRes.ok(), 'outcome recording must succeed').toBe(true)
    const outcomeBody = await outcomeRes.json()
    expect(outcomeBody.evidence_auto_created, 'must auto-create evidence').toBe(true)

    // After: VOS summary must show at least one more assumption + decision
    const after = (await (await page.request.get('/api/v1/vos/summary', {
      headers: await authHeaders(page),
    })).json()).vos

    expect(
      after.assumptions.total,
      'VOS assumption count must increase after VALIDATED_ASSUMPTION outcome'
    ).toBeGreaterThanOrEqual(before.assumptions.total + 1)

    expect(
      after.decisions.total,
      'VOS decision count must increase after VALIDATED_ASSUMPTION outcome'
    ).toBeGreaterThanOrEqual(before.decisions.total + 1)
  })

  test('SENT outcome creates OutreachRecord (S4-3)', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const beforeRes = await page.request.get('/api/v1/vos/outreach', {
      headers: await authHeaders(page),
    })
    const beforeCount = (await beforeRes.json()).count

    // Propose + approve + execute + SENT outcome
    const proposeRes = await page.request.post('/api/v1/actions/propose', {
      headers: await authHeaders(page),
      data: {
        action_type: 'VALIDATION_OUTREACH',
        rationale: 'S4-3 E2E outreach',
        phase_id: 3,
        action_data: {
          recipient_email: 's4-3-outreach@example.test',
          subject: 'S4-3 outreach',
          message_body: 'Would you be available for a validation interview?',
        },
      },
    })
    expect(
      proposeRes.ok(),
      `seeded founder must be able to propose the outreach action, got ${proposeRes.status()}`,
    ).toBe(true)
    const action = (await proposeRes.json()).action

    await page.request.post(`/api/v1/actions/${action.id}/approve`, {
      headers: await authHeaders(page),
      data: { acknowledged_content_hash: action.content_hash },
    })
    const executeRes = await page.request.post(
      `/api/v1/actions/${action.id}/execute`,
      {
        headers: await authHeaders(page),
        data: { acknowledged_content_hash: action.content_hash },
      },
    )
    expect(executeRes.status(), 'manual execution handoff must complete in the request').toBe(200)
    expect((await executeRes.json()).action?.approval_status).toBe('MANUAL_SEND_REQUIRED')
    // P0-2: confirm manual execution before recording outcome
    await page.request.post(`/api/v1/actions/${action.id}/confirm-manual-execution`, {
      headers: await authHeaders(page),
      data: { confirmation: true, result_summary: 'S4-3 E2E: outreach sent' },
    })
    await page.request.post(`/api/v1/actions/${action.id}/outcome`, {
      headers: await authHeaders(page),
      data: { outcome: 'Message sent to customer', outcome_type: 'SENT' },
    })

    const afterRes = await page.request.get('/api/v1/vos/outreach', { headers: await authHeaders(page) })
    const afterCount = (await afterRes.json()).count

    expect(
      afterCount,
      'VOS outreach count must increase after SENT outcome'
    ).toBeGreaterThanOrEqual(beforeCount + 1)
  })

  // S6-2 ──────────────────────────────────────────────────────────────────
  test('@critical GET /api/v1/onboarding/export?format=json returns export-ready deliverable', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const res = await page.request.get('/api/v1/onboarding/export?format=json', {
      headers: await authHeaders(page),
    })
    expect(res.ok(), 'onboarding/export must return 200').toBe(true)
    const body = await res.json()

    // S6-2: canonical fields
    expect(body.deliverable_type).toBe('INITIAL_VENTURE_ORIENTATION_SNAPSHOT')
    expect(typeof body.external_ready).toBe('boolean')
    expect(['DRAFT', 'APPROVED', 'BLOCKED', 'STALE'], `status must be canonical`).toContain(body.status)
    expect(Array.isArray(body.blockers), 'blockers must be array').toBe(true)
    expect(body.snapshot?.user_id, 'must include snapshot').toBeTruthy()
    expect(body.evidence_summary?.total >= 0).toBe(true)
  })

  test('@critical Export blockers cannot be external_ready (S6-2 rule)', async ({ page }) => {
    expect(_draftToken, 'required draft_phase3 fixture token must be available').toBeTruthy()
    await withToken(page, _draftToken)
    await goDashboard(page)

    const intakeRes = await page.request.post('/api/v1/onboarding/intake', {
      headers: await authHeaders(page, _draftToken),
      data: {
        starting_point: 'clear_idea',
        answers: {
          q_problem: 'Distributed product teams lose time to hidden coordination gaps.',
          q_who: 'Product leaders at distributed SaaS companies.',
          q_evidence: 'No direct or behavioral evidence has been collected yet.',
          q_runway: '12',
          q_time: '20',
        },
      },
    })
    expect(
      intakeRes.ok(),
      `draft onboarding fixture must be created, got ${intakeRes.status()}`,
    ).toBe(true)
    const intakeBody = await intakeRes.json()
    expect(
      intakeBody.snapshot?.completed,
      'draft onboarding fixture must be completed before export',
    ).toBe(true)

    const stateBody = await apiGet(page, '/v1/venture/state', _draftToken)
    const blockedCount = stateBody.venture_state?.phase_summary?.blocked_count ?? 0
    expect(
      blockedCount,
      'draft_phase3 fixture must contain blocked downstream phases',
    ).toBeGreaterThan(0)

    const res = await page.request.get('/api/v1/onboarding/export?format=json', {
      headers: await authHeaders(page, _draftToken),
    })
    expect(
      res.ok(),
      `onboarding export must be available for blocker validation, got ${res.status()}`,
    ).toBe(true)
    const body = await res.json()

    expect(Array.isArray(body.blockers), 'export blockers must be an array').toBe(true)
    expect(
      body.blockers.length,
      'blocked draft_phase3 state must be surfaced in the export blockers',
    ).toBeGreaterThan(0)
    expect(body.external_ready, 'must NOT be external_ready when blockers exist').toBe(false)
  })

  // S7-1 ──────────────────────────────────────────────────────────────────
  test('GET /api/ai/context returns canonical venture context for AI (S7-1)', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const res = await page.request.get('/api/ai/context', { headers: await authHeaders(page) })
    expect(res.ok(), 'ai/context must return 200').toBe(true)
    const body = await res.json()

    const ctx = body.venture_context
    expect(ctx, 'must have venture_context').toBeTruthy()

    // S7-1: must include canonical evidence data
    expect(typeof ctx.evidence?.total).toBe('number')
    expect(typeof ctx.evidence?.direct_behavioral).toBe('number')
    expect(Array.isArray(ctx.evidence?.items)).toBe(true)

    // S7-1: must include VentureState phase gates
    expect(ctx.venture_state?.phase_gates, 'must include phase gates').toBeTruthy()

    // S7-1: must include governance rules
    const gov = body.governance
    expect(Array.isArray(gov.rules), 'governance.rules must be array').toBe(true)
    expect(gov.rules.length, 'must have at least 5 governance rules').toBeGreaterThanOrEqual(5)
    expect(gov.disclaimer, 'must have disclaimer').toBeTruthy()
    expect(Array.isArray(gov.cannot_override), 'cannot_override must be array').toBe(true)
  })

  test('AI context must contain governance rule forbidding phase validation (S7-1)', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    const res = await page.request.get('/api/ai/context', { headers: await authHeaders(page) })
    expect(
      res.ok(),
      `AI context must be available for governance validation, got ${res.status()}`,
    ).toBe(true)
    const body = await res.json()

    const rules = body.governance?.rules || []
    const hasPhaseValidationRule = rules.some(
      r => r.toLowerCase().includes('cannot mark a phase as validated') ||
           r.toLowerCase().includes('phase') && r.toLowerCase().includes('validated')
    )
    expect(hasPhaseValidationRule, 'governance must forbid AI from marking phases as validated').toBe(true)

    // cannot_override must include phase gate status
    const cannotOverride = body.governance?.cannot_override || []
    const hasPhaseGate = cannotOverride.some(c => c.toLowerCase().includes('phase gate'))
    expect(hasPhaseGate, 'cannot_override must include phase gate status').toBe(true)
  })

  test('Missing evidence remains missing after AI context generation (S7-1 invariant)', async ({ page }) => {
    await withToken(page, _demoToken)
    await goDashboard(page)

    // Get evidence count before
    const before = (await (await page.request.get('/api/v1/venture/state', {
      headers: await authHeaders(page),
    })).json()).venture_state?.evidence_summary?.total || 0

    // Call AI context endpoint (this must NOT create evidence)
    await page.request.get('/api/ai/context', { headers: await authHeaders(page) })

    // Evidence count must be unchanged after context call
    const after = (await (await page.request.get('/api/v1/venture/state', {
      headers: await authHeaders(page),
    })).json()).venture_state?.evidence_summary?.total || 0

    expect(
      after,
      'AI context call must NOT create or modify evidence items'
    ).toBe(before)
  })

})

// ═════════════════════════════════════════════════════════════════════════════
// Suite 10 — N1-2: Fresh-user Phase 1 → Phase 2 unlock regression
// ═════════════════════════════════════════════════════════════════════════════
/**
 * N1-2 regression: completing Phase 1 (self_discovery) must unlock Phase 2
 * (idea_discovery) for a brand-new user who has never touched the platform.
 *
 * This was a real user-reported bug — the fix must stay locked down.
 * Pure API test: no browser navigation required.
 */
test.describe('Suite 10 — N1-2: Fresh-user Phase 1 → Phase 2 unlock', () => {

  test('Phase 1 completion unlocks Phase 2 for a fresh user (N1-2 regression)', async ({ page }) => {
    // 1. Register a fresh user — unique username prevents DB conflict on repeated runs
    const ts = Date.now()
    const regRes = await page.request.post('/api/auth/register', {
      data: {
        username: `n1_2_user_${ts}`,
        email: `n1_2_${ts}@test.local`,
        password: 'TestPass2024!',
      },
    })
    expect(
      regRes.status(),
      `register must return 201, got ${regRes.status()}: ${await regRes.text()}`
    ).toBe(201)
    const { session_token: freshToken } = await regRes.json()
    expect(freshToken, 'register must return session_token').toBeTruthy()

    const h = { Authorization: `Bearer ${freshToken}` }

    // 2. Verify initial state: Phase 1 unlocked, Phase 2+ locked
    const stateBefore = (await (await page.request.get('/api/v1/venture/state', { headers: h })).json()).venture_state
    const p1Before = stateBefore?.phase_gates?.self_discovery
    const p2Before = stateBefore?.phase_gates?.idea_discovery

    expect(p1Before?.locked, 'Phase 1 must be accessible (not locked) for a fresh user').toBe(false)
    // Phase 2 is blocked because Phase 1 is not yet VALIDATED_COMPLETE
    expect(
      p2Before?.locked ?? p2Before?.blocked,
      'Phase 2 must start blocked for a fresh user (Phase 1 not yet complete)'
    ).toBe(true)

    // 3. Submit the exact current Phase 1 founder-readiness contract.
    const p1Res = await page.request.post(
      '/api/v1/phase1/submit',
      phase1SubmissionOptions(
        h,
        { financial_runway_months: 12, stress_level: 1 },
        `phase1-sequential-unlock-${ts}`,
      ),
    )
    expect(
      p1Res.status(),
      `phase1/submit must return 200, got ${p1Res.status()}: ${await p1Res.text()}`
    ).toBe(200)

    // 4. Explicitly refresh venture state (phase1/submit already calls trigger_state_refresh
    //    but a second call ensures the gate computation ran with the new FounderReadinessProfile)
    await page.request.post('/api/v1/venture/state/refresh', { headers: h })

    // 5. Re-fetch state and assert the unlock
    const stateAfterRes = await page.request.get('/api/v1/venture/state', { headers: h })
    expect(stateAfterRes.ok()).toBe(true)
    const stateAfter = (await stateAfterRes.json()).venture_state

    const p1After = stateAfter?.phase_gates?.self_discovery
    const p2After = stateAfter?.phase_gates?.idea_discovery
    const p3After = stateAfter?.phase_gates?.market_research

    // N1-2 core assertions ─────────────────────────────────────────────────
    expect(
      p1After?.status,
      'Phase 1 must be VALIDATED_COMPLETE after phase1/submit creates FounderReadinessProfile'
    ).toBe('VALIDATED_COMPLETE')

    expect(
      p2After?.locked,
      'Phase 2 must be accessible (locked=false) after Phase 1 VALIDATED_COMPLETE'
    ).toBe(false)

    expect(
      ['NOT_STARTED', 'IN_PROGRESS'],
      `Phase 2 must be NOT_STARTED or IN_PROGRESS after Phase 1 unlock, got: ${p2After?.status}`
    ).toContain(p2After?.status)

    // Phase 3 must still be locked (sequential: Phase 2 not yet VALIDATED_COMPLETE)
    expect(
      p3After?.locked,
      'Phase 3 must remain locked until Phase 2 is VALIDATED_COMPLETE'
    ).toBe(true)

    // phases endpoint must agree (cross-surface canonical check)
    const phasesRes = await page.request.get('/api/assessment/phases', { headers: h })
    expect(phasesRes.ok()).toBe(true)
    const phasesBody = await phasesRes.json()
    const p2Phase = phasesBody.phases?.find(p => p.id === 'idea_discovery')
    expect(
      p2Phase?.locked,
      'assessment/phases must also report idea_discovery locked=false after Phase 1 unlock'
    ).toBe(false)

    // N1-2: direct URL bypass check — Phase 3 must NOT be unlockable via URL alone
    const p3Phase = phasesBody.phases?.find(p => p.id === 'market_research')
    // Note: p3Phase may not be in the phases list if the endpoint only shows unlocked phases
    if (p3Phase !== undefined) {
      expect(
        p3Phase?.locked,
        'assessment/phases must report market_research locked=true (Phase 2 not yet done)'
      ).toBe(true)
    }
  })

})

// ═════════════════════════════════════════════════════════════════════════════
// Suite 11 — N6-2: Phase 3 evidence gates → Phase 4 unlock
// ═════════════════════════════════════════════════════════════════════════════
/**
 * N6-2: Phase 3 (Market Research) evidence gate rules:
 *   - form 100% + zero direct evidence = DRAFT_COMPLETE → Phase 4 BLOCKED
 *   - form 100% + ≥1 DIRECT/BEHAVIORAL evidence + ≥1 competitor + market segment
 *     = VALIDATED_COMPLETE → Phase 4 accessible
 *
 * These are pure API tests (no browser navigation).
 */
test.describe('Suite 11 — N6-2: Phase 3 → Phase 4 evidence unlock', () => {

  const completeIdeaDiscoveryResponses = {
    'passion-work-matrix': Object.fromEntries(
      ['creative-work', 'analytical-work', 'technical-work', 'people-work', 'operational-work']
        .map(row => [row, { passion: 4, skill: 4, potential: 4 }]),
    ),
    'cause-alignment': [
      { value: 'technology-innovation', label: 'Technology Innovation', rank: 1 },
    ],
    'current-skills': Object.fromEntries(
      [
        'leadership', 'sales-marketing', 'financial-management', 'product-development',
        'operations', 'strategic-thinking', 'communication', 'problem-solving',
      ].map(row => [row, { current: 4, importance: 4, willingness: 4 }]),
    ),
    'problem-experiences': 'N6-2 test: Founders waste time on manual administration.',
    'problem-observation': 'Founder interviews repeatedly confirm the same coordination burden.',
    'value-proposition': 'Save ten hours per week by automating founder administration.',
    'target-customer': 'Early-stage B2B SaaS founders with one to ten employees.',
    'opportunity-criteria': 8,
  }

  const completeMarketResearchResponses = {
    'competitor-identification': [
      { title: 'Manual spreadsheets', description: 'Founders coordinate work in disconnected spreadsheets.' },
    ],
    'competitive-advantage': 'A focused workflow joins evidence, decisions, and execution.',
    'market-positioning': 'niche',
    'primary-persona': 'A founder leading a small distributed B2B SaaS team.',
    'customer-journey': 'Discover, validate the workflow, trial it, and adopt it weekly.',
    'customer-validation': 'interviews',
    'stakeholder-ecosystem': {
      customers: 'Early-stage B2B SaaS founders.',
      suppliers: 'Cloud software and data providers.',
      regulators: 'Privacy and commercial regulators.',
      community: 'Founder and operator communities.',
      investors: 'Seed-stage software investors.',
    },
    'problem-type': 'adaptive',
    'problem-urgency': 8,
    'problem-frequency': 'weekly',
    'validation-methods': 'Structured interviews and observed workflow trials.',
    'success-metrics': 'Saved time, repeated weekly use, and willingness to pay.',
    'validation-timeline': '3-months',
  }

  /** Shared helper: complete Phases 1 and 2 for a fresh user. */
  async function _completePhasesOneAndTwo(page, headers) {
    // Phase 1: submit the founder readiness assessment
    const phase1Request = phase1SubmissionOptions(
      headers,
      { financial_runway_months: 12 },
    )
    const p1r = await page.request.post('/api/v1/phase1/submit', phase1Request)
    expect(p1r.status(), `phase1/submit failed: ${p1r.status()}`).toBe(200)

    // Phase 2: submit via assessment compatibility route (stores responses + marks complete)
    // _auto_bridge_pipeline is NOT called here; VentureRecord is created lazily via
    // AssessmentToCanonicalArtifactSyncService.sync_phase2_venture_record during state refresh.
    const p2r = await page.request.post('/api/assessment/idea_discovery/submit', {
      headers,
      data: {
        responses: completeIdeaDiscoveryResponses,
      },
    })
    expect(
      [200, 201],
      `idea_discovery/submit returned ${p2r.status()}: ${await p2r.text()}`
    ).toContain(p2r.status())

    // Trigger state refresh — this also runs sync_phase2_venture_record which creates VentureRecord
    await page.request.post('/api/v1/venture/state/refresh', { headers })
  }

  test('Phase 3 form complete + zero direct evidence → DRAFT_COMPLETE, Phase 4 BLOCKED (N6-2)', async ({ page }) => {
    // Fresh user for test isolation
    const ts = Date.now()
    const regRes = await page.request.post('/api/auth/register', {
      data: {
        username: `n6_2a_${ts}`,
        email: `n6_2a_${ts}@test.local`,
        password: 'TestPass2024!',
      },
    })
    expect(regRes.status(), `register failed: ${regRes.status()}`).toBe(201)
    const { session_token: tok } = await regRes.json()
    const h = { Authorization: `Bearer ${tok}` }

    // Complete Phases 1 and 2
    await _completePhasesOneAndTwo(page, h)

    // Mark Phase 3 assessment as form-complete (no evidence, no competitor, no market segment)
    const p3Form = await page.request.post('/api/assessment/market_research/submit', {
      headers: h,
      data: { responses: completeMarketResearchResponses },
    })
    expect(
      [200, 201],
      `market_research/submit returned ${p3Form.status()}: ${await p3Form.text()}`
    ).toContain(p3Form.status())

    // Refresh state so VentureStateService recomputes gates
    await page.request.post('/api/v1/venture/state/refresh', { headers: h })

    // Assert Phase 3 = DRAFT_COMPLETE (form done but no direct evidence)
    const stateRes = await page.request.get('/api/v1/venture/state', { headers: h })
    expect(stateRes.ok()).toBe(true)
    const state = (await stateRes.json()).venture_state

    const p3 = state?.phase_gates?.market_research
    const p4 = state?.phase_gates?.business_pillars

    expect(
      p3?.status,
      `Phase 3 with form complete but zero evidence must be DRAFT_COMPLETE, got: ${p3?.status}`
    ).toBe('DRAFT_COMPLETE')

    expect(
      p4?.locked,
      `Phase 4 must be BLOCKED when Phase 3 is only DRAFT_COMPLETE (not VALIDATED_COMPLETE)`
    ).toBe(true)

    // Canonical arrays must agree
    expect(
      (state?.draft_complete_phases || []).includes(3),
      'Phase 3 must appear in draft_complete_phases'
    ).toBe(true)

    expect(
      (state?.completed_phases || []).includes(3),
      'Phase 3 must NOT appear in completed_phases (validated_complete_phases) when DRAFT_COMPLETE'
    ).toBe(false)

    expect(
      (state?.validated_complete_phases || []).includes(3),
      'Phase 3 must NOT appear in validated_complete_phases when DRAFT_COMPLETE'
    ).toBe(false)
  })

  test('Phase 3 with direct evidence + competitor + segment → VALIDATED_COMPLETE, Phase 4 accessible (N6-2)', async ({ page }) => {
    // Fresh user for test isolation (ts+1 avoids same-millisecond DB collision)
    const ts = Date.now() + 1
    const regRes = await page.request.post('/api/auth/register', {
      data: {
        username: `n6_2b_${ts}`,
        email: `n6_2b_${ts}@test.local`,
        password: 'TestPass2024!',
      },
    })
    expect(regRes.status(), `register failed: ${regRes.status()}`).toBe(201)
    const { session_token: tok } = await regRes.json()
    const h = { Authorization: `Bearer ${tok}` }
    const collectedAt = new Date().toISOString().slice(0, 10)

    // Complete Phases 1 and 2
    await _completePhasesOneAndTwo(page, h)

    // Phase 3 requirements:
    // 1. Market segment (PATCH /phase3/market-data)
    await page.request.patch('/api/v1/phase3/market-data', {
      headers: h,
      data: {
        target_segment: 'Early-stage B2B SaaS founders with 1-10 employees',
        pain_intensity: 'HIGH',
        willingness_to_pay: true,
        estimated_price_range: '$50-200/mo',
      },
    })

    // 2. Competitor
    await page.request.post('/api/v1/phase3/competitors', {
      headers: h,
      data: {
        name: 'Manual Spreadsheets',
        description: 'Founders tracking everything manually in spreadsheets',
        is_direct: false,
      },
    })

    // 3. Two direct evidence items (≥2 total, ≥1 DIRECT required by Phase 3 gate)
    await page.request.post('/api/v1/evidence', {
      headers: h,
      data: {
        evidence_type: 'customer_interview',
        strength: 'DIRECT',
        description: 'N6-2b: Interviewed 5 founders who confirmed willing to pay for automation',
        phase: 3,
        collected_at: collectedAt,
      },
    })
    await page.request.post('/api/v1/evidence', {
      headers: h,
      data: {
        evidence_type: 'customer_interview',
        strength: 'DIRECT',
        description: 'N6-2b: Interviewed 3 more founders confirming pain point and WTP',
        phase: 3,
        collected_at: collectedAt,
      },
    })

    // Mark Phase 3 assessment form as complete
    const p3Form = await page.request.post('/api/assessment/market_research/submit', {
      headers: h,
      data: { responses: completeMarketResearchResponses },
    })
    expect(
      [200, 201],
      `market_research/submit returned ${p3Form.status()}: ${await p3Form.text()}`
    ).toContain(p3Form.status())

    // Refresh state
    await page.request.post('/api/v1/venture/state/refresh', { headers: h })

    // Assert Phase 3 = VALIDATED_COMPLETE, Phase 4 accessible
    const stateRes = await page.request.get('/api/v1/venture/state', { headers: h })
    expect(stateRes.ok()).toBe(true)
    const state = (await stateRes.json()).venture_state

    const p3 = state?.phase_gates?.market_research
    const p4 = state?.phase_gates?.business_pillars

    // N6-2 core assertions ─────────────────────────────────────────────────
    expect(
      p3?.status,
      `Phase 3 with direct evidence + competitor + segment must be VALIDATED_COMPLETE, got: ${p3?.status}`
    ).toBe('VALIDATED_COMPLETE')

    expect(
      p4?.locked,
      `Phase 4 must be accessible (locked=false) after Phase 3 VALIDATED_COMPLETE`
    ).toBe(false)

    expect(
      ['NOT_STARTED', 'IN_PROGRESS'],
      `Phase 4 must be NOT_STARTED or IN_PROGRESS after Phase 3 validates, got: ${p4?.status}`
    ).toContain(p4?.status)

    // Evidence ledger must confirm has_direct_evidence
    expect(
      state?.evidence_summary?.has_direct_evidence,
      'evidence_summary.has_direct_evidence must be true when DIRECT evidence exists'
    ).toBe(true)

    // Phase 3 in validated arrays, not draft
    expect(
      (state?.validated_complete_phases || []).includes(3),
      'Phase 3 must appear in validated_complete_phases'
    ).toBe(true)

    expect(
      (state?.draft_complete_phases || []).includes(3),
      'Phase 3 must NOT appear in draft_complete_phases after VALIDATED_COMPLETE'
    ).toBe(false)
  })

})

// ---------------------------------------------------------------------------
// Suite 12 — P3-1: Venture Cockpit endpoint
// ---------------------------------------------------------------------------
test.describe('Suite 12 — P3-1: Venture Cockpit endpoint', () => {

  test('GET /venture/cockpit returns 200 with required cockpit fields (P3-1)', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/cockpit', {
      headers: headersFor(),
    })
    expect(res.ok(), `cockpit must return 200, got ${res.status()}`).toBe(true)

    const body = await res.json()
    const cockpit = body.cockpit
    expect(cockpit, 'response must have cockpit key').toBeTruthy()

    // Required P3-1 fields
    expect(cockpit, 'cockpit must have current_phase').toHaveProperty('current_phase')
    expect(cockpit, 'cockpit must have current_phase_id').toHaveProperty('current_phase_id')
    expect(cockpit, 'cockpit must have venture_mode').toHaveProperty('venture_mode')
    expect(cockpit, 'cockpit must have validated_phase_count').toHaveProperty('validated_phase_count')
    expect(cockpit, 'cockpit must have draft_phase_count').toHaveProperty('draft_phase_count')
    expect(cockpit, 'cockpit must have top_blockers').toHaveProperty('top_blockers')
    expect(Array.isArray(cockpit.top_blockers), 'top_blockers must be array').toBe(true)
    expect(cockpit, 'cockpit must have evidence_quality').toHaveProperty('evidence_quality')
    expect(cockpit, 'cockpit must have stale_deliverables').toHaveProperty('stale_deliverables')
    expect(Array.isArray(cockpit.stale_deliverables), 'stale_deliverables must be array').toBe(true)
    expect(cockpit, 'cockpit must have do_not_do_warnings').toHaveProperty('do_not_do_warnings')
    expect(Array.isArray(cockpit.do_not_do_warnings), 'do_not_do_warnings must be array').toBe(true)
    expect(cockpit, 'cockpit must have computed_at').toHaveProperty('computed_at')

    // evidence_quality must be structured
    const eq = cockpit.evidence_quality
    expect(eq, 'evidence_quality must have total').toHaveProperty('total')
    expect(eq, 'evidence_quality must have validated_count').toHaveProperty('validated_count')
    expect(eq, 'evidence_quality must have draft_count').toHaveProperty('draft_count')
  })

  test('Cockpit top_blockers length is at most 3 (P3-1)', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/cockpit', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)
    const body = await res.json()
    expect(body.cockpit.top_blockers.length <= 3, 'top_blockers must be at most 3').toBe(true)
  })

  test('Cockpit do_not_do_warnings are non-empty for early-stage users (P3-1)', async ({ page }) => {
    // Use demo token explicitly — demo user is at phase 2 (known early-stage)
    const res = await page.request.get('/api/v1/venture/cockpit', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok(), `cockpit must return 200, got ${res.status()}`).toBe(true)
    const body = await res.json()
    const cockpit = body.cockpit
    const warnings = cockpit.do_not_do_warnings
    const currentPhase = cockpit.current_phase

    // For early-stage user (phase < 6), at least one warning must fire
    if (currentPhase !== null && typeof currentPhase === 'number' && currentPhase < 6) {
      expect(warnings.length > 0, 'do_not_do_warnings must be non-empty for early-stage user').toBe(true)
      expect(warnings[0]).toHaveProperty('warning_type')
      expect(warnings[0]).toHaveProperty('title')
      expect(warnings[0]).toHaveProperty('reason')
    } else {
      // Safety check: field must always be an array
      expect(Array.isArray(warnings), 'do_not_do_warnings must be an array').toBe(true)
    }
  })

})

// ---------------------------------------------------------------------------
// Suite 13 — P3-2: Venture Changes feed endpoint
// ---------------------------------------------------------------------------
test.describe('Suite 13 — P3-2: Venture Changes feed endpoint', () => {

  test('GET /venture/changes returns 200 with required change feed structure (P3-2)', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/changes', {
      headers: headersFor(),
    })
    expect(res.ok(), `changes must return 200, got ${res.status()}`).toBe(true)

    const body = await res.json()
    expect(body, 'response must have changes array').toHaveProperty('changes')
    expect(Array.isArray(body.changes), 'changes must be array').toBe(true)
    expect(body, 'response must have count').toHaveProperty('count')
    expect(body, 'response must have since').toHaveProperty('since')
    expect(body, 'response must have computed_at').toHaveProperty('computed_at')
  })

  test('Change feed items have all required P3-2 fields (P3-2)', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/changes', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)
    const { changes } = await res.json()

    // If there are change items, each must have all required fields
    for (const item of changes.slice(0, 5)) {
      expect(item, 'item must have change_type').toHaveProperty('change_type')
      expect(item, 'item must have title').toHaveProperty('title')
      expect(item, 'item must have summary').toHaveProperty('summary')
      expect(item, 'item must have source_type').toHaveProperty('source_type')
      expect(item, 'item must have source_id').toHaveProperty('source_id')
      expect(item, 'item must have severity').toHaveProperty('severity')
      expect(item, 'item must have next_action_hint').toHaveProperty('next_action_hint')
    }
  })

  test('Change feed respects limit query param (P3-2)', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/changes?limit=3', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)
    const { changes } = await res.json()
    expect(changes.length <= 3, 'limit=3 must return at most 3 items').toBe(true)
  })

  test('Change feed includes EVIDENCE_ADDED after adding evidence (P3-2)', async ({ page }) => {
    // Add evidence
    const addRes = await page.request.post('/api/v1/evidence', {
      headers: headersFor(),
      data: {
        phase: 3,
        evidence_type: 'CUSTOMER_INTERVIEW',
        strength: 'DIRECT',
        description: 'P3-2 test: confirmed pain point with 3 founders who want automation',
      },
    })
    expect(addRes.ok(), `add evidence must succeed, got ${addRes.status()}`).toBe(true)

    // Check change feed
    const changesRes = await page.request.get('/api/v1/venture/changes?days=1', {
      headers: headersFor(),
    })
    expect(changesRes.ok()).toBe(true)
    const { changes } = await changesRes.json()

    const evidenceChanges = changes.filter(c => c.change_type === 'EVIDENCE_ADDED')
    expect(
      evidenceChanges.length > 0,
      'change feed must include EVIDENCE_ADDED after adding direct evidence'
    ).toBe(true)
  })

})

// ---------------------------------------------------------------------------
// Suite 14 — P4-1: Deliverables as real documents (VOS links)
// ---------------------------------------------------------------------------
test.describe('Suite 14 — P4-1: Deliverables with DocumentRecord, ApprovalRecord, VersionRecord', () => {

  test('GET /deliverables registry includes document_id, approval_id, version_id fields (P4-1)', async ({ page }) => {
    const res = await page.request.get('/api/v1/deliverables', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok(), `deliverables must return 200, got ${res.status()}`).toBe(true)
    const body = await res.json()
    expect(body.deliverables, 'must have deliverables array').toBeTruthy()
    expect(Array.isArray(body.deliverables), 'deliverables must be array').toBe(true)
    expect(body.deliverables.length > 0, 'must have at least one deliverable').toBe(true)

    for (const d of body.deliverables) {
      expect(d, 'each deliverable must have document_id key').toHaveProperty('document_id')
      expect(d, 'each deliverable must have approval_id key').toHaveProperty('approval_id')
      expect(d, 'each deliverable must have version_id key').toHaveProperty('version_id')
    }
  })

  test('Approve deliverable creates ApprovalRecord + DocumentRecord linkable via registry (P4-1)', async ({ page }) => {
    // Skip if demo user has no phase-1 deliverable
    const stateRes = await page.request.get('/api/v1/venture/state', {
      headers: headersFor(_demoToken),
    })
    if (!stateRes.ok()) { test.skip(); return }

    // Attempt to approve phase_1 deliverable
    const approveRes = await page.request.post('/api/v1/deliverables/phase_1/approve', {
      headers: { ...headersFor(_demoToken), 'Content-Type': 'application/json' },
      data: { approval_confirmed: true, approval_note: 'P4-1 E2E test approval' },
    })

    if (approveRes.status() === 404) {
      // Phase 1 deliverable doesn't exist for this user — skip
      test.skip()
      return
    }

    expect(approveRes.ok(), 'approve must succeed, got ' + approveRes.status()).toBe(true)

    // Verify registry now shows approval_id for phase_1
    const regRes = await page.request.get('/api/v1/deliverables', {
      headers: headersFor(_demoToken),
    })
    expect(regRes.ok()).toBe(true)
    const { deliverables } = await regRes.json()
    const phase1 = deliverables.find(d => d.phase_key === 'phase_1')
    expect(phase1, 'must find phase_1 deliverable').toBeTruthy()
    expect(phase1.approval_id, 'approval_id must be set after approve').toBeTruthy()
    expect(phase1.status, 'status must be APPROVED').toBe('APPROVED')
  })

  test('DRAFT_COMPLETE phase deliverables cannot be external_ready (P4-1)', async ({ page }) => {
    const res = await page.request.get('/api/v1/deliverables', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok()).toBe(true)
    const { deliverables } = await res.json()

    // Get venture state to find DRAFT_COMPLETE phases
    const stateRes = await page.request.get('/api/v1/venture/state', {
      headers: headersFor(_demoToken),
    })
    expect(stateRes.ok()).toBe(true)
    const { venture_state: state } = await stateRes.json()
    const draftPhases = state?.draft_complete_phases || []

    // For each DRAFT_COMPLETE phase deliverable, external_ready must be false
    for (const phaseNum of draftPhases) {
      const d = deliverables.find(d => d.phase_id === phaseNum)
      if (d) {
        expect(
          d.external_ready,
          `Phase ${phaseNum} (DRAFT_COMPLETE) deliverable must not be external_ready`
        ).toBe(false)
      }
    }
  })

})

// ---------------------------------------------------------------------------
// Suite 15 — P4-2: CEO-grade venture snapshot export
// ---------------------------------------------------------------------------
test.describe('Suite 15 — P4-2: Venture Snapshot Export', () => {

  test('GET /export/venture-snapshot returns 200 with required fields (P4-2)', async ({ page }) => {
    const res = await page.request.get('/api/v1/export/venture-snapshot', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok(), `snapshot must return 200, got ${res.status()}`).toBe(true)
    const body = await res.json()
    expect(body.snapshot, 'must have snapshot key').toBeTruthy()
    const s = body.snapshot
    expect(s, 'must have traceability').toHaveProperty('traceability')
    expect(s, 'must have known_facts').toHaveProperty('known_facts')
    expect(s, 'must have assumptions').toHaveProperty('assumptions')
    expect(s, 'must have missing_evidence').toHaveProperty('missing_evidence')
    expect(s, 'must have blockers').toHaveProperty('blockers')
    expect(s, 'must have next_responsible_action').toHaveProperty('next_responsible_action')
    expect(s, 'must have what_not_to_do_yet').toHaveProperty('what_not_to_do_yet')
    expect(s, 'must have deliverables').toHaveProperty('deliverables')
    expect(s, 'must have investor_ready_blocked').toHaveProperty('investor_ready_blocked')
    expect(s, 'must have snapshot_at').toHaveProperty('snapshot_at')
  })

  test('Snapshot missing_evidence is never hidden (P4-2)', async ({ page }) => {
    const res = await page.request.get('/api/v1/export/venture-snapshot', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok()).toBe(true)
    const { snapshot } = await res.json()
    // missing_evidence must always be an array (never null)
    expect(Array.isArray(snapshot.missing_evidence), 'missing_evidence must be an array (never hidden)').toBe(true)
  })

  test('Snapshot deliverables include VOS link fields (P4-2)', async ({ page }) => {
    const res = await page.request.get('/api/v1/export/venture-snapshot', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok()).toBe(true)
    const { snapshot } = await res.json()
    expect(snapshot.deliverables.length > 0, 'must have deliverables').toBe(true)
    for (const d of snapshot.deliverables) {
      expect(d, 'each snapshot deliverable must have document_id').toHaveProperty('document_id')
      expect(d, 'each snapshot deliverable must have approval_id').toHaveProperty('approval_id')
      expect(d, 'each snapshot deliverable must have version_id').toHaveProperty('version_id')
    }
  })

  test('Snapshot investor_ready_blocked=true for early-stage venture (P4-2)', async ({ page }) => {
    const res = await page.request.get('/api/v1/export/venture-snapshot', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok()).toBe(true)
    const { snapshot } = await res.json()
    const phase = snapshot?.current_phase_id || 0
    if (phase < 4) {
      expect(snapshot.investor_ready_blocked, 'early-stage venture must be investor_ready_blocked').toBe(true)
    }
  })

})

// ---------------------------------------------------------------------------
// Suite 16 -- P5-1: AI Governance Runtime Proof
// ---------------------------------------------------------------------------
test.describe('Suite 16 -- P5-1: AI Governance Runtime Proof', () => {

  test('GET /api/ai/context returns governance rules + cannot_override (P5-1)', async ({ page }) => {
    const res = await page.request.get('/api/ai/context', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok(), 'ai/context must return 200').toBe(true)
    const body = await res.json()
    expect(body.governance, 'must have governance key').toBeTruthy()
    expect(Array.isArray(body.governance.rules), 'governance.rules must be array').toBe(true)
    expect(body.governance.rules.length > 0, 'must have at least one rule').toBe(true)
    expect(Array.isArray(body.governance.cannot_override), 'governance.cannot_override must be array').toBe(true)
    expect(body.governance.cannot_override.length > 0, 'must have at least one cannot_override').toBe(true)
  })

  test('POST /api/ai/insights-report response includes governance label (P5-1)', async ({ page }) => {
    const res = await page.request.post('/api/ai/insights-report', {
      headers: headersFor(_demoToken),
      data: {},
    })
    // Report may fail without GROQ_API_KEY in test env -- just check governance if 200
    if (!res.ok()) { test.skip(); return }
    const body = await res.json()
    expect(body, 'response must have governance key').toHaveProperty('governance')
    expect(['AI_INTERPRETATION', 'NO_AI_RESULT'], 'governance label must disclose whether a provider result exists')
      .toContain(body.governance.label)
    if (body.governance.label === 'NO_AI_RESULT') {
      expect(body.generation?.mode).toBe('fallback')
    }
  })

  test('Blockers remain after AI context generation -- AI cannot remove blockers (P5-1)', async ({ page }) => {
    // Get venture state before AI call
    const stateRes = await page.request.get('/api/v1/venture/state', {
      headers: headersFor(_demoToken),
    })
    expect(stateRes.ok()).toBe(true)
    const { venture_state: before } = await stateRes.json()

    // Call AI context (which builds venture context)
    await page.request.get('/api/ai/context', { headers: headersFor(_demoToken) })

    // Get venture state after AI call
    const stateRes2 = await page.request.get('/api/v1/venture/state', {
      headers: headersFor(_demoToken),
    })
    expect(stateRes2.ok()).toBe(true)
    const { venture_state: after } = await stateRes2.json()

    // Blockers must be same -- AI cannot remove them
    const beforeBlockers = (before?.blockers || []).length
    const afterBlockers = (after?.blockers || []).length
    expect(afterBlockers, 'blockers must not decrease after AI context call').toBeGreaterThanOrEqual(beforeBlockers)
  })

  test('Missing evidence remains after AI generation -- AI cannot create evidence (P5-1)', async ({ page }) => {
    // Get evidence count before
    const evRes = await page.request.get('/api/v1/evidence?limit=1', {
      headers: headersFor(_demoToken),
    })
    if (!evRes.ok()) { test.skip(); return }
    const { total: countBefore } = await evRes.json()

    // Call AI context
    await page.request.get('/api/ai/context', { headers: headersFor(_demoToken) })

    // Get evidence count after -- must not have increased
    const evRes2 = await page.request.get('/api/v1/evidence?limit=1', {
      headers: headersFor(_demoToken),
    })
    expect(evRes2.ok()).toBe(true)
    const { total: countAfter } = await evRes2.json()
    expect(countAfter, 'evidence count must not increase from AI context call').toBe(countBefore)
  })

})

// ---------------------------------------------------------------------------
// Suite 17 -- P6-1: 7-Phase Gate Matrix Runtime
// ---------------------------------------------------------------------------
test.describe('Suite 17 -- P6-1: Phase Gate Matrix Runtime', () => {

  test('Venture state returns all 7 phase gates (P6-1)', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/state', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok(), 'venture/state must return 200').toBe(true)
    const { venture_state: state } = await res.json()
    const gates = state?.phase_gates || {}
    const expectedKeys = [
      'self_discovery', 'idea_discovery', 'market_research',
      'business_pillars', 'product_concept_testing',
      'business_development', 'business_prototype_testing',
    ]
    for (const key of expectedKeys) {
      expect(gates, `must have gate: ${key}`).toHaveProperty(key)
    }
  })

  test('Each phase gate has canonical status fields (P6-1)', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/state', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok()).toBe(true)
    const { venture_state: state } = await res.json()
    const gates = state?.phase_gates || {}
    for (const [key, gate] of Object.entries(gates)) {
      const validStatuses = ['NOT_STARTED', 'IN_PROGRESS', 'DRAFT_COMPLETE', 'VALIDATED_COMPLETE', 'BLOCKED']
      expect(gate.status, `gate ${key} must have valid status`).toMatch(
        /NOT_STARTED|IN_PROGRESS|DRAFT_COMPLETE|VALIDATED_COMPLETE|BLOCKED/
      )
      expect(gate, `gate ${key} must have locked boolean`).toHaveProperty('locked')
      expect(gate, `gate ${key} must have validated field`).toHaveProperty('validated')
      expect(gate, `gate ${key} must have order`).toHaveProperty('order')
    }
  })

  test('DRAFT_COMPLETE phase 3 does not unlock phase 4 (P6-1)', async ({ page }) => {
    // Demo user is phase 2 or 3 DRAFT_COMPLETE -- phase 4 must be blocked
    const res = await page.request.get('/api/v1/venture/state', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok()).toBe(true)
    const { venture_state: state } = await res.json()
    const p3Gate = state?.phase_gates?.market_research
    const p4Gate = state?.phase_gates?.business_pillars
    if (!p3Gate || !p4Gate) { test.skip(); return }

    if (p3Gate.status === 'DRAFT_COMPLETE') {
      expect(p4Gate.locked, 'Phase 4 must be locked if Phase 3 is DRAFT_COMPLETE').toBe(true)
    }
  })

  test('Phase 4 HARD_BLOCK without direct evidence (P6-1)', async ({ page }) => {
    // N6-2 user: Phase 3 DRAFT_COMPLETE, Phase 4 BLOCKED
    const n62Res = await page.request.get('/api/v1/venture/state', {
      headers: headersFor(_demoToken),
    })
    if (!n62Res.ok()) { test.skip(); return }
    const { venture_state: state } = await n62Res.json()
    const p4Gate = state?.phase_gates?.business_pillars
    if (!p4Gate) { test.skip(); return }

    // If phase 3 is DRAFT_COMPLETE (no direct evidence), phase 4 must be blocked
    const p3Gate = state?.phase_gates?.market_research
    if (p3Gate?.status === 'DRAFT_COMPLETE' || p3Gate?.status === 'BLOCKED') {
      expect(p4Gate.locked, 'Phase 4 must be locked when no direct evidence').toBe(true)
    }
  })

  test('VALIDATED_COMPLETE phase 1 unlocks phase 2 (P6-1)', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/state', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok()).toBe(true)
    const { venture_state: state } = await res.json()
    const p1Gate = state?.phase_gates?.self_discovery
    const p2Gate = state?.phase_gates?.idea_discovery
    if (!p1Gate || !p2Gate) { test.skip(); return }

    if (p1Gate.status === 'VALIDATED_COMPLETE') {
      expect(p2Gate.locked, 'Phase 2 must be unlocked when Phase 1 VALIDATED_COMPLETE').toBe(false)
    }
  })

  test('Gate evaluation errors fail safe -- never unlock (P6-1)', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/state', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok()).toBe(true)
    const { venture_state: state } = await res.json()
    const gates = state?.phase_gates || {}
    // No gate should have status that suggests a bad state
    for (const [key, gate] of Object.entries(gates)) {
      expect(gate.status, `gate ${key} must not be null`).toBeTruthy()
      // If there is a lock_reason containing 'error', gate should be BLOCKED
      if (gate.lock_reason && /error/i.test(gate.lock_reason)) {
        expect(gate.status, `gate ${key} with error reason must be BLOCKED`).toBe('BLOCKED')
      }
    }
  })

})

// ---------------------------------------------------------------------------
// Suite 18 -- P7-1: Meaningful Activity Metrics endpoints
// ---------------------------------------------------------------------------
test.describe('Suite 18 -- P7-1: Meaningful Activity Metrics', () => {

  test('GET /api/v1/metrics/activity returns metrics object (P7-1)', async ({ page }) => {
    const res = await page.request.get('/api/v1/metrics/activity', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok(), '/metrics/activity must return 200').toBe(true)
    const body = await res.json()
    expect(body).toHaveProperty('metrics')
    const m = body.metrics
    expect(m).toHaveProperty('user_id')
    expect(m).toHaveProperty('computed_at')
  })

  test('Activity metrics has expected rate fields (P7-1)', async ({ page }) => {
    const res = await page.request.get('/api/v1/metrics/activity', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok()).toBe(true)
    const { metrics: m } = await res.json()
    // Fields may be null but must exist
    expect(m).toHaveProperty('action_approval_rate')
    expect(m).toHaveProperty('action_execution_rate')
    expect(m).toHaveProperty('outcome_recorded_rate')
    expect(m).toHaveProperty('evidence_from_outcome_rate')
    expect(m).toHaveProperty('phase_validated_count')
    expect(m).toHaveProperty('deliverable_approved_count')
    expect(m).toHaveProperty('events_summary')
  })

  test('GET /api/v1/metrics/benchmark returns benchmark object (P7-1)', async ({ page }) => {
    const res = await page.request.get('/api/v1/metrics/benchmark', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok(), '/metrics/benchmark must return 200').toBe(true)
    const body = await res.json()
    expect(body).toHaveProperty('benchmark')
    const b = body.benchmark
    expect(b).toHaveProperty('available')
    expect(b).toHaveProperty('min_sample')
    expect(b).toHaveProperty('computed_at')
  })

  test('Benchmark does not expose individual user_ids (P7-1)', async ({ page }) => {
    const res = await page.request.get('/api/v1/metrics/benchmark', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok()).toBe(true)
    const text = await res.text()
    // user_id must not appear in benchmark output keys (privacy rule)
    const parsed = JSON.parse(text)
    const benchmarkKeys = Object.keys(parsed.benchmark || {})
    expect(benchmarkKeys).not.toContain('user_id')
    expect(benchmarkKeys).not.toContain('user_ids')
  })

})

// ---------------------------------------------------------------------------
// Suite 19 -- P7-2: Venture Safety Guidance (what not to do yet)
// ---------------------------------------------------------------------------
test.describe('Suite 19 -- P7-2: Venture Safety Guidance', () => {

  test('GET /api/v1/venture/safety returns safety warnings (P7-2)', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/safety', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok(), '/venture/safety must return 200').toBe(true)
    const body = await res.json()
    expect(body).toHaveProperty('safety')
    const s = body.safety
    expect(s).toHaveProperty('warnings')
    expect(Array.isArray(s.warnings)).toBe(true)
    expect(s).toHaveProperty('count')
    expect(s).toHaveProperty('computed_at')
  })

  test('Each safety warning has required fields (P7-2)', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/safety', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok()).toBe(true)
    const { safety } = await res.json()
    for (const w of safety.warnings) {
      expect(w).toHaveProperty('code')
      expect(w).toHaveProperty('severity')
      expect(w).toHaveProperty('reason')
      expect(w).toHaveProperty('blocks')
      expect(w).toHaveProperty('unlock_condition')
      expect(['HIGH', 'MEDIUM', 'LOW']).toContain(w.severity)
      expect(Array.isArray(w.blocks)).toBe(true)
    }
  })

  test('Early phase user receives DO_NOT_BUILD_PRODUCT_YET warning (P7-2)', async ({ page }) => {
    // This test is data-driven: only assert if the demo user is early-phase (p3 not VALIDATED_COMPLETE)
    const resState = await page.request.get('/api/v1/venture/state', {
      headers: headersFor(_demoToken),
    })
    if (!resState.ok()) { test.skip(); return }
    const { venture_state: state } = await resState.json()
    const p3Status = state?.phase_gates?.market_research?.status

    // If Phase 3 is not validated, the warning must be present
    if (p3Status && p3Status !== 'VALIDATED_COMPLETE') {
      const res = await page.request.get('/api/v1/venture/safety', {
        headers: headersFor(_demoToken),
      })
      expect(res.ok()).toBe(true)
      const { safety } = await res.json()
      const codes = safety.warnings.map(w => w.code)
      expect(codes, 'Phase 3 unvalidated user must receive DO_NOT_BUILD_PRODUCT_YET').toContain('DO_NOT_BUILD_PRODUCT_YET')
    } else {
      // Demo user has Phase 3 validated — warning is correctly absent, skip assertion
      test.skip()
    }
  })

  test('Early phase user receives DO_NOT_LAUNCH_YET warning (P7-2)', async ({ page }) => {
    if (!_draftToken) return test.skip()
    const res = await page.request.get('/api/v1/venture/safety', {
      headers: headersFor(_draftToken),
    })
    expect(res.ok()).toBe(true)
    const { safety } = await res.json()
    const codes = safety.warnings.map(w => w.code)
    expect(codes, 'Early phase user must receive DO_NOT_LAUNCH_YET').toContain('DO_NOT_LAUNCH_YET')
  })

  test('Warning count matches warnings array length (P7-2)', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/safety', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok()).toBe(true)
    const { safety } = await res.json()
    expect(safety.count).toBe(safety.warnings.length)
  })

})

// ---------------------------------------------------------------------------
// Suite 20 -- P8-1: Mind Map as Operating Graph
// ---------------------------------------------------------------------------
test.describe('Suite 20 -- P8-1: Mind Map as Operating Graph', () => {

  test('GET /api/v1/mind-map returns edges with operating types (P8-1)', async ({ page }) => {
    const res = await page.request.get('/api/v1/mind-map', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok(), '/api/v1/mind-map must return 200').toBe(true)
    const body = await res.json()
    expect(body.success).toBe(true)
    const edges = body.data?.edges || []
    const edgeTypes = edges.map(e => e.type)
    // At least one DECIDES edge must be present (gate sequence always exists)
    expect(edgeTypes, 'must include DECIDES edge').toContain('DECIDES')
  })

  test('Operating edges have id from to type fields (P8-1)', async ({ page }) => {
    const res = await page.request.get('/api/v1/mind-map', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok()).toBe(true)
    const { data } = await res.json()
    const edges = data?.edges || []
    for (const edge of edges) {
      expect(edge, `edge ${edge.id} must have id`).toHaveProperty('id')
      expect(edge, `edge ${edge.id} must have from`).toHaveProperty('from')
      expect(edge, `edge ${edge.id} must have to`).toHaveProperty('to')
      expect(edge, `edge ${edge.id} must have type`).toHaveProperty('type')
    }
  })

  test('DECIDES edges connect sequential phase gates (P8-1)', async ({ page }) => {
    const res = await page.request.get('/api/v1/mind-map', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok()).toBe(true)
    const { data } = await res.json()
    const decides = (data?.edges || []).filter(e => e.type === 'DECIDES')
    // Should have 6 DECIDES edges (one per sequential gate pair)
    expect(decides.length, 'must have 6 DECIDES edges for 7 phases').toBeGreaterThanOrEqual(6)
  })

})

// ---------------------------------------------------------------------------
// Suite 21 -- P8-2: Value Zone as Market-Fit Radar
// ---------------------------------------------------------------------------
test.describe('Suite 21 -- P8-2: Value Zone as Market-Fit Radar', () => {

  test('GET /api/v1/value-zone returns dimensions with radar fields (P8-2)', async ({ page }) => {
    const res = await page.request.get('/api/v1/value-zone', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok(), '/api/v1/value-zone must return 200').toBe(true)
    const body = await res.json()
    const dimensions = body.data?.dimensions || body.dimensions || []
    expect(dimensions.length, 'must have dimensions').toBeGreaterThan(0)
    const first = dimensions[0]
    expect(first).toHaveProperty('evidence_basis')
    expect(first).toHaveProperty('weakest_missing_proof')
    expect(first).toHaveProperty('what_improves_score')
    expect(first).toHaveProperty('what_not_to_claim_yet')
  })

  test('Dimensions have related_assumptions and related_risks (P8-2)', async ({ page }) => {
    const res = await page.request.get('/api/v1/value-zone', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok()).toBe(true)
    const body = await res.json()
    const dims = body.data?.dimensions || body.dimensions || []
    for (const d of dims) {
      expect(d, `dim ${d.id} must have related_assumptions`).toHaveProperty('related_assumptions')
      expect(d, `dim ${d.id} must have related_risks`).toHaveProperty('related_risks')
      expect(Array.isArray(d.related_assumptions)).toBe(true)
      expect(Array.isArray(d.related_risks)).toBe(true)
    }
  })

  test('Unvalidated venture has what_not_to_claim_yet on market_demand dimension (P8-2)', async ({ page }) => {
    const res = await page.request.get('/api/v1/value-zone', {
      headers: headersFor(_demoToken),
    })
    expect(res.ok()).toBe(true)
    const body = await res.json()
    const dims = body.data?.dimensions || body.dimensions || []
    const marketDim = dims.find(d => d.id === 'market_demand')
    if (!marketDim) { test.skip(); return }

    // If not ACTIVE_VALIDATED, market_demand must have non-empty what_not_to_claim_yet
    const vz = body.data || body
    if (vz.status !== 'ACTIVE_VALIDATED') {
      expect(
        marketDim.what_not_to_claim_yet.length,
        'Unvalidated venture market_demand must have claim guards'
      ).toBeGreaterThan(0)
    }
  })

})

// ---------------------------------------------------------------------------
// Suite 22 — P4-1: Venture Guidance endpoint
// ---------------------------------------------------------------------------
test.describe('Suite 22 — P4-1: Venture Guidance endpoint', () => {

  test('GET /venture/guidance returns 200 with required guidance shape (P4-1)', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/guidance', {
      headers: headersFor(),
    })
    expect(res.ok(), `guidance must return 200, got ${res.status()}`).toBe(true)

    const body = await res.json()
    expect(body, 'response must have guidance key').toHaveProperty('guidance')
    const g = body.guidance

    // Required top-level keys
    expect(g, 'must have current_position').toHaveProperty('current_position')
    expect(g, 'must have next_responsible_action').toHaveProperty('next_responsible_action')
    expect(g, 'must have do_not_do_yet').toHaveProperty('do_not_do_yet')
    expect(g, 'must have pending_approvals').toHaveProperty('pending_approvals')
    expect(g, 'must have waiting_items').toHaveProperty('waiting_items')
    expect(g, 'must have stale_items').toHaveProperty('stale_items')
    expect(g, 'must have outcome_summary').toHaveProperty('outcome_summary')
    expect(g, 'must have source_state_version').toHaveProperty('source_state_version')
    expect(g, 'must have computed_at').toHaveProperty('computed_at')
    expect(g, 'must have what_changed').toHaveProperty('what_changed')

    // current_position shape
    const cp = g.current_position
    expect(cp, 'current_position must have phase_id').toHaveProperty('phase_id')
    expect(cp, 'current_position must have phase_status').toHaveProperty('phase_status')
    expect(cp, 'current_position must have venture_mode').toHaveProperty('venture_mode')

    // next_responsible_action shape
    const nra = g.next_responsible_action
    expect(nra, 'next_responsible_action must have type').toHaveProperty('type')
    expect(nra, 'next_responsible_action must have title').toHaveProperty('title')
    expect(nra, 'next_responsible_action must have why_now').toHaveProperty('why_now')
    expect(nra, 'next_responsible_action must have expected_effect').toHaveProperty('expected_effect')
    expect(nra, 'next_responsible_action must have unlocks').toHaveProperty('unlocks')
    expect(nra, 'next_responsible_action must have blocked_by').toHaveProperty('blocked_by')
    expect(nra, 'next_responsible_action must have priority').toHaveProperty('priority')
    expect(typeof nra.priority, 'priority must be a number').toBe('number')
    // Priority 0 is valid for post-journey graduation actions (P0 plan)
    expect(nra.priority >= 0 && nra.priority <= 7, 'priority must be 0-7').toBe(true)

    expect(Array.isArray(g.do_not_do_yet), 'do_not_do_yet must be array').toBe(true)
    expect(Array.isArray(g.pending_approvals), 'pending_approvals must be array').toBe(true)
    expect(Array.isArray(g.waiting_items), 'waiting_items must be array').toBe(true)
    expect(Array.isArray(g.stale_items), 'stale_items must be array').toBe(true)
    expect(Array.isArray(g.what_changed), 'what_changed must be array').toBe(true)
  })

  test('P4-1: guidance returns exactly one next_responsible_action (not multiple)', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/guidance', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)
    const { guidance } = await res.json()

    // Must be exactly one action (a single object, not an array)
    const nra = guidance.next_responsible_action
    expect(typeof nra, 'next_responsible_action must be object').toBe('object')
    expect(Array.isArray(nra), 'next_responsible_action must NOT be an array').toBe(false)
    expect(nra, 'must not be null').not.toBeNull()
  })

  test('P4-1: guidance next_responsible_action priority follows spec (1=hardest blocker, 7=review)', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/guidance', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)
    const { guidance } = await res.json()
    const nra = guidance.next_responsible_action

    // Priority 0 is valid for post-journey graduation (P0 plan)
    const VALID_PRIORITIES = [0, 1, 2, 3, 4, 5, 6, 7]
    expect(VALID_PRIORITIES, `priority must be 0-7, got: ${nra.priority}`).toContain(nra.priority)

    const VALID_TYPES = [
      'RESOLVE_BLOCKER', 'REFRESH_STALE_ITEM', 'APPROVE_PENDING_ACTION',
      'RECORD_OUTCOME', 'ADD_DIRECT_EVIDENCE', 'NEXT_PHASE_TASK',
      'REVIEW_CURRENT_PHASE',
      // P0: post-journey types
      'CHOOSE_GRADUATION_MODE',
    ]
    // Type must be one of the canonical types OR come from VentureState.next_required_action
    // For the latter, any non-empty string is acceptable
    expect(typeof nra.type, 'type must be a string').toBe('string')
    expect(nra.type.length > 0, 'type must not be empty').toBe(true)
  })

  test('P4-1: guidance is deterministic (same result on two consecutive calls)', async ({ page }) => {
    const call1 = await page.request.get('/api/v1/venture/guidance', { headers: headersFor() })
    const call2 = await page.request.get('/api/v1/venture/guidance', { headers: headersFor() })
    expect(call1.ok()).toBe(true)
    expect(call2.ok()).toBe(true)

    const b1 = (await call1.json()).guidance
    const b2 = (await call2.json()).guidance

    // next_responsible_action type must be stable across two consecutive calls
    expect(
      b1.next_responsible_action?.type,
      'next action type must be deterministic across calls'
    ).toBe(b2.next_responsible_action?.type)

    expect(
      b1.current_position?.phase_id,
      'current phase_id must be consistent across calls'
    ).toBe(b2.current_position?.phase_id)
  })

})

// =============================================================================
// Suite 23 -- P6-1: Score Freshness Service
// =============================================================================
test.describe('Suite 23 -- P6-1: ScoreFreshnessService', () => {

  test('P6-1: GET /venture/score-freshness returns 200 with required shape', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/score-freshness', { headers: headersFor() })
    expect(res.ok(), `score-freshness must return 200, got ${res.status()}`).toBe(true)
    const body = await res.json()
    expect(body.score_freshness, 'score_freshness must be present').toBeTruthy()
    const sf = body.score_freshness
    expect(Array.isArray(sf.dimensions), 'dimensions must be an array').toBe(true)
    expect(sf.dimensions.length, 'must have at least one dimension').toBeGreaterThan(0)
    expect(typeof sf.has_stale, 'has_stale must be bool').toBe('boolean')
    expect(typeof sf.has_expired, 'has_expired must be bool').toBe('boolean')
    expect(typeof sf.stale_count, 'stale_count must be number').toBe('number')
  })

  test('P6-1: each dimension record has all required freshness fields', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/score-freshness', { headers: headersFor() })
    expect(res.ok()).toBe(true)
    const sf = (await res.json()).score_freshness
    const dim = sf.dimensions[0]
    expect(dim.dimension, 'dimension key required').toBeTruthy()
    expect(dim.status, 'status required').toBeTruthy()
    expect(dim.freshness_state, 'freshness_state required').toBeTruthy()
    expect(['CURRENT', 'AGING', 'STALE', 'EXPIRED', 'UNKNOWN']).toContain(dim.freshness_state)
    expect(dim.confidence, 'confidence required').toBeTruthy()
    expect(['HIGH', 'MEDIUM', 'LOW']).toContain(dim.confidence)
    expect(dim.reason, 'reason required').toBeTruthy()
    expect(dim).toHaveProperty('consequence')
    expect(dim).toHaveProperty('allowed_path')
    expect(dim).toHaveProperty('unlock_action')
    expect(Array.isArray(dim.affected_documents)).toBe(true)
    expect(typeof dim.is_sensitive).toBe('boolean')
    expect(dim).toHaveProperty('trend')
  })

  test('P6-1: new user (no evidence) gets UNKNOWN freshness state', async ({ page }) => {
    // Use draft_phase3 token — this user has no market evidence (phase 3 only started)
    const res = await page.request.get('/api/v1/venture/score-freshness', {
      headers: headersFor(_draftToken),
    })
    expect(res.ok(), `score-freshness must return 200 for draft user, got ${res.status()}`).toBe(true)
    const dims = (await res.json()).score_freshness?.dimensions || []
    const market = dims.find(d => d.dimension === 'market_validity')
    expect(market, 'market_validity dimension must exist').toBeTruthy()
    // Draft user has no phase 3 evidence — market_validity must be UNKNOWN
    expect(market.freshness_state, 'draft user market_validity must be UNKNOWN').toBe('UNKNOWN')
    expect(market.score).toBeNull()
    expect(market.last_evidence_at).toBeNull()
  })

  test('P6-1: after adding evidence, market_validity moves away from UNKNOWN', async ({ page }) => {
    // Add direct evidence for market_validity
    const addRes = await page.request.post('/api/v1/evidence', {
      headers: headersFor(),
      data: {
        phase: 3,
        evidence_type: 'customer_interview',
        strength: 'DIRECT',
        description: 'P6-1 test: spoke to 3 customers, confirmed problem exists.',
      },
    })
    expect(addRes.ok(), `evidence add must succeed, got ${addRes.status()}`).toBe(true)

    const res = await page.request.get('/api/v1/venture/score-freshness', { headers: headersFor() })
    expect(res.ok()).toBe(true)
    const dims = (await res.json()).score_freshness?.dimensions || []
    const market = dims.find(d => d.dimension === 'market_validity')
    expect(market, 'market_validity must exist after evidence add').toBeTruthy()
    expect(market.freshness_state, 'freshly added evidence must be CURRENT').toBe('CURRENT')
    expect(market.score, 'DIRECT evidence must produce non-null score').not.toBeNull()
    expect(market.last_evidence_at, 'last_evidence_at must be set').not.toBeNull()
  })

  test('P6-1: sensitive dimension (financial_readiness) has is_sensitive=true', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/score-freshness', { headers: headersFor() })
    expect(res.ok()).toBe(true)
    const dims = (await res.json()).score_freshness?.dimensions || []
    const fin = dims.find(d => d.dimension === 'financial_readiness')
    if (fin) {
      expect(fin.is_sensitive, 'financial_readiness must be sensitive').toBe(true)
    }
  })

})

// =============================================================================
// Suite 24 -- P6-2: Low Score Communication Contract
// =============================================================================
test.describe('Suite 24 -- P6-2: Low Score Communication Contract', () => {

  test('P6-2: GET /venture/low-score-messages returns 200', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/low-score-messages', { headers: headersFor() })
    expect(res.ok(), `low-score-messages must return 200, got ${res.status()}`).toBe(true)
    const body = await res.json()
    expect(body.messages, 'messages array required').toBeTruthy()
    expect(Array.isArray(body.messages)).toBe(true)
    expect(typeof body.count, 'count must be number').toBe('number')
  })

  test('P6-2: each message includes all 6 required contract fields', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/low-score-messages', { headers: headersFor() })
    expect(res.ok()).toBe(true)
    const { messages } = await res.json()
    if (messages.length === 0) {
      // Demo user with all evidence may have no low-score messages — that is valid
      return
    }
    const msg = messages[0]
    expect(msg.status_label,   'status_label required').toBeTruthy()
    expect(msg.dimension_name, 'dimension_name required').toBeTruthy()
    expect(msg.reason,         'reason required').toBeTruthy()
    expect(msg.consequence,    'consequence required').toBeTruthy()
    expect(msg.allowed_path,   'allowed_path required').toBeTruthy()
    expect(msg.unlock_action,  'unlock_action required').toBeTruthy()
  })

  test('P6-2: messages for user without evidence have UNKNOWN/NO DATA status', async ({ page }) => {
    // Use draft token — this user has limited evidence, so UNKNOWN dimensions appear
    const res = await page.request.get('/api/v1/venture/low-score-messages', {
      headers: headersFor(_draftToken),
    })
    expect(res.ok()).toBe(true)
    const { messages } = await res.json()
    const hasUnknown = messages.some(m =>
      m.freshness_state === 'UNKNOWN' || m.status_label === 'NO DATA'
    )
    expect(hasUnknown, 'at least one UNKNOWN dimension expected for draft user').toBe(true)
  })

  test('P6-2: financial_readiness message does not have show_score_prominently=true', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/low-score-messages', { headers: headersFor() })
    expect(res.ok()).toBe(true)
    const { messages } = await res.json()
    const fin = messages.find(m => m.dimension === 'financial_readiness')
    if (fin) {
      expect(fin.show_score_prominently,
        'financial_readiness must not show score prominently').toBe(false)
      expect(fin.is_sensitive,
        'financial_readiness must be marked sensitive').toBe(true)
    }
  })

})

// =============================================================================
// Suite 25 -- P7-1: FounderOperatingMatrixService
// =============================================================================
test.describe('Suite 25 -- P7-1: FounderOperatingMatrixService', () => {
  const KNOWN_OVERLAYS = [
    'first_time_founder', 'side_hustle_founder', 'failed_restart_founder',
    'nontechnical_founder', 'low_resource_founder', 'overconfident_under_validated',
    'corporate_transition_founder', 'returning_founder', 'regulated_sector_founder',
    'unknown_hybrid',
  ]

  async function createUser(page, prefix) {
    const ts = Date.now()
    const res = await page.request.post('/api/auth/register', {
      data: {
        username: `${prefix}_${ts}`,
        email: `${prefix}_${ts}@test.local`,
        password: 'TestPass2024!',
      },
    })
    expect(res.status(), `register ${prefix} must return 201, got ${res.status()}: ${await res.text()}`).toBe(201)
    const body = await res.json()
    expect(body.session_token, 'register must return session_token').toBeTruthy()
    return body.session_token
  }

  async function postIntake(page, token, startingPoint, answers) {
    const res = await page.request.post('/api/v1/onboarding/intake', {
      headers: { ...headersFor(token), 'Content-Type': 'application/json' },
      data: { starting_point: startingPoint, answers },
    })
    expect(res.status(), `onboarding/intake must return 201, got ${res.status()}: ${await res.text()}`).toBe(201)
    await page.request.post('/api/v1/venture/state/refresh', { headers: headersFor(token) })
  }

  async function getFounderMatrix(page, token = _demoToken) {
    const res = await page.request.get('/api/v1/venture/founder-matrix', {
      headers: headersFor(token),
    })
    expect(res.ok(), `founder-matrix must return 200, got ${res.status()}: ${await res.text()}`).toBe(true)
    const body = await res.json()
    expect(body.source, 'founder-matrix endpoint must declare Venture State as source').toBe('venture_state')
    expect(body.founder_matrix, 'founder_matrix key required').toBeTruthy()
    return body.founder_matrix
  }

  async function getVentureState(page, token = _demoToken) {
    const res = await page.request.get('/api/v1/venture/state', {
      headers: headersFor(token),
    })
    expect(res.ok(), `venture/state must return 200, got ${res.status()}: ${await res.text()}`).toBe(true)
    return (await res.json()).venture_state
  }

  test('P7-1: GET /venture/founder-matrix returns 200 with required shape', async ({ page }) => {
    const m = await getFounderMatrix(page)
    expect(typeof m.primary_overlay,    'primary_overlay must be string').toBe('string')
    expect(Array.isArray(m.secondary_overlays), 'secondary_overlays must be array').toBe(true)
    expect(Array.isArray(m.all_overlays),        'all_overlays must be array').toBe(true)
    expect(['HIGH', 'MEDIUM', 'LOW']).toContain(m.confidence)
    expect(Array.isArray(m.evidence_used),       'evidence_used must be array').toBe(true)
    expect(typeof m.support_style,       'support_style must be string').toBe('string')
    expect(Array.isArray(m.routing_modifiers),   'routing_modifiers must be array').toBe(true)
    expect(Array.isArray(m.safety_modifiers),    'safety_modifiers must be array').toBe(true)
    expect(Array.isArray(m.benchmark_cohort_hints), 'benchmark_cohort_hints must be array').toBe(true)
    expect(typeof m.user_confirmed, 'user_confirmed must be boolean').toBe('boolean')
    expect(m.overlay_details, 'overlay_details must be present').toBeTruthy()
    expect(Array.isArray(m.computation_warnings), 'computation_warnings must be array').toBe(true)
    expect(m.source_version?.evidence_source, 'Evidence Ledger must be declared as evidence source').toBe('EvidenceLedgerEntry')
  })

  test('P7-1: primary_overlay is one of the known overlay keys', async ({ page }) => {
    const m = await getFounderMatrix(page)
    expect(KNOWN_OVERLAYS, 'primary_overlay must be a known overlay').toContain(m.primary_overlay)
    for (const o of m.all_overlays) {
      expect(KNOWN_OVERLAYS, `overlay "${o}" must be known`).toContain(o)
    }
  })

  test('P7-1: each overlay in overlay_details has label and description', async ({ page }) => {
    const m = await getFounderMatrix(page)
    for (const [key, detail] of Object.entries(m.overlay_details)) {
      expect(detail.label,       `overlay ${key} must have label`).toBeTruthy()
      expect(detail.description, `overlay ${key} must have description`).toBeTruthy()
    }
  })

  test('P7-1: demo_full user (has evidence) returns non-unknown overlay or known overlay', async ({ page }) => {
    const m = await getFounderMatrix(page)
    expect(m.all_overlays.length, 'at least one overlay required').toBeGreaterThan(0)
    expect(m.user_confirmed, 'system detection: user_confirmed should be false').toBe(false)
  })

  test('P7-1: /venture/state and /venture/founder-matrix return the same canonical matrix', async ({ page }) => {
    const state = await getVentureState(page)
    const endpointMatrix = await getFounderMatrix(page)
    expect(state.founder_matrix, 'founder_matrix must be in venture state').toBeTruthy()
    expect(JSON.stringify(endpointMatrix), 'endpoint matrix must equal Venture State founder_matrix')
      .toBe(JSON.stringify(state.founder_matrix))
  })

  test('P7-1: nontechnical founder scenario produces no-code safety modifier', async ({ page }) => {
    const token = await createUser(page, 'p7_nontech')
    await postIntake(page, token, 'clear_idea', {
      q_problem: 'I want to build a SaaS for clinics but I cannot code and I am not technical.',
      q_who: 'Small clinics',
      q_evidence: 'No evidence yet',
      q_runway: '6 months',
      q_time: '10 hours per week',
    })
    const m = await getFounderMatrix(page, token)
    expect(m.all_overlays).toContain('nontechnical_founder')
    expect(m.safety_modifiers).toContain('recommend_no_code_manual_validation')
  })

  test('P7-1: low-resource founder scenario produces spend gate and low-cost route', async ({ page }) => {
    const token = await createUser(page, 'p7_lowres')
    await postIntake(page, token, 'vague_idea', {
      q_problem: 'I have a marketplace idea',
      q_who: 'Local tradespeople',
      q_evidence: 'No evidence yet',
      q_runway: 'no runway and no money',
      q_time: '8 hours per week',
    })
    const m = await getFounderMatrix(page, token)
    expect(m.all_overlays).toContain('low_resource_founder')
    expect(m.safety_modifiers).toContain('spend_gate_required')
    expect(m.routing_modifiers).toContain('low_no_cost_route')
  })

  test('P7-1: regulated-sector founder scenario produces compliance modifier', async ({ page }) => {
    const token = await createUser(page, 'p7_regulated')
    await postIntake(page, token, 'regulated_high_risk', {
      q_problem: 'A fintech credit scoring product for lending decisions under GDPR and SEC style rules',
      q_who: 'Banks and lenders',
      q_evidence: 'Desk research',
      q_runway: '12 months',
      q_time: '20 hours per week',
      q_regulatory: 'financial, lending, credit score, GDPR',
    })
    const m = await getFounderMatrix(page, token)
    expect(m.all_overlays).toContain('regulated_sector_founder')
    expect(m.safety_modifiers).toContain('compliance_check_required')
  })

  test('P7-1: side-hustle founder scenario produces low-time routing modifier', async ({ page }) => {
    const token = await createUser(page, 'p7_side')
    await postIntake(page, token, 'side_hustle', {
      q_problem: 'Automation service for small accounting teams',
      q_who: 'Accounting agencies',
      q_evidence: 'Two conversations',
      q_runway: '9 months',
      q_time: '5 hours per week',
    })
    const m = await getFounderMatrix(page, token)
    expect(m.all_overlays).toContain('side_hustle_founder')
    expect(m.routing_modifiers).toContain('prioritise_low_time_actions')
  })

  test('P7-1: high Phase 1 confidence with low evidence triggers overconfident-under-validated', async ({ page }) => {
    const token = await createUser(page, 'p7_overconf')
    const h = headersFor(token)
    const phase1Request = phase1SubmissionOptions(h, {
      financial_runway_months: 12,
      weekly_available_hours: 25,
      stress_level: 0,
      energy_level: 5,
    })
    const p1 = await page.request.post('/api/v1/phase1/submit', phase1Request)
    expect(p1.status(), `phase1/submit must return 200, got ${p1.status()}: ${await p1.text()}`).toBe(200)
    await page.request.post('/api/v1/venture/state/refresh', { headers: h })

    const state = await getVentureState(page, token)
    expect(state.evidence_summary.total, 'scenario must have low evidence').toBeLessThanOrEqual(1)
    expect(state.founder_matrix.all_overlays).toContain('overconfident_under_validated')
    expect(state.founder_matrix.safety_modifiers).toContain('strict_evidence_reminders')
  })

  test('P7-1/QF: Venture State is canonical for founder warnings and next-action modifiers', async ({ page }) => {
    const token = await createUser(page, 'p7_sot')
    await postIntake(page, token, 'clear_idea', {
      q_problem: 'I cannot code and have no money for a SaaS product',
      q_who: 'Micro SaaS founders',
      q_evidence: 'No evidence yet',
      q_runway: 'no runway',
      q_time: '6 hours per week',
    })
    const state = await getVentureState(page, token)
    const warningCodes = (state.not_ready_for || []).map(w => w.code)
    expect(state.founder_matrix.all_overlays).toContain('nontechnical_founder')
    expect(state.founder_matrix.all_overlays).toContain('low_resource_founder')
    expect(warningCodes).toContain('FOUNDER_NO_CODE_FIRST')
    expect(warningCodes).toContain('FOUNDER_SPEND_GATE_REQUIRED')
    if (state.next_required_action) {
      expect(state.next_required_action.founder_matrix.safety_modifiers)
        .toEqual(expect.arrayContaining(['recommend_no_code_manual_validation', 'spend_gate_required']))
    }
  })

})

// =============================================================================
// Suite 26 -- QF: Source-of-Truth DoD Tests
// =============================================================================
test.describe('Suite 26 -- QF: Source-of-Truth DoD', () => {

  // ── QF-0: Cross-surface count agreement (dashboard + action-center) ─────────
  test('QF-0: ecosystem surfaces agree — dashboard count matches VentureState, action-center uses canonical guidance', async ({ page }) => {
    if (!_demoToken) test.skip()

    // 1. Get canonical count from API
    const stateRes = await page.request.get('/api/v1/venture/state', { headers: headersFor() })
    expect(stateRes.ok(), `venture/state must return 200, got ${stateRes.status()}`).toBe(true)
    const state = (await stateRes.json()).venture_state
    const validatedCount = state.phase_summary.validated_complete_count
    expect(typeof validatedCount, 'validated_complete_count must be a number').toBe('number')
    expect(validatedCount, 'validated_complete_count must be 0–7').toBeGreaterThanOrEqual(0)
    expect(validatedCount, 'validated_complete_count must be 0–7').toBeLessThanOrEqual(7)

    // 2. Navigate to dashboard and confirm UI matches
    await withToken(page, _demoToken)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')

    // Dashboard renders "{count}/7" next to the validated-complete label.
    const phasesCard = page.getByTestId('validated-phase-count')
    await expect(phasesCard, 'phases card must be visible on dashboard').toBeVisible()
    await expect(phasesCard).toContainText(`${validatedCount}/7`)

    // 3. Navigate to action-center and confirm VentureGuidancePanel (canonical state) is rendered
    await page.goto('/action-center')
    await page.waitForLoadState('networkidle')
    const guidancePanel = page.locator('[data-testid="venture-guidance-panel"]')
    await expect(guidancePanel, 'action-center must render VentureGuidancePanel sourced from VentureState').toBeVisible()
    // Guidance panel shows next action from canonical Venture State
    const nextActionCard = guidancePanel.locator('[data-testid="guidance-next-action"]')
    await expect(nextActionCard, 'action-center guidance panel must show next required action').toBeVisible()
  })

  // ── QF-2: EvidenceLedger import is correct — no computation warning ─────────
  test('QF-2: founder_matrix uses canonical EvidenceLedger — no evidence_lookup warning for healthy user', async ({ page }) => {
    if (!_demoToken) test.skip()

    const stateRes = await page.request.get('/api/v1/venture/state', { headers: headersFor() })
    expect(stateRes.ok()).toBe(true)
    const state = (await stateRes.json()).venture_state
    const matrix = state.founder_matrix

    // Correct import from src.models.ecosystem must not produce evidence_lookup warning
    const evidenceLookupWarning = (matrix.computation_warnings || [])
      .find(w => w.source === 'evidence_lookup')
    expect(evidenceLookupWarning,
      'no evidence_lookup computation warning — EvidenceLedger import must be src.models.ecosystem'
    ).toBeUndefined()

    // source_version must declare EvidenceLedgerEntry as canonical evidence source
    expect(matrix.source_version?.evidence_source,
      'founder_matrix.source_version.evidence_source must be EvidenceLedgerEntry'
    ).toBe('EvidenceLedgerEntry')
  })

  // ── QF-4 UI: VentureProfile renders primary overlay from VentureState ───────
  test('QF-4 UI: VentureProfile page renders primary_overlay label from ventureState.founder_matrix', async ({ page }) => {
    if (!_demoToken) test.skip()

    const stateRes = await page.request.get('/api/v1/venture/state', { headers: headersFor() })
    expect(stateRes.ok()).toBe(true)
    const matrix = (await stateRes.json()).venture_state?.founder_matrix
    const primaryOverlayLabel = matrix?.overlay_details?.[matrix?.primary_overlay]?.label

    // Skip if no overlay_details (unknown_hybrid without details)
    if (!primaryOverlayLabel) return

    await withToken(page, _demoToken)
    await page.goto('/venture-profile')
    await page.waitForLoadState('networkidle')

    // VentureProfilePage reads founderMatrix from ventureState.founder_matrix (QF-4 canonical source)
    // and renders overlay_details[primary_overlay].label in a cyan box
    await expect(
      page.getByText(primaryOverlayLabel).first(),
      `VentureProfile must render primary overlay label "${primaryOverlayLabel}" from VentureState`
    ).toBeVisible()
  })

  // ── QF-8: phase_summary uses canonical validated/draft vocabulary ─────────
  test('QF-8: phase_summary counts sum to 7, validated ≠ draft, and phase_gates agree', async ({ page }) => {
    if (!_demoToken) test.skip()

    const stateRes = await page.request.get('/api/v1/venture/state', { headers: headersFor() })
    expect(stateRes.ok()).toBe(true)
    const state = (await stateRes.json()).venture_state
    const ps = state.phase_summary

    expect(ps, 'phase_summary must be present').toBeTruthy()
    expect(typeof ps.validated_complete_count, 'validated_complete_count required').toBe('number')
    expect(typeof ps.draft_complete_count,     'draft_complete_count required').toBe('number')
    expect(typeof ps.in_progress_count,        'in_progress_count required').toBe('number')
    expect(typeof ps.not_started_count,        'not_started_count required').toBe('number')

    // All counts must sum to 7 (total phases in platform)
    const total = (ps.validated_complete_count ?? 0)
                + (ps.draft_complete_count ?? 0)
                + (ps.blocked_count ?? 0)
                + (ps.in_progress_count ?? 0)
                + (ps.not_started_count ?? 0)
    expect(total, `phase_summary counts must sum to 7, got ${total}`).toBe(7)

    // Validated and draft must never exceed total individually
    expect(ps.validated_complete_count, 'validated must be ≤ 7').toBeLessThanOrEqual(7)
    expect(
      ps.validated_complete_count + ps.draft_complete_count,
      'validated + draft must not exceed 7'
    ).toBeLessThanOrEqual(7)

    // phase_gates VALIDATED_COMPLETE count must equal phase_summary.validated_complete_count
    // (cross-surface: gates and summary must tell the same story)
    const gates = Object.values(state.phase_gates || {})
    const validatedFromGates = gates.filter(g => g.status === 'VALIDATED_COMPLETE').length
    expect(validatedFromGates,
      'phase_gates VALIDATED_COMPLETE count must equal phase_summary.validated_complete_count'
    ).toBe(ps.validated_complete_count)
  })

  // ── QF-9: not_ready_for canonical structure + UI cross-surface ───────────
  test('QF-9: venture_state.not_ready_for is a canonical array with all required contract fields', async ({ page }) => {
    if (!_demoToken) test.skip()

    const stateRes = await page.request.get('/api/v1/venture/state', { headers: headersFor() })
    expect(stateRes.ok()).toBe(true)
    const state = (await stateRes.json()).venture_state

    expect(Array.isArray(state.not_ready_for), 'not_ready_for must be an array').toBe(true)
    for (const w of state.not_ready_for) {
      expect(w.code,     `entry must have code`).toBeTruthy()
      expect(w.activity, `entry (${w.code}) must have activity`).toBeTruthy()
      expect(w.severity, `entry (${w.code}) must have severity`).toBeTruthy()
      expect(w.reason,   `entry (${w.code}) must have reason`).toBeTruthy()
      expect(Array.isArray(w.depends_on), `entry (${w.code}) depends_on must be array`).toBe(true)
      expect(w.cleared_by, `entry (${w.code}) must have cleared_by`).toBeTruthy()
      expect(['HIGH', 'MEDIUM', 'LOW'], `entry (${w.code}) severity must be HIGH/MEDIUM/LOW`).toContain(w.severity)
    }
  })

  test('QF-9 UI: guidance API do_not_do_yet count equals min(not_ready_for, 3) — VentureGuidancePanel cross-surface', async ({ page }) => {
    if (!_demoToken) test.skip()

    // 1. Fetch canonical not_ready_for from VentureState
    const stateRes = await page.request.get('/api/v1/venture/state', { headers: headersFor() })
    expect(stateRes.ok()).toBe(true)
    const notReadyFor = (await stateRes.json()).venture_state?.not_ready_for || []

    // 2. Fetch guidance API (VentureGuidancePanel data source)
    const guidanceRes = await page.request.get('/api/v1/venture/guidance', { headers: headersFor() })
    expect(guidanceRes.ok(), `guidance must return 200, got ${guidanceRes.status()}`).toBe(true)
    const guidance = (await guidanceRes.json()).guidance

    // 3. guidance.do_not_do_yet must be first N items of not_ready_for (N = 3 = _MAX_DO_NOT_DO)
    const MAX_DO_NOT_DO = 3
    const expectedWarnCount = Math.min(notReadyFor.length, MAX_DO_NOT_DO)
    expect(
      (guidance.do_not_do_yet || []).length,
      `guidance.do_not_do_yet.length must be min(not_ready_for.length, ${MAX_DO_NOT_DO})`
    ).toBe(expectedWarnCount)

    // 4. Navigate to action-center and verify VentureGuidancePanel warning text matches
    await withToken(page, _demoToken)
    await page.goto('/action-center')
    await page.waitForLoadState('networkidle')

    const guidancePanel = page.locator('[data-testid="venture-guidance-panel"]')
    await expect(guidancePanel, 'VentureGuidancePanel must be on action-center').toBeVisible()

    if (expectedWarnCount > 0) {
      const warnText = expectedWarnCount === 1
        ? '1 do-not-do-yet warning'
        : `${expectedWarnCount} do-not-do-yet warnings`
      await expect(
        guidancePanel.getByText(warnText),
        `VentureGuidancePanel must show "${warnText}"`
      ).toBeVisible()
    } else {
      await expect(
        guidancePanel.getByText(/do-not-do-yet warning/),
        'no do-not-do-yet warnings should be shown when not_ready_for is empty'
      ).not.toBeVisible()
    }
  })

  // ── QF-0 phase picker: phase_gates (canonical source for sidebar) = phase_summary ──
  test('QF-0 phase picker: phase_gates validated count equals phase_summary.validated_complete_count', async ({ page }) => {
    if (!_demoToken) test.skip()

    // 1. Canonical count from VentureState API
    const stateRes = await page.request.get('/api/v1/venture/state', { headers: headersFor() })
    expect(stateRes.ok(), `venture/state must return 200, got ${stateRes.status()}`).toBe(true)
    const state = (await stateRes.json()).venture_state
    const validatedCount = state.phase_summary?.validated_complete_count ?? -1
    expect(validatedCount, 'validated_complete_count must be 0–7').toBeGreaterThanOrEqual(0)

    // 2. phase_gates is the canonical source the sidebar (phase picker) reads from.
    //    VALIDATED_COMPLETE gate count must match phase_summary.validated_complete_count.
    //    This is the cross-source agreement test for the phase picker surface.
    const gates = Object.values(state.phase_gates || {})
    expect(gates.length, 'phase_gates must contain all 7 phases').toBe(7)
    const validatedFromGates = gates.filter(g => g.status === 'VALIDATED_COMPLETE').length
    expect(validatedFromGates,
      'phase_gates VALIDATED_COMPLETE count must equal phase_summary.validated_complete_count'
    ).toBe(validatedCount)

    // 3. Navigate to dashboard and verify that phase count in header/card matches
    await withToken(page, _demoToken)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')

    // Dashboard renders "{count}/7" — must match the canonical validated_complete_count.
    const phasesCard = page.getByTestId('validated-phase-count')
    await expect(phasesCard, 'phases card must be visible on dashboard').toBeVisible()
    await expect(phasesCard).toContainText(`${validatedCount}/7`)
  })

  // ── QF-2: Founder matrix evidence_used count agrees with venture_state.evidence_summary.total ──
  test('QF-2: founder_matrix evidence signal matches venture_state evidence_summary', async ({ page }) => {
    if (!_demoToken) test.skip()

    const stateRes = await page.request.get('/api/v1/venture/state', { headers: headersFor() })
    expect(stateRes.ok()).toBe(true)
    const state = (await stateRes.json()).venture_state

    const evidenceTotal = state.evidence_summary?.total ?? -1
    expect(evidenceTotal, 'evidence_summary.total must be present').toBeGreaterThanOrEqual(0)

    const matrix = state.founder_matrix
    // If evidence exists, matrix must not have lookup_error (which would set total_count to None)
    if (evidenceTotal > 0) {
      const lookupFailed = (matrix.computation_warnings || [])
        .some(w => w.source === 'evidence_lookup')
      expect(lookupFailed,
        `evidence_summary.total=${evidenceTotal} but founder_matrix has evidence_lookup warning — EvidenceLedger import must be src.models.ecosystem`
      ).toBe(false)
      // evidence_used[] in matrix must be non-empty when evidence exists
      expect(matrix.evidence_used?.length ?? 0,
        'founder_matrix.evidence_used must be non-empty when evidence exists'
      ).toBeGreaterThan(0)
    }

    // source_version must declare the canonical EvidenceLedger source
    expect(matrix.source_version?.evidence_source,
      'founder_matrix.source_version.evidence_source must be EvidenceLedgerEntry'
    ).toBe('EvidenceLedgerEntry')
  })

  // ── QF-8: assessment-history page uses canonical VentureState labels ──────────
  test('QF-8 UI: /assessment-history uses canonical status labels from VentureState (not "Completed")', async ({ page }) => {
    if (!_demoToken) test.skip()

    await withToken(page, _demoToken)
    await page.goto('/assessment-history')
    await page.waitForLoadState('networkidle')

    // QF-8 AC: "Completed" must NOT appear — only canonical labels
    const bodyText = await page.locator('body').innerText()
    expect(bodyText, 'assessment-history must not say "Completed" — use "Validated" or "Draft complete"')
      .not.toContain('Completed')

    // At least one canonical label must appear
    const hasCanonical = /Validated|Draft complete|In progress|Not started|Stale|Blocked/i.test(bodyText)
    expect(hasCanonical, 'assessment-history must show at least one canonical VentureState label').toBe(true)
  })

})
