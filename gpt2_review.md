# GPT2 Review - Best Combined Plan From `gpt_review.md` + `claude_review.md`

Date: 2026-05-13
Repo: `E:\GIT\001-Changepreneurship`
Inputs compared:

- `gpt_review.md`
- `claude_review.md`
- `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt`
- current codebase structure and test observations

## Why This File Exists

This is the cleaned, combined, more accurate version of the GPT and Claude reviews.

Claude's review is strong on CEO document breadth: sector system, founder overlays, longitudinal outcomes, CRM, opportunity pipeline, commitment gates, financial runway and operating rhythm.

GPT's review is stronger on current code reality and immediate engineering order: red test baseline, source-of-truth drift, VOS overclaiming, lack of real external action proof, and operational write paths.

This file combines both:

1. Keep Claude's broad CEO coverage.
2. Keep GPT's stricter codebase validation and priority order.
3. Correct stale or overconfident claims.
4. Convert everything into implementation-ready tasks for Claude.

## Corrections To Claude Review

Claude's review contains useful strategy, but these points must be corrected before coding:

1. CEO document metadata is stale.
   - Claude says the CEO document has 21,610 lines and review date 2025.
   - Current inspected document has 22,856 lines.
   - Current date is 2026-05-13.

2. Some "not implemented" claims are too absolute.
   - CRM/contact records exist partially through VOS records and ecosystem/action records, but not as a complete operational CRM.
   - External connections exist, but real connected-account execution is not proven.
   - Consent exists, but full data inventory/export/delete is incomplete.
   - Score freshness exists partially through stale evidence/re-entry, but not as a unified score freshness model.

3. Sprint order needs correction.
   - Claude starts with onboarding/sector/longitudinal.
   - That is valuable, but dangerous before the test baseline and source-of-truth consistency are green.
   - CEO Section 13 says trusted action, permissions, traceability and safe execution are top engineering priority.

4. VOS module count needs careful language.
   - Code currently exposes 12 VOS record families structurally.
   - CEO describes a larger VOS ecosystem/module set.
   - Do not claim "VOS full" until product events actually write records and tests prove it.

## Combined Executive Verdict

The platform is no longer a small input-output assessment app.

It has a serious ecosystem skeleton:

- 7 phase structure
- canonical venture state
- phase gates
- blockers
- evidence ledger
- VOS records
- action lifecycle
- safety guidance
- re-entry service
- mind map
- value zone
- cockpit/dashboard
- consent logs
- connected account model
- AI context and guardrails

But it is not yet the full CEO-grade Venture Operating System.

The biggest remaining gap is operational trust:

- tests are not fully green
- surfaces can still drift
- VOS record types are structurally present but not all have write paths
- real external action through a connected account is not proven
- score freshness/confidence is not unified
- founder/sector personalization is thin
- privacy/export/delete/benchmark controls are incomplete
- longitudinal outcome tracking is missing

Honest current maturity:

| Area | Current status | Maturity |
| --- | --- | --- |
| Seven phases | Structurally implemented | 70-80% |
| Canonical venture state | Strong base, needs stricter tests | 70-75% |
| Evidence gates | Real and important | 70% |
| Cross-surface consistency | Improved but not guaranteed | 55-65% |
| VOS record-first architecture | Structural, not fully operational | 45-55% |
| Trusted action system | Policy and sandbox exist, real proof missing | 40-50% |
| Re-entry/staleness | Good base | 60-70% |
| Score freshness/confidence | Partial | 35-45% |
| Founder/sector intelligence | Thin | 25-35% |
| Commitment gates | Partial safety warnings, not full gate system | 35-45% |
| First 15-minute onboarding | Partial | 35-45% |
| Privacy/data control | Partial | 40-50% |
| Benchmark/outcome engine | Early | 15-25% |
| Longitudinal KPI system | Missing | 0-10% |

## Non-Negotiable Engineering Order

Claude must not start with new shiny UI or broad new models before these are true:

1. Docker baseline is green.
2. Phase/evidence/deliverable truth is canonical across dashboard, phase pages, mind map, value zone and action center.
3. VOS record claims are honest.
4. No external action can be called successful without approval, permission check and receipt.

The CEO document is not asking for a prettier dashboard first. It is asking for a system that reduces avoidable failure through structured, safe, evidence-based action.

---

