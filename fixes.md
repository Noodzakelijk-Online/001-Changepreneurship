# FIXES v4 - REMAINING RED ITEMS AFTER LATEST AUDIT

Date: 2026-05-12
Branch: `eco-system-wiring`

This file replaces the previous repair spec. It focuses only on what is still not fixed after the latest Codex audit.

## Latest Verification Result

After rebuild and sequential E2E with already healthy services:

```text
guard.spec.js                         128 passed
action-lifecycle.spec.js              16 passed
targeted deliverable smoke            1 passed
platform-source-of-truth.spec.js      17 passed
ecosystem-source-of-truth.spec.js     3 failed, 41 passed, 1 skipped
```

Therefore: **not done**.

The remaining failures are not cosmetic. They affect ecosystem source-of-truth behavior.

## Remaining Failures

1. Mind Map emits action lifecycle status as graph node status:

```text
node.status = MANUAL_SEND_REQUIRED
```

This violates the canonical Mind Map node contract.

2. `VALIDATED_ASSUMPTION` action outcome does not reliably create the required VOS records:

```text
AssumptionRecord + DecisionRecord
```

3. `SENT` action outcome does not reliably create:

```text
OutreachRecord
```

4. `confirm_manual_execution` still allows an `APPROVED` action to skip the execute/prepare step and go directly to manual confirmation.

5. Legacy action statuses are still present in compatibility paths. This may be acceptable only if isolated, but must not leak into UI graph/node contracts or new lifecycle flows.

---

# Operating Rules

1. Work only on branch `eco-system-wiring`.
2. Do not change the product contract to make tests easier.
3. Venture State, Evidence Ledger, UserAction lifecycle, and VOS records must agree.
4. AI may explain/draft/recommend. AI must not create product truth.
5. A graph node status is not the same thing as an action lifecycle status.
6. An action outcome must create the operating records promised by the ecosystem contract.
7. Every fix must include a test that would have failed before the fix.

---

# P0-1 - Map Action Lifecycle Statuses To Canonical Mind Map Node Statuses

## Problem

`GET /api/v1/mind-map` returns at least one node with:

```json
{
  "type": "ACTION",
  "status": "MANUAL_SEND_REQUIRED"
}
```

The ecosystem contract allows Mind Map node statuses only from this canonical set:

```text
VALIDATED
APPROVED
DRAFT
ASSUMED
BLOCKED
STALE
MISSING
VALIDATING
```

Current likely source:

```text
changepreneurship-backend/src/services/mind_map_service.py
```

Observed pattern:

```python
nodes.append({
    'type': 'ACTION',
    ...
    'status': action.approval_status,
})
```

This is wrong because action lifecycle statuses are internal process states, not graph semantic statuses.

## Why This Matters

Mind Map is supposed to be a venture operating graph.

It should show:

- what is validated
- what is draft
- what is blocked
- what is missing
- what is in validation

It should not leak backend workflow terms like:

- `MANUAL_SEND_REQUIRED`
- `EXECUTING`
- `OUTCOME_RECORDED`
- `CONNECTION_REQUIRED`

Those may exist in the action system, but graph nodes need canonical semantic status.

## Required Solution

Add a mapping helper in `mind_map_service.py`.

Suggested:

```python
CANONICAL_NODE_STATUSES = {
    'VALIDATED',
    'APPROVED',
    'DRAFT',
    'ASSUMED',
    'BLOCKED',
    'STALE',
    'MISSING',
    'VALIDATING',
}

ACTION_STATUS_TO_NODE_STATUS = {
    'PROPOSED': 'DRAFT',
    'APPROVED': 'APPROVED',
    'EXECUTING': 'VALIDATING',
    'MANUAL_SEND_REQUIRED': 'VALIDATING',
    'CONNECTION_REQUIRED': 'BLOCKED',
    'DRAFT_ONLY': 'DRAFT',
    'EXECUTED': 'VALIDATING',
    'OUTCOME_RECORDED': 'VALIDATED',
    'FAILED': 'BLOCKED',
    'CANCELLED': 'STALE',
    'STALE': 'STALE',

    # legacy compatibility
    'REVIEWED': 'DRAFT',
    'QUEUED': 'VALIDATING',
    'EXPIRED': 'STALE',
    'REJECTED': 'STALE',
}

def _action_to_node_status(action) -> str:
    status = getattr(action, 'approval_status', None)
    return ACTION_STATUS_TO_NODE_STATUS.get(status, 'DRAFT')
```

