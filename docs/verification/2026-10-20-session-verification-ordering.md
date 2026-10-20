# Session-verification loading and result ordering — 2026-10-20

Status: bounded client repair; **not full release acceptance**.
Baseline `ec529e0d684ed8221a39ffc43171105a1ed36d0c` plus this increment.
Robert's light-only restriction remains active. No package or tool download,
browser, container, app server, real database, provider/payment or build ran.

## Actual defect and repair

The previous ownership repair protected replacement tokens, but an older
verification could still finish loading for a newer verification. Overlapping
same-token retries could also overwrite newer profile/availability results.
Accepted login, registration or logout did not independently finish initial
loading, so they could remain dependent on an unrelated pending verification.

The initial native11-case loop reproduced **8 failures /3 passes**,45.0291ms.
Adding only service-level verification ordering reduced this to **5 failures /
6 passes**,61.9095ms: UI loading and auth-transition ownership still failed.
Both layers were necessary; no assertion was removed to obtain green results.

- The service increments an instance-local verification sequence on each
  verification invocation and rechecks it after the common request handler,
  before applying old profile data or returning an obsolete availability result.
- AuthProvider uses a stable instance-local ref sequence. A newer verification,
  accepted login/registration, current logout, session-invalidation event or
  initialization-effect cleanup supersedes an older UI continuation.
- Only the current UI verification can finish its loading state or apply its
  result. Accepted auth transitions finish loading themselves, rather than
  waiting for an obsolete request. Stale logout remains unable to clear a
  replacement verification's loading state.
- Initialization cleanup fences the old effect's UI continuation, including
  the controlled setup-cleanup-setup replay. It does not abort network requests.
- A current-token401 remains authoritative even if produced by an older
  verification: common response handling still invalidates the session before
  sequence suppression. Ordering must not hide a real authorization failure.

The existing token/generation fences, expiry handling, storage fallback, safe
unreadable-response failure and unavailable-session recovery remain in place.
Only invocation ordering is added; this does not establish server snapshot
timestamps or change cookie/authentication policies. No timeouts are relaxed.

The approach follows React's guidance on [ignoring obsolete effect results and
running cleanup](https://react.dev/reference/react/useEffect) and
[persistent refs](https://react.dev/learn/referencing-values-with-refs). These
primary docs were checked through Context7. Rendering remains driven by state
setters; the ref is only an ownership fence, not a rendered loading value.

## Final bounded verification

Node26.12.0,64MiB JavaScript heap, concurrency1/single process,10s test timeout,
TAP output. Total RSS was not measured. The new18-case module executes the
actual service/request path and extracted production AuthProvider callbacks/
initialization effect with controlled fetch, storage and state setters.
It includes current success/unavailable/no-token/401 controls, late same-token
401, older transport failure, auth transitions, stale logout, cleanup and
setup-cleanup-setup replay. It is not mounted React or a real Strict Mode run.
Existing auth/logout harnesses were updated to supply the added ref/setter;
their current-transition expectations now also assert loading completion.

From the frontend directory, using the explicitly selected current Node:

```powershell
$options = @('--max-old-space-size=64', '--test', '--test-concurrency=1',
  '--test-isolation=none', '--test-timeout=10000', '--test-reporter=tap')
& $node @options src/contexts/auth-verification-ownership.test.js
$stateFiles = @(rg --files src/contexts src/hooks src/services src/utils -g '*.test.js' | Sort-Object)
& $node @options @stateFiles
$pageFiles = @(rg --files src/components src/pages -g '*.test.js' | Sort-Object)
& $node @options @pageFiles
```

- Eight-file focused auth/transport/storage selection: **107 passed**,411.1329ms.
- Preselected27 state/helper files: **180 passed**,892.4067ms.
- Preselected66 component/page source/helper files: **228 passed**,1139.3761ms.
- Each final run:0 failures/cancelled/skipped/todo, exit0. Selections overlap;
  do not sum them into a distinct full-suite total.
- A bounded read-only specialist found no actionable introduced defect. That
  inspection is not browser execution, independent penetration testing or a
  formal whole-branch/specification audit.

Raw reports remain outside Git. SHA-256:

| Artifact | SHA-256 |
| --- | --- |
| Original RED | `90e82d71106a44d59d852f1c422ca88d157483260d43d3da11874368d30b94b6` |
| Service-only intermediate RED | `0f35196afeb95a17c54f83445713b799b5028172fc9c721fd5a6ac1594e06b97` |
| Focused GREEN | `90e9e90cf9c4378be614e16524a3d0ff380d7b76b2fa7644bbc517734d6926db` |
| State report | `09367382b35aa6f330b320d5d0dfb621e0dff5e67945b8570a87c4fdc45e863b` |
| Component/page report | `389798d1f4a9d390e42bf1b758b34e9c6bb2e67d3294d506f8fde2803ecb375f` |

## Release boundary

The specific client loading/ordering defect is repaired at these controlled
seams. This does not prove real rendered loading/remount/event timing, browser
cookie ownership, cancellation, erasure, server revocation, complete malformed
auth/domain-receipt validation or all auth interleavings. Already dispatched
requests are not undone. Browser and full integration acceptance remain open.

The original Linux6475/6 and PostgreSQL144/2 results, hard AI deadline, normal
frozen dependency/lint/build, current-image/security, full venture architecture
and business-plan/product/operator acceptance still require their existing
gates. No main/inspection promotion or deployment occurred. Portable tools are
the previously approved current versions, not a new system installation; the
recurring version heartbeat stays paused.
