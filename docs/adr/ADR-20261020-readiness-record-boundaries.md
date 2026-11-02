# ADR: Separate Phase 1 assessment from venture readiness snapshots

- Status: Accepted; source-freshness and owner-preservation behavior implemented; deployment acceptance remains open
- Date: 2026-10-20
- Related: GitHub issue #119

## Context

The backend has two records whose old Python names both implied a canonical
`FounderReadinessProfile`, despite different ownership, schemas, and readers.
This is not one table duplicated under two names:

| Record | Persistence and ownership | Authoritative use |
| --- | --- | --- |
| Phase 1 `FounderReadinessProfile` (`founder_readiness_profile`) | Versioned, user-scoped typed Phase 1 result; no `venture_id` | Phase 1 report/history, phase gates, readiness communications, and longitudinal assessment metrics |
| `VentureReadinessSnapshot` (`mvp_founder_readiness_profile`) | Mutable, owner- and venture-scoped operational dimensions and routing state | Venture next-step decisions, action policy, mentor routing, and operational summaries |

`Assessment` and `AssessmentResponse` remain the source inputs to assessment
and the bootstrap adapter. They are not interchangeable with either result
record. The adapter maps those answers into an initial venture snapshot; it
does not create or replace the versioned Phase 1 result.

## Decision

Use each record as canonical only within its own bounded context:

1. The versioned Phase 1 `FounderReadinessProfile` is canonical for the
   founder's Phase 1 assessment result and its history.
2. `VentureReadinessSnapshot` is canonical for venture-specific operational
   readiness consumed by the MVP decision/action system.
3. Do not merge, backfill, or delete rows between the tables. Their current
   dimensions, lifecycle, and ownership do not define a lossless conversion.
4. New application code uses the explicit `VentureReadinessSnapshot` model
   name. `FounderReadinessProfile` remains a compatibility alias in
   `src.models.mvp_infrastructure`; its database table and stored data are
   unchanged.

No schema migration is required for this naming and ownership decision.

## Verified read/write inventory

- The Phase 1 route writes versioned Phase 1 results; `assessment`, `phase1`,
  `graduation`, `routing`, `user`, `venture_profile`, the phase-gate evaluator,
  and assessment/longitudinal services read that record for assessment or
  founder-level decisions.
- `AssessmentToMVPAdapter` writes a venture-scoped snapshot from collected
  assessment answers. `mvp_infrastructure` exposes owner-scoped snapshot
  reads/writes; MVP policy, action, path-decision, journey, impact-metric, and
  mentor-routing services consume it.
- Privacy export and account-erasure paths include both tables. This decision
  does not establish independent production database/retention acceptance.

## Remaining gap

The adapter now stores a keyed fingerprint of the assessment inputs and the
latest observed fingerprint without persisting answer text. An unchanged source
does not rewrite an adapter-owned snapshot; a changed source refreshes it. An
owner edit marks the snapshot as owner-maintained, and bootstrap records the
newly observed source while preserving those values. The schema migration
classifies pre-existing snapshots with unknown provenance as owner-maintained
instead of overwriting them on first bootstrap. Focused regression tests cover
fingerprint order-independence, source-change refresh, owner-edit preservation,
legacy-row classification, and the owner update route.

The fingerprint is not a foreign key to a particular Phase 1 profile/version,
and the migration has not been applied or restore-tested against the production
database. These are provenance granularity and deployment-acceptance limits,
not evidence that the two bounded contexts should be merged. Keep #119 open for
review and environment acceptance; do not merge or delete the existing tables.

## Consequences

- Existing table names and records remain stable; API payloads are unchanged.
- The explicit Python name makes new call sites and type annotations
  unambiguous while compatibility imports continue to work.
- The provenance migration is nullable/backfillable and has a downgrade path;
  production application still requires a reviewed backup/restore rehearsal.
