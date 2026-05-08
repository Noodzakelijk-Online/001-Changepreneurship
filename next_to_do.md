# Next To Do: Changepreneurship Ecosystem Hardening

Last audit: 2026-05-08
Branch: `eco-system-wiring`

## Current Verdict

```text
Current product is no longer only an input-output assessment app.
Current product is an early ecosystem / venture operating-system skeleton.
Current product is not yet the full CEO ecosystem.
```

The app now has real ecosystem backbone:

```text
Venture State
Evidence Ledger
Evidence-based Phase Gates
Action Center
Recommended Actions
Deliverable Lifecycle
Venture Profile
Operating Mode
Graduation
Mentor integration shell
Dashboard/Cockpit wiring
```

But legacy assessment-app logic is still alive:

```text
AssessmentContext still influences app state in places.
EnhancedAssessmentContext still exists.
/assessment/phases still exists and is still referenced.
Some pages still read assessmentData directly.
Some imports still point to legacy evidence paths.
Full Playwright suite is not green.
```

So the product is currently:

```text
early ecosystem OS + legacy assessment app leftovers
```

Target state:

```text
VentureState -> EvidenceLedger -> PhaseGates -> Actions -> Cockpit -> Deliverables -> Trust -> Integrations
```

---

## Non-Negotiable Product Direction

From the CEO document, Changepreneurship must not become:

```text
generic AI chatbot
static business plan generator
course platform
public community/feed
plain dashboard
template/document generator
mocked advice website
```

It must become:

```text
personalized venture decision-and-execution system
evidence-based guided journey
stateful venture memory
phase gates with blockers
approved action layer
deliverable lifecycle
mentor/support/integration bridge
audit trail
real-world execution support
```

CEO chain:

```text
input -> state -> decision -> evidence -> action -> approval -> execution -> outcome -> updated state
```

Current app only partially completes this chain.

---

## Current Runtime / QA Status

Latest known full Playwright result:

```text
33 passed
19 failed
```

Focused S0/S1 ecosystem checks were green in the last successful Docker run:

```text
@state
@evidence
@gates
@s1-gates
@actions-e6
@p1-cockpit
```

But focused green is not enough.

Required DoD:

```text
Full 50+ Playwright suite green.
Full visual tests either green or intentionally updated.
No hidden mock/static data in runtime paths.
No legacy state source for gate decisions.
No legacy evidence source for gate decisions.
```

Fresh 2026-05-08 note:

```text
Docker was not available during one fresh sanity run:
failed to connect to dockerDesktopLinuxEngine
```

When Docker is available again, full suite must be rerun before claiming delivery.

---

# S0 - Truth Purge

Priority: P0/P1
Status: approximately 70 percent done
Goal: remove parallel truth sources.

## S0 Desired End State

Only these endpoints decide platform state:

```text
GET  /api/v1/venture/state
POST /api/v1/venture/state/refresh
```

Only this frontend context decides phase/product state:

```text
VentureStateContext
useVentureState()
```

Allowed use of assessment contexts:

```text
active form answers
current question UI state
temporary section progress inside active phase
answer editing
autosave
```

Forbidden use of assessment contexts:

```text
phase locked/unlocked
phase completed/validated
dashboard status
sidebar status
next action
blockers
operating mode
evidence state
deliverable state
graduation readiness
```

## S0 Current State

Already good:

```text
VentureStateContext exists.
/api/v1/venture/state exists.
/api/v1/venture/state/refresh exists.
Dashboard and sidebar partially use VentureState.
Phase picker partially uses phaseGates from VentureState.
usePhaseGates hook file has been deleted.
VentureStateService computes phase_gates, blockers, evidence summary, deliverables.
```

Still not clean:

```text
AssessmentContext still globally mounted and used widely.
EnhancedAssessmentContext still active in adaptive components.
/assessment/phases still exists and is referenced.
/api/v1/progress/phases still exists as compatibility layer.
phase1.py still has older phase gate concepts.
UserDashboard still reads assessmentData for progress-like views.
StrategyEnginePage / ValueZonePage / MindMappingPage still read assessmentData.
```

