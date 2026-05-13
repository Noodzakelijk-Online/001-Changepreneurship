# NEXT_TO_DO - CLAUDE HANDOFF

Date: 2026-05-13
Branch: `eco-system-wiring`
Reviewer: Codex
Executor: Claude Code

This is the handoff after the P0–P1 pass (auth fix, VOS extension, event wiring).

## 0. Current Truth

The app is no longer an input-output questionnaire.

It is now a canonical venture-state ecosystem skeleton with:

- `VentureStateService` as the main state spine.
- Evidence-aware phase gates.
- Clear separation between `DRAFT_COMPLETE` and `VALIDATED_COMPLETE`.
- Canonical Mind Map and Value Zone endpoints.
- Backend onboarding snapshot.
- Unified deliverables registry.
- Honest manual action lifecycle.
- Action outcomes that can create evidence and full VOS records.
- AI context contract that forbids AI from validating phases or removing blockers.
- Full VOS with 12 record types: assumptions, contacts, outreach, risks, decisions, relationships, tasks, documents, metrics, integrations, approvals, versions.
- Product events wired into VOS: propose/approve/execute/confirm actions → TaskRecord + ApprovalRecord + MetricRecord; deliverable approve → ApprovalRecord; deliverable export → DocumentRecord.
- Honest execution policy layer: `ActionExecutionPolicyService` checks ExternalConnection status before any execution attempt; every execute response includes `execution_policy` with `execution_mode` and `can_execute_live`.

Current maturity:

> Canonical venture-state platform with evidence gates, canonical onboarding, full VOS structural layer (v1_structural), and honest manual action loop with VOS event recording.

Target maturity:

> Venture operating ecosystem that diagnoses, blocks premature movement, proposes the next responsible action, asks approval, executes or instructs action honestly, records outcomes, updates evidence/state, explains consequences, and keeps every output traceable to proof.

## 1. Verified Test Snapshot

Verified on 2026-05-13 through Docker (P0-1 + P1-1 + P1-2 + P2-1 pass):

```powershell
docker compose up -d --build backend
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/guard.spec.js --config=landing.config.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/action-lifecycle.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/platform-source-of-truth.spec.js --project=chromium
$env:RATELIMIT_ENABLED='false'; docker compose --profile e2e run --rm playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium
```

Results:

- Guard suite: `145 passed`
- Action lifecycle suite: `20 passed`
- Platform source-of-truth suite: `17 passed`
- Ecosystem source-of-truth suite: `47 passed, 1 skipped`

Do not reopen any P0/P1/P2-1 task unless a suite actually fails again.

## 2. Non-Negotiable CEO Doctrine

The CEO document describes a venture operating system, not a questionnaire, static dashboard, or chatbot.

The product must:

1. Ask the right questions.
2. Challenge assumptions.
3. Track evidence.
4. Determine readiness.
5. Block premature progress.
6. Recommend one next responsible action.
7. Ask for user approval before important actions.
8. Execute honestly or guide manual execution.
9. Record what happened.
10. Update Venture State.
11. Preserve traceability.
12. Show the user what changed when inputs/evidence change.

Decision authority:

- Deterministic backend decides gates, blockers, freshness, readiness, status, and unlocks.
- Evidence Ledger decides whether validation is real.
- Venture State is the product source of truth.
- User approves actions, deliverables, and external responsibility.
- AI explains, drafts, summarizes, and recommends, but never validates phases or removes blockers.
- Frontend local state is UX cache only, never product truth.

## 3. Current Gaps

These are the current gaps after the green P0-P1 suites:

- External connections exist as model boundary, but there is no live external-account execution path.
- Dashboard is not yet a CEO-grade venture cockpit.
- Mind Map is canonical but not yet a full operating graph.
- Value Zone is canonical but not yet a full market-fit operating radar.
- Deliverables registry exists, but deliverables are not yet full document/version/approval records.
- AI governance exists as v0 context contract, but not every AI endpoint/generator is proven to use it.
- Meaningful activity metrics and benchmark learning loop are not fully wired.
- Platform-wide "what not to do yet" guidance is not complete.
- VersionRecord write path is defined but not yet triggered by source_version changes (P1-2 DoD partial).

