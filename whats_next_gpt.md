# whats_next_gpt.md

# Post-Journey Review — Current State After Claude Tasks

Review date: 2026-05-14  
Reviewer: GPT/Codex  
Scope: review of Claude's implementation against this file, immediate fixes where needed, Docker verification.

Second implementation pass: GPT/Codex implemented the next layer after the Claude review:

- structured roadmap source objects
- roadmap source summaries rendered in the Post-Journey Cockpit
- stronger cockpit section assertions
- export readiness UI assertion
- cross-surface consistency E2E across Dashboard, Post-Journey, Graduation, Action Center, and Venture Map

Third implementation pass: GPT/Codex raised the product-depth bar for the post-journey layer:

- Business Prototype Test Report now renders as a richer cockpit artifact:
  - prototype / pilot summary
  - traction evidence
  - customer response
  - founder execution
  - financial reality check where available
  - what worked / what broke / what must change / operational lessons
  - next 90 days
  - evidence basis
  - blockers where present
- Missing Phase 7 report sections are no longer silently hidden. The UI now states when a section was not captured in the current Phase 7 report.
- Phase 7 report normalizer now reads both old and new field names:
  - `financial_reality` and `financial_reality_check`
  - `founder_analysis` and `founder_execution_analysis`
  - `prototype_summary` and `prototype_or_pilot_summary`
  - direct `traction_evidence` / `sales_or_customer_response` fields
- `seed_demo_full.py` now includes richer Phase 7 demo data for pilot scope, traction evidence, and customer response.
- Venture Profile Founder Operating Matrix now always explains evidence basis per dimension, even when the backend dimension has no dedicated evidence list.
- E2E now verifies Founder Matrix legend, route impact, next action, and evidence explanations.
- Visual suite now verifies Venture Profile Founder Matrix explainability.

Docker verification after third pass:

```text
docker compose exec -T backend pytest tests/test_post_journey.py -q
32 passed

docker compose --profile e2e run --rm playwright npx playwright test tests/post-journey.spec.js --project=chromium
41 passed

docker compose --profile e2e run --rm playwright npx playwright test tests/visual.spec.js --project=chromium
9 passed
```

## Executive Verdict

Claude implemented the core post-journey direction correctly enough that this is no longer just a "complete 7 forms -> read AI Insights" flow.

The app now has:

- canonical `PostJourneyDecisionService`
- richer post-journey decision contract
- normalized Phase 7 Business Prototype Test Report inside the post-journey decision
- 30/60/90 roadmap included in the decision contract
- post-journey export readiness labels
- dashboard/post-journey/graduation surfaces using the same decision direction
- guard tests against `REVIEW_INSIGHTS` as final canonical action
- Playwright scenario coverage for STOP, FIX_OPERATIONS, funding-ready, funding-prep, early user, and full demo user
- Docker-verified post-journey suite

The implementation is directionally correct and materially better than before.

However, the product is not "fully finished ecosystem" yet. The next quality bar is now less about missing wiring and more about product depth, visual quality, and making every artifact feel valuable enough to justify payment.

---

# What Was Implemented

## P0 — Kill canonical `REVIEW_INSIGHTS`

Status: **Implemented and verified**

Evidence:

- `venture_state_service.py` fallback now uses `POST_JOURNEY_REVIEW_REQUIRED`.
- Post-journey next action no longer uses canonical `REVIEW_INSIGHTS`.
- Post-journey decision URLs no longer point primary users to `/ai-insights`.
- `PostJourneyPanel.jsx` quick nav no longer includes AI Insights as a post-journey platform action.
- Guard tests now enforce this.

Docker verification:

```text
tests/post-journey.spec.js: passed
tests/guard.spec.js --grep "Guard-B": passed
```

Acceptance result:

- Complete users no longer end at "Review your AI Insights Report".
- AI Insights may still exist as a secondary report/nav page, which is acceptable.

---

## P1 — `PostJourneyDecisionService` Canonical Contract

Status: **Implemented enough for current milestone**

Current output includes:

- `journey_stage`
- `graduation_status`
- `graduation_label`
- `recommended_mode`
- `mode_label`
- `mode_description`
- `mode_reason`
- `confidence`
- `what_this_means`
- `what_this_does_not_mean`
- `primary_url`
- `phase7_decision`
- `business_prototype_test_report`
- `next_responsible_action`
- `next_30_60_90`
- `evidence_basis`
- `risk_basis`
- `deliverable_basis`
- `readiness`
- `validated_count`
- `source_version`

