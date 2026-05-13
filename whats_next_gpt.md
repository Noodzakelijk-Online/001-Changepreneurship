# What Next: From Completed Journey To Valuable Venture Operating Product

## Purpose

This file defines the next implementation steps needed to fix the current post-completion product weakness.

Current problem: when a demo/full user completes all 7 phases, the platform says variations of:

- "All phases validated. Review your AI Insights Report."
- "Continue current phase task."
- "Awaiting Your Decision" with no meaningful decision.
- "Journey Complete" with shallow generic next actions.

That is not enough. Per the CEO FULL document, Changepreneurship must not end as a questionnaire, report generator, or AI advice dashboard. Completion of the 7-phase journey must unlock a richer operating layer: graduation verdict, post-journey mode, concrete next responsible action, 30/60/90-day plan, action proposals, exportable artifacts, and ongoing monitoring/accountability.

The user should never finish a session thinking: "That was interesting, but what do I do now?"

## CEO Document Anchors

Use these principles from `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt` as product law:

- The platform exists to turn uncertainty into structured decisions, evidence, and concrete next actions.
- The platform fails if it only provides insights, reports, summaries, advice, or recommendations without helping the user take the next concrete action.
- The 7 phases are not a questionnaire sequence. Each phase is a decision-and-output stage.
- A phase is complete only when its decision purpose has been fulfilled, not when forms are filled.
- Every phase must produce a concrete deliverable.
- Completion must be based on evidence, readiness, and operational structure, not vanity progress.
- After the core journey, the user is not "done" with the platform. They graduate into a mode: Operations, Growth, Funding, Optimization, Accountability, Monitoring, or New Venture.
- Phase 7 output must include a Business Prototype Test Report, scale readiness score, recommended next mode, and next 90-day action plan.
- AI can support decisions, but it must not replace evidence, deterministic gates, user approval, or traceable action.
- The most valuable proof is that the platform helps a real user take a real-world action with approval and traceability.

## Current Diagnosis

### Problem 1: Final canonical next action is too weak

Current backend behavior:

- `VentureStateService._compute_next_action()` returns `REVIEW_INSIGHTS` when all 7 phases are `VALIDATED_COMPLETE`.
- This message becomes canonical and is repeated by Dashboard, Action Center, Venture Guidance, and other surfaces.

Why this is bad:

- AI Insights is a report, not a next operating step.
- The user paid for guidance, decisions, and execution support, not a final reading assignment.
- The app becomes an "input-output app" at the exact moment it should become an ecosystem.

Desired behavior:

- When all 7 phases are validated, Venture State must return a post-journey operating action, not `REVIEW_INSIGHTS`.
- AI Insights should remain available as supporting context, never the final destination.

### Problem 2: Action Center says "Awaiting Your Decision" but gives no decision

Current UX:

- "Awaiting Your Decision" area can be empty even when the user is post-journey.
- "From Your Venture State" shows low-value "Review AI Insights" guidance.

Why this is bad:

- A completed venture should have more, not less, actionable guidance.
- If there are no pending approvals, the system should propose the next real-world action or check-in, not show a dead empty state.

Desired behavior:

- For completed users, Action Center must show at least one proposed post-journey action.
- If nothing is pending approval, it should show "Proposed next operating action" with approve/edit/reject.

### Problem 3: PostJourneyPanel is shallow and partly generic

Current UX:

- Shows `Journey Complete`.
- Shows `Operations Mode`.
- Shows generic actions like "Systematize delivery pipeline", "Document operating procedures", "Set 90-day operational metrics".
- Some actions link to generic pages or AI Insights.

Why this is bad:

- It does not explain why this mode was chosen.
- It does not show which evidence supports it.
- It does not create a real operating plan.
- It does not give the user a concrete sequence.

Desired behavior:

- PostJourneyPanel should become a "Post-Journey Cockpit".
- It should show verdict, why, evidence, risks, next 30/60/90 days, and proposed actions.

### Problem 4: Founder Operating Matrix lacks meaning for the user

Current UX:

- Matrix dimensions may show numeric levels like 1 or 2.
- There is no clear legend explaining what levels mean.
- Users do not understand what they gain from the matrix.

