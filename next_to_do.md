# NEXT_TO_DO - FULL CEO DOC VS CURRENT CODEBASE

Date: 2026-05-13
Branch: `eco-system-wiring`
Reviewer: Codex
Executor: Claude Code

This file is the current truth after checking the FULL CEO document against the codebase and re-running the relevant Docker suites on 2026-05-13.

Do not treat older claims in this file as proof. The commands below are the current verification snapshot.

## 0. Hard Verdict

The app is no longer an input-output questionnaire.

It now has a real ecosystem backbone:

- `VentureStateService` is the main canonical state spine.
- Evidence Ledger is active and phase gates read canonical evidence.
- Phase gates separate `DRAFT_COMPLETE` from `VALIDATED_COMPLETE`.
- Mind Map and Value Zone read canonical backend endpoints.
- Onboarding has a backend intake/state path.
- Deliverables registry exists.
- Action lifecycle has service-owned transitions and honest manual execution mode.
- Action outcomes can create evidence and partial VOS records.
- AI context contract exists and forbids AI from validating phases.

But this is still not the full CEO-doc ecosystem.

Current maturity:

> Canonical venture-state platform with evidence gates, canonical onboarding, partial VOS, partial deliverables, and honest manual action loop.

Target maturity from the CEO document:

> Venture operating ecosystem that diagnoses, blocks premature movement, proposes the next responsible action, asks approval, executes or instructs action honestly, records outcomes, updates evidence/state, explains consequences, and keeps every output traceable to proof.

Main gaps:

- QA proof is inconsistent because two important suites still use fragile `sessionStorage` auth helpers.
- VOS is still explicitly `v0_partial`.
- External execution is honest manual mode, not live external-account execution.
- Dashboard/Mind Map/Value Zone are connected to canonical data, but are not yet a polished venture cockpit/operating graph.
- Meaningful action metrics and harm-prevention guidance are not fully implemented.

## 1. CEO Doctrine That Must Stay Non-Negotiable

The CEO document describes an automated co-founder / venture operating system, not a questionnaire, static dashboard, or chatbot.

The system must:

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

## 2. Current Verification Snapshot

Commands run on 2026-05-13 (initial) / updated 2026-05-14 (post N0 fixes):

```powershell
docker compose up -d --build backend frontend
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/guard.spec.js --config=landing.config.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/action-lifecycle.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/platform-source-of-truth.spec.js --project=chromium
$env:RATELIMIT_ENABLED='false'; docker compose --profile e2e run --rm playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium
```

Results (post N0-1 through N0-3 fixes):

- Guard suite: `142 passed` (Guard-AB/AC/AD added for sessionStorage auth regression coverage)
- Action lifecycle suite: `18 passed`
- Platform source-of-truth suite: `17 passed`
- Ecosystem source-of-truth suite: `47 passed, 1 skipped`

All four required source-of-truth suites are now green in a single sequential run.

Auth fix summary:

- `ecosystem-source-of-truth.spec.js`: already fixed (N0-1 prior session) — uses `headersFor()` + `_currentToken`
- `action-lifecycle.spec.js`: fixed (N0-1) — added `headersFor()`, made `authHeaders` synchronous, removed `sessionStorage.getItem` from all helpers, removed dashboard navigation from `beforeAll` fixtures
- `platform-source-of-truth.spec.js`: fixed (N0-2) — same pattern; draft-token tests now pass `_draftToken` explicitly to `apiGet`
- Guards 141 (Guard-AC) and 142 (Guard-AD) lock both files against regression

## 3. Claude Implementation Status

### Implemented / verified by code and tests

- Canonical VentureState spine.
- Evidence-aware phase gates.
- No `DRAFT_COMPLETE` as real completion in guarded surfaces.
- Canonical Mind Map endpoint.
- Canonical Value Zone endpoint.
- Backend onboarding snapshot via `/api/v1/onboarding/intake` and `/api/v1/onboarding/state`.
- Unified deliverables endpoint via `/api/v1/deliverables`.
- Honest deliverable `external_ready` checks.
- VOS summary and v0 record models.
- Action lifecycle service owns status transitions.
- `execute` does not fake external send; it returns `MANUAL_SEND_REQUIRED` when no real executor exists.
- `confirm-manual-execution` only accepts `MANUAL_SEND_REQUIRED`, not raw `APPROVED`.
- Action outcomes can create evidence and VOS assumption/outreach/decision records.
- AI context endpoint includes canonical context and governance rule that AI cannot validate phases.
- Ecosystem regression tests cover onboarding, deliverables, VOS, AI context, Mind Map, Value Zone, and phase unlocks.