Decision scenarios covered:

- `STOP` -> `REJECTED_NOT_VIABLE_CURRENT_FORM`
- `PIVOT` -> `PIVOT_REQUIRED`
- `FIX_OPERATIONS` -> `GRADUATED_FIX_OPERATIONS_FIRST`
- `SEEK_FUNDING` with readiness -> `GRADUATED_READY_TO_SEEK_FUNDING`
- `SEEK_FUNDING` with weak evidence/score -> `GRADUATED_FUNDING_PREP_REQUIRED`
- `SCALE_CAREFULLY` -> `GRADUATED_READY_TO_OPERATE`
- `REMAIN_STABLE` -> `GRADUATED_STABLE_SMALL_VENTURE`
- missing Phase 7 report -> `POST_JOURNEY_REVIEW_REQUIRED`
- hard blocker -> `PAUSED_STABILIZATION_REQUIRED`
- incomplete journey -> `IN_PROGRESS`

Fix applied during review:

- Corrected post-journey Playwright Suite H to use the actual Actions API endpoints.
- Accepted `201` from `/actions/sync-from-state` as valid creation response.
- Replaced noncanonical demo action type `BUILD_REFERRAL_PROGRAM` with canonical `RECORD_OUTCOME`.

Remaining weakness:

- Some status text is still generic. The contract exists, but explanations should become more venture-specific over time.

---

## P2 — 30/60/90 Roadmap

Status: **Implemented for structured source contract**

What is good:

- `PostJourneyRoadmapService` exists.
- Decision service embeds roadmap.
- Roadmap endpoint and decision service use normalized Phase 7 report.
- Roadmap changes by mode/status.
- Every roadmap item has:
  - `id`
  - `period`
  - `title`
  - `why`
  - `source`
  - `success_metric`
  - `creates_action_type`
  - `requires_approval`
  - `linked_artifacts`
  - `risk_reduced`
- `source` is now a structured array of objects:
  - `type`
  - `field`
  - `summary`
- Source summaries are derived from Phase 7 report, Evidence Ledger summary, Founder Matrix, deliverables, blockers, phase gates, or Venture State.
- Post-Journey Cockpit renders these summaries under "Evidence source".

What is still weak:

- Some roadmap items are still template-first and then enriched.
- The next quality pass should make titles themselves more personalized, not only `why` and `source`.

Implemented source format:

Roadmap `source` should become structured:

```json
{
  "type": "PHASE_7_REPORT",
  "field": "what_broke",
  "summary": "Manual onboarding required 2-3 hours per new user."
}
```

Acceptance for next pass:

- Already covered: every roadmap item has structured source objects.
- Already covered: tests verify source summaries reference real venture/Phase 7 inputs.
- Next: personalize roadmap item titles and priority ordering more aggressively from state.

---

## P3 — Business Prototype Test Report

Status: **Implemented at contract level, needs richer UI**

What is good:

- Demo full seed now includes rich `PrototypeTestResult.result_data`.
- `PostJourneyDecisionService.get_phase7_report()` normalizes Phase 7 report.
- Decision response includes `business_prototype_test_report`.
- Export package includes Phase 7 report.
- Post-journey tests verify report presence.

Remaining weakness:

- The report is present, but the UI still needs stronger "this is the final valuable artifact" treatment.
- Some fields are normalized from `result_data`, but if real Phase 7 inputs are weaker, report richness may degrade.

Next improvement:

- Make Phase 7 report page/card feel like a serious business artifact:
  - pilot summary
  - traction evidence
  - customer/sales response
  - operations lessons
  - financial reality check
  - founder execution analysis
  - what worked / broke / must change
  - evidence basis
  - recommended next mode

---

## P4 — Post-Journey Cockpit

Status: **Improved, still needs product-grade polish**

What is good:

- `/post-journey` renders for graduated user.
- It consumes backend post-journey decision/report/roadmap/export contracts.
- Docker visual test verifies it renders and is not blank.
- No main path sends user to AI Insights as final output.
- Roadmap items now show "Evidence source" with structured source summaries.
- E2E asserts required cockpit sections:
  - Business Prototype Test Report
  - Next Responsible Action
  - 30/60/90-Day Roadmap
  - Readiness
  - Decision evidence basis
  - Evidence source

