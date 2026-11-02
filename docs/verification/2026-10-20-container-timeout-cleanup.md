# Container timeout cleanup — 2026-10-20

Status: **verified lightweight increment; not production acceptance**.
Base source: `4f6df0b85918d825c0b265b23829486dd1d4d821` plus this increment.
Robert's light-only restriction remains in force. No real Docker command,
container, image pull/export/scan, full source export, database operation,
build, provider request, system installation or recurring automation ran.

## Reproduced defect

Eight new cases exercised both real adapter timeout call sites with a mocked
Docker transport: stop exit nonzero, stop timeout, stop OS error and a scanner
still running. All eight failed against the original adapter in 4.42 seconds
(83 prior cases deselected). Nonzero stop results were ignored; exceptions
during stop could replace the primary timeout before its receipt was written.
No independent terminal-state inspection existed.

The regression uses the actual adapter's control flow; no claim is made that
a real daemon failure was reproduced. The failure is deterministic in this
small fixture. No application deadline, test deadline, privacy assertion,
PostgreSQL lock order or production logic was weakened.

## Repair

- Persist the primary timeout in a fresh owned receipt **before** cleanup.
- Stop only the exact generated `cp-evidence-<12 hex>` container name, preserving
  the existing 15-second stop grace; never use broad cleanup or removal.
- Check the stop exit status and independently inspect the same container's
  state. Each command has a 30-second bound, without retries or new launches.
- Confirm only successful stop and inspection plus `exited`/`dead`, with
  Running/Paused/Restarting all explicitly false. Otherwise warn that stopping
  is unconfirmed and operator inspection is required.
- Retain the original timeout failure and nonpassing bundle regardless of
  cleanup success. Preserve normalized error types, commands, exit codes and
  selected state fields; do not copy arbitrary stderr or daemon error paths.
- Refuse an unowned name or existing receipt before Docker operations.

If Docker remains unavailable, software cannot guarantee the container stopped.
The new behavior reports that boundary rather than declaring cleanup success.
Real end-to-end adapter execution remains unverified.

## Verification

The final native suite passed **107 tests, zero failures/errors/skips**, in
**16.62 seconds**, using Python **3.12.14**, pytest **9.1.1** and coverage.py
**7.16.2**. The 24 additional cases cover probe/scan failure paths, inspection
nonzero/timeout/OS error/malformed JSON/malformed fields/restarting state,
confirmed stopped states, durable evidence, privacy and non-overwrite guards.

Measured whole-module coverage: 438/487 statements (**89.94%**), 60/74
branches (**81.08%**), combined **88.77%**. The new `record_timeout_cleanup`
function has **28/28 statements and 6/6 measured branches covered**. This does
not imply all possible behaviors or the real daemon are verified.

Python **3.15.0** parsed the changed script and test module successfully;
that was syntax-only, not functional testing on Python 3.15 or Linux.
Pytest and coverage versions matched the official current PyPI project pages
at this check; no package installation was performed. Native Python/Git
freshness and full supported-runtime verification remain separate gaps.

One earlier coverage invocation used an incorrect `--source` module selector
and collected no data; that measurement is not used. The corrected run used
a filename include filter. Its generated JSON was initially named under the
coverage data-prefix and caused a later report-command warning; renaming that
owned JSON artifact resolved reporting without changing source or test data.
The final JSON and coverage report contain actual measured data.

Evidence SHA256 (raw reports remain outside Git):

| Artifact | SHA256 |
| --- | --- |
| Initial RED JUnit | `5f11b5bad3bd0ba5aa97a1f20b88b7a75c17c3eb97a06adb02c637903085dceb` |
| Final 107-case JUnit | `f6f47116825b6c8322237d39ce4d7f1c11b8230adcf2ff62c66b32f3092047f9` |
| Final native test log | `99fa83bd31dfa67b9a421844c729d7af00fb26fe7cc79ee5b6781dbcc886d7c0` |
| Final coverage JSON | `fc8a435cc33505ab68d68479255ac4e11b5db00c1fffac0476b622e3b5e91354` |

The earlier exact-source broad suite remains **6475 passed / 6 failed** plus
42 passed subtests; PostgreSQL remains **144 passed / 2 failed**. No targeted
helper result passes those cases. Fresh exact-candidate browser/queue/runtime,
17-image scans/SBOM/licenses, retained-backup/ACL/PostgreSQL18 and applicable
operator/provider/product acceptance are still required. Main is not promoted.
The daily version heartbeat stays **PAUSED** by Robert's decision.

## Primary contracts checked

- [Python 3.15 subprocess timeout/return-code behavior](https://docs.python.org/3.15/library/subprocess.html#subprocess.run)
- [Docker stop](https://docs.docker.com/reference/cli/docker/container/stop/)
- [Docker inspect, container type and JSON formatting](https://docs.docker.com/reference/cli/docker/inspect/)
- [Current pytest release](https://pypi.org/project/pytest/)
- [Current coverage.py release](https://pypi.org/project/coverage/)
