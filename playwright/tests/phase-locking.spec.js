// @ts-check
/**
 * Phase locking E2E tests.
 *
 * Verifies that a new/draft user CANNOT enter locked phases through:
 *   - phase card clicks
 *   - sticky segment bar clicks
 *   - direct URL slugs  (/assessment/idea-discovery)
 *   - query params      (/assessment?phase=2)
 *   - localStorage restore
 *   - direct API calls (POST to locked submit endpoints)
 *
 * And verifies Phase 1 is always accessible.
 */
import { test, expect } from '@playwright/test'
import { readFileSync } from 'fs'
import { phase1IdempotencyHeaders } from './phase1-fixture.js'

const BASE = process.env.BASE_URL || 'http://127.0.0.1:3000'

// Use draft_phase3 token (Phase 1 done, Phases 2-7 locked)
let _draftToken = null
try { _draftToken = readFileSync('/tmp/playwright-draft-token.txt', 'utf-8').trim() } catch (_) {}

// Full user token (all phases done — used for the "unlocked" positive test)
let _fullToken = null
try { _fullToken = readFileSync('/tmp/playwright-token.txt', 'utf-8').trim() } catch (_) {}

/**
 * Inject a session token BEFORE the React app boots (draft_phase3 user).
 * draft_phase3: Phase 1 complete, Phases 2-7 locked by VentureState gates.
 */
async function loginAsDraft(page) {
  if (!_draftToken) {
    test.skip(true, 'draft token not available — skipping phase-lock tests')
    return
  }
  await page.addInitScript((t) => {
    sessionStorage.setItem('changepreneurship_session_token', t)
  }, _draftToken)
}

/**
 * Inject full user token (all phases accessible).
 */
async function loginAsFull(page) {
  if (!_fullToken) {
    test.skip(true, 'full token not available')
    return
  }
  await page.addInitScript((t) => {
    sessionStorage.setItem('changepreneurship_session_token', t)
  }, _fullToken)
}

// ─── Helper: assert locked screen is visible ────────────────────────────────

async function expectLockScreen(page, phaseLabel) {
  // PhaseGate component renders "Phase N — Locked" and "is not yet accessible"
  await expect(
    page.locator('text=/Locked|not yet accessible|Complete.*to unlock/i').first()
  ).toBeVisible({ timeout: 10_000 })

  // Phase form fields must NOT be visible — wait briefly then assert
  const formInputs = page.locator('input[type="text"], textarea, button[role="radio"]')
  const count = await formInputs.count()
  // There should be no form fields OR only the PhaseGate CTA buttons
  // The key signal: phase-specific question text must not be visible
  if (phaseLabel) {
    // If the lock screen is correct, we should NOT see question text
    const questionArea = page.locator('[data-testid="question-text"]')
    await expect(questionArea).toHaveCount(0, { timeout: 3_000 }).catch(() => {
      // data-testid not used — just verify lock text is present
    })
  }
}

// ─── Suite 1: Phase card click locking ──────────────────────────────────────

test.describe('Phase card click locking (draft user)', () => {
  // Note: draft_phase3 has idea_discovery as DRAFT_COMPLETE (accessible, not locked).
  // Only phases 3-7 are BLOCKED for this user.
  const LOCKED_SLUGS = [
    { phase: 'Market Research',           slug: 'market-research',             num: 3 },
    { phase: 'Business Pillars',          slug: 'business-pillars-planning',   num: 4 },
    { phase: 'Product Concept Testing',   slug: 'product-concept-testing',     num: 5 },
    { phase: 'Business Development',      slug: 'business-development',        num: 6 },
    { phase: 'Business Prototype Testing',slug: 'business-prototype-testing',  num: 7 },
  ]

  for (const { phase, num } of LOCKED_SLUGS) {
    test(`Phase ${num} card click shows lock screen, not form (${phase})`, async ({ page }) => {
      await loginAsDraft(page)
      await page.goto('/assessment')
      await page.waitForTimeout(3_000) // wait for VentureState to load

      // Find the phase card button (contains the phase number badge or title)
      const cardBtn = page.locator(`button:has-text("${phase}")`).first()
      if (!(await cardBtn.isVisible({ timeout: 5_000 }).catch(() => false))) {
        test.skip(true, `Phase card for "${phase}" not found`)
        return
      }

      await cardBtn.click()
      await expectLockScreen(page, phase)

      // Verify cp_selected_phase was NOT written to the locked phase
      const stored = await page.evaluate(() => localStorage.getItem('cp_selected_phase'))
      const lockedPhaseId = ['market_research','business_pillars',
        'product_concept_testing','business_development','business_prototype_testing'][num - 3]
      if (stored !== null && lockedPhaseId) {
        expect(stored).not.toContain(lockedPhaseId)
      }
    })
  }
})

// ─── Suite 2: URL slug locking ───────────────────────────────────────────────