Remaining weakness:

- Visual tests are smoke-level, not screenshot-diff/product QA.
- UI still needs richer hierarchy and stronger "operating cockpit" feel.

Next improvement:

- Add screenshot-based visual coverage for desktop/mobile.
- Improve visual hierarchy and artifact presentation so the cockpit feels like a founder operating room, not a collection of cards.

---

## P5 — Action Center Post-Journey Action

Status: **Implemented and fixed**

What is good:

- `/actions/sync-from-state` maps post-journey next responsible action to `UserAction`.
- Full demo user has seeded action history.
- Post-journey Suite H verifies:
  - sync creates or reuses proposed post-journey action
  - pending action exists
  - approve persists `APPROVED`
  - second sync does not duplicate
  - Action Center UI is not empty/dead for graduated user

Fix applied during review:

- Claude's tests incorrectly called nonexistent `GET /api/v1/actions`.
- Fixed tests to use:
  - `GET /api/v1/actions/pending`
  - `GET /api/v1/actions/history?limit=100`
- Fixed sync expected status codes from `[200, 204]` to `[200, 201]`.

Docker result:

```text
tests/post-journey.spec.js: 36 passed
```

After the second implementation pass:

```text
tests/post-journey.spec.js: 40 passed
```

---

## P6 — Founder Operating Matrix

Status: **Previously improved, not deeply re-reviewed in this pass**

Known good direction:

- Backend has fields such as `meaning`, `impact_on_route`, `recommended_action`, evidence basis.
- Venture Profile was previously updated to show matrix explanation and legend.

Remaining risk:

- This pass did not run a dedicated matrix visual assertion beyond existing guard/visual scope.

Next improvement:

- Add Playwright visual/assertion test that confirms:
  - legend is visible
  - numbers are not shown without meaning
  - at least one dimension shows impact and recommended action

---

## P7 — Export Readiness

Status: **Implemented at API level**

What is good:

- `/post-journey/export-package` returns artifacts.
- Artifacts have readiness labels.
- Tests verify readiness labels exist.
- Post-Journey Cockpit export action renders artifact readiness labels after export package is generated.
- E2E verifies the export UI shows readiness labels.

Required labels present:

- `EXTERNAL_READY`
- `INTERNAL_ONLY`
- `NEEDS_REVIEW`
- `STALE`
- `BLOCKED`

Remaining weakness:

- Funding export gating should get an explicit scenario test with weak readiness.
- UI should explain why a label is assigned, not only show the label.

---

## P8 — Graduation Page Uses Canonical Decision

Status: **Partially implemented**

What is good:

- `GraduationPage.jsx` now treats criteria as secondary/collapsible when a post-journey decision exists.
- Old `/mode/continue`, `/mode/pivot` style primary CTAs are removed from the visual test expectations.
- Visual test confirms graduation page shows canonical decision content.
- Cross-surface consistency E2E now includes Graduation and checks it does not resurrect old mode routes or AI Insights final CTA.

Remaining risk:

- Backend `routes/graduation.py` should still be reviewed for old independent verdict logic.
- Graduation should be purely a display surface for canonical post-journey state when journey is complete.

Next improvement:

- Backend `routes/graduation.py` should still be simplified so it delegates more explicitly to post-journey decision instead of carrying legacy checklist logic.

---

## P9 — Dashboard Decision Cockpit

Status: **Improved**

What is good:

- `UnifiedDashboard.jsx` now has `PostJourneyHeroPanel`.
- Dashboard hero delegates to post-journey mode when action source is `POST_JOURNEY_DECISION_ENGINE` or journey stage is `POST_JOURNEY`.
- Visual test confirms dashboard is post-journey-aware.
- Cross-surface consistency test verifies Dashboard shows the same mode and next action as `/api/v1/post-journey/decision`.

Remaining weakness:

- The dashboard is still not a complete "decision cockpit"; it is a better hero panel.
- It needs stronger readiness/risk display directly on the dashboard.

Next improvement:

- Dashboard should show:
  - mode
  - one next responsible action
  - why now
  - risk reduced
  - readiness flags
  - link to Post-Journey Cockpit

