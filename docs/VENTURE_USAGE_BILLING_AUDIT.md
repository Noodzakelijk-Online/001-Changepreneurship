# Venture usage billing: exact usage and remaining acceptance gates

Inspected 2026-09-05 against the current worktree based on
`9344cfdeba972fe16908ac1c779d7556637bb0ad`.
Status: **exact usage locally demonstrated; overall billing and payment
readiness remain incomplete**.

Subsequent whole-backend and isolated native PostgreSQL/recovery verification
is recorded in the [2026-09-19–20 release-plan update](PRODUCT_RELEASE_PLAN.md#completion-work-and-verified-boundary--2026-09-19).
The dated evidence below does not supersede that newer candidate. No real
provider charge, hosted payment or production recovery acceptance is implied.

## Current exact-usage increment — 2026-09-05

The current source supersedes the historical whole-credit implementation
described below. `billed_credits_for` now preserves exact finite-decimal provider
cost x25 credits (EUR0.10 each), with no rounding or positive-action minimum.
Balances, caps, spend, charged credits and resulting balances use exact storage.
Token pricing stays rational through reservation, settlement and refund.

New usage receipts retain `actual_cost_eur_exact` and `attributable_v2`.
The old float cost remains a compatibility field, never the new pricing
authority. Existing receipts are marked `legacy_whole_credit` and are not
silently repriced. Legacy settlement replays refuse explicit repricing.
Fractional public amounts are exact strings; whole credit values remain numbers.
Privacy-export serialization preserves exact fractional values.

Direct local evidence:

- 100 separate EUR0.001 charges, with reload after each, consume exactly 2.5
  credits, equal to one EUR0.10 charge. Balance finishes at47.5 from50.
- Precise reservation/settlement returns unused value, repeated settlement is
  idempotent, and refund restores the starting balance and zero spend.
- Exact quote boundaries reject overruns even when their float mirrors match.
- The 320-test selected suite passed, covering amounts, migrations, pricing,
  credit service/recovery, provider failures and Stripe-local doubles.
- Additional extreme-rational SQL round trips reproduced two storage failures
  from Python's integer string digit limit; after exact Decimal rendering,
  28 focused tests passed. Input bounds and process-wide safety limits remain.
  This uses exact integer conversion, not Decimal arithmetic rounding; see
  [Python Decimal construction](https://docs.python.org/3/library/decimal.html#decimal.Decimal).
- Billing receipts now show EUR0.001 as such, retain every supplied exact digit,
  and identify historical float costs as approximate. Missing/invalid costs
  are not displayed as zero. Very long costs are available through disclosure.
- Checkout success/cancellation query parameters no longer assert financial
  receipt or absence of payment. Only backend-confirmed balances/receipts are
  financial records. Sixteen component-boundary Chromium checks pass at
  1280/390px, using controlled HTTP responses, not a real payment or auth flow.

Migration: new `exact_usage_amounts` revision follows `credit_purchase_reversals`.
Legacy integer balances and receipts survive tested SQLite upgrade/downgrade.
Downgrade refuses exact usage or fractional values before DDL. An SQLite
connection with foreign-key enforcement enabled is refused before batch table
replacement; offline connection setup and a foreign-key integrity check are
required. Subsequent disposable PostgreSQL migration evidence is recorded below;
runtime billing concurrency and recovery remain separate unverified gates.
No production or user database was migrated.

Remaining commercial gates: full purchase lifecycle/operator acceptance,
PostgreSQL runtime concurrency and recovery drills, authenticated real-API
browser verification, legacy pending reservation
operator reconciliation, and authorized provider/payment acceptance. The UI's
general error-state and all monetary edge-case acceptance also remain open.
No commit, deployment, real-provider call or payment was performed.

The expanded post-fix backend selection passed **442 tests**, with2,546
warnings in119.82seconds on isolated Python3.13.14/SQLite. It additionally
includes provider-readiness and production-configuration gates. Frontend unit
tests pass **199/199**; lint and the production build pass (existing509kB shared
bundle warning). An independent read-only review also checked102 extreme/random
exact SQL round trips with Decimal precision3 and no global safety-limit change.

That review exposed credit purchases mislabeled provider costs and mobile
overflow for long fractional account totals. Controlled browser regressions
reproduced both before repair. Purchase receipts now say Purchase amount;
account/receipt layouts preserve access to full values without horizontal
overflow. Long balance/cycle totals show an explicitly abbreviated preview and
a keyboard-operable disclosure for every exact digit, keeping the main view
readable. The real disclosure open/close interaction passes on both viewports.
These checks are display proof, not real payment acceptance.

## Subsequent cent-exact purchase reversal increment — 2026-09-05

New hosted checkouts explicitly retain `cent_exact_v2` on both the durable
intent and paid-credit receipt. Existing purchases retain `legacy_whole_credit`,
including late events and reused checkout obligations. Usage calculation
versions and purchase reversal versions are separate; neither is inferred from
the other. Unknown or mismatched purchase policies fail transactionally.

New reversals preserve every paid cent: EUR0.01 reverses0.1 credits and EUR9.99
reverses99.9 of a100-credit purchase. Cumulative refunds and overlapping dispute
holds are capped at purchased value. Released holds restore their exact value;
spent credits can produce an exact negative balance. Post-erasure releases
retain reconciliation obligations without recreating accounts or receipts.
Webhook inbox results and receipt JSON retain fractional amounts as strings.

The `exact_credit_reversals` revision follows `exact_usage_amounts`. SQLite
upgrade/downgrade/re-upgrade preserves historical whole-credit reversals and
provider cents. Checks still reject negative and over-purchase reversals. Both
new policy versions and fractional values prevent downgrade before DDL; FK-on
SQLite requires an offline migration connection. These tests do not establish
PostgreSQL migration or row-lock correctness.

Evidence: **469 selected backend tests passed**,3,029 existing/deprecation
warnings,224.91seconds on Python3.13.14 with isolated SQLite. The selection
includes16 new cent-exact lifecycle cases and11 migration cases. The original
12 lifecycle cases failed against the old implementation before the fix.
Historical whole-credit tests now explicitly select historical purchase
fixtures; the production default remains cent-exact. A read-only reviewer
independently ran23 earlier cases with no concrete blocker. Four subsequent
cases add pre-completion/replay, bad-policy rollback and post-erasure coverage.

Five native PostgreSQL16 tests subsequently passed in6.54seconds for both
exact migrations, unconstrained NUMERIC precision (including an extreme finite
fraction),100 exact debits, historical downgrade/re-upgrade and guarded
reversal downgrade. Each used a fresh test-owned schema in a dedicated,
loopback-only disposable PostgreSQL container. A first Docker attempt failed
at engine ping; after an authoritative missing-container check, the retry
started successfully. No other project/container or shared daemon was
restarted. The complete supported-baseline PostgreSQL migration-path test then
passed in521.11seconds. It exercises fresh bootstrap, migration advisory-lock
serialization, schema/model agreement, downgrade to the supported baseline,
upgrade of seeded historical records and each supported revision through
`exact_credit_reversals`. This is separate from runtime credit concurrency and
backup/restore acceptance, which remain open. The full backend run remains
separate from these migration results.

Provider behavior was checked against [Stripe refunds](https://docs.stripe.com/refunds)
and [dispute lifecycle](https://docs.stripe.com/disputes/how-disputes-work).
No real Stripe event, refund or paid provider call was sent.

Founder display: adjusted purchases no longer appear simply credited. Receipts
show purchased credits, partial/full reversal status, the exact credit
adjustment and net purchased credits (including zero), without rounding via
JavaScript Number. Six browser assertions reproduced the missing reversal
display before repair; a seventh caught a desktop unit-label line break.
The resulting24 controlled-HTTP Chromium checks pass at1280 and390px, with
screenshots inspected. These are component-boundary checks, not authenticated
real-API or payment-provider acceptance. Frontend unit tests remain199/199;
lint and the final build pass with the existing508.90kB shared-chunk warning.

The full backend run reached completion:2,566 passed,75 skipped,2 failed,
34,619 warnings in808.11seconds. One failure caught whole-valued Fraction
amounts turning into strings in privacy exports; exports now use the same
integer-or-exact-decimal-string contract as billing JSON. The other was a
release guard still expecting the old migration head; it now expects
`exact_credit_reversals`. These results are not a clean aggregate acceptance
claim. The first collection attempt needed the repository-pinned tree-sitter
parsers and PyYAML in the isolated test environment; no tracked dependency
files changed. The temporary test-only PostgreSQL container was stopped and
an exact-ID inventory confirmed its automatic removal, including its synthetic
in-memory database. No existing application database was removed.

Post-repair focused verification passed65 privacy, release-guard, exact-usage
and purchase-reversal tests (1,135 warnings,44.25seconds). The fresh full backend
rerun completed on2026-09-06: **2,568 passed,75 skipped,zero failed**, with34,624
warnings in805.28seconds on isolated Python3.13.14/SQLite. PostgreSQL URLs were
not set for this aggregate; the separately verified migration tests above do
not establish runtime concurrency or recovery. No backend source changed
during this rerun.

## Billing load-state repair — 2026-09-06

The real `/billing` route previously continued into its normal receipt/pricing
surface after a failed GET. Empty-array/object defaults then implied no usage,
unconfigured checkout and fallback prices. Successful HTTP responses with
missing fields could do the same; malformed receipt fields could crash React.

`src/pages/BillingPage.jsx` now separates usage loading/error from checkout
errors. A failed or invalid snapshot exposes an accessible error and an
explicit retry, never a fabricated empty history, balance or current price.
Retry performs a new read and replaces the error with the validated snapshot.
Only a valid empty list shows "No receipts to show." A checkout failure does
not erase already loaded receipt data or assert that the server performed no
payment action. `src/lib/billingSnapshot.js` validates consumed fields without
converting exact credit strings to binary numbers. Effect cleanup aborts its
read and checks the captured API session before accepting results, following
the [React cleanup pattern](https://react.dev/reference/react/useEffect#fetching-data-with-effects).

Paths in this section are relative to `changepreneurship-enhanced/`.

Verification:

- Twelve routed browser regressions failed before the first repair. Two more
  invalid refund/net-purchase amount cases reproduced a remaining crash path
  and were repaired before the final run.
- `playwright/tests/billing-load-state.spec.js`: **14 passed in21.7seconds**.
  Tests use the actual app route, auth context, onboarding gate and API client,
  with explicit HTTP fixtures for auth/onboarding/billing and no passthrough
  requests. They do not prove real login, API persistence or payment delivery.
- Desktop1280px and mobile390px screenshots inspected: readable heading,
  preserved checkout-return caveat, readable error, reachable retry, no
  horizontal overflow. No new visual design or artwork was introduced.
- Existing precise-cost/reversal component checks: **24 passed**, including
  sub-cent costs, exact long balances, legacy approximations, reversal amounts
  and zero net purchase credit. These also use HTTP fixtures.
- All199 frontend unit tests, ESLint and final Vite build passed; the existing508.90kB shared-chunk warning
  remains. Build/report/screenshot artifacts stay outside the repository.

The Browser plugin is absent; the installed repository Playwright browser was
used. Remaining billing acceptance includes rate-limit-aware retry UX,
owner/session changes while this page stays mounted, authenticated real-API
round trips, legacy pending-reservation reconciliation, PostgreSQL runtime
concurrency/recovery and authorized provider/payment/operator proof. This
increment does not close the full billing or production goal.

## Historical interim arithmetic audit (superseded implementation)

The remainder records the earlier float-boundary repair and the defects that
motivated the current migration. It is not a description of today's usage
calculation. Its test counts are historical, not cumulative proof.

## Required outcome

The active goal requires aggregate attributable token usage with the agreed
2.5x cost multiplier, without subscription tiers. Internal credit units must not
silently change this commercial rule. Local simulations are not provider or
Stripe acceptance.

## Direct source evidence

Paths below are relative to `changepreneurship-backend/` unless noted.

| Boundary | Evidence and limitation |
| --- | --- |
| Provider price | `src/services/token_pricing.py` reads configured positive finite EUR input/output prices per million tokens; missing/invalid pricing blocks quotes. Operator configuration is not independent verification of the provider's current invoice or exchange rate. |
| Reservation | `src/routes/ai_routes.py` quotes the prepared prompt and bounded output, then `credit_service.charge` checks balance/cap before dispatch. Consent, ownership and stop conditions are rechecked before provider contact. |
| Usage | The insights route checks reported metering, computes input/output cost, and settles a reservation. Missing/unverifiable usage or fallback follows the refund path. This audit exercises doubles, not real provider reports. |
| Receipt and recovery | `src/services/credit_service.py` persists the charge, returns unused reservation credits, fences in-flight/recovering results and handles refunds. Selected tests cover cache/publication failure, erasure and retry boundaries. SQLite tests do not prove PostgreSQL locking. |
| Commercial rule | `src/models/credits.py:billed_credits_for` applies 2.5 then rounds half-up to whole EUR0.10 credits, with at least one credit for any positive cost. These per-action rounding and minimum rules are not exact aggregate-cost multiplication. |
| Public statement | `src/routes/billing.py` and frontend `src/pages/BillingPage.jsx` describe actual cost x2.5 but do not disclose the minimum/rounding discrepancy. Updating prose alone would not satisfy the goal. |
| Subscription boundary | `/billing/usage` returns attributable-usage receipts, not tiers. The legacy `/billing/subscription` GET is a compatibility alias for the same shape. This is not an exhaustive proof that no obsolete tier logic exists elsewhere. |

## Reproduced defect and repair

The old float intermediates produced these errors:

| Input tokens / output tokens | Input / output EUR per million | Correct provider cost | Old provider cost | Old / corrected whole credits |
| --- | --- | --- | --- | --- |
| 100,000 / 0 | 4.6 / 1 | 0.46 | 0.45999999999999996 | 11 / 12 |
| 0 / 100,000 | 1 / 8.2 | 0.82 | 0.8199999999999998 | 20 / 21 |

`Fraction` preserves configured decimal prices during multiplication, addition
and division. The result converts to float once at the existing interface.
This does **not** replace float database storage with exact financial storage.
No epsilon or arbitrary rounding adjustment is used. A read-only second review
found no blocker in this scoped repair, but verified a remaining boundary:
100,000 tokens at a rate of `4.59999999999999999` still become float `0.46`
and12 credits even though the exact cost is just below that threshold. The
precision-preserving billing migration below must remove this limitation too.

The regression table also covers combined input/output costs and counts just
below/above the first boundary. The SQLite integration reserves23 credits,
settles twice to 12 credits without a second refund, then refunds exactly once
to restore the 50-credit introductory balance and zero monthly spend.

Verification:

- Before patch: four numeric cases failed; the independent ledger test failed
  because actual settlement was11 credits rather than12.
- After patch: **322 passed, 1,314 warnings, 102.08seconds**, Python3.13.14,
  isolated SQLite, no real provider/payment calls.
- Modules: `test_token_pricing`, `test_usage_billing`, `test_credit_service`,
  `test_credit_reconciliation`, `test_unmetered_llm_guards`,
  `test_llm_client_provider_pin`, `test_insights_provider_failure`,
  `test_ai_rate_limit`, `test_ai_insights_confidence`,
  `test_provider_readiness`, `test_production_config`.

## Next required commercial work (not implemented by this repair)

For EUR0.001 provider cost the strict requested price is EUR0.0025; the current
minimum bills EUR0.10. Repeating this across many small calls compounds the
difference. Merely fixing floating-point arithmetic cannot resolve it.

The next billing change must preserve precise attributable amounts across
actions and settlement rather than impose a new minimum or round each action.
It needs a reviewed migration for balances, reservations, monthly caps/spend,
ledger entries, purchase reversals, refunds and detached/erased-owner records.
Historical charged amounts must remain historically true; this audit does not
authorize retroactive financial adjustments or invent exact historical usage.

Required verification includes cumulative small calls versus an equivalent
single call, no-charge cached/zero-cost work, partial settlement, repeated
settlement/refunds, concurrent workers, caps, insufficient balance, erasure,
reconciliation, purchase refunds/disputes and migration upgrade/recovery.
Receipts and UI must display the resulting actual rule accurately. PostgreSQL
and authorized live provider/payment evidence remain separate requirements.

No real balances, historical receipts, provider prices, secrets, checkout
settings or deployments were changed during this audit.
