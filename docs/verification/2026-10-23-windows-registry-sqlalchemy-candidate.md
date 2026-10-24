# Windows registry ownership and SQLAlchemy candidate — 2026-10-23

Correction: the Linux experiment below used a **manylinux/glibc wheel in an
Alpine/musl fixture**, without asserting that native extensions actually loaded.
Its 332 completed cases are retained as historical execution observations, not
native Alpine candidate verification or evidence clearing the upgrade. See the
[native-fidelity follow-up](2026-10-23-sqlalchemy-native-fidelity.md). The Windows
wheel/native observations below are a separate platform experiment.

Status: bounded platform evidence and an isolated dependency experiment, not
production acceptance or a dependency upgrade. Production code and dependency
pins remain those of `f640657b29f0fe1a6f7d7aafb02bb973e3dc077c`.
The full recovered product assignment and release gates remain active.

## Actual Windows controls

The existing native SDK diagnostic runs the real Groq 1.7.0/HTTPX 0.28.1 stack
on Python 3.15.1, using synthetic data and loopback transport only:

```text
python -I -B scripts/diagnostics/probe_ai_native_runtime.py
python -I -B scripts/diagnostics/probe_insights_preparation_protocol.py
python -I -B scripts/diagnostics/probe_ai_registry_protocol.py
```

The first full native run is 18 pass/2 fail in 31.990s. Success and live-stop
both fail before their target POST with `UNKNOWN/DEADLINE`, at 3.010s/3.015s.
Cleanup assertions pass. These are not successful result/stop assertions and
the initial failures are not discarded. A first repetition preflight refuses
714520KiB free host RAM, below the unchanged 716800KiB floor; no test starts.
After RAM recovers, the unchanged 20-case selection passes in 31.711s. Neither
the fluctuating memory observation nor that repeat establishes the sole cause
or reliable cold-start timing. No user application is closed or limit raised.

The 12 existing preparation protocol tests pass in 2.659s, including malformed
frames, concurrent preparation, bounded idle cleanup and sticky Job-close
uncertainty. These use the fixed protocol worker, not real database operations.

## New exact Job-ownership diagnostic

Four new controls exercise the genuine production `RegistryChannel` with a
fixed synthetic idle registry worker, without Core, ORM, a database, account,
execution claim or SDK. They prove the following exercised paths:

- [IsProcessInJob](https://learn.microsoft.com/en-us/windows/win32/api/jobapi/nf-jobapi-isprocessinjob)
  checks the original retained child handle against its exact
  owner Job before either bootstrap or configuration is written. Checking any
  ambient Job would not establish this ownership.
- The original [native assignment method](https://learn.microsoft.com/en-us/windows/win32/api/jobapi2/nf-jobapi2-assignprocesstojobobject)
  is called with a temporarily NULL
  test Job handle. Its nonzero native error is observed, the real owned Job
  handle is restored for cleanup, and no frame is sent.
- A real Job close followed by an injected lost acknowledgement remains
  unconfirmed, including on a second close. The test disposes its own remaining
  pipe handles without changing the uncertain result.
- Killing the actual channel supervisor terminates the original registry,
  observed through an identity-stable native handle. The worker ignores stdin
  EOF and has a bounded 30s natural exit; the test requires total elapsed <15s
  from before supervisor spawn, so cooperative EOF or natural expiry cannot
  explain a passing result. Negative survivors are explicitly reaped through
  their retained observer handle.

All four pass in 0.975s on Windows. The diagnostic-only counterexample:

```text
python -I -B scripts/diagnostics/probe_ai_registry_protocol.py --unassigned-job-control
```

intentionally bypasses assignment and must fail. It does: 2 failures in 2.814s,
for unassigned membership before bootstrap and original child surviving the
supervisor hardkill. These RED controls are evidence of test sensitivity, not
production mutations or passing tests. No production bypass setting exists.

Independent read-only review corrected two initial evidence weaknesses before
the runs: mocked assignment refusal became a real native API refusal; an
elapsed bound excluded the synthetic worker's natural exit. Final source
review reports no concrete must-fix. This is not full Windows DB/HTTP acceptance.
The native and protocol selections total 36 final Windows passes; the initial
two SDK deadline failures and expected negative controls remain separate.

## Isolated SQLAlchemy 2.1.6 experiment

The [official stable download page](https://www.sqlalchemy.org/download.html)
and [2.1 changelog](https://docs.sqlalchemy.org/en/21/changelog/changelog_21.html#change-2.1.6)
identify 2.1.6, released 21 October 2026. Context7 was consulted, but did not
resolve the exact release; direct primary release records supplied that fact.
The unversioned development entry for 2.1.7 has no release date and is not
treated as a stable release.

Robert approved only an isolated binary-wheel patch experiment. The two
CPython 3.15 wheels were fetched from the PyPI-published HTTPS artifact URLs,
with size and SHA-256 checked against fresh release metadata, not merely
locally calculated. Both are non-yanked:

- Windows x86-64, 2439956 bytes:
  `f1e78019147ff7e08afaffb88fc3a0aa795171b147eacfc7ff873ce7a0d37dff`.
- Manylinux x86-64, 4635165 bytes:
  `d6e1a9ae71366164800942c477e663b31f3accef55d2e039cb7919fdb54b0086`.

The Windows wheel imports with its native extensions and passes in-memory
bound-scalar and expanding-parameter collision checks. An initial smoke-helper
import used the wrong private module name; correcting it to the actual wheel's
`_has_cython` module fixes that harness error. This is not a SQLAlchemy defect
or Windows PostgreSQL/registry acceptance.

The Linux candidate uses a fresh temporary venv inheriting the fixed cached
image's dependencies. Only the verified SQLAlchemy wheel is added. Actual
imports and package metadata must both report 2.1.6 from that venv. All `-I`
worker subprocesses inherit its interpreter, so the candidate is not just a
parent-process `PYTHONPATH` override. Original dependency input bytes remain
checked against the baseline cache; the sole controlled override from 2.1.5 to
2.1.6 is explicitly reported, not represented as a complete matching-manifest
release. No full restore, build, global installation or source pin change.

Frozen source tree: `8a3345fd19e5b8390e9d2e77f111a1ddf8be2c3b`.
Archive SHA-256:
`9b944b654a77275390659f4e5d6af5421cafa3f0ec039031a09fafffacb8fd9c`.
It adds only the new protocol diagnostic/fixture to the previous source;
production and existing native test bytes remain unchanged.

The candidate passes all 312 actual PG policy cases (76 adapter, 40 execution
registry, 98 financial claims, 52 outer operation, 46 outer sealer). Fixture
exit0, clean PG shutdown, peak374382592 bytes, no cap/OOM events. This is the
same selected behavior suite, not a frozen-manifest release on 2.1.6.

The candidate's native selection is incomplete/RED: 7 startup-overlap and 13
execution-controller cases pass with completed JUnit reports. The following
20-case outer-registry module reaches 18 PASSED markers, then its actual
120-second subprocess limit expires at the primary-exit wrong-role case. No
completed JUnit report exists for that module; those markers are not counted
as a passed module. The last two target assertions, subsequent six scalar-auth
and eight uncertainty cases remain unverified in this run. The fixture exits1
with `OOMKilled=false` and stops disposable PG cleanly. Memory-event/peak
metrics are absent because the timeout bypassed that reporting section; no
zero-cap-event claim is inferred for this failed fixture.

This is 332 completed candidate PG/native passes (312+20), not a complete
passing native gate or a proven SQLAlchemy regression. Candidate venv layout,
startup/host timing and the new release have not been isolated against an
equivalent 2.1.5 venv control. Do not replace the module with smaller selections
or extend its limit to declare the original gate passed. The next diagnostic
should compare equivalent interpreter layouts within the original limits.

Original 512MiB/one CPU/96-pid, RAM floor, statement/lock and per-node deadlines
stay unchanged; no paid provider, retained database or public ingress is used.

## Remaining acceptance

The repository still pins SQLAlchemy 2.1.5. An isolated candidate experiment
does not update manifests, regenerate a complete frozen environment or clear
licensing/SBOM, migration/restore or full HTTP acceptance on 2.1.6. Windows
cold-start reliability, complete Windows database/HTTP lifecycle, frontend
build/types/lint/browser, live provider/payment and operator acceptance remain
open. The verification skill's unexecuted build/type/lint/coverage phases are
not marked passed; no overall READY verdict is inferred. Main/inspection,
deployment and the paused maintenance heartbeat remain unchanged.
