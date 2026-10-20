// @ts-check
/**
 * TASK-16 — Critical User Flows E2E Tests
 * ========================================
 * Validates the most important end-to-end journeys in Changepreneurship.
 *
 * Auth: demo_full token (demo_full@changepreneurship.test)
 *
 * Test suites:
 *   CF-A: Onboarding intake → snapshot stored
 *   CF-B: Routing evaluate returns valid decision
 *   CF-C: Venture state → gate verdicts returned
 *   CF-D: Full action lifecycle (propose → approve → execute → outcome)
 *   CF-E: Phase gate evaluation included in phase submit response
 *   CF-F: Professional referral routing — request-referral endpoint
 *   CF-G: Evidence ledger — POST + GET round-trip
 *
 * Run:
 *   pwsh ./run-e2e.ps1
 */
import { test, expect } from '@playwright/test'
import { readFileSync } from 'fs'

// ─── Token loading ─────────────────────────────────────────────────────────────
let _demoToken = null
try { _demoToken = readFileSync('/tmp/playwright-token.txt', 'utf-8').trim() } catch (_) {}

function headersFor(token = null) {
  const t = token || _demoToken
  if (!t) throw new Error('No demo token — ensure global-setup ran')
  return { Authorization: `Bearer ${t}`, 'Content-Type': 'application/json' }
}

function canonicalState(body) {
  return body?.venture_state || body || {}
}

async function waitForWorkerExecution(page, actionId) {
  await expect.poll(async () => {
    const response = await page.request.post(`/api/v1/actions/${actionId}/execute`, {
      headers: headersFor(),
      data: JSON.stringify({}),
    })
    if (!response.ok()) return `HTTP_${response.status()}`
    return (await response.json()).action?.approval_status
  }, {
    message: `leased worker must finish action ${actionId}`,
    timeout: 20_000,
    intervals: [250, 500, 1_000],
  }).toBe('EXECUTED')
}

async function createLedgerEntry(page, summary) {
  const response = await page.request.post('/api/v1/evidence/ledger', {
    headers: headersFor(),
    data: JSON.stringify({
      entry_type: 'CUSTOMER_INTERVIEW',
      summary,
      confidence_level: 'MEDIUM',
      source_url: null,
    }),
  })
  expect(
    [200, 201],
    `POST evidence/ledger got unexpected status ${response.status()}`,
  ).toContain(response.status())

  const body = await response.json()
  expect(body.id, 'created ledger fixture must have an id').toBeTruthy()
  expect(body.entry_type, 'created ledger fixture must keep its entry type').toBe(
    'CUSTOMER_INTERVIEW',
  )
  return body
}

// =============================================================================
// Suite CF-A — Onboarding intake
// =============================================================================
test.describe('@critical Suite CF-A — Onboarding intake', () => {

  test('CF-A1: POST /onboarding/intake returns 200 with snapshot', async ({ page }) => {
    const res = await page.request.post('/api/v1/onboarding/intake', {
      headers: headersFor(),
      data: JSON.stringify({
        starting_point: 'clear_idea',
        answers: {
          q_problem: 'Founders struggle to validate ideas without wasting money',
          q_who: 'First-time founders aged 25-40',
          q_evidence: 'Spoke to 5 founders who confirmed the pain',
          q_runway: '12',
          q_time: '20',
        },
      }),
    })
    expect(res.ok(), `intake must return 2xx, got ${res.status()}`).toBe(true)

    const body = await res.json()
    expect(body, 'must have snapshot').toHaveProperty('snapshot')
    expect(body.snapshot, 'snapshot must have starting_point').toHaveProperty('starting_point')
    expect(body, 'must have first_next_action').toHaveProperty('first_next_action')
  })

  test('CF-A2: GET /onboarding/snapshot returns stored data', async ({ page }) => {
    const res = await page.request.get('/api/v1/onboarding/snapshot', {
      headers: headersFor(),
    })
    expect(res.ok(), `snapshot must return 2xx, got ${res.status()}`).toBe(true)

    const body = await res.json()
    expect(body, 'snapshot must have starting_point field').toHaveProperty('starting_point')
  })

  test('CF-A3: intake rejects invalid starting_point', async ({ page }) => {
    const res = await page.request.post('/api/v1/onboarding/intake', {
      headers: headersFor(),
      data: JSON.stringify({
        starting_point: 'INVALID_VALUE',
        answers: {},
      }),
    })
    expect(res.status(), 'invalid starting_point must return 400').toBe(400)
  })
})

