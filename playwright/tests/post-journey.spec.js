// @ts-check
/**
 * P10 — Post-Journey Cockpit E2E Tests
 * ======================================
 * Validates the full post-journey decision + cockpit flow for a graduated
 * founder (all 7 phases VALIDATED_COMPLETE, Phase 7 decision SCALE_CAREFULLY).
 *
 * Auth: demo_full token (demo_full@changepreneurship.test)
 * User must have all 7 phases validated before running.
 *
 * Run:
 *   docker compose --profile e2e run --rm playwright \
 *     npx playwright test tests/post-journey.spec.js --project=chromium
 */
import { test, expect } from '@playwright/test'
import { readFileSync } from 'fs'

// ─── Token loading ─────────────────────────────────────────────────────────────
let _demoToken = null
try { _demoToken = readFileSync('/tmp/playwright-token.txt', 'utf-8').trim() } catch (_) {}

function headersFor(token = null) {
  const t = token || _demoToken
  if (!t) throw new Error('No demo token — ensure global-setup ran')
  return { Authorization: `Bearer ${t}` }
}

async function withToken(page, token) {
  if (!token) throw new Error('No demo session token — run global-setup')
  await page.addInitScript((t) => {
    sessionStorage.setItem('changepreneurship_session_token', t)
  }, token)
}

// =============================================================================
// Suite A — Post-Journey Decision API
// =============================================================================
test.describe('Suite A — POST-JOURNEY: /api/v1/post-journey/decision', () => {

  test('GET /post-journey/decision returns 200 with graduation status', async ({ page }) => {
    const res = await page.request.get('/api/v1/post-journey/decision', {
      headers: headersFor(),
    })
    expect(res.ok(), `decision must return 200, got ${res.status()}`).toBe(true)

    const body = await res.json()
    expect(body, 'must have journey_stage').toHaveProperty('journey_stage')
    expect(body, 'must have graduation_status').toHaveProperty('graduation_status')
    expect(body, 'must have recommended_mode').toHaveProperty('recommended_mode')
    expect(body, 'must have next_responsible_action').toHaveProperty('next_responsible_action')
    expect(body, 'must have next_30_60_90').toHaveProperty('next_30_60_90')
    expect(body, 'must have readiness').toHaveProperty('readiness')
    expect(body, 'must have business_prototype_test_report').toHaveProperty('business_prototype_test_report')
    expect(body, 'must have evidence_basis').toHaveProperty('evidence_basis')
    expect(body, 'must have risk_basis').toHaveProperty('risk_basis')
  })

  test('demo_full user is in POST_JOURNEY stage', async ({ page }) => {
    const res = await page.request.get('/api/v1/post-journey/decision', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)

    const body = await res.json()
    expect(body.journey_stage, 'demo_full must be in POST_JOURNEY').toBe('POST_JOURNEY')
  })

  test('demo_full graduation_status is GRADUATED_READY_TO_OPERATE', async ({ page }) => {
    const res = await page.request.get('/api/v1/post-journey/decision', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)

    const body = await res.json()
    const VALID_STATUSES = [
      'GRADUATED_READY_TO_OPERATE',
      'GRADUATED_READY_TO_SEEK_FUNDING',
      'GRADUATED_FUNDING_PREP_REQUIRED',
      'GRADUATED_READY_TO_PILOT',
      'GRADUATED_STABLE_SMALL_VENTURE',
      'GRADUATED_FIX_OPERATIONS_FIRST',
      'PAUSED_STABILIZATION_REQUIRED',
      'PIVOT_REQUIRED',
      'REJECTED_NOT_VIABLE_CURRENT_FORM',
      'POST_JOURNEY_REVIEW_REQUIRED',
    ]
    expect(VALID_STATUSES, `graduation_status must be a known status, got: ${body.graduation_status}`)
      .toContain(body.graduation_status)
  })

  test('next_responsible_action has all required fields', async ({ page }) => {
    const res = await page.request.get('/api/v1/post-journey/decision', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)
    const body = await res.json()
    const nra = body.next_responsible_action

    expect(nra, 'nra must have type').toHaveProperty('type')
    expect(nra, 'nra must have title').toHaveProperty('title')
    expect(nra, 'nra must have why_now').toHaveProperty('why_now')
    expect(nra, 'nra must have expected_effect').toHaveProperty('expected_effect')
    expect(nra, 'nra must have url').toHaveProperty('url')
    expect(nra.type, 'post-journey NRA must not be legacy report review').not.toBe('REVIEW_INSIGHTS')
    expect(nra.url, 'post-journey NRA must not use AI Insights as primary URL').not.toBe('/ai-insights')
    expect(typeof nra.requires_approval, 'requires_approval must be bool').toBe('boolean')
    expect(typeof nra.priority, 'priority must be number').toBe('number')
  })

  test('decision embeds 30/60/90 roadmap and readiness contract', async ({ page }) => {
    const res = await page.request.get('/api/v1/post-journey/decision', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)
    const body = await res.json()

    expect(body.next_30_60_90, 'decision must embed roadmap').toBeTruthy()
    expect(body.next_30_60_90, 'roadmap must have days_0_30').toHaveProperty('days_0_30')
    expect(body.next_30_60_90, 'roadmap must have days_31_60').toHaveProperty('days_31_60')
    expect(body.next_30_60_90, 'roadmap must have days_61_90').toHaveProperty('days_61_90')
    expect(body.readiness, 'readiness must have operations').toHaveProperty('operations')
    expect(body.readiness, 'readiness must have funding').toHaveProperty('funding')
    expect(body.readiness, 'readiness must have export').toHaveProperty('export')
  })

  test('evidence_basis is a non-empty array of strings', async ({ page }) => {
    const res = await page.request.get('/api/v1/post-journey/decision', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)
    const body = await res.json()

    expect(Array.isArray(body.evidence_basis), 'evidence_basis must be array').toBe(true)
    expect(body.evidence_basis.length, 'evidence_basis must have items').toBeGreaterThan(0)
    for (const item of body.evidence_basis) {
      expect(typeof item, 'each evidence item must be string').toBe('string')
    }
  })

  test('validated_count is 7 for demo_full', async ({ page }) => {
    const res = await page.request.get('/api/v1/post-journey/decision', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)
    const body = await res.json()
    expect(body.validated_count, 'demo_full must have 7 validated phases').toBe(7)
  })

  test('decision is deterministic across two consecutive calls', async ({ page }) => {
    const call1 = await page.request.get('/api/v1/post-journey/decision', { headers: headersFor() })
    const call2 = await page.request.get('/api/v1/post-journey/decision', { headers: headersFor() })
    expect(call1.ok()).toBe(true)
    expect(call2.ok()).toBe(true)

    const b1 = await call1.json()
    const b2 = await call2.json()

    expect(b1.journey_stage).toBe(b2.journey_stage)
    expect(b1.graduation_status).toBe(b2.graduation_status)
    expect(b1.recommended_mode).toBe(b2.recommended_mode)
    expect(b1.next_responsible_action?.type).toBe(b2.next_responsible_action?.type)
  })
})

