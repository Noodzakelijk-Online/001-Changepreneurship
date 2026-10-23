# HTTP SDK startup isolation — development checkpoint, 2026-10-23

The subsequent [registered-fixture ordering checkpoint](2026-10-23-registered-http-fixture-order.md)
retains the recorded failures below and checks a test-only startup-fidelity
correction; consult that checkpoint for its newer exact-source results.

Parent: `5e00f1d59941ddf217f9bb8adc3084b773d767c7`, draft PR136 to inspection.
This supersedes the full-HTTP startup result of the previous
[startup investigation](2026-10-23-http-startup-overlap-wip.md) only where
explicitly verified below. It is not complete release or deployment acceptance.
The full recovered17-message/44-component/13-foundation scope remains active.

## Reproducer, measurement and change

The prior actual constructor reproducer fails with the original10-second
startup deadline,0.5-second cleanup reserve,512MiB/one CPU/96 PIDs. Phase-only
instrumentation on those source bytes observes both outer controls warm before
the HTTP app finishes, while the nested SDK registry starts only after that
app is ready. The phase probe still fails at9.543s, with cleanup confirmed,
no OOM and no cgroup memory-cap events. Thus memory pressure is not required
for this full-HTTP failure; the separate scalar-control failure is not explained.

A second targeted import measurement observes `from groq import Groq` in the
HTTP process taking1.392s wall/0.508s CPU, with observed peak-RSS growth from
89828 to107004KiB. These are instrumented observations, not a universal
performance promise or sole-cause proof. Source inspection shows its only use
is the legacy `_call_groq`; registered generation uses the original guarded
network-only child and does not need this HTTP-process SDK import.

The production change moves exactly that import into `_call_groq`, after
configuration validation and an early operator safety stop. A second check
immediately after import preserves the final dispatch-side stop boundary. The SDK client
remains the actual installed class, with `max_retries=0`, context-managed
transport cleanup, unchanged provider request/parsing and typed uncertainty.
There is no new wrapper, provider fallback, lazy model set, listener or
admission path. The independent primary/sealer/SDK worker topology is intact.

An exact-AST comparison confirms the only production changes are that import
movement and post-import stop recheck. Tests now substitute `groq.Groq` at its actual module instead of the
removed eager service-module alias; assertions, failure modes and retry/credit
policy remain. Unused test-only service aliases are removed.

## Red/green and current frozen source

The new regression starts an actual fresh HTTP app with Groq imports blocked.
It verifies the Insights route, enabled rate limits/no memory fallback, and
that **every existing model module** is loaded. On prior production source it
fails at the eager SDK import (2.96s, exit1/no OOM); after the change it passes.
This import/model coverage is not proof of complete venture-domain semantics.

Final source index: `d81783bc3f67110cefaaf55fd38e62da97435a92`.
Normalized archive SHA256:
`51bff130532e1bddd556b6d729b50ebfa681a26012040fee5b0077f286487ea5`.
All eight changed Python members match staged/frozen bytes and parse. Three
unchanged dependency inputs are normalized only for cached Linux execution.

On the intermediate SDK-only candidate, the **uninstrumented actual full HTTP constructor passes at7.938s**, original
10s budget, cleanup confirmed, container exit0/OOM=false, peak303452160 bytes,
memory max/oom/oom_kill counters0. No SQL/Redis service, admitted request,
provider connection or user data participates in this startup-only proof.
Original request15/node120 limits and host-RAM floors remain unchanged.

That intermediate six-node scoped selection passes **291/291**, no failures/errors/
skips, exit0/OOM=false, peak290037760 bytes:49 startup/identity,64 protocol,
19 signed-approval/offline-SDK,123 provider-failure,14 operator-stop and22
readiness tests. An earlier selection had a harness-only missing
`/work/docker-compose.yml` failure. The final run extracts that exact tracked
file from the same archive, without changing or omitting its assertions.

The intermediate direct actual Groq/offline-HTTP transport selection additionally passes
**10/10**, no skips/errors/OOM, exit0, peak228454400 bytes. It checks single
dispatch/no retries, success/failure transport closure, usage, settlement,
refund policy and no additional SDK dispatch on cache reuse.
Final-byte verification, including targeted PostgreSQL/registered HTTP, is in progress.
Previous254/250/90-pass results are dated
evidence for earlier source, not additional current-source passing coverage.
In particular the preceding scalar-authentication warmup failure is not erased
by the new startup-only pass.

## Review-driven stop recheck and one-use approval contract

