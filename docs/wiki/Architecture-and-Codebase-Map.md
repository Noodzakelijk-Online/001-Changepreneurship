# Architecture and Codebase Map

Changepreneurship is organized as a multi-service monorepo separating an **API-only Flask backend**, a **React 19 single-page application**, **asynchronous background workers**, **PostgreSQL 18.6 + Redis 8.10.2**, **ClamAV upload scanning**, and a **Caddy edge proxy**.

## Directory-by-Directory Map

| Directory / File | Responsibility |
| --- | --- |
| `changepreneurship-backend/src/` | Core Flask 3 application (`main.py` — `60` blueprints), SQLAlchemy models (`src/models/` — `35` modules), HTTP blueprints (`src/routes/`), domain services (`src/services/` — `156` modules), policies/guards (`src/utils/`), and venture/CKPG knowledge data (`src/data/`). |
| `changepreneurship-backend/migrations/` | Alembic environment (`env.py`, `alembic.ini`) and `67` versioned schema migrations (`migrations/versions/`). |
| `changepreneurship-backend/tests/` | Pytest unit, concurrency, retention, CKPG v3.0, Step 0, Alembic migration-path, and PostgreSQL boundary suites. |
| `changepreneurship-enhanced/src/` | React 19 + Vite 8 + Tailwind CSS 4 + Radix UI SPA: `6` contexts (`AuthContext`, `VentureStateContext`, `AssessmentContext`, `I18nContext`, `ThemeContext`, `NavigationContext`), Step 0 + Answer Coach, Venture Tree & Blueprint explorers, `44` page components across `60` routes. |
| `caddy/` | Custom Go Caddy build (`caddy/go.mod`, `caddy/main.go`, `caddy/Dockerfile`) paired with root `Caddyfile` for TLS, security headers, compression, and SSE proxy streaming. |
| `clamav/` | Hardened ClamAV container (`clamav/Dockerfile`) providing `clamd` on port `3310` for fail-closed file upload malware scanning. |
| `postgres/` | Custom PostgreSQL `18.6` image definition used by both production and isolated E2E Compose profiles. |
| `playwright/` | Isolated browser acceptance suite (`playwright/package.json`) with `@smoke`, `@phase116`, `@queue`, `@critical`, `@first-value`, `@builder-modules`, `@contract`, `@guard`, and `@visual` tags. |
| `compliance/` | Dependency license policy definitions consumed by `.github/workflows/compliance.yml` and `scripts/generate_compliance_artifacts.py`. |
| `scripts/` | Operational and verification scripts including `postgres_backup_restore_drill.py`, `postgres18-volume-preflight.sh`, `check_onboarding_taxonomy_parity.py`, `verify_container_evidence.py`, and `verify_github_governance.py`. |
| `docs/` & `dev/` | Canonical `docs/MASTER_PLAN.md`, GitHub Pages bilingual static landing site (`docs/index.html`, `styles.css`, `app.js`), this **Developer Wiki (`docs/wiki/`)**, dependency graph specs (`docs/VENTURE_BUILDING_DEPENDENCY_GRAPH.md`), operator runbooks, `dev/FEATURES.md`, and `dev/TEST-RESULTS.md`. |

## Runtime Entry Points

- **HTTP API (`changepreneurship-backend/src/main.py`)**: Creates the Flask app with `static_folder=None` (Flask never serves SPA static files), wraps `wsgi_app` in `ProxyFix(x_for=1, x_proto=1, x_host=1)` to trust Caddy headers, registers `60` blueprints (see [API Reference and Request Lifecycle](./API-Reference-and-Request-Lifecycle.md)), attaches CORS/ETag/auth policy (`src/utils/api_policy.py`), and exposes `/api/health`, `/api/readiness`, and Flask CLI maintenance commands.
- **WSGI & Startup (`changepreneurship-backend/wsgi.py`, `entrypoint.sh`, `run_production.py`)**: Container startup runs `wait_for_db.py`, executes `migrate_upgrade.py`, and launches Gunicorn (`gunicorn.conf.py`); `run_production.py` provides a Waitress WSGI server for Windows hosts.
- **Action Queue Worker (`changepreneurship-backend/src/services/action_queue_worker.py`)**: Polls approved queued `UserAction` records outside the web process, enforces `OPERATOR_SAFETY_STOP`, records Redis heartbeats (`changepreneurship:action_worker_heartbeat`), and executes via `EmailSmtpExecutor` or sandbox endpoints.
- **Notification Reminder Worker (`changepreneurship-backend/src/services/notification_reminder_worker.py`)**: Runs scheduled durable reminders from PostgreSQL and updates `changepreneurship:notification_reminder_worker_heartbeat` in Redis.
- **Frontend SPA (`changepreneurship-enhanced/src/App.jsx`)**: Configures React Router, `AuthProvider`, `I18nProvider`, `VentureStateProvider`, `AssessmentProvider`, `PhaseGate` route guards, and lazy-loaded page chunks.