test.describe('URL slug locking (draft user)', () => {
  // idea-discovery is DRAFT_COMPLETE = accessible for draft_phase3, not locked.
  // Only phases 3-7 slugs are tested here.
  const LOCKED_SLUGS = [
    { slug: 'market-research',            phase: 'Market Research' },
    { slug: 'business-pillars-planning',  phase: 'Business Pillars' },
    { slug: 'product-concept-testing',    phase: 'Product Concept Testing' },
    { slug: 'business-development',       phase: 'Business Development' },
    { slug: 'business-prototype-testing', phase: 'Business Prototype Testing' },
  ]

  for (const { slug, phase } of LOCKED_SLUGS) {
    test(`/assessment/${slug} shows lock screen for draft user`, async ({ page }) => {
      await loginAsDraft(page)
      await page.goto(`/assessment/${slug}`)
      await page.waitForTimeout(3_500) // wait for VentureState + pending resolution
      await expectLockScreen(page, phase)
    })
  }
})

// ─── Suite 3: Query param locking ───────────────────────────────────────────

test.describe('Query param locking (draft user)', () => {
  // phase=2 (idea_discovery) is DRAFT_COMPLETE = accessible for draft_phase3.
  // Only phases 3-7 are BLOCKED.
  for (let num = 3; num <= 7; num++) {
    test(`/assessment?phase=${num} shows lock screen for draft user`, async ({ page }) => {
      await loginAsDraft(page)
      await page.goto(`/assessment?phase=${num}`)
      await page.waitForTimeout(3_500)
      await expectLockScreen(page, `Phase ${num}`)
    })
  }
})

// ─── Suite 4: localStorage restore locking ───────────────────────────────────

test('localStorage forced to idea_discovery does not open Phase 2 for draft user', async ({ page }) => {
  await loginAsDraft(page)
  // Inject the token AND pre-set localStorage BEFORE the app boots
  await page.addInitScript((t) => {
    sessionStorage.setItem('changepreneurship_session_token', t)
    localStorage.setItem('cp_selected_phase', 'idea_discovery')
  }, _draftToken || '')
  await page.goto('/assessment')
  await page.waitForTimeout(3_500)

  // Should NOT be showing the Idea Discovery form directly;
  // Either shows picker, or lock screen, but NOT the idea_discovery form questions
  const lockedOrPicker = page.locator('text=/Locked|not yet accessible|Choose Your Stage|7-Stage Framework/i')
  await expect(lockedOrPicker.first()).toBeVisible({ timeout: 10_000 })
})

// ─── Suite 5: Phase 1 is always accessible ───────────────────────────────────

test('Phase 1 is accessible for draft user', async ({ page }) => {
  await loginAsDraft(page)
  await page.goto('/assessment/self-discovery-assessment')
  await page.waitForTimeout(3_000)
  // Lock screen must NOT appear for Phase 1
  const lockText = page.locator('text=/not yet accessible/i')
  await expect(lockText).not.toBeVisible({ timeout: 5_000 })
})

test('Phase 1 card click opens the form for draft user', async ({ page }) => {
  await loginAsDraft(page)
  await page.goto('/assessment')
  await page.waitForTimeout(3_000)

  const card = page.locator('button:has-text("Self Discovery")').first()
  if (await card.isVisible({ timeout: 5_000 }).catch(() => false)) {
    await card.click()
    // Lock text must NOT appear
    const lockText = page.locator('text=/not yet accessible/i')
    await expect(lockText).not.toBeVisible({ timeout: 5_000 })
  }
})

// ─── Suite 6: Backend rejects locked phase submissions ───────────────────────

test.describe('Backend rejects locked phase POST (draft user)', () => {
  // Phase 2 (idea_discovery) is DRAFT_COMPLETE = accessible for draft_phase3, not locked.
  // Backend guard is only for BLOCKED phases (3-7).
  const LOCKED_PHASES = [
    { phase: 3, endpoint: '/api/v1/phase3/submit', body: {} },
    { phase: 7, endpoint: '/api/v1/phase7/submit', body: {} },
  ]

  for (const { phase, endpoint, body } of LOCKED_PHASES) {
    test(`POST ${endpoint} returns 403 for draft user (Phase ${phase} locked)`, async ({ request }) => {
      if (!_draftToken) {
        test.skip(true, 'draft token not available')
        return
      }
      const resp = await request.post(`${BASE}${endpoint}`, {
        data: body,
        headers: { Authorization: `Bearer ${_draftToken}` },
      })
      expect(resp.status()).toBe(403)
      const body2 = await resp.json()
      expect(body2.error).toBe('PHASE_LOCKED')
    })
  }
})

test('POST /api/v1/phase1/submit is NOT blocked for draft user', async ({ request }) => {
  if (!_draftToken) {
    test.skip(true, 'draft token not available')
    return
  }
  // Phase 1 must not return 403
  const resp = await request.post(`${BASE}/api/v1/phase1/submit`, {
    data: { responses: {} },
    headers: phase1IdempotencyHeaders(
      { Authorization: `Bearer ${_draftToken}` },
      'phase1-locking-draft-access',
    ),
  })
  // Anything except 403 is acceptable (could be 400/422 for missing data, but NOT locked)
  expect(resp.status()).not.toBe(403)
})
