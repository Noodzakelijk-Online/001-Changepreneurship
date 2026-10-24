# State sync and unresolved action execution — 2026-10-23

Status: scoped repair verified, not production acceptance. The complete recovered
17-message / 44-component / 13-foundation assignment remains active. This
checkpoint does not replace product, website, business-plan, financial-workbook
or internal-hub acceptance. Main/inspection, deployment, retained data and the
paused maintenance automation are unchanged.

## Actual reproduction

The previous renewal checkpoint deliberately did not redesign same-venture
changed-source execution arbitration. A real follow-up reproduction shows why
that remaining path must be repaired: sync creates another proposal even when
the existing EXECUTING action cannot transition to STALE. For manual handoff,
sync does mark the action STALE, preventing its legitimate confirmation.

Initial native SQLite RED: **3 failed / 168 passed**, JUnit 50.327s, 3009 datetime
warnings, peak 311697408 bytes, exit 1/no OOM and zero cgroup counters. Two real
sync HTTP requests return 201 instead of preserving started work. A third test
uses genuine approve/execute/sync/confirm routes: approval and manual preparation
succeed, then confirmation returns 422 instead of 200. No provider is contacted.

An initial launch refused the unchanged 700 MiB host-RAM floor before creating
a fixture. A later fresh read showed 2321432 KiB free and the unchanged wrapper
started. This preflight refusal is not a product-test failure or passing run.

Expanded RED: **14 failed / 171 passed**, JUnit 53.463s, 3278 datetime warnings,
peak 316792832 bytes, exit 1/no OOM/cgroup events. Twelve failures reproduce
started/queued work replacement, legacy queue loss, manual-confirmation loss
and bypass of an exact ambiguous retry. Two failures belong to test controls,
not twelve additional product defects: the API already correctly returns
409/ACTION_STALE, not the assumed 400, and a wall-clock range assertion observed
a deadline about seven seconds ahead of its later UTC sample. The clock cause
is not established. The control now uses injected fixed clocks and requires
exactly 72 hours; the old-action execution control requires the actual exact
409/ACTION_STALE contract. No deadline threshold is relaxed or source clock
policy changed. The unchanged-input manual confirmation control passes.

The attempted full-file repetition after those test-control corrections hit
the unchanged lifetime cap near 94%: terminal exit 90/no OOM, peak 301342720
bytes, zero cgroup counters, no completed JUnit. The wrapper's missing-report
error is not a completed product RED or GREEN. Log SHA-256:
`418b348c47eef8ba2ed31c4996cc36a9372de2a35d003f8f478cc6c654ba0836`.
The original harness remains byte-for-byte preserved. A new external wrapper
splits this same test file with complementary `-k` expressions, retaining the
same image/resource/time bounds. Final case identities must prove complete
coverage of the prior 185-case report, plus any subsequently added controls.

The completed, corrected narrow RED confirms **12 failed / 29 passed / 144
deselected**, JUnit 16.230s, 776 datetime warnings, peak 252940288 bytes,
exit 1/no OOM/cgroup events. Fixed-clock deadline and 409/ACTION_STALE controls
pass. No application repair was present in this RED.

## Scope and safety decisions

- Preserve work already requested/started or handed to the owner for manual
  completion; do not infer cancellation, completion or provider acceptance from
  changed inputs. A queued APPROVED action differs from an APPROVED action with
  no execution request. The latter retains the existing stale-and-replace path,
  preventing new execution using outdated inputs before it was requested.
- Preserve canonical owner/venture scope, owner-before-action locking and
  refreshed locked reads. A newer personal proposal must not hide an older
  started action. Existing duplicate history is not automatically reconciled.
- Retain the existing exact owner/type/content-hash domain for ambiguous FAILED
  delivery. Do not impose a new rule that different payloads must wait merely
  because they share a phase/action type. A broader ambiguity policy requires
  Robert's decision; no hash-equivalence claim is made for different payloads.
