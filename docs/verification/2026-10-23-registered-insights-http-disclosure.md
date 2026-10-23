# Registered insights HTTP disclosure and whole-owner erasure gap

Date: 2026-10-23. Development checkpoint for draft PR136, base inspection.
**Not production acceptance or permission to activate/promote.**

## Implemented internal path

The fixed owned HTTP worker now delegates genuinely approved fresh generation
from the actual decorated insights route to registered execution. It obtains
the actual collector/prompt/quote, validates the signed approval and current
pricing, acquires the real generation lock, commits the real reservation, and
passes the exact native executor claim through actual SDK execution, metering
settlement and claim-bound cache publication. There is no legacy SDK fallback,
historical claim reconstruction or caller-controlled enable flag.

A private invocation binds the exact Flask request to the supervisor-generated
request incarnation and monotonic deadline. The actual registered outcome now
carries its SDK executor incarnation privately. Final disclosure retains one
original PostgreSQL transaction and exact executor/reservation/claim identity.
It binds final status, ordered headers and body to a private ready/ACK exchange,
revalidates after ACK and response-close callbacks, and resolves the settled
marker in that same transaction with one commit. A missing commit reply remains
uncertain; it does not invent rollback, refund, successful disclosure or retry.

The shared original-transaction module captures Session/Connection/root/driver,
backend PID and PostgreSQL XID **before the first authority query**. Eight new
real-PG controls replace the transaction immediately before/after that initial
query, in both registered publication callers. The prior80 controls remain.
Neither INTRANS nor unchanged Python objects alone establish retained locks.

Public ingress is **not switched** to this internal transport. There is no new
listener, pre-Flask interceptor or post-fork worker pool. Unmarked main keeps
its existing route. Preview/cache-only success through the internal worker is
still denied. The private wire digest binds protocol bytes; it is not independent
cryptographic attestation against a compromised worker.

## Actual integration evidence

The new9-case integration selection uses a genuinely stored session, consent,
actual collector and signed quote from the real unmarked route. It then executes
the actual internal HTTP worker, registry, offline Groq SDK, PostgreSQL ledger
and Redis publication. Only SDK network transport goes to a fixed loopback
receiver; no provider response, registry SQL or exit observation is fabricated.

These new end-to-end controls run on Linux. Earlier Windows transport controls
are not substituted for final Windows full-chain verification, which is open.

Modes: success, Redis generation-lease loss, invalid quote, missing private ACK,
real backend termination with an observably blocked revoker, raw driver rebegin,
response-close mutation, settlement commit-reply loss and resolution commit-reply
loss. Controls prove the injected action outside the runner's exception handling,
so a swallowed test assertion cannot make a negative case falsely green.

Successful controls observe one SDK POST, exact40/30-token metering,70/1,000,000
EUR actual cost, a resolved charged receipt and matching real Redis report.
Private executor/claim/fingerprint/key/DB values are absent from the public JSON.
Invalid approval has no SDK/ledger/registry work. Other faults preserve honest
non-success and do not fabricate compensation. Resolution commit-reply loss may
legitimately leave the marker already resolved while the response is discarded.

The first owned-HTTP follow-up also caught2 real regressions in its unchanged
synthetic-signed-approval controls (11/13 passed). Checking only signature, owner
and version allowed a signed but malformed attempt identity to reach the collector
trap; teardown then rejected the response. The implementation now validates the
raw attempt-prefix/64-hex shape before service/preparation. The tests and their
no-side-effects assertions are unchanged; full quote/pricing/digest validation
still follows real preparation for structurally valid approvals. The earlier
surrounding39 service,3 quota and21 method cases passed but are not substituted
for the final-source repeat.

Final frozen-source regressions pass **448 focused cases**, with zero failures,
errors or skips in that selection. These are10 disjoint selections across two
serial fixtures, not a sum of overlapping earlier checkpoints:

| Selection and actual scope | Passed | Seconds |
| --- | ---: | ---: |
| Actual approved HTTP / offline SDK / PG / real Redis | 9 | 88.422 |
| Private HTTP protocol grammar/identity | 44 | 0.148 |
| Registered publication, real PG / explicit Redis protocol double | 88 | 11.055 |
| Exact financial/executor-claim PG controls | 98 | 18.762 |
| Actual native SDK / PG registry controller | 13 | 30.954 |
| Existing legacy provider/billing/publication, SQLite/doubles | 120 | 35.981 |
| Actual owned HTTP policy / PG / Redis | 13 | 55.665 |
| Registered service, including actual offline SDK / PG | 39 | 94.962 |
| Existing quota/GET route controls, SQLite | 3 | 1.203 |
| Existing method/auth/preflight controls, SQLite | 21 | 5.770 |

