# Full-inventory offline container evidence

Status: implemented planner/verifier and an **unvalidated real-run adapter**.
The unit tests use tiny synthetic archives and reports, not real image scans.
This document does not establish a passing release gate. Existing Docker Scout
reports remain historical evidence for their recorded targets and dates; they
are not converted into a current 17-image result.

## Scope and authority

`scripts/generate_compliance_artifacts.py` remains the authoritative inventory.
The new `scripts/verify_container_evidence.py` imports that generator, checks
its inputs against the requested committed Git blobs, and requires all **17**
roles. The current inventory has twelve built images and five digest-pinned
source images. The Alpine frontend and glibc Playwright Node stages each need
their own build receipt, scan and SBOM. The Python stage has the same requirement.
The verifier also supports earlier
revisions that used pinned Node, Python, ClamAV, PostgreSQL, Caddy or Redis Insight
source images. The inventory includes
development, E2E and operator services.

Redis Insight uses an encryption key to store connection credentials. Keep the
same `REDISINSIGHT_ENCRYPTION_KEY` for an existing Redis Insight data volume.
Compose derives a separate default from `ENCRYPTION_KEY` when the override is
unset. Set the override before rotating the backend key if the volume already
contains credentials encrypted with the derived default.

The built roles are `backend-python-toolchain`, `backend-runtime`, `backend-e2e-fixtures`,
`frontend-runtime`, `frontend-e2e`, `playwright-e2e`, `clamav-runtime`,
`postgres-runtime`, `caddy-runtime`, `redisinsight-runtime`, `frontend-node-toolchain`
and `playwright-node-toolchain`. Exact source references,
Dockerfiles, targets, build arguments, consumers and build argv are emitted by
the generator; do not maintain a second hand-written reference list here.

This path applies **zero HIGH or CRITICAL findings**, including unfixed ones,
without CVE exceptions, ignore files, VEX or Rego suppression. The historical
Playwright CVE-2025-3887 allowance expired on 2026-08-30 and cannot authorize
an October result. LOW, MEDIUM and UNKNOWN findings remain in the raw report.

This is a container vulnerability/SBOM gate, not license compatibility approval,
application tests, secrets scanning, legal certification or deployment approval.
Run the existing installed-dependency compliance generator separately for the
current application SPDX/CycloneDX inventories, notices and license-policy gate.
No existing workflow is silently replaced by this local tool.

## Three explicit modes

Use a complete 40-character **final** commit SHA. These examples are PowerShell;
substitute the actual SHA and outside-Git evidence location.

```powershell
$candidate = 'PUT_THE_FINAL_40_CHARACTER_COMMIT_SHA_HERE'
python scripts/verify_container_evidence.py --revision $candidate
python scripts/verify_container_evidence.py --revision $candidate --verify C:/Evidence/prepared/run01.bundle.json
```

Without `--execute`, the tool never invokes Docker or creates artifacts.
Default mode prints inventory, its deterministic fingerprint, preparation build
argv and the three scanner argv arrays per role. Verification only reads local
Git objects and supplied evidence. Missing evidence exits nonzero; a plan is
never reported as scan success.

Prerequisite: the requested commit and all tree/blob objects must already be
available in the local repository. Before using this path in a partial clone
or unusual Git environment, explicitly set `GIT_NO_LAZY_FETCH=1` and
`GIT_NO_REPLACE_OBJECTS=1` and use a fail-closed offline environment. The tool
does not itself establish hermetic Git isolation. The current complete checkout
was exercised read-only; that is not acceptance of every possible Git setup.

Only after separate resource review, preparation and authorization:

```powershell
python scripts/verify_container_evidence.py --revision $candidate --execute C:/Evidence/prepared/prepared.json --output-name run01
```

Execution performs **no build, pull, archive export, DB download, deployment,
provider call or upload**. Everything must already exist locally. It serially
runs the pinned scanner with `--pull never`, `--network none`, no published
ports, no Docker socket or credential mounts, read-only archive/database mounts,
a read-only root filesystem, dropped capabilities and no-new-privileges.
Only the evidence output directory and bounded ephemeral caches are writable.
No host environment keys are forwarded. Scanner image environments with
provider/config credential prefixes are rejected.

Scan containers are limited to 1 CPU, 1 GiB and 128 PIDs, with 512 MiB tmpfs
caches and a 21-minute process timeout per stage. The version probe uses
0.5 CPU/128 MiB, non-root, no extra swap and a 30-second timeout. Timeout
handling attempts to stop only the exact runner-owned container name. The
adapter first writes the primary timeout receipt, then records the stop command
result and independently inspects that exact container's state. Each cleanup
command has its own 30-second bound. Only exit-zero stop/inspection plus a
terminal, non-running/non-paused/non-restarting state confirms stopping.
Cleanup errors, malformed state and a still-running scanner explicitly report
`stop not confirmed; operator inspection required`. The original scan/probe
timeout remains a failure even when stopping succeeds. Exception types and
selected state fields are retained, not arbitrary daemon stderr/error paths.
If Docker is unavailable a bounded owned scanner may remain running; there is
no automatic broad cleanup, prune or remove operation. Containers, failed
outputs and logs are retained. See the [cleanup regression evidence](verification/2026-10-20-container-timeout-cleanup.md).
The full
17-image set can take substantial time. A 1 GiB scanner allowance has **not**
been demonstrated sufficient for the large Playwright image: OOM, timeout,
unsupported archives and missing output must remain failures, not exceptions.