- A typed hold is response metadata, not a new action lifecycle state, provider
  result, automatic dispatch or permission grant. No backfill or deletion.

Implemented: state sync calls the canonical service for EXECUTING,
MANUAL_SEND_REQUIRED, legacy QUEUED and APPROVED-with-queued_at holds before
retirement/replacement. It returns the existing action with
`renewal_blocked: ACTION_RESOLUTION_REQUIRED` and read-only
`source_refresh_required`. Neither its payload/source/audit nor a newer pending
duplicate is rewritten. Not-yet-requested approval still becomes STALE on
changed source; old execution is denied with 409/ACTION_STALE. Explicit manual
cancel permits a fresh proposal; manual completion preserves its original
payload/source version.

An exact ambiguous retry uses the unchanged canonical owner/type/hash query
and extracted ambiguous-result predicate with locked refreshed reads. Response
metadata is `AMBIGUOUS_DELIVERY_REQUIRES_RESOLUTION`; different payloads do not
inherit a new coarse phase/type prohibition. CONNECTION_REQUIRED/DRAFT_ONLY
are not expanded into new changed-source coarse holds. This is not global
historical reconciliation or a redesign of every completed-action retry rule.

Read-only review then found a provenance gap in the first implementation:
current payload venture was trusted without comparing recorded approval-time
identity. Actual RED: **14 failed / 47 passed / 144 deselected**, JUnit 24.399s,
1166 datetime warnings, peak 266113024 bytes, exit 1/no OOM/cgroup events.
Four protected statuses each exercise the original venture, rewritten venture
and malformed approval evidence; two exact ambiguous retry cases exercise
contradicting/malformed evidence. No record may be rewritten or new proposal
created on those conflicts.

The locked hold lookups now call `check_approval` before comparing mutable
payload scope or returning an ambiguous hold. Present malformed/contradicting
evidence yields 409/ACTION_VENTURE_BINDING_INVALID. Missing legacy evidence
retains only read compatibility, as tested by the seeded legacy hold controls;
it does not manufacture approval-time evidence for a fresh dispatch. Full
projection-scope reconciliation is not added to these read-only lookups.