Then replace:

```python
'status': action.approval_status
```

with:

```python
'status': _action_to_node_status(action)
```

## Additional Node Detail

Do not lose the lifecycle status entirely. Put it in metadata/source detail:

```python
'metadata': {
    **existing_metadata,
    'action_status': action.approval_status,
    'execution_mode': action.to_dict().get('execution_mode'),
}
```

or:

```python
'source': {
    'kind': 'UserAction',
    'id': action.id,
    'status': action.approval_status,
}
```

This lets the UI display workflow detail without corrupting `node.status`.

## Acceptance Criteria

- `/api/v1/mind-map` never returns node.status outside canonical set.
- `ACTION` nodes with `MANUAL_SEND_REQUIRED` lifecycle status return node.status `VALIDATING`.
- `ACTION` nodes with `CONNECTION_REQUIRED` return node.status `BLOCKED`.
- `ACTION` nodes with `OUTCOME_RECORDED` return node.status `VALIDATED`.
- Lifecycle status remains available in metadata/source if needed.

## Tests

Existing failing test must pass:

```powershell
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium -g "Mind Map nodes have required canonical fields"
```

Add or strengthen guard:

```js
expect(content).not.toMatch(/status:\s*action\.approval_status/)
expect(content).toMatch(/_action_to_node_status|ACTION_STATUS_TO_NODE_STATUS/)
```

Add API assertion:

```js
for (const node of data.nodes.filter(n => n.type === 'ACTION')) {
  expect(VALID_STATUSES).toContain(node.status)
  expect(node.status).not.toMatch(/MANUAL_SEND_REQUIRED|EXECUTING|OUTCOME_RECORDED/)
}
```

## Definition Of Done

- Mind Map graph contract is semantic and canonical.
- Internal action lifecycle statuses do not leak into graph node status.

---

# P0-2 - Fix VOS Linkage For VALIDATED_ASSUMPTION Outcomes

## Problem

This test fails:

```text
VALIDATED_ASSUMPTION outcome creates AssumptionRecord + DecisionRecord
```

The failing flow:

1. propose `VALIDATION_OUTREACH`
2. approve
3. execute -> `MANUAL_SEND_REQUIRED`
4. confirm manual execution
5. record outcome:

```json
{
  "outcome": "Assumption validated in customer interview",
  "outcome_type": "VALIDATED_ASSUMPTION",
  "outcome_data": {
    "assumption": "Customers have the pain",
    "decision": "Continue with validation path"
  }
}
```

Expected:

- outcome endpoint succeeds
- evidence may be auto-created where applicable
- VOS `AssumptionRecord` count increases
- VOS `DecisionRecord` count increases

Actual:

- outcome recording fails or record counts do not increase

## Why This Matters

The CEO ecosystem concept depends on outcomes becoming operating memory.

If a user validates an assumption, the system must not only store text on an action. It must update the operating record graph:

```text
Action outcome -> Evidence Ledger -> VOS records -> Venture State/Mind Map/Value Zone context
```

Without this, the app is still an input/output form with action history, not an ecosystem.

## Required Backend Flow

The endpoint is likely:

```text
POST /api/v1/actions/<id>/outcome
```

Expected service responsibility:

```python
UserActionService.record_outcome(...)
```

or equivalent route code must:

1. verify action belongs to user
2. verify action is `EXECUTED`
3. accept canonical outcome type
4. store action outcome
5. auto-create evidence if mapped
6. create VOS records for outcome type
7. refresh VentureState
8. return structured response

