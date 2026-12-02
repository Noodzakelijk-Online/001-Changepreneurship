<div align="center">

# Changepreneurship

### Venture-building simplified.

**Turn a venture idea into clearer decisions, useful evidence, and practical next steps—without making founders learn every framework behind the scenes.**

[![CI](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/workflows/ci.yml/badge.svg)](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/workflows/ci.yml)

</div>

<!-- AUTHORITATIVE-DIRECTION-START -->
> [!IMPORTANT]
> **Authoritative Direction (`2026-11-20`):** **Commercial Flagship (Venture OS)** — See [PROJECT_DIRECTION.md](PROJECT_DIRECTION.md) for the locked product scope, pricing/governance model, and hosting target.
>
> - **Pricing / Governance:** 100% pay-per-usage at actual aggregated AI token cost x 2.5 via non-expiring Stripe prepaid wallet (no monthly subscriptions; same formula for solo founders and Dutch incubators/institutions); 100% commission-free advisor/mentor referrals.
> - **Key Decision:** Onboarding Wedge (Q1: Y): Start new users with the simple 15-minute checkup + 1 approved email action first, unlocking all 7 phases and 44 Venture Brain modules progressively as evidence is validated.
<!-- AUTHORITATIVE-DIRECTION-END -->

## Documentation & Single Source of Truth

- **Repository Wiki Documentation:** [docs/wiki/README.md](docs/wiki/README.md)

