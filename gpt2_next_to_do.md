# GPT2 Next To Do - Full Ecosystem Review vs CEO Document

Date: 2026-05-14  
Repo: `E:\GIT\001-Changepreneurship`  
Branch target: `eco-system-wiring`  
Reviewer: GPT/Codex  
Scope: current codebase vs `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt`

## Executive Verdict

The product is no longer just a simple input-output questionnaire app.

The current codebase has a real ecosystem skeleton:

- canonical `VentureStateService`
- evidence ledger with evidence strength and validation logic
- phase gates with `DRAFT_COMPLETE` vs `VALIDATED_COMPLETE`
- action lifecycle with approval/execution/outcome states
- VOS records
- post-journey decision engine
- post-journey 30/60/90 roadmap
- Action Center
- Venture Map / Mind Map
- Value Zone
- Strategy Engine
- Founder Operating Matrix
- meaningful activity metrics
- safety/AI guardrails
- Playwright guard, source-of-truth, visual, phase-locking, post-journey and action tests

But it is still not the full CEO-grade ecosystem described in the CEO document.

The CEO document standard is clear:

- The platform must actively guide a founder from rough idea/personal mission to a structured, tested, execution-ready venture.
- It is not a business plan generator, not a course, not a static dashboard, and not a chatbot that only gives advice.
- It must decide what should happen next and why.
- It must protect the user from unsafe progress, weak assumptions, premature scaling, fake validation, and avoidable failure.
- It must turn information into concrete action at the right time.
- It must support real-world tasks: evidence collection, mentor/customer/stakeholder outreach, funding/support preparation, documentation, follow-ups, and action logging.
- The founder remains the decision maker. AI can propose, draft, explain, compare, and warn. AI must not silently create truth or perform external actions without approval.

Honest current maturity:

| Area | Current state | Maturity |
| --- | --- | --- |
| 7-phase journey | Implemented and wired | 75-85% |
| Canonical Venture State | Strong base, still fragile across surfaces | 75% |
| Evidence Ledger | Real and important, but needs claim-level impact | 70% |
| Phase gates | Much better; needs full route/UI regression protection | 75% |
| Action lifecycle | Strong internal state machine, weak real-world execution | 55% |
| VOS records | Structural, partially operational | 50-60% |
| Post-journey decision | Implemented, but still template-heavy | 60% |
| 30/60/90 roadmap | Present, needs richer venture-specific strategy | 60% |
| Action Center | Functional, but not yet a trusted execution cockpit | 55% |
| Mind Map / Venture Map | Better data basis, UX still not strong enough | 50-60% |
| Value Zone | Deterministic and evidence-aware, still not strategic enough | 55% |
| Strategy Engine | Exists, but value proposition is unclear | 35-45% |
| External integrations | Models/boundaries exist; real execution not proven | 25-35% |
| Agent ecosystem | AI context/guardrails exist; agent swarm not implemented | 20-30% |
| Founder/customer/funding ecosystem | Partial; mostly not operational | 25-35% |
| Dashboard UX | Functional, too generic and too vertically stacked | 45% |
| Tests | Much improved; still not full CEO-grade QA | 60-70% |

Bottom line:

The app has moved from "input-output app" toward "venture operating system skeleton". It is not yet a full ecosystem because the product still mostly computes, displays, recommends, and asks for manual follow-through. The CEO doc wants a guided, evidence-backed, approval-based execution system where the platform helps prepare, route, execute or track real-world action and then learns from the outcome.

---

## CEO Document Standard To Obey

Use these as non-negotiable product constraints while implementing the tasks below.

### 1. The product is an execution system, not an advice system

CEO doc says the platform must turn a rough idea into a serious venture that is tested, structured, and prepared for real execution. It must ask the right questions, challenge weak assumptions, check readiness, validate market, and create building blocks.

Implication:

- Pages must not stop at "review AI insights".
- Strategy pages must not just show generic text.
- Roadmaps must create real next actions, artifacts, decisions, follow-ups, and measurable outcomes.

### 2. Founder remains decision maker

CEO doc says the user must approve outputs, speak to people, build trust, test assumptions, and accept responsibility.

Implication:

- AI can propose and draft.
- Deterministic services decide gates, blockers, readiness, and source-of-truth state.
- External actions require explicit approval and traceability.
- No silent send, submit, profile change, or "validated" claim.

### 3. Evidence controls progress

CEO doc says users move forward only when evidence supports it.

Implication:

- Form completion is not enough.
- `DRAFT_COMPLETE` must not unlock validation-dependent phases.
- Direct/behavioral evidence must count differently from AI/desk research.
- Each claim, phase, roadmap item, and recommendation must show its evidence basis.

### 4. The ecosystem must produce real-world movement

CEO doc repeatedly describes outreach, mentor/customer/stakeholder tasks, funding/support preparation, external platform use, follow-ups, and results.

Implication:

- Action Center cannot be only a list of cards.
- Mentor search cannot remain an isolated demo-like feature.
- Funding, mentor, customer validation, support-program, and follow-up flows need end-to-end loops.
- The user should always know: what is next, why now, what to do, what the platform prepared, what needs approval, what happened, and what changed in Venture State.

### 5. No fake ecosystem

CEO doc warns against polished interfaces with no real action, fake automation, and journeys where the user does not understand what happened.

Implication:

- If integration is unavailable, say so clearly.
- If an action is manual, show the exact manual artifact and require confirmation/outcome.
- If data is missing, say what is missing and why it matters.
- Do not overclaim "ecosystem" when the feature is just display logic.

---

## Current Codebase Reality

### Strong parts

The following areas are directionally good and should be preserved:

- `changepreneurship-backend/src/services/venture_state_service.py` is the closest thing to a real source of truth.
- `phase_gate_evaluator.py` and Venture State split draft completion from validated completion.
- `EvidenceLedgerEntry` and `EvidenceAnalysisService` moved the system away from old mocked evidence logic.
- `UserAction` and `UserActionService` have a real lifecycle: `PROPOSED`, `APPROVED`, `EXECUTING`, `MANUAL_SEND_REQUIRED`, `CONNECTION_REQUIRED`, `DRAFT_ONLY`, `EXECUTED`, `OUTCOME_RECORDED`.
- `PostJourneyDecisionService` prevents "AI Insights" from being the final destination.
- `PostJourneyRoadmapService` now creates structured roadmap items with objectives, outputs, action steps, decision gates, sources, risks, and evidence to collect.
- `AIContextBuilder` correctly says AI cannot override canonical truth or claim external execution.
- `MindMapService` maps action lifecycle statuses to canonical graph statuses.
- `ValueZoneService` is evidence-aware and does not let AI/desk research validate alone.
- Playwright test coverage exists for guards, source-of-truth, action lifecycle, phase locks, post-journey, visual smoke, Mind Map, and Value Zone.

### Weak parts

The biggest weaknesses are not one-off bugs. They are product architecture gaps:

- The product still relies too heavily on deterministic templates and page-level rendering.
- The user often gets summaries, not real operating help.
- External execution is mostly sandbox/manual; real integrations are not product-complete.
- Action approval can still feel like "nothing happened" if the result is only a generated artifact or status transition.
- Strategy Engine is underdefined as a user value surface.
- Dashboard/Mind Map/Action Center/Post-Journey sometimes present overlapping "next action" concepts.
- VOS is structural, but not every record family has reliable write paths from real product events.
- There is not yet a real specialist-agent layer for mentor, funding, outreach, document, risk, follow-up, and platform-navigation work.
- UI still has too many narrow vertical card stacks; desktop space is underused.
- Demo/full-user output can look richer than real-user output, which risks hiding shallow logic.

---

# Implementation Roadmap

Do these in order. Do not start visual polish before the source-of-truth and action loops are trustworthy.

---

## S0 - Rebaseline Truth, Tests, And Runtime Confidence

### S0-1 - Run full Docker baseline and publish current truth

**Priority:** P0  
**Why:** We cannot call the app an ecosystem if tests are assumed green but not verified in the current runtime.

#### What is wrong

The codebase has many moving parts and several agents have edited it. Some docs say tests passed at different moments, but the current runtime state must be treated as unknown until Docker confirms it.

#### What to change

Run the full backend and Playwright baseline through Docker and record exact pass/fail results.

#### How to change

Run from root:

```powershell
docker compose up -d --build
docker compose exec -T backend pytest tests -q
docker compose --profile e2e run --rm playwright npx playwright test --project=chromium
```

If full Playwright is too slow, run at minimum:

```powershell
docker compose --profile e2e run --rm playwright npx playwright test tests/guard.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/platform-source-of-truth.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/action-lifecycle.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/phase-locking.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/post-journey.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/mindmap-valuezone.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/visual.spec.js --project=chromium
```

#### Expected result

Everyone has a factual baseline: green, red, or known skipped.

#### Must not happen

- Do not mark work complete because a subset passed.
- Do not delete or weaken tests to get green.
- Do not change product contracts just to satisfy old assertions.

#### Acceptance criteria

- Full test command list is recorded in a review note or PR comment.
- Failures are mapped to product bugs or stale tests.
- Any skip has a written reason.

#### Definition of Done

All P0/P1 suites pass in Docker, or every failing test has a tracked blocking task with owner and exact failure.

---

### S0-2 - Add ecosystem-wide single-source-of-truth contract test

**Priority:** P0  
**Why:** The user's screenshots showed the same venture state represented differently across pages. That is the main ecosystem killer.

#### What is wrong

Different surfaces can still drift:

- Dashboard next move
- Assessment phase picker
- Venture Map
- Action Center
- Post-Journey Cockpit
- Strategy Engine
- Value Zone
- Venture Profile deliverables

Even when each page uses some backend data, the user can see contradictory interpretations.

#### What to change

Create one E2E contract that logs in as at least three users:

- new user
- draft/incomplete user
- demo_full graduated user

For each user, collect:

- `/api/v1/venture/state`
- `/api/v1/post-journey/decision`
- `/api/v1/actions/pending`
- `/api/v1/actions/history`
- `/api/v1/mind-map`
- `/api/v1/value-zone`
- visible UI text from Dashboard, Assessment, Action Center, Mind Map, Post-Journey, Strategy Engine

Assert they agree on:

- current phase
- locked/unlocked phases
- validated/draft phase counts
- next responsible action
- post-journey status
- blocked/not blocked state
- direct/behavioral evidence availability

#### How to change

Extend `playwright/tests/ecosystem-source-of-truth.spec.js`.

Create helper:

```js
async function collectEcosystemSnapshot(page) {
  return {
    state: await apiGet(page, '/v1/venture/state'),
    decision: await apiGet(page, '/v1/post-journey/decision'),
    pending: await apiGet(page, '/v1/actions/pending'),
    history: await apiGet(page, '/v1/actions/history'),
    mindMap: await apiGet(page, '/v1/mind-map'),
    valueZone: await apiGet(page, '/v1/value-zone'),
  }
}
```

Then compare canonical fields instead of brittle full JSON.

#### Expected result

A contradiction like "7/7 validated but Action Center says continue current phase" fails the test.

#### Must not happen

- Do not compare only API shapes.
- Do not test only `demo_full`.
- Do not allow UI text to claim something the backend state does not support.

#### Acceptance criteria

- Test fails if Dashboard and Action Center display different next action categories.
- Test fails if a locked phase is clickable/editable.
- Test fails if Mind Map node statuses leak action lifecycle statuses.
- Test fails if Value Zone claims `ACTIVE_VALIDATED` without direct/behavioral evidence and validated Phase 3.

#### Definition of Done

The same canonical state is rendered consistently across all major ecosystem surfaces for new, draft, active, and graduated users.

---

## S1 - Make The Action System Actually Useful

### S1-1 - Turn Action Center approval into a visible execution outcome

**Priority:** P0  
**Why:** CEO doc requires "approve -> action prepared/executed/tracked -> see what happened". A button that changes status invisibly is not product value.

#### What is wrong

The Action Center has approve/execute/outcome machinery, but from the user's perspective approval can feel like nothing happened. For post-journey actions, the app may auto-call execute after approve, but the visible result is not always clear, useful, or immediately actionable.

#### What to change

After approval, every action must land in one of these visible result states:

1. `DRAFT_ONLY`: show the prepared artifact and next manual step.
2. `MANUAL_SEND_REQUIRED`: show exact message/document/task, copyable content, target, instructions, and "I completed this" confirmation.
3. `CONNECTION_REQUIRED`: show which account is missing, why it is needed, and safe alternatives.
4. `EXECUTED`: show receipt, timestamp, target, and next follow-up.
5. `OUTCOME_RECORDED`: show what changed in Venture State, Evidence Ledger, VOS, roadmap, or gates.

#### How to change

Backend:

- In `UserActionService.execute_action` path, ensure every `APPROVED` action produces `result_data.artifact`.
- Add standard artifact shape:

```json
{
  "artifact_type": "OPERATING_PLAN | OUTREACH_DRAFT | FUNDING_READINESS | MENTOR_REQUEST | FOLLOW_UP | CHECKLIST",
  "title": "...",
  "summary": "...",
  "prepared_content": "...",
  "manual_steps": ["..."],
  "requires_connection": false,
  "next_user_decision": "...",
  "source_version": "...",
  "evidence_ids": [],
  "linked_deliverables": [],
  "created_at": "..."
}
```

Frontend:

- In `ActionCenterPage.jsx`, replace raw JSON expanded action data with a product-level `ExecutionArtifactPanel`.
- After approve, optimistically reload and scroll/focus to the resulting artifact.
- Show a toast or inline status: "Plan generated", "Manual send required", "Connection required", etc.

#### Expected result

When user clicks approve, they immediately receive a meaningful output.

#### Must not happen

- Do not show only backend JSON.
- Do not silently change status without explaining next step.
- Do not claim the platform sent something if it only generated a manual artifact.

#### Acceptance criteria

- Clicking approve on `CREATE_90_DAY_OPERATING_PLAN` shows an operating plan artifact.
- Clicking approve on an outreach action shows the drafted message and manual/send state.
- Clicking approve on an action needing integration shows `CONNECTION_REQUIRED` and a connect/manual alternative.
- E2E verifies the visible artifact appears after approval.

#### Definition of Done

Every action type in production has a visible post-approval artifact or explicit connection/manual state, and Playwright verifies at least one example of each state.

---

### S1-2 - Build real outcome loop from action to evidence/VOS/Venture State

**Priority:** P0  
**Why:** The CEO doc is about reducing failure through action and learning. If action outcomes do not feed back into truth, the ecosystem is fake.

#### What is wrong

There is an outcome endpoint, and some VOS writes exist, but this must become complete and obvious. User needs to understand what changed after an action.

#### What to change

For every action outcome, create a deterministic impact report:

- evidence created or updated
- assumptions validated/invalidated
- decision records created
- risks reduced or created
- phase gate impact
- roadmap impact
- next action changed or unchanged

#### How to change

Backend:

- Add `ActionImpactService`.
- Input: `user_id`, `action_id`, `outcome`, `outcome_data`.
- Output:

```json
{
  "action_id": 123,
  "outcome": "REPLIED_POSITIVE",
  "venture_state_before": "...source hash...",
  "venture_state_after": "...source hash...",
  "created_records": [
    {"type": "EvidenceLedgerEntry", "id": 44, "reason": "..."},
    {"type": "AssumptionRecord", "id": 9, "reason": "..."}
  ],
  "changed_gates": [],
  "next_action_before": "...",
  "next_action_after": "...",
  "user_explanation": "This reply counts as indirect validation, but not direct behavioral evidence yet."
}
```

Wire it into `/api/v1/actions/<id>/outcome`.

Frontend:

- After outcome submission, show "What changed" panel.
- Link to Evidence Ledger, Venture Map, and next action.

#### Expected result

The user sees that the platform learns from their work.

#### Must not happen

- Do not create direct evidence from weak outcomes.
- Do not mark assumptions validated without enough evidence strength.
- Do not update gates from AI interpretation.

#### Acceptance criteria

- `REPLIED_POSITIVE` creates appropriate evidence, not necessarily validation.
- `VALIDATED_ASSUMPTION` creates `AssumptionRecord` and `DecisionRecord`.
- `SENT` creates `OutreachRecord`.
- Outcome panel lists created records and source version change.
- Venture State refresh happens after outcome.

#### Definition of Done

Action outcome is a first-class learning loop: action -> outcome -> records -> refreshed state -> visible explanation.

---

### S1-3 - Add follow-up engine

**Priority:** P1  
**Why:** CEO doc explicitly values follow-ups, response tracking, and remembering where the user left off.

#### What is wrong

The platform can propose and record actions, but it does not yet manage the real-world waiting state well.

#### What to change

Add follow-up logic for actions that contact people or require external response.

#### How to change

Backend:

- Add `FollowUpService`.
- It scans actions with statuses `MANUAL_SEND_REQUIRED`, `EXECUTED`, or `OUTCOME_RECORDED` and types like outreach, mentor request, funding prep, customer interview.
- It creates follow-up proposals when:
  - no outcome recorded after N days
  - positive reply requires next step
  - negative reply requires learning capture
  - no response requires follow-up draft

Suggested follow-up action types:

- `DRAFT_FOLLOWUP`
- `SCHEDULE_CUSTOMER_INTERVIEW`
- `RECORD_EXTERNAL_OUTCOME`
- `UPDATE_EVIDENCE_FROM_REPLY`
- `REVISE_OUTREACH_MESSAGE`

Frontend:

- Add "Waiting on response" lane in Action Center.
- Show due follow-ups separately from new recommendations.

#### Expected result

The app remembers external work and tells user what to do next.

#### Must not happen

- Do not spam follow-ups.
- Do not auto-send follow-ups.
- Do not propose follow-up if outcome already recorded.

#### Acceptance criteria

- E2E can create/send/manual-confirm an outreach action, advance or seed time, then see follow-up proposal.
- Follow-up has source action id.
- Follow-up explains why now.

#### Definition of Done

External action no longer disappears after sending; it becomes a tracked conversation/task loop.

---

## S2 - Build The Real Ecosystem Integration Spine

### S2-1 - Create integration capability model and honest UI

**Priority:** P1  
**Why:** CEO doc wants external platform support, but no fake automation.

#### What is wrong

`ExternalConnection`, `MicroMentorIntegration`, sandbox routes, and consent logs exist, but product surfaces do not present a coherent integration capability model.