## Required Logic For `VALIDATED_ASSUMPTION`

When:

```python
outcome_type == 'VALIDATED_ASSUMPTION'
```

Create or update:

### Evidence Ledger Entry

If existing mapping already creates evidence, keep it.

Suggested evidence:

```python
EvidenceLedgerEntry(
    user_id=user.id,
    venture_id=venture_id,
    phase=action.phase_order or action.phase_id or 3,
    source_action_id=action.id,
    evidence_type='CUSTOMER_INTERVIEW',
    evidence_strength='BEHAVIORAL',
    title=outcome[:120],
    summary=outcome,
    externally_validated=True or False depending on current evidence rules,
)
```

Do not duplicate if evidence already exists for same `source_action_id` and outcome type.

### AssumptionRecord

Create:

```python
AssumptionRecord(
    user_id=user.id,
    venture_id=venture_id,
    phase=action.phase_order or 3,
    statement=outcome_data.get('assumption') or outcome,
    status='VALIDATED',
    source_type='USER_ACTION_OUTCOME',
    source_id=str(action.id),
    source_version=action.source_version,
)
```

Use actual model field names. Do not invent names that do not exist.

If the model uses `assumption_text`, `description`, `validation_status`, etc., map accordingly.

### DecisionRecord

Create:

```python
DecisionRecord(
    user_id=user.id,
    venture_id=venture_id,
    phase=action.phase_order or 3,
    decision=outcome_data.get('decision') or 'Continue based on validated assumption',
    rationale=outcome,
    source_type='USER_ACTION_OUTCOME',
    source_id=str(action.id),
    source_version=action.source_version,
)
```

Again, use actual model field names.

## Where To Implement

Preferred:

```text
changepreneurship-backend/src/services/vos_record_service.py
```

Add:

```python
def link_action_outcome(self, action, outcome_type: str, outcome: str, outcome_data: dict) -> dict:
    ...
```

or:

```python
def create_records_for_action_outcome(...)
```

Then call it from `UserActionService.record_outcome`.

Do not bury this in the route. The route should not know VOS record details.

## Idempotency Rule

Recording the same outcome twice should not create unlimited duplicate records.

Recommended:

- if action is already `OUTCOME_RECORDED`, reject second outcome
- or if re-record is allowed, update existing records by `source_action_id`

For MVP, simplest:

```text
OUTCOME_RECORDED is terminal. Do not allow second outcome.
```

## Acceptance Criteria

- `VALIDATED_ASSUMPTION` outcome endpoint returns 2xx.
- response includes `vos_records_created` or equivalent with assumption/decision counts.
- VOS summary assumption count increases by at least 1.
- VOS summary decision count increases by at least 1.
- created records reference the action id or source action.
- duplicate outcome does not create unbounded duplicates.

## Tests

Existing failing test must pass:

```powershell
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium -g "VALIDATED_ASSUMPTION outcome creates AssumptionRecord"
```

Add backend/service unit test if practical:

1. create executed action
2. record `VALIDATED_ASSUMPTION`
3. assert AssumptionRecord exists
4. assert DecisionRecord exists
5. assert both point to action/source

## Definition Of Done

- Validated assumptions become durable operating records.
- VOS summary reflects those records.
- The outcome is not trapped only inside UserAction JSON.

---

# P0-3 - Fix VOS Linkage For SENT Outcomes

## Problem

This test fails:

```text
SENT outcome creates OutreachRecord
```

Expected:

- before count from `/api/v1/vos/outreach`
- propose/approve/execute/confirm manual action
- record `SENT` outcome
- after count increases by at least 1

Actual:

```text
beforeCount = 3
afterCount = 3
```

No OutreachRecord was created.

## Why This Matters

Outreach is not just action history. It is operating memory.

If the user sends validation outreach, the ecosystem should know:

- who was contacted
- what was sent
- when it was sent
- which venture assumption or phase it supports
- which action created it

