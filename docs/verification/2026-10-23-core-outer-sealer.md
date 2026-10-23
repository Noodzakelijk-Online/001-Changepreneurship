# Core-only outer sealer — development checkpoint, 2026-10-23

Parent: `e6cc39bc6bbbbfbc1758231ab4c634527d65e2ad`; draft PR136 to inspection.
Production-readiness remains open across the recovered17-message,
44-component/13-foundation scope. No activation, deployment or main promotion.

## Narrow production change

The preceding [SDK checkpoint](2026-10-23-sdk-loopback-frame-order.md) records
6 native HTTP passes/3 constructor warmup failures. The independent sealer
previously initialized Flask and ORM despite only persisting the trusted
parent's unknown/observed-exit decision. Its new fixed SQLAlchemy Core adapter
avoids that duplicate model initialization; the primary authentication,
preparation and binding path and the HTTP model set remain unchanged.

This retains the existing SQLAlchemy/psycopg dialect and URL policy rather
than introducing a second connection-string parser. Engine construction
opens no connection. The genuine parent guard and configuration validation
precede warm-ready; a sealer accepts exactly one exit/unknown command with
sequence1. There is no authentication, prepare, bind or arbitrary-SQL API.

Shared pure policy checks exact authority, both private capabilities, three
incarnations and the owner observed before locking. Bound rows retain the
canonical User-advisory/User-row/operation-row lock order. An initially
unbound row that becomes bound is rejected, not adopted with inverted locks.
Transitions are monotone; new exit timestamps are UTC after locks. Existing
DDL, transition triggers and the broad deleted-account write fence remain.

A read-only specialist found an initial compatibility defect: the former
ORM finalizer's before-flush guard rejected writes to tombstoned owners,
despite allowing the owner lock itself. The Core adapter now preserves this
rule explicitly. Both adapters reject unconfirmed-row writes with the same
ValueError; an already-terminal tombstoned row permits read-only status.
Six actual PostgreSQL equivalence controls cover this boundary.

Every attempt uses a fresh transaction and is consumed even on connection or
commit uncertainty. Commit must return before status/ACK. No reconnect/replay,
row recreation, timeout extension or exception refund is introduced. SQL
capability bookkeeping is not native exit evidence: the original observer,
identity-stable handles and cleanup requirements are unchanged. Remote
cancellation remains false and provider/billing uncertainty remains separate.

## Boundary and connection-policy regression evidence

The actual fresh-process sealer probe arms the real Linux parent guard while
rejecting Flask, every model module and the ORM operation service. It denies
psycopg connections during warmup. Actual guard-ready/warm-ready frames precede
expected EOF rejection; no synthetic command/ACK substitutes for execution.
Before the production change this regression fails on the Flask import:
1 fail/64 pass, exit1/OOM=false, peak267931648 bytes, memory-cap events0.

Final Core4 passes39 sealer unit tests in1.02s and67 startup tests in41.31s:
106 total,0 failures/errors/skips, exit0/OOM=false, peak251240448 bytes, cap
events0. An earlier Core3 run passes the same106 tests, peak257830912 bytes,
cap events0; byte comparison proves identical production/unit/startup files.
Only the separately executed PostgreSQL test file was extended for Core4.

The first two unit attempts each fail10 URL-comparison cases while67 startup
checks pass. The initial comparator incorrectly compares separate per-engine
AdaptersMap objects by identity; its next version incorrectly assumes every
NoneType/binary-format combination has a dumper. The final comparator checks
the public adapter classes and identical unsupported-format errors. These are
recorded test-comparator defects, not inferred runtime connection failures.
Ten URL cases compare actual intercepted DBAPI arguments with the existing
Flask engine, without connecting;11 invalid URL/policy cases fail closed.

## Actual PostgreSQL policy evidence

