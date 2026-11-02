# Snapshot path-identity safety — 2026-10-20

Status: focused verification infrastructure repair, **not a passing release**.
Baseline `bc4511373cb2eac9dc3a62379b00aead7c0a4905` plus the exporter/test
changes described here. Robert's light-only restriction remains active.

## Reproduced defect and correction

Individual path validation allowed tree entries that would not retain distinct
path identity across case-insensitive or normalization-sensitive consumers.
The old helper accepted both genuine Git trees containing `README.md` and
`readme.md`, or composed/decomposed accented filenames, and emitted archives
instead of refusing the unsafe portable snapshot. No actual user file loss is
claimed: these were tiny synthetic repositories, without colliding checkouts.

The minimized checks cover six collision pairs in both orders, plus a valid
shared-directory/Unicode control. Their corrected RED harness reported12 failed,
1 passed in1.00s: every collision lacked the required `SnapshotError`. The first
harness incorrectly reused tree bytes as attribute output; that harness was
corrected before this recorded RED result and before changing production code.
Two independent real-Git export cases also failed with `DID NOT RAISE`,43.87s.
Their trees/commits were built using real `mktree`/`commit-tree` in fixture-owned
repositories, not by faking Git or creating conflicting host files.

The exporter now compares every file and directory prefix using NFC plus
Unicode `casefold`, rejecting different original spellings sharing that key,
file/directory ambiguity, and exact duplicate file entries. It never changes
committed names, bytes, modes or a user's repository/configuration. Failure
occurs before emitting source/metadata archives or a success manifest; the
existing bounded `failure.json` receipt remains. This conservative policy can
reject names that some specific filesystems distinguish, deliberately avoiding
an unqualified portability claim. Normal distinct Unicode paths remain valid.

## Terminal checks actually performed

Native Python3.15.0; pytest9.1.1 pure dependencies from an existing local
environment, automatic plugins disabled, `--noconftest -p no:cacheprovider -B`.
This is not the complete locked backend dependency environment. Real Git was
isolated2.56.0.windows.2; official latest-release metadata still identified
that stable/non-prerelease version during this increment. No package installed.

```powershell
python -B -m pytest --noconftest -p no:cacheprovider changepreneurship-backend/tests/test_verification_snapshot_export.py -k 'collisions or collision_guard or nonportable or nul or nondevice' -q --tb=short
python -B -m pytest --noconftest -p no:cacheprovider changepreneurship-backend/tests/test_verification_snapshot_export.py -k 'real_git_export_rejects_colliding or (real_snapshot_preserves and True)' -q --tb=short
```

- Pure path/tree-guard selection: **46 passed,18 deselected**,4.42s.
- Real Git selection: **3 passed,61 deselected**,20.18s: both original collision
  reproductions now refuse export, while the existing valid source/metadata,
  exact-byte/index/ignore consumer case still passes. Source fixture HEAD and
  absence of conflicting checkout files are asserted after rejection.
- Read-only `_tree_entries` against the actual baseline commit accepted all
  **1,817 regular files**, with real Git attribute checks. No source archive,
  full project export or application test was performed by that check.

These are explicit small selections from the expanded64-case exporter module,
not a fresh full module/backend/Linux run. No assertion or subprocess deadline
was weakened; no skip was added. Raw reports remain outside Git. SHA-256:

| Artifact | SHA-256 |
| --- | --- |
| Corrected unit RED | `80bc5e9df6d5b6f272582db2fb35586785094c74b4707846cbb08fa5dd41488e` |
| Real Git RED | `53227d530c3150cfb85fd57791cb9b42b8fe2dee5b093391e8c603c9f8089f61` |
| Unit GREEN | `bbede5f92b9de476605a7dd89d1b167d5fd4dcd0f1be6657d16ff14607f7e7da` |
| Real Git GREEN | `d317588a6043e963a4675be96915ffd6d799bcb581230266958435de2095032d` |
| Real Git JUnit | `aae90329cb25d09a6305e5d778f1a28e0d8e0e85f64f5820dfc12fd9dc4d30ec` |

Tested working-file SHA-256: exporter
`af0f04592baf8f0c623e531d713acac2eb5b5cc228c02e5c7017ffa58d3898c3`;
test module `39df3ca5925419f8e41add8a169370e5aaa32deb45e55364b1ff3678f544571b`.
These hashes describe native file bytes, not an LF/Linux source manifest.

## Limits and remaining work

No container, build, database, provider, payment, browser, full dependency
installation or full-repository export ran. There is no evidence here of
actual extraction loss or that the current project had colliding filenames.
The earlier Linux broad6475/6 and PostgreSQL144/2 results remain red; the
Linux UID/Git/Compose preflight and unchanged timing reproductions still need
their resource-appropriate gate. Hard AI-operation deadlines and all remaining
product/runtime/security/browser/operator acceptance remain open. Main and
inspection refs are not promoted by this fix; version automation stays paused.

Primary references: [Python normalization](https://docs.python.org/3.15/library/unicodedata.html#unicodedata.normalize),
[Python case folding](https://docs.python.org/3.15/library/stdtypes.html#str.casefold),
[Git stable release](https://github.com/git-for-windows/git/releases/tag/v2.56.0.windows.2).
