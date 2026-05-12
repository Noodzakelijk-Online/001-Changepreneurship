# NEXT_TO_DO - CLAUDE EXECUTION SPEC

Date: 2026-05-12
Owner: Claude Code
Reviewer: Codex

This file is the current operating plan after a full sanity check against:

- `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt`
- current backend codebase
- current frontend codebase
- current Playwright/e2e structure

This is not a wishlist.

This is the required path from:

> assessment app with ecosystem pieces

to:

> CEO-doc aligned venture operating ecosystem.

## 0. Hard Verdict

The app is not just an input-output assessment anymore.

It now has a real ecosystem skeleton:

- Venture State exists.
- Evidence Ledger exists.
- Evidence-driven phase gates exist.
- Value Zone reads backend state.
- Mind Map reads backend state.
- Action Center exists.
- Action recommendations exist.
- Some action lifecycle records exist.

But it is not yet the full CEO-doc ecosystem.

Current maturity:

> Canonical venture-state platform with evidence gates and early action loop.

Target maturity:

> Venture operating system that diagnoses, blocks, proposes, asks approval, executes or guides real action, records outcomes, updates evidence/state, and tells the founder the next responsible move.

The biggest remaining gaps:

1. Legacy assessment truth still exists in active frontend paths.
2. Action execution is still partly mock/placeholder.
3. Onboarding is not canonical enough.
4. Action outcomes do not fully drive Evidence Ledger and Venture State everywhere.
5. Playwright is not yet strong enough to catch the bugs users keep finding manually.

## 1. Non-Negotiable CEO Product Doctrine

The CEO doc does not describe a questionnaire.

It describes a guided venture-building ecosystem.

The system must:

1. Ask the right questions.
2. Challenge assumptions.
3. Track evidence.
4. Determine readiness.
5. Block premature progress.
6. Recommend next responsible actions.
7. Ask for user approval before important actions.
8. Execute honestly or guide manual execution.
9. Record what happened.
10. Update venture state.
11. Preserve traceability.

The app must never pretend:

- that a form response is evidence
- that 100 percent form completion means validation
- that AI confidence equals truth
- that a mocked external action was really sent
- that a generated document is externally ready without approval and evidence

## 2. Decision Authority Model

This is mandatory.

### 2.1 Who decides?

Hard product decisions are deterministic.

Deterministic system decides:

- phase status
- phase unlocks
- blockers
- missing evidence
- stale state
- readiness
- whether a deliverable is draft, approved, stale, or external-ready
- whether an action can execute

AI/LLM may:

- explain
- summarize
- draft
- recommend
- compare options
- generate message/document drafts
- help user understand consequences

AI/LLM must not:

- mark a phase as validated
- bypass a hard blocker
- create evidence from words alone
- invent external execution
- override Evidence Ledger
- override Venture State

User decides:

- whether to approve generated outputs
- whether to send external messages
- whether to accept responsibility for decisions
- whether to record outcomes

Evidence decides:

- whether validation is real
- whether assumptions are supported
- whether progress is trusted

### 2.2 Source of truth hierarchy

Use this hierarchy everywhere:

1. Canonical database records
2. Evidence Ledger
3. Venture State snapshot/evaluator
4. Deterministic phase gate rules
5. Approved user decisions/actions
6. AI interpretation/drafts
7. Frontend local state

Frontend local state is never product truth.

AssessmentContext may store form drafts.

AssessmentContext must not decide:

- phase completed
- phase unlocked
- progress percent as truth
- venture readiness
- Value Zone status
- Mind Map status
- Action Center next action

## 3. Required Branch And Workflow

All implementation must happen on branch:

```text
eco-system-wiring
```

Before coding:

```powershell
git status --short
git branch --show-current
```

Do not overwrite unrelated user changes.

Do not hide test failures.

Do not update Playwright snapshots just to make failures disappear.

Every completed task must include:

- code change
- relevant backend/API test or frontend test
- Playwright/guard test where UI behavior matters
- manual QA notes when applicable
- update to this file if scope changed

## 4. Docker-Only Verification Rule

Use Docker for full verification.

Do not rely on local Node/Python as final proof.

