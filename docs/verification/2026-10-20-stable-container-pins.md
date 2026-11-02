# Stable container pins — 2026-10-20

This follow-up changes container selection, not production acceptance. It
follows backend checkpoint `98104d2738c7a6bce216c50a69e8e7f256970c4f`.
The full backend and PostgreSQL runs already in progress retain that frozen
source and are not relabelled as tests of these later configuration changes.
No deployment, database-volume migration, main promotion or cleanup occurred.

## Reviewed selections

The [nginx download page](https://nginx.org/en/download.html) distinguishes
**1.31.7 mainline** from **1.30.6 stable**. The previous `1.31-alpine-slim`
selection did not meet the requested stable-channel policy. The frontend now
uses the exact release and Alpine series advertised by the
[official image](https://hub.docker.com/_/nginx):

```text
nginx:1.30.6-alpine3.24-slim@sha256:3028fc1419f99b95c1c69f844bbaf49dc1b881750c51b497fc721ac4f02a14e6
```

The Docker Hub exact-tag response reported that multi-platform index, updated
2026-10-15, and linux/amd64 child manifest
`sha256:cc93106876eedec3e662e46adb019cd1d2cfae7ccdeb7eb411eeb932d90e9701`.
The exact reference was pulled successfully. A read-only, non-root,
network-none, capability-free version probe exited **0**, OOM false, reporting
`nginx/1.30.6` and Alpine **3.24.2**. This checks the base binary, not the
rebuilt application, proxy behavior or vulnerability status. The probe's
additional `apk info` attempted index lookups, which the disabled network
blocked; that output is not accepted as an exact package-version inventory.
The existing exact Alpine security-package pins and application configuration
were not weakened.

The [ClamAV download page](https://www.clamav.net/downloads) identifies
**1.5.4 latest** and **1.4.6 LTS** separately; the
[release announcement](https://blog.clamav.net/2026/08/clamav-154-and-146-security-patch.html)
documents the release. Compose now selects the newest stable series rather
than merely refreshing the old `1.4` digest:

```text
clamav/clamav:1.5.4-debian13-slim@sha256:d7ede3cefeaf3b8a72ebcdee849d13f504bbca3f3b3cfade5bc7b6ee06a4f62c
```

Official Docker Hub metadata and registry manifests independently agreed on
that index, updated 2026-10-19. The linux/amd64 child is
`sha256:bd1a3d9f7d90b1c1e2703b1e1e86354102e0be296899a3c941374a597f745e6c`.
Its seven compressed layers total 192,507,980 bytes. The exact 3,919-byte config
matched its registry digest; metadata alone is not proof of binary execution.
The existing `clamav_data` volume and scanner/worker readiness dependencies
remain unchanged. No old signature database was mounted or modified.

## Source-contract verification and limits

The nginx deployment assertion now requires the exact reviewed release,
Alpine series and index. Before changing the Dockerfile it failed as expected:
**1 failed**, 18.38 seconds. The existing ClamAV assertion likewise requires
its exact new release and index, rather than accepting an old-series prefix.

The subsequent native deployment/supply-chain selection produced **40 passed,
1 failed**, with no skips, in 90.48 seconds on the older Python **3.12.14**
verification environment. Both changed image assertions passed. The failure
was the unchanged reminder-worker production-environment import subprocess
exceeding its existing **60-second** limit. The limit was not increased and
the failed run is retained; it is not a fully passing configuration gate.
Its JUnit SHA256 is
`1ce4b72367ab18ed6c19b9750b1b45773d8bd5f509ed3b466b80d272693603c5`.

The compliance inventory's exact expected image references were updated too;
its complete source-contract module then passed **13 tests**, zero failures
or skips, in 1.45 seconds in that same native environment. It still requires
all 17 roles and distinguishes the two frontend builds and two Node bases.
JUnit SHA256:
`f2b648c88d52f24836b286fde6f42b3e1d76db2284a15c8880fb1079143e3d4f`.
The license-review instructions were corrected from four to five built roles.
None of these source contracts executes image scans or accepts licenses.

A separate intended ClamAV metadata/config-test command was rejected before
process creation with `blocked by policy`. It was not retried through another
execution route. Its prepared red/green snapshots are **unexecuted inputs**,
not test results. The root-owned native run above had already started before
that rejection and is independent evidence.

The frozen Python 3.15 broad suite is still running and has reported failures;
it is not green. Its archive has no `.git`, while two deployment assertions
explicitly require tracked/ignored Git state. Three Compose-related failures
and one SMTP child-process failure also require their terminal tracebacks.
An independent invocation of the exact frozen Compose-resolution helper
succeeded afterwards with the same installed Docker Compose 5.1.4. This does
not erase the failed test invocations or establish their cause. Host memory
and Linux I/O/memory-pressure observations were recorded; no application
regression is dismissed solely on that basis.

## Remaining acceptance

- Rebuild and exercise the complete nginx application images, including E2E
  mode, actual configuration, proxy, health and non-root startup behavior.
- Execute ClamAV's binary and actual PING/INSTREAM/upload rejection behavior.
  A tiny synthetic signature database would prove protocol behavior only,
  not current official threat signatures. Official database freshness and
  updates remain separate requirements. Follow the
  [upstream Docker guidance](https://docs.clamav.net/manual/Installing/Docker.html)
  when scheduling memory/signature downloads; do not reuse old volumes.
- Regenerate the canonical inventory after the final source checkpoint and
  obtain new image SBOMs and vulnerability evidence for **all 17 required
  roles** (five built, twelve source). Two application-image CRITICAL scans
  alone do not satisfy the full HIGH/CRITICAL release procedure.
- Regenerate application notices and version-scoped license evidence against
  the refreshed installed dependency graph. Historical exceptions and an old
  SBOM are not acceptance of new artifacts.
- Complete the current backend/PostgreSQL gates and independently resolve
  every failure, including harness context failures. Preserve failed reports.

The existing daily version heartbeat remains **PAUSED**, by Robert's explicit
choice. No replacement recurring job was created and no ongoing automatic
maintenance is claimed.
