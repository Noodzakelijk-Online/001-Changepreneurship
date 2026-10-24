# Exact backend matrix — 2026-10-20

Status: **RED; not production acceptance or permission to promote main.**
Both the PostgreSQL matrix and separate broad suite finished with failures.
Robert subsequently chose to continue with **light checks only** while host
RAM is constrained. No new heavy build, scan or reproduction was started.
The existing daily version heartbeat remains **PAUSED**.

## Frozen inputs and scope

The tested backend source is commit
`98104d2738c7a6bce216c50a69e8e7f256970c4f`, not the later nginx/ClamAV
configuration checkpoint `c2ff0ad4b0612598bb34cb05dbae95ebf3907e51`.

The actual LF archive has SHA256
`ddf0c1b9c77223499fafc642e2a7690f43cb488ddcbc3bec1557fa4d4e3a0406`.
The verification image is
`sha256:b6d10bbccf83ca228ead9db1c75b961b2bf8fcd7e2fccc298e6f5fb0c97fc0ff`.
Actual runtime: Python 3.15.0, SQLAlchemy 2.1.5 with psycopg 3.3.6 selected
by the bare `postgresql://` URL, server 16.14 and PostgreSQL client tools 16.15.
The complete source manifest stayed
`6bcda188a1d2cc2047f922c6c7838b8f8622b70f84d1c2d0756fb6c76f9348eb`
before and after. Runtime, test and constraint inputs also still matched the
image's `/deps` files byte-for-byte.

Source ran as UID1000 from root-owned, non-writable Linux tmpfs. Runners had
read-only roots, no host credentials, no published ports, and only the isolated
synthetic PostgreSQL network namespace. No real database or old named volume
was opened. The earlier CRLF export and abandoned incomplete PostgreSQL run
remain diagnostic artifacts, not interchangeable acceptance evidence.

## Complete PostgreSQL selection

The native result was **144 passed, 2 failed, 0 errors, 0 skips**, with 617
warnings, in 1438.79 seconds. The runner exited **1**, OOM false, at
2026-10-20 14:20:15 UTC. No modules, supported revisions or failing tests were
dropped to obtain this result.

All **35 supported migration revisions** passed their full downgrade/guarded
upgrade loop; that one case took 860.815 seconds. Exact billing, append-only
records, concurrency, consent, retention and legal-hold selections remained
in the matrix.

The two failures require separate controlled diagnosis:

- `test_postgres_ai_account_deletion_before_final_boundary_skips_provider`
  expected HTTP401 but received503; native case duration 18.384 seconds.
  The route's captured log records `error_type=AssertionError` without its
  traceback. The injected test boundary can raise this type if its ten-second
  hold expires, but the old log does not identify that assertion's origin.
  Hold expiry is a hypothesis, not a proven diagnosis or evidence that
  account-deletion behavior is correct or an application defect is absent.
- `test_postgres_phase_assumption_dedup_waits_and_stays_venture_scoped[phase4]`
  did not reach its observed lock event within ten seconds; native case
  duration 30.582 seconds. The first future's result/exception and lock-event
  locals were not in the failure report. Do not invent a handler result or
  dismiss the failure as load without reproducing it.

Neither timeout was increased. Production deadlines, lock order, privacy
boundaries and assertions were not weakened. High memory/I/O pressure was
observed, but timing alone does not settle the two cases.

Native JUnit SHA256:
`d1a62f2a07ac06e50120c9b92245de9a862e847b72182460cc86ec626631af0a`.
Native log SHA256:
`68ecee6970f08dafd74ef0d6e2da43f54c76128b8ecc1e8e6532d918aeb8bafa`.

## Independent logical restore result

The following stage ran despite the red native matrix and passed. A guarded
live logical stream restored and checked **106 tables, 103 sequences and
43 rows**, including Unicode/relationship/sequence sentinels and the
`automation_job_update_sequence` migration head. The disposable target was
dropped; an independent query confirmed zero remaining targets.

The receipt explicitly says `ownership_and_acl_verified: false` and
`retained_artifact_verified: false`. It is a same-disposable-cluster logical
drill, **not** PostgreSQL18 migration, retained-backup, production-ACL,
portable-archive, cross-cluster or operator recovery acceptance.

Dump-stream SHA256:
`91e515e6a4e7ad99f4af6182985d6e9deaf8a90ec7acde791f4e62d6be74453b`.
Restore-log SHA256:
`d1498b57594001520bbd17a173f38dbd9bbf545614ff240b14cc794b42a1fc11`.
Source-after validation completed successfully at 14:19:56 UTC.

After verifying zero other clients, no live namespace consumers and no mounted
real volumes, the own disposable PostgreSQL server was stopped gracefully at
14:24:40 UTC (exit0, OOM false, no forced kill). Its temporary in-memory fixture
state cleared and is reproducible from the preserved source. No container,
image, source, report, real database or backup file was deleted. The still-live
broad run was not affected.

## Canonical runtime build

The final LF Dockerfile runtime build completed successfully, independently of
the test results. Its local linux/amd64 image is
`sha256:24dced7787443cbd94790503f651a2d754f589e68d410fedc10ae8046385a256`,
configured for `appuser`. Platform manifest:
`sha256:7426558cfcfa3755dfbdda0f8626045d87039e3743efc45b2e4fb1e6ac888f1a`;
config digest:
`sha256:41c655180af43a998277c186da70f29e2300e2a739ab70f2f8529a74a3a2be8a`.
The build-log SHA256 is
`fd8578ebf191b67f5cf701fbf795c07ef9021dbf83ff71d43186db75fab7bfed`.

A fresh worker/health/proxy/cold-start probe of **this final image** has not
run. Earlier successful Gunicorn probes of predecessor images are retained
separately and do not transfer automatically to it. Neither build success nor
`appuser` metadata is full runtime or vulnerability acceptance.

