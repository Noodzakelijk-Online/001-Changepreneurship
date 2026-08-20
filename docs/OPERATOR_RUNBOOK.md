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

The Render Blueprint runs this same idempotent migrator followed by the
provider-free Stripe purchase identity gate as a pre-deploy command for the web
service and both workers. The migrator holds a PostgreSQL advisory lock across
inspection, bootstrap, and upgrade, so concurrent Render hooks serialize. Each
service rollout stops if its migration check or identity gate fails. Docker
Compose remains separate: its workers wait for backend readiness after the
backend performs both gates during startup.

Do not use raw `flask db upgrade` to bootstrap an empty database and do not
stamp a legacy schema by inference. The historical Alembic chain contains an
incomplete legacy branch. For an unsupported database, preserve a verified
backup and prepare a separately reviewed baseline migration before retrying.

## Legacy Stripe Purchase Identity Gate

Run the read-only gate after migration and before every web or worker start:

```powershell
cd changepreneurship-backend
python -m flask --app src.main backfill-stripe-purchase-identities
```

Exit `0` requires `stripe_identity_missing_after: 0` and `status: ok`. A
nonzero result blocks release. If a trusted legacy database needs repair, first
record a verified backup and obtain authorization for provider reconciliation.
Then run the narrowly confirmed, resumable repair and repeat the dry gate:

```powershell
python -m flask --app src.main backfill-stripe-purchase-identities `
  --apply `
  --confirm BACKFILL_STRIPE_PURCHASE_IDENTITIES
python -m flask --app src.main backfill-stripe-purchase-identities
```

