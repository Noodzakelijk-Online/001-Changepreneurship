# GPT Review - FULL CEO DOC vs Actual Codebase

Date: 2026-05-13
Scope: full sanity check against `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt` and current codebase in `E:\GIT\001-Changepreneurship`.

## Method

I reviewed the CEO document as the source of truth, not just previous task lists. The document has 22,856 lines and 14 major sections:

1. Mission and philosophical core
2. User definition and starting conditions
3. User journey and seven phases
4. Decision engine
5. Outputs and deliverables
6. Scoring and benchmarking
7. AI role
8. Business model and monetization
9. Edge cases
10. Reference points
11. Mentorship and network
12. Data, privacy and ethics
13. Priority and sequencing
14. Open space

I also inspected backend routes, services, models, frontend pages/components, and the Playwright test suite. I treated the CEO document as product doctrine and checked whether the current codebase behaves like a living Venture Operating System or just an input-output assessment app.

## Executive Verdict

The platform is no longer just an input-output based app. It now has a real ecosystem skeleton:

- canonical venture state
- evidence ledger
- phase gates
- blockers
- safety guidance
- action lifecycle
- VOS record types
- cockpit/dashboard surface
- mind map/value zone views
- consent and connected account models
- AI context/guardrail services

But it is not yet the full CEO-grade ecosystem described in the document. The biggest gap is not UI polish. The biggest gap is that the platform still does not fully prove the CEO document's top engineering priority: a trusted action system that can take one user from confusion to an approved, traceable, external action through a connected account.

Current honest maturity:

| Area | Status | Approx maturity |
| --- | --- | --- |
| Canonical source of truth | Mostly real, but tests/fixtures still reveal inconsistencies | 70-75% |
| Seven-phase journey | Implemented structurally, but some seed/gate contracts are inconsistent | 65-75% |
| Evidence-based gates | Strong direction, but needs stricter cross-surface contract tests | 70% |
| VOS record-first architecture | Present structurally, not complete operationally | 45-55% |
| Trusted action system | Good policy/lifecycle skeleton, no real external execution proof yet | 40-50% |
| Cockpit/dashboard guidance | Exists, but not yet a full causal guidance layer | 45-55% |
| Founder Operating Matrix | Visible, but thin vs CEO doctrine | 25-35% |
| Score freshness/confidence | Partial and scattered | 35-45% |
| Benchmarks/cohorts/outcomes | Early model/service presence, not CEO-complete | 20-30% |
| AI governance | Better than generic AI app, but not fully enforced everywhere | 55-65% |
| Data/privacy/consent | Consent and connections exist, deletion/export/control incomplete | 40-50% |

Bottom line: this is now a partial VOS ecosystem, not a small dashboard app. But it must stop claiming "complete" where it is only structurally present. The next work should focus on making the ecosystem operational, traceable, and consistent across every surface.

## What Is Real In The Codebase

These are meaningful CEO-aligned parts that exist now:

- `changepreneurship-backend/src/services/venture_state_service.py`
  - canonical state, phase gates, blockers, deliverables, stale evidence, next required action.
- `changepreneurship-backend/src/services/phase_gate_evaluator.py`
  - hard/soft blocking logic and unlock conditions.
- `changepreneurship-backend/src/models/ecosystem.py`
  - evidence/action ecosystem records.
- `changepreneurship-backend/src/models/user_action.py`
  - action lifecycle statuses, approvals, stale state, audit trail.
- `changepreneurship-backend/src/services/action_execution_policy.py`
  - honest execution policy: manual, connection required, draft-only, live external send.
- `changepreneurship-backend/src/services/sandbox_webhook_executor.py`
  - internal sandbox execution, receipts and logs.
- `changepreneurship-backend/src/models/external_connection.py`
  - connected account model with permission level, token fields, connection status.
- `changepreneurship-backend/src/models/data_consent_log.py`
  - immutable consent grant/revoke audit trail.
- `changepreneurship-backend/src/routes/safety.py`
  - consent, connections and venture management endpoints.
- `changepreneurship-backend/src/routes/vos.py`
  - VOS summary and record endpoints.
