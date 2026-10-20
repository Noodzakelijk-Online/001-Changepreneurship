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

## Live hosted status, not an application verdict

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
  execute the blocked questionnaire tests and the full frontend/build/lint path.
- Diagnose/rerun the prior Linux broad6475/6 and PostgreSQL144/2 results with
  genuine source/Git/Compose context; no current all-green backend claim.
- Implement and verify the hard AI operation deadline without changing durable
  billing/privacy fencing or request/cache identity.
- Complete current-image/runtime, SBOM/CVE/license, browser/persistence,
  migration/restore and remaining product/operator acceptance at their scope.

Main promotion and deployment remain unperformed. The44-component/13-foundation
assignment is not reduced to the passing library tests. Version automation
remains paused by Robert's decision; no perpetual currency guarantee is made.