---

## P10 — Demo Full User

Status: **Improved**

What is good:

- `seed_demo_full.py` now creates richer Phase 7 report data.
- Demo action history includes:
  - completed/outcome-recorded action
  - approved action
  - proposed action
- Demo full now better showcases ecosystem state.

Fix applied during review:

- Replaced noncanonical `BUILD_REFERRAL_PROGRAM` with `RECORD_OUTCOME`.

Remaining weakness:

- Demo still should include richer mixed export readiness and visible warnings.
- Demo should not look "perfect"; it should show responsible constraints.

---

## P11 — Tests And Guards

Status: **Implemented and fixed**

Backend Docker tests:

```text
docker compose exec -T backend python -m pytest tests/test_post_journey.py -q
32 passed
```

Post-journey Docker E2E:

```text
docker compose --profile e2e run --rm playwright npx playwright test tests/post-journey.spec.js --project=chromium --reporter=list
40 passed
```

Guard Docker subset:

```text
docker compose --profile e2e run --rm playwright npx playwright test tests/guard.spec.js --project=chromium --grep "Guard-B" --reporter=list
22 passed
```

Visual Docker tests:

```text
docker compose --profile e2e run --rm playwright npx playwright test tests/visual.spec.js --project=chromium --reporter=list
8 passed
```

Build:

```text
docker compose build backend frontend
passed
```

---

# Problems Found During Review And Fixed

## Fix 1 — Playwright Suite H used wrong Actions API endpoint

Problem:

- Tests called `GET /api/v1/actions` and `GET /api/v1/actions?status=PROPOSED`.
- These endpoints do not exist.
- Real endpoints are:
  - `GET /api/v1/actions/pending`
  - `GET /api/v1/actions/history`

Fix:

- Updated `playwright/tests/post-journey.spec.js`.
- Proposed-action check now uses `/actions/pending`.
- Idempotency check now uses `/actions/history?limit=100`.

Result:

- Post-journey suite now passes 36/36.

## Fix 2 — Sync test rejected valid `201 Created`

Problem:

- `/actions/sync-from-state` correctly returns `201` when it creates a new action.
- Test expected only `200` or `204`.

Fix:

- Test now accepts `[200, 201]`.

Result:

- Sync creation and idempotency are both tested correctly.

## Fix 3 — Guard tests referenced undefined `FE_ROOT`

Problem:

- New guard tests used `FE_ROOT`, but only `FE_SRC` existed.

Fix:

- Added:

```js
const FE_ROOT = '/workspace/changepreneurship-enhanced'
```

Result:

- Guard-B subset now passes 22/22.

## Fix 4 — Demo seed used noncanonical action type

Problem:

- `seed_demo_full.py` created action type `BUILD_REFERRAL_PROGRAM`.
- This is not in canonical action vocabulary.

Fix:

- Replaced with `RECORD_OUTCOME`.
- Kept the title and rationale focused on referral experiment work.

Result:

- Demo action history stays meaningful but uses supported action taxonomy.

## Fix 5 — Roadmap sources were labels, not evidence references

Problem:

- Roadmap `source` looked like `["phase7_report.what_broke"]`.
- That proves the template knew a field name, not that the product read actual venture evidence.

Fix:

- `PostJourneyRoadmapService` now converts roadmap source labels into structured objects:

```json
{
  "type": "PHASE_7_REPORT",
  "field": "what_broke",
  "summary": "Manual onboarding required 2-3 hours of founder support per new user."
}
```

Result:

- API and UI can now show why a roadmap item exists.
- Backend and Playwright tests enforce structured sources.

## Fix 6 — Cockpit did not expose roadmap evidence sources

Problem:

- Even if the backend had better source data, the user could not see it.

Fix:

- `PostJourneyCockpitPage.jsx` now renders an "Evidence source" block inside expanded roadmap items.

Result:

- User can see the link between Phase 7/Evidence Ledger/Founder Matrix and a recommended action.

## Fix 7 — Missing cross-surface consistency guard

Problem:

- Individual pages could pass while still contradicting each other.

Fix:

- Added Suite I in `post-journey.spec.js`.
- It fetches `/api/v1/post-journey/decision`, then checks:
  - Dashboard
  - Post-Journey
  - Graduation
  - Action Center
  - Venture Map

