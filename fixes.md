# FIXES v2 - POST-CLAUDE REPAIR SPEC

Date: 2026-05-12
Branch: `eco-system-wiring`

This file replaces the previous `fixes.md` after Codex review of Claude's latest implementation.

## Current Verdict

Claude made real progress, but the repair batch is **not done**.

Done or mostly done:

- Docker/Alembic backend startup is fixed.
- Guard suite exists and passes.
- Action lifecycle E2E exists and passes.
- VOS is honestly exposed as `v0_partial`.
- AI context field bug is mostly fixed.

Still broken:

- Action lifecycle still has legacy drift.
- Routes still mutate action state directly.
- Manual/placeholder execution can still become `EXECUTED`.
- Onboarding can still be skipped from localStorage fallback.
- Gate evaluator errors may still become `DRAFT_COMPLETE` instead of hard blocked.
- Deliverable approval backend and frontend contracts do not match.
- Guard tests pass while these bugs still exist, so guards are too shallow.

Do not continue to S8/S9 until all P0 items below are complete.

---

# Operating Rules

1. Work only on branch `eco-system-wiring`.
2. Do not introduce another source of truth.
3. Venture State + Evidence Ledger + deterministic gates remain product truth.
4. AI may explain, draft, summarize, and recommend. AI must not validate, unlock, bypass blockers, or create truth.
5. The app must never say an external/manual action was executed unless it really happened through an integration or the user explicitly confirmed manual completion.
6. All status transitions must go through one service layer.
7. Every fix must include tests.
8. Docker verification is mandatory.

Required verification before claiming done:

```powershell
docker compose up -d --build backend frontend
docker compose ps
docker compose logs --tail=100 backend
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/guard.spec.js --config=landing.config.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/action-lifecycle.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/platform-source-of-truth.spec.js --project=chromium
```

If backend is unhealthy, stop. Do not report product work as done.

---

# P0-1 - Finish Action Lifecycle Cleanup

## Problem

The code still contains old lifecycle vocabulary and competing paths:

- `REVIEWED`
- `QUEUED`
- `EXPIRED`

Known live files still referencing old flow:

- `changepreneurship-backend/src/models/user_action.py`
- `changepreneurship-backend/src/services/user_action_service.py`
- `changepreneurship-backend/src/routes/actions.py`
- `changepreneurship-backend/src/utils/action_loop.py`
- `changepreneurship-backend/src/services/action_queue_worker.py`
- `changepreneurship-backend/src/routes/phase1.py`
- `changepreneurship-backend/src/services/mind_map_service.py`

`routes/actions.py` also still calls direct transitions.

## Why This Matters

This product is becoming an operating system, not a static form app.

That means action state must be deterministic. If one path says `QUEUED`, another says `EXECUTING`, and frontend treats both as done, the user cannot trust the system.

## Required Canonical MVP Lifecycle

Use this as the only active lifecycle:

```text
PROPOSED
APPROVED
EXECUTING
EXECUTED
OUTCOME_RECORDED
FAILED
CANCELLED
STALE
CONNECTION_REQUIRED
MANUAL_SEND_REQUIRED
DRAFT_ONLY
```

Recommended transition table:

```python
VALID_TRANSITIONS = {
    "PROPOSED": {"APPROVED", "CANCELLED", "STALE"},
    "APPROVED": {
        "EXECUTING",
        "MANUAL_SEND_REQUIRED",
        "CONNECTION_REQUIRED",
        "DRAFT_ONLY",
        "CANCELLED",
        "STALE",
    },
    "EXECUTING": {"EXECUTED", "FAILED"},
    "MANUAL_SEND_REQUIRED": {"EXECUTED", "CANCELLED", "STALE"},
    "CONNECTION_REQUIRED": {"CANCELLED", "STALE"},
    "DRAFT_ONLY": {"CANCELLED", "STALE"},
    "EXECUTED": {"OUTCOME_RECORDED", "FAILED"},
    "OUTCOME_RECORDED": set(),
    "FAILED": set(),
    "CANCELLED": set(),
    "STALE": {"CANCELLED"},
}
```

## How To Fix

1. Remove `REVIEWED`, `QUEUED`, and `EXPIRED` from active product paths.
2. If queue support is intentionally kept, make `QUEUED` real:
   - expose it in UI
   - worker must consume it
   - tests must prove `QUEUED -> EXECUTING -> EXECUTED`
