# Codex Worklog

> Historical, append-only work evidence. Earlier architecture statements,
> environment limitations, and numeric test totals are point-in-time facts, not
> the current completion verdict. Current status lives in
> [`CEO_SPEC_AUDIT_2026-10-19.md`](CEO_SPEC_AUDIT_2026-10-19.md) and its linked
> GitHub issues. `GOAL_COMPLETION_MATRIX.md` and the Phase-116 verification
> ledger are historical evidence only.
>
> Current boundary: `c73e7dd99cbc637279903b442c6bc0fcfbefaad2` and its CI are
> historical. The final section records a 2026-10-14 pre-freeze local status;
> its statement that PR #77 was draft/unmerged was stale. PR #77 merged on
> 2026-08-20 at `179b90b2f3805a8f420b118f78bff624b371edad`. As checked
> 2026-10-15, remote `main` is `340b256490c57aa8fbbb17781ccfda9b57acd616`,
> while this local checkout is detached at `9344cfdeba972fe16908ac1c779d7556637bb0ad`
> with extensive uncommitted/untracked work. No release-candidate or
> deployment acceptance is implied by either state.

## Status reconciliation — 2026-10-15

The 2026-10-14 pre-freeze section's PR #77 draft/unmerged wording was stale.
GitHub confirms it merged on 2026-08-20 at
`179b90b2f3805a8f420b118f78bff624b371edad`; remote `main` is
`340b256490c57aa8fbbb17781ccfda9b57acd616`. Branch-protection and rulesets
APIs return HTTP `403` with the explicit GitHub Pro/public-visibility
limitation. The local release-candidate status is not resolved by that merge;
see [`GOAL_COMPLETION_MATRIX.md`](GOAL_COMPLETION_MATRIX.md) and
[`ROADMAP_AND_BLOCKERS.md`](ROADMAP_AND_BLOCKERS.md).

## 2026-07-10

- Read the 124-page goal prompt PDF.
- Recovered from a failed initial clone by stopping stale Git clone processes and performing a clean shallow clone.
- Recorded starting branch and commit: `main` at `adea1b0`.
- Audited stack, manifests, Docker Compose, tests, routes, and safety markers.
- Found production test helpers enabled in Docker Compose.
- Found committed LLM audit logs.
- Added production startup guard for `ENABLE_TEST_HELPERS`.
- Changed Docker Compose default to disable test helpers.
- Removed committed runtime LLM audit logs and ignored runtime log directory.
- Added backend regression test for the production guard.
- Added required evidence docs under `docs/`.
- Fixed backend smoke/API test drift for current password policy, dashboard health route, mind-map legacy route, progress updates, test rate limiting, and analytics form-progress reporting.
- Verified backend suite: 105 passed, 0 skipped.
- Verified frontend build and lint: build passed; lint passed with warnings.

## 2026-07-23