## S0 Tasks

### S0-1 EvidenceItem migration script -> EvidenceLedgerEntry

Status:

```text
Partial / mostly present.
```

Evidence:

```text
changepreneurship-backend/migrate_evidence_items.py exists.
EvidenceLedgerEntry model exists.
EvidenceItem legacy model still exists.
```

Need:

```text
Make migration script idempotent.
Document when/how it runs.
Ensure production boot does not depend on old EvidenceItem.
Add migration verification command.
```

Acceptance:

```text
Can migrate old EvidenceItem rows into EvidenceLedgerEntry without duplicates.
After migration, no gate/report/profile logic reads EvidenceItem.
Only migration script may query EvidenceItem.
```

### S0-2 Phase3 GET /phase3/evidence reads ledger only

Status:

```text
Done.
```

Current:

```text
phase3 POST writes EvidenceLedgerEntry.
phase3 GET reads EvidenceLedgerEntry.
phase3 DELETE deletes EvidenceLedgerEntry.
phase3 report reads EvidenceLedgerEntry.
```

Keep:

```text
Do not reintroduce EvidenceItem query in phase3.py.
```

### S0-3 EvidenceAnalysisService -> ledger only, legacy flag

Status:

```text
Mostly done.
```

Current:

```text
EvidenceAnalysisService reads EvidenceLedgerEntry.
Comments say legacy EvidenceItem is no longer read.
```

Need:

```text
Remove misleading legacy comments if stale.
Add explicit LEGACY_EVIDENCE_FALLBACK=false behavior if desired.
Guard test: EvidenceAnalysisService must not import/query EvidenceItem.
```

Acceptance:

```text
rg "EvidenceItem.query" changepreneurship-backend/src -> 0
rg "from src.models.venture_record import .*EvidenceItem" live service paths -> 0
```

### S0-4 PhaseGateEvaluator -> ledger only

Status:

```text
Mostly done.
```

Current:

```text
PhaseGateEvaluator uses EvidenceAnalysisService / EvidenceLedgerEntry for evidence gates.
Phase 3 rule checks EvidenceLedgerEntry.
```

Need:

```text
Remove stale comments that imply both ledger and legacy evidence count.
Add guard test.
```

Acceptance:

```text
PhaseGateEvaluator has no EvidenceItem import.
PhaseGateEvaluator has no EvidenceItem query.
DIRECT ledger evidence can validate required gate.
Legacy EvidenceItem alone cannot validate gate.
```

### S0-5 Guard PW test - no FE gate from AssessmentContext

Status:

```text
Not done.
```

Need new guard test:

```text
Fail if dashboard/sidebar/phase picker gate status is computed from AssessmentContext.
Fail if assessmentData.completed decides locked/unlocked.
Fail if getCompletedPhases/calculateOverallProgress drives product gate status.
```

Suggested implementation:

```text
Scan runtime frontend files.
Allow useAssessment in active assessment form components.
Deny useAssessment in:
  App.jsx phase picker gate logic
  UnifiedDashboard
  AppSidebar
  SideNav
  GlobalPlatformAlerts
  PostJourneyPanel
  VentureProfilePage
  OperatingModePage
  ActionCenterPage
```

Acceptance:

```text
@guard no FE gate from AssessmentContext passes.
```

### S0-6 Guard PW test - no usePhaseGates import anywhere

Status:

```text
Code mostly clean.
Guard not done.
```

Current:

```text
changepreneurship-enhanced/src/hooks/usePhaseGates.js is deleted.
```

Need:

```text
Add guard test that fails on:
usePhaseGates
from "./hooks/usePhaseGates"
from "../hooks/usePhaseGates"
```

Acceptance:

```text
@guard no usePhaseGates passes.
```

### S0-7 EnhancedAssessmentContext audit, neutralize gate reads

Status:

```text
Not done.
```

Current:

```text
EnhancedAssessmentContext still exists.
Adaptive components still import useEnhancedAssessment.
```

