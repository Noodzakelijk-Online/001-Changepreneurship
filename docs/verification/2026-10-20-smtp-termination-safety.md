# SMTP termination safety — 2026-10-20

Status: **focused native hardening, not a passing release gate**.
Base source: `7530307f3c80a3f50f925d2b5efb5d3d90bffd60` plus this increment.
Robert's light-only restriction remains active. No new container, image,
heavy build, full matrix, deployment or real provider call was started.

## Separate, reproduced defects

These are not a diagnosis of the earlier Python3.15/Linux five-second SMTP
round-trip failure. That original failure remains unresolved.

Six deterministic fault-injection cases exercised the real parent/helper:
three exposed an unbounded cleanup `Process.join()` and three exposed a read
of shared Event state after forced, missing-result or partial-start exit.
All six failed against the original source (**6 failed, 103 deselected**,
2.71s), then passed after repair (**6 passed, 103 deselected**, 1.21s).
An earlier three-case red run is also retained; no assertion was skipped.
The fixtures reject indefinite waits/unsafe Event reads rather than actually
deadlocking the PC or creating an unkillable operating-system process.

Python documents that `join(timeout)` can return while a child remains alive,
so the code must inspect `is_alive()`. It also warns that terminating a child
which holds shared synchronization primitives can deadlock other processes.
CPython's Event implementation takes a shared Condition lock even in
`is_set()`. Sources: [Process join](https://docs.python.org/3.15/library/multiprocessing.html#multiprocessing.Process.join),
[termination warning](https://docs.python.org/3.15/library/multiprocessing.html#multiprocessing.Process.terminate),
[CPython3.15 Event source](https://github.com/python/cpython/blob/v3.15.0/Lib/multiprocessing/synchronize.py).

## Repair and conservative receipt policy

- Cleanup join waits share one monotonic **one-second** grace budget across
  the main timeout path and `finally`; a second attempt cannot renew it.
- Confirm termination independently. A still-live child raises a domain-safe
  failure and is not passed to `Process.close()` as if it had exited.
- Mark termination attempted before killing, including kill/exit races.
- Never read shared Event state after termination was attempted, process
  management failed, a child may still run, or no valid result was returned.
- Treat those cases as potentially DATA-started, with no proof of rejection.
  The executor must retain `PENDING` and refuse automatic duplicate dispatch.
- Normal valid results still distinguish confirmed pre-DATA rejection from
  ambiguous delivery. Existing confirmed pre-DATA protocol timeouts remain
  safely failed; they do not become universally non-retryable.

Tradeoff: a forcibly stopped attempt that actually stalled before DATA can
now require human reconciliation. Guessing safe failure would risk both
deadlock and duplicate email. This does not change the 30-second delivery or
five-second setup budgets, approve any message, or bypass consent/operator
stops. The extra second bounds join waits, not arbitrary OS scheduling,
process creation or every possible kernel failure. Unconfirmed kill does
not prove a child stopped and must never be reported as successful cleanup.

## Focused evidence and limits

The first native process selection passed **19 tests, 90 deselected**, in
8.51s, including the unchanged four normal result round trips and the six
new cases. This used real spawn for normal/crashed/stalled child tests and
synthetic process transports for otherwise unsafe termination failures.

The subsequent targeted integration/process selection passed **29 tests,
81 deselected**, zero failures/errors/skips, in **17.37s** (99 existing
`datetime.utcnow()` deprecation warnings). It includes a real executor and
in-memory SQLite receipt: an uncertain child remains PENDING and a second
execute starts no new child. Six DATA outcomes and four confirmed pre-DATA
timeouts retain their previous FAILED/PENDING classification. One real
loopback slow-drip socket also hit its unchanged cutoff; no external SMTP
provider was contacted. Fault injection replaces the unsafe unkillable child.

An initial integration invocation failed during app import, before tests:
the existing startup pool options reject a memory URI. That failed log is
retained, not counted as a passing test. The corrected invocation pointed
startup at a fresh private temporary path with auto-schema creation off;
the fixture then replaced the engine with `sqlite:///:memory:`. The temporary
startup directory remained empty, and the new test asserts the memory URI.
Existing databases were not opened or changed. A subsequent source change
only reformatted the parent condition, without changing its logic; the final
pure-process rerun verifies that frozen source independently.

The final frozen-source process selection passed **24 tests, 90 deselected**,
zero failures/errors/skips, in **13.61s**, without importing the application
conftest. It adds kill-error and unreadable-normal-result cases. The helper
`_kill_and_join_smtp_process` has **10/10 statements and 6/6 branches covered**.
The whole parent `_run_smtp_delivery_with_deadline` has **69/81 statements and
24/30 branches covered** (combined83.78%); some older cleanup/management error
paths and the nonpositive-budget path remain unexercised by this selection.
Do not generalize helper coverage to the complete sender or possible OS faults.
The 29-case integration run predates these four additional test cases; it is
not a 33-case combined or whole-module result. Python3.15 parsed both changed
Python files successfully (syntax only, not application execution).

Focused command, from `changepreneurship-backend`, with plugin autoload and
bytecode writes disabled, no cache and no application conftest:

```powershell
python -m coverage run --branch --include='*/src/services/email_smtp_executor.py' -m pytest --noconftest -p no:cacheprovider -o 'addopts=' tests/test_external_connection_security.py -k 'isolated_smtp_process or smtp_process_start_error or smtp_process_kill or smtp_termination or smtp_valid_result_with_unreadable or smtp_uncertain_termination or smtp_abnormal_termination' -q
```

Coverage and JUnit/log outputs were explicitly directed outside the checkout.

Native tools: Python3.12.14, pytest9.1.1 and coverage.py7.16.2. The existing
native backend dependencies are older than the candidate's locked Python3.15
runtime (see the [native environment record](2026-10-20-native-context-and-current-cli.md)).
Targeted Windows results do not establish final Linux/runtime compatibility.
An independent read-only source review found no new blocker; it executed no
tests/providers/containers and did not diagnose the original Linux failure.

| Retained artifact | SHA256 |
| --- | --- |
| Six-case RED JUnit | `ba51fef313a917869ebfbf04b9d71ff3f34ab79b247599485d98a3ae3f11a01c` |
| Six-case GREEN JUnit | `d5972361284f1f9d4c42c9d0e3b067cfec892490542c6236bb1585ddb4d8b224` |
| Initial19-case JUnit | `dbc73a3c6f54562455c36f3145524870df0f1eaa98e6adb52d09ab7d4cb0cecc` |
| Failed integration bootstrap log | `76515840874d56e05703ab303e1c85fd3262365dcf4f1b23077dc2e14bbcfa62` |
| Integration29-case JUnit | `a40064be44035b09cffbdb5c6149dfb7e0ae2872a22772c067f2bb0a50ebca68` |
| Integration29-case log | `2cbb93a821ae428b9045d79af641aaacaa8bc2695a406f9b90893307f4985ba8` |
| Final24-case JUnit | `ba8cd1e1081158418ae5cae2045eeecce9dc54be77ade6a97fc467d45e7e5c04` |
| Final24-case log | `febcd3cbe7f347190543d07498731e6e517745fabc42bbfa25c3494b85c58aa8` |
| Final24-case coverage JSON | `2303b3df217aafe1b8017ceeeac8aef454c3d79276be03ef8d195fb25f55d82b4` |

Raw reports stay outside Git; only sanitized counts/hashes belong here.
No customer data, credential, existing database, backup or archive was deleted.
The original broad **6475 passed / 6 failed** and PostgreSQL **144 passed /
2 failed** gates remain red. A fresh exact-candidate Linux run, the full browser
matrix and remaining release checks are still required. No merge to `main`
or deployment is authorized by this focused result. Version automation stays
**PAUSED**.