#### What to change

Create a canonical integration capability registry.

#### How to change

Backend:

Add `IntegrationCapabilityService`:

```json
{
  "capability": "MENTOR_SEARCH",
  "provider": "micromentor",
  "configured": false,
  "connected": false,
  "execution_modes": ["READ_ONLY", "DRAFT_ONLY", "MANUAL_SEND_REQUIRED"],
  "live_execution_available": false,
  "requires_consent": true,
  "safe_fallback": "manual_outreach_draft"
}
```

Expose:

- `GET /api/v1/integrations/capabilities`
- `GET /api/v1/integrations/status`

Frontend:

- Connected Accounts page must show capabilities, not just generic accounts.
- Action Center must read capability status before proposing live/manual action.

#### Expected result

The app honestly tells what it can do live, what it can draft, and what user must do manually.

#### Must not happen

- Do not hide unavailable integration behind fake mentor cards.
- Do not use sandbox as production proof.
- Do not claim external execution without receipt.

#### Acceptance criteria

- MicroMentor unavailable state is clear and helpful.
- Sandbox execution is labeled test-only.
- Live executable types remain empty unless a real provider is configured and connected.
- E2E verifies unavailable integration produces manual fallback, not fake success.

#### Definition of Done

All external action recommendations are capability-aware and honest.

---

### S2-2 - Mentor/customer/stakeholder outreach MVP

**Priority:** P1  
**Why:** CEO doc repeatedly points to mentor/stakeholder/customer contact as meaningful action.

#### What is wrong

Mentor search/draft exists partially, but not as an end-to-end venture-building loop.

#### What to change

Build one complete outreach MVP:

1. identify why user needs a mentor/customer/stakeholder
2. generate target profile
3. search or manual target entry
4. draft message
5. approval
6. manual/live send
7. follow-up
8. outcome
9. evidence/VOS update

#### How to change

Backend:

- Add `OutreachOpportunityService`.
- It reads Venture State gaps:
  - missing direct evidence
  - weak business model
  - funding prep needed
  - founder skill gap
  - sector risk
- It outputs typed opportunities:

```json
{
  "opportunity_type": "CUSTOMER_INTERVIEW | MENTOR_REVIEW | ADVISOR_CHECK | FUNDING_FEEDBACK",
  "why_needed": "...",
  "target_profile": "...",
  "questions_to_ask": [],
  "evidence_expected": "DIRECT | INDIRECT | OPINION",
  "risk_reduced": "...",
  "action_type": "VALIDATION_OUTREACH"
}
```

Frontend:

- Action Center gets an Outreach Builder drawer.
- It starts from canonical opportunity, not blank input.

#### Expected result

The app guides users toward the right person, with a message and a reason.

#### Must not happen

- Do not make generic "find a mentor" cards without source evidence.
- Do not call mentor opinion market validation.
- Do not skip user approval.

#### Acceptance criteria

- A Phase 3 evidence gap proposes customer interview outreach.
- A founder skill gap proposes mentor/advisor review.
- Outcome from customer interview can create `DIRECT` evidence only if user records actual interview details.
- Outcome from mentor review is not counted as customer validation.

#### Definition of Done

At least one real external-person loop works end to end and updates the ecosystem correctly.

---

## S3 - Make Post-Journey Valuable Enough To Pay For

### S3-1 - Replace generic 30/60/90 roadmap with venture-specific operating plan

**Priority:** P1  
**Why:** Current roadmap is better than before, but still too template-first. CEO doc expects rich next 30/60/90 days, not shallow list items.

#### What is wrong

Some roadmap items have good structure but still read like generic startup advice. Source summaries help, but titles and actions often do not feel uniquely derived from the user's venture.

#### What to change

Generate a personalized operating plan from:

- Phase 7 report
- validated evidence
- deliverables
- founder matrix
- blockers
- do-not-do warnings
- action history
- value zone status
- market validity
- business pillars

#### How to change

Backend:

Add `OperatingPlanService`.

It should produce:

```json
{
  "mode": "operations",
  "north_star": "...",
  "90_day_outcome": "...",
  "constraints": [],
  "do_not_do": [],
  "workstreams": [
    {
      "name": "Delivery System",
      "why": "...",
      "current_problem": "...",
      "target_state_30": "...",
      "target_state_60": "...",
      "target_state_90": "...",
      "metrics": [],
      "actions": [],
      "evidence_to_collect": []
    }
  ],
  "weekly_cadence": [],
  "decision_gates": [],
  "exports": []
}
```

Logic:

- If `phase7_report.what_broke` exists, make it a named workstream.
- If pricing/margin weak, make pricing review a workstream.
- If direct evidence weak, make validation workstream.
- If founder matrix shows time/energy/finance risk, cap roadmap ambition and show support needs.
- If funding mode, add readiness, target list, pitch review, first conversations.
- If stable mode, add monitoring, risk review, health check, maintenance cadence.

Frontend:

- Post-Journey page should show:
  - operating plan summary
  - 3-5 workstreams
  - 30/60/90 milestones per workstream
  - weekly operating rhythm
  - decision gates
  - "create actions" buttons for each milestone

#### Expected result

The final output feels like a personalized operating plan, not an AI report.

#### Must not happen

- Do not show vague metrics like "plan in place".
- Do not output "Bottleneck identified, root cause clear..." as if it is useful.
- Do not hide source fields behind technical labels like `PHASE_7_REPORT / what_broke`.
- Do not make 30/60/90 only three cards.

#### Acceptance criteria

- For demo_full, 90-day plan mentions specific Phase 7 facts.
- Each workstream has a concrete output.
- Each milestone has a measurable success metric.
- Each milestone can create a UserAction.
- UI labels evidence source in human language, not backend field names.

#### Definition of Done

Graduated user receives an operating plan that can drive the next 90 days of real work.

---

### S3-2 - Add "What changed since you started" transformation report

**Priority:** P1  
**Why:** CEO doc measures success by readiness, evidence, structure, and reduced risk. User needs to feel the transformation.

#### What is wrong

The app has deliverables and scores, but it does not clearly show the user's before/after journey.

#### What to change

Add a transformation report:

- initial founder/idea state
- validated venture state now
- assumptions killed
- assumptions validated
- evidence collected
- risks reduced
- remaining risks
- next operating mode
- artifacts produced
- real-world actions taken

#### How to change

Backend:

- Use `FirstSnapshotService`, Venture State, Evidence Ledger, VOS, Action history, deliverables.
- Add endpoint: `GET /api/v1/post-journey/transformation-report`.

Frontend:

- Add section in Post-Journey and export package.

#### Expected result

User can understand why the process was worth it.

#### Must not happen

- Do not overclaim traction if evidence is weak.
- Do not say "validated" when only draft.
- Do not hide missing evidence.

#### Acceptance criteria

- Report lists at least 5 concrete before/after changes for demo_full.
- Report lists remaining risks and do-not-do warnings.
- Report links to evidence/deliverables/actions.

#### Definition of Done

User sees a credible story of progress and what still needs work.

---

### S3-3 - Make Strategy Engine a decision cockpit, not a thin viewer

**Priority:** P1  
**Why:** User observed "Strategy Engine - 0 information, 0 use". CEO doc expects strategy to guide action.

#### What is wrong

Strategy Engine currently reads like a report preview / market validity viewer. It does not clearly answer:

- What strategic decision am I making?
- What evidence supports it?
- What are my options?
- What happens if I choose each option?
- What should I do next?

#### What to change

Reframe Strategy Engine around strategic decisions.

#### How to change

Backend:

Add `StrategyDecisionService`:

```json
{
  "current_strategy_question": "Should this venture scale, stabilize, pivot, or validate more?",
  "recommended_decision": "...",
  "decision_confidence": 72,
  "options": [
    {
      "id": "scale_carefully",
      "label": "Scale carefully",
      "pros": [],
      "risks": [],
      "evidence_for": [],
      "evidence_against": [],
      "required_before_start": [],
      "next_action": {}
    }
  ],
  "do_not_do": [],
  "missing_information": [],
  "decision_gate": "..."
}
```

Frontend:

- Show decision board:
  - Recommended path
  - Alternatives
  - Risks
  - Evidence for/against
  - Missing info
  - Create action / approve decision

#### Expected result

Strategy Engine becomes the place where user makes strategic choices with evidence.

#### Must not happen

- Do not duplicate Post-Journey page.
- Do not show generic strategy tips.
- Do not let AI override deterministic gate/blocker logic.

#### Acceptance criteria

- Strategy Engine shows a specific strategic question.
- It shows at least 2 alternatives with tradeoffs.
- It links evidence and do-not-do warnings.
- It can create or approve a UserAction.

#### Definition of Done

Strategy Engine has a distinct purpose: evidence-based strategic decision support.

---

## S4 - Upgrade Venture Map / Mind Map Into A Real Operating Graph

### S4-1 - Make Mind Map responsive full-width 2D flowchart

**Priority:** P1  
**Why:** Current flowchart still feels constrained and wastes desktop space. CEO ecosystem needs a clear venture dependency graph.

#### What is wrong

The current Mind Map can be too centered/narrow and require awkward scrolling. It does not yet feel like the central operating map of the venture.

#### What to change

Turn Mind Map into a responsive 2D venture flowchart that scales with viewport.

#### How to change

Frontend:

- Use full available app width after sidebar.
- No fixed narrow content wrapper.
- On desktop, layout graph in horizontal stages:
  1. Founder Base
  2. Venture Thesis
  3. Market Proof
  4. Business System
  5. Test Results
  6. Operating Mode
  7. Active Actions
- On mobile, stack stages vertically.
- Use CSS grid/flex with viewport-aware column widths.
- Avoid document-level horizontal scroll.
- If graph overflows inside its own canvas, provide zoom/fit controls instead of tiny central scrollbox.

Backend:

- Ensure nodes carry enough metadata:
  - status
  - evidence basis
  - missing items
  - source object
  - CTA
  - impact if stale/missing

#### Expected result

The graph helps user understand the venture system: what exists, what depends on what, what is blocked, and what action changes next.

#### Must not happen

- Do not create a decorative network graph with meaningless lines.
- Do not hide important text in tiny cards.
- Do not require horizontal document scrolling on 1920px desktop.

#### Acceptance criteria

- At 1920px, graph uses at least 70% of available content width.
- No document horizontal scroll.
- Each stage shows at least one real node when data exists.
- Clicking a node opens details with evidence/missing/action.
- Visual test covers desktop and mobile.

#### Definition of Done

Venture Map feels like a usable dependency graph, not a decorative page.

---

### S4-2 - Add "what changes if I edit this?" impact preview

**Priority:** P1  
**Why:** CEO doc wants the system to explain how input changes affect later decisions.

#### What is wrong

Change impact exists as backend service, but user does not consistently see how changes propagate through the ecosystem.

#### What to change

When a user edits a key answer/evidence/deliverable, show impact preview:

- affected nodes
- affected phase gates
- affected deliverables
- affected actions
- affected roadmap items
- warnings/blockers introduced

#### How to change

Backend:

- Standardize `ChangeImpactAnalyzer` output shape.
- Include `source_version_before` and `source_version_after`.

Frontend:

- Add impact modal to phase forms and evidence edits.
- Add "recent changes" lane in Venture Map.

#### Expected result

User understands system consequences.

#### Must not happen

- Do not scare users with vague warnings.
- Do not silently invalidate downstream artifacts.
- Do not let frontend infer impact locally.

#### Acceptance criteria

- Editing target customer shows which nodes/deliverables/actions become stale.
- Adding direct evidence shows which gate/value-zone/mind-map nodes are affected.
- Test verifies modal appears before committing high-impact change.

#### Definition of Done

The ecosystem explains causal impact, not just final state.

---

## S5 - Make Value Zone Strategic And Explainable

### S5-1 - Turn Value Zone into founder-market-fit decision surface

**Priority:** P1  
**Why:** CEO doc wants the platform to protect users from weak founder/idea/market fit, not just show a score.

#### What is wrong

Value Zone is deterministic and evidence-aware, but it still risks feeling like another score page.

#### What to change

Make Value Zone answer:

- Why this venture fits or does not fit this founder
- Which part is strongest
- Which part is dangerous
- What evidence would change the verdict
- What user should not do yet
- What action improves the fit

