# AI generation-lock cleanup — 2026-10-20

Status: isolated production-helper lifecycle units passed. Route, real Redis,
database, provider and hard-deadline acceptance remain open.
Baseline: `47c3d2fa65977cca2e5a27ed66243f3a180c3deb`.

## Reproduced defect

`_insights_generation_boundary` acquired the generation lock before creating
renewal Events, converting the renewal interval and constructing/starting its
thread. That setup preceded its cleanup `try/finally`; setup failure therefore
never attempted release. Its sequential stop/join/release cleanup also skipped
release when either earlier step raised. This could retain the lock until TTL.

The first isolated run executed the actual helper extracted from the current
route AST: **9 tests, 7 failures**,0.093s. Normal exit/body-error cases passed;
first/second Event allocation, invalid interval, thread construction/start,
stop and join failures all showed zero release calls instead of one. No Redis
failure was needed: release was never reached. The diagnosis skill required
this failing loop before repair; failures were not dismissed as host pressure.

## Scoped repair

All renewal setup after successful acquisition is covered by ownership cleanup.
Stop and bounded join are attempted independently; an outer `finally` always
attempts lock release, including setup failures and stop/join interruption.
Join is attempted only after `start()` returned successfully. The existing
one-second join limit, renewal interval/TTL and renewal result behavior stay.

Setup errors still propagate; no new API error/response policy is introduced.
An ordinary cleanup error propagates on otherwise normal exit. If the protected
body/setup already failed, that original exception is preserved, with a safe
cleanup-error-type note. Release errors retain the existing type-only logging
policy. Exception messages, prompts and credentials are not added to these logs.

This guarantees an **attempt** to release an acquired lock, not successful
Redis release or absence of surviving threads. An interrupted `start()` may
have launched a thread even if it did not return; the stop signal is attempted,
but that thread is not joined by the success-only guard. A bounded join also
does not prove termination. Cleanup remains best-effort; no hard thread kill
or provider cancellation was added.

## Actual RED/GREEN checks

Using the isolated native **Python3.15.0**, only the standard library was used:

```text
python -B -m unittest discover -s tests -p test_insights_generation_lifecycle.py -v
```

- Before repair:9 tests,7 failed,0.093s.
- Initial repair:9 tests passed,0.281s.
- Expanded final selection:**18 tests passed**,0.284s.

The test fixture parses the full route source and compiles its unmodified
context-manager AST with controlled Event/Thread/Lock dependencies. It does
not copy/reimplement the algorithm, import Flask/the app, start a real thread,
connect Redis, load a DB or call a provider. Parsing the route is syntax proof,
not module-import or SDK compatibility proof. Subtest vectors are not extra
registered test cases; the selections overlap, so do not sum them.

The separate built-in Node26.12.0 selection of `aiUsageQuote.test.js` and
`ai-insights-cost-approval.test.js` also passed9 cases,39.9938ms (eight
registered unit cases plus one file-level source-contract assertion case).
It rechecks the unchanged quote/approval source contract against the edited
route, not rendered UI or route execution. No JS dependencies were installed.

The final cases cover normal renewal/release, body and setup exceptions,
allocation/interval/thread setup failures, independent stop/join cleanup,
cleanup interruption, simultaneous primary/cleanup failures, safe notes/logs,
release error policy, missing-lock compatibility, failed acquisition,
non-renewable owned locks and failed-renewal short-circuiting. No coverage
percentage is claimed. Independent read-only review found no blocking issue
and explicitly identified the surviving-thread limitation above; it ran no tests.

Raw reports remain outside Git. SHA-256:

- RED: `0d2246d832598223711f47749da5efa96791249314d2c5811c91166123dca1e6`
- Initial GREEN: `439f2437a7beb045704e76a652c6e683caf0ca249744ec597d5b98af171ee656`
- Final GREEN: `310a3a70c0e3422c7d6ec7199a860196eee6c330047873e6f98b7c3743d40957`
- Node quote/source contract: `3e9774eba0dccbc9ca0861b59754e111f9473cf7128ed286173edcf65de1fe4c`

## Separate whole-operation deadline gap

The source review confirmed the current synchronous SDK90s I/O timeout is not
a whole-operation deadline. Generation-lock acquisition can wait180s; the
Docker Gunicorn command has a120s timeout. The owner/consent DB boundary stays
held through provider dispatch and settlement/refund. Redis has3s connect and
6s socket budgets. This increment changes none of those settings or boundaries.

Do not reject a dispatched result solely because its Redis renewal lease was
lost: the existing concurrency contract deliberately settles the first request
once while its durable ledger fence rejects a duplicate. That policy and its
existing first200/second503 integration assertion remain unchanged and were
not rerun. Also keep transient remaining-time values out of `_provider_request`
identity: its static fields, including timeout, are hashed into the cache key.

A safe hard deadline needs an explicitly bounded/cancellable dispatch and
ownership/DB/Redis/cleanup budget, confirmed termination or fail-closed uncertain
state, and unchanged privacy/credit/dedup recovery. A thread timeout alone cannot
stop a synchronous call. Any process-isolated candidate must pass plain bounded
data only, not service/app/DB/Redis objects, and adapt the actual offline SDK
tests. Windows spawn, target Linux, blocked DNS/drip, cleanup and PostgreSQL
refund/fencing behavior still need integration proof. This is a required next
design/verification step, not a completed implementation or approved design.

Robert's light-only constraint remains active. No real threads, server/browser,
containers, full suites, builds, scans, installs, provider/payment or real-data
operations ran. Earlier broad6475/6 and PostgreSQL144/2 results remain red;
main promotion, deployment and the paused daily heartbeat are unchanged.

Primary API references checked through Context7 and versioned official docs:
[Thread start/join](https://docs.python.org/3.15/library/threading.html),
[exception notes](https://docs.python.org/3.15/builtins/exceptions.html#BaseException.add_note).