Why this is bad:

- The matrix is potentially valuable but currently feels cryptic.
- A founder needs to understand how their founder profile changes routing, pacing, warnings, and recommended support.

Desired behavior:

- Matrix must include an explicit legend.
- Each dimension must explain:
  - current status
  - what that means
  - why the system thinks that
  - impact on venture route
  - recommended mitigation/action

### Problem 5: Demo full user does not show the richest value of the ecosystem

Current UX:

- Full demo user has all phases/evidence complete but still receives thin guidance.
- This is the worst possible demo state: it should showcase maximum ecosystem value.

Why this is bad:

- If the most complete user still feels shallow, the product does not feel worth money.
- Investor/user demo should prove that Changepreneurship becomes more valuable as evidence accumulates.

Desired behavior:

- Full demo user should showcase:
  - Business Prototype Test Report
  - graduation verdict
  - operating mode
  - 90-day plan
  - proposed action queue
  - deliverable/export readiness
  - founder matrix explanation
  - evidence-backed rationale
  - next real-world action

---

# Implementation Plan

## P0 — Replace Final `REVIEW_INSIGHTS` With Real Post-Journey Decision

### What is wrong

`VentureStateService` currently treats all phases validated as:

```text
type: REVIEW_INSIGHTS
message: All phases validated. Review your AI Insights Report.
url: /ai-insights
```

This makes the whole ecosystem point to a passive report instead of an operating next step.

### What to change

Create a deterministic post-journey decision layer that runs when all 7 phases are `VALIDATED_COMPLETE`.

Suggested new service:

```text
changepreneurship-backend/src/services/post_journey_decision_service.py
```

Suggested public method:

```python
PostJourneyDecisionService().compute(user_id, state=None) -> dict
```

### Required output shape

```json
{
  "journey_stage": "POST_JOURNEY",
  "graduation_status": "GRADUATED_READY_TO_OPERATE",
  "recommended_mode": "OPERATIONS",
  "mode_label": "Operations Mode",
  "mode_reason": "The venture has validated phases and sufficient prototype evidence, but needs repeatable delivery systems before aggressive growth.",
  "next_responsible_action": {
    "type": "CREATE_90_DAY_OPERATING_PLAN",
    "title": "Approve your 90-day operating plan",
    "why_now": "Your core venture is validated. The next risk is execution drift and operational inconsistency.",
    "expected_effect": "Turns validated strategy into a concrete operating plan with measurable weekly milestones.",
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
  "source_version": {
    "schema_version": "post_journey_decision_v1"
  }
}
```

### Decision logic

Use deterministic priority:

1. If active hard blocker remains: `PAUSED_STABILIZATION_REQUIRED`.
2. If Phase 7 decision is `STOP`: `REJECTED_NOT_VIABLE_CURRENT_FORM`.
3. If Phase 7 decision is `PIVOT`: `PIVOT_REQUIRED`.
4. If Phase 7 decision is `FIX_OPERATIONS`: `GRADUATED_FIX_OPERATIONS_FIRST`.
5. If Phase 7 decision is `SEEK_FUNDING`: `GRADUATED_READY_TO_SEEK_FUNDING`.
6. If Phase 7 decision is `SCALE_CAREFULLY`: `GRADUATED_READY_TO_OPERATE` or `GRADUATED_READY_TO_SCALE_CAREFULLY`.
7. If Phase 7 decision is `REMAIN_STABLE`: `GRADUATED_STABLE_SMALL_VENTURE`.
8. If Phase 7 report is missing despite all gates validated: `POST_JOURNEY_REVIEW_REQUIRED`, with action to regenerate/review Phase 7 report.

Do not infer "funding ready" solely from all phases complete. Funding readiness must require evidence and deliverable readiness.

### Files likely involved

- `changepreneurship-backend/src/services/venture_state_service.py`
- `changepreneurship-backend/src/services/phase7_prototype_service.py`
- `changepreneurship-backend/src/routes/graduation.py`
- `changepreneurship-backend/src/services/venture_guidance_service.py`
- `changepreneurship-backend/src/routes/venture_cockpit.py`

