# Outer HTTP-operation registry foundation — 2026-10-23

Status: implemented foundation, runtime integration and acceptance incomplete.
Parent checkpoint: `2edc0f33fa8df0614ad6b69ae573092b317d8bff`.
Inspection-only draft PR #136; no public ingress activation or main promotion.

## Why a second lifetime is necessary

The [unchanged actual HTTP-erasure diagnostic](2026-10-23-registered-insights-http-disclosure.md)
established two distinct unsafe completed-erasure receipts: before the credit
reservation, and after financial resolution but before the original HTTP owner
exits. Its intermediate SDK-exited/raw-charge control correctly stays pending.
SDK-child exit and accepted disclosure cannot prove whole-local-stop.

This increment adds durable bookkeeping for that outer lifetime. It does not
register the real HTTP worker yet, observe its OS handle or solve those two
original diagnostic failures. Do not substitute manually recorded database
completion in the original diagnostic and call it native-runtime acceptance.

## Implemented policy and schema

- `OwnerHTTPOperation` exists independently of credit reservations and SDK rows.
  Identity can be durably prepared before authentication or input forwarding;
  owner binding is later immutable and requires fresh scalar authenticated
  identity, stable owner locking and both current AI/sensitive consents.
- Independent binding and parent-exit capabilities are hashed at rest. Private
  immutable claim objects are deliberately not JSON serializable and redact
  their representation. Child binding authority is not parent exit authority.
- PREPARED, RUNNING, UNKNOWN and EXIT_CONFIRMED describe local bookkeeping only.
  SQL constraints/transition guards prohibit identity replacement, owner changes,
  UNKNOWN restart, late binding after stop/sealing and unresolved-row deletion.
  At most one unresolved bound outer operation exists per owner. Unbound rows
  remain protected even without a User or ledger relationship.
- Mutators require a fresh transaction; they do not silently commit or roll back
  a caller's earlier work. Lock order is advisory owner fence, stable User row,
  then dependent operation. Parent finalization that races an unbound-to-bound
  transition fails uncertain rather than reversing that order.
- The exact live current-operation permit admits its own new charge and SDK
  preparation/admission, not another pending execution. Explicit malformed,
  missing or wrong-owner permits never become a legacy fallback. The composite
  SDK-to-outer FK also binds the same owner.
- Consent withdrawal atomically appends outer stop intent alongside existing SDK
  stop intent. Actual account deletion checks outer lifetime independently of
  SDK/financial status, returns the existing honest stop-pending response and
  withholds a completion receipt. Conversely, outer exit cannot erase an UNKNOWN
  SDK outcome or a raw charged reservation. Known-result settlement/refund rules
  are not replaced by a blanket RUNNING-only gate.
- Export emits outer public disposition and timestamps, not operation IDs,
  capabilities, hashes or executor/request incarnations. Consent checks project
  only category/boolean; binding projects scalar owner/deleted-state data rather
  than hydrating full User or consent payload objects.

Revision `owner_http_operation` follows `ai_execution_input_disposition`.
PostgreSQL model/create-all and migration DDL carry matching immutable guards.
Downgrade takes bounded exclusive table locks and refuses any unresolved row,
including unbound UNKNOWN. This revision is unapplied to retained/deployed data.

## A genuine adjacent privacy defect, with RED/GREEN evidence

The initial real-PG foundation run had 23 passes and two failures in actual
privacy export/deletion. `_owned_model_ids` iterated individual FK columns but
compared each to the parent's primary-key ID set. The new composite reference
therefore compared integer `AIExecution.user_id` to outer UUID strings:
PostgreSQL rejected `integer = character varying`.

The repair traverses complete ForeignKeyConstraints, joins all referenced pairs
through an aliased parent table and filters the parent's actual primary-key
domain. Existing direct-owner checks remain in place; no cast, skipped relation
or cross-tenant export workaround was used. The intermediate 26-case run passed.
The expanded final foundation covers exact composite ownership, other-owner
preservation, actual export/deletion, and real Redis fences. Existing privacy
regressions are separately recorded below.

## Verification scope

Nine changed Python sources are frozen in each final fixture archive; staged
source-to-archive byte identity, AST, whitespace and incremental secret checks
are required before publication. Fixtures run serially, one CPU, no external
network, no host listener, nonroot/read-only, 96 PIDs; PostgreSQL18.6,
Python3.15.1, psycopg3.3.6 and Redis8.10.2 in immutable image
`sha256:619c003c5341b5b523f511de059a7f64be47afb9be40e4bfa6754ae976b3cf71`.
The existing startup10s/request15s/module120s budgets remain unchanged.

