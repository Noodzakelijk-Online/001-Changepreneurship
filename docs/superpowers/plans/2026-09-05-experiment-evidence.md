# Experiment evidence implementation plan

**Goal:** Make an observed, binary-outcome test inform the assumptions/evidence component without mistaking descriptive results for verified venture readiness.

**Architecture:** An optional group in the existing component form feeds a pure, private evaluator. Existing persistence, ownership checks, version conflicts and invalidation apply. No provider calls, new database tables, external writes or dependencies.

**Source specification:** Full user objective, component 13 and evidence/feedback foundation; the full objective remains open. Formula source: NIST https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm, checked 2026-09-05. Sampling limitations: OpenStax introductory statistics 2e section 1.2, checked the same day.

## Design and boundaries

- Keep ordinary qualitative assumption work available. An entirely empty optional group does not run a numeric analysis. Partial completion produces field errors, not a result based on defaults.
- Six optional fields: total observations (1..1,000,000), desired outcomes (0..total), target percent (strictly between 0 and 100, max six decimals), source reference (1..2,000 characters), sample/outcome scope (1..2,000), design choice.
- Design choices: exploratory, or founder-declared random independent fixed sample with target and stopping rule chosen before observing results. Default is blank, never silently infer the stronger design.
- Always report the observed percentage. Only the second design permits a two-sided approximate 95% Wilson interval using z=1.959963984540054 and Decimal precision 48. Compare unrounded limits to the minimum target; straddling/equality is inconclusive. Even favorable results require human review and never promote evidence confidence or launch authorization.
- Public outcomes: design review required, below target, inconclusive, or cautiously above target. Internal formula names and source metadata stay private. Source strings are founder reports, not fetched or independently verified.
- Add individually authored Sample, Sampling bias and Confidence interval knowledge units through the validated overlay. Only executed concepts become applied provenance.

## Work checklist

- [x] Add API tests first: generic path unchanged; invalid/partial input clears old results; known interval endpoints; small samples; design gate; persistence/privacy/manual output preservation; version and foundation invalidation.
- [x] Observe the missing-evaluator failures, implement `venture_experiments.py`, dispatch and optional input metadata, then run the tests.
- [x] Add the three source-backed knowledge units and validate exact input-index preservation and truthful applied bindings.
- [x] Add a collapsed optional input group using the existing form, no default attestation; fix metric context rendering for non-currency metrics. Test real browser flows at 1280 and 390 pixels, including reload and invalid input.
- [x] Run affected backend regression selection, frontend tests/lint and an isolated-output build. Inspect browser screenshots. Obtain a read-only review and address concrete findings.
- [x] Record actual evidence and remaining full-goal gaps. Do not commit, push, deploy, or mark the complete objective achieved.

Final evidence is recorded in `docs/VENTURE_ARCHITECTURE_GOAL_AUDIT.md`. The
reviewer's reproduced invalid-input/ready-action defect was fixed and tested.
Numeric display rounds interval bounds outward; decisions use unrounded values.
Final UI puts the next action before metrics and collapses interpretation notes,
while retaining a visible unverified-data/no-launch caution.
