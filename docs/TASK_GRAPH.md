# Task Graph

**Date:** 2026-08-08

**PDF phase:** 086 — Task graph and dependency map

**Status:** Implemented; final repository-controlled evidence is accepted

This graph describes the current product and closeout dependencies. Final CI
and Oracle results are recorded only from observed external evidence; the four
approved real-world exclusions remain unclaimed.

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
  Tests --> Authorization["Explicit user authorization to freeze and push candidate"]
  Browser --> Candidate
  Support --> Candidate
  Authorization --> Candidate["Frozen authorized candidate"]
  Candidate --> Clone["Clean-clone and graph refresh"]
  Clone --> PR["Accepted implementation head 3b09d49; 8/8 required checks green"]
  PR --> Oracle["GPT-5.6 Pro Oracle PASS"]
  Oracle --> Complete["115 Implemented / 0 Partial / 1 Not applicable"]
  Complete --> OwnerReview["Owner merge review; PR remains draft and unmerged"]

  External -. "real provider/deployment/user/Stripe proof excluded" .-> Complete
```

## Current Pushed-Gate State

PR [#77](https://github.com/Noodzakelijk-Online/001-Changepreneurship/pull/77)
has accepted implementation head
`3b09d49d881202f0ce5d2ddd891d9d6c1895ac8b`. All eight required jobs passed in
[CI 31232727902](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/runs/31232727902),
[License/SBOM 31232727899](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/runs/31232727899),
and [MVP infrastructure 31232727903](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/runs/31232727903).
GPT-5.6 Pro Oracle session `agent-codexpr77p-2608080439-fbf291` then returned
`VERDICT: PASS`. The evidence-only reconciliation is the final repository
handoff step; owner merge review remains downstream while PR #77 stays draft.

## Dependency Contract

| Node | Current repository evidence | Required downstream evidence |
| --- | --- | --- |
| Configuration/auth | Production validation, anonymous-route allowlist, missing/invalid-token inventory, session/origin guards, and zero-orphan route audit | Complete on final backend/CI evidence |
| Assessment/evidence/canonical state | Backend persistence, stale-save protection, snapshot invalidation, provenance rules, locked projections, canonical synchronization, and collection constraints | Complete on final backend/PostgreSQL/E2E evidence |
| Dashboard/guidance | Per-source failure state, retry/export fail-closed behavior, consent/pricing/credit/provider-failure controls | Complete on frontend/E2E/visual evidence; real provider proof excluded |
| Workspace/review | Tenant membership, private invitation, reviewer roles, no self-review, decision audit | Complete on RBAC/race/browser evidence; independent-user result excluded |
| Queue/external action | Queue-only contract, leases/fencing, retries, idempotency, atomic outcome projection, receipts, signed callbacks, revocation, operator stop | Complete on backend/worker/E2E evidence; real delivery/deployed-worker proof excluded |
| Privacy/retention/support | Export/delete/consent, durable deletion recovery, stale-owner fencing, legal-hold retention, metadata-only support bundle | Complete on backend/PostgreSQL/frontend/E2E evidence; real deployed process proof excluded |
| Migration/Compose/browser | Single migration head, downgrade locks, upgrade/concurrency/restore/query-plan evidence, canonical Compose/Playwright runners | Complete on final PostgreSQL/Compose/E2E/check evidence |
| Candidate/PR/Oracle | Matrix, verification, trace, task graph, normal review, clean checkout, exact-head 8/8 green PR #77 checks, and mandatory GPT-5.6 Pro Oracle PASS | Evidence-only head confirmation and owner merge review remain; neither is a missing repository-controlled product phase |

## Scope Exceptions

The real LLM/provider connection, real deployed external-environment result,
independent non-technical-user result, and real Stripe event are excluded
proofs. Their local safety boundaries remain upstream dependencies; the dotted
edge records that their real-world result is not a completion prerequisite for
this scoped goal.

## Phase-086 Verification

The graph covers the founder workflow, human review, durable workers, privacy
operations, candidate verification, exact-head PR checks, and the accepted
mandatory Oracle gate. No product code change was needed for this documentation
refresh. Phase 086 is implemented; owner review remains only the final merge
gate.
