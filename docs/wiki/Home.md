# Changepreneurship (`001-Changepreneurship`)

> **"Making venture building successful."** — Commercial Flagship **ERP for the Venture-Building Phase** (`Noodzakelijk-Online/001-Changepreneurship`).

Changepreneurship helps aspiring founders and Dutch foundation (*stichting*) initiators turn an uncertain idea into evidence-backed decisions, real-world validation actions, and concrete launch artifacts—without forcing them to master dozens of management frameworks manually.

## Problem Solved & Locked Product Direction

Per `PROJECT_DIRECTION.md` (locked `2026-11-20` and aligned `2026-11-25`) and `docs/MASTER_PLAN.md`, the platform directly targets three failure modes in early venture creation:

1. **Overwhelming Complexity (*"door de bomen het bos niet meer zien"*)**: Frameworks live inside the background **Venture Brain** (`44` persisted components and `44` evaluation paths) while users see clear next decisions, evidence gaps, and practical actions.
2. **Manual Planning Time-Sinks**: Rather than leaving users in passive Q&A coaching, the roadmap expands into **Agentic Build Mode** to draft concrete launch deliverables (business plan / *beleidsplan*, financial model, GTM plan, entity/stichting legal checklists, and pitch/grant decks) grounded in validated inputs.
3. **Pre-Launch Financial & Assumption Blind Spots (*"de cijfers moeten kloppen"*)**: Deterministic gates, runway checks, and cross-component consistency checks prevent questionnaire completion from being confused with market readiness.

### Non-Negotiable Scope, Pricing, and Governance Locks

| Dimension | Locked Rule |
| --- | --- |
| **Target Scope** | Concept through validated **launch-readiness** for **companies AND Dutch foundations (*stichtingen*)**; stops cleanly before ongoing post-launch daily bookkeeping and operations (`019-FAB` boundary). |
| **Pricing Model** | **100% pay-per-usage** at actual aggregated AI provider token cost **x 2.5** via a **non-expiring Stripe prepaid wallet** (zero monthly subscriptions; identical formula for solo founders, *stichtingen*, and Dutch incubators). |
| **Onboarding Wedge (`Q1: Y`)** | New users start with a focused **15-minute diagnostic checkup + 1 approved real-world email action**, progressively unlocking all 7 phases and 44 Venture Brain modules as evidence passes `VALIDATED_COMPLETE` gates. |
| **Advisor Referrals (`Q3: Y`)** | Specialist, accountant, notary, lawyer, and mentor referrals remain **100% commission-free**. |
| **Hosting Target (`Q2: Y`)** | **Hetzner EU** (`Flask 3 + PostgreSQL 18.6 + Redis 8.10.2 + React 19 SPA + ClamAV + Caddy`), pre-launching early for solo founders, *stichtingen*, and 1–3 Dutch incubator pilots. |
| **Safety & Authority** | Deterministic 9-order blocker hierarchy executes above AI; `DRAFT_COMPLETE` never unlocks downstream phases; outbound actions and statutory filings always require explicit human approval. |

## High-Level System Overview

```mermaid
flowchart LR
    User["Founder or Stichting Initiator (Browser)"] --> Edge["Caddy Edge Proxy (HTTPS / H1-H3)"]
    Edge --> SPA["React 19 + Vite 8 SPA (nginx:80)"]
    Edge --> API["Flask 3 API Server (Port 5000)"]
    API --> Brain["Venture Brain and PhaseGateEvaluator (44 Components)"]
    API --> DB["PostgreSQL 18.6 (67 Alembic Migrations)"]
    API --> Cache["Redis 8.10.2 (Rate Limits and Worker Heartbeats)"]
    API --> AV["ClamAV Daemon (Port 3310 Malware Scan)"]
    API --> Workers["Action and Notification Workers (Async Queue)"]
    Workers --> External["User SMTP / Stripe Checkout / Metered LLM"]
```

## Technology Stack Summary

- **Backend**: Python `3.15.2`, `Flask 3.1.3`, `SQLAlchemy 2.1.6`, `Flask-Migrate 4.1.0` (`alembic 1.20.0`), `Flask-Limiter 4.1.1`, `Gunicorn 26.2.0` / `Waitress 3.0.2`, `WeasyPrint 70.0` (PDF blueprints).
- **Frontend**: `React 19`, `Vite 8`, `Tailwind CSS 4`, `Radix UI`, `React Router`, `Chart.js`, `Lucide React`, served by `nginx` inside Docker (`changepreneurship-enhanced/`).
- **Data, Cache & Security**: `PostgreSQL 18.6`, `Redis 8.10.2`, `ClamAV` (`1.5.4`), `Caddy` (`v2.11.9` in `caddy/go.mod`), `cryptography` Fernet encryption for connected credentials.
- **Verification**: `pytest`, `node --test`, `ESLint`, `Playwright` (Chromium/Firefox/WebKit), `gitleaks`, `pip-audit`, `pnpm audit`, CycloneDX/SPDX SBOM generation.

## Honest Build Reality

Changepreneurship is an advanced **local software candidate** with extensive backend routes, 67 Alembic migrations, a 43+ page React SPA, and automated CI/E2E harnesses. As documented in `README.md` and `dev/FEATURES.md`, **25 of 80** tracked user capabilities work end-to-end locally, **5** are partial or require manual/live verification (such as live Groq consensus, live Stripe Checkout webhooks, and live SMTP delivery), **46** are scheduled in the open backlog, and **4** are intentionally excluded for safety and regulatory reasons.

## Guided Wiki Tour

1. Set up your environment and run the stack locally in **[Getting Started](./Getting-Started.md)**.
2. Explore modules, routes, and database design in **[Architecture and Codebase Map](./Architecture-and-Codebase-Map.md)**.
3. Review implemented vs. planned capabilities in **[Core Features and Workflows](./Core-Features-and-Workflows.md)**.
4. Inspect environment variables, billing metering, and AI/SMTP guards in **[Configuration and Integrations](./Configuration-and-Integrations.md)**.
5. Prepare Hetzner deployments and run drills via **[Deployment and Operations](./Deployment-and-Operations.md)**.
6. Run unit, migration, compliance, and Playwright suites in **[Testing, CI, and Quality Gates](./Testing-CI-and-Quality-Gates.md)**.
7. Track open Epics and direction boundaries in **[Roadmap and Backlog](./Roadmap-and-Backlog.md)**.
