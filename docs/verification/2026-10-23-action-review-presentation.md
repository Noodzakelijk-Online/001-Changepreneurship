# Action review deadlines and truthful sync presentation — 2026-10-23

Status: scoped implementation and bounded verification pass, not rendered or
production acceptance. The 17 recovered messages, 44 components, 13 foundations,
website, existing business plan, financial workbook and internal resource hub
remain in scope. Main/inspection and paused maintenance automation are unchanged.

## Reproduced defects

The actual Action Center pre-JSX controller sent approval requests for already
expired, stale and workspace proposals. Its sync handler discarded all three
typed renewal holds and the banner treated `created: false` as up to date.
MVP journey and dashboard shortcuts posted approval without the complete action
review. Existing server approval checks already reject prohibited approvals;
these findings are misleading presentation/unnecessary requests, not evidence
of an authorization bypass or actual external delivery.

The new 10-case Node loop initially returned **8 failed / 2 passed**: six actual
controller/handler failures and two shortcut source-contract failures. It uses
the real component's non-JSX controller with hook/API spies, not a React render.
The first direct invocation exited 1. The separate retained summary capture is
not a complete assertion transcript or independent native exit-status receipt.

The underlying model had a nullable review deadline, but `UserAction.to_dict`
omitted it entirely. Actual native SQLite RED: **3 failed / 144 passed**, all
three failures `KeyError: expires_at`. This is a completed failure, not a pass.
Two authenticated collection tests were then added; no existing case was dropped.

## Implemented path

- Serialize the existing `expires_at` as nullable explicit UTC. Naive persisted
  timestamps mean UTC; aware offsets normalize to UTC. Do not invent a 72-hour
  deadline for undated legacy records or rewrite stored timestamps/history.
- Share pure pending-approval presentation across Action Center, team review,
  dashboard and journey. Exact deadline equality is expired; malformed dates,
  stale inputs and missing/mismatched team context fail visibly safe.
- Refresh the clock at the deadline and on focus/visibility, with cached
  snapshots, bounded timer chunks and cleanup. No polling, API mutation or
  repeating background automation. Re-evaluate at submission and before an
  approval commitment confirmation; server-side locked checks remain authority.
- Keep team rejection available after expiry/staleness. A personal screen does
  not approve team work. Dashboard/journey lead to the complete Action Center
  or team review instead of duplicating shallow approval logic.
- Render workspace, active-execution, ambiguous-delivery and unknown sync holds
  as warnings, not green up-to-date messages. Retain the independent source-
  refresh notice. An expired replacement does not claim source inputs changed.
- Surface the exact returned held action even when history is collapsed or on
  another page. Avoid a duplicate standalone card if already visible; reconcile
  with successfully refreshed collection state. Action mutation clears the old
  sync notice and retains the normal list/venture/progress refresh path.
- Show requested APPROVED and legacy QUEUED work as queued, without another
  Execute control. An old review deadline does not revoke unqueued approved
  execution or manual completion. No lifecycle, approval policy or schema change.

New explanations are English/Dutch. Expired proposals lead back to the existing
venture journey or team review; this does not promise automatic renewal of every
saved suggestion. A client clock is advisory and can be skewed. The interface
does not grant permission, prove completion or cancel a provider request.

## Verification

Final native serial groups pass **486 distinct selected cases**, with zero
failures/errors/skips, terminal exit 0/no OOM and zero cgroup event counters in
all seven containers. All 481 earlier case-sensitive classname/name identities
remain covered, plus five serializer/collection controls. Datetime warnings
remain. No native fixture remains running.

| Final group | Passed | JUnit seconds | Warnings | Peak bytes |
|---|---:|---:|---:|---:|
| binding | 149 | 39.727 | 2528 | 279007232 |
| sync | 61 | 21.330 | 1162 | 268312576 |
| support | 42 | 17.952 | 1136 | 238895104 |
| regression | 41 | 19.410 | 829 | 242544640 |
| delivery | 48 | 13.070 | 345 | 233897984 |
| worker | 55 | 5.597 | 70 | 224796672 |
| upstream | 90 | 34.144 | 1129 | 234704896 |

