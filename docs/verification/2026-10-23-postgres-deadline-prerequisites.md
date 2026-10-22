# PostgreSQL deadline prerequisites — 2026-10-23

Status: **six targeted PostgreSQL controls pass; native worker-lifetime
candidate exercised on Windows/Linux; hard AI deadline remains unfinished**.
The earlier RAM blocker was absent on resumption. No production timeout,
provider executor, refund policy, database schema or deployment changed in that
initial diagnostic increment. The later [registry foundation](2026-10-23-ai-execution-registry-foundation.md)
adds backend state/privacy guards and an unapplied migration, with separate
12-case evidence; runtime cancellation and the full UI remain unfinished.

## Actual serial PostgreSQL checks

The existing two dispatch/privacy controls ran unchanged on the runtime source
from `edf98f44f28b73fdfd0a27a70124e7e7b01f3f33`. Its backend tree exactly matched
the archived runtime baseline `771ceccc99a3bdb92fcc696d949a81690ef312b0`:
`dfd751008d9c23bff7b47d85aa846f3b8fdbf177`.

Four new cases in `tests/test_postgres_ai_boundaries.py` then exercised the
real credit service, request fingerprinting and PostgreSQL persistence:

| Case | Observed result | Pytest/JUnit time |
| --- | --- | --- |
| Concurrent consent revocation during dispatch | Real lock waiter; one settled CHARGED result, then revoked consent; expected200 | 0.822s |
| Concurrent deletion during dispatch | Real lock waiter; erased account/ledger, no report; expected503 | 0.934s |
| Same fresh raw attempt after rollback/new connection | ACTION_IN_PROGRESS; original charge retained | 0.627s |
| Same stale raw attempt after rollback/new connection | Manual reconciliation; original charge retained | 0.596s |
| Changed prompt after rollback/new connection | Manual reconciliation; original charge retained | 0.609s |
| Changed model after rollback/new connection | Manual reconciliation; original charge retained | 0.676s |

Every case has1 test,0 failures/errors/skips. The two test invocations exited0;
both containers were inspected as exited/OOMKilled=false. Both database servers
logged graceful shutdown and `DISPOSABLE_POSTGRES_GRACEFULLY_STOPPED`.
Existing10/20s concurrency assertions were not changed. Existing UTC-naive
datetime deprecation warnings remain visible, not suppressed.

In the new cases, `charge()` commits a raw reservation. A subsequent real
owner/consent transaction flushes a changed token field and rolls back. Two
successive retries each use a fresh scoped session, a disposed connection pool
and a distinct direct-PostgreSQL backend PID. They verify the mutation rolled
back, one unchanged CHARGED raw marker remains, no refund exists, and exact
balance/monthly spend still include only the original charge. The changed
identities use the real static provider-request fingerprint, not arbitrary keys.

These are **sequential session/connection durability** checks, not process-restart
or concurrent duplicate-dispatch tests. The direct-backend PID proof is not a
claim about PgBouncer transaction pooling. The new cases do not call a provider
or simulate an uncertain live child. A read-only specialist reviewed the source
and final diff without running tests, starting services or changing files.

## Isolation and source binding

Each run used one512MiB/no-swap,1CPU, nonroot, network-disabled container with
read-only root, dropped capabilities, no published ports, disposable tmpfs
work/data and one serial pytest process at a time. No existing volume, database,
production data, paid provider, system installation or user application changed.
The unchanged700MiB host-memory preflight passed at3552148KiB and3719444KiB.

Runtime: Python3.15.0, PostgreSQL18.6, Groq1.7.0, Psycopg3.3.6, Pytest9.1.1.
The cached isolated fixture image was:
`sha256:e039b87736069c4b17fd0034070eb51fbc84b0765bd8c035acda147386b99ec7`.
All three dependency inputs matched the archived source bytes. Fresh schema
used `db.create_all()` plus stamp, **not full migration-history acceptance**.

The four-case run used staged verification tree
`098f7a6192f9f9db220f692f6716c07c3f2eac7b`, backend tree
`6cc569163589c0ad5f937862ae020880f564a4d6`. Only the test file changed;
production `src` tree stayed `cbdfb69788d6fc1c66a9b3874279d0dd382bafac`.
Its LF archive SHA-256 was
`4816967d3eb0a6239a8a3bd8c27c873ad9b8206fd2931a09a9b7095ee4ec1bab`.
The earlier two-case run reused the verified archive recorded in the
[Windows/Linux checkpoint](2026-10-20-ai-deadline-real-windows-probes.md).

Raw reports/logs remain outside Git. Console SHA-256 values:

- Two privacy cases: `b2a62445d56a609da2aae2b360840393f813fc365abda073ad552ca6a4d7b004`.
- Four reservation cases: `70cd5e5e0b5c859db18fba43235f6a8c433951fd984923ca5de298ccdb5f5e77`.

## Isolated current tooling

Several earlier portable executable directories had disappeared. Official
release metadata was checked on resumption, and fresh temporary copies were
prepared without a system install or global PATH change:

- [PowerShell7.6.8](https://github.com/PowerShell/PowerShell/releases/tag/v7.6.8),
  publisher asset size/SHA-256 checked; executable signature Valid.
- [GitHub CLI2.103.0](https://github.com/cli/cli/releases/tag/v2.103.0) and
  [Git for Windows2.56.0.windows.3](https://github.com/git-for-windows/git/releases/tag/v2.56.0.windows.3),
  publisher asset sizes/SHA-256 checked; executable versions verified.
- [Docker CLI29.9.2](https://download.docker.com/win/static/stable/x86_64/),
  official HTTPS distribution and executable version checked. Its archive's
  local SHA-256 is `b2be959bfed1281ddaf665c0972cba9a62ce30c542b6bcce82f055bf8886bc7d`;
  no independently supplied publisher checksum is claimed.
- [Gitleaks8.30.1](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1),
  publisher asset size/SHA-256 and executable version checked.

Official PyPI metadata still reported Groq1.7.0, Pytest9.1.1 and Psycopg3.3.6;
official PostgreSQL metadata reported18.6 current/supported. The host Docker
server remains29.6.2, unchanged; complete host-tool currency is not claimed.
The version heartbeat remains paused by Robert's decision.

## Remaining acceptance

Retaining credits does not stop a live child carrying a copied prompt/key.
The worker-lifetime/owner-lock ordering, typed uncertain outcomes through both
generic refund paths and one absolute operation
budget across Redis/DB/network/settlement remain unfinished. No exception-only
rollback handler or direct-SDK fallback was activated.

The existing hard-deadline RED diagnostics remain RED. These six controls do
not repair or rerun the older full PostgreSQL16/backend/browser matrices, prove
remote cancellation, or establish production readiness. Exact-head CI for the
pre-change head was reread: jobs had zero steps; the inspected annotation still
reports the GitHub billing/spending restriction. No rerun or billing change was
requested. Main/inspection remain unpromoted; no deployment occurred.

## Native worker-lifetime candidate — same-day follow-up

`scripts/diagnostics/probe_ai_worker_lifetime.py` is a diagnostic, **not a
production executor**. It runs the real Groq1.7.0/HTTPX0.28.1 SDK against a
stalled loopback HTTP endpoint, with synthetic prompt/key data and retries
disabled. It imports no application, database or Redis code. The following
three cases ran serially on native Windows and native Linux/Python3.15.0:

| Probe mode | Windows | Linux | Direct observation |
| --- | --- | --- | --- |
| `--guard none` | Expected RED, exit1 | Expected RED, exit1 | One SDK POST; child still alive after supervisor hard-kill and1s exit wait |
| `--guard kernel` | exit0 | exit0 | One SDK POST; child exit confirmed after supervisor hard-kill |
| `--guard kernel --deny` | exit0 | exit0 | Guard refusal before synthetic data admission; no SDK contact; child exit confirmed |

The observer acquires an identity-stable Windows process handle or Linux pidfd
before acknowledging ownership. The supervisor retains its bootstrap child
until that acknowledgement; only then can guard setup and data admission
proceed. This handshake repairs an ownership race identified during read-only
review of the diagnostic. Every final case confirmed process cleanup, including
the deliberately failing unguarded case, whose orphan was explicitly terminated
through the observer-owned handle. Passing cases also confirmed HTTP fixture
cleanup. No numeric-PID kill fallback is used.

The Windows candidate uses an unnamed, non-inheritable Job handle with
`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`, assigned before admission, without
breakaway flags. The denial probe injects rejected job assignment using an
invalid process handle; it does not prove every Windows API failure path.
See Microsoft's [Job objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects),
[assignment requirements](https://learn.microsoft.com/en-us/windows/win32/api/jobapi2/nf-jobapi2-assignprocesstojobobject)
and [limit structure](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_limit_information).

The Linux candidate arms `PR_SET_PDEATHSIG`/SIGKILL and checks its expected parent
before admission. Its denial probe injects a parent-identity mismatch, not a
failed `prctl` syscall. This guard concerns the creating parent thread, is not
inherited across fork, and is not arbitrary descendant containment; see
[Linux PR_SET_PDEATHSIG](https://man7.org/linux/man-pages/man2/PR_SET_PDEATHSIG.2const.html).
The pidfd confirms exit, not reaping; container `--init` handles orphan
collection in this fixture. Forwarded diagnostic `PYTHONPATH` also means this
is not interpreter isolation.

Linux ran in one cached SDK-only image
`sha256:b6d10bbccf83ca228ead9db1c75b961b2bf8fcd7e2fccc298e6f5fb0c97fc0ff`,
with network disabled, read-only root, nonroot user, dropped capabilities,
no-new-privileges,256MiB/no-swap,1CPU,64 PIDs and32MiB tmpfs. Only the diagnostic
directory was mounted read-only. The serial driver checked expected exits1/0/0;
container exit0 means those observations matched, **not that the deadline is
fixed**. Post-run inspection found exited/OOMKilled=false and no active PID.

The earlier Windows SDK virtual environment referenced a missing base executable.
An isolated temporary CPython3.15.0 was prepared with
[uv0.13.5](https://github.com/astral-sh/uv/releases/tag/0.13.5), without registry,
global PATH or system-install changes. The exact existing SDK wheels were reused
via child-process-only `PYTHONPATH`; this did not restore the full application
environment. The uv publisher archive SHA-256 was checked as
`a38b8d1902b7cfbc76b423ba1bb456f623f42064cdc72628b6075b89afd1019a`.

The shared loopback helper gained an optional stall duration, retaining its
existing2s default. Its two existing real-SDK HTTP500/stalled-body controls
were rerun on Windows: **2 passed in1.248s**, with one POST, no hidden retry and
closed transport. The full seven-case deadline diagnostic was not rerun;
its previously documented hard-deadline failures remain open.

Final raw diagnostic source SHA-256:

- Lifetime probe: `1c910de68e84aaa9775a5ee7edf46893a8c19565e495269de84673e89ad733c5`.
- Shared SDK helper: `1137b1c92f6cb3cfabcb0a2c79c683c67563d6da4d561a8bd84c8b2bef3764a0`.

Raw reports remain outside Git; final log SHA-256:

- Windows unguarded: `d39b9fb1fe5d4e0236af5a7c24501dada4c3aeef198edae692f7f778132091f7`.
- Windows guarded: `9d9a7efd2929110a7d3c7bd0f1702d78629a4fa759124ce5b4c2be4d34923a04`.
- Windows denied: `429a04b214fcdf666c437a0b7f9b4d1f4ef779a0244aa9d958cfb1f36efd3f93`.
- Linux serial driver: `cf408c60c48d891852ea7c337568311fdf5cf8ed319f6003e01cb9d045fe4607`.
- Windows shared-helper regression: `294e54cf978c59284cc66438b9b27fe5fcf3217d2fe9efe162f168ebc75665a6`.

Production `insights_report_service.py` stayed unchanged (raw SHA-256
`c217c45c32c547035e5a06a6dbc9602eb0433b1d95434edf10765b12380a0cb0`).
These observations do not prove remote cancellation, timeout-budget coverage,
refund routing or atomic ordering between child death and PostgreSQL owner-lock
release. The follow-up below exercises that missing interaction. Do not activate
a candidate that treats database-lock release as proof of local child exit.

## PostgreSQL fence loss versus guarded SDK lifetime

`scripts/diagnostics/probe_ai_worker_pg_boundary.py` combines the real
`_lock_metered_ai_dispatch` owner/consent boundary and `record_consent` with the
kernel-guarded native SDK diagnostic. This is actual-function interaction with
synthetic data, **not full route, credit, settlement or deletion acceptance**.

The Linux supervisor holds the actual PostgreSQL transaction/advisory/User-row
locks while its guarded network-only child makes one loopback SDK POST and
waits for a body. A separate revocation session then calls real consent code.
The observer verifies that `pg_blocking_pids(revoker_pid)` contains the recorded
owner backend as a blocker, rather than accepting an unrelated lock waiter.

| Case | Required observation | Final result |
| --- | --- | --- |
| `--case db-disconnect` | Terminate only the identified disposable owner DB backend; test whether its guarded SDK child exits before committed revocation | **RED**, expected exit1: revocation committed while OS supervisor and SDK child both remained alive |
| `--case orderly-cleanup` | Confirm worker exit; prove owner is still blocking revocation; explicitly roll back owner transaction; observe committed revocation | exit0; the required explicit ordering was observed |

The RED assertion is `SDK child outlived committed consent revocation`, emitted
as the fixed structured error type `SDKChildOutlivedRevocation` in the final
revision. It reproduces in the first correctly bootstrapped run and subsequent
serial runs, including the exact final source.
The final serial driver requires the exact outcome event, one SDK POST,
confirmed process/mutator cleanup and the specific structured RED type, not merely
any exit1. Its aggregate exit0 means expected RED/GREEN observations matched;
**the production privacy/deadline gate remains red**.

Only the exact fixture backend may be terminated: database/user, unique
application name, PID and `backend_start` must match, and observer/revoker PIDs
are excluded. The script refuses any URL other than the explicit disposable
Linux loopback fixture and requires a separate fixture-confirmation flag.
It does not terminate PostgreSQL globally or mutate an existing database.
The network child receives the existing reduced environment, not the DB URL.
See PostgreSQL's [backend termination](https://www.postgresql.org/docs/18/functions-admin.html#FUNCTIONS-ADMIN-SIGNAL)
and [blocking PID inspection](https://www.postgresql.org/docs/18/functions-info.html#FUNCTIONS-INFO-SESSION).

Fresh sessions verify persisted consent after commit. Stable pidfd exit checks
and explicit parent cleanup precede joining the mutator. Final process/mutator
cleanup was confirmed in both cases; the positive case also emits explicit HTTP
cleanup. The RED case unwinds the HTTP context before propagating its assertion;
it does not emit the post-context success marker. The disposable database logged
graceful shutdown, and the final container was inspected exited0/OOMKilled=false
with no active PID. Synthetic users exist only in its disposable tmpfs data;
account deletion itself was not exercised.

The SDK POST **preceded** revocation. This shows DB-fence loss does not imply
guarded worker cancellation, not a new disclosure after revocation, remote
cancellation failure or a production incident. It changes the next design step:
transaction locks plus parent-death guards are insufficient on their own. See
the [execution-lifetime ADR](../adr/ADR-20261023-ai-execution-lifetime.md),
which records technical requirements and Robert's subsequent explicit approval
of the execution register/pending privacy workflow. That approval does not
establish a production fix or completed API/UI integration.

### Reproduction binding and limits

The final run used Python3.15.0, PostgreSQL18.6, Groq1.7.0 and Psycopg3.3.6
in the same immutable cached PG fixture image as the six earlier controls.
One nonroot/network-disabled/read-only512MiB/no-swap,1CPU,96-PID container used
`--init`, dropped capabilities and no-new-privileges; separate256MiB tmpfs mounts
held work and database data. Only the verified backend archive, fixture driver,
diagnostics and external report directory were mounted. The700MiB host RAM
preflight was retained, and every fixture was terminal before the next began.

Initial attempts failed during diagnostic bootstrap, before the owner lock or
SDK admission, because model registration differed between processes. The probe
now performs the same model-only registration as `main.py` without importing
the application bootstrap. Those setup failures are **not** the intended RED.
An inherited application health check also probed an intentionally absent HTTP
app in preliminary fixtures; the final run explicitly uses `--no-healthcheck`,
so it adds no unrelated health workload. No application-health pass is claimed.
Read-only final review also caught a diagnostic rethrow that could print
arbitrary exception text after the redacted metadata. It was replaced with a
non-traceback exit; the exact final Linux pair was rerun. A separate serial
native Windows check confirms non-fixture refusal before Flask/database import
and exit1 with structured error metadata and empty stderr. This verifies the
diagnostic failure path, not production logging or Windows/PostgreSQL behavior.

The backend archive remains SHA-256
`4816967d3eb0a6239a8a3bd8c27c873ad9b8206fd2931a09a9b7095ee4ec1bab`;
production `src` remains unchanged. Fresh schema bootstrap/stamp is not full
migration acceptance. The script is outside normal test discovery and requires
the disposable guard; it is deliberately not a passing production regression.
Inside that guarded fixture, run serially:

```sh
python -B /work/scripts/diagnostics/probe_ai_worker_pg_boundary.py --case db-disconnect
# Expected diagnostic exit1, with the specific live-child/revocation assertion.
python -B /work/scripts/diagnostics/probe_ai_worker_pg_boundary.py --case orderly-cleanup
# Expected diagnostic exit0, with child exit preceding explicit owner release.
```

Final raw mounted-source SHA-256:
`fffa2a8d517683f69a839bed9408be259a2d6e564524eacd26143cebc179e3ec`.
External serial fixture driver SHA-256:
`128853f44dd61af613b4948ac8b3197e53eccc5d59b9de7285bb7275a4d52e20`.
Final serial console SHA-256:
`d60214cb96c39c4b6918ded80ad4e0aca9abbc5c38a2bea6cd0c29ac7efd0022`.
Raw logs/database data stay outside Git. Read-only specialist review checked
source, ownership, false-green and design limits without execution or edits.