## 4. Completed Tasks (Do Not Reopen)

- **P0-1**: `.gitignore` Playwright artefact rules + `git rm --cached` — done.
- **P0-2**: `next_to_do.md` kept as current truth after each pass — done (this file).
- **P1-1**: 7 new VOS record models (RelationshipRecord, TaskRecord, DocumentRecord, MetricRecord, IntegrationRecord, ApprovalRecord, VersionRecord) + Alembic migration + read endpoints + VOS summary upgraded to `v1_structural` — done.
- **P1-2**: Product events wired into VOS — action propose/approve/execute/confirm → TaskRecord + ApprovalRecord + MetricRecord; deliverable approve → ApprovalRecord; deliverable export → DocumentRecord — done. Guard 112 and Guard-G updated to reflect v1_structural.
- **P2-1**: `ActionExecutionPolicyService` created — evaluates ExternalConnection eligibility (platform match, active status, permission level, token expiry); `prepare_execution()` now returns `execution_policy` with `execution_mode`, `can_execute_live`, `blocked_reason`; Guard-AE/AF/AG added (145 total); action-lifecycle suite now 20 passed — done.
- **P3-1**: CEO-grade venture cockpit (`VentureCockpitService` + `GET /api/v1/venture/cockpit`) with blockers, next action, evidence quality, stale deliverables, phase status — done.
- **P3-2**: Change feed (`_build_change_feed`) + venture changes endpoint — done.
- **P4-1**: Deliverables as real documents — `_get_vos_links` queries DocumentRecord/ApprovalRecord/VersionRecord by phase; `list_deliverables` includes VOS link fields — done.
- **P4-2**: CEO venture snapshot export (`GET /api/v1/export/venture-snapshot`) — full CEO snapshot with known_facts, assumptions, missing_evidence, evidence_quality, blockers, what_changed_recently, next_responsible_action, what_not_to_do_yet, deliverables with VOS links, traceability, investor_ready_blocked guard — done.
- **P5-1**: AI governance wired into all AI endpoints — ai_consensus.py and phase_summary_service.py use ai_context_builder, prepend venture context, tag output with AI_INTERPRETATION, ai_routes.py adds governance envelope — Guard 153-154, Ecosystem Suite 16 — done.
- **P6-1**: 7-phase gate matrix — PHASE_GATE_MATRIX.md (authoritative), Guard 155-163, Ecosystem Suite 17 — done.
- **P7-1**: Meaningful activity metrics — MeaningfulActivityService (record_event, get_user_metrics, get_benchmark_summary), GET /api/v1/metrics/activity + /metrics/benchmark, privacy-safe min 5 users for aggregates — Guard 164-166, Ecosystem Suite 18 — done.
- **P7-2**: What not to do yet — VentureSafetyGuidanceService with deterministic warnings (7 codes), GET /api/v1/venture/safety — Guard 167-168, Ecosystem Suite 19 — done.
- **P8-1**: Mind Map as operating graph — 16 operating edge types (SUPPORTS, WEAKENS, CREATED_BY, STALES, DECIDES), 6 sequential DECIDES edges — Guard 169-170, Ecosystem Suite 20 — done.
- **P8-2**: Value Zone as market-fit radar — _enrich_dimensions_with_radar adds per-dimension evidence_basis, weakest_missing_proof, related_assumptions, related_risks, what_improves_score, what_not_to_claim_yet — Guard 171-172, Ecosystem Suite 21 — done.

**Test baseline after P5-1 through P8-2 (commit 840bd80):**
- Guard suite: `172 passed`
- Action lifecycle suite: `23 passed`
- Platform source-of-truth suite: `17 passed`
- Ecosystem source-of-truth suite: `85 passed, 2 skipped`

Everything below is ordered by priority.

