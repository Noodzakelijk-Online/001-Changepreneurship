# Real Windows and Linux process / SDK deadline probes — 2026-10-20

Status: **reproduced deadline gaps; no production deadline repair**.
Runtime source baseline `771ceccc99a3bdb92fcc696d949a81690ef312b0`.

Robert explicitly approved bounded real subprocess/offline-SDK and targeted
PostgreSQL probes, one test/service at a time, without paid providers,
production data or deployment. This supersedes the earlier pending-answer
checkpoint, not the remaining prohibition on unrelated heavy gates or changes.

## Actual Windows results

The reusable diagnostic is
[`scripts/diagnostics/probe_ai_sdk_deadline.py`](../../scripts/diagnostics/probe_ai_sdk_deadline.py).
It executes the actual provider helper/request/fallback AST methods with the
real Groq1.7.0 / HTTPX0.28.1 SDK, real loopback HTTP traffic and Windows spawn.
Deployment/configuration guards, report-schema validation and output guardrails
are controlled dependencies: this is not their acceptance test or a route run.
Only synthetic keys/content are used; no external provider endpoint is contacted.

```text
python -B scripts/diagnostics/probe_ai_sdk_deadline.py
```

Select Python3.15.0 and the isolated exact-SDK environment, not a global Python
or the older3.12 environment. This is an explicit RED diagnostic, outside normal
pytest discovery; its nonzero exit must not be reported as a passing regression.

The earlier five-case rerun: **5 cases,3 failures/2 passes**,6.601s, exit1:

- Current successful SDK call: real serialization/parsing, exact usage2/3,
  constructor `max_retries=0` and closed HTTP transport confirmed. Failure-
  response retry behavior is not exercised by that success control.
- Controlled slow-drip response: the diagnostic0.25s I/O timeout returned a
  usable result after **1.3166394s**, failing the0.40s operation-bound assertion.
- Controlled resolver delay: real SDK networking returned a usable result
  after **0.6640247s**, likewise exceeding the operation bound. The resolver
  delay is injected; no external DNS or provider outage is asserted.
- `Process.join(0.05)` returned while the real SDK child was still active.
  The cancellation claim failed; cleanup explicitly terminated/joined it.
- Explicit local termination was confirmed in the separate positive case,
  exitcode-15. This is **not proof of remote provider cancellation**.

An earlier run independently reproduced the same3/2 outcome in10.472s:
drip1.2977533s, resolver0.6629538s. No production timeout was changed;0.25s and
0.40s are diagnostic values, not proposed production budgets. Test-local
HTTP servers and child handles are stopped/closed on the exercised paths.
Whole production request, worker descendants, shared-IPC safety, metering,
refunds and durable uncertain-dispatch handling are not established by this.

Raw logs remain outside Git. Final log SHA-256:
`96cf731b92182990d3cccc41acd95c7bb2fdbbe8607f9e7dac03e7856843b2eb`.
Initial log SHA-256:
`40994b8ba56a61348137efe4447c054e423cbb738279adf3a62a0ec2a9c09427`.
The helper source bytes checked by both runs had SHA-256
`c217c45c32c547035e5a06a6dbc9602eb0433b1d95434edf10765b12380a0cb0`.

### Subsequent real SDK failure controls

Two additional cases now exercise an HTTP500 response and a response whose
headers arrive but body stalls. Through the actual unchanged helper AST and
real SDK, each observes exactly one server POST, the expected SDK error
(`InternalServerError` / `APITimeoutError`), ordinary fallback, constructor
`max_retries=0`, and a closed HTTP transport. Handler shutdown uses the existing
stop event; no external endpoint, application database or provider key is used.
These controls establish only those two exercised failure paths, not every
connection/retry behavior or route billing/refund acceptance.

The selected two-case invocation passed **2/2 in1.599s**, exit0:

```text
python -B scripts/diagnostics/probe_ai_sdk_deadline.py DeadlineProbe.test_06_server_failure_is_not_retried_and_transport_closes DeadlineProbe.test_07_stalled_body_is_not_retried_and_transport_closes
```

Its initial run failed only an incorrect diagnostic endpoint-path assertion:
the SDK composes an extra `/openai/v1` segment. The corrected test asserts one
POST to a path ending `/chat/completions`. That harness correction is not a
production defect or production RED/GREEN repair.

The complete subsequent diagnostic remains **7 cases,3 failures/4 passes**,
6.496s, exit1. The same deadline gaps remain: slow-drip1.3135046s,
resolver0.6630963s, and an SDK child alive after timed join. The production
helper source hash is unchanged. No deadline assertion was relaxed.

Two-case log SHA-256:
`af4e86d6b92648eeaee8ba78333d12cc2939277b94703bfac64375a2d55e6148`.
Seven-case log SHA-256:
`af5bf27564693f07b1d0eaaa56937b8a444eb94905d9393d7e6e13b8c9a110bc`.

