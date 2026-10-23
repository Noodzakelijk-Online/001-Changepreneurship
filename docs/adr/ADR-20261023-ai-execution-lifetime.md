# ADR proposal: durable AI execution lifetime separate from database locks

- Status: Direction approved by Robert; implementation and acceptance in progress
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

## Approved product/privacy direction

Current consent revocation returns HTTP200 with `revoked`/`warnings` after its
transaction commits (`src/routes/safety.py`). Account deletion returns its
success receipt only after the complete purge commits (`src/routes/privacy.py`
and `DataPrivacyService`). Those current contracts are unchanged.

Robert explicitly approved the following founder-facing direction on2026-10-23:
record revocation and deny future AI admission immediately, separately show
existing execution as stopping/pending, and report account erasure complete
only after the required local-stop and purge evidence. The selected option was
the execution register and clear pending status, not design-only review.
Retention periods, reconciliation authority and treatment of remote work that
already started are not selected by this proposal; legal/operator acceptance
remains separate. No remote-cancellation promise is made.

Implement technical fencing, honest uncertainty and the explicitly approved
pending workflow without weakening successful-erasure conditions or inventing
a retention/reconciliation policy. An approval is not implementation evidence;
the acceptance gates below remain open.

## First implementation increment

The [registry foundation](../verification/2026-10-23-ai-execution-registry-foundation.md)
implements payload-free identity/claims, strict raw-reservation ownership,
admission/stop/unknown/local-exit bookkeeping, atomic consent stop intents and
fail-closed erasure guards with12 passing focused PostgreSQL checks. Local exit
does not erase UNKNOWN provider/billing evidence. A status race with retained
ORM objects has explicit real-PG RED/GREEN evidence.

The synchronous provider route is not registered yet; guarded native execution,
request budgets, typed refund integration, status endpoints/UI and operator
reconciliation remain open. Real cancellation or immediate withdrawal during
legacy dispatch is not established by this increment.

## Full HTTP integration constraints — 2026-10-23

The [owned preparation prerequisite](../verification/2026-10-23-owned-insights-preparation.md)
does not execute a full request. Source review confirms that moving only the
view's authentication inside that worker would miss earlier blocking work:
the actual insights route decorator's `authenticated_user_or_ip` reads
`UserSession`, and Flask-Limiter uses Redis before the view runs. The fixed
insights dispatch must therefore be intercepted before outer Flask hooks and
executed exactly once inside the owned lifetime, without bypassing or doubling
the current hook/decorator chain.

The next factory must share actual main-app anonymous/origin/security/error/
CORS policies and the enabled limiter setup, rather than copy a weaker set.
Cookie versus Bearer authentication, Origin/Referer and normalized trusted peer
address must survive private transport unchanged. In particular, translating
every cookie into Bearer would silently bypass the cookie-origin policy.
One-shot workers require the same persistent Redis quota store; per-process
memory counters would reset their limit on every request. Warm pool setup must
be post-fork, bounded, outside admission and explicit about replacement/close.
Preview and approval workers must share the same approved quote secret,
provider/model/prices and supported configuration generation.

The actual route then needs one private local execution claim through registered
generation, settlement, refund, lease heartbeat, registered cache write/verify,
resolution, compensation and relinquishment. Recovered historical status cannot
manufacture that claim. A timeout or failed handoff must not fall back to direct
Groq execution, and valid native output must retain the existing safe handling
when only the Redis generation lease is lost.