3. Recommended MVP: remove queue from active lifecycle for now.
4. Update `UserActionService` so all lifecycle changes happen there.
5. Update frontend status handling so `QUEUED` is not treated as executed.
6. Update any source-of-truth/mind-map/dashboard logic that still reads old statuses.

## Forbidden Outside `UserActionService`

Except inside the model's own `transition()` method and test fixtures, the following must not appear in live route/service code:

```python
action.transition(...)
action.approval_status = ...
action.executed_at = ...
action.result_data = ...
```

Routes may:

- parse request
- authenticate
- call service
- return JSON

Routes must not mutate lifecycle state directly.

## Acceptance Criteria

- `rg -n "REVIEWED|QUEUED|EXPIRED" changepreneurship-backend/src changepreneurship-enhanced/src` returns only documented legacy migration/test references, or nothing.
- `routes/actions.py` does not call `action.transition(...)`.
- `routes/actions.py` does not set `action.approval_status`.
- `phase1.py` does not directly approve actions.
- Same action cannot execute twice.
- Stale action cannot be approved/executed.
- Invalid transitions return `409` or `422`.

## Tests

Add backend/API tests:

1. `PROPOSED -> APPROVED` works.
2. `PROPOSED -> EXECUTED` fails.
3. `APPROVED -> EXECUTING -> EXECUTED` works for real executable actions.
4. `APPROVED -> MANUAL_SEND_REQUIRED -> EXECUTED` works only after manual confirmation.
5. `EXECUTED -> OUTCOME_RECORDED` works.
6. `OUTCOME_RECORDED -> anything` fails.
7. `STALE -> APPROVED` fails.
8. Duplicate execution fails.

Add guard test:

- scan backend routes and fail on direct lifecycle mutation outside approved files.

## Definition Of Done

- One lifecycle vocabulary across backend, frontend, tests, and docs.
- No hidden old statuses in live product behavior.
- Routes no longer own lifecycle mutation.

---

# P0-2 - Stop Manual/Placeholder Execution From Becoming Real Execution

## Problem

Current behavior still allows this dangerous flow:

```text
APPROVED -> EXECUTING -> EXECUTED
```

even when there is no real executor/integration. The backend creates a `MANUAL_EXECUTION_REQUIRED` style artifact, but still marks the action `EXECUTED`.

That is false execution.

## Correct Rule

If the system did not send/do the action, it must not mark it as executed.

Allowed execution modes:

```text
LIVE_EXTERNAL_SEND
MANUAL_SEND_REQUIRED
CONNECTION_REQUIRED
DRAFT_ONLY
MOCK_EXECUTION
```

## How To Fix Backend

### Case A - Real integration exists

Only this flow may mark automatic execution:

```text
APPROVED -> EXECUTING -> EXECUTED
```

Requirements:

- real executor exists
- external API call succeeds
- external receipt/result id is stored

Response must include:

```json
{
  "execution_mode": "LIVE_EXTERNAL_SEND",
  "external_result_id": "...",
  "execution_is_mock": false
}
```

### Case B - No connection but user can manually send

Flow:

```text
APPROVED -> MANUAL_SEND_REQUIRED
```

Return draft/instructions, not executed status.

Response:

```json
{
  "execution_mode": "MANUAL_SEND_REQUIRED",
  "manual_confirmation_required": true,
  "status": "MANUAL_SEND_REQUIRED"
}
```

Manual confirmation endpoint:

```text
POST /api/v1/actions/<id>/confirm-manual-execution
```

Body:

```json
{
  "confirmation": true,
  "sent_at": "optional timestamp",
  "notes": "I sent it manually"
}
```

Only after this:

```text
MANUAL_SEND_REQUIRED -> EXECUTED
```

### Case C - Draft-only action

Flow:

```text
APPROVED -> DRAFT_ONLY
```

This is for actions where the product can prepare material but cannot claim completion.

### Case D - Connection required

Flow:

```text
APPROVED -> CONNECTION_REQUIRED
```

Use this when the next step requires Gmail/LinkedIn/Calendar/etc.

### Case E - Mock execution

Mock execution is allowed only in test/dev and must be visibly labeled:

```text
MOCK_EXECUTION
```

In production-like env, mock execution should fail.

