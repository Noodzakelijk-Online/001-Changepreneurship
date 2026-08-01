# Task Graph

**Date:** 2026-07-29

**PDF phase:** 086 — Task graph and dependency map

**Status:** Implemented; final candidate evidence remains gated downstream

This graph describes the current product and closeout dependencies. It does
not infer a final test, CI, deployment, provider, user, Stripe, or Oracle result
from source presence.

```mermaid
flowchart TD
  Config["Fail-closed production configuration"] --> Auth["Authentication and session restoration"]
  Auth --> Onboarding["Safe first-run and onboarding state"]
  Auth --> Workspace["Workspace membership, roles, and private invitations"]
  Onboarding --> Assessment["Owner-scoped assessment save and resume"]
  Assessment --> Canonical["Canonical venture, evidence, and readiness state"]
  Canonical --> Dashboard["Truthful dashboard, blockers, and next action"]
  Canonical --> Guidance["Deterministic or consented, metered guidance"]
  Dashboard --> Action["Owner-scoped proposed action"]
  Guidance --> Action
  Workspace --> Review["Peer review queue and no self-review"]
  Action --> Review
  Review --> Queue["Durable queue claim, lease, retry, and receipt"]
  Config --> Stop["Operator safety stop"]
  Stop --> Queue
  Queue --> External["Optional external executor"]

  Auth --> Privacy["Consent, export, and deletion"]
  Privacy --> Retention["Dry-run retention and legal holds"]
  Config --> Support["Metadata-only support bundle"]

  Config --> Migration["PostgreSQL migration and data invariants"]
  Config --> Compose["Canonical Compose stack"]
  Migration --> Compose
  Compose --> Browser["Playwright all/compat and four-viewport QA"]

  Assessment --> Tests["Backend/frontend/security regression"]
  Dashboard --> Tests
  Review --> Tests
  Queue --> Tests
  Privacy --> Tests
  Retention --> Tests
  Tests --> Candidate["Frozen reviewed candidate"]
  Browser --> Candidate
  Support --> Candidate
  Candidate --> Clone["Clean-clone and graph refresh"]
  Clone --> PR["Push final-closeout PR (number pending) and green required checks"]
  PR --> Oracle["Required Oracle audit with PR link"]
  Oracle --> Complete["Evidence-backed Phase 116 decision"]

  External -. "real provider/deployment/user/Stripe proof excluded" .-> Complete
```

## Dependency Contract

| Node | Current repository evidence | Required downstream evidence |
| --- | --- | --- |
| Configuration/auth | Production validation, explicit anonymous-route allowlist, missing/invalid-token inventory, session and origin guards | Final focused/full results for the frozen revision |
| Assessment/canonical state | Backend persistence, stale-save protection, canonical artifact synchronization, collection constraints | Final regression plus running-stack save/resume journey |
| Dashboard/guidance | Per-source failure state, retry/export fail-closed behavior, consent/pricing/credit/provider-failure controls | Browser fault injection and required viewport review; real provider proof is excluded |
| Workspace/review | Tenant membership, private invitation, reviewer roles, no self-review, decision audit | Final RBAC/race/browser result; independent user proof is excluded |
| Queue/external action | Queue-only `202` contract, worker process, leases, claim fencing, bounded retries, stable idempotency, receipt reconciliation, signed callbacks, revocation cleanup, operator stop | Final worker/action/E2E results; real delivery/deployed-worker proof is excluded |
| Privacy/retention/support | Export/delete/consent controls, bounded rerun-safe legal-hold retention, metadata-only consented support bundle; isolated PostgreSQL restore and retention passed | Legal/process approval remains an operational release gate |
| Migration/Compose/browser | Single migration head, PostgreSQL 16 upgrade/downgrade/re-upgrade, no-drift check, concurrency and restore evidence; local 200,000-row query plans without temp spill and below-one-second sampled queries; canonical Compose and Playwright runners | `all`/`compat` runs, four-viewport results, clean artifact diff, and preservation or affected-source rerun of the database evidence |
| Candidate/PR/Oracle | Matrix, verification, trace, graph, normal review workflow | Frozen commit, clean clone, refreshed graph, green PR checks, Oracle verdict, and accepted remediation |

## Scope Exceptions

The real LLM/provider connection, real deployed external-environment result,
independent non-technical-user result, and real Stripe event are excluded
proofs. Their local safety boundaries remain upstream dependencies; the dotted
edge records that their real-world result is not a completion prerequisite for
this scoped goal.

## Phase-086 Verification

The graph covers the founder workflow, human review, durable workers, privacy
operations, candidate verification, PR checks, and mandatory Oracle gate. No
product code change was needed for this documentation refresh. Phase 086 is
implemented; the downstream nodes remain pending until their own evidence is
recorded.
