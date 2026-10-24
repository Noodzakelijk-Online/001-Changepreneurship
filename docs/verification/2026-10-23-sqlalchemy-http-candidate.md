# SQLAlchemy candidate HTTP checks and observer repair — 2026-10-23

Status: eight selected actual HTTP cases pass and one fails on the isolated
native 2.1.6 candidate. The full migration attempt ends in a cgroup OOM kill,
without a completed migration report. These gates do not approve an upgrade.
Production SQLAlchemy pins remain 2.1.5. The recovered 17-message assignment,
44 components and 13 foundations remain in scope.

## Candidate identity and unchanged controls

This continues the [equivalent-bytecode trial](2026-10-23-sqlalchemy-bytecode-layout.md),
using its verified source/native layout and checked-hash bytecode preparation.
The fixed image remains
`sha256:619c003c5341b5b523f511de059a7f64be47afb9be40e4bfa6754ae976b3cf71`.
The official matching musllinux wheel SHA-256 remains
`c390f76f2fe408aa1a3121f3ca3d5c15698e14d913197417355fe3dc016f787d`.
All eight native modules are attested before PostgreSQL starts.

Frozen application source SHA-256:
`9b944b654a77275390659f4e5d6af5421cafa3f0ec039031a09fafffacb8fd9c`.
No backend/frontend source changed since the preceding verified checkpoint.
New diagnostics are separate explicit inputs, not claimed as part of that
archive. The only additional bind replaces the optional timing observer.

The fixture retains network isolation, read-only/non-root execution, dropped
capabilities, no-new-privileges, noexec temporary mounts, 768 MiB memory with
no extra swap, one CPU and 96 pids. Original startup 10s, request 15s and
per-node 120s budgets are not raised. Data, credentials and SDK responses are
synthetic; the actual SDK transport targets disposable loopback, not a paid
provider. This is real local process/PostgreSQL/Redis/HTTP behavior, not live
provider acceptance.

## Nine completed HTTP cases, one failure

The unchanged test is
`test_postgres_registered_insights_http.py::test_actual_registered_approved_http_retains_authority_until_acceptance`.

| Mode | Completed JUnit result | Suite duration |
| --- | --- | --- |
| success | 1 passed | 22.267s |
| invalid-quote | 1 passed | 8.997s |
| missing-ack | 1 passed | 20.108s |
| backend-loss | 1 passed | 12.210s |
| raw-rebegin | 1 passed | 13.007s |
| close-mutation | 1 passed | 16.977s |
| redis-lease-loss | 1 passed | 12.859s |
| settlement-ack-loss | 1 failed during warmup | 11.310s |
| resolution-ack-loss | 1 passed | 13.085s |

Suite durations include setup/teardown and are not individual request times.
The first five reports have zero failures, errors and skips. Success includes a genuinely
signed quote, exactly one offline SDK POST, exact usage/cost, private-field
exclusion and a second native HTTP process rejecting approval replay with
409/`AI_APPROVAL_ALREADY_USED`, without another POST or charge. Missing ACK
exercises the original watchdog. Backend loss observes the original database
backend blocking a real revoker before terminating that backend and committing
revocation. Raw rebegin requires its actual control marker and financial fence.

Fixture terminal observation: `exited|0|false`, zero cgroup cap/OOM events,
peak 651812864 bytes, graceful PostgreSQL shutdown. Host free memory was
2499660 KiB at preflight but later briefly measured 33604 KiB. A stop command
was issued only for this owned fixture; it had already completed normally.
The terminal state, all five reports and graceful shutdown establish that
the run was not interrupted. No unrelated program/container was stopped.