# Sprint 0 - Stabilize Truth And Tests

## S0-1 - Restore Green Docker Baseline

### Problem

The platform cannot be treated as a trusted VOS while CEO-critical tests are red.

Known issues to investigate:

- `smoke.spec.js`
  - demo/full fixture expects phase 4 deliverable but receives missing deliverable.
  - VOS summary test expects old `v0_partial` while backend returns `v1_structural`.
  - draft phase 3 fixture expects `DRAFT_COMPLETE` but backend returns `BLOCKED`.
- `mindmap-valuezone.spec.js`
  - multiple auth failures likely caused by mismatch between test token setup and frontend session storage.

### Required Solution

Make the tests green by fixing real fixture/test contracts. Do not delete assertions. Do not hardcode frontend results.

### Files To Inspect First

- `playwright/tests/smoke.spec.js`
- `playwright/tests/mindmap-valuezone.spec.js`
- `playwright/global-setup.js`
- `changepreneurship-backend/seed_demo_full.py`
- `changepreneurship-backend/seed_draft_phase3.py`
- `changepreneurship-backend/src/routes/vos.py`
- `changepreneurship-backend/src/services/venture_state_service.py`
- `changepreneurship-enhanced/src/services/api.js`

### Implementation Logic

1. Fix canonical phase ids.
   - Use `market_research` for Phase 3.
   - Remove or translate legacy ids such as `market_validation` in fixtures.

2. Fix fixture intent.
   - If the fixture is meant to be `DRAFT_COMPLETE`, seed all prerequisite phase records needed for that status.
   - If evidence is intentionally missing and CEO rules say it must be blocked, rename the test and assert `BLOCKED`.

3. Fix VOS version contract.
   - Current honest runtime value is `v1_structural`.
   - Keep `v1_full` reserved for when every VOS record type has real product-event write paths and tests.
   - Clean stale docstrings in `routes/vos.py`.

4. Fix Playwright auth.
   - Tests must authenticate the same way the frontend expects.
   - If `api.js` stores the token in `sessionStorage`, the test must set that exact key or use real login.
   - Do not rely on direct API headers for UI pages unless the frontend reads them.

### Acceptance Criteria

- `guard.spec.js` passes.
- `action-lifecycle.spec.js` passes.
- `platform-source-of-truth.spec.js` passes.
- `ecosystem-source-of-truth.spec.js` passes.
- `smoke.spec.js` passes.
- `mindmap-valuezone.spec.js` passes or has only explicitly justified skips.

### Definition Of Done

- Claude reports exact Docker commands and output.
- Every fixture change is explained.
- No CEO-critical assertion was removed.

### Verification

```bash
docker compose exec backend pytest
docker compose exec playwright npx playwright test playwright/tests/guard.spec.js
docker compose exec playwright npx playwright test playwright/tests/action-lifecycle.spec.js
docker compose exec playwright npx playwright test playwright/tests/platform-source-of-truth.spec.js
docker compose exec playwright npx playwright test playwright/tests/ecosystem-source-of-truth.spec.js
docker compose exec playwright npx playwright test playwright/tests/smoke.spec.js
docker compose exec playwright npx playwright test playwright/tests/mindmap-valuezone.spec.js
```

## S0-2 - Lock One Source Of Truth Across All Surfaces

### Problem

User reported examples where one surface says Phase 2 is complete and another says it is not, or evidence counts differ. CEO doctrine does not allow this. A living ecosystem cannot have multiple truths.

### Required Solution

Make `VentureStateService` the canonical source for:

- phase status
- phase lock/unlock
- draft vs validated completion
- evidence counts
- stale evidence
- blockers
- deliverable status
- next required action
- external readiness

### Implementation Logic

1. Add backend contract tests for `VentureStateService`.
2. Add or extend Playwright cross-surface tests.
3. Compare same seeded user across:
   - dashboard/cockpit
   - phase page
   - mind map
   - value zone
   - evidence ledger
   - action center
4. Remove frontend-only gate truth.
   - No localStorage gate truth.
   - No URL param gate truth.
   - No assessment progress gate truth.
   - Frontend may format backend state, not invent it.

### Acceptance Criteria

- Same user has identical phase/evidence truth across all surfaces.
- If backend says `BLOCKED`, no surface says completed.
- If backend says evidence count is 1, no surface shows a different count.
- Stale evidence is stale everywhere.