Minimum full verification command set:

```powershell
docker compose up -d --build backend frontend
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/guard.spec.js --config=landing.config.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/platform-source-of-truth.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/action-lifecycle.spec.js --project=chromium
```

If a specific task touches a page, add a page-specific Playwright test.

If a task touches backend rules, add backend/API tests.

If full Docker cannot run, stop and report:

- exact command
- exact failure
- whether failure is product, fixture, auth, infra, or flaky test

No "looks good" without test evidence.

## 5. Known Code Areas To Inspect First

Start by inspecting these files before changing anything:

Backend:

- `changepreneurship-backend/src/services/venture_state_service.py`
- `changepreneurship-backend/src/services/phase_gate_evaluator.py`
- `changepreneurship-backend/src/services/evidence_analysis_service.py`
- `changepreneurship-backend/src/services/value_zone_service.py`
- `changepreneurship-backend/src/services/mind_map_service.py`
- `changepreneurship-backend/src/services/user_action_service.py`
- `changepreneurship-backend/src/services/action_recommendation_service.py`
- `changepreneurship-backend/src/routes/evidence.py`
- `changepreneurship-backend/src/routes/phase2.py`
- `changepreneurship-backend/src/routes/phase3.py`
- `changepreneurship-backend/src/routes/actions.py`
- `changepreneurship-backend/src/routes/venture_state.py`
- `changepreneurship-backend/src/models/ecosystem.py`
- `changepreneurship-backend/src/models/venture_record.py`

Frontend:

- `changepreneurship-enhanced/src/App.jsx`
- `changepreneurship-enhanced/src/contexts/VentureStateContext.jsx`
- `changepreneurship-enhanced/src/contexts/AssessmentContext.jsx`
- `changepreneurship-enhanced/src/contexts/EnhancedAssessmentContext.jsx`
- `changepreneurship-enhanced/src/components/AppSidebar.jsx`
- `changepreneurship-enhanced/src/components/GlobalPlatformAlerts.jsx`
- `changepreneurship-enhanced/src/components/dashboard/UnifiedDashboard.jsx`
- `changepreneurship-enhanced/src/pages/ActionCenterPage.jsx`
- `changepreneurship-enhanced/src/pages/MindMappingPage.jsx`
- `changepreneurship-enhanced/src/pages/ValueZonePage.jsx`
- `changepreneurship-enhanced/src/pages/OnboardingPage.jsx`
- `changepreneurship-enhanced/src/pages/StrategyEnginePage.jsx`
- `changepreneurship-enhanced/src/pages/VentureProfilePage.jsx`

Tests:

- `playwright/tests/guard.spec.js`
- `playwright/tests/platform-source-of-truth.spec.js`
- `playwright/tests/ecosystem-source-of-truth.spec.js`
- `playwright/tests/action-lifecycle.spec.js`
- `playwright/tests/landing.spec.js`
- `playwright/tests/smoke.spec.js`
- `playwright/tests/visual.spec.js`

## 6. Current Known Risks

### 6.1 Legacy completion truth risk

Risk:

Some active frontend paths still import or depend on `AssessmentContext`.

Allowed:

- draft form values
- local input state
- unsaved UI state

Forbidden:

- gate status
- unlock status
- validated progress
- dashboard truth
- Value Zone truth
- Mind Map truth
- Action Center truth

### 6.2 Status vocabulary drift

Risk:

Some components may still use old status terms like:

- `LOCKED`
- `COMPLETED`
- local completed booleans
- raw 100 percent progress

Canonical statuses:

- `NOT_STARTED`
- `IN_PROGRESS`
- `DRAFT_COMPLETE`
- `VALIDATED_COMPLETE`
- `STALE`
- `BLOCKED`

Compatibility alias:

- `COMPLETED` may be accepted only as backend compatibility alias for `VALIDATED_COMPLETE`.

Frontend should display canonical statuses.

### 6.3 Mock execution risk

Risk:

`actions.py` contains placeholder/mock execution paths.

This is allowed only if explicitly labeled:

- dev only
- test only
- mock only

User-facing product must not claim real execution unless real execution happened.

