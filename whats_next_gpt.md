# whats_next_gpt.md

# Post-Journey Product Fix Spec

## Context

This file is the current implementation spec for fixing the completed-user experience.

The current codebase has started moving from "7-phase assessment app" toward "venture ecosystem", but it is not there yet. Claude has added useful first-pass pieces:

- `PostJourneyDecisionService`
- `PostJourneyRoadmapService`
- `/api/v1/post-journey/*` routes
- `/post-journey` frontend cockpit page
- SideNav route
- some Founder Operating Matrix enrichment

However, the product contract from the CEO document is still not satisfied.

The biggest remaining problem is this:

> A fully validated venture can still be routed toward AI Insights, generic dashboard text, shallow actions, or disconnected post-journey panels instead of one canonical operating decision.

That means the app still feels like an input-output/reporting product at the exact moment it should become an operating ecosystem.

## CEO Product Law

Use `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt` as product law.

The platform must:

- turn uncertainty into structured decisions, evidence, and concrete next actions
- make phase completion depend on decision purpose, evidence, and deliverables, not form progress alone
- produce concrete deliverables from every phase
- use AI only as support, not as the final decision authority
- keep Venture State as the single source of truth
- keep Evidence Ledger as the proof currency
- never end the journey with "read a report"
- graduate the user into an operating mode after Phase 7
- propose real-world actions with user approval and traceability
- make outputs defensible, explainable, and useful enough to justify payment

The final product target is:

```text
User completes 7 evidence-based phases
-> receives a defensible graduation verdict
-> enters a precise operating mode
-> sees why this mode was chosen
-> gets one next responsible action
-> sees a 30/60/90-day roadmap
-> can approve/edit/reject proposed actions
-> can export only readiness-appropriate artifacts
-> keeps operating with monitoring and accountability.
```

The target is not:

```text
User completes 7 phases -> reviews AI Insights.
```

---

# Current Codebase Review Findings

## Finding 1: P0 is not really closed because `REVIEW_INSIGHTS` still survives

### What is wrong

`VentureStateService` delegates to `PostJourneyDecisionService` when all 7 phases are validated, but its error fallback still returns:

```text
type: REVIEW_INSIGHTS
message: All phases validated. Review your AI Insights Report.
url: /ai-insights
```

This means a post-journey service failure sends the whole ecosystem back to the old dead end.

There are also still direct post-journey references to `/ai-insights` in:

- `post_journey_decision_service.py`
- `routes/graduation.py`
- `components/dashboard/PostJourneyPanel.jsx`

### Why this is bad

`AI Insights` is supporting context. It is not an operating action.

If `REVIEW_INSIGHTS` can still become canonical next action for a complete user, the product still fails the CEO doc. A user who finished the whole journey needs an operating decision, not a reading assignment.

### What to change

Remove `REVIEW_INSIGHTS` as a canonical final action for completed users.

AI Insights may remain as:

- secondary report
- supporting reasoning page
- optional "review rationale" link

It must not be:

- dashboard hero CTA
- canonical `next_responsible_action`
- post-journey final destination
- Action Center primary proposal

### How to change it

1. In `VentureStateService`, replace the fallback after `PostJourneyDecisionService` failure with:

```json
{
  "type": "POST_JOURNEY_REVIEW_REQUIRED",
  "title": "Review your post-journey operating decision",
  "message": "All phases are validated, but the platform could not compute your operating mode. Review Phase 7 and regenerate the post-journey decision.",
  "url": "/post-journey",
  "requires_approval": false,
  "source": "VENTURE_STATE_FALLBACK"
}
```

2. In `PostJourneyDecisionService`, replace any post-journey primary URL `/ai-insights` with `/post-journey`, `/graduation`, `/action-center`, or a phase-specific repair route.

3. In `routes/graduation.py`, remove old mode actions that point to `/ai-insights` as next action. Replace them with post-journey action types and `/post-journey`.

4. In `PostJourneyPanel.jsx`, remove AI Insights as a recommended post-journey action. Keep it only as secondary support link if needed.

5. Add a guard test that fails if a complete user gets canonical action `REVIEW_INSIGHTS`.

### What we want to achieve

A full validated user always lands in an operating decision state, even if a downstream service partially fails.

### What we do not want

