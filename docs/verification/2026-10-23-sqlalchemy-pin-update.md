# SQLAlchemy candidate pin update — 2026-10-23

Status: coordinated source dependency update to 2.1.6, not production
acceptance, a canonical shipping build or promotion approval. The recovered
17-message / 44-component / 13-foundation scope remains in force.

## Actual dependency change

The [official changelog](https://docs.sqlalchemy.org/en/21/changelog/changelog_21.html#change-2.1.6)
identifies 2.1.6 as released on 21 October; the listed 2.1.7 has no release date.
Version-specific [PyPI metadata](https://pypi.org/pypi/SQLAlchemy/2.1.6/json)
was rechecked: all 72 listed artifacts are unyanked, Python requirement is
`>=3.11`, and the sole unconditional dependency is `typing-extensions>=4.6.0`,
covered by the existing 4.16.0 pin. Optional extras were not enabled.

Requirements and both existing constraint files now pin 2.1.6, and the existing
installed-runtime/lock regression expects that same exact version. These are
version constraints, deliberately not hash-locked requirements. No ad-hoc
`--hash` line, dependency-range widening or compatibility fallback was added.
No application behavior, migration or frontend code changes in this increment.
The `py312` filename is retained for compatibility; testing its pin parity on
Python 3.15.1 does not establish Python 3.12 runtime acceptance.

The official matching musllinux wheel SHA-256 remains
`c390f76f2fe408aa1a3121f3ca3d5c15698e14d913197417355fe3dc016f787d`.
Its extracted metadata declares MIT, and the actual retained LICENSE contains
the MIT terms (SHA-256
`e862bb5b904fb5513c3e14288d7a25a12eb0ecc7847a0a965d310e9a955e7cb9`).
The existing policy already permits MIT; no exception or policy relaxation was
needed. This is not legal certification or a regenerated SBOM/notice verdict.
PyPI currently lists zero vulnerability records for this release; this single
metadata lookup is not the strict full-manifest vulnerability audit.

## Actual RED and GREEN on native 2.1.6

The preceding [native runtime](2026-10-23-sqlalchemy-bytecode-layout.md) and
[full migration profile](2026-10-23-sqlalchemy-failure-observability.md)
results justified preparing this coordinated candidate update. Those trials
used an earlier source snapshot plus an explicit isolated candidate override;
they are not relabeled as a build or full suite of the revised manifest.

An initial metadata invocation inadvertently selected the historical external
timing plugin, whose PostgreSQL-only assertion aborted pytest before any case
ran (exit 3/no OOM). This is a retained harness failure, not the intended RED
regression. An explicit read-only bind selects the current reviewed observer;
no test assertion or application code was weakened.

The existing `test_python_dependency_lock.py` is then run by actual pytest
9.1.1 on Python 3.15.1 with all eight native 2.1.6 modules attested. After the
expectation is updated but before the three dependency pins change, the whole
24-case module completes with 23 passes and one failure: `sqlalchemy==2.1.6`
is absent from the old constraints. Terminal exit 1/no OOM, no errors/skips.
After updating those three pins, the identical command/helper completes
24 passes, zero failures/errors/skips, in 1.97s; exit 0/no OOM, zero cap events,
peak 123457536 bytes. Host readback verifies both completed JUnit reports and
terminal states; bound source/helper hashes match before/after each run.

This is the complete dependency-metadata module, not the complete backend
suite: `--noconftest` deliberately avoids application/database initialization,
and no application fixtures are needed by this module. Plugin auto-discovery
and cache writes are disabled. The fixed cached image remains
`sha256:619c003c5341b5b523f511de059a7f64be47afb9be40e4bfa6754ae976b3cf71`.
The existing verified source/native/checked-bytecode layout is used without
installing any dependency. The venv inherits the cached environment; this is
not a fresh resolver, wheelhouse or Dockerfile runtime installation.

One 256 MiB/no-extra-swap fixture at a time, one CPU/64 pids, no network,
read-only/nonroot execution, dropped capabilities, no-new-privileges, noexec
temporary mounts and a 60-second PID1 lifetime bound are retained. No PG/Redis
service, external provider, customer data or paid action was used.

## Input identities and retained evidence

Canonical LF SHA-256 values for the changed backend files:

| Input | SHA-256 |
| --- | --- |
| `requirements.txt` | `b3b22af265933f5fa83157e63f5e0fe504f7c5a5ecf3b3648d265e270192f000` |
| `constraints-py315.txt` | `3e3409108644241b7a16de1cdad48024c7420e4da950ceeb9a7c9a1544e5b769` |
| `constraints-py312.txt` | `257110fca02e9a10fc31b70acb0b2c62bfeade6739a35f8b8795614bb054a09c` |
| `tests/test_python_dependency_lock.py` | `60bcfe5a236062e52486b7dad03b26bad016ee79f9843e61789cec305e930761` |

The Windows requirements working copy uses CRLF, raw SHA-256
`718171be829ba35756dd1113cdd25c30f9ddc355aae32874120ef95f60a67297`.
Other three inputs have identical raw/LF hashes. These identify this source
increment; they do not identify a completed release artifact chain.

Raw logs/reports remain outside Git. SHA-256 values:

- Initial plugin/internal failure: `5dfae048b5b41341241bdcc352bd00b9063e6bce080f4e4637f8890299c3680f`.
- Intended lock RED log: `2ba1708b00ddfa09f80cca2b259671a09cac19897f011ec2ec5559ea92cd7181`.
- Intended RED JUnit: `e8cb74b5e026e7481f24843680f9474eb03c95c9d1d15f1980a11fae253f4116`.
- Final GREEN log: `a80812f2223e634ef1932ea2630b3742355a709181204c666eac088e4e5fe2af`.
- Final GREEN JUnit: `72d60d34b7e03aad468c6db2b600c0325723d7085defb6e3d49e42393ff204bf`.
- Dedicated metadata runner: `626641587a2e489945b583178214bd741eb5d9f622a1d94a45eea329fde10a64`.
- Observer used by intended RED/GREEN: `332fe27ad4a856cbd28999f615c6b7f612b9cf64a2c2d7d5ddca5567df306c42`.

## Remaining release gate

The actual new-manifest canonical Alpine wheelhouse/runtime build,
`pip check`, strict vulnerability audit, matching-image SBOM/license/notice
regeneration and complete regression/restore matrix remain required. Existing
old-manifest artifact checks cannot be reused. Hosted CI, Windows/browser,
live provider/payment, account/resource-hub, plan/workbook and operator
acceptance remain separately unproven. Earlier warmup/OOM evidence is retained.

The source review also found compliance's Node arguments still at 26.12.0;
the portable 26.12.1 tool does not update shipping-image provenance. This is
another open currency item, not silently fixed by this SQLAlchemy change.

Robert was asked separately about expanding light-only work to the canonical
backend build; no such build is started in this increment. Preflight reports
2189549568 free bytes on C:, insufficient comfortable headroom for that build.
No uncertain data/cache deletion, global install, deployment, permissions,
retained-volume mutation, main/inspection promotion or automation activation.