- `changepreneurship-backend/src/models/vos_records.py`
  - expanded VOS record models: assumptions, contacts, outreach, risks, decisions, relationships, tasks, documents, metrics, integrations, approvals, versions.
- `changepreneurship-backend/src/services/vos_record_service.py`
  - partial write paths from actions, deliverables and metrics into VOS.
- `changepreneurship-backend/src/services/venture_cockpit_service.py`
  - cockpit snapshot: next action, blockers, evidence quality, stale deliverables, do-not-do warnings.
- `changepreneurship-backend/src/services/mind_map_service.py`
  - dependency graph and source-of-truth alignment for mind map.
- `changepreneurship-backend/src/services/value_zone_service.py`
  - value-zone status derived from evidence and venture state.
- `changepreneurship-backend/src/services/reentry_service.py`
  - stale output and re-entry logic.
- `changepreneurship-backend/src/services/ai_context_builder.py`
  - AI context bound to structured system state.
- `changepreneurship-backend/src/services/ai_guardrails.py`
  - AI safety and bounded behavior.
- Frontend pages such as `ActionCenterPage.jsx`, `EvidenceLedgerPage.jsx`, `MindMappingPage.jsx`, `ValueZonePage.jsx`, `VentureProfilePage.jsx`, `ConsentSettingsPage.jsx`, `ConnectedAccountsPage.jsx`, and `OperatingModePage.jsx`.
- Playwright tests for guardrails, action lifecycle, source of truth, ecosystem SOT, smoke, mind map/value zone and visual checks.

## Current Red Flags

These are not theoretical. They were observed during code/test inspection.

1. Current test baseline is not clean.
   - Guard/source-of-truth/action tests are green.
   - Smoke suite has failures around phase gate fixtures and stale VOS expectations.
   - Mind map/value zone suite has many auth failures.
   - A platform this focused on truth cannot leave contract tests red.

2. VOS summary overclaims.
   - `routes/vos.py` runtime returns `v1_structural` and `missing_record_types=[]`.
   - The docstring still says `v0_partial`.
   - More importantly, "implemented record types" mostly means models and GET endpoints exist. Some record types still do not have real product-event write paths.

3. VOS is not yet fully record-first.
   - Some docs and views are generated from structured records.
   - But RelationshipRecord, IntegrationRecord, VersionRecord and some DocumentRecord flows are not fully connected to user actions, external connections, approvals and deliverable versions.

4. Trusted action system is still mostly manual/sandbox.
   - Policy service correctly refuses fake live execution.
   - Sandbox executor exists.
   - Real external connected-account execution is not proven.
   - CEO Section 13.2 says the 90-day proof is an approved, traceable external action through a connected account. This is still the central missing proof.

5. Founder Operating Matrix is not CEO-complete.
   - There is `user_type_detection_service.py` and a UI section in `VentureProfilePage.jsx`.
   - But the CEO doc defines many founder overlays, sectors, dynamic routing implications and support logic. Current implementation is too thin.

6. Score freshness/confidence is partial.
   - There is stale evidence, stale deliverables and confidence in some adaptive/AI places.
   - But CEO doctrine requires score, confidence and freshness as separate concepts, with current/aging/stale/expired states and cascades into documents, gates and action permissions.

7. Onboarding is not yet the full first-15-minutes CEO experience.
   - `onboarding_v1.py` has an initial snapshot and do-not-do guidance.
   - But the CEO doc requires a very specific first experience: clear promise, warning, starting point, account/privacy explanation, AI role, permission to begin, high-signal orientation, first concrete action.

8. Guidance is present but not yet a causal user navigation layer.
   - The cockpit shows next action and warnings.
   - The platform still needs a stronger "why this now", "what this unlocks", "what changed", "what is blocked", "what not to do", "which records this affects" guidance layer across dashboard, phases, mind map, value zone and action center.

9. Privacy/control is incomplete.
   - Consent grant/revoke and connected account revoke/delete exist.
   - Still missing a complete user-facing data inventory, export/delete account flow, benchmark contribution control, and proof that anonymized benchmark data cannot identify users.

10. Benchmarks and longitudinal outcomes are early.
   - `BenchmarkData` exists and has anonymization/sample-size ideas.
   - CEO requires responsible non-starts, survival, harm reduction, outcome tracking and benchmark confidence labels. This is not mature yet.

