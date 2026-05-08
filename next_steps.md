# Next Steps: From App to Ecosystem

## Core Principle

From this point forward, the platform should be built around this sequence:

```text
Venture State -> Evidence -> Gates -> Actions -> Cockpit -> Deliverables -> Trust -> Commercial
```

The goal is to stop feeling like:

```text
User fills questionnaire -> app generates report
```

and start behaving like:

```text
The system knows where the venture is, what is missing, what is risky, what changed, and what the user must do next.
```

---

## 1. Venture State as the Single Source of Truth

Current problem:

```text
AssessmentContext
EnhancedAssessmentContext
VentureStateContext
/api/assessment/phases
/api/v1/progress/phases
phase reports
local frontend state
```

These still overlap and can disagree.

Target:

```text
/api/v1/venture/state
```

This must become the main authority for:

- current phase
- phase gates
- blockers
- missing evidence
- venture mode
- next required action
- deliverable status
- dashboard state
- sidebar/nav lock state

Implementation:

1. Make `VentureStateService` the backend authority.
2. Make `VentureStateContext` the frontend authority.
3. Keep `AssessmentContext` only for answering the current question, not for deciding lock/unlock state.
4. Every phase submit must save data, recompute venture state, return or refresh state, and update frontend context.
5. Remove frontend heuristics such as "if phase 3 is 100%, unlock phase 4".

Definition of done:

- No local frontend gate logic.
- No page-level lock guessing.
- Dashboard, sidebar, phase picker, phase pages, and Action Center all read the same backend state.
- Playwright covers fresh user, partial user, and completed user gate behavior.

---

## 2. Evidence Ledger as the Currency of the System

Without evidence, the platform is still mostly self-reported input and generated output.

Every evidence item should include:

```text
type
phase
strength
source
collected_at
stale_at
validated_by
changes_decision
linked_assumption
linked_deliverable
```

Target behavior:

```text
User says: "Target customers will pay EUR 50/month"
System asks: "What evidence supports this?"
No proof -> assumption
Interview -> weak/moderate evidence
Pre-order/revenue -> strong evidence
```

Implementation:

1. Make Evidence Ledger visible and usable from relevant phase screens.
2. Link key claims/answers to evidence requirements.
3. Show missing, weak, stale, and contradictory evidence on the dashboard.
4. Make phase reports show which evidence they are based on.
5. Make action outcomes able to create evidence.

Definition of done:

- User can add evidence from UI.
- Evidence affects venture state.
- Evidence gaps are visible on dashboard.
- Playwright adds evidence and verifies state/gate changes.

---

## 3. Evidence-Based Phase Gates

Phase complete must not mean "all fields filled".

Target:

```text
Phase complete = answers complete + required evidence + no hard blocker + backend verdict
```

Recommended statuses:

```text
NOT_STARTED
IN_PROGRESS
DRAFT_COMPLETE
VALIDATED_COMPLETE
BLOCKED
STALE
```

Example Phase 3 gate:

```text
- market segment defined
- competitor landscape completed
- minimum 2 customer/beneficiary evidence items
- at least 1 direct or behavioral signal
- no unresolved contradiction
```

Implementation:

1. Define gate rules per phase.
2. Use `PhaseGateEvaluator` inside `VentureStateService`.
3. Allow draft reports without validated completion.
4. Do not unlock downstream validated state from questionnaire completion alone.

Definition of done:

- Fresh user is blocked.
- Completed demo user is open.
- User with 100% form completion but no evidence is not validated.
- Playwright covers all three cases.

---

## 4. Change Impact Guide

Do not build a generic chatbot first.

Build an event-driven guide that reacts when user input changes venture state.

Example:

```text
Hey, you changed your target segment.
This affects:
- Market Validity Report
- Business Pillars Blueprint
- Customer Acquisition assumptions

Recommended next steps:
- refresh Phase 3 report
- add 2 customer interviews for the new segment
- mark Phase 4 blueprint as stale
```

Implementation:

1. On important answer/evidence/action changes, compare old venture state vs new venture state.
2. Create `PhaseInvalidationLog` entries when downstream work is affected.
3. Surface notifications through a small guide panel and inline warnings.
4. Add "Why?" and "Create action" buttons.

Definition of done:

- Changing a key answer creates an impact event.
- Affected deliverables become `STALE`.
- Frontend shows the user what changed and why.
- Playwright changes an answer and verifies the notification.

---

## 5. Action Center as the Execution Spine

Action Center must be more than a task list.

Every action should include:

```text
why_now
linked_blocker
linked_evidence_gap
expected_outcome
approval_status
cost_or_risk
execution_status
result
created_evidence
audit_trail
```

Implementation:

1. Recommended actions should come from venture state and evidence gaps.
2. Approve/reject/outcome flow must stay clear and tested.
3. Completing an action should be able to create evidence.
4. Completing an action must recompute venture state.
5. Dashboard should show the user's most important action today.

Definition of done:

- User sees recommended action.
- User approves action.
- User completes action.
- Outcome creates evidence.
- Venture state changes.
- Dashboard next action updates.
- Playwright clicks the full flow.

---

## 6. Operating Cockpit

Dashboard must become the main work surface, not a summary page.

It should answer:

```text
Where am I?
What is blocked?
What is the next required action?
What evidence is missing?
What is stale?
What changed?
Can I safely move forward?
```

Required cockpit panels:

1. Current Venture State
2. Next Required Action
3. Active Blockers
4. Evidence Gaps
5. Stale Deliverables
6. Recent Changes
7. Phase Gate Status
8. Recommended Mode

Definition of done:

- All cockpit panels read backend venture state.
- No fake dashboard insight fallback.
- Dashboard is useful even without reading phase reports.
- Playwright verifies all panels.
- Visual tests cover desktop and mobile.

---

## 7. Versioned Deliverables

Every report, blueprint, and result should become a versioned deliverable.

Data shape:

```text
deliverable_id
phase
version
status: DRAFT / VALIDATED / STALE / EXPORTED
source_answers
source_evidence_ids
confidence
created_at
updated_at
invalidated_by
```

Example:

```text
Market Validity Report v2
Status: STALE
Reason: Target segment changed
Required action: add new customer evidence
```

Definition of done:

- Phase 3-7 outputs have version and status.
- Changing important input invalidates downstream deliverables.
- UI clearly shows deliverable status.
- Export is disabled or warning-gated for `DRAFT` and `STALE`.

---

## 8. No-Mock Enforcement

No production path should show fake real-looking data.

Forbidden in production paths:

```text
mock
fake
dummy
sample data presented as real data
placeholder external data
generated mentor pretending to be real
hardcoded dashboard conclusions
```

Allowed only when clearly scoped:

```text
demo user
test fixture
visual mockup on public landing
```

Implementation:

1. Keep and expand Playwright `@guard`.
2. Add source scan guard.
3. Add API response guard for synthetic markers.
4. Add UI fallback guard.
5. External integrations must show "not configured" when unavailable.

Definition of done:

- Guard tests fail if production UI shows fake data.
- Unconfigured integrations fail closed.
- No generated real-looking external data.

---

## 9. Adaptive Journey

Only after state, evidence, and gates are stable.

Priority user types:

```text
Side-hustler with traction
Career switcher
Impact / non-profit founder
Failed founder
Local service builder
Deep-tech / academic
```

Implementation:

1. Store durable `user_type`.
2. Infer user type from onboarding and Phase 1.
3. Route users differently based on type and evidence.
4. Allow phase skipping only with sufficient evidence.
5. Route hard blockers into stabilization tracks.

Definition of done:

- Side-hustler with paying customers does not follow the same path as a beginner.
- Financially unstable user is not pushed into paid venture actions.
- Impact founder sees beneficiary/mission language.
- Playwright covers at least 3 user types.

---

## 10. Post-Journey Operating System

Phase 7 is not the end.