Result:

- The main ecosystem surfaces now have a regression test against divergent truth.

---

# Current Acceptance Status

## Done Enough For This Milestone

- Complete user is not routed to AI Insights as final action.
- Post-journey decision contract is present and broad.
- Phase 7 report is included in decision and export.
- Roadmap exists and is mode-dependent.
- Roadmap source objects are structured and visible in UI.
- Action Center can create/persist/approve post-journey action.
- Export readiness labels exist.
- Export readiness labels are visible in Post-Journey Cockpit after export.
- Dashboard and Graduation are more canonical-decision aware.
- Dashboard, Post-Journey, Graduation, Action Center, and Venture Map are covered by cross-surface consistency E2E.
- Tests are now much stronger and pass in Docker.

## Not Yet Full Product Finish

These are the next true product upgrades:

1. **Business Prototype Test Report UI**
   - Make it feel like a valuable final artifact, not just a data card.

2. **Roadmap title/pacing personalization**
   - Now sources are structured; next make item titles and priority order more deeply personalized.

3. **Founder Matrix visual QA**
   - Assert legend, meaning, impact, recommended action, and evidence basis are visible.

4. **Export readiness explanation**
   - Show why artifacts are external-ready, internal-only, blocked, stale, or need review.

5. **Real screenshot visual regression**
   - Current visual tests are smoke tests. Add screenshot comparisons for desktop/mobile product review.

---

# Recommended Next Implementation Order

## N1 — Stronger Business Prototype Test Report UI

Make `/post-journey` visibly answer:

- what happened in Phase 7
- why the mode was chosen
- what to do this week
- what not to do yet
- what can be exported
- what needs approval

Acceptance:

- E2E asserts all main section headings.
- Visual screenshots captured desktop/mobile.

## N2 — Export Readiness Explanation

Render export artifacts with labels:

- `EXTERNAL_READY`
- `INTERNAL_ONLY`
- `NEEDS_REVIEW`
- `STALE`
- `BLOCKED`

Acceptance:

- User can see why an artifact is or is not shareable.
- Funding/investor export cannot look ready when readiness says `NEEDS_REVIEW`.

## N3 — Founder Matrix Visual QA

Add Playwright/UI coverage that proves:

- legend is visible
- every numeric score has meaning
- impact on route is visible
- recommended action is visible
- evidence basis is visible

## N4 — Product Polish Pass

The post-journey ecosystem is now functionally stronger, but still needs a design/product polish pass:

- less generic dashboard copy
- clearer hierarchy
- stronger final artifact presentation
- more direct action language
- better visual connection between evidence -> decision -> action

Acceptance:

- A user finishing Phase 7 should immediately understand the value without asking "what now?"

---

# Final Review Judgment

Claude did implement the main tasks from the previous `whats_next_gpt.md`.

I found and fixed seven issues:

- wrong Playwright Actions API endpoints
- wrong sync status expectation
- missing `FE_ROOT` in guard tests
- noncanonical demo action type
- string-only roadmap sources
- roadmap source data hidden from the user
- missing cross-surface consistency regression

After fixes, the Docker verification is green:

```text
backend post-journey unit tests: 32 passed
post-journey Playwright E2E: 40 passed
Guard-B subset: 22 passed
visual smoke tests: 8 passed
```

Current state: **the post-journey product is now a working ecosystem foundation, not merely an input-output report ending.**

Next work should focus on depth and quality, not basic wiring.

---

# GPT Implementation Pass — Action Center + Strategy Depth

## Why This Pass Exists

The app still had a "looks wired, but feels empty" problem:

- Roadmap items exposed technical placeholders such as `Phase 7 field "what_broke" was considered`.
- Success metrics like `Bottleneck identified, root cause clear, fix plan in place` did not tell the founder what to actually produce.
- Strategy Engine was still mostly a Phase 3 market report viewer, so a graduated founder got almost no strategic value there.
- Clicking `Approve` in Action Center only changed a backend status; the founder did not immediately receive the operating artifact they approved.
- Monitoring/Optimization mode could route to `Assessment History`, which is not a useful post-journey destination.

## What Was Changed

### 1. Roadmap evidence sources are now user-facing explanations

Files:

- `changepreneurship-backend/src/services/post_journey_roadmap_service.py`

Change:

- Removed generic fallback copy like `field was considered`.
- If a Phase 7 field has a real value, the roadmap source summary now shows the actual value.
- If a Phase 7 field is missing, the summary now says what is missing and what the user must add before marking the task complete.

Acceptance:

- Roadmap source summaries must not contain `was considered`.
- Missing fields must be treated as data-quality gaps, not as valid evidence.

### 2. Roadmap success metrics are more concrete

Files:

- `changepreneurship-backend/src/services/post_journey_roadmap_service.py`

Change:

- Replaced vague metrics with concrete outputs:
  - named bottleneck
  - owner
  - root cause
  - fix deadline
  - before/after metric
  - price, margin, delivery cost, pricing decision

Acceptance:

- A founder should know what artifact or decision proves the roadmap item is done.

### 3. Approve now generates a visible post-journey handoff

Files:

- `changepreneurship-backend/src/routes/actions.py`
- `changepreneurship-backend/src/services/user_action_service.py`
- `changepreneurship-enhanced/src/pages/ActionCenterPage.jsx`

Change:

- `/actions/sync-from-state` now stores richer post-journey context in `action_data`.
- Manual post-journey execution now returns `OPERATING_ACTION_HANDOFF`.
- The handoff contains:
  - title
  - why now
  - expected effect
  - operating mode
  - Phase 7 decision
  - 30/60/90 plan
  - evidence basis
  - risk basis
  - instructions
- In the frontend, approving a post-journey action immediately prepares this artifact.
- Button label changed to `Approve & Generate Plan` for post-journey actions.
- Manual confirmation payload now sends `confirmation: true`, which the backend requires.

Acceptance:

- User clicks approve and gets an actual handoff/plan, not a silent status mutation.
- External action is still not sent automatically.

### 4. Strategy Engine now has a post-journey purpose

Files:

- `changepreneurship-enhanced/src/pages/StrategyEnginePage.jsx`

Change:

- If the user is post-journey, Strategy Engine now renders a `Strategic Control Room`.
- It shows:
  - current operating mode
  - why that mode was chosen
  - the decision/action the system asks from the user
  - expected effect
  - evidence behind the strategy
  - risks the strategy is trying to reduce
  - roadmap preview
  - links to Action Center and Post-Journey Cockpit
- Pre-graduation users still see the Phase 3 market validity report behavior.

Acceptance:

- A graduated founder should not see an empty or low-value Strategy Engine.
- Strategy Engine must share the same canonical post-journey decision as Dashboard/Post-Journey/Action Center.

### 5. Monitoring/Optimization mode no longer routes to dead assessment history

Files:

- `changepreneurship-backend/src/services/post_journey_decision_service.py`
- `changepreneurship-backend/src/services/venture_guidance_service.py`
- `changepreneurship-enhanced/src/components/VentureGuidancePanel.jsx`
- `changepreneurship-enhanced/src/pages/PostJourneyCockpitPage.jsx`

Change:

- Optimization and Monitoring destinations now route to `/post-journey` instead of `/assessment-history`.

Acceptance:

- A post-journey mode click must land on an active operating surface, not a generic progress history page.

## Tests Added / Updated

Files:

- `playwright/tests/post-journey.spec.js`

Updates:

- Roadmap source summaries must not expose `was considered` placeholders.
- Cross-surface consistency now includes `/strategy-engine`.
- Added full post-journey action lifecycle:
  - sync from Venture State
  - approve
  - execute
  - manual confirmation
  - record outcome
  - evidence created
  - venture state refreshed

## Current Required Verification

Run through Docker:

```text
docker compose build backend frontend
docker compose up -d postgres redis backend frontend
docker compose exec -T backend pytest tests/test_post_journey.py -q
docker compose --profile e2e run --rm playwright npx playwright test tests/post-journey.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/visual.spec.js --project=chromium
```

Known status before final rerun:

- Backend unit tests passed: `32 passed`.
- First Playwright post-journey rerun exposed real issues:
  - roadmap rate-limit too low
  - cockpit showed `Could not load roadmap`
  - roadmap source copy was still too technical
- Those issues were addressed in this pass and must be revalidated.
- Final Playwright Docker rerun was blocked by the execution tool usage limit before it could start. Do not mark this pass fully QA-complete until the two Playwright commands above are rerun.

