# Changepreneurship

<div align="center">

### Venture-building simplified.

**A guided workspace for turning a venture idea into clearer decisions, useful evidence, and practical next steps.**

[![CI](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/workflows/ci.yml/badge.svg)](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/workflows/ci.yml)

</div>

Changepreneurship helps founders keep the bigger picture in view while the
Venture Brain connects their venture context, evidence, open questions, and
related components in the background. Business frameworks inform the Brain;
founders are not asked to study or assemble them.

> **What decision matters now? What evidence would help? What is a sensible next step?**

```mermaid
flowchart LR
    F[Founder context] --> B[Venture Brain]
    B --> D[Decision and open questions]
    B --> E[Evidence to gather]
    B --> N[Next step]
    D --> V[Connected venture record]
    E --> V
    N --> V
```

## A guided venture journey

The seven-part assessment gives founders a route through the work. Answers can
be revisited as assumptions and circumstances change.

| Stage | Focus |
| --- | --- |
| 1. Self-discovery | Your goals, context, and capacity |
| 2. Idea discovery | The problem, people affected, and possible value |
| 3. Market research | Customers, alternatives, demand, and external context |
| 4. Business pillars | The connected parts needed to build and operate the venture |
| 5. Concept testing | What to test before committing further time or money |
| 6. Business development | Decisions, evidence, resources, and responsible next steps |
| 7. Prototype testing | What has been learned from a real-world test |

The application also provides persistent venture components, evidence and
action tracking, workspace roles and review queues, privacy/consent settings,
and optional metered AI insights. The public landing page supports English and
Dutch.

## What the Brain does—and does not do

- Connects related venture components, declared assumptions, evidence, and
  unresolved questions so the founder can focus on decisions rather than
  framework mechanics.
- Keeps plans separate from reported observations. A completed form is not
  proof that a venture is ready, and a queued action is not proof it was
  delivered.
- Keeps scenario calculations separate from actual revenue, cash received,
  accounting treatment, and customer demand.
- Routes legal, safety, rights, and specialist questions for accountable human
  review; it does not determine legal applicability, certify compliance, or
  replace qualified advice.
- Preserves founder control. AI output is advisory, not evidence or approval.

## Current scope and readiness

The repository contains **44 persisted venture components** and **44
component-specific evaluation paths**. The internal knowledge layer documents
**230 concepts across 250 of 2,454 indexed rows**; **2,204 rows remain
index-only**. Coverage is intentionally incomplete and is not a claim of full
framework implementation or verified venture outcomes.

This is an advanced **local software candidate**, not a production-certified
service. Local tests and builds do not establish hosted CI, a live provider,
real payments, PostgreSQL acceptance, deployment, or user outcomes. See the
[release plan](docs/PRODUCT_RELEASE_PLAN.md) and
[architecture completion audit](docs/VENTURE_ARCHITECTURE_GOAL_AUDIT.md) for
dated evidence and remaining gates.

## Run locally with Docker Compose

Prerequisites: Docker with Compose, sufficient capacity for PostgreSQL, Redis,
ClamAV, the API and workers, frontend, and Caddy; plus available ports described
in the [deployment guide](docs/LIVE_LAUNCH_RUNBOOK.md).

```powershell
git clone https://github.com/Noodzakelijk-Online/001-Changepreneurship.git
Set-Location 001-Changepreneurship
Copy-Item .env.example .env
# Replace every placeholder in .env. Never commit it.
# For a genuinely fresh local database, start PostgreSQL first and confirm the
# empty target explicitly. Existing installs must use the PG16-to-18 runbook.
docker compose -f docker-compose.yml up -d postgres
docker compose -f docker-compose.yml exec -T -u postgres postgres sh -ec 'touch "$PGDATA/.changepreneurship-postgres18-ready"'
docker compose -f docker-compose.yml up -d --build
docker compose -f docker-compose.yml ps
```

The readiness marker keeps the application stopped until a restored or
deliberately fresh PostgreSQL 18.6 database has been verified. For an existing
PostgreSQL 16 volume, follow [the data migration runbook](docs/POSTGRESQL_16_TO_18_MIGRATION.md)
before creating the marker. The old volume remains available for rollback.

