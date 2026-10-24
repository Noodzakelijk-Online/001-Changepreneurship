# SQLAlchemy native candidate fidelity — 2026-10-23

Follow-up: the [equivalent-bytecode investigation](2026-10-23-sqlalchemy-bytecode-layout.md)
preserves the uncached native failures below and records a new controlled
layout with explicit bytecode preparation and all-eight native origin checks.
Its results are separate; the historical runs below are not rewritten green.

Status: isolated patch investigation, not a dependency upgrade or release gate.
Production code and pins remain at the previous committed versions, including
SQLAlchemy 2.1.5. Main and inspection are not promoted by this experiment.

## Corrected experiment identity

The [previous candidate checkpoint](2026-10-23-windows-registry-sqlalchemy-candidate.md)
used a manylinux/glibc wheel with a cached Alpine/musl interpreter. Checking
only import/version/venv identity did not establish native-extension execution.
A real negative replay now confirms version 2.1.6 with `native_enabled: false`
on that wrong wheel. The final diagnostic rejects it with the intended
`pure-Python fallback rejected` error, container exit1/no OOM, while `/work`
remains noexec. The wrapper recognizes that intentional failure, not a passing
candidate test. The same final diagnostic accepts the correct native wheel on
Linux and Windows, after exact unpacked-file verification, with no database
connection. Thus the regression control can distinguish the actual mismatch.
Its 312 policy and 20 completed runtime cases remain recorded, but must not be
used as native Alpine 2.1.6 acceptance or proof of a dependency regression.