---

# P2 - Honest External Action Engine

## Task P2-1 - Wire `ExternalConnection` Into Action Execution

### Problem

Action lifecycle is now honest, but execution is still manual/instructive.

The CEO document requires the platform to eventually execute approved actions through connected accounts, safely and traceably.

Current state:

- External connection model exists.
- MicroMentor boundary exists.
- No live external-account execution path is active.
- Manual mode is correct and should remain.

### Required Solution

Before any action claims live external execution, the backend must check:

- active connection exists
- connection platform matches action
- permission level is sufficient
- token exists and is not expired
- user approved the action
- action is not stale
- action has a current `source_version`

If any check fails, do not execute live. Return an honest state:

- `CONNECTION_REQUIRED`
- `MANUAL_SEND_REQUIRED`
- `DRAFT_ONLY`

### Implementation Logic

Add an execution decision layer in `UserActionService.prepare_execution()` or a dedicated `ActionExecutionPolicyService`.

Suggested result shape:

```json
{
  "execution_mode": "MANUAL_SEND_REQUIRED | CONNECTION_REQUIRED | DRAFT_ONLY | LIVE_EXTERNAL_SEND",
  "can_execute_live": false,
  "blocked_reason": "missing_connection",
  "required_platform": "EMAIL",
  "required_permission": "SEND",
  "action": {}
}
```

Do not add any action type to `LIVE_EXECUTABLE_TYPES` until a real executor exists.

### Acceptance Criteria

- Backend refuses live execution without active connection.
- Backend refuses live execution without sufficient permission.
- Stale actions cannot execute.
- Manual mode still works.
- UI/API clearly explains why an action is manual or connection-required.

### Definition Of Done

- Tests cover no-connection path.
- Tests cover insufficient-permission path.
- Tests cover stale-action path.
- Tests cover existing manual execution path still green.

## Task P2-2 - Add First Live Or Sandbox Executor ✅ DONE (commit 10061c4)

SANDBOX_OUTREACH → APPROVED → EXECUTING → EXECUTED via SandboxWebhookExecutor.
SandboxExecutionLog + SandboxReceipt models. Idempotency via content_hash.
Guard 148, Action-lifecycle 23, Platform 17, Ecosystem 47+1skip all pass.

---

# P3 - CEO-Grade Venture Cockpit ✅ DONE (commit 5b82add)

## Task P3-1 - Replace Generic Dashboard With Venture Cockpit ✅ DONE

GET /api/v1/venture/cockpit — VentureCockpitService, Guard-AK (149), Ecosystem Suite 12 (3 tests)

## Task P3-2 - Add Backend "What Changed" Feed ✅ DONE

GET /api/v1/venture/changes — change feed from Evidence/Action/Blocker/Assumption, Guard-AL (150), Ecosystem Suite 13 (4 tests)

Baseline: Guard 150, Action-lifecycle 23, Platform 17, Ecosystem 54+1skip


---

# P4 - Deliverables As Real Documents ✅ DONE (commit dae663d)

## Task P4-1 - Connect Deliverables To `DocumentRecord`, `ApprovalRecord`, And `VersionRecord` ✅

- `_get_vos_links(user_id, phase_id)` helper in deliverables.py
- registry includes `document_id`, `approval_id`, `version_id` per phase
- approve endpoint passes `phase=phase_id` to VOS service
- `record_deliverable_approved()` upserts DocumentRecord by phase, creates if missing
- Guard 151 (Guard-AM) + Ecosystem Suite 14 (3 tests) green

## Task P4-2 - Build One CEO-Grade Export ✅

- `GET /api/v1/export/venture-snapshot`: full machine-readable snapshot
- known_facts, assumptions, missing_evidence (never hidden), evidence_quality
- blockers, what_changed_recently (14d), next_responsible_action, what_not_to_do_yet
- deliverables with document_id/approval_id/version_id, traceability metadata
- investor_ready_blocked guard (missing evidence | blockers | <3 validated phases)
- `_build_change_feed()` helper exported from venture_changes.py
- Guard 152 (Guard-AN) + Ecosystem Suite 15 (4 tests) green

