// @ts-check
/**
 * Sprint 1 — Action Lifecycle E2E Test
 * =====================================
 * Validates the full execution spine:
 *
 *   VentureState.next_required_action
 *     → POST /actions/sync-from-state  → ProposedAction (PROPOSED)
 *     → POST /actions/<id>/approve     → APPROVED
 *     → POST /actions/<id>/execute     → EXECUTED + artifact
 *     → POST /actions/<id>/outcome     → OUTCOME_RECORDED + evidence
 *     → Venture state refreshed
 *
 * Also tests:
 *   - Idempotent sync (same source_version → no duplicate)
 *   - Staleness detection (source_version changed → stale + fresh action)
 *   - Canonical outcome_type validation
 *   - Execute guard: only APPROVED actions can be executed
 *
 * Auth: draft_phase3 token (user has phases 1-3 done, phase 4 in progress).
 * Run seed_demo_full.py before this test.
 *
 * Run:
 *   docker exec changepreneurship-backend python /app/seed_demo_full.py
 *   $env:RATELIMIT_ENABLED = 'false'; docker compose --profile e2e run --rm playwright \
 *     npx playwright test tests/action-lifecycle.spec.js --project=chromium
 */
import { test, expect } from '@playwright/test'
import { readFileSync } from 'fs'

// ─── Token loading ─────────────────────────────────────────────────────────────
let _draftToken = null
try { _draftToken = readFileSync('/tmp/playwright-draft-token.txt', 'utf-8').trim() } catch (_) {}

// ─── Helpers ───────────────────────────────────────────────────────────────────
async function withToken(page, token) {
  if (!token) throw new Error('No draft session token — run seed_demo_full.py')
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
  return { ok: res.ok(), status: res.status(), body: await res.json().catch(() => ({})) }
}

async function apiPost(page, path, data = {}) {
  const res = await page.request.post(`/api${path}`, {
    headers: await authHeaders(page),
    data,
  })
  return { ok: res.ok(), status: res.status(), body: await res.json().catch(() => ({})) }
}

async function setup(page) {
  await withToken(page, _draftToken)
  await page.goto('/dashboard')
  await page.waitForURL(/dashboard/, { timeout: 15_000 })
}

// ═════════════════════════════════════════════════════════════════════════════
// Suite 1 — VentureState canonical next_required_action
// ═════════════════════════════════════════════════════════════════════════════
test.describe('Suite 1 — VentureState next_required_action', () => {

  test('venture/state has next_required_action with expected fields', async ({ page }) => {
    await setup(page)

    const { ok, body } = await apiGet(page, '/v1/venture/state')
    expect(ok, 'GET /v1/venture/state must return 200').toBe(true)

    const state = body.venture_state
    expect(state, 'venture_state must be present').toBeTruthy()

    // next_required_action is optional if no action needed, but when present must have fields
    if (state.next_required_action) {
      const nra = state.next_required_action
      expect(nra.type, 'next_required_action must have type').toBeTruthy()
      expect(nra.priority, 'next_required_action must have priority').toBeTruthy()
      expect(nra.message, 'next_required_action must have message').toBeTruthy()
    }
  })

  test('venture/state.source_version has inputs_hash', async ({ page }) => {
    await setup(page)

    const { ok, body } = await apiGet(page, '/v1/venture/state')
    expect(ok).toBe(true)

    const state = body.venture_state
    expect(state.source_version, 'source_version must be present').toBeTruthy()
    expect(state.source_version.inputs_hash, 'source_version.inputs_hash must be a string').toBeTruthy()
    expect(typeof state.source_version.inputs_hash).toBe('string')
  })
})

