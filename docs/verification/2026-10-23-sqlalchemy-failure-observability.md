# Candidate failure observability — 2026-10-23

Status: diagnostic repairs and a separate four-case HTTP replay, not a completed
dependency upgrade or production release. Production source and SQLAlchemy
2.1.5 pins remain unchanged. The recovered 17-message / 44-component /
13-foundation assignment and complete release gates remain active.

## Hidden startup context without production changes

The [preceding candidate checkpoint](2026-10-23-sqlalchemy-http-candidate.md)
retains an actual HTTP warmup failure and a full migration attempt ending in
cgroup OOM. Neither failure is retroactively passed.

`raise unavailable from None` suppresses traceback display, but Python retains
the original exception in `__context__`. The prior captured log omitted it;
this does not mean the live exception discarded it. Context7's
[CPython exception documentation](https://docs.python.org/3.15/builtins/exceptions.html#exception-context)
and [pytest hook execution](https://github.com/pytest-dev/pytest/blob/main/src/_pytest/runner.py)
were consulted, then the behavior was exercised on Python 3.15.1/pytest 9.1.1.

The optional timing observer now uses `pytest_exception_interact` only for
failed calls with the exact known preparation exception and retained owner
classes from already loaded modules. It imports no application code, reads no
frames or tracebacks, calls no process/cleanup method, and changes neither
exceptions, cleanup ownership nor pytest reports.

Bounded, cycle-safe context traversal emits only fixed exception categories.
Trusted constant messages are recognized as fixed reason enums, never logged
as text. Unknown classes use `OTHER`; unknown trusted preparation messages use
`PREPARATION_OTHER`. No arbitrary class
name, credentials, database URL, parameter value or PID is emitted. Only
strictly typed cached owner flags and Popen return code are observed. These
post-cleanup samples cannot identify the state at failure or prove its cause.
`ACK_UNAVAILABLE` does not distinguish deadline, EOF or malformed protocol.

New contracts first failed against the actual constructor because the observer
hook was absent (12 cases / 5 errors). All 12 then passed, including context
preservation, cleanup-owner identity, unknown-message redaction, cycles,
unrelated outcomes and lost optional output. A separate real pytest control
injects a synthetic spawn OSError into the unchanged constructor: the original
test still fails, with one failed JUnit case and container exit 1/no OOM, while
the observer emits exactly `WARMUP_UNCONFIRMED` / `OS_ERROR`. This validates
test sensitivity and the actual hook, not PostgreSQL/SDK behavior or the
cause of the earlier intermittent failure.

After the live migration trial ended, read-only review identified a second
optional-output defect: `record()` caught only write/value errors and left
node parsing/event construction outside its guard. Two actual allocation
controls fail before repair (15 tests / 2 errors). The entire optional recording
operation now contains ordinary exceptions, including `MemoryError`, while
preserving `KeyboardInterrupt`/`SystemExit`. All 15 observer contracts pass.
The earlier 12-case result remains historical, not the final observer count.
A repeated real pytest constructor control with the final observer again
retains one failed JUnit case, exit 1/no OOM and safe fixed categories. Neither
control is counted as an application behavior pass or an earlier root cause.

## Original four-case HTTP replay

The frozen application archive remains
`9b944b654a77275390659f4e5d6af5421cafa3f0ec039031a09fafffacb8fd9c`.
The cached image, matching native 2.1.6 wheel, all-eight-module attestation,
verified source/checked-bytecode preparation and fixed security/resource
envelope remain unchanged. The sole additional observation is the optional
observer; no application code, test assertion or startup/request/node budget
changed. Only one disposable fixture runs at a time.

All four original HTTP-b modes pass on repetition:

| Mode | Completed JUnit result | Suite duration |
| --- | --- | --- |
| close-mutation | 1 passed | 14.827s |
| redis-lease-loss | 1 passed | 11.131s |
| settlement-ack-loss | 1 passed | 12.895s |
| resolution-ack-loss | 1 passed | 11.605s |

All four reports have zero failures/errors/skips. Terminal state is
`exited|0|false`, cgroup cap/OOM events are zero, peak is 651300864 bytes, and
PostgreSQL stops gracefully. Observer SHA-256 is
`78003ced3fa597d5be8d4f56ad0f81fa758a55b81d682720f22c37b85d9afc3c`.
The earlier warmup failure did not reproduce; this is not evidence of its
repair or robust timing. The other five HTTP cases and three erasure cases
were not repeated in this increment. Earlier results remain separately scoped.

## Optional migration memory sampling

The full unchanged migration module is retained under Robert's approved
30-minute / one-PG / 512 MiB / synthetic-only contract. Fixed cgroup snapshots
now run before/after the test, during the existing 45-second heartbeat, and
before cleanup. They read only current/peak and `anon`, `file`, `shmem`,
`kernel` byte counts, not application data or process command lines.

As documented by the [Linux cgroup v2 memory interface](https://docs.kernel.org/admin-guide/cgroup-v2.html#memory-interface-files),
`file` includes tmpfs/shared memory; `shmem` must not be added again. Samples
describe group composition, not an exact killed process or a root cause.
No cap, swap allowance, CPU/pid limit, test selection or assertion is relaxed.

The five initial snapshot contracts passed after an actual missing-function
RED control. Read-only review then found `MemoryError` in the optional snapshot
could escape before cleanup. Its sixth regression actually failed before the
repair. Ordinary snapshot exceptions are now contained; all six contracts pass.
Final OOM rejection and hard-abort handling remain unchanged. The optional
observer cannot manufacture a green migration gate or skip cleanup on its
own allocation failure.

The profiled baseline completes its JUnit with 2 passes and 1 failure in
348.386s. The migration test reports `migrate_upgrade.py` terminated by
SIGKILL during the revision loop; the cgroup separately records one OOM kill,
76 cap events and peak 536870912 bytes. Terminal state is `exited|1|true`;
PostgreSQL stops gracefully. This is stronger failure evidence than the earlier
missing-report run, not a migration pass. It does not identify an exact killed
PID or prove a SQLAlchemy regression.

Before pytest starts, current memory is 163930112 bytes (anon 58892288, file
96157696). Later samples include current 475529216 (anon 331374592, file
129118208) and current 518004736 (anon 332058624, file 168923136). The peak
reaches the cap between samples. Both concurrent anonymous allocations and
tmpfs/shared-file accounting matter; no Python leak or sole cause is inferred.

## Migration-only preparer handoff

Source review identifies an unnecessary resident Python parent: the finished
verified-layout preparer waits for the migration runner. The new explicit
`approved-full-migration` fixture lane replaces that preparer using
`os.execve`, only after all source/bytecode/native checks finish. The normal
runtime path and its final metrics remain unchanged when this lane is absent.
Preparation source and the normal runtime tail were compared with the retained
original helper; they match after newline normalization. This is a new helper
version, not a claim that the previous helper's bytes were unchanged.

The separate `sqlalchemy_migration_handoff.py` validates Linux/nonroot,
direct-supervisor parent, exact venv path/candidate/plugin environment and
finite remaining deadline. It uses the fixed runner and original `-I -B`
flags, with no shell, PATH lookup, retry or fallback on exec failure. Seven
offline lane/exec contracts pass; these are not migration acceptance.
The [Python exec documentation](https://docs.python.org/3.15/library/os.html#os.execve)
describes process replacement. The PID1 supervisor and migration runner retain
timeout, OOM rejection and PostgreSQL cleanup; the runner independently checks
its direct supervisor parent after the actual handoff.

An initial host mount setup failed before any process or PostgreSQL started
(`created`, running false, PID 0, setup exit 128). The correction uses the
preparer's actual fixed filename in its read-only directory, not a nonexistent
alias underneath a read-only parent mount. That setup failure remains retained
and is not classified as a migration test result.

The corrected exec-only comparison confirms the actual handoff, all eight
native modules and 258 checked-hash bytecode files. Before pytest, current
memory falls to 142360576 bytes (anon 36401152), about 21 MiB less than the
profiled baseline. This removes an unnecessary resident parent but does not
repair the gate: the full module again reaches 536870912 bytes, with 341 cap
events, 17 OOM events and one OOM kill. Terminal state is `exited|1|true`, no
completed JUnit exists, and PostgreSQL stops gracefully. No exact killed PID,
Python leak or SQLAlchemy regression is inferred. The failed comparison is
retained separately, not replaced by a later result.

## Disposable WAL-reserve comparison

The next explicitly selected fixture profile keeps the same entire migration
module, source archive, native candidate, exec handoff, deadline and resource
limits. It changes only the disposable cluster's `min_wal_size` to 32 MB and
`max_wal_size` to 64 MB, attested from `pg_settings` before testing. The default
profile is unchanged and unknown/unsupervised profiles are rejected. Two new
contracts first fail because the profile function is missing, then pass with
the six snapshot contracts (eight total).

The [PostgreSQL WAL documentation](https://www.postgresql.org/docs/18/runtime-config-wal.html)
describes these as reserve/checkpoint targets, not hard memory limits. WAL
level remains `replica`; no migration, data assertion, WAL level or archive
setting is skipped. Numeric WAL file lengths are observed alongside cgroup
samples; logical file size is not measured RAM attribution. This is a changed
test-fixture profile, not an untouched-baseline pass. Existing diagnostic
`fsync=off` and `full_page_writes=off` remain explicit: the experiment cannot
establish production durability, backup/restore or crash recovery.

The WAL-reserve comparison completes all three unchanged cases: 3 passed,
0 failures/errors/skips, JUnit time 444.965s. The representative-prior-schema
test executes the full supported-revision downgrade/upgrade loop and final
schema/data checks, not just bootstrap/stamping. Terminal state is
`exited|0|false`. Cgroup peak is 531734528 bytes, with zero cap/OOM/kill events;
PostgreSQL stops gracefully. Host readback independently verifies the completed
JUnit and terminal state. All six bound input hashes match before/after.

This proves the full module in this explicitly altered disposable profile,
not default-WAL 512 MiB acceptance or robust repeated timing. Only about 4.9 MiB
separates the observed peak from the cap; this is not a comfortable resource
margin. The earlier default-WAL failures remain RED. No production memory,
durability, recovery, complete-CI equivalence or whole-product acceptance is
inferred, and SQLAlchemy production pins remain 2.1.5.

The live HTTP and migration observations used observer
`78003ced3fa597d5be8d4f56ad0f81fa758a55b81d682720f22c37b85d9afc3c`.
The subsequent optional-allocation repair has SHA-256
`332fe27ad4a856cbd28999f615c6b7f612b9cf64a2c2d7d5ddca5567df306c42`;
no earlier application trial is relabeled as using those final bytes. Migration
runner `14ed8bcaaa0814317b733e7bcb3c44ddc4d711cfe6415f6b044c85e10fdf5f47`,
preparer `34f7ba1fe8d0c8da7ef7852c6937dd94a862222ccb1068a593bdc3485f0ba3dc`,
handoff `d9b7c7720babd8e88d7fa9e74f5522c2eb4691f3483d229f8d5cdc783573ea16`
and native attester `4868aa2a148b0fa74d25cc32eabc07807ee3b1993b16e5813beb558da04c4751`
identify the successful profile's helper inputs.

Final serial offline checks on Python 3.15.1 pass: observer 15, migration
snapshot/profile 8, handoff 7 and native-attestation 14 (44 total). These are
diagnostic contracts, separate from the three real migration and four HTTP
cases. No Changepreneurship fixture remains running afterward; unrelated
containers were left untouched.

## Explicit portable tool invocation

A runtime check found the default terminal still invoked PowerShell 7.6.5 and
Git 2.53.0.windows.2, despite newer portable tools being available. The
substantive fixture scripts already invoked portable PowerShell explicitly;
remaining commands now do likewise, with the verified portable Git path in
that process only. Setting the execution tool's shell argument alone did not
select the intended executable, so it is not relied upon.

Actual explicit invocation confirms PowerShell 7.6.8, Git 2.56.0.windows.3 and
GitHub CLI 2.103.0. Official stable-release metadata was checked against the
[PowerShell release](https://github.com/PowerShell/PowerShell/releases/tag/v7.6.8),
[Git for Windows release](https://github.com/git-for-windows/git/releases/tag/v2.56.0.windows.3)
and [GitHub CLI release](https://github.com/cli/cli/releases/tag/v2.103.0).
No system installation, global PATH change or daemon upgrade was made. This
does not certify every dependency/tool or the frozen release manifest current.

## Local evidence and remaining gates

Raw logs/reports remain outside Git. SHA-256 identifiers:

- Constructor/observer missing-hook RED: `bb41652c144b3cdf287129de6e5a51fc3e3f5ddd5a5363bf3c72825c2b56ccba`.
- Real pytest expected-failure control: `f6537aa9e3ea968405089085de7934acd5f1b0f0a97b3141a4797e95b1b7b02f`.
- Four-case HTTP replay: `3e5f930db8d3b20e44c67e5c63d0970eced3e54e5514ff2c0e5234f4a75b9961`.
- Profiled full-module OOM baseline: `9fded6232e5447ee1a188bd07ce2fd3111f6857305201fdde99ee51a1a6edc0b`.
- Exec-only full-module OOM comparison: `327d87f1d38397a95a224866c0e5b05c5105f772dd2e3d4faf18821ca4964f07`.
- Optional snapshot allocation RED: `e1638dead289171374b8e66edbba88cd80c53e2d97f3d26c3611396ab5b71f4a`.
- Six final snapshot contracts: `59753171660350c6735ee4b12925f50e7f8606c102caf33752e5551608bad819`.
- WAL-reserve full-module PASS log: `b416a6b067cf724a0753a4a9a45e5e029010b3f079144de46b0f49b9b1bb914f`.
- Completed three-case migration JUnit: `be81330543bb677eca546c039afcdc628fdb165dacdd0663938a64805a6202c2`.
- Observer allocation RED: `fa15e7620a17d1e01837f5ac1d947426442021a72e8685b77c4e9edf93578a28`.
- Final 15 observer contracts: `078ba9468db59d4201b4e52115b57ecafbade6de0d81de82f5a098e1da252622`.
- Final eight snapshot/profile contracts: `1214efefb032d85b002c5ff15623504d3eb1b8385f427bf60df8104f905e2e50`.
- Final seven handoff contracts: `45299ca9c200abd72a667a6ee5bd6269cdbb05f4ca46ed4df58ce30fea55e8c2`.
- Final 14 native-attestation contracts: `a62cd5e96700b95f644adf31de8a2dca8aeb9885da00ca7e7623d70b4f7132f0`.
- Final real pytest expected-failure control: `288e0aa7ae8c35029a204d36b8d397f8c21aa464a4a57794dff4c4c5a563d42b`.

Default-profile migration resource acceptance/restore, unresolved timing reliability, frozen-manifest
security/license/build, complete Windows and browser journeys, live
provider/payment, target resource-hub account, plan/workbook alignment and
operator acceptance remain separate. No global installation, public activation,
deployment, main/inspection promotion or maintenance-automation activation.