Final Node regression passes **59 selected cases**, zero failures/cancelled/
skipped/todo, exit 0, TAP 766.0595ms, on the final source/test bytes. It covers
seven helper/controller/source test files, serial concurrency 1, 64 MiB heap
and 10-second per-test ceiling. The earlier 54-case intermediate pass is not
counted again. These are not the complete frontend/backend suites. Python AST
checks pass for both changed backend files; whitespace checks pass.
Node `--check` also parses the new JavaScript hook without resolving React;
this is not JSX parsing, module-graph or React runtime verification.

The Node cases include exact expiry boundaries/offsets, invalid dates, undated
legacy records, unchanged execution authority, late-submit expiry, workspace
scope and rejection, warning/result semantics, held-card reconciliation,
timer/focus/visibility cleanup and existing payload-acknowledgement wiring.
React hooks are stubbed at the controller seam; timer tests use a synthetic
clock/event target. No DOM, React render or browser acceptance is inferred.

Native fixtures retain the existing cached image, trusted Python 3.15.1/native
SQLAlchemy 2.1.6 overlay, nonroot/read-only/network-none boundaries, 512 MiB/no
swap, one CPU, 64 pids, 90-second PID1 guard and unchanged host RAM/disk floors.
They run serially. No image/package download, system installation, production
data, provider, deployment or permission change occurs.

The unchanged external harness is
`C:/Users/NO/AppData/Local/Temp/cp-sync-holds-20261023-qa01`:
wrapper SHA-256 `8bff33c1c02567ad95cc87a01d737e3eab8dddf7066b860fe8bd2752e4b709ff`,
runner `953101a6e2dc9403e0d04f576b00cec859a3388d33ab0c255c3b2bc7bf79a43f`.
Current attempt names are `binding-review-ui-red-qa01` and
`<group>-review-ui-green-qa01`; each has `.log` and
`-reports/action-binding.xml`. Raw receipts remain outside Git.

Native log SHA-256; JUnit SHA-256:

- RED `binding-review-ui-red-qa01`: `03daf904027423ba31772774bd4f7a4e37da9e197c0c941ad5bb5e6bcb0f6d02`; `78111768811b02a5dacf54db9436e7453151df439a0e709a7a0d16e02c7d7df3`.
- `binding-review-ui-green-qa01`: `410cf1d2fcc236fc29257766aff11d410c90da9961821db253ac0b680286a4f3`; `4d4cd1f9e8870b966bf15f8da5ceb36e5911ee499ce1f6c17b9ee9feb079b821`.
- `sync-review-ui-green-qa01`: `f40ff5ab9d2a5bdd501faecc10cc6f1db09743a4dcb2c9becee52de2b0a29f25`; `78c667c7edc6ee73eaa2982623ed1ba8a76fbbb3553ec143a839ab5569308a74`.
- `support-review-ui-green-qa01`: `99f66aa6d29d3683fbe25436add28eac7ed00e31918d1b638ab9fac2f10508e9`; `0f4e6d78acff5f33d1bb20d0c556be1a0321073c287d337c58c90bbaa61d791d`.
- `regression-review-ui-green-qa01`: `330a1f1c5db519c1b3c1363caf8b4cf635562a00ed629b720f5da0d419bb33c2`; `8d0c03d3270808457d13550ab7648f7f162934939160a3f0dc3ae8e57b8543d0`.
- `delivery-review-ui-green-qa01`: `75e6b78aefb04196e0d21dd24c3b3d967875d38d121f12b8e4ca89c5e353f6ac`; `4559b803642bf2c1082c14b39b0f98a3469d6cd26026741ed70e00e9605763f2`.
- `worker-review-ui-green-qa01`: `6583bb582f2659771a074245f2415b6e9b2cf798fcec5ba3b47e4dd6abc9a4cb`; `b963c5d672f69a4b087c4189803b3e165d29645a46eafebc3cfc81f3258b3df4`.
- `upstream-review-ui-green-qa01`: `115972a6d749d69f144daabd1868c6575651f0c7eaece926e6a763625b01e813`; `3135de565021d3986ef42bbf518984d7b24ba950776d1c8895542bc3073241cf`.