## Priority Direction

Do not start with more decorative UI. The next work should be:

1. Restore a green Docker test baseline.
2. Make source-of-truth consistency impossible to regress.
3. Complete operational VOS write paths and versioning.
4. Build the trusted action proof.
5. Add the causal guidance layer so users understand what to do next and why.
6. Expand founder matrix, score freshness, privacy and benchmarks.

---

# Tasks For Claude

All work must be done through Docker. Do not bypass backend services with frontend-only logic. Do not delete tests to make the suite pass. Do not claim a CEO feature is complete unless there is a backend source of truth and a test proving it.

## P0-1 - Restore Green Docker Baseline

### Problem

The platform currently has red tests in the smoke and mindmap/valuezone areas. This is dangerous because the CEO doc repeatedly says the system must be trusted, traceable and not silently inconsistent.

Observed failures to investigate:

- `smoke.spec.js`
  - demo/full gate expected phase 4 deliverable but got missing deliverable.
  - VOS summary test still expects `v0_partial` but backend now returns `v1_structural`.
  - draft phase 3 fixtures expected `DRAFT_COMPLETE` but got `BLOCKED`.
- `mindmap-valuezone.spec.js`
  - many failures are auth-related, likely because test auth setup and frontend session handling are not aligned.

### Required Solution

Fix the tests and fixtures so the baseline is honest and green.

### Implementation Logic

1. Inspect these files first:
   - `playwright/tests/smoke.spec.js`
   - `playwright/tests/mindmap-valuezone.spec.js`
   - `playwright/global-setup.js`
   - `changepreneurship-backend/seed_demo_full.py`
   - `changepreneurship-backend/seed_draft_phase3.py`
   - `changepreneurship-backend/src/routes/vos.py`
   - `changepreneurship-backend/src/services/venture_state_service.py`
   - `changepreneurship-enhanced/src/services/api.js`

2. Fix fixture truth, not assertions blindly.
   - If a fixture is supposed to represent draft phase 3, it must use canonical phase id `market_research`, not a legacy alias such as `market_validation`.
   - If draft phase 3 is expected to be accessible, make sure phase 2 prerequisite records exist.
   - If phase 3 should be blocked because evidence is missing, update the test expectation and name so it says `BLOCKED`.

3. Fix VOS test contract.
   - The honest current value is `v1_structural`, not `v0_partial`.
   - Keep the distinction between `v1_structural` and future `v1_full`.
   - Update stale test names and docstrings.

4. Fix mindmap/valuezone auth.
   - Ensure tests login through the same path the frontend uses, or set `sessionStorage` with the same key used by `api.js`.
   - Do not use a direct token file/header setup if the UI code expects browser session storage.

### Acceptance Criteria

- `guard.spec.js` passes.
- `action-lifecycle.spec.js` passes.
- `platform-source-of-truth.spec.js` passes.
- `ecosystem-source-of-truth.spec.js` passes.
- `smoke.spec.js` passes.
- `mindmap-valuezone.spec.js` passes or only has explicitly justified skips.
- No test is weakened by removing CEO-critical assertions.

### Definition Of Done

- Docker command output is pasted into Claude's final report.
- Any changed fixture is documented in the final report.
- Any test expectation changed from "complete" to "blocked" explains why that is CEO-correct.

Suggested verification:

```bash
docker compose exec backend pytest
docker compose exec playwright npx playwright test playwright/tests/guard.spec.js
docker compose exec playwright npx playwright test playwright/tests/action-lifecycle.spec.js
docker compose exec playwright npx playwright test playwright/tests/platform-source-of-truth.spec.js
docker compose exec playwright npx playwright test playwright/tests/ecosystem-source-of-truth.spec.js
docker compose exec playwright npx playwright test playwright/tests/smoke.spec.js
docker compose exec playwright npx playwright test playwright/tests/mindmap-valuezone.spec.js
```

## P0-2 - Lock One Source Of Truth Across All User Surfaces

### Problem

The CEO doc requires the platform to adapt based on evidence, readiness and operational state. It must not show phase progress in one place and contradictory blockers/completion in another.

