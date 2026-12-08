# Changepreneurship Documentation Wiki

Welcome to the engineering and operator wiki for **Changepreneurship** (`Noodzakelijk-Online/001-Changepreneurship`) — **ERP for the Venture-Building Phase** (*"Venture-building simplified."*).

Changepreneurship is built so **AI performs the heavy venture-building work** — synthesizing research, drafting plans, connecting facts across stages via **CKPG v3.0**, modeling financials, and preparing launch deliverables — while **keeping the founder in charge of top-level direction, boundaries, and strategic approvals**. It supports commercial companies and Dutch foundations (*stichtingen*) from **Step 0 (Founder Fit)** through **Phase 7 (Validated Launch-Readiness)**, stopping cleanly before ongoing post-launch daily bookkeeping (`019-FAB` boundary).

- **Live Public Landing Page (GitHub Pages):** https://noodzakelijk-online.github.io/001-Changepreneurship/
- **Repository:** https://github.com/Noodzakelijk-Online/001-Changepreneurship

---

## Wiki Navigation (`13` Pages)

### Start Here
- **[Home](./Home.md)** — Product direction, AI-executes / founder-directs model, locked pricing/governance rules, tech stack, and platform topology.
- **[Getting Started](./Getting-Started.md)** — Verified runtime prerequisites, `.env` bootstrap, Docker Compose startup, local Flask/Vite development, and isolated E2E test execution.

### System Deep Dives
- **[Architecture and Codebase Map](./Architecture-and-Codebase-Map.md)** — Monorepo directory map (`60` Flask blueprints, `35` SQLAlchemy models, `156` services, `44` React pages, `6` contexts), runtime entry points, and system topology.
- **[API Reference and Request Lifecycle](./API-Reference-and-Request-Lifecycle.md)** — Request/consent sequence diagram, catalog of all `60` blueprints, Step 0, Answer Coach, CKPG v3.0, Venture Tree, Action Center, Credits, and GDPR endpoints.
- **[Data Model and Knowledge Graph](./Data-Model-and-Knowledge-Graph.md)** — All `35` model modules, `44`-component Venture Brain, **CKPG v3.0** (`35` canonical facts + reactive stale ripple), **9 executable formulas**, and Dual-Axis Venture Tree + 19-chapter knowledge base.
- **[AI Engine, Guardrails, and Credits](./AI-Engine-Guardrails-and-Credits.md)** — AI Execution Model, `AIContextBuilder` prompt pipeline, **10 fail-closed guardrails (`A`–`J`)**, Active Answer Coach, 60s deterministic snapshot, and `2.5×` prepaid credit flow.
- **[Frontend Architecture and UI System](./Frontend-Architecture-and-UI-System.md)** — React 19 + Vite 8 SPA (`60` routes, `6` contexts), Obsidian Navy/Light dual theme, Step 0, Answer Coach & Smart Navigator, telemetry charts, and the static GitHub Pages landing site (`docs/`).
- **[Core Features and Workflows](./Core-Features-and-Workflows.md)** — End-to-end walkthrough across Step 0 → Phase 7, separating **Working**, **Partial**, **Planned**, and **Excluded** capabilities.

### Engineering & Operations
- **[Configuration and Integrations](./Configuration-and-Integrations.md)** — Environment variable reference, fail-closed production guards, Stripe `2.5×` prepaid credit metering, LLM providers, SMTP execution, and ClamAV upload scanning.
- **[Deployment and Operations](./Deployment-and-Operations.md)** — Hetzner EU production architecture, Caddy edge proxy, PostgreSQL 18.6 migration/backup drills, GitHub Pages landing deployment (`main` → `/docs`), and safety stops.
- **[Testing, CI, and Quality Gates](./Testing-CI-and-Quality-Gates.md)** — Backend `pytest` suites, frontend `node --test` (`pnpm`), Vite build checks, isolated Playwright E2E profiles, and GitHub Actions workflows.
- **[Roadmap and Backlog](./Roadmap-and-Backlog.md)** — Active milestones, `8` core Epics (`#230`–`#238`), feature backlog, and explicit non-goals.

---

## Suggested Reading by Role

| Role | Recommended Reading Path |
| --- | --- |
| **Backend / API Developer** | [Getting Started](./Getting-Started.md) → [API Reference and Request Lifecycle](./API-Reference-and-Request-Lifecycle.md) → [Data Model and Knowledge Graph](./Data-Model-and-Knowledge-Graph.md) |
| **Frontend / UI Developer** | [Getting Started](./Getting-Started.md) → [Frontend Architecture and UI System](./Frontend-Architecture-and-UI-System.md) → [Core Features and Workflows](./Core-Features-and-Workflows.md) |
| **AI / Knowledge Graph Engineer** | [Data Model and Knowledge Graph](./Data-Model-and-Knowledge-Graph.md) → [AI Engine, Guardrails, and Credits](./AI-Engine-Guardrails-and-Credits.md) |
| **DevOps / Release Operator** | [Configuration and Integrations](./Configuration-and-Integrations.md) → [Deployment and Operations](./Deployment-and-Operations.md) → [Testing, CI, and Quality Gates](./Testing-CI-and-Quality-Gates.md) |

## Primary Repository Entry Points

| Area | Entry Point |
| --- | --- |
| Backend API & CLI | `changepreneurship-backend/src/main.py` |
| Frontend SPA Router | `changepreneurship-enhanced/src/App.jsx` |
| GitHub Pages Landing Site | `docs/index.html`, `docs/styles.css`, `docs/app.js` |
| Production & E2E Stack | `docker-compose.yml` |
| Edge Reverse Proxy | `Caddyfile` |
| Authoritative Direction | `PROJECT_DIRECTION.md` |
| Master Technical Spec | `docs/MASTER_PLAN.md` |