Need:

```text
Classify adaptive components as:
  allowed: question ordering, wording, skip logic inside active phase
  denied: phase completion, route unlock, dashboard status, next action

Make EnhancedAssessmentContext unable to decide gate/progression.
If adaptive demo is deprecated, move it fully under _deprecated and exclude from runtime routes.
```

Acceptance:

```text
EnhancedAssessmentContext has zero influence on phase gates.
Adaptive components cannot unlock or complete phases.
```

## S0 Remaining Known Leaks

Fix these explicitly:

```text
changepreneurship-enhanced/src/services/api.js -> getAssessmentPhases()
changepreneurship-enhanced/src/hooks/useAssessmentAPI.js -> /assessment/phases
changepreneurship-enhanced/src/components/dashboard/UserDashboard.jsx -> assessmentData progress
changepreneurship-enhanced/src/pages/ValueZonePage.jsx -> assessmentData
changepreneurship-enhanced/src/pages/StrategyEnginePage.jsx -> assessmentData
changepreneurship-enhanced/src/pages/MindMappingPage.jsx -> assessmentData
changepreneurship-backend/src/routes/phase2.py -> imports EvidenceItem
changepreneurship-backend/src/services/phase3_market_service.py -> imports EvidenceItem
changepreneurship-backend/src/routes/deliverables.py -> bad import src.models.evidence
changepreneurship-backend/src/routes/graduation.py -> bad import src.models.evidence
```

## S0 DoD

```text
EvidenceItem.query = 0 in live backend src.
usePhaseGates = 0 in frontend src.
No gate/progress source from AssessmentContext.
No gate/progress source from EnhancedAssessmentContext.
/assessment/phases not used for product state.
/progress/phases only compatibility proxy or unused by FE.
Full Playwright 50+ tests pass.
```

---

# S1 - Evidence-Based Gates

Priority: P2 High
Status: approximately 60-65 percent done

## S1 Desired End State

Phase state must not mean "questionnaire filled".

Phase state must mean:

```text
required answers
+ required evidence
+ required deliverable
+ no hard blocker
+ backend verdict
```

## S1 Current State

Already good:

```text
PhaseGateEvaluator exists.
PhaseGateEvaluator evaluates phases 1-7.
Phase 3 rule exists.
DRAFT_COMPLETE exists.
COMPLETED is used as validated compatibility alias.
validation_missing array exists on gates.
Focused @s1-gates tests pass when Docker is healthy.
```

Still incomplete:

```text
VALIDATED_COMPLETE is not a runtime status.
BLOCKED is not the gate status; LOCKED is still used.
STALE is not a phase gate status.
COMPLETED is still the main validated status.
FE handles DRAFT_COMPLETE but not full target status model.
Full suite is not green.
```

## S1 Tasks

### S1-1 Add gate statuses

Target statuses:

```text
NOT_STARTED
IN_PROGRESS
DRAFT_COMPLETE
VALIDATED_COMPLETE
STALE
BLOCKED
```

Compatibility:

```text
COMPLETED = alias for VALIDATED_COMPLETE
LOCKED = alias or deprecated old name for BLOCKED/prerequisite locked
```

Current:

```text
DRAFT_COMPLETE exists.
COMPLETED is used instead of VALIDATED_COMPLETE.
LOCKED is used instead of BLOCKED.
STALE exists for deliverables/evidence UI but not as gate state.
```

Decision needed:

```text
Option A: implement full CEO status model now.
Option B: officially keep current compact model:
  COMPLETED
  DRAFT_COMPLETE
  IN_PROGRESS
  NOT_STARTED
  LOCKED

Do not stay ambiguous.
```

Recommended:

```text
Backend should expose:
status: VALIDATED_COMPLETE | DRAFT_COMPLETE | IN_PROGRESS | NOT_STARTED | BLOCKED | STALE
compat_status: COMPLETED | DRAFT_COMPLETE | IN_PROGRESS | NOT_STARTED | LOCKED
```

This avoids breaking old UI while moving to CEO model.

