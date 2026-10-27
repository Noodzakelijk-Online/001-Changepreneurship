# Authorized External Deployment Verification Runbook

Repository-controlled deployment prerequisites are complete. This document is
preparation, not proof that a real external environment has been deployed or
verified.

Use a frozen commit and an authorized disposable verification environment. Do
not run test helpers against production founder data. Store browser captures,
headers and command transcripts outside the checkout (or under ignored
`graphify-out/` for a disposable local rehearsal). Never capture secret values.

## Preconditions

- DNS points only to the authorized verification host and TLS issuance is
  possible.
- Secrets are injected by the deployment secret store; they are not copied into
  source control or command-line arguments.
- `ALLOWED_ORIGINS` and `PUBLIC_BASE_URL` are the exact HTTPS application
  origin; `CADDY_SITE_ADDRESS` is the hostname.
- PostgreSQL 18.6, Redis 8.10.2 and ClamAV are reachable according to the
  digest-pinned canonical Compose topology. Existing PostgreSQL 16 data requires
  the separate [16-to-18 migration procedure](POSTGRESQL_16_TO_18.md); never
  attach its data volume directly to PostgreSQL 18.
- `ENABLE_TEST_HELPERS=false`; mock providers and sandbox-only shortcuts are
  disabled.
- A backup destination and a separate isolated restore target are approved.
- Before the first application process starts, ensure
  `OPERATOR_SAFETY_STOP` contains both `ai_provider` and `stripe_checkout` on
  the backend, action worker, and notification-reminder worker. Preserve
  `external_actions` when it is already active. External capabilities are
  opened only by their separate, authorized verification procedures.

For a canonical Compose host, infrastructure dependencies may be started before
the numbered application procedure:

```powershell
docker compose -f docker-compose.yml up -d postgres redis clamav
```

Do not accept application traffic at this point.

## Verification procedure

Set the public origin once; this value is not secret:

```powershell
$Site = 'https://YOUR_DOMAIN'
$Compose = @('-f', 'docker-compose.yml')
```

1. **Validate configuration.**

   ```powershell
   docker compose @Compose config --quiet
   docker compose @Compose run --rm backend python -m flask --app src.main doctor
   ```

   Expected: Compose exits `0`; `doctor` exits `0` and reports production-safe
   database/Redis/scanner configuration without printing connection strings or
   credentials. Any placeholder/test-helper/unsafe-origin failure is a stop.

2. **Run migrations.**

   ```powershell
   docker compose @Compose run --rm backend python migrate_upgrade.py
   ```

   Expected: exit `0`; the supported migrator either bootstraps a truly empty
   schema or upgrades a supported stamped schema. Never replace this with a raw
   stamp of an unknown/non-empty legacy schema.

