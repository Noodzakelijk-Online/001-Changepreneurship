# Testing, CI, and Quality Gates

Changepreneurship enforces automated verification across Python backend logic, PostgreSQL concurrency/migrations, React frontend builds, supply-chain compliance, and isolated multi-browser Playwright E2E suites.

## Local Verification Commands

### 1. Backend Unit, Migration & PostgreSQL Suites (`changepreneurship-backend/`)

```powershell
Set-Location changepreneurship-backend
$env:FLASK_SKIP_DOTENV = "1"

# Full SQLite-backed backend test suite
python -m pytest -p no:black -p no:flake8 -p no:mypy tests -q

# Targeted feature suites (CKPG v3.0, Step 0, Answer Coach, Venture Tree, Guardrails, First Snapshot)
python -m pytest tests/test_knowledge_propagation_graph.py tests/test_answer_coach_and_step0.py tests/test_venture_tree_engine.py tests/test_ai_guardrails_wired.py tests/test_ai_context_consent.py tests/test_first_snapshot_contract.py -q

# Onboarding taxonomy parity (must match frontend & backend catalogs)
python ../scripts/check_onboarding_taxonomy_parity.py
```

Key PostgreSQL & subsystem test modules in CI (`tests/`):
- `tests/test_postgres_migration_path.py` — Exercises full Alembic upgrade chain across all `67` migrations.
- `tests/test_current_record_invariants.py` — Verifies serialized `FounderReadinessProfile` creation on PostgreSQL.
- `tests/test_postgres_billing_action_boundaries.py`, `tests/test_postgres_ai_boundaries.py`, `tests/test_postgres_smtp_boundaries.py` — Enforces transactional credit, AI execution, and SMTP boundary invariants.
- `tests/test_postgres_consent_append_only.py` & `tests/test_postgres_owner_audit_append_only.py` — Verifies immutable append-only audit logs.
- `tests/test_data_retention.py::test_retention_apply_and_hold_on_postgres` — Exercises retention cleanup and legal holds against an isolated PostgreSQL instance.

### 2. Frontend Tests, Linting & Reproducible Build (`changepreneurship-enhanced/`)

```powershell
Set-Location changepreneurship-enhanced
pnpm install --frozen-lockfile
pnpm audit --prod
pnpm run test     # runs node --test (includes landing-pricing, founder-ux-upgrade, journey-dependency-graph, telemetry-matrix, etc.)
pnpm run lint     # runs eslint .
pnpm run build    # runs vite build

# Direct targeted unit suites via node --test (works without rebuilding Vite)
node --test src/components/assessment/founder-ux-upgrade.test.js src/components/assessment/journey-dependency-graph.test.js src/components/landing-pricing.test.js src/components/landing-responsive-navigation.test.js
```

Note: Frontend dependency management uses **`pnpm`** (`pnpm-lock.yaml`, `pnpm-workspace.yaml`), not `npm ci`. CI also validates the compiled Builder recovery graph (`CP_BUILDER_GRAPH=1 pnpm exec vite build --manifest ...` + `node scripts/check-builder-modules.mjs`) and checks that committed `changepreneurship-enhanced/dist/` matches the clean Alpine Docker builder output (`docker build --target build`).

### 3. Isolated Playwright E2E Suites (`run-e2e.ps1` & `playwright/package.json`)

Always run browser suites via `run-e2e.ps1` from the repository root so tests execute inside the isolated `e2e` Compose profile:

```powershell
.\run-e2e.ps1 -Suite smoke      # @smoke fast check
.\run-e2e.ps1 -Suite phase2     # Phase 2 submit & persistence contract
.\run-e2e.ps1 -Suite phase3     # Phase 3 verdict contract
.\run-e2e.ps1 -Suite builder    # Compiled Builder recovery & first-value journey
.\run-e2e.ps1 -Suite phase116   # Phase 116 acceptance suite
.\run-e2e.ps1 -Suite compat     # Chromium, Firefox, and WebKit compatibility (compat.config.js)
.\run-e2e.ps1 -Suite ci         # Full CI browser gate (smoke + phase116 + queue + critical + first-value + builder-modules + compat)
.\run-e2e.ps1 -Suite visual     # @visual screenshot regression
```

Inside `playwright/package.json`, equivalent npm scripts (`test`, `test:smoke`, `test:ci`, `test:compat`, `test:contract`, `test:guard`, `test:visual`) target the running `e2e` container environment.

## GitHub Actions Workflows (`.github/workflows/`)

| Workflow File | Jobs & Purpose |
| --- | --- |
| `.github/workflows/ci.yml` | **`secret-scan`** (`gitleaks` full Git history), **`backend`** (Python 3.15, `pip check`, `pip_audit`, taxonomy parity, Postgres 16 migration & boundary tests, retention drill, `scripts/postgres_backup_restore_drill.py`, full `pytest -n auto`), **`frontend`** (Node `26.13.1`, `pnpm audit --prod`, `test`, `lint`, `build`, builder graph check, Docker `dist/` parity), **`compose-config`** (`docker compose config` env invariants), **`e2e-smoke`** (`./run-e2e.ps1 -Suite ci`), and **`required-check`** (`Repository CI gate`). |
| `.github/workflows/compliance.yml` | **`dependency-compliance`**: Materializes Alpine release wheels (`wheels` & `runtime` targets) and frontend `node_modules`, enforces license allow-lists (`compliance/`), and generates CycloneDX/SPDX SBOM artifacts via `scripts/generate_compliance_artifacts.py`. |
| `.github/workflows/docker-publish.yml` | **`scan-backend`**, **`scan-frontend`** (Trivy container scans), and **`publish`** (GHCR multi-arch/release image publication). |
| `.github/workflows/mvp-infra-checks.yml` | **`backend-import-check`** and **`frontend-build-check`** lightweight PR sanity checks. |
| `.github/workflows/release-please.yml` | **`release-please`**: Automates `CHANGELOG.md`, `VERSION`, and `.release-please-manifest.json` releases. |

## Diagnostics & 4-Pillar Engineering Sweep Status

The repository includes `changepreneurship-backend/src/routes/system_diagnostics.py`, `src/services/scanner_engine/`, `.benchmarks/latest_diagnostic_report.json`, and `changepreneurship-enhanced/src/pages/VADashboardPage.jsx` targeting a 4-pillar quality, speed, resource, and security catalog.

Currently, open engineering Epics (`#231` CI, `#233` Speed, `#234` Resource, `#235` Quality, `#236` Security) track wiring authentic `ruff`, `mypy`, `pytest-cov`, `Semgrep`, `bandit`, `govulncheck`, `squawk`, `Prometheus/Grafana/OTel`, and `promptfoo`/`garak`/`PyRIT` checks while retiring synthetic Go-tool scanner stubs in `src/services/scanner_engine/code_scanners.py`.