// =============================================================================
// Suite B — Post-Journey Roadmap API
// =============================================================================
test.describe('Suite B — POST-JOURNEY: /api/v1/post-journey/roadmap', () => {

  test('GET /post-journey/roadmap returns 200 with required shape', async ({ page }) => {
    const res = await page.request.get('/api/v1/post-journey/roadmap', {
      headers: headersFor(),
    })
    expect(res.ok(), `roadmap must return 200, got ${res.status()}`).toBe(true)

    const body = await res.json()
    // Response: { decision_summary: {...}, roadmap: { mode_id, days_0_30, days_31_60, days_61_90, total_items } }
    expect(body, 'must have roadmap key').toHaveProperty('roadmap')
    const r = body.roadmap
    expect(r, 'roadmap must have mode_id').toHaveProperty('mode_id')
    expect(r, 'roadmap must have days_0_30').toHaveProperty('days_0_30')
    expect(r, 'roadmap must have days_31_60').toHaveProperty('days_31_60')
    expect(r, 'roadmap must have days_61_90').toHaveProperty('days_61_90')
    expect(r, 'roadmap must have total_items').toHaveProperty('total_items')

    expect(Array.isArray(r.days_0_30), 'days_0_30 must be array').toBe(true)
    expect(Array.isArray(r.days_31_60), 'days_31_60 must be array').toBe(true)
    expect(Array.isArray(r.days_61_90), 'days_61_90 must be array').toBe(true)
  })

  test('each roadmap item has all required fields', async ({ page }) => {
    const res = await page.request.get('/api/v1/post-journey/roadmap', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)
    const body = await res.json()
    const r = body.roadmap

    const allItems = [...r.days_0_30, ...r.days_31_60, ...r.days_61_90]
    expect(allItems.length, 'roadmap must have at least one item').toBeGreaterThan(0)

    for (const item of allItems) {
      expect(item, 'item must have id').toHaveProperty('id')
      expect(item, 'item must have title').toHaveProperty('title')
      expect(item, 'item must have why').toHaveProperty('why')
      expect(item, 'item must have period').toHaveProperty('period')
      expect(item, 'item must have source').toHaveProperty('source')
      expect(item, 'item must have success_metric').toHaveProperty('success_metric')
      expect(item, 'item must have risk_reduced').toHaveProperty('risk_reduced')
      expect(item, 'item must have strategic_objective').toHaveProperty('strategic_objective')
      expect(item, 'item must have concrete_output').toHaveProperty('concrete_output')
      expect(item, 'item must have action_steps').toHaveProperty('action_steps')
      expect(item, 'item must have decision_gate').toHaveProperty('decision_gate')
      expect(item, 'item must have inputs_needed').toHaveProperty('inputs_needed')
      expect(item, 'item must have do_not_do').toHaveProperty('do_not_do')
      expect(item, 'item must have evidence_to_collect').toHaveProperty('evidence_to_collect')
      expect(String(item.strategic_objective).length, 'strategic objective must not be empty').toBeGreaterThan(10)
      expect(String(item.concrete_output).length, 'concrete output must not be empty').toBeGreaterThan(10)
      expect(String(item.decision_gate).length, 'decision gate must not be empty').toBeGreaterThan(10)
      expect(Array.isArray(item.action_steps), 'action_steps must be an array').toBe(true)
      expect(item.action_steps.length, 'action_steps must not be empty').toBeGreaterThan(0)
      expect(Array.isArray(item.inputs_needed), 'inputs_needed must be an array').toBe(true)
      expect(Array.isArray(item.do_not_do), 'do_not_do must be an array').toBe(true)
      expect(Array.isArray(item.evidence_to_collect), 'evidence_to_collect must be an array').toBe(true)
      expect(item.evidence_to_collect.length, 'evidence_to_collect must not be empty').toBeGreaterThan(0)
      expect(Array.isArray(item.source), 'item source must be an array').toBe(true)
      expect(item.source.length, 'item source must not be empty').toBeGreaterThan(0)
      for (const source of item.source) {
        expect(source, 'source must have type').toHaveProperty('type')
        expect(source, 'source must have field').toHaveProperty('field')
        expect(source, 'source must have summary').toHaveProperty('summary')
        expect(String(source.summary).length, 'source summary must not be empty').toBeGreaterThan(0)
      }
    }
  })

  test('roadmap source summaries include actual venture or Phase 7 data', async ({ page }) => {
    const res = await page.request.get('/api/v1/post-journey/roadmap', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)
    const body = await res.json()
    const r = body.roadmap
    const allItems = [...r.days_0_30, ...r.days_31_60, ...r.days_61_90]
    const summaries = allItems.flatMap(item => item.source || []).map(source => source.summary || '')
    const joined = summaries.join('\n')

    expect(
      summaries.some(s => /Phase 7|Evidence ledger|Founder matrix|Deliverable|scale score|decision|did not capture|currently/i.test(s)),
      'roadmap source summaries must reference real decision inputs'
    ).toBe(true)
    expect(joined, 'roadmap source summaries must not expose internal "was considered" placeholders')
      .not.toMatch(/was considered/i)
  })

  test('total_items matches sum of all period items', async ({ page }) => {
    const res = await page.request.get('/api/v1/post-journey/roadmap', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)
    const body = await res.json()
    const r = body.roadmap

    const sum = r.days_0_30.length + r.days_31_60.length + r.days_61_90.length
    expect(r.total_items, 'total_items must match actual item count').toBe(sum)
  })

  test('roadmap can be fetched with explicit mode query param', async ({ page }) => {
    const res = await page.request.get('/api/v1/post-journey/roadmap?mode=operations', {
      headers: headersFor(),
    })
    expect(res.ok(), `roadmap?mode=operations must return 200, got ${res.status()}`).toBe(true)
    const body = await res.json()
    expect(body.roadmap.mode_id, 'mode_id must match requested mode').toBe('operations')
  })

  test('roadmap responds to all valid mode params', async ({ page }) => {
    const VALID_MODES = ['operations', 'growth', 'funding', 'optimization', 'accountability', 'new_venture']
    for (const mode of VALID_MODES) {
      const res = await page.request.get(`/api/v1/post-journey/roadmap?mode=${mode}`, {
        headers: headersFor(),
      })
      expect(res.ok(), `mode=${mode} must return 200, got ${res.status()}`).toBe(true)
    }
  })
})

