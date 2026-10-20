# AI quote eligibility consistency — 2026-10-20

Status: focused source/unit checks passed; not browser or payment acceptance.
Baseline: `324bd714f63a1b7f25deed8b6a2017a9067a54e6`.

## Reproduced gap and repair

Three new tests failed against the actual `reviewAiUsageQuote` function:
positive eligibility flags could contradict an insufficient displayed balance,
an insufficient monthly allowance, or an exceeded action cap without either
blocking or an explicit approval requirement. The existing `CostApprovalState`
uses `reviewed.valid` in its approval-button guard, so rejecting such a quote
feeds the existing invalid-quote alert/disabled-approval path. No rendered
interaction was run to establish that UI result independently.

Missing relational checks, floating-point rounding and locale parsing were
ranked hypotheses. The zero-balance reproduction ruled out a rounding-only
cause; the function checked amount types and flag types, not their consistency.
This is defensive rejection of contradictory API data, **not evidence that
the current backend produced such a quote or allowed an unauthorized charge**.
The backend quote builder already compares these values, signs the approval
token and rechecks authorization/affordability before provider dispatch.

The frontend now rejects a positive `sufficient_credits` claim contradicted by
`credit_balance < max_billed_credits`, or a positive `within_monthly_cap` claim
contradicted by an insufficient non-null remaining monthly allowance. An
exceeded per-action cap must be blocked or explicitly require cap approval.
Server denials stay denials: a false eligibility flag remains a valid blocked
quote and is never upgraded by client arithmetic. Explicitly approvable cap
overrides remain supported. Currency, token and malformed-amount guards stay.

The private comparator uses bounded nonnegative decimal strings: normalize
leading whole-number zeros, compare integer lengths/digits, then zero-pad and
compare fractional digits. It never rounds through `Number`, uses locale text
for arithmetic, or changes the existing 12,000-character amount limit.
No backend, signed token, credit policy, rate, charge or settlement code changed.
Price-to-credit conversion is not newly certified by this consistency guard.

One existing monthly-cap fixture now correctly sets the server denial flag
when its remaining allowance is below the quote. Its assertion still requires
a valid, blocked quote. The shared synthetic quote's EUR fixture was corrected
from0.001 to0.0125 for0.125 credits at the existing0.10EUR credit value.

## Actual checks

Isolated native Node **26.12.0** was verified with `--version` and the official
[release index](https://nodejs.org/dist/index.json). The built-in runner used
a 64 MiB JS-heap limit and `--test-isolation=none`, without dependencies or
child test processes. No installation or global tool change occurred.

From `changepreneurship-enhanced`:

```text
node --max-old-space-size=64 --test --test-concurrency=1 --test-isolation=none src/lib/aiUsageQuote.test.js
```

Before implementation: **3 passed / 3 failed**, no cancelled/skipped/todo,
29.2431ms. All failures were actual `valid: true` versus expected `false`,
not import/harness errors. An initial related selection passed13 cases after
the fix, before adding the exact-comparison boundary/oracle cases.

```text
node --max-old-space-size=64 --test --test-concurrency=1 --test-isolation=none src/lib/aiUsageQuote.test.js src/lib/billingAmounts.test.js src/lib/billingSnapshot.test.js src/pages/ai-insights-cost-approval.test.js src/components/landing-pricing.test.js
```

Final result: **21 passed**, zero failures/cancelled/skipped/todo,129.8123ms.
There are20 registered cases and one file-level case with real top-level
approval-contract assertions. Five cases were added: three regressions plus
two comparison tests. These include14 exact boundary vectors across both
locales and balance/monthly checks, plus64 deterministic comparisons against
an independent18-decimal scaled-BigInt oracle and preservation of denials.
Leading zeros, equality, different integer widths, values beyond safe integer
precision,300-place fractional gaps, zero and maximum-length inputs are covered.
Internal vectors are not additional registered cases; selections overlap.
No coverage percentage is claimed.

Independent read-only review found no actionable issue in the comparator,
preserved server denials or compatibility with backend per-action-cap
semantics. That review performed no tests or rendered/provider/integration run.

Raw reports remain outside Git. SHA-256:

- RED: `8203fea55d87ecbeb0e1f880851ff40c91ff8111aa2b601e7ad00551e85cebfa`
- Initial13-case GREEN: `369b7d82e7095244dd3a48401287c004a5f334ecf6f6aaf51e9e0c9b290526aa`
- Final21-case GREEN: `1679d8dc9d745f38d94de08a5cc0569b5658d7228f491553d626fab1456be547`

## Remaining acceptance

Robert's light-only instruction remains active. Browser plugin/skill is absent;
no Playwright fallback, browser/server, lint, production build, full frontend
suite, container, DB, provider or payment run was started. The frontend-testing
skill's rendered-validation loop remains pending under that constraint; do not
substitute source-contract checks for rendered behavior. Context7/MDN informed
the string comparison/padding and precision considerations.

The complete candidate, hard whole-operation AI deadline, Linux/PostgreSQL
failures, image/license/SBOM gates and live/operator requirements remain open.
Main promotion and deployment remain conditional/unperformed. The daily
version heartbeat stays paused; no perpetual-updating guarantee is claimed.