Without this, Action Center and VOS are disconnected.

## Required Logic For `SENT`

When:

```python
outcome_type == 'SENT'
```

Create:

```python
OutreachRecord(
    user_id=user.id,
    venture_id=venture_id,
    phase=action.phase_order or action.phase_id or 3,
    channel=outcome_data.get('channel') or action.action_data.get('channel') or 'manual',
    recipient=outcome_data.get('recipient') or outcome_data.get('contact') or 'unknown',
    message=outcome_data.get('message') or outcome or action.result_data.get('draft'),
    status='SENT',
    sent_at=outcome_data.get('sent_at') or now,
    source_type='USER_ACTION_OUTCOME',
    source_id=str(action.id),
    source_version=action.source_version,
)
```

Use the actual `OutreachRecord` model fields.

If the model has different fields, map semantically. Do not add dummy columns just to satisfy the test unless the model genuinely needs a migration.

## Where To Implement

Same as P0-2:

```text
changepreneurship-backend/src/services/vos_record_service.py
```

Add this outcome mapping:

```python
if outcome_type == 'SENT':
    create_outreach_record(...)
```

Call it from `UserActionService.record_outcome`.

## Idempotency Rule

Do not create multiple OutreachRecords for the same action outcome if the action is already outcome recorded.

## Acceptance Criteria

- `SENT` outcome returns 2xx.
- `/api/v1/vos/outreach` count increases by at least 1.
- created OutreachRecord links to source action.
- created OutreachRecord includes meaningful channel/message/recipient fields where available.
- no duplicate outreach records for the same already-recorded action.

## Tests

Existing failing test must pass:

```powershell
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium -g "SENT outcome creates OutreachRecord"
```

Add service/API test:

1. create executed manual action
2. record `SENT`
3. assert OutreachRecord count increases
4. assert source action link exists

## Definition Of Done

- Sent outreach becomes durable VOS memory.
- Action Center and VOS are connected by source action.

---

# P0-4 - Remove Manual Confirmation Bypass From APPROVED

## Problem

`UserActionService.confirm_manual_execution` still allows:

```python
if action.approval_status not in ('MANUAL_SEND_REQUIRED', 'APPROVED'):
```

and then:

```python
if action.approval_status == 'APPROVED':
    action.transition('MANUAL_SEND_REQUIRED')
    ...
    action.transition('EXECUTED')
```

This means a caller can skip:

```text
execute / prepare manual artifact
```

and directly confirm an `APPROVED` action as executed.

## Why This Matters

The correct lifecycle is:

```text
PROPOSED -> APPROVED -> MANUAL_SEND_REQUIRED -> EXECUTED -> OUTCOME_RECORDED
```

`MANUAL_SEND_REQUIRED` is not just bureaucracy. It means the system prepared the manual handoff artifact and told the user what must be done.

Allowing:

```text
APPROVED -> EXECUTED
```

through confirm endpoint weakens the truth model.

## Required Solution

Change `confirm_manual_execution` to accept only:

```python
action.approval_status == 'MANUAL_SEND_REQUIRED'
```

Remove direct `APPROVED` support.

Required check:

```python
if action.approval_status != 'MANUAL_SEND_REQUIRED':
    raise ValueError(
        f'Action must be MANUAL_SEND_REQUIRED to confirm manual execution '
        f'(currently {action.approval_status})'
    )
```

If caller wants to confirm, they must first call:

```text
POST /api/v1/actions/<id>/execute
```

which generates manual artifact and transitions:

```text
APPROVED -> MANUAL_SEND_REQUIRED
```

Then:

```text
POST /api/v1/actions/<id>/confirm-manual-execution
```

can transition:

```text
MANUAL_SEND_REQUIRED -> EXECUTED
```

## Acceptance Criteria

- `confirm-manual-execution` on `APPROVED` action returns `422`.
- `confirm-manual-execution` on `MANUAL_SEND_REQUIRED` action returns `200`.
- No service method transitions `APPROVED -> MANUAL_SEND_REQUIRED -> EXECUTED` in one call.
- Action lifecycle tests include this bypass case.

