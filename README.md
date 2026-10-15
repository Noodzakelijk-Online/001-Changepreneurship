# Changepreneurship

Changepreneurship is a full-stack entrepreneurship assessment and operating
platform. Founders can complete a seven-part assessment, persist and revisit
their work, maintain venture evidence and actions, collaborate through
workspace roles/review queues, manage privacy/consent, and request optional
metered AI insights.

Production readiness is evidence-based. Source presence is not a deployment,
provider, payment, or user-success claim; use the current phase matrix and
verification ledger linked below.

## Architecture

| Area | Current implementation |
| --- | --- |
| Frontend | React 19, Vite 6, Tailwind CSS 4, Radix primitives, React Router; production image serves the built SPA through nginx |
| API | Flask 3, SQLAlchemy 2, Alembic, authenticated owner-scoped routes, explicit public endpoint allowlist, safe error contracts |
| Data | PostgreSQL 18.6 in the canonical stack; Redis 7 for cache, rate-limit, and queue coordination; SQLite is a development/test fallback only |
| Upload safety | Bounded in-memory PDF/TXT processing; production requires a healthy ClamAV scanner and fails closed |
| Background work | Separate action-queue and notification-reminder worker processes |
| External actions | Human approval where required, queue-only live execution, leases/retries/idempotency/receipts, signed sandbox callbacks, and operator safety stops |
| Edge | Caddy proxies `/api/*` to Flask and all other traffic to the independent frontend container |
| Verification | Pytest, node:test, ESLint, Vite build, Playwright, Docker Compose, PostgreSQL drills, and GitHub Actions |

Flask is API-only (`static_folder=None`). Do not copy the frontend `dist/`
directory into `changepreneurship-backend/src/static/`; the frontend image owns
SPA assets and nginx fallback routing.

## Product Boundaries

- There is no client-side authentication bypass. Fixture, seed, sandbox, and
  mock-provider behavior requires explicit non-production test helpers.
- Assessment and venture state are backend-persistent and owner-scoped.
  Authentication tokens use the established session-storage flow.
- Provider-backed insights require current consent, configured prices,
  available prepaid credit, and rate-limit capacity. Provider failure returns a
  truthful no-result/fallback state and settles/refunds credit safely.
- Core founder workflows are not subscription-gated. Optional credit
  replenishment uses Stripe-hosted one-time Checkout and signed, validated,
  idempotent webhooks.
- An accepted/queued action is pending work, not proof of external delivery.
- The application offers English and Dutch on catalogue-backed surfaces. See
  [`docs/LANGUAGE_SUPPORT.md`](docs/LANGUAGE_SUPPORT.md) for the exact
  localization scope.

## Docker Quick Start

Prerequisites:

- Docker Desktop or Docker Engine with Compose
- enough local capacity for PostgreSQL, Redis, ClamAV, backend/workers,
  frontend, and Caddy
- ports 80/443 plus the documented loopback development ports available

```powershell
git clone https://github.com/Noodzakelijk-Online/001-Changepreneurship.git
Set-Location 001-Changepreneurship

# Create your ignored local configuration from the tracked example and replace
# every placeholder. Never commit the resulting file.
Copy-Item .env.example .env

# Pin the canonical file so a local override cannot silently change the stack.
docker compose -f docker-compose.yml up -d --build
docker compose -f docker-compose.yml ps
docker compose -f docker-compose.yml logs -f
```

The default stack exposes:

- Caddy on ports 80/443 at `CADDY_SITE_ADDRESS`
- frontend directly on `http://127.0.0.1:3000` for local inspection
- backend directly on `http://127.0.0.1:5000`
- PostgreSQL on `127.0.0.1:5432`
- Redis and ClamAV only on the internal network

Production validation rejects placeholder/missing secrets, non-PostgreSQL
database configuration, disabled malware scanning, unsafe test helpers/mocks,
and other permissive settings. Read
[`docs/LIVE_LAUNCH_RUNBOOK.md`](docs/LIVE_LAUNCH_RUNBOOK.md) before using real
founder data.

Useful commands:

```powershell
docker compose -f docker-compose.yml logs -f backend action-worker notification-reminder-worker
docker compose -f docker-compose.yml restart backend
docker compose -f docker-compose.yml exec backend python migrate_upgrade.py
docker compose -f docker-compose.yml down
```

Seed scripts are non-production fixtures. They require
`ENABLE_TEST_HELPERS=true` and must never be enabled against a production
database.

## Local Development

Use the smallest command that covers a change.

Backend:

```powershell
Set-Location changepreneurship-backend
# Use Python 3.12. Test tooling is separate from the production image.
python -m pip install --upgrade pip==26.1.2 -c constraints-py312.txt
python -m pip install -r requirements.txt -r requirements-test.txt -c constraints-py312.txt
$env:FLASK_SKIP_DOTENV = "1"
python -m pytest tests -q
```

Frontend:

```powershell
Set-Location changepreneurship-enhanced
corepack enable
pnpm install --frozen-lockfile
pnpm run test
pnpm run lint
pnpm run build
```

The frontend API client defaults to the same-origin `/api` proxy. Use
`VITE_API_BASE_URL` only when a development topology requires a different
backend; do not edit a hard-coded source URL for deployment.