Disclosure requires an explicit acceptance point: ordinary `test_client` or WSGI
completion followed by emitting a private success frame has already torn down
the request and released its final database/privacy fence. The owned request
context must retain that fence while bounded non-streaming response data is
prepared and offered; a deadline-checked parent acknowledgement establishes
acceptance before context cleanup. Unconfirmed exit/cleanup/deadline still
discards success. This is not an atomic promise about a client's later download.
Flask's [request lifecycle](https://github.com/pallets/flask/blob/main/docs/lifecycle.rst)
and [testing documentation](https://github.com/pallets/flask/blob/main/docs/testing.rst)
distinguish full dispatch from merely pushing a request context.

Required real acceptance includes cookie/origin and Bearer parity, exact signed
preview-to-approval across workers, shared per-user quotas, actual limiter SQL/
Redis stalls, reserve-commit/missing-ACK survival, SDK/native outcome variants,
claim-fenced financial/publication behavior, final privacy ready/ACK ordering
and all settlement/publication/disclosure stalls. These are implementation
constraints and remaining work, **not completed integration evidence**.

The subsequent [real-storage HTTP prerequisite](../verification/2026-10-23-insights-http-redis-auth-source.md)
proves a shared Redis quota across fresh processes and fail-closed real Redis
shutdown. It also repairs an existing cookie-fallback/empty-Bearer origin-policy
mismatch by sharing the actual selected credential source. These focused checks
do not establish owned transport, absolute phase budgets or final privacy ACK;
those constraints above remain required before activation.

The [owned HTTP transport prerequisite](../verification/2026-10-23-owned-insights-http-transport.md)
now retains full Flask request/app context through bounded response-ready/nonce
acceptance and confirms close/teardown/exit/cleanup before returning an internal
response. It is **not** final privacy assurance: a fixed startup marker blocks
legacy preparation/billing/cache/SDK before dispatch work, and non-preflight
success is denied. Never remove this gate merely to obtain a2xx result. Exact
registered claim/transaction/response-bound assurance, backend-loss-before-ACK,
outer interception/body ownership and post-fork pool lifecycle remain required.

The [method and transaction-integrity follow-up](../verification/2026-10-23-insights-method-and-transaction-integrity.md)
repairs existing implicit HEAD entry into preparation and strengthens both
registered cache callers against real PostgreSQL transaction replacement.
Original SessionTransaction, Connection, root, driver, backend PID and XID must
survive external I/O; an INTRANS flag alone misses raw COMMIT/ROLLBACK plus BEGIN.
Fresh validation uses the retained connection, never a replacement or a new
advisory fence. This existing-publication repair does not establish final HTTP
disclosure. That future guard must additionally bind the exact claim/executor
and request incarnations, final status/ordered headers/body identity, and retain
the settled marker until valid ACK and same-transaction resolution/commit.
Lost commit acknowledgement remains uncertain; no speculative refund/retry.

## Actual registered disclosure and outer-owner gap — 2026-10-23

The [registered HTTP checkpoint](../verification/2026-10-23-registered-insights-http-disclosure.md)
implements the approved fresh-generation internal path, exact retained
transaction/claim/executor/wire binding through private ready/ACK, and same-
transaction financial resolution. It does not activate public ingress.

A real actual-deletion diagnostic now establishes that SDK-only registry state
is insufficient for whole-local-stop claims: completed erasure is incorrectly
possible before reservation and after resolution while the original HTTP owner
remains alive. Two intended invariant failures and one passing intermediate
financial-fence control are retained, not relabelled as passing acceptance.

The next increment requires a separate payload-free prepared outer operation,
authenticated immutable owner binding before founder preparation, and a
parent-only exit capability tied to the original OS handle. The parent must
resolve uncertain registration and terminally seal unbound records through
bounded registry I/O before claiming outer completion. Child self-attestation,
SDK exit, TTL/PID lookup and resolved ledger markers never replace this proof.
Consent stop intents and erasure checks must include outer operations separately
from SDK/financial reconciliation. Durable approval/retry identity remains
another activation gate. The linked checkpoint records the concrete protocol
and required failure controls; neither design is implemented by this ADR update.

## Outer-operation registry foundation — 2026-10-23

The [outer lifetime foundation](../verification/2026-10-23-outer-http-operation-registry.md)
now implements independent payload-free prepared records, immutable scalar-owner
binding, separate child-binding/parent-exit capabilities, SQL-protected UNKNOWN
and unresolved evidence, and exact current-operation admission. Actual consent
revocation and account-erasure checks include that outer state independently of
SDK/ledger disposition. A real composite-FK privacy-discovery defect is repaired
with RED/GREEN evidence and existing privacy regressions, not skipped relations.

This is database policy/bookkeeping, not the original-handle OS observer. The
real HTTP supervisor still does not prepare/bind/finalize outer rows, and the
two original actual-erasure diagnostic failures remain open. Bounded independent
registry control, uncertainty sealing, runtime exit/cleanup evidence, durable
approval retry identity and end-user waiting UI still require implementation.
Do not remove the inactive-ingress gate or claim whole-local-stop from a passing
foundation test or a manually recorded completion.

## Internal HTTP/auth integration under verification — 2026-10-23

The [current integration checkpoint](../verification/2026-10-23-owned-http-authentication-registry.md)
implements the actual fixed HTTP caller: prepare-before-forwarding, atomic
scalar-authentication/binding, matching parent ACK before founder hydration,
pinned scalar quota/method/consent paths, private binding through billing/SDK
admission/disclosure and independent sealing after original native cleanup.
Expiry after a binding lock wait rolls back the prospective owner binding.
Authenticated does not mean bound; method-only and consent-denial identities
cannot authorize founder reads. Control uncertainty does not authorize replay.

The current285 distinct scoped passing checks include all three original
actual-erasure phases: preparation, SDK-exited and post-resolution each retain
the original live HTTP owner and refuse completed deletion. Eight of nine
individual registered HTTP cases also pass; settlement-ACK-loss remains red
before the intended fault, with native DEADLINE and no loopback POST. Cold
registry/SDK startup and fixture pre-ready HTTPX import still need measurement
and a proved bounded design, not larger time limits. Earlier timeouts are
historical, not converted to passes. Full HTTP acceptance, public activation,
durable retry authority, complete end-user waiting UX and release/operator
proof remain open. Earlier checkpoints above are historical, not a claim that
all those callers or user-facing outcomes are now production accepted.

## Owner-visible observations and pending deletion — 2026-10-23

The [private execution-status checkpoint](../verification/2026-10-23-private-execution-status.md)
uses fresh bounded SQL, scalar owner/exact-session locks, final expiry recheck and
rollback-before-disclosure. It exposes no claims or payloads. Stop intent remains
different from exit confirmation; unresolved outcome stays separate from local
lifetime. No-blocker is not deletion eligibility, financial clearance or retry
authority, and remote cancellation is never inferred.

The consent UI validates authoritative server snapshots and re-reads after a
committed write; saved-but-unavailable is not save failure. A same-owner/session
pending-deletion hint preserves the original protected UUID across reload but
cannot coexist with retry authority. Completed-receipt-only anonymous recovery
is unchanged. Support/operator review still gates continuation; no automated
deletion retry or financial reconciliation process is invented. New waiting
copy is NL/EN; surrounding privacy localization and actual browser verification
remain open.82 scoped backend passes and918 frontend passes/1 absent-dependency
failure are not full acceptance or production activation.

## One-use approval consumption — 2026-10-23

The [approval-consumption checkpoint](../verification/2026-10-23-insights-approval-consumption.md)
now adds version2 signed random approval identity, atomically fingerprinted in
the financial reservation. Both consumers bind exact quote/expiry; SQL uniqueness
and immutability survive settlement/refund. New requests cannot recover or
automatically compensate unresolved version2 reservations. This does not grant
executor, disclosure, retry, refund or operator reconciliation authority and is
not durable outcome/report recovery. Historical rows remain NULL and retain
separate tested behavior. Downgrade cannot discard consumed identities.

245 final SQLite/offline-SDK and6 actual PostgreSQL checks pass. Native HTTP is
still RED:2/3 first selection,0/3 expanded, with outer-control warmup failures
before execution. Second-process replay assertions are unreached. Original
startup/request/node budgets remain; cause and full runtime acceptance are open.
No public activation, retained migration or promotion follows. Earlier scoped
green runtime checkpoints above are historical, not current full-gate proof.

## Core-only SDK registry implementation — 2026-10-23

The [Core-only SDK registry checkpoint](../verification/2026-10-23-core-sdk-registry.md)
replaces the SDK registry's duplicate Flask/ORM initialization with a fixed
Core adapter and shared pure policy. Warm-ready still follows real imports
and engine configuration, opens no connection and never defers ORM work.
Schema, full HTTP models, native observers, claim/owner/consent/financial
fences, protocol ordering and all budgets/resources remain. Commands retain
canonical locks and completed commit-before-ACK; failure poisons the store
without replay. The SDK binding has no parent exit authority.150 unit/startup,
312 actual PG policy and54 native process/auth/uncertainty checks pass on
matching production bytes; see the checkpoint for final HTTP/erasure/startup
results and retained earlier RED observations. This supersedes model-loading
details of the older prewarm checkpoint, not its one-shot admission and
no-cold-fallback requirements. Full release acceptance remains open; no
deployment or main promotion follows.

## Required acceptance before activation

The current internal integration wires independent primary/sealer control into
actual scalar-authenticated HTTP/SDK dispatch. The original three-phase erasure
reproducer passes; complete deletion acceptance remains separate. Final ACK
and original-native-owner cleanup still gate response acceptance. The sealer
cannot prepare/recreate/rebind rows, and uncertainty never authorizes replay.

The [SDK registry prewarm checkpoint](../verification/2026-10-23-prewarmed-sdk-registry.md)
now moves model loading before HTTP warm-ready within the original startup
deadline, with no account/claim/query until the one-shot post-charge prepare.
The marked controller requires this capability, never cold-falls back. Existing
locking, SQL guards and all request/disclosure/cleanup tails remain. The actual
settlement-ACK-loss replay passes. Final same-source selections pass296 distinct
scoped checks including all9 registered HTTP scenarios and original erasure3/3;
this is not complete production acceptance or public activation.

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