The372-case nested fixture exits0/OOMfalse, peak580587520bytes. The76-case
follow-up exits0/OOMfalse, peak460275712bytes. Both have zero cgroup OOM events
and graceful PostgreSQL shutdown. All12 changed Python blobs parse and match
both final green snapshots and the final whole-owner diagnostic snapshot;
whitespace and redacted incremental secret checks are separate. The final
source review found no additional repair beyond the recorded lifetime/retry
gates; that is source QA, not runtime certification. Existing datetime/xunit2
and intentionally deassociated-transaction warnings remain; no timeout or test
assertion was relaxed to obtain a pass.

**The passing448 exclude the separate failing whole-owner diagnostic below.**
This is not full final-candidate verification, Windows full-chain acceptance,
provider/production acceptance or permission to promote.

## Reproduced activation blocker: whole HTTP-owner lifetime

`scripts/diagnostics/probe_registered_http_erasure.py` calls the **actual**
`DataPrivacyService.delete_account()` against real disposable PG/Redis while
the original HTTP process is held alive at fixed test-only pause points.
It asserts completed erasure must remain false and verifies original process
exit and pipe cleanup after releasing each pause. No xfail or acceptance
suppression is used. The real result is **2 failed / 1 passed**,27.32s:

| Actual pause point | Observed erasure while HTTP owner alive | Contract |
| --- | --- | --- |
| Preparation complete/read transaction released, before charge | `is_complete=true` | FAIL |
| SDK exit confirmed, raw charged attempt unresolved | pending | PASS |
| Final resolution commit complete, before request/app teardown | `is_complete=true` | FAIL |

The two failures occur at the intended final invariant, not setup or cleanup.
All three original HTTP processes exited and cleaned up afterward. Diagnostic
fixture exit1/OOMfalse, cgroup OOM counters0, peak547287040bytes, graceful PG stop.
The preceding attempt failed3 mapper-setup cases because a diagnostic outside
tests/ did not load tests/conftest model registration. Importing the application's
actual model set repaired that diagnostic setup; those3 failures are not evidence
of the erasure race.

The final-source repeat again has **2 failed / 1 passed**,30.503s, at the same
two intended invariants. The intermediate SDK-exited control additionally
requires the exact reconciliation-pending code, local-stop false,
reconciliation true and remote-cancellation false; an unrelated deletion error
cannot pass that control. Final diagnostic exit1/OOMfalse, peak526237696bytes,
zero cgroup OOM counters and graceful PostgreSQL shutdown. The12 changed Python
blobs are identical to both final green archives and this final RED archive.

The cause is structural: `AIExecution.local_exit_confirmed_at` describes the SDK
child, not the HTTP owner. Before reservation no SDK execution exists. After
successful resolution the charged description is generic, so the current
ledger-joined unresolved query no longer blocks deletion even though HTTP still
owns assessment/prompt/report objects. The private disclosure ACK is an acceptance
point, **not** proof that all local payload holders have stopped.

Therefore the new internal approved path must remain unactivated at public
ingress. These RED cases remain release blockers, separate from passing scoped
disclosure/financial regressions. No full erasure/local-stop claim is made.

## Required next implementation, not yet implemented

Add a separate payload-free outer HTTP-operation record; do not reinterpret the
reservation-dependent SDK record or silently join the current operation into its
own admission-blocking query. A trusted supervisor must prepare a known operation
before forwarding input and retain an exit capability bound to its original OS
process handle. The child receives only the capability hash and opaque identities.

Authenticated owner binding must commit under canonical owner/erasure locks
before founder-data preparation, then receive matching parent ACK. Identity must
come from the actual selected credential, not JSON or a quote owner. Current
full-User authentication before binding is another bootstrap lifetime constraint;
shared scalar identity admission must precede founder payload materialization.

The parent alone records outer exit through bounded separate registry I/O after
original-handle exit and owned cleanup. Unknown registration/commit ACK cannot
authorize work, retry or completion. A terminal unbound prepared row must prevent
delayed binding. Owner binding stays immutable, capabilities/incarnations must
match, and lock ordering must not invert dependent-row/User order.

Consent stop intent and actual account-erasure guards must include unresolved
outer operations independently of ledger state. SDK-exited is insufficient;
resolved financial markers are insufficient; TTL, PID lookup and worker-written
JSON are insufficient. Lost supervisor/finalization ACK stays pending. Reserve
termination, outer-registry finalization and registry cleanup time before admitting
HTTP work. The complete ready/ACK/exit process has one owner budget, not an
unbounded SQL callback inside the parent.