#### How to change

Backend:

Extend `ValueZoneService` output:

```json
{
  "verdict": "...",
  "strongest_fit": [],
  "weakest_fit": [],
  "critical_mismatch": [],
  "evidence_that_would_change_score": [],
  "next_fit_action": {},
  "do_not_do": [],
  "confidence_explanation": "..."
}
```

Frontend:

- Replace generic score emphasis with:
  - fit verdict
  - fit/mismatch matrix
  - evidence needed
  - next action
  - do-not-do warnings

#### Expected result

Value Zone becomes a decision tool, not a metric screen.

#### Must not happen

- Do not claim active validation from AI research.
- Do not hide weak founder constraints.
- Do not let score be the only output.

#### Acceptance criteria

- Value Zone shows "what would change this verdict".
- Direct/behavioral evidence visibly changes evidence basis.
- Founder matrix constraints affect fit explanation.
- E2E covers AI research vs direct evidence transition.

#### Definition of Done

User can understand whether this venture is a good fit and exactly what to do about it.

---

## S6 - Build VOS From Structural To Operational

### S6-1 - Complete VOS write paths

**Priority:** P1  
**Why:** Current VOS is honest as `v1_structural`, but CEO ecosystem needs operating records written by real events.

#### What is wrong

VOS has many models and endpoints, but not every record family is written by real product events.

#### What to change

For each VOS family, define product-event write paths:

- assumptions
- contacts
- outreach
- risks
- decisions
- relationships
- tasks
- documents
- metrics
- integrations
- approvals
- versions

#### How to change

Create table:

| Record | Created by | Updated by | Required test |
| --- | --- | --- | --- |
| AssumptionRecord | phase submit, outcome | evidence/outcome | action outcome validates assumption |
| ContactRecord | outreach target | reply/outcome | mentor/customer added |
| OutreachRecord | send/manual confirm | outcome/follow-up | sent action creates outreach |
| RiskRecord | blocker/warning | resolution | blocker creates risk |
| DecisionRecord | phase/post-journey decision | approval | operating mode decision |
| TaskRecord | roadmap/action | completion | roadmap creates task |
| DocumentRecord | export/artifact | version | generated plan stored |
| MetricRecord | meaningful activity | computed events | active user metric |
| IntegrationRecord | account connect | status change | connection state |
| ApprovalRecord | action/deliverable approve | immutable | approval audit |
| VersionRecord | source hash change | artifact change | stale artifact test |
| RelationshipRecord | mentor/customer/funder link | interaction | outreach creates relation |

#### Expected result

VOS becomes the memory of the venture, not just a schema.

#### Must not happen

- Do not mark `v1_full` until write paths and tests exist.
- Do not create records from fake/demo events in production paths.
- Do not create records without source object id.

#### Acceptance criteria

- `/api/v1/vos/summary` shows no missing write paths only when tests prove all write paths.
- Each record has provenance fields.
- Each record has at least one product event test.

#### Definition of Done

VOS can honestly upgrade from structural to operational/full only after write-path tests pass.

---

### S6-2 - Add VOS visible timeline

**Priority:** P2  
**Why:** CEO doc says the platform should remember what happened and where user left off.

#### What is wrong

VOS exists under the hood, but user does not see a coherent history.

#### What to change

Add a Venture Timeline page or panel:

- decisions made
- evidence added
- actions approved/executed
- outcomes recorded
- deliverables generated/approved
- blockers triggered/resolved
- source versions changed

#### How to change

Backend:

- Add `GET /api/v1/vos/timeline`.
- Merge records by timestamp with type-specific labels.

Frontend:

- Add timeline panel in Venture Profile or Dashboard.
- Filters: evidence, action, decision, risk, document.

#### Expected result

User can see their venture history and trace why the app recommends something.

#### Must not happen

- Do not show raw technical record names as main labels.
- Do not expose internal IDs without context.

#### Acceptance criteria

- Timeline shows at least 10 events for demo_full.
- Each event links to source page.
- Each event has human explanation.

#### Definition of Done

The product has a visible memory layer.

---

## S7 - Add Specialist Agent Layer Safely

### S7-1 - Create deterministic agent orchestration contract

**Priority:** P2  
**Why:** CEO doc describes specialized support/agents, but they must obey deterministic truth.

#### What is wrong

AI guardrails and context builder exist, but no true agent orchestration layer exists.

#### What to change

Add a safe agent interface:

- Risk Agent
- Mentor/Outreach Agent
- Funding Prep Agent
- Document Agent
- Follow-up Agent
- Evidence Review Agent
- Strategy Options Agent

#### How to change

Backend:

Create `AgentOrchestratorService`.

Rules:

- Inputs must come from `AIContextBuilder`.
- Agent output must be labeled:
  - `DRAFT`
  - `RECOMMENDATION`
  - `MISSING_EVIDENCE`
  - `RISK`
  - `ACTION_PROPOSAL`
- Agent may propose `UserAction`.
- Agent may draft content.
- Agent may not mark phase/gate/evidence/deliverable as truth.
- Agent may not execute external action.

Output shape:

```json
{
  "agent": "MENTOR_OUTREACH",
  "source_version": "...",
  "output_type": "ACTION_PROPOSAL",
  "content": {},
  "evidence_ids": [],
  "missing_evidence": [],
  "requires_approval": true,
  "blocked_by": []
}
```

#### Expected result

AI becomes useful without becoming the decision maker.

#### Must not happen

- Do not let LLM decide gates.
- Do not let LLM create evidence.
- Do not let LLM claim action execution.
- Do not call static heuristics "agent swarm".

#### Acceptance criteria

- Agent outputs always include source version and evidence/missing-evidence citations.
- Guard test verifies no agent output can change Venture State truth directly.
- At least one agent creates a proposed action pending approval.

#### Definition of Done

Agent layer is a proposal/drafting layer controlled by deterministic product rules.

---

## S8 - Improve Desktop UX Across The Ecosystem

### S8-1 - Create shared wide ecosystem layout

**Priority:** P1  
**Why:** Current app wastes wide screens and overuses vertical scrolling. This makes it feel less like a serious operator dashboard.

#### What is wrong