Official SQLAlchemy
[populate-existing guidance](https://github.com/sqlalchemy/sqlalchemy/blob/main/doc/build/orm/queryguide/api.rst)
was refreshed through Context7. Refresh overwrites pending identity-map values;
the sync route owns its transaction and takes its owner lock before action
locks. This is not a generic caller-transaction API or PostgreSQL race proof.

## Verification and receipts

Final serial verification passes **481 distinct selected cases**, with zero
failures/errors/skips, terminal exit 0/no OOM and zero cgroup event counters
in all seven groups. Reports and terminal states were independently re-read;
ordinal classname/name identities prove no overlap across the seven selections.
Datetime deprecation warnings remain. This is not the complete backend suite.

| Final group | Passed | JUnit seconds | Warnings | Peak bytes |
|---|---:|---:|---:|---:|
| sync | 61 | 20.259 | 1162 | 265375744 |
| binding | 144 | 37.290 | 2500 | 279015424 |
| support | 42 | 19.044 | 1136 | 239734784 |
| regression | 41 | 18.458 | 829 | 239304704 |
| delivery | 48 | 12.861 | 345 | 235479040 |
| worker | 55 | 4.572 | 70 | 210022400 |
| upstream | 90 | 32.732 | 1129 | 235552768 |

The first implementation passed
47 sync and 144 complementary cases before the later provenance RED; those
are intermediate results, not final acceptance. Existing runtime limits
remain: one nonroot/read-only/network-none cached-image fixture at a time,
512 MiB/no swap, one CPU, 64 pids, 90-second PID1 ceiling. The trusted Python
3.15.1/pytest 9.1.1 image uses the attested native SQLAlchemy 2.1.6 overlay, not
a fresh canonical application build. No packages/tools/images are downloaded,
no system/global PATH change or production/retained database access occurs.

Initial raw receipts remain outside Git under
`C:/Users/NO/AppData/Local/Temp/cp-action-binding-20261023-qa01`.
The complementary fixture's receipts are in
`C:/Users/NO/AppData/Local/Temp/cp-sync-holds-20261023-qa01`.
Log SHA-256; JUnit SHA-256:

- `red-sync-holds-qa01`: `9f2f45c9d74ff68cdd83e7e3c21637f5690cb5db3c3798b2aed74cefb01a1a17`; `704adfecac808aa5a5540dc9102631b0c72fbda830c8e6f1be7d3856cd0f6b58`.
- `red-sync-holds-qa02`: `2209c7fe68c15b2165370052c9218eeb7d7debe1ecc6fac08e023146f7a734b7`; `c0dec689e008152e95c52ca07bd2003bfc0e811192c8e51da9b9a023da53854c`.
- New `red-qa01`: `a3b05f8e35c7d050327862b3df919e86e738a4ff48ca50b13a9ed782612be9ba`; `5a585d655622836a709bd55a911517f7d9b899eab3253965107d562831e887ac`.
- New `red-provenance-qa01`: `14cc3bf2350c149230f6deb9a291b6c059c183ae31d5965a03bcd7eeda566d65`; `ba5b111d24852b26118790a68a3b125207b68e9e8a8fd884524964226459d5ae`.
- Intermediate new `sync-qa01`: `2bea54f1ecde9774cadd846d0dbbd50aef845290dd80fd9182c42d8186b87e58`; `778212e739fd8aa4e1c7e479a5f0cd6ff1ac4428e22aca8c169651da4bfb61cd`.
- Intermediate new `binding-qa01`: `186bbbaa178c7bd02aa20da01f3936d87220970a8654a3397a02d8fb161e929a`; `f22c368df7346db0d134ffb4b582aa893b0891ed2bfadf43cb12a08dc4759d4b`.
- Final `sync-final-qa01`: `fb12cb41b491916cb0399f73e00df2af4694a710c86c4a39d87d0fb1eb5fa7a6`; `015afa9c66a60c19b504184ee5cdadd5c6c8b889c67a1f3b9f25999537042fb3`.
- Final `binding-final-qa01`: `39972129b116d6c5a3162f65a7fd2074a4e7d633389a996abc86fb21a8b0a9f8`; `0a4366a3b4f7e2512eee996aa836a7a49319cec3ddda817685e8a41d97b8270e`.
- Final `support-final-qa01`: `e2118f76e4864c87c51ef4ec0de529da494d27f1a9a2fe7b43d7a0d904165ff0`; `98cb5792d85274f3723e0ee5d226755f225e256d6bf4904cc093e69b6ca74098`.
- Final `regression-final-qa01`: `8d50914c433eaa8a5e98ed5c7c47bca69d4d2bcecd8780b1f46016469f57d696`; `354e7f30fcf31d885b291952011ab0b5d6a2cf9dce99a0153f97aa9bc368051b`.
- Final `delivery-final-qa01`: `db76ef3554dc6dd177d8465693e303ac348bf400967b0293694b2430cb1ef693`; `3b2ca803790cce8fb63d3c3ec1e170c24fca9e854428d1750e02d45dbd715132`.
- Final `worker-final-qa01`: `4babff5a3173ebbe7b45528981f3aed74cd0262b87a0034b028a212bdc36c254`; `e54c75e479452ba2e1fc5380eff3cfcb820ab647d9127a94974a94cdedee9373`.
- Final `upstream-final-qa01`: `c5d4b74ad6c353de1f2e695b7e7183f26860f9bdb0f49153bc78cb4f8e805b35`; `5e4f2c0ff3ce321f6ff852113f0dbb8b143a03768fca80cef599f90553727eaa`.

All 27 retained log/JUnit receipt hashes above, including the timeout log,
were re-read from their actual files and match. Intermediate runs are not
counted again in the final 481. Python AST checks pass for all three changed
source/test files; `git diff --check` passes. These checks do not replace runtime
or full release acceptance.

The executable-presence/hash-guarded Gitleaks 8.30.1 staged scan passes with no
leaks found. It covers the staged diff, not all repository history or private
runtime artifacts. No raw logs, database, credentials or personal data are added.

New wrapper SHA-256: `8bff33c1c02567ad95cc87a01d737e3eab8dddf7066b860fe8bd2752e4b709ff`;
runner: `953101a6e2dc9403e0d04f576b00cec859a3388d33ab0c255c3b2bc7bf79a43f`.
The sync expression is `state_sync or new_canonical_writers_record_existing_pending_review_deadline`;
binding uses its exact logical negation on the same file. Original other-group
file lists and all resource/security bounds remain unchanged.

Final sync/binding partition passes 61 + 144 cases without duplicate ordinal
classname/name identities. All 185 earlier full-file cases are covered, plus
20 added controls. Two old ambiguity parameter IDs (`[False]`, `[True]`) map
explicitly to `[False-False]` and `[False-True]` after adding the newer-pending
dimension; no case disappears by a case-insensitive comparison or silent
renaming. The five other final groups pass separately as recorded above.

Final source SHA-256 values:

- `src/routes/actions.py`: `4b3761b2cd98e5ad2f4636f3d7e643c694cbb2a205a085c3f73447d0432bacf0`.
- `src/services/user_action_service.py`: `1b7950cad9a2f19607b706b0a42ac72b8e2f41613d6ce6228ca09081f06dda30`.
- `tests/test_action_venture_binding.py`: `2c2dc43ed98966abac29a229f049489a1a3da049a9222a96e1f8e8433e8d8a8f`.

The final read-only source review found no remaining scoped blocker after the
approval-provenance repair. Real Flask routes and SQLite are exercised, but
recommendation inputs are synthetic; this is not full seven-phase state/cache
recomputation. Directly seeded worker statuses prove selection/preservation,
not worker scheduling or a PostgreSQL race. No fixture remains running.

Independent final read-only QA also matched all 27 receipt files, all seven
final report counts/timings/warnings/peaks, 481 ordinal distinct case identities,
the retained RED/timeout evidence and the three source hashes, with no scoped
mismatch. It ran no tests or services. Logs supply pytest/cgroup evidence;
the separately re-read Docker process states supply terminal exit 0/no OOM.

## Tool metadata refresh

Read-only official latest-release API responses still match the approved
portable tools: [GitHub CLI 2.103.1](https://github.com/cli/cli/releases/tag/v2.103.1),
[PowerShell 7.6.8](https://github.com/PowerShell/PowerShell/releases/tag/v7.6.8),
[Git for Windows 2.56.0.windows.3](https://github.com/git-for-windows/git/releases/tag/v2.56.0.windows.3)
and [Gitleaks 8.30.1](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1).
All four official responses report `prerelease: false`. No download/install,
global PATH, daemon or recurrence setting changed. This is not a complete
tool/dependency freshness, license or final-image acceptance claim.

## Remaining release gates

Read-only frontend review confirms expired proposals can still show approval
controls and hold responses can be presented as up to date. No frontend code,
browser, server or install is changed here; source inspection is not rendered
proof. Review/refresh UX and its browser acceptance remain open.

Separate PostgreSQL race and expanded canonical-build approvals remain pending.
Historical reconciliation/indexed-scale, complete frozen-manifest build/audit/
SBOM/notices/regression/restore, PostgreSQL upgrade/concurrency, Windows/browser,
provider/payment/operator and full recovered product/site/plan/workbook/hub
acceptance remain open. No main/inspection promotion or automation activation.
