# Dockerized production setup (Caddy + Frontend + Backend + Postgres + Redis)

## Services
- Caddy terminates TLS on :80 and :443
- Postgres 18.6 is bound only to `127.0.0.1:5432`
- Redis 8 has no host port
- Backend (Flask + Gunicorn) is bound only to `127.0.0.1:5000`
- Frontend (NGINX serving the Vite build) is bound only to `127.0.0.1:3000`

## Quick Start
```bash
# From repo root
cp .env.example .env  # adjust if needed
# Set non-placeholder POSTGRES_PASSWORD, REDIS_PASSWORD, SECRET_KEY and
# CADDY_ADMIN_HASH. Compose intentionally refuses blank values.
# When GROQ_API_KEY (or another live LLM key) is set, also set
# LLM_INPUT_EUR_PER_M_TOKEN and LLM_OUTPUT_EUR_PER_M_TOKEN.
# For a genuinely fresh install, explicitly authorize the empty target first.
docker compose up -d postgres
docker compose exec -T -u postgres postgres sh -ec 'touch "$PGDATA/.changepreneurship-postgres18-ready"'
docker compose build
docker compose up -d

# View logs
docker compose logs -f backend
```

Public UI: https://changepreneurship.duckdns.org/
Backend health through the proxy: https://changepreneurship.duckdns.org/api/health

## Isolated Playwright E2E

The `e2e` profile starts a separate Postgres volume, Redis service, backend,
and frontend. It is safe to use deterministic `demo_full` and `draft_phase3`
users because the fixture seed never connects to the application database.
Set `E2E_POSTGRES_PASSWORD`, `E2E_REDIS_PASSWORD`, and `E2E_SECRET_KEY` in the
ignored `.env`, then use the wrapper. It runs the isolated project and removes
its fixture database/cache volumes even when the test command fails:

```powershell
pwsh ./run-e2e.ps1
```

Reports and traces are written under the ignored `graphify-out/` directory.

## Development Hints
- For active backend coding you can still run local virtualenv; compose is mainly for integration.
- DATABASE_URL uses SQLAlchemy psycopg driver.
- Redis is optional; if REDIS_URL missing, code gracefully skips caching.

## Running Alembic Migrations (inside container)
```bash
docker compose exec backend alembic upgrade head
```

## Rebuilding Frontend Only
```bash
docker compose build frontend --no-cache
```

## PostgreSQL 16 data migration

Existing installs must preserve their old `postgres_data` volume and follow
[`docs/POSTGRESQL_16_TO_18_MIGRATION.md`](docs/POSTGRESQL_16_TO_18_MIGRATION.md).
Do not mark an empty PostgreSQL 18 database ready when the old volume contains
data that must be retained.

## Cleanup
```bash
docker compose down
```

This stops the stack and retains database volumes. Remove a named volume only
after verifying a separate backup and obtaining the appropriate data-retention
approval.

## Usage-price configuration

When a live LLM provider is enabled, set `LLM_INPUT_EUR_PER_M_TOKEN` and
`LLM_OUTPUT_EUR_PER_M_TOKEN` to that provider's current EUR cost per million
tokens. The API refuses a live metered call when either is absent, so receipts
cannot silently use an invented price. Changepreneurship bills attributable
provider cost at the configured cost multiplied by 2.5.

## Before a customer launch

- Verify DNS ownership and Caddy certificate issuance for the configured domain.
- Restore a database backup into an isolated environment and verify it before relying on backups.
- Configure monitoring and alerting for the health endpoint, database, Redis and certificate expiry.
- To enable prepaid credit replenishment, configure Stripe live/test keys and register the signed webhook endpoint `/api/v1/billing/stripe/webhook`. The flow uses one-time hosted Checkout, never subscriptions.