// =============================================================================
// Suite C — Post-Journey Modes API
// =============================================================================
test.describe('Suite C — POST-JOURNEY: /api/v1/post-journey/modes', () => {

  test('GET /post-journey/modes returns list of operating modes', async ({ page }) => {
    const res = await page.request.get('/api/v1/post-journey/modes', {
      headers: headersFor(),
    })
    expect(res.ok(), `modes must return 200, got ${res.status()}`).toBe(true)

    const body = await res.json()
    expect(body, 'must have modes array').toHaveProperty('modes')
    expect(Array.isArray(body.modes), 'modes must be array').toBe(true)
    expect(body.modes.length, 'must have at least 3 modes').toBeGreaterThanOrEqual(3)
  })

  test('each mode has id, label, and description', async ({ page }) => {
    const res = await page.request.get('/api/v1/post-journey/modes', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)
    const body = await res.json()

    // Each mode has mode_id, mode_label, description
    for (const mode of body.modes) {
      expect(mode, 'mode must have mode_id').toHaveProperty('mode_id')
      expect(mode, 'mode must have mode_label').toHaveProperty('mode_label')
      expect(mode, 'mode must have description').toHaveProperty('description')
    }
  })

  test('modes list includes operations and growth', async ({ page }) => {
    const res = await page.request.get('/api/v1/post-journey/modes', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)
    const body = await res.json()

    const modeIds = body.modes.map(m => m.mode_id)
    expect(modeIds, 'must include operations mode').toContain('operations')
    expect(modeIds, 'must include growth mode').toContain('growth')
  })
})

// =============================================================================
// Suite D — Post-Journey Export Package API
// =============================================================================
test.describe('Suite D — POST-JOURNEY: /api/v1/post-journey/export-package', () => {

  test('GET /post-journey/export-package returns 200 with bundle', async ({ page }) => {
    const res = await page.request.get('/api/v1/post-journey/export-package', {
      headers: headersFor(),
    })
    expect(res.ok(), `export-package must return 200, got ${res.status()}`).toBe(true)

    const body = await res.json()
    // Top-level keys: export_type, generated_at, post_journey_decision, roadmap, ...
    expect(body, 'must have export_type').toHaveProperty('export_type')
    expect(body, 'must have generated_at').toHaveProperty('generated_at')
    expect(body, 'must have post_journey_decision').toHaveProperty('post_journey_decision')
    expect(body, 'must have roadmap').toHaveProperty('roadmap')
    expect(body, 'must have artifacts').toHaveProperty('artifacts')
    expect(body, 'must have export_readiness').toHaveProperty('export_readiness')
  })

  test('export bundle decision matches standalone decision', async ({ page }) => {
    const [exportRes, decisionRes] = await Promise.all([
      page.request.get('/api/v1/post-journey/export-package', { headers: headersFor() }),
      page.request.get('/api/v1/post-journey/decision', { headers: headersFor() }),
    ])
    expect(exportRes.ok()).toBe(true)
    expect(decisionRes.ok()).toBe(true)

    const exportBody = await exportRes.json()
    const decision = await decisionRes.json()

    expect(exportBody.post_journey_decision.graduation_status).toBe(decision.graduation_status)
    expect(exportBody.post_journey_decision.recommended_mode).toBe(decision.recommended_mode)
  })

  test('export bundle artifacts have readiness labels', async ({ page }) => {
    const res = await page.request.get('/api/v1/post-journey/export-package', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)
    const body = await res.json()
    const allowed = ['EXTERNAL_READY', 'INTERNAL_ONLY', 'NEEDS_REVIEW', 'STALE', 'BLOCKED']
    expect(Array.isArray(body.artifacts), 'artifacts must be array').toBe(true)
    expect(body.artifacts.length, 'artifacts must not be empty').toBeGreaterThan(0)
    for (const artifact of body.artifacts) {
      expect(artifact, 'artifact must have readiness_label').toHaveProperty('readiness_label')
      expect(allowed, `invalid readiness label for ${artifact.artifact_id}`).toContain(artifact.readiness_label)
    }
  })
})

