# HTTP startup investigation — development checkpoint, 2026-10-23

Follow-up: the [SDK startup-isolation checkpoint](2026-10-23-http-sdk-startup-isolation.md)
records newer source and its actual full-HTTP startup result. The failures and
measurements below remain historical evidence, not that newer source's status.

Parent: `3912fd4e22e964d3dbbb6b1fd0c7679028a6858c`, draft PR136 to inspection.
The work below is not a production-ready or promoted checkpoint.
The actual10-second startup gate is still RED. The full recovered17-message,
44-component/13-foundation and release/operator scope remains active.

## Reproducer and measurement

An actual `InsightsHTTPRunner` constructor, with the original10-second absolute
startup deadline and0.5-second cleanup reserve, fails without any PostgreSQL or
Redis service, request admission, prompt or provider network. Thus SQL execution
and the new approval-consumption path are not required to reproduce the startup
failure. This does not establish a sole root cause.

The fixed-label trace on the published production bytes observes HTTP app
initialization taking4.076 seconds, then its SDK registry taking2.955 seconds.
The first outer-control worker starts9.277 seconds after parent startup begins,
too late to complete both controls before the existing9.5-second work deadline.
CPU quota throttling is present; attribution to CPU alone is not proven. No
credentials, configuration values, report or user content enter the trace.

The startup-only fixture is network-disabled, nonroot/read-only,512MiB, one CPU,
96 PIDs, with a716800KiB minimum free-host-RAM preflight. No other applications
are closed. The existing native HTTP/PG fixture retains its separate768MiB and
1572864KiB host floor. Request15/node120 limits are not increased.

| Probe | Actual constructor outcome |
| --- | --- |
| Published source, startup only | RED at9.576s; cleanup confirmed; no OOM |
| Published source, fixed phase trace | RED at9.525s; outer warmup; no OOM |
| Published source,298 checked-hash source caches built before startup | RED at9.543s; no OOM |
| Overlap experiment, no precompilation | RED at9.616s; no OOM |
| Overlap plus checked-hash precompilation | RED at9.619s; no OOM |

Explicit precompilation took1.71/1.62 seconds outside constructor admission. It
did not resolve startup, so no Dockerfile compilation change is adopted here.
Caches were only an isolated packaging experiment. Python's checked-hash cache
rules and `-B` write-vs-read semantics were checked against primary CPython
documentation through Context7. Source, imports and deadlines were preserved.

## Local implementation under verification

The experiment splits guarded process construction into begin/configuration and
await-warm phases, without background constructor threads. Popen/Job ownership
remains synchronous. Only import/ACK waiting overlaps. The full HTTP worker
begins fixed primary/sealer controls only after its own OS guard and complete
configuration write. Every await is bound to the original deadline/reserve;
deferred instances remain unready and cannot send mutation RPCs or admit work.

Control adoption checks original HTTP identity/readiness/liveness, exact control
objects/Popen/Job handles, poison/exit flags and queued unexpected/EOF frames,
including a recheck after both warm ACKs. A queued warm ACK is not sufficient
if a control has already exited. Role substitution must never redirect cleanup
or RPC to a replacement. Original partial owners remain retained; cleanup can
remain unconfirmed. Windows Popen still cannot be portably interrupted.

HTTP startup/idle shutdown closes only unprepared controls and keeps local exit
distinct from composite cleanup. Prepared or lost-prepare-ACK paths retain the
independent sealer for the existing finalization protocol. There is no startup
SQL/RPC, new authority, timeout-based retry/refund or public ingress activation.

## Evidence limits and next action

### Subsequent model profiling and pure supervisor identity — still WIP

The next fixed-stage trace on the published production bytes measures full
model autoload at0.416s, route loading at0.742s, the complete HTTP app at2.748s
and its nested SDK registry at3.064s. The parent then spends1.438s before the
first outer worker starts. Model trimming is not justified by this result:
the complete model set, all44-component/13-foundation backing and broad privacy
discovery remain unchanged.

Inspection identifies an avoidable supervisor dependency: private identity
validation imported `owner_http_operation_service`, pulling in Flask/ORM/models.
The working version moves its seven pure definitions into
`owner_http_operation_identity` and reexports the exact same objects from the
old service. Exact-AST comparison confirms those seven definitions and all15
database-operation definitions are unchanged. No authentication, lock,
transaction, durable-state, model, pricing or consent behavior is redesigned.

