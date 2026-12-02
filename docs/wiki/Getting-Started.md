# Getting Started

This guide covers running **Changepreneurship** locally via Docker Compose as well as running the Flask backend, React frontend, and isolated Playwright E2E test stack independently.

## Prerequisites

| Component | Verified Version / Requirement | Source Reference |
| --- | --- | --- |
| **Docker & Compose** | Docker Engine with `docker compose` v2 | `docker-compose.yml` |
| **Python** | `3.15` (`3.15.2` in container; pinned `pip==26.2.1`) | `changepreneurship-backend/Dockerfile`, `constraints-py315.txt` |
| **Node.js & pnpm** | Node `26.13.1` with Corepack / pinned `pnpm` | `.github/workflows/ci.yml`, `changepreneurship-enhanced/package.json` |
| **Database (Docker)** | `PostgreSQL 18.6` (built from `./postgres`) | `docker-compose.yml`, `postgres/` |
| **Shell Tooling** | PowerShell (`pwsh`) for `run-e2e.ps1` / Windows helpers | `run-e2e.ps1` |

> **Resource note:** The full Compose stack launches `postgres`, `redis`, `clamav` (up to `1536m` RAM limit for virus signatures), `backend`, `action-worker`, `notification-reminder-worker`, `frontend`, and `caddy`. Allow up to 120 seconds on first boot for ClamAV signature loading (`start_period: 120s`).

## 1. Clone and Configure `.env`

```powershell
git clone https://github.com/Noodzakelijk-Online/001-Changepreneurship.git
Set-Location 001-Changepreneurship
Copy-Item .env.example .env
```

Before starting Docker Compose, replace **every** `CHANGE_ME_*` placeholder in `.env` (never commit `.env` to Git). In production mode (`FLASK_ENV=production`), `changepreneurship-backend/src/utils/production_config.py` fails closed if any secret contains `change_me`, `placeholder`, `dev-only`, or `insecure`.

Generate strong values using Python and Caddy:

```powershell
# Generate POSTGRES_PASSWORD, REDIS_PASSWORD, and SECRET_KEY
python -c "import secrets; print(secrets.token_hex(32))"
python -c "import secrets; print(secrets.token_urlsafe(64))"

# Generate a 32-byte URL-safe Base64 Fernet ENCRYPTION_KEY
python -c "import base64, secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode('ascii'))"

# Generate CADDY_ADMIN_HASH for /redis-ui/* basic auth
docker run --rm caddy:2-alpine caddy hash-password --plaintext "YOUR_STRONG_ADMIN_PASSWORD"
```

For local-only testing over HTTP on `127.0.0.1`, keep `ENABLE_TEST_HELPERS=false` in production Compose, or run the isolated `e2e` profile (see Step 4).

## 2. Start the Full Stack with Docker Compose

Validate variable interpolation first, then build and start the core stack:

```powershell
docker compose -f docker-compose.yml config --quiet
docker compose -f docker-compose.yml up -d --build
docker compose -f docker-compose.yml ps
```

Verify backend readiness and frontend availability:

```powershell
curl http://127.0.0.1:5000/api/health
curl http://127.0.0.1:5000/api/readiness
```

Exposed local endpoints:
- **Frontend SPA (nginx)**: `http://127.0.0.1:3000`
- **Backend API (Flask)**: `http://127.0.0.1:5000`
- **Caddy Edge Proxy**: ports `80` and `443`
- **PostgreSQL 18.6**: `127.0.0.1:5432` (loopback-only; Redis and ClamAV remain internal to `changepreneurship-network`)

## 3. Run Backend & Frontend Natively for Fast Iteration

### Backend (`changepreneurship-backend/`)

Plain in-memory SQLite URLs are supported for isolated development and unit tests (`changepreneurship-backend/src/main.py` auto-creates SQLite tables when `AUTO_CREATE_SQLITE_SCHEMA` is enabled outside migration commands).

```powershell
Set-Location changepreneurship-backend
python -m pip install --upgrade pip==26.2.1 -c constraints-py315.txt
python -m pip install -r requirements.txt -r requirements-test.txt -c constraints-py315.txt
$env:FLASK_SKIP_DOTENV = "1"
python run_dev.py
```

When targeting a PostgreSQL database locally, always bootstrap/upgrade via `python migrate_upgrade.py` rather than raw `flask db upgrade`.

### Frontend (`changepreneurship-enhanced/`)

```powershell
Set-Location changepreneurship-enhanced
corepack enable
pnpm install --frozen-lockfile
pnpm run dev:5173
```

Vite serves the React 19 SPA at `http://localhost:5173` and proxies `/api` requests to the backend when `VITE_API_BASE_URL` is configured or left to default dev proxy rules.

## 4. Run Isolated Playwright E2E Tests

The `e2e` profile in `docker-compose.yml` creates completely separate `postgres-e2e`, `redis-e2e`, `backend-e2e`, `action-worker-e2e`, `frontend-e2e`, `fixture-seed`, and `playwright` containers so deterministic test fixtures never touch your normal database:

```powershell
.\run-e2e.ps1 -Suite smoke
.\run-e2e.ps1 -Suite ci
```

`run-e2e.ps1` generates ephemeral credentials in memory, selects a non-overlapping subnet, runs `e2e-config-guard`, seeds fixtures (`seed_demo_full.py`, `seed_draft_phase3.py`, `seed_action_lifecycle.py`), executes Playwright, and writes reports under `graphify-out/`.

## Common Pitfalls

- **PostgreSQL 16 vs. 18.6 volumes**: `docker-compose.yml` runs PostgreSQL 18.6 (`PGDATA=/var/lib/postgresql/18/docker`) guarded by `scripts/postgres18-volume-preflight.sh`. Do not mount an unmigrated PostgreSQL 16 data directory directly.
- **`ENABLE_TEST_HELPERS` in production**: `changepreneurship-backend/src/main.py` refuses to start if `FLASK_ENV=production` and `ENABLE_TEST_HELPERS=true`.
- **Raw `flask db upgrade` on empty DBs**: The Alembic history includes a legacy branch; always use `changepreneurship-backend/migrate_upgrade.py` for empty-database bootstrapping.
- **Missing LLM pricing rates**: Configuring `GROQ_API_KEY` or another provider key without setting both `LLM_INPUT_EUR_PER_M_TOKEN` and `LLM_OUTPUT_EUR_PER_M_TOKEN` causes fail-closed startup/execution rejection.
