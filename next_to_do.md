# NEXT_TO_DO - CLAUDE HANDOFF

Date: 2026-05-13
Branch: `eco-system-wiring`
Reviewer: Codex
Executor: Claude Code

## 0. Current Truth

The product is no longer a simple input-output questionnaire. It is now a canonical venture-state ecosystem skeleton:

- `VentureStateService` is the main source-of-truth spine.
- Phase status is canonical and evidence-aware: `VALIDATED_COMPLETE` is not the same as `DRAFT_COMPLETE`.
- Assessment forms are inputs only; they do not decide product truth by themselves.
- Evidence Ledger, canonical artifacts, deliverables, VOS records, Mind Map, Value Zone, Action Center, AI context, and safety guidance are increasingly connected to Venture State.
- AI can explain, summarize, draft, and recommend, but cannot validate phases, remove blockers, or invent evidence.
- Frontend state is UX cache only; product truth must come from backend canonical APIs.

Current maturity:

> Canonical venture-state ecosystem skeleton with evidence gates, action lifecycle, VOS structural layer, canonical Mind Map / Value Zone, deliverable registry, and AI governance.

Important correction:

> Do not claim "full VOS" yet. The VOS is `v1_structural`, not `v1_full`. Several record types have models and read endpoints, but not all have real product-event write paths.

Target maturity:

> Venture operating ecosystem that diagnoses, blocks premature movement, proposes the next responsible action, asks approval, executes or guides honestly, records outcomes, updates evidence/state, explains consequences, and keeps every output traceable to proof.

---

## 1. Review Snapshot

Codex review after Claude's last pass:

Passing:

- `docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/guard.spec.js --config=landing.config.js --project=chromium`
  - `172 passed`
- `docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/action-lifecycle.spec.js --project=chromium`
  - `23 passed`
- `docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/platform-source-of-truth.spec.js --project=chromium`
  - `17 passed`
- `docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium`
  - `85 passed, 2 skipped`

Failing:

- `docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/smoke.spec.js --project=chromium`
  - `4 failed, 35 passed`
- `docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/mindmap-valuezone.spec.js --project=chromium`
  - `19 failed, 6 passed`

Do not continue feature work before this file's P0 tasks are green.

---

## 2. Non-Negotiable Rules

1. Everything runs through Docker. Do not rely on local non-Docker test results.
2. Do not delete or weaken tests just to get green.
3. If a test is obsolete, update it to the current canonical contract and add a short comment explaining the new contract.
4. If a fixture says "zero evidence", it must actually have zero evidence.
5. If a test says `market_research`, the seed must use canonical `phase_id='market_research'`, not legacy or invented phase IDs.
6. Do not claim VOS is full until every listed record type has at least one real write path or a deliberate manual create path.
7. `DRAFT_COMPLETE` must never unlock the next phase. Only `VALIDATED_COMPLETE` satisfies sequential prerequisites.
8. `BLOCKED` is valid only when the phase is actually locked by prerequisite or gate error/hard block. A form-complete current phase with missing evidence should normally be `DRAFT_COMPLETE`, not `BLOCKED`, if all previous phases are validated.

---

# P0 - Restore Green Baseline

## Task P0-1 - Fix `draft_phase3` Fixture So It Matches Its Contract

### Problem

`draft_phase3` is supposed to represent:

- Phase 1 validated/complete enough to unlock Phase 2.
- Phase 2 validated/complete enough to unlock Phase 3.
- Phase 3 form is 100% complete.
- Phase 3 has no validation evidence.
- Therefore Phase 3 gate must be `DRAFT_COMPLETE`.
- Phase 4 must be `BLOCKED`/locked because Phase 3 is not `VALIDATED_COMPLETE`.

Current problem:

- `changepreneurship-backend/seed_draft_phase3.py` uses `phase_id='market_validation'` for the phase 3 assessment. That is not canonical. The canonical phase ID is `market_research`.
- `seed_draft_phase3.py` also creates `MarketContext`, `CompetitorEntry`, and `EvidenceLedgerEntry`, even though comments/tests say the fixture has zero evidence.
- `changepreneurship-backend/seed_demo_full.py` has another `_seed_draft_phase3_user()` implementation. It must stay consistent with the standalone `seed_draft_phase3.py`.
- Smoke tests currently receive `BLOCKED` instead of `DRAFT_COMPLETE` for `draft_phase3`.