Parent control setup now performs only bounded wire-shape/authority validation.
The actual guarded worker still invokes full SQLAlchemy URL-policy validation
before app creation, warm readiness or any RPC. The wire check is explicitly
not authoritative database URL approval. Two real-worker invalid-URL controls
are executed in the48-check startup selection: each real guarded child exits2
without warm readiness, and native cleanup is confirmed by that test.

The parent also used to import ORM-backed `insights_owned_operation` solely for
the registered-response digest. That pure digest now lives in the existing
`insights_report_identity` module and is reexported unchanged.36 exact original-
vs-new digest vectors match; the report-snapshot function is unchanged.

A fresh Windows interpreter import-blocker goes RED on the old supervisor's
database-service import, then GREEN on the revised source. It blocks Flask,
SQLAlchemy, all founder models and the database operation service while running
actual identity serialization, parent wire validation, registered-response
validation and tampered-digest denial. Final measured pure probe:0.183s. This
is dependency/behavior proof, not native HTTP/PG, database-policy or timing
acceptance. Read-only review found no must-fix extraction regression.

The complete constructor on this new `identity1` snapshot still fails at9.542s
under the original10s/512MiB/one-CPU limits; cleanup is confirmed and no OOM is
reported. A one-variable scheduling prototype—outer controls after HTTP/SDK
warmup—was initially refused below the RAM floor, then ran after recovery and
also failed at9.571s. It is an instrumented scheduling prototype, not a changed
production constructor or accepted runtime improvement. No Dockerfile
precompilation, deadline increase or model omission has been adopted.

A separate128MiB read-only inspection finds matching interpreter magic and
source timestamp/size headers for the installed Flask, Flask-SQLAlchemy,
SQLAlchemy, SQLAlchemy ORM, Groq, HTTPX and Pydantic entrypoint caches. This is a
bounded cache check, not an audit of every installed dependency. It does not
support recompiling dependencies as the next fix.

`identity1` source tree: `5bac99dfac40bddca0b5b0b76bc045e61cce4178`; normalized
archive SHA256: `e6dea2a25fd5a39e1be08d9fb512e73f2194ecafbb64979233e70f1b091d1d5c`.
Nine changed Python source members match staged archive bytes and parse. The
earlier250-check selection below predates these identity changes and is not
re-counted as current-source coverage.

Four complete current-source JUnit reports record **254 passes,0 failures,
0 errors,0 skips**:48 startup/identity checks,64 HTTP protocol checks,19 real
signed-approval/offline-SDK checks and123 provider-failure checks. The startup
selection includes fresh-process purity/reexport checks and actual invalid-URL
worker rejection; controlled doubles do not become full native HTTP proof.
The original Docker-run client and its existing inspect observer subsequently
returned: **container exited0, OOM=false**, finished2026-10-23T09:23:32.868Z.
The initially pending observation was resolved without a duplicate run, daemon
restart or other service change. These terminal observations apply only to
this disposable test container, not to all production/Windows cleanup paths.

After that terminal confirmation, the five-node native PostgreSQL follow-up
completed under the unchanged512MiB cap and716800KiB host floor: **90 passes,
1 failure,0 errors/skips** across91 tests. Initial free-host RAM was5675396KiB.

| Current identity1 PostgreSQL selection | Passed | Failed |
| --- | ---: | ---: |
| Owner HTTP operation policy | 52 | 0 |
| Native outer registry lifetime | 20 | 0 |
| Native scalar authentication | 5 | 1 |
| Prewarmed SDK registry fault/startup controls | 7 | 0 |
| Durable one-use approval/concurrency | 6 | 0 |

The valid scalar-authentication case fails **before authentication**, during
`OwnerHTTPRegistry` construction: `_finish_startup` raises
`OuterRegistryUnavailable: Outer registry warmup unconfirmed`. Its original10s
budget was not extended; no blind rerun or weakened assertion follows. The
other five authentication cases pass, but do not erase this failure. This is
an additional startup failure, not evidence of incorrect credential acceptance.
The exact underlying reason for that warmup failure remains unestablished.

