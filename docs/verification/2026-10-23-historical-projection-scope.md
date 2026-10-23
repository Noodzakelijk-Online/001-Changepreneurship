# Historical action projection scope — 2026-10-23

Status: forward mutation guard and scoped operating-plan repair, not historical
reconciliation or production acceptance. The complete recovered 17-message /
44-component / 13-foundation assignment remains active. No retained data is
automatically reassigned, deleted or backfilled.

## Actual RED

The [earlier action-binding repair](2026-10-23-action-venture-binding.md)
correctly bound new actions, but existing VOS upserts still selected historical
tasks, assumptions, outreach, contacts and relationships by owner/action only.
A record attached to venture 22 (or missing scope) could be changed by an
action bound to venture 11. New correct evidence could then be linked to that
old wrong-scope record. Approval/manual/dispatch/outcome paths were affected.

The real synthetic route/dispatcher selection first reports 18 failures and
30 passes. Two failures are a missing confirmation argument in new test setup,
not product evidence. After fixing only that setup, all 18 failures reproduce
actual incorrect HTTP 200 responses/provider-spy dispatch (18 failures,
30 passes, 18.363s; exit 1/no OOM/cap events). Existing action binding/receipt
tests remain green. The command is the retained bounded wrapper's
`-Group red -Attempt projection-qa02`; no real provider is contacted.

An additional real operating-plan seam shows owner-only document lookup
updating another venture's plan and owner/title-only task lookup suppressing
creation of that venture's new task. The first 64-case attempt has 3 failures:
two genuine cross-scope failures and one overstrict same-venture immutability
expectation. The latter is replaced, not treated as a product defect: a
same-venture plan may refresh but must preserve and deduplicate action sources.
The corrected 68-case attempt has 4 failures/64 passes: three actual plan/sources
failures and one pending-dirty test that accidentally refreshed an expired
action before observation, flushing its own fixture. That setup is corrected;
all intermediate receipts remain retained.

## Implemented contract

- Owner/workspace approval, execution preparation, manual confirmation and
  fresh provider dispatch validate retained action projections before advancing
  state or contacting a provider. The authenticated outcome route validates
  before changing the action, evidence, VOS records or metrics. Conflicts use
  the existing founder-safe binding 409 response; cancellation/rejection and
  durable already-sent/ambiguous receipt reconciliation remain available.
- The guard checks every matching owner/action row across 12 VOS record
  families plus EvidenceLedgerEntry. It requires exact venture equality,
  including NULL: missing history is not silently assigned to the current
  venture. A conflicting second duplicate cannot hide behind `.first()`.
  Unrelated owners/actions and account-level integration records without the
  action FK are outside this query. No batch MAO per-row query is added.
- New/dirty conflicting ORM records are checked before SQL. A no-autoflush
  boundary includes expired action/row attribute refreshes as well as the
  query, so read-only preflight does not flush unrelated pending writes.
- One Core UNION ALL statement returns at most one conflict. Thirteen actual
  model cases verify the query and subsequently allow matching scope. This
  bounds returned data and round trips, **not scan work or runtime**. Indexing
  and representative retained-data/PostgreSQL performance remain required.
- Operating-plan document/task lookups include exact owner and venture scope.
  Same-venture documents retain their original source_action_id and append
  the new action to a reassigned, deduplicated source_ids list. New documents
  record both source forms. Other-venture/missing-scope rows remain untouched;
  same-title tasks there cannot suppress new work. Multiple same-venture plan
  documents select deterministically by updated_at DESC, id DESC; older rows
  remain intact. This is not a historical duplicate reconciliation.

