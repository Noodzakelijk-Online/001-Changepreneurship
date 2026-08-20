# Technical Audit

Date: 2026-07-10

> Historical starting audit with dated incremental updates. Branch references,
> gaps, and numeric test totals describe the date shown, not the Phase-116
> candidate. Use `GOAL_COMPLETION_MATRIX.md` and the Phase-116 verification
> ledger for the current verdict.

Repository: `Noodzakelijk-Online/001-Changepreneurship`

Starting commit: `adea1b0` (`main`, `origin/main`)

## Stack

- Backend: Flask 3, SQLAlchemy, Flask-Migrate/Alembic, PostgreSQL-ready, SQLite fallback for local development.
- Frontend: React 19, Vite, Tailwind/Radix UI, Playwright E2E suite.
- Infrastructure: Docker Compose with PostgreSQL, Redis, Caddy, backend, frontend, and optional Playwright profile.
- Providers: Groq/OpenAI/Gemini/Mistral/Ollama-style LLM configuration through environment variables, with deterministic/mock provider paths for tests.

## Repository State

- Default branch: `main`.
- Local branch after clone: `main`.
- CI workflows: no `.github/workflows` directory was present in the inspected checkout.
- Existing docs: README, Docker/install docs, backend implementation summaries, frontend testing notes.
- Required evidence docs from the goal prompt were missing before this pass.
- Runtime artifact issue found: committed LLM audit logs existed under `changepreneurship-backend/logs/llm/`.
- Production safety issue found: `docker-compose.yml` enabled `ENABLE_TEST_HELPERS` while also setting `FLASK_ENV=production`.

## Actions Taken

- Added a production startup guard that rejects `ENABLE_TEST_HELPERS=true` when `FLASK_ENV=production`.
- Changed Docker Compose default for `ENABLE_TEST_HELPERS` to `${ENABLE_TEST_HELPERS:-false}`.
- Removed committed LLM audit logs and ignored `changepreneurship-backend/logs/`.
- Added a regression test for the production test-helper guard.
- Added this evidence documentation set under `docs/`.

## Current Risk Register

- README still contains legacy claims that should be fully rewritten before a production release.
- E2E tests depend on seeded demo users and test helpers; they must run in a non-production environment.
- CI workflows exist; their remote execution and deployment-level validation
  remain required release evidence.
- Full real-provider verification requires real provider keys and account-level approvals.

## 2026-07-23 Incremental Audit Update

- Current branch/commit: `main` at `6b08e39` (`origin/main`, `origin/HEAD`).
- User-owned untracked agent configuration was present and preserved.
- `.github/workflows/ci.yml` and `.github/workflows/mvp-infra-checks.yml` now provide backend, frontend, and Compose-configuration gates. The prior statement that no CI workflow existed applies only to the 2026-07-10 checkout.
- Fresh local verification passed: backend `183 passed` (with one subprocess-only guard independently checked because Python 3.14 on Windows failed before spawning it); frontend tests `2 passed`; lint: 0 errors and 14 Fast Refresh warnings; production build passed.
- `pnpm audit --prod` found no known production dependency vulnerabilities and `pip check` found no broken Python requirements.
- SQLAlchemy legacy `Query.get()` calls were replaced with `db.session.get()` in shared auth, privacy, action, audit, and venture-state paths, plus their direct tests.
- Privacy export now reads the authoritative evidence ledger and enumerates every mapped user-owned model plus foreign-key descendant, while redacting authentication and provider-secret fields. Deletion no longer reports incomplete work because of retired model imports and uses the same ownership graph rather than a stale hand-maintained list. Direct API tests prove authentication, explicit confirmation, evidence export, session invalidation, full registered-model purge, and account anonymization.
- Legacy dashboard test-data routes are now unavailable by default. Privacy deletion rolls back all local changes on a purge error and refuses a success receipt while a legacy active recurring subscription needs cancellation.
- The legacy `/api/users/<id>` endpoint now enforces self-only access, and `/api/users` creation is retired in favour of the validated `/api/auth/register` flow.
- Legacy AI recommendation routes now use deterministic, locally processed guidance with an explicit mode label; provider-backed insights remain on the consented and metered canonical route.
- Resume intake is bounded at 5 MB with bounded reads, PDF signature/page checks, binary-text rejection, and parser-failure handling before analysis.
- API responses use a restrictive CSP and disable camera, geolocation, and microphone permissions; direct regression coverage verifies the complete header set.
- Phase 085 adds `REQUIREMENTS_TRACEABILITY.md`, recording the current branch/default-branch and dirty-tree constraints, build/test/CI/artifact inventory, and each critical-path requirement's source, test, document, and operational-proof status. It intentionally does not use generated `dist/` changes or unread `.env` files as evidence.
- Phase 090 confirms no speculative product change is justified by the audit: `TECHNICAL_DEBT_REGISTER.md` and `STABILIZATION_GATES.md` keep the work focused on unproven critical-path, privacy, provider, runtime, and release gates.