## System Topology & Data Flow

```mermaid
flowchart TD
    Browser["Founder Browser (React 19 SPA)"] -->|"/api/* HTTPS"| Caddy["Caddy Reverse Proxy (Caddyfile)"]
    Browser -->|"Static and SPA routes"| Caddy
    Caddy -->|"/api/*/stream (flush_interval -1)"| Flask["Flask 3 API (src/main.py)"]
    Caddy -->|"/api/*"| Flask
    Caddy -->|"/"| Nginx["Frontend Container (nginx:80)"]
    Flask --> State["VentureStateService and PhaseGateEvaluator"]
    Flask --> Brain["VentureArchitectureService (44 Components)"]
    Flask --> Guard["ProductionConfig and OperatorSafetyStop"]
    Flask -->|"SQLAlchemy 2"| PG["PostgreSQL 18.6 (67 Migrations)"]
    Flask -->|"Rate limits and tokens"| Redis["Redis 8.10.2"]
    Flask -->|"TCP 3310 Stream Scan"| ClamAV["ClamAV Scanner"]
    ActionWorker["action-worker"] --> PG
    ActionWorker --> Redis
    ActionWorker -->|"SMTP / Sandbox"| Mail["External Mail or Mailhog"]
    ReminderWorker["notification-reminder-worker"] --> PG
    ReminderWorker --> Redis
```

## Core Domain Modules & Venture Brain

1. **Canonical State & Phase Gating**:
   - `changepreneurship-backend/canonical_state_contract.md` and `PHASE_GATE_MATRIX.md` define the single source of truth served at `GET /api/v1/venture/state` by `src/services/venture_state_service.py` and `src/services/phase_gate_evaluator.py`.
   - `VALIDATED_COMPLETE` (form 100% + required persisted deliverable + `DIRECT`/`BEHAVIORAL` evidence) is the **only** status that unlocks downstream phases; `DRAFT_COMPLETE` never counts as completed.
2. **44-Component Venture Brain & Knowledge Layer**:
   - `changepreneurship-backend/src/data/venture_component_specs.py` defines **44 persisted venture components** across all 7 phases, orchestrated by `src/services/venture_architecture_service.py` and `src/routes/venture_builder.py`.
   - `changepreneurship-backend/src/data/venture_knowledge_catalog.py` and `mba_master_concepts.json` index **2,454** business concepts, with **230 documented concepts across 250 indexed rows** and **2,204 index-only rows** (`#190` and `#207` track full activation).
3. **CKPG v3.0, Contradiction & Reality Checks**:
   - `src/services/knowledge_graph_engine.py`, `src/data/knowledge_graph_schema.py` (`35` canonical `FACT_*` facts), `src/services/derived_formula_engine.py` (`9` executable calculators), and `src/services/venture_tree_engine.py` (`Track A` + `Track B` + 19-chapter blueprint) propagate cross-stage insights and flag stale downstream assumptions without overwriting user text.
   - `src/services/contradiction_detector.py`, `src/services/change_impact_analyzer.py`, `src/services/reentry_service.py`, and `src/services/runway_unit_economics_service.py` detect stale assumptions, personal runway risks, and cross-phase invalidations.
4. **Documents, Toolkit & Governance**:
   - `src/services/audience_document_service.py` and `src/services/pdf_renderer.py` (WeasyPrint) render stakeholder blueprints; `src/routes/startup_tools.py` exposes entity formation (`startup_formation_service.py`), equity vesting (`equity_vesting_service.py`), and runway simulation.
   - `src/services/ai_context_builder.py`, `src/services/ai_guardrails.py`, `src/services/ai_cost_manager.py`, `src/services/token_pricing.py`, `src/services/stripe_checkout_service.py`, and `src/services/data_retention_service.py` enforce metered credits, AI execution guardrails (`A`–`J`), idempotent billing, and GDPR erasure/retention.

For detailed schemas and service internals, read **[Data Model and Knowledge Graph](./Data-Model-and-Knowledge-Graph.md)**, **[AI Engine, Guardrails, and Credits](./AI-Engine-Guardrails-and-Credits.md)**, and **[Frontend Architecture and UI System](./Frontend-Architecture-and-UI-System.md)**.

## Database & Migration Architecture

- **PostgreSQL 18.6** is mandatory in production; all tables are versioned via `changepreneurship-backend/migrations/versions/` (`67` migration files from `479a67b65e65_init_schema.py` through `20261113_01_startup_readiness_foundations.py`).
- `changepreneurship-backend/migrate_upgrade.py` acquires a PostgreSQL advisory lock before inspecting/bootstrapping an empty schema or upgrading existing schemas at or above `workspace_action_review_queue`, ensuring safe serialization across concurrent starts.
- Append-only audit integrity is enforced at the database/service layer for `DataConsentLog` (`src/models/data_consent_log.py`), owner lifecycle events, credit ledger reversals, and financial records.
