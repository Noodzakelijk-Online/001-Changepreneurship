# Codex Checkpoints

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
