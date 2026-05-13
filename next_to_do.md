# NEXT_TO_DO - CLAUDE EXECUTION HANDOFF

Date: 2026-05-13
Repo: `E:\GIT\001-Changepreneurship`
Branch/context: `eco-system-wiring`
Inputs used:

- `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt`
- `gpt2_review.md`
- `claude2_review.md`
- current codebase structure

## 0. Executive Direction

This file supersedes older `next_to_do.md`, `gpt_review.md`, `gpt2_review.md`, `claude_review.md`, and `claude2_review.md` as the coding handoff.

The CEO document makes the core launch loop clear:

1. Diagnose the user and venture.
2. Take or guide a real-world action safely.
3. Track the outcome, learn, and update the next action.

In CEO Section 13.2, the top engineering priority is also clear:

The platform becomes worthless if it cannot take the right action safely, accurately, with permission, and with full traceability.

Therefore the next work should not start with broad UI polish, content, gamification, large dashboards, or extra assessment questions. The next work should make the existing ecosystem operational:

- VOS records must be written by real product events.
- External action flow must be approval-based, permission-based, receipt-based, and idempotent.
- Outcomes must update the venture state and VOS.
- Guidance must explain what to do next and why.
- Only then expand onboarding, score freshness, founder/sector routing, privacy, benchmarks, and longitudinal KPIs.

## 1. Current Assumption To Verify

`claude2_review.md` claims P0 is complete and all six Playwright suites are green:

- `guard.spec.js`
- `action-lifecycle.spec.js`
- `platform-source-of-truth.spec.js`
- `ecosystem-source-of-truth.spec.js`
- `smoke.spec.js`
- `mindmap-valuezone.spec.js`

Do not assume this is true. First task is to verify it through Docker and record the real result.

## 2. Non-Negotiable Rules

1. All tests and app checks must run through Docker.
2. Do not delete, skip, or weaken tests just to pass.
3. Do not hardcode demo truth in frontend.
4. Do not use localStorage, URL params, or frontend progress as source of truth for phase gates.
5. `VentureStateService` remains the canonical source for phase status, blockers, evidence, deliverables, and next action.
6. VOS stays `v1_structural` until all 12 record families have real product-event write paths and tests.
7. Do not call sandbox/test execution a real external send.
8. Do not show external action success without approval, permission check, audit trail, idempotency, and receipt.
9. AI may explain, summarize, draft, and recommend. AI must not validate phases, remove blockers, create direct evidence, or execute external actions without approval.
10. Sensitive dimensions such as financial vulnerability, burnout, legal/regulatory risk, and personal stability must not be shown as raw low numbers without context and an allowed path.

---

# P0 - Verification Gate

## Task P0-1 - Verify Current Docker Baseline

### Problem

`claude2_review.md` says P0 is green. Before starting new feature work, verify that the actual codebase is green in Docker.

### Commands

Run these from repo root:

```powershell
docker compose up -d --build backend frontend
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/guard.spec.js --config=landing.config.js --project=chromium
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/action-lifecycle.spec.js --project=chromium
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/platform-source-of-truth.spec.js --project=chromium
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/smoke.spec.js --project=chromium
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/mindmap-valuezone.spec.js --project=chromium
```

If a backend pytest suite exists and is stable in Docker, also run it.

### Acceptance Criteria

- All six Playwright suites are run.
- Pass/fail counts are recorded in Claude final report.
- If anything fails, stop feature work and create/fix a new P0 task first.

### Definition Of Done

- Claude final report includes exact command output summary.
- If green, proceed to P1.
- If red, report failing file, line, expected, actual, and fix.

---

# P1 - Make VOS Operational, Not Just Structural

CEO anchor:

- Section 5 says the final deliverable is a living Venture Operating System, not a static dashboard or document folder.
- Section 5 requires connected records, traceability, version history, evidence links, approvals, and updateability.
- Section 13 requires Diagnose -> Act -> Measure. That loop needs reliable records.

## Task P1-1 - Audit VOS Record Operational Status

### Problem

The code has VOS record models and read endpoints, but some record families are still structural only. A model plus GET endpoint is not enough. Product events must write records.

### Files To Read First