- Re-audited the current `main` checkout at `6b08e39`; preserved user-owned untracked agent configuration.
- Installed frontend and isolated backend test dependencies without reading any `.env` file.
- Verified backend suite: 183 passed; one subprocess-only production-guard test was deselected under the local Python 3.14 Windows runtime after its equivalent startup guard was verified directly. Frontend tests: 2 passed; lint: 0 errors and 14 warnings; production build: passed.
- Verified Node production dependencies have no known vulnerabilities and Python requirements have no conflicts.
- Replaced deprecated SQLAlchemy `Query.get()` calls with SQLAlchemy 2 `db.session.get()` in authentication, privacy, audit, action, and venture-state paths, with a focused 59-test regression run passing.
- Found current CI workflows under `.github/workflows/`; corrected outdated evidence that said CI was absent.
- Repaired privacy export/deletion drift caused by obsolete model imports and added direct API coverage for authentication, confirmation, owner data export, session invalidation, and anonymization.
- Hid legacy dashboard test-data routes unless non-production test helpers are explicitly enabled; fixed their prior arbitrary-user export exposure.
- Expanded privacy deletion to discover every mapped `user_id` owner and its foreign-key descendants, so new phase/MVP models cannot silently escape erasure; it remains atomic and fails closed for purge errors or legacy active recurring subscriptions.
- Closed a legacy cross-user profile disclosure and retired an unauthorised duplicate account-creation route; direct isolation coverage proves the behaviour.
- Made legacy recommendation compatibility endpoints deterministic and explicitly labelled; the consented and metered insights endpoint is now the sole provider-backed path.
- Bounded resume uploads to 5 MB, bounded service reads, validated PDF signatures/page counts, and rejected binary text/parser failures before analysis; focused tests and the full backend regression pass.
- Expanded privacy export from a fixed subset to every mapped user-owned record and child row, with explicit redaction of password, token, secret, credential, API-key, and encrypted fields; focused and full backend tests pass.
- Added `flask doctor`, which reports database reachability and unsafe production test-helper configuration without disclosing secrets; direct CLI coverage passes.
- Added restrictive API content-security and browser-permission headers with direct regression coverage.
- Hid MVP mock execution and stub external-connection routes outside explicit non-production test helpers; production UI builds no longer expose the mock execution button.
- Rehearsed Alembic on a clean isolated SQLite database with automatic schema creation disabled: upgrade reached `assumption_record_category_risk (head)` and downgrade returned to base with only an empty `alembic_version` table. Repaired SQLite batch/default handling, historical idempotency guards, and missing external-connection migration coverage found by that rehearsal.
- Repaired sandbox-execution idempotency: its former hash included a random request ID and timestamp, allowing retries to bypass duplicate detection. A stable action-content hash now blocks a second delivery, with direct regression coverage and a full backend result of `184 passed, 1 deselected, 1151 warnings` in 2m52s. The deselected subprocess-only production-guard test remains incompatible with the local Python 3.14 Windows runtime; the equivalent startup guard has direct coverage.
- Closed unmetered provider paths: generic LLM clients now reject live providers without billing context, while the Phase 1 narrative and phase-summary services use truthful local fallbacks. The consented, pre-charged insights report remains the sole live-provider route. Full backend regression: `187 passed, 1 deselected, 1151 warnings` in 2m42s.
- Added a direct 10/hour quota to the sole live-provider route, keyed by authenticated user with IP fallback. Focused coverage proves the eleventh authenticated request receives `429` and the limiter key contains no session token.
- Removed founder-content and token leakage from runtime audit logging: LLM logs now contain only operational metadata, while sensitive request logs record only token presence. Direct privacy coverage and the full backend regression pass: `192 passed, 1188 warnings` in 3m31s.
- Corrected the dashboard refresh flow so it refreshes canonical venture state (next action/blockers) alongside legacy dashboard metrics. Frontend tests pass; lint has 0 errors and 14 existing warnings; an isolated production build passes without altering `dist/`.
- Removed unused `AutoSaveManager` code that would have placed founder assessment answers in localStorage despite the backend being the active persistence authority. Frontend tests pass; lint has 0 errors and 13 existing warnings; the isolated production build passes.
- Phase 022: Replaced the Evidence Ledger's unbounded list fetch with authenticated owner-scoped search, type/strength/phase filters, explicit ordering, and a 25-record server page (capped at 100). The UI preserves `?phase=` deep links, provides search/filter/sort/page controls, and uses an aggregate direct-evidence count so gates remain correct beyond the first page. Focused API coverage and the full backend suite pass: `194 passed, 1199 warnings` in 2m55s; targeted frontend lint and an isolated production build pass.
- Phase 022: Added the same owner-scoped, bounded query contract to Action Center history: status/search filters, newest/oldest/type ordering, 20-record default pages (100 maximum), and explicit removal of pending approval items. Focused API coverage plus a full backend suite pass: `195 passed, 1204 warnings` in 2m50s; the Action Center lint and isolated build pass.
- Phase 022: Added the final active VOS list slice to Assumption Tracker: search, status/tier filters, sort selection, 20-record server pages, accurate aggregate tested counts, and page-boundary recovery after filters, writes, or deletes. Direct route coverage, lint, and the full backend suite pass: `196 passed, 1213 warnings` in 2m53s.
- Phase 023: Removed dead frontend helpers for unimplemented LinkedIn and financial imports. The actual resume-import UI now rejects unsupported/oversized files locally, documents the PDF/TXT 5 MB contract, and clears its file input after a successful import. The existing privacy export remains the supported JSON export. Resume/privacy tests pass: `10 passed, 80 warnings`; frontend API smoke test, targeted lint, and isolated build pass.
- Phase 024: Made the existing Action Center outreach-template claim truthful. New mentor outreach drafts now retain their full subject/body in the authenticated owner's action history and render as copyable drafts with an explicit manual-send reminder. This reuses the existing `UserAction` record rather than adding speculative preset infrastructure. Focused API coverage and Action Center lint/build pass; the full backend suite passes: `197 passed, 1222 warnings` in 3m01s. The repository graph was rebuilt: 487 files, 8,856 nodes, 70,458 edges.
- Phase 025: Re-audited all provider paths. The generic client blocks unmetered live calls; Phase 1 and phase-summary behavior stays local; the sole provider-backed insights route enforces consent, configured pricing, credit reservation, and authenticated-user rate limits, then refunds a reservation on fallback. Focused guards pass: `16 passed, 37 warnings`. No code change was needed; real-provider credential verification remains unavailable.
- Phase 026: Added direct cross-user authorization coverage for action approval, execution, and outcome recording. A non-owner receives denial responses and every action remains in its original state; policy and live/manual dispatch suites also pass. Focused result: `13 passed, 85 warnings`. Broader reviewer-queue operations remain unverified.
- Phase 027: Mounted the existing `GlobalPlatformAlerts` component in the authenticated layout. Founders now see the existing owner-scoped pending-action, blocker, and stale-progress reminders rather than leaving that complete component unreachable. Targeted lint and isolated Vite build pass. Durable inbox/email/push delivery and browser interaction verification remain unimplemented.
- Phase 028: Completed the privacy-controls audit. Authenticated export dynamically covers mapped user-owned records and foreign-key descendants while redacting secret-bearing fields. Deletion requires explicit confirmation, preserves active recurring billing until cancellation, rolls back on a purge error, purges owner/child data, anonymizes the retained session record, and invalidates sessions. Focused privacy and release-guard result: `10 passed, 65 warnings` in 13.80s.
- Phase 029: Closed an exact-origin CSRF bypass in production. The former prefix comparison accepted hosts such as `https://allowed.example.attacker.invalid`; state-changing requests now compare an `Origin`, or the parsed origin of a `Referer`, exactly against configured origins. Focused security-header, production-config, startup-guard, and release-guard coverage passes: `12 passed, 6 warnings` in 12.11s.
- Phase 030: Added the minimal credential-rotation runbook for protected-store generation, deployment verification, revocation, and rollback. It covers platform, database/cache, provider, Stripe, and external connection credentials without exposing values. Focused production-config/startup checks pass: `5 passed` in 5.71s; `.env`, `graphify-out/`, and Playwright result paths are confirmed ignored. A real production rotation remains an operational step for the authorized deployment owner.
- Phase 031: Standardized the documented local Docker entry point on `docker compose up -d --build` and removed the standalone backend runner's credential-bearing database URL preview. Direct regression plus production-config coverage passes: `5 passed` in 0.12s. Docker Desktop is installed but its daemon is unavailable; Compose was intentionally not invoked because that would read `.env` without authorization.
- Phase 032: Made the Caddy deployment hostname configurable via `CADDY_SITE_ADDRESS`, preserving the existing domain as the default and aligning the Compose configuration with the live-launch guide. Static deployment/config checks pass: `5 passed` in 0.12s. Docker Desktop's daemon is unavailable, and Compose would read `.env`, so container build/start validation remains pending.
- Phase 033: Rehearsed the full current Alembic chain on a fresh ignored SQLite database with auto-create disabled. Upgrade reached `assumption_record_category_risk (head)`; downgrade to base left only an empty `alembic_version` table. Migration-head/release guards pass: `4 passed, 6 warnings` in 4.43s. PostgreSQL and deployed-Docker migration behavior remain unverified.
- Phase 034: Re-verified `flask doctor`: it checks database reachability and production test-helper safety while outputting no configuration values. Focused doctor/production-startup coverage passes: `2 passed` in 6.12s.
- Phase 035: Split liveness from dependency readiness. `/api/health` remains a lightweight process check; `/api/readiness` checks the database and returns a safe `503` when unavailable. Backend Docker/Compose health checks and operator/launch commands now use readiness. Focused endpoint/deployment tests pass: `3 passed` in 1.96s.
- Phase 036: Retired an unauthorised platform-wide analytics surface. Because the model has no admin role, any authenticated founder could previously obtain WAU, funnel, and hard-blocked-user aggregates. The backend endpoint now rejects authenticated founders, the “admin” route/navigation/component are removed, and the operator runbook points to the CLI diagnostics instead. Focused authorization/privacy tests pass: `7 passed, 65 warnings` in 10.03s; targeted frontend lint and isolated build pass.
- Phase 037: Removed the unreachable frontend auth-bypass/demo-user branch rather than retaining a dormant demo mode. The only remaining mock control is shown in development, clearly reads “Mock execute (local test only),” is absent from an isolated production build, and its backend routes require explicit non-production test helpers. Focused backend guards pass: `6 passed, 6 warnings`; frontend tests: `3 passed`; targeted lint has 0 errors and 1 existing Fast Refresh warning.
- Phase 038: Moved fake-provider control to the shared LLM client. Mock generation and provider status are now disabled unless non-production test helpers are explicitly enabled; production startup also rejects a mock provider, provider chain, or `mock-` API-key sentinel. Provider-boundary coverage passes: `14 passed, 5 warnings`; a direct production mock-provider startup attempt was rejected as expected.
- Phase 039: Added a shared fixture safety guard. Dashboard sample-data generators and direct `seed_demo.py`/`seed_database.py` entry points now require explicit non-production test helpers, so sample users cannot be created by ordinary development or production processes. Focused fixture/release/mock coverage passes: `8 passed, 6 warnings`; the direct fixture tests pass cleanly: `2 passed`.
- Phase 040: Ran the complete backend suite with third-party pytest auto-loading disabled because the installed `black` plugin is incompatible with the local Python 3.14 pytest hook specification. Result: `209 passed, 1240 warnings` in 3m00s. The test run and output were kept under ignored `graphify-out/`.
- Phase 041: Frontend verification passes without modifying generated `dist/`: `node --test` reports `3 passed`; full ESLint reports 0 errors and 13 existing Fast Refresh warnings; Vite production build passes into ignored `graphify-out/phase-041-frontend-build`. Component/interaction coverage remains limited.
- Phase 042 (historical): Added direct fake-Redis coverage for the then-current
  action queue helper. The statement that no separate worker process existed
  was later superseded by the executable action/reminder workers and canonical
  Compose services; the old focused count remains point-in-time evidence.
