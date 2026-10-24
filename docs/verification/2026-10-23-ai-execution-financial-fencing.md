# Registered AI execution: financial fencing — 2026-10-23

Status: **42 focused PostgreSQL checks pass; native execution and waiting UI remain unfinished**.
This increment extends the [execution-registry foundation](2026-10-23-ai-execution-registry-foundation.md).
It does not activate a worker, migrate an existing database, establish remote
cancellation, complete the privacy workflow or authorize promotion to main.

## Implemented boundary

Credit mutators now check registered local/provider evidence under their
existing stable User/account locks. The policy helper does not acquire an
advisory lock or commit its caller's transaction. Scalar execution reads avoid
retained ORM authorization state; mutable locked account/receipt queries are
explicitly refreshed. An unregistered legacy receipt retains its prior policy.

- A registered execution with unconfirmed local exit or UNKNOWN provider
  outcome blocks new insights charges, including zero-cost/unkeyed callers,
  and pre-reuse reconciliation before any automatic cross-identity refund.
  This is independent of the old ledger status: an externally REFUNDED receipt
  does not authorize another reservation or treat the execution as reconciled.
- Refund and refund confirmation refuse those unresolved executions. Confirmed
  local exit with a known outcome still permits the existing refund policy;
  local exit alone never establishes remote cancellation or refunds UNKNOWN.
- Settlement, publication-marker renewal/relinquishment and attempt resolution
  require registered EXIT_CONFIRMED/SUCCEEDED evidence. Registered settlement
  must retain a result-bound reconciliation marker; resolution requires that
  actual marker and matching result digest, not the legacy raw-key shortcut.
  The caller remains responsible for proving durable cache publication.
- Recovery hints raise a typed unresolved-execution signal rather than offering
  an uncertain receipt as recoverable. Both route lookup sites map that signal
  to the existing non-retryable reconciliation response, with no fabricated
  `credits_charged: false`. The route's compensation shortcut and refunded
  receipt serialization also cannot bypass execution eligibility.
- Ordinary payment purchase/reversal policy is not made dependent on an
  unrelated AI outcome. No reconciliation authority or retention period is
  invented; execution claims still have no public completion/evidence endpoint.

## RED/GREEN evidence

The first frozen run against the old financial helpers produced **20 failures,
11 passes in4.31s**. Real helpers incorrectly refunded/settled/cleared/renewed
registered pending or UNKNOWN work; old REFUNDED status was incorrectly treated
as proof of financial completion. Guards repair those paths. Additional tests
cover typed hints, compensation, successful settlement/publication/refund, and
a real concurrent registration/unkeyed-charge race. `pg_blocking_pids` proves
the waiting charge is blocked by the registration's exact owner transaction;
after its commit, the charge observes the durable registry and creates no row.
The race retains the existing10s handshake/hold and20s result budgets.

Read-only review then found a separate stale financial-state problem. Five new
tests failed while the preceding35 passed, in4.62s: three retained CHARGED
markers remained eligible after another session refunded them, and refund/
settlement overwrote five credits recorded by another session. The test used
only the real ledger service with a synthetic purchase reference, not a payment
provider or real payment. Actual results were50 instead of55 credits and47.5
instead of52.5. This is a disposable-fixture reproduction, not evidence of a
production incident. Refreshing the locked mutable objects repairs these exact
cases. Row locking alone does not refresh ORM attributes; see SQLAlchemy's
[populate-existing documentation](https://docs.sqlalchemy.org/en/21/orm/queryguide/api.html#populate-existing).

The final frozen selection passes serially:

- Registry/financial module: **40 passed in6.10s**,420 visible datetime warnings.
- Existing concurrent revocation control: **1 passed in0.60s**,15 warnings.
- Existing concurrent deletion control: **1 passed in0.64s**,14 warnings.

Total **42 passes; zero failures/errors/skips**. The latter two cases and their
budgets are unchanged. Historical external-refund tests now explicitly use SQL
to represent an already-inconsistent legacy record; the production refund
helper must refuse that operation, not provide a test-only bypass.

## Frozen input and isolation

Python3.15.0/PostgreSQL18.6/Groq1.7.0/Psycopg3.3.6/Pytest9.1.1 in the same cached
immutable image used by the prior targeted checks. One network-disabled,
nonroot, read-only512MiB/no-swap,1CPU container,96PIDs, `--init`, dropped
capabilities, no-new-privileges, no healthcheck and two256MiB tmpfs mounts.
The700MiB host-free-RAM preflight remains. Final container exited0,
OOMKilled=false/PID0 and logged graceful PG shutdown. No other test/service ran
concurrently; no paid provider, production data or existing volume was used.

Only the same three dependency inputs undergo strict content-preserving CRLF
to LF normalization in the generated fixture archive; cached byte-equality
checks remain unchanged. No dependency versions, production migration or schema
changed in this increment. Fresh schema bootstrap/stamping is not a full
historical migration-chain or retained-backup rehearsal.

- Frozen staged tree: `8e261775e4a679b0481c25d11ce11d9631d3b72f`.
- Backend tree: `9ffec46c14fb98f9c339abe76fd8acf384614234`.
- Production source tree: `18698cc18540d4fcdb5b85392354a66e63b0d4df`.
- Final archive SHA-256: `657a265a6cde96717508f8034919510fcff32e9e8b94d0daffb5ef9197c4cf00`.
- Final console SHA-256: `0d809d58d7abd31ad68ce291686ea4aa977de6fe383944da637aa9f9ef49f0eb`.
- First RED archive SHA-256: `0ec1c63f60b75f4d07e17b0dc551b39c15cb48dc94790fa7882fde9852ee6c21`.
- First RED console SHA-256: `3e09a3361e6f43af3ec7a41941d7104c6dec7ffe05426a616660627febfe041c`.
- Stale-financial-state RED archive SHA-256: `f18433f7878565dfeec72e6021cb2e583aa2107a922b4f905c28b576451a7083`.
- Stale-financial-state RED console SHA-256: `23ab1488fb1430b883a8e558e4df95f1d3fcfde89b32b516a15064ed9d75e820`.

## Still required before activation

The synchronous SDK route still **does not register executions**. These guards
are prerequisites, not proof of stopping a real SDK child, immediate consent
withdrawal during legacy dispatch, or complete unknown-outcome refund handling.
No new status endpoint, waiting UI, remote cancellation or operator recovery
has been implemented. A trusted OS-observed native producer, absolute phase/
DB/IPC/cleanup budgets, claim-bound runtime/financial transitions and typed
uncertainty through both full route refund paths remain required. Admission
permission versus proven pre-input non-dispatch also needs explicit integration
semantics; do not mislabel it as provider rejection to fit the current schema.

The full backend/browser/image/license/migration/restore/provider/payment/legal/
operator acceptance matrix remains open. Main and inspection are unchanged;
the draft PR targets inspection only. The version heartbeat remains paused.