---

# GPT Implementation Pass — Product Clarity Layer

## Problem Addressed

The product still leaked implementation language into founder-facing screens:

- Roadmap cards showed source labels like `PHASE_7_REPORT / what_broke`.
- The UI label `Evidence source` implied the recommendation was backed by proof, even when the backend only knew that a field was missing.
- Strategy Engine had no clear post-journey job beyond showing a generic report.

## Changes Made

### 1. Roadmap source labels are now human-readable

Files:

- `changepreneurship-enhanced/src/pages/PostJourneyCockpitPage.jsx`

Change:

- `PHASE_7_REPORT / what_broke` now renders as `Prototype test report: Operational issue`.
- `EVIDENCE_LEDGER / direct_count` now renders as `Evidence ledger: Direct evidence count`.
- `FOUNDER_OPERATING_MATRIX` and deliverable sources also render as user-facing labels.

Acceptance:

- Founder-facing roadmap UI must not expose raw backend source identifiers.

### 2. Roadmap distinguishes proof from missing data

Files:

- `changepreneurship-enhanced/src/pages/PostJourneyCockpitPage.jsx`

Change:

- The roadmap section label changed from `Evidence source` to `Why the platform recommends this`.
- If a source summary says the underlying field is missing or not richly populated, the UI marks it as `Missing detail to add`.
- Missing details explicitly warn: do not treat this as validated evidence until the missing detail is added.

Acceptance:

- The user can tell whether a recommendation is evidence-backed or whether the system is asking them to fill a gap.

### 3. Strategy Engine now includes strategic warnings

Files:

- `changepreneurship-enhanced/src/pages/StrategyEnginePage.jsx`

Change:

- Strategy Engine now fetches `/v1/venture/guidance`.
- For post-journey users it renders:
  - `Do not do yet`
  - pending approval
  - awaiting completion/outcome
- This makes Strategy Engine a strategic control room, not just a report viewer.

Acceptance:

- Strategy Engine must show what the founder should avoid, not only what they should do.

## Tests Updated

Files:

- `playwright/tests/post-journey.spec.js`

Updates:

- Post-Journey Cockpit now asserts `Why the platform recommends this`.
- Cross-surface consistency now asserts Strategy Engine includes `Do not do yet`.

## Verification Performed

Local verification:

```text
python py_compile: passed
node --check playwright/tests/post-journey.spec.js: passed
npm run build: passed
```

Docker E2E status:

- Not rerun in this pass because the previous Docker Playwright command was blocked by the execution tool usage limit.
- Required rerun before final acceptance:

```text
docker compose --profile e2e run --rm playwright npx playwright test tests/post-journey.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/visual.spec.js --project=chromium
```

---

# GPT Implementation Pass — Strategic Roadmap Depth

## Problem Addressed

The post-journey 0/30/60/90 output still felt too shallow for a paid founder product.

The CEO document repeatedly frames the platform as a personalized decision-and-execution system, not a report generator:

- it should help the user know what to do next and why
- risks should become checkpoints, warnings, blockers, and concrete next actions
- the platform should turn evidence into right action at the right time
- post-journey work should include real-world execution, follow-up, mentors, documents, operations, funding, and growth support

The previous roadmap had `title`, `why`, and `success_metric`, but that was still too close to a checklist. A founder could still ask: "OK, but what exactly do I do now, what output proves it, and what decision follows?"

## What Was Changed

### 1. Roadmap items now include operating strategy fields

Files:

- `changepreneurship-backend/src/services/post_journey_roadmap_service.py`

Each roadmap item is now enriched with:

- `strategic_objective`
- `concrete_output`
- `action_steps`
- `decision_gate`
- `owner`
- `cadence`
- `inputs_needed`
- `do_not_do`
- `evidence_to_collect`

Logic:

- pricing risk produces a pricing/margin decision plan
- operational risk produces a bottleneck repair plan
- funding risk produces a funding readiness pack
- growth risk produces a channel experiment plan
- pivot risk produces a revised hypothesis validation plan
- accountability/blocker risk produces a founder rhythm/stabilization plan
- generic fallback still produces a measurable operating action, not empty copy

Acceptance:

- Every 30/60/90 item must tell the founder:
  - what strategic outcome this action serves
  - what concrete artifact/output to produce
  - what steps to execute
  - what decision gate follows
  - what not to do yet
  - what evidence to collect back into the ecosystem

### 2. Post-Journey Cockpit renders the richer strategy

Files:

- `changepreneurship-enhanced/src/pages/PostJourneyCockpitPage.jsx`

The expanded roadmap item now shows:

- Strategic objective
- Concrete output
- Action steps
- Success metric
- Decision gate
- Owner and cadence
- Inputs needed
- Evidence to collect
- Do not do yet
- Why the platform recommends this

Acceptance:

- A founder should be able to execute the first roadmap item without asking another person to translate it.
- Missing evidence remains visible as missing evidence; it is not disguised as proof.

### 3. Action Center handoff preserves roadmap depth

Files:

- `changepreneurship-backend/src/services/user_action_service.py`
- `changepreneurship-enhanced/src/pages/ActionCenterPage.jsx`

The `OPERATING_ACTION_HANDOFF` artifact now carries the richer roadmap fields into the Action Center.

The handoff UI now renders:

- objective
- output
- first action steps
- success metric
- decision gate
- evidence to collect
- do-not-do constraints

Acceptance:

- Clicking approve/generate plan must create a usable execution artifact, not just change action status.
- The artifact must preserve the strategy from the canonical post-journey roadmap.

### 4. Strategy Engine roadmap preview now has a job

Files:

- `changepreneurship-enhanced/src/pages/StrategyEnginePage.jsx`

The strategy preview now includes:

- objective
- output
- first action
- success metric
- decision gate

Acceptance:

- Strategy Engine should be useful to a graduated founder, not only a Phase 3 report viewer.

### 5. Tests now enforce roadmap depth

Files:

- `changepreneurship-backend/tests/test_post_journey.py`
- `playwright/tests/post-journey.spec.js`

Added contract checks:

- every roadmap item has the new strategy fields
- `action_steps` and `evidence_to_collect` are non-empty arrays
- cockpit UI exposes Strategic objective, Concrete output, Action steps, Decision gate, Evidence to collect, and Do not do yet
- operating action handoff artifact includes strategy, concrete output, decision gate, and action steps

## Required Verification

Run:

```text
python -m py_compile changepreneurship-backend/src/services/post_journey_roadmap_service.py changepreneurship-backend/src/services/user_action_service.py
cd changepreneurship-enhanced && npm run build
docker compose exec -T backend pytest tests/test_post_journey.py -q
docker compose --profile e2e run --rm playwright npx playwright test tests/post-journey.spec.js --project=chromium
```

DoD:

- backend roadmap contract passes
- frontend build passes
- Docker backend tests pass
- Docker Playwright post-journey suite passes
- finished user receives a real strategy/execution plan, not only generic 0/30/60/90 task names

## Verification Completed

Executed after the Strategic Roadmap Depth pass:

```text
python -m py_compile changepreneurship-backend/src/routes/actions.py changepreneurship-backend/src/services/post_journey_roadmap_service.py changepreneurship-backend/src/services/user_action_service.py
passed

cd changepreneurship-enhanced && npm run build
passed

docker compose build backend frontend
passed

docker compose up -d backend frontend
passed

docker compose exec -T backend pytest tests/test_post_journey.py -q
32 passed

docker compose --profile e2e run --rm playwright npx playwright test tests/post-journey.spec.js --project=chromium --reporter=list
42 passed

docker compose --profile e2e run --rm playwright npx playwright test tests/visual.spec.js --project=chromium --reporter=list
9 passed
```

Issues found and fixed during verification:

- Running containers initially served old roadmap code, so Docker E2E correctly failed on missing strategy fields. Rebuilt and restarted backend/frontend.
- Action Center could reuse an older post-journey action whose `action_data` had no 90-day plan. `/actions/sync-from-state` now refreshes post-journey decisions through `PostJourneyDecisionService`, adds a post-journey action contract version to `source_version`, and marks stale any open post-journey action missing a roadmap plan.
- Strategy Engine hid the `Do not do yet` section when no active warnings existed. It now always shows the section for post-journey strategy, even when the current state has no active warnings.

Current status:

**Strategic Roadmap Depth is implemented and Docker-verified.**
