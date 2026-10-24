# Registered native AI controller — 2026-10-23

Status: **95 focused checks pass; production route still inactive**. This
connects the durable registry to the actual guarded SDK runtime. It is not a
complete request-deadline, privacy, billing, browser or production acceptance.
No main/inspection promotion, deployment or paid provider call was performed.

## Implemented boundary

`ai_execution_controller.py` now prepares one committed owner/reservation claim,
uses it for fresh admission and control reads, runs the actual native SDK child,
and attempts a committed terminal acknowledgement before returning a completed
provider response. It does not charge/refund, settle, publish or validate a
venture report. The route has not been switched to this controller.

Database control runs in a separate private registry process. Server SQL
timeouts alone do not bound client connection/pool/network waits:
[statement_timeout starts at server arrival](https://www.postgresql.org/docs/18/runtime-config-client.html#GUC-STATEMENT-TIMEOUT),
while [libpq connection timeouts apply per host](https://www.postgresql.org/docs/18/libpq-connect.html#LIBPQ-CONNECT-CONNECT-TIMEOUT).
The parent therefore has an independent absolute watchdog and bounded private
IPC; server statement/lock/idle-transaction timeouts remain defense in depth.
Ending the local broker is not proof of immediate server-backend/lock release
under an arbitrary partition. OS process creation itself retains its documented
interruption limits; this is not a complete HTTP-phase budget.

- The registry uses a fixed isolated script, minimal environment and a separate
  Windows Job/Linux parent-death guard before receiving DB credentials. No key,
  prompt or provider output crosses into it. It loads the installed model
  registry, not `src.main`, schema creation, migrations or background jobs.
- Config/claim frames are bounded to16KiB. One fixed owner, reservation,
  incarnation and claim use sequential, numbered admit/poll/exit/unknown
  operations; no arbitrary SQL/model/operation dispatch, reconnect or retry.
  Only a committed production-service operation emits its matching ACK.
- Startup, each exchange, SDK work, durable finish and cleanup consume the
  server-owned monotonic budget. Late/lost ACKs fence the channel; there is no
  replacement broker, automatic refund or direct SDK fallback.
- The ordinary post-registration error path is typed `AIExecutionUncertain`.
  Even invalid request input or an exhausted SDK budget after preparation must
  not fall through a future route's generic refund handler. Such a record stays
  conservatively PREPARED/pending; no terminal evidence is invented.

The resulting evidence remains deliberately separate:

| Observation | Durable meaning | Not established |
| --- | --- | --- |
| Admission committed, then withdrawal before input | Historical ADMITTED permission; explicit runtime input=false plus confirmed local exit can record NOT_DISPATCHED | Remote cancellation or automatic financial resolution |
| SDK input attempted, local stop observed, terminal ACK committed | EXIT_CONFIRMED with UNKNOWN provider disposition | Provider cancellation, refund or completed erasure |
| SDK exit observed but registry connection/ACK lost | Old pending durable record remains; completed response withheld | Durable exit confirmation or permission to retry |
| No returned SDK process handle, UNKNOWN-local ACK committed | UNKNOWN local state; pre-admission provider disposition remains separate | Confirmed local exit |

Migration `ai_execution_input_disposition` permits admitted-but-proven-no-input
only with a local exit timestamp (the existing exit-state constraint still
applies). The trusted hook additionally requires explicit input=false; absence
of proof, a timeout or a lost ACK cannot substitute. Downgrade takes an exclusive
writer lock and refuses rows the old constraint cannot represent. The isolated
DDL test exercises both old/new constraints, preservation refusal and compatible
round-trip; it is not the complete supported migration/backup-restore matrix.

## RED evidence and fixes

The unchanged legacy PG/SDK diagnostic was rerun on Python3.15.1: exact owner
backend termination permits committed revocation while the SDK and supervisor
remain alive; orderly local-stop control passes. Expected RED/positive exits1/0
and explicit cleanup match. Its log hash is
`79136117917001cadb99e436d08926ea4191d4bbb23e5c04f6d7122eb8ab36b1`.
That route remains unchanged; the new controller is a different, tested path.

Source review identified two additional defects, reproduced before repair:

1. All three refused registry thread starts raised an unstarted-thread join
   error during cleanup, masking `RegistryUnavailable`; a committed pre-input
   UNKNOWN-local ACK was also reported unconfirmed. Four targeted PG cases went
   RED (log`5e62b70b75f85c8d32967e23bd5da96a783d73ae6493c82ef2c88e8bc4e9a46b`).
2. The same cleanup defect produced three Windows native subtest errors and
   unclosed pipe warnings (log`2081cb9d832f763e4606ed68bed5e64d14a921e387bf3df409c87592b2f8a9f3`).

The shared thread join helper now handles every owned thread independently,
skips never-started objects and preserves uncertainty on failed joins/live pipe
owners. Public [Thread.ident semantics](https://docs.python.org/3.15/library/threading.html#threading.Thread.ident)
distinguish never-started objects from exited threads. Job/pipe cleanup is not
skipped by an unstarted join. ACK confirmation is now separate from matching a
remote provider outcome; successful output still needs all success/exit/cleanup
evidence. Read-only specialist review found no further concrete blocker in
this increment; review alone is not runtime acceptance.

The first combined run had8 controller cases and40 registry cases pass, but its
2s handshake test never reached the socket. That is **not** handshake evidence.
The final test explicitly observes accepted TCP plus actual PostgreSQL handshake
bytes within a5s test budget and confirms closed child/pipes. It does not claim
to isolate which timeout/kill mechanism ended a particular client syscall.

## Final serial verification

| Exact selected suite | Passed | Failures/errors/skips | Test time |
| --- | ---: | --- | ---: |
| Real PG + native SDK controller | 13 | 0/0/0 | 31.680s |
| Registry/financial fencing | 40 | 0/0/0 | 5.760s |
| Existing concurrent revoke/delete controls | 2 | 0/0/0 | 1.419s |
| Native SDK Windows | 20 | 0/0/0 | 33.151s |
| Native SDK Linux | 20 | 0/0/0 | 32.987s |

Controller coverage: successful SDK response with durable exit ACK; actual
withdrawal during a stalled SDK POST; exact identified registry PG-backend
termination after POST; admitted permission then pre-input withdrawal/no POST;
operator stop after POST; invalid input with retained pending raw reservation;
actual accepted PostgreSQL handshake stall; refusal of inferred no-dispatch;
controlled unowned SDK launch uncertainty; three controlled refused thread
starts; and real isolated upgrade/constraint/downgrade preservation.

All SDK I/O is actual Groq1.7.0/HTTPX0.28.1 through the existing synthetic-only,
fixed-official-request loopback wrapper. No external network fallback, paid
provider, production data or synthetic successful SDK object is used. Controlled
launch/thread failures are labeled controls, not actual OS-resource-exhaustion
acceptance. Windows native checks do not establish Windows registry/PG behavior.

Linux uses Python3.15.1, Psycopg3.3.6 and PostgreSQL18.6 in immutable fixture
`sha256:430c828d053acf79d32b2cbe4d491367246ea68c5f05b84c0e4f5659ce8a29a5`.
One workload at a time: network none, nonroot/read-only, no capabilities,
no-new-privileges,512MiB RAM/swap limit,1 CPU and96 PIDs. A resource snapshot
during native checks showed166.1MiB/512MiB and16PIDs, not a peak measurement.
Final inspection: exit0, OOM=false, PG graceful shutdown confirmed. No retained
DB, volume, backup or recovery archive was removed.

Frozen full-backend/diagnostic input archive:
`6aecf810336a2ef6fb4f9fcbd4f3ae4c4ed7fafa55d0bac4c7f986cb177cda3a`.
Only CRLF-to-LF normalization of the three content-identical dependency inputs
was permitted; all other archived bytes were unchanged. Driver SHA256:
`3b70f2ec582005c54cc401f5e7d10ad22e409e7de5cab115e516cb292e8c6de5`.
Combined final Linux log:
`72baffddc4622ce2e76d15d38c96679a2f9d739a0060f76781283b6a82bf0d88`.
Windows final native log:
`01908b33aa184ecf637f2dd5e0c8896c6acd03afc6b935325cfb97c8f9860695`.
Raw logs/JUnit/database artifacts stay outside Git.

The equivalent test commands require a newly created, explicitly confirmed
disposable PG runtime; never point them at retained or production data:

```text
python -B -m pytest tests/test_postgres_ai_execution_controller.py -vv
python -B -m pytest tests/test_postgres_ai_execution_registry.py -vv
python -B -m pytest tests/test_postgres_ai_boundaries.py::test_postgres_ai_final_boundary_serializes_revocation_and_deletion -vv
python -B scripts/diagnostics/probe_ai_native_runtime.py
```

## Still required before activation

Release old parent owner transactions before broker registration; introduce
trusted request context binding owner/reservation/attempt/deadline; propagate
typed uncertainty through the service fallback and **both** route refund paths;
claim-fence financial mutations/publication and preserve valid-result handling
after Redis lease loss. Add complete route/deletion/status/reload/UI tests and
actual registry parent-death/Windows PG/DB-client stall/concurrency coverage.
Do not infer a legal retention/reconciliation authority or remote cancellation.

Full supported migrations/retained-backup restore, complete backend/frontend/
browser/image/SBOM/license and operator/provider/privacy acceptance remain open.
App Docker/Render/compliance Python pins still need coordinated3.15.1 refresh;
scoped current test tools are not complete dependency/runtime currency. Host
software was not upgraded. The version heartbeat remains paused. Main and
inspection remain unchanged; focused checks do not satisfy conditional promotion.
