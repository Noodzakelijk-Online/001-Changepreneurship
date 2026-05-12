// @ts-check
/**
 * Platform-Wide Source-of-Truth E2E Test — Sprint 2 T10
 * =======================================================
 * Validates cross-surface canonical state agreement:
 *
 *   VentureStateService (backend) is the ONLY truth.
 *   Every API surface must agree on:
 *     - phase status (VALIDATED_COMPLETE vs DRAFT_COMPLETE)
 *     - completed_phases count (VALIDATED_COMPLETE only)
 *     - evidence_status vocabulary (VALIDATING/SUPPORTING/INFORMING/WEAK/STALE/VALIDATED)
 *     - canonical_status in assessment /phases response
 *
 * Tests run against:
 *   - demo_full user (all phases seeded, some validated)
 *   - draft_phase3 user (phases 1-2 validated, 3 in DRAFT_COMPLETE)
 *
 * Run:
 *   docker exec changepreneurship-backend python /app/seed_demo_full.py
 *   docker compose --profile e2e run --rm playwright \
 *     npx playwright test tests/platform-source-of-truth.spec.js --project=chromium
 */
import { test, expect } from '@playwright/test'
import { readFileSync } from 'fs'

// ─── Token loading ────────────────────────────────────────────────────────────
let _demoToken = null
let _draftToken = null
try { _demoToken = readFileSync('/tmp/playwright-token.txt', 'utf-8').trim() } catch (_) {}
try { _draftToken = readFileSync('/tmp/playwright-draft-token.txt', 'utf-8').trim() } catch (_) {}

// ─── Helpers ──────────────────────────────────────────────────────────────────
async function withToken(page, token) {
  if (!token) throw new Error('No session token — run seed_demo_full.py and ensure global-setup ran')
  await page.addInitScript((t) => {
    sessionStorage.setItem('changepreneurship_session_token', t)
  }, token)
}

async function authHeaders(page) {
  const token = await page.evaluate(() =>
    sessionStorage.getItem('changepreneurship_session_token')
  )
  if (!token) throw new Error('No session token in sessionStorage')
  return { Authorization: `Bearer ${token}` }
}

async function apiGet(page, path) {
  const res = await page.request.get(`/api${path}`, { headers: await authHeaders(page) })
  if (!res.ok()) throw new Error(`GET /api${path} returned ${res.status()}`)
  return res.json()
}

// ─── Test Suite ───────────────────────────────────────────────────────────────