The first policy launch refuses539952KiB free RAM before container creation;
the unchanged floor is716800KiB. A later serial launch at1103032KiB succeeds:
46 new Core/ORM policy cases and52 existing outer-operation cases pass98/98,
0 failures/errors/skips, exit0/OOM=false, peak325296128 bytes, cap events0.
PostgreSQL stops gracefully. Existing UTC deprecation warnings remain; this
is not a claim that the repository is warning-free.

The new cases compare complete immutable rows and status contracts, preserve
terminal timestamps, deny forged capabilities and missing rows, exercise both
real late-binding schedules, and observe actual lock waits with PostgreSQL
backend identities. Fixed statement/lock/idle limits remain1000/500/1000ms.
Actual commit-then-error preserves the durable commit but emits no success;
actual backend termination before UPDATE cannot fabricate completion. One-use
and no-replay rules remain after these faults. These are disposable-schema
checks, not retained-data migration/restore acceptance.

## Native process/authentication evidence

On final Core4,20 native outer-registry methods pass in104.88s,6 actual
scalar-authentication modes pass in36.81s and8 uncertainty/fallback cases pass
in2.31s:34/34,0 failures/errors/skips. Serial fixture starts at3268844KiB free
host RAM, exit0/OOM=false, peak431726592 bytes, cap events0, graceful PG stop.
Real guarded processes cover lost primary/final ACKs, absent records, busy
close, original-handle substitution, false cleanup signals, wrong roles,
stopped-owner admission and actual blocked owner SQL. This preserves independent
sealing after original exit without turning uncertainty into success/refund.
The native auth path remains scalar, one-attempt and commit-before-ACK.

## Same-source HTTP, erasure and startup follow-up

Native runtime, actual registered HTTP/replay, whole-owner erasure and an
uninstrumented startup observation are tracked separately. A real, unmodified
full constructor reaches ready in8.664s under the original10s/512MiB/one-CPU
profile, request_admitted=false, cleanup=true, exit0/OOM=false,
peak284381184 bytes, cap events0. Host RAM is2470084KiB at launch. This includes
all existing HTTP models and both independent controls, but no PG/Redis
service or admitted request. One successful startup does not establish a
robust timing improvement over the earlier instrumented8.418s observation.

The next registered HTTP batch is refused before container/report creation
at846200KiB and later1333288KiB free host RAM; its original floor is1572864KiB.
An exact Core4 unit rerun is initially refused under its716800KiB floor, then
runs successfully as recorded above. These refusals are not test passes or
runtime failures. At publication of the first Core4 checkpoint the actual
HTTP/replay and whole-owner erasure selection was still unverified. After RAM
recovery, the following serial fixtures run on the same unchanged Core4 bytes;
the earlier refusals remain part of the record. No resource floor is waived.

| Actual final Core4 selection | Pass | Fail before intended assertions |
| --- | ---: | ---: |
| Registered HTTP batch A, five modes | 2 | 3 |
| Registered HTTP batch B, four modes | 3 | 1 |
| Whole-owner erasure, three phases | 2 | 1 |

All five failures are `PreparationUnavailable: Preparation warmup unconfirmed`
during the actual constructor, before the intended route/fault/pause marker.
There are0 errors/skips. Batch A starts at1895896KiB free host RAM: missing ACK
and backend loss pass; success, invalid quote and raw rebegin fail warmup.
Exit1/OOM=false, peak626647040 bytes, cap events0, graceful PG stop. The backend
loss case reaches actual blocking/revocation and refuses unsafe disclosure.
The success-case new-process consumed-approval replay remains unreached.

Batch B starts at3726928KiB: close mutation, settlement ACK loss and resolution
ACK loss pass their original fault assertions; Redis lease loss fails warmup.
Exit1/OOM=false, peak627343360 bytes, cap events0, graceful PG stop. Both passing
ACK-loss cases preserve their financial/execution assertions rather than
turning a missing reply into rollback, refund or a second SDK dispatch.
Final registered HTTP total is5 pass/4 warmup failures, not an accepted gate.