Do not simply hide the text in frontend. The backend canonical action must be correct.

### Acceptance Criteria

- For a user with all 7 phase gates `VALIDATED_COMPLETE`, `next_responsible_action.type` is never `REVIEW_INSIGHTS`.
- For a post-journey user, dashboard hero CTA never points to `/ai-insights`.
- For a post-journey user, Action Center primary proposal never points to `/ai-insights`.
- `AI Insights` can still exist in navigation and as secondary report.

### Definition of Done

- Backend unit/guard test proves `REVIEW_INSIGHTS` cannot be final canonical action for complete users.
- Playwright test proves full demo user dashboard primary CTA is not AI Insights.
- `rg "REVIEW_INSIGHTS|Review your AI Insights Report"` returns only historical/guard/test references, not live post-journey behavior.

---

# P1 - Make `PostJourneyDecisionService` The Complete Canonical Contract

## What is wrong

`PostJourneyDecisionService` exists, but its output is not yet rich enough to drive the whole ecosystem.

Known gaps:

- output does not consistently include `next_30_60_90`
- decision output and roadmap endpoint are separate but not tied as one canonical contract
- some statuses/actions still route to `/ai-insights`
- logic is too thin around Phase 7 report, deliverable readiness, founder matrix, and risk
- service error fallback still lets old behavior survive elsewhere

## Why this matters

The post-journey decision is the bridge from "assessment complete" to "ecosystem operating mode". If this object is incomplete, every UI surface starts inventing local logic.

That recreates the same multi-source-of-truth problem.

## What to change

Make `PostJourneyDecisionService.compute(user_id, state=None)` return the full canonical post-journey contract.

## Required output shape

```json
{
  "journey_stage": "POST_JOURNEY",
  "graduation_status": "GRADUATED_READY_TO_OPERATE",
  "recommended_mode": "OPERATIONS",
  "mode_label": "Operations Mode",
  "mode_reason": "The venture has validated core assumptions and prototype evidence, but the next risk is repeatable delivery.",
  "confidence": "MEDIUM",
  "what_this_means": "The venture is ready to operate in a structured way before aggressive growth.",
  "what_this_does_not_mean": "This does not mean investor readiness or unlimited scaling readiness.",
  "next_responsible_action": {
    "type": "CREATE_90_DAY_OPERATING_PLAN",
    "title": "Approve your 90-day operating plan",
    "why_now": "The venture has completed the journey; execution drift is now the main risk.",
    "expected_effect": "Turns validated strategy into weekly operating milestones.",
    "url": "/post-journey",
    "priority": 1,
    "requires_approval": true,
    "source": "POST_JOURNEY_DECISION_ENGINE"
  },
  "next_30_60_90": {
    "days_0_30": [],
    "days_31_60": [],
    "days_61_90": []
  },
  "recommended_actions": [],
  "evidence_basis": [],
  "risk_basis": [],
  "deliverable_basis": [],
  "readiness": {
    "operations": "READY",
    "growth": "WATCH",
    "funding": "NEEDS_REVIEW",
    "export": "INTERNAL_ONLY"
  },
  "source_version": {
    "schema_version": "post_journey_decision_v1"
  }
}
```

## Decision logic

Use deterministic priority:

1. If hard founder/venture blocker exists: `PAUSED_STABILIZATION_REQUIRED`.
2. If Phase 7 report is missing despite complete gates: `POST_JOURNEY_REVIEW_REQUIRED`.
3. If Phase 7 decision is `STOP`: `REJECTED_NOT_VIABLE_CURRENT_FORM`.
4. If Phase 7 decision is `PIVOT`: `PIVOT_REQUIRED`.
5. If Phase 7 decision is `FIX_OPERATIONS`: `GRADUATED_FIX_OPERATIONS_FIRST`.
6. If Phase 7 decision is `SEEK_FUNDING`: only use `GRADUATED_READY_TO_SEEK_FUNDING` if export/funding readiness supports it; otherwise use `GRADUATED_FUNDING_PREP_REQUIRED`.
7. If Phase 7 decision is `SCALE_CAREFULLY`: `GRADUATED_READY_TO_SCALE_CAREFULLY` or `GRADUATED_READY_TO_OPERATE`.
8. If Phase 7 decision is `REMAIN_STABLE`: `GRADUATED_STABLE_SMALL_VENTURE`.
9. If evidence is stale or insufficient: `PAUSED_EVIDENCE_REVIEW_REQUIRED`.