### Definition Of Done

- One cross-surface source-of-truth test exists and passes.
- Claude lists every frontend file where local truth was removed.
- Any remaining local calculation is documented as display-only.

---

# Sprint 1 - Make VOS Operational, Not Just Structural

## S1-1 - VOS Operational Status And Write Paths

### Problem

`/api/v1/vos/summary` currently presents all record types as implemented, but many record types are only models/read endpoints. CEO Section 5 requires a record-first architecture where documents, dashboards and reports are views over living records.

### Required Solution

Add operational status per VOS record type and wire missing write paths.

### Files To Inspect

- `changepreneurship-backend/src/models/vos_records.py`
- `changepreneurship-backend/src/services/vos_record_service.py`
- `changepreneurship-backend/src/routes/vos.py`
- `changepreneurship-backend/src/routes/actions.py`
- `changepreneurship-backend/src/routes/safety.py`
- `changepreneurship-backend/src/routes/deliverables.py`
- `changepreneurship-backend/src/models/external_connection.py`

### Required Service Methods

Add if missing:

- `record_relationship_created`
- `record_relationship_updated`
- `record_integration_connected`
- `record_integration_revoked`
- `record_document_generated`
- `record_document_approved`
- `record_document_exported`
- `record_document_superseded`
- `record_version_created`
- `record_version_superseded`
- `record_task_created`
- `record_task_completed`
- `record_metric_observed`

### Product Event Mapping

- Connected account created -> IntegrationRecord.
- Connected account revoked/deleted -> IntegrationRecord status update.
- Action proposed -> TaskRecord.
- Action approved -> ApprovalRecord.
- Action executed -> TaskRecord + MetricRecord.
- Outreach action -> Contact/Relationship/Outreach records.
- Deliverable generated -> DocumentRecord.
- Deliverable approved -> ApprovalRecord + VersionRecord.
- Deliverable exported -> frozen VersionRecord + export metadata.
- Evidence updated after approval -> affected document marked stale.

### API Contract

Extend `/api/v1/vos/summary` with:

```json
{
  "version": "v1_structural",
  "record_operational_status": {
    "assumptions": {
      "model_exists": true,
      "read_endpoint_exists": true,
      "write_path_exists": true,
      "last_written_at": "..."
    }
  }
}
```

### Acceptance Criteria

- No record type is called complete without a write-path test.
- `v1_structural` remains until all record types are operational.
- `v1_full` is not used yet.
- VOS summary clearly distinguishes structural vs operational.

### Definition Of Done

- Backend tests create real product events and assert VOS records.
- `routes/vos.py` docstring is cleaned.
- Claude reports which record types are fully operational and which are still structural.

## S1-2 - Document Versioning And Approval Freeze

### Problem

CEO Section 5 says documents are living views until approved/exported. Once approved or exported, they need controlled versioning and stale/superseded logic.

### Required Solution

Implement explicit document lifecycle:

- `INTERNAL_VIEW`
- `DRAFT`
- `REVIEW_REQUIRED`
- `APPROVED`
- `EXTERNAL_READY`
- `EXPORTED`
- `STALE`
- `SUPERSEDED`
- `BLOCKED`

### Rules

- Internal views may auto-update from records.
- Approved docs are frozen.
- Exported docs are frozen forever.
- New export creates a new VersionRecord.
- If underlying evidence/assumption/risk changes, approved docs become `STALE` or require re-approval.
- External-ready requires approval, freshness and no hard blockers.

### Acceptance Criteria

- Editing evidence after approval marks affected document stale.
- Exported version content does not change retroactively.
- New export creates a new VersionRecord.
- UI shows version, approval state and stale reason.

### Definition Of Done

- Backend tests cover approve, export, stale and supersede.
- Deliverables UI shows lifecycle state.
- VOS VersionRecord write path exists.

---

# Sprint 2 - Trusted Action System Proof

## S2-1 - One Real, Narrow, Traceable External Action Path

### Problem

CEO Section 13.2 says the platform's most important engineering proof is a trusted action system. Current code has action lifecycle, policy service, connected account model and sandbox executor, but no proven real connected-account execution path.

### Required Solution

Implement one narrow external action path end to end.

Recommended first proof:

- validation outreach email through a development-safe provider/test mode, or
- MicroMentor/search mentor flow if safer with current code.