- Phase 043: Backend end-to-end journey coverage passes: `6 passed, 160 warnings`, covering registration/login, complete and partial assessment journeys, data isolation, error recovery, and the local AI pipeline. Browser Playwright requires a running non-production Docker stack and was not run because Docker is unavailable and the stack would read local environment files.
- Phase 044: Replaced stale acceptance evidence with a requirement-to-proof matrix. The focused acceptance suite passes: `25 passed, 92 warnings`, covering test-helper/mock-provider production boundaries, headers, authorization, privacy, resume safety, and provider failure behavior; a tracked-artifact filename check also passes. Browser-stack proof remains pending.
- Phase 045: Adversarial regression coverage passes: `22 passed, 98 warnings`. It exercises cross-user action mutation, CSRF origin-prefix attempts, malformed uploads, transactional privacy rollback, unsafe production configuration, queue outages, and duplicate sandbox delivery. Deployed-Docker and external-provider fault injection remain unavailable.
- Phase 046: Cross-user isolation coverage passes: `16 passed, 247 warnings`, including owner-scoped action mutation, protected profile/recommendation access, multi-user journey isolation, and connection dispatch. Route-by-route authorization completeness remains partial.
- Phase 047: Added traversal-style filename, binary TXT, and double-extension resume-upload regressions. Resume intake requires authentication, uses no filesystem write, bounds reads, validates PDFs, and rejects unsafe input. Focused coverage passes: `6 passed, 37 warnings`.
- Phase 048: Simulated a failure of the sole provider-backed insights route. The API now returns a retryable fallback state, labels it `NO_AI_RESULT` rather than an AI interpretation, refunds the quoted credit exactly once, and the AI Insights page states that its placeholder is not an AI assessment. Focused provider/credit/consensus coverage passes: `19 passed, 84 warnings`; frontend lint has 0 errors and 13 pre-existing Fast Refresh warnings.
- Phase 049: Replaced the AI Insights page’s clickable profile-header `div`s with semantic buttons. Keyboard users now receive expanded-state semantics, control relationships, and a visible focus outline; a direct static regression passes. Frontend tests pass (`4 passed`), lint has 0 errors and 13 existing Fast Refresh warnings, and an isolated production build passes in ignored `graphify-out/`. Full browser/assistive-technology review remains partial.
- Phase 050: Added an AI Insights narrow-screen safeguard: the score/retry control now wraps within the viewport and hides decorative separators below 768px. A direct responsive CSS regression passes; frontend tests pass (`5 passed`), lint has 0 errors and 13 existing warnings, and an isolated production build passes in ignored `graphify-out/`. Cross-browser/device rendering remains unverified because starting a stack would read `.env` without authorization.
- Phase 051: Added only the indexes matched by existing owner-scoped newest-first pagination: `user_action(user_id, proposed_at)`, `evidence_ledger_entry(user_id, created_at)`, the current-venture `assumption_record(user_id, venture_id, updated_at)` index, and the owner-wide `assumption_record(user_id, updated_at)` index. A fresh SQLite Alembic rehearsal upgraded through `owner_history_indexes`, verified the four indexes, and downgraded to only an empty `alembic_version`; focused pagination/index/release coverage passes (`10 passed, 40 warnings`). PostgreSQL query plans and representative-volume performance remain unverified.
- Phase 052: Added a 251-record regression for each active owner-history endpoint: Action Center history, Evidence Ledger, and Assumption Tracker. Their final bounded 100-record page returns exactly 51 records, correct total/page metadata, and no next page. Focused pagination coverage passes (`6 passed, 298 warnings`); production-scale PostgreSQL latency and concurrency remain unverified.
- Phase 053: Added a PostgreSQL backup/restore drill to the operator runbook. Dumps are directed to encrypted storage outside the checkout; restores require an explicit, isolated `POSTGRES_RESTORE_DATABASE` and reject the configured application database. Version and aggregate-count checks avoid exposing founder records. Static runbook/deployment coverage plus Bash syntax validation pass (`2 passed`); no authorized backup or live restore drill was run.
- Phase 054: Added `flask reconcile-credits`, a read-only operator check that derives account balance and monthly spend from the immutable credit ledger. It reports aggregate counts only; mutation requires `--apply --confirm RECONCILE_CREDITS`. Reconciliation and existing credit-service coverage pass (`15 passed, 72 warnings`). Broader cross-domain reconciliation remains pending.
- Phase 055: Documented and tested the local-first analytics boundary: no browser analytics vendor SDK/endpoints, authenticated dashboard metrics derived from existing owner-owned records, and no platform-wide aggregates without an administrator authorization model. Analytics coverage passes (`31 passed, 224 warnings`). A consented production telemetry program remains out of scope.
- Phase 056: Documented the commercial boundary: core authenticated workflows are not subscription-gated; only attributable provider work can use optional prepaid credits, with receipts and one-time Stripe Checkout replenishment. Usage-billing, credit, and Stripe checks pass (`18 passed, 86 warnings`). Real Stripe account and support operations remain unverified.
- Phase 057 (historical): At this checkpoint the product was English-only and
  fixed Version History formatting to `en-GB`. This statement is superseded by
  the later EN/NL catalogue, stored preference, dynamic document language, and
  locale-date implementation; complete Dutch localization is still not
  claimed.