## What not to do

- Do not infer funding readiness from "7/7 complete".
- Do not make LLM output override the deterministic status.
- Do not return generic slogans without evidence basis.
- Do not let frontend derive its own post-journey mode.

## Acceptance Criteria

- One complete decision object can power Dashboard, Action Center, Post-Journey Cockpit, Graduation, and Export.
- The decision includes mode, reason, next action, readiness, evidence basis, risk basis, and roadmap.
- Every status has a user-facing explanation.
- Every status has a valid route.

## Definition of Done

- Unit tests cover all Phase 7 decisions.
- No post-journey status uses `/ai-insights` as primary URL.
- Frontend consumes this object instead of local hardcoded mode logic.

---

# P2 - Make The 30/60/90 Roadmap Real And State-Derived

## What is wrong

`PostJourneyRoadmapService` exists, but the current implementation is still too template-like.

Known gap:

- route calls roadmap builder without passing the Phase 7 report
- roadmap personalization expects `phase7_report.result_data`, but the decision service returns a different flattened shape
- items may list sources as strings without actually being derived from those values

## Why this matters

The roadmap is the concrete value after graduation. If it is generic, the product feels shallow and "AI generated".

## What to change

Roadmap generation must receive:

- canonical venture state
- Phase 7 Business Prototype Test Report
- Founder Operating Matrix
- Evidence Ledger summary
- action history/outcomes
- post-journey decision object

## How to change it

1. Add a shared method in `PostJourneyDecisionService` or a helper:

```python
get_phase7_report(user_id) -> dict
```

Return a normalized Phase 7 report shape. Do not return one shape in decision service and require another in roadmap service.

2. In `/api/v1/post-journey/roadmap`, pass the normalized Phase 7 report to `PostJourneyRoadmapService.build(...)`.

3. In `/api/v1/post-journey/decision`, include roadmap by calling the same roadmap service with the same normalized inputs.

4. Every roadmap item must have:

```json
{
  "id": "roadmap_ops_0_30_1",
  "period": "0_30",
  "title": "Document the delivery workflow from lead to fulfilled customer",
  "why": "Phase 7 shows delivery complexity as the next operating risk.",
  "source": [
    {
      "type": "PHASE_7_REPORT",
      "field": "operational_lessons",
      "summary": "Manual delivery steps caused delays during pilot."
    }
  ],
  "success_metric": "Workflow documented and reviewed; no critical missing step.",
  "creates_action_type": "DOCUMENT_OPERATING_PROCEDURES",
  "requires_approval": true,
  "linked_artifacts": ["business_prototype_test_report"],
  "risk_reduced": "delivery_failure"
}
```

## What we want to achieve

The user should believe the roadmap came from their venture, not from a generic startup checklist.

## What not to do

- Do not only attach source labels like `phase7_report.what_broke` if no actual data was read.
- Do not use the same 90-day plan for every completed user.
- Do not create roadmap items without success metrics.

## Acceptance Criteria

- Roadmap has `days_0_30`, `days_31_60`, `days_61_90`.
- Every roadmap item has `source`, `success_metric`, `risk_reduced`, and `creates_action_type`.
- Phase 7 `what_worked`, `what_broke`, `what_must_change`, and `scale_readiness_score` affect roadmap content.
- Different Phase 7 decisions produce different roadmap priorities.

## Definition of Done

- Unit tests verify roadmap changes when Phase 7 decision changes.
- Playwright test verifies full demo user sees specific 30/60/90 roadmap.
- No roadmap item is just a generic label without evidence/source.

---

# P3 - Business Prototype Test Report Must Become A First-Class Artifact

## What is wrong

Phase 7 exists, but the Business Prototype Test Report is not central enough in the post-journey experience.

The CEO doc expects Phase 7 to be the bridge into the next operating mode. Right now, the app can complete all phases while still not showing a rich final business prototype artifact.

## Why this matters

The final user output should feel valuable. A founder should finish with a defensible report that explains what happened in the real world and what they should do next.

## What to change

Upgrade Phase 7 output contract and render it everywhere post-journey decisions are made.

