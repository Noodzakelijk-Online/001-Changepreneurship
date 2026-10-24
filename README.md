<div align="center">

# Changepreneurship

### Venture-building simplified.

**Turn a venture idea into clearer decisions, useful evidence, and practical next steps—without making founders learn every framework behind the scenes.**

[![CI](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/workflows/ci.yml/badge.svg)](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/workflows/ci.yml)

</div>

---

## Keep the bigger picture in view

Founders should be able to focus on building a coherent venture—not on learning
and stitching together dozens of business frameworks. Changepreneurship keeps
the experience centred on three practical questions:

> **What decision matters now? What evidence would help? What should happen next?**

```mermaid
flowchart LR
    F[Founder context] --> B[Changepreneurship Brain]
    B --> D[Clear decisions]
    B --> E[Evidence to gather]
    B --> N[Practical next steps]
    D --> V[Connected venture record]
    E --> V
    N --> V
```

The Brain connects venture context, related components, assumptions, evidence,
and open questions in the background. Frameworks inform its reasoning; founders
do not need to study or assemble those frameworks themselves.

## A guided journey from idea to evidence

The seven-part journey gives founders a route through the work. It is designed
to keep decisions connected as assumptions and circumstances change—not to
treat questionnaire completion as proof of readiness.

| Journey stage | Founder focus | Intended outcome |
| --- | --- | --- |
| **1. Self-discovery** | Founder motivations, context, and capacity | A grounded view of the founder's starting point |
| **2. Idea discovery** | Turn founder insights into concrete opportunities | A venture idea worth investigating |
| **3. Market research** | Validate assumptions and understand competitive dynamics | Evidence about customers, alternatives, and demand |
| **4. Business pillars** | Define connected foundations for strategic planning | A more coherent venture model |
| **5. Product concept testing** | Gather real customer feedback on concepts | Useful learning before committing further |
| **6. Business development** | Make strategic decisions and plan resources | Responsible, actionable next steps |
| **7. Business prototype testing** | Test the model in real market conditions | A clearer basis to continue, adapt, pause, or scale |

## The Venture Brain, kept in the background

The Brain connects **44 persisted venture components** with relevant context,
assumptions, evidence, dependencies, and unresolved questions. Founders can
focus on their venture and the decisions in front of them instead of navigating
the underlying framework mechanics.

The product also includes evidence and action tracking, workspace roles and
review queues, privacy and consent settings, and optional metered AI insights.
The public landing page supports English and Dutch.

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
[technical audit](docs/TECHNICAL_AUDIT.md) and
[live-launch runbook](docs/LIVE_LAUNCH_RUNBOOK.md) for dated evidence and
remaining gates.

## Run locally with Docker Compose

Prerequisites: Docker with Compose, sufficient capacity for PostgreSQL, Redis,
ClamAV, the API and workers, frontend, and Caddy; plus available ports described
in the [deployment guide](docs/LIVE_LAUNCH_RUNBOOK.md).

```powershell
git clone https://github.com/Noodzakelijk-Online/001-Changepreneurship.git
Set-Location 001-Changepreneurship
Copy-Item .env.example .env
# Replace every placeholder in .env. Never commit it.
docker compose -f docker-compose.yml up -d --build
docker compose -f docker-compose.yml ps
```

The stack exposes Caddy on ports 80/443, the frontend at
`http://127.0.0.1:3000`, and the API at `http://127.0.0.1:5000`. PostgreSQL,
Redis, and ClamAV are kept on the internal network except for documented
loopback development ports. Production settings fail closed on missing or
placeholder secrets and unsafe test configuration. Do not use real founder data
until the operational and privacy gates are complete.

This checkout uses PostgreSQL 18.6. Existing PostgreSQL 16 data cannot be
opened directly by PostgreSQL 18; follow the [PostgreSQL 16 to 18 migration
guide](docs/POSTGRESQL_16_TO_18.md) before switching images. The migration
preserves the original volume and blocks application startup until the restore
has been verified.

<details>
<summary>For contributors: architecture, tests, and operations</summary>

### Architecture

| Layer | Implementation |
| --- | --- |
| Frontend | React 19, Vite 8, Tailwind CSS 4, Radix UI, React Router; nginx serves the built SPA |
| API | Flask 3, SQLAlchemy 2, Alembic; authenticated, owner-scoped routes |
| Data and jobs | PostgreSQL 18.6, Redis 8, action-queue and notification-reminder workers |
| Edge and uploads | Caddy routes API traffic; production uploads require a healthy ClamAV scanner |
| Verification | Pytest, `node:test`, ESLint, Vite build, Playwright, Compose/PostgreSQL drills, GitHub Actions |

Flask is API-only (`static_folder=None`). The frontend container owns the SPA
assets; do not copy its `dist/` directory into the backend.

### Focused development checks

Plain in-memory SQLite URLs are supported for isolated development/tests;
production still requires PostgreSQL. Connection recycling is disabled only
for those memory databases, not file/PostgreSQL databases. See the
[scoped startup verification and limits](docs/verification/2026-10-23-sqlite-memory-startup.md).

Backend (Python 3.15):

```powershell
Set-Location changepreneurship-backend
python -m pip install --upgrade pip==26.2.1 -c constraints-py315.txt
python -m pip install -r requirements.txt -r requirements-test.txt -c constraints-py315.txt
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
- [Billing boundary](docs/BILLING_BOUNDARY.md) ·
  [Requirements traceability](docs/REQUIREMENTS_TRACEABILITY.md) ·
  [Task graph](docs/TASK_GRAPH.md)

</details>

