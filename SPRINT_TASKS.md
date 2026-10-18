# Changepreneurship — Historical Improvement Sprints

> **Archived planning record (2026-10-15; clarified 2026-10-17).** This file is
> retained as historical implementation context, not as an active or complete
> backlog. The canonical active work list is the repository's [GitHub issue
> tracker](https://github.com/Noodzakelijk-Online/001-Changepreneurship/issues)
> and its linked pull requests. Use
> [`docs/CEO_SPEC_AUDIT_2026-10-15.md`](docs/CEO_SPEC_AUDIT_2026-10-15.md) for
> the latest recorded CEO-spec comparison and unresolved contradictions; the
> CEO requirements document remains authoritative for product requirements.
> This audit supersedes the older sprint-end audit process for current gap
> tracking. [`SPRINT_START_END.md`](SPRINT_START_END.md) is a superseded-status
> notice only, not a second active tracker.
> Historical checkboxes and sprint labels below are not current completion
> evidence. Revalidate the code, tests, and live acceptance before relying on
> any status.

> **Historical sprint record.** This file began on branch
> `feat/improvements-v2`. The Sprint 2 pricing/credit and Sprint 3 email-safety
> entries were reconciled with current source on 2026-08-01; other entries
> retain historical context. This is not the Phase 1–116 completion matrix or
> release verdict.

The sections below preserve the 2026-07-09 audit plan and follow-up notes. Do
not use this historical checklist to set priorities, claim completion, or
replace the linked issue tracker. The PDF mentioned in older entries is a
generic audit-process reference, not a feature specification.

---

## Sprint 1 — Real content for Phase 5/6/7 (biggest gap) — **IN PROGRESS**

**Problem:** `ComprehensiveQuestionBank.jsx` had 3 literal "dummy questions" per phase for Product Concept Testing,
Business Development, and Business Prototype Testing — while the backend (`phase5.py`/`phase6.py`/`phase7.py` +
their services) already implements the full CEO-spec logic (adoption scoring, readiness scoring, scale-readiness
scoring, decision engines, 90-day plans) expecting specific question IDs (`pct-s*-*`, `bd-s*-*`, `pt-s*-*`) that the
frontend never sent. The dedicated backend endpoints were completely unwired from the UI.

- [x] Rewrite `PRODUCT_CONCEPT_TESTING_QUESTIONS` (17 real questions, 4 sections) matching `phase5_concept_service.py` field IDs.
- [x] Rewrite `BUSINESS_DEVELOPMENT_QUESTIONS` (21 real questions, 5 sections) matching `phase6_business_dev_service.py` field IDs.
- [x] Rewrite `BUSINESS_PROTOTYPE_TESTING_QUESTIONS` (12 real questions, 6 sections) matching `phase7_prototype_service.py` field IDs.
- [x] Add `src/lib/phaseDeliverable.js` shared helper: sync response → dedicated phase table, auto-submit on completion, fetch generated deliverable.
- [x] Rewrite `ProductConceptTesting.jsx` as a real multi-section form wired to `/api/v1/phase5/*`, shows the generated **Product Concept Test Result** (adoption signal, decision, rationale).
- [x] Rewrite `BusinessDevelopmentDecisionMaking.jsx` wired to `/api/v1/phase6/*`, shows the generated **Personalized Venture Environment** (readiness score, component status, decision).
- [x] Rewrite `BusinessPrototypeTesting.jsx` wired to `/api/v1/phase7/*`, shows the generated **Business Prototype Test Report** (scale readiness, decision, 90-day plan).
- [x] Fix stale `total_q = 19` constant in `phase6.py` (correct count is 21 fields).
- [x] Manual smoke test (via `docker compose`, real Postgres): registered a user, PATCHed all 17/21/12 responses for phase5/6/7, confirmed 100% completion, then invoked `Phase5ConceptService`/`Phase6BusinessDevService`/`phase7_prototype_service` directly with the persisted data — correct `PROCEED` / `PROCEED_TO_PROTOTYPE` / `SCALE_CAREFULLY` decisions came back. Confirmed the real HTTP `/submit` route is correctly blocked first by the TASK-17 subscription gate, then by the legitimate phase-lock gate (`PHASE_LOCKED` / "Complete Business Pillars Planning first") — i.e. gating order is correct; full completion of phases 1-4 through the UI was not re-tested since that's pre-existing logic, not part of this sprint's change.
- [ ] Delete the now-unused `_deprecated/` review after 2 weeks per its own README (not touched this sprint — separate cleanup).

---

## Sprint 2 — Monetization model conflict — **ledger and prepaid-credit flow shipped; residual scope listed below**

**Problem:** CEO doc §8.1 is explicit that a flat all-inclusive subscription is **not** the primary model
("Monthly subscription (all-inclusive) — No"). The mandated model is resource-metered **Venture Credits**
(billed = actual cost × 2.5), with per-action pre-execution cost transparency, spending caps, and a separate
cost-plus (×1.75) tier for universities/incubators/nonprofits. The backend previously implemented only the
*opposite* half: a flat `UserSubscription` tier ladder (FREE/EXPLORER/BUILDER/PRO) with a read-only billing
route and no credit ledger, no Stripe wiring despite the DB columns existing.

- [x] Credit-ledger models (`src/models/credits.py`): `CreditAccount` (balance, optional monthly cap, spend this cycle) and durable `CreditLedgerEntry` receipts. Migration: `migrations/versions/20260709_01_credit_ledger.py`.
- [x] `credit_service.py`: `charge()` blocks insufficient balance or a configured monthly cap, `settle_quote()` returns unused reservations, `refund()` reverses failed paid work, and balance/history reads come from the same ledger. `billed_credits_for()` implements 1 credit = €0.10 of billed price and billed price = actual cost × 2.5.
- [x] New accounts receive a one-time 50-credit introduction (`INTRODUCTORY_CREDITS`), not a recurring tier allowance. Legacy tier-derived credit caps are retired when an account is loaded.
- [x] `GET /api/v1/credits/balance`, `GET /api/v1/credits/history`, and the consolidated `GET /api/v1/billing/usage` surface the balance, usage, receipts, and replenishment availability.
- [x] `POST /api/ai/insights-report` uses configured input/output EUR-per-million-token rates to reserve a conservative quote, then settles to verified provider-reported usage. Missing pricing fails closed; cached, zero-cost, failed, and unverifiable-provider-usage paths do not retain a charge.
- [x] Removed the flat `INSIGHTS_REPORT_ACTUAL_COST_EUR = 0.50` placeholder. `src/services/token_pricing.py` now owns bounded token estimation and configured provider-cost calculation.
- [ ] Meter or disable any other route that can still dispatch a paid provider call. The local rule-based `/api/ai/phase-summary` correctly incurs no provider charge; outreach/automation needs cost disclosure only when it has an attributable charge.
- [ ] Add pre-execution cost estimate + manual-alternative surfacing to the `UserAction` propose flow (`actions.py`) per CEO §13.2/§8.1 (show "this will cost N credits" before the user approves an action).
- [ ] Add institutional pricing path (cost × 1.75) for verified university/incubator/nonprofit accounts.
- [x] Retire subscription feature-tier gates: delete the unused `SubscriptionService` and tier matrix; retain the legacy subscription row only to block account erasure while an old recurring Stripe agreement is active and to preserve financial records. Current checkout remains pay-per-use; no feature entitlement is derived from the legacy `tier` column.
- [x] Frontend `PricingPage` and `BillingPage` explain the usage model and show credit balance, spend, the pricing rule, receipts, and prepaid-credit replenishment state.
- [x] Stripe-hosted one-time Checkout and signed-webhook reconciliation fund prepaid credits without creating a subscription. Verification against a real Stripe event remains external-environment evidence, not a missing local implementation.

---

## Sprint 3 — Live external execution — **first real executor shipped**

**Problem:** `UserAction.LIVE_EXECUTABLE_TYPES` was empty by default — every outreach/external action landed in
`MANUAL_SEND_REQUIRED`. The CEO doc's "AI executes with approval" loop (§5.2, §13.2) is modeled end-to-end
(propose → approve → execute → audit) but nothing actually sent anything on the user's behalf.

- [x] First real integration per CEO §11.1 (via the user's own connected account, SMTP/app-password mode — not OAuth yet, not a platform-owned relay): `EmailSmtpExecutor` (`src/services/email_smtp_executor.py`), dispatched from `user_action_service.py::_run_live_executor` for `SEND_VALIDATION_OUTREACH` / `VALIDATION_OUTREACH` / `SEND_MESSAGE` / `SEND_OUTREACH`.
- [x] `ExternalConnection` extended with `smtp_host`/`smtp_port`/`smtp_username` columns (migration `20260709_02_smtp_connection_fields.py`, adds `email_send_log` audit table too) — password reuses the existing encrypted `access_token` column. `POST /api/v1/connections` accepts these fields.
- [x] Gated correctly: `LIVE_EXECUTABLE_TYPES` only gains the email types when `EMAIL_EXECUTOR_ENABLED=true` (off by default in `docker-compose.yml`, opt-in per environment — never hardcoded on). Fixed a real bug found while wiring this: `prepare_execution()` used to decide the live-vs-manual branch by type membership alone; now it also requires `ActionExecutionPolicyService.evaluate().can_execute_live`, so a user with no/broken EMAIL connection still safely falls back to `MANUAL_SEND_REQUIRED` (verified live — see below) instead of attempting a live send and crashing. `SANDBOX_OUTREACH`'s pre-existing behavior is unchanged.
- [x] Verified live end-to-end via `docker compose` with a Mailhog SMTP catcher (`docker-compose.yml` `mailhog` service, `profiles: ["dev-tools"]`, never touches a real inbox): registered user → granted `ACCOUNT_CONNECTION` consent → created an `EMAIL` connection pointed at `mailhog:1025` → proposed/approved/executed `SEND_VALIDATION_OUTREACH` with an explicit `recipient_email` → action went `APPROVED → EXECUTING → EXECUTED` (not manual), `email_send_log` row written, **email actually appeared in Mailhog** (confirmed From/To/Subject via its API). Re-ran with a second user with no connection — correctly fell back to `MANUAL_SEND_REQUIRED` with `blocked_reason: missing_connection`, no crash. Test data cleaned up; `EMAIL_EXECUTOR_ENABLED` reverted to its default `false` afterward.
- [x] Action Center and workspace review show the recipient, subject, and full message. Approval is bound to the current computed `content_hash`; owner execution re-acknowledges it, and the worker revalidates the stored approval evidence before dispatch.
- [ ] Contact/CRM recipient resolution is not built. Live SMTP still requires an explicit `action_data.recipient_email`; the review flow makes that supplied payload visible but does not discover recipients.
- [ ] OAuth (Gmail/Outlook) is not implemented — only SMTP/app-password. Real Gmail OAuth needs a registered Google Cloud OAuth app (client ID/secret) that only the project owner can create.
- [x] SMTP safety includes an operator-managed hashed suppression list plus UTC-day attempt caps per user/recipient and per user/connection. Suppression is checked before attempt creation and immediately before dispatch. Production startup requires explicit suppression and cap configuration whenever `EMAIL_EXECUTOR_ENABLED=true`, which still defaults to `false`.
- [ ] End-user unsubscribe/opt-out capture and a separate user-wide cap across multiple connections remain open.
- [x] The manual-confirmation fallback remains available regardless of live-email configuration (§7.2 "never without approval").

---

## Sprint 4 — AI implementation consolidation — **done**

**Problem:** Three overlapping AI/LLM code paths (`llm_client.py`, `ai_consensus.py`, `llm_consensus.py`) with
inconsistent env-var names (`GEMINI_API_KEY` vs `GOOGLE_API_KEY`).

- [x] **Correction to the original finding:** `llm_consensus.py` is NOT dead — `dashboard_service.py` calls it in two places (executive-summary peer generation). Verified via grep before touching anything; did not delete it.
- [x] Found and fixed a real bug while investigating: `LLMConsensus.__init__` configured each of its N "distinct provider" clients by mutating **process-wide** `os.environ["LLM_PROVIDER"]`/`LLM_MODEL"]` — which (a) silently did nothing once `LLM_PROVIDER_CHAIN` was set (this deployment's default), because `LLMClient` always preferred the chain over the single-provider env var, so every "distinct model" was actually just re-running the same groq→gemini→mistral fallback chain instead of being pinned to the requested provider — the multi-provider consensus feature has been quietly degraded to "ask the same provider N times"; and (b) leaked the last config's provider/model into every other request handled by the same gunicorn worker afterward (cross-request contamination). Fixed by adding explicit `provider=`/`model=` constructor params to `LLMClient` that pin the instance and bypass `LLM_PROVIDER_CHAIN` entirely — no env mutation. `llm_consensus.py` now passes providers/models directly instead of touching `os.environ`.
- [x] Rewrote `ai_consensus.py` to go through `LLMClient(provider=...)` instead of its own raw `requests` calls. This fixed, in one pass: the `GOOGLE_API_KEY` vs `GEMINI_API_KEY` naming mismatch; a hardcoded deprecated `gemini-pro` model name; a hardcoded `llama3-8b-8192` instead of the rest of the app's `LLM_MODEL`; and a dead HuggingFace path (never configured anywhere in `.env`/`docker-compose.yml`, silently a no-op — dropped).
- [x] **Fixed a CEO §7.2 violation found along the way:** `_fallback_analysis()` returned 5 hardcoded fake insights ("Your business plan shows comprehensive market research...") presented as real analysis regardless of the user's actual data or whether any provider was even configured. Replaced with an honest `_insufficient_data_result()` (empty insights, `confidence: 'insufficient_data'`, a clear note) — matches the pattern `insights_report_service.py`'s fallback already used correctly.
- [x] Fixed a second, unrelated pre-existing bug found while touching this file: `GET /api/ai/health` read `service.hf_key`, an attribute that never existed on `AIConsensusService` (always `AttributeError` → 500 on every call). Now reads the correct provider list.
- [x] `AI_PROCESSING` consent (CEO §12.3) is now actually enforced — added `has_consent()` checks to `GET /api/ai/consensus`, `GET /api/ai/insights-report`, and `POST /api/ai/phase-summary` (all 403 with `consent_required: ['AI_PROCESSING']` if not granted). Previously modeled in `DataConsentLog` but never checked at any call site.
- [x] Frontend: `api.js`'s `handleResponse` now surfaces `consentRequired` on a 403 (previously only 402/upgrade was special-cased, so a consent-gate rejection would have shown a dead-end generic error with no way to resolve it). `AIInsightsPage.jsx` now shows an "Enable AI Processing" prompt (grants consent inline via `/consent/grant` and retries) instead of the generic error state — `ConsentSettingsPage.jsx` already had the toggle, it just had nothing prompting a new user to use it.
- [x] Verified live via `docker compose`: fresh user → `/insights-report` and `/consensus` both correctly 403 with `consent_required` before granting; after granting, both work; confirmed the blocked calls were **not** credit-charged (consent check runs before the Sprint 2 charge) and the successful call charged exactly once; directly invoked `AIConsensusService.generate_consensus()` and confirmed it now genuinely calls Groq through `LLMClient` (visible in `LLMClient`'s own Redis cache log lines, which the old raw-`requests` version never touched at all) and returns real, non-fabricated insight text. `/api/ai/health` returns 200 instead of 500.
- [ ] Not done: `insights_report_service.py` and `phase_summary_service.py` still have their own separate direct `from groq import Groq` clients (a 4th/5th path) — left untouched this pass since they're the main user-facing AI feature I already relied on and tested in Sprint 2; unifying them is a larger, riskier refactor for a separate pass.
- [ ] Historical note: this sprint found matching `GEMINI_API_KEY`/`LLM_PROVIDER_CHAIN` names in Compose. The Phase 116 closeout later removed those dormant generic-provider variables from canonical runtime manifests because Groq insights are the sole reachable live AI path.

---

## Sprint 5 — Dead code, config drift, security hardening — **mostly done**

- [x] Deleted `src/routes/adaptive_assessment.py` + `src/models/adaptive_assessment.py` — confirmed zero references anywhere (routes, other services, tests) before deleting. Was unregistered in `main.py` and used a separate `declarative_base()` never migrated; not worth finishing since nothing depended on it.
- [x] Deleted dead frontend `src/components/adaptive/*` (all 8 files: `IntelligentSkipLogic`, `PersonalizedAssessmentPath`, `UserProfileDetection`, `QuestionOptimizationDemo`, `DataImportDemo`, `SimpleDataImport`, `AdaptiveQuestionComponent`, `DataImportBanner`) + `contexts/EnhancedAssessmentContext.jsx` + two more dead engines found during verification (`contexts/DataDrivenAdaptiveEngine.js`, `contexts/SimplifiedAdaptiveEngine.js` — self-referencing only, no real importer). Kept `contexts/AdaptiveAssessmentEngine.js` — confirmed genuinely live (used by `AssessmentContext.jsx` and all 7 phase components).
- [x] Deleted dead frontend files: `components/Dashboard.jsx`, `ExecutiveSummaryDashboard.jsx`, `assessment/SelfDiscoveryAssessment.jsx` (+ `.backup.jsx`), `components/_deprecated/*` (whole folder, past its own README's 2-week grace period), and the `AIRecommendations.jsx`/`PrinciplesSearch.jsx` pair that only `Dashboard.jsx` imported. Also deleted `hooks/useAssessmentAPI.js` (zero importers, and it was the exact dual-source-of-truth risk flagged in the original audit — its localStorage fallback contradicted `AssessmentContext.jsx`'s "backend is single source of truth"). Verified with a fresh grep of the whole import graph before deleting anything, then confirmed `vite build` still succeeds (CSS bundle shrank 273KB→262KB, consistent with the removed CSS files).
- [x] Fixed `docker-compose.yml`: `ENABLE_TEST_HELPERS` was hardcoded `"true"` alongside `FLASK_ENV: production` — now `${ENABLE_TEST_HELPERS:-false}` (opt-in per environment via `.env`, documented in `.env.example`). This machine's own `.env` got `ENABLE_TEST_HELPERS=true` added explicitly so this dev environment's behavior is unchanged; a fresh deployment using this same compose file now defaults safely to `false`. Verified live via `docker compose` — container recreated with identical resolved value, no behavior change here.
- [x] Removed the 4 `console.log` calls in `AuthContext.jsx` that logged the full login result (including whatever `apiService.login()` returns) on every login.
- [x] Removed all ~12 debug `console.log` calls in `useDashboardData.js`.
- [x] Fixed `render.yaml`: `rootDir: backend` → `rootDir: changepreneurship-backend`.
- [x] Fixed stale script references: `GROQ_AI_INTEGRATION.md` and `README.md` (2 spots) pointed at nonexistent `create_sarah_chen.py`/`create_complete_sarah_chen.py` — corrected to `seed_database.py`, which is the real script (uses `CompleteUserGenerator`, creates `sarah_chen_founder` — confirmed it exists and matches the username `AssessmentContext.jsx` special-cases).
- [x] Verified live via `docker compose` after all of the above: register → login → dashboard overview fetch all still return 200 with correct data; frontend still serves.
- [ ] **Did NOT remove `mind_mapping.py`/`value_zone_validator.py` (the legacy blueprints)** — the original finding was wrong to call this straightforward. `playwright/tests/mindmap-valuezone.spec.js` actively tests the legacy `GET /api/value-zone/complete-analysis` endpoint directly, and there's a `playwright/tests/guard.spec.js` that already enforces canonical pages never call these legacy routes (so the migration is real and tested — just not yet safe to delete the legacy routes themselves without also updating that spec).
- [ ] **New finding, not acted on:** `src/main_v2.py` exists (225 lines, 2 commits) and is never imported by anything real — `wsgi.py` imports `src.main`, `render.yaml` runs `gunicorn src.main:app`. It references `value_zone_bp` internally, which is what made the legacy-blueprint removal look safer than it is at first grep. Left it alone — deleting someone else's 225-line file on a guess about intent is a judgment call for you, not me. Worth a decision: finish it, or delete it.

---

## Sprint 6 — Test coverage for the highest-risk code

**Reprioritized:** the original scope (actions.py/vos.py/venture_cockpit.py/ai_guardrails.py — all pre-existing zero-coverage
code) is still real, but the code with literally zero test coverage *right now* is what Sprints 1-4 just added. Covered that
first since regressing it silently would be worse — it's brand new and nobody else has eyes on it yet.

- [x] `tests/test_credit_service.py` (8 tests) — Venture Credits ledger: pricing formula matches CEO worked examples exactly, balance deduction, insufficient-balance block (no partial deduction), monthly-cap block, zero-cost actions never blocked/charged, refund restores balance, refund is not double-spendable, history ordering.
- [x] `tests/test_action_execution_policy.py` (9 tests) — `ActionExecutionPolicyService`'s 7 rules for the Sprint 3 email executor: no connection, healthy connection + SEND permission, DRAFT-only permission blocked, revoked connection blocked, expired token blocked, no-platform-mapping types are manual-only, stale actions always manual, `SANDBOX_OUTREACH`'s no-connection-needed exemption still works, and the disabled-flag case (email types absent from `LIVE_EXECUTABLE_TYPES` → always manual even with a perfect connection).
- [x] `tests/test_user_action_live_dispatch.py` (3 tests) — end-to-end through `UserActionService.prepare_execution()` with a monkeypatched executor (no real SMTP/network calls): locks in the actual Sprint 3 bug fix (a user with no connection must land in `MANUAL_SEND_REQUIRED`, not attempt live execution and crash, even though the action type is nominally in `LIVE_EXECUTABLE_TYPES`), confirms a healthy connection really does invoke the executor and reach `EXECUTED`, and confirms `SANDBOX_OUTREACH` is unaffected by the fix.
- [x] `tests/test_llm_client_provider_pin.py` (5 tests) — locks in the Sprint 4 fix: explicit `provider=` bypasses `LLM_PROVIDER_CHAIN` entirely, callers with no override keep the old chain-fallback behavior, and two pinned clients don't leak into each other via shared env state (the exact original bug).
- [x] `tests/test_ai_consensus.py` (5 tests) — env var is `GEMINI_API_KEY` not the old `GOOGLE_API_KEY`, no-data/no-provider returns an honest `insufficient_data` result (never the old fabricated "shows comprehensive market research" strings), a configured provider actually returns insights (via the mock LLM backend, no real network call), governance envelope always present.
- [x] Found and fixed a real bug while writing these tests: `src/models/email_send_log.py` was only ever imported *inside* `EmailSmtpExecutor.execute()` (a local import), so `db.create_all()` never registered its table — harmless in production (there's a real Alembic migration) but meant `EmailSendLog` rows couldn't be created at all under the test fixtures. Added it to `main.py`'s explicit model-registration block alongside the other models that need this.
- [x] **Ran the full pre-existing suite (`tests/`) to check for regressions** — 30 failed, 10 errors, 96 passed, before *and after* isolating from this session's changes. Traced the failures: (1) many were 429s from Flask-Limiter sharing the real dev Redis instance across my own manual `curl` smoke-testing this session — not a code bug, an artifact of my testing method, confirmed by re-running with `REDIS_URL=""`; (2) the rest are `git diff`-confirmed **zero-diff, pre-existing** — `test_smoke.py`/`test_comprehensive_api.py` register users with 9-character passwords (`Test123!`) against an already-existing 12-character-minimum password policy (`auth_service.py`, untouched this session); `test_smoke.py` hits `/api/dashboard/health` which has never been a real route (the real path is `/health`); `test_assessment.py`'s progress-update assertions and `test_post_journey.py`'s source-text-scan both fail against files with zero diff from session start. **None of the 30 failures/10 errors are regressions from Sprints 1-6** — confirmed via `git diff --stat HEAD` on every implicated file (auth.py, auth_service.py, assessment.py, venture_state_service.py, and the test files themselves) showing no changes. This pre-existing test debt is real and worth fixing separately, just not caused by this work.
- [ ] Add backend tests for `actions.py` (Trusted Action System — largest untested route file, 1223 lines): propose → approve → execute → outcome state machine, rejection/cancellation paths, dedup via `content_hash`.
- [ ] Add backend tests for `vos.py` and `venture_cockpit.py` (currently zero coverage).
- [ ] Add at least smoke-level React component tests for the 7 phase forms (none exist today — only 2 trivial non-component test files in the whole frontend).
- [ ] Add a test asserting `ai_guardrails.py` actually blocks each of the CEO §7.2 "never" categories it claims to implement.
- [ ] Fix the pre-existing test debt found above (wrong health-check URL, stale password fixtures, assessment progress-update assertions, post-journey source-scan) — separate from this sprint's scope but now documented instead of silently failing in CI.

---

## Notes

- The PDF (Giant Codex Goal Prompt) is a generic 116-phase audit/process template for an AI coding agent, not a
  Changepreneurship feature spec — it does not conflict with the sprints above, and its "no fake completion" mandate
  is the reason Sprint 1 exists (the 3-question stubs were exactly the kind of fake-completion the PDF warns against).
- Do not reintroduce `db.create_all()` for Postgres — `migrate_upgrade.py` already special-cases this; any new model
  needs a real Alembic migration.