Do not implement many integrations. Implement one path fully and honestly.

### Required Lifecycle

`PROPOSED -> APPROVED -> CONNECTION_CHECKED -> PERMISSION_CHECKED -> EXECUTING -> EXECUTED -> OUTCOME_RECORDED`

If live execution is unavailable:

`PROPOSED -> APPROVED -> MANUAL_SEND_REQUIRED`

### Implementation Logic

1. Add executor adapter interface:
   - `can_execute(action, connection)`
   - `prepare_payload(action)`
   - `execute(action, connection, idempotency_key)`
   - `record_receipt(result)`

2. Add one concrete executor:
   - supports Docker test mode
   - produces deterministic test receipt or provider receipt
   - is idempotent
   - refuses stale actions
   - refuses unapproved actions

3. Update `ActionExecutionPolicyService`.
   - `LIVE_EXTERNAL_SEND` only when executor exists.
   - Otherwise return `MANUAL_SEND_REQUIRED` or `CONNECTION_REQUIRED` honestly.

4. Update Action Center UI.
   - Show connection status.
   - Show required permission.
   - Show why live execution is or is not available.
   - Show receipt after execution.

5. Write VOS records.
   - TaskRecord
   - ApprovalRecord
   - IntegrationRecord
   - MetricRecord
   - Relationship/Outreach record where relevant

### Acceptance Criteria

- Execution without connection is blocked.
- Execution with insufficient permission is blocked.
- Execution with stale action is blocked.
- Unapproved action cannot execute.
- Approved action with valid connection executes or produces manual-send state honestly.
- Successful execution creates receipt and audit trail.
- UI shows receipt and next responsible action.

### Definition Of Done

- Tests cover missing connection, insufficient permission, stale action, unapproved action, approved execution and duplicate/idempotency.
- No sandbox result is described as real external execution.
- Claude reports exact executor chosen and why.

---

# Sprint 3 - Guidance, Cockpit And First 15 Minutes

## S3-1 - Causal Guidance Service

### Problem

The user needs to understand what to do next, why, what it unlocks, what is blocked and what changed. The current cockpit is a useful start, but not a full causal guidance layer.

### Required Solution

Create backend guidance service and reusable frontend panel.

### Backend

Add:

- `changepreneurship-backend/src/services/venture_guidance_service.py`
- `GET /api/v1/venture/guidance`

Response must include:

- current position
- what changed
- one next responsible action
- why now
- expected effect
- unlocks
- blocked by
- risk reduced
- do not do yet
- pending approvals
- stale items
- source state version

### Frontend

Add:

- `changepreneurship-enhanced/src/components/VentureGuidancePanel.jsx`

Use it in:

- dashboard/cockpit
- phase page
- mind map
- value zone
- action center

### Acceptance Criteria

- User sees one clear next action.
- UI explains why that action matters.
- UI explains what it unlocks or protects.
- UI shows what not to do yet.
- Guidance is consistent across at least three surfaces.

### Definition Of Done

- Backend tests for blocked phase, stale evidence, pending approval, no evidence and approved action.
- Playwright cross-surface guidance test.

## S3-2 - CEO-Grade Cockpit Upgrade

### Problem

CEO says every login should immediately answer: where am I, what changed, what matters, what is next, what is blocked, what needs approval, what should not be done.

### Required Solution

Upgrade cockpit/dashboard as an operational command center.

### Must Show

- current venture state
- one next responsible action
- why this action matters
- what changed since last visit
- blockers and unlock conditions
- pending approvals
- stale evidence/documents
- external action status/receipts
- what not to do yet
- VOS record health

### Acceptance Criteria

- User can understand current state in under 30 seconds.
- Dashboard and mind map agree.
- Dashboard and action center agree.
- No frontend-only truth.

### Definition Of Done

- Playwright screenshot checks desktop and mobile.
- Cross-surface source-of-truth test passes.

## S3-3 - First 15-Minute CEO Onboarding

### Problem

CEO Section 3.1-3.2 describes a specific first experience. It is not a generic form. It must create useful orientation and one next action within 10-15 minutes.

### Required Solution

Upgrade onboarding into an initial orientation flow.

### Flow Must Include

1. Promise and warning.
2. Starting point selection:
   - no idea
   - rough idea
   - already building
   - already selling
   - stuck
   - restarting after failure
   - side hustle
   - team venture
   - regulated/high-risk venture