3. **Verify migration head.**

   ```powershell
   docker compose @Compose run --rm backend python -m flask --app src.main db heads
   docker compose @Compose run --rm backend python -m flask --app src.main db current
   ```

   Expected: one head is printed and `current` identifies that same revision.

   Before any web or worker process starts, run the provider-free legacy Stripe
   purchase identity gate against that migrated database:

   ```powershell
   docker compose @Compose run --rm backend python -m flask --app src.main backfill-stripe-purchase-identities
   ```

   Expected: exit `0`, `stripe_identity_missing_after: 0`, and `status: ok`.
   Any other result blocks service startup. Do not weaken production mode to
   bypass a historical test/live mismatch. Use a verified backup and the
   authorized confirmed repair in the
   [Stripe legacy purchase identity procedure](STRIPE_VERIFICATION_RUNBOOK.md#legacy-purchase-identity-gate),
   then rerun this read-only gate.

4. **Start application services.**

   ```powershell
   docker compose @Compose up -d --build
   docker compose @Compose ps
   ```

   Expected: backend, frontend, Caddy, PostgreSQL, Redis, ClamAV, action worker
   and notification-reminder worker start; health states converge to healthy.
   Run `flask operator-safety-stop-status` (or the equivalent Python module
   invocation) from each affected application runtime and confirm the identical
   valid initial stop set before accepting traffic.

5. **Check liveness.**

   ```powershell
   curl.exe --fail --silent --show-error "$Site/api/health"
   ```

   Expected: HTTP 200 process-liveness response. This alone is not readiness.

6. **Check readiness.**

   ```powershell
   curl.exe --fail --silent --show-error "$Site/api/readiness"
   ```

   Expected: HTTP 200 and ready status. Database/Redis/ClamAV failure must make
   readiness fail closed.

7. **Verify PostgreSQL.**

   ```powershell
   docker compose @Compose exec postgres sh -lc 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
   docker compose @Compose exec backend python -m flask --app src.main doctor
   ```

   Expected: `pg_isready` reports accepting connections and `doctor` keeps the
   database check green.

8. **Verify Redis.**

   ```powershell
   docker compose @Compose exec redis sh -lc 'REDISCLI_AUTH="$REDIS_PASSWORD" redis-cli ping'
   ```

   Expected: `PONG`. Do not print the password itself.

9. **Verify the action worker.**

   ```powershell
   docker compose @Compose ps action-worker
   ```

   Expected: `healthy`. Its healthcheck is backed by the expiring Redis action
   worker heartbeat; a stale/hung worker becomes unhealthy.

10. **Verify the notification/reminder worker.**

    ```powershell
    docker compose @Compose ps notification-reminder-worker
    ```

    Expected: `healthy`. Its independent expiring Redis heartbeat must be
    present; backend readiness is not sufficient proof.

11. **Verify the malware scanner.**

    ```powershell
    docker compose @Compose exec backend python -m flask --app src.main doctor
    ```

    Expected: ClamAV connection/health is green. Production upload scanning is
    fail-closed; do not disable scanning to make readiness green.

12. **Verify the frontend through the production proxy.**

    ```powershell
    curl.exe --fail --silent --show-error --head "$Site/"
    ```

    Expected: HTTPS 200/304 from Caddy → frontend and the security headers from
    `Caddyfile`, including HSTS, CSP, `X-Frame-Options: DENY`,
    `X-Content-Type-Options: nosniff` and the restrictive permissions policy.

13. **Verify HTTPS cookie behavior.** In a browser opened only to `$Site`,
    register/login with the disposable account and inspect the authentication
    response in Network tools.

    Expected: session cookie is `Secure`, `HttpOnly`, `SameSite=Strict`; it is
    not accepted as proof over a plaintext external origin. Record only cookie
    attributes, never cookie values.

14. **Verify Origin/Referer/CSRF behavior.** Use the authenticated disposable
    browser session: perform one normal state-changing operation from `$Site`,
    then repeat the request in the browser/network test harness with an invalid
    `Origin: https://evil.invalid` (or mismatched Referer) and no copied secret
    token.

    Expected: same-origin request succeeds according to its business rules;
    invalid cross-origin request is rejected. Preflight must expose only the
    configured origin/method/header contract.

15. **Register a test founder.** Use the public registration UI with a unique,
    disposable address and synthetic content.

    Expected: account is created without test/demo labelling being confused
    with production and without browser console/server errors.

16. **Log in.** Sign out and sign in again through the public UI.

    Expected: authenticated navigation loads and protected routes reject a
    signed-out browser.

17. **Start an assessment.** Open Assessment and begin the first applicable
    phase using synthetic content.

    Expected: the server creates/loads the owner's assessment state; no local
    browser-only completion is implied.

18. **Save and resume.** Save a distinctive synthetic answer, leave the route,
    refresh/sign back in, and resume.

    Expected: the same server-backed answer/progress is visible after resume.

19. **Complete a deterministic recommendation path.** Continue the disposable
    assessment far enough to obtain a deterministic recommendation without
    requiring a live provider.

    Expected: recommendation/progress is available and is not labelled as a
    real provider result.

20. **Verify dashboard.** Open Dashboard after the assessment changes.

    Expected: current server-backed progress, blockers and next actions agree
    with the completed disposable workflow; partial source failure remains
    visibly partial.

21. **Export user data.** In Account/Privacy settings, request the disposable
    account export and inspect only that user's synthetic data.

    Expected: export is owner-scoped and complete according to the privacy
    contract. Store the export outside the source checkout and delete it after
    evidence extraction.

22. **Verify deletion/recovery on a disposable account.** Create a second
    disposable account, exercise the documented recoverable/blocked states as
    applicable, then request deletion only when no unresolved payment/external
    obligation exists.

    Expected: irreversible deletion is clearly confirmed; blocking obligations
    prevent unsafe erasure; deleted credentials no longer authenticate; no
    other user's records change.

23. **Verify operator stop.** In a controlled maintenance window, add only the
    capability being tested (for example `ai_provider`) to the existing
    `OPERATOR_SAFETY_STOP` set on the backend, action worker, and
    notification-reminder worker. Preserve every other active token and restart
    every affected service. Run `flask operator-safety-stop-status` from each
    affected runtime before exercising the stopped operation.

    Expected: every runtime reports a valid configuration and the same intended
    set; the stopped outbound operation is rejected before provider contact
    with truthful guidance. After the check, remove only the test token unless
    it was active before the check, restore the complete recorded prior set,
    restart every affected service, and repeat the status check. Never clear the
    whole setting to recover one capability.

24. **Run backup.** Follow the exact guarded command in `docs/OPERATOR_RUNBOOK.md`
    using process-scoped source/target passwords and hostname-verified TLS.

    Expected: stream checksum and non-sensitive manifest are produced; no
    plaintext dump is written into the checkout.

25. **Restore into an isolated target.** Use
    `scripts/postgres_backup_restore_drill.py` with a new target named
    `changepreneurship_restore_drill_*` and the required explicit confirmation.

    Expected: target identity, migration revision, per-table counts, sequence
    state, manifest checksum, dump SHA-256 and sentinel verify; only the newly
    created verified target is dropped by cleanup.

26. **Verify rollback procedure.** Follow
    `docs/RELEASE_CANARY_ROLLBACK.md` without destructive production shortcuts:
    confirm the previous immutable image/commit is addressable, backup is
    verified, migration compatibility is understood, abort thresholds are
    documented, and the rollback command/promotion path is ready.

    Expected: rollback is executable without inventing a schema downgrade or
    discarding current founder data. Record `rollback_readiness`, not a rollback
    claim unless one was actually executed.

27. **Verify no secret/runtime artifact entered source control.** From the
    repository root after the verification captures are stored outside it:

    ```powershell
    git status --short --untracked-files=all
    git diff --check
    git ls-files | Select-String -Pattern '(\.env$|\.db$|\.sqlite|playwright-report|test-results|uploads|\.log$)'
    ```

    Expected: no verification secret, database, upload, browser report, runtime
    log or founder export is tracked; `git diff --check` exits `0`. Investigate
    any match rather than assuming it is safe.

## Persistence, restart and recovery expectations

- PostgreSQL and Redis data use named volumes in the canonical Compose stack;
  application containers are disposable.
- Upload processing is bounded/in-memory; do not rely on an application
  container filesystem as durable founder storage.
- Backend readiness fails closed on required production dependencies.
- Worker heartbeat expiry detects a hung/stopped action or reminder worker.
- Restarting a worker must recover only lease-expired/retryable durable work and
  preserve idempotency/receipt state.
- Images and major infrastructure dependencies in `docker-compose.yml` are
  digest-pinned; compliance generation records dependency licenses/SBOM inputs.

## Evidence record

Copy `docs/evidence/deployment-verification-template.json` to the approved
evidence store and populate exact commit SHA, deployment/environment IDs, UTC
timestamp, migration revision, aggregate Stripe identity-gate result,
health/readiness, critical path, backup/restore, security headers, workers,
warnings, rollback readiness and operator identifier. The
`service_image_versions` object must contain exactly these eight keys:

- `postgres`
- `redis`
- `clamav`
- `backend`
- `action-worker`
- `notification-reminder-worker`
- `frontend`
- `caddy`

Every value must be `sha256:<64 lowercase hex>`. Use the deployed image digest
when available; otherwise hash the exact immutable platform revision and record
that SHA-256 value. Never record a mutable tag, branch, environment alias, or
plain revision string. Set `external_proof_performed` to `true` only after all
applicable numbered checks were executed against those exact eight deployed
artifacts in the real authorized environment. A failed required check blocks
deployment approval even when the record format validates.

Validate it without moving it into source control:

```powershell
Set-Location changepreneurship-backend
$TrustedCommitSha = (Read-Host 'Trusted exact candidate commit SHA').Trim()
if ($TrustedCommitSha -cnotmatch '^[0-9a-f]{40}$') { throw 'Invalid commit SHA' }
python validate_external_evidence.py deployment C:\approved-evidence\deployment.json `
  --expected-commit-sha $TrustedCommitSha `
  --max-age-seconds 86400
```

Obtain the SHA from the trusted release record and independently confirm it is
the clean, frozen candidate required above; never copy it from the evidence
being validated. The example accepts evidence no more than 24 hours old.
