# Bounded library regression and hosted-gate refresh — 2026-10-20

Tested head: `5b7a00b59f912ff2fe7ae059b1c7cd31f54d7aa5`.
Status: **not a passing full frontend or release gate**.
Robert's light-only constraint remains active; no new application change.

## Actual source-library selection

All81 `src/lib/*.test.js` files were selected before the run, sorted and passed
explicitly to native Node26.12.0. No test was removed after observing failure.
From `changepreneurship-enhanced`:

```powershell
$taskTests = @(rg --files src/lib -g '*.test.js' | Sort-Object)
node --max-old-space-size=64 --test --test-concurrency=1 --test-isolation=none --test-timeout=10000 --test-reporter=tap @taskTests
```

The actual terminal result was **454 passed / 1 failed**,0 cancelled/skipped/
todo,455 reported cases,6201.3056ms. Exit code1. Cases include source-contract
and file-level assertions as well as function units; they are not455 browser,
API, persisted workflow or distinct component-acceptance tests.

The sole failure is the file-level loader for `schema-migration.test.js`:
`ERR_MODULE_NOT_FOUND` for `zod`, imported by the real `src/lib/schema.js`.
Its seven declared questionnaire schema/import/export tests never registered
or executed in this run. The error is a missing local dependency, not a proven
schema/application defect. It remains failed/unexecuted, not waived or green.

The pinned lockfile requires `zod@4.6.7` with integrity:

```text
sha512-g8W2D2kU6a8untc053fX1uVBKzM7yqAxW/3zwk83+6RyF2+SKOuV+c0wBDhUwzV1PaGapmZH+rmcUzPf+3CGwg==
```

Checked pnpm-store metadata contained older3.23.8/3.25.76/4.1.12/4.4.3 entries,
not the required4.6.7; the bundled runtime's direct Zod package path was absent.
This is a scoped check of known locations, not a whole-machine absence claim.
No old version, mock implementation, package install, cache cleanup or test
skip was substituted. A human question requests permission for just that exact
temporary package, hash-verified and without scripts/full install/build; no
permission or completed fetch is inferred from sending the question.

The single process used a64MiB JS-heap ceiling, not a claimed64MiB total RSS.
Actual total process/peak memory was not measured. Existing mocks/dynamic-module
test callbacks were used; no dev server/browser/provider/container/DB started.
Same-process file execution is not proof of the normal isolated full-suite
configuration. No dependencies or global settings changed. Git source status
was clean before/after; tracked content still matched the tested head.

The raw TAP remains outside Git. SHA-256:
`8b77de1df672f3c1ebc3571fb6d097c15878dc0b6e1b639b794a67b64f93e068`.

## Subsequent state/page/source-policy checks

At `bbfb2ec827d33f8bcd21268822daccb4aaf2bead`, two further preselected
partitions ran with the same native Node26.12.0,64MiB heap, single process,
10s test timeout and TAP reporter. The intervening commit changes from5b7a00b
were verified to contain only this report and the release plan, not app code.

```powershell
$taskTests = @(rg --files src/contexts src/hooks src/services src/utils -g '*.test.js' | Sort-Object)
node --max-old-space-size=64 --test --test-concurrency=1 --test-isolation=none --test-timeout=10000 --test-reporter=tap @taskTests

$taskTests = @(rg --files src/components src/pages -g '*.test.js' | Sort-Object)
node --max-old-space-size=64 --test --test-concurrency=1 --test-isolation=none --test-timeout=10000 --test-reporter=tap @taskTests
```

- State/API helpers:21 files, **72 passed**, no failures/cancelled/skipped/todo,
  1001.4854ms. Session ownership, hydration, save coordination, stale-response
  handling, export helpers, API error/session contracts and retry state are
  exercised with existing controlled transports/storage, not a live backend.
- Component/page source helpers:66 files, **228 passed**, no failures/cancelled/
  skipped/todo,2888.9041ms. Cases include source-string contracts, extracted
  helpers and pure presentation functions. No JSX rendering/browser occurred;
  accessibility-named tests are not independent accessibility acceptance.