3. Privacy/data explanation.
4. AI role explanation.
5. Permission to begin first check.
6. High-signal questions:
   - current stage
   - goal
   - idea/problem
   - target user
   - evidence
   - runway
   - time capacity
   - biggest fear/risk
   - legal/regulatory sensitivity
7. Initial Orientation Snapshot:
   - current starting point
   - founder-readiness signal
   - idea-clarity signal
   - evidence signal
   - main risk
   - recommended next step
   - what not to do yet

### Acceptance Criteria

- New user gets a useful snapshot before full assessment.
- Snapshot is persisted.
- Snapshot is visible in cockpit.
- Snapshot feeds VentureState.
- Low runway/high-risk answers trigger safer route.

### Definition Of Done

- Backend tests for snapshot computation.
- Playwright happy path.
- Playwright edge path for low runway or regulated venture.

---

# Sprint 4 - Founder/Sector Intelligence And Score Freshness

## S4-1 - Founder Operating Matrix V1

### Problem

Current user type detection is too thin for CEO Section 6.3. Founder types must be overlays that affect routing, tone, benchmarks, dashboard modules and support paths.

### Required Solution

Implement Founder Operating Matrix V1.

### Required Output

- primary founder overlay
- secondary overlays
- confidence
- evidence used
- recommended support style
- routing modifiers
- benchmark cohort hints
- caution checks
- user correction/confirmation state

### Required Overlays

Support at least:

- first-time founder
- repeat founder
- failed/restart founder
- side-hustle founder
- full-time founder
- necessity founder
- opportunity founder
- domain expert
- technical founder
- nontechnical founder
- commercial founder
- operations founder
- creative founder
- impact founder
- academic/deep-tech founder
- accidental founder
- freelancer/solo founder
- team founder
- corporate-transition founder
- low-resource founder
- overachiever founder
- cautious/over-analytical founder
- overconfident/under-validated founder
- returning founder
- portfolio founder
- neurodiverse founder
- immigrant/cross-cultural founder
- socially isolated founder
- regulated-sector founder
- unknown/hybrid

### Acceptance Criteria

- Matrix affects routing/guidance/safety, not just labels.
- User can confirm/correct inference.
- Low confidence becomes unknown/hybrid, not fake certainty.
- VentureState exposes matrix summary.

### Definition Of Done

- Backend tests for at least 8 overlays.
- Venture Profile UI shows matrix with reason and confidence.
- Benchmarks only use matrix when confidence is sufficient.

## S4-2 - Sector Classification System V1

### Problem

CEO Section 6.3 requires sector families because freshness, benchmarks, legal review, routing and templates differ by sector.

### Required Solution

Add sector classification and venture profile fields.

### Required Sector Families

Support at least:

- local services/trades
- professional services/consulting
- software/SaaS/AI
- e-commerce/retail
- food/hospitality
- education
- health/wellness/care
- creative/media
- social impact/nonprofit
- climate/sustainability
- real estate/property
- logistics/mobility
- manufacturing/hardware
- deep-tech/research
- finance/insurance/fintech
- legal/compliance
- HR/recruitment
- marketplaces/communities
- tourism/events
- agriculture/land
- government/civic
- wholesale/import/export
- cybersecurity/privacy
- franchising/licensing
- hybrid/unknown

### Implementation Logic

- Add `sector_family_code` to venture profile/state.
- Add `sector_classification_service.py`.
- Add professional review triggers for regulated/high-risk sectors.
- Add freshness rule hints per sector.
- Add benchmark cohort key from founder overlay + sector + phase.

### Acceptance Criteria

- Sector is collected or inferred.
- User can correct/confirm sector.
- Regulated sector triggers professional review guidance.
- Sector feeds score freshness and benchmark confidence.

### Definition Of Done

- Backend tests for at least 6 sector families.
- UI shows sector in Venture Profile.
- VentureState exposes sector summary.

## S4-3 - Score Freshness, Confidence And History

### Problem

CEO Section 6.2 requires score, confidence and freshness to be separate. Current stale evidence/re-entry logic is not enough.

### Required Solution

Create unified score freshness/history layer.

### Model Or Service Output

Each dimension should expose:

- dimension name
- score/status
- confidence
- freshness state: `CURRENT | AGING | STALE | EXPIRED`
- last evidence/update timestamp
- stale/expired timestamp
- trend: improving/declining/stable/volatile/unknown
- reason
- affected documents
- unlock action

