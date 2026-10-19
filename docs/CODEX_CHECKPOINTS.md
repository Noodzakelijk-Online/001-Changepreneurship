# Codex Checkpoints

> Historical checkpoint ledger. Branches, gaps, and numeric test results below
> describe the date of each checkpoint, not the current Phase-116 candidate.
> Use [`CEO_SPEC_AUDIT_2026-10-19.md`](CEO_SPEC_AUDIT_2026-10-19.md) and its
> linked GitHub issues for current status. `GOAL_COMPLETION_MATRIX.md` and
> `.planning/phases/116-reliability-closeout/116-VERIFICATION.md` are historical
> evidence only, not current release status.
>
> Ledger boundary: `c73e7dd99cbc637279903b442c6bc0fcfbefaad2` and its CI are
> historical. Checkpoint 17 is the superseded pre-aggregate state; Checkpoint
> 18 records accumulated `0.1.0-rc.2` local results; Checkpoint 19's draft PR
> statement was stale. PR #77 merged on 2026-08-20 at
> `179b90b2f3805a8f420b118f78bff624b371edad`. As checked 2026-10-15, remote
> `main` is `340b256490c57aa8fbbb17781ccfda9b57acd616`; the local checkout is
> detached at `9344cfdeba972fe16908ac1c779d7556637bb0ad` with extensive dirty
> changes. That does not establish release readiness or deployment.

## Status reconciliation — 2026-10-15

Checkpoint 19's draft/unmerged PR #77 state is superseded: GitHub confirms
merge commit `179b90b2f3805a8f420b118f78bff624b371edad` (2026-08-20) and
remote `main` `340b256490c57aa8fbbb17781ccfda9b57acd616`. The live branch
protection/rulesets blocker is a GitHub Pro/public-visibility plan limitation
(HTTP `403`), not the earlier non-admin `404`. Current detailed state is in
[`GOAL_COMPLETION_MATRIX.md`](GOAL_COMPLETION_MATRIX.md).

## Checkpoint 1: Clean Start

- Branch: `main`
- Commit: `adea1b0`
- Default branch matched working branch: yes, `origin/HEAD -> origin/main`.

## Checkpoint 2: Safety Findings

- `ENABLE_TEST_HELPERS` was set to true in production-labelled Docker Compose.
- Runtime LLM audit logs were committed under `changepreneurship-backend/logs/llm/`.
- Required root `docs/` evidence files were missing.

## Checkpoint 3: Implemented Patch

- Production guard added in backend startup.
- Docker Compose test helpers defaulted to false.
- Runtime logs removed and ignored.
- Documentation evidence set added.

## Checkpoint 4: Remaining

- Backend suite passes: 105 passed, 0 skipped.
- Frontend build passes. Frontend lint passes with warnings.
- Rewrite legacy README claims before release.
- Add CI quality gates.
- Complete deeper provider, security, accessibility, and E2E verification.

## Checkpoint 5: Phase 085 Requirements Traceability

- Current branch / commit: `main` at `6b08e394f36876843b3ccb2ec33ce96a3f3b7321`; `origin/HEAD` reports `main`.
- Added `docs/REQUIREMENTS_TRACEABILITY.md` to connect the critical path to code, tests, docs, and remaining operational release gates.
- Preserved the dirty worktree, including generated frontend assets and user-owned untracked files; no `.env` file was read.
- Next required proof: authorized non-production runtime/Playwright, provider, remote-CI, and deployment/canary validation.

## Checkpoint 6: Phase 086 Task Graph

- Replaced the obsolete cleanup-only graph with the current critical-path dependency map in `docs/TASK_GRAPH.md`.
- The map explicitly blocks release on browser smoke, real provider verification, and deployed migration/readiness/canary/rollback evidence.
- No source code changed; the next phase can use this graph and the Phase-085 trace as the current-state reference.

## Checkpoint 7: Phase 087 Worklog Resume Procedure

Use this sequence after any context interruption:

1. Inspect `git branch --show-current`, `git rev-parse HEAD`, and `git status --short`; preserve all existing changes, especially user-owned generated `changepreneurship-enhanced/dist/` assets and untracked files.
2. Read `REQUIREMENTS_TRACEABILITY.md`, `TASK_GRAPH.md`, `PDF_PHASE_EXECUTION_REPORT.md`, and the tail of `CODEX_WORKLOG.md` before modifying product code or claiming phase completion.
3. Keep `.env` files unread unless the user gives explicit permission. Do not start Compose, the development runner, or seed scripts without that permission because they may load local environment files.
4. Use the smallest focused test matching a changed behavior. For backend tests, set `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` and use the recorded local Python runtime if the Python 3.14 `black` plugin conflict recurs. Keep generated test/build artifacts under ignored `graphify-out/`.
5. Refresh the repository graph after relevant edits. Do not stage, commit, push, or create a PR unless explicitly requested.

Current release blockers: authorized browser/Playwright smoke, real provider/account verification, remote CI, and deployed migration/readiness/canary/rollback evidence.

## Checkpoint 8: Phase 088 Recovery And Resume

- `docs/RECOVERY_AND_RESUME_BEHAVIOR.md` is the current source-of-truth for founder recovery and safe-retry/manual-step behavior.
- It distinguishes retryable provider failure from non-retryable/manual or destructive actions; do not turn a fallback or manual completion into an implied automated success.
- Browser/device and deployed-provider recovery validation remain required.

## Checkpoint 9: Phase 089 Stabilization Gates

- `docs/STABILIZATION_GATES.md` is the ordered release gate reference.
- Do not call any later runtime, provider, or deployment gate passed based only on local/static evidence.
- The next safe action is a non-production runtime proof only after explicit environment-file permission and Docker availability.

## Checkpoint 10: Phase 090 No Vanity Work

- Do not add features, abstractions, or release claims to satisfy a phase count.
- Follow the P0/P1 exit conditions in `TECHNICAL_DEBT_REGISTER.md` and the ordered gates in `STABILIZATION_GATES.md`.

## Checkpoint 11: Phase 091 Feature Definition Of Done

- Before closing a feature change, apply the matching feature-class row in `REQUIREMENTS_TRACEABILITY.md`.
- Mark evidence as Partial when browser, provider, CI, legal, or deployed-operation proof is absent.

## Checkpoint 12: Phase 092 Fresh Clone

- Ignored local clone: `graphify-out/phase092-clean-clone`, clean at `main` / `6b08e394f36876843b3ccb2ec33ce96a3f3b7321`.
- It proves only the tracked candidate structure. Do not treat it as evidence for uncommitted work, dependencies, runtime health, or Docker/Playwright.

## Checkpoint 13: Phase 095/116 Closeout Evidence

- Candidate at this checkpoint: `codex/phase-116-reliability-closeout` /
  `5f3da1fc87a6316a20986e9a7c71f3707dfa0536`.
- This checkpoint's matrix reference was current only at its recorded date;
  `GOAL_COMPLETION_MATRIX.md` and `PDF_PHASE_EXECUTION_REPORT.md` are historical
  detail and contain point-in-time branch/test facts.
- Keep the four user-excluded proofs explicit: real LLM/provider connection,
  deployed external-environment proof, independent non-technical-user result,
  and real Stripe event where applicable. Do not convert an exception into a
  claim that the proof happened.
- Repository-side closeout remains open for the matrix's `Partial — local gap`
  rows. In particular, refresh the candidate-clone/no-excuses/final-verdict
  evidence before claiming a completed program.
- After the final PR push, the requested Oracle consultation in the supplied
  ChatGPT conversation is a required goal-level gate. Record its exact verdict
  and any accepted remediation before a final completion claim.

## Checkpoint 14: Phase 116 Documentation Reconciliation

- The matrix now uses only the PDF vocabulary: `Implemented`, `Partial`,
  `Missing`, `Blocked`, and `Not applicable`.
- Rechecked the earlier public-route, raw-error, dashboard failure/export,
  unreferenced `TBD`, obsolete `main_v2.py`, English-only, unknown-license,
  queue-helper-only, retention-design-only, and support-design-only claims
  against current source. The old claims are removed or explicitly marked
  historical.
