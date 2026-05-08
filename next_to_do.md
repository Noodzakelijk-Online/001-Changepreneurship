# Next To Do: From Early Ecosystem To CEO-Grade Venture OS

Last audit: 2026-05-08  
Branch: `eco-system-wiring`  
Mode: no mock, no parallel truth, no green success without evidence

---

## 0. Current Verdict

The product is no longer only an input-output assessment app.

It is now:

```text
early ecosystem OS backbone + legacy assessment-app leftovers
```

Backend now has real ecosystem primitives:

```text
VentureStateService
EvidenceLedgerEntry
PhaseGateEvaluator
Action Center / UserAction state machine
Deliverable lifecycle fields
ValueZoneService
MindMapService
PhaseInvalidationLog
VentureStateSnapshot
```

But it is not yet the full CEO ecosystem because:

```text
Some FE surfaces still treat DRAFT_COMPLETE as "done enough".
Some dashboard/sidebar/post-journey logic still has legacy completion semantics.
Value Zone activation is still too easy.
Mind Map is a dependency graph foundation, not yet the full living graph.
Legacy value-zone and mind-mapping routes still exist.
Full Playwright suite is not currently trustworthy because global login setup fails.
```

Current product state:

```text
Not static mock.
Not plain questionnaire.
Not full venture ecosystem yet.
Hybrid: ecosystem spine is present, semantic hardening is next.
```

Target CEO loop:

```text
User changes answer/evidence/action outcome
-> VentureState refreshes
-> PhaseGate changes
-> evidence gaps update
-> deliverables become draft/stale/validated
-> Mind Map shows dependency impact
-> Value Zone recalculates fit
-> Action Center proposes next action
-> user approves/completes action
-> outcome creates evidence/audit
-> dashboard explains what changed and why
```

---

## 1. Current Verified State

### 1.1 Confirmed Good

```text
GET  /api/v1/venture/state exists.
POST /api/v1/venture/state/refresh exists.
Evidence API uses EvidenceLedgerEntry.
Phase 3 evidence writes/read/deletes use EvidenceLedgerEntry.
EvidenceAnalysisService reads ledger only.
PhaseGateEvaluator uses ledger/evidence analysis.
ValueZonePage calls /v1/value-zone.
MindMappingPage calls /v1/mind-map.
ValueZoneService reads VentureStateService + EvidenceLedgerEntry.
MindMapService reads VentureStateService + EvidenceLedgerEntry.
Legacy /api/value-zone and /api/mind-mapping are marked as legacy.
Landing page messaging has been updated toward ecosystem positioning.
```

### 1.2 Verified With Tests / Commands

Static guard subset passed:

```text
7 passed:
- ValueZonePage calls /v1/value-zone
- MindMappingPage calls /v1/mind-map
- ValueZonePage does not treat DRAFT_COMPLETE as fully validated
- canonical FE pages do not call legacy /api/value-zone
- canonical FE pages do not call legacy /api/mind-mapping
- ValueZoneService checks VALIDATED_COMPLETE for P3 gate
- ValueZoneService returns evidence_basis_details
```

Direct API smoke with isolated user passed:

```text
/api/v1/value-zone:
  success true
  status NOT_MAPPED
  7 dimensions
  recommended_action START_PHASE_1

/api/v1/mind-map:
  success true
  nodes returned
  edges returned
  recommended_action START_PHASE_1
```

### 1.3 Current QA Problem

Full Mind/Value Playwright suite did not reach actual tests because global setup failed:

```text
global-setup.js waits for sessionStorage token
demo_full login failed / token was never created
```

This is a test harness / seed problem that blocks trust in full E2E.

Do not claim full delivery until:

```text
docker compose --profile e2e run --rm playwright npx playwright test tests/mindmap-valuezone.spec.js --project=chromium
```

actually runs and passes.

---

## 2. Product Law

The app must not become:

```text
static business-plan generator
generic AI advice chatbot
course platform
template site
mocked dashboard
pretty phase checklist
```

It must become:

```text
stateful venture decision system
evidence-based guided execution journey
living venture memory
blocker-aware operating cockpit
deliverable lifecycle engine
approval and audit system
mentor/integration/action bridge
```

Rule:

```text
Draft is not validation.
AI research is not validation.
Form completion is not phase completion.
Evidence is the system currency.
VentureState is the source of truth.
```

---

# S0 - QA Harness First

Priority: P0  
Status: not done  
Reason: if tests cannot run, implementation claims cannot be trusted.

## S0 Tasks

### S0-1 Fix Playwright global setup

Problem:

```text
global-setup.js times out waiting for sessionStorage token.
demo_full login currently fails in current DB.
```

Tasks:

```text
Make demo users deterministic.
Ensure demo_full exists with password DemoFull2024!.
Ensure draft_phase3 exists with password DraftPhase32024!.
Ensure global-setup.js can auth via API if UI login is flaky.
Write /tmp/playwright-token.txt and /tmp/playwright-draft-token.txt reliably.
```

Acceptance:

```text
docker compose --profile e2e run --rm playwright npx playwright test tests/mindmap-valuezone.spec.js --project=chromium
```

starts real tests and does not fail in global setup.

### S0-2 Separate auth setup from public tests

Keep a no-auth config for public pages:

```text
playwright/landing.config.js
```

But full app suites must use reliable auth.

Acceptance:

```text
Landing tests can run without backend auth.
Authenticated suites can run with seeded/API auth.
```

### S0-3 Clean generated report artifacts before commit

Current dirty files may include:

```text
playwright/playwright-report/index.html
playwright/playwright-report/landing/index.html
```

These should not be committed unless intentionally updating reports.

---

# S1 - Truth Purge Completion

Priority: P0  
Status: mostly done, not complete

## Desired End State

Only VentureState decides product state:

```text
phase status
locks
blockers
evidence gaps
stale evidence
deliverable state
next action
operating mode
graduation readiness
```

Allowed AssessmentContext role:

```text
active form answers
draft input state
current assessment UI
autosave
adaptive question flow inside active phase
```

Forbidden AssessmentContext role:

```text
global progress
phase complete/locked
dashboard status
sidebar status
next action
deliverable status
value zone status
mind map status
graduation readiness
```

## S1 Tasks

### S1-1 Audit FE completion semantics

Known risk patterns:

```text
DRAFT_COMPLETE treated as "done"
COMPLETED treated as only validated status
LOCKED used instead of BLOCKED
progress percentage used as product truth
```

Files to review:

```text
changepreneurship-enhanced/src/App.jsx
changepreneurship-enhanced/src/components/dashboard/UnifiedDashboard.jsx
changepreneurship-enhanced/src/components/dashboard/PostJourneyPanel.jsx
changepreneurship-enhanced/src/components/layout/AppSidebar.jsx
changepreneurship-enhanced/src/pages/VentureProfilePage.jsx
changepreneurship-enhanced/src/pages/StrategyEnginePage.jsx
```

Acceptance:

```text
DRAFT_COMPLETE is shown as draft/evidence missing, not as validated.
VALIDATED_COMPLETE is the canonical validated status.
COMPLETED is compat only.
```

### S1-2 Add/keep guard tests

Required guards:

```text
no usePhaseGates import anywhere
no EvidenceItem.query in live backend src
no EvidenceItem import in backend routes/services
no FE gate decision from AssessmentContext
ValueZonePage calls /v1/value-zone
MindMappingPage calls /v1/mind-map
canonical FE pages never call legacy /api/value-zone
canonical FE pages never call legacy /api/mind-mapping
ValueZoneService has no hardcoded market_data
```

Acceptance:

```text
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/guard.spec.js --config=landing.config.js --project=chromium
```

passes.

### S1-3 Remove bad live legacy evidence usage

Target:

```text
EvidenceLedgerEntry is authoritative.
EvidenceItem may exist only for migration/backward compatibility model history.
```

Acceptance:

```text
rg "EvidenceItem.query" changepreneurship-backend/src -> 0
rg "from src.models.venture_record import .*EvidenceItem" changepreneurship-backend/src/routes changepreneurship-backend/src/services -> 0
```

---

# S2 - Phase Gate Semantics

Priority: P0/P1  
Status: partial

## Target Contract

Backend should expose:

```json
{
  "status": "VALIDATED_COMPLETE",
  "compat_status": "COMPLETED",
  "locked": false,
  "validation_missing": []
}
```