### Implementation Logic

- Add `score_freshness_service.py`.
- Add `ScoreHistoryRecord` if persistent history is needed.
- Integrate with VentureState.
- Integrate with re-entry.
- Integrate with deliverable staleness.
- Integrate with action permissions, so stale docs cannot be sent externally.

### Acceptance Criteria

- Old market evidence makes market validity stale.
- Stale score marks related docs as needing review.
- Expired score cannot unlock external-ready state.
- Sensitive dimensions avoid raw-number-first messaging.

### Definition Of Done

- Backend tests for current, aging, stale and expired.
- UI shows freshness/confidence beside relevant scores.
- Document staleness cascade is tested.

---

# Sprint 5 - Safety Depth: Financial Runway, Commitment Gates, Not-Ready Tracks

## S5-1 - Financial Runway Model

### Problem

Financial readiness is one of the strongest CEO hard blockers. Current signals exist in assessments/rules, but there is no dedicated runway model with freshness.

### Required Solution

Add financial runway record and service.

### Required Model

`FinancialRunwayRecord`:

- user_id
- venture_id
- monthly_income_range or monthly_income
- monthly_fixed_costs
- monthly_variable_costs
- savings_range or savings
- debt_pressure
- debt_monthly_repayment
- runway_weeks
- confidence
- last_updated
- stale_at
- notes

Use ranges for sensitive fields where appropriate.

### Required Service

`financial_runway_service.py`:

- `update_runway(user_id, data)`
- `get_runway_status(user_id)`
- `get_block_signals(user_id)`
- `get_freshness_state(user_id)`

### Integrations

- `path_decision_engine.py`
- `phase_gate_evaluator.py`
- `venture_state_service.py`
- `venture_safety_guidance_service.py`
- dashboard/cockpit

### Acceptance Criteria

- Runway stale after 28 days.
- Low runway blocks or reroutes high-spend actions.
- Dashboard shows runway status without shaming.
- User gets allowed path and unlock action.

### Definition Of Done

- Backend tests for low/medium/healthy/stale runway.
- UI update form exists.
- High-spend commitment gates use runway.

## S5-2 - Commitment Gates

### Problem

CEO Section 3.7 requires warnings before irreversible/external commitments. Current safety service has warnings but not a complete commitment gate system.

### Required Solution

Add commitment gate model/service or extend safety service explicitly.

### Gate Types

- quit job
- incorporate/register company
- take loan
- accept investment
- hire person
- sign lease
- buy inventory
- pay for development
- launch publicly
- collect personal data
- enter regulated sector
- send pitch deck externally
- accept donations/grants

### Warning Levels

- info
- advisory
- soft block
- hard block
- hard stop

### Acceptance Criteria

- High-stakes action triggers gate evaluation.
- Gate returns reason, consequence, allowed path and unlock condition.
- Hard stop cannot be bypassed by AI.
- Soft block can proceed only with explicit user acknowledgement if allowed.

### Definition Of Done

- Backend tests for at least 5 gate types.
- UI modal/card shows CEO-style message.
- Action Center uses gate before approval/execution.

## S5-3 - Not-Ready Preparation Tracks

### Problem

CEO Section 4.8 says "not ready" must never be a dead end. It must become a safer route forward.

### Required Solution

Implement preparation tracks.

### Required Tracks

- financial stabilization
- time capacity rebuilding
- personal stability/burnout prevention
- idea clarification
- market validation
- mentor/advisor
- professional review
- founder-idea fit rework
- accountability reset

### Each Track Must Include

- name
- reason user is routed here
- specific tasks
- estimated duration
- what remains allowed
- unlock condition
- re-entry condition

### Acceptance Criteria

- Hard/soft blockers route to a track when appropriate.
- Track generates actionable tasks.
- Completing unlock task triggers re-evaluation.
- Dashboard shows active track.

### Definition Of Done

- Backend tests for at least 4 tracks.
- UI displays active track and unlock condition.

---

# Sprint 6 - CRM, Opportunity Pipeline And Operating Rhythm

## S6-1 - CRM / Relationship Management V1

### Problem

CEO VOS requires contact, network and relationship tracking. Current VOS has partial records, but no complete CRM workflow.

### Required Solution