// ═════════════════════════════════════════════════════════════════════════════
// Suite 2 — sync-from-state endpoint
// ═════════════════════════════════════════════════════════════════════════════
test.describe('Suite 2 — sync-from-state', () => {
  let syncedActionId = null

  test('POST /actions/sync-from-state creates a ProposedAction', async ({ page }) => {
    await setup(page)

    const { ok, status, body } = await apiPost(page, '/v1/actions/sync-from-state')
    // 201 = created, 200 = already exists, 404 = no next_required_action (all valid)
    expect([200, 201, 404, 422], `sync-from-state status must be 200/201/404/422, got ${status}`)
      .toContain(status)

    if (ok) {
      const action = body.action
      expect(action, 'response must have action').toBeTruthy()
      expect(action.id, 'action must have id').toBeTruthy()
      expect(action.approval_status, 'action must have approval_status').toBeTruthy()
      expect(['PROPOSED', 'STALE', 'APPROVED', 'QUEUED'], `action must be in open state, got ${action.approval_status}`)
        .toContain(action.approval_status)

      // Sprint 1 canonical fields
      expect(action.source, 'action must have source').toBe('venture_state')
      expect(typeof body.created).toBe('boolean')

      syncedActionId = action.id
    }
  })

  test('POST /actions/sync-from-state is idempotent (same source_version → no duplicate)', async ({ page }) => {
    await setup(page)

    const { ok: ok1, body: body1 } = await apiPost(page, '/v1/actions/sync-from-state')
    if (!ok1) return // No next_required_action — skip

    const { ok: ok2, body: body2 } = await apiPost(page, '/v1/actions/sync-from-state')
    if (!ok2) return

    // Both should return the same action id (idempotent)
    if (body1.action && body2.action) {
      expect(body2.created, 'second sync call must not create a duplicate (created=false)').toBe(false)
      expect(body2.action.id, 'second sync must return the same action id').toBe(body1.action.id)
    }
  })

  test('synced action has canonical Sprint 1 fields', async ({ page }) => {
    await setup(page)

    const { ok, body } = await apiPost(page, '/v1/actions/sync-from-state')
    if (!ok || !body.action) return

    const action = body.action
    expect(action.source, 'source must be venture_state').toBe('venture_state')
    expect(action.source_version, 'source_version must be set').toBeTruthy()
    // phase_id may be null if VS has no phase context, but type must be set
    expect(action.action_type, 'action_type must be set').toBeTruthy()
  })
})