- `changepreneurship-backend/src/models/vos_records.py`
- `changepreneurship-backend/src/services/vos_record_service.py`
- `changepreneurship-backend/src/routes/vos.py`
- `changepreneurship-backend/src/routes/actions.py`
- `changepreneurship-backend/src/routes/safety.py`
- `changepreneurship-backend/src/routes/deliverables.py`
- `changepreneurship-backend/src/models/external_connection.py`
- `changepreneurship-backend/src/models/user_action.py`

### Required Solution

Add an operational status map to `/api/v1/vos/summary`.

For each VOS record family, return:

```json
{
  "record_type": "versions",
  "model_exists": true,
  "read_endpoint_exists": true,
  "write_path_exists": false,
  "last_written_at": null,
  "write_sources": [],
  "missing_reason": "No product event currently creates VersionRecord"
}
```

Required record families:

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

### Logic Guidance

Do not lie. If a record family has a model and a read endpoint but no write path, mark it as `write_path_exists: false`.

Keep:

```text
version = v1_structural
maturity = structural
```

Do not expose `v1_full` yet.

### Acceptance Criteria

- `/api/v1/vos/summary` includes `record_operational_status`.
- `missing_write_paths` is computed from actual operational status.
- No record family is marked operational without at least one tested write source.
- Existing VOS tests are updated to check honesty fields.

### Definition Of Done

- Backend/API tests prove the summary shape.
- Claude final report lists which record families are operational and which are still structural.

## Task P1-2 - Wire IntegrationRecord From Connected Accounts

### Problem

CEO requires external platforms to become integrated action channels. The code has `ExternalConnection`, but VOS must record integrations as part of the living operating system.

### Required Solution

When a connected account is created, activated, revoked, expired, or deleted, write/update an `IntegrationRecord`.

### Files To Touch

- `changepreneurship-backend/src/routes/safety.py`
- `changepreneurship-backend/src/services/vos_record_service.py`
- `changepreneurship-backend/src/models/external_connection.py`
- tests around safety/connections or VOS

### Implementation Logic

Add VOS service methods:

```python
record_integration_connected(user_id, venture_id, connection)
record_integration_revoked(user_id, venture_id, connection, reason)
record_integration_status_changed(user_id, venture_id, connection, previous_status, new_status, reason)
```

The record should include:

- platform
- permission level
- connection status
- connected_at / revoked_at
- source connection id
- whether tokens are present without exposing token values
- status reason

### Acceptance Criteria

- Creating a connection creates or updates an IntegrationRecord.
- Revoking/deleting a connection updates IntegrationRecord status.
- `/api/v1/vos/integrations` reflects the connection lifecycle.
- Token values never appear in API responses or VOS records.

### Definition Of Done

- Backend tests cover connect and revoke/delete.
- VOS summary marks `integrations.write_path_exists = true`.

## Task P1-3 - Wire DocumentRecord, ApprovalRecord, And VersionRecord From Deliverables

### Problem

CEO Section 5 says external outputs must be controlled states, not simple download buttons. Approved/exported documents must be frozen and versioned. Current deliverables/VOS are not yet strong enough.

### Required Solution

Create/update VOS records when deliverables are generated, approved, exported, made stale, or superseded.

### Files To Read First

- `changepreneurship-backend/src/routes/deliverables.py`
- `changepreneurship-backend/src/services/vos_record_service.py`
- `changepreneurship-backend/src/models/vos_records.py`
- `changepreneurship-backend/src/services/venture_state_service.py`
- any deliverable approval/export routes

### Required Lifecycle States

Use these states where possible:

- `INTERNAL_VIEW`
- `DRAFT`
- `REVIEW_REQUIRED`
- `APPROVED`
- `EXTERNAL_READY`
- `EXPORTED`
- `STALE`
- `SUPERSEDED`
- `BLOCKED`

### Implementation Logic

Add service methods:

```python
record_document_generated(...)
record_document_approved(...)
record_document_exported(...)
record_document_stale(...)
record_document_superseded(...)
record_version_created(...)
record_version_superseded(...)
```

Rules:

1. Generated deliverable -> DocumentRecord.
2. Approved deliverable -> ApprovalRecord + VersionRecord.
3. Exported deliverable -> frozen VersionRecord + DocumentRecord export metadata.
4. Underlying evidence/assumption/risk changes after approval -> document becomes STALE.
5. New approved/exported version -> previous version becomes SUPERSEDED when appropriate.