## Required report fields

```json
{
  "artifact_type": "BUSINESS_PROTOTYPE_TEST_REPORT",
  "prototype_or_pilot_summary": "",
  "traction_evidence": [],
  "sales_or_customer_response": [],
  "operational_lessons": [],
  "financial_reality_check": "",
  "founder_execution_analysis": "",
  "what_worked": [],
  "what_broke": [],
  "what_must_change": [],
  "scale_readiness_score": 0,
  "decision": "SCALE_CAREFULLY",
  "recommended_next_mode": "OPERATIONS",
  "next_90_day_plan": [],
  "evidence_basis": [],
  "blockers": [],
  "confidence": "MEDIUM"
}
```

## How to change it

1. Inspect existing `phase7_prototype_service.py` and Phase 7 route.
2. Normalize the report output into the required shape.
3. Store or compute the report from actual Phase 7 answers, evidence, and test results.
4. Expose it in:
   - `/api/v1/post-journey/decision`
   - `/api/v1/post-journey/export-package`
   - PostJourneyCockpit
   - Venture Profile deliverables
   - Graduation page

## What not to do

- Do not invent generic report text in frontend.
- Do not mark "scale ready" without evidence.
- Do not hide weak/negative prototype findings.

## Acceptance Criteria

- Full demo user can read a Business Prototype Test Report.
- Report includes what worked, what broke, what must change.
- Report drives recommended mode and roadmap.
- Report is included in export package with readiness label.

## Definition of Done

- Backend returns full report shape.
- Frontend renders report summary in PostJourneyCockpit.
- Export includes report.
- Tests verify required fields are present and non-empty for demo full user.

---

# P4 - Post-Journey Cockpit Must Be Rich Enough To Feel Like The Product

## What is wrong

`PostJourneyCockpitPage.jsx` exists, but the current product still risks feeling like a thin shell:

- decision card
- generic roadmap
- export button
- not enough explanation of evidence, report, risk, readiness, and next action

## Why this matters

This page is where the user sees whether Changepreneurship is worth money. It must feel like a command center for their venture, not another dashboard card.

## Required cockpit sections

1. Graduation verdict
   - status
   - mode
   - confidence
   - why this mode
   - what this does not mean

2. Business Prototype Test Report
   - summary
   - traction evidence
   - customer/sales response
   - operations lessons
   - financial reality check
   - what worked
   - what broke
   - what must change

3. Next Responsible Action
   - one primary action only
   - why now
   - expected effect
   - what it unlocks
   - risk reduced
   - approve/edit/reject when action can enter Action Center

4. 30/60/90 Roadmap
   - 0-30 days
   - 31-60 days
   - 61-90 days
   - source/evidence visible per item
   - success metric visible per item

5. Readiness panel
   - operations readiness
   - growth readiness
   - funding readiness
   - export readiness
   - blockers

6. Evidence and risk basis
   - direct/behavioral evidence
   - stale evidence
   - weak evidence
   - missing evidence

7. Export readiness
   - what is external-ready
   - what is internal-only
   - what needs review
   - what is blocked

## What not to do

- Do not use AI Insights as main CTA.
- Do not duplicate logic in frontend.
- Do not hide the reason why a mode was chosen.
- Do not show "all good" if readiness is mixed.

## Acceptance Criteria

- A full demo user can answer:
  - what state is my venture in?
  - why?
  - what do I do this week?
  - what should I not do yet?
  - what evidence supports this?
  - what can I export?
- Page works on desktop and mobile.
- No main card tells the user to only review AI Insights.

## Definition of Done

- PostJourneyCockpit renders all required sections.
- It consumes backend post-journey decision/report/roadmap/export contracts.
- Playwright visual test captures the page.

---

# P5 - Action Center Must Propose A Real Post-Journey Action

## What is wrong

For a full user, Action Center can still feel empty or vague:

```text
Awaiting Your Decision
All caught up
Go to Journey Map
```

This is not acceptable after a user completed the whole journey.

## Why this matters

The CEO doc says the platform must help the user take concrete next steps with approval and traceability. Action Center is where the ecosystem becomes active.

## What to change

When `journey_stage = POST_JOURNEY`, Action Center must show one of:

1. Pending user approval.
2. Proposed next operating action.
3. Waiting for outcome from previously approved action.
4. Scheduled accountability check-in.

It should not show a dead empty state unless a future check-in is already scheduled.

## How to change it

1. Map `PostJourneyDecisionService.next_responsible_action` to `UserAction`.
2. If no active action exists for that decision, show it as proposed.
3. Allow approve/edit/reject.
4. On approve, create action with source:

```text
POST_JOURNEY_DECISION_ENGINE
```

5. Preserve action lifecycle:

```text
PROPOSED -> APPROVED -> IN_PROGRESS -> COMPLETED -> OUTCOME_RECORDED
```

## What not to do

- Do not create duplicate actions on every refresh.
- Do not auto-send outreach.
- Do not approve on behalf of user.
- Do not show "all caught up" if a post-journey next responsible action exists.

## Acceptance Criteria

- Full demo user sees proposed operating action.
- User can approve/edit/reject.
- Approved action is persisted.
- Refresh does not duplicate the proposal.

## Definition of Done

- Backend action mapping implemented.
- Frontend Action Center renders post-journey proposal.
- E2E test approves one proposed action and verifies persistence.

---

# P6 - Founder Operating Matrix Must Be Understandable

## What is wrong

Backend now adds fields like `meaning`, `impact_on_route`, and `recommended_action`, but frontend does not fully show them. The user can still see matrix outputs without understanding why they matter.

## Why this matters

Founder Operating Matrix is one of the ways the platform becomes personalized. If it is cryptic, it feels like random scoring.

## What to change

Render the matrix as an explanation tool, not just a score card.

## Required frontend display

For each dimension:

- label
- score/level
- status label
- plain-language meaning
- impact on route
- recommended action
- evidence basis
- confidence

Add global legend:

```text
1 = STRONG: supports progress.
2 = WATCH: usable, monitor closely.
3 = CONSTRAINT: changes route or pacing.
4 = BLOCKER: must be addressed before risky moves.
5 = CRITICAL: pause or get support before continuing.
```

If the existing backend scoring direction differs, normalize display labels so the user-facing meaning is never ambiguous.

## What not to do

- Do not show raw numbers without labels.
- Do not make this sound like a personal judgment.
- Do not hide blockers.

## Acceptance Criteria

- Matrix numbers never appear alone.
- User can read what each score means.
- User can see how founder profile changes route, pacing, warnings, and support style.

## Definition of Done

- Venture Profile renders full matrix explanation.
- E2E/visual test verifies legend and at least one dimension explanation.

---

# P7 - Export Package Must Use Readiness Labels

## What is wrong

`/post-journey/export-package` exists, but it does not yet satisfy the full artifact/readiness contract.

## Why this matters

The platform must not tell a user that something is investor-ready or externally shareable if evidence does not support it.

## What to change

Every export artifact must have a readiness label.

## Required labels

- `EXTERNAL_READY`
- `INTERNAL_ONLY`
- `NEEDS_REVIEW`
- `STALE`
- `BLOCKED`

## Required artifacts

- venture snapshot
- founder readiness summary
- clarified venture concept
- market validity report
- business pillars blueprint
- concept test result
- venture environment
- business prototype test report
- risk register
- 30/60/90 roadmap
- evidence ledger summary
- graduation verdict

## How to change it

1. Export endpoint should gather artifacts from backend source services/state.
2. Compute readiness per artifact based on:
   - phase gate status
   - evidence strength
   - stale evidence
   - blockers
   - founder matrix safety modifiers
3. Return warnings for anything not external-ready.
4. Frontend should show readiness clearly before export/download.

## What not to do

- Do not label all completed artifacts as external-ready.
- Do not hide `INTERNAL_ONLY` or `NEEDS_REVIEW`.
- Do not let funding export bypass readiness.

## Acceptance Criteria

- Full demo user gets export package with readiness labels.
- Early/weak user gets blocked or internal-only labels.
- Funding/investor materials are blocked unless funding readiness is met.

## Definition of Done

- Export endpoint returns readiness labels.
- UI displays labels.
- Tests cover ready and not-ready users.

---

# P8 - Graduation Page Must Use The Same Post-Journey Decision

## What is wrong

`routes/graduation.py` and `GraduationPage.jsx` still appear to have old checklist/pass-count logic and old `/ai-insights` action links.