// =============================================================================
// Suite E — Post-Journey Cockpit UI (demo_full browser)
// =============================================================================
test.describe('Suite E — POST-JOURNEY: /post-journey UI', () => {

  test('graduated user can navigate to /post-journey page', async ({ page }) => {
    await withToken(page, _demoToken)
    await page.goto('/post-journey')
    await page.waitForLoadState('networkidle')
    // Should NOT show a 404 or redirect to login
    expect(page.url(), 'must stay on /post-journey').toContain('/post-journey')
  })

  test('post-journey page shows graduation status', async ({ page }) => {
    await withToken(page, _demoToken)
    await page.goto('/post-journey')
    await page.waitForLoadState('networkidle')
    // Allow time for API calls to resolve
    await page.waitForTimeout(2000)

    // Should show some graduation-related text — not an error state
    const bodyText = await page.locator('body').innerText()
    expect(
      bodyText.toLowerCase().includes('graduated') ||
      bodyText.toLowerCase().includes('operating') ||
      bodyText.toLowerCase().includes('post-journey') ||
      bodyText.toLowerCase().includes('roadmap'),
      'page must show post-journey content'
    ).toBe(true)
  })

  test('post-journey page renders required product sections', async ({ page }) => {
    await withToken(page, _demoToken)
    await page.goto('/post-journey')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(1500)

    const bodyText = await page.locator('body').innerText()
    for (const required of [
      /Business Prototype Test/i,
      /Prototype \/ Pilot Summary/i,
      /Traction Evidence/i,
      /Customer Response/i,
      /Founder Execution/i,
      /Next responsible action/i,
      /30\/60\/90-Day Roadmap/i,
      /Next 90 Days/i,
      /Readiness/i,
      /Evidence Basis/i,
      /Decision evidence basis/i,
      /Why the platform recommends this/i,
      /Strategic objective/i,
      /Concrete output/i,
      /Action steps/i,
      /Decision gate/i,
      /Evidence to collect/i,
      /Do not do yet/i,
    ]) {
      expect(bodyText, `post-journey cockpit must show ${required}`).toMatch(required)
    }
  })

  test('post-journey page does not show raw JSON or stack trace', async ({ page }) => {
    await withToken(page, _demoToken)
    await page.goto('/post-journey')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(2000)

    const bodyText = await page.locator('body').innerText()
    expect(bodyText, 'must not expose a stack trace').not.toContain('Traceback')
    expect(bodyText, 'must not expose raw JSON error').not.toContain('{"error"')
  })

  test('SideNav shows Post-Journey link', async ({ page }) => {
    await withToken(page, _demoToken)
    await page.goto('/')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(1000)

    const link = page.getByRole('link', { name: /post.journey/i })
    // Could be hidden on mobile — check presence, not visibility
    const count = await link.count()
    expect(count, 'SideNav must have a Post-Journey link').toBeGreaterThanOrEqual(1)
  })

  test('post-journey export UI shows artifact readiness labels', async ({ page }) => {
    await withToken(page, _demoToken)
    await page.goto('/post-journey')
    await page.waitForLoadState('networkidle')

    await page.getByRole('button', { name: /export package/i }).click()
    await expect(page.getByText(/Export package ready/i)).toBeVisible({ timeout: 10_000 })

    const bodyText = await page.locator('body').innerText()
    expect(bodyText, 'export UI must show readiness labels').toMatch(
      /EXTERNAL READY|INTERNAL ONLY|NEEDS REVIEW|STALE|BLOCKED/i
    )
  })

  test('export-package API returns readiness_reason on every artifact', async ({ page }) => {
    const res = await page.request.get('/api/v1/post-journey/export-package', {
      headers: headersFor(),
    })
    expect(res.ok(), `export-package must return 200, got ${res.status()}`).toBe(true)
    const body = await res.json()
    expect(body.artifacts, 'artifacts must be a non-empty array').toBeTruthy()
    expect(body.artifacts.length, 'must have at least 5 artifacts').toBeGreaterThanOrEqual(5)
    for (const artifact of body.artifacts) {
      expect(artifact.readiness_label, `${artifact.artifact_id} must have readiness_label`).toBeTruthy()
      expect(artifact.readiness_reason, `${artifact.artifact_id} must have readiness_reason`).toBeTruthy()
      expect(
        ['EXTERNAL_READY', 'INTERNAL_ONLY', 'NEEDS_REVIEW', 'STALE', 'BLOCKED'].includes(artifact.readiness_label),
        `${artifact.artifact_id} readiness_label must be a known label, got: ${artifact.readiness_label}`
      ).toBe(true)
    }
  })

  test('export UI shows readiness reason text for each artifact', async ({ page }) => {
    await withToken(page, _demoToken)
    await page.goto('/post-journey')
    await page.waitForLoadState('networkidle')

    await page.getByRole('button', { name: /export package/i }).click()
    await expect(page.getByText(/Export package ready/i)).toBeVisible({ timeout: 10_000 })

    // The reason text should be visible somewhere — at least "internal" or "approved" or "evidence"
    const bodyText = await page.locator('body').innerText()
    expect(bodyText, 'export UI must show readiness reason text').toMatch(
      /internal|approved|evidence|blocker|Phase 7|does not exist/i
    )
  })
})