Read-only security review identifies a working-version race: the SDK import
must not leave avoidable work after the dispatch-side operator stop. A new
test activates the stop as the actual import statement returns and proves
the initial lazy version still constructs a forbidden client (RED,0.48s).
It performs no provider call. The final source retains the early stop and
rechecks after import, before constructing the client. This is not atomic
operator cancellation and does not change the registered network-only child.

The intermediate PostgreSQL selection passes6/6 scalar-authentication cases,
including the previously failing valid case. It does not establish the cause
or universal absence of timing-sensitive warmup failure. All6 approval-policy
checks and2 service uncertainty/transport-closure cases also pass. Six route
uncertainty cases fail solely at their old expectation of503 on resubmitting
the same consumed approval: production correctly returns409.

The final tests adopt the already implemented one-use contract: exact
`AI_APPROVAL_ALREADY_USED`, `retryable=false`, no report/receipt or fabricated
charge claim, matching persisted approval fingerprint, exactly one durable
charge and one original provider dispatch, with no refund/settlement/resolution
calls. The first uncertain result must still be503/pending. No route or credit
production policy is relaxed to satisfy these tests.

## Final-byte verification

The complete six-node selection on the final frozen source passes **292/292**,
0 failures/errors/skips, exit0/OOM=false, peak289320960 bytes. This includes
the new operator-stop-during-import regression:15 operator-stop cases replace
the intermediate14. The actual offline SDK transport module separately passes
**10/10**, exit0/no OOM, peak229478400 bytes. Intermediate291/10 results above
overlap this selection and are not added as independent current coverage.

The uninstrumented actual constructor on these final bytes is **ready at8.820s**
under the original10s/512MiB/one-CPU bound, cleanup confirmed. Container exits0,
OOM=false, peak304132096 bytes, memory max/oom/oom_kill counters0. This verifies
the final source, not only the intermediate7.938s candidate. It is a startup-only
scenario, not proof of all operating conditions or actual registered requests.
The final disposable PostgreSQL selection passes **20/20**,0 failures/errors/
skips:6 scalar-authentication,8 typed-uncertainty/retained-credit and6 one-use
approval/concurrency cases. PostgreSQL stops gracefully; container exit0,
OOM=false, peak446582784 bytes, memory max/oom/oom_kill counters0.
This includes the valid authentication case, but its earlier sporadic startup
failure's cause is not established by these passing runs.

The three-mode actual registered-HTTP follow-up initially refuses to start at
920788KiB free RAM, below the unchanged1572864KiB floor for the existing768MiB
fixture. That refusal is not a skipped, passing or failed test. After RAM
recovers, its actual preflight observes1769616KiB and admits exactly one fixture.
No resource/deadline increase or closure of other applications follows.

The actual registered-HTTP result is **2 passed/1 failed**,0 errors/skips:
`settlement-ack-loss` and `resolution-ack-loss` pass through the real native SDK,
PostgreSQL and Redis, retaining their result/charge/privacy assertions. The
`success` case fails in `InsightsHTTPRunner` warmup before request admission;
its second-process consumed-approval replay assertions are **not reached**.
The fixture's pre-guard ORM instrumentation is a next profiling candidate,
not an established cause and not permission to remove the hydration checks.

PostgreSQL stops gracefully, container exit1/OOM=false, peak650780672 bytes,
memory max/oom/oom_kill counters0. Thus memory-cap pressure is not required
for this recorded integration failure. The HTTP selection remains **RED**;
neither the two fault-mode passes nor the startup-only pass makes it accepted.
Across the final selected pytest nodes:324 passed/1 failed, not a full suite.

## Evidence and remaining gates

Evidence outside Git: `cp-http-warmup-20261023-qa01`,
`identity-phase2.log`, `sdk-import-profile.log` and their fixed-label reports;
`sdk-red-checks-reports`, `sdk-final-checks-reports`,
`sdk-final-startup.log`, `verify_sdk_snapshot.py`.
Final-byte evidence: `sdk-final2-checks-reports`,
`sdk2-transport-final-checks-reports`, `sdk2-final-startup.log`,
`sdk2-sql-pg-reports`, `sdk2-sql-pg.log`,
`sdk2-http-pg-reports`, `sdk2-http-pg.log`.
Instrumented wrappers are confined to external diagnostics; the constructor
pass runs the unchanged production worker commands, not those wrappers.

Next: profile the actual registered-success startup boundary without changing
the original budgets or instrumentation's authority assertions. Its second-
process replay, broader HTTP modes, Windows lifecycle,
full backend/migrations/restore, frontend graph/lint/build/browser, dependency/
license/OS SBOM and deployment/provider/operator gates remain separate.
Public registered ingress remains unactivated. No merge, deployment, retained
data mutation, tool installation or maintenance reactivation follows.
