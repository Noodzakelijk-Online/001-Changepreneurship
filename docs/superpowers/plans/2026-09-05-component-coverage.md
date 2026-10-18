# Component coverage management implementation plan

**Goal:** Let founders explicitly record how each of all 44 components is covered, independently from composing an analysis.

**Spec:** Goal-objective.md requires nine deliberate applicability states, accountable ownership, explanation when not applicable and persistent connected component facts. Do not claim this alone supplies every common-record field or proves readiness.

**Architecture:** A strict owner-scoped coverage PUT endpoint accepts applicability, accountable_owner, current_state and a required base_version. Reuse the existing current_state explanation contract and component update/history logic. No schema change. Public component state includes current_state and version; no Brain data.

**UI:** A collapsed management panel beside the selected component opens a small form. Use the nine named statuses, a 160-character owner and a 4,000-character current-situation/explanation field. A missing not-applicable explanation is rejected. Opening management temporarily disables analysis editing and component navigation. Failed saves retain the draft. Explicit reload replaces unsaved answers. Successful saves update status/owner/current-state, preserve unrelated unsaved analysis fields, clear stale displayed results and refresh foundation review.

## Tasks

- [x] Write failing API cases: all nine statuses round-trip with unchanged confidence/maturity; missing explanations, unknown/malformed fields, stale versions and foreign venture access fail without mutation; status changes invalidate prior analysis; not-applicable components are not suggested as undefined next work.
- [x] Add `update_coverage` with fixed validation errors, version comparison, existing ORM version protection and rollback. Expose management state and status choices through catalog; leave existing general edit/compose contracts compatible.
- [x] Write real-API browser tests for desktop/mobile save/reload, reason validation and stale-editor draft preservation. Observe missing UI before implementation.
- [x] Add `VentureComponentCoverage.jsx` and integrate the collapsed panel with existing Builder. Use semantic controls, disabled busy state, no nested forms, no private framework names.
- [x] Run focused API plus knowledge/cash/economics/kernel/architecture/error-contract regressions. Run frontend tests, lint/build and real-API browser flows; inspect screenshots and request read-only review.
- [x] Update full-goal audit with exact evidence and remaining limitations. No commit/push/deployment.

## Boundaries

The strict stale-client check applies to this new coverage endpoint. Existing legacy component PUT/compose callers still lack mandatory client versions; closing that broader concurrency contract remains a separate full-goal requirement. Current-state text explains applicability using the existing data model; it is not independent evidence. Full structured component editing, review scheduling, legal validation and production readiness remain incomplete.