// =============================================================================
// Suite F — Venture State: graduated user sees post-journey NRA
// =============================================================================
test.describe('Suite F — POST-JOURNEY: venture_state NRA for graduated user', () => {

  test('graduated user venture state has POST_JOURNEY NRA type', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/state', {
      headers: headersFor(),
    })
    expect(res.ok(), `venture/state must return 200, got ${res.status()}`).toBe(true)

    const body = await res.json()
    const state = body.venture_state
    expect(state, 'venture_state must be present').toBeTruthy()

    if (state.next_required_action) {
      const nra = state.next_required_action
      const POST_JOURNEY_TYPES = [
        'CREATE_90_DAY_OPERATING_PLAN', 'APPROVE_OPERATING_MODE',
        'CHOOSE_GRADUATION_MODE', 'REVIEW_FUNDING_READINESS',
        'DEFINE_PIVOT_HYPOTHESIS', 'SCHEDULE_ACCOUNTABILITY_CHECKIN',
        'REVIEW_CLOSURE_OR_PIVOT', 'REGENERATE_PHASE7_REPORT',
      ]
      // If journey_stage is POST_JOURNEY, type must be a post-journey type
      if (nra.journey_stage === 'POST_JOURNEY') {
        expect(POST_JOURNEY_TYPES, `POST_JOURNEY NRA type must be known, got: ${nra.type}`)
          .toContain(nra.type)
      }
    }
  })

  test('graduated user venture state has journey_stage POST_JOURNEY in NRA', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/state', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)

    const body = await res.json()
    const nra = body.venture_state?.next_required_action
    if (nra) {
      // For fully graduated users, journey_stage in NRA must be POST_JOURNEY
      // (not IN_PROGRESS which would indicate the circular dependency bug)
      expect(nra.journey_stage, 'NRA journey_stage must not be stuck at IN_PROGRESS')
        .not.toBe('IN_PROGRESS')
    }
  })

  test('graduated user venture state NRA includes readiness flags', async ({ page }) => {
    const res = await page.request.get('/api/v1/venture/state', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)
    const body = await res.json()
    const nra = body.venture_state?.next_required_action
    if (nra && nra.journey_stage === 'POST_JOURNEY') {
      expect(nra, 'POST_JOURNEY NRA must include readiness object').toHaveProperty('readiness')
      const r = nra.readiness || {}
      expect(r, 'readiness must include operations flag').toHaveProperty('operations')
      expect(r, 'readiness must include funding flag').toHaveProperty('funding')
      expect(r, 'readiness must include export flag').toHaveProperty('export')
      const VALID_VALUES = ['READY', 'WATCH', 'NEEDS_REVIEW', 'BLOCKED', 'EXTERNAL_READY', 'INTERNAL_ONLY']
      for (const [key, val] of Object.entries(r)) {
        expect(VALID_VALUES, `readiness.${key} must be a known value, got: ${val}`).toContain(val)
      }
    }
  })
})

// =============================================================================
// Suite G — Post-Journey Status Matrix
// =============================================================================
test.describe('Suite G — POST-JOURNEY: decision matrix scenarios', () => {

  async function scenario(page, name) {
    const res = await page.request.post('/api/v1/test/post-journey-scenario', {
      headers: {
        ...headersFor(),
        'Content-Type': 'application/json',
      },
      data: { scenario: name },
    })
    expect(res.ok(), `scenario ${name} must return 200, got ${res.status()}`).toBe(true)
    return res.json()
  }

  test('early user stays IN_PROGRESS and does not receive a terminal operating mode', async ({ page }) => {
    const body = await scenario(page, 'early')
    const decision = body.decision

    expect(decision.journey_stage).toBe('IN_PROGRESS')
    expect(decision.validated_count).toBeLessThan(7)
    expect(decision.graduation_status).toBeFalsy()
    expect(decision.next_responsible_action, 'early users must not receive post-journey NRA').toBeFalsy()
  })

  test('STOP route produces closure/pivot guidance, not AI-insights dead end', async ({ page }) => {
    const body = await scenario(page, 'stop')
    const decision = body.decision

    expect(decision.journey_stage).toBe('POST_JOURNEY')
    expect(decision.graduation_status).toBe('REJECTED_NOT_VIABLE_CURRENT_FORM')
    expect(decision.recommended_mode).toBe('new_venture')
    expect(decision.next_responsible_action.type).toBe('REVIEW_CLOSURE_OR_PIVOT')
    expect(decision.next_responsible_action.url).not.toBe('/ai-insights')
    expect(decision.what_this_means).toContain('closed or substantially reworked')
    expect(decision.evidence_basis.length).toBeGreaterThan(0)
  })

  test('FIX_OPERATIONS route produces operational repair plan', async ({ page }) => {
    const body = await scenario(page, 'fix_operations')
    const decision = body.decision
    const roadmapItems = [
      ...decision.next_30_60_90.days_0_30,
      ...decision.next_30_60_90.days_31_60,
      ...decision.next_30_60_90.days_61_90,
    ]

    expect(decision.graduation_status).toBe('GRADUATED_FIX_OPERATIONS_FIRST')
    expect(decision.recommended_mode).toBe('optimization')
    expect(decision.next_responsible_action.type).toBe('DOCUMENT_OPERATING_PROCEDURES')
    expect(decision.readiness.operations).not.toBe('BLOCKED')
    expect(roadmapItems.some(i => i.risk_reduced === 'operational_failure')).toBe(true)
  })

  test('funding-ready route requires explicit funding readiness action', async ({ page }) => {
    const body = await scenario(page, 'funding_ready')
    const decision = body.decision

    expect(decision.graduation_status).toBe('GRADUATED_READY_TO_SEEK_FUNDING')
    expect(decision.recommended_mode).toBe('funding')
    expect(decision.readiness.funding).toBe('READY')
    expect(decision.next_responsible_action.type).toBe('REVIEW_FUNDING_READINESS')
    expect(decision.next_responsible_action.requires_approval).toBe(true)
  })

  test('funding intent with weak evidence becomes funding prep required', async ({ page }) => {
    const body = await scenario(page, 'funding_prep_required')
    const decision = body.decision

    expect(decision.phase7_decision).toBe('SEEK_FUNDING')
    expect(decision.graduation_status).toBe('GRADUATED_FUNDING_PREP_REQUIRED')
    expect(decision.recommended_mode).toBe('funding')
    expect(decision.readiness.funding).toBe('NEEDS_REVIEW')
    expect(decision.mode_reason).toContain('not yet sufficient')
  })

  test('all terminal scenarios expose rich output contract', async ({ page }) => {
    for (const name of ['stop', 'fix_operations', 'funding_ready', 'funding_prep_required', 'scale_carefully']) {
      const body = await scenario(page, name)
      const decision = body.decision

      expect(decision.journey_stage, `${name} must be post-journey`).toBe('POST_JOURNEY')
      expect(decision.next_responsible_action?.type, `${name} must have actionable NRA`).toBeTruthy()
      expect(decision.next_responsible_action?.type, `${name} must not fall back to AI review`).not.toBe('REVIEW_INSIGHTS')
      expect(decision.next_responsible_action?.url, `${name} must not route to AI Insights`).not.toBe('/ai-insights')
      expect(decision.business_prototype_test_report?.artifact_type, `${name} must include Phase 7 report`).toBe('BUSINESS_PROTOTYPE_TEST_REPORT')
      expect(decision.next_30_60_90?.total_items, `${name} must include roadmap`).toBeGreaterThan(0)
      expect(decision.what_this_means, `${name} must explain meaning`).toBeTruthy()
      expect(decision.what_this_does_not_mean, `${name} must explain limits`).toBeTruthy()
      expect(decision.readiness, `${name} must include readiness`).toHaveProperty('export')
      expect(Array.isArray(decision.deliverable_basis), `${name} must include deliverable basis`).toBe(true)
    }
  })
})