## How To Fix Frontend

Update `changepreneurship-enhanced/src/pages/ActionCenterPage.jsx`.

Button rules:

- `APPROVED` with real executor: show `Execute`
- `APPROVED` without connection: show `Prepare Manual Send`
- `MANUAL_SEND_REQUIRED`: show `Confirm Sent`
- `CONNECTION_REQUIRED`: show `Connect`
- `DRAFT_ONLY`: show `Prepare Draft`
- `EXECUTED`: show `Record Outcome`
- `OUTCOME_RECORDED`: readonly/complete

Remove any fallback equivalent to:

```text
Executed successfully
```

Use:

```text
No execution result recorded yet
```

only where appropriate.

Do not treat `QUEUED` as executed.

## Acceptance Criteria

- Manual-required action does not become `EXECUTED` after prepare/execute call.
- Only explicit manual confirmation can mark manual action `EXECUTED`.
- No generic placeholder action becomes executed.
- UI shows execution mode badge.
- UI never says execution succeeded unless status is actually `EXECUTED`.

## Tests

Add Playwright/API tests:

1. Execute action without integration -> `MANUAL_SEND_REQUIRED`, not `EXECUTED`.
2. Confirm manual execution -> `EXECUTED`.
3. Execute draft-only action -> `DRAFT_ONLY`, not `EXECUTED`.
4. Mock execution rejected in production-like env.
5. Action Center shows `Confirm Sent` for `MANUAL_SEND_REQUIRED`.
6. Action Center does not show `Executed successfully` fallback.

## Definition Of Done

- The app no longer lies about execution.
- Manual work requires manual confirmation.
- Live execution requires real integration receipt.

---

# P0-3 - Fix Canonical Onboarding Truth

## Problem

Backend onboarding state exists, but frontend can still use localStorage as fallback truth.

Known issue:

- `LoginPage.jsx` checks backend state, but if backend check fails, it falls back to `isOnboardingDone()`.

This means stale localStorage can skip onboarding even if backend has no canonical onboarding snapshot.

## Correct Rule

Backend onboarding state is truth.

localStorage is cache only.

If backend check fails, safe default is:

```text
go to onboarding
```

not:

```text
trust localStorage and skip onboarding
```

## How To Fix

### Login flow

Required logic:

```js
try {
  const onboardingState = await apiService.request('/v1/onboarding/state')

  if (onboardingState?.data?.completed) {
    markOnboardingDone() // cache only after backend confirms
    navigate('/dashboard')
    return
  }

  navigate('/onboarding')
} catch (error) {
  clearOnboardingDoneOrIgnoreCache()
  navigate('/onboarding')
}
```

Forbidden:

```js
onboardingDone = isOnboardingDone()
```

inside backend failure/catch path.

### Onboarding completion

`OnboardingPage.jsx` should only call `markOnboardingDone()` after successful backend save.

If `/api/v1/onboarding/intake` fails:

- show error
- keep user on onboarding
- do not mark done
- do not route as completed

## Acceptance Criteria

- localStorage alone cannot skip onboarding.
- Backend failure sends user to onboarding or keeps them there.
- Completed backend state may refresh localStorage cache.
- Onboarding completion requires successful backend save.

## Tests

Add Playwright tests:

1. localStorage says done, backend says incomplete -> user lands on onboarding.
2. localStorage says done, backend state request fails -> user lands on onboarding.
3. backend says complete -> user lands on dashboard.
4. intake save fails -> onboarding does not mark complete.
5. intake save succeeds -> onboarding marks cache and continues.

## Definition Of Done

- Backend is canonical.
- localStorage cannot create fake completion.

---

# P0-4 - Fix Deliverable Approval Contract

## Problem

Backend now requires explicit approval confirmation, but frontend still calls approval without the required body.

Backend expected:

```json
{
  "approval_confirmed": true
}
```

Frontend currently sends:

```js
apiService.request(`/v1/deliverables/${backendKey}/approve`, {
  method: 'POST'
})
```

That means UI approval is broken or untested.

## Correct Rule

Approval is an explicit user act.

It must be auditable and must not imply external readiness.

## How To Fix Backend

Keep backend strict:

- missing `approval_confirmed` -> `400`
- `approval_confirmed !== true` -> `400`
- successful approval records audit data