### 6.4 Onboarding truth risk

Risk:

Onboarding currently has frontend/localStorage behavior.

CEO-doc system requires onboarding to create canonical initial venture orientation state.

### 6.5 QA weakness risk

Risk:

Existing Playwright tests have been too shallow and stale.

Tests must assert real product behavior, not page existence.

## 7. Sprint S0 - Truth Purge

Priority: P0

Goal:

There must be one product truth path:

Evidence Ledger -> PhaseGateEvaluator -> VentureState -> UI.

No active UI should independently decide phase completion/unlock.

### S0-1. Audit all frontend imports of AssessmentContext

Search:

```powershell
rg -n "AssessmentContext|useAssessment\\(|assessmentData|completedPhases|is_completed|completion" changepreneurship-enhanced/src
```

For every result, classify:

- OK_FORM_DRAFT
- OK_LOCAL_UI_ONLY
- BAD_PRODUCT_TRUTH
- LEGACY_UNUSED

Implementation:

- Product-truth reads must be replaced with `useVentureState()`.
- Form drafts may remain in AssessmentContext.
- Add comments only where the boundary is easy to misunderstand.

Acceptance:

- No dashboard/nav/gate/unlock page uses AssessmentContext to decide canonical progress.
- A guard test fails if product gate truth is imported from AssessmentContext.

Tests:

- Add/update `playwright/tests/guard.spec.js`.
- It must scan source files and fail on forbidden imports/usages in product-truth components.

### S0-2. Neutralize EnhancedAssessmentContext as gate source

Search:

```powershell
rg -n "EnhancedAssessmentContext|useEnhancedAssessment|phaseGate|gate|unlock|completed" changepreneurship-enhanced/src
```

Implementation:

- EnhancedAssessmentContext may support adaptive questioning.
- It must not decide venture progress.
- If deprecated, move active demos/components to `_deprecated` or remove from routes.

Acceptance:

- Adaptive components cannot mark phases complete.
- Adaptive components cannot unlock features.
- Guard test catches this.

### S0-3. Remove legacy status drift from UI

Search:

```powershell
rg -n "LOCKED|COMPLETED|DRAFT_COMPLETE|VALIDATED_COMPLETE|BLOCKED|STALE" changepreneurship-enhanced/src
```

Implementation:

- Replace old `LOCKED` handling with canonical `BLOCKED`.
- Treat `DRAFT_COMPLETE` as "draft done, not validated".
- Treat `VALIDATED_COMPLETE` as the only real completion.
- Treat `COMPLETED` only as compatibility alias if backend still emits it.

Acceptance:

- Sidebar, dashboard, phase picker, GlobalPlatformAlerts, Value Zone, Mind Map, Strategy Engine all agree.
- No page says "complete" while canonical state says blocked/draft/stale.

Tests:

- Playwright test for Phase 3 draft complete but Phase 4 blocked.
- Playwright test for Phase 3 validated and Phase 4 unlocked.

### S0-4. EvidenceItem legacy purge

Search:

```powershell
rg -n "EvidenceItem|EvidenceItem\\.query|evidence_items|legacy evidence" changepreneurship-backend
```

Implementation:

- Live reads/writes must use `EvidenceLedgerEntry`.
- If `EvidenceItem` remains for migration/history, mark it clearly legacy.
- No active route/service should query `EvidenceItem` for product truth.

Acceptance:

- `EvidenceItem.query` count is zero in active app paths.
- Migration/backfill scripts are allowed but clearly named.

Tests:

- Backend guard test or source guard test.
- Phase 3 evidence endpoint reads ledger only.

## 8. Sprint S1 - Evidence-Based Gates

Priority: P0/P1

Goal:

Phase gates must be deterministic and evidence-driven.

Form completion can produce `DRAFT_COMPLETE`.

Only evidence and canonical artifacts can produce `VALIDATED_COMPLETE`.

### S1-1. Canonical phase status contract

Backend response shape for each phase gate must include:

```json
{
  "phase_id": 3,
  "status": "DRAFT_COMPLETE",
  "progress_percent": 100,
  "validated": false,
  "blocked": true,
  "blockers": [],
  "missing_required_fields": [],
  "missing_evidence": [],
  "evidence_summary": {},
  "next_required_action": {},
  "source_version": "..."
}
```