---

# P5 - AI Governance Runtime Proof

## Task P5-1 - Enforce AI Context Contract Across All AI Endpoints

### Problem

`/api/ai/context` exists and is tested, but not every AI endpoint/generator is proven to use canonical context.

CEO doctrine:

- AI can explain.
- AI can draft.
- AI can summarize.
- AI cannot validate phases.
- AI cannot remove blockers.
- AI cannot create truth from text.

### Required Solution

Audit and enforce structured AI input contracts across:

- `ai_routes.py`
- `ai_recommendations.py`
- deliverable generators
- action draft generators
- any LLM/cache/guardrail service

### Required AI Output Labels

AI-generated output must distinguish:

- known fact
- assumption
- missing evidence
- recommendation
- blocker
- source reference

### Acceptance Criteria

- AI endpoints receive canonical context from `AIContextBuilder` or equivalent.
- AI output cannot mark a phase validated.
- AI output cannot remove blockers.
- AI-generated text is not stored as evidence unless user explicitly adds evidence with proper type.

### Definition Of Done

- Guard catches AI endpoint bypassing context builder.
- Runtime test proves missing evidence remains missing after AI generation.
- Runtime test proves hard blocker remains after AI recommendation.

---

# P6 - Full 7-Phase Gate Audit

## Task P6-1 - Create CEO Phase Gate Matrix

### Problem

Some phase unlock paths are tested, but the whole 7-phase CEO doctrine is not fully covered as a matrix.

Current strong coverage includes:

- Phase 1 -> Phase 2 unlock.
- Phase 3 direct evidence -> Phase 4 unlock.
- `DRAFT_COMPLETE` does not count as validated complete.

Still needed:

- explicit gate rules for all 7 phases.

### Required Solution

Create a phase gate matrix in docs and tests.

For each phase define:

- required canonical artifact
- required evidence
- blocker conditions
- draft completion criteria
- validated completion criteria
- unlock target
- what it must not unlock
- required deliverable
- stale conditions

Phases:

1. Founder Readiness Profile
2. Clarified Venture Concept
3. Market Validity Report
4. Business Pillars Blueprint
5. Product Concept Test Result
6. Personalized Venture Environment
7. Business Prototype Test Report

### Acceptance Criteria

- Matrix exists in repo.
- Gate evaluator rules reference the matrix or match it clearly.
- Runtime tests cover blocked/draft/validated path for each phase.
- No phase unlocks from form completion alone.

### Definition Of Done

- `guard.spec.js` has structural guards for all 7 phase gates.
- Runtime source-of-truth suite has at least one meaningful case per phase.
- Existing suites remain green.

---

# P7 - Meaningful Activity, Benchmarks, And Harm Prevention

## Task P7-1 - Implement Meaningful Action Metrics

### Problem

The platform does not yet have a complete learning loop around meaningful user activity.

CEO doc expects outcome/benchmark tracking, not vanity analytics.

### Required Solution

Create a meaningful action event layer.

Track:

- onboarding completed
- first VentureState generated
- first action proposed
- action approved
- manual action confirmed
- live action executed
- outcome recorded
- evidence created from outcome
- blocker resolved
- phase validated
- deliverable approved
- export created

### Implementation Logic

Add model/service:

- `MeaningfulActionEvent` or VOS `MetricRecord` write path

Fields:

- `user_id`
- `venture_id`
- `phase`
- `event_type`
- `source_type`
- `source_id`
- `cohort_key`
- `metadata`
- `occurred_at`

Privacy:

- benchmark aggregates must not expose individual users
- use minimum sample size before showing benchmark values

### Acceptance Criteria

- Backend can answer time-to-first-meaningful-action.
- Backend can answer action approval/execution/outcome rates.
- Backend can answer evidence-from-action rate.
- Benchmark output respects minimum sample size.

### Definition Of Done