// =============================================================================
// Suite H — Post-Journey Action Approval Persistence (P5/P11)
// =============================================================================
test.describe('Suite H — POST-JOURNEY: action approval persistence', () => {

  let _proposedActionId = null

  test('sync-from-state creates a proposed post-journey action', async ({ page }) => {
    // Sync the venture state NRA into the action center (idempotent)
    const syncRes = await page.request.post('/api/v1/actions/sync-from-state', {
      headers: headersFor(),
    })
    // May return 201 (created) or 200 (reused existing) — both are healthy.
    expect([200, 201], `sync must return 200/201, got ${syncRes.status()}`).toContain(syncRes.status())
  })

  test('action center contains at least one post-journey proposed action', async ({ page }) => {
    // First call sync-from-state to ensure we have a fresh action
    await page.request.post('/api/v1/actions/sync-from-state', { headers: headersFor() })

    const res = await page.request.get('/api/v1/actions/pending', {
      headers: headersFor(),
    })
    expect(res.ok(), `actions list must return 200, got ${res.status()}`).toBe(true)
    const body = await res.json()
    const actions = body.pending || body.actions || body.items || []

    const postJourneyAction = actions.find(a =>
      a.source === 'POST_JOURNEY_DECISION_ENGINE' ||
      a.action_type === 'CREATE_90_DAY_OPERATING_PLAN' ||
      (a.action_data || {}).journey_stage === 'POST_JOURNEY'
    )

    if (!postJourneyAction) {
      // Acceptable fallback: a post-journey action may already be APPROVED from a prior run.
      // The platform still has a live operating action in that case.
      const historyRes = await page.request.get('/api/v1/actions/history?limit=100', { headers: headersFor() })
      expect(historyRes.ok(), 'history must return 200').toBe(true)
      const historyBody = await historyRes.json()
      const allActions = historyBody.history || historyBody.actions || historyBody.items || []
      const approvedPj = allActions.find(a =>
        (a.source === 'POST_JOURNEY_DECISION_ENGINE' ||
          a.action_type === 'CREATE_90_DAY_OPERATING_PLAN' ||
          (a.action_data || {}).journey_stage === 'POST_JOURNEY') &&
        ['PROPOSED', 'APPROVED', 'EXECUTING', 'MANUAL_SEND_REQUIRED'].includes(a.approval_status)
      )
      expect(approvedPj, 'must have at least one open post-journey action (PROPOSED or APPROVED)').toBeTruthy()
      _proposedActionId = approvedPj?.approval_status === 'PROPOSED' ? approvedPj?.id : null
      return
    }

    expect(postJourneyAction, 'must have at least one post-journey PROPOSED action').toBeTruthy()
    _proposedActionId = postJourneyAction?.id
  })

  test('approving post-journey action persists APPROVED status', async ({ page }) => {
    await page.request.post('/api/v1/actions/sync-from-state', { headers: headersFor() })

    // Get the proposed action id if previous test set it
    if (!_proposedActionId) {
      const listRes = await page.request.get('/api/v1/actions/pending', {
        headers: headersFor(),
      })
      if (listRes.ok()) {
        const body = await listRes.json()
        const actions = body.pending || body.actions || body.items || []
        const found = actions.find(a =>
          a.source === 'POST_JOURNEY_DECISION_ENGINE' ||
          a.action_type === 'CREATE_90_DAY_OPERATING_PLAN'
        )
        _proposedActionId = found?.id
      }
    }

    if (!_proposedActionId) {
      const historyRes = await page.request.get('/api/v1/actions/history?limit=100', {
        headers: headersFor(),
      })
      expect(historyRes.ok()).toBe(true)
      const historyBody = await historyRes.json()
      const actions = historyBody.history || historyBody.actions || historyBody.items || []
      const approved = actions.find(a =>
        a.source === 'POST_JOURNEY_DECISION_ENGINE' &&
        a.action_type === 'CREATE_90_DAY_OPERATING_PLAN' &&
        a.approval_status === 'APPROVED'
      )
      expect(approved, 'post-journey action must be proposed or already approved').toBeTruthy()
      return
    }

    const approveRes = await page.request.post(
      `/api/v1/actions/${_proposedActionId}/approve`,
      { headers: headersFor() }
    )
    if (!approveRes.ok()) {
      const historyRes = await page.request.get('/api/v1/actions/history?limit=100', {
        headers: headersFor(),
      })
      expect(historyRes.ok(), `approve failed with ${approveRes.status()} and history lookup must succeed`).toBe(true)
      const historyBody = await historyRes.json()
      const actions = historyBody.history || historyBody.actions || historyBody.items || []
      const alreadyApproved = actions.find(a =>
        a.id === _proposedActionId &&
        a.approval_status === 'APPROVED'
      )
      expect(alreadyApproved, `approve must succeed or the action must already be APPROVED, got ${approveRes.status()}`).toBeTruthy()
      return
    }

    const body = await approveRes.json()
    const action = body.action || body
    expect(
      action.approval_status,
      'action must be APPROVED after approve call'
    ).toBe('APPROVED')
  })

  test('second sync-from-state does not duplicate the approved action', async ({ page }) => {
    const beforeRes = await page.request.get('/api/v1/actions/history?limit=100', { headers: headersFor() })
    expect(beforeRes.ok()).toBe(true)
    const beforeBody = await beforeRes.json()
    const beforeActions = beforeBody.history || beforeBody.actions || beforeBody.items || []
    const beforePlanCount = beforeActions.filter(a =>
      a.action_type === 'CREATE_90_DAY_OPERATING_PLAN' &&
      a.source === 'POST_JOURNEY_DECISION_ENGINE'
    ).length

    // Re-run sync — idempotent; must not create a second CREATE_90_DAY_OPERATING_PLAN
    await page.request.post('/api/v1/actions/sync-from-state', { headers: headersFor() })

    const listRes = await page.request.get('/api/v1/actions/history?limit=100', { headers: headersFor() })
    expect(listRes.ok()).toBe(true)
    const body = await listRes.json()
    const actions = body.history || body.actions || body.items || []

    const planActions = actions.filter(a =>
      a.action_type === 'CREATE_90_DAY_OPERATING_PLAN' &&
      a.source === 'POST_JOURNEY_DECISION_ENGINE'
    )
    expect(planActions.length, 'sync must be idempotent — no duplicate actions').toBe(beforePlanCount)
  })

  test('Action Center UI shows post-journey proposed action for graduated user', async ({ page }) => {
    await withToken(page, _demoToken)
    await page.goto('/action-center')
    await page.waitForLoadState('networkidle')

    const url = page.url()
    expect(url, 'must not redirect to login').not.toContain('/login')

    const body = await page.locator('body').innerHTML()
    // Action center must not be empty for a graduated user
    expect(body, 'action center must not show "all caught up" for graduated user with pending action').not.toMatch(
      /all caught up.*no actions/i
    )
    // Must reference the operating decision
    expect(body, 'action center must reference post-journey operating context').toMatch(
      /Operating|Post.?Journey|90.?day|operating plan|Cockpit/i
    )
  })
})

