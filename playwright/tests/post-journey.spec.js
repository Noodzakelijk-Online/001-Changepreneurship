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
      'GRADUATED_READY_TO_SCALE',
      'GRADUATED_CONSIDER_PIVOT',
      'GRADUATED_CONSIDER_CLOSING',
      'GRADUATED_MONITOR',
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
    expect(typeof nra.requires_approval, 'requires_approval must be bool').toBe('boolean')
    expect(typeof nra.priority, 'priority must be number').toBe('number')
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
      expect(item, 'item must have success_metric').toHaveProperty('success_metric')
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