### Acceptance Criteria

- Approving a deliverable creates ApprovalRecord and VersionRecord.
- Exporting a deliverable creates a frozen version.
- `/api/v1/deliverables` returns non-null `version_id` after approval/export where possible.
- `/api/v1/vos/documents`, `/api/v1/vos/approvals`, `/api/v1/vos/versions` reflect lifecycle.
- VOS summary marks documents/approvals/versions operational only after tests pass.

### Definition Of Done

- Backend tests cover generate, approve, export, stale, supersede.
- No exported document content changes retroactively.
- UI, if touched, labels document state honestly.

## Task P1-4 - Wire TaskRecord And MetricRecord From User Actions

### Problem

CEO Section 13 says the platform must track what advice was given, what action was taken, whether it worked, and what next step follows. UserAction already exists, but VOS task/metric records must be updated consistently.

### Required Solution

Every important UserAction lifecycle event should write/update VOS records.

### Files To Touch

- `changepreneurship-backend/src/services/user_action_service.py`
- `changepreneurship-backend/src/models/user_action.py`
- `changepreneurship-backend/src/services/vos_record_service.py`
- `changepreneurship-backend/src/routes/actions.py`

### Required Mapping

- Action proposed -> TaskRecord created.
- Action approved -> TaskRecord status update + ApprovalRecord.
- Action execution started -> TaskRecord status update.
- Action executed/manual-send-required -> TaskRecord status update.
- Outcome recorded -> MetricRecord and/or TaskRecord completion.
- Action marked stale -> TaskRecord stale or superseded.

### Acceptance Criteria

- Proposing an action creates a TaskRecord.
- Approving an action creates ApprovalRecord.
- Recording outcome creates MetricRecord.
- Stale action is reflected in related VOS task.
- `/api/v1/vos/tasks` and `/api/v1/vos/metrics` reflect action lifecycle.

### Definition Of Done

- Backend tests cover propose, approve, execute/manual-send, outcome, stale.
- VOS summary marks tasks/metrics operational only if tests exist.

## Task P1-5 - Minimal Relationship/Outreach Write Path

### Problem

CEO VOS is network-aware. It must know who needs to be contacted, what outreach happened, who replied, and what the relationship status is. Current code has outreach/action pieces, but no complete relationship flow.

### Required Solution

Implement a minimal write path from outreach actions into relationship/outreach VOS records. Do not build full CRM yet.

### Implementation Logic

When an action type is outreach-like:

- `SEND_VALIDATION_OUTREACH`
- `VALIDATION_OUTREACH`
- `SEND_OUTREACH`
- `DRAFT_OUTREACH`
- `DRAFT_FOLLOWUP`
- mentor/customer/contact-oriented actions

create or update:

- OutreachRecord
- RelationshipRecord if the target contact/person/platform is known

Minimum fields:

- target name/email/platform if available
- relationship type if known
- action id
- message subject/title
- status: drafted, approved, sent, manual_send_required, replied, no_response, stale
- last_contacted_at
- next_follow_up_at if available

### Acceptance Criteria

- Outreach action creates OutreachRecord.
- Executed/manual-send outreach updates OutreachRecord status.
- Outcome recorded updates outreach/relationship status.
- VOS summary marks outreach operational.
- Relationship may remain partial if no target identity exists, but this must be honest in operational status.

### Definition Of Done

- Backend tests cover at least one outreach action lifecycle.
- No full CRM UI required in this task.

---

# P2 - Trusted Action System Proof

CEO anchor:

- Section 13.2 says unsafe, incorrect, unreliable, or untraceable actions make the platform worthless.
- The platform can survive rough UI, limited integrations, and a basic dashboard.
- It cannot survive wrong external actions, duplicate sends, hidden permissions, or fake receipts.

## Task P2-1 - Choose One Narrow External Action Path

### Problem

The code has policy, approvals, manual mode, and sandbox execution, but no proven connected-account execution path.

### Required Choice

Pick exactly one first path:

Preferred:

- Email validation outreach through a development-safe/test provider mode.

Alternative:

- MicroMentor mentor-search/profile/outreach flow if the current code makes that safer.

Do not implement many integrations. One narrow path, done correctly, is better.

### Acceptance Criteria

- Claude documents the chosen path before implementing.
- Chosen path can run in Docker test mode.
- Test mode is clearly labelled as test/dry-run and never shown as a real external send.

### Definition Of Done

- Chosen path is recorded in Claude final report with reason.

## Task P2-2 - Add Executor Adapter Interface

### Problem

Action execution must be consistent, auditable, and idempotent.

### Required Solution

Create a generic executor interface/service pattern.

### Suggested Files

- `changepreneurship-backend/src/services/action_executors/base.py`
- `changepreneurship-backend/src/services/action_executors/email_validation_executor.py`
- or equivalent structure matching existing project style

### Required Interface

```python
can_execute(action, connection) -> PolicyResult
prepare_payload(action) -> dict
execute(action, connection, idempotency_key) -> ExecutionResult
record_receipt(action, result) -> Receipt
```

ExecutionResult must include:

- success boolean
- mode: test, dry_run, live, manual
- provider
- provider_message_id or deterministic test receipt id
- timestamp
- idempotency key
- payload hash
- error code/message if failed

### Acceptance Criteria

- Executor refuses stale action.
- Executor refuses unapproved action.
- Executor refuses missing/invalid connection.
- Executor is idempotent for duplicate execution.

### Definition Of Done

- Unit/backend tests cover refusal and idempotency.

## Task P2-3 - Update ActionExecutionPolicyService

### Problem

Policy must be honest about whether live execution is possible. It must not return `LIVE_EXTERNAL_SEND` unless a real executor is wired and enabled.

### Required Solution

Update `ActionExecutionPolicyService` to know executor availability.

### Rules

1. Stale action -> `MANUAL_SEND_REQUIRED`, blocked reason `stale_action`.
2. No required platform -> `MANUAL_SEND_REQUIRED`.
3. Missing connection -> `CONNECTION_REQUIRED`.
4. Inactive/expired connection -> `CONNECTION_REQUIRED`.
5. Insufficient permission -> `CONNECTION_REQUIRED`.
6. Executor not enabled/wired -> `MANUAL_SEND_REQUIRED`, reason `no_live_executor`.
7. Executor enabled, connection valid, action approved, not stale -> `LIVE_EXTERNAL_SEND`.

### Acceptance Criteria

- Policy tests cover all seven rules.
- No action type gets live mode just because a platform is mapped.
- Policy response includes required platform, permission, connection status, executor availability.

### Definition Of Done

- Existing action lifecycle tests still pass.

## Task P2-4 - Execute Approved Action With Receipt And VOS Updates

### Problem

CEO requires action traceability. Approval alone is not enough. Execution must create audit entries, receipts, and outcome-ready records.

### Required Solution

Update `UserActionService` and routes so executing an approved action:

- checks policy
- uses executor if available
- otherwise sets manual-send-required honestly
- records audit trail
- records receipt
- updates VOS TaskRecord, ApprovalRecord, IntegrationRecord, MetricRecord where relevant
- invalidates/refreshes VentureState cache if needed

### Acceptance Criteria

- Missing connection -> blocked with clear reason.
- Insufficient permission -> blocked with clear reason.
- Stale action -> blocked.
- Unapproved action -> blocked.
- Approved + valid connection + executor enabled -> receipt created.
- Duplicate execution -> same receipt or idempotency conflict, not duplicate send.
- Manual-send-required is not shown as live success.

### Definition Of Done

- Backend tests for missing connection, insufficient permission, stale action, unapproved action, success, duplicate.
- Action lifecycle Playwright test updated if UI changes.

## Task P2-5 - Action Center UI: Permission, Cost, Approval, Receipt

### Problem

User must understand what will happen before an external action. The UI must not hide permission, connection, cost, or approval status.

### Required Solution

Update Action Center UI for the chosen action path.

### UI Must Show

- action status
- approval status
- required platform
- required permission
- connected account status
- execution mode: manual, connection required, draft-only, live/test
- cost/credit implication if available
- risk warning if relevant
- receipt after execution
- next follow-up/outcome recording prompt

### Acceptance Criteria

