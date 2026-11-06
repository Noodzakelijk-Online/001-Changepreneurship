# November 2026 — ordered delivery sprints

**Purpose:** turn the CEO product requirements and the latest repository audits into one practical, ordered work plan for AI coding agents. This is a proposed execution plan, not evidence that any ticket is already complete or a replacement for the GitHub issue tracker.

**Planning basis:** CEO platform specification (`FULL - CHANGEPRENEURSHIP PLATFORM (1).txt`); CEO/repository audits dated 2026-10-15 and 2026-10-19; current spec-vs-implementation audit dated 2026-11-05; `PRODUCT_RELEASE_PLAN.md`, `ROADMAP_AND_BLOCKERS.md`, `TASK_GRAPH.md`, `REQUIREMENTS_TRACEABILITY.md`, and relevant product, privacy, action, operator, website, and venture-component documents. The October audits are historical snapshots; the November audit is the latest source-level comparison, not a full runtime, production, or external-provider acceptance.

**Priority:** P0 = security/data-integrity or users may receive dangerous false guidance; P1 = required for a trustworthy MVP loop; P2 = product breadth, operating model, and release qualification after MVP prerequisites. Tickets are ordered first by priority and then by dependency; do not advance a dependent ticket while its prerequisite fails. A sprint is an ordered work batch, not a promised calendar duration.

**Execution contract for every ticket:** inspect the named code and its callers before editing; follow `AGENTS.md`; preserve founder-owned data and unrelated working-tree changes; add or update behavior-level tests; run the narrow tests first and record exact commands/results; update the relevant docs and `docs/REQUIREMENTS_TRACEABILITY.md` when behavior or acceptance changes. Never represent an unrun tool, provider call, user outcome, or deployment as successful. External approvals, accounts, credentials, real payments, production data, and deployment remain governed by the existing runbooks and are not implied by this plan.

## Sprint 0 — close safety and startup blockers

**Exit condition:** diagnostics cannot be reached by an arbitrary bearer; optional diagnostic code cannot prevent a clean app start; repair status reflects verified repairs; the release candidate has focused regressions for these boundaries.

### NOV-001 — Authenticate and authorize system diagnostics (P0)

- **Evidence:** 2026-11-05 audit A01; CEO spec §§7, 12, 13.2; `docs/SECURITY.md`, `docs/API_USAGE_AUDIT.md`.
- **Inspect:** `changepreneurship-backend/src/routes/system_diagnostics.py`, `src/utils/api_policy.py`, `src/utils/auth.py`, `src/main.py`, and `tests/test_system_diagnostics.py`.
- **Implement:** require a verified, unexpired session and explicit operator/admin authorization before diagnostics, host telemetry, process execution, scan, or self-heal work. Keep operator-only actions out of founder routes. Return consistent 401/403 responses. Replace tests that currently encode anonymous success.
- **Accept when:** no token, arbitrary nonempty bearer, expired token, and ordinary founder token cannot read diagnostics or trigger work; an authorized operator can access only the documented scope; route registration and failure paths are covered without weakening normal founder API policy.
- **Verify:** focused route/auth tests; inspect registered routes and test response codes. Do not run self-heal against the working checkout as a test.

### NOV-002 — Make optional profiler dependency safe in a clean install (P0)

- **Evidence:** audit A02; startup import chain through `src/main.py` and scanner modules.
- **Inspect:** `changepreneurship-backend/src/services/scanner_engine/speed_profilers.py`, dependency manifests/constraints, backend Dockerfile and startup tests.
- **Implement:** either declare and pin `psutil` consistently in the supported manifests/constraints, or make profiling an isolated optional capability whose absence does not break importing or starting the core API. Choose one supported behavior and document it; do not rely on a developer machine's globally installed package.
- **Accept when:** a clean dependency environment can import and start the app; profiler absence yields an explicit unavailable result if optional; dependency checks and image build agree with the chosen manifest.
- **Verify:** isolated import/startup and dependency consistency tests; clean Docker build when the local environment supports it. Record inability to build as unverified rather than pass.

### NOV-003 — Make scanner results evidence-based (P0)

