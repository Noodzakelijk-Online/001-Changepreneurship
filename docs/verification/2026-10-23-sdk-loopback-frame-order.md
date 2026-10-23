# Offline SDK frame-order fidelity — development checkpoint, 2026-10-23

Parent: `2f58ce97d3966b5b30c9a0f02474aff72f2cd4db`, draft PR136 to inspection.
This changes test/diagnostic code, not production workers, release budgets or
public activation. The recovered17-message/44-component/13-foundation scope
remains active. All previous failed results remain evidence, not erased runs.

## Separate startup and execution observations

The previous [HTTP fixture-order checkpoint](2026-10-23-registered-http-fixture-order.md)
records4 native HTTP passes/5 failures. A further fixed-label, startup-only
observation on those exact production bytes reaches ready at8.418s under the
unchanged10s/512MiB/one-CPU limits, cleanup confirmed, exit0/OOM=false,
peak303722496 bytes and memory-cap events0. Actual raw-rebegin fault execution,
PostgreSQL, Redis and a request do not participate in this observation.

HTTP app construction takes5.937s, followed by1.932s of SDK-registry warmup.
The model set remains complete. CPU throttling is observed, but its role in
the earlier failures is not established. A single successful constructor does
not prove robust startup or supersede failing native integration results.

The preceding settlement diagnostic gives a7.677s controller budget. Existing
controller/native tails leave4.677s for native work; the observed native end is
4.691s. Readiness/admission at2.889/2.928s leaves about1.75s for the post-input
SDK path. Source inspection confirms the warmed registry clears its startup
deadline, then receives a fresh request deadline during preparation. These
observations are consistent with work-budget expiry, not proof of the cause
of `STATE_UNAVAILABLE`: SQL/IPC failure remains possible. No retry, refund,
known-provider outcome or completed-erasure claim follows from that uncertainty.

## Concrete test defect and correction

The offline SDK wrapper imported HTTPX before calling actual production main,
its genuine guard, ready ACK or frame validation. Production imports its SDK
only after those boundaries. The wrapper now calls the original validator,
installs the unchanged offline transport, and returns the exact validated
object. Invalid input and EOF do not import HTTPX. No early ACK, skipped guard,
production endpoint override, new exception refund or deadline renewal is added.

The hook changes `main.__globals__['validate_frame']`, not merely the dictionary
returned by `runpy.run_path`. Installed CPython3.15.1's `Lib/runpy.py` returns a
copy of the temporary globals; the function retains its live namespace. The
actual-call regression checks that the offline client was installed before
Groq import. A separate read-only review finds no must-fix hook/fidelity issue.

Exact-AST comparison preserves both transport/client classes, fixed official
POST origin/path and synthetic-key check, zero retries/trust-env refusal,
resolver fault body, synthetic no-read mode and abnormal/extra-output cases.
Import work still consumes the native execution budget; moving its test seam
is not a claimed performance repair or weaker native acceptance criterion.

## Regression and native SDK evidence

Three fresh-process regressions use installed production main, actual Linux
parent guard, real ready frame and original validation. They block HTTPX before
validation, check offline-client installation, and stop before Groq/network.
Valid, malformed and absent input all fail on the old wrapper:3 failures/
61 passes. After correction the complete startup module passes64/64,0 errors/
skips, exit0/OOM=false, peak260124672 bytes and memory-cap events0.
These are boundary tests, not durable admission, SDK transport acceptance or
Windows Job evidence.

The first broader native run is10 pass/10 fail plus3 passing subtests. Nine
failures do not reach their intended SDK/resolver/stop markers within the
original4s native/3s work bounds; the tenth is a missing diagnostic sibling in
the external harness. Its exit1/OOM=false, peak110628864 bytes, cap events0.
The extraction allowlist is corrected to include that unchanged sibling.

With the complete harness, the old wrapper baseline passes20 methods plus3
subtests in37.66s, and the new wrapper passes the same20 methods plus3 subtests
in34.35s. New source: exit0/OOM=false, peak145473536 bytes, cap events0. These
cover actual offline Groq/HTTPX, no-retry SDK error, resolver/drip/stall bounds,
guard refusal, input denial, parent hardkill, pipe/thread cleanup and unknown
outcomes. No paid provider is called. The initial failures are not attributed
solely to the missing file or treated as proven repaired timing instability.