The three root source files were selected explicitly as a separate small
check: `assessment-live-gate.test.js`, `i18n.test.js` and
`dependency-security.test.js`. Before the test-only repair below:3 passed /
1 file-loader failure,249.4007ms. `vite/package.json` was absent; its eager
top-level resolution prevented both dependency-security cases from registering.

The only executable change in this follow-up moves the two Vite/PostCSS
resolution statements inside the existing real dependency-graph test. Its
resolver chain, Nano ID3.3.20 assertion, behavior checks and2s timeout are
unchanged. The independent release-age-policy case can now register/run even
without a build-tool install. Nothing is mocked, skipped, made optional or
reported green for the missing graph.

After that relocation, the same root selection reports **4 passed / 1 failed**,
949.2905ms: phase access and i18n pass, the exact approved age-waiver policy
passes, and the named real PostCSS/Nano ID graph test still fails on missing
Vite. A separately explicit `--test-name-pattern='release-age waivers'` run
passes1 case,22.3145ms. That targeted selection is only source-policy proof;
it intentionally does not certify the unexecuted dependency graph.

The policy checks preserve the exact approved exclusions
`lucide-react@1.60.0`, `react-resizable-panels@4.14.7` and `react-router@8.5.0`
and reject globally disabling the release-age guard. No waiver, package pin,
lockfile or application behavior changed. The graph prerequisite is distinct
from the still-pending Zod-only question; approval for one temporary package
must not be extended to a full Vite/dependency install.

These partitions account for the171 `src/**/*.test.js` paths found, but are
**not** a passing normal full-frontend run: two missing-dependency boundaries
remain, execution was partitioned/same-process, build graph/lint/build and any
tests outside that path pattern require their own environment and verification.
Do not add earlier overlapping focused selections into a new full-suite count.

Additional raw TAP files remain outside Git. SHA-256:

- Session/state report SHA-256: `2e686daec3488b04f013aff5ab3acbe0b6d3d0f440f03634d47f71727dbe5aac`
- Component/page: `054e02d99a14e9d52df84d7d29d4332c4a828c468a00720bd19015fa942e4e38`
- Root before repair: `64c8bdc7efc0e87f9b0003ce88f0660bd669c040dcbbbc4b4239c493b1afdf85`
- Root after repair: `7ac6c633fe002ddffb5086cf2a72fb28a71be77900ca332f6679f74a4703b87a`
- Explicit age-policy case: `26b502a974eb4decf37d774dfb211ed8e5ae33a159ca2167f7dce4e6102f8c16`

No package was fetched/installed, real server/browser/DB/provider started,
global setting changed, or real user storage touched. Missing dependency
cases remain blocked; no whole-device cache-absence claim is made.

## Offline exact-Zod diagnostic follow-up

Tested head: `2b04ded4e02c241e7bf018a29dbdecf59bca2642`, clean tracked tree.
The earlier cache search was incomplete: a subsequent scoped npm-cache lookup
found the existing exact4.6.7 tarball. Its1,141,941 bytes match the SHA-512
lockfile integrity above. No network fetch or package-manager install occurred;
the unanswered fetch question was not treated as permission.

The project's unpacked pnpm4.6.7 directory is **incomplete**, not a usable
dependency: the comparison first fails on missing `LICENSE`; its `index.js`
is absent too. Package metadata alone was insufficient. No files/links in that
directory or in project `node_modules` were repaired, removed or substituted.

For a bounded offline diagnostic, the already-cached archive was validated
before staging it in a newly created OS-temporary directory outside Git:
840 regular files,6,148,944 unpacked bytes, no archive links/nonregular members,
absolute/parent-traversing paths or duplicates. Every staged file's size and
SHA-256 was compared with the archive, and the complete file set matched.
Sorted relative-path/content-hash map SHA-256:
`b9af4856651c5cfe2ebe6dc1c5900de317dde2870117bd2804a46e97c15702a9`.
Name/version/ESM export metadata were also checked. No lifecycle scripts ran.