- **Canonical Master Plan & Technical Spec:** [docs/MASTER_PLAN.md](docs/MASTER_PLAN.md) (mirrored on [Google Drive](https://docs.google.com/document/d/1JAzo2_4-bmlCtTN88pnzmV0ZP24aHb0MKgrGjMA-j0Q/edit?usp=drivesdk))

[Feature checklist](dev/FEATURES.md) · [Test reports](dev/TEST-RESULTS.md)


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

## Founder Startup Blueprint, Toolkit & Multi-Audience Export Suite

Beyond the 7-phase assessment and Venture Brain (`44 persisted venture components`), Changepreneurship includes a complete operational suite for founders ready to incorporate and launch:

1. **Multi-Audience Startup Blueprint Export (`/startup-blueprint`, `/api/v1/export/*`)**
   - Generates tailored, evidence-backed blueprints for **6 distinct stakeholders**:
     - `founder` (30/60/90-day execution roadmap & risk register)
     - `investor` (problem/solution thesis, traction, unit economics & funding ask)
     - `bank_lender` (cashflow stability, collateral, debt-service coverage & KvK profile)
     - `subsidy_innovatie` (WBSO, MIT, Horizon Europe R&D novelty & economic impact)
     - `cofounder_talent` (mission, product architecture, role ownership & equity/vesting structure)
     - `customer_pilot` (value proposition, ROI business case & pilot rollout SLA)
   - Evaluates **Startup Launch Readiness (`0–100`)** across 8 pillars with stage classification (`IDEA_STAGE`, `VALIDATION_STAGE`, `INCORPORATION_READY`, `INVESTOR_READY`).

2. **Founder Startup Toolkit (`/startup-toolkit`, `/api/v1/venture/*`, `/api/v1/vos/*`)**
   - **Legal Entity & KvK Formation Engine**: Compares Dutch corporate vehicles (*Eenmanszaak*, *BV*, *VOF*, *Stichting*) based on founder count, projected annual profit (including the ~€80k–€90k BV tax crossover threshold), liability risk, and external equity plans, paired with an interactive 7-step KvK & tax registration checklist.
   - **Co-Founder Equity Split & 48-Month Vesting Simulator**: Contribution-weighted equity calculator (hours/week, cash invested, IP creation, idea origination, commercial network) with a 4-year reverse vesting schedule and 12-month cliff.
   - **Cash Runway, Burn Rate & Unit Economics Simulator**: Computes net monthly burn, cash runway months, `LTV:CAC` ratio, CAC payback period, 24-month cashflow projections, 3-scenario sensitivity matrix (Baseline, Stress, Hypergrowth), and growth strategy evaluation.
   - **VOS Contacts & Launch Tasks**: Owner-scoped relationship tracking (early customers, mentors, investors, partners), outreach logging, and prioritized 30/60/90-day execution tasks.

3. **Autonomous VA Quality, Speed, Resource & Security Engine (`/va-dashboard`, `/api/v1/system/diagnostics/*`)**
   - Built-in **Self-Check, Self-Heal & Self-Improve** diagnostics across the 4-pillar engineering catalog:
     - **Pillar 1 — Code Quality & Hygiene**: `golangci-lint`, `deadcode`, `gofumpt`, `goimports`, `nilaway`, `go test -race`, `gotestsum`, `ESLint + angular-eslint`, `Prettier`, `TypeScript strict (tsc)`, `stylelint`, `knip`, `ruff`, `mypy`, `pytest-cov`, `squawk`, `shellcheck`, `PSScriptAnalyzer`, `hadolint`, `actionlint`, `yamllint`, `jscpd`, `dependency-cruiser`, `typos`, `markdownlint`, `lychee`, `Renovate`.
     - **Pillar 2 — Speed & Responsiveness**: `pprof`, `fgprof`, `benchstat`, `Go PGO`, `OpenTelemetry`, `Jaeger`, `k6`, `Playwright`, `Lighthouse CI`, `web-vitals`, `source-map-explorer`, `pg_stat_statements`, `auto_explain`, `pgBadger`, `HypoPG`, `pgbench`.
     - **Pillar 3 — Resource Usage, Cost & Local AI Routing**: `gopsutil`, `ghw`, `Windows Performance Recorder/Analyzer`, `PerfMon`, `docker stats`, `cAdvisor`, `dive`, `goleak`, `py-spy`, `Scalene`, `memray`, `Prometheus`, `Grafana`, `windows_exporter`, `postgres_exporter`, `Ollama`, `llama.cpp (llama-bench)`, `ONNX Runtime`, `Windows ML`, `LiteLLM`, `RouteLLM`, `OpenRouter model list`.
     - **Pillar 4 — Safety, Security & Privacy**: `gosec`, `Semgrep`, `bandit`, `gitleaks`, `trufflehog`, `govulncheck`, `OSV-Scanner`, `npm audit`, `pip-audit`, `Trivy`, `syft`, `Dockle`, `OWASP ZAP`, `Nuclei`, `promptfoo`, `garak`, `PyRIT`, `go-licenses`, `license-checker`.
   - **4-Tier Hybrid AI Routing Architecture**:
     - *Tier 0 (Sub-15ms embeddings/classification)*: `ONNX Runtime` / `Windows ML` (`all-MiniLM-L6-v2`).
     - *Tier 1 (Local privacy & zero-marginal-cost drafts)*: `Ollama for Windows` / `llama.cpp` (`Qwen2.5-Coder-7B` / `Llama-3.2-3B`).
     - *Tier 2 (Dynamic complexity router)*: `RouteLLM` / `LiteLLM` threshold routing (`score < 0.65` local vs cloud).
     - *Tier 3 (Frontier cloud synthesis)*: `OpenRouter` / `Groq` / `Anthropic` / `OpenAI` with strict consent, rate-limit, and prepaid credit guards.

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
[live-launch runbook](docs/LIVE_LAUNCH_RUNBOOK.md) and
[deployment verification runbook](docs/DEPLOYMENT_VERIFICATION_RUNBOOK.md) for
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
opened directly by PostgreSQL 18; rehearse backup and restore using the
[operator runbook](docs/OPERATOR_RUNBOOK.md) before switching images.

<details>
<summary>For contributors: architecture, tests, and operations</summary>

### Architecture & Key Design Decisions

| Layer | Implementation |
| --- | --- |
| Frontend | React 19, Vite 8, Tailwind CSS 4, Radix UI, React Router; nginx serves the built SPA |
| API | Flask 3, SQLAlchemy 2, Alembic; authenticated, owner-scoped routes |
| Data and jobs | PostgreSQL 18.6, Redis 8, action-queue and notification-reminder workers |
| Edge and uploads | Caddy routes API traffic; production uploads require a healthy ClamAV scanner |
| Verification | Pytest, `node:test`, ESLint, Vite build, Playwright, Compose/PostgreSQL drills, GitHub Actions |

- **API-only Backend**: Flask runs with `static_folder=None`. The frontend container owns the SPA assets; do not copy `dist/` into the backend.
- **Canonical State & Phase Gates**: Governed by [`canonical_state_contract.md`](changepreneurship-backend/canonical_state_contract.md) and [`PHASE_GATE_MATRIX.md`](changepreneurship-backend/PHASE_GATE_MATRIX.md).
- **Session & Auth Security**: Session tokens use `sessionStorage` on the client and authenticated owner-scoped verification on the backend; anonymous requests are rejected by default across `/api` and `/api/v1`.

### Focused development checks

Plain in-memory SQLite URLs are supported for isolated development/tests;
production still requires PostgreSQL. Connection recycling is disabled only
for those memory databases, not file/PostgreSQL databases.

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
services at a normal or production database.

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

### Repository map and operational runbooks

```text
changepreneurship-backend/   Flask API, domain services, models, migrations, tests
changepreneurship-enhanced/  React application and frontend tests
playwright/                  Isolated browser and end-to-end acceptance
docs/                        Canonical operational, verification, and compliance runbooks
compliance/                  Dependency and licensing policy
```

- [Security policy](SECURITY.md) · [Deployment target](DEPLOYMENT_TARGET.md) · [Contributing](CONTRIBUTING.md)
- [Operator runbook](docs/OPERATOR_RUNBOOK.md) · [Live launch runbook](docs/LIVE_LAUNCH_RUNBOOK.md) · [Release canary & rollback](docs/RELEASE_CANARY_ROLLBACK.md)
- [Deployment verification](docs/DEPLOYMENT_VERIFICATION_RUNBOOK.md) · [Provider verification](docs/PROVIDER_VERIFICATION_RUNBOOK.md) · [Stripe verification](docs/STRIPE_VERIFICATION_RUNBOOK.md)
- [Requirements traceability](docs/REQUIREMENTS_TRACEABILITY.md) · [Supply chain review](docs/SUPPLY_CHAIN_REVIEW.md) · [License & service review](docs/LICENSE_AND_SERVICE_REVIEW.md)
- [Offline container verification](docs/OFFLINE_CONTAINER_VERIFICATION.md) · [Non-technical user validation](docs/NON_TECHNICAL_USER_VALIDATION.md)

</details>