- User cannot click "execute/send" before approval.
- If connection missing, UI routes to connect account.
- If manual-send-required, UI says manual-send-required and does not pretend to send.
- Receipt is visible after execution.

### Definition Of Done

- Playwright test covers UI state before approval, missing connection, and receipt state.

---

# P3 - Progress, Outcome, And Learning Loop

CEO anchor:

- Section 13.1 says third essential launch feature is progress, outcome, and benchmark tracking.
- The platform must know what action was taken, whether someone replied, whether the user moved forward, what worked, and what next step follows.

## Task P3-1 - Normalize Action Outcome Recording

### Problem

The platform needs a consistent way to record action outcomes. Without outcomes, it cannot learn, benchmark, or recommend the next step responsibly.

### Required Solution

Create or normalize action outcome recording.

### Files To Inspect

- `changepreneurship-backend/src/models/user_action.py`
- `changepreneurship-backend/src/routes/actions.py`
- `changepreneurship-backend/src/services/user_action_service.py`
- `changepreneurship-backend/src/services/meaningful_activity_service.py`
- `changepreneurship-backend/src/services/vos_record_service.py`

### Required Outcome Fields

- action_id
- outcome_type:
  - sent
  - replied
  - no_response
  - booked_meeting
  - validation_signal_positive
  - validation_signal_negative
  - mentor_found
  - customer_interest
  - blocked
  - user_abandoned
  - unsafe_action_avoided
- outcome_notes
- evidence_created boolean
- metric impact
- next_follow_up_at
- recorded_at

### Acceptance Criteria

- User/API can record outcome for an executed/manual action.
- Outcome updates action status.
- Outcome writes MetricRecord.
- Strong outcomes can suggest evidence creation but must not automatically create direct evidence unless existing product rules allow it.
- Outcome changes guidance next action.

### Definition Of Done

- Backend tests for at least replied, no_response, positive validation, unsafe_action_avoided.

## Task P3-2 - Add Minimal Progress/Outcome Snapshot

### Problem

The CEO loop needs a simple progress view. It does not need full longitudinal analytics yet.

### Required Solution

Add an endpoint or extend cockpit/guidance with progress outcome summary:

```json
{
  "actions_taken": 3,
  "waiting_items": 2,
  "responses_received": 1,
  "outcomes_recorded": 2,
  "next_follow_up": "...",
  "main_blocker": "...",
  "latest_learning": "...",
  "benchmark_status": "insufficient_data"
}
```

### Acceptance Criteria

- Summary comes from UserAction, outcome records, VOS metrics, and VentureState.
- No fake benchmark precision.
- Used by guidance/cockpit later.

### Definition Of Done

- Backend test with seeded actions/outcomes.

---

# P4 - Causal Guidance Layer And Cockpit

CEO anchor:

- Section 5 says the cockpit must show what exists, what is known, what is unproven, what is blocked, what changed, what requires approval, and next action.
- It must not become a generic ERP, document folder, chatbot, or chaotic dashboard.

## Task P4-1 - Backend Venture Guidance Service

### Problem

Current cockpit shows useful pieces, but the product still needs one deterministic guidance layer explaining what to do next and why.

### Required Solution

Add:

- `changepreneurship-backend/src/services/venture_guidance_service.py`
- route `GET /api/v1/venture/guidance`

### Compose From

- `VentureStateService`
- `VentureCockpitService`
- `venture_changes.py` logic or event records
- `VentureSafetyGuidanceService`
- `UserActionService`
- `VOSRecordService`
- action outcome/progress summary from P3

### Response Shape

```json
{
  "current_position": {
    "phase_id": "market_research",
    "phase_number": 3,
    "phase_status": "DRAFT_COMPLETE",
    "venture_mode": "VALIDATION"
  },
  "what_changed": [],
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
  "waiting_items": [],
  "stale_items": [],
  "outcome_summary": {},
  "source_state_version": "..."
}
```

### Decision Priority

Guidance should choose next action in this order:

1. hard stop / hard blocker
2. stale external-ready document or stale evidence that affects current path
3. pending approval needed before action
4. waiting follow-up/outcome recording
5. missing direct evidence for next gate
6. current unlocked phase task
7. re-entry review

### Acceptance Criteria

