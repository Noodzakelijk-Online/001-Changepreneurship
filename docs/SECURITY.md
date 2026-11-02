# Security

## Implemented Controls

- Action review responses expose the stored nullable deadline in explicit UTC.
  Shared interface checks are advisory: personal/team context, expiry and stale
  inputs are rechecked before submission, but the authenticated server remains
  authoritative. Dashboard/journey route to full review rather than blind inline
  approval; sync holds are not success or dispatch authority. No new permission
  or lifecycle state is granted. See the [scoped implementation and limits](verification/2026-10-23-action-review-presentation.md).
- Password/session handling is centralized in backend auth utilities and auth routes.
- Production refuses to start without `SECRET_KEY`.
- Production refuses to start without a valid Fernet `ENCRYPTION_KEY` for external-account tokens.
- Production refuses to start without explicit CORS origins.
- Production rejects enabled test helpers.
- Every registered API method outside the explicit authentication,
  health/readiness, preflight, and signed callback/webhook allowlist rejects
  both missing and invalid credentials before route logic.
- Security headers are set for frame, MIME sniffing, referrer policy, restrictive API CSP, disabled browser hardware permissions, and HSTS in production.
- Privacy export/delete endpoints require authentication and deletion confirmation text.
- Runtime logs and local database artifacts are ignored.
- Live external actions are queue-only and recheck ownership, approval,
  connection policy, operator stop, claim fencing, idempotency, and receipt
  state before a side effect.
- New action approvals record an owner-checked venture binding. Fresh execution
  rejects changed/unproved bound context; old unresolved legacy attribution
  requires review rather than latest-venture reassignment. See the
  [scoped proof and historical limits](verification/2026-10-23-action-venture-binding.md).
- Current action approval/execution/outcome boundaries also reject conflicting
  retained owner/action projection scopes before fresh mutation or provider
  contact, without reassigning history. Durable receipt reconciliation and
  rejection remain available. This is not a historical repair or concurrency
  guarantee; see the [projection proof and limits](verification/2026-10-23-historical-projection-scope.md).
- The post-commit proposal-task hook checks owner/action binding after a locked
  refresh and reuses existing task history on retry. Its rollback cannot undo
  the separately committed action; pending caller ORM work is rejected before
  transaction ownership. This is not global uniqueness, PostgreSQL concurrency,
  historical deduplication or a durable-outbox guarantee; see the
  [retry proof and limits](verification/2026-10-23-action-projection-retries.md).
- Owner and workspace approval reject pending proposals past their recorded
  review deadline or marked stale, independently of the background sweep. Checks
  follow payload validation; the old proposal deadline does not revoke already-
  approved execution. Rejected attempts preserve history. Legacy-null deadlines
  retain compatibility; this is not a PostgreSQL race/commit-time guarantee or
  completed refresh UX. See the [deadline proof and limits](verification/2026-10-23-action-review-deadlines.md).
- Renewal skips obsolete personal pending proposals but preserves workspace
  review and execution/receipt safety holds. State-sync retirement/replacement
  is one transaction, with owner-before-action locking and refreshed reads.
  Legacy REVIEWED rows and older workspace review holds cannot silently become
  personally approved duplicates. Unknown sync scope fails closed. No historical
  cross-venture action is retired just because another venture is synchronized.
  No backfill, global uniqueness or PostgreSQL concurrency proof is claimed; see
  the [renewal checkpoint](verification/2026-10-23-action-proposal-renewal.md).
- State sync must not auto-retire or duplicate requested/started work or lose
  manual confirmation when inputs change. Unrequested approval still becomes
  stale before new execution. Ambiguous FAILED holds retain exact retry identity,
  not an unapproved phase-wide prohibition on different payloads. Approval-time
  venture evidence is checked without inventing missing legacy authorization;
  see the [execution-hold checkpoint](verification/2026-10-23-sync-execution-holds.md).
- SMTP child cleanup shares a bounded termination grace. Abnormal/uncertain
  exit avoids shared Event locks and preserves an ambiguous PENDING receipt,
  blocking duplicate dispatch until reconciled; see the
  [focused verification and limits](verification/2026-10-20-smtp-termination-safety.md).

## Operational Requirements

- Never set `ENABLE_TEST_HELPERS=true` with `FLASK_ENV=production`.
- Never commit `.env`, provider keys, local databases, uploads, Playwright reports, or runtime logs.
- Use real `POSTGRES_PASSWORD`, `REDIS_PASSWORD`, `SECRET_KEY`, `ENCRYPTION_KEY`, and provider API keys only through deployment secrets.
- Keep the production `ENCRYPTION_KEY` stable and backed up securely; changing it makes retained external-account tokens unreadable.
- Run provider checks in a non-production environment before enabling real LLM calls for users.
- Resume uploads require a reachable ClamAV daemon in production (`UPLOAD_MALWARE_SCANNER=clamav` plus host, port, and timeout). The route accepts only ClamAV's clean response; unavailable, malformed, and infected scan results are rejected. `disabled` is explicitly non-production/test-only.
- Follow [the credential rotation runbook](CREDENTIAL_ROTATION_RUNBOOK.md); it records operational evidence without ever recording secret values.
- Use the [threat model and security design review](THREAT_MODEL.md) for release gates, trust boundaries, and residual risks.
- Use the [privacy impact assessment](PRIVACY_IMPACT_ASSESSMENT.md) when changing data collection, consent, processors, retention, or deletion.

## Known Gaps

- CI workflows exist; their remote execution and deployment-level validation
  remain required release evidence.
- Automated vulnerability and application-dependency license/compliance gates
  exist; their final frozen-manifest result and container/OS SBOM remain
  release evidence.
- A formal code/configuration threat model is complete; independent penetration testing and deployed-environment verification remain required.