- Phase 058: Added a concise feature-flag rollout contract. Production startup now rejects sandbox execution and disabled rate limiting alongside test helpers; flags are deploy-time, restart-only controls with explicit rollback steps. Real email execution remains off by default pending an authorized delivery rollout.
- Phase 059: Formalized the canonical `UserAction` lifecycle in code and documentation. Failure is now valid from each open execution state, and phase-generated auto-approved actions take the canonical transition/audit path. State-machine, policy, and live-dispatch coverage passes (`20 passed, 87 warnings`).
- Phase 060: Added `docs/DOMAIN_MODEL.md`, an evidence-based inventory of persisted ownership roots, canonical founder records, operating/billing/execution records, and the explicit MVP compatibility boundary. Database-invariant proof remains Phase 061 work.
- Phase 061: Enforced one active `VentureRecord` and one latest `FounderReadinessProfile` per user with partial unique indexes. The additive migration first retains the newest duplicate row and clears older current flags; focused constraint/release coverage passes (`7 passed, 16 warnings`) and an isolated existing-schema rehearsal confirms reconciliation plus index creation.
- Phase 062: Locked the canonical Action Center pre-action review contract with a static UI regression: founders see rationale/action data and approval status before Execute can render. Browser interaction review still needs a live non-production stack.
- Phase 063: Added a provider credential checklist and fixed the LLM status endpoint’s configuration semantics. It now reports only redacted key/endpoint presence, never provider reachability; OpenAI/Anthropic key selection and production pricing checks agree. Focused provider/configuration coverage passes (`8 passed`).
- Phase 064: Added an implementation-based threat model covering founder data, credentials, billing, AI, uploads, external actions, test helpers, transport, and migrations. It explicitly separates verified controls from operational/deployment gates and records the CSRF, upload-scanning, proxy, provider, Stripe, Redis, and PostgreSQL residual risks without claiming a penetration test.
- Phase 065: Added a processing inventory, data-flow/recipient analysis, rights matrix, risk register, and privacy launch gates. The review found that a missing `cryptography` dependency could permit plaintext connected-account tokens; production now fails closed, with direct regression coverage (`10 passed`, including the action-connection policy suite).
- Phase 066: Audited the production Node lockfile and Python requirements. Node reports no known vulnerabilities; Python initially had 41 advisories across seven direct pins and an unavailable Psycopg wheel. Updated those pins, re-audited cleanly, and re-ran resume safety coverage (`7 passed`). License/service review remains Phase 067.
- Phase 067: Added an evidence-based license and third-party-service inventory. It records the declared Node license categories, an unresolved Node `Unknown` declaration, Psycopg LGPL-3.0-only escalation, missing local metadata for some container-only Python dependencies, and per-processor approval gates. No legal approval or provider terms acceptance is claimed.
- Phase 068: Strengthened the existing CI workflow with Python `pip check`/`pip-audit`, frontend production `pnpm audit`, and frontend tests, while retaining backend tests, lint/build, and Compose validation. Workflow YAML validates locally and the frontend suite passes (`7 passed`); remote Actions execution remains pending.
- Phase 069: Added an explicit release/canary/rollback contract linked from the launch runbook. It requires an immutable revision, backup/migration record, time-bounded canary, security/billing aborts, safe rollback verification, and incident evidence; it is deliberately unexercised without deployment authority.
- Phase 071: Added a concise founder-facing guide for the actual assessment journey, Action Center approval/manual-completion contract, AI/credit boundary, consent/export/deletion, referrals, and safe troubleshooting. A searchable in-product help system remains out of scope for this documentation pass.
- Phase 072: Added a user/operator troubleshooting catalog for current auth, consent, credit, rate-limit, provider, upload, action, privacy-deletion, and readiness outcomes, including explicit no-secret escalation guidance.
- Phase 075: Corrected stale readiness claims in the README, security guide, and technical audit. The checkout has CI workflows; their remote execution and deployed-environment evidence remain unproven.
- Phase 076: Added a prioritised technical-debt register with evidence and non-negotiable exit conditions for deployment proof, license/service approval, CSRF, retention, migrations, authorization, frontend warnings, and worker/performance work.
- Phase 077: Added a dedicated bug-hunt log with reproduced/fixed CSRF, idempotency, LLM-boundary, privacy, token-encryption, and dependency findings, plus clearly separated unresolved deployment/migration risks.
- Phase 078: Completed a source-level red-team marker sweep. Intentional test/mock/sandbox paths are production-gated; no bypass or source credential marker was returned by the valid search. The malformed combined PowerShell search is documented as non-evidence.
- Phase 079: Ran the focused adversarial suite: 17 passed, covering action isolation, malicious origins, production configuration, unsafe uploads, and duplicate sandbox delivery.