The erasure fixture starts at1677984KiB. Preparation and post-resolution phases
pass: while the original HTTP owner remains alive, deletion stays incomplete
with `ai_execution_stop_pending`, local stop pending=true and remote cancellation
confirmed=false; original exit/cleanup is then observed. SDK-exited fails
constructor warmup before its pause/assertions. Total2 pass/1 fail in35.23s,
exit1/OOM=false, peak591511552 bytes, cap events0, graceful PG stop. This does
not prove the remaining phase, complete account purge or remote cancellation.

A separate fixed-label registered-wrapper startup observation starts at
2863620KiB and is ready in9.054s under the same10s/512MiB/one-CPU limits,
cleanup=true, exit0/OOM=false, peak282619904 bytes, cap events0. No request,
PG/Redis service, provider POST or execution fault participates. AST comparison
proves the updated outer-worker trace adds only fixed-label calls, with both
real warm ACK sites preserved. Earlier trace helpers remain unchanged.

In that observation the complete HTTP app takes5.830s. The independent sealer
is warm by parent+4.595s and the primary by+7.001s. The SDK registry begins only
after app setup and takes a further2.563s (worker CPU2.100s), becoming the last
observed readiness dependency. All HTTP models remain. CPU throttling is present;
neither this passing trace nor earlier resource observations establish the
sole cause of the five native failures. No robust timing improvement is claimed.
The next investigation targets SDK-registry initialization cost/shared policy,
not larger budgets, omitted models, repeated runs until green or false ACKs.

A read-only source review proposes a Core-only adapter for the fixed SDK
registry operations, not an import deferral until after warm-ready. It is not
implemented or timing-accepted here. Parity must include canonical owner locks,
explicit deleted-owner rejection, latest consent by maximum ID per category,
exact raw reservation/claim/outer-binding checks, complete Python-side row
defaults, denied-admission commits and UNKNOWN financial blocking. Shared
binding-only validation must not disclose the parent's exit capability to
the SDK registry. Differential PG/race/fault and all original native gates
would be required before treating that candidate as an improvement.

The current Node26.12.1 runs58 focused consent/waiting/localization checks with
64MiB old-space and serial files:58 pass,0 failures/cancelled/skips/todos,
401.2682ms. These exercise actual state controllers, strict server snapshots,
lost-write/readback handling, protected-operation preservation, no automatic
mutation retry and NL/EN safety copy. No dependencies are installed. They are
not rendered browser, full frontend graph/build or deployed UX acceptance.

All fixtures remain serial, non-root, network-isolated, read-only and bounded
to one CPU/96 PIDs. Policy/unit/runtime use512MiB and716800KiB free-host RAM;
registered HTTP/erasure use768MiB and1572864KiB free-host RAM. Startup10,
request15, per-node120 seconds and cleanup reserve0.5 seconds are unchanged.
No unrelated application is closed and no daemon restarted.

Final Python source index: `b5d10b580c520f20b9865172b8f09880e93e9f4e`.
Core4 normalized archive SHA256:
`11e752780d923d7bd4e17c7a115b061a4a617141661779d907bd9a430916bae1`.
Core3 unit archive SHA256:
`441fc1db0e9b809beee8a300de03c6fadd6bf6910adc85c8774ff6274b3ef976`.
Only three unchanged dependency inputs are LF-normalized for cached Linux
fixtures. AST/source comparison proves primary auth/prepare/bind and DDL
unchanged and staged Python bytes match Core4. No dependency download/change.

Evidence outside Git: `cp-http-warmup-20261023-qa01/sealer-red*`,
`sealer-core1*` through `sealer-core4*`, `core4-privacy-waiting.xml`,
`verify_sealer_source.py`, `verify_trace_core4.py` and fixed Core4 phase helpers.
Private payloads, raw runtime logs and local databases are not committed.
Full backend/migration/retained restore, supported Windows runtime, browser/
frontend graph/build, vulnerability/license/OS SBOM, real provider/payment and
operator acceptance remain separate open gates. Main/inspection stay separate;
maintenance automation stays PAUSED.
