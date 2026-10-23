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

## Remaining native evidence and release gates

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
runtime failures. Actual HTTP/replay and whole-owner erasure on final Core4
remain unverified at this point; earlier-source outcomes do not fill that gap.
No resource floor is waived.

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
`sealer-core1*` through `sealer-core4*`, and `verify_sealer_source.py`.
Private payloads, raw runtime logs and local databases are not committed.
Full backend/migration/retained restore, supported Windows runtime, browser/
frontend graph/build, vulnerability/license/OS SBOM, real provider/payment and
operator acceptance remain separate open gates. Main/inspection stay separate;
maintenance automation stays PAUSED.