- Runtime test records an action outcome and observes meaningful event.
- Benchmark aggregate does not expose user id.
- Existing suites remain green.

## Task P7-2 - Add Platform-Wide "What Not To Do Yet"

### Problem

CEO doc repeatedly requires safe pacing.

The system should not only say "next action"; it should also say what is premature or unsafe.

### Required Solution

Create deterministic backend warnings based on state.

Examples:

- Do not build product yet.
- Do not spend on branding/legal/tech yet.
- Do not contact investors yet.
- Do not launch yet.
- Do not treat AI research as validation.
- Do not treat no-response as invalidation unless enough attempts exist.

### Implementation Logic

Add service:

```text
VentureSafetyGuidanceService
```

Inputs:

- VentureState
- evidence summary
- phase gates
- blockers
- deliverable statuses
- action history

Output:

```json
{
  "warnings": [
    {
      "code": "DO_NOT_BUILD_PRODUCT_YET",
      "severity": "HIGH",
      "reason": "Phase 3 lacks direct evidence",
      "blocks": ["product_build", "launch"],
      "unlock_condition": "Add direct market evidence and validate Phase 3"
    }
  ]
}
```

### Acceptance Criteria

- Dashboard, Action Center, Mind Map, Value Zone, and deliverables can display the same warning source.
- Warnings are backend-derived.
- Warnings include unlock condition.
- AI cannot override warnings.

### Definition Of Done

- Runtime test verifies no-evidence user gets "do not build/launch yet".
- Runtime test verifies warning disappears or changes after required evidence is added.
- Existing suites remain green.

---

# P8 - Mind Map And Value Zone As Operating Surfaces

## Task P8-1 - Mind Map Becomes Operating Graph

### Problem

Mind Map is canonical and tested, but it is not yet a full operating graph.

It should show cause/effect:

- what supports an assumption
- what weakens it
- what action created evidence
- what blocks a deliverable
- what unlocks a phase
- what became stale

### Required Solution

Extend Mind Map graph with operating relationships.

Node types should include:

- phase
- assumption
- evidence
- action
- task
- deliverable/document
- risk
- decision
- blocker

Edge types should include:

- `SUPPORTS`
- `WEAKENS`
- `CREATED_BY`
- `BLOCKS`
- `UNLOCKS`
- `DEPENDS_ON`
- `STALES`
- `DECIDES`

### Acceptance Criteria

- User can see why something is blocked.
- User can see what action/evidence unlocks it.
- Graph nodes include canonical ids.
- Graph does not invent nodes from static text.

### Definition Of Done

- Mind Map API test verifies new node/edge types.
- UI renders graph without overlap/regression.
- Existing Mind Map tests remain green.

## Task P8-2 - Value Zone Becomes Market-Fit Radar

### Problem

Value Zone currently gives canonical status/score and avoids false validation. It should become more operational.

### Required Solution

For each Value Zone dimension, show:

- current status
- evidence basis
- weakest missing proof
- related assumptions
- related risks
- recommended action
- what improves score
- what not to claim yet

### Acceptance Criteria

- Value Zone tells the user what to do next.
- Value Zone never claims market fit from weak evidence.
- Value Zone links back to evidence/action records.

### Definition Of Done

- Runtime test verifies no direct evidence means no `ACTIVE_VALIDATED`.
- Runtime test verifies dimension includes recommended action and missing proof.
- Existing Value Zone tests remain green.

---

# Required Verification For Every Claude Pass

Run these through Docker before claiming done:

```powershell
docker compose up -d --build backend frontend
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/guard.spec.js --config=landing.config.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/action-lifecycle.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/platform-source-of-truth.spec.js --project=chromium
$env:RATELIMIT_ENABLED='false'; docker compose --profile e2e run --rm playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium
```

After running tests:

1. Update this file with exact results.
2. Ensure generated Playwright artefacts are ignored or untracked.
3. Do not claim CEO-complete while VOS/external execution/metrics/guidance are partial.