Execution refuses less than 4 GiB free disk and existing output paths, including
dangling links. It reserves its bundle file exclusively before invoking Docker,
then updates only that owned file atomically. Review available physical/VM RAM
before invoking execution; the disk guard is not a host-memory capacity test.

## Preparation bundle and filesystem layout

Keep source exports, image archives, raw registry metadata, DBs and runtime
reports **outside Git**. All descriptor paths are forward-slash relative paths
within the directory containing `prepared.json`; no `..`, absolute paths,
symlinks/junctions or missing files are accepted. Every descriptor has exactly
`{"path":"relative/file","sha256":"64 lowercase hex characters"}`. Preserve
raw bytes when capturing registry JSON; parsing/reformatting changes its digest.

The preparation manifest has this structure (ellipsis means required records
must be populated, not a valid runnable JSON file):

```text
schema_version: 1
revision: exact final Git SHA
inventory_sha256: fingerprint from default planner output
scanner: {image: pinned image from planner, version: "0.76.0"}
source_snapshot:
  archive: descriptor for verified source.tar
  manifest: descriptor for its export manifest.json
databases:
  vuln: {database: descriptor for trivy.db, metadata: descriptor for metadata.json}
  java: {database: descriptor for trivy-java.db, metadata: descriptor for metadata.json}
images: [exactly one entry for every inventory role]
  role: canonical role
  archive: descriptor for one-image Docker29 OCI-blob save archive
  metadata: descriptor for the per-image identity/build record below
```

Create the source export with the repository's separately reviewed snapshot
exporter, not by copying a dirty checkout. The verifier independently checks the
export's commit/tree/index, every committed Git blob and executable mode, full
file list, archive SHA256 and logical source SHA256. Extra, missing or modified
application build inputs fail. No source archive is generated by this verifier.

Both DB snapshots are mandatory, shared by all 17 targets, hashed and mounted
read-only. Stage them separately using an explicitly network-enabled public
registry-only DB preparation step, without project source or credentials.
The vulnerability schema must be 2; Java schema must be 1. `UpdatedAt`,
`DownloadedAt` and `NextUpdate` must be consistent with current UTC, not future
or expired; maximum accepted age is 24 hours. Rehashes detect changed snapshots.
Do not silently fetch a newer DB during individual image scans.

Each per-image metadata record contains:

```text
revision, reference, platform: exact SHA / canonical reference / "linux/amd64"
index_digest, manifest_digest, config_digest: sha256-prefixed digests
index, manifest: descriptors for original raw OCI JSON bytes
inspect: captured Docker inspection object (Id, Os, Architecture, RepoTags)
build_receipt: required for each built image
```

The source reference's pinned digest must match the original index bytes. The
index must select exactly one Linux/amd64 descriptor with the supplied manifest
digest. A source pin that is itself a single-platform manifest is accepted only
when the index/manifest bytes are identical and its config proves Linux/amd64.
The manifest binds its config, layer sizes and layer digests. The saved archive
must contain that exact config and exact OCI layer blobs, whose bytes are hashed.
The Docker inspection ID may identify the index, platform manifest **or config**;
Trivy's `Metadata.ImageID` specifically must equal the config digest. These are
not interchangeable IDs.

The scanner itself uses the same distinction. Its pinned index is
`2416d1f74045b57274df1a340eee6b510cacd73c66a6ccb8da092b117eb7d222`,
its Linux/amd64 manifest is
`166061a4a15c64a94a3aab430659e2c166dc0815fbc54a222c6d56d64132f552`,
and its config is
`418db8abbcc7bf136e2899c5bde42a309f556077420726badc669727fb204b67`.
These were independently resolved from Docker Hub's public registry metadata;
the captured inspection must also bind the expected repository digest/platform.
Both scan and probe commands explicitly select `linux/amd64`.

The adapter currently supports Docker29 archives whose `manifest.json` layer
paths are `blobs/sha256/<OCI-layer-digest>`. Legacy saves with decompressed or
renamed layers are deliberately unsupported. Although the format was inspected
in a retained earlier Docker29 archive, the complete new runner has **not** been
executed against all current archives. Do not relabel this as verified shipping
integration until that real resource-bounded run succeeds.