The next four-case fixture initially refused to launch at 1100744 KiB free RAM,
below the unchanged 1572864 KiB HTTP safety floor. After memory recovered its
fresh preflight measured 3420920 KiB and it launched with all limits unchanged.
Three cases passed; `settlement-ack-loss` failed in the real HTTP runner's
constructor with `PreparationUnavailable: Preparation warmup unconfirmed`,
before its intended settlement-ACK assertion. All four reports completed,
without errors/skips. The failed call duration was 9.942082s. Host free RAM
fell as low as 472724 KiB during observation. This timing/memory context does
not establish a root cause or prove a SQLAlchemy regression. Startup cost,
host contention and protocol failure remain distinct hypotheses; no deadline
or assertion was relaxed and no unchanged repetition replaces the failure.
The constructor catches any `BaseException` and replaces it with this generic
message; worker stderr is discarded. The recorded evidence therefore cannot
distinguish a deadline from EOF, malformed frames, worker exit, registry-begin
failure or another startup error. Even a confirmed timing correlation would
not establish which constructor stage failed.
The synthetic worker installs mode-specific fault wrappers before warm ACK;
those imports/installation could affect startup cost even though the actual
settlement fault was not reached. That possibility is unproven too.
Fixture terminal observation: `exited|1|false`, zero cgroup cap/OOM events,
peak 664240128 bytes and graceful PostgreSQL shutdown. The complete selected
nine-case HTTP gate is therefore RED (8 passed, 1 failed).

The separate three-case whole-owner erasure module passes with the final
observer: preparation, SDK-exited and resolution phases all observe the
original HTTP owner still alive, deletion incomplete, `ai_execution_stop_pending`,
local stop pending and no claim of remote cancellation. Each then confirms the
original owner exit and cleanup. The one report has 3 passes, zero
failures/errors/skips, duration 36.462s. Terminal observation: `exited|0|false`,
zero cgroup cap/OOM events, peak 614772736 bytes and graceful PostgreSQL shutdown.
This does not verify eventual complete account purge or remote provider erasure.
Earlier 2.1.5 results are not substituted for candidate evidence. No owned
Changepreneurship fixture remains running.

## Optional observer: actual RED controls and repair

The previous external observer asserted that every node started with
`tests/test_postgres_`. Calling its actual hook with the existing erasure node
reproduced an AssertionError before any application test. That is a diagnostic
defect, not evidence of failed account erasure. Its failed observation remains
retained.

The reusable `scripts/diagnostics/sqlalchemy_trial_timing.py` accepts only
fixed PostgreSQL/erasure module basenames and test-function identifiers. It
removes absolute paths and all parameter values from its own events, validates
phase/outcome/finite nonnegative durations, ignores unknown nodes and tolerates
lost optional output without changing test verdicts.

Read-only review found a delimiter-bearing parameter could replace the logged
function identifier in the initial repair. The added regression actually went
RED (7 cases, 1 failure). Removing parameters before interpreting tail
separators fixes it. All seven observer contracts pass; independent review
found no remaining concrete parameter/path leak or verdict-changing branch for
the selected tests. This sanitizes observer events only: ordinary pytest
verbose output still displays fixed synthetic parameter names.

HTTP-a used observer SHA-256
`b18deb3fd492e8cd934f2a55caf2b990e7cb469aa227ff6304757b85297c92318`.
Its fixed synthetic modes do not contain the delimiter exploit; its observer
input did not change during the fixture. The final privacy repair is SHA-256
`8e338a3cc6beff0fed708c3d44c86aed01464b7750be5be8f07ef39ad878c1de`.
Do not claim HTTP-a exercised those final observer bytes. HTTP-b did exercise
the final observer and preserved the actual warmup failure verdict; the erasure
module also exercised the final observer. Final lightweight
checks pass 7 observer contracts (0.002s) and 14 native-attestation contracts
(0.241s); these are not additional application cases.

## Full migration gate and separate restore limit

Read-only audit of `tests/test_postgres_migration_path.py` identifies two CI
source-contract tests and one actual migration test traversing 38 supported
descendant revisions, with approximately 83 migration/Flask subprocesses.
It requires a separate empty disposable database. The normal native fixture's
`create_all` plus stamp is not migration proof and cannot satisfy that test.
The migration subprocess helper has no timeout; CI's backend job has a 30-minute
outer limit. Robert explicitly approved the full gate with a maximum 30-minute
budget, one disposable PostgreSQL service, 512 MiB and synthetic data only.
The new `scripts/diagnostics/sqlalchemy_migration_trial.py` uses the unchanged
whole three-case module and exact frozen workflow source, with a separate
empty `cp_migration_ci` database, not the bootstrapped runtime database.
No partial revision selection substitutes for the complete module.