Required statuses:

- `NOT_STARTED`
- `IN_PROGRESS`
- `DRAFT_COMPLETE`
- `VALIDATED_COMPLETE`
- `STALE`
- `BLOCKED`

Rules:

- `DRAFT_COMPLETE` means forms/artifacts exist but evidence is insufficient.
- `VALIDATED_COMPLETE` means phase decision purpose is fulfilled.
- `STALE` means previously valid output is outdated by later changes.
- `BLOCKED` means the user cannot responsibly continue until a required condition is resolved.

Acceptance:

- Backend always returns a canonical status.
- Frontend handles every status.
- `COMPLETED` is not emitted except where explicitly required for backward compatibility.

### S1-2. Implement per-phase gate rules from CEO doc

Each phase needs explicit rules in `PhaseGateEvaluator`.

Do not use one generic "completion percent" rule.

Required minimum rules:

#### Phase 1 - Founder/Venture Readiness

Can be `DRAFT_COMPLETE` when:

- core founder readiness questions answered
- problem/venture orientation captured

Can be `VALIDATED_COMPLETE` when:

- initial venture orientation snapshot exists
- key founder constraints are captured
- current readiness risk is known
- next action is defined

Blocks later phases if:

- no venture orientation exists
- founder constraints make next phase irresponsible

#### Phase 2 - Problem/Customer Clarity

Can be `DRAFT_COMPLETE` when:

- customer segment described
- problem statement described
- current alternative / pain described

Can be `VALIDATED_COMPLETE` when:

- target segment is specific
- problem is externally testable
- at least one evidence item supports problem seriousness
- no critical contradiction remains unresolved

#### Phase 3 - Market Research / Validation

Can be `DRAFT_COMPLETE` when:

- market research form is 100 percent complete
- segment and competitor/alternative fields exist

Can be `VALIDATED_COMPLETE` only when:

- segment exists
- competitor/alternative exists
- at least 2 validated EvidenceLedgerEntry records exist for Phase 3
- at least 1 evidence item has strength `DIRECT` or `BEHAVIORAL`
- evidence is not stale

Important:

- AI research does not count as direct/behavioral evidence.
- Desk research alone does not unlock Phase 4.
- User screenshot case must pass: if UI says 0 direct/behavioral while list shows direct/behavioral, that is a counting/filter bug.

#### Phase 4 - Business Pillars

Can unlock only when:

- Phase 3 is `VALIDATED_COMPLETE`

Can be `DRAFT_COMPLETE` when:

- business model assumptions are drafted
- value proposition and target customer are coherent

Can be `VALIDATED_COMPLETE` when:

- model assumptions are linked to evidence
- pricing/channel/core offer assumptions are at least partially tested or explicitly marked as assumptions

#### Phase 5 - Strategy/Execution

Can unlock only when:

- Phase 4 is at least draft-ready and blockers are resolved

Can be `VALIDATED_COMPLETE` when:

- next operating plan exists
- key risks are identified
- actions are generated from Venture State
- at least one meaningful action is completed or scheduled

#### Phase 6 - Launch / Go-To-Market

Can unlock only when:

- offer, segment, channel, and evidence are coherent

Can be `VALIDATED_COMPLETE` when:

- launch checklist exists
- first external-facing deliverables are approved
- risk controls are defined

#### Phase 7 - Scale / Ecosystem

Can unlock only when:

- launch readiness and evidence show enough signal

Can be `VALIDATED_COMPLETE` when:

- repeatable process, metrics, and learning loop exist

Acceptance:

- Rules are explicit in code.
- Rule explanations are returned to frontend.
- Tests cover every phase with at least one draft and one validated scenario.

### S1-3. Fix evidence counting and filter mismatch

Known bug pattern:

UI can show:

- total evidence exists
- validated count exists
- list contains DIRECT/BEHAVIORAL records
- but gate card says 0 direct/behavioral and Phase 4 remains blocked

Implementation:

- Audit evidence strength normalization.
- Audit case sensitivity: `DIRECT` vs `direct`.
- Audit enum names: `DIRECT`, `BEHAVIORAL`, `INDIRECT`, etc.
- Audit validated filter.
- Audit phase filter.
- Audit evidence attached to assessment/user/venture ids.
- Gate evaluator and evidence page must count the same records.

Acceptance:

- Same user, same evidence, same count in:
  - Evidence Ledger page
  - Venture State API
  - PhaseGateEvaluator
  - Dashboard blockers
  - Phase 4 unlock message

Tests:

- API test: create 2 Phase 3 validated evidence items, one DIRECT, one BEHAVIORAL. Phase 3 becomes `VALIDATED_COMPLETE`.
- Playwright test: add/validate evidence from UI, refresh, Phase 4 unlocks.
- Regression test: AI research + desk research only does not unlock.

## 9. Sprint S2 - Honest Action Lifecycle

Priority: P0

Goal:

The platform must prove the CEO-doc loop:

VentureState -> proposed action -> user approval -> execution/manual guidance -> outcome -> evidence/state update -> next action.

### S2-1. Centralize UserAction transitions

All status changes must go through `UserActionService`.

Allowed statuses:

- `PROPOSED`
- `APPROVED`
- `EXECUTING`
- `EXECUTED`
- `OUTCOME_RECORDED`
- `FAILED`
- `CANCELLED`
- `STALE`
- `CONNECTION_REQUIRED`
- `MANUAL_SEND_REQUIRED`
- `DRAFT_ONLY`

Forbidden:

- routes directly mutating action status
- double execution
- approval of stale actions
- outcome before execution unless explicit manual mode
- hidden mock execution in product mode

Every transition must write audit trail:

- action id
- previous status
- next status
- actor
- timestamp
- reason
- source_version
- linked evidence/deliverable/action result ids

Acceptance:

- Invalid transition returns 409 or 422.
- Audit trail exists for every transition.
- Same action cannot execute twice.
- Stale action cannot be approved/executed.

Tests:

- backend/API tests for valid and invalid transitions
- Playwright test for approve -> execute/manual -> outcome

### S2-2. Fix `sync-from-state` mapping

Problem:

Different `next_required_action` meanings must not collapse into validation outreach.

Action types:

- `SYNC_CANONICAL_ARTIFACT`
- `GENERATE_MISSING_DELIVERABLE`
- `ADD_REQUIRED_EVIDENCE`
- `VALIDATION_OUTREACH`
- `RESOLVE_BLOCKER`
- `CONTINUE_PHASE`
- `PREPARE_PROFESSIONAL_REVIEW`
- `RECORD_EXTERNAL_OUTCOME`
- `REVIEW_STALE_DELIVERABLE`

Mapping rules:

- Missing Founder Readiness Profile -> `GENERATE_MISSING_DELIVERABLE`
- Missing Phase 3 evidence -> `ADD_REQUIRED_EVIDENCE` or `VALIDATION_OUTREACH`
- Hard blocker -> `RESOLVE_BLOCKER`
- Stale deliverable -> `REVIEW_STALE_DELIVERABLE`
- Phase draft complete but not validated -> evidence/action depending on phase

Acceptance:

- Action label matches actual problem.
- User does not get mentor/outreach action when the real issue is missing internal artifact.
- Tests cover at least four mappings.

### S2-3. Separate mock, manual, and live execution

Execution modes:

- `MOCK_EXECUTION`: tests/dev only
- `MANUAL_SEND_REQUIRED`: product-safe generated draft for user to send manually
- `LIVE_EXTERNAL_SEND`: real integration sent it
- `DRAFT_ONLY`: generated output only, no send intent
- `CONNECTION_REQUIRED`: cannot execute until connection exists

Implementation:

- Backend must know environment/mode.
- UI must label mode clearly.
- Mock execution must never look like real execution to users.
- If there is no connection, do not claim send happened.

Acceptance:

- No external action can be marked as sent without real connection or explicit user manual confirmation.
- Product UI shows honest status.
- Test mode can still use mock execution, but label is explicit.

### S2-4. Outcome must create evidence/state changes

