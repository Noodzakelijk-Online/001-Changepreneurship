# Technical Audit

Date: 2026-07-10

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
- No CI workflow exists in this checkout.
- Full real-provider verification requires real provider keys and account-level approvals.