- Phase 085: Added `docs/REQUIREMENTS_TRACEABILITY.md`. It records the actual `main`/default-branch/dirty-worktree context and maps each critical-path requirement to implementation, tests, evidence docs, and explicit runtime gaps. No code change was needed; the source/test/doc paths and Phase-085 documentation diff were checked. Live Docker/Playwright, provider, remote-CI, and deployment evidence remain pending without `.env` access or deployment authority.

- Phase 086: Replaced the stale cleanup-only `TASK_GRAPH.md` with the current critical-path dependency map. It makes browser, provider, and deployment/canary proof prerequisites for a release decision rather than inferred completion. No product code change was needed; the Phase-085 trace supplies verified source/test paths. Runtime gates remain open.

- Phase 087: Added a safe resume procedure to `CODEX_CHECKPOINTS.md`: inspect the actual git state, preserve the dirty worktree, re-read the trace/task graph/worklog, avoid unapproved `.env` reads and environment-loading commands, use focused checks, keep artifacts ignored, refresh the graph, and avoid unrequested Git actions. Runtime evidence remains the real release blocker.

- Phase 088: Added `docs/RECOVERY_AND_RESUME_BEHAVIOR.md`, which maps persisted assessment resume, truthful retryable/refunded provider failure, UI Retry/manual-action states, privacy fail-closed behavior, and the agent handoff procedure to current evidence. No code change was needed; browser/device and deployed-provider recovery proof remain pending.

- Phase 089: Added `docs/STABILIZATION_GATES.md`, a stop-on-failure sequence for fail-closed production configuration, privacy, automated quality, non-production runtime, provider verification, and release/canary. Only local/static gates have evidence; Docker/Playwright, provider, and deployment gates remain open.

- Phase 090: Confirmed no speculative code change is needed. The debt register and stabilization gates identify the next meaningful work as runtime/provider/release proof, not new surface area.

- Phase 091: Added feature-level definition-of-done criteria to `REQUIREMENTS_TRACEABILITY.md`. Each workflow, data, UI, AI, external-action, and deployment change now has explicit evidence conditions; route/screen existence alone is not completion.

- Phase 092: Cloned the current `main` HEAD into ignored `graphify-out/phase092-clean-clone`; it is clean at `6b08e394` and contains the tracked CI/manifests/Compose/acceptance structure. No dependencies, Docker, or `.env`-loading runtime command was run, and the clone cannot prove uncommitted work.

## 2026-07-28 — Phase 095/116 closeout-evidence correction

- Re-read the supplied PDF phase headings and the current `codex/phase-116-reliability-closeout` candidate at `5f3da1fc87a6316a20986e9a7c71f3707dfa0536`; no `.env` file was read.
- Replaced the grouped `GOAL_COMPLETION_MATRIX.md` closeout table with one explicit row for every phase 000–115. Rows now distinguish local evidence, concrete repository-side gaps, and only the four user-excluded external proofs.
- Marked `PDF_PHASE_EXECUTION_REPORT.md` as a historical evidence index. Its old branch names, test totals, and status labels are no longer a current-branch verdict.
- Recorded the required post-PR Oracle consultation as an open, goal-level gate. It cannot be represented as completed before the consultation returns in the required ChatGPT conversation.
- This documentation correction does not certify the unresolved local gaps listed in the matrix. It is intentionally evidence hygiene, not product-code completion.

## 2026-07-29 — Phase 116 current-source documentation audit

- Reconciled README, the 116-row matrix, Phase-116 verification, requirements
  trace, task graph, language, security/threat/privacy, retention, support,
  license/service, technical-debt, user/value, roadmap, migration, acceptance,
  API-audit, bug-hunt, and historical-report notices against current source.
- Replaced the custom matrix classifications with the PDF status vocabulary and
  kept exact-candidate regression, PostgreSQL, browser/visual, clean-clone, PR,
  and Oracle results explicitly pending.
- Corrected old blockers that current source has resolved: route-wide
  missing/invalid-token enforcement, safe error publishing/logging, truthful
  dashboard failure/retry/export state, executable workers/review queue,
  EN/NL catalogue support, automated license/SBOM policy, scoped retention,
  metadata-only support bundles, operator safety stops, removed `main_v2.py`,
  and API-only Flask static configuration.
- Rewrote README setup around the canonical Compose file and independent
  frontend nginx container; removed the obsolete dist-to-Flask-static flow,
  authentication-bypass, SQLite-only, API-doc, and old-version claims.
- Local Markdown links, the complete 000–115 sequence, allowed status
  vocabulary, code-fence balance, and documentation diff whitespace were
  checked. No `.env` file was read.

## 2026-08-06 — Historical API Usage Provenance Closeout Review

- Resumed from PR #77 remote head
  `81c2ec9b9b556c3b1360732f45d146ed7a5cb01d` in a detached owner-review
  worktree; no `.env` file was read.
- Hardened JavaScript HTTP-client provenance for shadowed `require`,
  destructuring, compound/update assignments, conditional and switch paths,
  loops, exception paths, deferred functions, and re-entry ambiguity.
- Hardened Python provenance for branches, deletion, loops, comprehensions,
  `try`/`try*` exception states, match captures, and ambiguous bindings.
- Normal review found one additional Python later-iteration false caller. A
  failing loop-reentry regression reproduced it before the shared loop-state
  analysis was corrected; the extractor regression then passed.
- Continued normal review reproduced and fixed three additional false callers:
  a concise arrow-function mutation that tied the deferred boundary event, an
  implicit-global `fetch` reassignment that was not tracked, and a Python match
  capture that was not treated as function-wide local scope.
- Final normal review reproduced two more false callers where an earlier-defined
  JavaScript or Python function captured a valid HTTP client that was reassigned
  later. Captured bindings now check later lexical writes, including nested
  JavaScript closures, while preserving definite in-function reinitialization.