### S1-2 PhaseGateEvaluator per-phase rules P1-P7

Status:

```text
Partially implemented.
```

Current rules:

```text
P1: mostly open/form completion.
P2: mostly open/form completion.
P3: market segment + competitor + >=2 evidence + >=1 DIRECT/BEHAVIORAL.
P4: direct/behavioral evidence requirement.
P5: Phase 4 blueprint approved.
P6: adoption_signal != NONE.
P7: environment approved.
```

Need stronger CEO rules:

```text
P1: readiness blockers and stabilization logic.
P2: problem/customer hypothesis and ethical blocker.
P3: evidence-driven validation.
P4: approved pillars blueprint based on validated market.
P5: actual concept test result with evidence.
P6: operating environment readiness, legal/financial/ops blockers.
P7: prototype/traction/conversion/learning verdict.
```

Acceptance:

```text
Every phase gate has explicit rule function.
Every rule returns validated, missing, blockers, stale flag.
No gate silently opens because form is 100%.
```

### S1-3 Phase 3 gate

Status:

```text
Implemented.
```

Rule:

```text
target segment exists
competitor/alternative exists
>=2 EvidenceLedgerEntry items
>=1 DIRECT or BEHAVIORAL EvidenceLedgerEntry
```

Need:

```text
Make phase-specific evidence count strict if not already.
Ensure old evidence from other phases does not validate Phase 3 by accident.
Add stale evidence case.
```

Acceptance:

```text
100% form + 0 evidence -> DRAFT_COMPLETE
100% form + weak evidence only -> DRAFT_COMPLETE
100% form + direct evidence but no competitor -> DRAFT_COMPLETE
all requirements met -> VALIDATED_COMPLETE / compat COMPLETED
```

### S1-4 FE phaseGates shape update

Status:

```text
Partial.
```

Current:

```text
FE handles COMPLETED.
FE handles DRAFT_COMPLETE.
FE handles LOCKED.
Some FE components know STALE for deliverables, not gates.
```

Need:

```text
Update phase picker.
Update sidebar.
Update dashboard/cockpit.
Update Venture Profile.
Update GlobalPlatformAlerts.
Update PostJourneyPanel.
```

UI rules:

```text
VALIDATED_COMPLETE -> green / can proceed
DRAFT_COMPLETE -> amber / form done, evidence missing
STALE -> orange / was valid, input/evidence changed
BLOCKED -> red / cannot proceed
IN_PROGRESS -> blue/cyan
NOT_STARTED -> neutral
```

Acceptance:

```text
No component assumes COMPLETED is the only done state.
No component treats DRAFT_COMPLETE as fully validated.
No component ignores validation_missing.
```

### S1-5 Playwright: 100% form + 0 evidence

Status:

```text
Implemented and focused test passes.
```

Test:

```text
@s1-gates phase 3 form-only user gets DRAFT_COMPLETE
```

Need:

```text
Keep seed for draft_phase3 stable.
Ensure this test runs in full suite, not only focused suite.
```

### S1-6 Playwright: DIRECT evidence moves gate to validated

Status:

```text
Implemented as COMPLETED alias.
```

Current:

```text
Test expects COMPLETED, not VALIDATED_COMPLETE.
```

Need:

```text
If status model changes, update test:
  status = VALIDATED_COMPLETE
  compat_status = COMPLETED
```

Acceptance:

```text
DIRECT evidence plus all other required conditions validates phase.
Evidence addition refreshes VentureState.
```

## S1 DoD

```text
COMPLETED is only compatibility alias.
Gates are evidence-driven.
DRAFT_COMPLETE cannot unlock as validated.
STALE is represented when evidence/deliverable/input is stale.
BLOCKED or LOCKED semantics are explicit.
Full Playwright suite passes.
```

---

# S2 - Full Test Reliability and QA Discipline

Priority: P0
Status: not done

## Problem

Focused tests pass, full suite still fails.

Latest known full result:

```text
33 passed
19 failed
```

Failure groups:

```text
sidebar nav locator timeouts
auth/session isolation problems
Value Zone contradiction
Evidence Ledger page sometimes not visible in full run
actions/graduation/deliverables endpoint flow failures
visual snapshots out of date
```

## Target

```text
Full suite is the truth.
Focused tests are only diagnostics.
No feature is accepted until full suite is green or failures are documented as intentionally unrelated.
```

## Tasks

1. Stabilize Playwright auth:

```text
Use global setup token consistently.
Do not rely on sessionStorage in API tests.
Reset browser context per test where needed.
Do not let sign-out test poison later tests.
```

2. Stabilize navigation tests:

```text
Ensure sidebar links are accessible by role/name.
Ensure collapsed sidebar still exposes labels or test ids.
Avoid hidden duplicate nav confusing selectors.
```

3. Stabilize visual tests:

```text
Review actual diffs.
If UI intentionally changed, update snapshots.
If UI is broken, fix layout.
```

4. Stabilize API contract tests:

```text
All required demo data seeded.
No endpoint relies on stale session.
No endpoint imports missing modules.
```

## S2 DoD

```text
Full Playwright 50+ tests pass.
Visual tests pass.
No flaky auth/token failures.
No order-dependent failures.
```

---

# S3 - Venture State Only Everywhere

Priority: P0
Depends on: S0

## Problem

Venture State exists but is not the only business truth.

## Target

Every major surface reads:

```text
useVentureState()
```

for:

```text
phase status
locks
blockers
evidence gaps
stale evidence
deliverables
next action
operating mode
graduation readiness
```

## Rewrite Targets

Frontend:

```text
App.jsx
AppSidebar.jsx
SideNav.jsx
UnifiedDashboard.jsx
UserDashboard.jsx
GlobalPlatformAlerts.jsx
PostJourneyPanel.jsx
VentureProfilePage.jsx
OperatingModePage.jsx
ActionCenterPage.jsx
StrategyEnginePage.jsx
ValueZonePage.jsx
MindMappingPage.jsx
```

Backend:

```text
progress.py
phase1.py
assessment.py
progress_dashboard_service.py
venture_state_service.py
```

## Acceptance

```text
AssessmentContext cannot change global phase status.
EnhancedAssessmentContext cannot change global phase status.
/assessment/phases cannot change global phase status.
/progress/phases proxies VentureState or is unused by FE.
```

---

# S4 - Impact and Invalidation Layer

Priority: P1
Status: mostly missing

## Problem

CEO wants the system to explain downstream impact when input changes.

Current app does not reliably say:

```text
You changed target customer.
This affects Market Report, Business Pillars, Concept Test, and next action.
These deliverables are now stale.
Do this next.
```

## Target Flow

```text
user changes key answer/evidence/action outcome
backend compares old VentureState vs new VentureState
ChangeImpactAnalyzer creates event
PhaseInvalidationLog records affected outputs
deliverables/evidence/gates marked STALE when needed
dashboard shows notification
Action Center gets follow-up action
```

## Data Shape

```json
{
  "trigger": "TARGET_SEGMENT_CHANGED",
  "severity": "WARNING",
  "message": "Target segment changed. Phase 3 and Phase 4 outputs may be stale.",
  "affected_deliverables": ["phase_3_report", "phase_4_blueprint"],
  "affected_gates": ["market_research", "business_pillars"],
  "recommended_actions": [
    {"type": "ADD_EVIDENCE", "phase": 3},
    {"type": "REFRESH_DELIVERABLE", "phase": 4}
  ]
}
```

## Acceptance

```text
Changing target customer creates impact event.
Affected deliverable becomes STALE.
Dashboard shows notification.
Action Center can create follow-up action.
VentureState refresh includes impact summary.
```

## Tests

```text
@impact change target segment -> notification visible
@impact changed segment -> Phase 4 deliverable stale
@impact create action from notification
@impact stale deliverable blocks clean export
```

---

# S5 - Action Center as Execution Spine

Priority: P1
Status: partial

## Current Good