Every built-image receipt must record `revision`, successful `exit_code`, exact
inventory build `argv` (including E2E build arguments), `input_hashes`,
`index_digest`, `manifest_digest`, `config_digest`, `source_tree`,
`source_snapshot_sha256`, identical `source_before_sha256`/`source_after_sha256`
matching the verified full logical source manifest, and timezone-qualified
`started_at`/`finished_at`. Capture this around the actual build of a frozen
export, with the resulting immutable image IDs. A retagged old build or dirty
application context must not be represented by an unrelated successful receipt.
The verifier cannot retrospectively observe a build context; these producer
records require a trusted local build operator/runner.

## Produced evidence and acceptance

Explicit execution writes a fresh `run01/<role>/` directory for each role,
containing `raw.json`, `gate.json`, `sbom.json`, logs and stage receipts, plus
shared scanner inspection/version/probe evidence. `run01.bundle.json` references
both prepared and produced files. Raw/gate/SBOM must share the same role
directory with those exact filenames so conversion cannot consume a different
unbound `/output/raw.json`.

Receipts bind revision, role, exact inner **and actual outer Docker argv**,
isolation, scanner image/version probe, shared DB snapshot hashes, archive and
raw/output hashes, start/end timestamps and successful exit codes. Stages must
be ordered raw → gate → SBOM. All receipts/reports must be current, well-formed
and complete. Raw Trivy schema 2, version 0.76.0, creation time, image identity,
nonempty package results and well-formed finding severities are required.
Each receipt must match one completed full-inventory attempt ID/time window.
A fresh execution clears all prior outputs/receipts/probe provenance before
reserving its bundle, so a failed new run cannot inherit a previous green result.

After reservation, an observed adapter exception records `execution.status`
as `failed`; an observed `KeyboardInterrupt`/`SystemExit` records `interrupted`.
The terminal record includes a UTC `finished_at` and exception type only, not
exception messages, commands or stderr. The original exception is re-raised.
Even failure of the final bundle verification replaces the provisional
`complete` execution state with `failed` where the owned file remains writable.

If recording itself fails or the reserved bundle was replaced, the tool
preserves the original error, emits a sanitized recording-error type and does
not overwrite an unowned replacement. If stderr is closed/broken, the safe
exception note remains without letting diagnostic I/O mask the primary error.
A hard process/host kill cannot run this
handler. Therefore a retained `running` record is not evidence that a process
is still alive. Equally, `failed`/`interrupted` describes the adapter attempt,
not proof that a scanner container stopped: use the separate timeout cleanup
receipt and actual Docker state. Never resume or promote solely from this field.

Trivy0.76's native `omitempty` legitimately omits `Vulnerabilities` on a clean
package result. Omission is interpreted only **inside the validated successful
execution envelope**, never as standalone proof that a scan completed. Null
arrays, empty/missing Results or package inventories are rejected. Original raw
bytes are never rewritten to invent empty arrays. The HIGH/CRITICAL conversion
must retain raw identity and exactly match the raw severe findings; a fabricated
empty gate cannot override a vulnerable raw report. Any such finding blocks.

CycloneDX checks require document identity/version **1.7**/UUID/time, the exact Trivy
tool version, config-bound root container and nonempty uniquely referenced
components. This is structural validation, not an external full CycloneDX JSON
schema certification or a guarantee the scanner identified every package.

Local files and JSON receipts are user-writable. Hash consistency and a trusted
runner prevent accidental stale/mixed/partial acceptance; they are **not signed
attestations**, protection against a malicious local evidence producer or a
guarantee that vulnerability databases are exhaustive. Never claim otherwise.

## Lightweight development checks

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
python -m pytest --noconftest -p no:cacheprovider -o addopts='' changepreneurship-backend/tests/test_container_evidence_verifier.py
```

These tests exercise tiny synthetic 17-role bundles, malformed/stale/filtered
evidence, source/image binding and bounded command generation. They do not pull
images, download DBs, invoke Docker, scan containers or prove a real release.
Actual full-inventory execution remains a separate resource/acceptance gate.

## Upstream contract reviewed

- [Trivy0.76 report structures and native omission rules](https://github.com/aquasecurity/trivy/blob/v0.76.0/pkg/types/report.go)
- [Trivy0.76 JSON writer](https://github.com/aquasecurity/trivy/blob/v0.76.0/pkg/report/json.go)
- [Trivy0.76 container-image SBOM binding](https://github.com/aquasecurity/trivy/blob/v0.76.0/pkg/sbom/io/encode.go)
- [Trivy0.76 CycloneDX writer, without a version override](https://github.com/aquasecurity/trivy/blob/v0.76.0/pkg/report/cyclonedx/cyclonedx.go)
- [Its pinned cyclonedx-go0.12 default is1.7](https://github.com/CycloneDX/cyclonedx-go/blob/v0.12.0/cyclonedx.go)
- [Trivy0.76 image CLI flags](https://github.com/aquasecurity/trivy/blob/v0.76.0/docs/guide/references/configuration/cli/trivy_image.md)
- [Trivy0.76 convert CLI flags](https://github.com/aquasecurity/trivy/blob/v0.76.0/docs/guide/references/configuration/cli/trivy_convert.md)