- Rewrote README architecture/setup so the independently served frontend is
  never copied into Flask static storage and production PostgreSQL/Redis,
  ClamAV, workers, Caddy, authentication, provider, Stripe, and artifact
  boundaries are described truthfully.
- Final aggregate/database/browser/visual/clean-clone/PR/Oracle results remain
  `pending`; no older numeric total was promoted to current evidence.
- No `.env` file was read.

## Checkpoint 15: Authorized API Provenance Candidate

- Base the local candidate on PR #77 head
  `81c2ec9b9b556c3b1360732f45d146ed7a5cb01d`. The user has explicitly
  authorized freezing this reviewed delta onto
  `codex/phase-116-final-closeout` and pushing it to PR #77; owner review is
  retained as the final merge gate.
- The intended product diff is limited to
  `src/services/api_usage_audit_service.py` and
  `tests/test_api_usage_audit.py`; closeout-document changes record the review
  and verification evidence and are part of the same authorized candidate.
- Preserve fail-closed call-site provenance across JavaScript and Python
  control flow. The normal review's loop/while re-entry, JavaScript `do...while`
  condition mutation, concise deferred-arrow tie, implicit-global `fetch`,
  function-wide/failed-guard match capture, late deferred capture/generator
  reassignment, and exceptional Python `finally` entry from try/else/handler
  mutation are required regressions, along with the convergent post-`try`
  control case. Static reachability must also reject literal-dead branches,
  short-circuit/ternary arms, loop-`else`/dead-`for` paths, and code after
  always-terminating `if`/`try` statements while preserving live `finally`,
  conditional continuation, and nested-function controls.
- The pre-review focused API/retention selection passed `10 passed`; after the
  latest continuation/loop-control fixes, the affected extractor/retention
  selection passes with `6 passed`, including the dedicated reachability and
  loop-control regression. Python syntax compilation and `git diff --check`
  pass. Before those latest fixes, the local full-backend suite passed with `1,780
  passed, 67 skipped, 14,439 warnings` in `388.03s`; exact-head CI remains the
  required proof for the authorized pushed candidate.
- PR #77 currently has green checks for its pre-candidate remote head and no
  owner review. The user has explicitly authorized committing and pushing the
  candidate now; the PR must remain draft and unmerged for owner merge review.
- After the final approved push and exact-head green CI, invoke only the shared
  Oracle coordinator command and recover its recorded session/output rather
  than creating a duplicate submission.

## Checkpoint 16: Historical Exact-Head And Oracle Preparation Review

- The provenance candidate was committed as `0e18888`, then exact-head CI
  exposed fresh supply-chain advisories rather than product-code regressions.
- `nanoid` was pinned to `3.3.17` in commit `2524c6c`; `pypdf` was upgraded to
  `6.15.0` in commit `3b09d49`, with the bounded resume-PDF extraction shim
  updated for the new RTL helper contract. Local verification passed `184/184`
  frontend tests and `16/16` resume/PDF tests.
- Historical accepted repository-preparation head
  `3b09d49d881202f0ce5d2ddd891d9d6c1895ac8b` passed all eight exact-head jobs:
  CI `31232727902`, License/SBOM `31232727899`, and MVP infrastructure
  `31232727903`.
- The mandatory shared Oracle coordinator run completed as GPT-5.6 Pro session
  `agent-codexpr77p-2608080439-fbf291`. Model selection evidence recorded
  `requested=Pro`, `resolved=Pro`, `verified=yes`; the durable result was
  `VERDICT: PASS` with no substantiated non-excluded repository-controlled gap.
- That historical Oracle accepted the repository-controlled preparation in phases 095, 096,
  097, and the repository-controlled portion associated with Phase 115. It did
  not perform or accept Phase 115's composite external/operator exit. A
  contemporaneous draft classification that treated that exit as complete is
  not authoritative. At this historical checkpoint, the matrix was **114
  Implemented, 0 Partial, 0 Missing, 2 Blocked, and 0 Not applicable**. The
  `3b09d49` Oracle result is historical only; Checkpoint 19 supersedes the old
  classification.