The primary SQLAlchemy documentation on
[compound selects](https://github.com/sqlalchemy/sqlalchemy/blob/main/doc/build/orm/queryguide/select.rst)
and [autoflush](https://github.com/sqlalchemy/sqlalchemy/blob/main/doc/build/orm/queryguide/api.rst)
was consulted through Context7. Real native 2.1.6 SQLite execution exercises
the actual statement; PostgreSQL compilation/runtime/concurrency is not
inferred from that alone.

## Final verification

| Serial selection | Passed | JUnit seconds | Peak bytes | Datetime warnings |
| --- | ---: | ---: | ---: | ---: |
| Binding, fit, MAO identity/arithmetic (`main-projection-qa03`) |112|34.308|280809472|2486|
| Authorization/notifications/lifecycle/workspace/email acknowledgement |37|17.598|240742400|712|
| Worker/SMTP safety |55|6.358|209362944|70|
| Six MVP authorization/pagination/mock/policy/assumption modules |90|30.385|236724224|1131|

These are 294 distinct selected cases, zero failures/errors/skips and no
OOM/cap events in any final group. They are not a full-suite result.

The first completed main selection is 90 passes before plan changes/additional
cases; a later 111-case selection passes before the final deterministic-plan
case. Only the final table identifies the final production sources. Counts
overlap earlier checkpoints and must not be accumulated as independent proof.

Each completed fixture is one serial nonroot/read-only/network-none workload,
512 MiB/no-swap, one CPU/64 pids, dropped capabilities/no-new-privileges,
noexec scratch, PID1 deadline 90s. The host guard retains 716800 KiB free-RAM
and 512 MiB disk floors. No database service, external provider, install, image
pull or build is used. Tests run Python 3.15.1/pytest 9.1.1 with eight attested
native SQLAlchemy 2.1.6 modules in the cached-image candidate overlay, **not a
new canonical installation/image**. Bound source/test/runner hashes are
checked before/after; exit/OOM/cgroup/JUnit readback is required.

## Retained receipt identities

Raw evidence remains outside Git under
`C:/Users/NO/AppData/Local/Temp/cp-action-binding-20261023-qa01`.
The retained wrapper uses explicit portable PowerShell 7.6.8 and refuses an
existing attempt name. No raw runtime logs or local databases are committed.
Each line gives attempt: log SHA-256; JUnit SHA-256.

- `red-projection-qa01`: `e5643ec0b528ee132ea59330e8939bfb701e0f5419ca6800a017f4b0f96f466e`; `d40ceb2098e02d6e0a0ab90da5de602a38347a9af0eddcf735c2fb42aa30592f`.
- `red-projection-qa02`: `a3b7adc525a632bbca5b9eed00fe0211606cc07d9e38317415a53682da8781f9`; `0d95e89c3c48c936a63e97300ad8bec5dcf490dfca016bef0b211df458d2e48d`.
- `main-projection-qa01`: `1331a8bd1e76636dea128621eb440e2e6ece814ab32daff92aceb12a64fda569`; `cf6fd41573daa98a28f1f94fee5d42ea3f8ebd3b6c9832fdfd6f9f3b01ea9eb2`.
- `red-projection-plan-qa01`: `ebe166a45385b975d8e05b1d5da842e35bb30c8a2f987f61d165b92165ba0bb4`; `077df018dc54ac5588c5ca9d6fa307367a98a13f0a98756919ae04f73cfbad61`.
- `red-projection-plan-qa02`: `597b5cc79b400cc3a16d0a928efa31fb9881956c7e637268c0990f9ecee522fb`; `66160226a13ab6a958fafd6a1ccf1b1ec1b8e2c125b9daa3f711c872ea635282`.
- `main-projection-qa02`: `31765df93625664f4bc5ee8c88e8144219d0dbc9618bdb1acbb39771c18f1488`; `8d61f58c3d39f433553063729ababc87a3551df9dd65e4100658a075df53f196`.
- `main-projection-qa03`: `5012786e8920cba1c1071c1fd00dc96f72646a5879a52c57b51fe51eeb5e33d8`; `50cfd11982ddc0104a961e29d9b1bf99b3b6ea0deb1f29e660dd1b91e07418bd`.
- `regression-projection-qa01`: `d833f03c3a7f03c595fccade65803d3b998e4182bc0d66b98e87d097df24dab4`; `1a5a4da62fb5d6b851b5ca96fcf748d93f52f682358ad76348311528584ea180`.
- `worker-projection-qa01`: `d750721bf965b43740f1f5c591eea359c66926ab0b54cf9ea4a5065cf5861827`; `eba25308af33310afb81f0b9119a881aec9a881dc43dd5f3e667ed21dba95312`.
- `upstream-projection-qa01`: `c6a35a19c135910dd2f84f37d99f7bd9a6e35b8be3feb9bbd790850e1a06f99e`; `61baa2ce8032511c385c98d2b4a7293b65e2677a013f5273de699a36eec6864e`.

## Remaining acceptance boundaries

Read-only specialist source review found no scoped blocker. The specialist
did not run the tests; final JUnit and receipt hashes are checked separately.

This stops known forward mutations through current action boundaries; it does
not repair stored historical associations or prove completeness of old
evidence. Human audit/reconciliation and founder-facing review UX remain
open. The existing 409 text is not a reconciliation interface. Pending-deleted
conflicting rows remain retained until commit and conservatively block; no
normal action path here deletes them. No concurrency or scale guarantee is
claimed; indexed PostgreSQL plans and competing writers need separate proof.

Canonical final-manifest build/pip check/audit/SBOM/notices, complete regression/
restore, Windows/browser/provider/payment/operator acceptance and the full
recovered product/site/plan/workbook/resource-hub scope remain open. No new
schema, permission, deployment, main/inspection promotion or automation
activation occurs. C: headroom is about 1 GiB; expanded-build approval remains
separate and pending. The previous migration result is not rerun/relabelled.
