# Codex Checkpoints

> Historical checkpoint ledger. Branches, gaps, and numeric test results below
> describe the date of each checkpoint, not the current Phase-116 candidate.
> Use `GOAL_COMPLETION_MATRIX.md` and
> `.planning/phases/116-reliability-closeout/116-VERIFICATION.md` for current
> status.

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
- Use `GOAL_COMPLETION_MATRIX.md` as the current per-phase source of truth;
  `PDF_PHASE_EXECUTION_REPORT.md` is historical detail only and contains
  point-in-time branch/test facts.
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

## Checkpoint 16: Exact-Head And Oracle Closeout Accepted

- The provenance candidate was committed as `0e18888`, then exact-head CI
  exposed fresh supply-chain advisories rather than product-code regressions.
- `nanoid` was pinned to `3.3.17` in commit `2524c6c`; `pypdf` was upgraded to
  `6.15.0` in commit `3b09d49`, with the bounded resume-PDF extraction shim
  updated for the new RTL helper contract. Local verification passed `184/184`
  frontend tests and `16/16` resume/PDF tests.
- Accepted implementation head
  `3b09d49d881202f0ce5d2ddd891d9d6c1895ac8b` passed all eight exact-head jobs:
  CI `31232727902`, License/SBOM `31232727899`, and MVP infrastructure
  `31232727903`.
- The mandatory shared Oracle coordinator run completed as GPT-5.6 Pro session
  `agent-codexpr77p-2608080439-fbf291`. Model selection evidence recorded
  `requested=Pro`, `resolved=Pro`, `verified=yes`; the durable result was
  `VERDICT: PASS` with no substantiated non-excluded repository-controlled gap.
- Oracle explicitly approved phases 095, 096, 097, and 115 as `Implemented`.
  The reconciled matrix is therefore 115 Implemented, 0 Partial, 0 Missing, 0
  non-excluded Blocked, and 1 Not applicable. The four approved real-world
  exclusions remain unclaimed; PR #77 remains draft/unmerged for owner review.
