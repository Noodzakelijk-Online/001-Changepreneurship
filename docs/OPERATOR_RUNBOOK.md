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
docker compose exec backend python migrate_upgrade.py
```

Local backend:

```powershell
cd changepreneurship-backend
python migrate_upgrade.py
```

`migrate_upgrade.py` is the only supported production bootstrap/upgrade entry
point. It creates and stamps a truly empty schema atomically. Existing schemas
must already be versioned at `workspace_action_review_queue` or a descendant;
non-empty unversioned schemas, older/unknown revisions, and revision metadata
without application tables fail closed for operator review.

The Render Blueprint runs this same idempotent migrator as a pre-deploy command
for the web service and both workers. The migrator holds a PostgreSQL advisory
lock across inspection, bootstrap, and upgrade, so concurrent Render hooks
serialize and each service rollout stops if its own migration check fails.
Docker Compose remains separate: its workers wait for backend readiness after
the backend performs the migration during startup.

Do not use raw `flask db upgrade` to bootstrap an empty database and do not
stamp a legacy schema by inference. The historical Alembic chain contains an
incomplete legacy branch. For an unsupported database, preserve a verified
backup and prepare a separately reviewed baseline migration before retrying.

## PostgreSQL Backup And Restore Drill

Run this only as an authorized operator during a read-only maintenance window.
Never copy founder data into a developer machine or a shared test environment.
The executable drill streams the dump directly from `pg_dump` into the isolated
restore while computing its SHA-256; it never writes founder data into the
checkout or another plaintext dump file. Scheduled backups must go directly to
encrypted, access-controlled storage outside the checkout.

Install matching PostgreSQL client tools, then provide both passwords only
through process variables. Remote connections require hostname-verified TLS and
an explicit trusted CA file. Do not place credentials in arguments or print
them:

```powershell
$env:BACKUP_DRILL_SOURCE_PASSWORD = '<source password>'
$env:BACKUP_DRILL_TARGET_PASSWORD = '<isolated target server password>'
$env:BACKUP_DRILL_SOURCE_SSLROOTCERT = 'C:\protected\source-ca.pem'
$env:BACKUP_DRILL_TARGET_SSLROOTCERT = 'C:\protected\target-ca.pem'
$env:BACKUP_DRILL_COMMAND_TIMEOUT_SECONDS = '1800'
python scripts/postgres_backup_restore_drill.py `
  --source-host db.internal `
  --source-port 5432 `
  --source-database changepreneurship `
  --source-user backup_operator `
  --source-sslmode verify-full `
  --target-host restore-db.internal `
  --target-port 5432 `
  --target-database changepreneurship_restore_drill_20260728 `
  --target-user restore_operator `
  --target-sslmode verify-full `
  --confirm-target-database changepreneurship_restore_drill_20260728
```

The source and target database names must be explicit and distinct. The target
must begin with `changepreneurship_restore_drill_`, must not already exist, and
must be repeated with `--confirm-target-database`. `sslmode=disable` is accepted
only for a literal loopback host in disposable local/CI tests; remote endpoints
must use `verify-full`. The script never creates, updates, or deletes source
objects. It appends a deterministic non-sensitive sentinel to the dump stream,
creates the isolated target from `template0`, restores in one transaction, and
verifies the database identity, Alembic revision, exact per-table row counts,
sequence state, row-count/sequence manifest checksum, dump SHA-256, and
sentinel.
It drops only a newly created target whose identity was verified; if identity
verification fails, it leaves the database in place for an operator to inspect
rather than risk dropping an ambiguous target.

Record the command result, target, timestamp, source maintenance window,
revision, aggregate counts, and checksums in the change log. A successful drill
does not authorize restoring over production. Clear both password process
variables, both trusted-CA process variables, and the timeout process variable
immediately after the drill.

## Tests

```powershell
cd changepreneurship-backend
python -m pytest tests -q
cd ..\changepreneurship-enhanced
pnpm install --frozen-lockfile
pnpm run test
pnpm run lint
pnpm run build
$distChanges = git status --porcelain --untracked-files=all -- dist
if ($distChanges) {
    $distChanges
    throw 'Tracked production bundle is stale.'
}
```

Run the isolated browser suites from the repository root as documented under
**E2E Fixtures**. Do not bypass the wrapper with a raw Playwright command.

## Backend Self-Diagnostic

Run this before local troubleshooting or after deployment. In every mode it
checks database reachability and confirms that production is not configured
with test helpers. In production it also checks Redis and ClamAV without
printing connection strings, keys, or founder data. A failure is a stop signal,
not a reason to bypass a dependency:

```powershell
cd changepreneurship-backend
python -m flask --app src.main doctor
```

Platform-wide diagnostics are deliberately unavailable through the founder API
until the product has a real administrator authorization model. Do not use a
founder session as an operator credential.

`/api/health` is process liveness only. `/api/readiness` additionally checks
the database and, in production, Redis plus the configured ClamAV daemon; it
returns only `{"status":"not_ready"}` with HTTP 503 on failure. The Compose
backend healthcheck uses readiness. The separate `action-worker` has its own
Redis heartbeat healthcheck, so a healthy web process is never used as proof
that approved actions are being consumed. Wait for all three before accepting
traffic that can approve live work.

The `notification-reminder-worker` is a separate database worker. It starts
only after backend readiness, which occurs after the backend migration command;
do not replace it with a web-process timer or start it before migrations.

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

The command intentionally repairs only fields that are derived solely from the
immutable credit ledger. It reports account and mismatch counts without owner
identifiers. A ledger row with a broken owner/account relationship, a payment
provider disagreement, or an ambiguous external delivery is not auto-repaired:
preserve the record, stop the affected integration, and use the incident and
provider-reconciliation procedure instead.

## Cross-Record Integrity Audit

Run the read-only audit before any data remediation. It checks assessment
completion/progress state, workspace owner memberships, review-queue ownership,
and action lifecycle/timestamp invariants. It emits only aggregate counts and
fails when operator review is needed:

```powershell
cd changepreneurship-backend
python -m flask --app src.main audit-data-integrity
```

This command has no `--apply` option. Do not repair user-owned, audit, action,
review, provider, or payment records by script. Write an operator-reviewed
remediation plan that identifies the invariant, source-of-truth record,
authorization, backup reference, expected change, and post-change verification.
Only `reconcile-credits --apply --confirm RECONCILE_CREDITS` may repair its
ledger-derived balance fields automatically.

## E2E Fixtures

Test helpers are for non-production environments only. The supported local
Playwright path is the isolated `e2e` Compose profile, which uses its own
database, cache, backend, and frontend. From the repository root, run:

```powershell
pwsh ./run-e2e.ps1 -Suite all
pwsh ./run-e2e.ps1 -Suite compat
```

The wrapper disables repository dotenv loading, supplies disposable process-scoped E2E
credentials, uses a dedicated Compose project, and removes its fixture volumes
in `finally`, so repeated runs start from clean state.
Production startup fails when `ENABLE_TEST_HELPERS=true`; do not seed the
production `backend` service.

## Emergency Stop

- Stop public traffic at Caddy/reverse proxy.
- Rotate provider API keys if a key leak is suspected.
- Disable LLM use with `USE_LLM=false` if provider behavior is failing.
- Stop the stack with `docker compose down` for local incidents.