The app already has `VentureStateService`, but previous inconsistencies showed that Assessment, Mind Map, Value Zone, Dashboard and phase pages can drift.

### Required Solution

Create a strict source-of-truth contract:

- phase completion
- phase lock/unlock
- evidence counts
- validated vs draft completion
- next required action
- stale evidence
- blockers
- deliverable status

must come from backend canonical state.

### Implementation Logic

1. Add or strengthen backend contract tests for `VentureStateService`.
2. Add Playwright tests that compare the same seeded user across:
   - dashboard/cockpit
   - phase page
   - mind map
   - value zone
   - action center
   - evidence ledger
3. For one fixture user, assert that:
   - if phase 2 is `VALIDATED_COMPLETE`, every surface says the same.
   - if phase 3 is `BLOCKED`, every surface says the same.
   - evidence count is identical across evidence ledger, mind map and value zone.
   - stale evidence is shown as stale everywhere.
4. Remove frontend calculations that infer phase unlock from local progress, localStorage, URL params or old assessment context.

### Acceptance Criteria

- There is one canonical API response that drives phase truth.
- Frontend utilities such as `phaseAccess.js` do not invent unlock logic.
- Mind map and value zone no longer calculate conflicting evidence totals.
- Assessment progress cannot override backend gates.

### Definition Of Done

- New test file or expanded existing test proves cross-surface consistency.
- Claude lists every frontend file where local logic was removed or replaced.
- No user-facing surface can show "complete" when backend state says blocked.

## P1-1 - Complete VOS Record Write Paths

### Problem

The VOS has 12 record types structurally, but not all are operational. CEO Section 5 says documents, dashboards and outputs must be views generated from living records. A model plus GET endpoint is not enough.

### Required Solution

Wire real write paths for every VOS record type.

### Implementation Logic

Inspect first:

- `changepreneurship-backend/src/models/vos_records.py`
- `changepreneurship-backend/src/services/vos_record_service.py`
- `changepreneurship-backend/src/routes/vos.py`
- `changepreneurship-backend/src/routes/actions.py`
- `changepreneurship-backend/src/routes/safety.py`
- `changepreneurship-backend/src/routes/deliverables.py`
- `changepreneurship-backend/src/models/external_connection.py`

Add service methods if missing:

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

Map product events:

- New contact/outreach action -> ContactRecord / OutreachRecord / RelationshipRecord.
- Connected account created -> IntegrationRecord.
- Connected account revoked/deleted -> IntegrationRecord status update.
- Deliverable generated -> DocumentRecord.
- Deliverable approved -> ApprovalRecord + VersionRecord.
- Deliverable exported/shared -> DocumentRecord export metadata + frozen VersionRecord.
- Action proposed/approved/executed/outcome -> TaskRecord + ApprovalRecord + MetricRecord where relevant.

### Acceptance Criteria

- `/api/v1/vos/summary` does not just count models. It returns `record_operational_status` for each record type:
  - `model_exists`
  - `read_endpoint_exists`
  - `write_path_exists`
  - `last_written_at`
- `version` remains `v1_structural` until every record type has at least one real write path and tests.
- Only after all 12 records have real write paths may the backend expose `v1_full`.

### Definition Of Done

- Tests create real events and assert corresponding VOS records are created.
- No VOS record type is listed as complete without a write-path test.
- Existing docstring in `routes/vos.py` is cleaned so it no longer says `v0_partial`.

## P1-2 - Trusted Action System Proof

### Problem

CEO Section 13.2 says the top engineering priority is the trusted action system. The platform can be narrow and rough, but it cannot be unsafe, untraceable or fake. Current code has policy, approvals and sandbox execution, but not a real connected-account execution proof.

### Required Solution

Implement one narrow, honest, traceable external action path. Do not try to integrate every platform. Pick one and make it excellent.

Recommended first proof:

- Email validation outreach via a development-safe provider/mode, or
- MicroMentor/search mentor flow if that is easier to keep safe.

The key is not the provider. The key is the lifecycle:

proposed -> reviewed -> approved -> connected account checked -> permission checked -> live/draft/manual mode selected -> execution attempt logged -> receipt stored -> outcome recorded -> VOS records updated.

