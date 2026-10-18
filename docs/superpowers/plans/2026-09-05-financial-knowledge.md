# Financial knowledge implementation plan

**Goal:** Replace name-only financial entries with source-checked concept records and attach exact knowledge provenance to the existing private economic/cash analyses.

**Spec:** The unchanged user goal-objective.md requires individual concept, discipline, definition, formula, diagnostic question, phase, example, prerequisites and related concepts. Methods remain private; partial content is not full MBA or production completion.

**Architecture:** Preserve the raw source index. Overlay nineteen explicitly authored concept records onto every matching discipline row at load time. Validate references before use. Keep source names/IDs and unknown entries intact. Return detached private context snapshots and distinguish documented knowledge from applied analysis; descriptive formula strings are never executed.

**Stack:** Existing Python catalog, Flask composer, isolated SQLite pytest. No frontend or schema changes.

## Tasks

- [x] Write failing tests for nonempty individual financial knowledge, retained original index, explicit non-applicable formulas, invalid source/concept references and isolated copies.
- [x] Author `src/data/financial_concept_details.py`: Fixed cost, Variable cost, Cost driver, Relevant-range assumption, Contribution margin, Contribution-margin ratio, Break-even point, Cost-volume-profit analysis, Margin of safety, Operating leverage, Revenue, Expense, Profit, Cash-flow statement, Cash budget, Burn rate, Runway, Liquidity, Working capital. Every entry has original example, scope, prerequisites, relationships, component mapping and primary sources checked 2026-09-05.
- [x] Implement `enrich_master_concepts(rows)` preserving identity/discipline, `documented_coverage()` separating rows/names, and private component-specific context. Maintain existing lexical routing compatibility.
- [x] Add integration tests proving successful analysis persists full source/version provenance only in private Brain context; invalid input records no applied calculation; catalog/history/public outputs do not leak it.
- [x] Bind actual evaluator concept IDs to source-checked records. Reject missing knowledge binding rather than silently claim unsupported provenance. Validate before saving any result.
- [x] Run the focused knowledge suite and all cash/economics/kernel/architecture/error-contract regressions. Request read-only review, fix findings and record exact semantic coverage and remaining scope in the full-goal audit.

Review repairs: cleared stale applied provenance on invalidating record edits;
rejected unknown/identity-override fields and invalid component mappings;
extracted the unchanged canonical component tuple into `venture_component_specs.py`
to avoid duplicating identifiers or importing the service into the data layer.
Final combined verification: 318 passed. Full-objective completion remains open.

## Validation boundaries

Financial sources: OpenStax managerial accounting sections 2.2, 3.1, 3.2, 3.5, 7.3; SEC beginner financial statements; BDC liquidity, working capital and cash runway. Original examples are independent arithmetic fixtures, not copied source examples. Documentation-only formulas (e.g. operating leverage) must not be labeled executed. Source checking is not external expert approval. No subscriptions, payments, real founder data, commits, pushes or deployments.
