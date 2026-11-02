# Full-Stack Development Skills

Use this file as the operating playbook for AI-assisted development in this
repository. Pick the smallest skill set that fits the task, then verify the
changed behavior.

## Skill Selection

- Use this repo-level playbook for both Codex and Claude.
- Codex reusable skills can be referenced with `$skill-name` when installed.
- Claude reusable workflows live under `.claude/skills/` and can be invoked
  directly or auto-selected when relevant.
- Use Context7 before coding against third-party library behavior that may have
  changed since model training.

## 1. Repository Orientation

Use when starting any non-trivial task.

- Inspect `AGENTS.md`, `README.md`, `docs/ACCEPTANCE_TESTS.md`, and
  `docs/SECURITY.md`.
- Identify whether the change is frontend-only, backend-only, cross-stack,
  infrastructure, data, AI, billing, or release work.
- Search before editing: use `rg` for routes, components, models, services,
  endpoint names, env vars, and test coverage.
- Check current worktree state before editing and avoid unrelated changes.
- Prefer changing source files over generated `dist/` files unless release
  artifacts are explicitly requested.
- For complex or high-risk tasks, use a read-only exploration/research pass
  before implementation.

## 2. Product And Domain Modeling

Use when changing assessments, Venture Brain, Venture Builder, phase gates,
dashboards, evidence, or founder workflows.

- Preserve the seven-phase assessment model and the 44-component venture record
  contract.
- Keep founder-facing UX plain and actionable. Do not expose private framework
  routing, MBA catalogue internals, or hidden scoring mechanics unless a route
  is explicitly admin/internal.
- Validate state-shape changes against
  `changepreneurship-backend/canonical_state_contract.md` and the current
  [`docs/CEO_SPEC_AUDIT_2026-10-19.md`](docs/CEO_SPEC_AUDIT_2026-10-19.md).
  `docs/GOAL_COMPLETION_MATRIX.md` is a historical archive, not current status.
- Prefer durable records, evidence trails, timestamps, and explicit state
  transitions over derived-only UI state.

## 3. Frontend Feature Development

Use when editing `changepreneurship-enhanced/src`.

- Use Context7 for React 19, Vite 6, Tailwind CSS 4, Radix UI, lucide-react,
  React Router, charting, and form-library API details.
- Follow existing React, Vite, Tailwind, Radix UI, and lucide-react patterns.
- Put shared behavior in hooks, contexts, or `src/lib/` only when reuse is real.
- Keep API calls in `src/services/api.js` or a matching local service module.
- Use `ApiService` response shapes consistently: `{ success, data, error }`.
- Handle loading, empty, error, unauthorized, consent-required, and
  insufficient-credit states.
- Keep operational screens dense, calm, and readable. Avoid marketing-style
  hero sections inside app workflows.
- Verify with `pnpm run lint`, `pnpm run test`, or `pnpm run build` depending
  on risk.

## 4. Backend API Development

Use when editing `changepreneurship-backend/src/routes`,
`src/services`, or `src/models`.

- Use Context7 or official docs for Flask 3, SQLAlchemy 2, Alembic, Redis,
  Stripe, pytest, OpenAI, Groq, and HTTP client API details.
- Keep route functions thin. Put reusable business behavior in services.
- Validate request JSON and return predictable error payloads.
- Enforce authentication and ownership before returning or mutating data.
- Use `/api/v1` for canonical new product endpoints unless existing code
  clearly uses a legacy route.
- Keep legacy endpoints backward-compatible when frontend code still calls them.
- Add or update focused pytest coverage for route behavior, service rules, and
  failure paths.

## 5. Database And Migrations

Use when models or persisted state changes.

- Update SQLAlchemy models and generate an Alembic migration.
- Keep migrations reversible where practical and safe for existing data.
- Do not assume SQLite-only behavior; the stack is PostgreSQL-ready.
- Consider indexes for ownership, lookup, phase, status, and timestamp queries.
- Test migrations with `flask db upgrade` or the repository migration helper
  when the task touches schema.

## 6. Auth, Privacy, And Consent

Use for login, registration, sessions, account settings, privacy export/delete,
  consent, external connections, or user data boundaries.

- Keep session handling centralized in backend auth utilities and frontend
  `AuthContext`/`ApiService`.
- Do not store auth tokens or user profile data in localStorage.
- Require authentication for privacy export/delete and sensitive account reads.
- Preserve explicit confirmation text for destructive privacy actions.
- Surface consent-gate failures to the UI instead of swallowing them as generic
  errors.
- Add tests for cross-user access rejection.

## 7. AI, LLM, And Billing

Use for recommendations, AI insights, provider status, usage metering, credits,
Stripe, or cost reporting.

- Check credit balance and configured provider prices before live metered work.
- Never invent provider success, usage receipts, token counts, or costs.
- Prefer deterministic/mock provider paths in tests.
- Log audit evidence without committing runtime logs.
- Keep Stripe flows hosted and webhook-driven; verify signatures.
- Return clear insufficient-credit and provider-unavailable states to frontend.
- Verify provider SDK behavior against official docs, not memory, before
  changing request/response schemas, tool calls, pricing logic, or retries.

## 8. Quality, Testing, And Debugging

Use whenever behavior changes.

- Start with the narrowest relevant test, then broaden if the touched code is
  shared.
- Backend default: `python -m pytest tests -q`.
- Frontend default: `pnpm run lint`, `pnpm run test`, and `pnpm run build` for
  user-facing changes.
- E2E default: Playwright smoke tests only after a non-production seeded stack
  is running.
- When a test cannot run locally, document the blocker and the closest completed
  check.
- Add regression tests for production safety gates, auth boundaries, billing
  rules, provider failures, and data-contract changes.

## 9. Infrastructure And Release

Use for Docker, Caddy, CI, environment templates, deployment, launch readiness,
  and runbooks.

- Keep `.env.example`, `.env.docker.example`, Docker Compose, and docs aligned
  when env vars change.
- Production requires real secrets, explicit CORS origins, database/Redis
  passwords, backups, TLS/DNS checks, monitoring, and privacy/legal review.
- Do not treat README demo URLs as production evidence.
- Prefer `docs/LIVE_LAUNCH_RUNBOOK.md` and `docs/OPERATOR_RUNBOOK.md` for
  release procedures.
- Validate container healthchecks and migration startup behavior when deployment
  files change.

## 10. Documentation

Use when behavior, setup, commands, env vars, or acceptance criteria change.

- Keep docs factual and dated when documenting verification evidence.
- Update the nearest relevant doc rather than adding duplicate guidance.
- Document remaining risks explicitly.
- Keep developer-facing docs in English to match the current repository style.