Outcome types:

- `SENT`
- `REPLIED_POSITIVE`
- `REPLIED_NEGATIVE`
- `NO_RESPONSE`
- `MEETING_BOOKED`
- `INSIGHT_COLLECTED`
- `VALIDATED_ASSUMPTION`
- `INVALIDATED_ASSUMPTION`

Rules:

- `SENT` alone is not validation evidence.
- `NO_RESPONSE` may be weak evidence but not direct validation.
- `INSIGHT_COLLECTED`, `VALIDATED_ASSUMPTION`, `INVALIDATED_ASSUMPTION` can create EvidenceLedgerEntry.
- Evidence created from action must link back to action id.
- VentureState must recompute after outcome.

Acceptance:

- Positive insight creates evidence.
- Invalidation can create blocker or lower confidence.
- VentureState next action changes after outcome.

Tests:

- API test for outcome -> EvidenceLedgerEntry.
- Playwright test for outcome recorded -> dashboard/evidence count changes.

## 10. Sprint S3 - Canonical Onboarding

Priority: P1

Goal:

First 15 minutes must create a canonical venture starting point, not localStorage truth.

### S3-1. Save Initial Venture Orientation Snapshot

Backend endpoint:

```text
POST /api/v1/onboarding/intake
GET /api/v1/onboarding/state
```

Canonical record should include:

- founder context
- venture stage
- problem statement
- target user/customer
- existing evidence
- time/runway/capacity constraints
- biggest risk
- recommended starting phase
- first next responsible action
- what not to do yet

Implementation:

- Store as canonical record/document/deliverable.
- Link to user/assessment/venture.
- Trigger VentureState recompute.
- Dashboard must read onboarding state from backend.
- localStorage may cache UX only, not truth.

Acceptance:

- User completes onboarding.
- Refresh/browser change does not lose onboarding truth.
- VentureState has first next action.
- No-evidence user gets evidence/validation next action, not build/launch advice.

Tests:

- API onboarding test.
- Playwright onboarding refresh test.
- Guard test: onboarding completion not inferred from localStorage only.

## 11. Sprint S4 - Venture Operating System Record Graph

Priority: P1/P2

Goal:

Move from "phase forms and JSON blobs" to canonical venture operating records.

Do not build a massive UI first.

Build records and APIs.

### S4-1. Add minimal VOS records

Create or complete canonical records:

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

Every record must include:

- id
- user id
- assessment/venture id
- phase id when relevant
- source type
- source id
- status
- created_at
- updated_at
- source_version

Do not duplicate Evidence Ledger.

Link to `EvidenceLedgerEntry` where evidence exists.

### S4-2. Add VentureOperatingRecordService

Service must answer:

- What assumptions are untested?
- What evidence supports the idea?
- What contacts/outreach are active?
- What tasks are open?
- What documents are draft/approved/stale/external-ready?
- What decisions are open?
- What risks are unresolved?
- What changed recently?

Acceptance:

- One API endpoint returns compact operating record summary.
- Mind Map, Value Zone, Dashboard, and Action Center can eventually consume same summary.

### S4-3. Link actions to VOS records

Action outcome should create/update:

- OutreachRecord
- TaskRecord
- ContactRecord if applicable
- EvidenceLedgerEntry if insight exists
- DecisionRecord if a validation/invalidation decision happens
- DocumentRecord if artifact/draft is generated

Acceptance:

- Action is not isolated.
- User can trace action -> outcome -> evidence -> VentureState change.

## 12. Sprint S5 - Mind Map And Value Zone Canonical Contract

Priority: P1

Goal:

Mind Map and Value Zone must not be decorative pages.

They must be visual operating surfaces over canonical state.

### S5-1. Mind Map expected behavior

Mind Map should show:

- venture core
- founder constraints
- problem/customer segment
- assumptions
- evidence items
- risks/blockers
- phase gates
- deliverables
- actions
- decisions
- dependencies
- stale/change impact edges

Node types:

- `VENTURE`
- `PHASE`
- `ASSUMPTION`
- `EVIDENCE`
- `RISK`
- `BLOCKER`
- `DELIVERABLE`
- `ACTION`
- `DECISION`
- `METRIC`

