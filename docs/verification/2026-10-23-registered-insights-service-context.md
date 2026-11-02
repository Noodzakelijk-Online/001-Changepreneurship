# Private request context and registered insights service

Date: 2026-10-23. Internal service integration; HTTP/native-route activation and
complete release acceptance remain open.

## Implemented boundary

`InsightsReportService.bind_registered_generation` binds server-owned scalar
owner/reservation IDs, the exact immutable provider request JSON, canonical
request/attempt identity, the actual app engine URL and one absolute monotonic
deadline. Transient remaining budgets do not enter the quote/cache identity.
Use the captured owner ID, not an expired ORM User, after transaction handoff.

The binder rejects any active parent transaction. It performs no SQL and never
silently commits, rolls back or removes the caller's session. This preserves
read-only, dirty and already-flushed caller transactions. The caller must finish
the known parent boundary explicitly before binding; broker validation, not a
Python value object, establishes actual reservation ownership and consent.
SQLAlchemy documents the relevant [autobegin/session state](https://docs.sqlalchemy.org/en/20/orm/session_basics.html#auto-begin)
and [URL rendering behavior](https://docs.sqlalchemy.org/en/20/core/engines.html#sqlalchemy.engine.URL.render_as_string).
The cleartext database URL is private in-memory configuration, never response
data or logging. Only the supported PostgreSQL+Psycopg driver is accepted.

`generate_registered_report` revalidates bindings without resetting the budget,
then invokes the actual registered native controller. The exact frozen request
is dispatched; a request's SDK I/O timeout is not substituted for the overall
deadline. No report-cache reuse/publication, charge, settlement or refund is
performed by this entrypoint, and it never falls back to a direct SDK call.

It checks native input/exit/cleanup and matching committed registry/provider
evidence **before** parsing content. Clean ACKed non-dispatch requires explicit
`input_attempted is False`; success requires actual input and a valid native
response frame. Missing ACKs, cleanup/exit evidence, claim, response, contradictory
input evidence or provider mismatch raise the shared `AIExecutionUncertain`.

A private typed result retains known execution and its exact claim separately
from the provider report. Invalid JSON/schema, guardrail rejection, unverifiable
usage and ordinary postprocessing failures return no usable report while
preserving known evidence. Explicit typed postprocessing uncertainty is re-raised,
not converted into a refundable failure. Valid report parsing/provenance is shared
with the existing service; provider-controlled internal report keys confer no
execution or financial authority.

Context values are immutable bindings, **not authentication** or an operator
takeover capability. The future route must construct them only from authenticated
server-owned values; never deserialize them from request/provider JSON. A
controlled wrong-reservation context is rejected by the actual broker before an
SDK POST; context reuse cannot authorize another POST.

## Actual privacy counterexample and repair

The initial implementation used repr-redacted dataclasses. Two minimal tests
against the actual Flask JSON provider reproduced that **both remained implicitly
serializable**. This is Flask's standard [dataclass-to-dictionary adapter](https://github.com/pallets/flask/blob/main/src/flask/json/provider.py),
not evidence that production exposed these objects: the new service is not routed
and the tests use only synthetic private values.

The new context/result classes are now immutable plain slotted values, with
redacted repr and no `__dict__`, iteration, dataclass, HTML or JSON adapter. Both
actual Flask serialization regression tests pass. No global JSON behavior was
changed. This blocks accidental default serialization, not deliberate inspection
or custom encoders. Extracted nested execution/claim objects remain private and
must never be passed directly to `jsonify` either.

## Verification and evidence scope

The final frozen selection's new module passes **39 cases**: two actual Flask
serialization controls, three real-PG parent-transaction preservation cases,
private/frozen identity and budget checks, twelve changed-binding rejections,
actual guarded SDK success and valid financial settlement, five rejected-output
cases retaining refundable claims, clean non-dispatch, genuine SDK unknown,
context reuse, ten explicitly injected missing/contradictory control-evidence
cases, actual wrong-reservation broker denial and typed postprocessing uncertainty.
The ten control substitutions follow an actual SDK/PG success; they are service
classification evidence, not claims of ten real transport failures.

The first development run's 25 new cases failed at the fixture precondition:
receipt serialization legitimately autobegins a read transaction after charging
commits. The fixture now explicitly rolls it back after capturing scalar IDs.
That failure did not reach the new service and is not labeled a production bug
or successful cancellation. A subsequent 37-case functional run passed before
the two new serialization regressions identified the dataclass issue.

The first full Windows run had 17 passes, two timing failures and one sibling
import error. A second run passed both unchanged timing controls but exposed the
helper's nested ambient import. The exact local ProcessWatch module now loads
explicitly, and its unrelated HTTP harness is imported lazily from an exact path.
This supports [Python isolated mode](https://docs.python.org/3.15/using/cmdline.html#cmdoption-I)
without adding ambient directories to the search path. No application runtime,
four-second native deadline, 10/20-second concurrency budget or assertion was
weakened. Failure messages now report only safe reason/POST-count/elapsed details.
The final Windows run passed all 20 native cases in 31.607s, including actual
supervisor hard-kill. The initial two timing failures are retained as resource-
sensitivity evidence, not attributed to the import repair or declared permanently
fixed by a passing rerun. No registered-service/PG integration on Windows is
claimed by these standalone probes. The lifetime probe's independent full CLI
matrix was not rerun merely because its reusable observer imports successfully.

The final exact-source selection passed **230 focused checks**, with no failed,
errored or skipped cases in these selections:

| Selection | Passed | Seconds |
| --- | ---: | ---: |
| Registered insights service / real PostgreSQL | 39 | 97.053 |
| Registered controller / real PostgreSQL | 13 | 32.189 |
| Existing route provider-failure regression | 120 | 33.855 |
| Genuine offline SDK transport regression | 10 | 2.383 |
| PostgreSQL typed uncertainty regression | 8 | 2.652 |
| Windows native runtime | 20 | 31.607 |
| Linux native runtime | 20 | 32.841 |

The two final Linux fixtures exited 0, were not OOM-killed, had networking disabled
and shut PostgreSQL down gracefully. They ran serially, each with a 512 MiB limit,
one CPU and the existing per-node 120-second budget. Windows probes and the Linux
fixtures did not overlap. The four staged Python sources are byte-compared with
both final frozen Linux archives; dependency files have only the documented
CRLF-to-LF normalization. These are targeted tests, not the full release matrix.

All raw logs/JUnit and source archives remain outside Git in
`cp-ai-deadline-probes-20261020-qa01`. No real credentials, production data or paid
provider are used. The Linux loopback server reaches the actual Groq SDK through
the test-only fixed-origin wrapper; production retains the fixed official origin.

SHA-256 evidence identifiers (full artifact names share the date/run suffix
`20261023-qa01`, except the explicitly named Windows reruns):

```text
backend-route-claims-service-verified-20261023-qa01-lf.tar
260157eb6c91cf6e52e9eada81ea0bb3eafcf58438127265e3a185b5095711b4
pg-route-claims-service-verified-20261023-qa01.log
639571C7DD6F25E8AC8CBA7E96584775D192B9487530ED6049725FE1F0DCA6E5
backend-route-claims-service-native-linux-20261023-qa01-lf.tar
e56ef16e6a828e1a2cd9d7f77a4c70ec7cc1582e09b67a518154532b0d3e4ef8
pg-route-claims-service-native-linux-20261023-qa01.log
9EF584AA52116749693379C1F7FA231AF572421246F5149E1EF6C8F67DF0B168
pg-route-claims-service-json-red-20261023-qa01.log
BA422C28A4F472B2164FF2D1D9F2F92BAA8E08528878B106A2D9682C5FC1D2A7
native-service-context-windows-20261023-qa01.log (initial failures)
5AB3F97487FC95D51CDECB2E439015DAA9ACBC6AB162FEBC027E4E8EF45B3394
native-service-context-windows-20261023-qa02.log (nested import failure)
3E137D11F8A84861D5178BE12ACB81B8D9C6C558264B7F048A705E9BAB83BC45
native-service-context-windows-20261023-qa03.log (20 passed)
FC8504AFCB7F2FC5CCA800EC397223B17A97BEEB13EE78F2740D1100AF0C3E40
pg-fixture3151/run_one_pg_test.py
7F9350169B17BAC6FE784BE1E83CB16A63C33309B5FEA1C5D50F3CED753CF0AD
```

## Remaining gates and non-actions

This implements a necessary service seam, **not** `get_insights_report` activation.
The actual route must still capture authenticated scalar context, explicitly
release its legacy owner transaction, handle the typed result without serializing
control evidence, and pass the exact claim through actual settlement, heartbeat,
resolution, compensation and publication. Preserve the final fresh privacy/
disclosure fence and verified-result behavior after Redis lease loss. Whole-phase
DB/pool/connect/Redis/lock/settlement/cleanup budgets remain required; OS process
creation retains its documented interruption limits.

Waiting API/NL+EN UI, complete backend/PG/frontend/browser matrices, supported
migrations, SBOM/CVE/license and coordinated dependency refresh, retained-data
recovery and legal/operator/live-provider acceptance remain open. Portable latest
release tags were rechecked for PowerShell 7.6.8, Git 2.56.0.windows.3, GitHub
CLI 2.103.0, Gitleaks 8.30.1 and uv 0.13.5. This does not certify currency of the whole
application graph or host daemon. No main/inspection promotion, deployment, paid
provider, retained-data deletion, global/daemon installation or reactivation of
the paused daily version heartbeat occurred. Full product scope remains intact.
