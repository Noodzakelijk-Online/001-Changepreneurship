# Task Graph

**Date:** 2026-08-01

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
  Onboarding --> Assessment["Owner-scoped assessment save, resume, and snapshot invalidation"]
  Assessment --> Evidence["Fresh owned evidence and venture-scoped provenance"]
  Evidence --> Canonical["Canonical venture, evidence, and readiness state"]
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

  Auth --> Privacy["Consent, export, and recoverable owner-fenced deletion"]
  Privacy --> Retention["Dry-run retention and legal holds"]
  Config --> Support["Metadata-only support bundle"]

  Config --> Migration["PostgreSQL migration, downgrade locks, and data invariants"]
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
  Clone --> PR["Push final reviewed revision to PR #77 and obtain green required checks"]
  PR --> Oracle["Required Oracle audit with PR link"]
  Oracle --> Complete["Evidence-backed Phase 116 decision"]

  External -. "real provider/deployment/user/Stripe proof excluded" .-> Complete
```

## Current Pushed-Gate State

PR [#77](https://github.com/Noodzakelijk-Online/001-Changepreneurship/pull/77)
currently points to `40f9c8c090889c4df7d2c56ccdb4a650084be950`.
[CI run 30708674100](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/runs/30708674100)
is failing. The PostgreSQL boundary selection ended
`39 passed, 1 failed, 1 error`; tracked `dist` consistency failed; and E2E
ended `40 passed, 5 failed`. Later remediation is not frozen or pushed, so the final candidate node
remains pending.

## Dependency Contract

| Node | Current repository evidence | Required downstream evidence |
| --- | --- | --- |
| Configuration/auth | Production validation, explicit anonymous-route allowlist, missing/invalid-token inventory, session and origin guards | Final focused/full results for the frozen revision |
| Assessment/evidence/canonical state | Backend persistence, stale-save protection, failed-recomputation snapshot invalidation, rejection of founder self-validation and future/overflow dates, fresh `DIRECT`/`BEHAVIORAL` qualification, venture-scoped locked assumption projection, canonical artifact synchronization, and collection constraints | Final focused/PostgreSQL regression plus running-stack save/resume journey |
| Dashboard/guidance | Per-source failure state, retry/export fail-closed behavior, consent/pricing/credit/provider-failure controls | Browser fault injection and required viewport review; real provider proof is excluded |
| Workspace/review | Tenant membership, private invitation, reviewer roles, no self-review, decision audit | Final RBAC/race/browser result; independent user proof is excluded |
| Queue/external action | Queue-only `202` contract, worker process, leases, claim fencing, bounded retries, stable idempotency, pre-mutation outcome validation, atomic action/evidence/VOS rollback, receipt reconciliation, signed callbacks, revocation cleanup, operator stop | Final focused worker/action/E2E results; real delivery/deployed-worker proof is excluded |
| Privacy/retention/support | Export/delete/consent controls, deletion pre-dispatch recovery-state storage, stale owner/session response fencing, bounded rerun-safe legal-hold retention, and metadata-only consented support bundle; prior local PostgreSQL restore/retention evidence exists | Final focused/browser evidence; legal/process approval remains an operational release gate |
| Migration/Compose/browser | Single migration head, downgrade locks that preserve owner-audit/provenance evidence, prior local PostgreSQL upgrade/downgrade/no-drift/concurrency/restore/query-plan evidence, and canonical Compose/Playwright runners | Exact-candidate reconciliation of affected database evidence, `all`/`compat`, four-viewport results, and clean artifact diff |
| Candidate/PR/Oracle | Matrix, verification, trace, graph, normal review workflow; PR #77 exists with failing pushed `40f9c8c` evidence | Frozen final commit, clean clone, refreshed graph, green PR #77 checks, Oracle verdict, and accepted remediation |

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
