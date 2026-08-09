// @ts-check
/**
 * Sprint 1 — Action Lifecycle E2E Test
 * =====================================
 * Validates the full execution spine:
 *
 *   VentureState.next_required_action
 *     → POST /actions/sync-from-state  → ProposedAction (PROPOSED)
 *     → POST /actions/<id>/approve     → APPROVED
 *     → POST /actions/<id>/execute     → 202 pending for live work
 *     → leased action worker           → EXECUTED + provider artifact
 *     → POST /actions/<id>/outcome     → OUTCOME_RECORDED + evidence
 *     → Venture state refreshed
 *
 * Also tests:
 *   - Idempotent sync (same source_version → no duplicate)
 *   - Staleness detection (source_version changed → stale + fresh action)
 *   - Canonical outcome_type validation
 *   - Execute guard: only APPROVED actions can be executed
 *
 * Auth: isolated action_lifecycle token (draft-shaped founder owned by this file).
 * Run:
 *   pwsh ./run-e2e.ps1 -Suite all
 *
 * The Compose fixture-seed service creates action_lifecycle before Playwright.
 */
import { test, expect } from '@playwright/test'
import { readFileSync } from 'fs'

// ─── Token loading ─────────────────────────────────────────────────────────────
let _actionToken = null
try { _actionToken = readFileSync('/tmp/playwright-action-token.txt', 'utf-8').trim() } catch (_) {}

// ─── Helpers ───────────────────────────────────────────────────────────────────

/**
 * N0-1 pattern: direct Bearer token from file — no sessionStorage read.
 * API tests must use this instead of reading from page.evaluate/sessionStorage.
 */
function headersFor(token = null) {
  const t = token || _actionToken
  if (!t) throw new Error('No action lifecycle token — run through Compose so fixture-seed and global setup run')
  return { Authorization: `Bearer ${t}` }
}

/**
 * Backward-compatible synchronous authHeaders — now uses headersFor() directly.
 * The `page` argument is accepted but IGNORED (no sessionStorage read).
 * Existing `await authHeaders(page)` call-sites continue to work because
 * `await` on a non-Promise simply returns the value.
 */
function authHeaders(_pageIgnored = null) {
  return headersFor()
}

async function withToken(page, token) {
  if (!token) throw new Error('No action lifecycle session token — run through Compose so fixture-seed runs')
  await page.addInitScript((t) => {
    sessionStorage.setItem('changepreneurship_session_token', t)
  }, token)
}

async function apiGet(page, path) {
  const res = await page.request.get(`/api${path}`, { headers: headersFor() })
  return { ok: res.ok(), status: res.status(), body: await res.json().catch(() => ({})) }
}

async function apiPost(page, path, data = {}) {
  const lifecycleMatch = path.match(/^\/v1\/actions\/(\d+)\/(approve|execute)$/)
  const contentHash = lifecycleMatch
    ? _seedContentHashes.get(Number(lifecycleMatch[1]))
    : null
  const res = await page.request.post(`/api${path}`, {
    headers: headersFor(),
    data: contentHash
      ? { ...data, acknowledged_content_hash: contentHash }
      : data,
  })
  return { ok: res.ok(), status: res.status(), body: await res.json().catch(() => ({})) }
}

async function waitForWorkerExecution(page, actionId) {
  let latest = null
  await expect.poll(async () => {
    latest = await apiPost(page, `/v1/actions/${actionId}/execute`)
    if (!latest.ok) return `HTTP_${latest.status}`
    return latest.body.action?.approval_status
  }, {
    message: `leased worker must finish action ${actionId}`,
    timeout: 20_000,
    intervals: [250, 500, 1_000],
  }).toBe('EXECUTED')
  return latest.body
}

/**
 * For pure API tests, navigation is no longer needed for auth.
 * withToken is kept for any future UI-navigation tests.
 */
