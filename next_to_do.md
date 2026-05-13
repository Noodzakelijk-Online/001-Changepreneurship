# NEXT_TO_DO - FULL CEO DOC VS CURRENT CODEBASE

Date: 2026-05-13
Branch: `eco-system-wiring`
Reviewer: Codex
Executor: Claude Code

This file replaces the previous roadmap with the current truth after checking:

- `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt`
- `fixes.md`
- current backend/frontend code
- current Playwright suites

This is a work order, not a wishlist.

## 0. Hard Verdict

The app is no longer only an input-output questionnaire.

It now has a real ecosystem backbone:

- Venture State exists and is used as the main backend state snapshot.
- Evidence Ledger exists and active evidence paths read `EvidenceLedgerEntry`.
- Phase gates are evidence-aware and separate `DRAFT_COMPLETE` from `VALIDATED_COMPLETE`.
- Frontend gate/nav decisions are mostly moved away from `AssessmentContext`.
- Action lifecycle has a real state machine.
- Action outcomes can create evidence and VOS records.
- Mind Map and Value Zone read canonical backend endpoints.
- Onboarding has a canonical backend intake/state path.
- Deliverables registry and AI context contracts exist at least in v0 form.

But it is not yet the full CEO-doc ecosystem.

Current maturity:

> Canonical venture-state platform with evidence gates, partial VOS, partial deliverables, and early action loop.

Target maturity from CEO doc:

> Venture operating ecosystem that guides, blocks, executes or instructs action honestly, records outcomes, updates evidence/state, explains consequences, and keeps every output traceable to proof.

Main gap:

The core state/evidence/action spine is mostly there, but the product is not yet a fully trustworthy operating system because QA is unstable, several active surfaces are still shallow/generic, and the operating record graph is still labeled `v0_partial`.

## 1. CEO Doctrine That Must Stay Non-Negotiable

The CEO document describes an automated co-founder / venture operating system, not a questionnaire and not a chatbot.

The system must:

1. Ask the right questions.
2. Challenge assumptions.
3. Track evidence.
4. Determine readiness.
5. Block premature progress.
6. Recommend the next responsible action.
7. Ask for user approval before important actions.
8. Execute honestly or guide manual execution.
9. Record what happened.
10. Update Venture State.
11. Preserve traceability.
12. Show the user what changed when inputs/evidence change.

The app must never pretend:

- form completion equals validation
- AI text equals evidence
- a mock/manual action was really sent
- a deliverable is external-ready without approval and evidence
- a phase is unlocked because frontend state says so
- a generated recommendation is product truth

Decision authority:

- Deterministic backend decides gates, blockers, freshness, readiness, status, and unlocks.
- Evidence Ledger decides whether validation is real.
- Venture State is the product source of truth.
- User approves actions, deliverables, and external responsibility.
- AI explains, drafts, summarizes, and recommends, but never validates phases or removes blockers.

Source-of-truth hierarchy:

1. Canonical DB records
2. Evidence Ledger
3. Venture State snapshot/evaluator
4. Deterministic phase gate rules
5. Approved user decisions/actions
6. AI interpretation/drafts
7. Frontend local state

Frontend local state is never product truth.

## 2. Verification Snapshot

Commands run on 2026-05-13 (initial) / updated 2026-05-14 (post N0–N1 fixes):

```powershell
docker compose up -d --build backend frontend
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/guard.spec.js --config=landing.config.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/action-lifecycle.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/platform-source-of-truth.spec.js --project=chromium
$env:RATELIMIT_ENABLED = 'false'; docker compose --profile e2e run --rm playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium
```

Results (post N0-1, N0-2, N1-2, N6-2 fixes):

- Guard suite: `140 passed` (Guard-AB added for N0-1 auth contract)
- Action lifecycle suite: `18 passed`
- Platform source-of-truth suite: `17 passed`
- Ecosystem source-of-truth suite: `47 passed, 1 skipped` (Suites 1–11 all green)

Ecosystem suite breakdown:

- Suite 1: Canonical API contract — 4 passed, 1 skipped
- Suite 2: Evidence → state refresh → action loop — 3 passed
- Suite 3: Dashboard CEO cockpit — 3 passed
- Suite 4: Deliverable staleness — 3 passed
- Suite 5: Mind Map canonical contract — 6 passed
- Suite 6: Value Zone canonical contract — 6 passed
- Suite 7: Canonical onboarding backend — 5 passed
- Suite 8: Unified deliverable registry — 5 passed
- Suite 9: VOS, Export, AI Contract — 10 passed
- Suite 10 (N1-2): Fresh-user Phase 1 → Phase 2 unlock — 1 passed
- Suite 11 (N6-2): Phase 3 → Phase 4 evidence unlock — 2 passed

All N0/N1/N6 regressions are locked in a running suite.

## 3. Claude Implementation Status

### 3.1 `fixes.md` status

`fixes.md` v4 tasks are mostly implemented and verified by guard/action tests.

Done / verified:

- P0-1 Mind Map action lifecycle status mapping exists.
- P0-1 ACTION nodes do not expose raw `approval_status` as `node.status`.
- P0-2 `VALIDATED_ASSUMPTION` outcome creates evidence and VOS records in code.
- P0-3 `SENT` outcome creates `OutreachRecord` in code.
- P0-4 `confirm_manual_execution` rejects `APPROVED`; it only accepts `MANUAL_SEND_REQUIRED`.
- P1-1 legacy statuses are isolated by guard tests.

Evidence:

- `playwright/tests/guard.spec.js` Guards W, X, Y pass.
- `playwright/tests/action-lifecycle.spec.js` passes all 18 tests.
- `changepreneurship-backend/src/services/mind_map_service.py` has `_ACTION_STATUS_TO_NODE_STATUS` and `_action_to_node_status`.
- `changepreneurship-backend/src/services/user_action_service.py` gates manual confirmation strictly.
- `changepreneurship-backend/src/routes/actions.py` calls `VentureOperatingRecordService` after action outcomes.
- `changepreneurship-backend/src/services/vos_record_service.py` implements assumption/outreach/decision record helpers.

Not fully proven:

- The broader ecosystem suite still fails because of auth harness instability, so VOS/export/AI contract must be re-verified after N0 is fixed.

### 3.2 Previous `next_to_do.md` status

Mostly implemented:

- S0 Truth Purge: largely done. Guard says no `usePhaseGates`, no `EvidenceItem.query` in active backend src, and no forbidden FE gate logic from `AssessmentContext`.
- S1 Evidence-Based Gates: mostly done. Platform tests verify direct/behavioral evidence counts and Phase 3 gate agreement.
- S2 Honest Action Lifecycle: mostly done. Action lifecycle suite passes.
- S3 Canonical Onboarding: code exists and several ecosystem tests pass before auth collapse.
- S5 Mind Map / Value Zone canonical endpoints: code and early tests exist; full suite not green because auth harness fails.
- S6 Deliverables registry: endpoint exists; isolated test passes, but full suite not green.
- S7 AI Governance: guard exists; full runtime suite not green due auth harness.

Still partial:

- S4 VOS graph is explicitly `v0_partial`, not full CEO-doc operating memory.
- S8 QA is not done. The suite can still produce false failures and cannot be the final proof source.
- S9 legacy cleanup is not done. There are still legacy/generic surfaces and fallback services in active code.

## 4. Current Product Status: Ecosystem Or Input-Output?

Answer:

It is now an ecosystem skeleton, not just input-output.

But:

It is not yet the full CEO-doc ecosystem.

Why:

- It has central state, gates, evidence, actions, VOS records, Mind Map, Value Zone, onboarding, deliverables.
- But many surfaces are still early implementations, not a polished operating layer.
- QA is still not trustworthy enough.
- Dashboard is still too generic compared with the landing page and CEO intent.
- VOS is partial.
- AI governance exists as contract/guard, but not yet fully proven as runtime behavior.
- "Meaningful action" analytics from the CEO doc are not fully implemented.

The next work must move from "we have components" to "the system behaves like one connected venture operating model."

## 5. P0 - Fix The QA Spine First

### N0-1. Rewrite `ecosystem-source-of-truth.spec.js` auth helper

Problem:

The most important ecosystem suite uses browser `sessionStorage` as the source of API auth. Many API tests do:

```js
await withToken(page, _demoToken)
await goDashboard(page)
const res = await page.request.get('/api/v1/...')
```

This is fragile because:

- API tests do not need page navigation.
- `AuthContext` can clear `sessionStorage` on verify failure.
- Running suites in parallel can race shared `/tmp/playwright-token.txt`.
- The test suite fails with `No session token in sessionStorage after page load` instead of testing product behavior.