Edge types:

- `SUPPORTS`
- `CONTRADICTS`
- `DEPENDS_ON`
- `UNLOCKS`
- `BLOCKS`
- `GENERATED_FROM`
- `STALE_BECAUSE`
- `NEXT_ACTION_FOR`

Acceptance:

- No hardcoded ecosystem story.
- Empty state is honest.
- Adding evidence changes graph.
- Recording outcome changes graph.
- Stale deliverable creates visible stale/change-impact relation.

Tests:

- API test for graph nodes/edges from seeded canonical data.
- Playwright test: evidence addition changes Mind Map.

### S5-2. Value Zone expected behavior

Value Zone should answer:

- Where is value currently strong?
- Where is value weak?
- Which segment/problem/evidence supports it?
- What is assumed?
- What is blocked?
- What should the founder do next to increase value?

Inputs:

- VentureState
- EvidenceLedger
- assumptions
- problem/customer records
- business model records
- action outcomes
- deliverables

Outputs:

- value score by area
- evidence-backed strengths
- unsupported assumptions
- blockers
- next value-improving action

Acceptance:

- Value Zone cannot contradict VentureState.
- Draft phases do not activate validated value claims.
- AI text must be labeled as interpretation, not truth.

Tests:

- Phase 3 draft with no direct evidence -> weak/blocked value.
- Phase 3 validated evidence -> value confidence improves.

## 13. Sprint S6 - Deliverables And External Readiness

Priority: P1/P2

Goal:

CEO doc requires real deliverables, not just dashboard cards.

### S6-1. Unified deliverable registry

Every deliverable must have:

- id
- phase id
- type
- title
- canonical payload
- source ids
- evidence ids
- status
- approved_at
- stale_reason
- source_version
- external_ready boolean

Statuses:

- `INTERNAL`
- `DRAFT`
- `APPROVED`
- `EXTERNAL_READY`
- `BLOCKED`
- `STALE`

Rules:

- `DRAFT_COMPLETE` phase output cannot be `EXTERNAL_READY`.
- AI-generated output starts as draft.
- User approval is required for approved/external-ready states.
- Evidence/version changes can make deliverable stale.

Acceptance:

- `/api/v1/deliverables` returns canonical deliverables.
- Dashboard, Mind Map, Value Zone, Action Center reference same deliverable ids.

### S6-2. First export-ready deliverable

Pick one first:

- Initial Venture Orientation Snapshot
- Market Validity Report

Required document sections:

- known facts
- assumptions
- evidence summary
- evidence quality
- blockers
- current phase status
- next responsible action
- what not to do yet

Acceptance:

- Can be viewed in UI.
- Can be approved.
- Cannot become external-ready while blockers/evidence gaps exist.

## 14. Sprint S7 - AI Governance

Priority: P1

Goal:

AI must be useful but subordinate to structured truth.

### S7-1. Structured AI input contract

Every AI generation must receive structured context:

- VentureState
- phase gate state
- EvidenceLedger summary
- blockers
- deliverables
- action history
- source_version

AI output must label:

- fact
- assumption
- missing evidence
- recommendation
- draft

AI output must cite:

- evidence ids
- deliverable ids
- action ids
- or "no evidence found"

Acceptance:

- AI cannot validate a phase.
- AI cannot remove blocker.
- AI cannot create evidence without user/action outcome.
- AI output includes source summary.

Tests:

- Missing evidence remains missing after AI recommendation.
- Hard blocker remains hard blocker after AI output.

## 15. Sprint S8 - Full QA And E2E Coverage

Priority: P0 continuing

Goal:

Tests must find the bugs before the user does.

### S8-1. Required Playwright journeys

Create or harden journeys:

1. New user onboarding -> canonical snapshot -> dashboard next action.
2. Phase 1 draft -> validated -> Phase 2 unlock.
3. Phase 3 form 100 percent + zero evidence -> `DRAFT_COMPLETE`, Phase 4 blocked.
4. Add two validated Phase 3 evidence items, at least one DIRECT/BEHAVIORAL -> Phase 3 validated, Phase 4 unlocked.
5. Add only AI/desk research evidence -> Phase 4 still blocked.
6. Value Zone updates after evidence validation.
7. Mind Map updates after evidence/action outcome.
8. Action Center syncs next action from VentureState.
9. Approve action -> execute/manual -> record outcome -> evidence/state updates.
10. Stale deliverable appears after upstream change.
11. No product page uses raw AssessmentContext completion as truth.

### S8-2. Visual QA

Visual tests must cover:

- Landing page desktop/mobile
- Dashboard desktop/mobile
- Evidence Ledger
- Phase picker/sidebar
- Value Zone
- Mind Map
- Action Center
- blocked state
- draft complete state
- validated complete state
- stale state

Rules:

- Do not only screenshot landing page.
- Assert key text/status exists.
- Assert no obvious blank areas after load.
- Assert no console errors.
- Assert no failed API calls except explicitly allowed test endpoints.

### S8-3. API contract tests

Add backend/API tests for:

- Evidence Ledger create/validate/list
- PhaseGateEvaluator rules
- VentureState recompute
- Action lifecycle transitions
- Action outcome -> evidence
- Onboarding -> VentureState
- Deliverables stale detection
- Mind Map graph from canonical data
- Value Zone from canonical data

Acceptance:

- Full test run is green in Docker.
- Test report artifacts are not confused with source changes.
- Stale tests are updated when product copy/contract changes.

## 16. Sprint S9 - Legacy Cleanup

Priority: P1

Goal:

Remove or quarantine old app surfaces.

Search and resolve:

```powershell
rg -n "mock|sample|demo|placeholder|fallback|static|hardcoded" changepreneurship-backend changepreneurship-enhanced/src
rg -n "localStorage|sessionStorage" changepreneurship-enhanced/src
rg -n "/assessment/phases|/progress/next-action|/phase1/report|/user/runway" changepreneurship-enhanced/src changepreneurship-backend/src
```

Allowed:

- explicit test fixtures
- explicit demo pages not linked in product nav
- safe fallback with visible label

Forbidden:

- product page showing fake data as real
- mock external action as sent
- hardcoded venture insights
- missing endpoint calls from active UI

Acceptance:

- Active nav pages use real backend or honest empty state.
- No active product page silently falls back to fake data.
- Console/network noise is reduced.

## 17. Definition Of Done For Claude Pass

Do not mark work complete until:

1. Code implements the task.
2. Tests cover the behavior.
3. Docker verification ran.
4. Any failed test is explained honestly.
5. No new source of truth was introduced.
6. No new mock data appears in active product UI.
7. User-facing status matches canonical VentureState.
8. This file is updated with completed/remaining items.

## 18. Immediate Priority Order

Do this order.

### P0 - Now

1. Fix evidence counting mismatch that can block Phase 4 despite validated direct/behavioral evidence.
2. Add regression tests for Phase 3 evidence -> Phase 4 unlock.
3. Guard against frontend gates from AssessmentContext/EnhancedAssessmentContext.
4. Normalize statuses across UI: `BLOCKED`, not `LOCKED`; `VALIDATED_COMPLETE`, not local complete.
5. Fix action lifecycle tests so they are reliable in Docker.

### P1 - Next

6. Centralize UserAction transitions.
7. Separate mock/manual/live execution modes.
8. Fix `sync-from-state` mapping.
9. Save onboarding as canonical venture orientation.
10. Make action outcomes create evidence and recompute VentureState.

### P2 - Then

11. Add Venture Operating System record graph.
12. Harden Mind Map canonical nodes/edges.
13. Harden Value Zone canonical scoring/explanations.
14. Add deliverable registry and first external-ready deliverable.
15. Add AI governance source contracts.

### P3 - Later

16. Benchmark/aggregate learning loop.
17. Causal guidance layer / Venture Compass.
18. Optional assistant/avatar only after canonical guidance works.

## 19. One-Line Product North Star

The system proposes.

The user approves.

The action happens honestly.

The outcome becomes evidence.

Evidence updates Venture State.

Venture State decides what unlocks next.

AI explains the path, but never becomes the source of truth.
