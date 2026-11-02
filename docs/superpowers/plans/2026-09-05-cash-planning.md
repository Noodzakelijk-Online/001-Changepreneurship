# Cash planning implementation plan

> Execute inline with test-driven development and verification-before-completion. Preserve existing work; no commit, push, deployment or provider calls.

**Goal:** Give the finance component an actionable, persisted cash scenario without mistaking profit or a positive final balance for liquidity throughout the period.

**Architecture:** A private Decimal evaluator feeds the existing component composer and owner-scoped record. The existing result panel reads scenario-specific labels and null explanations. Foundation review continues to invalidate on finance facts changing.

**Tech stack:** Flask, SQLAlchemy, Python Decimal, React, existing Playwright.

**Spec:** User goal-objective.md, finance component 34, common living record and hidden analytical methods. This increment does not complete finance, all MBA knowledge, billing or production acceptance.

## Contract

Inputs: currency, opening unrestricted cash, recurring monthly receipts/payments, one-off payment at month 0, minimum reserve, integer planning months 1–60. Monetary inputs are plain nonnegative decimal strings up to 1e12, at most six decimals. No automatic imports from profit or unreceived funding.

Let A = opening − one-off, D = receipts − payments, C(m) = A + mD.
Ending cash = C(H). Peak reserve gap = max(0, reserve − min(A,C(H))).
First breach is month 0 when A < reserve; otherwise the first month-end strictly below reserve, or null outside H. Equality is safe. Funded whole months are capped at H; initial shortfall gives 0. All metrics use exact strings or semantic nulls.

## Tasks

- [x] Add API tests that fail on the missing evaluator: equality at month 4 (1000, receipts100, payments300, reserve200), breach at month5, immediate shortfall despite recovery (150,200,100,oneoff200,reserve100,H3), decimal precision, malformed inputs, persistence, privacy and invalidation.
- [x] Run `python -m pytest tests/test_venture_cash_planning.py -q` against isolated test settings; confirm failures come from absent calculations.
- [x] Implement `src/services/venture_cash.py::evaluate_cash(values)` and `CASH_INPUTS`; dispatch finance_capital in the knowledge catalog and compose specification. Return peak gap-driven next action and explicit timing limitations.
- [x] Make the result panel use optional `metric_labels`, `metric_notes` and `scenario_period`, preserving economic unit wording.
- [x] Exercise real API save/reload/invalid-input flows at desktop and mobile in `playwright/tests/venture-cash.spec.js`. Verify semantic null display and no horizontal clipping.
- [x] Run cash, economic, foundation, architecture and route-contract regressions; frontend tests/lint/build; request read-only review. Record exact evidence in the full-goal audit.

## Boundaries

This constant monthly scenario is not an accounting ledger, tax calculation, funding commitment, intramonth payment calendar or proof of solvency. Month 0 is immediately after the one-off payment. Founder inputs remain assumptions. The richer source-backed concept library and variable monthly scenarios remain required work under the unchanged full goal.