Canonical statuses:

```text
NOT_STARTED
IN_PROGRESS
DRAFT_COMPLETE
VALIDATED_COMPLETE
STALE
BLOCKED
```

Compat aliases:

```text
COMPLETED = VALIDATED_COMPLETE
LOCKED = BLOCKED / prerequisite locked
```

## S2 Tasks

### S2-1 Normalize backend gate statuses

Current risk:

```text
Some FE/tests still expect COMPLETED.
Some code says VALIDATED_COMPLETE.
LOCKED/BLOCKED are mixed.
```

Tasks:

```text
Make status canonical.
Keep compat_status for old UI/tests.
Update tests to assert canonical status where appropriate.
```

### S2-2 Harden per-phase rules

Current rough rules exist, but must become CEO-grade.

Required:

```text
P1 readiness/stabilization blockers
P2 clear problem/customer/value proposition and ethical blockers
P3 target segment + competitor + >=2 evidence + >=1 DIRECT/BEHAVIORAL
P4 business pillars only after validated market evidence
P5 concept test output and evidence
P6 adoption/environment readiness
P7 prototype / operating verdict / graduation implications
```

Acceptance:

```text
No phase becomes VALIDATED_COMPLETE only because form progress is 100%.
Each phase returns validation_missing when draft is complete but evidence/content is missing.
```

### S2-3 Add stale gate semantics

If key source evidence/deliverable is stale:

```text
gate.status = STALE
or gate.warning includes stale dependency
```

Do not silently show green.

---

# S3 - Value Zone Completion

Priority: P1  
Status: foundation implemented, not full spec

## Current Good

```text
ValueZonePage calls /v1/value-zone.
ValueZoneService reads VentureStateService.
ValueZoneService reads EvidenceLedgerEntry.
DRAFT_COMPLETE alone does not produce ACTIVE_VALIDATED.
Phase 3 must be VALIDATED_COMPLETE for active validated.
No canonical FE call to legacy /api/value-zone.
```

## Current Gaps

```text
ACTIVE_VALIDATED is still too easy.
Evidence basis currently focuses on DIRECT/BEHAVIORAL only.
Weak founder-market fit does not strongly cap status.
Missing source data can still become neutral-ish confidence in some dimensions.
Full E2E not verified due auth setup failure.
```

## S3 Tasks

### S3-1 Tighten ACTIVE_VALIDATED

ACTIVE_VALIDATED requires all:

```text
P1 done
P2 done
target customer exists
P3 status = VALIDATED_COMPLETE
>=1 DIRECT or BEHAVIORAL evidence
founder_idea_fit_score >= 60
founder_market_fit_score >= 60
market_evidence_score >= 60
no hard blocker
no Phase 7 STOP/PIVOT/PAUSE
no critical stale evidence
```

If direct evidence exists but founder-market fit is weak:

```text
status = MAPPED_UNVALIDATED or CONFLICTED
recommended action = improve market access / mentor / customer access
```

### S3-2 Split evidence basis

Return:

```json
{
  "evidence_basis_details": [],
  "validating_evidence": [],
  "informing_evidence": []
}
```

Rules:

```text
DIRECT and BEHAVIORAL can validate.
AI_RESEARCH, DESK_RESEARCH, INDIRECT can inform.
AI_RESEARCH must never validate.
Stale evidence must be visible.
```

### S3-3 No fake confidence

Audit default scores:

```text
missing profile -> not 50 as if neutral
missing market access -> weak/missing
missing evidence -> 0/UNVALIDATED
```

Acceptance:

```text
Every dimension has source, why, gaps, and no invented confidence.
```

### S3-4 Value Zone tests

Add/pass:

```text
AI_RESEARCH only -> not ACTIVE_VALIDATED
DIRECT evidence + weak founder-market fit -> not ACTIVE_VALIDATED
DIRECT evidence + strong fit + P3 validated -> ACTIVE_VALIDATED
Phase 7 STOP/PIVOT/PAUSE -> CONFLICTED
stale critical evidence -> STALE or warning
```

---

# S4 - Mind Map Completion

Priority: P1  
Status: foundation implemented, not full spec

## Current Good