### Acceptance Criteria

- Full validated user never receives canonical `next_required_action.type = REVIEW_INSIGHTS`.
- Full validated user receives `journey_stage = POST_JOURNEY`.
- Full validated user receives a concrete `next_responsible_action` with `requires_approval` when appropriate.
- `AI Insights` appears only as supporting link/report, not as main next action.
- If Phase 7 decision is unavailable, the next action is to regenerate/review Phase 7, not to pretend all is done.

### Definition of Done

- Backend service implemented with unit tests.
- Venture State includes post-journey fields.
- Dashboard and Action Center consume the same canonical post-journey action.
- Playwright E2E verifies full demo user does not see `Review your AI Insights Report` as the main CTA.

---

## P1 — Build Post-Journey Cockpit

### What is wrong

`PostJourneyPanel` is currently a small card with generic mode and generic actions.

### What to change

Create a richer post-journey cockpit section on Dashboard and/or new dedicated page.

Suggested route:

```text
/post-journey
```

Suggested component:

```text
changepreneurship-enhanced/src/pages/PostJourneyCockpitPage.jsx
```

or upgrade:

```text
changepreneurship-enhanced/src/components/dashboard/PostJourneyPanel.jsx
```

### Required sections

1. **Graduation Verdict**
   - status label
   - recommended mode
   - confidence
   - why this verdict was chosen
   - what this verdict does NOT mean

2. **Business Prototype Test Report Summary**
   - traction evidence
   - conversion signals
   - delivery lessons
   - financial reality check
   - founder execution analysis
   - what worked
   - what broke
   - what must change
   - scale readiness score

3. **Next Responsible Action**
   - exactly one primary action
   - why now
   - expected effect
   - what it unlocks
   - what risk it reduces
   - approve/edit/reject buttons when it can become an action

4. **30/60/90-Day Roadmap**
   - day 0-30: stabilize and systematize
   - day 31-60: test growth/funding/operations depending on mode
   - day 61-90: evaluate outcomes and choose next mode
   - each task should have source, owner, evidence needed, and success metric

5. **Readiness Checklist**
   - operations readiness
   - funding readiness
   - growth readiness
   - risk readiness
   - export readiness

6. **Evidence Basis**
   - show which evidence supports the verdict
   - show stale/missing evidence separately
   - never hide weak evidence

7. **External Actions**
   - mentor outreach
   - customer follow-up
   - funding readiness review
   - partner outreach
   - operations documentation
   - weekly check-in

8. **Artifacts Ready To Export**
   - venture snapshot
   - pitch/one-pager
   - business model summary
   - risk register
   - 90-day plan
   - prototype test report

### UX rule

Do not put `AI Insights` as the hero CTA. It can be a secondary card:

```text
Supporting report: AI Insights
Use this to understand the reasoning, not as your next step.
```

### Acceptance Criteria

- Full demo user sees a rich cockpit, not only "Journey Complete".
- Main CTA is an operating action, not `AI Insights`.
- User can understand why the recommended mode exists.
- User can see what to do this week.
- User can see what artifacts are ready or blocked.

### Definition of Done

- Page/component implemented.
- Dashboard links to it.
- Action Center links to it.
- E2E screenshot test confirms visible sections.
- No generic placeholder-only actions remain for full demo user.

---

## P2 — Upgrade Action Center For Post-Journey Users

### What is wrong

Action Center currently shows "Awaiting Your Decision" with empty state after the journey is complete.

### What to change

Action Center must distinguish:

1. Pending approvals.
2. Waiting outcomes.
3. Proposed next actions.
4. Post-journey operating actions.
5. Nothing needed right now.

For a completed user, "nothing needed right now" should almost never appear unless there is a scheduled future check-in.

### Backend logic

Update:

```text
changepreneurship-backend/src/services/venture_guidance_service.py
changepreneurship-backend/src/services/user_action_service.py
changepreneurship-backend/src/routes/actions.py
```

If state says `POST_JOURNEY`, Action Center should be able to create or show a proposed action from post-journey decision.

Example proposed actions:

- `CREATE_90_DAY_OPERATING_PLAN`
- `APPROVE_OPERATING_MODE`
- `GENERATE_EXPORT_PACKAGE`
- `PREPARE_MENTOR_OUTREACH`
- `SCHEDULE_ACCOUNTABILITY_CHECKIN`
- `RECORD_PROTOTYPE_OUTCOME`
- `REVIEW_FUNDING_READINESS`
- `DOCUMENT_OPERATING_PROCEDURES`

### Frontend logic

Update:

```text
changepreneurship-enhanced/src/pages/ActionCenterPage.jsx
changepreneurship-enhanced/src/components/VentureGuidancePanel.jsx
```

If no pending approvals exist but a canonical post-journey next action exists:

- show "Proposed Next Operating Action"
- include approve/edit/reject
- include "why now"
- include "expected effect"

### Acceptance Criteria

- Full demo user never sees an empty "Awaiting Your Decision" without a useful proposed next action.
- If all phases are complete, Action Center shows a post-journey proposal.
- User can approve or reject the proposal.
- Approved proposal enters normal action lifecycle.

### Definition of Done

- Action Center has a non-empty post-journey state.
- Backend action generation is traceable.
- E2E test confirms full demo user sees proposed operating action.

---

## P3 — Founder Operating Matrix Must Explain Itself

### What is wrong

The matrix displays values like `1` and `2` without a legend. Users do not know whether that means good, weak, blocked, ready, or risky.

### What to change

Add a proper explanation layer to the Founder Operating Matrix.

### Backend output improvement

Update:

```text
changepreneurship-backend/src/services/founder_operating_matrix_service.py
```

Each dimension should return:

```json
{
  "level": 2,
  "status_label": "WATCH",
  "meaning": "This area is usable but needs attention before higher-risk moves.",
  "impact_on_route": "Slows scaling and increases need for structured support.",
  "recommended_action": "Create a weekly operating rhythm and reduce non-essential scope.",
  "evidence_basis": ["Phase 1 answer: time capacity", "Founder readiness score"],
  "user_facing_explanation": "You can continue, but this area can become a constraint if the venture gets busier."
}
```

### Required legend

Use consistent labels:

- `1 = STRONG`: can support progress.
- `2 = WATCH`: usable but should be monitored.
- `3 = CONSTRAINT`: affects route or pacing.
- `4 = BLOCKER`: must be addressed before high-risk moves.
- `5 = CRITICAL`: stop/pause or get support before continuing.

If the existing scoring direction differs, rename carefully and migrate display logic so users never have to guess.

### Frontend changes

Update:

```text
changepreneurship-enhanced/src/pages/VentureProfilePage.jsx
```

Add:

- matrix legend
- hover/click explanation per dimension
- "How this affects your route"
- "What to do next"
- evidence basis
- confidence label
- "This is not a personal judgment" copy

### Acceptance Criteria

- No user-facing numeric level appears without label and meaning.
- Each dimension explains impact and next action.
- User can understand what the Founder Operating Matrix is for.
- Overlay type explains routing/safety modifiers in plain language.

### Definition of Done

- Backend includes dimension explanations.
- Frontend renders legend and explanations.
- E2E visual test checks legend exists.
- No unexplained `1`, `2`, `3` matrix statuses visible as standalone output.

---

## P4 — Business Prototype Test Report Must Become A First-Class Artifact

### What is wrong

Phase 7 completion exists, but its output is not presented as the rich final artifact required by the CEO doc.

### What to change

Make Business Prototype Test Report visible and central in post-journey state.

### Backend required fields

Check and upgrade:

```text
changepreneurship-backend/src/services/phase7_prototype_service.py
changepreneurship-backend/src/routes/phase7.py
```

Required report fields:

- prototype_or_pilot_summary
- traction_evidence
- sales_or_customer_response
- operational_lessons
- financial_reality_check
- founder_execution_analysis
- what_worked
- what_broke
- what_must_change
- scale_readiness_score
- recommended_next_mode
- decision
- next_90_day_plan
- evidence_basis
- blockers
- confidence

### Frontend required display

Show report in:

- PostJourneyCockpit
- VentureProfile deliverables
- Graduation page
- Export package

### Acceptance Criteria

- Full demo user can open/read Business Prototype Test Report.
- Report includes specific evidence-backed findings.
- Report does not use generic filler.
- Report drives recommended post-journey mode.

### Definition of Done

- Report endpoint returns full contract.
- UI renders full report summary.
- Export includes report.
- E2E verifies report exists and has required fields.

---

## P5 — Graduation Status Must Be Rich, Not Binary

### What is wrong

Current graduation logic exists but the product still feels like:

```text
7/7 complete -> done -> AI insights
```

### What to change

Graduation status must be multi-state.

### Required statuses

Implement canonical statuses:

- `GRADUATED_READY_TO_OPERATE`
- `GRADUATED_READY_TO_SEEK_FUNDING`
- `GRADUATED_READY_TO_PILOT`
- `GRADUATED_STABLE_SMALL_VENTURE`
- `GRADUATED_FIX_OPERATIONS_FIRST`
- `PAUSED_STABILIZATION_REQUIRED`
- `PAUSED_EVIDENCE_INSUFFICIENT`
- `PIVOT_REQUIRED`
- `REJECTED_NOT_VIABLE_CURRENT_FORM`
- `ARCHIVED_USER_CHOSE_STOP`
- `POST_JOURNEY_REVIEW_REQUIRED`

### Backend logic

Update:

```text
changepreneurship-backend/src/routes/graduation.py
```

Do not use only passed count like `7/10`. Use:

- all phase gates
- Phase 7 decision
- hard blockers
- direct/behavioral evidence
- stale evidence
- deliverable readiness
- founder matrix safety modifiers
- action loop history

### Frontend logic

Update:

```text
changepreneurship-enhanced/src/pages/GraduationPage.jsx
changepreneurship-enhanced/src/components/dashboard/PostJourneyPanel.jsx
```

Show:

- status
- why this status
- what it permits
- what it blocks
- next mode
- next action
- export readiness

### Acceptance Criteria

- Graduation page does not just show checklist count.
- User sees exact state and implications.
- Different Phase 7 decisions produce different modes.

### Definition of Done

- Backend contract documented.
- Frontend handles every status.
- Tests cover at least `READY_TO_OPERATE`, `SEEK_FUNDING`, `FIX_OPERATIONS`, `PIVOT`, `STOP`.

---

## P6 — 30/60/90-Day Roadmap Must Be Generated From State

### What is wrong

Current next actions are generic strings.

### What to change

Create a roadmap generator that uses venture state, report, founder matrix, and action history.

Suggested service:

```text
changepreneurship-backend/src/services/post_journey_roadmap_service.py
```

### Roadmap item shape

```json
{
  "id": "roadmap_30_ops_1",
  "period": "0_30",
  "title": "Document the delivery workflow from lead to fulfilled customer",
  "why": "Phase 7 indicates scale risk from manual delivery complexity.",
  "source": ["phase7_report.operational_lessons", "founder_matrix.routing_modifiers"],
  "success_metric": "Workflow documented and reviewed; no critical missing step.",
  "creates_action_type": "DOCUMENT_OPERATING_PROCEDURES",
  "requires_approval": true,
  "linked_artifacts": ["business_prototype_test_report", "venture_environment"],
  "risk_reduced": "delivery_failure"
}
```

### Mode-specific logic

Operations mode:

- document workflows
- define KPIs
- set check-ins
- identify capacity constraints
- prepare hiring/delegation plan

Funding mode:

- funding readiness review
- pitch package
- investor/grant target list
- mentor review
- financial model check

Growth mode:

- customer acquisition experiments
- retention metric setup
- partner/sales outreach
- pricing tests

Optimization mode:

- margin review
- bottleneck audit
- automation/delegation candidates
- delivery quality checks

Pivot mode:

- preserve learnings
- define new hypothesis
- re-enter Phase 2/3
- customer discovery plan

Pause mode:

- archive state
- set return date
- stabilization tasks
- support/referral actions

### Acceptance Criteria