### Still partial / not CEO-complete

- VOS is intentionally `v0_partial`: implemented records are assumptions, contacts, outreach, risks, decisions.
- Missing VOS record types: relationships, tasks, documents, metrics, integrations, approvals, versions.
- External connections exist as model boundary, but there is no live external-account execution path yet.
- Action lifecycle dedicated test suite is not usable proof until auth helper is fixed.
- Platform source-of-truth suite is not usable proof until auth helper is fixed.
- Dashboard is still not CEO-grade venture cockpit.
- Mind Map is canonical but not yet a full operating graph.
- Value Zone is canonical but not yet a full market-fit operating radar.
- Meaningful action metrics and benchmark learning loop are not fully wired.
- Harm-prevention guidance / "what not to do yet" is not platform-wide.

## 4. Current Product Status: Ecosystem Or Input-Output?

Answer:

It is an ecosystem skeleton, not an input-output app.

Why:

- There is one canonical state spine.
- Gates are evidence-aware.
- Onboarding persists backend truth.
- Mind Map, Value Zone, deliverables, actions, VOS, and AI context read canonical backend contracts.
- The ecosystem suite proves many cross-surface flows.

But:

It is not yet a fully alive CEO-doc ecosystem because:

- QA proof is not stable across all source-of-truth suites.
- VOS memory is partial.
- Action execution is manual/instructive, not connected-account execution.
- The UI still feels more like connected modules than one venture operating cockpit.
- Metrics/benchmarks are not yet a mature learning loop.

## 5. P0 - Fix QA Spine Across All Critical Suites

### N0-1. Rewrite auth helpers in `action-lifecycle.spec.js`

Problem:

`action-lifecycle.spec.js` still does:

```js
async function authHeaders(page) {
  const token = await page.evaluate(() =>
    sessionStorage.getItem('changepreneurship_session_token')
  )
  if (!token) throw new Error('No session token in sessionStorage')
  return { Authorization: `Bearer ${token}` }
}
```

This fails because API tests do not need page storage and React/AuthContext can clear storage.

Required implementation:

- Keep `_draftToken = readFileSync('/tmp/playwright-draft-token.txt', 'utf-8').trim()`.
- Add:

```js
function headersFor(token = _draftToken) {
  if (!token) throw new Error('No draft token from global setup')
  return { Authorization: `Bearer ${token}` }
}
```

- Change API helpers to use token directly:

```js
async function apiGet(requestOrPage, path, token = _draftToken) {
  const request = requestOrPage.request ?? requestOrPage
  const res = await request.get(`/api${path}`, { headers: headersFor(token) })
  return { ok: res.ok(), status: res.status(), body: await res.json().catch(() => ({})) }
}

async function apiPost(requestOrPage, path, data = {}, token = _draftToken) {
  const request = requestOrPage.request ?? requestOrPage
  const res = await request.post(`/api${path}`, { headers: headersFor(token), data })
  return { ok: res.ok(), status: res.status(), body: await res.json().catch(() => ({})) }
}
```

- `withToken(page, token)` may remain for UI navigation only.
- Do not read `sessionStorage` in API helpers.
- In deterministic seed helpers, use `headersFor(_draftToken)` directly.
- Keep tests that navigate to `/dashboard` only where UI behavior is being tested.

Acceptance criteria:

- `rg -n "page.evaluate\\(\\(\\) =>\\s*sessionStorage|getItem\\('changepreneurship_session_token'\\)" playwright/tests/action-lifecycle.spec.js` returns no API auth helper usage.
- `docker compose --profile e2e run --rm playwright npx playwright test tests/action-lifecycle.spec.js --project=chromium` passes all 18 tests.
- Failures, if any, show real HTTP status/body instead of missing session token.

### N0-2. Rewrite auth helpers in `platform-source-of-truth.spec.js`

Problem:

`platform-source-of-truth.spec.js` has the same fragile pattern and currently fails all 17 tests before product assertions.

Required implementation:

- Keep both tokens:
  - `_demoToken` from `/tmp/playwright-token.txt`
  - `_draftToken` from `/tmp/playwright-draft-token.txt`
- Add:

```js
function headersFor(token = _demoToken) {
  if (!token) throw new Error('No token from global setup')
  return { Authorization: `Bearer ${token}` }
}
```