- Continued adversarial review then reproduced and fixed JavaScript `do...while`
  and while-condition re-entry, a deferred Python generator after client
  reassignment, a failed Python match guard whose capture persists, and Python
  while-condition re-entry.
- The last normal-review pass reproduced a Python `try/finally` false caller:
  the `finally` block was analyzed only from normal/handled continuation state,
  ignoring an exceptional try-body state after client mutation. A first fix was
  rejected by review because it also polluted a fully convergent post-`try`
  continuation; the regression suite now proves that safe convergence remains
  countable.
- The root-cause exception tracing now distinguishes normal continuation from
  states that can enter `finally` after an exception in the try body, `else`,
  `except`, or `except*` handler. Focused regressions prove ambiguous `finally`
  calls are rejected across all four paths while stable/convergent controls are
  retained.
- Continued normal review also rejected statically unreachable callers after
  direct or compound-terminating control flow, including literal-dead branches,
  short-circuit/ternary arms, Python `while True ... else`, and JavaScript dead
  `for` increments. Live `finally`, conditional continuation, and nested
  JavaScript function controls remain countable.
- The pre-review focused extractor regression and API/retention suite
  passed (`1 passed`; `10 passed` with `2 warnings`). The final continuation
  review then fixed dead/terminating branch writes poisoning later reachable
  binding state. A subsequent normal-review pass also fixed `break`/`continue`
  writes being treated like function exits, which could make post-loop
  provenance falsely safe. The latest affected extractor/retention selection
  passes `6 passed`, including the reachability/loop-control regression. Syntax
  compilation and diff whitespace checks pass. The earlier full-backend run
  passed (`1,780 passed, 67 skipped, 14,439 warnings`) in `388.03s` with exit
  code `0` and an empty stderr log before those latest fixes, so the
  authorized pushed candidate still requires exact-head CI proof.
- PR #77 still has no recorded review, and `Robert-Velhorst` remains requested
  for final merge review. The user explicitly authorized committing and pushing
  this candidate; the PR remains draft and must not be merged by Codex.

## 2026-08-08 — Historical Exact-Head And Oracle Preparation Review

- Committed the reviewed API-provenance hardening as `0e18888`
  (`fix(api-audit): harden control-flow provenance`) and pushed it to PR #77.
- Exact-head CI surfaced two new upstream security advisories. The frontend
  production path resolved `nanoid 3.3.16`, so `2524c6c` pinned `nanoid 3.3.17`.
  The backend audit flagged `pypdf 6.14.2` for CVE-2026-71852 and
  CVE-2026-71870; `3b09d49` upgraded to `pypdf 6.15.0` and updated the bounded
  text-extraction shim for its RTL helper contract. Local focused verification
  passed `184/184` frontend tests and `16/16` resume/PDF tests.
- Historical immutable repository-preparation head
  `3b09d49d881202f0ce5d2ddd891d9d6c1895ac8b` passed all eight required jobs:
  CI run `31232727902`, License/SBOM run `31232727899`, and MVP infrastructure
  run `31232727903`. The backend job also passed strict locked `pip-audit`,
  PostgreSQL migration/concurrency/retention/backup-restore gates, and the full
  pytest suite.
- The historical shared Oracle review completed in session
  `agent-codexpr77p-2608080439-fbf291` with verified GPT-5.6 Pro selection and
  `VERDICT: PASS`. It found no substantiated non-excluded repository-controlled
  gap in the repository-controlled preparation for phases 095, 096, 097, and
  the repository-controlled portion associated with Phase 115. It did not
  perform or accept Phase 115's composite external/operator exit.
- A contemporaneous draft classification treated that external exit as
  complete; it is not authoritative. At this historical checkpoint, the matrix
  was **114 Implemented, 0 Partial, 0 Missing, 2 Blocked, and 0 Not
  applicable**. The 2026-08-09 final-gate reconciliation below supersedes that
  classification. The `3b09d49` Oracle result remains historical only.

## 2026-08-08 — Accumulated `0.1.0-rc.2` Pre-Freeze Evidence

- Resumed from historical pushed baseline
  `c73e7dd99cbc637279903b442c6bc0fcfbefaad2`. The evidence below was observed
  for the accumulated pre-freeze release candidate rather than inherited from
  that baseline. Exact-candidate evidence must be recorded out-of-band after
  freeze and push.
- Added a credential-safe provider-readiness path and production validation for
  placeholder provider credentials, endpoints, and model identifiers. The
  diagnostic performs no network request, reports only variable names and
  readiness booleans, and keeps real account/model/quota verification open.
- Changed AI insight prompt construction to fail closed when canonical venture
  governance context cannot be built. The typed failure maps to retryable
  `AI_CONTEXT_UNAVAILABLE` with `credits_charged: false`; regression coverage
  proves cache, billing, and provider dispatch remain untouched.
- Added a Playwright sanitizer regression for hostile AI output, including
  scripts, event handlers, unsafe URLs/elements, style/data attributes, and
  unapproved class combinations. Only the established safe markup should
  survive. Its repository/container module-path resolution was fixed; the
  browser case passed inside the historical pre-late-race Chromium CI `83/83`.
- Corrected the browser CI selection gap: all nine CF-A/B/C/C0/D/E/F/G/H suites
  now carry `@critical`, and both `run-e2e.ps1 -Suite ci` and `npm run test:ci`
  select the tag. Static contracts pass and Playwright collection finds 38
  critical tests including action, Value Zone, and export gates. CF-H4/H5 now assert unexpected access/proposal failures
  instead of silently returning. Historical pre-late-race runtime passes Chromium CI `83/83`,
  compatibility `4/4`, full `668 passed / 2 conditional skips / 0 failed`, and
  visual suite `11/11`. Manual responsive QA found one 375px Export-action
  clipping issue. The fix passes frontend `197/197` tests and lint with `0`
  findings. The focused post-fix responsive run passed `5/5` at 375, 390, 768,
  1366, and 1920px with no overflow, clipping, browser errors, failed requests,
  or HTTP error responses.
- Added release/governance metadata: `VERSION`, synchronized frontend package
  version and changelog heading, a standard-library metadata checker, a
  fail-closed `Repository CI gate`, a declared branch-protection policy, and a
  read-only GitHub/offline-snapshot verifier. Live branch settings and the new
  aggregate job still require exact-head external verification.