### Implementation Logic

1. Extend `ExternalConnection` only if needed.
   - Keep permission levels explicit.
   - Never expose tokens in API responses.
   - No plaintext production token fallback.

2. Add an executor adapter interface:
   - `can_execute(action, connection)`
   - `prepare_payload(action)`
   - `execute(action, connection, idempotency_key)`
   - `record_receipt(result)`

3. Add one concrete executor.
   - It must support dry-run/test mode in Docker.
   - It must produce a receipt with provider id or deterministic test receipt id.
   - It must be idempotent.

4. Update `ActionExecutionPolicyService`.
   - Only return `LIVE_EXTERNAL_SEND` for action types with a real executor.
   - Return `MANUAL_SEND_REQUIRED` honestly otherwise.

5. Update `UserActionService`.
   - Do not execute stale actions.
   - Require explicit approval.
   - Attach audit entries for each transition.
   - Write VOS Task/Approval/Integration/Metric records.

6. Update Action Center UI.
   - Show exactly why an action can or cannot execute live.
   - Show connection status.
   - Show required permission.
   - Show manual mode when live mode is unavailable.
   - Show receipt after execution.

### Acceptance Criteria

- A seeded Docker user can connect a test account/provider.
- A validation outreach action can be proposed.
- User must approve before execution.
- Execution without connection is blocked.
- Execution with insufficient permission is blocked.
- Execution with stale action is blocked.
- Successful execution creates:
  - action audit entry
  - execution receipt
  - VOS TaskRecord
  - VOS ApprovalRecord
  - VOS IntegrationRecord
  - VOS MetricRecord if applicable
- UI shows receipt and next responsible action after execution.

### Definition Of Done

- Tests cover missing connection, insufficient permission, stale action, approved execution, duplicate execution/idempotency.
- No fake external success is shown as real.
- Claude final report includes the exact executor chosen and why.

## P2-1 - Causal Guidance Layer

### Problem

The CEO doc wants the user to always understand:

- where am I?
- what changed?
- what matters now?
- why this action?
- what does this unlock?
- what should I not do yet?
- which records/documents/gates are affected?

The cockpit has some of this, but it is not yet a full causal guidance layer across the app.

### Required Solution

Create a backend guidance endpoint and a frontend guidance panel used across core pages.

### Implementation Logic

Add backend service:

- `changepreneurship-backend/src/services/venture_guidance_service.py`

Add route:

- `GET /api/v1/venture/guidance`

Response shape:

```json
{
  "current_position": {
    "phase_id": "market_research",
    "phase_number": 3,
    "phase_status": "BLOCKED",
    "venture_mode": "VALIDATION"
  },
  "what_changed": [
    {
      "event_type": "EVIDENCE_ADDED",
      "summary": "Direct evidence was added",
      "affected_records": ["EvidenceLedgerEntry", "PhaseGate"],
      "created_at": "..."
    }
  ],
  "next_responsible_action": {
    "type": "ADD_DIRECT_EVIDENCE",
    "title": "...",
    "why_now": "...",
    "expected_effect": "...",
    "unlocks": ["Phase 4 Business Pillars"],
    "blocked_by": [],
    "risk_reduced": "market_validity"
  },
  "do_not_do_yet": [],
  "pending_approvals": [],
  "stale_items": [],
  "confidence": {
    "state_confidence": "MEDIUM",
    "reason": "..."
  },
  "source_state_version": "..."
}
```

Use existing services:

- `VentureStateService`
- `VentureCockpitService`
- `venture_changes.py`
- `VentureSafetyGuidanceService`
- `ActionRecommendationService`
- `VOSRecordService`

Frontend:

- Add reusable `VentureGuidancePanel.jsx`.
- Use it in dashboard/cockpit, phase page, mind map, value zone and action center.
- Keep it compact. It should guide, not become a chatbot.

### Acceptance Criteria

- User sees one clear next action.
- UI explains why that action matters.
- UI explains what the action unlocks or protects.
- UI shows what not to do yet.
- Same guidance is consistent across dashboard, mind map and phase pages.

### Definition Of Done

- Backend tests cover at least:
  - blocked phase
  - stale evidence
  - pending approval
  - no evidence
  - action already approved