Solution:

Split helpers:

```js
function headersFor(token = _demoToken) {
  if (!token) throw new Error('No demo token from global setup')
  return { Authorization: `Bearer ${token}` }
}

async function apiGet(request, path, token = _demoToken) {
  const res = await request.get(`/api${path}`, { headers: headersFor(token) })
  if (!res.ok()) throw new Error(`GET /api${path} returned ${res.status()}: ${await res.text()}`)
  return res.json()
}

async function apiPost(request, path, data = {}, token = _demoToken) {
  const res = await request.post(`/api${path}`, {
    headers: headersFor(token),
    data,
  })
  if (!res.ok()) throw new Error(`POST /api${path} returned ${res.status()}: ${await res.text()}`)
  return res.json()
}
```

Rules:

- Pure API tests must use Playwright `request` fixture and `headersFor(_demoToken)`.
- UI render tests may use `withToken(page, token)` and `goDashboard(page)`.
- Do not call `goDashboard(page)` in tests that only verify API contracts.
- Do not read auth headers from `sessionStorage` for API-only assertions.

Acceptance criteria:

- `ecosystem-source-of-truth.spec.js` no longer has `authHeaders(page)` reading sessionStorage for API tests.
- API-only tests do not navigate to `/dashboard`.
- UI tests still verify page behavior through real browser auth.
- Test failures report real HTTP body/status, not just `No session token`.

Definition of Done:

- Full ecosystem suite passes in a single run:

```powershell
docker compose --profile e2e run --rm playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium
```

- Then run the full required set:

```powershell
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/guard.spec.js --config=landing.config.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/action-lifecycle.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/platform-source-of-truth.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium
```

### N0-2. Add a no-parallel shared-token rule

Problem:

Current Playwright global setup writes shared token files:

- `/tmp/playwright-token.txt`
- `/tmp/playwright-draft-token.txt`

Parallel independent Docker Playwright runs can overwrite each other's token files or mutate shared seeded users.

Solution:

- Document that source-of-truth suites must not be run in parallel until each suite gets isolated users/tokens.
- Better: make global setup produce unique user/token per worker or per test file.
- Best: create API helper endpoint that returns a fresh test user token per suite.

Acceptance criteria:

- `playwright/README` or test header explicitly warns not to parallel-run suites sharing token files.
- Long-term task exists for isolated test identities.
- CI command runs suites sequentially.

Definition of Done:

- No random `sessionStorage`/auth failures when suites run sequentially.
- If two suites are accidentally run in parallel, the failure message identifies shared-token conflict instead of pretending product behavior failed.

## 6. P0 - Re-Verify CEO Core After QA Fix

### N1-1. Re-run full source-of-truth proof after N0

Problem:

Because the ecosystem suite is unstable, runtime proof for S5/S6/S7 is incomplete.

Solution:

After N0, rerun and record exact results in this file.

Acceptance criteria:

- `guard.spec.js`: green.
- `action-lifecycle.spec.js`: green.
- `platform-source-of-truth.spec.js`: green.
- `ecosystem-source-of-truth.spec.js`: green.
- No skipped test that hides a required CEO behavior unless explicitly documented as fixture-dependent.

Definition of Done:

- Update this section with exact pass counts.
- If any test fails, list exact failing test, failure cause, and whether it is product, fixture, auth, infra, or flaky.

### N1-2. Add regression for "new user Phase 1 complete unlocks Phase 2"

Problem:

This was a real user-reported bug. It must stay locked down.

Solution:

Add or harden Playwright smoke/E2E that:

1. Registers a fresh user.
2. Completes onboarding if required.
3. Opens Phase 1.
4. Submits valid Phase 1 answers.
5. Confirms Phase 1 gate becomes `VALIDATED_COMPLETE` or the canonical status required by current rules.
6. Confirms Phase 2 is accessible.
7. Confirms Phase 3+ stay blocked until prerequisites are met.

Acceptance criteria:

- Direct URL `/assessment/idea-discovery` cannot bypass lock before Phase 1 is complete.
- After Phase 1 completion, Phase 2 card/button is clickable.
- Blocked page button routes to the correct prior or next phase.
- Sidebar, phase picker, and direct URL all agree.

Definition of Done:

- Test is in Docker Playwright.
- Test fails if a locked phase can be opened by direct click or URL.
- Test fails if Phase 2 remains blocked after valid Phase 1 completion.

