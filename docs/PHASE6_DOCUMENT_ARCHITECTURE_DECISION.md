# Phase 6 document-generation decision

Status: decision recorded for the current implementation

Scope: S1-07 / S7-03 (`#31` / `#66`)

## Decision

Build the three Phase 6 documents now as founder-review drafts. `Phase6BusinessDevService`
owns Phase 6 readiness and maps saved Phase 6 answers into `PITCH_DECK`,
`FINANCIAL_MODEL`, and `SOP` `DocumentRecord` projections. The existing Phase 4
structured financial model is the only source for numeric projections. Narrative
answers must never be parsed into invented revenue, cost, runway, evidence, or
fundraising claims.

These outputs are founder-review drafts, not investor-ready or
compliance-certified deliverables. The pitch document is now a seven-slide,
source-labelled interactive presentation in the workspace, but it is not an
editable export or branded investor-ready deck. The financial model can be
explicitly incomplete; and the SOP carries a warning that it does not certify
legal, tax, safety, or regulatory compliance.

## Relationship to the Venture Architecture

`VentureArchitectureService` remains the canonical system for the living
44-component venture model: component definitions, dependencies, current/desired
state, evidence, and next actions. Phase 6 document generation is a projection
layer over Phase 6 survey answers and the Phase 4 blueprint. It is not a second
component catalog, readiness engine, or substitute for those venture records.

The current document source lineage records the Phase 6 submission,
`VentureEnvironment`, and (when available) Phase 4 blueprint. Component records
are not silently copied into these drafts today. Before they are added, the
integration must resolve the existing link from an active `VentureRecord` to its
`Venture` architecture record and preserve owner/venture scoping. Any future
enrichment should read the canonical component records, select only content
appropriate to the document, retain exact source IDs/versioning, omit unknown
values, and keep internal framework methods out of founder-facing outputs.

## Existing safeguards and verification

- Phase 6 submission persists all three document types as separate records.
- The detail route requires authentication and filters documents by the
  authenticated owner and active venture.
- Phase 4/6 source changes mark prior drafts stale.
- Missing Phase 4 financial inputs stay explicitly `NOT_PROVIDED`; no numerical
  forecast is inferred.
- Focused generation, owner-isolation, submit/persistence, stale-source, and
  workspace-availability tests live in
  `changepreneurship-backend/tests/test_phase6_document_generation.py` and
  `changepreneurship-backend/tests/test_phase6_workspace_document_availability.py`.

This is local implementation evidence only. It does not prove a live database
migration, hosted CI, deployment, or authenticated founder acceptance.
