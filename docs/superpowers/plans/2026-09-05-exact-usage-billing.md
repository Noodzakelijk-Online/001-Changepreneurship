# Exact usage billing implementation plan

**Goal:** Aggregate attributable usage at exactly provider cost x2.5, without a
per-action whole-credit floor, while retaining historical financial truth.

**Architecture:** Exact rational arithmetic for finite decimal prices; native
unconstrained NUMERIC in PostgreSQL and exact decimal text in SQLite. Public
fractional credit values use decimal strings; whole values remain integers.
Historical receipts keep their original charged credits and float cost. New
receipts also store exact provider cost and an explicit calculation version.

**Tech stack:** Python, Fraction, SQLAlchemy2, Alembic, existing Flask API and
React billing UI. No new dependency or real payment/provider action.

**Spec:** `docs/VENTURE_USAGE_BILLING_AUDIT.md` and the unchanged full user
objective with SHA256 E544BD898FDDA45EBB0D5CA5FDF7BB1FA7AEBAF28D88AFF4316627CF7E882BBD.
This plan addresses the billing requirement, not the entire venture goal.

## Invariants

- A split series and an equivalent single usage have the same total charge.
- Reservations block unavailable balance/cap before cost; settlement cannot
  increase the approved exact cost or token bounds.
- Zero remains free. No positive usage becomes a whole-credit minimum.
- Settlement, refunds, retry recovery and erasure preserve exact balances.
- Do not rewrite historical charged amounts or infer lost provider precision.
- No destructive rollback after exact usage has been recorded.
- Existing Stripe signature, identity, idempotency and lock order stay intact.
- Keep all unrelated work; no commit, push, deploy or real database migration.

## Task 1: Exact monetary representation and persistence

Files: new `src/utils/exact_amount.py`, `tests/test_exact_amount.py`;
`src/models/credits.py`; new Alembic revision and migration tests.

- [x] Write failing arithmetic/SQL round-trip tests for 0.001 provider cost,
  0.025 credits, a 50-credit balance reduced by100 such actions, very precise
  decimal input, malformed/non-finite values and fractional rollback refusal.
- [x] Implement `exact_amount(value) -> Fraction`,
  `decimal_amount(value) -> str`, `public_amount(value) -> int | str | None`,
  and `ExactAmount` SQL type. Reject non-terminating decimal rationals, booleans,
  non-finite values and unbounded input sizes; never round accepted values.
- [x] Convert balance/cap/spend and billed/balance-after columns to exact
  storage; add exact cost/calculation-version receipt columns.
- [x] Migrate old integer values without repricing. Test upgrade and guarded
  downgrade on disposable SQLite and PostgreSQL when available.

## Task 2: Live metered path and financial recovery

Files: `src/services/token_pricing.py`, `src/services/credit_service.py`,
`tests/test_token_pricing.py`, `tests/test_credit_service.py`,
`tests/test_credit_reconciliation.py`, insights-provider tests.

- [x] Make token costs exact through reservation and settlement, not only
  before a float conversion. `billed_credits_for(cost)` returns exact cost x25.
- [x] Test100 charges at cost0.001 consume2.5 credits, the same as one0.1 call;
  reload between calls. Test refunds/repeated settlement restore precise value.
- [x] Compare settlement against exact reserved cost. Legacy receipts are not
  repriced by settlement replay; they require explicit reconciliation. Record
  `attributable_v2` only for new usage entries.
- [x] Serialize fractional credit amounts as decimal strings on success and
  error paths; never silently cast to whole credits or binary float.
- [x] Run pricing, credits, recovery, provider failure, consent/cache, erasure,
  production-config and Stripe regression selections. Update only assertions
  whose old whole-credit minimum/rounding expectations are intentionally retired.

## Task 3: Purchase reversals and operator acceptance

Files: credit/Stripe services, reversal models and migration tests, PostgreSQL
billing boundaries, billing UI/tests and operational documentation.

- [x] Preserve cent-precise paid-value reversals in fractional credits; review
  historical purchase policy separately so old processed events are not repriced.
- [x] Exercise partial/full refunds, dispute release, overlap, late events,
  negative balances and erased-owner obligations with exact amounts.
- [ ] Display fractional balances and exact receipt amounts intelligibly; keep
  Stripe checkout in whole purchase credits and one-time hosted mode.
- [ ] Verify migration/recovery and real-API billing browser flows. Update
  full-goal audit with precise evidence and remaining external acceptance gates.

Execution remains local. No task is complete merely because this plan exists.

## Verified increment

The exact amount/service/migration selection passed 320 tests. SQLite migration
tests preserve legacy values, reject fractional downgrade before DDL, and
reject an FK-enabled SQLite batch connection before destructive recreation.
At this earlier checkpoint PostgreSQL migration/locking and recovery remained
unverified. Subsequent migration evidence below closes Task1's cross-database
migration gate, but not runtime concurrency/recovery.

Two additional accepted extreme-rational storage regressions failed at Python's
integer string safety limit before repair; 28 focused tests then passed without
changing that process-wide safety limit. Fractional privacy exports are exact.

The billing UI now retains sub-cent and precise receipt costs, explicitly labels
historical float costs approximate, and never treats a checkout return URL as
payment confirmation. Controlled-HTTP component browser tests pass 16 checks at
1280 and 390px. This is not the planned authenticated real-API or Stripe proof.
New purchases now use cent-exact reversals with an independent durable policy
version; historical purchases retain whole-credit reversal arithmetic. The
`exact_credit_reversals` migration and16 lifecycle/11 SQLite migration cases
cover partial/full/replayed/early/late refunds, released and overlapping holds,
spent balances, erased owners and mismatched policies. The expanded selection
passes469 tests. Five native PostgreSQL16 exact migration/storage/downgrade
tests subsequently passed in6.54seconds on a separate disposable test
container. Supported-baseline migration, concurrency/recovery, real-API
browser and operator gates are not established by these five focused checks.

The complete supported-baseline PostgreSQL migration path subsequently passed
in521.11seconds, including bootstrap, the advisory fence, model/schema checks,
preserved seeded records and every supported upgrade revision to the new head.
Runtime credit concurrency, backup/restore and real-API/operator acceptance are
still separate requirements.

The complete backend regression rerun finished on2026-09-06 with2,568 passes,
75 skips,zero failures and34,624 warnings in805.28seconds on isolated
Python3.13.14/SQLite. This closes Task2's local regression selection, not its
separate PostgreSQL runtime or real provider acceptance gates.