### Required Solution

Update both fixture paths:

- `changepreneurship-backend/seed_draft_phase3.py`
- `changepreneurship-backend/seed_demo_full.py` inside `_seed_draft_phase3_user()`

The fixture must create a deterministic `draft_phase3` user with this state:

1. User:
   - username: `draft_phase3`
   - email: `draft_phase3@changepreneurship.test`
   - password: `DraftPhase32024!`

2. Phase 1:
   - `Assessment.phase_id = 'self_discovery'`
   - `progress_percentage = 100.0`
   - `is_completed = True`
   - Create enough canonical backing artifact data for Phase 1 gate to evaluate as `VALIDATED_COMPLETE`.
   - At minimum, keep/create latest `FounderReadinessProfile` if that is what `PhaseGateEvaluator` requires.

3. Phase 2:
   - `Assessment.phase_id = 'idea_discovery'`
   - `progress_percentage = 100.0`
   - `is_completed = True`
   - Create an active `VentureRecord` with required canonical fields:
     - `problem_statement`
     - `target_user_hypothesis`
     - `value_proposition`
   - These fields must be non-empty because `PhaseGateEvaluator._gate_phase2()` requires them.

4. Phase 3:
   - `Assessment.phase_id = 'market_research'`
   - `progress_percentage = 100.0`
   - `is_completed = True`
   - Do not create `EvidenceLedgerEntry` for this user.
   - Do not create enough `MarketContext` / `CompetitorEntry` data to accidentally validate Phase 3.
   - It is acceptable to omit both, or create only incomplete context if the expected result remains `DRAFT_COMPLETE`.

5. Phase 4:
   - Do not create a Phase 4 completed assessment.
   - Phase 4 should be locked/blocked by Venture State because Phase 3 is only `DRAFT_COMPLETE`.

6. Token:
   - Continue writing `/tmp/playwright-draft-token.txt` for Playwright.
   - Login via API in `global-setup.js` must still work.

### Logic Guidance

The expected Venture State after seeding and refresh:

```text
self_discovery.status      = VALIDATED_COMPLETE
idea_discovery.status      = VALIDATED_COMPLETE
market_research.status     = DRAFT_COMPLETE
business_pillars.status    = BLOCKED or NOT_STARTED with locked=true
draft_complete_phases      includes 3
completed_phases           does not include 3
validated_complete_phases  does not include 3
```

If Phase 3 becomes `BLOCKED`, one of the previous phases is not actually validated. Fix Phase 1/2 backing artifacts rather than forcing the status.

If Phase 3 becomes `VALIDATED_COMPLETE`, the fixture still has evidence/context/competitor data that satisfies the gate. Remove or weaken that data.

### Acceptance Criteria

- `docker exec changepreneurship-backend python /app/seed_draft_phase3.py` succeeds.
- `draft_phase3` can log in through `/api/auth/login`.
- `POST /api/v1/venture/state/refresh` for `draft_phase3` returns:
  - `phase_gates.market_research.status === 'DRAFT_COMPLETE'`
  - `phase_gates.market_research.locked === false`
  - `phase_gates.market_research.validation_missing.length > 0`
  - `phase_gates.business_pillars.locked === true`
  - `draft_complete_phases` includes `3`
  - `completed_phases` does not include `3`
  - `validated_complete_phases` does not include `3`

### Definition of Done

- Both seed implementations produce the same logical fixture.
- No `market_validation` phase ID remains in `seed_draft_phase3.py`.
- Smoke tests at lines around `@s1-gates` pass.
- No production gate logic is weakened to make the fixture pass.

---

## Task P0-2 - Fix Smoke Suite Contract Drift

### Problem

`playwright/tests/smoke.spec.js` still contains stale expectations:

- It expects `/api/v1/vos/summary` to return `v0_partial`.
- Backend now returns `v1_structural`.
- Guard tests already assert `v1_structural`.
- Smoke still describes old "only 5 of 12 record types" VOS state.
- Smoke expects `deliverables.phase_4.exists === true` for `demo_full`, but current runtime returned `false`.

