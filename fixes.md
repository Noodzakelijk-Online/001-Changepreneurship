# FIXES - CLAUDE REPAIR SPEC

Date: 2026-05-12
Branch: `eco-system-wiring`

This file contains the required fixes after Codex review of Claude's claim that S0-S7 were complete.

Verdict:

> S0-S7 are not complete. There is good progress, but several P0/P1 issues remain.

Do not continue to S8/S9 until the P0 fixes below are complete and verified.

## Operating Rules

1. Work on branch `eco-system-wiring`.
2. Do not introduce another source of truth.
3. Venture State + Evidence Ledger + deterministic gates remain product truth.
4. AI may explain/draft/recommend. AI must not validate, unlock, bypass blockers, or create truth.
5. Do not claim an external action happened unless it actually happened through a real integration or the user explicitly confirmed manual completion.
6. Every fix must include tests.
7. Docker verification is mandatory.

Minimum verification after P0 fixes:

```powershell
docker compose up -d --build backend frontend
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/guard.spec.js --config=landing.config.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/action-lifecycle.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/platform-source-of-truth.spec.js --project=chromium
```

If Docker backend does not become healthy, stop. Do not report product work as done.

---

# P0-1 - Fix Docker Backend Startup / Alembic Revision Chain

## Problem

Action lifecycle E2E cannot run because backend becomes unhealthy.

Observed error:

```text
Can't locate revision identified by 's31_s41_onboarding_vos'
```

Relevant files:

- `changepreneurship-backend/migrate_upgrade.py`
- `changepreneurship-backend/migrations/versions/20260512_02_onboarding_vos_records.py`
- `changepreneurship-backend/migrations/versions/20260512_01_evidence_action_link.py`
- `changepreneurship-backend/migrations/versions/20260510_01_sprint1_execution_spine.py`
- `changepreneurship-backend/migrations/versions/20260514_01_sprint_e1_ecosystem_schema.py`

## Why This Is Dangerous

If backend cannot start in Docker, no E2E result is trustworthy.

Guard tests can still pass because they read source files without needing backend health. That creates false confidence.

## Likely Cause

`migrate_upgrade.py` still stamps fresh/legacy DBs to:

```python
HEAD_REVISION = "sprint_e1_ecosystem_schema"
```

But newer migrations exist after that revision:

```text
s24_evidence_action_link
s31_s41_onboarding_vos
```

Also inspect the migration chain carefully. Current suspicious chain shape:

```text
... -> sprint_e1_ecosystem_schema -> sprint1_execution_spine -> s24_evidence_action_link -> s31_s41_onboarding_vos
```

But if a running DB has `alembic_version = s31_s41_onboarding_vos` and the container image/source cannot locate that revision during startup, it means either:

- migration file is not copied into image
- Alembic path is wrong
- revision chain/head is inconsistent
- `migrate_upgrade.py` stamps/updates version incorrectly
- Docker image was not rebuilt from current source
- multiple branches have left DB at a revision that current code does not know

## How To Fix

### Step 1 - Inspect Alembic heads locally inside backend container context

Run:

```powershell
docker compose build backend
docker compose run --rm backend flask db heads
docker compose run --rm backend flask db current
docker compose run --rm backend flask db history
```

If backend cannot run because startup command executes migrations first, use an override command:

```powershell
docker compose run --rm backend sh
```

Then inside container:

```sh
flask db heads
flask db history
```

### Step 2 - Make migration chain single and valid

There must be one clear head.

If `s31_s41_onboarding_vos` is intended current head, update:

```python
HEAD_REVISION = "s31_s41_onboarding_vos"
```

in `migrate_upgrade.py`.

Also ensure every migration `down_revision` points to an existing revision.

Expected:

```python
# 20260512_02_onboarding_vos_records.py
revision = "s31_s41_onboarding_vos"
down_revision = "s24_evidence_action_link"
```

```python
# 20260512_01_evidence_action_link.py
revision = "s24_evidence_action_link"
down_revision = "sprint1_execution_spine"
```