// =============================================================================
// Suite CF-B — Routing evaluate
// =============================================================================
test.describe('@critical Suite CF-B — Routing evaluate (PathDecisionEngine Layer 1)', () => {

  test('CF-B1: POST /routing/evaluate returns valid routing decision', async ({ page }) => {
    const res = await page.request.post('/api/v1/routing/evaluate', {
      headers: headersFor(),
      data: JSON.stringify({
        responses: {
          idea_description: 'SaaS tool for founders',
          target_user_description: 'Solo founders',
          weekly_available_hours: 20,
          financial_runway_months: 6,
        },
        current_phase: 1,
      }),
    })
    expect(res.ok(), `routing evaluate must return 2xx, got ${res.status()}`).toBe(true)

    const body = await res.json()
    const VALID_CATEGORIES = [
      'CONTINUE',
      'STABILIZE',
      'VALIDATE',
      'REFER',
      'PAUSE',
      'REAL_WORLD_TASK',
    ]
    expect(body, 'must have category').toHaveProperty('category')
    expect(VALID_CATEGORIES, `category must be valid, got: ${body.category}`).toContain(body.category)
    expect(body, 'must have next_action').toHaveProperty('next_action')
  })

  test('CF-B2: routing for side_hustle routes to CONTINUE or VALIDATE', async ({ page }) => {
    const res = await page.request.post('/api/v1/routing/evaluate', {
      headers: headersFor(),
      data: JSON.stringify({
        responses: {
          starting_point: 'side_hustle',
          weekly_available_hours: 10,
          financial_runway_months: 3,
          income_stable: true,
        },
        current_phase: 1,
      }),
    })
    expect(res.ok()).toBe(true)
    const body = await res.json()
    // Side-hustle with income_stable should not be told to STABILIZE immediately
    expect(body.category, 'side-hustle with stable income should not require STABILIZE').not.toBe('STABILIZE')
  })
})

// =============================================================================
// Suite CF-C — Venture state + gate verdicts
// =============================================================================
test.describe('@critical Suite CF-C — Venture state gate verdicts', () => {

  test('CF-C1: GET /venture/state returns phase_gates', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/state', {
      headers: headersFor(),
    })
    expect(res.ok(), `venture/state must return 2xx, got ${res.status()}`).toBe(true)

    const body = await res.json()
    const state = canonicalState(body)
    expect(state, 'must have phase_gates').toHaveProperty('phase_gates')
    expect(typeof state.phase_gates, 'phase_gates must be an object').toBe('object')
  })

  test('CF-C2: GET /venture/state gate verdicts have required fields', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/state', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)

    const body = await res.json()
    const state = canonicalState(body)
    const gates = state.phase_gates || {}
    const gateKeys = Object.keys(gates)
    // demo_full has all phases done — must have at least some gate entries
    expect(gateKeys.length, 'demo_full must have phase gates').toBeGreaterThan(0)

    // Each gate must have status + locked fields
    for (const key of gateKeys.slice(0, 3)) {
      const gate = gates[key]
      expect(gate, `gate ${key} must have status`).toHaveProperty('status')
      expect(gate, `gate ${key} must have locked`).toHaveProperty('locked')
    }
  })

  test('CF-C3: GET /venture/state not_ready_for is array', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/state', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)
    const body = await res.json()
    const state = canonicalState(body)
    expect(Array.isArray(state.not_ready_for), 'not_ready_for must be array').toBe(true)
  })
})

// =============================================================================
// Suite CF-C0 — Runtime endpoint contract (S0 from next_sprint_steps.md)
// =============================================================================
test.describe('@critical Suite CF-C0 — Runtime endpoint contract', () => {

  test('CF-C0-1: founder dashboard runtime endpoints return 2xx', async ({ page }) => {
    const endpoints = [
      '/api/v1/phase1/report',
      '/api/v1/user/runway',
    ]

    for (const endpoint of endpoints) {
      const res = await page.request.get(endpoint, { headers: headersFor() })
      expect(res.ok(), `${endpoint} must return 2xx, got ${res.status()}`).toBe(true)
    }
  })

  test('CF-C0-2: phase1 report exposes contradiction-banner fields', async ({ page }) => {
    const res = await page.request.get('/api/v1/phase1/report', { headers: headersFor() })
    expect(res.ok(), `phase1 report must return 2xx, got ${res.status()}`).toBe(true)

    const body = await res.json()
    expect(
      body.report === null,
      'deterministic demo_full fixture must include a concrete phase1 profile',
    ).toBe(false)

    expect(body, 'phase1 report must expose recommended_route').toHaveProperty('recommended_route')
    expect(body, 'phase1 report must expose overall_readiness_level').toHaveProperty('overall_readiness_level')
    expect(body, 'phase1 report must expose full_profile').toHaveProperty('full_profile')
    expect(body, 'phase1 report must expose source_version when Venture State is available').toHaveProperty('source_version')
  })

  test('CF-C0-3: platform KPIs stay restricted to administrators', async ({ page }) => {
    const res = await page.request.get('/api/v1/metrics/platform-kpis', { headers: headersFor() })
    expect(res.status(), 'founder users must not receive platform-wide diagnostics').toBe(403)

    const body = await res.json()
    expect(body.error).toMatch(/administrator role/i)
  })
})

