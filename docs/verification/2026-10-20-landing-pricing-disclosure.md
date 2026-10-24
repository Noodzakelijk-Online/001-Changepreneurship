# Bilingual landing pricing disclosure — 2026-10-20

Status: focused source/unit checks passed; not rendered or release acceptance.
Baseline: `d2362af587630e545c5f5653e1bd2533ec3a6ef1`.

## Change and source of truth

The English and Dutch cost FAQ answers in `LandingPage.jsx` now explain the
existing policy: actual attributable provider-token cost multiplied by 2.5,
no minimum charge per new workflow, prepaid credits, and prior review of the
estimate/maximum debit with explicit approval. Both answers retain the
no-subscription disclosure and direct readers to the current quote and terms.

This changes two copy strings, not billing calculations, approvals, provider
calls, component layout or subscriptions. The policy was checked against
`changepreneurship-backend/src/models/credits.py` (`MARKUP_MULTIPLIER = 2.5`)
and `docs/VENTURE_USAGE_BILLING_AUDIT.md`. Historical settlement behavior is
unchanged. Existing quote validation and cost-approval source contracts are
included in the focused checks; no live paid workflow was exercised.

## Actual verification

The new six-case `landing-pricing.test.js` reads the actual landing-page
initializer, applies the component's locale merge order, compares both FAQ
multipliers with the backend constant, and checks the formula, no-minimum and
approval disclosures. It also checks that the FAQ renderer uses that data.
This is a source-data contract, not JSX execution or a browser test. The VM
evaluates the repository's trusted static initializer with icon stubs; it is
not a sandbox for untrusted input.

Native Node **26.12.0** ran with a 64 MiB JS-heap limit and test isolation off
to avoid per-file child processes. No dependency installation was needed.
The official [Node release index](https://nodejs.org/dist/index.json) was
checked for the stable version. System installations were not modified.

From `changepreneurship-enhanced`, using that isolated Node binary:

```text
node --max-old-space-size=64 --test --test-concurrency=1 --test-isolation=none src/components/landing-pricing.test.js
```

Before the copy change: **2 passed / 4 failed**, six tests, 53.9269 ms.
The four failures were the missing formula and maximum-debit/estimate
disclosures in each language, not test-harness failures.

```text
node --max-old-space-size=64 --test --test-concurrency=1 --test-isolation=none src/components/landing-pricing.test.js src/components/landing-copy.test.js src/components/landing-responsive-navigation.test.js src/lib/aiUsageQuote.test.js src/pages/ai-insights-cost-approval.test.js
```

After the copy change: **13 passed / 0 failed**, no cancelled/skipped/todo,
1026.8152 ms. This comprises 12 registered unit/source tests and one file-level
test containing actual top-level approval-contract assertions. The selections
overlap the six new cases; do not sum their totals.

Raw logs remain outside Git. SHA-256:

- RED: `3d83682f6c826e96f3f5a1f1e07540b70e3135a46f15caa738f59c55a1f0d1da`
- GREEN: `afac7e58b32c1081affc307cdd50c6daae658d6fa0f4162db5285b68cbc3911e`

## Limits and next gate

Robert requested light checks while RAM was constrained. No browser, rendered
FAQ/locale interaction, full frontend suite, lint, production build, container,
database, paid provider or payment verification was run for this increment.
No generated assets were hand-edited; a rebuilt candidate and rendered checks
remain required. No coverage percentage is claimed.

The earlier broad and PostgreSQL failures remain open. This checkpoint cannot
satisfy the conditional approval to promote inspection to main. Main and
inspection were not merged; deployment and the paused version heartbeat are
unchanged. The frontend testing skill informed the source-only scope; its
rendered-validation path remains pending under the light-check constraint.