```text
/api/v1/actions/pending exists.
/api/v1/actions/recommended exists.
/api/v1/actions/<id>/approve exists.
/api/v1/actions/mentors exists.
Action Center page exists.
Recommended actions read VentureStateSnapshot.
Action outcome can create EvidenceLedgerEntry in some paths.
```

## Still Missing

```text
Actions are not yet full execution units.
Audit trail is partial.
Outcome tracking is partial.
External execution is mostly draft/fail-closed.
Action completion does not consistently update whole ecosystem.
```

## Target Action Model

Every action needs:

```text
id
type
why_now
linked_phase
linked_blocker
linked_evidence_gap
linked_deliverable
risk_level
requires_approval
approval_status
execution_status
expected_outcome
actual_outcome
created_evidence_id
venture_state_before
venture_state_after
audit_trail
```

## Action Types

```text
ADD_EVIDENCE
INTERVIEW_CUSTOMER
VALIDATE_SEGMENT
REFRESH_DELIVERABLE
APPROVE_DELIVERABLE
REVIEW_BLOCKER
FIND_MENTOR
DRAFT_MENTOR_OUTREACH
SCHEDULE_INTERVIEW
CHECK_IN
INTEGRATION_ACTION
```

## Acceptance

```text
Dashboard next action equals Action Center recommendation.
Completing action can create evidence.
Completing action refreshes VentureState.
Rejected action records reason.
Approved external action is never sent without user approval.
```

---

# S6 - Deliverable Lifecycle

Priority: P1
Status: partial

## Current Good

```text
Deliverable models have some status fields.
VentureProfile shows phase deliverables.
Approve/export routes exist.
Deliverable health row exists.
```

## Still Missing

```text
No universal deliverable abstraction.
Not every phase output has consistent version/status/source evidence.
Invalidation is incomplete.
Trust metadata is incomplete.
Export/share is incomplete.
```

## Target Deliverable Schema

```text
id
phase
type
version
status: DRAFT | APPROVED | VALIDATED | STALE | INVALIDATED | EXPORTED
source_answer_ids
source_evidence_ids
source_action_ids
confidence_score
assumptions
missing_evidence
safe_to_share
generated_at
approved_at
stale_at
invalidated_by
export_count
```

## Acceptance

```text
Phase 3-7 outputs expose status and version.
User can approve/reject/revise deliverable.
Input/evidence change can mark downstream deliverable STALE.
Export includes trust/evidence metadata.
VentureProfile shows lifecycle clearly.
```

---

# S7 - AI Trust Layer

Priority: P1
Status: partial

## Problem

CEO is explicit: polished AI output without evidence is dangerous.

## Target

Every generated output shows:

```text
confidence
evidence basis
missing evidence
assumptions
staleness
human review recommendation
safe-to-share status
estimated AI cost
```

## Acceptance

```text
No generated report without trust metadata.
Weak evidence warning is visible.
AI research cannot count as direct validation.
Low-confidence output cannot appear as validated truth.
```

---

# S8 - Operating Cockpit

Priority: P1
Status: partial

## Current Good

```text
UnifiedDashboard exists.
Uses VentureStateContext in important places.
Shows next action, blockers, evidence gaps, deliverables, stale evidence.
```

## Still Missing

```text
Some panels still act like summary/report UI.
Some legacy dashboard components still read AssessmentContext.
Some failed full-suite tests hit dashboard/nav/action center surfaces.
```

## Target First Screen

After login, user should immediately know:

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

## Required Panels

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

---

# S9 - Real Integration Loop

Priority: P2
Status: shell only

## Current

```text
MicroMentor integration shell exists.
Fails closed when not configured.
Mentor draft outreach exists.
No real end-to-end external execution loop yet.
```

## Target First Real Loop

Choose one:

```text
MicroMentor
Google Calendar
Gmail/Workspace
```

Flow:

```text
connect account
prepare action
show risk/permission
user approves
execute or draft
record audit
record outcome
create evidence if outcome qualifies
refresh VentureState
allow revoke/delete
```

## Acceptance