- Guidance returns exactly one primary next action.
- Guidance explains why now and what it unlocks/protects.
- Guidance includes do-not-do-yet warnings.
- Guidance is deterministic. AI may later explain it, but not decide it.

### Definition Of Done

- Backend tests cover blocked phase, stale evidence, pending approval, waiting follow-up, missing evidence, and normal next phase.

## Task P4-2 - Frontend VentureGuidancePanel

### Problem

The user needs intuitive guidance, not a chatbot/avatar. It should be visible where decisions happen.

### Required Solution

Add reusable component:

- `changepreneurship-enhanced/src/components/VentureGuidancePanel.jsx`

Use it in:

- dashboard/cockpit
- phase page
- mind map
- value zone
- action center

### UI Requirements

Show:

- one next action
- why this matters
- what it unlocks
- blocked by
- what not to do yet
- pending approvals
- stale/waiting items

Keep it compact. No giant hero, no marketing copy, no chatbot look.

### Acceptance Criteria

- Same guidance appears consistently across at least three pages.
- If backend next action changes, all surfaces update.
- No surface computes a different next action locally.

### Definition Of Done

- Playwright cross-surface test confirms same next action appears on dashboard, mind map, and action center.

## Task P4-3 - CEO-Grade Cockpit Upgrade

### Problem

The dashboard should feel like a venture control room. It should not be a generic card dashboard.

### Required Dashboard Sections

1. Current venture state.
2. Top blocker.
3. One next responsible action.
4. Why this action matters.
5. Cost/approval/permission status.
6. Recent evidence and recent changes.
7. Waiting follow-ups.
8. Stale documents/evidence.
9. What not to do yet.
10. VOS record health.

### Acceptance Criteria

- User can answer in under 30 seconds:
  - where am I?
  - what changed?
  - what should I do next?
  - why?
  - what is blocked?
  - what should I avoid?
- Dashboard, mind map, value zone, and action center agree.

### Definition Of Done

- Playwright visual check for desktop and mobile.
- Source-of-truth test remains green.

---

# P5 - First 15-Minute CEO Intake And Diagnosis

CEO anchor:

- Section 13.1 says intelligent intake and user diagnosis is one of the three launch essentials.
- Section 3 says first 15 minutes should orient the user, detect biggest risk, and produce one concrete next action.

## Task P5-1 - Audit Current Onboarding vs CEO First 15 Minutes

### Problem

Onboarding exists, but it is unclear whether it matches the CEO first-session doctrine.

### Files To Read

- `changepreneurship-backend/src/routes/onboarding_v1.py`
- `changepreneurship-enhanced/src/pages/OnboardingPage.jsx`
- `changepreneurship-backend/src/services/user_type_detection_service.py`
- `changepreneurship-backend/src/services/path_decision_engine.py`
- `changepreneurship-backend/src/services/venture_state_service.py`

### Required Audit Output

Claude must list:

- which CEO first-session requirements already exist
- which are partial
- which are missing
- exact files/lines to change

### Definition Of Done

- Audit included in Claude final report before implementation.

## Task P5-2 - Implement First Snapshot Service

### Required Solution

Add:

- `changepreneurship-backend/src/services/first_snapshot_service.py`
- route `GET /api/v1/onboarding/snapshot` if not present
- route/action to create/update snapshot after onboarding

### Required Snapshot Fields

- starting point
- founder-readiness signal
- idea-clarity signal
- evidence signal
- main risk
- recommended next step
- what not to do yet
- initial phase route
- confidence/reason

### Logic Guidance

Use fixed rules, not AI, to classify:

- low runway
- no idea
- rough idea
- already building
- already selling
- stuck
- restart after failure
- side hustle
- team venture
- regulated/high-risk

AI may later explain the snapshot, but cannot decide blockers.

### Acceptance Criteria

- New user gets snapshot without completing full phase.
- Snapshot persists in backend.
- Snapshot is included in VentureState or cockpit/guidance.
- Low runway/high-risk/regulated answers trigger safer path.

### Definition Of Done

- Backend tests for normal, low runway, no idea, regulated sector.

## Task P5-3 - Onboarding UI Flow

### Required Flow