Many pages still use narrow wrappers or one/two-card vertical stacks. This makes complex information feel shallow and forces endless scrolling.

#### What to change

Create a shared `EcosystemPageShell` and `EcosystemGrid` pattern.

#### How to change

Frontend:

Add layout primitives:

- `EcosystemPageShell`
  - full width after sidebar
  - max width around 1800-1920px
  - responsive gutters
  - no centered narrow content for dashboards
- `EcosystemGrid`
  - supports 12-column desktop layout
  - 6-column tablet
  - 1-column mobile
- `KpiStrip`
- `DecisionPanel`
- `EvidencePanel`
- `ActionPanel`
- `TimelinePanel`

Apply first to:

- Dashboard
- Action Center
- Venture Map
- Value Zone
- Strategy Engine
- Post-Journey Cockpit
- Venture Profile

#### Expected result

The app feels like an operating system: dense, readable, wide, structured.

#### Must not happen

- Do not turn every page into decorative cards.
- Do not use huge landing-page typography inside app dashboards.
- Do not create horizontal document scroll.
- Do not break mobile.

#### Acceptance criteria

- At 1920px, primary content uses more than 70% of available width.
- No dashboard page has only one narrow central column unless content genuinely requires it.
- Visual tests cover desktop and mobile for core pages.
- Text does not overflow cards/buttons.

#### Definition of Done

Core ecosystem pages use a consistent wide operator layout.

---

### S8-2 - Redesign Dashboard around "What needs my attention now?"

**Priority:** P1  
**Why:** CEO doc says the platform must tell the user what next and why. Dashboard should be command center, not generic progress board.

#### What is wrong

Dashboard can still feel generic: next move, phase progress, broad widgets. It should be a control surface.

#### What to change

Dashboard should have clear zones:

1. Current venture status
2. Next responsible action
3. Blockers / do-not-do
4. Evidence health
5. Active actions / waiting responses
6. Operating plan / current mode
7. Recent changes
8. Key deliverables

#### How to change

Frontend:

Use 12-column layout:

- left 8 columns: next action + operating plan + current phase/workstream
- right 4 columns: blockers, evidence health, active waits
- lower rows: deliverables, timeline, value zone snapshot

Backend:

Add `DashboardService` contract that returns exactly dashboard sections from Venture State, not page-level recompute.

#### Expected result

User opens dashboard and knows what matters now.

#### Must not happen

- Do not show three buttons that go to same place without explaining difference.
- Do not duplicate Action Center exactly.
- Do not hide blockers below fold.

#### Acceptance criteria

- Dashboard has one primary CTA.
- Secondary CTAs are distinct and explain their purpose.
- Do-not-do warnings appear when relevant.
- Waiting external actions appear if any exist.

#### Definition of Done

Dashboard is the user's command center.

---

## S9 - Funding, Mentor, And Support Ecosystem

### S9-1 - Build support/funding readiness workflow

**Priority:** P2  
**Why:** CEO doc says the platform can help with funding docs/readiness, but must not guarantee funding.

#### What is wrong

Funding mode exists conceptually, but the actual workflow is thin.

#### What to change

Add a funding/support readiness workflow:

- readiness checklist
- missing materials
- evidence strength
- claims safe to make
- claims not safe to make
- target source types
- mentor/advisor review
- generated one-pager
- approval before outreach

#### How to change

Backend:

Add `FundingReadinessService`.

Output:

```json
{
  "status": "READY | PREP_REQUIRED | NOT_READY",
  "score": 0,
  "safe_claims": [],
  "unsafe_claims": [],
  "missing_materials": [],
  "target_source_types": [],
  "recommended_first_action": {},
  "export_package": {}
}
```

Frontend:

- Add Funding Readiness section to Post-Journey and Strategy Engine.
- Action Center can create funding review / mentor review / one-pager actions.

#### Expected result

Funding mode becomes a real path, not a label.

#### Must not happen

- Do not promise funding.
- Do not produce investor claims unsupported by evidence.
- Do not send funding outreach without approval.

#### Acceptance criteria

- Funding-ready demo shows readiness package.
- Weak-evidence user sees prep-required with missing items.
- Export package labels unsafe claims.

#### Definition of Done

Funding support is evidence-aware, honest, and action-linked.

---

### S9-2 - Add professional referral/safety routing

**Priority:** P2  
**Why:** CEO doc says legal/tax/medical/regulatory risks require external professionals.

#### What is wrong

Safety guidance exists, but professional referral flow is not a full product path.

#### What to change

When certain blockers/risks appear, route user to professional referral/preparation flow.

#### How to change

Backend:

- Add risk categories:
  - legal
  - tax
  - medical
  - regulated industry
  - financial distress
  - mental/health overload
- `VentureSafetyGuidanceService` returns:
  - reason
  - what platform can help with
  - what platform cannot advise on
  - documents/questions to prepare
  - referral action type

Frontend:

- Add Safety/Referral panel in Dashboard and Action Center.

#### Expected result

User is protected and prepared for the right external help.

#### Must not happen

- Do not give professional legal/tax/medical advice.
- Do not use fear language.
- Do not block without giving a safe alternative path.

#### Acceptance criteria

- Hard blocker produces referral/prep action.
- Referral action creates checklist artifact.
- User can mark external consultation outcome.

#### Definition of Done

Safety blockers route users into constructive support, not dead ends.

---

## S10 - Product Metrics And CEO Success Criteria

### S10-1 - Build meaningful active user dashboard

**Priority:** P2  
**Why:** CEO doc defines weekly active user strictly by meaningful action, not login.

#### What is wrong

`MeaningfulActivityService` exists, but product/admin surfaces do not make CEO metrics operational.

#### What to change

Expose metrics:

- time to first meaningful action
- actions proposed/approved/executed
- outcomes recorded
- evidence from outcome
- phase validations
- deliverables approved
- exports created
- blocker compliance
- readiness improvement over 90 days

#### How to change

Backend:

- Add `/api/v1/metrics/user-activity`
- Add `/api/v1/metrics/admin-summary` with privacy thresholds

Frontend:

- User dashboard: personal progress metrics.
- Admin/internal dashboard: aggregate only with privacy rules.

#### Expected result

The product can measure whether it actually creates founder progress.

#### Must not happen