Operating modes:

```text
Continue
Pivot
Pause
Stop
Scale carefully
```

Each mode needs a real workspace.

Example Pivot mode:

```text
- what changes
- which deliverables become invalid
- which evidence remains valid
- what must be tested again
```

Definition of done:

- Phase 7 decision routes to a mode workspace.
- Each mode has actions, blockers, and evidence gaps.
- Pivot reopens relevant phases.
- Stop archives venture and preserves learning.

---

## 11. AI Trust Layer

Every AI output must show metadata.

Required metadata:

```text
confidence
assumptions
source_evidence
missing_evidence
freshness
cost
safe_to_share
professional_review_recommended
```

Definition of done:

- Every generated output shows trust metadata.
- Low-confidence outputs show warning.
- AI-heavy actions show cost before execution.
- Playwright verifies confidence and evidence labels.

---

## 12. Export and Shareable Deliverables

Only after deliverable status and AI trust metadata exist.

Implementation:

```text
PDF export
share link
mentor/investor version
DRAFT watermark
VALIDATED badge
export audit event
```

Definition of done:

- Validated deliverables can be exported.
- Draft/stale deliverables show warnings.
- Export creates audit log event.

---

## 13. Subscription and Credits

Do not build this before core value is real.

Possible plans:

```text
FREE: Phase 1-3 draft journey
STARTER: all phases + limited evidence/actions
PRO: full cockpit + exports + AI insights + integrations
```

Credit-based candidates:

```text
AI-heavy calls
external actions
exports
mentor outreach
```

Definition of done:

- Plan model exists.
- Frontend gating exists.
- Cost estimate exists before paid or AI-heavy action.
- No surprise paid actions.

---

## 14. One Real Integration

Do not build five fake integrations.

Best first candidate:

```text
Calendar / Google Workspace
```

Target flow:

```text
connect account
grant permission
schedule interview / mentor session
session outcome
evidence created
venture state recomputed
audit trail
revoke permission
```

Definition of done:

- Connect -> use -> log -> revoke works.
- Integration result becomes evidence.
- Playwright covers the flow with a mocked external provider.

---

## 15. CEO Metrics and Admin

Minimum events should start earlier, but full admin metrics can come later.

Metrics:

```text
meaningful weekly active users
phase completion funnel
evidence added
blocker compliance
readiness improvement
action completion rate
graduation rate
MRR
```

Definition of done:

- Admin metrics endpoint exists.
- Cohort funnel exists.
- Meaningful action is defined.
- Readiness delta can be measured at 30/60/90 days.

---

## Recommended Implementation Order

```text
1. VentureState as the single source of truth
2. Evidence Ledger as central currency
3. Evidence-based gates
4. Change Impact Guide notifications
5. Action Center execution spine
6. Operating Cockpit
7. Versioned deliverables
8. Expanded no-mock enforcement
9. Adaptive journey
10. Post-journey operating modes
11. AI trust layer
12. Export/share deliverables
13. Subscription/credits
14. One real integration
15. CEO metrics/admin
```

---

## What Not To Do Now

```text
Do not add more decorative pages.
Do not build a generic chatbot first.
Do not expand integrations before one real integration works.
Do not start subscription before core value is real.
Do not polish UI while state/evidence/actions are still inconsistent.
Do not allow frontend-local business conclusions.
```

---

## First Concrete Sprint

Sprint name:

```text
Venture State Authority
```

Scope:

1. Audit every gate/status source in the frontend.
2. Move all phase locks to `VentureStateContext`.
3. Ensure every phase submit refreshes venture state.
4. Make dashboard, sidebar, assessment picker, and phase pages read the same state.
5. Remove local unlock heuristics.
6. Add Playwright regression tests for phase gates.

Acceptance:

```text
Fresh user sees correct locks.
Completed demo user sees all allowed phases.
User with Phase 3 form 100% but no evidence does not get validated completion.
Adding evidence can change gate status.
No frontend component makes business gate decisions without backend venture state.
```

