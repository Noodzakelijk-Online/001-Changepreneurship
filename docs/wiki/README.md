# Changepreneurship Documentation Wiki

Welcome to the engineering and operator wiki for **Changepreneurship** (`Noodzakelijk-Online/001-Changepreneurship`) — **ERP for the Venture-Building Phase** (*"Making venture building successful."*).

This repository implements a full-stack platform taking founders of **commercial companies and Dutch foundations (*stichtingen*)** from initial idea through validated launch-readiness, stopping cleanly before ongoing post-launch daily bookkeeping and operations.

## Wiki Navigation

- **[Home](./Home.md)** — Project purpose, locked product direction, pricing and governance rules, tech stack overview, and high-level platform flow.
- **[Getting Started](./Getting-Started.md)** — Verified runtime prerequisites, `.env` bootstrap, Docker Compose startup, local Flask/Vite development, and isolated E2E test execution.
- **[Architecture and Codebase Map](./Architecture-and-Codebase-Map.md)** — Directory layout, runtime entry points, 44-component Venture Brain, PostgreSQL 18.6 + Alembic schema layer, and system topology diagram.
- **[Core Features and Workflows](./Core-Features-and-Workflows.md)** — End-to-end walkthrough of the 7-phase journey, Venture Brain, Evidence Ledger, Action Center, Startup Blueprints, and Toolkit, clearly separating **Working**, **Partial**, **Planned**, and **Excluded** capabilities.
- **[Configuration and Integrations](./Configuration-and-Integrations.md)** — Environment variable reference, fail-closed production guards, Stripe 2.5x prepaid credit metering, LLM providers, SMTP execution, and ClamAV upload scanning.
- **[Deployment and Operations](./Deployment-and-Operations.md)** — Hetzner EU production architecture, Caddy edge proxy, PostgreSQL 18.6 migration and backup/restore drills, safety-stop controls, and operator runbooks.
- **[Testing, CI, and Quality Gates](./Testing-CI-and-Quality-Gates.md)** — Backend `pytest` suites, frontend `node --test` and Vite build checks, isolated Playwright E2E profiles, and GitHub Actions workflows.
- **[Roadmap and Backlog](./Roadmap-and-Backlog.md)** — Active milestones, 8 core Epics (`#230`–`#238`), feature backlog, hygiene cleanup, and explicit non-goals.

## Primary Repository Entry Points

| Area | Entry Point |
| --- | --- |
| Backend API & CLI | `changepreneurship-backend/src/main.py` |
| Frontend SPA Router | `changepreneurship-enhanced/src/App.jsx` |
| Production & E2E Stack | `docker-compose.yml` |
| Edge Reverse Proxy | `Caddyfile` |
| Authoritative Direction | `PROJECT_DIRECTION.md` |
| Master Technical Spec | `docs/MASTER_PLAN.md` |