These results match Python's documented [join/termination
semantics](https://docs.python.org/3.15/library/multiprocessing.html#process-and-exceptions).
The official source was also checked through Context7. Termination can corrupt
IPC and does not run child finally blocks, so production isolation must not
inherit service, database, Redis or shared-lock objects.

## Linux container cross-check

The unchanged seven-case diagnostic subsequently ran serially on native Linux
Python3.15.0 / Groq1.7.0 / HTTPX0.28.1, using only the two read-only bind-mounted
diagnostic/helper files. The cached image's immutable identity was
`sha256:b6d10bbccf83ca228ead9db1c75b961b2bf8fcd7e2fccc298e6f5fb0c97fc0ff`.
No image build, package download, external network or application database ran.
The observed helper source hash matched the Windows runs.

Actual result: **7 cases,3 failures/4 passes**,8.965s, exit1. Slow-drip returned
usable output after1.138648s; controlled resolver delay returned usable output
after0.663184s. Both failed the unchanged0.40s operation-bound assertions.
Timed join again left the real SDK child active; explicit local cleanup
confirmed exitcode-15. Success, HTTP500 and stalled-body controls passed.
Thus the reproduced gaps are not Windows-only and were not accompanied by
failures of the positive SDK/cleanup controls. This still does not establish
whole-route, parent-death, PostgreSQL, refund or remote-cancellation behavior.

One nonroot, network-disabled, read-only container had256MiB memory/no swap,
1CPU,64-process limit, dropped capabilities and a32MiB temporary mount. The
SDK-only launch preflight required448MiB free host RAM and passed at760580KiB.
This was a smaller workload, not a lowering of the separate700MiB PostgreSQL
preflight. Post-run inspection confirmed exited/exit1/OOMKilled=false and no
remaining running deadline container. All synthetic HTTP traffic was loopback.

Raw log SHA-256:
`a722b80cff1057ea1b46cfd4f9bd21aabcdee13c4185188547e30eb3a300fb62`.
The next PostgreSQL launch preflight stopped at145124KiB free RAM before a
report directory, container or test was created. No user program was closed.

## Isolated tooling and setup

Only the SDK and13 transitive binary wheels were installed in a fresh temporary
Python3.15 environment under the existing backend constraints. No application
dependency restore, source lockfile change, source build or lifecycle script
was run. The initial installer invocation rejected mutually exclusive options
before installation; the corrected binary-only invocation succeeded.

Portable uv0.13.4 was fetched from its [official stable release](https://github.com/astral-sh/uv/releases/tag/0.13.4), publisher asset
size/digest checked before extraction, and its executable version verified.
SHA-256: `ccec7508a07d9933d7cb1261880633efcf1f30d6e6eddab21823f1dae6f23225`.
Official PyPI metadata confirmed the installed Groq, Pydantic, Pydantic-core,
HTTPX, AnyIO and HTTPCore versions were their current published stable versions.

Portable Docker CLI29.9.1 came from Docker's [official HTTPS static distribution](https://download.docker.com/win/static/stable/x86_64/);
its local archive SHA-256 is
`5d9b66509390553fd97d590ec2ff0ce10b04c2ac653fa52f2abf2f05c4c197ca`.
That is a recorded local digest, **not an independently supplied publisher
checksum**. The extracted CLI was unsigned, not Authenticode-verified. Version
and read-only server compatibility probes succeeded. The host Docker server
remains29.6.2; it was not upgraded, so complete host-tool currency is not claimed.
No system install, global PATH or background updater was changed.

## Targeted PostgreSQL18.6 control and remaining boundary

The first one-container PostgreSQL18.6 fixture attempt failed during `initdb`
with ICU `U_FILE_ACCESS_ERROR`, before schema bootstrap or the selected
application testcase ran. Container exit1/OOMKilled=false; this is a fixture
failure, not a passing/failing application test. PostgreSQL and its libraries
are isolated under separate prefixes in a cached-image-only fixture, with no
host ports, existing volumes or production data. The missing ICU78.1 data was
copied into an isolated prefix and `ICU_DATA` set only for PostgreSQL. A second
startup error was the absent default socket directory; a private `/tmp` socket
path corrected it. A third run failed before the intended interaction because
the custom `--noconftest` invocation omitted normal ORM model registration.
Restoring normal conftest loading fixed that harness defect. No application
source, assertion,10/20s concurrency budget or production configuration changed.

The final single-case native run on Python3.15.0 / PostgreSQL18.6 / Psycopg3.3.6 /
Pytest9.1.1 passed:

```text
tests/test_postgres_ai_boundaries.py::test_postgres_ai_account_deletion_before_final_boundary_skips_provider
```

JUnit: **1 passed,0 failures/errors/skips**,0.790s; console12 deprecation warnings;
runner exit0/OOMKilled=false. The case covers the existing401/no-provider/erased-
owner boundary. Its result does not prove why the earlier broad PG16 run failed,
repair that full run or establish uncertain-dispatch refund/fencing behavior.

One network-disabled, nonroot container held the only new test database service
and serial testcase; read-only root,512MiB memory/no swap,1CPU, tmpfs work/data,
no published ports or existing volumes. The server logged graceful shutdown;
the runner confirmed `DISPOSABLE_POSTGRES_GRACEFULLY_STOPPED` before exit. Only
fresh disposable synthetic fixture state was discarded by tmpfs teardown.
Existing databases, backups, volumes, stopped fixtures and application services
were not modified. Fresh schema used `db.create_all()` plus stamp at
`automation_job_update_sequence`, **not full migration-history acceptance**.

The immutable fixture image is
`sha256:e039b87736069c4b17fd0034070eb51fbc84b0765bd8c035acda147386b99ec7`,
built offline from cached dependency image `b6d10bbccf83ca228ead9db1c75b961b2bf8fcd7e2fccc298e6f5fb0c97fc0ff`
and PostgreSQL image `77f585114c32fbca283dc835b0596f4e52b51b4c6662d7810b2f4084f60a1873`.
PostgreSQL and runtime-library/data prefixes do not overwrite Python/global
libraries. Official [PostgreSQL version metadata](https://www.postgresql.org/versions.json)
reported18.6 current/supported. Exact LF backend archive SHA-256:
`84258a9118afb492ce4bc7419f0ce016c47929664ed9ba9aefe5ec40129dcf6d`.
All three dependency inputs inside the runner matched the archived source bytes.

Final PG console SHA-256:
`d797fd241abdce12f7f58ec03f7edcb1b25d391663b724aca4db1e1b68769fbb`.
JUnit SHA-256:
`8e0a82fdd1db21b0ed890e86ef3f25bac16db8ff0ee77ddbbcb55f448e6a9041`.

The subsequent two-case serial invocation was stopped by its700MiB free-host-
RAM preflight **before any new container/test started**. Those revoke/delete
dispatch-boundary cases remain unrun in this increment, not failed or passed.
During the subsequent failure-control follow-up, a fresh atomic launch preflight
again stopped at564848KiB available RAM; no new report directory or container was
created. The safety threshold was not lowered and no user application was closed.
Dedicated PostgreSQL uncertain-reservation/duplicate/refund variants and
whole-route/kernel-lifetime acceptance still remain required before production
deadline wiring. The Linux cross-check above is lower-level RED SDK evidence,
not satisfaction of that acceptance gate.

### Uncertainty / privacy implementation boundary

A read-only review traced the committed raw `CHARGED` attempt reservation:
`charge()` commits it before dispatch. While retained, the same raw identity is
in progress before180s and requires manual reconciliation afterwards;
non-current ambiguous raw identities also require manual reconciliation. These
raw markers are not the settled output-bound publication markers eligible for
automatic compensation. A new migration is not inherently needed for that
existing duplicate-charge fence. This is source tracing, not a new PostgreSQL
uncertainty test or evidence of a live duplicate-charge incident.

However, retaining the credit marker cannot stop an unconfirmed live child
holding a copied prompt/key. Releasing owner/consent locks while it may still
dispatch would introduce a privacy race with revocation/deletion. Therefore a
typed exception catch that merely retains credits and rolls back owner locks
is **not** a completed safe executor repair. Producer-side lifetime/termination,
bounded IPC, durable uncertainty handling and actual route/PG proof must be
integrated together. No disconnected exception handler was activated. A
read-only specialist reviewed both this boundary and the diagnostic diff;
the specialist ran no tests or services.

The reviewed next implementation boundary is a standalone network-only worker,
with an OS lifetime guard established before admitting prompt/key material and
owner/consent locks retained until observed child exit. Confirmed local exit
with unknown remote outcome is distinct from unconfirmed local termination;
only the former permits releasing those locks while retaining the raw credit
marker. Candidate kernel guards still need parent-hardkill fault injection
against actual PostgreSQL lock release; neither the existing SDK tests nor a
guard's name establishes atomic privacy ordering. Do not activate a direct-SDK
fallback when isolation cannot be established.

Also, a bounded network worker alone cannot repair the whole request: Redis
generation acquisition currently permits180s, initial owner locking can block
before it, and settlement/cleanup can block afterwards. An absolute monotonic
operation budget must cover these stages independently of the static signed
provider-request/cache/quote identity. A safe integrated repair and its required
native route/database proof remain unfinished.

No production executor/timeout, billing/refund policy, main/inspection promotion
or deployment was changed. The uncertain-dispatch/refund integration gap and
all full-release gates remain open. The recurring version heartbeat stays paused.