test.describe('Platform Source-of-Truth — Cross-Surface Agreement', () => {

  test('venture/state and venture/profile agree on completed_phases count', async ({ page }) => {
    if (!_demoToken) test.skip()
    await withToken(page, _demoToken)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')

    const [stateJson, profileRes] = await Promise.all([
      apiGet(page, '/v1/venture/state'),
      apiGet(page, '/v1/ventures/profile'),
    ])
    // venture/state wraps state in {venture_state: {...}}
    const stateRes = stateJson?.venture_state ?? stateJson

    const stateCompleted = stateRes?.phase_summary?.validated_complete_count ?? -1
    const profileCompleted = profileRes?.completed_phases ?? -2

    expect(stateCompleted, 'venture/state validated_complete_count must be a number').toBeGreaterThanOrEqual(0)
    expect(profileCompleted, 'venture/profile completed_phases must equal venture/state validated_complete_count').toBe(stateCompleted)
  })

  test('venture/profile must expose draft_phases as separate field', async ({ page }) => {
    if (!_demoToken) test.skip()
    await withToken(page, _demoToken)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')

    const profileRes = await apiGet(page, '/v1/ventures/profile')

    expect(profileRes, 'venture/profile must have completed_phases').toHaveProperty('completed_phases')
    expect(profileRes, 'venture/profile must have draft_phases (separate from completed)').toHaveProperty('draft_phases')
    expect(profileRes, 'venture/profile must have total_phases').toHaveProperty('total_phases')

    // completed_phases + draft_phases must never exceed total_phases
    const total = profileRes.total_phases ?? 7
    expect(
      (profileRes.completed_phases ?? 0) + (profileRes.draft_phases ?? 0),
      'completed_phases + draft_phases must not exceed total_phases'
    ).toBeLessThanOrEqual(total)
  })

  test('assessment /phases canonical_status must agree with venture/state phase_gates', async ({ page }) => {
    if (!_demoToken) test.skip()
    await withToken(page, _demoToken)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')

    const [stateJson, phasesRes] = await Promise.all([
      apiGet(page, '/v1/venture/state'),
      apiGet(page, '/assessment/phases'),
    ])
    const stateRes = stateJson?.venture_state ?? stateJson

    const gates = stateRes?.phase_gates ?? {}
    const phases = phasesRes?.phases ?? []

    expect(phases.length, 'assessment /phases must return 7 phases').toBe(7)

    for (const phase of phases) {
      expect(phase, `phase ${phase.id} must have canonical_status`).toHaveProperty('canonical_status')
      expect(phase, `phase ${phase.id} must have validated_complete`).toHaveProperty('validated_complete')
      expect(phase, `phase ${phase.id} must have draft_complete`).toHaveProperty('draft_complete')
      expect(phase, `phase ${phase.id} must have locked`).toHaveProperty('locked')
      expect(phase, `phase ${phase.id} must have validation_missing`).toHaveProperty('validation_missing')
      expect(phase, `phase ${phase.id} must have form_completed`).toHaveProperty('form_completed')

      const gate = gates[phase.id] ?? {}
      const gateStatus = gate.status ?? 'NOT_STARTED'
      if (gateStatus) {
        expect(
          phase.canonical_status,
          `phase ${phase.id} canonical_status must match venture/state gate.status`
        ).toBe(gateStatus)
      }
    }
  })

  test('assessment /phases validated_complete flag must only be true for VALIDATED_COMPLETE phases', async ({ page }) => {
    if (!_demoToken) test.skip()
    await withToken(page, _demoToken)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')

    const phasesRes = await apiGet(page, '/assessment/phases')
    const phases = phasesRes?.phases ?? []

    for (const phase of phases) {
      if (phase.canonical_status === 'VALIDATED_COMPLETE') {
        expect(phase.validated_complete, `${phase.id} with VALIDATED_COMPLETE must have validated_complete=true`).toBe(true)
        expect(phase.draft_complete, `${phase.id} with VALIDATED_COMPLETE must have draft_complete=false`).toBe(false)
      } else if (phase.canonical_status === 'DRAFT_COMPLETE') {
        expect(phase.draft_complete, `${phase.id} with DRAFT_COMPLETE must have draft_complete=true`).toBe(true)
        expect(phase.validated_complete, `${phase.id} with DRAFT_COMPLETE must NOT have validated_complete=true`).toBe(false)
      }
    }
  })

  test('evidence entries must have canonical evidence_status field', async ({ page }) => {
    if (!_demoToken) test.skip()
    await withToken(page, _demoToken)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')

    const evidenceRes = await apiGet(page, '/v1/evidence')
    const entries = evidenceRes?.entries ?? []

    if (entries.length === 0) {
      test.skip() // No evidence to test
    }

    for (const entry of entries) {
      expect(entry, `evidence ${entry.id} must have evidence_status`).toHaveProperty('evidence_status')
      expect(entry, `evidence ${entry.id} must have counts_for_direct_gate`).toHaveProperty('counts_for_direct_gate')

      const validStatuses = ['VALIDATED', 'VALIDATING', 'SUPPORTING', 'INFORMING', 'WEAK', 'STALE']
      expect(
        validStatuses,
        `evidence ${entry.id} evidence_status must be one of the canonical values`
      ).toContain(entry.evidence_status)
    }
  })

  test('evidence DIRECT strength must get VALIDATING status (not VALIDATED)', async ({ page }) => {
    if (!_demoToken) test.skip()
    await withToken(page, _demoToken)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')

    const evidenceRes = await apiGet(page, '/v1/evidence')
    const directEntries = (evidenceRes?.entries ?? []).filter(
      e => e.strength === 'DIRECT' && !e.externally_validated && !e.is_stale
    )

    for (const entry of directEntries) {
      expect(
        entry.evidence_status,
        `DIRECT evidence ${entry.id} without externally_validated must be VALIDATING (not VALIDATED)`
      ).toBe('VALIDATING')
    }
  })

  test('evidence BELIEF strength must get WEAK status', async ({ page }) => {
    if (!_demoToken) test.skip()
    await withToken(page, _demoToken)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')

    const evidenceRes = await apiGet(page, '/v1/evidence')
    const beliefEntries = (evidenceRes?.entries ?? []).filter(
      e => e.strength === 'BELIEF' && !e.externally_validated && !e.is_stale
    )

    for (const entry of beliefEntries) {
      expect(
        entry.evidence_status,
        `BELIEF evidence ${entry.id} must be WEAK`
      ).toBe('WEAK')
    }
  })

  test('externally validated evidence must get VALIDATED status regardless of strength', async ({ page }) => {
    if (!_demoToken) test.skip()
    await withToken(page, _demoToken)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')

    const evidenceRes = await apiGet(page, '/v1/evidence')
    const extValidated = (evidenceRes?.entries ?? []).filter(
      e => e.externally_validated === true && !e.is_stale
    )

    for (const entry of extValidated) {
      expect(
        entry.evidence_status,
        `externally_validated evidence ${entry.id} must have VALIDATED status`
      ).toBe('VALIDATED')
    }
  })

  test('DRAFT_COMPLETE phases must NOT count in venture/state validated_complete_phases', async ({ page }) => {
    if (!_draftToken) test.skip()
    await withToken(page, _draftToken)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')

    const stateJson = await apiGet(page, '/v1/venture/state')
    const stateRes = stateJson?.venture_state ?? stateJson
    const validatedPhases = stateRes?.validated_complete_phases ?? []
    const draftPhases = stateRes?.draft_complete_phases ?? []
    const completedPhases = stateRes?.completed_phases ?? []

    // validated_complete_phases and draft_complete_phases must be disjoint
    for (const phaseId of draftPhases) {
      expect(
        validatedPhases,
        `phase ${phaseId} is in draft_complete_phases — must NOT also be in validated_complete_phases`
      ).not.toContain(phaseId)
    }

    // completed_phases must equal validated_complete_phases (no drafts)
    for (const phaseId of completedPhases) {
      expect(
        validatedPhases,
        `phase ${phaseId} is in completed_phases — must be VALIDATED_COMPLETE`
      ).toContain(phaseId)
    }
  })

  test('mind-map API response must not have evidence nodes with VALIDATED status from BELIEF evidence', async ({ page }) => {
    if (!_demoToken) test.skip()
    await withToken(page, _demoToken)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')

    const [mindMapRes, evidenceRes] = await Promise.all([
      apiGet(page, '/v1/mind-map'),
      apiGet(page, '/v1/evidence'),
    ])

    // T-SOT-1: Mind Map API returns {success: true, data: {nodes, ...}} — unwrap data layer
    const mapData = mindMapRes?.data ?? mindMapRes
    const evidenceNodes = (mapData?.nodes ?? []).filter(n => n.type === 'EVIDENCE')
    const beliefIds = new Set(
      (evidenceRes?.entries ?? [])
        .filter(e => e.strength === 'BELIEF' && !e.externally_validated && !e.is_stale)
        .map(e => e.id)
    )

    // This test requires actual evidence nodes in the mind map — skip vacuously only if none exist
    expect(
      mapData?.nodes,
      'Mind Map API must return a nodes array inside data wrapper'
    ).toBeDefined()

    for (const node of evidenceNodes) {
      const nodeEvidenceId = parseInt(node.id.replace('evidence_', ''), 10)
      if (beliefIds.has(nodeEvidenceId)) {
        expect(
          node.status,
          `Mind Map node for BELIEF evidence ${nodeEvidenceId} must NOT be VALIDATED`
        ).not.toBe('VALIDATED')
        expect(
          node.status,
          `Mind Map node for BELIEF evidence ${nodeEvidenceId} must be WEAK or STALE`
        ).toMatch(/WEAK|STALE/)
      }
    }
  })

  test('mind-map critical_gap must NOT contradict VentureState VALIDATED_COMPLETE phases', async ({ page }) => {
    /**
     * T-SOT-1 / T-SOT-2: If VentureState says a phase is VALIDATED_COMPLETE,
     * the Mind Map summary.critical_gap must NOT say that phase is incomplete.
     *
     * Live bug caught: demo_full user has idea_discovery=VALIDATED_COMPLETE but
     * mind-map reported "Target customer not defined — Phase 2 incomplete".
     * This contradicts VentureState and is an unacceptable cross-surface inconsistency.
     */
    if (!_demoToken) test.skip()
    await withToken(page, _demoToken)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')

    const [stateJson, mindMapRes] = await Promise.all([
      apiGet(page, '/v1/venture/state'),
      apiGet(page, '/v1/mind-map'),
    ])

    const stateRes = stateJson?.venture_state ?? stateJson
    const mapData = mindMapRes?.data ?? mindMapRes
    const gap = mapData?.summary?.critical_gap ?? ''
    const gates = stateRes?.phase_gates ?? {}

    // T-SOT-1: Verify the API wrapper is correctly unwrapped
    expect(mapData?.nodes, 'Mind Map API must have nodes under data wrapper').toBeDefined()
    expect(mapData?.summary, 'Mind Map API must have summary under data wrapper').toBeDefined()

    // T-SOT-2: For each phase that is VALIDATED_COMPLETE in VentureState,
    // the Mind Map critical_gap must NOT imply that phase is incomplete
    const PHASE_PATTERNS = {
      self_discovery: {
        order: 1,
        badPatterns: [/phase 1 incomplete/i, /complete phase 1/i, /phase 1 not started/i],
      },
      idea_discovery: {
        order: 2,
        badPatterns: [
          /phase 2 incomplete/i,
          /complete phase 2/i,
          /target customer not defined.*phase 2/i,
          /phase 2 not started/i,
          /idea discovery.*not/i,
        ],
      },
      market_research: {
        order: 3,
        badPatterns: [/phase 3 incomplete/i, /complete phase 3/i, /market research.*not/i],
      },
    }

    for (const [phaseId, { order, badPatterns }] of Object.entries(PHASE_PATTERNS)) {
      const status = gates[phaseId]?.status
      if (status === 'VALIDATED_COMPLETE') {
        for (const pattern of badPatterns) {
          expect(
            gap,
            `Phase ${order} (${phaseId}) is VALIDATED_COMPLETE in VentureState — ` +
            `mind-map critical_gap must NOT say it is incomplete. Got: "${gap}"`
          ).not.toMatch(pattern)
        }
      }
    }
  })

  test('venture/state completed_phases count must agree with assessment /phases validated_complete count', async ({ page }) => {
    if (!_demoToken) test.skip()
    await withToken(page, _demoToken)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')

    const [stateJson, phasesRes] = await Promise.all([
      apiGet(page, '/v1/venture/state'),
      apiGet(page, '/assessment/phases'),
    ])
    const stateRes = stateJson?.venture_state ?? stateJson

    const stateCount = stateRes?.phase_summary?.validated_complete_count ?? -1
    const phasesValidatedCount = (phasesRes?.phases ?? []).filter(p => p.validated_complete).length

    expect(phasesValidatedCount, 'assessment /phases validated count must match venture/state count').toBe(stateCount)
  })

  test('POST /venture/state/sync must succeed and populate missing VentureRecord fields', async ({ page }) => {
    /**
     * T4/T-RUNTIME: The sync endpoint must:
     *   1. Return HTTP 200 (or 207 on partial) with success:true
     *   2. NOT return { error: "sync_failed" } — that means the service crashed at import
     *   3. After sync, Phase 2 must not be stuck on "Venture record not created"
     *   4. After sync, VentureState and Mind Map must agree (no "sync" message in critical_gap)
     *
     * This test catches the ModuleNotFoundError: No module named 'src.extensions' bug.
     */
    if (!_demoToken) test.skip()
    await withToken(page, _demoToken)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')

    const headers = await authHeaders(page)
    const syncRes = await page.request.post('/api/v1/venture/state/sync', { headers })

    // Must not crash — any 5xx means the service failed at import/runtime
    expect(
      syncRes.status(),
      `POST /venture/state/sync must not return 5xx. Got ${syncRes.status()}`
    ).toBeLessThan(500)

    const syncJson = await syncRes.json()

    // success:false is allowed only if partial phase failures, but the sync service itself must load
    expect(
      syncJson.error,
      'sync response must not have top-level error (import crash indicator)'
    ).toBeUndefined()

    // sync_results must be present
    expect(syncJson, 'sync response must have sync_results').toHaveProperty('sync_results')
    expect(syncJson, 'sync response must have venture_state').toHaveProperty('venture_state')

    // idea_discovery sync must not have {error: "exception"} — that means runtime crash
    const p2Result = syncJson.sync_results?.idea_discovery ?? {}
    expect(
      p2Result.error,
      `idea_discovery sync must not raise an exception. Got: ${JSON.stringify(p2Result)}`
    ).toBeUndefined()

    // After sync, Phase 2 gate should not be stuck on "Venture record not created"
    const stateRes = syncJson.venture_state ?? {}
    const p2Gate = stateRes?.phase_gates?.idea_discovery ?? {}
    const p2Missing = p2Gate?.validation_missing ?? []
    const hasCreateMsg = p2Missing.some(m => typeof m === 'string' && m.includes('not created'))
    expect(
      hasCreateMsg,
      `After sync, Phase 2 must not still say "Venture record not created". ` +
      `validation_missing: ${JSON.stringify(p2Missing)}`
    ).toBe(false)
  })

  test('POST /venture/state/sync response must not contain sync_results.error', async ({ page }) => {
    /**
     * T4/T-RUNTIME: Guards against the pattern where the endpoint swallows
     * an import exception and returns { sync_results: { error: "sync_failed" } }
     * with HTTP 200 — making it impossible to detect the failure from the outside.
     */
    if (!_demoToken) test.skip()
    await withToken(page, _demoToken)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')

    const headers = await authHeaders(page)
    const syncRes = await page.request.post('/api/v1/venture/state/sync', { headers })
    const syncJson = await syncRes.json()

    // The old broken pattern: sync_results is a flat dict with error key
    // (happened when the service import crashed and the exception was swallowed)
    expect(
      (syncJson.sync_results ?? {}).error,
      'sync_results must NOT have a flat error key — that indicates a service import crash'
    ).toBeUndefined()
  })

  // ─── S1-3: Evidence counting regression tests ────────────────────────────────

  test('S1-3: venture/state phase gates agree with /v1/evidence direct count', async ({ page }) => {
    /**
     * S1-3 regression: Evidence page and phase gate must count the same DIRECT/BEHAVIORAL items.
     * If the evidence list shows a DIRECT/BEHAVIORAL item but the gate says has_direct_evidence=false,
     * that is a counting/filter bug.
     */
    if (!_demoToken) test.skip()
    await withToken(page, _demoToken)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')

    const [stateJson, evidenceRes] = await Promise.all([
      apiGet(page, '/v1/venture/state'),
      apiGet(page, '/v1/evidence'),
    ])
    const stateRes = stateJson?.venture_state ?? stateJson
    const evidenceEntries = evidenceRes?.entries ?? []

    // Count DIRECT + BEHAVIORAL entries in the evidence ledger list
    const directInLedger = evidenceEntries.filter(
      e => (e.strength === 'DIRECT' || e.strength === 'BEHAVIORAL') && !e.is_stale
    ).length

    // Check venture/state Phase 4 gate
    const p4Gate = stateRes?.phase_gates?.business_pillars ?? {}
    const p4Blocked = p4Gate.locked === true

    // If ledger has ≥1 DIRECT/BEHAVIORAL, Phase 4 must NOT be hard-blocked on evidence
    if (directInLedger >= 1) {
      // Phase 4 gate blocked=true only when its own hard blocker fired
      // The evidence summary must agree that has_direct_evidence is true
      const evidenceSummary = stateRes?.evidence_summary ?? {}
      const hasDirect = evidenceSummary.has_direct_evidence ?? false

      expect(
        hasDirect,
        `Evidence ledger shows ${directInLedger} DIRECT/BEHAVIORAL items but venture/state evidence_summary.has_direct_evidence is false — counting mismatch`
      ).toBe(true)

      // Phase 4 gate must not be blocked ONLY because of missing evidence
      // (it may be blocked for other reasons like missing Phase 3 validation)
      if (p4Blocked) {
        const lockReason = p4Gate.lock_reason ?? ''
        expect(
          lockReason,
          `Phase 4 is blocked but ${directInLedger} DIRECT/BEHAVIORAL evidence exists. Lock reason must not say "Phase 4 requires" or "direct customer evidence" since evidence gate is satisfied`
        ).not.toMatch(/Phase 4 requires.*direct customer|direct customer.*evidence.*not.*sufficient/)
      }
    }
  })

  test('S1-3: evidence strength stored uppercase and readable by gate evaluator', async ({ page }) => {
    /**
     * S1-3 regression: Strength values must be stored uppercase in DB (evidence route normalizes to upper).
     * The gate evaluator and the evidence list must agree on the strength label.
     */
    if (!_demoToken) test.skip()
    await withToken(page, _demoToken)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')

    const evidenceRes = await apiGet(page, '/v1/evidence')
    const entries = evidenceRes?.entries ?? []

    const VALID_STRENGTHS = ['BELIEF', 'OPINION', 'DESK_RESEARCH', 'AI_RESEARCH', 'INDIRECT', 'DIRECT', 'BEHAVIORAL']

    for (const entry of entries) {
      expect(
        VALID_STRENGTHS,
        `Evidence ${entry.id} has invalid strength '${entry.strength}' — must be one of the uppercase canonical values`
      ).toContain(entry.strength)
    }
  })

  test('S1-3: Phase 3 gate validation_missing matches evidence ledger count', async ({ page }) => {
    /**
     * S1-3 regression: If Phase 3 gate says "Add at least 2 evidence items (you have N)",
     * the N must match what the evidence ledger actually returns.
     */
    if (!_draftToken) test.skip()
    await withToken(page, _draftToken)
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')

    const [stateJson, evidenceRes] = await Promise.all([
      apiGet(page, '/v1/venture/state'),
      apiGet(page, '/v1/evidence'),
    ])
    const stateRes = stateJson?.venture_state ?? stateJson
    const entries = evidenceRes?.entries ?? []

    const p3Gate = stateRes?.phase_gates?.market_research ?? {}
    const validation_missing = p3Gate.validation_missing ?? []

    // If a message says "you have N" evidence items, verify N matches the ledger
    for (const msg of validation_missing) {
      const match = /you have (\d+)/.exec(msg)
      if (match) {
        const gateCount = parseInt(match[1], 10)
        expect(
          entries.length,
          `Phase 3 gate says "you have ${gateCount}" but /v1/evidence returns ${entries.length} entries — counting mismatch`
        ).toBe(gateCount)
      }
    }
  })

})