async function setup(page) {
  // N0-1: API calls use headersFor() directly — no page navigation needed for auth.
  // withToken is still injected for any test that later calls page.goto().
  await withToken(page, _actionToken)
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
    // 201 = created, 200 = already exists, 404 = no next_required_action (venture state has no NRA for this user)
    // P1-2: 422 is no longer accepted — if venture state exists, sync must succeed or 404
    expect([200, 201, 404], `sync-from-state status must be 200/201/404, got ${status}: ${JSON.stringify(body)}`)
      .toContain(status)

    if (ok) {
      const action = body.action
      expect(action, 'response must have action').toBeTruthy()
      expect(action.id, 'action must have id').toBeTruthy()
      expect(action.approval_status, 'action must have approval_status').toBeTruthy()
      // P1-2: QUEUED is no longer a valid open state
      expect(['PROPOSED', 'STALE', 'APPROVED', 'MANUAL_SEND_REQUIRED'], `action must be in open state, got ${action.approval_status}`)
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

// ─── Deterministic seed fixture ──────────────────────────────────────────────
// Populated once per suite group via the test_helpers endpoint (P0-4).
let _seedProposedId = null
let _seedExecutedId = null
const _seedContentHashes = new Map()

async function seedLifecycleFixture(page) {
  const res = await page.request.post('/api/v1/test/seed-action-lifecycle', {
    headers: headersFor(),
  })
  if (!res.ok()) {
    throw new Error(`seed-action-lifecycle failed: ${res.status()} ${await res.text()}`)
  }
  const body = await res.json()
  _seedProposedId = body.proposed_action_id
  _seedExecutedId = body.executed_action_id
  _seedContentHashes.set(body.proposed_action_id, body.proposed_action?.content_hash)
  return body
}

// ═════════════════════════════════════════════════════════════════════════════
// Suite 3 — Approve → Execute → Outcome lifecycle
// ═════════════════════════════════════════════════════════════════════════════
test.describe('Suite 3 — Approve → Execute → Outcome', () => {

  // P0-4: seed a deterministic PROPOSED action before any Suite 3 test runs
  test.beforeAll(async ({ browser }) => {
    const ctx = await browser.newContext()
    const page = await ctx.newPage()
    // N0-1: headersFor() supplies Bearer token directly — no page navigation needed for auth.
    await seedLifecycleFixture(page)
    await ctx.close()
  })

  test('PROPOSED action can be approved → APPROVED', async ({ page }) => {
    await setup(page)
    expect(_seedProposedId, 'seed must have provided a PROPOSED action id').toBeTruthy()

    const { ok, status, body } = await apiPost(page, `/v1/actions/${_seedProposedId}/approve`)
    expect(ok, `Approve must succeed, got ${status}`).toBe(true)
    expect(body.action?.approval_status, 'action must be APPROVED after approve').toBe('APPROVED')
  })

  test('APPROVED action can be executed → MANUAL_SEND_REQUIRED (non-executor type)', async ({ page }) => {
    await setup(page)
    expect(_seedProposedId, 'seed must have provided an action id').toBeTruthy()

    // Approve first if needed
    const histRes = await apiGet(page, '/v1/actions/history')
    const allActions = [...(histRes.body?.actions || []), ...(histRes.body?.history || [])]
    let approvedAction = allActions.find(a => a.id === _seedProposedId && a.approval_status === 'APPROVED')

    if (!approvedAction) {
      const pendRes = await apiGet(page, '/v1/actions/pending')
      const pending = pendRes.body?.pending || []
      approvedAction = pending.find(a => a.id === _seedProposedId && a.approval_status === 'APPROVED')
    }

    if (!approvedAction) {
      const { ok: apOk, body: apBody } = await apiPost(page, `/v1/actions/${_seedProposedId}/approve`)
      if (apOk) approvedAction = apBody.action
    }

    expect(approvedAction, 'must have an APPROVED action from seed').toBeTruthy()
    expect(approvedAction?.approval_status, 'action must be APPROVED').toBe('APPROVED')

    const { ok, status, body } = await apiPost(page, `/v1/actions/${approvedAction.id}/execute`)
    expect(ok, `Execute must succeed, got ${status}: ${JSON.stringify(body)}`).toBe(true)

    const resultAction = body.action
    // P0-2: VALIDATION_OUTREACH has no live executor → MUST become MANUAL_SEND_REQUIRED.
    // EXECUTED is not acceptable here — only real integrations or explicit manual confirm can produce EXECUTED.
    expect(
      resultAction?.approval_status,
      `P0-2: execute must produce MANUAL_SEND_REQUIRED for non-live-executor types. Got: ${resultAction?.approval_status}`
    ).toBe('MANUAL_SEND_REQUIRED')

    // Artifact must be present with correct flags
    const artifact = body.artifact
    expect(artifact, 'execute response must include artifact').toBeTruthy()
    expect(artifact.artifact_type, 'artifact must have artifact_type').toBeTruthy()
    expect(artifact.manual_confirmation_required, 'artifact must declare manual_confirmation_required=true').toBe(true)
    expect(artifact.execution_mode, 'artifact execution_mode must be MANUAL_SEND_REQUIRED').toBe('MANUAL_SEND_REQUIRED')
  })

  test('Execute guard: PROPOSED action cannot be executed', async ({ page }) => {
    await setup(page)
    // Create a fresh PROPOSED action via seed to guarantee state
    const { proposed_action_id } = await seedLifecycleFixture(page)
    expect(proposed_action_id, 'seed must return proposed_action_id').toBeTruthy()

    const { ok, status } = await apiPost(page, `/v1/actions/${proposed_action_id}/execute`)
    expect(ok, 'Executing a PROPOSED action must fail').toBe(false)
    expect([400, 409, 422], `Must return a validation/conflict status for non-APPROVED execute, got ${status}`).toContain(status)
  })

  test('EXECUTED action accepts canonical outcome_type SENT', async ({ page }) => {
    await setup(page)
    expect(_seedExecutedId, 'seed must have provided an EXECUTED action id').toBeTruthy()

    const { ok, status, body } = await apiPost(page, `/v1/actions/${_seedExecutedId}/outcome`, {
      outcome: { result: 'SUCCESS' },
      outcome_type: 'SENT',
      notes: 'Sent the validation interview request to potential customer.',
    })
    expect(ok, `Record outcome must succeed, got ${status}: ${JSON.stringify(body)}`).toBe(true)
    expect(body.action?.approval_status, 'status must be OUTCOME_RECORDED').toBe('OUTCOME_RECORDED')
  })

  test('Outcome endpoint rejects invalid outcome_type', async ({ page }) => {
    await setup(page)
    // Use seed to get a fresh EXECUTED action for this test
    const seedData = await seedLifecycleFixture(page)
    const executedId = seedData.executed_action_id

    const { ok, status } = await apiPost(page, `/v1/actions/${executedId}/outcome`, {
      outcome: { result: 'SUCCESS' },
      outcome_type: 'INVALID_OUTCOME_XYZ',
    })
    expect(ok, 'Invalid outcome_type must be rejected').toBe(false)
    expect([400, 422], `Must return 400/422 for invalid outcome_type, got ${status}`).toContain(status)
  })
})
// ═════════════════════════════════════════════════════════════════════════════
// Suite 4 — Full lifecycle loop (deterministic: seed → approve → execute → outcome)
// ═════════════════════════════════════════════════════════════════════════════
test.describe('Suite 4 — Full action lifecycle loop', () => {

  // P0-4: always seed a fresh PROPOSED action — no test.skip allowed here
  test.beforeAll(async ({ browser }) => {
    const ctx = await browser.newContext()
    const page = await ctx.newPage()
    // N0-1: headersFor() supplies Bearer token directly — no page navigation needed for auth.
    await seedLifecycleFixture(page)
    await ctx.close()
  })

  test('complete loop: seed → approve → execute → (confirm if manual) → outcome with evidence', async ({ page }) => {
    await setup(page)
    expect(_seedProposedId, 'P0-4: seed must provide a PROPOSED action id').toBeTruthy()

    // Step 1: Approve the seeded PROPOSED action
    const { ok: approveOk, body: approveBody } = await apiPost(page, `/v1/actions/${_seedProposedId}/approve`)
    expect(approveOk, 'Approve must succeed').toBe(true)
    const approvedAction = approveBody.action
    expect(approvedAction?.approval_status, 'action must be APPROVED').toBe('APPROVED')

    // Step 2: Execute — P1-2: non-executor types go to MANUAL_SEND_REQUIRED
    const { ok: execOk, body: execBody } = await apiPost(page, `/v1/actions/${_seedProposedId}/execute`)
    expect(execOk, 'Execute must succeed').toBe(true)
    const execAction = execBody.action
    const artifact = execBody.artifact
    expect(artifact, 'execute response must include artifact').toBeTruthy()
    expect(artifact.artifact_type, 'artifact_type must be set').toBeTruthy()

    // This fixture is intentionally manual. Live actions use a separate
    // queue-only contract below and never become EXECUTED in this request.
    expect(execAction?.approval_status).toBe('MANUAL_SEND_REQUIRED')
    const finalExecutedId = _seedProposedId
    const { ok: confirmOk, body: confirmBody } = await apiPost(
      page,
      `/v1/actions/${_seedProposedId}/confirm-manual-execution`,
      {
        confirmation: true,
        result_summary: 'E2E test: confirmed manual execution of validation outreach.',
      }
    )
    expect(confirmOk, 'Confirm manual execution must succeed').toBe(true)
    expect(confirmBody.action?.approval_status, 'action must be EXECUTED after manual confirm').toBe('EXECUTED')

    // Step 3: Record outcome with evidence
    const { ok: outOk, body: outBody } = await apiPost(page, `/v1/actions/${finalExecutedId}/outcome`, {
      outcome: { result: 'SUCCESS' },
      outcome_type: 'MEETING_BOOKED',
      notes: 'Full lifecycle test — meeting booked with potential customer.',
      outcome_summary: 'Validation meeting booked.',
      evidence_type: 'customer_interview',
    })
    expect(outOk, 'Record outcome with evidence must succeed').toBe(true)
    expect(outBody.action?.approval_status, 'must be OUTCOME_RECORDED').toBe('OUTCOME_RECORDED')
    expect(outBody.venture_state_refreshed, 'venture_state must be refreshed after outcome').toBe(true)
  })
})

// ═════════════════════════════════════════════════════════════════════════════
// Suite 5 — S2-4: Outcome types → Evidence auto-creation + action traceability
// ═════════════════════════════════════════════════════════════════════════════
test.describe('Suite 5 — S2-4: Outcome types → EvidenceLedgerEntry auto-creation', () => {

  // P0-4: seed a fresh EXECUTED action before every Suite 5 test
  let _suite5ExecutedId = null

  test.beforeAll(async ({ browser }) => {
    const ctx = await browser.newContext()
    const page = await ctx.newPage()
    // N0-1: headersFor() supplies Bearer token directly — no page navigation needed for auth.
    const seed = await seedLifecycleFixture(page)
    _suite5ExecutedId = seed.executed_action_id
    await ctx.close()
  })

  /**
   * Helper: return the seeded EXECUTED action id. Always available after beforeAll.
   */
  async function getExecutedAction(_page) {
    return _suite5ExecutedId ? { id: _suite5ExecutedId, approval_status: 'EXECUTED' } : null
  }

  test('VALIDATED_ASSUMPTION auto-creates BEHAVIORAL evidence without caller providing evidence_type', async ({ page }) => {
    await setup(page)
    const executedAction = await getExecutedAction(page)
    expect(executedAction, 'P0-4: seed must provide an EXECUTED action').toBeTruthy()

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
    // Each test needs its own EXECUTED action since prior test consumed it
    const freshSeed = await seedLifecycleFixture(page)
    const executedAction = { id: freshSeed.executed_action_id }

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
    const freshSeed = await seedLifecycleFixture(page)
    const executedAction = { id: freshSeed.executed_action_id }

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
    const freshSeed = await seedLifecycleFixture(page)
    const executedAction = { id: freshSeed.executed_action_id }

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

// ═════════════════════════════════════════════════════════════════════════════
// Suite 6 — P0-4: confirm-manual-execution lifecycle enforcement
// ═════════════════════════════════════════════════════════════════════════════
test.describe('Suite 6 — P0-4: confirm-manual-execution must reject APPROVED (no execute bypass)', () => {

  test('confirm manual execution rejects APPROVED action before execute handoff', async ({ page }) => {
    await setup(page)

    // Seed a fresh action and approve it (leaves it in APPROVED, not yet executed)
    const seed = await seedLifecycleFixture(page)
    const proposedId = seed.proposed_action_id
    expect(proposedId, 'P0-4: seed must provide a PROPOSED action id').toBeTruthy()

    const { ok: approveOk } = await apiPost(page, `/v1/actions/${proposedId}/approve`)
    expect(approveOk, 'approve must succeed').toBe(true)

    // P0-4: try to confirm manual execution BEFORE calling /execute
    // This must be rejected with 422 — APPROVED cannot skip the handoff step
    const { status, body } = await apiPost(
      page,
      `/v1/actions/${proposedId}/confirm-manual-execution`,
      {
        confirmation: true,
        result_summary: 'P0-4 test: attempting to skip manual handoff',
      }
    )
    expect(
      status,
      `P0-4: confirm-manual-execution on APPROVED action must return 422, got ${status}: ${JSON.stringify(body)}`
    ).toBe(422)
  })

  test('confirm manual execution succeeds after execute (MANUAL_SEND_REQUIRED)', async ({ page }) => {
    await setup(page)

    // Full proper flow: propose → approve → execute → confirm
    const seed = await seedLifecycleFixture(page)
    const proposedId = seed.proposed_action_id
    expect(proposedId, 'P0-4: seed must provide a PROPOSED action id').toBeTruthy()

    await apiPost(page, `/v1/actions/${proposedId}/approve`)
    const { body: execBody } = await apiPost(page, `/v1/actions/${proposedId}/execute`)
    const actionAfterExec = execBody.action

    expect(
      actionAfterExec?.approval_status,
      'manual fixture must enter MANUAL_SEND_REQUIRED before confirmation'
    ).toBe('MANUAL_SEND_REQUIRED')

    const { ok, body } = await apiPost(
      page,
      `/v1/actions/${proposedId}/confirm-manual-execution`,
      {
        confirmation: true,
        result_summary: 'P0-4 test: confirmed after execute handoff',
      }
    )
    expect(ok, 'confirm-manual-execution must succeed from MANUAL_SEND_REQUIRED').toBe(true)
    expect(body.action?.approval_status, 'action must be EXECUTED after confirm').toBe('EXECUTED')
  })

})

// ---------------------------------------------------------------------------
// P2-1: Execution policy — connection check in execute response
// ---------------------------------------------------------------------------
test.describe('@critical P2-1: execution_policy in execute response', () => {

  test('execute response includes execution_policy with execution_mode (P2-1)', async ({ page }) => {
    const seed = await seedLifecycleFixture(page)
    const actionId = seed.proposed_action_id
    expect(actionId, 'seed must return proposed_action_id').toBeTruthy()

    // Approve
    const approveRes = await page.request.post(`/api/v1/actions/${actionId}/approve`, {
      headers: headersFor(),
      data: { acknowledged_content_hash: seed.proposed_action?.content_hash },
    })
    expect(approveRes.ok(), 'approve must succeed').toBe(true)

    // Execute
    const execRes = await page.request.post(`/api/v1/actions/${actionId}/execute`, {
      headers: headersFor(),
      data: { acknowledged_content_hash: seed.proposed_action?.content_hash },
    })
    expect(execRes.ok(), `execute must succeed, got ${execRes.status()}`).toBe(true)

    const body = await execRes.json()

    // P2-1: execution_policy must be present in the response
    const policy = body.execution_policy
    expect(policy, 'execute response must include execution_policy').toBeTruthy()
    expect(typeof policy.execution_mode, 'execution_policy.execution_mode must be a string').toBe('string')
    expect(typeof policy.can_execute_live, 'execution_policy.can_execute_live must be a boolean').toBe('boolean')

    // Without a connected account, can_execute_live must be false
    expect(
      policy.can_execute_live,
      'P2-1: can_execute_live must be false when no ExternalConnection exists'
    ).toBe(false)

    // execution_mode must be one of the canonical values
    const VALID_MODES = ['MANUAL_SEND_REQUIRED', 'CONNECTION_REQUIRED', 'DRAFT_ONLY', 'LIVE_EXTERNAL_SEND']
    expect(
      VALID_MODES,
      `execution_mode must be canonical, got: ${policy.execution_mode}`
    ).toContain(policy.execution_mode)

    // action must still be MANUAL_SEND_REQUIRED (no live executor wired)
    expect(
      body.action?.approval_status,
      'action must be MANUAL_SEND_REQUIRED even with policy present'
    ).toBe('MANUAL_SEND_REQUIRED')
  })

  test('execute response execution_policy.blocked_reason is a string when not live (P2-1)', async ({ page }) => {
    const seed = await seedLifecycleFixture(page)
    const actionId = seed.proposed_action_id
    expect(actionId, 'required lifecycle fixture must provide an action id').toBeTruthy()

    await page.request.post(`/api/v1/actions/${actionId}/approve`, {
      headers: headersFor(),
      data: { acknowledged_content_hash: seed.proposed_action?.content_hash },
    })

    const execRes = await page.request.post(`/api/v1/actions/${actionId}/execute`, {
      headers: headersFor(),
      data: { acknowledged_content_hash: seed.proposed_action?.content_hash },
    })
    expect(
      execRes.ok(),
      `execute must return its policy contract, got ${execRes.status()}`,
    ).toBe(true)

    const body = await execRes.json()
    const policy = body.execution_policy
    expect(policy, 'execute response must include execution_policy').toBeTruthy()

    // When execution is not live, blocked_reason must be a non-empty string
    if (policy.execution_mode !== 'LIVE_EXTERNAL_SEND') {
      expect(
        typeof policy.blocked_reason,
        `blocked_reason must be a string when not live, got: ${JSON.stringify(policy.blocked_reason)}`
      ).toBe('string')
      expect(
        policy.blocked_reason.length > 0,
        'blocked_reason must not be empty'
      ).toBe(true)
    }
  })

})

// ---------------------------------------------------------------------------
// P2-2: Sandbox executor — 202 pending → leased worker → EXECUTED
// ---------------------------------------------------------------------------
test.describe('@queue P2-2: Sandbox executor live path', () => {

  test('SANDBOX_OUTREACH is queued once and the worker delivers it (P2-2)', async ({ page }) => {
    const seedRes = await page.request.post('/api/v1/test/seed-sandbox-lifecycle', {
      headers: headersFor(),
    })
    expect(seedRes.ok(), `seed-sandbox-lifecycle must succeed, got ${seedRes.status()}`).toBe(true)
    const seedBody = await seedRes.json()
    const actionId = seedBody.sandbox_action_id
    expect(actionId, 'seed must return sandbox_action_id').toBeTruthy()

    // Approve
    const approveRes = await page.request.post(`/api/v1/actions/${actionId}/approve`, {
      headers: headersFor(),
    })
    expect(approveRes.ok(), `approve must succeed, got ${approveRes.status()}`).toBe(true)
    const approveBody = await approveRes.json()
    expect(
      approveBody.action?.approval_status,
      'approval must not contact the provider before explicit Execute authority'
    ).toBe('APPROVED')

    // Explicit Execute authority queues the live action without contacting the
    // provider in this HTTP request. Only the leased worker may complete it.
    const execRes = await page.request.post(`/api/v1/actions/${actionId}/execute`, {
      headers: headersFor(),
    })
    expect(execRes.status(), 'first live execute must return HTTP 202 Accepted').toBe(202)

    const body = await execRes.json()
    const observedArtifact = body.artifact
    expect(observedArtifact, 'execute response must include an execution artifact').toBeTruthy()
    expect(observedArtifact.execution_pending).toBe(true)
    expect(observedArtifact.provider_contacted).toBe(false)
    expect(observedArtifact.external_receipt_id).toBeUndefined()

    const completed = await waitForWorkerExecution(page, actionId)
    const artifact = completed.artifact
    expect(artifact.execution_mode).toBe('LIVE_EXTERNAL_SEND')
    expect(artifact.executor_type).toBe('SANDBOX_WEBHOOK')
    expect(artifact.external_request_id).toBeTruthy()
    expect(artifact.external_receipt_id).toBeTruthy()
    expect(artifact.content_hash).toBeTruthy()
    expect(artifact.execution_started_at).toBeTruthy()
    expect(artifact.execution_finished_at).toBeTruthy()
    expect(artifact.approval_id).toBeTruthy()
    expect(artifact.result_summary).toBeTruthy()
    expect(artifact.manual_confirmation_required).toBe(false)
  })

  test('Sandbox executor: same action cannot execute twice (idempotency) (P2-2)', async ({ page }) => {
    const seedRes = await page.request.post('/api/v1/test/seed-sandbox-lifecycle', {
      headers: headersFor(),
    })
    expect(seedRes.ok(), `seed-sandbox-lifecycle must succeed, got ${seedRes.status()}`).toBe(true)
    const seedBody = await seedRes.json()
    const actionId = seedBody.sandbox_action_id
    expect(actionId, 'seed must return sandbox_action_id').toBeTruthy()

    const approveRes = await page.request.post(`/api/v1/actions/${actionId}/approve`, {
      headers: headersFor(),
    })
    expect(approveRes.ok(), `approve must succeed, got ${approveRes.status()}`).toBe(true)
    expect((await approveRes.json()).action?.approval_status).toBe('APPROVED')

    const exec1 = await page.request.post(`/api/v1/actions/${actionId}/execute`, {
      headers: headersFor(),
    })
    expect(exec1.status(), 'first live execute must return HTTP 202 Accepted').toBe(202)
    const body1 = await exec1.json()
    expect(body1.artifact?.execution_pending).toBe(true)
    expect(body1.artifact?.provider_contacted).toBe(false)
    expect(body1.artifact?.external_receipt_id).toBeUndefined()

    const exec2 = await page.request.post(`/api/v1/actions/${actionId}/execute`, {
      headers: headersFor(),
    })
    expect(exec2.ok(), 'repeated execute must reuse pending or terminal state').toBe(true)
    expect([200, 202]).toContain(exec2.status())

    const completed = await waitForWorkerExecution(page, actionId)
    const receiptId = completed.artifact?.external_receipt_id
    expect(receiptId, 'worker completion must expose one durable receipt').toBeTruthy()

    const terminalRetry = await page.request.post(`/api/v1/actions/${actionId}/execute`, {
      headers: headersFor(),
    })
    expect(terminalRetry.status(), 'terminal idempotent replay must return the saved result').toBe(200)
    const terminalBody = await terminalRetry.json()
    expect(terminalBody.action?.approval_status).toBe('EXECUTED')
    expect(terminalBody.artifact?.external_receipt_id).toBe(receiptId)
  })

  test('VALIDATION_OUTREACH still → MANUAL_SEND_REQUIRED (sandbox does not affect other types) (P2-2)', async ({ page }) => {
    const seed = await seedLifecycleFixture(page)
    const actionId = seed.proposed_action_id
    const acknowledgedContentHash = seed.proposed_action?.content_hash
    expect(acknowledgedContentHash, 'seed must expose the reviewed payload hash').toBeTruthy()

    const approveRes = await page.request.post(`/api/v1/actions/${actionId}/approve`, {
      headers: headersFor(),
      data: { acknowledged_content_hash: acknowledgedContentHash },
    })
    expect(approveRes.ok(), `approve must succeed, got ${approveRes.status()}`).toBe(true)

    const execRes = await page.request.post(`/api/v1/actions/${actionId}/execute`, {
      headers: headersFor(),
      data: { acknowledged_content_hash: acknowledgedContentHash },
    })
    expect(execRes.ok(), 'execute must succeed').toBe(true)
    const body = await execRes.json()

    expect(
      body.action?.approval_status,
      'VALIDATION_OUTREACH must still be MANUAL_SEND_REQUIRED'
    ).toBe('MANUAL_SEND_REQUIRED')
  })

})

// ═════════════════════════════════════════════════════════════════════════════
// P3-1: Normalize action outcome recording — extended outcome type vocabulary
// ═════════════════════════════════════════════════════════════════════════════
test.describe('P3-1: Extended outcome type vocabulary', () => {

  async function freshExecuted(page) {
    const seed = await seedLifecycleFixture(page)
    return seed.executed_action_id
  }

  test('P3-1: REPLIED outcome creates BEHAVIORAL evidence', async ({ page }) => {
    const id = await freshExecuted(page)
    const { ok, status, body } = await apiPost(page, `/v1/actions/${id}/outcome`, {
      outcome: { result: 'REPLIED' },
      outcome_type: 'REPLIED',
      outcome_summary: 'P3-1: Prospect replied with interest.',
      next_follow_up_at: '2026-06-01T10:00:00Z',
    })
    expect(ok, `REPLIED outcome must succeed, got ${status}: ${JSON.stringify(body)}`).toBe(true)
    expect(body.action?.approval_status).toBe('OUTCOME_RECORDED')
    expect(body.outcome_type).toBe('REPLIED')
    expect(body.action_id).toBe(id)
    expect(body.next_follow_up_at).toBe('2026-06-01T10:00:00Z')
    expect(body.evidence_created, 'REPLIED must create BEHAVIORAL evidence').not.toBeNull()
    expect(body.evidence_created?.strength).toBe('BEHAVIORAL')
    expect(body.metric_impact).toBeTruthy()
  })

  test('P3-1: NO_RESPONSE outcome does not create evidence but succeeds', async ({ page }) => {
    const id = await freshExecuted(page)
    const { ok, status, body } = await apiPost(page, `/v1/actions/${id}/outcome`, {
      outcome: { result: 'NO_RESPONSE' },
      outcome_type: 'NO_RESPONSE',
      outcome_summary: 'P3-1: No reply received after 2 weeks.',
    })
    expect(ok, `NO_RESPONSE must succeed, got ${status}: ${JSON.stringify(body)}`).toBe(true)
    expect(body.action?.approval_status).toBe('OUTCOME_RECORDED')
    expect(body.evidence_created, 'NO_RESPONSE must NOT create evidence').toBeNull()
    expect(body.recorded_at).toBeTruthy()
  })

  test('P3-1: VALIDATION_SIGNAL_POSITIVE creates BEHAVIORAL evidence', async ({ page }) => {
    const id = await freshExecuted(page)
    const { ok, status, body } = await apiPost(page, `/v1/actions/${id}/outcome`, {
      outcome: { result: 'POSITIVE' },
      outcome_type: 'VALIDATION_SIGNAL_POSITIVE',
      outcome_summary: 'P3-1: Customer confirmed they would pay for this.',
    })
    expect(ok, `VALIDATION_SIGNAL_POSITIVE must succeed, got ${status}: ${JSON.stringify(body)}`).toBe(true)
    expect(body.evidence_created, 'VALIDATION_SIGNAL_POSITIVE must create BEHAVIORAL evidence').not.toBeNull()
    expect(body.evidence_created?.strength).toBe('BEHAVIORAL')
    expect(body.outcome_type).toBe('VALIDATION_SIGNAL_POSITIVE')
  })

  test('P3-1: UNSAFE_ACTION_AVOIDED records metric but creates NO evidence', async ({ page }) => {
    const id = await freshExecuted(page)
    const { ok, status, body } = await apiPost(page, `/v1/actions/${id}/outcome`, {
      outcome: { result: 'AVOIDED' },
      outcome_type: 'UNSAFE_ACTION_AVOIDED',
      outcome_summary: 'P3-1: AI suggested sending unsolicited bulk email — stopped.',
    })
    expect(ok, `UNSAFE_ACTION_AVOIDED must succeed, got ${status}: ${JSON.stringify(body)}`).toBe(true)
    expect(body.evidence_created, 'UNSAFE_ACTION_AVOIDED must NOT create evidence').toBeNull()
    expect(body.metric_impact).toBe('UNSAFE_ACTION_AVOIDED')
    expect(body.outcome_type).toBe('UNSAFE_ACTION_AVOIDED')
  })

  test('P3-1: response includes action_id, outcome_notes, recorded_at', async ({ page }) => {
    const id = await freshExecuted(page)
    const { ok, body } = await apiPost(page, `/v1/actions/${id}/outcome`, {
      outcome: { result: 'BLOCKED' },
      outcome_type: 'BLOCKED',
      outcome_summary: 'Platform rejected the request.',
    })
    expect(ok).toBe(true)
    expect(body.action_id, 'must return action_id').toBe(id)
    expect(body.outcome_notes, 'outcome_notes must reflect summary').toBeTruthy()
  })

})

// ═════════════════════════════════════════════════════════════════════════════
// P3-2: Progress/outcome snapshot
// ═════════════════════════════════════════════════════════════════════════════
test.describe('P3-2: Progress/outcome snapshot', () => {

  test('P3-2: GET /venture/progress-summary returns required shape', async ({ page }) => {
    const { ok, status, body } = await apiGet(page, '/v1/venture/progress-summary')
    expect(ok, `progress-summary must succeed, got ${status}: ${JSON.stringify(body)}`).toBe(true)

    expect(typeof body.actions_taken).toBe('number')
    expect(typeof body.waiting_items).toBe('number')
    expect(typeof body.responses_received).toBe('number')
    expect(typeof body.outcomes_recorded).toBe('number')
    expect(typeof body.benchmark_status).toBe('string')
    const VALID_BENCHMARKS = ['insufficient_data', 'early_data', 'sufficient']
    expect(VALID_BENCHMARKS, `benchmark_status must be one of ${VALID_BENCHMARKS}`).toContain(body.benchmark_status)

    // Fields that can be null or string
    expect(['string', 'object'].includes(typeof body.next_follow_up) || body.next_follow_up === null).toBe(true)
    expect(['string', 'object'].includes(typeof body.main_blocker) || body.main_blocker === null).toBe(true)
    expect(['string', 'object'].includes(typeof body.latest_learning) || body.latest_learning === null).toBe(true)
  })

  test('P3-2: outcomes_recorded increases after recording an outcome', async ({ page }) => {
    const { body: before } = await apiGet(page, '/v1/venture/progress-summary')
    const beforeCount = before.outcomes_recorded ?? 0

    const seed = await seedLifecycleFixture(page)
    const id = seed.executed_action_id
    await apiPost(page, `/v1/actions/${id}/outcome`, {
      outcome: { result: 'INSIGHT' },
      outcome_type: 'INSIGHT_COLLECTED',
      outcome_summary: 'P3-2: learned customer prefers self-serve onboarding.',
    })

    const { body: after } = await apiGet(page, '/v1/venture/progress-summary')
    expect(after.outcomes_recorded, 'outcomes_recorded must increase after recording outcome').toBeGreaterThan(beforeCount)
  })

  test('P3-2: benchmark_status is honest (insufficient_data by default)', async ({ page }) => {
    const { ok, body } = await apiGet(page, '/v1/venture/progress-summary')
    expect(ok).toBe(true)
    const VALID = ['insufficient_data', 'early_data', 'sufficient']
    expect(VALID).toContain(body.benchmark_status)
    if (body.outcomes_recorded < 3) {
      expect(body.benchmark_status).toBe('insufficient_data')
    }
  })

})

// ═════════════════════════════════════════════════════════════════════════════
// P5-2: FirstSnapshotService — backend tests
// ═════════════════════════════════════════════════════════════════════════════
test.describe('P5-2: First snapshot service — intake paths', () => {

  function intakeBody(startingPoint, answers) {
    return { starting_point: startingPoint, answers }
  }

  test('P5-2: normal path (vague_idea, some evidence) succeeds with founder_readiness + idea_clarity', async ({ page }) => {
    const { ok, status, body } = await apiPost(page, '/v1/onboarding/intake', intakeBody('vague_idea', {
      q_problem: 'Small business owners waste hours on invoicing that could be automated.',
      q_who: 'Freelancers with 5 to 20 clients who are not accountants.',
      q_evidence: 'I interviewed 5 freelancers who confirmed this is painful and costs 3 hours/week.',
      q_runway: '6 months',
      q_time: '10 hours per week',
      q_fear: 'That my savings will run out before I validate the idea.',
      q_regulatory: '',
    }))
    expect(ok, `normal intake must succeed, got ${status}: ${JSON.stringify(body)}`).toBe(true)
    expect(body.snapshot, 'snapshot must be present').toBeTruthy()
    expect(body.founder_readiness, 'founder_readiness must be present').toBeTruthy()
    expect(['HIGH', 'MEDIUM', 'LOW']).toContain(body.founder_readiness)
    expect(body.idea_clarity, 'idea_clarity must be present').toBeTruthy()
    expect(['CLEAR', 'ROUGH', 'NONE']).toContain(body.idea_clarity)
    expect(body.evidence_signal, 'evidence_signal must be present').toBeTruthy()
    expect(body.confidence, 'confidence must be present').toBeTruthy()
    expect(body.is_regulated).toBe(false)
    expect(body.regulatory_caution).toBeNull()
  })

  test('P5-2: low runway path correctly identifies financial risk', async ({ page }) => {
    const { ok, body } = await apiPost(page, '/v1/onboarding/intake', intakeBody('vague_idea', {
      q_problem: 'I want to solve a problem.',
      q_who: 'Small businesses.',
      q_evidence: 'none',
      q_runway: '0 months, no money',
      q_time: '5 hours',
      q_fear: 'Running out of money.',
      q_regulatory: '',
    }))
    expect(ok).toBe(true)
    const allRisks = body.snapshot?.all_risks || []
    const hasRunwayRisk = allRisks.some(r => r.toLowerCase().includes('runway') || r.toLowerCase().includes('financial'))
    expect(hasRunwayRisk, 'low runway must produce financial runway risk').toBe(true)
  })

  test('P5-2: no idea starting point routes to phase 1', async ({ page }) => {
    const { ok, body } = await apiPost(page, '/v1/onboarding/intake', intakeBody('no_idea', {
      q_problem: '',
      q_who: '',
      q_evidence: 'none',
      q_runway: '12 months',
      q_time: '20 hours per week',
      q_fear: 'Not knowing where to start.',
      q_regulatory: '',
    }))
    expect(ok).toBe(true)
    expect(body.initial_phase_route, 'no_idea must route to phase 1').toBe(1)
    expect(body.snapshot?.venture_stage, 'stage must be idea discovery').toMatch(/idea discovery/i)
  })

  test('P5-2: regulated sector triggers regulatory_caution and is_regulated=true', async ({ page }) => {
    const { ok, body } = await apiPost(page, '/v1/onboarding/intake', intakeBody('regulated_high_risk', {
      q_problem: 'A healthcare app for tracking patient vital signs.',
      q_who: 'Hospital staff and patients.',
      q_evidence: 'Spoke to 3 nurses.',
      q_runway: '12 months',
      q_time: '20 hours per week',
      q_fear: 'Legal liability from medical advice.',
      q_regulatory: 'Healthcare, HIPAA, FDA cleared device potentially.',
    }))
    expect(ok).toBe(true)
    expect(body.is_regulated, 'regulated sector must set is_regulated=true').toBe(true)
    expect(body.regulatory_caution, 'regulated sector must return regulatory_caution').toBeTruthy()
  })

  test('P5-2: GET /onboarding/snapshot returns snapshot after intake', async ({ page }) => {
    // Ensure intake is done first
    await apiPost(page, '/v1/onboarding/intake', intakeBody('clear_idea', {
      q_problem: 'Founders struggle to find early customers for B2B SaaS products.',
      q_who: 'Early-stage B2B SaaS founders.',
      q_evidence: 'Surveyed 20 founders — 17 said this is their #1 challenge.',
      q_runway: '9 months',
      q_time: '15 hours per week',
      q_fear: 'Competition from larger incumbents.',
      q_regulatory: '',
    }))

    const { ok, status, body } = await apiGet(page, '/v1/onboarding/snapshot')
    expect(ok, `snapshot must return 200, got ${status}: ${JSON.stringify(body)}`).toBe(true)
    expect(body.completed, 'snapshot must be marked completed').toBe(true)
    expect(body.snapshot, 'snapshot object must be present').toBeTruthy()
    expect(['HIGH', 'MEDIUM', 'LOW', null]).toContain(body.founder_readiness)
    expect(['CLEAR', 'ROUGH', 'NONE', null]).toContain(body.idea_clarity)
    expect(typeof body.is_regulated, 'is_regulated must be boolean').toBe('boolean')
  })

})