## Checkpoint 17: Pre-Aggregate Release Hardening (Superseded)

- Starting boundary at this historical checkpoint: prior pushed `HEAD`
  `c73e7dd99cbc637279903b442c6bc0fcfbefaad2`. Checkpoint 18 supersedes this
  pre-aggregate verification state.
- Provider readiness now has a redacted, network-free diagnostic. The candidate
  rejects placeholder provider credentials, endpoints, and model identifiers,
  requires configured pricing and an open operator safety stop, and never treats
  an alternate client as an authorized billed fallback.
- Canonical AI venture/governance context now fails closed. A context-build
  failure is designed to return retryable `AI_CONTEXT_UNAVAILABLE` with no
  provider request or charge instead of silently continuing without context.
- A Playwright sanitizer regression now exercises hostile provider HTML against
  the existing explicit safe-element, attribute, and class allowlist. Its
  historical pre-late-race browser execution passes inside Chromium CI `83/83`.
- All nine CF-A/B/C/C0/D/E/F/G/H suites now carry `@critical`; both browser CI
  entry points select that tag. Static contracts pass and Playwright collection
  finds 38 critical tests including action, Value Zone, and export gates. CF-H4/H5 no longer return silently on unexpected
  access/proposal failure. Historical pre-late-race browser runtime passes CI `83/83`,
  compatibility `4/4`, full `668 passed / 2 conditional skips / 0 failed`, and
  visual suite `11/11`. Manual QA found a 375px Export-action clipping issue;
  its fix passes frontend `197/197` with `0` lint findings. The focused post-fix
  responsive run passed `5/5` at 375, 390, 768, 1366, and 1920px without
  overflow, clipping, browser errors, failed requests, or HTTP error responses.
- Release metadata and governance candidates add `VERSION`/package/changelog
  synchronization, a fail-closed aggregate CI job, a declared minimum branch
  protection policy, and a read-only live/offline governance verifier.
- Stripe reversal work adds durable semantic refund/dispute adjustments and
  webhook-event idempotency. Partial refunds and overlapping dispute effects
  remain distinct, `charge.refunded` is only a reconciliation signal, and a
  reversal of already-spent purchased credits can create a visible negative
  liability rather than silently minting value.
- A provider-free Stripe identity gate blocks release when a settled legacy
  purchase lacks payment-intent, charge, or mode identity. The guarded repair
  path requires exact confirmation and an atomic identity match before
  backfill; migration, deployed-database, and real-event proof remain open.
- The reversal migration downgrade now refuses before DDL for both detached and
  active-owner Stripe identity, webhook, refund/dispute, reconciliation,
  adjustment, or reversal evidence. Focused migration unit coverage is
  `3 passed`; the subsequent accumulated pre-freeze aggregate is recorded in
  Checkpoint 18.
- External readiness artifacts now cover provider, deployment, Stripe, and the
  independent 16-task non-technical-user protocol. Their templates default to
  `external_proof_performed: false`, and the validator rejects secret-shaped
  content, placeholders in completed records, and incomplete result contracts.
- PostgreSQL recovery is now explicitly supplemental live-logical-stream
  evidence, not a retained backup. The drill reports false
  retained-artifact/ACL verification, uses a name/OID/token claim, reverifies
  before drop/quarantine, emits bounded sanitized cleanup state, and leaves
  abrupt-loss cleanup to an external TTL.
- The remediated drill passed live PG16 execution with
  `backup_kind=live_logical_stream`, same-disposable-test-cluster isolation,
  `cleanup_status=dropped`, revision/count/fingerprint/sentinel verification,
  and independent target count `0`. Operator guidance now documents the four
  flags/system-identifier boundary. Retained artifact and restored ownership/
  ACL evidence remain external.