If full VOS `ApprovalRecord` exists, write one.

If VOS remains `v0_partial`, store audit fallback in deliverable result/data and keep `ApprovalRecord` in TODO.

## How To Fix Frontend

Update deliverable approval UI in:

- `changepreneurship-enhanced/src/pages/VentureProfilePage.jsx`
- any other page calling deliverable approval

Send:

```js
await apiService.request(`/v1/deliverables/${backendKey}/approve`, {
  method: 'POST',
  body: JSON.stringify({
    approval_confirmed: true,
    approval_note: userNote || 'User approved this deliverable as current internal truth'
  })
})
```

If `apiService` expects object body, use the local convention. Do not double-stringify if the wrapper already serializes.

UI copy must distinguish:

```text
Approved internally
```

from:

```text
External ready
```

## External Readiness Rule

`external_ready` may be true only if:

- deliverable is approved
- linked phase gate is `VALIDATED_COMPLETE`
- deliverable is not stale
- no relevant hard blocker exists
- required evidence exists

`DRAFT_COMPLETE` must never produce `external_ready = true`.

## Acceptance Criteria

- Approve without confirmation fails with `400`.
- FE approve sends confirmation body.
- Approved deliverable is not automatically external-ready.
- UI displays internal approval separately from external readiness.
- Tests match new backend contract.

## Tests

Update/add:

1. API: approve without body -> `400`.
2. API: approve with `approval_confirmed: true` -> approved.
3. FE: clicking approve sends confirmation body.
4. FE: approved but blocked/draft phase shows not external-ready.
5. Smoke tests no longer post empty approval body.

## Definition Of Done

- Backend and frontend approval contracts match.
- Approval is explicit and auditable.
- External readiness remains evidence/gate driven.

---

# P0-5 - Make Gate Evaluator Truly Fail-Safe

## Problem

`PhaseGateEvaluator` now has an error verdict, but `VentureStateService` can still turn a gate error into `DRAFT_COMPLETE` when form completion is 100%.

That is still too soft for system errors.

## Correct Rule

If a gate cannot be evaluated safely:

```text
BLOCKED
```

The product must not validate or draft-complete through a system error.

## How To Fix

In `VentureStateService`, before normal form/evidence status resolution:

```python
if verdict.get("evaluation_error"):
    status = "BLOCKED"
    locked = True
    lock_reason = verdict.get("reason") or "Gate could not be evaluated safely"
```

This must override:

- `form_complete`
- old completion percentages
- fallback logic

Expose this clearly in response:

```json
{
  "status": "BLOCKED",
  "evaluation_error": true,
  "lock_reason": "Gate could not be evaluated safely",
  "unlock_conditions": [...]
}
```

## Acceptance Criteria

- Gate exception cannot result in `VALIDATED_COMPLETE`.
- Gate exception cannot result in `DRAFT_COMPLETE`.
- UI sees blocked/error reason.
- Normal successful gate evaluation still works.

## Tests

Add backend tests:

1. Monkeypatch phase gate dependency to raise exception.
2. Evaluate VentureState.
3. Assert phase status is `BLOCKED`.
4. Assert `evaluation_error === true`.
5. Assert `unlock_conditions` contains support/retry message.

Add guard:

- fail if `evaluation_error` is not handled before `form_complete` logic.

## Definition Of Done

- Gate evaluation is fail-safe, not fail-open and not fail-soft.

---

# P1-1 - Strengthen Guard Tests So They Catch These Bugs

## Problem

Current guard tests pass while major product bugs remain.

That means guards mostly check keyword presence, not risk patterns.

## Required Guard Additions

### Guard A - No legacy lifecycle statuses in live source

Fail if live app code contains:

```text
REVIEWED
QUEUED
EXPIRED
```

Allowed only in:

- migrations
- explicit legacy compatibility tests
- docs that mark them deprecated

### Guard B - No direct route lifecycle mutation

Scan backend route files.

Fail on:

```python
action.transition(
action.approval_status =
action.executed_at =
action.result_data =
```

Allowed only in:

- `src/models/user_action.py`
- `src/services/user_action_service.py`
- test fixtures

### Guard C - Manual required cannot auto-execute

Fail if code path contains both:

```text
MANUAL_EXECUTION_REQUIRED
```

and direct transition to:

```text
EXECUTED
```