```python
# 20260510_01_sprint1_execution_spine.py
revision = "sprint1_execution_spine"
down_revision = "sprint_e1_ecosystem_schema"
```

If Alembic shows multiple heads, merge them properly with a merge migration. Do not fake it by deleting files.

### Step 3 - Fresh DB bootstrap must import all new models

In `migrate_upgrade.py`, fresh DB path uses `db.create_all()`. It must import all new model modules before `create_all()`:

Required imports:

```python
import src.models.onboarding
import src.models.vos_records
```

Also keep existing imports:

```python
import src.models.ecosystem
import src.models.user_action
```

### Step 4 - Make startup failure fatal

Currently `migrate_upgrade.py` catches upgrade exceptions and prints them:

```python
except Exception as e:
    print(f"[migrate_upgrade] Upgrade failed: {e}")
```

For Docker/E2E this should fail hard. Otherwise backend may continue with a broken schema.

Change to:

```python
except Exception as e:
    print(f"[migrate_upgrade] Upgrade failed: {e}")
    raise
```

This is correct because failed migrations mean product state is unsafe.

## Acceptance Criteria

- `docker compose up -d --build backend frontend` results in backend healthy.
- `docker compose logs backend` does not show Alembic revision errors.
- `flask db current` reports the intended current head.
- `flask db heads` shows one head unless a deliberate merge is documented.
- Fresh DB bootstrap creates onboarding and VOS tables.

## Tests

Required:

```powershell
docker compose up -d --build backend frontend
docker compose ps
docker compose logs --tail=100 backend
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/guard.spec.js --config=landing.config.js --project=chromium
```

## Definition Of Done

- Backend healthy in Docker.
- Migration chain is valid.
- `HEAD_REVISION` points to actual current head.
- Startup fails loudly if migration fails.
- No product tests are run against unhealthy backend.

---

# P0-2 - Fix Action Lifecycle State Machine Drift

## Problem

The spec asked for one MVP lifecycle:

```text
PROPOSED -> APPROVED -> EXECUTING -> EXECUTED -> OUTCOME_RECORDED
FAILED / CANCELLED / STALE / CONNECTION_REQUIRED / MANUAL_SEND_REQUIRED / DRAFT_ONLY
```

But current code still contains legacy statuses:

```text
REVIEWED
QUEUED
EXPIRED
```

and multiple places mutate or transition actions outside one clear service.

Known files:

- `changepreneurship-backend/src/models/user_action.py`
- `changepreneurship-backend/src/services/user_action_service.py`
- `changepreneurship-backend/src/routes/actions.py`
- `changepreneurship-backend/src/routes/phase1.py`
- `changepreneurship-backend/src/utils/action_loop.py`
- `changepreneurship-backend/src/services/action_queue_worker.py`

## Why This Is Dangerous

The CEO doc requires trusted action execution:

> System proposes. User approves. Agents execute. System records.

If routes and services disagree about valid statuses, actions can:

- skip approval
- execute twice
- be marked done by placeholder logic
- become impossible to record outcome for
- show false state in UI

## How To Fix

### Step 1 - Choose and document one lifecycle

Use this lifecycle for MVP:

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

Remove `REVIEWED`, `QUEUED`, and `EXPIRED` from the main live path unless there is a real queue worker used by product.

If you decide to keep queue support, then `QUEUED` must be a real product status:

- UI must show it.
- Worker must consume it.
- Tests must prove queue -> executing -> executed.

If not using queue in MVP, remove it from active transitions.

Recommended MVP:

```python
VALID_TRANSITIONS = {
    "PROPOSED": {"APPROVED", "CANCELLED", "STALE"},
    "APPROVED": {"EXECUTING", "MANUAL_SEND_REQUIRED", "CONNECTION_REQUIRED", "DRAFT_ONLY", "CANCELLED", "STALE"},
    "EXECUTING": {"EXECUTED", "FAILED"},
    "MANUAL_SEND_REQUIRED": {"EXECUTED", "CANCELLED", "STALE"},
    "CONNECTION_REQUIRED": {"CANCELLED", "STALE"},
    "DRAFT_ONLY": {"CANCELLED", "STALE"},
    "EXECUTED": {"OUTCOME_RECORDED", "FAILED"},
    "STALE": {"CANCELLED"},
    "OUTCOME_RECORDED": set(),
    "FAILED": set(),
    "CANCELLED": set(),
}
```