Apply mode verifies the stored Checkout Session, opaque local reference,
credits, amount, currency, paid state, test/live mode, PaymentIntent and latest
Charge before persisting only the missing provider routing identities. It emits
aggregate counts only. Do not run it against an untrusted database, bypass a
mode mismatch, or start services before the final dry gate passes. The complete
procedure is in
[`STRIPE_VERIFICATION_RUNBOOK.md`](STRIPE_VERIFICATION_RUNBOOK.md#legacy-purchase-identity-gate).

## PostgreSQL Backup And Restore Drill

Run this only as an authorized operator during a read-only maintenance window.
Never copy founder data into a developer machine or a shared test environment.
The executable drill streams `pg_dump` into a confirmed disposable target
database/cluster while computing its SHA-256; it never writes founder data into
the checkout or another plaintext dump file. Scheduled backups must go directly
to encrypted, access-controlled storage outside the checkout.

Install matching PostgreSQL client tools. Prefer protected secret-store
injection directly into the drill process. If an authorized operator must enter
the passwords interactively, use a secure prompt so neither value enters
PSReadLine history; never type a literal password in an `$env:` assignment,
command argument, transcript, or log. The conversion below exposes each value
only to the current process environment and immediately zeroes its unmanaged
buffer. Remote connections require hostname-verified TLS and an explicit
trusted CA file:

```powershell
function Set-ProcessSecretFromPrompt {
    param(
        [Parameter(Mandatory)] [string] $Name,
        [Parameter(Mandatory)] [string] $Prompt
    )
    $secureValue = Read-Host $Prompt -AsSecureString
    $secretPointer = [IntPtr]::Zero
    try {
        $secretPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR(
            $secureValue
        )
        [Environment]::SetEnvironmentVariable(
            $Name,
            [Runtime.InteropServices.Marshal]::PtrToStringBSTR($secretPointer),
            'Process'
        )
    }
    finally {
        if ($secretPointer -ne [IntPtr]::Zero) {
            [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($secretPointer)
        }
        $secureValue.Dispose()
    }
}

Set-ProcessSecretFromPrompt `
  -Name 'BACKUP_DRILL_SOURCE_PASSWORD' `
  -Prompt 'Source database password'
Set-ProcessSecretFromPrompt `
  -Name 'BACKUP_DRILL_TARGET_PASSWORD' `
  -Prompt 'Isolated target database password'
Remove-Item Function:Set-ProcessSecretFromPrompt

$env:BACKUP_DRILL_SOURCE_SSLROOTCERT = 'C:\protected\source-ca.pem'
$env:BACKUP_DRILL_TARGET_SSLROOTCERT = 'C:\protected\target-ca.pem'
$env:BACKUP_DRILL_COMMAND_TIMEOUT_SECONDS = '1800'
$env:BACKUP_DRILL_TARGET_CONFIRMED_DISPOSABLE = 'true'
$env:BACKUP_DRILL_TARGET_CLUSTER_CONFIRMED_DISPOSABLE = 'true'
$targetDatabase = "changepreneurship_restore_drill_$(& python -c 'import secrets; print(secrets.token_hex(12))')"
python scripts/postgres_backup_restore_drill.py `
  --source-host db.internal `
  --source-port 5432 `
  --source-database changepreneurship `
  --source-user backup_operator `
  --source-sslmode verify-full `
  --target-host restore-db.internal `
  --target-port 5432 `
  --target-database $targetDatabase `
  --target-user restore_operator `
  --target-sslmode verify-full `
  --confirm-target-database $targetDatabase
```

The source and target database names must be explicit and distinct. The target
must begin with `changepreneurship_restore_drill_`, end in exactly 24 lowercase
hex characters, not already exist, and be repeated with
`--confirm-target-database`. `BACKUP_DRILL_TARGET_CONFIRMED_DISPOSABLE=true`
and `BACKUP_DRILL_TARGET_CLUSTER_CONFIRMED_DISPOSABLE=true` are always
required.

The script compares source and target PostgreSQL 16 cluster identities through
`pg_control_system().system_identifier`. A production-source drill requires a
separately attested disposable target cluster; do not set the source-cluster or
same-cluster test flags. Same-cluster execution is permitted only when both
hosts are literal loopback and the entire shared cluster is disposable for the
test. That narrow test path additionally requires:

```powershell
$env:BACKUP_DRILL_SOURCE_CLUSTER_CONFIRMED_DISPOSABLE = 'true'
$env:BACKUP_DRILL_ALLOW_SAME_CLUSTER_FOR_DISPOSABLE_TESTS = 'true'
```

`sslmode=disable` is accepted only for literal loopback disposable tests;
remote endpoints must use `verify-full`. The script never mutates source
objects. It appends a deterministic non-sensitive sentinel, creates the target
from `template0`, restores in one transaction, and verifies database identity,
Alembic revision, per-table row counts, sequence state, the aggregate manifest,
dump SHA-256, and sentinel proof.

The target is claimed by database name, OID, and a random-token digest and is
reverified around cleanup. Cleanup may report only `dropped`, `quarantined`,
`retained_ambiguous`, or `not_created`. When safe deletion cannot finish, it
fences the verified target, terminates only target-OID sessions, and reports a
sanitized structured operator action. Ambiguous ownership never authorizes
destructive cleanup. External TTL cleanup remains required for `SIGKILL`, host
loss, or administrator loss.

Record the structured result, target, timestamp, source maintenance window,
`backup_kind`, `cluster_isolation`, `cleanup_status`, revision, aggregate
counts, dump checksum, and separate sentinel checksum. A truthful local result
must keep `backup_kind: live_logical_stream`,
`retained_artifact_verified: false`, and
`ownership_and_acl_verified: false`. It proves neither retained-artifact
retrieval/decryption/age/ACL nor restoration under the application role; those
remain a separate authorized retained-backup rehearsal. A successful drill
does not authorize restoring over production.

Before launch, the separate retained-backup rehearsal must retrieve the
retained artifact from access-controlled storage, verify its retention age and
ACL, decrypt it through approved operator access, restore it to an isolated
disposable target, and verify application access under the application role.
Record only sanitized evidence. A local logical-stream drill result must never
be used to mark this retained-backup launch gate complete.

Clear both password variables, both trusted-CA variables, the timeout, all four
confirmation/opt-in variables, and the generated target variable immediately
after the drill. Clearing a variable does not remove a secret previously typed
as a literal from PSReadLine history, which is why literal secret assignments
are prohibited above:

```powershell
$drillEnvironmentVariables = @(
    'BACKUP_DRILL_SOURCE_PASSWORD'
    'BACKUP_DRILL_TARGET_PASSWORD'
    'BACKUP_DRILL_SOURCE_SSLROOTCERT'
    'BACKUP_DRILL_TARGET_SSLROOTCERT'
    'BACKUP_DRILL_COMMAND_TIMEOUT_SECONDS'
    'BACKUP_DRILL_TARGET_CONFIRMED_DISPOSABLE'
    'BACKUP_DRILL_TARGET_CLUSTER_CONFIRMED_DISPOSABLE'
    'BACKUP_DRILL_SOURCE_CLUSTER_CONFIRMED_DISPOSABLE'
    'BACKUP_DRILL_ALLOW_SAME_CLUSTER_FOR_DISPOSABLE_TESTS'
)
foreach ($variableName in $drillEnvironmentVariables) {
    [Environment]::SetEnvironmentVariable($variableName, $null, 'Process')
}
Remove-Variable targetDatabase -ErrorAction SilentlyContinue
Remove-Variable drillEnvironmentVariables -ErrorAction SilentlyContinue
Remove-Variable variableName -ErrorAction SilentlyContinue
```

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
Redis heartbeat healthcheck, and the `notification-reminder-worker` has its own
expiring Redis heartbeat healthcheck. A healthy web process is therefore never
used as proof that either worker is consuming durable work. Wait for backend,
both workers, Redis and ClamAV to be healthy before accepting traffic that
depends on them.

The `notification-reminder-worker` is a separate database worker. It starts
only after backend readiness, which occurs after the backend migration command;
do not replace it with a web-process timer or start it before migrations. A
stale/missing reminder-worker heartbeat is an operator stop signal even if the
backend itself remains ready.

For an authorized proof against a real external environment, follow
[`DEPLOYMENT_VERIFICATION_RUNBOOK.md`](DEPLOYMENT_VERIFICATION_RUNBOOK.md). It
is the single 27-step deployment evidence procedure and must not be marked
performed from local Compose results alone.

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
review, provider, or payment records with general-purpose scripts. Write an
operator-reviewed remediation plan that identifies the invariant,
source-of-truth record, authorization, backup reference, expected change, and
post-change verification. The only narrow scripted repairs are
`reconcile-credits --apply --confirm RECONCILE_CREDITS` for ledger-derived
balance fields and the separately backed-up, provider-verified, confirmed
`backfill-stripe-purchase-identities` procedure above.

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

The final disposable production-mode and browser rehearsal, including expected
and actual results for migrations, readiness, both worker heartbeats, safety
stops, founder paths, and cleanup, is recorded in
[`FINAL_OPERATOR_READINESS_TEST.md`](FINAL_OPERATOR_READINESS_TEST.md).

## Emergency Stop

- Stop public traffic at Caddy/reverse proxy.
- Rotate provider API keys if a key leak is suspected.
- In the protected configuration for the backend, action worker, and
  notification-reminder worker, add only the affected capability token to
  `OPERATOR_SAFETY_STOP`: `ai_provider`, `external_actions`, or
  `stripe_checkout`. Preserve every other active token. Use `all` by itself
  only when every capability must stop.
- Restart every affected service, then run
  `flask operator-safety-stop-status` (or the equivalent Python module
  invocation) from each affected runtime. Continue only when
  each reports a valid configuration and exactly the intended active set.
- During recovery, remove only the cleared capability token, preserve all other
  active tokens, restart every affected service, and repeat the status check
  before reopening traffic. Follow
  [`OPERATOR_SAFETY_STOP.md`](OPERATOR_SAFETY_STOP.md) for the complete
  activation and recovery procedure.
- Stop the stack with `docker compose down` for local incidents.

## External proof runbooks

- Provider readiness and the eventual one authorized call:
  [`PROVIDER_VERIFICATION_RUNBOOK.md`](PROVIDER_VERIFICATION_RUNBOOK.md).
- Real deployment verification:
  [`DEPLOYMENT_VERIFICATION_RUNBOOK.md`](DEPLOYMENT_VERIFICATION_RUNBOOK.md).
- Stripe identity gate and authorized real-event verification:
  [`STRIPE_VERIFICATION_RUNBOOK.md`](STRIPE_VERIFICATION_RUNBOOK.md).
- Independent non-technical-user protocol:
  [`NON_TECHNICAL_USER_VALIDATION.md`](NON_TECHNICAL_USER_VALIDATION.md).

These procedures prepare external proof; their existence is not external
proof. Sanitized machine-readable templates live under `docs/evidence/` and
can be checked with `changepreneurship-backend/validate_external_evidence.py`.
