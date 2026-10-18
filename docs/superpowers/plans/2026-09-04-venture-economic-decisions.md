# Venture economic decisions implementation plan

**Goal:** Make the existing economic component calculate a transparent scenario
and select a relevant next action while preserving accumulated venture records.

**Architecture:** A private, pure Decimal-based evaluator supplies the existing
composition service with calculations, validation and plain-language decisions.
The existing owner-scoped API persists and exposes the result; the existing
dynamic component form renders its additional fields. No paid AI, external
execution, new dependency or schema migration is needed.

**Spec:** `docs/VENTURE_ARCHITECTURE_GOAL_AUDIT.md`, especially the decision,
common-record and evidence requirements. This is one implementation slice,
not a replacement for the 30-family / 44-component / 13-kernel objective.

## Constraints

- Keep the selected methods and internal knowledge IDs private.
- A calculated scenario is not validated demand, profit, legal or tax advice.
- Preserve the existing website and previous integrity repairs.
- Do not commit, push, publish or call providers as part of local verification.

## Tasks

- [x] Add route regression cases for decimal calculations, zero/negative unit
  contribution, insufficient volume, incomplete/invalid/nonfinite/oversized
  inputs, preserved records and persisted scenario outputs after reload.
- [x] Add `src/services/venture_economics.py`: `ECONOMIC_INPUTS` and
  `evaluate_economics(values)` returning `calculated_metrics`, `field_errors`,
  `status`, `decision`, `action_card` and `analysis_notes`. All amounts use the
  supplied currency; fixed costs and sales cover one month and one offering.
  Example: price 20, variable cost 8, monthly fixed cost 1000 and sales 100
  produce contribution 12, monthly scenario profit 200, and 84 whole units to
  cover the fixed cost. Missing/invalid inputs produce no calculated values.
- [x] Extend the catalog and compose path for `economic_model`, storing current
  evaluation outputs and returning them without exposing private method names.
  Keep source-level formula provenance with the evaluator.
- [x] Preserve existing assumptions, dependencies, actions, decisions and custom
  outputs; generated additions are attributable and deduplicated. Record a
  nonrecursive component snapshot in version history for subsequent review.
- [x] Update the existing result panel for validation and scope notes. Guard
  against a slow response from a previously selected component replacing the
  currently selected component's result.
- [x] Verify focused backend regressions, frontend tests/lint/build and real
  browser economics entry/result/reload behavior; then update the goal audit
  with the exact evidence and remaining gaps.

Verified: 223 selected backend tests, 196 frontend tests, lint, build and two
real-API browser scenarios (1280px and 390px). Visual inspection exposed and
then verified the repair of mobile grid clipping. The late-response guard is
implemented but lacks a delayed-response browser regression. See the audit
for environment boundaries, remaining warnings and the full unfinished goal.

Formula references checked directly on 2026-09-04:
[SBA](https://legacy.sba.gov/business-guide/plan-your-business/calculate-your-startup-costs/break-even-point)
and [OpenStax](https://openstax.org/books/principles-managerial-accounting/pages/3-2-calculate-a-break-even-point-in-units-and-dollars).