- **Evidence:** audit A06; `docs/SUPPLY_CHAIN_REVIEW.md`, `docs/SECURITY.md`.
- **Inspect:** `src/services/scanner_engine/code_scanners.py`, scanner runner adapters, result models, and scanner API/UI consumers.
- **Implement:** model at least `PASSED`, `FAILED`, `UNAVAILABLE`, and `NOT_APPLICABLE`; propagate missing executable, timeout, nonzero exit, malformed output, and parse errors as non-success. Remove unconditional success and fabricated findings/counts. A tool for another language must report not applicable, not a security pass for this product.
- **Accept when:** simulated runner failures never produce `PASSED`; malformed/empty output cannot imply zero findings; a real successful tool run is the only route to passed; tests cover each adapter category and result serialization.
- **Verify:** focused adapter tests with controlled fake runners, plus static inspection that no remaining fallback invents a successful scan.

### NOV-004 — Remove fabricated performance and AI benchmark values (P0)

- **Evidence:** audit A06; CEO spec §§1, 4, 6, 7.
- **Inspect:** `speed_profilers.py`, `ai_evaluation.py`, diagnostics result schema, and frontend display.
- **Implement:** replace constants presented as measurements with actual bounded measurements or explicitly labeled estimates. Every measured result must include source, measured-at time, and units. Missing data must remain unknown/unavailable. Preserve safe timeouts and resource bounds.
- **Accept when:** no hardcoded Lighthouse, database, container, telemetry, latency, memory, price, or model-score value can be presented as a live measurement; estimate labels survive API and UI rendering.
- **Verify:** unit tests for measured, estimated, stale, and missing results; ensure no network/provider call is made by test fixtures.

### NOV-005 — Make self-heal report only applied and reverified changes (P0)

- **Evidence:** audit A07; CEO spec §§7, 12, 13.
- **Inspect:** scanner orchestrator and repair functions, `system_diagnostics.py`, Docker build context/user/paths.
- **Implement:** separate read-only scanning from an explicitly authorized repair worker. An action may become `applied` only after a change was actually made and a follow-up check passed; otherwise report `not_applied`, `failed`, or `requires_review`. Use an explicit source root and separate writable report directory; do not resolve repository root as `/` in a container. Do not imply `self_improve` is a distinct improvement loop unless one is implemented.
- **Accept when:** check-only tools do not report a repair; failed or partial edits do not report applied; follow-up scanner result is tied to the repair; container paths are writable only where intended and do not depend on absent frontend/tools files.
- **Verify:** temp-repository tests with read-only, successful, failed, and partial repair cases; Docker-level check if available. Never point repair tests at user changes.

## Sprint 1 — make risk routing consistent and resilient

**Exit condition:** the CEO's high-risk and unknown-input scenarios produce a consistent, explainable decision across Phase 1, routing API, venture state, and action guards.

### NOV-006 — Fix omitted severe founder-risk levels (P0)

- **Evidence:** audit A03; CEO spec §§3.4, 4.2–4.5; `docs/adr/0002-canonical-priority-before-severity.md`.
- **Inspect:** `src/services/path_decision_engine.py`, `phase1_rule_engine.py`, `venture_state_service.py`, action/phase guards, and routing tests.
- **Implement:** define and document the complete meaning for levels 0–5 for financial stability and personal stability. Add explicit behavior for financial level 5 and personal stability level 4, retaining the strictest active blocker and recovery conditions. Avoid a score average that can erase a hard stop.
- **Accept when:** financial 5 produces a stabilization/support path and blocks unsafe actions; personal 4 produces the documented reduced-load path; combinations retain the strictest restriction; lower/non-risk cases keep existing intended behavior; response reason and allowed/blocked actions agree.
- **Verify:** parameterized rules plus authenticated API/canonical-state tests. Cover consequential actions through the same guards used by execution, not only the pure engine.

### NOV-007 — Handle unassessed and nullable market readiness (P0)

- **Evidence:** audit A04; CEO spec §§3–4; Phase 1 intentionally leaves later-phase market validity unknown.
- **Inspect:** `path_decision_engine.py`, routing route, readiness serialization/resolution, and nullable profile tests.
- **Implement:** treat `None`/unassessed distinctly from zero and from a passing assessment. Validate nullable inputs before numeric conversion and preserve the existing later-phase gate. Audit all nullable readiness fields on this path, not only `market_validity_level`.
- **Accept when:** Phase 1 output with no market assessment returns a valid explainable decision, never a 500; missing, null, zero, and assessed values have distinct tested semantics; unknown data never silently becomes a healthy score.
- **Verify:** service and API regressions with persisted profile/readiness fixtures.

### NOV-008 — Establish canonical routing scenario matrix (P1)