Build CRM V1 using existing VOS record patterns where possible. Do not create a second source of truth disconnected from VOS.

### Required Capabilities

- add/update contact
- relationship type: customer, mentor, investor, partner, co-founder, advisor, freelancer, other
- contact source
- last contact date
- interaction history
- outreach status
- response received
- relationship strength/status
- stale contact detection

### Integrations

- Action Center
- VOS RelationshipRecord / ContactRecord if present
- Outreach execution receipts
- Re-entry service
- guidance service

### Acceptance Criteria

- Executed outreach logs interaction automatically.
- Stale contacts surface as next action.
- Mentor/co-founder candidates can be flagged.
- CRM records appear in VOS summary.

### Definition Of Done

- Backend CRUD tests.
- UI list/pipeline exists.
- Outreach action creates relationship/contact record.

## S6-2 - Opportunity Pipeline V1

### Problem

CEO VOS needs tracking for grants, customers, investors, partnerships, accelerators and programs.

### Required Solution

Add opportunity pipeline using VOS/event records.

### Required Fields

- opportunity type
- name
- source
- status
- deadline
- estimated value/range
- notes
- linked action
- linked contact
- stale/expired state

### Acceptance Criteria

- User can add/update/archive opportunities.
- Deadline within 14 days creates next action.
- Expired opportunities auto-archive or are flagged.
- Opportunity appears in cockpit/guidance when relevant.

### Definition Of Done

- Backend tests for create/update/expire/archive.
- UI pipeline view exists.

## S6-3 - Operating Rhythm / 90-Day Plan

### Problem

CEO VOS includes operating rhythm and next 90 days. Current Operating Mode exists but needs deeper linkage to venture state and meaningful activity.

### Required Solution

Add `operating_rhythm_service.py`.

### Required Capabilities

- generate 90-day plan from current phase and blockers
- generate weekly tasks
- record weekly check-in
- trigger quarterly review
- update meaningful activity metrics
- pause/reroute plan if hard blocker appears

### Acceptance Criteria

- User gets 3-5 weekly tasks.
- Weekly tasks are tied to current phase/guidance.
- Hard blockers pause unsafe tasks.
- Check-ins update meaningful activity.

### Definition Of Done

- Backend tests for plan generation and blocker pause.
- UI shows 90-day plan and weekly rhythm.

---

# Sprint 7 - Privacy, Benchmarks, Longitudinal Outcomes, AI Governance

## S7-1 - Data Inventory, Export And Delete

### Problem

CEO Section 12 requires user agency over data. Consent and connections exist, but full inventory/export/delete is incomplete.

### Required Solution

Add account data control endpoints and UI.

### Endpoints

- `GET /api/v1/account/data-inventory`
- `GET /api/v1/account/export`
- `POST /api/v1/account/delete-request`
- `DELETE /api/v1/account/delete`

### Inventory Must Include

- account/profile
- onboarding
- assessments
- venture records
- evidence
- actions
- deliverables
- VOS records
- external connections
- consent logs
- benchmark contributions
- outcome records

### Acceptance Criteria

- User can see stored data categories.
- User can export own data.
- User can delete account/data where legally allowed.
- External tokens are cleared on delete.
- Benchmark aggregate survives only if non-identifying.

### Definition Of Done

- Backend tests for inventory, export, delete and token clearing.
- UI added to account/consent settings.
- No API response leaks tokens.

## S7-2 - Benchmark Intelligence V1

### Problem

CEO Section 6.3 allows benchmarks only with careful framing, no shame, no fake precision and no individual identification.

### Required Solution

Implement cautious benchmark display.

### Rules

- minimum cohort size
- confidence labels:
  - insufficient
  - general
  - directional
  - moderate
  - strong
- no rankings
- no leaderboards
- no exact claims when data is weak
- cohort based on founder overlay + sector + phase only when confidence is sufficient

### Acceptance Criteria

- If sample size is too low, UI says insufficient data.
- Every benchmark has confidence label.
- User is not shamed or ranked.
- Benchmark contribution respects consent.

### Definition Of Done

- Backend tests for min sample size and anonymization.
- UI benchmark card uses careful language.

## S7-3 - Longitudinal Outcome System V1

### Problem

CEO Section 6.4 defines the long-term proof of the platform: activation, survival, responsible stops, harm reduction and bankruptcy reduction. Current implementation is missing or very early.