## Tests

Add Playwright/API test:

```js
test('confirm manual execution rejects APPROVED action before execute handoff', async ({ page }) => {
  const action = await createAndApproveAction()

  const res = await page.request.post(`/api/v1/actions/${action.id}/confirm-manual-execution`, {
    headers: await authHeaders(page),
    data: {
      confirmation: true,
      result_summary: 'Trying to skip manual handoff',
    },
  })

  expect(res.status()).toBe(422)
})
```

Then existing positive flow:

```text
approve -> execute -> MANUAL_SEND_REQUIRED -> confirm -> EXECUTED
```

must still pass.

## Definition Of Done

- Manual confirmation cannot skip the handoff state.
- `MANUAL_SEND_REQUIRED` is a real lifecycle state, not optional decoration.

---

# P1-1 - Keep Legacy Statuses Isolated

## Current Status

Legacy statuses still exist in some places:

```text
REVIEWED
QUEUED
EXPIRED
REJECTED
```

This may be acceptable only as legacy compatibility.

It is not acceptable for them to leak into:

- new action creation
- new transitions
- Mind Map node status
- Action Center primary status vocabulary
- source-of-truth tests

## Required Rule

Legacy statuses may be read and normalized. They may not be created.

Recommended helper:

```python
def normalize_legacy_action_status(status: str) -> str:
    if status == 'REVIEWED':
        return 'PROPOSED'
    if status == 'QUEUED':
        return 'APPROVED'
    if status in ('EXPIRED', 'REJECTED'):
        return 'STALE'
    return status
```

## Acceptance Criteria

- no route/service calls `transition('REVIEWED')`, `transition('QUEUED')`, or `transition('EXPIRED')`
- new actions never use legacy statuses
- UI does not present legacy statuses as normal active choices
- graph/API semantic contracts normalize legacy statuses before returning

## Tests

Keep existing guards:

```text
Guard-M no route/service transition to REVIEWED/QUEUED/EXPIRED
Guard-N ActionCenterPage main STATUS_META must not contain legacy statuses
```

Add if missing:

```text
Mind Map must normalize any legacy action status before emitting node.status
```

## Definition Of Done

- Legacy statuses cannot re-enter product behavior.

---

# Required Final Verification

Run after rebuild:

```powershell
docker compose up -d --build backend frontend
docker compose ps
```

Then run tests with `--no-deps` if services are already healthy, to avoid Docker compose recreate races:

```powershell
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/guard.spec.js --config=landing.config.js --project=chromium
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/action-lifecycle.spec.js --project=chromium
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/smoke.spec.js --project=chromium -g "@deliverables deliverable approve and HTML export work"
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/platform-source-of-truth.spec.js --project=chromium
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium
```

Minimum target:

```text
guard.spec.js                         pass
action-lifecycle.spec.js              pass
targeted deliverable smoke            pass
platform-source-of-truth.spec.js      pass
ecosystem-source-of-truth.spec.js     pass
```

No skipped test may hide one of the failures above.

---

# Final Definition Of Done

This repair is complete only when all are true:

1. Mind Map node statuses are always canonical semantic statuses.
2. Action lifecycle statuses are preserved only as metadata/source detail, not node.status.
3. `VALIDATED_ASSUMPTION` outcome creates linked AssumptionRecord and DecisionRecord.
4. `SENT` outcome creates linked OutreachRecord.
5. Action outcome records reference source action where possible.
6. Manual confirmation rejects `APPROVED` actions.
7. Manual confirmation accepts only `MANUAL_SEND_REQUIRED`.
8. No fake/mock/draft execution can become `EXECUTED` without explicit manual confirmation or real integration.
9. Legacy statuses do not leak into new product contracts.
10. Full required verification passes after rebuild.

If any item is false, do not claim the ecosystem/action/VOS repair is complete.
