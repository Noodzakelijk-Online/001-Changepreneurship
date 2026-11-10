# Changepreneurship Agent & Developer Guide

This repository is a full-stack entrepreneurship assessment, Venture Brain, and
Startup Formation platform with a React 19 / Vite 8 frontend and a Flask 3 /
SQLAlchemy 2 backend. Agents and contributors working here must optimize for
production safety, founder data privacy, strict owner-scoped authorization, and
verified changes.

## Repository Map

- `changepreneurship-enhanced/` — React 19, Vite 8, Tailwind CSS 4, Radix UI,
  `lucide-react`, bilingual (`en`/`nl`) UI, and frontend tests with `node --test`.
  - Key founder surfaces:
    - `/venture-cockpit` (`VentureCockpitPage.jsx`) — Connected venture brain overview.
    - `/startup-blueprint` (`StartupBlueprintPage.jsx`) — 6-audience blueprint exporter & 8-pillar launch readiness checklist.
    - `/startup-toolkit` (`StartupToolkitPage.jsx`) — Legal entity & KvK selector, 4-year vesting equity calculator, runway/unit economics simulator, and VOS contacts/tasks.
    - `/va-dashboard` (`VADashboardPage.jsx`) — Autonomous VA self-check, self-heal, and self-improve diagnostics across the 4-pillar scanner/profiler/AI catalog.
- `changepreneurship-backend/` — Flask 3 API, SQLAlchemy 2 models, Alembic
  migrations, Redis caching, Stripe Checkout & webhook billing, LLM provider
  routing, and domain engines (`startup_blueprint_engine.py`,
  `venture_toolkit_engine.py`, `system_self_healer.py`).
  - Canonical contracts:
    - `changepreneurship-backend/canonical_state_contract.md`
    - `changepreneurship-backend/PHASE_GATE_MATRIX.md`
- `playwright/` — End-to-end browser acceptance and guard tests.
- `docs/` — Canonical operational runbooks, release verification guides,
  requirements traceability, compliance reviews, and `API_RETENTION_MANIFEST.json`.
- `docker-compose.yml` — Local and deployment stack with backend, frontend,
  PostgreSQL 18.6, Redis 8, ClamAV, Caddy, and optional Playwright profile.

## Core Working Rules

1. **Read Before Editing**:
   - Inspect `README.md`, `changepreneurship-backend/canonical_state_contract.md`,
     `changepreneurship-backend/PHASE_GATE_MATRIX.md`, and the target module's tests.
2. **Preserve Strict API & Governance Guards**:
   - Every `/api/*` and `/api/v1/*` route must enforce authentication (`verify_session_token()`), except explicitly allowlisted public auth/webhook/health endpoints in `tests/test_phase009_route_error_contract.py`.
   - Every registered backend route must either have an active caller in `changepreneurship-enhanced/src` or be documented in `docs/API_RETENTION_MANIFEST.json` (`tests/test_api_usage_audit.py`). Never re-register retired endpoints listed in `RETIRED_ENDPOINTS`.
   - Never expose raw exception text (`str(e)`) in 4xx/5xx JSON responses; return sanitized error messages.
3. **High-Risk Areas**:
   - Treat authentication, session tokens (`sessionStorage` only—never `localStorage`), privacy/consent, Stripe billing (`provider cost × 2.5`), metered AI calls, and database migrations as security-critical.
   - Never commit `.env`, secrets, local SQLite/Postgres data, runtime logs, or customer data.
   - Never enable `ENABLE_TEST_HELPERS=true` in production (`FLASK_ENV=production` fails closed).
   - Keep internal academic framework labels out of founder-facing copy.

## Verification Commands

Use the smallest verification command that covers your change, and run full
suites before release:

```powershell
# Backend unit & contract tests
Set-Location changepreneurship-backend
$env:FLASK_SKIP_DOTENV = "1"
python -m pytest tests -q

# Frontend unit tests, ESLint, and production build
Set-Location changepreneurship-enhanced
pnpm run lint
pnpm run test
pnpm run build

# End-to-end Playwright suite (against isolated E2E stack)
.\run-e2e.ps1 -Suite all
```

## Definition of Done

- Implementation is scoped, owner-authorized, and free of raw error leakage.
- Frontend (`pnpm run test`, `pnpm run lint`) and backend (`pytest`) checks pass.
- Documentation remains consolidated in `README.md`, `AGENTS.md`, and the
  canonical runbooks in `docs/` without introducing redundant markdown sprawl.