A temporary Node preload outside Git uses
[`module.registerHooks`](https://github.com/nodejs/node/blob/main/doc/api/module.md)
only for the exact `zod` import whose parent is the actual `src/lib/schema.js`.
It returns the staged real package's `index.js` file URL; every other resolution
defers unchanged. This diagnostic API/resolver is not added to application
code, project configuration or global settings. Real unchanged package code
runs; there is no mock schema, copied validation algorithm or old version.
The first invocation used a Windows filesystem path for `--import` and failed
before tests with `ERR_UNSUPPORTED_ESM_URL_SCHEME`; the corrected preload uses
a `file:///` URL. That invocation error is not a schema verdict.

On native Node26.12.0 with64MiB JS heap, single-process/concurrency1 and10s
timeout, the unchanged seven schema/import/export tests then all passed,
140.4369ms. The entire original81-file library selection, preselected/sorted
again, passed **461 cases**,0 failures/cancelled/skipped/todo,7362.743ms, exit0:

```powershell
$taskTests = @(rg --files src/lib -g '*.test.js' | Sort-Object)
node --max-old-space-size=64 --import file:///ABSOLUTE/TEMP/diagnostic-resolver.mjs --test --test-concurrency=1 --test-isolation=none --test-timeout=10000 --test-reporter=tap @taskTests
```

The command illustrates the process-only preload; its placeholder is not a
committed runnable path. No test assertion was changed. Do not sum the earlier
454-case run or the separately repeated seven cases into this461-case result.
The previously absent file-level failure becomes seven actual registered cases.
Raw library TAP SHA-256:
`c7fa0d2212cd6da74f540d46502feaebc51bdfa47d6535064d8b77964c77d9b0`.

Crucially, rerunning the schema file **without the preload still fails** with
`ERR_MODULE_NOT_FOUND` for `zod` (one file-level failure, no schema cases).
Control TAP SHA-256:
`596ede6246f6420fb6ede5b2658eca694d32ed55e6b38c200adfc7bf9b753e49`.
This proves actual schema compatibility with the exact locked dependency,
**not** repaired standard package resolution, a frozen install, lint/build,
browser/API acceptance or a passing full frontend/release gate. Vite's actual
graph remains blocked. The offline staging is approximately6MB of temporary
test data, not a full dependency restore. No browser, app, provider, database,
container, full dependency installation or heavy build ran.

At this same2b04ded head, [CI run39459688885](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/runs/39459688885)
was completed/failure with all six jobs showing zero executed steps. The fresh
[backend annotation](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/runs/39459688885/job/118755602192)
again reports account payment/spending preventing startup, not an application
assertion. No rerun, spending/billing or permission change was performed.

## Earlier hosted checkpoint

GitHub PR136 was still draft/open, base `inspection`, at that same head.
The [CI run39457410508](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/runs/39457410508)
was terminal failure. All six jobs had **zero executed steps**, including the
repository gate. The backend check's fresh annotation reports failed account
payments or an account spending limit preventing startup; it does not report
a backend assertion failure. The
[backend check](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/runs/39457410508/job/118747777171)
is the direct source. No runner was live to wait on, no rerun was dispatched,
and no billing, spending, plan or permissions change was made.

Other latest workflows at the same head were also terminal failure:
dependency/licenses39457410506, infrastructure39457410522 and images39457410526.
Only the CI run's six job step counts and backend annotation were individually
read here; do not infer each other workflow's exact reason from its red icon.

## Still required

This broader light check supplements, not replaces, the existing focused
increments. Complete exact-candidate verification remains necessary:

- Restore a usable exact dependency environment without silently changing pins;
  execute the standard frontend/build/lint path. The offline exact-Zod diagnostic
  above exercises the questionnaire cases but does not repair the installation.
- Diagnose/rerun the prior Linux broad6475/6 and PostgreSQL144/2 results with
  genuine source/Git/Compose context; no current all-green backend claim.
- Implement and verify the hard AI operation deadline without changing durable
  billing/privacy fencing or request/cache identity.
- Complete current-image/runtime, SBOM/CVE/license, browser/persistence,
  migration/restore and remaining product/operator acceptance at their scope.

Main promotion and deployment remain unperformed. The44-component/13-foundation
assignment is not reduced to the passing library tests. Version automation
remains paused by Robert's decision; no perpetual currency guarantee is made.