- **Evidence:** CEO spec §4.5 scenarios; audit A03/A04 and `docs/REQUIREMENTS_TRACEABILITY.md`.
- **Inspect:** Phase 1, onboarding, `first_snapshot_service.py`, `PathDecisionEngine`, `VentureStateService`, phase/action guards.
- **Implement:** encode scenarios A–F as named fixtures: ordinary early founder; strong evidence; severe financial hardship; personal instability; combined risks; overloaded side-hustle founder with existing demand. Define expected state, reason, next action, blocked actions, and recovery/unlock condition for each. Reuse shared decision semantics where possible; do not add a second independent priority system.
- **Accept when:** each scenario passes end-to-end through the relevant API and canonical state; suggested action is consistent with blocked actions; tests fail if a later layer weakens a stricter decision.
- **Verify:** focused scenario suite; document any source-spec ambiguity as an explicit decision needed, not an invented threshold.

### NOV-009 — Route overloaded side-hustle founders to capacity triage (P1)

- **Evidence:** audit B02; CEO spec §§2.2, 3.4, 4.5 scenario F.
- **Inspect:** onboarding hours/workload fields, classifier inputs, `first_snapshot_service.py`, Phase 1 rules, and frontend snapshot rendering.
- **Implement:** collect only the minimum clear workload/capacity signal required by the CEO scenario; ensure `side_hustle` does not automatically mean market research when the founder reports unsustainable hours or unmet current demand. Route to an actionable capacity/stabilization review and preserve financial warnings.
- **Accept when:** a high-load side-hustle with validated demand is not marked simply `HIGH`/market-research-ready; moderate load and low-load cases remain sensible; no unsupported health diagnosis or inferred personal condition is produced.
- **Verify:** bilingual onboarding and first-snapshot tests for each workload boundary plus scenario F.

## Sprint 2 — repair VA integration and trustworthy presentation

**Exit condition:** VA dashboard displays actual API results and never presents missing, failed, or estimated diagnostics as production readiness.

### NOV-010 — Correct VA API paths and response handling (P1)

- **Evidence:** audit A05; frontend API convention in `changepreneurship-enhanced/src/services/api.js`.
- **Inspect:** `src/pages/VADashboardPage.jsx`, API service methods, route response envelope, and `va-dashboard.test.js`.
- **Implement:** use relative `/v1/...` paths through the shared API client; inspect the documented `{success, data}` envelope; explicitly branch on unsuccessful responses and render useful error/loading/empty states. Do not rely on `.catch()` for errors returned as values.
- **Accept when:** requests use one `/api` prefix; page reads report fields only from the actual `data` payload; failed HTTP/API responses never display stale `undefined` data or success messaging; zero values stay zero.
- **Verify:** component/service behavior tests with successful, failed, malformed, and unavailable responses. Replace tests that assert the old URL/string behavior.

### NOV-011 — Remove default health score and production-ready claim (P1)

- **Evidence:** audit A06; CEO spec evidence/truthfulness requirements §§1, 4, 6, 7.
- **Inspect:** VA dashboard score fallbacks, security score defaults, diagnostic status vocabulary and copy.
- **Implement:** show an explicit not-yet-measured/unavailable state when no valid report exists. Derive any score only from a documented set of successful real checks. Remove “production-ready” copy unless backed by the project's actual release acceptance process; keep local diagnostic health distinct from release acceptance.
- **Accept when:** null/failed report never defaults to 86 or 100; zero score is preserved; only complete valid evidence can show its documented state; no local scan implies product release approval.
- **Verify:** UI tests for no report, partial report, failed report, all-zero values, and valid report.

### NOV-012 — Make diagnostics read-only by default and operator-scoped (P1)

- **Evidence:** audit A01/A07; `docs/OPERATOR_RUNBOOK.md`, `docs/OPERATOR_SAFETY_STOP.md`.
- **Inspect:** diagnostics start/stop endpoints, command allowlist, report storage, access logging.
- **Implement:** default diagnostics to bounded read-only checks; validate an operator's explicit action scope before process execution; enforce time/resource/output limits; redact secrets and user data; make report ownership and retention explicit. Keep mutations behind separate confirmation and safety-stop controls.
- **Accept when:** ordinary founder role cannot execute tools; diagnostic timeout and output overflow terminate safely; results cannot expose secrets; a stop state prevents relevant operation; no request triggers unbounded host scan.
- **Verify:** authorization, timeout, secret-redaction and safety-stop tests.