- The historical focused recovery/runbook/deployment/CI contract selection
  passed `37` tests in `0.32s` on the pinned Python 3.12 environment with
  third-party pytest plugin autoload disabled. A patch-scoped high-risk review
  found no code-level finding in the PostgreSQL drill patch; it was not a final
  whole-candidate review.
- Verification boundary at this historical checkpoint: PostgreSQL and browser
  selections were green, but the later hardened backend aggregate had not yet
  run. Checkpoint 18 supersedes that test boundary. Exact SHA, final
  whole-candidate reviews, clean-clone verification, exact-head CI, Oracle, and
  exact containing-commit Graphify evidence remain out-of-band after freeze and
  push; genuine external proof rolls up only to Phases 081 and 115.
- The independent 18-phase read-only re-audit at this historical checkpoint was
  clean after fixes and reported no remaining repository-controlled
  implementation gap. Checkpoint 18 records the later aggregate, but final
  whole-candidate normal/high-risk review remains an out-of-band post-freeze
  gate.
- The current live PostgreSQL 16 migration-path selection passed `3` tests in
  `103.71s` on a fresh separate tmpfs database, including the representative
  prior-schema upgrade/downgrade/re-upgrade path. Retained-backup proof remains
  separately external.
- The current live PostgreSQL 16 runtime/concurrency boundaries also passed on
  a fresh tmpfs runtime database: `49 passed` in the main sequential group and
  `15 passed` in the owner-audit group (`64` total). Retention and the recovery
  drill remain separate.
- The live PostgreSQL retention apply/legal-hold gate passed `1` test in
  `6.14s`; its JUnit is
  `graphify-out/phase116-final-verification/postgres-retention.xml`.
- Disposable runtime/migration URL guards reject every query/fragment routing
  override without echoing credentials; their focused guard/static selection is
  `29 passed in 0.17s`. The result does not establish whole-cluster
  disposability; the later PG16 cluster-identity/confirmation gate has its own
  green focused coverage and a passed live recovery drill.
- No `.env` file was read during this documentation reconciliation.

## Checkpoint 18: Accumulated `0.1.0-rc.2` Pre-Freeze Evidence

- Python 3.12 backend passes `2,259` tests, skips `70` explicit conditional or
  environment cases, and has `0` failures in `599.97s`; the latest focused
  AI/auth/retention/credit selection reports `168 passed`; `pip check` and the strict
  dependency audit pass.
- Frontend passes `197/197`, lint `0`, and a clean production audit. Two host
  builds are byte-identical at `103` files / `9,362,755` bytes; only the
  existing non-blocking `508.95 kB` chunk warning remains.
- Compose resolves `9` services and the four-service application build passes.
  Release metadata is `0.1.0-rc.2`, workflow parsing finds `6` jobs, and the
  Node CI-monitor suite passes `12` tests. The live governance verifier exits
  `2` because branch protection could not be proven with the available external
  access; configuration state is not inferred.
- Historical pre-freeze staged-index Graphify 0.9.5 evidence records `815`
  manifest entries, `791` files selected for re-extraction, `8,752` nodes,
  `17,332` post-build undirected links, and `538` raw communities. The raw JSON
  has `0` absolute source paths, `0` missing/blank/dangling endpoints, and `0`
  exact duplicate links, plus two resolver self-loops: `input-otp` and `sonner`.
  Generated-report community and knowledge-gap summaries are excluded because
  they are internally inconsistent. Raw producer-edge collapse is not
  assessable from the persisted simple graph. Exact containing-commit Graphify
  remains out-of-band after freeze and push.
- Full browser execution passes `668` with `2` conditional skips and `0`
  failures; focused responsive execution passes `5/5`. Earlier phase-scoped,
  cross-stack, and security/privacy/billing reviews remain historical evidence;
  they do not establish final normal or high-risk review of the exact whole
  candidate after freeze.
- Stripe Checkout now reuses the same durable obligation and idempotency key on
  compatible ambiguous retry; incompatible, open, duplicate, and
  reconciliation-required obligations return sanitized HTTP `409` before
  provider contact; a second-lock fence revalidates owner/intent state; padded
  Stripe configuration fails closed. Focused Stripe/owner-audit coverage passes
  `75`; production/readiness coverage passes `58`; and `5`
  disposable-PostgreSQL billing boundaries pass.
