# Preserve private executor authority through route financial recovery

Date: 2026-10-23. Development evidence, not native-route activation or release approval.

## Reproduced gap and repair

After the exact-claim credit-service repair, registered execution with a valid,
known disposition was still rejected by route helpers that did not forward its
private claim. The frozen RED PostgreSQL run produced **7 failures / 91 passes**:
six positive helper cases and valid-claim recovery after a real aborted SQL
transaction. These were actual helper denials, not unsupported-keyword errors.
The test uses the old helper signature for the RED baseline, then supplies the
explicit claim once supported; positive assertions prevent missing plumbing
from passing vacuously.

`ai_routes.py` now retains an optional private `execution_claim` through:

- Reserved-charge refund and durable refund confirmation.
- Dispatch-failure refund, including rollback and owner-lock reacquisition.
- Settled compensation's initial and final fresh snapshots and nested refund.
- Refunded usage-receipt authorization.
- Publication-lease relinquishment and heartbeat renewal in its isolated app/session.

Only `None` keeps the exact legacy call shape. An explicit invalid, false, foreign
or stale value is forwarded unchanged; no exception recovery strips it and retries
claimlessly. Credit-service checks remain authoritative. No claim is read from
provider report JSON, returned to the founder or added to logging.

There are **32 new real-PG cases**: six positive helpers, 24 missing/wrong-token/
foreign-owner/stale-token negatives and two valid/wrong-token recovery cases after
`SELECT 1/0` genuinely aborts the transaction. Negative cases compare financial
state through fresh sessions/connections. The heartbeat test invokes its actual
isolated-session renewal without starting an unnecessary timer thread. Trusted
known-exit/marker fixtures are financial authorization evidence, not SDK or
remote-cancellation proof. Read-only specialist review found no blocking issue.

## Broader test-environment defect

An additional complete `test_insights_provider_failure.py` run produced **6
failures / 114 passes**. The bounded fixture intentionally defaults to
`LLM_PROVIDER=mock`; four test functions (six parameterized cases) assumed the
implicit Groq default while substituting a local SDK double. Actual production
configuration validation correctly refused that inconsistent setup before the
test's intended behavior was reached.

Setting only `LLM_PROVIDER=groq` inside those four tests produces **120 passes**.
No production provider validation, status, refund, guardrail, usage or prompt
assertion was weakened. The entire module ran again, including publication
failure/recovery, erasure/privacy fences, lease loss and concurrent requests.
These route compatibility tests use synthetic provider doubles, fake Redis and
isolated SQLite; the surrounding disposable PG bootstrap does not turn them
into PostgreSQL/provider acceptance. Genuine SDK/offline transport is covered
separately. This is not a rerun of the entire historical backend candidate.

## Final serial evidence

| Selection | Passed | JUnit seconds |
| --- | ---: | ---: |
| Financial claims including 32 new route-helper cases | 98 | 14.572 |
| Existing registry/financial tests | 40 | 9.152 |
| Typed uncertainty and real-PG route propagation | 8 | 1.680 |
| Actual PG/native-SDK controller | 13 | 30.620 |
| Genuine SDK/offline transport and isolated route controls | 10 | 2.709 |
| Complete provider-failure route compatibility module, separate serial fixture | 120 | 38.218 |

Total: **289 passed**, no failures/errors/skips in the final selections. Existing
timestamp deprecation warnings remain. Both successful fixtures exited0,
`OOMKilled=false`, with graceful PostgreSQL shutdown and no running test service
left behind. Earlier failed attempts/evidence are retained, not relabeled green.

The unchanged image is
`sha256:430c828d053acf79d32b2cbe4d491367246ea68c5f05b84c0e4f5659ce8a29a5`
(Python3.15.1, PG18.6, Psycopg3.3.6, Groq1.7, HTTPX0.28.1). Runs use one
network-disabled, read-only, non-root fixture at a time:512MiB memory/swap,
one CPU,96PIDs, dropped capabilities, no production mounts. The initial
preflight refused to start below the unchanged700MiB free-RAM threshold;
later starts passed it. No applications were closed or safety budgets relaxed.
Portable PowerShell7.6.8 is explicitly invoked for test drivers and finalization,
rather than trusting the command runner's shell override.