- Change `apiGet` to accept token explicitly:

```js
async function apiGet(requestOrPage, path, token = _demoToken) {
  const request = requestOrPage.request ?? requestOrPage
  const res = await request.get(`/api${path}`, { headers: headersFor(token) })
  if (!res.ok()) throw new Error(`GET /api${path} returned ${res.status()}: ${await res.text()}`)
  return res.json()
}
```

- For tests that use the draft user, pass `_draftToken`.
- UI navigation can still use `withToken(page, token)`.
- API contract checks should not depend on `sessionStorage`.

Acceptance criteria:

- `docker compose --profile e2e run --rm playwright npx playwright test tests/platform-source-of-truth.spec.js --project=chromium` passes all 17 tests.
- API failures include HTTP status/body.
- No test fails with `No session token in sessionStorage`.

### N0-3. Add guards so this regression cannot return

Existing guard only catches `ecosystem-source-of-truth.spec.js`.

Add guard tests for:

- `action-lifecycle.spec.js` must not read auth from `sessionStorage` in `authHeaders`.
- `platform-source-of-truth.spec.js` must not read auth from `sessionStorage` in `authHeaders`.
- API helper functions in critical suites must use direct bearer token from global setup.

Acceptance criteria:

- Guard suite still passes.
- Guard count increases beyond 140.
- Reintroducing the old helper fails guard.

### N0-4. Update verification truth in this file after fixing N0

After fixing N0-1 through N0-3, rerun:

```powershell
docker compose up -d --build backend frontend
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/guard.spec.js --config=landing.config.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/action-lifecycle.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/platform-source-of-truth.spec.js --project=chromium
$env:RATELIMIT_ENABLED='false'; docker compose --profile e2e run --rm playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium
```

Then edit Section 2 with the exact new results. Do not write future dates.

## 6. P1 - Complete VOS Beyond `v0_partial`

Current truth:

`/api/v1/vos/summary` honestly reports:

- `version: "v0_partial"`
- implemented: assumptions, contacts, outreach, risks, decisions
- missing: relationships, tasks, documents, metrics, integrations, approvals, versions

That honesty is good. Now finish the graph.

### N1-1. Add missing VOS records incrementally

Implement these models with migrations, service helpers, and read endpoints:

- `RelationshipRecord`
- `TaskRecord`
- `DocumentRecord`
- `MetricRecord`
- `IntegrationRecord`
- `ApprovalRecord`
- `VersionRecord`

Rules:

- Every record links to `user_id`.
- Link to active `venture_id` where available.
- Link to `phase` where relevant.
- Link to `source_action_id`, `evidence_id`, `deliverable_id`, or `source_version` where relevant.
- Do not duplicate evidence as free text when an `EvidenceLedgerEntry` exists.
- Keep `version: "v0_partial"` until all planned record types have real data paths.

Acceptance criteria:

- `/api/v1/vos/summary` lists new implemented types only when they are backed by models and endpoints.
- Missing list shrinks honestly.
- Ecosystem tests cover counts and endpoint shape for every newly added record type.

### N1-2. Link product events into VOS

Wire these events into VOS records:

- deliverable approval -> `ApprovalRecord`
- deliverable generation/export -> `DocumentRecord`
- manual action created -> `TaskRecord`
- manual execution confirmed -> `TaskRecord` completed + `OutreachRecord` if outreach
- external/manual connection choice -> `IntegrationRecord`
- benchmark/meaningful action event -> `MetricRecord`
- source version change -> `VersionRecord`

Acceptance criteria:

- A real user journey leaves operating memory, not just phase snapshots.
- VOS summary can answer: what changed, what is open, what is approved, what is stale, what is waiting on the user.

## 7. P1 - Build CEO-Grade Action Execution Layer

Current truth:

Action lifecycle is now honest: without a live executor, execution becomes `MANUAL_SEND_REQUIRED`.

Still missing:

Live external-account execution through approved connected accounts.

### N2-1. Wire `ExternalConnection` into action execution

Implement real connection state checks before any action claims external execution:

- connection exists
- connection is active
- permission level is enough
- token is present/not expired
- user explicitly approved the action
- action source_version is current

If any requirement fails, return:

- `CONNECTION_REQUIRED`
- `MANUAL_SEND_REQUIRED`
- `DRAFT_ONLY`

Do not return `EXECUTED`.

Acceptance criteria:

- Backend refuses live execution without an active connection.
- UI explains why the action is manual/draft-only.
- Audit trail records the block reason.