## Sprint 3 — complete a trustworthy approved-action loop

**Exit condition:** one supported action can be proposed, reviewed, approved, executed once, confirmed, reflected in the correct venture, and used to select a next step; ambiguous outcomes are not retried as if nothing happened.

### NOV-013 — Define and exercise one MVP action scenario (P1)

- **Evidence:** CEO spec §§5, 11, 13; audit B05; `docs/ACTION_STATE_MACHINE.md`, `docs/adr/ADR-20261017-canonical-action-lifecycle.md`.
- **Inspect:** canonical action service, review UI, executor, worker, connection/consent checks, receipts, outcome and venture state projection.
- **Implement:** choose one already-supported, explicitly enabled action type and document its user journey. Bind approval to exact action content, owner, venture, recipient, and current policy. Verify consent/connection/suppression/cost before execution and revalidate before dispatch. Keep manual fallback clear.
- **Accept when:** proposal → review → approval → one dispatch → trustworthy receipt → owner/venture-scoped outcome/state update → next action all work; duplicate requests are idempotent; revoked consent or changed content blocks dispatch; manual mode is honestly labeled.
- **Verify:** offline/fake executor integration tests and browser scenario; live SMTP/provider execution is separate and requires its existing authorized runbook.

### NOV-014 — Close legacy action migration gates (#117) (P1)

- **Evidence:** CEO audit 2026-10-19 follow-up; ADR action lifecycle; issue #117 reference in that audit.
- **Inspect:** remaining legacy policy/outcome write routes, migration/backfill, canonical history endpoint, clients and retention manifest.
- **Implement:** first prove policy equivalence for every retained legacy writer and history visibility for migrated actions/outcomes; identify and stop supported legacy writers only after client compatibility is proven. Make migration dry-run, owner/action/venture scoped, collision-safe, resumable and auditable. Do not tombstone routes or rewrite history before these gates pass.
- **Accept when:** dry-run accounts for every affected row and reports conflicts; backfill preserves outcomes/provenance; canonical and legacy reads agree; no supported writer can race production backfill; rollback/recovery plan exists.
- **Verify:** migration contract, cross-owner/corrupt/collision fixtures, API compatibility suite. Production reconciliation remains a separately authorized operation.

### NOV-015 — Expand MAO beyond the narrow SMTP numerator (#118) (P1)

- **Evidence:** CEO audit 2026-10-19/20; `docs/MEANINGFUL_ACTION_OUTCOME_METRIC.md`; issue #118.
- **Inspect:** current aggregate MAO endpoint, consent and configured owner, action approvals, SMTP receipts, VOS outcome records, cohort/sample definitions.
- **Implement:** preserve conservative lower-bound semantics and small-cell suppression. Define channel-specific verifiable receipts and owner/venture joins before adding channels. Separate prepared/approved, attempted, accepted by channel, recipient response, and confirmed venture-state change. Count unique activated users rather than raw events for user-rate denominators.
- **Accept when:** unapproved, unexecuted, unverified, cross-owner, mismatched-venture and duplicate events cannot inflate numerator; zero sample/owner configuration fails closed; metric names state what is actually observed; other channels are excluded until receipt contracts exist.
- **Verify:** metric/service tests for consent, suppression, duplicates, identity joins, and every event transition; no real recipient contact.

### NOV-016 — Improve action result and uncertainty presentation (P1)

- **Evidence:** verification records for API response confirmation and canonical action review; action lifecycle docs.
- **Inspect:** review/action center UI, worker state projection, timeout/retry paths, user-facing receipts.
- **Implement:** distinguish queued, waiting, manual-send-required, accepted, delivered/response-confirmed where supported, failed, and outcome-unknown. On timeout after dispatch, query the authoritative receipt/idempotency key before offering retry. Keep next-step suggestions tied to refreshed venture state.
- **Accept when:** a lost response cannot be shown as success or trigger duplicate execution; user can see the next safe step for each state; status agrees with backend event history.
- **Verify:** state-machine, worker-retry and browser tests for normal, timeout, duplicate, revoked, and manual states.

## Sprint 4 — connect the decision evidence the CEO specified

**Exit condition:** exceptional readiness, compensation claims, coverage versus risk, and founder classification have clear source-backed input/output contracts.

### NOV-017 — Wire verified overperformance inputs end to end (P2)

