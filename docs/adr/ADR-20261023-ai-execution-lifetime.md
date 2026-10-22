# ADR proposal: durable AI execution lifetime separate from database locks

- Status: Proposed; diagnostic evidence only, no production implementation
- Date: 2026-10-23
- Related: inspection-only draft PR #136; hard AI deadline release gate

## Observed failure boundary

The [native PostgreSQL/SDK diagnostic](../verification/2026-10-23-postgres-deadline-prerequisites.md#postgresql-fence-loss-versus-guarded-sdk-lifetime)
demonstrates a kernel-guarded SDK child surviving committed consent revocation
after only its supervisor's PostgreSQL backend is terminated. The OS supervisor
also remains alive. The real `_lock_metered_ai_dispatch` and `record_consent`
functions participate, and `pg_blocking_pids` first proves that the revoker waits
on the identified owner transaction. The SDK POST precedes revocation; this
does **not** demonstrate a later disclosure or a production incident.

`lock_user_erasure_fences` in `src/models/assessment.py` uses transaction-level
advisory locks; the stable User row also uses `FOR UPDATE`. Those protect a live
transaction, not worker lifetime after a database disconnect. PostgreSQL's
[locking documentation](https://www.postgresql.org/docs/18/explicit-locking.html)
describes transaction-end release. An OS parent-death guard cannot detect a
database-only failure while the parent remains alive.

Raw CHARGED credit markers in `credit_service.py` durably block ambiguous
retries, but contain neither a confirmed execution disposition nor authority
to terminate a worker. Settlement/publication markers are different records;
their reconciliation must not imply local cancellation or a safe retry.

## Proposed technical requirements

1. Commit a payload-free execution/admission record under the owner fence
   **before** transmitting a prompt or key to the network-only worker. Bind it
   to the owner, immutable request identity, reservation, executor incarnation
   and fencing token. Store no prompt, key, response body or arbitrary exception
   text in execution metadata.
2. Make cancellation/admission denial durable and serialize new admission with
   consent changes and erasure requests. Recheck both current consent and the
   current execution token immediately before admission; a stale executor must
   not admit, publish, settle, refund or clear another executor's record.
3. Distinguish local execution disposition, remote provider outcome, output
   publication and financial reconciliation. Confirm local child exit through
   its identity-stable OS handle before recording local execution completion.
   Kernel guards remain defense in depth, not proof of a healthy database lock.
4. Database loss, unknown host state or exhausted cleanup cannot become a
   fabricated successful cancellation. Retain durable uncertainty and the raw
   reservation as appropriate; no heartbeat/lease expiry automatically permits
   retry, refund, publication or a completed-erasure receipt.
5. Carry an absolute monotonic request budget across pool/connect, Redis/DB
   locks, admission, SDK/IPC, settlement and cleanup, reserving cleanup time.
   Keep transient remaining budgets out of request/quote/cache identity. A
   bounded uncertain HTTP response is not proof the remote business operation
   or reconciliation completed.
6. Integrate the new typed uncertainty through the service's broad fallback
   handler and both route refund paths before activating any executor change.
   Preserve valid-result settlement on the already documented Redis-lease-loss
   path. Do not introduce direct SDK fallback after failed worker isolation.

These are design requirements, not a claim that a particular state machine or
schema satisfies them. A pending durable marker alone cannot terminate copied
data or prove remote cancellation.

## Product/privacy decision still requested

Current consent revocation returns HTTP200 with `revoked`/`warnings` after its
transaction commits (`src/routes/safety.py`). Account deletion returns its
success receipt only after the complete purge commits (`src/routes/privacy.py`
and `DataPrivacyService`). Those current contracts are unchanged.

Robert was asked whether to introduce an explicit founder-facing workflow:
record revocation and deny future AI admission immediately, separately show
existing execution as stopping/pending, and report account erasure complete
only after the required local-stop and purge evidence. **No answer is assumed.**
The alternative is a design-only review without changed API/UI behavior.
Retention periods, reconciliation authority and treatment of remote work that
already started are not selected by this proposal; legal/operator acceptance
remains separate. No remote-cancellation promise is made.

Technical fencing and honest failure handling can be prepared within the
engineering scope. Do not silently convert a synchronous privacy API into an
asynchronous completion promise, weaken successful-erasure conditions, or
invent a retention/reconciliation policy.

## Required acceptance before activation

- Real PostgreSQL rollback, disconnect and parent-death cases with a live
  guarded SDK child, including admission denied before any POST and a blocked
  revoker/deleter observing durable uncertainty rather than fabricated stop.
- Reconnect/process-restart and stale executor/token races, proving no duplicate
  dispatch, marker loss, unauthorized publication, refund or charge.
- Native Linux and Windows lifecycle/IPC/cleanup failures and bounded operation
  timing, not only per-I/O timeout, timed join or source-shape assertions.
- Actual route tests for both refund paths, cache publication, retained charges,
  erasure receipts and selected privacy response semantics, plus founder UI
  save/reload/error/pending behavior where that workflow is adopted.
- Schema migrations/rollback and retained-backup recovery, bounded metadata
  privacy/export/retention, complete release matrices and operator acceptance.

No main promotion, deployment, paid provider use, production data mutation or
change to the paused version heartbeat follows from this proposed ADR.