1. Promise and warning.
2. Starting point selection with 9 options.
3. Privacy/data explanation.
4. AI role explanation.
5. Permission to begin first check.
6. High-signal questions:
   - stage
   - goal
   - idea/problem
   - target user
   - evidence
   - runway
   - time capacity
   - biggest fear/risk
   - legal/regulatory sensitivity
7. First Snapshot display.

### Acceptance Criteria

- Onboarding does not duplicate Phase 1 unnecessarily.
- Answers feed backend snapshot.
- Snapshot appears before user is thrown into full assessment.
- UI is clear, compact, and not marketing-heavy.

### Definition Of Done

- Playwright onboarding happy path.
- Playwright low runway/high-risk path.

---

# P6 - Score Freshness, Confidence, And Document Readiness

CEO anchor:

- Section 6 says low scores must be action signals, not judgments.
- Score, confidence, and freshness must be separate.
- Stale high scores must not create false safety.

## Task P6-1 - ScoreFreshnessService

### Problem

Current stale evidence/re-entry logic is useful but not enough. Scores need explicit freshness and confidence state.

### Required Solution

Add:

- `changepreneurship-backend/src/services/score_freshness_service.py`
- optional model `ScoreHistoryRecord` if persistence is needed

### Required Score State

```json
{
  "dimension": "market_validity",
  "status": "NEEDS_EVIDENCE",
  "score": null,
  "confidence": "LOW",
  "freshness_state": "STALE",
  "last_evidence_at": "...",
  "stale_at": "...",
  "expired_at": "...",
  "trend": "UNKNOWN",
  "reason": "...",
  "consequence": "...",
  "allowed_path": "...",
  "unlock_action": "...",
  "affected_documents": []
}
```

### Required States

- `CURRENT`
- `AGING`
- `STALE`
- `EXPIRED`
- `UNKNOWN`

### Acceptance Criteria

- Old market evidence becomes STALE.
- Very old market evidence becomes EXPIRED.
- Stale market score marks relevant docs as needing review.
- Expired score cannot support external-ready document state.
- Sensitive dimensions use status/action language first, not raw score first.

### Definition Of Done

- Backend tests cover current, aging, stale, expired, unknown.
- VentureState or guidance exposes score freshness summary.

## Task P6-2 - Low Score Communication Contract

### Problem

CEO Section 6.1 requires every low-score message to include six parts.

### Required Format

Every low-score/blocker message must include:

1. Status label.
2. Dimension name.
3. Reason.
4. Consequence.
5. Allowed path.
6. Unlock action.

### Acceptance Criteria

- Backend returns these fields for low-score/blocker dimensions.
- Frontend displays them in phase/cockpit/guidance where relevant.
- Sensitive dimensions do not show raw number as the main message.

### Definition Of Done

- Tests cover at least financial readiness, market evidence, time capacity, legal/regulatory risk.

---

# P7 - Founder Operating Matrix And Sector Classification

CEO anchor:

- Users do not start from the same place.
- Founder type and sector must affect routing, support, benchmarks, dashboard modules, risk warnings, and freshness.

## Task P7-1 - FounderOperatingMatrixService

### Required Solution

Add or extend:

- `changepreneurship-backend/src/services/founder_operating_matrix_service.py`

### Required Output

- primary overlay
- secondary overlays
- confidence
- evidence used
- support style
- routing modifiers
- safety modifiers
- benchmark cohort hints
- user confirmed/corrected status

### Minimum V1 Overlays

Implement at least these first:

- first-time founder
- side-hustle founder
- failed/restart founder
- nontechnical founder
- low-resource founder
- overconfident/under-validated founder
- corporate-transition founder
- returning founder
- regulated-sector founder
- unknown/hybrid

Full CEO overlay list can be added after V1.

### Acceptance Criteria

- Matrix appears in VentureState.
- User can confirm/correct overlay.
- Low confidence becomes unknown/hybrid.
- Matrix changes guidance/routing for at least 3 overlays:
  - nontechnical -> avoid premature paid development, recommend no-code/manual validation
  - low-resource -> low/no-cost route and spend gates
  - overconfident/under-validated -> stricter evidence reminders

### Definition Of Done

- Backend tests for at least 8 overlays.
- Venture Profile UI shows matrix with reason/confidence.

## Task P7-2 - Sector Classification V1

### Required Solution