## Why this matters

Graduation cannot be a separate truth source. If Graduation says one thing and PostJourneyDecisionService says another, users will see contradictions.

## What to change

Graduation backend/page should consume or delegate to `PostJourneyDecisionService`.

## Required behavior

Graduation page shows:

- canonical graduation status
- mode
- reason
- readiness
- blockers
- Phase 7 report summary
- next responsible action
- export readiness

## What not to do

- Do not compute a separate final verdict from local checklist count.
- Do not point final actions to `/ai-insights`.
- Do not say "ready" just because all phases are complete.

## Acceptance Criteria

- Graduation page and PostJourneyCockpit show the same status/mode.
- Graduation page handles STOP/PIVOT/FIX_OPERATIONS/FUNDING/OPERATIONS cases.
- No old AI Insights CTA remains as primary action.

## Definition of Done

- Backend graduation route delegates to post-journey decision where applicable.
- Frontend graduation page renders canonical decision.
- E2E compares dashboard, graduation, post-journey, and action center status consistency.

---

# P9 - Dashboard Must Become A Decision Cockpit

## What is wrong

Dashboard can still show generic cards, duplicate CTAs, and weak "next move" language.

## Why this matters

Dashboard is the first surface after login. It must summarize the current venture operating state, not just completion progress.

## What to change

When `journey_stage = POST_JOURNEY`, dashboard hero should show:

- current operating mode
- canonical next responsible action
- why now
- risk reduced
- readiness flags
- link to Post-Journey Cockpit

## Hero example

```text
You have graduated into Operations Mode.
Next responsible action: Approve your 90-day operating plan.
Why now: Your prototype is validated, but repeatable delivery is the next risk.
```

## What not to do

- Do not show "Continue current phase task" when all phases are complete.
- Do not show duplicate buttons that all route to the same place without meaning.
- Do not show AI Insights as the hero action.

## Acceptance Criteria

- Full user dashboard has one clear next action.
- Dashboard status matches PostJourneyCockpit and Action Center.
- No contradictory state appears across ecosystem pages.

## Definition of Done

- Dashboard consumes Venture State/post-journey decision.
- Playwright checks consistency across Dashboard, Action Center, Venture Map, PostJourneyCockpit, Graduation.

---

# P10 - Demo Full User Must Showcase The Richest State

## What is wrong

The full demo user can still make the app look shallow.

## Why this matters

The full demo user is the best proof of the ecosystem. If that user still sees generic guidance, the product will not sell.

## What to change

Upgrade demo/test data so full user has:

- completed validated gates
- enough direct/behavioral evidence
- Phase 7 Business Prototype Test Report
- post-journey decision
- mode-specific 30/60/90 roadmap
- action history with at least one approved/completed action
- one proposed next operating action
- founder matrix explanations
- export readiness with mixed labels
- evidence-backed risks and warnings

## What not to do

- Do not hardcode fake frontend-only demo text.
- Do not bypass backend services.
- Do not make demo data unrealistically perfect; include meaningful warnings.

## Acceptance Criteria

- Full demo user looks like a mature ecosystem state.
- Screenshots show rich Dashboard, Action Center, PostJourneyCockpit, Venture Profile, Export.
- Data is generated through backend/test data generator, not local frontend mocks.

## Definition of Done

- Demo generation updated.
- E2E full demo user scenario passes.
- Visual tests produce screenshots suitable for product review.

---

# P11 - Tests And Guards Required Before Claiming Done

## What is wrong

Current tests are not enough to prove the product contract. Existing navigation tests are useful but do not guarantee post-journey quality.

## Required backend tests

Add tests for:

- all Phase 7 decisions map to correct post-journey status
- full validated user never gets canonical `REVIEW_INSIGHTS`
- post-journey decision includes roadmap
- roadmap items include source and success metric
- export package includes readiness labels
- founder matrix dimensions include meaning/impact/action
- funding mode requires funding/export readiness

## Required Playwright tests

Add or update:

```text
playwright/tests/post-journey.spec.js
playwright/tests/ecosystem-source-of-truth.spec.js
playwright/tests/visual.spec.js
```

### Scenario 1: full demo user

Verify:

- dashboard shows post-journey operating mode
- primary CTA is not AI Insights
- action center shows proposed operating action
- post-journey cockpit shows Business Prototype Test Report
- roadmap has 0-30, 31-60, 61-90 sections
- founder matrix legend exists
- export package shows readiness labels

### Scenario 2: STOP user

Verify:

- no growth/funding/scale recommendation
- structured stop/closure/pivot guidance appears
- next action is not AI Insights

### Scenario 3: FIX_OPERATIONS user

Verify:

- operations repair/optimization mode appears
- next action is an operations audit or repair action
- roadmap prioritizes operational fixes

### Scenario 4: funding candidate

Verify:

- funding mode appears only when evidence/export readiness supports it
- otherwise funding prep/review is shown

### Scenario 5: early user

Verify:

- no post-journey cockpit as main destination
- no graduation complete state
- no export-ready claim

## Required guard tests

Add static/dynamic guards:

- no `REVIEW_INSIGHTS` canonical final action for complete users
- no dashboard hero CTA to `/ai-insights` for `POST_JOURNEY`
- no raw founder matrix numeric levels without labels
- no roadmap item missing `source`
- no roadmap item missing `success_metric`
- no export artifact missing readiness label

## Required visual tests

Capture:

- post-journey dashboard desktop/mobile
- action center post-journey
- post-journey cockpit
- venture profile founder matrix
- export readiness panel
- graduation page

## Definition of Done

- Backend tests pass.
- Docker Playwright guard passes.
- Full post-journey E2E passes.
- Visual screenshots prove the product is richer than report/dashboard output.

---

# Implementation Order

## Step 1: Kill canonical `REVIEW_INSIGHTS`

Fix all live backend fallbacks and primary post-journey CTAs.

Why first:

This is the main product bug. If it survives, everything else can still regress.

## Step 2: Complete `PostJourneyDecisionService`

Make one canonical contract that includes decision, mode, readiness, next action, evidence/risk/deliverable basis, and roadmap.

Why second:

Every UI and route must consume one truth.

## Step 3: Normalize Phase 7 Business Prototype Test Report

Make Phase 7 report the actual final artifact that drives the mode.

Why third:

Without it, roadmap and decision remain generic.

## Step 4: Make roadmap state-derived

Pass normalized Phase 7 report and state into roadmap service.

Why fourth:

The user needs concrete 30/60/90 guidance based on their venture.

## Step 5: Wire Action Center

Convert next responsible action into proposed action lifecycle.

Why fifth:

This turns guidance into execution.

## Step 6: Upgrade PostJourneyCockpit, Dashboard, Graduation

Render the same canonical decision everywhere.

Why sixth:

Frontend should display truth, not invent truth.

## Step 7: Finish Founder Matrix explanation

Render meaning, impact, action, evidence basis, and legend.

Why seventh:

This makes personalization understandable.

## Step 8: Finish export readiness

Add artifact readiness labels and warnings.

Why eighth:

Export should be valuable but safe.

## Step 9: Upgrade demo full user

Make full demo user showcase the full ecosystem.

Why ninth:

Demo data should prove the product.

## Step 10: Add tests and run full QA

Do not mark complete without tests.

Suggested commands:

```bash
python -m pytest
npm run build
docker compose --profile e2e run --rm playwright npm run test:guard
docker compose --profile e2e run --rm playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/post-journey.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npm run test:visual
```

---

# Final Product Acceptance

The work is done only when a full user can clearly answer:

- What is my venture state now?
- What operating mode am I in?
- Why did the platform choose this mode?
- What evidence supports it?
- What risks remain?
- What should I do this week?
- What should I do in the next 30/60/90 days?
- What can I approve for the platform to prepare or track?
- What artifacts are ready?
- What should I not claim or do yet?
- How does my founder profile affect the route?

If any answer is unclear, the post-journey product is still too shallow.

---

# Anti-Patterns

Do not:

- make AI Insights the final CTA
- create another frontend source of truth
- show generic actions without evidence basis
- mark a venture successful just because 7 phases are complete
- show Founder Matrix numbers without meaning
- hide weak evidence behind positive language
- recommend funding without readiness checks
- leave Action Center empty for complete users
- hardcode fake frontend demo content
- let LLM text override deterministic gates or decisions
- claim "done" without backend, E2E, and visual tests