The explicit fixture bind replaces `/probe/run_one_pg_test.py` with this
dedicated migration runner; the existing candidate-layout helper is unchanged.
Exercised runner SHA-256:
`dd71872118426cbb0d46403a0ece9c976c1ef7155a0fbb5c9962e4ca01a2fc84`.
Preparation, test execution and cleanup share a bounded supervisor deadline.
The final 1800-second alarm has an explicit hard-exit handler and requires
container PID 1: default signal behavior alone is not relied upon. PID-1 exit
terminates the namespace, including detached sessions, as described by the
[Linux PID namespaces manual](https://man7.org/linux/man-pages/man7/pid_namespaces.7.html).
That backstop is an unclean failed abort, never a graceful-cleanup pass.
Independent read-only review caught and corrected the missing handler before
launch; source review does not prove the timeout path was exercised. Original
short native-probe limits are not changed; this separately authorized complete
migration workload has its own fixed resource/deadline contract.

The actual full-module attempt is **incomplete due to OOM**, not passed. Its
preflight had 836996 KiB free RAM, above the unchanged 716800 KiB native floor.
Both workflow-source contracts passed in observed pytest events; the actual
migration test began, but its process never produced a completed JUnit report.
No number of successfully traversed revisions can be certified from that
partial output. Container lifetime was approximately 417s, below the 30-minute
limit; the timeout backstop was not exercised.

The 512 MiB cgroup recorded peak 536870912 bytes, 209 cap events, 10 OOM events
and one OOM kill. Independent terminal readback is `exited|1|true`. The host
wrapper rejected its expected no-OOM terminal condition; that rejection is not
missing evidence of the independently confirmed failed terminal state.
The runner rejected OOM rather than reporting green, and PostgreSQL stopped
gracefully. No exact killed PID, retained-data corruption, complete migration
outcome or SQLAlchemy regression is inferred. All bound source/helper hashes
were independently rechecked unchanged after exit. No fixture remains live.
No retry with a larger cap, partial revision selection or modified assertion
was attempted. The complete migration gate remains open.

The backup/restore drill also remains unexecuted for this candidate. A
same-disposable-cluster logical-stream drill would not verify retained backup
artifacts, independent-cluster recovery, application-role ownership/ACLs or
production-sized data. Its existing CI command budget is 300s, distinct from
the approved short native probes; do not silently extend probe limits or
weaken the drill's environment allowlist to obtain a pass.

## Local evidence identifiers and remaining scope

Raw runtime logs and reports stay outside Git. SHA-256 identifiers:

- HTTP-a log: `bff545e505f9a224001ca6c5b9296e1280b0cdc5644f8aa6ce84099c07cd65d1`.
- HTTP-b log: `ce62546c4ce703715fd18c843a1402ba7196ad0c0e611d72b9cd54ecb8574fe3`.
- Erasure log: `f5146ca30d5cb4e80c25c8ddd751f886b7a3a0a336307cfa55738bcc566439cb`.
- Full migration OOM log: `3cda0308aef05bf6885454fa59e97070c6251f9832654c67af850a2c96f5d289`.
- Original observer assertion RED: `ad00f339c21d2dfea5be879cd0668167a9d2db856ff6537187f55b0470501bf6`.
- Parameter-delimiter regression RED: `a5c6f555624c7ffa59ac70d60d8374e9b69191d19579ada9483bc70eafb43d4f`.
- Final seven-contract log: `e5c3e3d5ce2dc32441a76d433a40cc1349b2f23ef2099b89177b61a27bf33dce`.

Earlier 312 native candidate policy passes and paired 54-case runtime passes
remain separate evidence, including their retained earlier failed attempts.
No robust timing, full Windows/database/HTTP acceptance, frozen-manifest
security/license/build gate, browser journey, actual resource-hub account,
business-plan/workbook alignment, live provider/payment or operator acceptance
is inferred. No global installation, public activation, deployment or
main/inspection promotion follows. The maintenance automation remains paused.
