# Release, Canary, And Rollback Procedure

## Preconditions

- From the repository root, `python scripts/check_release_metadata.py` passes.
  This verifies strict SemVer syntax, equality between `VERSION` and the
  frontend package version, and a dated matching release heading beneath a
  reopened `Unreleased` section in `CHANGELOG.md`.
- The proposed tag is derived as `v<VERSION>` after the metadata check passes
  and points to the exact reviewed commit used to build the immutable images.
- Required CI checks are green for the exact commit and the eight deployed
  artifact identifiers recorded as `sha256:<64 lowercase hex>`. Use an image
  digest or the SHA-256 of an exact immutable platform revision, never a mutable
  tag or plain revision string.
- A verified backup and current Alembic revision are recorded.
- The provider-free legacy Stripe identity gate passes against the migrated
  release database. Follow the
  [authorized repair procedure](STRIPE_VERIFICATION_RUNBOOK.md#legacy-purchase-identity-gate)
  for a nonzero result; never bypass the gate.

  ```powershell
  cd changepreneurship-backend
  python -m flask --app src.main backfill-stripe-purchase-identities
  ```
- Production configuration passes startup validation; test helpers and sandbox
  execution are disabled.
- Outside a separately authorized, isolated verification window, the initial
  rollout keeps both `ai_provider` and `stripe_checkout` in
  `OPERATOR_SAFETY_STOP` on the backend, action worker, and
  notification-reminder worker; preserve `external_actions` when it is already
  active. Restart every affected service and verify the identical intended set
  with `flask operator-safety-stop-status`. Signed Stripe webhooks remain
  enabled for reconciliation. A corresponding
  [provider](PROVIDER_VERIFICATION_RUNBOOK.md) or
  [Stripe](STRIPE_VERIFICATION_RUNBOOK.md) runbook may temporarily remove only
  its own stop token to produce evidence, must preserve every other active stop,
  and must restore its token immediately afterward. Permanent live activation
  is permitted only when the runbook's external evidence for the exact deployed
  image validates successfully, contains no failed Stripe case, every mandatory
  case passes, every unavailable conditional case has a separately approved
  risk reference, all other activation criteria pass, and a separate
  activation approval is recorded. Local CI is not external-provider proof.
- An operator owns monitoring, customer communication, and rollback authority.

## Canary

1. Build and record the source commit and the `sha256:<64 lowercase hex>`
   identifier for every deployed artifact. Use the image digest or hash the
   exact immutable platform revision. For a local build, require
   `git status --porcelain` to return no output, record the output of
   `git rev-parse HEAD`, and abort if the worktree is not clean.
2. For a manual or Compose rollout, apply migrations once and run the
   provider-free Stripe identity gate before starting the new services. For
   Render, the web service and both workers each run the same idempotent,
   advisory-lock-serialized migrator followed by that read-only identity gate
   before their own rollout, so no service can start new code after a failed
   migration, stale-schema check, or unresolved purchase identity. Then deploy
   one canary instance or route only a small internal/non-sensitive cohort to
   the new SHA-256 artifact set.
3. For at least 30 minutes, monitor readiness, 5xx/429 rate, auth failures,
   database/Redis errors, provider failure/refund behaviour, confirmation that
   no provider failure becomes synthetic success or unmetered fallback traffic,
   and action execution outcomes.
4. Run registration, a privacy export, a non-provider assessment flow, and the
   health/readiness checks with a designated canary account.
5. Do not exercise or enable an external-cost feature during the canary unless
   its controlled verification runbook and separate activation approval permit
   it for the exact deployed SHA-256 artifact.
6. Promote only when there is no unexpected security, privacy, billing, or
   availability regression. Record the decision, operator, time, all immutable
   artifact SHA-256 values, and observed metrics.

## Abort And Rollback

Abort immediately for unauthorized data access, secret exposure, duplicate or
incorrect credits, unapproved external actions, migration error, elevated 5xx,
nonzero Stripe identity gate, or failed readiness. Do not wait for the
30-minute observation window.

1. Stop promotion. Route traffic back only to a reviewed image that supports
   the current schema, persisted Stripe identity fields, and the canonical
   webhook event set in
   [the Stripe runbook](STRIPE_VERIFICATION_RUNBOOK.md#authorized-real-event-procedure).
   If no compatible prior image exists, add or retain only the
   `stripe_checkout` token in the existing `OPERATOR_SAFETY_STOP` set on all
   affected services and preserve every other active token. Restart the
   backend, action worker, and notification-reminder worker, verify the
   identical set with `flask operator-safety-stop-status`, and use a reviewed
   forward repair; do not route webhook traffic to an image that can
   acknowledge a financial event without applying its reversal.
2. Verify `/api/health` and `/api/readiness` on the restored SHA-256 artifact
   set.
3. If the issue involves credentials, provider/billing, or outbound actions,
   apply the relevant emergency-stop and credential-rotation runbook before
   reopening traffic.
4. **Do not blindly downgrade migrations.** Restore an isolated backup or use
   a reviewed forward repair unless the migration has an explicitly rehearsed
   downgrade path.
5. Preserve redacted logs/metrics, notify the accountable owner, and document
   the incident before retrying the release.

## Completion Evidence

Record the commit, all eight immutable SHA-256 artifact identifiers, migration
revision, aggregate Stripe identity-gate result, backup identifier, initial and
final safety-stop state plus status-command verification, external-feature
evidence/activation decisions, canary start and end, monitors reviewed,
test-account results, rollout decision, rollback decision if any, and incident
reference. This procedure is unexercised until an authorized deployment
supplies those records.
