# Registered HTTP fixture ordering — development checkpoint, 2026-10-23

The subsequent [offline SDK frame-order checkpoint](2026-10-23-sdk-loopback-frame-order.md)
retains these failures and records further test-fidelity work and newer exact-
source verification. Results below describe this checkpoint's frozen source.

Parent: `15f3c16f248d98f74ca5033e169939daaba3c3c4`, draft PR136 to inspection.
This is test-fidelity/verification work, not a production executor change,
activation or complete release acceptance. The recovered17-message and
44-component/13-foundation scope remains intact.

## Observed ordering defect and measurement

The preceding [SDK startup checkpoint](2026-10-23-http-sdk-startup-isolation.md)
records a standalone actual constructor pass but a registered-success startup
failure; its second-process replay assertions were not reached. Inspection
finds the test wrapper importing SQLAlchemy and assessment models before
starting the real HTTP worker. Production begins that work only after its
guard/configuration exchange. The test therefore delays the real guard ACK,
which also postpones the parent's two outer controls.

A fixed-label, startup-only observation on the published wrapper measures
1.207s of ORM imports before the guard. Parent startup to genuine HTTP guard
ACK is1.647s; first outer spawn begins1.693s after parent startup. This guarded
constructor remains RED at9.535s, cleanup confirmed, exit1/OOM=false,
peak281796608 bytes and no memory-cap events. No request, SQL/Redis service,
provider connection or founder input participates. The probe is instrumented,
not acceptance of the complete registered workflow or sole-cause proof.

## Test-only correction and regression

The fixed test wrapper now wraps the existing pure preparation model factory.
Only when production calls it after its actual guard, configuration handshake
and environment setup does the wrapper import SQLAlchemy and register the
original `loaded_as_persistent` callback, **before** invoking the original
factory. Thus accidental startup hydration is still observed. The callback
loads User/UserSession types on use and retains its original binding,
successful-authentication and matching-owner assertions.