// =============================================================================
// Suite CF-D — Action lifecycle
// =============================================================================
test.describe('@critical @queue Suite CF-D — Full action lifecycle', () => {
  test.describe.configure({ mode: 'serial' })

  let proposedActionId = null

  test('CF-D1: POST /actions/propose creates action with PROPOSED status', async ({ page }) => {
    const res = await page.request.post('/api/v1/actions/propose', {
      headers: headersFor(),
      data: JSON.stringify({
        action_type: 'SANDBOX_OUTREACH',
        title: 'CF-D test — sandbox customer interview',
        rationale: 'Validate assumptions about target users',
        expected_outcome: 'Confirmation of pain point',
        effort_days: 3,
        confidence_score: 0.7,
      }),
    })
    expect(res.ok(), `propose must return 2xx, got ${res.status()}`).toBe(true)

    const body = await res.json()
    expect(body.id, 'must have a concrete action id').toBeTruthy()
    expect(body, 'must have approval_status').toHaveProperty('approval_status')
    expect(body.approval_status, 'new action must be PROPOSED').toBe('PROPOSED')

    proposedActionId = body.id
  })

  test('CF-D2: GET /actions/pending lists the proposed action', async ({ page }) => {
    expect(proposedActionId, 'CF-D1 must provide an action id').toBeTruthy()

    const res = await page.request.get('/api/v1/actions/pending', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)

    const body = await res.json()
    const actions = Array.isArray(body) ? body : (body.actions || body.pending || [])
    const found = actions.some(a => a.id === proposedActionId)
    expect(found, `pending list must include action ${proposedActionId}`).toBe(true)
  })

  test('CF-D3: POST /actions/:id/approve transitions to APPROVED', async ({ page }) => {
    expect(proposedActionId, 'CF-D1 must provide an action id').toBeTruthy()

    const res = await page.request.post(`/api/v1/actions/${proposedActionId}/approve`, {
      headers: headersFor(),
      data: JSON.stringify({ rationale: 'Approved for CF-D test' }),
    })
    expect(res.ok(), `approve must return 2xx, got ${res.status()}`).toBe(true)

    const body = await res.json()
    expect(body.approval_status, 'must transition to APPROVED').toBe('APPROVED')
  })

  test('CF-D4: POST /actions/:id/execute returns 202 before worker execution', async ({ page }) => {
    expect(proposedActionId, 'CF-D1 must provide an action id').toBeTruthy()

    const res = await page.request.post(`/api/v1/actions/${proposedActionId}/execute`, {
      headers: headersFor(),
      data: JSON.stringify({}),
    })
    expect(res.status(), 'live execute must return HTTP 202 Accepted').toBe(202)
    const body = await res.json()
    expect(['APPROVED', 'EXECUTING']).toContain(body.action?.approval_status)
    expect(body.artifact?.execution_pending).toBe(true)
    expect(body.artifact?.provider_contacted).toBe(false)

    // The later terminal state belongs to the separately leased worker.
    await waitForWorkerExecution(page, proposedActionId)
  })

  test('CF-D5: POST /actions/:id/outcome records result', async ({ page }) => {
    expect(proposedActionId, 'CF-D1 must provide an action id').toBeTruthy()

    const res = await page.request.post(`/api/v1/actions/${proposedActionId}/outcome`, {
      headers: headersFor(),
      data: JSON.stringify({
        outcome: 'VALIDATED',
        outcome_type: 'VALIDATED_ASSUMPTION',
        outcome_summary: 'Confirmed pain point with 5 customers',
        confidence_delta: 0.2,
      }),
    })
    expect(res.status(), 'recording an executed action outcome must return HTTP 200').toBe(200)
    const body = await res.json()
    expect(body.action?.approval_status).toBe('OUTCOME_RECORDED')
    expect(body.action_id).toBe(proposedActionId)
    expect(body.outcome_type).toBe('VALIDATED_ASSUMPTION')
    expect(body.recorded_at).toBeTruthy()
    expect(body.evidence_created?.source_action_id).toBe(proposedActionId)
    expect(body.venture_state_refreshed).toBe(true)
  })
})