```text
MindMappingPage calls /v1/mind-map.
MindMapService reads VentureStateService.
MindMapService reads EvidenceLedgerEntry.
Core nodes exist: founder, concept, problem, target customer, value prop, evidence, competitors, assumptions, market verdict, business pillars, blockers.
VALIDATED_BY edges exist for evidence.
Recent changes array exists.
```

## Current Gaps

```text
Missing required node types: DELIVERABLE, ACTION, CHANGE_EVENT.
Missing required edge types: CONTRADICTS, REFRESHES.
Evidence list is capped without explicit product-level truncation metadata.
Impact panel is partial.
No full visual proof yet.
```

## S4 Tasks

### S4-1 Add missing node types

Add:

```text
DELIVERABLE
ACTION
CHANGE_EVENT
```

Sources:

```text
VentureState deliverables
UserAction / Action Center
PhaseInvalidationLog
stale evidence
invalidated deliverables
```

### S4-2 Add missing edge types

Add:

```text
CONTRADICTS
REFRESHES
```

Examples:

```text
changed target customer REFRESHES market verdict
changed target customer REFRESHES business pillars
new contradictory evidence CONTRADICTS assumption
stale evidence REFRESHES market verdict
```

### S4-3 Add truncation metadata

If graph shows only top N evidence/competitors:

```json
{
  "truncated": true,
  "total_evidence_count": 25,
  "shown_evidence_count": 10
}
```

User must not think hidden records do not exist.

### S4-4 Mind Map tests

Add/pass:

```text
no venture -> empty/start state
target customer without direct evidence -> ASSUMED
target customer with direct evidence -> VALIDATED + VALIDATED_BY edge
business pillars blocked -> BLOCKER node and BLOCKS edge
stale evidence -> stale evidence node and recent change
deliverable exists -> DELIVERABLE node
pending action exists -> ACTION node
change log exists -> CHANGE_EVENT node
```

---

# S5 - Impact And Invalidation Layer

Priority: P1  
Status: partial / mostly missing

## Target

When key input changes:

```text
compare old VentureState vs new VentureState
create impact event
write PhaseInvalidationLog
mark affected deliverables stale
update Mind Map recent changes
update dashboard alert
create recommended action
```

Key triggers:

```text
target customer changed
problem changed
value proposition changed
pricing/funding changed
new contradictory evidence
evidence becomes stale
deliverable rejected
action outcome fails
```

Acceptance:

```text
Changing target customer marks Phase 3/4 outputs stale or needing review.
User sees what changed and what is affected.
Action Center proposes the repair action.
```

---

# S6 - Action Center As Execution Spine

Priority: P1  
Status: partial

## Current Good

```text
UserAction model exists.
UserActionService exists.
Action routes exist.
Action Center page exists.
Some action outcomes can create EvidenceLedgerEntry.
Audit trail service exists.
```

## Missing

```text
Action completion does not consistently update all ecosystem surfaces.
Action outcomes are not always evidence/audit linked.
External execution is mostly shell/fail-closed.
Dashboard next action is not guaranteed to equal Action Center truth.
```

## Target Action Object

```text
type
why_now
linked_phase
linked_blocker
linked_evidence_gap
linked_deliverable
risk_level
approval_status
execution_status
expected_outcome
actual_outcome
created_evidence_id
venture_state_before
venture_state_after
audit_trail
```

Acceptance:

```text
Completing action refreshes VentureState.
Completing qualifying action creates evidence.
Rejecting action records reason.
External action cannot execute without approval.
```

---

# S7 - Deliverable Lifecycle And AI Trust

Priority: P1  
Status: partial

## Current Good

```text
deliverable_status fields exist on multiple models.
deliverables routes exist.
VentureProfile shows some deliverable health.
Approve/export routes exist.
```

## Missing

```text
No universal deliverable abstraction.
Not all outputs expose source evidence/answers/actions.
Stale/invalidated status is incomplete.
Exports do not consistently include trust metadata.
AI outputs can still look more final than evidence allows.
```

## Required Trust Metadata

Every generated output must show:

```text
status
version
confidence_score
source_answer_ids
source_evidence_ids
source_action_ids
missing_evidence
assumptions
safe_to_share
stale_at
invalidated_by
approved_at
```

Acceptance:

```text
Weak evidence warning visible.
AI_RESEARCH cannot count as validation.
Stale output cannot be exported as clean validated truth.
Export includes evidence appendix or warning.
```

---

# S8 - Operating Cockpit

Priority: P1  
Status: partial

## Target First Screen

After login, user must immediately know:

```text
where am I?
what is my operating mode?
what blocks me?
what evidence is missing?
what changed?
what is stale?
what is the next required action?
can I move forward?
```

Required panels:

```text
Current Venture State
Operating Mode
Next Required Action
Active Blockers
Evidence Gaps
Stale Evidence
Stale Deliverables
Pending Actions
Phase Gates
Recent Impact Events
Graduation Readiness
```

Rule:

```text
Dashboard may summarize.
Dashboard may not invent state.
Dashboard must read VentureState/Action Center/Deliverables.
```

---

# S9 - Legacy Route Retirement

Priority: P2  
Status: marked legacy, not retired

Legacy routes still registered:

```text
/api/value-zone/*
/api/mind-mapping/*
```

Current stance:

```text
Allowed only for backward compatibility.
Canonical FE must never call them.
Canonical product logic must never depend on Flask session in those routes.
```

Next:

```text
Add deprecation response field/header.
Add guard that new canonical code does not import old validators/tools.
Plan deletion after tests prove no usage.
```

---

# S10 - Full E2E And Visual QA

Priority: P0  
Status: blocked by auth setup

## Required Commands

After fixing seed/auth:

```text
docker compose --profile e2e run --rm playwright npx playwright test --project=chromium
docker compose --profile e2e run --rm playwright npm run test:visual
```

Required targeted suites:

```text
tests/guard.spec.js
tests/smoke.spec.js
tests/data-contract.spec.js
tests/mindmap-valuezone.spec.js
tests/nav-contract.spec.js
tests/visual.spec.js
```

## Acceptance

```text
Full suite green.
No skipped core ecosystem tests.
Visual snapshots updated only for intentional UI changes.
Failures documented with root cause, not ignored.
```

---

# Immediate Claude Delegation

## Claude Task A - Fix Playwright auth/seed

```text
Fix demo_full/draft_phase3 seed.
Fix global-setup.js token creation.
Make mindmap-valuezone.spec.js run actual tests.
```

DoD:

```text
No global setup timeout.
No invalid demo credentials.
```

## Claude Task B - Tighten Value Zone

```text
ACTIVE_VALIDATED requires strong founder-market fit, market evidence score, P3 validated, direct/behavioral evidence, no stale critical evidence, no hard blocker.
Split validating_evidence from informing_evidence.
AI_RESEARCH informs but never validates.
Remove neutral confidence for missing sources.
```

DoD:

```text
Weak fit + direct evidence is not ACTIVE_VALIDATED.
AI_RESEARCH-only never active.
Tests prove both.
```

## Claude Task C - Complete Mind Map Graph

```text
Add DELIVERABLE, ACTION, CHANGE_EVENT nodes.
Add CONTRADICTS and REFRESHES edges.
Add truncation metadata.
Show impact/change events from real logs.
```

DoD:

```text
Mind Map is a real dependency graph, not just summary cards.
```

## Claude Task D - Clean FE status semantics

```text
Audit App.jsx, dashboard, sidebar, PostJourneyPanel, VentureProfilePage.
DRAFT_COMPLETE must display as draft/evidence missing.
VALIDATED_COMPLETE is only true completed phase.
COMPLETED is compat only.
```

DoD:

```text
No UI says venture/phase/output is complete when it is only draft.
```

## Claude Task E - Full QA run

```text
Run full Playwright.
Run visual.
Fix failures.
Do not claim done from focused green only.
```

DoD:

```text
Full suite green or every remaining failure is explicitly unrelated and documented.
```

---

# Final Ecosystem Definition

The app becomes a true CEO-level ecosystem only when this is true:

```text
Every major user-visible claim is traceable to VentureState, EvidenceLedger,
Deliverables, Actions, or explicit user input.

Every blocker has an unlock condition.
Every draft says it is draft.
Every validation has evidence.
Every change shows impact.
Every next step is executable.
```

Until then:

```text
The app is an early venture OS with real backbone.
The next work is semantic hardening, not more decorative UI.
```