### Required Solution

Update smoke tests to current canonical truth.

1. VOS smoke:
   - Rename the test from old `v0_partial` wording to `v1_structural`.
   - Expected:
     - `vos.version === 'v1_structural'`
     - `Array.isArray(vos.missing_record_types) === true`
     - `vos.missing_record_types` may be empty for structural coverage.
     - `vos.version !== 'v1_full'`
     - `implemented_record_types` includes all 12:
       - assumptions
       - contacts
       - outreach
       - risks
       - decisions
       - relationships
       - tasks
       - documents
       - metrics
       - integrations
       - approvals
       - versions

2. Deliverable smoke:
   - Decide which contract is correct:
     - Option A: `demo_full` really should always have a Phase 4 blueprint. Then fix seed data so `BusinessPillarsBlueprint` exists and is discoverable by `VentureStateService._get_deliverable_statuses()`.
     - Option B: Phase 4 deliverable may be absent even when the phase gate is open/validated. Then update smoke to assert shape only, not `exists === true`.
   - Prefer Option A only if CEO demo user is supposed to be a fully populated "all deliverables exist" demo account.
   - If Option B, test must still assert:
     - `deliverables.phase_4` exists as a key.
     - `typeof deliverables.phase_4.exists === 'boolean'`.
     - Phase unlock/completion comes from `phase_gates`, not deliverable existence.

3. Remove obsolete comments saying `DRAFT_COMPLETE` counts as done/completed.
   - `DRAFT_COMPLETE` is accessible for the current phase, but not completed and not a sequential unlock.

### Acceptance Criteria

- `tests/smoke.spec.js` no longer expects `v0_partial`.
- `tests/smoke.spec.js` never treats `DRAFT_COMPLETE` as `VALIDATED_COMPLETE`.
- `tests/smoke.spec.js` does not hardcode stale deliverable existence unless seed data guarantees it.
- `docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/smoke.spec.js --project=chromium` passes.

### Definition of Done

- Smoke suite passes through Docker.
- Test comments match actual product doctrine.
- No backend code was weakened just to satisfy stale smoke assumptions.

---

## Task P0-3 - Fix Mind Map / Value Zone Test Authentication

### Problem

`playwright/tests/mindmap-valuezone.spec.js` fails 19 tests with:

```text
must be authenticated
Received: null
```

The file uses `authHeaders(page)` that reads:

```js
sessionStorage.getItem('changepreneurship_session_token')
```

But several tests call API helpers after navigation/state changes where sessionStorage is not reliably populated for that page context. Newer specs already solved this by reading the token from `/tmp/playwright-token.txt` and passing headers directly.

### Required Solution

Refactor `playwright/tests/mindmap-valuezone.spec.js` auth helpers to match the reliable pattern used in:

- `playwright/tests/ecosystem-source-of-truth.spec.js`
- `playwright/tests/action-lifecycle.spec.js`
- `playwright/tests/platform-source-of-truth.spec.js`

Implementation guidance:

1. Keep reading `_authToken` from `/tmp/playwright-token.txt`.
2. Add a helper:

```js
async function headersFor(page) {
  if (_authToken) {
    return { Authorization: `Bearer ${_authToken}` }
  }

  const token = await page.evaluate(() =>
    sessionStorage.getItem('changepreneurship_session_token')
  )
  expect(token, 'must be authenticated').toBeTruthy()
  return { Authorization: `Bearer ${token}` }
}
```

3. Make `apiGet()` and `apiPost()` use `headersFor(page)`, not raw `sessionStorage` only.
4. Keep `login(page)` for UI page tests.
5. For pure API tests, still call `await login(page)` if the test needs page context, but headers must not depend exclusively on sessionStorage.
6. Do not skip the failing tests.

### Acceptance Criteria

- The 19 auth failures disappear.
- Tests still hit real `/api/v1/mind-map` and `/api/v1/value-zone` endpoints.
- No test uses fake hardcoded API response.
- `docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/mindmap-valuezone.spec.js --project=chromium` passes or reveals real product failures unrelated to auth.

### Definition of Done

