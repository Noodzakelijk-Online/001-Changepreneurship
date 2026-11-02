# AI Insights: non-retryable execution and honest waiting — 2026-10-23

Increment after `88eee9feab797996b1d1659f8a6a3bd11ba67de0`. This is scoped
source/callback verification, not browser, backend, production or full release
acceptance. The full recovered 44-component/13-foundation scope remains active.

## Defect and change

The actual AI Insights page ignored the backend's `retryable: false`,
`execution_status: pending` and `reconciliation_required: true` metadata. It
converted these into a generic error and offered a generation Retry button.
That was a misleading, unsafe request path; it is not proof of duplicate
provider dispatch or charging, which backend guards may still prevent.

The page now classifies execution uncertainty, credit reconciliation and
explicit non-retryable responses before accepting a report or a new quote.
Those states use fixed NL/EN messages and a link to the existing owner-only
execution observations in consent settings, not a generation Retry button.
Raw server/provider/transport details and arbitrary copy keys do not enter the
new waiting view. It does not claim a running task for every non-retryable
response, successful cancellation, no charge or a refund.

A synchronous gate prevents double-click concurrent requests and latches a
blocked result for the same mounted owner/session page. Ordinary confirmed
quote, consent, credit, cooldown and explicitly retryable paths remain in place.
Old-session/stale responses are discarded before classification. The existing
owner/session-keyed component keeps owners' page state separate. Locale changes
translate keys at render time and do not restart requests.

Lost responses to an approved request are not treated as proof that work did
not run. Approved transport exceptions, HTTP408/5xx without explicit retry
permission, unreadable successful JSON and successful responses with no report
show unknown-outcome guidance. The local approval context comes from the
initiating callback, not a wire-provided flag. Shared API handling is unchanged.
Known pending/reconciliation/explicit-denial metadata retains priority.

The status link is read-only observation, never cancellation, reconciliation,
refund or retry authority. Later clear/status/success/quote/cooldown observations
cannot unlock the same page's latched request. There is no polling, automatic
resubmission, speculative refund, new TTL or provider/backend/schema change.

## Verification

Portable Node26.12.1, serial execution, existing approved offline Zod only:

- 26 new checks pass. They exercise the real extracted application callback,
  controlled setters/transport, the pure gate/classifier, conflicting metadata,
  double-click suppression, approved network loss, stale/owner changes and
  unchanged authentication/credits/consent/quote paths. These are callback tests,
  not a React mount or live API/provider test.
- Native `Response` parsing through the real `api.js` plus that callback covers
  proxy HTML503, truncated JSON502, JSON500 without retry policy, HTTP408,
  readable HTTP200 object/null/array without a report and bodyless HTTP204.
  Every approved uncertain case sends only once in the controlled test.
- The proxy/server-error regression initially returned **17 passed/4 failed**:
  those four cases still produced the generic error. After adding local approved
  context classification they pass. An earlier first test run failed because
  the new helper did not exist; that missing-module result alone is not a
  behavioral reproduction.
- Targeted final selection: **96 passed/0 failed/0 skipped/0 cancelled**,
  including existing API parsing, owner/session, consent and privacy regressions.
  This overlaps the full selection and must not be added as distinct coverage.
- Full final serial selection: **975 tests;974 passed;1 failed;0 skipped;
  0 cancelled**. The real Vite→PostCSS→Nano ID dependency-graph test still fails
  with `Cannot find module 'vite/package.json'`. No waiver, stub or skipped gate.
- Six JS/JSX source identities (five changed files plus unchanged `api.js`) were
  captured before/after both final Node runs and remained identical. The same
  files pass tree-sitter JavaScript/JSX parsing in the existing network-disabled,
  nonroot, read-only256MiB image; exit0/no OOM. This is syntax proof, not lint,
  build, React lifecycle, layout, accessibility or rendered language acceptance.
- A separate read-only source review found the proxy-response hole, then found
  no additional concrete issue in the revised increment. It is not an
  independent production audit or runtime verification.

Evidence is outside Git in `cp-insights-retry-light-20261023-qa01`:
`targeted.json`/`.log`, `full.json`/`.log`, and syntax container
`cp-insights-retry-syntax-20261023-qa01`. No frontend graph/browser installation,
new browser service, paid request, retained data or production service was used.

## Remaining acceptance and authority

The gate is deliberately not durable idempotency. Navigating away, reloading or
opening another tab creates a new page instance; backend-owned request/approval
identity and cross-remount/replay protection remain a release requirement.
This increment does not prove absence of duplicate charging or fix the entire
AI ingress/pool lifecycle. A plain read-only status cannot settle a reservation
or authorize another metered request.

Browser plugin not available; no Playwright fallback/new frontend environment
was started under the retained light-check restriction. The required rendered
flow remains: AI Insights request/approval → pending/uncertain result → localized
waiting view without generation Retry → owner-only status navigation. Verify
desktop/mobile NL/EN, focus/live-region behavior, repeated clicks, real request
counts, owner/session switch and navigation/reload with a controlled API.

Exact frontend graph, lint/build, full backend/PostgreSQL/migration/restore,
dependency/license/SBOM, hosted CI, provider/payment, public owned-ingress
activation, durable approval identity and operator/privacy acceptance remain
separate gates. Earlier backend evidence remains separately dated, not rerun
or re-counted here. Main and inspection remain separate; no promotion,
deployment, permissions change, cleanup or maintenance activation follows.
