# Release, Canary, And Rollback Procedure

## Preconditions

- Required CI checks are green for the exact commit/image being deployed.
- A verified backup and current Alembic revision are recorded.
- Production configuration passes startup validation; test helpers and sandbox
  execution are disabled.
- An operator owns monitoring, customer communication, and rollback authority.

## Canary

1. Build and record the immutable image/commit identifier; do not deploy an
   unrecorded local worktree.
2. For a manual or Compose rollout, apply migrations once before starting the
   new services. For Render, the web service and both workers each run the same
   idempotent, advisory-lock-serialized migrator before their own rollout, so
   no service can start new code after a failed or stale-schema check. Then
   deploy one canary instance or route only a small internal/non-sensitive
   cohort to the new revision.
3. For at least 30 minutes, monitor readiness, 5xx/429 rate, auth failures,
   database/Redis errors, provider fallback/refund behaviour, and action
   execution outcomes.
4. Run registration, a privacy export, a non-provider assessment flow, and the
   health/readiness checks with a designated canary account.
5. Promote only when there is no unexpected security, privacy, billing, or
   availability regression. Record the decision, operator, time, revision, and
   observed metrics.

## Abort And Rollback

Abort immediately for unauthorized data access, secret exposure, duplicate or
incorrect credits, unapproved external actions, migration error, elevated 5xx,
or failed readiness. Do not wait for the 30-minute observation window.

1. Stop promotion and route traffic back to the previous known-good image.
2. Verify `/api/health` and `/api/readiness` on the restored revision.
3. If the issue involves credentials, provider/billing, or outbound actions,
   apply the relevant emergency-stop and credential-rotation runbook before
   reopening traffic.
4. **Do not blindly downgrade migrations.** Restore an isolated backup or use
   a reviewed forward repair unless the migration has an explicitly rehearsed
   downgrade path.
5. Preserve redacted logs/metrics, notify the accountable owner, and document
   the incident before retrying the release.

## Completion Evidence

Record the commit/image, migration revision, backup identifier, canary start
and end, monitors reviewed, test-account results, rollout decision, rollback
decision if any, and incident reference. This procedure is unexercised until an
authorized deployment supplies those records.