- `mindmap-valuezone.spec.js` uses the same token discipline as source-of-truth suites.
- If any non-auth failure remains, document it and fix product/test contract honestly.

---

## Task P0-4 - Correct VOS Honesty: Structural vs Full

### Problem

The code and `next_to_do.md` overstate VOS maturity in places.

Current reality:

- `v1_structural` is valid for "models + migrations + read endpoints exist".
- It is not valid to call this "full VOS" while some record types have no write paths.
- `RelationshipRecord`, `IntegrationRecord`, and `VersionRecord` appear to have read/list support but no real product-event write path.
- `deliverables.py` fetches `VersionRecord`, but approval/export flows do not appear to create one.
- `routes/vos.py` docstring still says old `v0_partial` / 5 of 12 record types.

### Required Solution

Make VOS maturity explicit and truthful.

1. Update `changepreneurship-backend/src/routes/vos.py` docstring:
   - Replace old `v0_partial` text.
   - State:
     - `v1_structural` means all 12 record types have structural support.
     - `v1_full` is reserved for all record types having real write paths and lifecycle semantics.

2. Update `/api/v1/vos/summary` response if needed to clarify maturity:
   - Keep `version: 'v1_structural'`.
   - Keep `missing_record_types` if existing tests require it.
   - Add optional but recommended fields:

```python
summary['maturity'] = 'structural'
summary['missing_write_paths'] = ['relationships', 'integrations', 'versions']
summary['not_full_reason'] = 'Some VOS record types have structural support but no product-event write path yet.'
```

If adding these fields would require many test updates, at minimum fix comments/docstring and `next_to_do.md`.

3. Decide whether to implement `VersionRecord` write path now or leave it explicit as a future task:
   - If implementing now:
     - Create `VersionRecord` whenever a source-versioned deliverable is approved/exported or Venture State source version changes in a way that matters to a deliverable.
     - Ensure `/api/v1/deliverables` `version_id` becomes non-null after relevant action.
   - If not implementing now:
     - Do not mark `VersionRecord write path` as done.
     - Tests must not require non-null `version_id`.

### Acceptance Criteria

- `/api/v1/vos/summary` never claims `v1_full`.
- Code comments and docs no longer say `v0_partial` where runtime returns `v1_structural`.
- `next_to_do.md` does not say "full VOS" unless full write paths exist.
- If `missing_write_paths` is added, it accurately lists record types without write paths.

### Definition of Done

- VOS contract is honest to future agents.
- No stale VOS comments remain in `routes/vos.py`.
- Smoke and guard agree on VOS version.

---

## Task P0-5 - Re-run Full Docker Baseline and Record Real Results

### Problem

The current file previously claimed a green baseline that was no longer true after smoke and Mind Map / Value Zone review.

### Required Solution

After P0-1 through P0-4, run the complete Docker baseline:

```powershell
docker compose up -d --build backend frontend
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/guard.spec.js --config=landing.config.js --project=chromium
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/action-lifecycle.spec.js --project=chromium
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/platform-source-of-truth.spec.js --project=chromium
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/smoke.spec.js --project=chromium
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/mindmap-valuezone.spec.js --project=chromium
```

If a suite fails because of rate limiting, use the existing project pattern for disabling rate limit in Docker test context. Do not change production rate limits casually.

### Acceptance Criteria

- All six suites are run through Docker.
- Results are written into this file under "Verified Test Snapshot".
- If anything fails, add a new P0 task with exact failure, file, line, expected, actual, and intended fix.

### Definition of Done

- This file reflects actual test reality.
- No stale "green" claim remains.

---

# P1 - VOS Write Path Completion

Do this only after P0 is green.

## Task P1-1 - Implement `VersionRecord` Write Path or Explicitly Defer It

### Problem

`VersionRecord` exists structurally and `deliverables.py` exposes `version_id`, but there is no confirmed product-event write path creating versions.

This creates an ecosystem gap:

- Deliverables can show `version_id: null`.
- VOS summary can list `versions`, but actual version history may remain empty.
- Future agents may falsely assume source-version traceability exists.

### Required Solution

Preferred implementation:

1. Add a method to `VOSRecordService`, for example:

```python
record_version_event(
    user_id,
    venture_id,
    target_type,
    target_id,
    phase,
    source_version,
    change_type,
    reason,
)
```

2. Create `VersionRecord` when:
   - A deliverable is approved.
   - A deliverable is exported.
   - A venture snapshot export is generated.
   - Optional: Venture State source version changes after evidence/action outcome and affects an approved deliverable.

3. Link `VersionRecord` to deliverables:
   - `target_type='deliverable'`
   - `target_id=<deliverable id when known>`
   - `phase=<phase number>`
   - `source_version=<current source version/hash>`
   - `status='RECORDED'`

4. Ensure `_get_vos_links()` in `deliverables.py` can find latest version by `user_id`, `phase`, and `target_type='deliverable'`.

Alternative if not implementing now:

- Leave `version_id` nullable.
- Add explicit `missing_write_paths` to VOS summary.
- Keep a future P1 task for versions.

### Acceptance Criteria

If implemented:

- Approving a deliverable creates or updates:
  - `ApprovalRecord`
  - `DocumentRecord`
  - `VersionRecord`
- Exporting a deliverable creates or updates:
  - `DocumentRecord`
  - `VersionRecord`
- `/api/v1/deliverables` returns non-null `version_id` after approval/export.
- `/api/v1/vos/versions` returns at least one item after approval/export.

If deferred:

- `next_to_do.md` clearly states `VersionRecord` is structural only.
- No test expects non-null `version_id`.

### Definition of Done

- Either real version write path exists and is tested, or the gap is explicitly tracked without overclaiming.

---

## Task P1-2 - Decide Write Paths for Relationship and Integration Records

### Problem

`RelationshipRecord` and `IntegrationRecord` exist structurally, but their lifecycle is not wired to product events.

### Required Solution

Choose one clear path for each record type.

Relationship options:

- Create `RelationshipRecord` from outreach/contact events.
- Link to `ContactRecord` or `OutreachRecord` when a contact becomes meaningful.
- Update status based on outreach outcomes:
  - `ACTIVE`
  - `COLD`
  - `DORMANT`

Integration options:

- Create `IntegrationRecord` when an `ExternalConnection` is created/activated.
- Update it when connection is revoked, expired, or fails execution policy.
- Link action execution attempts to integration records.

### Acceptance Criteria

- Either each record type has a write path and tests, or it remains listed in `missing_write_paths`.
- VOS summary tells the truth.

### Definition of Done

- No structural-only record type is accidentally presented as fully operational.

---

# P2 - Continue Ecosystem Product Work After Baseline Is Green

Do not start these until P0 is green and P1 honesty is resolved.

## Task P2-1 - User Guidance Layer: "What Changed, What Next, Why"

### Problem

The user still needs a more intuitive explanation of:

- What should I do next?
- Why this action?
- What does it unlock?
- What does it block?
- What changed because of my last action/evidence?

This should not be a chatbot or avatar. It should be a deterministic guidance layer derived from Venture State.

### Required Solution

Create a backend endpoint, for example:

```text
GET /api/v1/venture/guidance
```

It should return:

- `current_position`
- `next_responsible_action`
- `why_this_matters`
- `what_it_unlocks`
- `what_is_blocked_until_done`
- `latest_change_summary`
- `evidence_needed`
- `do_not_do_yet`
- `source_version`
- `traceability`

Frontend can later render this as a compact guidance panel in Dashboard, Mind Map, and Action Center.

### Acceptance Criteria

- Guidance is deterministic backend output.
- It uses Venture State, Evidence Ledger, Safety Guidance, and Action Center.
- It does not ask AI to decide readiness.
- It does not duplicate chatbot behavior.

### Definition of Done

- Endpoint exists and has tests.
- No UI work is required in this task unless explicitly requested.

---

## 3. Required Final Response From Claude

When done, Claude must report:

1. Files changed.
2. Exact Docker commands run.
3. Exact pass/fail counts.
4. Any remaining failures with file/line and expected vs actual.
5. Whether VOS is:
   - `v1_structural`
   - `v1_structural_with_partial_write_paths`
   - or `v1_full`

Do not say "all done" unless every P0 suite is green.
