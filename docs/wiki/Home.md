# Changepreneurship (`001-Changepreneurship`)

> **"Venture-building simplified."** — Commercial Flagship **ERP for the Venture-Building Phase** (`Noodzakelijk-Online/001-Changepreneurship`).
>
> Live GitHub Pages Landing Site: https://noodzakelijk-online.github.io/001-Changepreneurship/

Changepreneurship helps founders and Dutch foundation (*stichting*) initiators turn an uncertain idea into evidence-backed decisions, real-world validation actions, and concrete launch artifacts. By design, **AI executes the heavy lifting** (research synthesis, drafting plans, connecting facts across **Step 0 → Phase 7**, modeling unit economics, and preparing launch deliverables) while **keeping the founder in charge of top-level direction, boundaries, and key approvals** — because the venture is built for the founder.

## Problem Solved & Locked Product Direction

Per `PROJECT_DIRECTION.md`, `docs/MASTER_PLAN.md`, and `docs/VENTURE_BUILDING_DEPENDENCY_GRAPH.md`, the platform targets three core failure modes in early venture creation:

1. **Overwhelming Complexity (*"door de bomen het bos niet meer zien"*)**: Complex management frameworks live inside the background **44-component Venture Brain**, **Dual-Axis Venture Master Tree**, and **CKPG v3.0** (`35` canonical facts), while founders see clear next decisions, evidence gaps, and practical actions.
2. **Manual Planning Time-Sinks**: Rather than making the founder write everything manually, AI drafts structured briefs, business plans / *beleidsplannen*, financial models, GTM outreach, entity/stichting legal checklists, and Answer Coach rewrites grounded in validated inputs — leaving top-level strategic decisions with the founder.
3. **Pre-Launch Financial & Assumption Blind Spots (*"de cijfers moeten kloppen"*)**: Deterministic phase gates (`PhaseGateEvaluator`), Step 0 personal readiness checks (`Step0FounderFitService`), `9` executable formula calculators (`DerivedFormulaEngine`), and reactive stale-ripple watermarks prevent form completion from being confused with market readiness.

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
    User["Founder (Browser)"] -->|"Public Landing"| Pages["GitHub Pages (/docs)"]
    User -->|"App Session"| Edge["Caddy Edge Proxy (HTTPS / H1-H3)"]
    Edge --> SPA["React 19 + Vite 8 SPA (44 Pages)"]
    Edge --> API["Flask 3 API Server (60 Blueprints)"]
    API --> State["VentureState + PhaseGateEvaluator (44 Components)"]
    API --> CKPG["CKPG v3.0 (35 Facts + 9 Formulas + 19 Chapters)"]
    API --> AI["AIContextBuilder + Guardrails (A-J) + 2.5x Metered LLM"]
    API --> DB["PostgreSQL 18.6 (35 Models / 67 Migrations)"]
    API --> Cache["Redis 8.10.2"]
    API --> AV["ClamAV Daemon (Port 3310)"]
    API --> Workers["Action and Notification Workers"]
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
2. Explore modules, routes, and database design in **[Architecture and Codebase Map](./Architecture-and-Codebase-Map.md)** and **[API Reference and Request Lifecycle](./API-Reference-and-Request-Lifecycle.md)**.
3. Dive into the **44-component Venture Brain**, **CKPG v3.0**, and **9 calculators** in **[Data Model and Knowledge Graph](./Data-Model-and-Knowledge-Graph.md)**.
4. Inspect the **AI Execution Model**, **10 Guardrails (`A`–`J`)**, and **`2.5×` credit metering** in **[AI Engine, Guardrails, and Credits](./AI-Engine-Guardrails-and-Credits.md)**.
5. Understand the **React 19 SPA**, **Obsidian theme**, **Step 0 / Answer Coach**, and **GitHub Pages landing page** in **[Frontend Architecture and UI System](./Frontend-Architecture-and-UI-System.md)**.
6. Review implemented vs. planned capabilities in **[Core Features and Workflows](./Core-Features-and-Workflows.md)**.
7. Inspect environment variables and integrations in **[Configuration and Integrations](./Configuration-and-Integrations.md)**.
8. Prepare Hetzner deployments and GitHub Pages builds via **[Deployment and Operations](./Deployment-and-Operations.md)**.
9. Run unit, migration, compliance, and Playwright suites in **[Testing, CI, and Quality Gates](./Testing-CI-and-Quality-Gates.md)**.
10. Track open Epics and direction boundaries in **[Roadmap and Backlog](./Roadmap-and-Backlog.md)**.