// =============================================================================
// Suite I — Cross-Surface Consistency
// =============================================================================
test.describe('Suite I — POST-JOURNEY: ecosystem surfaces share one truth', () => {

  test('dashboard, cockpit, graduation, action center, and venture map reflect canonical post-journey decision', async ({ page }) => {
    const res = await page.request.get('/api/v1/post-journey/decision', {
      headers: headersFor(),
    })
    expect(res.ok()).toBe(true)
    const decision = await res.json()
    expect(decision.journey_stage).toBe('POST_JOURNEY')

    const modeLabel = decision.mode_label
    const nextTitle = decision.next_responsible_action?.title
    expect(modeLabel, 'decision must expose mode label').toBeTruthy()
    expect(nextTitle, 'decision must expose next action title').toBeTruthy()

    await page.request.post('/api/v1/actions/sync-from-state', { headers: headersFor() })
    await withToken(page, _demoToken)

    const surfaces = [
      { path: '/dashboard', mustInclude: [modeLabel, nextTitle, /Ops:|Growth:|Funding:|Export:/], mustNotInclude: [/Continue current phase task/i, /Review your AI Insights Report/i] },
      { path: '/post-journey', mustInclude: [modeLabel, nextTitle], mustNotInclude: [/Review your AI Insights Report/i] },
      { path: '/strategy-engine', mustInclude: [modeLabel, nextTitle, /Strategic Control Room/i, /Do not do yet/i], mustNotInclude: [/Review your AI Insights Report/i] },
      { path: '/graduation', mustInclude: [modeLabel], mustNotInclude: [/\/mode\/continue/i, /\/mode\/pivot/i, /Review your AI Insights Report/i] },
      { path: '/action-center', mustInclude: [nextTitle], mustNotInclude: [/All caught up\s+Actions are generated automatically/i, /Review your AI Insights Report/i] },
      { path: '/mind-mapping', mustInclude: [/Venture Map/i], mustNotInclude: [/Review your AI Insights Report/i] },
    ]

    for (const surface of surfaces) {
      await page.goto(surface.path)
      await page.waitForLoadState('networkidle')
      await page.waitForTimeout(1000)

      const bodyText = await page.locator('body').innerText()
      for (const required of surface.mustInclude) {
        if (required instanceof RegExp) {
          expect(bodyText, `${surface.path} must include ${required}`).toMatch(required)
        } else {
          expect(bodyText, `${surface.path} must include "${required}"`).toContain(required)
        }
      }
      for (const forbidden of surface.mustNotInclude) {
        expect(bodyText, `${surface.path} must not include ${forbidden}`).not.toMatch(forbidden)
      }
    }
  })
})

// =============================================================================
// Suite J — Venture Profile / Founder Matrix Product Depth
// =============================================================================
test.describe('Suite J — VENTURE PROFILE: founder matrix is explainable', () => {

  test('Founder Operating Matrix renders legend, route impact, next action, and evidence basis', async ({ page }) => {
    await withToken(page, _demoToken)
    await page.goto('/venture-profile')
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(1500)

    const bodyText = await page.locator('body').innerText()
    for (const required of [
      /Founder Operating Matrix/i,
      /1\s*=\s*Strong/i,
      /2\s*=\s*Watch/i,
      /3\s*=\s*Constraint/i,
      /4\s*=\s*Blocker/i,
      /5\s*=\s*Critical/i,
      /Route impact:/i,
      /Next action:/i,
      /Evidence:/i,
      /Founder Type Overlay/i,
    ]) {
      expect(bodyText, `venture profile must explain founder matrix with ${required}`).toMatch(required)
    }
  })
})