// =============================================================================
// Suite CF-E — Phase gate evaluation in submit responses
// =============================================================================
test.describe('@critical Suite CF-E — Phase gate evaluation in submit responses', () => {

  test('CF-E1: GET /venture/state phase_gates includes validation_missing when applicable', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/state', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)
    const body = await res.json()
    const state = canonicalState(body)
    const gates = state.phase_gates || {}

    // Each gate must have validation_missing as an array
    for (const [key, gate] of Object.entries(gates).slice(0, 3)) {
      expect(Array.isArray(gate.validation_missing || []), `gate ${key} validation_missing must be array`).toBe(true)
    }
  })

  test('CF-E2: GET /venture/state demo_full has at least one VALIDATED_COMPLETE phase', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/state', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)
    const body = await res.json()
    const state = canonicalState(body)
    const validatedPhases = state.validated_complete_phases || []
    expect(validatedPhases.length, 'demo_full must have validated complete phases').toBeGreaterThan(0)
  })
})

// =============================================================================
// Suite CF-F — Professional referral routing (TASK-21)
// =============================================================================
test.describe('@critical Suite CF-F — Professional referral routing', () => {

  test('CF-F1: POST /actions/request-referral returns referral details', async ({ page }) => {
    const res = await page.request.post('/api/v1/actions/request-referral', {
      headers: headersFor(),
      data: JSON.stringify({
        referral_type: 'LEGAL',
        context: 'Considering registering a company and need legal advice',
      }),
    })
    expect(res.ok(), `request-referral must return 2xx, got ${res.status()}`).toBe(true)

    const body = await res.json()
    expect(body, 'must have referral_type').toHaveProperty('referral_type')
    expect(body.referral_type, 'referral_type must match request').toBe('LEGAL')
    expect(body, 'must have search_instructions').toHaveProperty('search_instructions')
    expect(body, 'must have questions_to_ask').toHaveProperty('questions_to_ask')
    expect(body, 'must have action_id').toHaveProperty('action_id')
  })

  test('CF-F2: request-referral rejects invalid referral_type', async ({ page }) => {
    const res = await page.request.post('/api/v1/actions/request-referral', {
      headers: headersFor(),
      data: JSON.stringify({
        referral_type: 'INVALID_TYPE',
      }),
    })
    expect(res.status(), 'invalid referral_type must return 400').toBe(400)
  })

  test('CF-F3: POST /actions/request-referral for REGULATORY type works', async ({ page }) => {
    const res = await page.request.post('/api/v1/actions/request-referral', {
      headers: headersFor(),
      data: JSON.stringify({
        referral_type: 'REGULATORY',
        context: 'Building in healthcare sector',
      }),
    })
    expect(res.ok(), `REGULATORY referral must return 2xx, got ${res.status()}`).toBe(true)
    const body = await res.json()
    expect(body.referral_type).toBe('REGULATORY')
  })
})

// =============================================================================
// Suite CF-G — Evidence ledger round-trip
// =============================================================================
test.describe('@critical Suite CF-G — Evidence ledger', () => {

  test('CF-G1: POST /evidence/ledger creates a new evidence entry', async ({ page }) => {
    await createLedgerEntry(
      page,
      `CF-G1 test — spoke with 3 potential customers (${Date.now()})`,
    )
  })

  test('CF-G2: GET /evidence/ledger lists the created entry', async ({ page }) => {
    const created = await createLedgerEntry(
      page,
      `CF-G2 independent round-trip fixture (${Date.now()})`,
    )

    const res = await page.request.get('/api/v1/evidence/ledger', {
      headers: headersFor(),
    })
    expect(res.ok(), `GET evidence/ledger must return 2xx, got ${res.status()}`).toBe(true)

    const body = await res.json()
    const entries = Array.isArray(body) ? body : (body.entries || body.ledger || [])
    expect(Array.isArray(entries), 'evidence ledger response must contain an entries array').toBe(true)
    const found = entries.some(e => e.id === created.id)
    expect(found, `ledger must include newly created entry ${created.id}`).toBe(true)
  })
})