## Separate broad run and next gate

The native broad result is **6475 passed, 6 failed, 0 errors, 0 skips**, plus
**42 passed subtests**, with 180049 warnings in 2936.66 seconds. JUnit includes
the additional subtests in its 6523-case total. The runner exited **1**, OOM
false, at 14:40:28 UTC; it was not interrupted or restarted. The before/after
source manifests are byte-identical and the runner reports `SOURCE_AFTER=PASS`.

The terminal tracebacks identify these separate failure classes:

- Three Compose-resolution cases returned **125**, not a timeout. Docker
  reported permission denied reading `/root/.docker/config.json`, then
  `unknown shorthand flag: 'f' in -f`. The installed Compose plugin was not
  usable in those child-process environments. A later independent invocation
  of the same helper succeeded; that does not retroactively pass these cases.
  Fix the isolated runner's private HOME/config/plugin discovery before the
  next exact-source gate; do not mount host Docker credentials or its socket.
- Two real Git-context assertions returned **128**, explicitly `not a git
  repository`. The frozen archive has no `.git`; these tests require genuine
  tracked/ignored Git state. Do not skip the tests or fake Git results.
- The SMTP round-trip case took **5.124 seconds** and returned
  `SMTP_DELIVERY_TIMEOUT` with `data_started=false`, rather than the fixture's
  expected `SMTP_DELIVERY_FAILED` and `data_started=true`. The test uses a
  five-second spawn-process budget and a tiny synthetic target, not a live
  SMTP/provider connection. A controlled unchanged-code reproduction remains
  necessary; host pressure alone does not prove the application is correct.

Native broad JUnit SHA256:
`10474e706bb81f66e70187d721756712b00091c6eafb12a1dc1ea876bd4a493f`.
Native broad log SHA256:
`2bf9244f06c0f849af36a10b5ca817e74320c0a8b50f3cfbc6c86e7c29349609`.
Both raw source-manifest files have SHA256
`0311775a4ee2112a2430c9f661060f8b85b918e96168a221f669a2e6f245432d`;
their content describes the same logical source manifest recorded above.

## Lightweight verification infrastructure

The later [timeout-cleanup increment](2026-10-20-container-timeout-cleanup.md)
resolves the unchecked cleanup-result limitation below with independently
inspected terminal state and durable primary-error receipts. Its new 107-test
native result is separate from this historical 83-test checkpoint and does
not replace the remaining real image/application gates.

The new [offline container-evidence workflow](../OFFLINE_CONTAINER_VERIFICATION.md)
has **83 passing native synthetic tests**, zero failures/errors/skips, in
13.22 seconds (JUnit 13.154 seconds), with 88% statement coverage. Python was
3.12.14. Its real read-only planner derived all 17 canonical roles, including
five builds and twelve upstream images. The tests cover malformed/stale/mixed
evidence, image/source identity, strict findings, bounded command generation,
failed attempts and non-overwrite behavior; no real scanner was invoked.

Independent review corrected an actual Docker index/config-ID mismatch and
fresh execution inheriting prior passing output. Known operational limits
remain documented: supported archive format, trusted local receipts rather
than signed attestations, complete local Git objects/environment, unchecked
timeout-stop success, and unproven real scanner memory allowance. The complete
new real-run adapter/full-inventory image gate has **not** been validated.

Native helper JUnit SHA256:
`a5c82f9dbd5e6aa89d49ade9aaccc6471c3297f585c55c424874069a1b7b45b4`.
Helper run-log SHA256:
`51c07e764e232ed4cabd5be18b4f40c37dfb2f39e3aea610de1a39e62ae25656`.

The separate [Git snapshot exporter](../VERIFICATION_SNAPSHOTS.md) supplies
real sanitized index/commit context and byte-exact source instead of a fake
Git executable or a host `.git` copy. Its focused proof and unverified Linux/
full-repository boundaries are recorded there. Neither helper passes any
of the six failed broad cases or the two failed PostgreSQL cases by itself.

Its final native selection passed **49 tests**, zero failures/errors/skips,
in 14.44 seconds. A genuine new regression first failed against the original
helper: an XDG global attributes file was still loaded despite disabling global
Git config, incorrectly affecting the export. A process-only attributes-file
override fixed it without changing host settings or embedding Windows `NUL`
into portable Linux metadata. Final JUnit SHA256:
`73f376848fa25eadb231a7a5b366562a22f1476b1e877a10269b0e20244907c4`.
Final run-log SHA256:
`f42f299e9ede918bf2f38a1f062e0672910cf7b2da8e0cc35a57e7b1ed854748`.

Python 3.15 parsed both helper scripts and both test modules successfully
(syntax only: no module imports or functional tests). Native Git used in this
increment is 2.53.0.windows.2, not the official stable 2.56.0.windows.2 release
identified in the exporter record. No system installation was changed under
the light-only constraint; toolchain freshness is not declared complete.

## Remaining gate

The later [native context/CLI check](2026-10-20-native-context-and-current-cli.md)
passes the five context cases and four SMTP result cases in separate native
checks, and verifies the exporter with current isolated Git/Compose. It is not
the locked Python3.15/Linux run; this frozen matrix remains red.

Next work is to provide genuine exact-commit Git metadata for future snapshots,
correct the runner's Compose discovery, and then reproduce the failed cases
without changing their code or acceptance criteria when heavier verification
is appropriate again. Full browser/queue gates, all 17 image scans and new
SBOM/notices/license evidence remain required. No main merge, deployment,
provider/payment call, permission change or recurring job is authorized by
these partial results.

Raw reports and the full local `RUN.md` stay outside Git. No private payloads,
database archives, credentials or host-specific source paths are published
in this checkpoint.