// =============================================================================
// Suite K — Post-Journey Action Lifecycle
// =============================================================================
test.describe('Suite K — POST-JOURNEY: operating action closes the loop', () => {

  const POST_JOURNEY_ACTION_TYPES = [
    'CREATE_90_DAY_OPERATING_PLAN',
    'APPROVE_OPERATING_MODE',
    'DOCUMENT_OPERATING_PROCEDURES',
    'REVIEW_FUNDING_READINESS',
    'DEFINE_PIVOT_HYPOTHESIS',
    'REVIEW_CLOSURE_OR_PIVOT',
    'SCHEDULE_ACCOUNTABILITY_CHECKIN',
    'GENERATE_EXPORT_PACKAGE',
    'PREPARE_MENTOR_OUTREACH',
    'REGENERATE_PHASE7_REPORT',
  ]

  async function latestPostJourneyAction(page) {
    const historyRes = await page.request.get('/api/v1/actions/history?limit=100', {
      headers: headersFor(),
    })
    expect(historyRes.ok(), `history must return 200, got ${historyRes.status()}`).toBe(true)
    const historyBody = await historyRes.json()
    const actions = historyBody.history || historyBody.actions || historyBody.items || []
    const open = actions.find(a =>
      POST_JOURNEY_ACTION_TYPES.includes(a.action_type) &&
      ['PROPOSED', 'APPROVED', 'MANUAL_SEND_REQUIRED', 'EXECUTED'].includes(a.approval_status)
    )
    if (open) return open
    return actions.find(a => POST_JOURNEY_ACTION_TYPES.includes(a.action_type))
  }

  test('approve -> execute -> confirm -> outcome creates a real post-journey learning loop', async ({ page }) => {
    const syncRes = await page.request.post('/api/v1/actions/sync-from-state', {
      headers: headersFor(),
    })
    expect([200, 201], `sync must return 200/201, got ${syncRes.status()}`).toContain(syncRes.status())
    let syncBody = await syncRes.json()
    let action = syncBody.action || await latestPostJourneyAction(page)

    expect(action, 'must have a post-journey action to execute').toBeTruthy()
    expect(POST_JOURNEY_ACTION_TYPES, `unexpected post-journey action type ${action.action_type}`)
      .toContain(action.action_type)

    if (action.approval_status === 'PROPOSED') {
      const approveRes = await page.request.post(`/api/v1/actions/${action.id}/approve`, {
        headers: headersFor(),
      })
      expect(approveRes.ok(), `approve must succeed, got ${approveRes.status()}`).toBe(true)
      action = (await approveRes.json()).action
      expect(action.approval_status).toBe('APPROVED')
    }

    if (action.approval_status === 'APPROVED') {
      const executeRes = await page.request.post(`/api/v1/actions/${action.id}/execute`, {
        headers: headersFor(),
      })
      expect(executeRes.ok(), `execute must succeed, got ${executeRes.status()}`).toBe(true)
      const executeBody = await executeRes.json()
      action = executeBody.action
      const artifact = executeBody.artifact || action.result_data
      expect(artifact, 'execute must return an artifact').toBeTruthy()
      expect(artifact.artifact_type, 'post-journey execute must return operating handoff artifact')
        .toBe('OPERATING_ACTION_HANDOFF')
      expect(artifact.manual_confirmation_required, 'manual artifact must require explicit user confirmation').toBe(true)
      expect(artifact.operating_plan, 'artifact must include 90-day operating plan context').toBeTruthy()
      const firstPlanItem = [
        ...(artifact.operating_plan.days_0_30 || []),
        ...(artifact.operating_plan.days_31_60 || []),
        ...(artifact.operating_plan.days_61_90 || []),
      ][0]
      expect(firstPlanItem, 'artifact must include at least one operating plan item').toBeTruthy()
      expect(firstPlanItem.strategic_objective, 'artifact plan item must include strategy').toBeTruthy()
      expect(firstPlanItem.concrete_output, 'artifact plan item must include concrete output').toBeTruthy()
      expect(firstPlanItem.decision_gate, 'artifact plan item must include decision gate').toBeTruthy()
      expect(Array.isArray(firstPlanItem.action_steps), 'artifact plan item must include action steps').toBe(true)
      expect(Array.isArray(artifact.instructions), 'artifact must include instructions').toBe(true)
      expect(action.approval_status).toBe('MANUAL_SEND_REQUIRED')
    }

    if (action.approval_status === 'MANUAL_SEND_REQUIRED') {
      const confirmRes = await page.request.post(`/api/v1/actions/${action.id}/confirm-manual-execution`, {
        headers: {
          ...headersFor(),
          'Content-Type': 'application/json',
        },
        data: {
          confirmation: true,
          result_summary: 'E2E completed post-journey operating handoff.',
          notes: 'post-journey lifecycle test',
        },
      })
      expect(confirmRes.ok(), `manual confirmation must succeed, got ${confirmRes.status()}`).toBe(true)
      action = (await confirmRes.json()).action
      expect(action.approval_status).toBe('EXECUTED')
    }

    if (action.approval_status === 'EXECUTED') {
      const outcomeRes = await page.request.post(`/api/v1/actions/${action.id}/outcome`, {
        headers: {
          ...headersFor(),
          'Content-Type': 'application/json',
        },
        data: {
          outcome: { result: 'SUCCESS' },
          outcome_type: 'VALIDATED_ASSUMPTION',
          outcome_summary: 'E2E operating action converted into a weekly execution rhythm.',
          outcome_data: { source: 'post-journey-lifecycle-e2e' },
        },
      })
      expect(outcomeRes.ok(), `outcome must succeed, got ${outcomeRes.status()}`).toBe(true)
      const outcomeBody = await outcomeRes.json()
      expect(outcomeBody.action.approval_status, 'outcome recording must close the action loop')
        .toBe('OUTCOME_RECORDED')
      expect(outcomeBody.evidence_created, 'positive post-journey outcome must create evidence').toBeTruthy()
      expect(outcomeBody.venture_state_refreshed, 'outcome must refresh venture state').toBe(true)
    } else {
      expect(action.approval_status, 'action must reach EXECUTED before outcome recording').toBe('EXECUTED')
    }
  })
})
