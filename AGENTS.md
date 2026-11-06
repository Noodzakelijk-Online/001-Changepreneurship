# Changepreneurship Agent Guide

This repository is a full-stack entrepreneurship assessment platform with a
React/Vite frontend and a Flask/SQLAlchemy backend. Agents working here should
optimize for production safety, founder data privacy, and small verified
changes.

## Primary Agents

- Codex reads this file automatically. Project-scoped Codex agent definitions
  live in `.codex/agents/`.
- Claude Code reads `CLAUDE.md`, which imports this file with `@AGENTS.md`.
  Claude-specific rules, skills, and subagents live under `.claude/`.
- Keep this file concise. Put detailed procedures in `SKILLS.md`,
  `.claude/skills/`, `.claude/rules/`, or `docs/AI_DEVELOPER_BEST_PRACTICES.md`.

## Repository Map

- `changepreneurship-enhanced/` - React 19, Vite, Tailwind CSS, Radix UI,
  lucide-react, frontend tests with `node --test`.
- `changepreneurship-backend/` - Flask 3 API, SQLAlchemy models, Alembic
  migrations, Redis caching, Stripe billing, LLM provider integrations.
- `playwright/` - end-to-end smoke tests for the running application.
- `docs/` - acceptance criteria, launch runbooks, audits, security notes, and
  phase-gate evidence.
- `docker-compose.yml` - local and deployment-oriented stack with backend,
  frontend, Postgres, Redis, Caddy, and optional Playwright profile.

## Context7 And Current Docs

- Use Context7 for library/framework/API questions, setup steps, code examples,
  and version-sensitive implementation details.
- Prefer explicit library IDs when known, such as `/facebook/react`,
  `/vitejs/vite`, `/tailwindlabs/tailwindcss`, `/radix-ui/primitives`,
  `/pallets/flask`, `/sqlalchemy/sqlalchemy`, and `/pytest-dev/pytest`.
- Mention exact versions when behavior may differ. This repo currently uses
  React 19, Vite 8, Tailwind CSS 4, Flask 3, SQLAlchemy 2, Redis, Stripe, and
  multiple LLM providers.
- Use official provider docs directly for OpenAI, Anthropic, Stripe, and
  security-sensitive behavior.
- If Context7 is unavailable, say so and use official documentation with links
  before coding against uncertain APIs.

## Default Working Rules

- On resuming Changepreneurship work, read `docs/PRODUCT_RELEASE_PLAN.md`,
  especially its recovered-instruction register dated 2026-09-13. Robert has
  reaffirmed those recovered user messages as project requirements, not merely
  historical chat. Preserve their remaining scope; verify recorded completion
  before repeating work. The register links the detailed evidence and private
  original messages. It does not authorize replaying deletions, permission
  changes, publication, paid calls, or other already-completed external actions.
- Read the relevant code and docs before editing. Start with `README.md`,
  `docs/ACCEPTANCE_TESTS.md`, `docs/SECURITY.md`, and the touched module.
- Preserve user work. Do not revert unrelated local changes, especially in
  generated `dist/` assets.
- Keep changes focused. Avoid broad refactors unless the task explicitly needs
  them.
- Prefer existing project patterns over new abstractions.
- Treat production, auth, privacy, billing, AI provider calls, and assessment
  persistence as high-risk areas.
- Never commit secrets, `.env`, local databases, runtime logs, uploads,
  Playwright reports, provider keys, or customer data.
- Do not enable `ENABLE_TEST_HELPERS=true` in production. This app is designed
  to fail startup when test helpers are enabled with `FLASK_ENV=production`.
- Keep framework names and private routing logic out of founder-facing
  responses when working on Venture Brain or Builder features.
- For complex, ambiguous, cross-stack, auth, billing, AI, privacy, or migration
  work: explore first, make a plan, then implement.
- For small obvious fixes: implement directly, then verify.
- Use subagents/read-only specialists for documentation lookup, broad codebase
  exploration, security review, and final QA when the task is large enough to
  justify separate context.

## Frontend Rules

- Use React function components and existing hooks/contexts.
- Prefer existing UI primitives from `src/components/ui/` and icons from
  `lucide-react`.
- Use `src/services/api.js` for backend calls unless a touched area already has
  a more specific service.
- Keep auth tokens in the established session-storage flow; do not reintroduce
  localStorage token persistence.
- Preserve responsive behavior and check dense dashboard pages on mobile and
  desktop.
- Avoid card-in-card layouts and decorative-only gradients. Operational pages
  should stay scan-friendly and work-focused.

## Backend Rules

- Register new API behavior through blueprints in `src/main.py` following the
  existing `/api` and `/api/v1` conventions.
- Keep business logic in `src/services/`; routes should validate, authorize,
  call services, and format responses.
- Use SQLAlchemy models from `src/models/` and Alembic migrations for schema
  changes.
- Maintain authorization boundaries: users may read and mutate only their own
  resources unless an admin route explicitly says otherwise.
- Metered AI work must check configured provider prices and credit balance
  before incurring cost. Do not create fake production success on provider
  failure.
- Stripe work must use hosted Checkout and signed webhooks only.

## Commands

Use the smallest verification command that covers the change.

```powershell
# Backend
cd changepreneurship-backend
python -m pytest tests -q
python -m pytest tests/test_auth.py -q

# Frontend
cd changepreneurship-enhanced
pnpm run lint
pnpm run test
pnpm run build

# E2E, after a non-production seeded stack is running
cd playwright
npm test -- --grep @smoke

# Docker stack
docker-compose up -d
docker-compose ps
docker-compose logs -f
```

## Definition Of Done

- The implementation is scoped to the requested behavior.
- Tests or checks were run, or the reason they were not run is documented.
- Security, privacy, billing, and provider-failure behavior were considered.
- Docs or examples were updated when behavior changed.
- Generated files were updated only when the task explicitly required them.
- The final response includes changed files, verification evidence, and known
  residual risk.

## Efficient context and local tools

- Search filenames first (`rg --files`), then use targeted `rg -n` and bounded
  excerpts. Read whole files only when needed for correctness. Exclude generated
  bundles, dependency trees, lockfiles, databases and logs unless directly relevant.
- Bound potentially large tool output (normally 2,000–4,000 tokens). For builds
  and tests, capture full output to a temporary log, preserve the command's exit
  status, and inspect the summary plus relevant failures. Never pipe a running
  validation into `head`; truncation is not evidence that a check passed.
- Prefer RTK for supported human-readable command output: `rtk git status`,
  `rtk git diff`, `rtk git log`, and supported test/lint commands. Use raw commands
  for machine parsing, exact counts, full diffs and any missing diagnostic detail.
  Check `rtk <command> --help` if uncertain; do not blindly prefix all commands.
- Use Serena for symbol lookup, references and focused code edits when it saves
  exploration. Activate the actual repository by absolute path and read Serena's
  initial instructions before using its tools. In a multi-repository workspace,
  switch projects explicitly. Use ordinary text tools for Markdown and small edits.
- Run the smallest meaningful checks after changes; run broader suites when the
  affected behavior or repository requirements justify them. Preserve required
  security, release and acceptance gates. Do not skip validation to save tokens.
- Keep task handoffs short: goal, relevant paths, constraints, result and remaining
  work. Avoid repeated broad exploration and repeated unchanged checks.

@RTK.md