- Added the Stripe purchase-reversal migration and financial-event model. The
  candidate reconciles semantic refund and dispute events idempotently, keeps
  partial refund/dispute overlap separate, treats `charge.refunded` as an
  aggregate signal rather than invented debit detail, and permits a negative
  credit liability when already-spent purchased credits are reversed.
- Hardened the reversal downgrade to fail before DDL whenever active- or
  erased-owner Stripe identity, webhook, refund/dispute, reconciliation,
  adjustment, or reversal evidence exists. The focused migration unit selection
  passed `3` cases; the live PostgreSQL migration/runtime selections and
  hardened backend aggregate are green.
- Added a provider-free legacy Stripe identity release gate plus an explicitly
  confirmed backfill command. The repair validates the stored checkout against
  expanded payment-intent/charge/mode data before atomic persistence; a mismatch
  leaves the purchase unresolved and release-blocking.
- Added external-readiness runbooks and sanitized evidence templates for the
  provider, deployed environment, Stripe, and independent non-technical user.
  Templates remain `NOT_PERFORMED`; completed records must satisfy exact
  per-kind contracts and cannot contain secrets or placeholder assertions.
- Reframed the disposable PostgreSQL recovery drill as
  `backup_kind: live_logical_stream` evidence only. The implementation
  binds cleanup to database name/OID/random-token digest, reverifies before any
  drop or quarantine, reports sanitized bounded outcomes, never treats an
  ambiguous target as mutable, and leaves retained-artifact/ACL proof plus
  abrupt-loss TTL cleanup to external controls.
- Updated the operator guidance and ran the remediated live PG16 drill. It
  passed with `backup_kind=live_logical_stream`, same-disposable-test-cluster
  isolation, `cleanup_status=dropped`, revision/count/fingerprint/sentinel
  verification, and independent random-target count `0`. Retained artifact and
  restored ownership/ACL evidence remain external.
- Ran the focused recovery/runbook/deployment/CI contract selection on
  the pinned Python 3.12 environment with third-party pytest plugin autoload disabled:
  `37 passed in 0.32s`. A historical patch-scoped high-risk review found no
  code-level finding in the PostgreSQL drill patch; it was not a final
  whole-candidate review. The default Hermes Python lacks pytest;
  that failed launch was an environment limitation, not a test failure.
- Accumulated pre-freeze verification includes Python 3.12 backend `2,259 passed
  / 70 skipped / 0 failed` in `599.97s`; the latest focused
  AI/auth/retention/credit selection reports `168 passed`; `pip check` and strict
  dependency audit;
  frontend `197/197`, lint `0`, clean production audit; two byte-identical host
  builds of `103` files / `9,362,755` bytes with only the existing `508.95 kB`
  warning; Compose config `9` and the four-service build; release `rc.2`,
  workflow parse `6`, Node monitor `12`, historical pre-late-race browser `668/2/0`, and responsive
  `5/5`.
- Historical pre-freeze staged-index Graphify 0.9.5 evidence records `815`
  manifest entries, `791` files selected for re-extraction, `8,752` nodes,
  `17,332` post-build undirected links, and `538` raw communities. The raw JSON
  has `0` absolute source paths, `0` missing/blank/dangling endpoints, and `0`
  exact duplicate links, plus resolver self-loops `input-otp` and `sonner`.
  Generated-report community and knowledge-gap summaries are excluded because
  they are internally inconsistent. Raw producer-edge collapse is not
  assessable from the persisted simple graph; exact containing-commit Graphify
  remains out-of-band after freeze and push.
- The independent 18-phase read-only re-audit and cross-stack,
  security/privacy/billing, normal whole-diff, and high-risk reviews recorded at
  this point are historical, point-in-time evidence. They do not establish the
  final whole-candidate reviews required after freeze.
- The latest Stripe fixes preserve a compatible ambiguous Checkout retry as the same
  durable obligation and Stripe idempotency key; reject incompatible, open,
  duplicate, and reconciliation-required obligations with sanitized HTTP `409`
  before provider contact; revalidate owner/intent state under a second lock;
  and reject padded Stripe configuration. Focused Stripe/owner-audit coverage
  passes `75`; production/readiness coverage passes `58`; and `5`
  disposable-PostgreSQL billing boundaries pass.
- The AI-provider review found that three registered consensus aliases could
  still reach configured Groq/Gemini/Mistral clients without the metered-credit
  boundary. They are now authenticated HTTP `410` retirement tombstones that
  direct callers to `POST /api/ai/insights-report` and cross no assessment,
  provider, or credit boundary. The latest focused
  AI/auth/retention/credit selection reports `168 passed` with dotenv loading
  disabled.
- External-evidence sanitization rejects GitHub `gh[pousr]_` and `github_pat_`
  bodies from 36 through 255 characters, Slack `xox*` and `xapp-*`, compact
  JWTs, PEM private keys, strings nested directly in lists, credential-bearing
  URLs, and modern provider-key patterns. The focused selection passes `94`.
- The live governance verifier exits `2` because branch protection could not be
  proven with available external access; configuration state is not inferred.
  The point-in-time classification that treated Phases 081 and 115 as Blocked
  is superseded by the final-gate reconciliation below.
- Ran the current live PostgreSQL 16 migration path against a fresh separate
  tmpfs database: `3 passed in 103.71s`, covering static CI contracts and the
  representative prior-schema upgrade/downgrade/re-upgrade path. JUnit is under
  ignored `graphify-out/phase116-final-verification/postgres-migration.xml`;
  retained-backup proof remains separately external.
- Ran the current PostgreSQL 16 runtime/concurrency boundaries on a fresh tmpfs
  runtime database: main sequential group `49 passed` in `18.65s`, owner-audit
  group `15 passed` in `3.54s`, total `64 passed`. JUnit files are under ignored
  `graphify-out/phase116-final-verification/`; retention and recovery remain
  separate.
- Ran the live PostgreSQL retention apply/legal-hold gate: `1 passed, 1 warning
  in 6.14s`; JUnit is under ignored
  `graphify-out/phase116-final-verification/postgres-retention.xml`.