```text
No fake external data.
Unconfigured provider fails closed.
Configured provider has full connect/use/revoke path.
User approval required before external action.
```

---

# S10 - Adaptive Journey Hardening

Priority: P2
Status: partial

## Current

```text
Adaptive contexts and engines exist.
User type detection endpoint exists.
But adaptive logic is not fully tied to VentureState.
```

## Target User Types

```text
career switcher
side-hustler with traction
local service builder
impact / non-profit founder
deep-tech / academic founder
failed founder restarting
digital product / SaaS founder
community / civic initiative builder
```

## Rule

Adaptive journey may change:

```text
language
depth
recommended actions
examples
warnings
route emphasis
```

Adaptive journey must not bypass:

```text
evidence gates
hard blockers
approval checkpoints
real-world validation
```

---

# S11 - Export / Share / External Review

Priority: P2
Status: weak / partial

## Target

```text
PDF export
HTML export
share link
mentor view
investor/funder view
DRAFT watermark
STALE warning
VALIDATED badge
evidence appendix
audit log
```

## Rules

```text
DRAFT -> export allowed with watermark.
STALE -> export warning.
VALIDATED -> clean export.
UNSAFE -> export blocked or requires explicit warning.
```

---

# S12 - Commercial / Credits

Priority: later

Do not prioritize before core ecosystem value is stable.

Target later:

```text
plans
credits
AI cost estimates
export limits
integration action costs
no surprise spend
```

---

# Immediate Delegation Plan For Claude

## Claude Task 1 - Stabilize Full Playwright

Goal:

```text
Full suite green before new features.
```

Tasks:

```text
Fix auth/session isolation.
Fix sidebar locator/nav failures.
Fix Value Zone contradiction.
Fix Evidence Ledger full-run visibility.
Fix actions/graduation/deliverables endpoint failures.
Review/update visual snapshots only if UI is intentionally changed.
```

DoD:

```text
npx playwright test -> 52/52 pass or current full count pass.
```

## Claude Task 2 - Add Truth Purge Guards

Add tests:

```text
@guard no usePhaseGates import
@guard no EvidenceItem.query outside migration
@guard no FE gate from AssessmentContext
@guard no /assessment/phases for product state
@guard no src.models.evidence bad import
```

DoD:

```text
Guard tests fail before cleanup and pass after cleanup.
```

## Claude Task 3 - Clean Evidence Imports

Fix:

```text
changepreneurship-backend/src/routes/deliverables.py
changepreneurship-backend/src/routes/graduation.py
changepreneurship-backend/src/routes/phase2.py
changepreneurship-backend/src/services/phase3_market_service.py
```

Expected:

```text
Use src.models.ecosystem import EvidenceLedgerEntry.
Remove unused EvidenceItem imports.
```

## Claude Task 4 - Decide Status Contract

Implement one clean contract.

Recommended:

```text
status = CEO status
compat_status = old status
```

Example:

```json
{
  "status": "VALIDATED_COMPLETE",
  "compat_status": "COMPLETED",
  "locked": false,
  "validation_missing": []
}
```

DoD:

```text
No ambiguous "COMPLETED means validated except when..." logic.
FE handles CEO statuses.
Old tests use compat_status where needed.
```

## Claude Task 5 - Remove Parallel Truth

Target:

```text
AssessmentContext only handles form data.
EnhancedAssessmentContext only handles adaptive question behavior.
VentureState handles product state.
```

DoD:

```text
Phase picker, dashboard, sidebar, action center, venture profile all use VentureState.
```

---

# Final Definition Of Ecosystem

The app becomes a real CEO-level ecosystem when this loop works end-to-end:

```text
User changes answer/evidence/action outcome
-> VentureState refreshes
-> PhaseGate changes
-> Evidence gaps update
-> Deliverables become stale or validated
-> Action Center proposes next action
-> User approves/completes action
-> Outcome creates evidence/audit
-> Dashboard explains what changed and what to do next
```

Until then:

```text
Not input-output only.
Not full ecosystem.
Early ecosystem OS with hardening still required.
```