## 7. P1 - Dashboard Must Become A Venture Cockpit

### N2-1. Replace generic dashboard sections with CEO cockpit model

Problem:

The dashboard still feels like a generic AI dashboard. It shows repeated "next step" cards and multiple buttons that can route to the same place. CEO doc expects a guided operating cockpit.

Solution:

Make dashboard answer these five questions immediately:

1. What is my current venture state?
2. What is blocked and why?
3. What is the next responsible action?
4. What evidence changed the system recently?
5. What should I not do yet?

Backend source:

- `GET /api/v1/venture/state`
- `GET /api/v1/venture/state/actions`
- `GET /api/v1/evidence`
- `GET /api/v1/vos/summary`
- `GET /api/v1/deliverables`

Frontend structure:

- Primary command row: one main action only.
- Blockers rail: hard blockers first.
- Evidence delta panel: new/stale/validated evidence.
- Operating memory panel: assumptions, outreach, decisions, risks.
- Deliverables panel: draft/approved/stale/external-ready.
- "Do not do yet" panel: CEO harm-prevention logic.

Acceptance criteria:

- No duplicate CTA rows that say the same thing.
- Each button routes to a distinct resolved path or is hidden.
- Dashboard does not show "continue phase" twice.
- Dashboard uses `resolveActionPath` for all action links.
- Dashboard does not read `AssessmentContext` for product truth.

Definition of Done:

- Add Playwright dashboard cockpit test:
  - verifies one primary next action
  - verifies blockers are shown when blocked
  - verifies no duplicate CTA labels with same target
  - verifies no console errors

### N2-2. Add "what changed" notification model

Problem:

CEO doc expects the app to show consequences of user input and evidence changes. Current app recalculates state, but the user does not consistently see impact.

Solution:

Add a backend "state delta" concept:

- previous source_version
- new source_version
- changed inputs
- affected phases
- affected evidence counts
- affected blockers
- affected deliverables
- new next action

API:

```text
GET /api/v1/venture/state/delta?since=<inputs_hash>
```

Frontend:

- Global notification after evidence/action/phase submit:
  - "This changed Phase 3 from DRAFT_COMPLETE to VALIDATED_COMPLETE."
  - "Phase 4 is now unlocked."
  - "Market Validity Report is stale because evidence changed."
  - "This is useful evidence, but it is not direct/behavioral validation."

Acceptance criteria:

- Evidence add shows impact.
- Evidence validation shows impact.
- Phase submit shows impact.
- Action outcome shows impact.
- Stale deliverable shows impact.

Definition of Done:

- Playwright test adds evidence and asserts visible "what changed" notification.
- API test verifies delta shape.

## 8. P1 - Finish VOS Beyond `v0_partial`

### N3-1. Complete missing VOS record types or keep honest partial label

Problem:

`VentureOperatingRecordService` currently covers assumptions, contacts, outreach, risks, decisions. CEO doc needs broader venture operating memory.

Required record types:

- `AssumptionRecord`
- `ContactRecord`
- `RelationshipRecord`
- `OutreachRecord`
- `TaskRecord`
- `DocumentRecord`
- `RiskRecord`
- `DecisionRecord`
- `MetricRecord`
- `IntegrationRecord`
- `ApprovalRecord`
- `VersionRecord`

Solution:

Implement missing types incrementally, but keep `v0_partial` label until all are live.

Every record must include:

- id
- user_id
- venture_id or assessment/user scope
- phase
- source_type
- source_id
- status
- source_version
- created_at
- updated_at

Acceptance criteria:

- `/api/v1/vos/summary` lists `version: "v0_partial"` and `missing_record_types` until complete.
- Once all records exist and are used by at least one write path, version can become `v1`.
- No UI claims "full operating system memory" while missing types remain.

Definition of Done:

- Guard continues to enforce honest version label.
- API test verifies missing types list.
- Each newly added record has migration/model/route/service tests.

### N3-2. Link more product events into VOS

Problem:

Action outcomes now create some VOS records, but phase submissions, deliverables, approvals, evidence validation, and stale events are not fully represented as operating memory.

Solution:

Create VOS records from:

- phase submit -> `TaskRecord`/`DocumentRecord`
- deliverable generated -> `DocumentRecord`
- deliverable approved -> `ApprovalRecord` + `DecisionRecord`
- evidence validated -> `DecisionRecord` or evidence-linked `AssumptionRecord`
- evidence stale -> `RiskRecord` or `TaskRecord`
- action proposed -> `TaskRecord`
- action outcome -> existing assumption/outreach/decision path

Acceptance criteria:

- User can trace: phase response -> deliverable -> approval -> evidence/state impact.
- User can trace: action -> manual execution -> outcome -> evidence -> gate change.
- VOS summary changes after each meaningful event.

Definition of Done:

- Playwright test records outcome and sees VOS summary change.
- API test approves deliverable and sees approval/document record.

## 9. P1 - Finish Deliverables As Real Products

### N4-1. Make deliverable registry the only deliverable source

Problem:

Deliverables exist, but multiple phase/profile/report paths still risk generating or displaying outputs independently.

Solution:

All product surfaces must use:

```text
GET /api/v1/deliverables
GET /api/v1/deliverables/<phase_key>
POST /api/v1/deliverables/<phase_key>/approve
POST /api/v1/deliverables/<phase_key>/regenerate
```

Rules:

- AI-generated output starts `DRAFT`.
- User approval required for `APPROVED`.
- `EXTERNAL_READY` requires no hard blocker and enough evidence.
- Upstream source_version change can make it `STALE`.
- `DRAFT_COMPLETE` phase cannot produce external-ready deliverable.

Acceptance criteria:

- Dashboard, Venture Profile, Mind Map, Value Zone, and Action Center refer to same deliverable ids/status.
- No page uses phase report fallback as product truth.
- Stale reasons are visible to the user.

Definition of Done:

- Ecosystem deliverable tests pass in full suite.
- Visual test covers deliverable status cards.

### N4-2. Build the first CEO-grade export

Pick one:

- Initial Venture Orientation Snapshot
- Market Validity Report

Required sections:

- Known facts
- Assumptions
- Evidence summary
- Evidence quality
- Blockers
- Current phase status
- Next responsible action
- What not to do yet
- Source ids / evidence ids
- Generated at / source_version

Acceptance criteria:

- Export says what is known vs assumed.
- Export says what evidence supports it.
- Export says what is missing.
- Export cannot become external-ready if blockers exist.

Definition of Done:

- API export test passes.
- UI preview exists.
- Approval flow tested.

## 10. P1 - Finish AI Governance Runtime Proof

### N5-1. Make AI context runtime contract test green

Problem:

Guard says AI context builder exists, but runtime ecosystem tests are not yet reliably green.

Solution:

After N0, verify:

```text
GET /api/ai/context
```

Response must include:

- Venture State
- phase gates
- Evidence Ledger summary
- blockers
- deliverables
- action history
- source_version
- governance rules

Governance rules must explicitly say:

- AI cannot validate a phase.
- AI cannot remove a blocker.
- AI cannot create evidence without user/action outcome.
- AI recommendations are interpretation, not truth.

Acceptance criteria:

- Missing evidence remains missing after AI context generation.
- Hard blocker remains hard blocker after AI generation.
- AI output cites evidence ids or says "no evidence found".

Definition of Done:

- Ecosystem AI context tests pass in the full suite.
- Add one negative test: no evidence -> AI cannot mark `VALIDATED_COMPLETE`.

## 11. P1 - Phase Rules Need Full CEO Coverage

### N6-1. Audit all phase gate rules against CEO doc

Problem:

Phase 3 evidence rules are now much stronger, but all 7 phases need explicit CEO-doc rule coverage.

Solution:

Create or update `phase_gate_evaluator.py` so each phase has:

- draft rule
- validated rule
- blocker rule
- stale rule
- evidence requirements
- canonical artifacts required
- next required action
- explanation payload

Acceptance criteria:

- Every phase returns a human-readable `why_this_status`.
- Every `BLOCKED` status includes `blockers`.
- Every `DRAFT_COMPLETE` includes `validation_missing`.
- Every `STALE` includes stale reason.
- No phase uses generic percent completion as final truth.

Definition of Done:

- API tests cover draft and validated scenarios for phases 1-7.
- UI displays the explanation consistently.

### N6-2. Keep Phase 4 unlock evidence-driven

Problem:

This was a repeated real bug: Phase 4 blocked even when direct/behavioral evidence exists, or unlocked from wrong evidence.

Acceptance criteria:

- Phase 3 form 100 percent + zero evidence = `DRAFT_COMPLETE`, Phase 4 blocked.
- AI/desk research only = Phase 4 blocked.
- Two validated Phase 3 evidence entries, at least one `DIRECT` or `BEHAVIORAL` = Phase 3 `VALIDATED_COMPLETE`, Phase 4 accessible.
- Evidence Ledger count, Venture State count, Dashboard blocker, and Phase 4 lock message all agree.

Definition of Done:

- Existing platform tests stay green.
- Add UI journey test that creates evidence through frontend, refreshes, and opens Phase 4.

## 12. P2 - Meaningful Activity And Harm Prevention

### N7-1. Implement CEO "meaningful action" metric

Problem:

CEO doc says weekly active user should mean meaningful venture progress, not login or page visit.

Solution:

Add meaningful events:

- evidence added
- evidence validated
- assumption recorded
- action approved
- action executed/manual confirmed
- outcome recorded
- deliverable approved
- blocker resolved
- stale item refreshed

Do not count:

- page load
- login
- opening dashboard
- AI text generation without action/evidence/decision

Acceptance criteria:

- Backend records meaningful activity events.
- Dashboard can show recent meaningful progress.
- Analytics can compute weekly meaningful activity.

Definition of Done:

- API test: login does not create meaningful activity.
- API test: outcome recorded creates meaningful activity.

### N7-2. Add "what not to do yet" rules

Problem:

CEO doc strongly emphasizes preventing harm: do not build, pitch, launch, or spend prematurely.

Solution:

Venture State should expose:

```json
{
  "not_ready_for": [
    {
      "activity": "launch",
      "reason": "No direct/behavioral customer evidence yet",
      "required_to_unlock": "Complete Phase 3 validation with direct evidence"
    }
  ]
}
```

Acceptance criteria:

- No-evidence user is warned against build/launch advice.
- Dashboard shows "Not yet" guidance.
- AI context receives `not_ready_for` and cannot contradict it.

Definition of Done:

- Playwright onboarding no-evidence test passes.
- AI context test verifies the same blocker remains.

## 13. P2 - UI Must Stop Feeling Generic

### N8-1. Apply landing-page design quality to app surfaces

Problem:

Landing page has stronger visual direction than the product app. The app still feels like generic AI SaaS in several places.

Solution:

Design the app around ecosystem metaphors:

- Venture State = command center / state engine
- Evidence Ledger = proof ledger
- Mind Map = dependency graph / cause-effect network
- Value Zone = market fit radar
- Action Center = controlled execution console
- Deliverables = evidence-bound outputs

Do not just recolor cards.

Acceptance criteria:

- Dashboard, Mind Map, Value Zone, Action Center share one visual system.
- Cards are used for repeated items only, not nested sections.
- No giant decorative hero inside the app.
- Dense operational UI for founders, not marketing page inside product.
- Every page has useful empty, blocked, draft, validated, stale states.

Definition of Done:

- Visual tests for desktop/mobile:
  - dashboard
  - evidence ledger
  - phase picker
  - blocked phase page
  - mind map
  - value zone
  - action center
- Screenshots reviewed and committed only if intentional.

### N8-2. Mind Map should become an operating graph, not decoration

Problem:

Mind Map endpoint exists and page loads, but it must become a working surface.

Expected node types:

- `VENTURE`
- `PHASE`
- `ASSUMPTION`
- `EVIDENCE`
- `RISK`
- `BLOCKER`
- `DELIVERABLE`
- `ACTION`
- `DECISION`
- `METRIC`

Expected edge types:

- `SUPPORTS`
- `CONTRADICTS`
- `DEPENDS_ON`
- `UNLOCKS`
- `BLOCKS`
- `GENERATED_FROM`
- `STALE_BECAUSE`
- `NEXT_ACTION_FOR`

Acceptance criteria:

- Empty state is honest.
- Adding evidence changes graph.
- Recording outcome changes graph.
- Stale deliverable creates visible stale/change-impact relation.
- Node click opens source detail or navigates to owning page.

Definition of Done:

- API graph tests pass.
- Playwright graph-interaction test exists.
- Visual test catches blank graph.

### N8-3. Value Zone should become market-fit operating radar

Problem:

Value Zone should not be a generic score card. It should answer where venture value is strongest, weakest, assumed, blocked, and what action improves it next.

Inputs:

- Venture State
- Evidence Ledger
- assumptions
- customer/problem records
- business model records
- action outcomes
- deliverables

Outputs:

- value score by area
- evidence-backed strengths
- unsupported assumptions
- blockers
- best-fit segment/problem
- next value-improving action
- do-not-claim disclaimer

Acceptance criteria:

- Value Zone cannot contradict Venture State.
- Draft phases do not activate validated value claims.
- AI text is labeled as interpretation, not truth.
- Unsupported claims are visibly separated from evidence-backed claims.

Definition of Done:

- Phase 3 draft/no direct evidence -> weak or blocked Value Zone.
- Phase 3 validated evidence -> confidence improves.
- Playwright UI test verifies both states.

## 14. P2 - Legacy Cleanup

### N9-1. Quarantine old demo/static/mock surfaces

Search:

```powershell
rg -n "mock|sample|demo|placeholder|fallback|static|hardcoded" changepreneurship-backend changepreneurship-enhanced/src
rg -n "localStorage|sessionStorage" changepreneurship-enhanced/src
rg -n "useAssessment|AssessmentContext|EnhancedAssessmentContext" changepreneurship-enhanced/src
```

Rules:

Allowed:

- explicit test fixtures
- explicit dev/demo components not linked from active product nav
- visible safe fallback
- form draft storage

Forbidden:

- active product page showing fake data as real
- mock external action shown as sent
- hardcoded venture insight
- localStorage deciding onboarding/gates/progress
- old dashboard/profile pages reachable from nav with assessment-only truth

Acceptance criteria:

- Every active nav page either uses canonical backend or honest empty state.
- No active page silently falls back to fake data.
- `AssessmentContext` remains only for form draft/input persistence.

Definition of Done:

- Add guard allowlist for known acceptable localStorage/sessionStorage usage.
- Add guard denylist for active product mock/sample data.

## 15. Required Verification For Every Claude Pass

Run this before saying done:

```powershell
git status --short
git branch --show-current
docker compose up -d --build backend frontend
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/guard.spec.js --config=landing.config.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/action-lifecycle.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/platform-source-of-truth.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium
```

If touching UI, also run relevant smoke/visual tests:

```powershell
docker compose --profile e2e run --rm playwright npm run test:smoke
docker compose --profile e2e run --rm playwright npx playwright test tests/visual.spec.js --project=chromium
```

Do not:

- update snapshots just to hide regressions
- mark skipped tests as proof
- run only guard tests for runtime behavior
- run suites in parallel while token setup is shared
- claim a page works without clicking its primary actions

## 16. Immediate Priority Order

Do this order.

### P0 - Now (COMPLETED 2026-05-14)

1. ✅ Fix `ecosystem-source-of-truth.spec.js` auth helper so API tests use direct Bearer token, not browser sessionStorage. → `headersFor()` / `authHeaders()` rewritten; Guard-AB added (140 guards total).
2. ✅ Rerun full ecosystem suite until it is green in one run. → **44 passed, 1 skipped** (all Suites 1–9 green).
3. ✅ Add/regreen fresh-user Phase 1 → Phase 2 unlock regression. → Suite 10 (N1-2): 1 test passes; locked in.
4. ✅ Add UI journey for Phase 3 validated direct evidence → Phase 4 unlock. → Suite 11 (N6-2): 2 tests pass; locked in.
5. ✅ Record verification results in this file. → §2 updated with `47 passed, 1 skipped`.

### P1 - Next

6. Rebuild dashboard into venture cockpit.
7. Add state delta / "what changed" notifications.
8. Finish deliverables as canonical product outputs.
9. Runtime-proof AI governance.
10. Expand per-phase gate tests for all 7 phases.

### P2 - Then

11. Expand VOS beyond `v0_partial`.
12. Link more product events to VOS records.
13. Add meaningful activity metric.
14. Add "what not to do yet" harm-prevention model.
15. Upgrade Mind Map and Value Zone into operating surfaces.

### P3 - Later

16. Full design-system pass for product app.
17. Integration connectors for real external sends.
18. Benchmark/aggregate learning loop.
19. Optional assistant/avatar only after canonical guidance is correct.

## 17. One-Line Product North Star

The system proposes.

The user approves.

The action happens honestly.

The outcome becomes evidence.

Evidence updates Venture State.

Venture State decides what unlocks next.

AI explains the path, but never becomes the source of truth.
