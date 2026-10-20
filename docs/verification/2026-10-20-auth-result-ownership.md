# Client authentication and profile-result ownership — 2026-10-20

Status: bounded client race repair; **not full release acceptance**.
Baseline `b8309370cb4621c84f6cac2c02f545481e649b5a` plus this increment.
Robert's light-only restriction remains active except for his separately
approved exact portable-tool preparation.

## Reproduced defects and correction

The response handler's ownership check was not the last asynchronous boundary.
Concurrent real service calls could both pass it, then an older verification
could combine its old user with a newly accepted login token. Older login or
registration continuations could replace a newer session, and a pending login
could resurrect client state after a completed logout. The legacy profile404
compatibility branch also lacked its own ownership check.

The original seven-case loop had **5 failed /2 passed**,60.102ms. Checking again
immediately before service writes fixed those cases, but expanding the loop to
execute actual AuthProvider/profile-loader callback bodies exposed another
await gap: **6 failed /9 passed**,155.1138ms. An independent expiry-origin probe
subsequently had **1 failed /2 passed**,38.8021ms: replacement storage state
could be cleared by expiry cleanup lacking the original session provenance.

The repair now:

- Binds login/registration acceptance and verification cache writes to their
  initiating token and generation. Verification writes the captured token,
  not whichever token is current when its continuation runs.
- Supplies immutable local `authSession` provenance with accepted login/
  registration results; AuthProvider checks it again before auth/UI writes
  or deletion-generation rotation. It is not persisted or sent to the server;
  the existing server payload in `data` is unchanged.
- Passes the original verification session explicitly into expiry invalidation,
  and checks ownership before returning a compatible empty profile404.
- Checks profile ownership again after each relevant consumer await, including
  before presenting an error. Cancelled profile loads remain ignored.
- Places retained private resume/file state in `ProfileSettingsContent`, keyed
  by owner ID and session generation. Bearer tokens are never used as keys.

The keyed inner-component pattern follows [React's reset-on-owner-change
guidance](https://react.dev/learn/you-might-not-need-an-effect#resetting-all-state-when-a-prop-changes).
Routine verification of an unchanged session does not rotate its generation.
No backend route, cookie policy, credential-storage policy or billing behavior
was changed.

## Actual final verification

Native Node26.12.0,64MiB JavaScript heap, single process/concurrency1,10s test
timeout, TAP; total RSS was not measured. From the frontend directory:

```powershell
$options = @('--max-old-space-size=64', '--test', '--test-concurrency=1',
  '--test-isolation=none', '--test-timeout=10000', '--test-reporter=tap')
$focused = @(
  'src/services/__tests__/api-auth-mutation-ownership.test.js',
  'src/services/__tests__/api-logout-session-race.test.js',
  'src/services/__tests__/api-response-confirmation.test.js',
  'src/services/__tests__/api-storage-fallback.test.js',
  'src/services/__tests__/api-session-and-error-contract.test.js',
  'src/contexts/auth-context.test.js',
  'src/contexts/auth-session-state.test.js'
)
& $node @options @focused
$stateFiles = @(rg --files src/contexts src/hooks src/services src/utils -g '*.test.js' | Sort-Object)
& $node @options @stateFiles
$pageFiles = @(rg --files src/components src/pages -g '*.test.js' | Sort-Object)
& $node @options @pageFiles
```

`$node` denotes the explicitly verified Node26.12.0 executable, not an assumed
global version. These selections were run separately and overlap:

- Seven-file focused selection: **89 passed**,366.0957ms.
- Preselected26 state/helper files: **162 passed**,337.3643ms.
- Preselected66 component/page source/helper files: **228 passed**,375.0773ms.
- All final runs:0 failures/cancelled/skipped/todo, exit0. The new module has20
  cases, including unchanged-current-session controls and same-token generation
  reuse. Do not sum overlapping selections into a distinct full-suite count.

Tests use the actual API singleton/request algorithms with controlled fetch,
storage and scheduling. UI tests execute extracted actual callback bodies with
controlled setters; they do not copy the implementation algorithm, mount React
or contact a server. The key contract is a source assertion, not rendered
privacy acceptance. A bounded read-only specialist found no actionable newly
introduced defect; that review is not browser execution or a full audit.

Raw reports remain outside Git. SHA-256:

| Artifact | SHA-256 |
| --- | --- |
| Initial service RED | `ec0b176991ca2d6d87e97919ce19b164baafe3325a83b8ba1566bf7fdbe768f9` |
| Consumer RED after service-only repair | `1c806ab9a13a060cff183057d95d37c53f8dcee2a9e81519180ecd544e262963` |
| Expiry-origin RED | `a55ab138b6856b450e978afeb356c925dbd9ebee91f6c99a1729b176eafd3d2b` |
| Focused GREEN | `f9792f74fff916c46832ffaf95d69a001ead1d2e94c43e5ceb94f2a1d7abd54c` |
| State report | `85ad90af3817abd6b356d9c84d4d8bdedad1debb8a9aab4130f8be281baeb0bc` |
| Component/page report | `6ad8daa682ef3e9d882023ed60e837d97a2bc93c7638a9ba9c2b427fcaea3271` |

## Remaining boundary

Subsequent increment: the specific stored-verification loading/ordering race
is now repaired at controlled service/callback seams. See the
[ordering checkpoint](2026-10-20-session-verification-ordering.md) for the new
RED/GREEN evidence and still-open browser/full-release boundary. The following
paragraph describes the remaining boundary at this earlier checkpoint.

Client fencing does not undo a dispatched server operation or revoke an issued
session. Server Set-Cookie races, logout cookie deletion, actual browser remount/
event behavior, external-storage changes without a React rerender and existing
upload continuations still require dedicated acceptance. The pre-existing
stored-verification loading-state race and complete malformed-auth/domain-receipt
validation are not claimed fixed. No erasure, refund, durable revocation or
cross-reload guarantee is inferred from these checks.

No browser, app server, container, real database, provider/payment or heavy build
ran. Original Linux6475/6 and PostgreSQL144/2 results, hard AI deadline, frozen
dependency/lint/build, current-image/security and complete product/operator
acceptance remain open. Main/inspection are not promoted; the recurring version
heartbeat remains paused. See also the separately approved
[portable-tool checkpoint](2026-10-20-approved-portable-tools.md).