### Required Solution

Implement a minimal but real longitudinal outcome system.

### Required Records

- UserBaselineRecord
- VentureBaselineRecord
- BehaviourBaselineRecord
- ExitSnapshotRecord
- FollowUpRecord
- OutcomeRecord
- HarmPreventionRecord

### Follow-Up Intervals

- 30 days
- 90 days
- 6 months
- 1 year
- later intervals can be represented but not necessarily fully automated in V1

### Outcome Categories

- active
- paused responsibly
- pivoted
- launched
- revenue achieved
- closed responsibly
- closed with harm
- bankruptcy
- prevented harm

### Acceptance Criteria

- Baseline created after onboarding or first meaningful activity if consent exists.
- Exit snapshot created when venture archived/stopped or user inactive threshold met.
- User can submit follow-up.
- Responsible pause/stop counts as positive safety outcome.
- Harm prevention can be recorded when user avoids unsafe action after warning.

### Definition Of Done

- Backend tests for baseline, exit, follow-up and outcome classification.
- UI alumni/outcome block exists.
- Consent required for longitudinal tracking.

## S7-4 - AI Governance Completion

### Problem

CEO Section 7 says AI can help, but cannot override rules, fake evidence, execute externally without consent or hide uncertainty.

### Required Solution

Audit and enforce AI governance across all AI routes.

### Every AI Output Must Include

- source records used
- confidence/uncertainty
- blocked claims
- external readiness status
- professional-review disclaimer where relevant
- user approval requirement for external-facing outputs

### AI Must Never

- mark phase complete
- override blockers
- create direct evidence
- generate external-ready output without approval
- execute external action
- fake probabilities

### Acceptance Criteria

- AI cannot unlock phase.
- AI cannot create direct evidence.
- AI cannot bypass hard blockers.
- AI-generated docs include metadata.

### Definition Of Done

- Backend tests for AI cannot unlock/create evidence/override blocker.
- UI shows AI metadata on generated docs/actions.

---

# Suggested Final Sprint Order

This order combines both reviews and respects CEO priority.

| Sprint | Theme | Why first/next |
| --- | --- | --- |
| 0 | Green tests + source of truth | Without this, every new feature can lie |
| 1 | Operational VOS + document versioning | Makes dashboards/docs record-first |
| 2 | Trusted action proof | CEO top engineering priority |
| 3 | Guidance + cockpit + first 15 minutes | Makes user journey understandable |
| 4 | Founder/sector + score freshness | Makes routing adaptive and non-generic |
| 5 | Financial runway + commitment gates + not-ready tracks | Reduces preventable harm |
| 6 | CRM + opportunity + operating rhythm | Makes ecosystem operational day-to-day |
| 7 | Privacy + benchmarks + longitudinal + AI governance | Makes platform durable and investor-grade |

## Quick Wins Allowed During Sprint 0/1

Only do these if they do not delay green tests:

1. Clean stale VOS docstrings.
2. Add dashboard "what not to do yet" card using existing safety service.
3. Add benchmark confidence labels as "insufficient/general" until real data exists.
4. Add sector field to onboarding if the flow is already being edited.
5. Add reroute message display if routing response already exists in frontend state.

## Hard No List

- Do not remove tests to get green.
- Do not hardcode demo state in frontend.
- Do not use frontend progress as gate truth.
- Do not claim `v1_full` VOS before operational write-path tests.
- Do not show external send success without receipt.
- Do not call sandbox execution a real external integration.
- Do not let AI override deterministic blockers.
- Do not expose tokens.
- Do not show benchmark precision below sample threshold.
- Do not add new parallel truth stores if existing VOS/VentureState should own the data.

## Claude Reporting Template

For every sprint/task, Claude must report:

1. Files changed.
2. CEO requirement satisfied.
3. Source of truth used.
4. Tests added/updated.
5. Docker verification output.
6. Remaining honest limitations.

If Claude cannot complete a task, it must report:

- exact blocker
- what was safely completed
- what remains
- whether any test was skipped and why

## Immediate Next Instruction For Claude

Start with Sprint 0 only.

Do not begin Sprint 1 until:

- smoke tests are green
- mindmap/valuezone tests are green or justified
- source-of-truth cross-surface test exists
- VOS version contract is honest

After Sprint 0, report back with Docker output and a list of remaining red/skip tests.