Final source index: `87213853b837129ff17b74e3035ca9474ee9484e`.
Normalized source archive SHA256:
`83720dd1d5c6d1f7518b17b0fd21f811f834b17e1771826cf81b8475aa9dcb7c`.
Only three unchanged dependency inputs are LF-normalized for the cached Linux
fixture. No download, dependency change, global installation or PATH change.

## Final-source registered HTTP and privacy verification

The existing nine HTTP modes are selected as two serial batches. Each retains
startup10/request15/node120 limits,768MiB/one CPU/96 PIDs and1572864KiB free-host
RAM floor. Batch A starts at2570796KiB and finishes2 passes/3 constructor warmup
failures. Invalid quote and missing ACK pass. Success, backend loss and raw
rebegin fail before their intended assertions; new-process consumed-approval
replay is not reached on this source. Exit1/OOM=false, peak648933376 bytes,
memory-cap events0, graceful PG shutdown.

Batch B starts at2978584KiB and passes4/4: close mutation, Redis lease loss,
settlement ACK loss and resolution ACK loss. All original fault markers and
assertions are reached. Exit0/OOM=false, peak667783168 bytes, cap events0,
graceful PG shutdown. The settlement case now observes one actual SDK POST,
retains pending/non-retryable uncertainty without a result/receipt or false
charge claim, and preserves its original financial/execution assertions.
These outcomes establish scoped behavior, not that this timing difference was
caused solely by the wrapper correction. Final native total:6 passes/3 warmup
failures,0 errors/skips. The HTTP/replay gate remains RED.

The three whole-owner erasure pause modes pass3/3 on this exact source:
preparation, SDK-exited and post-resolution. Host RAM3124180KiB;37.21s total,
0 failures/errors/skips, exit0/OOM=false, peak610451456 bytes, cap events0,
graceful PG shutdown. While the original HTTP owner remains alive, every phase
returns incomplete deletion with `ai_execution_stop_pending`, local stop
pending=true and remote cancellation confirmed=false. Original HTTP exit and
pipe cleanup are then confirmed. The settled resolution phase cannot bypass
this whole-owner lifetime fence. This is the original scoped erasure invariant,
not complete account purge, remote deletion/cancellation or operator acceptance.

## Next production investigation, not an adopted optimization

Follow-up: the [Core-only sealer checkpoint](2026-10-23-core-outer-sealer.md)
implements the narrow candidate with the existing SQLAlchemy dialect, not a
second psycopg URL parser. Its own differential/native evidence and remaining
gates take precedence for that later source; this section retains the proposal
and results as they stood at this checkpoint.

The sealer role currently initializes Flask/ORM despite only persisting the
parent's monotone unknown/observed-exit decision. A narrow psycopg-only adapter
could remove duplicate startup work, but would be a new storage adapter, not
an import-only change. No such production change is made here. It would need
shared pure authority/transition/status policy with the ORM path, identical
User-advisory/User-row/operation-row lock order, observed-owner recheck,
capability/incarnation checks, post-lock UTC timestamps, no warmup connection,
no retry/recreate after uncertainty and commit-before-ACK proof. Differential
PG/URL-policy/race tests plus original native and erasure gates would be
required before judging this candidate. Trimming the HTTP model set or raising
the budget is not the proposed next step.

Evidence outside Git: `cp-http-warmup-20261023-qa01/final-raw-phases*`,
`sdk-wrapper-order-red*`, `sdk-wrapper-order-green*`, `sdk-wrapper-native*`,
`verify_sdk_wrapper_order.py` and `sdk-wrapper-*-pg*`. Fixed-label phase helpers
stay outside repository/production code. No retained-data mutation, daemon
restart, application closure, merge, deployment or public ingress activation.

Full backend/migration/restore, Windows, browser/build, dependency/license/OS
SBOM, provider/payment and operator acceptance remain separate open gates.
The maintenance automation stays PAUSED.
