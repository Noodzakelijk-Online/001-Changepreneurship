# AI execution registry foundation — 2026-10-23

Status: **12 targeted PostgreSQL checks pass; runtime/UI integration unfinished**.
Robert explicitly approved an execution register and honest pending privacy
status after the [DB-fence-loss counterexample](2026-10-23-postgres-deadline-prerequisites.md#postgresql-fence-loss-versus-guarded-sdk-lifetime).
This increment adds backend code and an unapplied schema revision, not a
production deployment or complete hard-deadline/privacy-workflow repair.

## Implemented foundation

- Payload-free `AIExecution` identity separates admission, local execution and
  provider disposition. The random executor claim is stored only as a hash;
  internal hashes/incarnation are excluded from actual privacy exports and the
  narrow public status. No prompt, key, report body or exception text is stored.
- Registration binds to a real CHARGED raw insights reservation, its canonical
  prefix-plus64-lowercase-hex identity, expected action/category and owner.
  Settled publication markers are rejected; admission revalidates receipt and
  consent. A composite DB foreign key enforces reservation ownership; unique
  indexes constrain reservation reuse and unresolved local work.
- `record_consent` atomically records stop intent for registered executions
  when AI/sensitive consent is revoked. Regrant does not revive the old claim.
  The already-owner-locked stop helper takes no reverse-order advisory lock.
- Account deletion returns409 with `is_complete: false`, no receipt and a
  distinct stop/reconciliation-pending code while registered local execution,
  provider outcome or linked raw/publication billing remains unresolved.
  Revocations/stop intents commit before that response. Confirmed local exit
  with UNKNOWN provider outcome does **not** permit erasing the evidence.
- Admission/stop/status queries refresh preloaded ORM rows. A locked query alone
  need not replace cached attributes; see SQLAlchemy's
  [populate-existing behavior](https://docs.sqlalchemy.org/en/21/orm/queryguide/api.html#populate-existing).
  Stale objects cannot revive a denied claim after another connection's
  revoke/regrant or admit against a refunded reservation.
- Migration `ai_execution_registry` follows `automation_job_update_sequence`.
  PostgreSQL downgrade takes bounded exclusive table locks before checking
  evidence and refuses unresolved local/provider/billing state. No production
  database was migrated; SQLite/full revision-chain acceptance remains open.

All transaction-owning service functions commit/rollback the current session;
integrate them only at explicit boundaries, **not** inside an existing privacy
fence assuming its locks remain held. The already-locked stop helper does not
commit. `record_observed_local_exit` is trusted runtime bookkeeping, not a public
API that turns a caller's assertion into OS evidence; its native producer is
still required.

## Actual verification

`tests/test_postgres_ai_execution_registry.py`: **10 passed in2.324s**, no
failures/errors/skips. Tests use actual PostgreSQL/ORM, real credit services,
consent, privacy export/deletion and the actual privacy route body with
controlled authentication, without SDK processes or external provider calls.

Coverage includes committed claims across disposed pools/distinct backend PIDs,
hashed private claims and actual export redaction, wrong claims/action/category,
real settled-marker rejection, durable revoke/no-revive, separate-connection
stale-object revoke/regrant/refund, UNKNOWN surviving a legacy refund, retained
CHARGED evidence, correct deletion waiting codes and exact DB ownership/check
constraints. The new migration's actual DDL runs in a uniquely named schema:
pending and EXIT_CONFIRMED/UNKNOWN evidence prevent downgrade; only controlled
known/refunded disposition permits downgrade/re-upgrade. The outer transaction
rolls that isolated schema back, preserving other tests' unresolved records.
This is not a retained-backup/full-history or concurrent-writer race matrix.

The two unchanged dispatch/revocation and dispatch/deletion cases also pass:
1 test in0.601s and1 in0.754s. Their10/20s budgets remain unchanged; existing
datetime deprecation warnings remain visible.

The new stale-status case first failed on real PostgreSQL in0.53s: a preloaded
ORM object caused `ai_execution_stop_pending` after another connection confirmed
local exit/UNKNOWN; the correct response was reconciliation-pending. Erasure
stayed blocked. Refreshing the shared query repairs that exact case; the final
12-test selection passes. The frozen RED/GREEN runtime delta is that query
refresh, not weaker assertions or relaxed budgets.

An earlier export test failed because its app lacked the existing required
invitation-lookup configuration; adding the synthetic fixture key kept the real
export/redaction assertions intact. Another preflight stopped before DB startup:
three tracked dependency files use CRLF while cached image inputs use LF. The
generated final archive normalizes **only those three files**, after proving
their content otherwise matches prior verified inputs. The driver's exact
three-file byte check remains strict; all other archive source bytes are intact.

## Source/isolation binding

Python3.15.0, PostgreSQL18.6, Groq1.7.0, Psycopg3.3.6, Pytest9.1.1; the same
cached immutable PG fixture image as the preceding probes. One512MiB/no-swap,
1CPU, nonroot/network-disabled/read-only container ran invocations serially,
with `--init`, dropped capabilities, no-new-privileges,96 PIDs, two256MiB tmpfs
mounts and `--no-healthcheck`. The700MiB host RAM preflight was retained.
Final inspection: exited0/OOMKilled=false/PID0; PG logged graceful shutdown.
No paid provider, production database, existing volume, global install or
deployment used. Reports/synthetic unresolved rows stay outside Git; they were
not falsely completed to simplify account-erasure test cleanup.

- Frozen staged tree: `ba2d5bba017d7762a4c6b5276b904eced855a7a1`.
- Backend tree: `7bbf253cbb1c0682c8b8e35184244b9a78e49fb9`.
- Production source tree: `3c9979cddda93cc41c651fdae0893494afecf4ad`.
- Actual final archive SHA-256: `cb2b992655acc9e6db592670e2443f098c24b98c6ecc83484c0ffd6162db9eb0`.
- Final console SHA-256: `23054068d03aea78a99fe7f4ae868610f82f41b6bf8cecb6d6c579f48824e959`.
- RED archive SHA-256: `ba5004dfc8ae760356704cfbbffb8589bc7c112753f0eb701f129b7ced1840bf`.
- RED console SHA-256: `228c5bd8b2331671d171f477984039cf11b04bbf510321a4ef3b6f28263d6487`.
- Dependency-only normalizer SHA-256: `00db3f7a1615efeed17920f162124608ebcd33af647382c51ab6982d5db6398a`.

## Remaining integration — do not activate as a completed feature

The existing synchronous AI route **does not register executions yet** and
retains its historical provider-call/owner-transaction behavior. This increment
does not make withdrawal immediate during a real legacy SDK call. It does not
implement child cancellation, absolute phase/lock/cleanup budgets, typed
uncertainty through both refund paths, status/recovery endpoints, UI waiting/
refresh behavior or operator reconciliation.

At this foundation checkpoint, legacy financial helpers were not execution-aware: a test deliberately
refunds/re-reserves through them and proves registry admission remains blocked,
**not** prevention of duplicate financial reservations. The complete controller
must check durable state before charging and preserve uncertain raw reservations
through settlement/publication/recovery. Do not expose the trusted exit hook
as user-provided proof or infer stop/refund/retry/erasure from lease expiry.

The subsequent [financial-fencing increment](2026-10-23-ai-execution-financial-fencing.md)
supersedes that helper gap with42 focused passing PostgreSQL checks, including
owner-locked charge/reuse, guarded financial transitions and retained-object
financial regressions. Native execution and status/UI integration remain open.

Retention/reconciliation policy, native+PG cancellation integration, all full
migration/backup/browser/security/image/provider/operator release gates and main
promotion remain open. The [approved-direction ADR](../adr/ADR-20261023-ai-execution-lifetime.md)
records remaining invariants; the version heartbeat stays paused by decision.
