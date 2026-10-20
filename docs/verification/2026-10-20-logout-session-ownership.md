# Logout completion belongs to its initiating session — 2026-10-20

Status: client-side race repaired with bounded source/callback proof;
**not browser, backend or full-release acceptance**.
Baseline: `2b28a741ad5aa7376d21a21bdfb78d961e1400a0` plus this increment.
Robert's light-only restriction remains active.

## Actual failure and correction

The real frontend API service unconditionally cleared local authentication when
an older logout finished. Replacing the session while its controlled transport
was pending lost the newer token/profile. The AuthProvider callback separately
cleared user/auth state in its own `finally`, and navigation consumers acted
unconditionally after awaiting logout. No live account or server was used.

The unchanged-source RED run reported **12 failed /3 passed**,104.9972ms:
six API-level and six actual AuthProvider-callback replacement cases failed,
while ordinary current-session logout controls passed. Cases cover success,
401 and rejected transport, with different tokens and a cleared/recreated
identical token. Fixing only the service yielded **9 passed /6 failed**,
77.7013ms: the six UI-callback cases still failed. This independently exposed
both cleanup boundaries rather than treating an API-only pass as sufficient.

The service now captures the initiating token/generation and clears only while
that session is current. The AuthProvider callback independently preserves a
replacement session's UI state and returns `{ stale }`. Ordinary logout still
clears local state, including after a network failure or an authoritative401.
This does not claim server revocation succeeded during a transport failure.

All six UI consumers check the stale result before their follow-up navigation
or dropdown update: primary/legacy navigation, profile menu, password-change
reauthentication, onboarding and workspace-account switching. Primary navigation
also captures the click's session before dispatching an unsaved-draft confirmation;
a delayed confirmation cannot begin logout for a replacement session. The
invitation page releases its switching indicator when a request is superseded.

A separate diagnostic executed the original committed primary-navigation
callback with a controlled stale logout result: it still navigated to `/login`
and failed the required empty-navigation assertion. The committed replacement
callback tests exercise the corrected behavior. No Git executable/result is
mocked for obtaining that original callback; no source file was reverted.

## Verification actually performed

Native Node26.12.0. Its version matched the newest stable entry in the freshly
read [official release index](https://nodejs.org/dist/index.json), dated
2026-10-14, `lts: false`. No dependency/tool install or global setting changed.

The new test imports the actual API singleton with an isolated module identity,
uses controlled `fetch`/storage, and executes callback bodies read from the
actual AuthProvider and SideNav source with controlled state/navigation functions.
It does not copy a replacement logout algorithm. **This is not React rendering**:
JSX, effects, browser storage/cookies and router behavior are not executed.
Five additional consumers have source-order contracts, not runtime page proof.

All runs used concurrency1, same-process files,10s test timeout and TAP output:

```powershell
node --max-old-space-size=32 --test --test-concurrency=1 --test-isolation=none --test-timeout=10000 --test-reporter=tap src/services/__tests__/api-logout-session-race.test.js src/services/__tests__/api-session-and-error-contract.test.js src/contexts/auth-context.test.js src/contexts/auth-session-state.test.js
```

- Expanded focused selection: **28 passed**,198.7109ms, no failures/cancelled/
  skipped/todo. Includes20 new cases plus existing auth/error contracts.
- Preselected22 state/hook/service/utility files: **92 passed**,967.4887ms,
  no failures/cancelled/skipped/todo,64MiB JS-heap ceiling.
- Preselected66 component/page source/helper files: **228 passed**,3427.3644ms,
  same zero-failure/skip result and64MiB heap. Existing form, invitation,
  onboarding/navigation and other source contracts remain green.

The focused and larger selections overlap; do not sum their counts. Heap
ceilings are not measured total RSS. These are bounded regression selections,
not normal isolated full-suite, lint, build or end-to-end acceptance.

Raw reports remain outside Git. SHA-256:

| Artifact | SHA-256 |
| --- | --- |
| Initial RED | `894f014f1779a304bbfbb3aa2cd45650cb359a4c8affaca7c7b6aa45fa6e8100` |
| Service-only intermediate | `9c919601dfb4fc2feb382c3afdc27429bd689f91e84deb2099b45ff2edbeed0b` |
| Original navigation RED | `f8fce91435980b801e267a58e4e67a0a5b5e7535f8a4d650d78a9e1eecba8c86` |
| Expanded focused GREEN | `84830a5bcffafa9b90bd2cca0fc5f02c392b7e5d73019aa1be5556249282edb0` |
| State report | `25c199d77a2fd4dd0300f67f3039ec7470008f15c1f0a8b084b95cb2ccb1b311` |
| Component/page report | `eb8c686c8c51e3e2df65b89745db735dae4941d12b5eb5f3cb27d7174ba1d7e3` |

## Remaining acceptance

Verify the compiled UI with real browser navigation/storage and delayed
transport before treating this as user-flow acceptance. Backend session/DB,
cookie lifecycle and provider/payment behavior were not changed or tested.
In particular, the existing server logout response still deletes its HttpOnly
cookie; this increment does not claim browser cookie-race isolation. The app's
replacement bearer token and client state are what these tests prove preserved.
Blocked browser storage behavior also requires separate verification.

Normal dependency resolution/Vite/lint/build, original Linux6475/6 and
PostgreSQL144/2 results, whole-operation AI deadline, current-image security,
complete product and operator acceptance remain open. No heavy test/build,
container, app/server, database, browser, provider or payment ran. No real user
storage or account changed. Main remains separate; version heartbeat stays paused.