- Playwright test checks guidance consistency across at least three pages.

## P2-2 - First 15-Minute CEO Onboarding

### Problem

CEO Section 3.2 defines the first 15 minutes very specifically. It is not a generic onboarding form. It must orient the founder, detect biggest risk and produce one useful next action.

### Required Solution

Upgrade onboarding into an initial orientation flow aligned with the CEO doc.

### Implementation Logic

Inspect:

- `changepreneurship-backend/src/routes/onboarding_v1.py`
- `changepreneurship-enhanced/src/pages/OnboardingPage.jsx`
- `changepreneurship-backend/src/services/user_type_detection_service.py`

Flow must include:

1. Promise and warning:
   - "This system helps reduce avoidable venture failure."
   - "It will challenge unsafe assumptions."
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
4. AI role explanation:
   - AI helps structure and generate, but gates/blocks are system-governed.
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
   - regulated/legal sensitivity
7. Initial Orientation Snapshot:
   - current stage
   - main risk
   - recommended next step
   - what not to do yet
   - which phase starts now

### Acceptance Criteria

- A new user gets a useful snapshot without completing a full phase.
- Snapshot is saved and visible in cockpit/dashboard.
- Snapshot feeds `VentureStateService` and does not live only in frontend state.
- Regulated/legal or low-runway answers trigger safer guidance.

### Definition Of Done

- Backend tests for onboarding snapshot computation.
- Playwright happy path for first 15 minutes.
- Playwright edge path for low runway/high risk.

## P3-1 - Score Freshness, Confidence And Expiry

### Problem

CEO Section 6 says score, confidence and freshness must be separate. Current code has stale evidence and some confidence fields, but not a unified score state.

### Required Solution

Create a unified scoring freshness model and expose it everywhere relevant.

### Implementation Logic

Add model or structured service output:

- `ScoreState`
  - `dimension`
  - `score`
  - `confidence`
  - `freshness_state`: `CURRENT | AGING | STALE | EXPIRED`
  - `last_evidence_at`
  - `stale_at`
  - `expired_at`
  - `reason`
  - `affected_phase_ids`
  - `affected_document_ids`

Backend:

- Add service `score_freshness_service.py`.
- Feed it with evidence timestamps, phase status, deliverable approvals, re-entry state and external action outcomes.
- Make `VentureStateService` include score freshness summary.
- Make documents and deliverables know when score changes make them stale.

Frontend:

- Show freshness badges beside scores.
- Do not show old high score as current if evidence expired.
- Explain unlock action for stale/expired scores.

### Acceptance Criteria

- Old market evidence makes market validity score stale.
- Stale score marks relevant deliverables as needing review.
- Expired score cannot unlock external-ready status.
- User can see whether a score is low because evidence is weak, missing, stale or contradictory.

### Definition Of Done

- Backend tests for CURRENT, AGING, STALE, EXPIRED.
- UI test showing stale score on dashboard and phase page.
- Existing gates use freshness where CEO-critical.

## P3-2 - Founder Operating Matrix V1

### Problem

The CEO doc defines founder type and sector as dynamic routing inputs, not vanity labels. Current implementation is too thin.

### Required Solution

Implement Founder Operating Matrix V1 with founder overlays, sector families and routing implications.

### Implementation Logic

Add or extend service:

- `founder_operating_matrix_service.py`

It should produce:

- primary founder overlay
- secondary overlays
- sector family
- risk modifiers
- recommended support style
- skipped/accelerated checks if justified
- required caution checks
- confidence and reason
- evidence used

Support at minimum the CEO overlay list:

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

Support sector families at minimum:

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

### Acceptance Criteria

- Matrix affects routing, guidance, benchmark cohort and safety warnings.
- User can see why a type/sector was inferred.
- User can correct/confirm it.
- Low confidence uses unknown/hybrid, not fake certainty.

### Definition Of Done

- Backend tests for at least 8 founder overlays and 6 sector families.
- UI shows matrix in Venture Profile.
- VentureState includes matrix summary.
- Benchmark cohort uses matrix only when confidence is sufficient.

## P4-1 - Document Versioning And Approval Freeze

### Problem