Add sector family to venture profile/state.

### Minimum Sector Families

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
- finance/fintech
- legal/compliance
- deep-tech/research
- cybersecurity/privacy
- hybrid/unknown

### Acceptance Criteria

- Sector can be collected in onboarding or venture profile.
- User can correct/confirm sector.
- Regulated sectors trigger professional-review guidance.
- Sector feeds score freshness and benchmark cohort hints.

### Definition Of Done

- Backend tests for at least 6 sectors.
- UI field exists in Venture Profile or onboarding.

---

# P8 - Privacy, Data Control, And Benchmark Consent

CEO anchor:

- Section 12 requires user control, consent, deletion, disconnect, and anonymized benchmark handling.

## Task P8-1 - Data Inventory And Export

### Required Endpoints

- `GET /api/v1/account/data-inventory`
- `GET /api/v1/account/export`

### Inventory Categories

- account/profile
- onboarding snapshots
- assessments
- venture records
- evidence
- actions
- action receipts
- deliverables
- VOS records
- external connections
- consent logs
- benchmark contributions
- outcome records

### Acceptance Criteria

- User can see which categories exist.
- Export returns own data in JSON.
- Tokens are never exported in raw form.

### Definition Of Done

- Backend tests for inventory/export.

## Task P8-2 - Account Delete And Token Clearing

### Required Endpoints

- `POST /api/v1/account/delete-request`
- `DELETE /api/v1/account/delete`

### Rules

- Clear/revoke external tokens.
- Delete or anonymize personal records.
- Preserve only non-identifying aggregate benchmark data.
- Consent revocation stops future benchmark contribution.

### Acceptance Criteria

- Deleting account leaves no live external tokens.
- Benchmark aggregate cannot identify user.
- Consent log remains only as legally/operationally necessary and non-sensitive.

### Definition Of Done

- Backend tests for delete, token clearing, benchmark consent revoke.
- UI added to Account/Consent settings if feasible.

---

# P9 - Later CEO Modules After Core Loop Works

Do not start these before P1-P4 are stable unless explicitly instructed.

## P9-1 - Full CRM And Opportunity Pipeline

Build after minimal relationship/outreach records exist.

Needs:

- Contact management
- Relationship status
- Mentor/advisor/cofounder flags
- Opportunity pipeline for grants, customers, partners, investors, programs
- Deadline tracking
- Action Center integration

## P9-2 - Financial Runway Model And Commitment Gates

Build after score freshness foundation.

Needs:

- FinancialRunwayRecord
- runway staleness after 28 days
- spend/loan/job/hire/lease/inventory/development/public launch gates
- warning levels: info, advisory, soft block, hard block, hard stop
- non-shaming allowed path and unlock action

## P9-3 - Not-Ready Preparation Tracks

Build after commitment gates.

Tracks:

- financial stabilization
- time capacity rebuilding
- personal stability/burnout prevention
- idea clarification
- market validation
- mentor/advisor
- professional review
- founder-idea fit rework
- accountability reset

## P9-4 - Benchmark And Longitudinal Outcome System

Build after outcome recording and privacy controls.

Needs:

- baseline record
- exit snapshot
- follow-up at 30d, 90d, 6m, 1y, later intervals
- responsible pause/stop as positive safety outcome
- benchmark min cohort sizes
- confidence labels
- no leaderboards
- consent-based anonymized contribution

## P9-5 - AI Governance Completion

Audit all AI routes.

Every AI output must include:

- source records used
- confidence/uncertainty
- blocked claims
- external readiness
- approval requirement
- professional-review disclaimer where relevant

AI must never:

- mark phase complete
- override blockers
- create direct evidence
- execute external action autonomously
- present probability as truth

---

# Required Claude Final Report

For every task attempted, report:

1. Files changed.
2. CEO section/requirement satisfied.
3. Source of truth used.
4. Tests added or updated.
5. Exact Docker commands run.
6. Pass/fail counts.
7. Remaining honest limitations.

If a task cannot be completed:

1. Explain exact blocker.
2. State what was safely completed.
3. State what remains.
4. Do not say "done" if acceptance criteria are not met.

## Immediate Instruction

Start with P0 verification. If green, implement P1 tasks. Do not skip directly to UI or later CEO modules.