SQLAlchemy documents this as a session-centric hook for objects loaded into
persistent state ([primary event documentation source](https://github.com/sqlalchemy/sqlalchemy/blob/main/doc/build/orm/session_events.rst)).
There is no fake guard ACK, startup-frame relay, deadline renewal, new callback
authority or removed production work. The first correction deferred only
common imports. An intermediate batch A passed5/5, but batch B passed2/4:
close-mutation and resolution-ack-loss still failed HTTP warmup. An earlier
batch B launch was refused at999828KiB free RAM, below its unchanged floor.
These intermediate outcomes are not final-source coverage.

Expanding the controlled regression to all twelve allowed modes exposed six
remaining pre-entry import failures. The final correction moves the original
mode-specific fault installation into a fixed function invoked after the real
model factory returns, still before warm ACK or request input. All original
fault bodies remain AST-identical. Mutually exclusive mode branches retain
their captured original methods; a separate read-only review found no
must-fix closure or ordering error. Actual fault execution still needs native
verification, not inference from that review.

A controlled fresh-process regression rejects Flask/ORM/model imports before
its entrypoint stand-in and verifies the listener is installed before the
original factory stand-in is invoked. It goes RED on the old wrapper at0.52s.
This is a controlled ordering test, **not** an OS-guard, hydration-denial or
native-database test. The intermediate module passed50/50. The final startup
module, including all twelve controlled modes, passes **61/61** with0 errors/
failures/skips, exit0/OOM=false, peak240181248 bytes and memory-cap events0.

Exact-AST comparison preserves the original callback's authority assertions
apart from the lazy type import. Exact-AST comparison also preserves every
fault body in its deferred scope, native spawn override and production entry.
All three
changed Python files are test-only, match the frozen archive and parse;
production source is unchanged.

## Same-budget phase observation on the intermediate correction

The same fixed-label constructor observation is GREEN at9.167s, cleanup
confirmed, container exit0/OOM=false, peak303665152 bytes and memory max/oom/
oom_kill counters0. The actual guard ACK now occurs0.463s after parent startup;
first outer spawn begins0.505s after parent startup. Deferred ORM work starts
after guard/configuration, and the listener is ready before the original
model factory. The original10s budget,0.5s cleanup reserve,512MiB/one CPU/96
PIDs and716800KiB host-RAM floor remain unchanged. These are observed timings,
not a universal performance guarantee or full integration acceptance.

Intermediate frozen source index: `7c0282bd88c9edc42726f84c710a126d53da3390`;
archive SHA256 `7fb24252bdaa968899c3c08fe8c67720edad4ebbf8eeb9d8de76f4dad09124dd`.
The final three-Python-file source index is
`7a834fa5c850be68c7958ccc5f91204e41423e4f`, archive SHA256
`5a0a95e34024913df6f85f82abd1c98721a1f194c96c81f216cf7d3046ff8364`.
Only three unchanged dependency input files are LF-normalized for the cached
Linux fixture; no dependency version is changed or installed.

## Actual registered workflow — partial final-source verification, still RED

All nine existing HTTP modes are selected as two explicit serial batches,
five and four nodes. Each retains startup10/request15/node120 limits,
768MiB/one CPU/96 PIDs and1572864KiB free-host-RAM floor. Only one disposable
fixture runs at a time, with loopback-only SDK transport and real PG/Redis.
The intermediate batch A passed **5/5**,0 failures/errors/skips: success, invalid quote, missing
acceptance ACK, backend loss and raw transaction rebegin. Initial host RAM
3534268KiB, peak658096128 bytes, cgroup max/oom/oom_kill counters0; PostgreSQL
stops gracefully, container exit0/OOM=false. No extra phase instrumentation
participates in this actual test run.

The success case now reaches and passes its second-process replay assertions:
one actual SDK POST and one durable debit/execution for the first successful
request; a brand-new HTTP process returns exact409/non-retryable
`AI_APPROVAL_ALREADY_USED` for that consumed signed approval, with no second
SDK POST, debit, result/receipt or fabricated charge claim. The test also keeps
the exact usage, cache/public-response privacy and observed-exit assertions.

Final-source batch A starts at1702148KiB free host RAM and finishes **4 passes/
1 failure**,0 errors/skips. Success (including the new-process replay), invalid
quote, missing ACK and backend loss pass. Raw-rebegin fails at the original
constructor with `PreparationUnavailable: Preparation warmup unconfirmed`;
its transaction-mutation assertions are not reached. Container exit1/OOM=false,
peak647794688 bytes, all cgroup memory-cap events0, graceful PG shutdown.
The cause of this remaining warmup failure is not established. In particular,
passing controlled import-order checks does not prove a robust startup deadline.

Final batch B is initially refused before container/report creation at679908KiB
free RAM, below the unchanged1572864KiB floor. After recovery to2266376KiB,
it runs serially and finishes **0 pass/4 failures**,0 errors/skips. Close
mutation, Redis lease loss and resolution ACK loss fail constructor warmup
before their target markers. Settlement ACK loss reaches admitted execution,
but returns503 `AI_EXECUTION_UNCONFIRMED` with pending/UNKNOWN state and no
observed SDK POST; its intended settlement-fault marker is absent. Its typed
diagnostic is `UNKNOWN/STATE_UNAVAILABLE`, input-attempted=true, registry
confirmation=false, registry cleanup=true. This is not settlement-fault proof
or a known provider outcome; do not infer retry/refund permission from it.
Container exit1/OOM=false, peak638939136 bytes, all memory-cap events0 and
graceful PG shutdown. Final native total: **4 passes/5 failures**.

The three whole-HTTP-owner erasure modes remain unrun after their hooks moved.
The host subsequently reports701080KiB free RAM, still below the native floor;
no extra fixture is started. A controlled-order pass is not proof of those
privacy assertions, and the causes of these native failures remain open.
No intermediate pass replaces a missing or failing final-source result.

Evidence outside Git: `cp-http-warmup-20261023-qa01`,
`registered-order-before.log`, `registered-order-after.log` and their fixed-
label reports, `registered-order-red-checks-reports`,
`registered-order-green-checks-reports`, `verify_fixture_order.py` and the
actual intermediate `registered-order-a-pg-reports`/`registered-order-b-pg-reports`,
expanded RED `registered-mode-red-checks-reports`, final startup
`registered-mode-final-checks-reports` and final native `registered-final-*`.
Trace wrappers stay outside production/repository code.

No main/inspection merge, public ingress activation, deployment, retained-data
mutation, daemon restart, resource/deadline increase or maintenance activation.
Full backend/migration/restore, Windows, browser, dependency/license/OS-SBOM,
provider/payment and operator gates remain distinct and open.