Artifacts remain outside Git under `cp-ai-deadline-probes-20261020-qa01`.
SHA-256 identities (archive names prefixed `backend-`, log names `pg-`):

```text
route-claims-red-20261023-qa01-lf.tar
33ee00b50e0ab1715b8677f9667d78bb5750139a1e0fd716100fdffc2fde8a1a
route-claims-red-20261023-qa01.log
feb9c3cc7b62ec23baf7623f657c15ae6f9dc744e15ba068db0bc06e5c0e1e34
route-claims-green-20261023-qa01-lf.tar
ab057de950a860825c7c60e08f6335fcc73e343d8cb88fee19c10105a572b3d3
route-claims-green-20261023-qa01.log
f637cfbda3220b05ca56822b4d32c81ed46067cde0aa6d37fe99fad90eeba5d0
route-claims-compat-20261023-qa01-lf.tar
8be508d09e0dd1e21ed7667eaa2ccf1acb1838dc04df353f7e0ce8b439e321b1
route-claims-compat-20261023-qa01.log
a396f4ce5b4c0f362a818321e806e0ac8516ebb8f3e9fc8379ab9b6adcbaeb87
route-claims-compat-green-20261023-qa01-lf.tar
2c219701a8d4575c27dd4149c55b29bb2291a1be7bdd64ce38fee89b376c841b
route-claims-compat-green-20261023-qa01.log
ea6befaef51d47cf4197dba039055c72f713f8e1f0928581362d48f393e0ab01
```

The first RED/GREEN driver used SHA-256
`fa32e60449e4cda8de8ba2f07e4459636c05003e39771c9f49416b1ff04daecc`.
The compatibility driver adds only the named provider-failure module to its
allowlist, SHA-256 `a6a8c61b0b9bce44d76daba8c3c408794f5d2613e3694aed7c711b49dabcd924`;
the five-suite maximum and120-second per-node ceiling remain unchanged. The
driver had already loaded before the allowlist-only extension; no active test
or application code was changed inside a running fixture. Exact staged Python
bytes are compared with final frozen sources before publication; the financial
and route files must also match the earlier five-suite GREEN snapshot.

## Required next activation work

The actual `get_insights_report` call sites remain claimless because they do not
yet invoke the registered native controller. Do not activate it merely because
these helpers now accept claims. The complete trusted path still requires:

1. Capture immutable owner/reservation/request identity and one server-owned
   monotonic deadline outside report JSON; never read an expired `user.id` after
   handoff or accept database/endpoint/claim authority from request data.
2. Explicitly release the legacy owner transaction before broker admission;
   broker consent/reservation checks, not that old lock, authorize dispatch.
3. Preserve the typed controller outcome/claim before report parsing. Distinguish
   ACKed clean non-dispatch from unknown execution; missing ACK/exit/provider
   evidence must raise typed uncertainty before fallback or compensation.
4. Thread that exact claim through actual settlement, resolution, all refund and
   publication paths. Historical cache recovery cannot manufacture a new claim.
5. Preserve fresh final privacy/disclosure checks and verified-result behavior
   on Redis lease loss. Cover all DB/Redis/lock/settlement/cleanup phases with
   absolute budgets, then verify actual native route behavior on supported OSes.

Waiting status API/NL+EN UI, full candidate matrices, historical migrations,
SBOM/license/CVE and dependency refresh, retained-data recovery and operator/
legal/live-provider acceptance remain open. No main/inspection promotion,
deployment, paid provider, retained-data deletion, global/daemon upgrade or
reactivation of the paused version heartbeat occurred. Full product scope is
unchanged; these focused results do not establish production readiness.