### Step 2 - Make `UserActionService` the only mutator

Routes must not manually call `action.transition()` or set `approval_status`.

Routes should call:

```python
UserActionService.propose_from_venture_state(...)
UserActionService.approve_action(...)
UserActionService.prepare_execution(...)
UserActionService.execute_action(...)
UserActionService.record_manual_execution(...)
UserActionService.record_outcome(...)
UserActionService.cancel_action(...)
UserActionService.mark_stale(...)
```

Move logic from `routes/actions.py` into service methods.

Allowed in routes:

- load request
- verify auth
- call service
- return JSON

Forbidden in routes:

```python
action.approval_status = ...
action.transition(...)
action.executed_at = ...
action.result_data = ...
```

### Step 3 - Fix direct mutation in phase1/action_loop

Current suspicious pattern:

```python
action.approval_status = "APPROVED"
```

Replace with service method:

```python
action = UserActionService().propose_action(...)
if should_auto_approve:
    action = UserActionService().auto_approve_action(action.id, reason="internal draft/read-only action")
```

Auto-approve is allowed only for non-external, non-user-impacting actions.

### Step 4 - Audit all status queries

Search:

```powershell
rg -n "REVIEWED|QUEUED|EXPIRED|approval_status\\s*=|action\\.transition\\(" changepreneurship-backend/src
```

Every result must be classified:

- keep because queue is real and tested
- remove
- migrate to service
- test-only fixture

## Acceptance Criteria

- One lifecycle is documented in `user_action.py`.
- All live status transitions go through `UserActionService`.
- No route directly mutates action status.
- No route directly calls `action.transition()`.
- `phase1.py` does not set `approval_status` directly.
- Invalid transitions return 409 or 422 with useful error.
- Same action cannot execute twice.
- Stale action cannot approve/execute.

## Tests

Add/update:

- backend unit/API tests for all valid transitions
- backend/API tests for invalid transitions
- Playwright lifecycle test for full loop
- guard test scanning all backend routes/services for direct status mutation outside `user_action_service.py` and model method

Specific tests:

1. `PROPOSED -> APPROVED` works.
2. `PROPOSED -> EXECUTED` fails.
3. `APPROVED -> EXECUTED` without `EXECUTING` fails unless manual mode explicitly handles it.
4. `APPROVED -> EXECUTING -> EXECUTED` works.
5. `EXECUTED -> OUTCOME_RECORDED` works.
6. `OUTCOME_RECORDED -> anything` fails.
7. `STALE -> APPROVED` fails.
8. `STALE -> EXECUTED` fails.
9. Duplicate execution fails.

## Definition Of Done

- Lifecycle vocabulary is consistent across model, service, routes, UI, tests.
- No legacy drift unless explicitly tested as queue mode.
- `action-lifecycle.spec.js` passes without skips hiding core flow.

---

# P0-3 - Stop Placeholder/Mock Execution From Looking Real

## Problem

Current `actions.py` can:

- set `execution_is_mock = True`
- transition to `EXECUTED`
- return artifact
- frontend may display `Executed successfully`

This violates CEO trust model.

Relevant files:

- `changepreneurship-backend/src/routes/actions.py`
- `changepreneurship-backend/src/services/validation_interview_executor.py`
- `changepreneurship-backend/src/models/user_action.py`
- `changepreneurship-enhanced/src/pages/ActionCenterPage.jsx`

## Why This Is Dangerous

The app must never imply:

- message was sent
- action was executed
- external work happened

unless it actually happened or user confirmed it manually.

Mock execution is acceptable in tests/dev only.

## How To Fix

### Step 1 - Add explicit execution modes to model/response

Use one of:

```text
MOCK_EXECUTION
MANUAL_SEND_REQUIRED
LIVE_EXTERNAL_SEND
DRAFT_ONLY
CONNECTION_REQUIRED
```

Store:

```python
execution_mode
execution_is_mock
external_result_id
manual_confirmation_required
manual_confirmed_at
```

If adding DB columns is heavy, first expose these fields from computed action response and persist as JSON in `result_data`, but final solution should be columns.

### Step 2 - Change execution behavior

For action types that require external action:

If no connection:

```text
APPROVED -> MANUAL_SEND_REQUIRED
```

Return generated draft/message, but do not mark `EXECUTED`.

If user confirms manual send:

```text
MANUAL_SEND_REQUIRED -> EXECUTED
```

This confirmation endpoint should be explicit:

```text
POST /api/v1/actions/<id>/confirm-manual-execution
```

Body:

```json
{
  "confirmation": true,
  "sent_at": "optional timestamp",
  "notes": "I sent this via LinkedIn"
}
```

If real connection exists:

```text
APPROVED -> EXECUTING -> EXECUTED
```

Only if actual external API returns success.

If mock mode:

- only allowed when `FLASK_ENV != production` or explicit `ALLOW_MOCK_EXECUTION=true`
- response and UI must say `MOCK_EXECUTION`
- should be rejected in production

### Step 3 - Remove generic placeholder execution as success

Current pattern:

```python
artifact = {
    "artifact_type": "GENERIC_EXECUTION",
    "message": "Action ... recorded as executed.",
    "execution_mode": "PLACEHOLDER",
}
```

Replace with:

```text
DRAFT_ONLY
```

or:

```text
MANUAL_SEND_REQUIRED
```

depending on action type.

Do not transition to `EXECUTED` for placeholder.

### Step 4 - Update ActionCenter UI

Action card must display execution mode badge:

- `Draft only`
- `Manual send required`
- `Connection required`
- `Mock execution`
- `Sent via integration`

Button rules:

- `APPROVED + DRAFT_ONLY`: show `Prepare Draft`, not `Execute`
- `APPROVED + CONNECTION_REQUIRED`: show `Connect account`
- `APPROVED + MANUAL_SEND_REQUIRED`: show `Prepare manual send`
- `MANUAL_SEND_REQUIRED`: show `Confirm sent manually`
- `MOCK_EXECUTION`: show warning badge
- `LIVE_EXTERNAL_SEND`: show external receipt/result id

Remove generic fallback:

```jsx
|| 'Executed successfully'
```

Replace with honest empty state:

```jsx
|| 'No execution result recorded yet'
```

## Acceptance Criteria

- Product cannot mark external action executed without real send or manual confirmation.
- Mock execution is impossible or clearly labeled in production.
- Generic placeholder does not become `EXECUTED`.
- UI displays execution mode.
- UI no longer says “Executed successfully” without a result.

## Tests

Add:

1. Execute external action without connection -> `MANUAL_SEND_REQUIRED` or `CONNECTION_REQUIRED`, not `EXECUTED`.
2. Manual confirmation -> `EXECUTED`.
3. Mock execution rejected in production-like env.
4. Mock execution labeled in dev/test.
5. UI shows mode badge.
6. UI does not show generic “Executed successfully” fallback.

## Definition Of Done

- No fake execution in active product flow.
- Manual mode is honest.
- Live mode requires real integration result.
- Tests prove all three modes.

---

# P0-4 - Make Action Lifecycle E2E Deterministic

## Problem

`action-lifecycle.spec.js` is too forgiving.

Issues found:

- allows `404` and `422` for sync-from-state
- skips core tests when no next action exists
- uses existing history state instead of fresh deterministic fixture
- action flow can pass without proving full loop

## Why This Is Dangerous

This is exactly why users keep finding bugs manually.

The test suite must create the required conditions, not skip when conditions are missing.

## How To Fix

### Step 1 - Create deterministic test user/fixture

Seed a user specifically for lifecycle:

```text
e2e_action_lifecycle_user
```

State:

- authenticated token saved for Playwright
- Phase 1 validated
- Phase 2 validated
- Phase 3 draft or blocked in a known way
- VentureState has one known `next_required_action`
- no existing open action for that source_version

If needed, add endpoint/test seed script:

```text
POST /api/v1/test/seed-action-lifecycle
```

Only available in test env.

### Step 2 - Remove skip from core flow

The main test must not skip:

```text
sync -> approve -> prepare/execute/manual confirm -> outcome -> evidence -> VentureState refresh
```

If sync returns no action, fail.

If sync returns `404`, fail.

If sync returns `422`, fail.

### Step 3 - Split optional tests from required tests

Required:

- full loop
- invalid transition
- stale action cannot execute
- outcome creates evidence when semantic outcome

Optional:

- history contains older executed actions
- idempotency when existing action exists

### Step 4 - Use token directly, not sessionStorage for API-only calls

Helper:

```js
function authHeaders() {
  if (!_draftToken) throw new Error('Missing token fixture')
  return { Authorization: `Bearer ${_draftToken}` }
}
```

Only use sessionStorage for UI navigation.

## Acceptance Criteria

- Main lifecycle test never skips.
- Main lifecycle test fails on `404/422`.
- Test creates known state.
- Test proves evidence count changes.
- Test proves VentureState `source_version` or evidence summary changes after outcome.

## Tests

Run:

```powershell
docker compose --profile e2e run --rm playwright npx playwright test tests/action-lifecycle.spec.js --project=chromium
```

## Definition Of Done

- Action lifecycle suite is deterministic.
- No skip in core lifecycle.
- Failures indicate product bugs, not missing fixture state.

---

# P1-1 - Fix Canonical Onboarding Truth

## Problem

Onboarding backend endpoint exists, but frontend still treats localStorage as enough.

Current behavior:

- `markOnboardingDone()` writes localStorage before backend save.
- backend POST is non-blocking
- errors are ignored
- user navigates away even if canonical snapshot was not saved
- login can skip onboarding based on localStorage

## Why This Is Dangerous

The product can believe onboarding is complete while the backend has no canonical onboarding state.

That violates source-of-truth rules.

## How To Fix

### Step 1 - Make backend save required for completion

Change `handleFinish()` flow:

Current bad flow:

```js
markOnboardingDone()
try {
  await fetch('/api/v1/onboarding/intake', ...)
} catch (_) {}
navigate(...)
```

Required flow:

```js
const res = await fetch('/api/v1/onboarding/intake', ...)
if (!res.ok) {
  show error
  do not mark onboarding done
  do not navigate as complete
  return
}
markOnboardingDone()
navigate(...)
```

If unauthenticated users can use onboarding, store a draft locally but do not mark complete until backend sync after login.

### Step 2 - Replace localStorage skip with backend check

In `LoginPage.jsx`, do not do:

```js
if (isOnboardingDone()) navigate(...)
```

Instead:

```js
const onboardingState = await apiService.request('/v1/onboarding/state')
if (onboardingState.data?.completed) {
  markOnboardingDone() // cache only
  navigate(...)
} else {
  navigate('/onboarding')
}
```

If backend fails, safe default is onboarding, not skip.

### Step 3 - Keep localStorage only as cache

`isOnboardingDone()` may exist, but it cannot determine product truth.

Use it only to reduce UI flicker after backend confirms completion.

### Step 4 - Add canonical first action

After onboarding save, backend must return:

- snapshot
- first_next_action
- venture_state_refreshed

Frontend should show or route based on backend response, not local calculation only.

## Acceptance Criteria

- Backend failure prevents onboarding completion.
- Refresh/browser change uses backend state.
- localStorage alone cannot skip onboarding.
- New user with no backend snapshot goes to onboarding.
- Completed user with backend snapshot skips onboarding.

## Tests

Add Playwright tests:

1. Mock/backend fail for `/onboarding/intake` -> user remains on onboarding and sees error.
2. localStorage says done but backend `/onboarding/state` says false -> user goes to onboarding.
3. backend completed true -> user skips onboarding.
4. completion creates canonical snapshot.

## Definition Of Done

- Onboarding truth is backend canonical.
- localStorage is cache only.
- Tests prove backend failure does not silently pass.

---

# P1-2 - Complete Or Reduce VOS Record Graph Claim

## Problem

Spec required these records:

- `AssumptionRecord`
- `ContactRecord`
- `RelationshipRecord`
- `OutreachRecord`
- `TaskRecord`
- `DocumentRecord`
- `RiskRecord`
- `DecisionRecord`
- `MetricRecord`
- `IntegrationRecord`
- `ApprovalRecord`
- `VersionRecord`

Current implementation appears to include only:

- `AssumptionRecord`
- `ContactRecord`
- `OutreachRecord`
- `RiskRecord`
- `DecisionRecord`

## Why This Is Dangerous

Claude claims S4 complete, but the operating record graph is partial.

Partial is acceptable if labeled partial. Not acceptable if marked done.

## How To Fix

Choose one:

### Option A - Complete S4 record set

Add missing records:

```python
RelationshipRecord
TaskRecord
DocumentRecord
MetricRecord
IntegrationRecord
ApprovalRecord
VersionRecord
```

Minimum fields for every record:

```python
id
user_id
venture_id
phase
status
source_type
source_id
source_version
created_at
updated_at
```

Specific fields:

`TaskRecord`:

```python
title
description
due_at
priority
linked_action_id
completed_at
```

`DocumentRecord`:

```python
document_type
title
status
payload
evidence_ids
approved_at
external_ready
stale_reason
```

`ApprovalRecord`:

```python
approval_type
target_type
target_id
approved_by_user_id
approved_at
revoked_at
```

`VersionRecord`:

```python
target_type
target_id
version_hash
change_reason
previous_version_hash
```

### Option B - Rename claim to "VOS v0 partial"

If completing all records is too much now, update:

- docs
- tests
- route response
- `next_to_do.md`

to say:

```text
VOS v0 includes assumptions, contacts, outreach, risks, decisions.
Remaining VOS records are still TODO.
```

Do not claim full S4 done.

## Acceptance Criteria

Either:

- all required record classes exist and are migrated/tested

or:

- docs/tests explicitly say S4 is partial and remaining records are listed as TODO.

## Tests

If completing:

- migration test creates all tables
- service summary includes all record categories
- action outcome creates linked outreach/task/evidence/decision records where applicable

If partial:

- test asserts VOS summary declares `version: "v0_partial"`
- test asserts `missing_record_types` contains missing records

## Definition Of Done

- Product/docs do not overclaim.
- VOS state is either complete or honestly partial.

---

# P1-3 - Fix AI Context Builder Bug And Governance Enforcement

## Problem

`AIContextBuilder._get_action_history()` appears to use:

```python
a.status
```

But `UserAction` uses:

```python
approval_status
```

This likely causes action history context to fail silently and return empty.

## Why This Is Dangerous

AI context may omit recent actions. Then AI recommendations are less grounded and can contradict operating state.

Also, simply creating `AIContextBuilder` is not enough. It must be used by actual AI generation paths.

## How To Fix

### Step 1 - Fix action status field

Change:

```python
"status": a.status
```

to:

```python
"status": a.approval_status
```

or safer:

```python
"status": getattr(a, "approval_status", None)
```

### Step 2 - Add a backend test

Create user action:

```python
UserAction(approval_status="OUTCOME_RECORDED")
```

Call:

```python
AIContextBuilder().build_venture_context(user_id)
```

Assert:

```python
ctx["actions"]["recent"][0]["status"] == "OUTCOME_RECORDED"
```

### Step 3 - Enforce AI context usage

Search:

```powershell
rg -n "llm|openai|groq|generate|completion|AIContextBuilder|label_ai_output" changepreneurship-backend/src
```

Any AI generation service must:

1. build canonical context
2. include context in prompt
3. wrap result with governance label
4. never write validated state/evidence directly

### Step 4 - Add guard

Guard should fail if AI generation modules call LLM without AIContextBuilder.

## Acceptance Criteria

- AI context includes action history.
- AI context includes VentureState, EvidenceLedger, blockers, source_version.
- AI output wrapper includes governance label.
- No AI service can mark phase validated.
- No AI service can create EvidenceLedgerEntry without explicit user/action outcome path.

## Tests

