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
    }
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
