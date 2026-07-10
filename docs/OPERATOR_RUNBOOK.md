# Operator Runbook

## Local Docker Start

```powershell
copy .env.example .env
docker compose up -d --build
docker compose ps
curl http://127.0.0.1:5000/api/health
```

Fill `.env` with real generated secrets before any non-local deployment.

## Migrations

Inside Docker:

```powershell
docker compose exec backend flask db upgrade
```

Local backend:

```powershell
cd changepreneurship-backend
python migrate_upgrade.py
```

## Tests

```powershell
cd changepreneurship-backend
python -m pytest tests -q
cd ..\changepreneurship-enhanced
pnpm install --frozen-lockfile
pnpm run build
```

## E2E Fixtures

Test helpers are for non-production environments only. Production startup fails when `ENABLE_TEST_HELPERS=true`.

## Emergency Stop

- Stop public traffic at Caddy/reverse proxy.
- Rotate provider API keys if a key leak is suspected.
- Disable LLM use with `USE_LLM=false` if provider behavior is failing.
- Stop the stack with `docker compose down` for local incidents.