The native RED is 147 cases/3 failures/zero errors or skips, JUnit 43.207s,
2500 warnings, peak 279482368 bytes, terminal exit 1/no OOM/zero cgroup events.
The seven terminal GREEN states were separately re-read with Docker inspect;
logs supply pytest/cgroup evidence, not their own serialized container exit.

Node receipts under `C:/Users/NO/AppData/Local/Temp`:

- Initial summary `cp-review-ui-red-20261023-qa01.log`: `3a528a001f0e25c12e6ed15479235b4716459142c247fe8d0bc3c0ba86cd9818`.
- Intermediate 54-case `cp-review-ui-node-green-20261023-qa01.log`: `5fe35025b3cabac269ca0110b9d2efd06e0253828a25cf890fed3f23df482d65`.
- Final 59-case `cp-review-ui-node-final-20261023-qa01.tap`: `59edfa2f6857a8249c7e2d3da384340886a799ab13a849b94363936ab68fcc12`.

All 19 raw receipt hashes above were re-read from their actual files and match.
The intermediate Node pass is not added to the final count.

Independent final read-only QA also matched all 19 receipt hashes, the seven
GREEN and one RED report counts/timings/warnings/peaks, final Node TAP and five
source hashes, without a mismatch or false whole-release claim. It did not
rerun tests/services or independently inspect containers. The guarded Gitleaks
8.30.1 staged scan passes with no leaks; this is not a whole-history scan.

Final source SHA-256 values:

- backend `src/models/user_action.py`: `9447cde5905a8c6dd5789ad044ae1064c3ed4f560ab0a6db40467722338d017d`.
- backend `tests/test_action_venture_binding.py`: `95bbdd3c53d3517cadc5569afb2c88c19171b114b99ca9d23d9d5c920acaeb19`.
- frontend `src/lib/actionReview.js`: `d53209c08a2385de76c6395edc1e3be78bc9774188ee373187ce16f8b39cf600`.
- frontend `src/lib/useActionReview.js`: `d9d2bdc7b97ccd7771ee89c8ba1cc5b85257426b7a4481b9eeedebc3517bed04`.
- frontend `src/pages/ActionCenterPage.jsx`: `05f91efa1b3db9d12b32ff12cc28082aa9c8180e36a691ff40bd5bc727959fcc`.

## Capability and remaining acceptance boundaries

The approved portable Node 26.12.1 executable was hash checked; the official
[Node release index](https://nodejs.org/dist/index.json) still lists v26.12.1
as the latest release (2026-10-21), not a prerelease. This is not a complete
dependency/tool inventory or a guarantee of future freshness. Recurrence remains
paused by Robert's explicit instruction.

Context7 refreshed primary React guidance on derived render state and
[cached external-store subscriptions](https://github.com/react/react/blob/main/packages/use-sync-external-store/src/useSyncExternalStoreShimClient.js).
Derived review/held-card state is not duplicated into effects. A read-only
specialist review identified the team-context and duplicate-held-card issues;
both were repaired with additional controls. No specialist ran tests/services.

No Browser-plugin skill is listed. No Playwright/browser fallback, frontend
server, dependency install or build was started under the current light-check
restriction. Existing project and bundled-runtime parser package metadata/
directories do not supply usable parser bytes; no JSX parsing/lint/build claim
is made. Controller/helper/source tests cannot prove rendered controls, timer
effects in React, console health, mobile layout, accessibility or save/reload.
Those remain mandatory browser/build acceptance work, not waived checks.

Full frozen-manifest installation, canonical Alpine build, vulnerability audit,
matching SBOM/licenses/notices, complete regression/restore, PostgreSQL upgrade/
concurrency/index scale, Windows/browser, real provider/payment/operator and
full recovered product/site/plan/workbook/hub acceptance remain open. No main
promotion, automation activation, retained-data repair or live deployment.
