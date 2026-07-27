# Operator Runbook

## Local Docker Start

```powershell
copy .env.example .env
docker compose up -d --build
docker compose ps
curl http://127.0.0.1:5000/api/readiness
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

## PostgreSQL Backup And Restore Drill

Run this only as an authorized operator. Store the resulting dump outside the
repository in encrypted, access-controlled backup storage; never copy founder
data into a developer machine or a shared test environment. Record the backup
timestamp and the migration revision with the backup.

Create a portable PostgreSQL dump without placing it in the checkout:

```bash
docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB"' \
  > /srv/changepreneurship-backups/changepreneurship-YYYYMMDDTHHMMSS.dump
```

At least once before launch, restore a recent dump into an isolated,
non-production database. Set `POSTGRES_RESTORE_DATABASE` to that isolated
database name; the guard below refuses to overwrite the configured application
database. Do not point it at production.

```bash
cat /srv/changepreneurship-backups/changepreneurship-YYYYMMDDTHHMMSS.dump | \
docker compose exec -T -e POSTGRES_RESTORE_DATABASE postgres sh -c '
  test -n "$POSTGRES_RESTORE_DATABASE" && test "$POSTGRES_RESTORE_DATABASE" != "$POSTGRES_DB" || {
    echo "Refusing an empty or application-database restore target" >&2; exit 1;
  }
  createdb -U "$POSTGRES_USER" "$POSTGRES_RESTORE_DATABASE" 2>/dev/null || true
  pg_restore --clean --if-exists --no-owner -U "$POSTGRES_USER" \
    -d "$POSTGRES_RESTORE_DATABASE"
'
```

Verify the restored database without exposing founder records:

```bash
docker compose exec -T -e POSTGRES_RESTORE_DATABASE postgres sh -c '
  psql -U "$POSTGRES_USER" -d "$POSTGRES_RESTORE_DATABASE" -c "select version_num from alembic_version" &&
  psql -U "$POSTGRES_USER" -d "$POSTGRES_RESTORE_DATABASE" -c "select count(*) as users from \"user\""
'
```

Record the dump checksum, restore target, migration revision, row-count result,
and operator in the incident/change log. A successful restore drill does not
authorize restoring over the production database; that requires a separately
approved incident procedure.

## Tests

```powershell
cd changepreneurship-backend
python -m pytest tests -q
cd ..\changepreneurship-enhanced
pnpm install --frozen-lockfile
pnpm run build
```

## Backend Self-Diagnostic

Run this before local troubleshooting or after deployment. It verifies database
reachability and confirms that production is not configured with test helpers:

```powershell
cd changepreneurship-backend
python -m flask --app src.main doctor
```

Platform-wide diagnostics are deliberately unavailable through the founder API
until the product has a real administrator authorization model. Do not use a
founder session as an operator credential.

## Credit Reconciliation And Repair

The immutable credit ledger is the source of truth for denormalized account
balances and current-cycle spend. Start with a non-mutating check; it reports
only aggregate counts, not founder data:

```powershell
cd changepreneurship-backend
python -m flask --app src.main reconcile-credits
```

If it reports mismatches, take a verified backup and investigate the related
deployment/payment incident. To repair only the derived balance and
`monthly_spend` values from the ledger, use the explicit confirmation:

```powershell
python -m flask --app src.main reconcile-credits --apply --confirm RECONCILE_CREDITS
```

Do not use this command to correct provider charges, create credits, or edit
ledger receipts. Those require the payment-provider and incident procedures.

## E2E Fixtures

Test helpers are for non-production environments only. The supported local
Playwright path is the isolated `e2e` Compose profile, which uses its own
database, cache, backend, and frontend. Set `E2E_POSTGRES_PASSWORD`,
`E2E_REDIS_PASSWORD`, and `E2E_SECRET_KEY` in the ignored `.env`, then run
`pwsh ./run-e2e.ps1`. The wrapper uses a dedicated Compose project and removes
its fixture volumes in `finally`, so repeated runs start from clean state.
Production startup fails when `ENABLE_TEST_HELPERS=true`; do not seed the
production `backend` service.

## Emergency Stop

- Stop public traffic at Caddy/reverse proxy.
- Rotate provider API keys if a key leak is suspected.
- Disable LLM use with `USE_LLM=false` if provider behavior is failing.
- Stop the stack with `docker compose down` for local incidents.