The fixture exits1 as expected for this failed selection. Its disposable
PostgreSQL server is explicitly gracefully stopped; container exited/OOM=false,
`oom`/`oom_kill` counters0, memory peak536875008 bytes and cgroup `max` events221.
Memory-cap pressure was observed; it is not proof of the failure's sole cause.
These tests cover outer SQL policy, actual control lifetime/authentication,
registry faults and approval uniqueness, not the complete release gate.
Actual registered HTTP/request replay, Windows lifecycle and the complete
release gates remain separate and unverified.

An intermediate frozen selection passes230 checks. The later `overlap4` frozen
selection passes **241/241**, no skips/errors/OOM:35 startup checks,64 HTTP
protocol checks,19 real signed-approval/offline-SDK checks and123 existing
provider-failure checks. Three startup checks use real guarded idle processes;
the remainder of that startup module uses controlled state/handle doubles.
These do not prove the full HTTP constructor meets its deadline or constitute
native PostgreSQL, browser, live-provider or production acceptance.

Read-only review found the queued-warm/dead-control, whole-channel replacement
cleanup and pre-RPC handle-substitution gaps. Original-by-role cleanup now leaves
replacements untouched, and every control RPC rechecks its exact retained role,
Popen/Job identity and health. The `overlap5` preflight refused to start below
the host-RAM floor; that refusal is not a test failure, skip or pass.

After RAM recovered, the final `overlap6` frozen selection completed:
**250/250 passed,0 failures/errors/skips**, no OOM, peak269332480 bytes. Its four
nodes are44 startup/identity checks,64 HTTP protocol checks,19 signed approval/
offline-SDK checks and123 provider-failure checks. The44 startup checks include
the same three actual guarded-idle-process controls; other cases use controlled
state/handle doubles. All four changed Python files match the frozen index and
pass standalone syntax parsing. Earlier230/241 selections overlap this final
selection and must not be added as independent coverage. This does not prove
the complete constructor, actual registered PG/HTTP/replay or Windows lifecycle
on these final bytes. Those remain unpassed/unverified gates.

Evidence outside Git: `cp-http-warmup-20261023-qa01`, startup logs, stage JSONL,
`overlap2-checks-reports`, `overlap4-checks-reports` and `overlap6-checks-reports`.
Current identity reports: `identity1-checks-reports/serial-0.xml` through3 and
`identity1-pg-reports/targeted-pg-0.xml` through4;
startup evidence: `models-profile.log`, `identity1.log`,
`identity-after-http.log`; proposed PG follow-up: `run-identity-pg.ps1`.
Earlier overlap6 source index tree: `a6d40e87e9faf04e30cb2290a3f22227cf1273f0`.
Frozen normalized archives:

| Snapshot | SHA256 |
| --- | --- |
| Overlap2 | `afe6444fcd6872af3129d6b30bda5040e543c8ff8100a722b9cdded48fa974c3` |
| Overlap3 | `dadffb70ea7a373a9c044005ed2dc6dc9722ca3966e81490fe37e69c07d280ba` |
| Overlap4 | `5a7d49b25ffd0d4bdf05bb26b1dd784cd7d4a6d495beb814ba86938647fa2d15` |
| Overlap5 | `bbc0d64598213e1a31dd66337fd0521d92989e79c84c375171d42bc476c3b3e9` |
| Final overlap6 | `59025b39cf9dd03e7df962f4688e39a13247ef7ce4eade618f5b44cb3c13f3e8` |

Next: distinguish the native scalar-control warmup failure from the full HTTP
constructor failure with phase-specific, payload-free measurement. Neither tested
full-HTTP startup order has passed: further latency design must preserve the original
deadline and complete worker authority. Do not raise deadlines, delete required
models, weaken privacy/financial guards or treat an isolated pass as release
acceptance. Actual registered HTTP/replay, native PG/Windows lifecycle and full
backend/migration/restore/browser/dependency/license/operator gates remain.
This source/evidence checkpoint may be saved to the existing inspection-only
draft PR; it is not promotion authority. No main/inspection merge, retained-data
mutation, deployment, daemon restart or maintenance activation follows.
Maintenance stays PAUSED.