- **Evidence:** audit B01; CEO spec §4.6.
- **Inspect:** `overperformance_verification.py`, routing API input preparation, evidence records, founder UI and state gates.
- **Implement:** define provenance and owner-editable/evidence-linked source for each of the five documented components; validate ranges and evidence; pass the actual computed component set to the verifier. Keep absent/ineligible evidence from granting accelerated routing.
- **Accept when:** UI/API can create and review the five evidence-backed inputs; formula uses documented weights; route only accelerates after the documented threshold and external evidence verification; direct untrusted request fields cannot self-assign verified status.
- **Verify:** component calculation, evidence provenance, API ownership and route-gating tests. Do not invent new weights or thresholds.

### NOV-018 — Complete verified compensation-of-weakness workflow (P2)

- **Evidence:** audit B04; CEO spec §4.4; Phase 1 rule output.
- **Inspect:** compensation result (`REQUIRES_EVIDENCE`), evidence linking, reviewer/provenance and route/action gates.
- **Implement:** define acceptable evidence type and review authority from the CEO requirements; connect evidence submission and review to the exact weakness and venture; recalculate routing from canonical verified state only. Unverified mentor/cofounder/support claims remain claims.
- **Accept when:** verified support can change only the documented affected dimension and route; rejected, stale, unrelated, cross-venture, or unreviewed evidence changes nothing; state change is auditable and reversible through the canonical lifecycle.
- **Verify:** evidence lifecycle and routing tests; if CEO docs do not define reviewer/threshold precisely, record a decision item before implementing the policy.

### NOV-019 — Separate macro coverage from venture risk (P2)

- **Evidence:** audit B03; `docs/adr/0003-source-backed-macro-dimensions.md`; CEO spec §§4.1–4.3.
- **Inspect:** `macro_dimension_scoring.py`, current 22-dimension source/catalog, risk gates, UI labels and source references.
- **Implement:** retain coverage score only as coverage with LOW confidence; show founder-reported state and evidence separately from evaluated risk. Only source-backed, reviewed risk criteria may change a gate. Unknown or uncalibrated dimensions remain unknown and non-blocking unless CEO requirements explicitly define a safe hold.
- **Accept when:** a fully filled record cannot imply the venture is low-risk/validated; risk-affecting dimensions cite criteria and provenance; existing legal/financial/hard-stop guards remain intact; UI labels match backend semantics.
- **Verify:** score semantics, fixture and API/UI contract tests; audit all users of the dimension score before changing representation.

### NOV-020 — Inventory the 46,958-row internal microtaxonomy and choose a safe delivery slice (P2)

- **Evidence:** audit B03; CEO spec §4.1.
- **Inspect:** repository data/catalogs, source manifests, licensing, `docs/VENTURE_MACROECONOMICS.md`, relevant component docs and approved external source locations.
- **Implement:** first write a provenance/count/completeness inventory and identify where the source dataset is authoritative. Do not fabricate missing rows or expose the private taxonomy to founders. Propose a bounded internal slice with criteria, dependencies, tests, licensing and update rules; only then implement the approved slice behind the existing Brain boundary.
- **Accept when:** source row count and coverage are reproducible; every imported rule has provenance/version; missing external data is explicitly a dependency; selected slice is tested and cannot claim unsupported risk certification.
- **Verify:** offline schema/count/provenance check and domain tests. Dataset acquisition/licensing requires the project's existing approval path.

### NOV-021 — Wire founder classification into canonical Phase 1 result (P2)

- **Evidence:** CEO audit 2026-10-19 track 2; existing classifier catalog and `docs/ADR-20261020-readiness-record-boundaries.md`.
- **Inspect:** founder classifier, Phase 1 request/response, readiness records, onboarding and privacy/export/erasure handling.
- **Implement:** decide whether classification is self-selected or explicitly answered; do not infer sensitive labels from free text. Store source/version and allow correction; keep Phase 1 user-level assessment separate from venture-scoped readiness snapshot.
- **Accept when:** selected/answered classification appears consistently in canonical response and export; omitted value remains unknown; changing it does not overwrite unrelated venture readiness; retention and deletion semantics are covered.
- **Verify:** API, persistence, ownership, export and privacy tests; UI copy must not imply a diagnosis.

## Sprint 5 — trustworthy documents, benchmarks, and long-term outcomes

**Exit condition:** generated outputs and metrics preserve provenance and review state; no draft or sample count is represented as an approved external artifact or independent-user result.