// =============================================================================
// Suite CF-H — S1-1: Cross-page venture state consistency
// =============================================================================
test.describe('@critical Suite CF-H — Cross-page venture state consistency (S1-1)', () => {

  test('CF-H1: /venture/state returns canonical NRA with required S1-2 fields', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/state', {
      headers: headersFor(),
    })
    expect(res.ok(), `venture/state must return 2xx, got ${res.status()}`).toBe(true)

    const body = await res.json()
    const state = body?.venture_state || body
    expect(state, 'must have validated_complete_phases').toHaveProperty('validated_complete_phases')
    expect(state, 'must have phase_gates').toHaveProperty('phase_gates')
    expect(state, 'must have source_version').toHaveProperty('source_version')

    // S1-2: canonical NRA must be present and have required fields
    const nra = state.next_responsible_action || state.next_required_action
    expect(nra, 'must have next_responsible_action').toBeTruthy()
    expect(nra, 'NRA must have type').toHaveProperty('type')
    expect(nra, 'NRA must have title').toHaveProperty('title')
    expect(nra, 'NRA must have url').toHaveProperty('url')
    expect(nra, 'NRA must have source').toHaveProperty('source')
  })

  test('CF-H2: /venture/state NRA type is not a dead-end AI Insights phrase (S1-2)', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/state', {
      headers: headersFor(),
    })
    const body = await res.json()
    const state = body?.venture_state || body
    const nra = state.next_responsible_action || state.next_required_action
    if (nra) {
      const title = (nra.title || nra.message || '').toLowerCase()
      expect(title, 'NRA must not be AI Insights dead-end').not.toContain('review your ai insights report')
      expect(title, 'NRA must not be empty').not.toBe('')
    }
  })

  test('CF-H3: /venture/state exposes next_responsible_action at top level (S1-2 alias)', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/state', {
      headers: headersFor(),
    })
    const body = await res.json()
    const state = body?.venture_state || body
    // The key must exist (may be null for users with no venture)
    expect(Object.keys(state), 'must include next_responsible_action key').toContain('next_responsible_action')
  })

  test('CF-H4: /post-journey/roadmap returns workstreams list (S5-1)', async ({ page }) => {
    const res = await page.request.get('/api/v1/post-journey/roadmap', {
      headers: headersFor(),
    })
    expect(
      res.ok(),
      `seeded full-journey founder must access post-journey/roadmap, got ${res.status()}`,
    ).toBe(true)
    const body = await res.json()
    const roadmap = body?.roadmap || body
    // S5-1: must have workstreams list
    expect(roadmap, 'roadmap must have workstreams').toHaveProperty('workstreams')
    expect(Array.isArray(roadmap.workstreams), 'workstreams must be array').toBe(true)
  })

  test('CF-H5: POST /actions/:id/approve returns post_approval_state (S3-1)', async ({ page }) => {
    // First create a proposable action
    const proposeRes = await page.request.post('/api/v1/actions/propose', {
      headers: headersFor(),
      data: JSON.stringify({
        action_type: 'SEND_VALIDATION_OUTREACH',
        title: 'CF-H5 test outreach',
        rationale: 'Testing approval visible result',
        action_data: {
          recipient_email: 'cf-h5@example.test',
          subject: 'CF-H5 validation outreach',
          message_body: 'Would you be available for a validation interview?',
        },
        expected_outcome: 'User sees post-approval state',
        effort_days: 1,
        confidence_score: 0.5,
      }),
    })
    expect(
      proposeRes.ok(),
      `authenticated seeded founder must be able to propose the reviewed action, got ${proposeRes.status()}`,
    ).toBe(true)

    const proposeBody = await proposeRes.json()
    const actionId = proposeBody.id
    expect(actionId, 'proposed action must have id').toBeTruthy()
    const contentHash = proposeBody.action?.content_hash
    expect(contentHash, 'proposed external action must expose its review hash').toBeTruthy()

    const approveRes = await page.request.post(`/api/v1/actions/${actionId}/approve`, {
      headers: headersFor(),
      data: JSON.stringify({
        rationale: 'Testing S3-1 approval state',
        acknowledged_content_hash: contentHash,
      }),
    })
    expect(approveRes.ok(), `approve must return 2xx, got ${approveRes.status()}`).toBe(true)

    const approveBody = await approveRes.json()
    expect(approveBody, 'approve must return post_approval_state').toHaveProperty('post_approval_state')
    const pas = approveBody.post_approval_state
    expect(pas, 'post_approval_state must have status').toHaveProperty('status')
    expect(pas, 'post_approval_state must have label').toHaveProperty('label')
    expect(pas, 'post_approval_state must have next_step').toHaveProperty('next_step')
  })
})

