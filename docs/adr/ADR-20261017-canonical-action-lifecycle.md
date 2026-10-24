# ADR: Consolidate product actions on the canonical lifecycle

- Status: Accepted; canonical caller cutover implemented locally; legacy-data reconciliation pending
- Date: 2026-10-17
- Related issue: [#71 — Reconcile the duplicate legacy action engine](https://github.com/Noodzakelijk-Online/001-Changepreneurship/issues/71)

## Context

The repository historically had two persisted action lifecycles. New actions
now use the canonical lifecycle; existing legacy rows remain in their original
table pending a verified migration:

- `src.services.action_engine.ActionEngine` writes `mvp_user_action` records
  through `/api/mvp/actions`, `/api/mvp/mentor-sources/propose-outreach`, and
  `MVPJourneyOrchestrator`. Its states are lowercase; its payloads and audit
  log are separate text fields. Its mock executor is gated to non-production
  environments with `ENABLE_TEST_HELPERS`.
- `src.services.user_action_service.UserActionService` writes `user_action`
  records through `/api/v1/actions`. It owns the production approval,
  idempotency, consent, commitment-confirmation, execution, outcome, and audit
  rules.

Before cutover, the MVP journey and review screen were wired to the first
lifecycle. That caller cutover is now implemented locally. The two tables have
different status, payload, venture, external-account, and audit representations,
so existing rows cannot be discarded or assumed migrated without reconciliation.

## Decision

`user_action` and `UserActionService` are the sole canonical lifecycle for new
founder-facing actions. The MVP journey may continue to calculate readiness,
risks, and a recommended next step, but it must submit that recommendation to
the canonical lifecycle and use the resulting canonical action identity. Mentor
outreach drafts follow the same rule. The founder-facing review/approval UI must
not maintain a second state machine.

Existing `mvp_user_action` rows are preserved until a versioned, owner-scoped,
idempotent migration has demonstrated a lossless mapping for the supported
records. During transition, the legacy table is a historical source only; do
not dual-write new actions to both tables. Do not drop or rewrite its history
until the migration has verified row counts, owner identity, status mapping,
payloads, costs, timestamps, and audit events against a disposable database.

The migration must preserve the canonical `UserActionService` safeguards. In
particular, a legacy proposal must not gain live execution capability merely by
being copied; sensitive-data/outreach consent and commitment gates remain
mandatory. Mock completion remains unavailable in production.

## Migration sequence

1. Specify and test the legacy-to-canonical field/status/audit mapping, including
   records with missing or malformed JSON and rows linked to legacy ventures or
   external connections.
2. Add a durable, unique mapping from each migrated legacy action to exactly
   one canonical action. Run the backfill transactionally and idempotently on a
   disposable PostgreSQL database; prove reruns create no duplicate actions.
3. **Implemented locally (2026-10-17):** change `MVPJourneyOrchestrator`,
   `/api/mvp` action handlers, mentor outreach, and `MVPActionReviewPage` to use
   the canonical action interface. Keep journey recommendation separate from
   action persistence.
4. Verify owner isolation, status behavior, audit provenance, retries, consent,
   commitment confirmation, and historical read access. Then remove the legacy
   writer and `ActionEngine`; retain legacy data only as long as its documented
   retention and export obligations require.

## Consequences

- There is one authoritative approval and execution history for new actions.
- The legacy MVP journey can remain available while its recommendations are
  moved onto the canonical interface.
- The issue #71 code acceptance criteria are implemented locally: new callers
  use the canonical lifecycle and the old writer is removed. Historical row
  conversion, reconciliation, and retirement remain separate migration/release
  gates; old records stay preserved and read-only until those checks pass.
- No live database was inspected or mutated in this decision.

## Verification required before completion

- Migration contract tests cover every legacy status and preserve immutable
  history; malformed source data fails closed and is reported without partial
  migration.
- A disposable PostgreSQL upgrade/backfill/rerun test proves owner-safe,
  idempotent conversion and count/payload/audit reconciliation.
- Backend and frontend tests prove the MVP journey creates/reuses canonical
  actions, all review mutations use the canonical service, and no legacy
  production writer remains.
- The full backend, frontend, and isolated browser suites pass after cutover.

## Implementation progress (2026-10-17)

- The conversion contract is implemented in
  `changepreneurship-backend/src/services/legacy_action_migration.py`; it
  preserves historical source fields and audit entries, rejects malformed
  records, and prevents ambiguous in-progress work from being replayed.
- The `legacy_action_migration_map` schema and a bounded,
  dry-run-by-default Flask CLI backfill are implemented. The unique source and
  target mapping is committed atomically with each batch of canonical actions.
  `--apply` requires the explicit `MIGRATE_LEGACY_MVP_ACTIONS` confirmation.
- Focused SQLite-backed tests cover conversion, owner separation, batch
  rollback, retry idempotency, migration-chain integration, and CLI gating.
  PostgreSQL backfill validation remains required. No production or other
  existing application database was inspected or changed.
- The inspection migration also snapshots linked legacy `ActionPermissionPolicy`
  records into each owner's preserved migration provenance and includes them in
  the source fingerprint. These snapshots are historical evidence only: they do
  not create, authorize, or prove equivalence with a canonical execution policy.
  Production reconciliation, legacy-writer shutdown, and a canonical policy
  equivalence gate remain required before route retirement.
- At this point the callers had not yet been cut over; see the following
  update for the completed local cutover.

## Caller cutover update (2026-10-17)

- New MVP journey, bootstrap/decision routes, compatibility `/api/mvp/actions`
  proposals, and mentor preparation now use `UserActionService` and write only
  to canonical `user_action`. Mentor proposals remain prepare-only drafts and
  do not send externally.
- `MVPActionReviewPage.jsx` reads canonical action history and approves via
  `/api/v1/actions`; it no longer calls the legacy mock executor.
- Legacy reads remain owner-scoped and read-only. Legacy edit/approve/reject/
  cancel routes return an authenticated 410 tombstone; mock execution is
  unavailable. The duplicate `ActionEngine` implementation has been removed.
- Focused backend and frontend checks pass. PostgreSQL migration rehearsal,
  real-database backfill, row reconciliation, and full browser acceptance are
  still outstanding; retain the historical table and dependent foreign keys.
  The local code now satisfies issue #71's decision/cutover criteria; do not
  claim historical data migration or production acceptance until the remaining
  gates are completed.

## State-sync continuity follow-up (2026-10-23)

State synchronization must not manufacture a replacement while matching work
in the same owner/venture/phase/type slot is EXECUTING, MANUAL_SEND_REQUIRED,
legacy QUEUED, or APPROVED with an execution request (`queued_at`). These are
read-only resolution holds, not new lifecycle states or proof of provider
acceptance. Explicit completion/resolution or allowed owner cancellation
remains separate. An unrequested APPROVED action retains the existing
stale-and-replace path when source inputs change.

Unresolved ambiguous FAILED delivery retains its existing exact owner/type/
content-hash retry domain; sharing a phase/type alone does not establish that
different content is a duplicate. A broader ambiguity policy is not adopted.
Approval-time venture evidence, when present, must agree with the action read
for a hold. Missing legacy evidence can preserve a read-only hold, but must not
manufacture the evidence required for a fresh dispatch. See the
[execution-hold checkpoint](../verification/2026-10-23-sync-execution-holds.md).
Historical reconciliation, PostgreSQL races, rendered hold/refresh UX and all
full release gates remain separate acceptance obligations.
