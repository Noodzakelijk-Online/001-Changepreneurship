# Node shipping-source security patch — 2026-10-23

Status: source configuration updated and tested, not rebuilt-image, compiled
asset, browser, deployment or production acceptance. The full recovered
17-message / 44-component / 13-foundation assignment remains active.

## Coordinated source update

The [official Node release](https://nodejs.org/en/blog/release/v26.12.1)
identifies 26.12.1 as a security release. The official distribution index was
rechecked and its newest stable entry is `v26.12.1`. The earlier portable-tool
update did not update shipping sources: frontend/Playwright Dockerfiles and
CI/MVP/compliance workflow inputs still selected 26.12.0.

Those five configuration files now select 26.12.1 together. Frontend uses the
official Alpine image; Playwright retains the official Bookworm/glibc toolchain
for its Noble image, including both exact-version checks, full license copy,
libatomic/glibc checks and matching browser-package contract. No Alpine binary
is substituted into Noble. The compliance `NODE_BASE_IMAGE` exactly matches
the frontend reference, not merely its tag. Existing fixed Actions, package
manager, browser, nginx and dependency-lock selections are unchanged.

## Registry evidence without pulling layers

[Docker Hub's official Node page](https://hub.docker.com/_/node) links both
variant sources at upstream commit
`80f02a542da739e6a662451d1db66456a0dea253`. Anonymous read-only registry
requests checked each tag's multi-platform index against Hub metadata, hashed
the exact returned index body, then verified the selected Linux/amd64 manifest
and its configuration blob against their declared digests. Both configurations
declare Linux/amd64 and `NODE_VERSION=26.12.1`.

| Variant | Multi-platform index SHA-256 |
| --- | --- |
| `node:26.12.1-alpine` | `40cd011b55415bc894e45b02fdd5a5dfde056921b7d23a64c74f80497af48797` |
| `node:26.12.1-bookworm-slim` | `28147155d47dc31abe0a46e0d12b59b2fb3d0a2dcc5dc65fce76a074180b16fe` |

Selected Linux/amd64 manifest identities:

- Alpine: `65fb44a19eb983bc475aebef8ca3416da172e5b7b0e52418cca100997959ca6e`;
  config `59213e846d4eb2c54f0656e983daf62d67f19ca965b7519158152148f936dbda`.
- Bookworm slim: `1884ec272c7c06aba7696262fb822dc602f8fa5eb978d03617d6bfe487d7ebac`;
  config `dee309009c63a1fe33386bd8adbc0722fab6315a2627b78fd4a5843111df8e89`.

No image layer was downloaded, pulled or executed. Registry configuration and
upstream Dockerfile identity do not establish actual ELF/glibc compatibility,
installed binary behavior, vulnerability status or image signature acceptance.

## Actual source-policy RED/GREEN

The existing compliance-artifact and Playwright-toolchain modules plus two
focused deployment contracts run with actual pytest 9.1.1/Python 3.15.1.
The new contract checks parsed compliance setup-node versions and the full
materialization image reference against the shipping Dockerfile. Existing
inventory and workflow expectations use the exact reviewed new digests.
Generic synthetic 26.12.0 fixtures/self-tests remain intentional examples,
not current shipping inputs, and were not bulk-rewritten.

The initial expectation refresh produces 3 failures/18 passes. After the last
source-bound workflow expectation is refreshed, the final RED completes with
4 failures/17 passes. Only the five configuration files then change; the
identical final tests and runner complete GREEN: **21 passed**, no failures,
errors or skips, JUnit time 5.743s. Terminal state is `exited|0|false`, cgroup
cap/OOM/kill events are zero and peak memory is 87252992 bytes. Every bound
input/runner hash matches before/after each invocation. Earlier RED evidence
is retained rather than replaced.

The fixture uses the already cached immutable diagnostic image, 256 MiB with
no extra swap, one CPU/64 pids, a 90-second PID1 lifetime bound, no network,
read-only/nonroot execution, dropped capabilities/no-new-privileges and a
noexec temporary filesystem. `--noconftest` avoids application/database setup;
there is no app service, fresh installation or production data. The cached
fixture is a Python source checker, not either new Node image.

Raw logs/JUnit remain outside Git. SHA-256 values:

- Initial RED log: `eb28754463ec82a8b18b2be10fee7809b1662f96ad9751c064ffc4c32bdfd95b`.
- Final RED log: `20375a44a37e23c4b967ac86e3883315f86528b54d75fb1271aa6752b47071ae`.
- Final RED JUnit: `b8bb3bd1d1a5592a1292afed18403cb5bda3ecb84829fd08e5830f37c0a25d81`.
- GREEN log: `b4d73998616c6f0d739e9e6367260200af9acb482105ced7e2f305798d0e1583`.
- GREEN JUnit: `d198be3c3a990a5a968796fb07d48814ceeb3214faba40b0983213445d54a1ee`.
- Fixed runner: `f9a5355ae384832ca97b4b2bcc2e425b83c0560f7fd986f445bd8c4306754360`.

## Remaining acceptance

Rebuild the actual frontend and Playwright images and assets; execute the
copied glibc toolchain/browser journeys; regenerate corresponding image
inventory, SBOM/notices and vulnerability receipts. The inventory still
requires 17 images, but both Node source references/derived roles and their
Dockerfile hashes change; old receipts cannot be transferred to the new IDs.
Hosted CI and final complete regression remain unproven.

The [new SQLAlchemy manifest](2026-10-23-sqlalchemy-pin-update.md) also still
needs its canonical backend build/audit/compliance chain. Permission for the
expanded backend work is pending, and current C: headroom remains about
2 GiB. No heavy build, frontend installation, unsafe cleanup, global tool
change, daemon restart, retained-volume mutation, deployment, main/inspection
promotion or paused-maintenance-automation activation occurs in this increment.