- backend unit test for `AIContextBuilder`
- guard test for AI services using `AIContextBuilder`
- test: missing evidence remains missing after AI recommendation
- test: hard blocker remains hard blocker after AI output

## Definition Of Done

- AI is context-grounded.
- AI cannot become product truth.
- Tests prove this.

---

# P1-4 - Change Phase Gate Fail-Open Behavior

## Problem

`PhaseGateEvaluator` returns `_open()` on exceptions.

`VentureStateService` treats `_open()` / `validated is None` with form complete as `VALIDATED_COMPLETE`.

That means a broken gate check can accidentally validate a phase.

## Why This Is Dangerous

CEO-doc rules require evidence-based trust.

If gate evaluator fails, the safe result is not validation. The safe result is blocked or draft with error reason.

## How To Fix

### Step 1 - Add explicit evaluator error verdict

Add:

```python
def _error(reason: str) -> Dict[str, Any]:
    return {
        "blocked": True,
        "validated": False,
        "block_level": "SYSTEM_ERROR",
        "reason": reason,
        "unlock_conditions": ["Retry or contact support. Gate could not be evaluated safely."],
        "validation_missing": ["Gate evaluation failed"],
        "evaluation_error": True,
    }
```

### Step 2 - Replace exception `_open()` returns

In each `_gate_phaseX`, replace:

```python
return _open()
```

inside exception handlers with:

```python
return _error("Phase X gate could not be evaluated safely")
```

Exception:

If a phase truly has no gate rules, `_open()` is allowed. But exceptions are not "no rules".

### Step 3 - Update VentureState handling

If `evaluation_error`:

```python
status = "BLOCKED"
lock_reason = verdict["reason"]
```

Do not convert to `VALIDATED_COMPLETE`.

### Step 4 - Add tests

Monkeypatch one model query to raise exception, then assert:

- phase is not `VALIDATED_COMPLETE`
- phase is `BLOCKED` or `DRAFT_COMPLETE` with error
- error appears in `unlock_conditions`

## Acceptance Criteria

- Gate exceptions cannot validate phases.
- Errors are visible enough for debugging.
- Existing valid users still validate when queries succeed.

## Tests

- backend unit test for evaluator exception
- VentureState API test for no accidental validation

## Definition Of Done

- Fail-safe, not fail-open, for product truth.

---

# P1-5 - Fix Deliverable Approval / External Readiness Semantics

## Problem

Deliverable approval endpoint can mark deliverable as `APPROVED` without enough explicit approval/evidence semantics.

External readiness is computed separately, but approval itself can still be too broad.

Relevant:

- `changepreneurship-backend/src/routes/deliverables.py`

## Why This Is Dangerous

CEO doc distinguishes:

- draft
- internal
- approved by user
- external-ready
- stale
- blocked

Approving a deliverable must not imply external readiness.

Also deliverable approval should be traceable.

## How To Fix

### Step 1 - Require explicit approval payload

Endpoint:

```text
POST /api/v1/deliverables/<phase_key>/approve
```

Body:

```json
{
  "approval_confirmed": true,
  "approval_note": "I reviewed this and accept it as current internal truth"
}
```

Reject missing confirmation with 400.

### Step 2 - Create ApprovalRecord

If VOS full is implemented:

Create `ApprovalRecord`:

```python
target_type = "deliverable"
target_id = rec.id
approval_type = "INTERNAL_APPROVAL"
approved_by_user_id = user.id
approved_at = now
source_version = current_venture_state_hash
```

If VOS partial remains, store equivalent audit data on deliverable model and list ApprovalRecord as TODO.

### Step 3 - Keep external_ready computed and stricter

External ready requires:

- deliverable status approved
- phase gate `VALIDATED_COMPLETE`
- no hard blockers relevant to deliverable
- not stale
- required evidence exists

Do not allow `DRAFT_COMPLETE` to produce external-ready.

### Step 4 - Staleness

If upstream evidence/state changes:

- approved deliverable should become `STALE` or expose `stale_reason`
- UI must show stale

## Acceptance Criteria