### NOV-022 — Create an approved frozen audience-document version (P2)

- **Evidence:** audit B06; CEO spec §§5.1–5.4; document architecture decision.
- **Inspect:** deliverable/audience document services, draft UI state, export endpoints, privacy filtering and stale-state detection.
- **Implement:** persist audience, included fields, redactions, source revisions, reviewer/approval, and immutable content hash for the exact version exported. Keep drafts separate from approved versions; stale source records invalidate approval or require review. Preserve founder ownership and share-scope controls.
- **Accept when:** the exported bytes can be tied to a specific approved immutable version; forbidden/private fields are absent; modified source creates a review-required state; export failure never says shared/success.
- **Verify:** snapshot/hash, redaction, owner authorization, stale invalidation and PDF/HTML/Markdown/JSON export tests. A PDF is not a native slide deck.

### NOV-023 — Repair benchmark outcome ingestion and sample semantics (P2)

- **Evidence:** audit B07; `BenchmarkIntelligenceService`; CEO spec §§4.7, 6.
- **Inspect:** outcome-record service and callers, route decorators, consent gates, aggregation, cohort labels, uniqueness keys.
- **Implement:** establish an authenticated owner-scoped ingestion path only if product-approved; deduplicate event retries; define sample as unique eligible founders (or label as events); make consent and minimum cohort suppression apply through every query path.
- **Accept when:** each counted founder contributes according to documented unit and eligibility; repeated events do not inflate founder sample size; no small cohort or raw user data is exposed; no uncalled helper is described as live ingestion.
- **Verify:** route/auth/consent/dedup/aggregation tests and privacy review of returned fields.

### NOV-024 — Add sector-aware evidence freshness without false precision (P2)

- **Evidence:** audit B08; CEO spec §6.2; existing `score_freshness_service.py` and re-entry logic.
- **Inspect:** dimension/evidence freshness policy, sector taxonomy, source dates and re-entry behavior.
- **Implement:** define sector-specific validity only where source evidence supports a different review interval; otherwise use a transparent default. Missing dates remain unknown. Reuse existing financial re-entry policy rather than creating conflicting timers.
- **Accept when:** sector changes recalculate only affected freshness; stale evidence requests review and does not delete/change the founder's assertion; no arbitrary market expiry is invented; all thresholds are traceable to an approved rule.
- **Verify:** date-boundary, timezone, sector, unknown-date and existing re-entry regression tests.

### NOV-025 — Make longitudinal follow-up useful and consented (P2)

- **Evidence:** audit B08; `docs/LONGITUDINAL_OUTCOME_SYSTEM_SPIKE.md`; CEO spec §6.4.
- **Inspect:** `venture_outcomes.py`, follow-up scheduling/notification, consent records, opt-out, retention, user deletion and aggregate reports.
- **Implement:** complete the in-app follow-up lifecycle with clear consent, editable response, pause/withdraw, reminder limits, and retention. Keep external contact disabled until an explicit channel/provider policy and user consent exist. Separate self-report from system-observed events and causal claims.
- **Accept when:** revoked consent stops future contact; in-app data is owner-scoped and erasable/retained under policy; nonresponse is unknown, not failure; reports state observation limits and suppress small cohorts.
- **Verify:** consent transition, scheduling, opt-out, deletion, retention and aggregate suppression tests; no real outbound contact.

## Sprint 6 — operational product scope and release acceptance

**Exit condition:** the selected release scope is aligned across product, website, business plan and implementation, and every release claim has exact-candidate evidence.

### NOV-026 — Reconcile business model documentation with current decision (P2)

- **Evidence:** CEO spec §8.4, `docs/INSTITUTIONAL_PRICING.md`, `PRODUCT_RELEASE_PLAN.md`, current `credit_service.py`.
- **Implement:** reconcile the older proposed institutional 1.75 multiplier against the later accepted uniform 2.5 model. Document the current owner-approved rule and the fact that institutional pooling/invoicing/cohort reporting is a separate future capability. Do not alter pricing code without a new explicit product decision.
- **Accept when:** public plan, website, billing UI, and code agree on current pricing semantics; no stale ×1.75 promise remains presented as live; planning projections are labeled assumptions rather than actual revenue/funding.
- **Verify:** targeted search of user-facing price claims and business-plan alignment checklist.

### NOV-027 — Define institutional operations as a separate product increment (P2)