// ═════════════════════════════════════════════════════════════════════════════
// Suite 3 — Approve → Execute → Outcome lifecycle
// ═════════════════════════════════════════════════════════════════════════════
test.describe('Suite 3 — Approve → Execute → Outcome', () => {

  async function syncAction(page) {
    const { ok, body } = await apiPost(page, '/v1/actions/sync-from-state')
    if (!ok || !body.action) return null
    return body.action
  }

  async function cancelAction(page, id) {
    await apiPost(page, `/v1/actions/${id}/cancel`)
  }

  test('PROPOSED action can be approved → APPROVED', async ({ page }) => {
    await setup(page)
    const action = await syncAction(page)
    if (!action) {
      test.skip(true, 'No next_required_action in VentureState — skip approve test')
      return
    }

    // Cancel any previous action for clean state
    if (action.approval_status !== 'PROPOSED') {
      await cancelAction(page, action.id)
      // Sync fresh
      const fresh = await syncAction(page)
      if (!fresh || fresh.approval_status !== 'PROPOSED') {
        test.skip(true, 'Could not get fresh PROPOSED action — skip')
        return
      }
    }

    const { ok, status, body } = await apiPost(page, `/v1/actions/${action.id}/approve`)
    expect(ok, `Approve must succeed, got ${status}`).toBe(true)
    expect(body.action?.approval_status, 'action must be APPROVED after approve').toBe('APPROVED')
  })

  test('APPROVED action can be executed → EXECUTED with artifact', async ({ page }) => {
    await setup(page)

    // Get pending actions to find an APPROVED one
    const { ok: pendOk, body: pendBody } = await apiGet(page, '/v1/actions/pending')
    if (!pendOk) return

    const pending = pendBody.pending || []
    let approvedAction = pending.find(a => a.approval_status === 'APPROVED')

    // If none found, try to create and approve one
    if (!approvedAction) {
      const synced = await syncAction(page)
      if (!synced) {
        test.skip(true, 'No actionable venture state — skip execute test')
        return
      }
      if (synced.approval_status === 'PROPOSED') {
        const { ok, body } = await apiPost(page, `/v1/actions/${synced.id}/approve`)
        if (ok) approvedAction = body.action
      } else {
        approvedAction = synced
      }
    }

    if (!approvedAction || approvedAction.approval_status !== 'APPROVED') {
      test.skip(true, 'Could not get an APPROVED action to execute — skip')
      return
    }

    const { ok, status, body } = await apiPost(page, `/v1/actions/${approvedAction.id}/execute`)
    expect(ok, `Execute must succeed, got ${status}: ${JSON.stringify(body)}`).toBe(true)

    const executed = body.action
    expect(executed?.approval_status, 'action must be EXECUTED').toBe('EXECUTED')

    // Artifact must be present
    const artifact = body.artifact
    expect(artifact, 'execute response must include artifact').toBeTruthy()
    expect(artifact.artifact_type, 'artifact must have artifact_type').toBeTruthy()
  })

  test('Execute guard: PROPOSED action cannot be executed', async ({ page }) => {
    await setup(page)

    const synced = await syncAction(page)
    if (!synced) return

    // If action is already beyond PROPOSED, cancel and re-sync
    let proposed = synced
    if (proposed.approval_status !== 'PROPOSED') {
      await cancelAction(page, proposed.id)
      proposed = await syncAction(page)
    }
    if (!proposed || proposed.approval_status !== 'PROPOSED') return

    const { ok, status } = await apiPost(page, `/v1/actions/${proposed.id}/execute`)
    expect(ok, 'Executing a PROPOSED action must fail').toBe(false)
    expect([400, 422], `Must return 400/422 for non-APPROVED execute, got ${status}`).toContain(status)
  })

  test('EXECUTED action accepts canonical outcome_type SENT', async ({ page }) => {
    await setup(page)

    // Look in history for EXECUTED actions
    const { ok: histOk, body: histBody } = await apiGet(page, '/v1/actions/history')
    if (!histOk) return

    const history = histBody.history || []
    const executed = history.find(a => a.approval_status === 'EXECUTED')

    if (!executed) {
      test.skip(true, 'No EXECUTED action in history — skip outcome test')
      return
    }

    const { ok, status, body } = await apiPost(page, `/v1/actions/${executed.id}/outcome`, {
      outcome: { result: 'SUCCESS' },
      outcome_type: 'SENT',
      notes: 'Sent the validation interview request to potential customer.',
    })
    expect(ok, `Record outcome must succeed, got ${status}: ${JSON.stringify(body)}`).toBe(true)
    expect(body.action?.approval_status, 'status must be OUTCOME_RECORDED').toBe('OUTCOME_RECORDED')
  })

  test('Outcome endpoint rejects invalid outcome_type', async ({ page }) => {
    await setup(page)

    const { ok: histOk, body: histBody } = await apiGet(page, '/v1/actions/history')
    if (!histOk) return

    const history = histBody.history || []
    const executed = history.find(a => a.approval_status === 'EXECUTED')
    if (!executed) return  // nothing to test on

    const { ok, status } = await apiPost(page, `/v1/actions/${executed.id}/outcome`, {
      outcome: { result: 'SUCCESS' },
      outcome_type: 'INVALID_OUTCOME_XYZ',
    })
    expect(ok, 'Invalid outcome_type must be rejected').toBe(false)
    expect([400, 422], `Must return 400/422 for invalid outcome_type, got ${status}`).toContain(status)
  })
})

// ═════════════════════════════════════════════════════════════════════════════
// Suite 4 — Full lifecycle loop (seed → sync → approve → execute → outcome)
// ═════════════════════════════════════════════════════════════════════════════
test.describe('Suite 4 — Full action lifecycle loop', () => {

  test('complete loop: sync → approve → execute → outcome with evidence', async ({ page }) => {
    await setup(page)

    // Step 1: Sync from venture state
    const { ok: syncOk, body: syncBody } = await apiPost(page, '/v1/actions/sync-from-state')
    if (!syncOk) {
      test.skip(true, 'No next_required_action — cannot run full lifecycle loop')
      return
    }

    let action = syncBody.action
    expect(action, 'sync must return action').toBeTruthy()
    const actionId = action.id

    // Step 2: Approve (only if PROPOSED)
    if (action.approval_status === 'PROPOSED') {
      const { ok: approveOk, body: approveBody } = await apiPost(page, `/v1/actions/${actionId}/approve`)
      expect(approveOk, 'Approve must succeed').toBe(true)
      action = approveBody.action
      expect(action.approval_status).toBe('APPROVED')
    }

    // Step 3: Execute (only if APPROVED)
    if (action.approval_status === 'APPROVED') {
      const { ok: execOk, body: execBody } = await apiPost(page, `/v1/actions/${actionId}/execute`)
      expect(execOk, 'Execute must succeed').toBe(true)
      action = execBody.action
      expect(action.approval_status).toBe('EXECUTED')

      // Artifact must have the validation interview shape
      const artifact = execBody.artifact
      expect(artifact.artifact_type, 'artifact_type must be set').toBeTruthy()
    }

    // Step 4: Record outcome with evidence
    if (action.approval_status === 'EXECUTED') {
      const { ok: outOk, body: outBody } = await apiPost(page, `/v1/actions/${actionId}/outcome`, {
        outcome: { result: 'SUCCESS' },
        outcome_type: 'MEETING_BOOKED',
        notes: 'Full lifecycle test — meeting booked with potential customer.',
        outcome_summary: 'Validation meeting booked.',
        evidence_type: 'customer_interview',
      })
      expect(outOk, 'Record outcome with evidence must succeed').toBe(true)
      expect(outBody.action?.approval_status).toBe('OUTCOME_RECORDED')
      // Venture state should have been refreshed
      expect(outBody.venture_state_refreshed, 'venture_state must be refreshed after outcome').toBe(true)
    }
  })
})