Required RED/GREEN acceptance includes all three diagnostic phases plus actual
reservation, SDK, teardown stalls, uncertain registration, child self-exit forgery,
wrong/stale capability/incarnation, delayed binding versus finalization, parent
death, descendant cleanup and finalization commit-reply loss. No prompt, token,
key, report or arbitrary exception may enter this durable record or status output.

## Other open gates and execution limits

Durable retry identity is also open. `Idempotency-Key` is transported but not used
as a durable operation identity. A resolved signed approval can be replayed after
cache eviction/expiry, or with refresh, to charge another execution. No idempotency
acceptance is claimed. An approval-bound atomic identity needs its own migration,
lost-commit and concurrent-retry proof; do not misuse payment-provider references.

The first512MiB full-chain attempts were genuinely OOM-killed; they are not passes.
The driver originally masked a negative signal exit via max(0,-9); it now treats
all nonzero subprocess exits as failure and checks cgroup OOM kills. AI-only
extraction omits unused frontend/docs/PDF trees from tmpfs without changing source.
The full nested HTTP/registry/SDK probe needs768MiB; one actual success peaked
554942464bytes. Full-chain fixtures require at least1572864KiB free host RAM.
Other focused follow-ups keep512MiB. One fixture runs at a time, nonroot, read-only,
networknone, one CPU,96PIDs, no host port, paid provider or retained data.
Startup10s, actual request15s and node120s limits are unchanged.

Fresh PG18.6 create_all+stamp is not historical migration or retained-data restore
evidence. Python3.15.1, Redis8.10.2, psycopg3.3.6 and cached dependency inputs are
fixed; no new package/global installation is performed. SQLAlchemy2.1.6 currency,
app Python patch pins, supported migrations/portable restore, all-route financial
paths, public pending API/NL+EN UI, full frontend/browser/security/SBOM/license,
real provider/payment/operator and full recovered product scope remain open.
Hosted Actions billing restriction is not a passing CI outcome. Main/inspection,
retained sources and the PAUSED heartbeat are unchanged.

## Evidence identifiers

Raw archives, logs and JUnit are kept outside Git in the existing marked
deadline-probe folder. No runtime payload, database or raw log is committed.

```text
approved-HTTP RED archive: D818886C7F66B7E2BD8E5253869DBDF9FFA6335A74DAB7DDD4A95EB25E49A0B8
verified372 intermediate archive: B0F01E62F2B810BBA4EB859126851FBE7BF4AE35144624459B3E88658F5F476A
strengthened141 intermediate archive: 23723735C9B51E91D6747A1302AE9031B26F05BE3E92C456F042860537A320C2
erasure mapper-setup failure archive: C45F5470BCD02742CBCA2645247FAB4E3D1D23074BBC80E8F75525321E710325
actual erasure2 RED archive: 4C418A79EB47DD2AF0B5AF66CB17F88BA5F47A3F5E7B2750597C49EF4C2F1C08
intermediate follow-up RED archive: 2EC661CD276ECB0B0391349BC89CD34AE8C53220F0C5EC570DD2CF9F15A02280
intermediate follow-up RED log: 80E6C6F9BC36F35DFFE587CFB2F079BC30906FFC0AE4393BA78121E73E62EF36
actual erasure2 RED log: 66C6049F6AA3B2FF991A509C6DA7348427F916A0E8D3913FAC907EF179B280DD
final372 archive: E32661787A6895469305B10575C27CECDBEB431E16C095797118ED88792736E4
final372 log: D28B28ECF86D69B38AC7731D8329373432EDCCA02BAE730DFA6F09BA1D23928A
final76 archive: 6296B8FA5F72A7A52C36C7DEF65B2B7D55F971B2276AB3C91881A8DB6A2FD5F5
final76 log: 6B2A0B350294A232A225E3FDF964CD1BA78CCC9252817A3ADEA4442C49DFEFDC
final erasure3 archive: 4C8A918FD9E50D3E89F6BB02FB26AE7B268C6EA6C7822327EC4BB4B4CA765965
final erasure3 RED log: A8F2E3985A422C1B66FB686894A75D45D4EE1C17F2A2AF4392C7683BB368FDFD
registered HTTP launcher: A2623275656C412A8E2995C6ECADDC7E8194538577895A742B7B072240E15FA1
PG fixture driver: DF00939345D267198B8A7D8AE1A76D3E8097FA3BE100693AC9F6D1F609F21D2E
fixture image: 619C003C5341B5B523F511DE059A7F64BE47AFB9BE40E4BFA6754AE976B3CF71
```