- Approval requires explicit confirmation.
- Approval creates audit/approval record.
- External-ready is never true for draft/stale/blocked phase.
- Stale deliverable cannot be treated as current truth.

## Tests

- approve without confirmation -> 400
- approve with confirmation -> APPROVED
- DRAFT_COMPLETE phase approved deliverable -> external_ready false
- VALIDATED_COMPLETE phase approved deliverable -> external_ready true only if no blockers
- upstream state change -> stale

## Definition Of Done

- Deliverables are trustworthy, auditable, and not confused with external readiness.

---

# P1-6 - Strengthen Guard Tests So They Catch Real Bugs

## Problem

Current guard suite passed 102 tests but missed major issues:

- backend unhealthy due migration chain
- onboarding localStorage can bypass backend
- action lifecycle still has legacy drift
- action lifecycle core test can skip
- AI context field bug
- placeholder execution still possible

## Why This Is Dangerous

String-based guard tests create false safety if they only check that words exist.

## How To Fix

### Add guard: backend migration head consistency

Test should parse:

- `migrate_upgrade.py` `HEAD_REVISION`
- all Alembic `revision = ...`
- `flask db heads` if possible in Docker

Assert:

- `HEAD_REVISION` exists in migration files
- `HEAD_REVISION` is current head or documented merge head

### Add guard: OnboardingPage cannot mark done before successful POST

Source guard should fail if:

```js
markOnboardingDone()
```

appears before:

```js
await fetch('/api/v1/onboarding/intake')
```

Also fail if catch block silently ignores intake failure.

### Add guard: LoginPage cannot skip onboarding from localStorage alone

Fail if:

```js
if (isOnboardingDone()) navigate(...)
```

appears before backend `/v1/onboarding/state` check.

### Add guard: no route direct action transition

Scan backend routes:

Forbidden outside service/model:

```python
action.transition(
action.approval_status =
```

### Add guard: action-lifecycle core test cannot skip

Scan `action-lifecycle.spec.js`:

Forbidden inside core lifecycle test:

```js
test.skip
return // no action
expect([200, 201, 404, 422])
```

### Add guard: ActionCenter displays execution_mode

Fail if `ActionCenterPage.jsx` does not reference:

```js
execution_mode
execution_is_mock
MANUAL_SEND_REQUIRED
CONNECTION_REQUIRED
MOCK_EXECUTION
```

### Add guard: no generic "Executed successfully" fallback

Fail on:

```text
Executed successfully
```

unless inside test fixture.

### Add guard: AIContextBuilder uses approval_status

Fail if:

```python
a.status
```

appears in AI context action history.

## Acceptance Criteria

- Guard suite fails on current known bad patterns.
- Guard suite passes only after real fixes.
- Guards verify behavior risk, not just presence of keywords.

## Tests

Run:

```powershell
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/guard.spec.js --config=landing.config.js --project=chromium
```

## Definition Of Done

- Guard suite becomes a real safety net.
- It catches the exact review findings listed here.

---

# Recommended Fix Order

Do not reorder unless blocked.

1. P0-1 Docker/Alembic backend health.
2. P0-4 deterministic action lifecycle E2E fixture.
3. P0-2 action lifecycle state machine cleanup.
4. P0-3 honest execution modes.
5. P1-1 canonical onboarding truth.
6. P1-3 AI context bug and enforcement.
7. P1-4 phase gate fail-safe behavior.
8. P1-5 deliverable approval/external readiness.
9. P1-2 VOS graph completeness or honest partial label.
10. P1-6 stronger guard tests.

## Final Definition Of Done For This Repair Batch

This repair batch is done only when:

1. Backend starts healthy in Docker.
2. Guard suite passes.
3. Action lifecycle E2E passes and does not skip core loop.
4. Onboarding cannot complete without backend canonical save.
5. Placeholder/mock execution cannot be shown as real execution.
6. Action lifecycle vocabulary is consistent.
7. AI context includes real action history.
8. Gate evaluator errors cannot validate phases.
9. Deliverable approval is explicit and auditable.
10. VOS implementation is either complete or honestly labeled partial.

If any of these is false, do not claim S0-S7 are complete.