The approved exact patch's matching binary wheel was obtained from fresh
[PyPI 2.1.6 metadata](https://pypi.org/pypi/SQLAlchemy/2.1.6/json):

- `sqlalchemy-2.1.6-cp315-cp315-musllinux_1_2_x86_64.whl`;
- non-yanked, 4597401 bytes;
- SHA-256 `c390f76f2fe408aa1a3121f3ca3d5c15698e14d913197417355fe3dc016f787d`.

No other package is downloaded or installed for this correction. There is no
global installation, image build, full restore, retained-data operation or
source pin update. Both prepared versions contain eight musl native modules.

An initial equivalent-venv baseline copied its actual musl extensions into
`/work`, whose tmpfs is noexec. Import failed with `Operation not permitted`
before PostgreSQL or tests started. That is a harness error, not SQLAlchemy
2.1.5 test failure. The correction keeps noexec intact: verified package inputs
are bound read-only and linked into otherwise equivalent temporary venvs.
Baseline files are compared byte-for-byte to the fixed cached image; candidate
files and their exact set are compared to the hash-verified matching wheel.
No executable permission is added to tmpfs and no container guard is relaxed.

Both versions' real import probes report the selected version and
`native_enabled: true`, loading `_collections_cy.cpython-315-x86_64-linux-musl.so`
through `/work/candidate-venv/bin/python`. These are import probes, not database
or lifecycle acceptance. A refused candidate attempt below the unchanged host
RAM floor started no fixture. Docker status latency delayed a later baseline;
an early inspection before container creation reported no such object, not
proof that its subsequently admitted run had exited.

## Durable diagnostic

`scripts/diagnostics/probe_sqlalchemy_native.py` checks imported version,
distribution version, actual resolved METADATA file, package root, native
availability and loaded extension root/ABI. It rejects pure-Python fallback
instead of silently counting it as native candidate verification. Invoke it
using the selected interpreter, with `-I -B`, and pass the selected package
root and expected version explicitly. It performs no network or database work.

Independent read-only review found and prompted two corrections: binding the
actual METADATA file rather than an adjacent package path, and verifying the
unpacked bytes rather than merely rehashing the original unused wheel.
Nine offline contract tests pass initially in 0.092s and finally in 0.068s,
including wrong version, foreign
metadata/package/native code, unavailable metadata, pure-Python fallback and
wrong ABI. Mocked contract tests do not prove actual binary loading.

## Actual native runtime outcomes

The full fixed runtime selection is seven startup-overlap, thirteen execution
controller, twenty outer-registry runtime, six auth and eight uncertainty cases.
It is not split into smaller modules or given an increased timeout. The
equivalent native reference and candidate both fail that selection:

| Completed report | 2.1.5 reference | 2.1.6 candidate |
| --- | --- | --- |
| Startup overlap (7) | 7 pass, 19.460s | 7 pass, 21.182s |
| Execution controller (13) | 12 pass / 1 fail, 39.406s | 9 pass / 4 fail, 50.575s |
| Outer registry (20) | Actual 120s timeout; no completed report | Actual 120s timeout; no completed report |
| Auth (6), uncertainty (8) | Not reached | Not reached |

The reference controller fails admission/control confirmation. Its partial outer
module records 14 passed calls and one oversized-ACK failure before timeout
during the first stopped-owner preparation case. Those calls are not a completed
module or extra accepted test count. The candidate controller fails revocation's
expected SDK POST observation and three admission/control confirmations. Its
partial outer module records fourteen passed calls before timeout during the
no-cold-spawn case; its remaining assertions likewise remain unverified.

Both fixtures exit1, report `OOMKilled=false`, preserve zero cgroup cap/OOM events
and stop disposable PostgreSQL gracefully. Peak memory is 440762368 bytes for
2.1.5 and 445276160 for 2.1.6. Those container observations do not establish host
load or the sole failure cause. The completed reports contain 19 pass/1 fail
and 16 pass/4 fail respectively, not a passing 54-case selection. One sequential
run per version is insufficient to distinguish package effects from startup,
bind-mount/import costs or variable host contention. Do not label this a proven
SQLAlchemy regression, erase failed attempts or substitute older green runs.

The shared comparison copy of the diagnostic predates the new repository
METADATA-path correction; exact package-file verification and native checks run,
but these fixtures do not execute that new diagnostic branch. The nine separate
contract tests do, and the subsequent real Linux/Windows standalone controls
exercise the final diagnostic with SHA-256
`206c093631ba3a5bc927de2f3f43f543b683045c42ccb957ddee2b29a0e6d90f`.
No claim is made that the old source archive contains either
the new diagnostic or the external comparison helpers.

Relevant local log SHA-256 values (raw runtime logs remain outside Git):

- Native 2.1.5 runtime: `f23fd0a6e41cd247254ca0f463dfed8d2df687cf5b7642641cbea039aa98f709`.
- Native 2.1.6 runtime: `61abda1e5c1f1f4409e42f3efcd3e63fe807f6234f521f4618824360864aae44`.
- Shared comparison helper: `5c2e810dbb917b15ad47c5b40bcef95c9de9a0133358ca4613585f8f2ef42b2f`.
- Shared timing observer: `a98967e210c70f85e260d5baf31810f8f75d4140356a35c816a2dca6a29547fc`.
- Wrong-ABI negative control: `9201a6fcbaa3632e82f2be169e051e01c33abf031570ba43238b9c7a8c5ad1e7`.
- Correct-native Linux control: `8e42338748a7a45b367f338dadcfd34556103039c2f44da6b95273841e04bfdb`.
- Correct-native Windows control: `d0797fdefe4906cdbc07c7387ca63088cc0040af1a45cff3036c5dc81cd5d1c2`.
- Final nine contract tests: `6346434ffd5595fb2ece47637d2bf1c8055eb033b5728d829724726b54d4ea0e`.

## Correct-native policy selection

All five actual PostgreSQL modules complete on the correct native 2.1.6 input:
76 Core/ORM adapter, 40 execution registry, 98 financial claims, 52 outer
operation and 46 outer-sealer cases: **312 pass**, five completed JUnit reports,
fixture exit0/no OOM, zero cgroup cap/OOM events, peak341127168 bytes and graceful
PostgreSQL shutdown. This replaces the wrong-ABI experiment as evidence for
this specific candidate policy selection, not its failed native runtime gate.
The fixture creates an empty schema and stamps its migration revision; that
is not retained-data migration/restore acceptance. Policy log SHA-256:
`5df23d8218e1c45022445d1a42034b9a41ca88358a3f293cdc4ab3d99a22b943`.

The source archive remains
`9b944b654a77275390659f4e5d6af5421cafa3f0ec039031a09fafffacb8fd9c`
(tree `8a3345fd19e5b8390e9d2e77f111a1ddf8be2c3b`); production and existing
test bytes are unchanged. Both variants use the same frozen selection,
interpreter layout and fixed-name/time-only pytest observer. Actual production
registry children use that interpreter with isolated mode, not PYTHONPATH
package substitution. The standalone diagnostic is additional harness input,
not represented as part of the earlier frozen source tree.

The original network-disabled, nonroot, read-only, dropped-capability container,
512MiB/no-swap/one-CPU/96-pid limits, 716800KiB free-host-RAM floor and
120s per-module bound remain. No unrelated application is closed. A refused
preflight is not a test failure or a pass. Missing reports, timed-out assertions
and unexecuted selections remain unverified. Full candidate runtime,
migrations/restore, license/SBOM, HTTP, Windows timing, browser and operator
acceptance remain separate open gates; no main promotion or deployment follows.