CEO Section 5 says documents are living views until approved/exported. External outputs need controlled versioning, user approval and frozen snapshots. Current code has deliverables and version records, but the full freeze/supersede lifecycle is not guaranteed.

### Required Solution

Make document lifecycle explicit and enforce it.

### Implementation Logic

Lifecycle:

- `INTERNAL_VIEW`
- `DRAFT`
- `REVIEW_REQUIRED`
- `APPROVED`
- `EXTERNAL_READY`
- `EXPORTED`
- `STALE`
- `SUPERSEDED`
- `BLOCKED`

Rules:

- Internal views may update from records.
- Approved documents are frozen.
- If underlying records change, approved docs become `STALE` or require re-approval.
- Exported documents remain frozen forever.
- New exports create a new version.
- External-ready requires approval, freshness and no hard blockers.

### Acceptance Criteria

- Editing evidence after a document is approved marks it stale.
- Exported document content does not change retroactively.
- New export creates a new VersionRecord.
- UI shows current version and stale reason.

### Definition Of Done

- Backend tests for approve, export, stale, supersede.
- VOS VersionRecord write path exists.
- Deliverables UI shows version/freshness/approval state.

## P4-2 - Data Control, Deletion And Benchmark Consent

### Problem

The CEO doc requires user agency and privacy. Consent logs exist, but full data control is not complete.

### Required Solution

Add user-facing data inventory, export and deletion controls.

### Implementation Logic

Backend endpoints:

- `GET /api/v1/account/data-inventory`
- `GET /api/v1/account/export`
- `POST /api/v1/account/delete-request`
- `DELETE /api/v1/account/delete`

Inventory should include:

- profile/account
- assessments
- venture records
- evidence
- actions
- deliverables
- VOS records
- connections
- consent logs
- benchmark contributions

Deletion rules:

- User personal records deleted or anonymized.
- External tokens revoked/cleared.
- Benchmark aggregate survives only if non-identifying.
- Consent revocation must stop future benchmark contribution.

### Acceptance Criteria

- User can see what data exists.
- User can revoke benchmark sharing.
- User can disconnect accounts.
- User can request/delete account.
- Deletion does not leave live external tokens.

### Definition Of Done

- Backend tests for consent revoke, connection delete, account delete/export.
- UI controls added to Account/Consent settings.
- No API response leaks tokens.

## P5-1 - Benchmark And Outcome Engine

### Problem

CEO Section 6.4 says responsible delays/stops are success outcomes too. Benchmarks must not fake precision. Current benchmark model is early.

### Required Solution

Implement outcome tracking and cautious benchmark surfacing.

### Implementation Logic

Add records:

- `OutcomeCheckIn`
- `BenchmarkContributionRecord`

Track:

- venture continued
- paused responsibly
- stopped responsibly
- pivoted
- launched
- got revenue
- avoided unsafe action
- external validation completed
- harm avoided

Benchmark rules:

- minimum cohort size required
- confidence labels only
- no leaderboards
- no individual identification
- show "insufficient data" instead of fake precision

### Acceptance Criteria

- User can complete monthly/quarterly check-in.
- Responsible non-start or pause counts as positive safety outcome.
- Benchmarks show confidence/sample-size label.
- No benchmark is shown below minimum sample size.

### Definition Of Done

- Backend tests for anonymized contribution and min sample size.
- UI shows benchmarks only when allowed.
- Outcome data updates VentureState and VOS metrics.

## P6-1 - AI Governance Completion

### Problem

CEO Section 7 says AI can generate, interpret and assist, but cannot override rules, fake facts, act externally without consent or hide uncertainty. Current guardrails exist, but enforcement must be universal.

### Required Solution

Ensure every AI endpoint uses structured context, policy metadata and explicit limits.

### Implementation Logic

Audit routes:

- `ai_routes.py`
- `ai_recommendations.py`
- `ai_adoption_roadmap.py`
- `adaptive_assessment.py`
- deliverable generation routes

Every AI-generated output must include:

- source records used
- confidence/uncertainty
- not-professional-advice disclaimer where relevant
- blocked claims
- external readiness status
- user approval requirement if external-facing

AI must never:

- mark a phase complete
- override blockers
- create fake evidence
- generate external-ready docs without approval
- execute external actions
- present probabilities as truth