- **Evidence:** CEO audit 2026-10-19 track 3; CEO spec §8; `docs/INSTITUTIONAL_PRICING.md`.
- **Implement:** produce a scoped decision for verified organization identity, pooled budgets, invoice responsibility, cohort access, privacy-safe usage reports, administration and audit. Separate this from individual prepaid credits. Do not create a discount path until pricing decision and abuse controls are accepted.
- **Accept when:** scope, roles, privacy boundaries, pricing owner, accounting events, and non-goals are documented with measurable acceptance criteria; implementation tickets are sequenced behind owner decision.
- **Verify:** architecture/product review only; no live billing change in this ticket.

### NOV-028 — Align website, resource hub, and product claims (P2)

- **Evidence:** `docs/WEBSITE_HANDOFF.md`, `docs/PROJECT_RESOURCE_HUB.md`, `docs/PRODUCT_RELEASE_PLAN.md`, CEO spec.
- **Inspect:** claims and flows on the website/resource hub against actual app capability and accepted release scope.
- **Implement:** correct stale claims, accurately label draft/planning/help material, verify public/private resource boundaries and identity expectations, and ensure bilingual public entry requirements remain covered. Do not publish or change access settings as part of local content work.
- **Accept when:** each public capability claim maps to implemented behavior or is clearly future-facing; no internal framework/diagnostic details leak; private resources require the intended authenticated access; website/app pricing and status agree.
- **Verify:** link, language, responsive and access-boundary checks using the existing website handoff procedure.

### NOV-029 — Run exact-candidate technical acceptance (P2 release gate)

- **Evidence:** `docs/PRODUCT_RELEASE_PLAN.md`, `docs/REQUIREMENTS_TRACEABILITY.md`, `docs/FINAL_VERIFICATION_REPORT.md`, `docs/DEPLOYMENT_VERIFICATION_RUNBOOK.md`.
- **Implement:** after P0/P1 tickets merge into a candidate, run clean dependency install, full backend tests, frontend tests/lint/build, browser critical path, migration and PostgreSQL concurrency/restore checks, Compose/operator rehearsal, dependency/security checks, and source-to-doc reconciliation on the same exact SHA. Record failures and artifact paths; rerun only after a relevant change.
- **Accept when:** all repository-controlled required checks pass on exact candidate; no historical results are reused as current; remaining exceptions and environment limits are named; rollback and operator safety-stop instructions match the candidate.
- **Verify:** use project commands and runbooks; do not report a partial or timed-out suite as passing.

### NOV-030 — Close workflow and external proof gates separately (P2 release gate)

- **Evidence:** current `ROADMAP_AND_BLOCKERS.md` and release/governance docs; October audit issue references #119 and #14.
- **Implement:** reconcile the current release gate from live repository state before any promotion; keep repository-controlled readiness provenance/acceptance, administrator branch protection, exact-SHA review, real provider call, real Stripe event, deployed environment, and independent user validation as distinct gates. The historical roadmap's 114/1/0/0/1 phase tally is dated evidence and must not override current source or the November audit.
- **Accept when:** every gate has owner, evidence, and status; closed gates cite exact current evidence; external exclusions are not mislabeled as passed; `main` promotion, tag, publication, billing, or deployment follows existing owner authority and runbooks.
- **Verify:** read-only status reconciliation and exact-candidate review. This ticket itself does not promote, publish, charge, contact users, or deploy.

## Decisions and ordering notes

- The product's long-term vision is broader than an MVP. Deliver the safe routing and one genuine user action loop before the internal 46,958-row taxonomy, broad mentor OAuth, institutional finance operations, or agent-swarm ambitions.
- The 2026-10-19 CEO audit records issues #117, #118, and #119 and later follow-ups. Check their live GitHub status before opening duplicate tickets. This plan carries their unresolved acceptance gates as work areas, not as claims that issue status is current.
- The historical `SPRINT_TASKS.md` explicitly says it is archived and that the GitHub issue tracker is canonical. Its checkboxes and old 1.75 institutional pricing text are not current completion/pricing authority.
- If a ticket conflicts with an accepted ADR, current CEO decision, privacy boundary, or `PRODUCT_RELEASE_PLAN.md` recovered-instruction register, stop that ticket, capture the conflict and evidence, and resolve the decision before coding.
- Use the current detailed audits as evidence and re-check implementation before starting each ticket. Finding descriptions here are not a substitute for inspecting current code, dependencies, caller paths, tests, and live issue status.
