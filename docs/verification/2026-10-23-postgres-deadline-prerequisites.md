# PostgreSQL deadline prerequisites — 2026-10-23

Status: **six targeted controls pass; hard AI deadline remains unfinished**.
The earlier RAM blocker was absent on resumption. No production timeout,
provider executor, refund policy, database schema or deployment changed.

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
generic refund paths, native parent-death tests and one absolute operation
budget across Redis/DB/network/settlement remain unfinished. No exception-only
rollback handler or direct-SDK fallback was activated.

The existing hard-deadline RED diagnostics remain RED. These six controls do
not repair or rerun the older full PostgreSQL16/backend/browser matrices, prove
remote cancellation, or establish production readiness. Exact-head CI for the
pre-change head was reread: jobs had zero steps; the inspected annotation still
reports the GitHub billing/spending restriction. No rerun or billing change was
requested. Main/inspection remain unpromoted; no deployment occurred.