The stack exposes Caddy on ports 80/443, the frontend at
`http://127.0.0.1:3000`, and the API at `http://127.0.0.1:5000`. PostgreSQL,
Redis, and ClamAV are kept on the internal network except for documented
loopback development ports. Production settings fail closed on missing or
placeholder secrets and unsafe test configuration. Do not use real founder data
until the operational and privacy gates are complete.

<details>
<summary>For contributors: architecture, tests, and operations</summary>

### Architecture

| Layer | Implementation |
| --- | --- |
| Frontend | React 19, Vite 6, Tailwind CSS 4, Radix UI, React Router; nginx serves the built SPA |
| API | Flask 3, SQLAlchemy 2, Alembic; authenticated, owner-scoped routes |
| Data and jobs | PostgreSQL 18.6, Redis 8, action-queue and notification-reminder workers |
| Edge and uploads | Caddy routes API traffic; production uploads require a healthy ClamAV scanner |
| Verification | Pytest, `node:test`, ESLint, Vite build, Playwright, Compose/PostgreSQL drills, GitHub Actions |

Flask is API-only (`static_folder=None`). The frontend container owns the SPA
assets; do not copy its `dist/` directory into the backend.

### Focused development checks

Backend (Python 3.12):

```powershell
Set-Location changepreneurship-backend
python -m pip install -r requirements.txt -r requirements-test.txt -c constraints-py312.txt
$env:FLASK_SKIP_DOTENV = "1"
python -m pytest tests -q
```

Frontend (Node.js 26 and the pinned pnpm version):

```powershell
Set-Location changepreneurship-enhanced
corepack enable
pnpm install --frozen-lockfile
pnpm run test
pnpm run lint
pnpm run build
```

Isolated browser suites:

```powershell
.\run-e2e.ps1 -Suite all
```

Run from the repository root. Use the isolated E2E setup; do not point test
services at a normal or production database. See
[acceptance tests](docs/ACCEPTANCE_TESTS.md).

### Data, billing, and release boundaries

- Assessment and venture state are persistent and owner-scoped. Authentication
  uses the established session-storage flow.
- Optional AI insights require current consent, configured provider pricing,
  available prepaid credit, and rate-limit capacity. Provider failure is a
  truthful no-result/fallback, not fabricated success.
- The platform's usage tariff is attributable provider cost × 2.5. It is not a
  founder's venture price. Optional credit replenishment uses Stripe-hosted
  one-time Checkout and signed, idempotent webhooks.
- A queued external action remains pending until delivery is evidenced. Live
  integrations, payment reconciliation, production migrations, and operator
  acceptance are separate release gates.
- Run `python migrate_upgrade.py` for the supported migration bootstrap. Do not
  run raw `flask db upgrade` against an empty database; follow the
  [operator runbook](docs/OPERATOR_RUNBOOK.md) and rehearse recovery against an
  isolated PostgreSQL instance.

### Repository map and further reading

```text
changepreneurship-backend/   Flask API, domain services, models, migrations, tests
changepreneurship-enhanced/  React application and frontend tests
playwright/                 Isolated browser and end-to-end acceptance
docs/                       Product boundaries, operations, security, and evidence
compliance/                 Dependency and licensing policy
```

- [Security](docs/SECURITY.md) · [Threat model](docs/THREAT_MODEL.md) ·
  [Privacy assessment](docs/PRIVACY_IMPACT_ASSESSMENT.md)
- [Operator runbook](docs/OPERATOR_RUNBOOK.md) ·
  [Launch runbook](docs/LIVE_LAUNCH_RUNBOOK.md) ·
  [Language support](docs/LANGUAGE_SUPPORT.md)
- [Economic-model boundary](docs/VENTURE_ECONOMIC_MODEL.md) ·
  [Requirements traceability](docs/REQUIREMENTS_TRACEABILITY.md) ·
  [Task graph](docs/TASK_GRAPH.md)

</details>