in the same execute route/service branch.

### Guard D - Login cannot fallback to localStorage in backend failure

Fail if `LoginPage.jsx` catch block uses:

```js
isOnboardingDone()
```

or routes user based on localStorage after backend error.

### Guard E - Deliverable approval body required in FE tests

Fail if Playwright/smoke tests post:

```js
/deliverables/.../approve
```

without:

```js
approval_confirmed: true
```

### Guard F - Gate evaluation error handled before form completion

Fail if `evaluation_error` handling appears after form-complete status assignment.

## Acceptance Criteria

- Guards fail on the current bad patterns.
- Guards pass only after real product fixes.
- Guard messages explain the actual risk.

## Tests

Run:

```powershell
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/guard.spec.js --config=landing.config.js --project=chromium
```

## Definition Of Done

- Guard suite becomes a safety net, not decoration.

---

# P1-2 - Make Action Lifecycle E2E Less Forgiving

## Problem

`action-lifecycle.spec.js` passes, but review found signs of leniency:

- optional `404/422` handling in sync tests
- old compatibility logic
- some tests prove current behavior, not desired behavior

## How To Fix

Keep optional tests optional, but core lifecycle must be strict.

Core test must prove:

```text
seed deterministic state
sync/propose action
approve action
prepare/execute according to mode
manual confirm if required
record outcome
evidence ledger changes
venture state changes
```

Forbidden in core flow:

```js
test.skip(...)
return // no action
expect([200, 201, 404, 422])
```

If no action is created, fail.

If sync returns `404` or `422`, fail.

## Acceptance Criteria

- Core lifecycle test has no skip.
- Core lifecycle test has no success path for `404/422`.
- Core lifecycle test handles manual mode honestly.
- Evidence count or source version changes after outcome.

## Tests

Run:

```powershell
docker compose --profile e2e run --rm playwright npx playwright test tests/action-lifecycle.spec.js --project=chromium
```

## Definition Of Done

- Lifecycle E2E catches real broken wiring.

---

# P1-3 - Keep VOS Partial Label Honest

## Problem

VOS is acceptable as `v0_partial`, but only if the product never claims full VOS completion.

Current partial records:

- Assumption
- Contact
- Outreach
- Risk
- Decision

Missing full CEO-doc style records include:

- Relationship
- Task
- Document
- Metric
- Integration
- Approval
- Version

## How To Fix

Do not mark S4/VOS as fully done unless missing records are implemented.

Keep `/vos/summary` style response:

```json
{
  "version": "v0_partial",
  "missing_record_types": [...]
}
```

Make UI/docs say:

```text
Operating graph v0
```

not:

```text
Full venture operating system
```

## Acceptance Criteria

- VOS routes expose `version: "v0_partial"`.
- Missing record types are listed.
- `next_to_do.md` keeps missing VOS records as TODO.
- No UI copy claims full VOS if partial.

## Tests

- API test asserts partial version.
- Guard test fails if VOS summary removes missing list while records are absent.

## Definition Of Done

- No overclaiming.
- Partial foundation is honest.

---

# Final Repair Order

Do in this order:

1. P0-2 manual/placeholder execution truth.
2. P0-1 action lifecycle cleanup.
3. P0-3 canonical onboarding truth.
4. P0-4 deliverable approval contract.
5. P0-5 gate fail-safe.
6. P1-1 stronger guards.
7. P1-2 stricter lifecycle E2E.
8. P1-3 VOS partial honesty.

Reason:

The biggest product lie right now is execution. Fix that first. Then clean lifecycle vocabulary, then sources of truth.

---

# Final Definition Of Done

This batch is complete only when all are true:

1. Backend starts healthy in Docker.
2. No live code uses deprecated lifecycle statuses unless explicitly documented/tested.
3. Routes do not mutate action lifecycle directly.
4. Manual/placeholder execution cannot become `EXECUTED`.
5. Action Center shows honest execution modes.
6. localStorage cannot skip onboarding without backend confirmation.
7. Deliverable approval FE and BE contracts match.
8. Gate evaluator errors produce `BLOCKED`.
9. Guards fail on the review bugs and pass after fixes.
10. Action lifecycle E2E proves a real deterministic loop.
11. VOS remains honestly labeled partial until full record graph exists.

If any of these is false, do not claim S0-S7 are complete.