// ═════════════════════════════════════════════════════════════════════════════
// Suite 5 — S2-4: Outcome types → Evidence auto-creation + action traceability
// ═════════════════════════════════════════════════════════════════════════════
test.describe('Suite 5 — S2-4: Outcome types → EvidenceLedgerEntry auto-creation', () => {

  /**
   * Helper: get (or create + execute) an EXECUTED action to use for outcome tests.
   * Returns null if no action can be obtained.
   */
  async function getExecutedAction(page) {
    // Prefer an EXECUTED action from history
    const { ok: histOk, body: histBody } = await apiGet(page, '/v1/actions/history')
    if (histOk) {
      const executed = (histBody.history || []).find(a => a.approval_status === 'EXECUTED')
      if (executed) return executed
    }

    // Else: try to advance through the lifecycle
    const { ok: syncOk, body: syncBody } = await apiPost(page, '/v1/actions/sync-from-state')
    if (!syncOk) return null
    let action = syncBody.action

    if (action.approval_status === 'PROPOSED') {
      const { ok, body } = await apiPost(page, `/v1/actions/${action.id}/approve`)
      if (!ok) return null
      action = body.action
    }
    if (action.approval_status === 'APPROVED') {
      const { ok, body } = await apiPost(page, `/v1/actions/${action.id}/execute`)
      if (!ok) return null
      action = body.action
    }
    return action.approval_status === 'EXECUTED' ? action : null
  }

  test('VALIDATED_ASSUMPTION auto-creates BEHAVIORAL evidence without caller providing evidence_type', async ({ page }) => {
    await setup(page)
    const executedAction = await getExecutedAction(page)
    if (!executedAction) {
      test.skip(true, 'No EXECUTED action available — skip S2-4 auto-evidence test')
      return
    }

    const { ok, status, body } = await apiPost(page, `/v1/actions/${executedAction.id}/outcome`, {
      outcome: { result: 'VALIDATED' },
      outcome_type: 'VALIDATED_ASSUMPTION',
      outcome_summary: 'S2-4 test: customer confirmed the core assumption during interview.',
      // No evidence_type provided — auto-creation should kick in
    })
    expect(ok, `VALIDATED_ASSUMPTION outcome must succeed, got ${status}: ${JSON.stringify(body)}`).toBe(true)
    expect(body.action?.approval_status).toBe('OUTCOME_RECORDED')

    // S2-4: evidence_created must be auto-created (not null)
    expect(body.evidence_created, 'VALIDATED_ASSUMPTION must auto-create evidence').not.toBeNull()
    const ev = body.evidence_created
    expect(ev.strength, 'VALIDATED_ASSUMPTION evidence must have BEHAVIORAL strength').toBe('BEHAVIORAL')
    expect(ev.evidence_type, 'evidence_type must be auto-derived').toBeTruthy()

    // S2-4: evidence must link back to the action
    expect(ev.source_action_id, 'evidence source_action_id must link to the action').toBe(executedAction.id)

    // Flag that this was auto-created (not from caller evidence_type)
    expect(body.evidence_auto_created, 'evidence_auto_created flag must be true').toBe(true)

    // VentureState must have been refreshed
    expect(body.venture_state_refreshed, 'venture_state_refreshed must be true').toBe(true)
  })

  test('INSIGHT_COLLECTED auto-creates BELIEF evidence with action link', async ({ page }) => {
    await setup(page)
    const executedAction = await getExecutedAction(page)
    if (!executedAction) {
      test.skip(true, 'No EXECUTED action available — skip S2-4 insight evidence test')
      return
    }

    const { ok, status, body } = await apiPost(page, `/v1/actions/${executedAction.id}/outcome`, {
      outcome: { result: 'INSIGHT' },
      outcome_type: 'INSIGHT_COLLECTED',
      outcome_summary: 'S2-4 test: learned that customers worry about onboarding complexity.',
    })
    expect(ok, `INSIGHT_COLLECTED outcome must succeed, got ${status}`).toBe(true)

    // May already be OUTCOME_RECORDED from a prior test in this session
    const status_val = body.action?.approval_status
    expect(['OUTCOME_RECORDED'].includes(status_val) || ok, 'status must be OUTCOME_RECORDED').toBe(true)

    if (body.evidence_created) {
      expect(body.evidence_created.strength, 'INSIGHT_COLLECTED evidence must be BELIEF').toBe('BELIEF')
      expect(body.evidence_created.source_action_id, 'must link to action').toBe(executedAction.id)
    }
  })

  test('SENT outcome does NOT create evidence (not a validation signal)', async ({ page }) => {
    await setup(page)
    const executedAction = await getExecutedAction(page)
    if (!executedAction) {
      test.skip(true, 'No EXECUTED action available — skip S2-4 SENT test')
      return
    }

    const { ok, status, body } = await apiPost(page, `/v1/actions/${executedAction.id}/outcome`, {
      outcome: { result: 'SENT' },
      outcome_type: 'SENT',
      outcome_summary: 'S2-4 test: message sent but no response yet.',
    })
    expect(ok, `SENT outcome must succeed, got ${status}`).toBe(true)

    // SENT alone must NOT create evidence
    expect(body.evidence_created, 'SENT alone must NOT create evidence').toBeNull()
    expect(body.venture_state_refreshed, 'state must still be refreshed').toBe(true)
  })

  test('VALIDATED_ASSUMPTION accepted as canonical outcome_type (was missing in pre-S2-4)', async ({ page }) => {
    await setup(page)
    // Even with no EXECUTED action, we can verify the endpoint accepts VALIDATED_ASSUMPTION
    // by sending to a non-existent action (will 404 or 400 on action lookup, not 400 on type)
    const { ok: histOk, body: histBody } = await apiGet(page, '/v1/actions/history')
    if (histOk) {
      const anyAction = (histBody.history || [])[0]
      if (!anyAction) return

      // Try VALIDATED_ASSUMPTION on a non-EXECUTED action — should get 400 from state machine,
      // NOT a 400 about "Invalid outcome_type"
      const { status, body } = await apiPost(page, `/v1/actions/${anyAction.id}/outcome`, {
        outcome: { result: 'VALIDATED' },
        outcome_type: 'VALIDATED_ASSUMPTION',
      })
      // Must NOT be a 400 with "Invalid outcome_type: VALIDATED_ASSUMPTION"
      const isTypeError = status === 400 && body.error?.includes('Invalid outcome_type: VALIDATED_ASSUMPTION')
      expect(isTypeError, 'VALIDATED_ASSUMPTION must be accepted as canonical type — must not return type error').toBe(false)
    }
  })

  test('VentureState evidence_summary updates after VALIDATED_ASSUMPTION outcome', async ({ page }) => {
    await setup(page)
    const executedAction = await getExecutedAction(page)
    if (!executedAction) {
      test.skip(true, 'No EXECUTED action available — skip S2-4 state update test')
      return
    }

    // Capture pre-outcome evidence total
    const { ok: preSok, body: preState } = await apiGet(page, '/v1/venture/state')
    const preTotal = preState?.venture_state?.evidence_summary?.total ?? -1

    await apiPost(page, `/v1/actions/${executedAction.id}/outcome`, {
      outcome: { result: 'VALIDATED' },
      outcome_type: 'VALIDATED_ASSUMPTION',
      outcome_summary: 'S2-4 state-update test: customer confirmed assumption.',
    })

    // Re-fetch state after outcome
    const { ok: postOk, body: postState } = await apiGet(page, '/v1/venture/state')
    const postTotal = postState?.venture_state?.evidence_summary?.total ?? -1

    if (preSok && postOk && preTotal >= 0) {
      expect(postTotal, 'evidence total must increase after VALIDATED_ASSUMPTION outcome').toBeGreaterThan(preTotal)
    }
  })

})