### N2-2. Add first live/sandbox executor only when honest

Pick one:

- email/send sandbox
- MicroMentor-compatible sandbox
- internal webhook sandbox

Rules:

- No fake receipts.
- Store external result id only if the external/sandbox endpoint returns one.
- Store content hash of sent message.
- Store approval id and connection id.
- User can revoke connection and future live sends stop.

Acceptance criteria:

- One action can go through `APPROVED -> EXECUTING -> EXECUTED` only through a real configured executor.
- Manual mode remains separate and explicit.

## 8. P1 - Make Dashboard A Venture Cockpit

Current truth:

Ecosystem suite says dashboard loads and shows some canonical signals. It is still not the CEO-doc operating cockpit.

### N3-1. Replace generic dashboard sections with CEO cockpit model

Dashboard first viewport must answer:

- Where am I in the venture journey?
- What is validated?
- What is draft?
- What is blocked?
- What changed recently?
- What is the next responsible action?
- What should I not do yet?
- Which deliverables are stale or external-ready?

Data source rules:

- Use VentureState for progress/gates.
- Use Evidence Ledger for validation strength.
- Use VOS for actions/decisions/risks/tasks.
- Use deliverables registry for outputs.
- Do not compute product truth in frontend.

Acceptance criteria:

- Dashboard no longer feels like generic cards.
- User can identify next responsible action in under 30 seconds.
- Dashboard text explains consequences, not just status.

### N3-2. Add "what changed" model

Implement a backend current-state diff/change feed from:

- VentureState source_version changes
- new evidence
- action outcomes
- deliverable staleness
- phase gate changes
- VOS decisions/risks/tasks

Acceptance criteria:

- Dashboard can show "what changed and why".
- Mind Map and Value Zone can reuse the same change feed.

## 9. P1 - Finish Deliverables As Real Products

Current truth:

Unified deliverables registry exists and ecosystem tests pass. It is still partial.

### N4-1. Make deliverables real DocumentRecords

Once `DocumentRecord` exists:

- every deliverable registry item should map to a `DocumentRecord` or computed document descriptor
- approvals should create `ApprovalRecord`
- staleness should create/update `VersionRecord`
- external-ready should require validated source state and explicit approval

Acceptance criteria:

- Deliverables are not just API response objects.
- A deliverable has version, approval history, source ids, evidence ids, and stale reasons.

### N4-2. Build one CEO-grade export

Recommended:

- Initial Venture Orientation Snapshot, then
- Market Validity Report

Each export must include:

- known facts
- assumptions
- evidence quality
- blockers
- what changed
- next responsible action
- what not to do yet
- source/evidence ids
- external-ready status

Acceptance criteria:

- Export cannot hide missing evidence.
- Export cannot be external-ready while source phase is draft/blocked.

## 10. P1 - Complete AI Governance Runtime Proof

Current truth:

`/api/ai/context` exists and ecosystem tests verify the governance rule. That is a good v0 contract, not full AI governance.

### N5-1. Enforce AI source contracts on all AI endpoints

Audit all AI endpoints/services:

- `ai_routes.py`
- `ai_recommendations.py`
- any LLM/generation service
- deliverable export generators
- action draft generators

Rules:

- AI receives structured canonical context.
- AI output must label fact / assumption / missing evidence / recommendation.
- AI must cite source categories or ids.
- AI cannot mark phases validated.
- AI cannot remove blockers.
- AI cannot present generated text as evidence.

Acceptance criteria:

- Guard tests catch any AI endpoint bypassing `AIContextBuilder` or equivalent.
- Runtime tests prove missing evidence remains missing after AI generation.

## 11. P1 - Phase Rules Need Full CEO Coverage

Current truth:

Phase 1 -> 2 and Phase 3 -> 4 evidence unlocks are now covered in ecosystem tests.

Still needed:

Full CEO-doc phase gate audit across all 7 phases.

### N6-1. Audit all phase gate rules against CEO doc

Create a matrix:

- Phase 1 Founder Readiness Profile
- Phase 2 Clarified Venture Concept
- Phase 3 Market Validity Report
- Phase 4 Business Pillars Blueprint
- Phase 5 Product Concept Test Result
- Phase 6 Personalized Venture Environment
- Phase 7 Business Prototype Test Report

For each phase define:

- required canonical artifacts
- required evidence types
- blockers
- allowed draft status
- validated completion criteria
- what it unlocks
- what it must not unlock

Acceptance criteria:

- Matrix exists in docs or tests.
- Runtime tests cover at least one blocked/draft/validated path per phase.
- No phase can unlock from form completion alone.

## 12. P2 - Meaningful Activity And Harm Prevention

### N7-1. Implement meaningful action metrics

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

Acceptance criteria:

- Backend can answer time-to-first-meaningful-action.
- Backend can answer action approval/execution/outcome rates.
- Metrics respect privacy/consent.
- Benchmark aggregates use minimum sample size before display.

### N7-2. Add platform-wide "what not to do yet"

For every blocked/draft state, generate deterministic warnings:

- do not build product yet
- do not spend on branding/legal/tech yet
- do not contact investors yet
- do not launch yet
- do not treat AI research as validation
- do not treat no-response as invalidation unless enough attempts exist

Acceptance criteria:

- Dashboard, Action Center, Mind Map, Value Zone, and deliverables can show the same warning.
- Warnings come from backend rules, not ad hoc frontend text.

## 13. P2 - UI Must Stop Feeling Generic

### N8-1. Mind Map should become an operating graph

Current:

Canonical, useful, tested.

Next:

Make it show causal relationships:

- evidence supports/weakens assumption
- action creates evidence
- evidence unlocks phase
- blocker prevents deliverable
- deliverable depends on source_version
- decision changes route

Acceptance criteria:

- User can see "why this is blocked" and "what unlocks it" visually.
- Graph nodes remain backed by canonical ids.

### N8-2. Value Zone should become market-fit radar

Current:

Canonical status/score and no false ACTIVE_VALIDATED without direct evidence.

Next:

Show operating implications:

- weakest market-fit dimension
- evidence needed
- action recommended
- risk if ignored
- related assumptions
- related deliverables

Acceptance criteria:

- Value Zone tells the user what to do next, not just how they score.

## 14. P2 - Legacy Cleanup

### N9-1. Quarantine old demo/static/mock surfaces

Search and classify:

- legacy `/api/value-zone/*`
- legacy `/api/mind-mapping/*`
- old dashboard/progress endpoints
- static mock/demo pages
- generated Playwright report files
- localStorage product truth
- non-canonical completion logic

Rules:

- Product routes must use canonical APIs.
- Legacy demo code must be marked as legacy/internal or removed from active navigation.
- Generated Playwright report files should not appear as product changes after verification runs.

Acceptance criteria:

- `git status` after a test run does not show tracked report artifacts as meaningful code changes, or repo docs explain how to ignore/reset them.
- No active product route depends on mock/static source-of-truth.

## 15. Required Verification For Every Claude Pass

Run these through Docker before claiming done:

```powershell
docker compose up -d --build backend frontend
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/guard.spec.js --config=landing.config.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/action-lifecycle.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/platform-source-of-truth.spec.js --project=chromium
$env:RATELIMIT_ENABLED='false'; docker compose --profile e2e run --rm playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium
```

Do not claim source-of-truth stability while action/platform suites fail with auth harness errors.

## 16. Immediate Priority Order

P0 now (COMPLETED 2026-05-14):

1. ✅ Fix `action-lifecycle.spec.js` auth helper — `headersFor()` added, sessionStorage removed, `beforeAll` no longer needs page navigation.
2. ✅ Fix `platform-source-of-truth.spec.js` auth helper — same pattern; draft-token tests pass `_draftToken` explicitly.
3. ✅ Add guard coverage — Guard-AC (141) and Guard-AD (142) lock both files against regression.
4. ✅ Rerun all four required suites — guard: 142 passed, action-lifecycle: 18 passed, platform: 17 passed, ecosystem: 47 passed, 1 skipped.

P1 next:

5. Complete VOS record graph beyond `v0_partial`.
6. Wire VOS records to deliverables/actions/approvals/version changes.
7. Add first honest live/sandbox external executor, or keep explicit manual mode.
8. Turn dashboard into CEO-grade venture cockpit.
9. Make deliverables real document/version/approval records.
10. Enforce AI governance across every AI endpoint.
11. Audit all 7 phase gates against CEO doc.

P2 after:

12. Meaningful action metrics and benchmark learning.
13. Platform-wide "what not to do yet" warnings.
14. Mind Map as operating graph.
15. Value Zone as market-fit radar.
16. Legacy/mock/report cleanup.

## 17. One-Line Product North Star

The user should feel:

> The platform knows where my venture is, what is proven, what is risky, what I should do next, what I should not do yet, and how each action changes the venture path.