- Verified the disposable PostgreSQL runtime/migration URL and CI contracts:
  `29 passed in 0.17s`. Exact confirmation flags and delimited test-database
  tokens are required; query/fragment routing overrides are rejected without
  credential disclosure. This is guard/static evidence; the separately run live
  recovery drill passed, while retained-backup and production-cluster proof stay
  external.
- The latest focused review cycle closed the remaining provider-selection,
  governance-shape, `CREATING` refund-audit, Playwright retry/precondition, and
  canonical onboarding-export defects. Python 3.12 now passes `2,259/70/0` in
  `599.97s`;
  the historical pre-late-race local browser CI-profile passes `83/83` plus compatibility
  `4/4`; focused
  production/readiness `58`, Stripe/owner-audit `75`, governance `45`, and
  onboarding export `25` all pass. This point-in-time cycle does not establish
  final normal/high-risk review of an exact whole candidate after freeze.
- Exact containing SHA, final whole-candidate normal/high-risk reviews,
  clean-clone verification, exact-head CI, Oracle, and exact containing-commit
  Graphify evidence remain out-of-band after freeze and push.
- No `.env` file was read.

## 2026-08-09 — Browser Fixture Isolation Closeout

- Identified full-suite state contamination: mutable action-lifecycle cases used
  the shared `draft_phase3` account and created `BEHAVIORAL` evidence before the
  later strict ecosystem source-of-truth assertions.
- Added a dedicated `action_lifecycle` seed account and authentication token.
  E2E Compose now seeds all three deterministic accounts, lifecycle tests use
  only the mutable account, and the immutable draft token cannot be reused.
  Production-image and Compose/static contracts pass in the focused backend
  configuration/dependency selection: `37 passed`.
- Historical pre-late-race full Playwright passes `670` total / `668` passed / `2` intentional
  conditional skips / `0` failures, including lifecycle evidence mutations
  before the strict draft-state checks. Standalone visual passes `11/11` and
  standalone compatibility passes `4/4`.
- Scoped Chrome DevTools Hercules QA records `21` tested / `0` product failures.
  The immutable draft account remained at zero direct/behavioral evidence and
  rendered `MAPPED_UNVALIDATED` with score `72`; responsive, filter, refresh,
  navigation/focus, sign-out, console, and network checks also passed. Exact-run
  screenshot files could not be persisted through the DevTools filesystem
  boundary, although screenshots were inspected inline and Playwright artifacts
  persist separately.
- At this point-in-time browser checkpoint, the matrix still read **114
  Implemented, 0 Partial, 0 Missing, 2 Blocked, and 0 Not applicable**. The
  final-gate reconciliation below supersedes that classification. No `.env`
  file was read.

## 2026-08-09 — Superseded Historical Pre-Freeze Final-Gate Reconciliation

- The point-in-time classification was **110 Implemented, 5 Partial, 0 Missing, 0
  Blocked, and 1 N/A**.
- Phase 074 was Partial pending a corrected green exact-head API-usage audit.
  Phases 095, 096, 097, and 115 were Partial pending an accepted verdict from
  the mandatory final Oracle review. Phase 081 is N/A solely for the excluded
  genuinely independent non-technical-human result.
- Phases 012 and 100 remain Implemented. Their excluded real-provider proof is
  explicitly unclaimed and is not converted into a completion claim.
- Exactly four mandatory exclusions remain unclaimed: real metered provider,
  real deployed external environment (including retained-backup proof),
  independent non-technical user, and real Stripe event. Repository governance
  and authority to merge, tag, release, or deploy remain separate workflow
  controls rather than additional exclusions.
- PR #77 remains draft and unmerged. The `c73e7dd` CI and `3b09d49` Oracle PASS
  are historical only. No frozen candidate SHA, corrected exact-head result, or
  final Oracle verdict is claimed in this pre-freeze entry.

## 2026-08-09 — Final Local Closeout Remediation

- Reproduced a Phase-074 fail-open decision gap: the retention-manifest loader
  accepted `Retain this endpoint` and `Remove when unused` as explicit
  route-specific decisions.
- Added deterministic decision validation for per-field detail, route/endpoint/
  owner linkage, independent domain/dependency terms, cross-field coherence,
  conditional removal, and normalized uniqueness. Normal review removed `with`
  as a standalone trigger and added direct non-action, non-conditional,
  unanchored, incoherent, and case/punctuation-normalized duplicate regressions.
  Terse and verbose padded route-name-only cases also fail. The focused API
  usage/retention selection passes `19/19`; all `195` current decisions pass.
- Attempted the declared `main` protection policy once. Live required checks
  are absent and GitHub returned HTTP `404` to the protection PUT with the
  current non-admin credential. Phase 068 remains Partial pending a repository
  administrator applying `.github/repository-governance.json` and obtaining
  verifier exit `0`.
- Started Docker Desktop and ran the dotenv-disabled isolated CI profile with
  disposable credentials: Chromium passed `84/84`, compatibility passed `4/4`,
  and the exact project cleaned up its containers, volumes, network, and local
  images.
- Ran a disposable production-mode operator rehearsal. The first run found that
  the healthy notification-reminder worker did not receive the backend/action-
  worker safety-stop set. Compose now propagates the setting and a resolved-
  environment regression proves it.
- The final production rehearsal passed seven healthy services, migration
  `credit_purchase_reversals (head)`, liveness, truthful degraded readiness,
  `doctor`, exact three-runtime safety-stop agreement, and cleanup. Phase 115
  is Implemented at the local repository-controlled boundary; real deployment
  remains excluded and unclaimed.
- The corrected full Python 3.12 backend regression passes `2,260 / 70 / 0` in
  `342.41s`; focused retention/usage passes `19/19` and deployment configuration
  passes `34/34`.
- Reconciled the authoritative distribution to **114 Implemented, 1 Partial, 0
  Missing, 0 Blocked, and 1 N/A**. Phase 068 alone is Partial; Phase 081 alone
  is N/A. No `.env` file was read.
- The immutable containing SHA, hosted exact-head checks, final Oracle, and
  exact-commit graph evidence remain out-of-band until push. PR #77 remains
  draft and unmerged.