- Do not count logins or page views as success.
- Do not expose individual user data in aggregates.

#### Acceptance criteria

- Meaningful actions match CEO definition.
- Dashboard distinguishes "opened app" from "did meaningful work".
- Benchmark aggregate hidden under min sample threshold.

#### Definition of Done

The product can prove action-based engagement.

---

## S11 - Testing Standard Going Forward

### S11-1 - Add "all-clicks" product QA suite

**Priority:** P0 for future releases  
**Why:** User should not be the QA department.

#### What is wrong

Tests exist but can still miss broken buttons, duplicate CTAs, empty pages, and no-op approvals.

#### What to change

Create a Playwright suite that clicks every visible primary/secondary CTA on core pages for each user state.

#### How to change

Test users:

- new user
- phase 1 complete only
- draft phase 3 no evidence
- validated phase 3 evidence
- demo_full graduated

Core pages:

- Dashboard
- Assessment
- Phase pages
- Evidence Ledger
- Action Center
- Venture Profile
- Strategy Engine
- Post-Journey
- Mind Map
- Value Zone
- AI Insights
- Connected Accounts
- Privacy/Consent

Assertions:

- no console errors
- no 404
- no blank page
- no button no-op unless explicitly disabled
- if action button changes backend state, assert state changed
- if route button navigates, assert expected route
- if modal opens, assert modal content

#### Expected result

Broken CTAs are caught before user reports them.

#### Must not happen

- Do not only smoke-test page load.
- Do not click destructive actions without test fixture isolation.
- Do not accept "button exists" as success.

#### Acceptance criteria

- Each core page has a CTA map.
- Each CTA has an expected behavior.
- Suite runs in Docker.
- Failures include screenshot/video.

#### Definition of Done

Every visible product action is either tested, disabled with reason, or intentionally excluded with documented reason.

---

### S11-2 - Add "no fake ecosystem" guard tests

**Priority:** P0  
**Why:** CEO doc explicitly rejects fake automation and static polished surfaces.

#### What is wrong

It is easy to accidentally add demo/static/mock UI while making the app look richer.

#### What to change

Add guard tests that scan source and runtime:

- no hardcoded demo recommendation on core pages
- no "Not captured" final output for demo_full
- no static mentor/funding cards unless integration unavailable label is shown
- no action marked executed without approval/receipt/manual confirmation
- no AI output treated as canonical truth

#### How to change

Extend `mock-guard.spec.js` and backend tests.

#### Expected result

The app cannot regress into AI-slop/static-demo behavior.

#### Must not happen

- Do not ban all fixture data in tests.
- Do not ban explicit demo seed files.
- Do not allow production UI to silently use fixture outputs.

#### Acceptance criteria

- Guard fails if core page contains hardcoded venture-specific demo text outside test seeds.
- Guard fails if live route returns mocked external execution.
- Guard fails if AI output updates gate/evidence truth.

#### Definition of Done

Production app paths are honest about data source and execution mode.

---

### S11-3 - Add visual/responsive regression suite for operator layout

**Priority:** P1  
**Why:** The user specifically called out bad use of screen width and endless vertical scrolling.

#### What is wrong

Visual tests currently cover some pages, but not enough layout behavior.

#### What to change

Add layout assertions:

- desktop width usage
- no document horizontal scroll
- no tiny central dashboard on 1920px
- mobile stacks cleanly
- important panels above fold
- buttons/text do not overflow

#### How to change

In `visual.spec.js`, add:

- Dashboard desktop/mobile
- Action Center desktop/mobile
- Mind Map desktop/mobile
- Strategy Engine desktop/mobile
- Post-Journey desktop/mobile
- Value Zone desktop/mobile

Use pixel/box assertions:

```js
const shell = page.getByTestId('ecosystem-page-shell')
const box = await shell.boundingBox()
expect(box.width).toBeGreaterThan(1300)
expect(await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)).toBe(false)
```

#### Expected result

The app stops drifting into narrow-card layouts.

#### Must not happen

- Do not snapshot unstable animated decorative elements.
- Do not make tests brittle to exact text wrapping.

#### Acceptance criteria

- Core pages have desktop and mobile visual tests.
- Wide pages use wide layout.
- No document-level horizontal scroll.

#### Definition of Done

Responsive operator layout is protected by tests.

---

# Final Priority Order For Claude

Do not implement randomly. Follow this order:

1. **S0-1:** Run Docker baseline and record truth.
2. **S0-2:** Cross-surface single-source-of-truth E2E.
3. **S1-1:** Approval must produce visible artifact/result.
4. **S1-2:** Action outcome must update Evidence/VOS/Venture State and show "what changed".
5. **S1-3:** Follow-up engine.
6. **S3-1:** Personalized operating plan, not generic 30/60/90 cards.
7. **S3-3:** Strategy Engine as decision cockpit.
8. **S4-1:** Responsive full-width Venture Map flowchart.
9. **S5-1:** Value Zone as founder-market-fit decision surface.
10. **S8-1 / S8-2:** Shared wide ecosystem layout and dashboard command center.
11. **S2-1 / S2-2:** Integration capability spine and outreach MVP.
12. **S6-1 / S6-2:** VOS write paths and visible timeline.
13. **S7-1:** Specialist agent orchestration.
14. **S9-1 / S9-2:** Funding/support and professional referral workflows.
15. **S10-1:** Meaningful activity/product metrics.
16. **S11:** QA hardening for all future work.

---

# Non-Negotiable Rules

1. Venture State is the product truth.
2. Evidence Ledger is the validation currency.
3. AI is not the decision maker.
4. Founder approves external actions.
5. No external execution without receipt or manual confirmation.
6. No phase unlock from frontend progress.
7. No "validated" claims from AI/desk research alone.
8. No generic final output for a paid product.
9. No raw backend field names as user-facing explanation.
10. Every delivered product change needs Docker backend test and Playwright coverage.

---

# Product North Star

The user should be able to say:

> I came in with an uncertain idea. The platform helped me understand whether I should build it, what evidence I needed, who I needed to talk to, what not to do yet, what documents/actions to prepare, what to approve, what happened after I acted, what changed in my venture state, and what I should do next.

If a feature does not move the product toward that sentence, it is probably cosmetic or secondary.