- Roadmap has concrete tasks, not generic slogans.
- Every roadmap item has source and success metric.
- Roadmap can create Action Center proposed actions.

### Definition of Done

- Backend service created.
- PostJourneyCockpit renders roadmap.
- Action Center can convert roadmap items into actions.
- E2E verifies roadmap sections visible and non-empty.

---

## P7 — Exports Must Reflect Real Operating Readiness

### What is wrong

The user may be told to export, but exports are not clearly tied to readiness or post-journey mode.

### What to change

Create a unified post-journey export package.

### Required export package

Endpoint:

```text
GET /api/v1/post-journey/export-package
```

Package should include:

- venture snapshot
- founder readiness summary
- clarified venture concept
- market validity report
- business pillars blueprint
- concept test result
- personalized venture environment
- business prototype test report
- risk register
- 90-day roadmap
- evidence ledger summary
- graduation verdict
- export readiness warnings

### Readiness labels

Each artifact should be:

- `EXTERNAL_READY`
- `INTERNAL_ONLY`
- `NEEDS_REVIEW`
- `STALE`
- `BLOCKED`

### Acceptance Criteria

- User can see which artifacts can be shared externally.
- Platform never produces investor-ready output if evidence says not ready.
- Export package explains blockers.

### Definition of Done

- Export endpoint implemented.
- UI export panel implemented.
- E2E verifies full demo user has export package and early user has blocked export.

---

## P8 — Dashboard Must Become A Decision Cockpit, Not A Status Board

### What is wrong

Dashboard currently shows completion and cards, but not enough decision logic.

### What to change

For post-journey users, dashboard should prioritize:

1. Current operating mode.
2. One next responsible action.
3. 90-day progress.
4. Risk/watch list.
5. Pending approvals.
6. Recent outcomes.
7. Artifact readiness.

### UX hierarchy

Hero card should say something like:

```text
You have graduated into Operations Mode.
Your next responsible action is to approve a 90-day operating plan.
This reduces delivery risk before growth.
```

Not:

```text
Review your AI Insights Report.
```

### Acceptance Criteria

- Dashboard hero CTA is action-oriented.
- Completion state is shown, but not treated as the end.
- User can understand current mode, next action, and why.

### Definition of Done

- Dashboard uses post-journey state when `journey_stage = POST_JOURNEY`.
- Playwright visual test captures post-journey dashboard.
- No main CTA to `/ai-insights` for full demo user.

---

## P9 — Demo Full User Must Be Upgraded

### What is wrong

Demo full user should be the richest product showcase, but currently exposes weak final-state UX.

### What to change

Update demo data so it includes:

- Phase 7 report with meaningful result
- direct and behavioral evidence
- action history with at least one approved/executed/outcome-recorded action
- deliverables with readiness states
- founder matrix dimension explanations
- 90-day roadmap
- post-journey decision
- at least one proposed next operating action

### Files likely involved

- `changepreneurship-backend/src/services/test_data_generator.py`
- `changepreneurship-backend/src/routes/test_helpers.py`
- Playwright global setup/test helper users

### Acceptance Criteria

- Demo full user dashboard looks like a mature ecosystem state.
- Action Center has meaningful proposed action.
- Venture Profile explains founder matrix.
- PostJourneyCockpit shows real 90-day plan.
- Export package is available with readiness warnings.

### Definition of Done

- Demo full user is suitable for user/investor demo.
- E2E validates demo full user post-journey flow.
- Screenshots are generated for dashboard, action center, venture profile, post-journey cockpit.

---

## P10 — Tests To Add

### Backend unit tests

Add tests for:

- all Phase 7 decisions map to correct graduation/post-journey status
- `REVIEW_INSIGHTS` is never final canonical action for complete users
- roadmap items have source and success metric
- founder matrix dimensions include legend/explanation
- export readiness blocks investor-ready materials when evidence is insufficient

### Playwright E2E tests

Add/extend:

```text
playwright/tests/post-journey.spec.js
playwright/tests/ecosystem-source-of-truth.spec.js
playwright/tests/visual.spec.js
```

Required E2E scenarios:

1. Full demo user:
   - dashboard shows post-journey operating mode
   - main CTA is not AI insights
   - Action Center shows proposed operating action
   - Venture Profile shows Founder Matrix legend
   - PostJourneyCockpit shows 30/60/90 plan

2. Phase 7 STOP user:
   - app shows structured closure/pivot guidance
   - no scale/funding recommendations

3. Phase 7 FIX_OPERATIONS user:
   - app shows optimization/operations repair mode
   - action center proposes operations audit

4. Funding-ready user:
   - app shows funding mode only if evidence/export readiness supports it

5. Early user:
   - app does not show post-journey cockpit
   - app does not show graduation as complete

### Guard tests

Add guards:

- no `REVIEW_INSIGHTS` canonical final action for all-complete users
- no main dashboard CTA to `/ai-insights` when `journey_stage = POST_JOURNEY`
- founder matrix UI must render legend text
- post-journey roadmap must contain `days_0_30`, `days_31_60`, `days_61_90`
- roadmap items must contain `source` and `success_metric`

### Visual tests

Capture:

- post-journey dashboard desktop/mobile
- action center post-journey
- venture profile founder matrix legend
- post-journey cockpit
- export package readiness

### Definition of Done

- Docker Playwright guard passes.
- Post-journey E2E passes.
- Visual screenshots prove the user sees a richer product.
- No mocked/static-only data is used for the post-journey output.

---

# Recommended Build Order

## Step 1: Backend canonical decision

Implement `PostJourneyDecisionService` and replace final `REVIEW_INSIGHTS` in `VentureStateService`.

Why first:

- Everything else should consume the same canonical decision.
- Avoid building another UI layer with separate logic.

## Step 2: Roadmap service

Implement `PostJourneyRoadmapService`.

Why second:

- The 90-day plan is the concrete product value after completion.

## Step 3: Action Center integration

Make Action Center show proposed post-journey actions.

Why third:

- This turns guidance into executable flow.

## Step 4: PostJourneyCockpit UI

Build the richer visual product experience.

Why fourth:

- UI should render real backend contract, not invent local content.

## Step 5: Founder Matrix explanation

Add backend explanations and frontend legend.

Why fifth:

- This fixes user comprehension and makes personalization visible.

## Step 6: Export package

Add post-journey export bundle with readiness labels.

Why sixth:

- Export becomes valuable only after verdict/roadmap/artifacts are coherent.

## Step 7: Demo full user upgrade

Upgrade test/demo data to showcase final product.

Why seventh:

- Demo data should validate the completed product flow.

## Step 8: Full E2E and visual QA

Run Docker Playwright:

```bash
docker compose --profile e2e run --rm playwright npm run test:guard
docker compose --profile e2e run --rm playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/post-journey.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npm run test:visual
```

---

# Product Standard For Completion

The post-journey product is acceptable only when a full user can answer:

- What state is my venture in now?
- What mode am I in?
- Why did the platform choose this mode?
- What evidence supports this?
- What risks still matter?
- What should I do this week?
- What should I do in 30/60/90 days?
- What can I approve for the platform to prepare or execute?
- What documents/artifacts are ready?
- What should I not claim or do yet?
- How does my founder profile affect the route?

If the answer to any of these is unclear, the product is still too shallow.

---

# Anti-Patterns To Avoid

- Do not make AI Insights the final CTA.
- Do not create another local frontend source of truth.
- Do not show generic "next actions" without evidence basis.
- Do not mark a user successful just because 7 forms are complete.
- Do not show founder matrix numbers without meaning.
- Do not hide weak evidence behind positive language.
- Do not generate investor/funding guidance without readiness checks.
- Do not leave Action Center empty for completed users.
- Do not create static demo strings that bypass backend logic.
- Do not let LLM output override deterministic graduation/gate decisions.

---

# Final Target

The target is not:

```text
User completes 7 phases -> reads AI report.
```

The target is:

```text
User completes 7 evidence-based phases -> receives a defensible graduation verdict -> enters a precise operating mode -> gets a concrete next responsible action -> approves/executes real-world steps -> tracks outcomes -> continues improving the venture.
```

That is the difference between an app and an ecosystem.

