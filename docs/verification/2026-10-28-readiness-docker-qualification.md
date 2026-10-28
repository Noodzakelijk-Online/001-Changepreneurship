# Readiness integrity: scoped Docker qualification

Date: 2026-10-28. Tested application commit:
`699debb997ec0a9f589ccf4cf8c7ebcc7a56f739` (PR #152 to `inspection`).
Status: **targeted regressions passed; full release acceptance remains open**.

## Actual environment and results

One disposable Linux/amd64 container at a time used the repository's immutable
Python base, `python:3.15-alpine@sha256:2699b90f4d562a22e2dd076c82f964032f64814204bff36d271a54ba4cc2c7e2`.
The observed interpreter was Python 3.15.0. Runtime and test dependencies came
from the existing requirements and `constraints-py315.txt`; `pip check` passed.
Brotli 1.2.0, tree-sitter 0.26.0 and PyYAML 6.0.3 required source wheels in this
environment. The language bindings used compatible prebuilt wheels. No project
dependency pin or production Dockerfile was changed.

The final execution ran as UID/GID 1000, after disconnecting the container's
network. No provider credentials, production records, published ports, Docker
socket or host credential folders were supplied. The source bind was read-only;
tests used a disposable writable copy and in-memory SQLite.

| Actual pytest invocation scope | Result |
| --- | --- |
| `test_readiness_input_integrity.py`, `test_readiness_payloads_unit.py`, `test_readiness_snapshot_provenance.py`, `test_readiness_model_boundaries.py`, `test_mvp_infrastructure_authorization.py` | 96 passed, plus 31 unittest subtests; 654 warnings; 20.77 seconds |
| `test_privacy.py`, `test_venture_priority_order.py` | 50 passed; 480 warnings; 18.07 seconds |

Both commands used `python -B -m pytest`, `-p no:cacheprovider`, `--timeout=60`,
`-q` and JUnit output. Both returned exit 0. Exported JUnit declares 127 entries
for the first invocation (including the 31 subtests), and 50 for the second;
both report zero errors, failures and skips. Do not double-count the repeated
qualification run as additional unique test coverage. Warnings, including the
existing naive-UTC deprecations, remain visible and are not a zero-warning pass.

The tests exercise real Flask/SQLAlchemy behavior for rejected input, atomic
non-mutation, retained-corruption holds across the selected consumers, explicit
owner repair, provenance preservation, authorization and related privacy/routing
behavior. They are not just source-method extraction or parser-only checks.

## Bounds, harness repairs and verified cleanup

Docker enforced 1 CPU, 1 GiB RAM with no extra swap, a PID limit of 128 and an
automatic-removal lifetime within one original 30-minute window. All attempts
were sequential, never concurrent. The completed window was approximately
20 minutes including setup and harness repairs.

Earlier harness attempts exposed an executable-temp-map issue, overly private
root installation permissions for the non-root test user, and an unsuccessful
JUnit export from tmpfs. These were test-harness issues, not failing application
assertions. The final harness explicitly allows execution in its bounded `/tmp`,
installs public packages with normal readable permissions and exports JUnit from
the regular `/work` filesystem with checked copy exit codes. See the official
[Docker tmpfs options](https://docs.docker.com/engine/storage/tmpfs/).

Cleanup ran on success and failure. Final independent readback found:

- zero containers with this qualification label;
- the newly pulled base-image reference and image ID absent;
- no new volumes; no Docker build or BuildKit cache was created;
- every pre-existing container ID, image ID and volume from the baseline retained.

No global prune, unrelated container stop, Docker Desktop shutdown or virtual-disk
operation was used. These observations prove scoped Docker resource retirement,
not secure erasure, whole-PC absence or an exclusive Windows disk-space saving.
The older policy-blocked host source/restore folders are a separate unresolved
cleanup scope; this run did not delete them.

Detailed logs, package manifests, JUnit and harness files are private recovery
evidence outside source control. This documentation increment changes no runtime
code, schema, real account or provider configuration. It was AI-assisted.

## Still required

Keep PR #152 draft pending the applicable additional suites and review. This
result does not establish the complete backend gate, PostgreSQL migrations or
concurrency/restore, the frontend/E2E gate, license/SBOM/security acceptance,
hosted CI, live provider/payment behavior, or operator/production acceptance.
Transient PEP 517 build tools and all OS inputs are not fully frozen by the
application constraints; no bit-reproducible image claim is made.

`main` remains separate. No promotion, deployment, permission change or live
data mutation was performed.