- External-evidence sanitization covers GitHub `gh[pousr]_` and `github_pat_`
  bodies of 36–255 characters, Slack `xox*`/`xapp-*`, compact JWTs, PEM private
  keys, list strings, credential-bearing URLs, and provider-key patterns; `94`
  focused tests pass.
- The point-in-time classification that treated Phases 081 and 115 as Blocked
  is superseded by Checkpoint 19. Exact containing SHA, final whole-candidate
  normal/high-risk reviews, clean-clone verification, exact-head CI, Oracle,
  and exact containing-commit Graphify evidence remain unclaimed after
  freeze/push; no self-referential SHA is permitted.
- No `.env` file was read during this reconciliation.

## Checkpoint 19: Superseded Historical Pre-Freeze Final-Gate Reconciliation

- Point-in-time total: **110 Implemented, 5 Partial, 0 Missing, 0 Blocked, and 1
  N/A**.
- Phase 074 was Partial pending a corrected green exact-head API-usage audit.
  Phases 095, 096, 097, and 115 were Partial pending the mandatory final Oracle's
  accepted verdict.
- Phase 081 is N/A solely for the mandatory independent non-technical-human
  exclusion. Phases 012 and 100 remain Implemented while excluded real-provider
  proof stays explicitly unclaimed.
- Exactly four mandatory exclusions remain unclaimed: real metered provider,
  real deployed external environment (including retained-backup proof),
  independent non-technical user, and real Stripe event. Repository governance
  and authority to merge, tag, release, or deploy remain separate workflow
  controls rather than additional exclusions.
- PR #77 remains draft and unmerged. The `c73e7dd` CI and `3b09d49` Oracle PASS
  are historical only. This checkpoint claims no frozen candidate SHA,
  corrected exact-head result, or final Oracle verdict.

## Checkpoint 20: Final Local Closeout Remediation

- Latest pre-closeout pushed baseline:
  `3288b8070899e773ed79cf8386c494474bd3aa24`; its exact-head backend `2,260 /
  69`, frontend `197/197`, browser `84/84`, compatibility `4/4`, and named
  aggregate/compliance/infrastructure checks are historical after this delta.
- Phase 074 now rejects terse, padded route-name-only, and normalized duplicate
  retention decisions. Focused usage/retention coverage passes `19/19` with
  all `195` decisions valid and every inventory error set empty.
- Normal review tightened retirement triggers to `after`/`if`/`once`/`until`/
  `when` and added direct non-action, non-conditional, unanchored, incoherent,
  and case/punctuation-normalized duplicate regressions.
- Phase 115 passed a dotenv-disabled isolated browser CI run (`84/84` plus
  compatibility `4/4`) and a disposable production-mode rehearsal: seven
  services healthy, migration at head, liveness OK, readiness safely degraded,
  `doctor` clean, backend/both-worker safety stops identical, and cleanup
  complete.
- The first production rehearsal exposed missing reminder-worker safety-stop
  propagation. The Compose environment and its resolved-configuration test were
  corrected before the passing final rehearsal.
- The corrected full Python 3.12 backend regression passes `2,260 / 70 / 0` in
  `342.41s`; focused retention/usage passes `19/19` and deployment configuration
  passes `34/34`.
- Live `main` required checks remain absent. The exact branch-protection PUT
  returned HTTP `404` with the current non-admin credential. Phase 068 remains
  Partial until an administrator applies the declared policy and the verifier
  exits `0`.
- Authoritative distribution: **114 Implemented, 1 Partial, 0 Missing, 0
  Blocked, and 1 N/A**. Phase 068 alone is Partial and Phase 081 alone is N/A.
  The four approved external proofs remain unperformed and unclaimed.
- No `.env` file was read. PR #77 remains draft and unmerged. Exact containing
  SHA, hosted checks, final Oracle, and exact-commit graph evidence remain
  out-of-band until push.