### Acceptance Criteria

- AI output cannot bypass deterministic phase gates.
- AI-generated docs include metadata.
- AI recommendations reference canonical next action.
- High-risk topics route to professional review guidance.

### Definition Of Done

- Tests for AI cannot unlock phase.
- Tests for AI cannot create direct evidence.
- Tests for AI doc metadata.
- UI shows AI-generated metadata where documents/actions are created.

## P7-1 - CEO-Grade Dashboard/Cockpit Upgrade

### Problem

The cockpit exists, but the CEO doc wants every login to immediately answer what matters now. This should be the user's operating command center, not a decorative dashboard.

### Required Solution

Upgrade dashboard/cockpit to show:

- current venture state
- one next responsible action
- why this action matters
- what changed since last visit
- blockers and unlock conditions
- pending approvals
- stale documents/evidence
- external action status
- what not to do yet
- VOS record health

### Implementation Logic

Backend:

- Compose from `VentureStateService`, `VentureGuidanceService`, `VentureCockpitService`, `VOSRecordService`, `ActionService`.

Frontend:

- Use existing style.
- Keep dense and operational.
- No marketing hero.
- Avoid nested cards.
- Make action/approval buttons obvious.

### Acceptance Criteria

- In 30 seconds, a user can answer:
  - where am I?
  - what should I do next?
  - why?
  - what is blocked?
  - what changed?
  - what should I avoid?
- Dashboard and mind map agree.
- Dashboard and action center agree.

### Definition Of Done

- Playwright screenshot/visual check for desktop and mobile.
- Cross-surface source-of-truth test passes.
- No frontend-only state creates dashboard truth.

---

# Sprint Plan

## Sprint 0 - Stabilize Truth

Do first:

1. P0-1 Restore green Docker baseline.
2. P0-2 Lock one source of truth across all user surfaces.

Do not proceed to new feature work until these are green.

## Sprint 1 - Make VOS Operational

1. P1-1 Complete VOS record write paths.
2. P4-1 Document versioning and approval freeze.

Goal: dashboards and docs become views over records, not separate truth.

## Sprint 2 - Trusted Action Proof

1. P1-2 Trusted Action System Proof.
2. Integrate receipts into VOS and dashboard.

Goal: prove the CEO 90-day requirement with one narrow, traceable external action path.

## Sprint 3 - Guidance Layer

1. P2-1 Causal Guidance Layer.
2. P7-1 Dashboard/Cockpit Upgrade.

Goal: user always understands what to do, why, what it unlocks and what is unsafe.

## Sprint 4 - Personalization And Trust Depth

1. P2-2 First 15-Minute CEO Onboarding.
2. P3-1 Score Freshness, Confidence And Expiry.
3. P3-2 Founder Operating Matrix V1.

Goal: system adapts to founder reality, not generic founder stereotypes.

## Sprint 5 - Governance, Privacy, Benchmarks

1. P4-2 Data Control, Deletion And Benchmark Consent.
2. P5-1 Benchmark And Outcome Engine.
3. P6-1 AI Governance Completion.

Goal: platform becomes ethically durable and CEO-aligned beyond MVP.

---

# Non-Negotiable Guardrails For Claude

- Do not remove failing tests to make the suite green.
- Do not hardcode demo truth in the frontend.
- Do not use localStorage or frontend progress as source of truth for gates.
- Do not show `VALIDATED_COMPLETE` without backend evidence/gate proof.
- Do not show external action success without a receipt.
- Do not call sandbox execution a real external integration.
- Do not upgrade VOS to `v1_full` until all 12 record types have real write paths and tests.
- Do not let AI override blockers or phase gates.
- Do not expose tokens in API responses.
- Do not fake benchmark precision.
- Do not build decorative UI before truth/action consistency is green.

---

# What Claude Should Report Back

For every completed task, Claude must report:

1. Files changed.
2. What CEO requirement the change satisfies.
3. What source-of-truth was used.
4. What tests were added or updated.
5. Docker verification output.
6. Any remaining gap or honest limitation.

If Claude cannot complete a task, it must say exactly what blocked it and what smaller safe step was completed instead.