Final frozen-source scoped selection: **494 passed**, zero failures/errors/skips
within this selection. This is not full final-candidate acceptance.

| Serial selection | Result |
| --- | --- |
| Outer foundation | 39 passed |
| Existing SDK registry | 40 passed |
| Exact financial claims | 98 passed |
| Registered native controller | 13 passed |
| Legacy provider/billing | 120 passed |
| Actual registered approved HTTP | 9 passed |
| Existing privacy export/deletion | 38 passed |
| PostgreSQL append-only consent | 7 passed |
| ORM append-only consent | 1 passed |
| AI-context consent ordering | 2 passed |
| Registered service/SDK | 39 passed |
| Registered publication | 88 passed |

The 39 foundation cases include capability-role faults, immutable claims,
pre-reservation actual deletion, independent SDK uncertainty, exact current
permits, nine ordinary deletion variants (ORM/Core/raw SQL across prepared,
running and unknown), eight SQL rewrites, same/different-owner binding races,
actual `pg_blocking_pids`-proven sealing/binding ordering, durable commit effects
despite two missing acknowledgements, and migration/downgrade/reupgrade in a
private disposable schema. Bookkeeping tests are not OS-exit observation.

Final regression archive SHA256:
`4e87e659629d23917df090a02d4f7f36f53c21690cf382609fe14457fd8af3ab`.
Final privacy archive SHA256:
`43678cd8a9c7ccef119e4713ca9ce9d5965fb48a36e183c237977f10b0829d26`.
Final service/publication archive SHA256:
`b0b737368e078506095862526ed29f27f19c1ae103c2cdf6953eb0160189f455`.
All three fixtures exited0, OOMfalse, no cgroup OOM events, graceful PostgreSQL
stop; peaks565440512,395059200 and459710464 bytes, respectively. Full-chain regression uses
768MiB with at least1.5GiB free host RAM; privacy512MiB with716800KiB preflight.

### Separate unchanged actual-erasure diagnostic: 2 FAIL / 1 PASS

The final rerun reaches the actual intended invariant in both failing phases:
`Completed erasure while original HTTP owner was still alive`. Preparation
before reservation and resolution before teardown both observe actual deletion
complete while the original HTTP owner remains alive. SDK-exited/raw-charge
control stays pending. Every original process is then released and observed
exited/cleaned up. No artificial outer row or fake completion is added to this
diagnostic; these two defects remain open, not passing acceptance.

Diagnostic archive SHA256:
`bfa767812c58a15f2fdffeb1473dfe37a8f6b2abe889f7c34cf261bf17254398`.
Three cases in28.54s, fixture exit1, OOMfalse, no cgroup OOM events,
peak538075136 bytes, graceful PostgreSQL shutdown. It uses the same768MiB/
1.5GiB host-RAM guard and original request/startup/module budgets.

Earlier failing and intermediate archives remain separate:
`1acb71a6a81e5013c27e37580cbc0c2ffd2934b61b8c4669fa416e3912a007e4`
(23pass/2 genuine composite-FK privacy failures), and
`9212604bf821f5bbdc33491c4f9fbd551509ce25b63e6b067526e5fafcb074de`
(26 intermediate passes before expanded delete/race checks). They are not counted
again in494 or represented as final-source coverage.

## Required next implementation, not supplied by this foundation

Prepare through bounded independent registry I/O before forwarding request input.
Authenticate scalar identity before founder payload hydration; bind and receive
matching parent acknowledgement before preparation. Only a supervisor retaining
the original Popen/OS identity and independent exit capability may finalize,
after actual exit and owned cleanup. Final registry I/O itself must be bounded
and preserve uncertainty after lost acknowledgement, parent death or connection
loss. TTL expiry, PID lookup, SDK exit and child JSON never replace that proof.

The foundation functions are private bookkeeping, not an OS observer or public
evidence endpoint. There is no production outer caller/control channel yet.
Also open: durable approval/idempotency after cache eviction, outer pre-Flask
interception/body ownership, exact-once hook/limiter parity, post-fork bounded
pool, whole-phase absolute budget, preview/cache-only authority, complete claim-
fenced finance/recovery paths and honest bilingual pending/reload/error UI.

Full backend/browser/migration/image/license/currency/restore and external
provider/payment/privacy/legal/operator acceptance remain required; focused green
tests do not replace them. No deployment, paid calls, retained-data mutation,
cleanup, permissions, global/daemon upgrade or heartbeat activation occurred.