For a non-container backend start, configure the required process environment,
run `python migrate_upgrade.py`, then launch `gunicorn`/Flask through the
documented entry point `src.main:app`. The Docker image performs migration
bootstrap before Gunicorn starts.

## Database And Migrations

- Add schema changes through Alembic migrations.
- Keep the migration graph single-headed.
- Import all mapped models before fresh-schema bootstrap/stamping.
- Rehearse upgrade, downgrade, and re-upgrade against an isolated PostgreSQL
  database before release.
- Use the guarded backup/restore and retention procedures in
  [`docs/OPERATOR_RUNBOOK.md`](docs/OPERATOR_RUNBOOK.md).

The supported production contract is explicit:

- `python migrate_upgrade.py` bootstraps a truly empty application schema from
  current model metadata, installs PostgreSQL-only bootstrap DDL, and stamps the
  single head in the same transaction.
- In-place upgrades are supported from the reviewed
  `workspace_action_review_queue` revision and every descendant through the
  current head.
- A non-empty unversioned schema, an older stamped revision, unknown revision
  metadata, or revision metadata without an application schema fails closed.
  Restore a verified backup and prepare an operator-reviewed baseline migration;
  never infer or stamp a legacy revision.

Do not run raw `flask db upgrade` against an empty database. The historical
chain contains an incomplete legacy branch and is not a fresh-schema bootstrap
contract.

```powershell
Set-Location changepreneurship-backend
$env:FLASK_SKIP_DOTENV = "1"
flask --app src.main db heads
python migrate_upgrade.py
```

## End-to-End Verification

`run-e2e.ps1` creates an isolated Compose project with disposable test
credentials and separate database/cache volumes. Browser artifacts stay under
ignored `graphify-out/`.

```powershell
.\run-e2e.ps1 -Suite all
.\run-e2e.ps1 -Suite compat
```

Do not run the one-shot Playwright service against the normal application
database and do not move reports/screenshots into watched source or planning
paths.

## Main User Routes

- `/dashboard`
- `/assessment` and `/assessment/:slug`
- `/venture-profile`
- `/strategy-engine`
- `/venture-builder`
- `/action-center`
- `/evidence-ledger`
- `/assumptions`
- `/ai-insights`
- `/notifications`
- `/workspaces`
- `/account-settings`
- `/consent-settings`
- `/help`

All application routes except login/registration, health/readiness,
preflight, and explicitly signed callback/webhook endpoints require the
intended authentication boundary.

## Repository Map

```text
.
├── changepreneurship-backend/
│   ├── migrations/                 # Alembic revisions
│   ├── src/
│   │   ├── main.py                 # API application and CLI commands
│   │   ├── models/                 # SQLAlchemy models
│   │   ├── routes/                 # Flask blueprints
│   │   ├── services/               # Domain, worker, privacy, billing, AI logic
│   │   └── utils/                  # Auth, configuration, error, queue safety
│   ├── tests/                      # Backend regression suite
│   └── Dockerfile
├── changepreneurship-enhanced/
│   ├── src/                        # React application
│   ├── dist/                       # Tracked release build output
│   ├── nginx.conf                  # SPA/static serving
│   └── Dockerfile
├── playwright/                     # Isolated E2E and compatibility suites
├── compliance/                     # Dependency/license policy
├── scripts/                        # Compliance and operational helpers
├── docs/                           # Security, privacy, operations, evidence
├── docker-compose.yml              # Canonical stack and isolated E2E profile
├── Caddyfile
└── run-e2e.ps1
```

## Security And Operations

- Never commit secrets, local databases, founder data, logs, uploads, support
  bundles, or browser reports.
- Never enable `ENABLE_TEST_HELPERS=true` in production.
- Keep external credentials in a protected deployment store.
- Use hosted Stripe Checkout and signed webhooks only.
- Treat provider output as untrusted advisory content.
- Use the operator safety stop before risky provider/action/payment recovery.
- Create support bundles only with explicit consent and an absolute directory
  outside the repository.

Start with:

- [`docs/SECURITY.md`](docs/SECURITY.md)
- [`docs/THREAT_MODEL.md`](docs/THREAT_MODEL.md)
- [`docs/PRIVACY_IMPACT_ASSESSMENT.md`](docs/PRIVACY_IMPACT_ASSESSMENT.md)
- [`docs/OPERATOR_RUNBOOK.md`](docs/OPERATOR_RUNBOOK.md)
- [`docs/ACCEPTANCE_TESTS.md`](docs/ACCEPTANCE_TESTS.md)

## Completion Evidence

- [`docs/GOAL_COMPLETION_MATRIX.md`](docs/GOAL_COMPLETION_MATRIX.md) — one row
  for every PDF phase using the PDF status vocabulary
- [`.planning/phases/116-reliability-closeout/116-VERIFICATION.md`](.planning/phases/116-reliability-closeout/116-VERIFICATION.md)
  — exact-candidate gate ledger and current verdict
- [`docs/REQUIREMENTS_TRACEABILITY.md`](docs/REQUIREMENTS_TRACEABILITY.md) —
  requirement-to-source/test/evidence mapping
- [`docs/TASK_GRAPH.md`](docs/TASK_GRAPH.md) — product and closeout dependency
  graph

The real LLM/provider connection, real deployed external-environment proof,
independent non-technical-user result, and real Stripe event are explicit scope
exceptions for the current goal. They remain unclaimed.
