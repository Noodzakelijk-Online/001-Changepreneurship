# Action task projection retries — 2026-10-23

Status: scoped retry, rollback and legacy-compatibility repair, not production
acceptance. The recovered 17-message / 44-component / 13-foundation assignment
remains active. Main/inspection, deployment, permissions, retained data and
paused maintenance automation are unchanged.

## Reproduced failures

The real authenticated proposal route reuses its existing UserAction, but its
post-commit VOS hook unconditionally inserts another TaskRecord. Two exact
retries produce three tasks for one action, even after approval/completion or
an ambiguous failed send. A missing projection is similarly recovered twice.
The first native SQLite selection has 8 failures / 70 passes, 26.176s,
exit 1/no OOM/cap events; all eight new regressions fail for actual duplicates.

The expanded selection has 23 failures / 72 passes, 29.079s. It also exercises:

- Repair of missing projections at 15 recorded lifecycle states, without
  returning progressed work to PROPOSED or inventing completion times.
- A real TaskRecord NOT NULL failure during insertion. Without explicit
  rollback, the inactive SQLAlchemy session turns the response into HTTP 500
  even though the UserAction was already committed.
- Action/roadmap task identity: a plan's separate work items must not be
  completed merely because the parent action completes.

No provider is contacted. The real SQLite database, route, flush failure and
persisted rows are tested, not just expected helper calls.

## Implemented behavior

`record_action_proposed` remains a post-commit hook, not an outer-transaction
API. It rejects pending new/dirty/deleted ORM work before taking ownership of
the projection transaction, preserving the caller's uncommitted objects.
It locks owner then action through the existing lifecycle helper, refreshes
the source, checks ownership/binding/retained scope, and reuses the matching
task without changing its status, timestamps or content. A missing projection
can still be repaired by retry; simply skipping duplicate requests would lose
that recovery path.

New ACTION projections use the source lifecycle, not a fresh proposal:

| Recorded action states | New task state |
| --- | --- |
| PROPOSED, legacy REVIEWED | PROPOSED |
| APPROVED, legacy QUEUED | APPROVED |
| EXECUTING, MANUAL_SEND_REQUIRED | IN_PROGRESS |
| EXECUTED, OUTCOME_RECORDED | COMPLETED |
| CONNECTION_REQUIRED, DRAFT_ONLY, FAILED, STALE; unknown state | BLOCKED |
| CANCELLED, legacy EXPIRED/REJECTED | CANCELLED |

Completion time is copied only from recorded executed_at/execution_finished_at;
if neither exists it remains unknown. This projection neither approves new
work nor proves a business outcome. Ambiguous failed delivery stays blocked
and its action/result/audit is unchanged. Executed legacy-only history cannot
be attributed through a mutable current venture link without existing evidence.

The shared task lookup filters exact owner, venture and source action. It
prefers an existing ACTION task. For non-plan actions only, one standalone
legacy MANUAL_EXECUTION row remains supported. Operating-plan actions never
take that fallback: their roadmap rows are separate work. Multiple legacy
manual rows are not guessed, merged or edited; a separate canonical ACTION
projection can be materialized while preserving all those historical rows.
Approval, manual-start and manual-completion projections use the same lookup.
Existing duplicate ACTION rows are retained, not automatically deduplicated.

A failed projection flush now rolls back its own transaction, restoring a
usable session without undoing the already committed action. The hook remains
best-effort; recovery is retry-driven, **not a new durable outbox/background
delivery guarantee**. A completely unavailable database may still prevent a
response. No migration or global uniqueness constraint is introduced.

Primary SQLAlchemy guidance on
[failed-flush rollback](https://github.com/sqlalchemy/sqlalchemy/blob/main/doc/build/errors.rst)
and [refreshing loaded instances](https://github.com/sqlalchemy/sqlalchemy/blob/main/doc/build/orm/session_state_management.rst)
was checked through Context7. Existing lifecycle/readiness ADRs were read;
legacy action tables and historical data are not merged or rewritten.

## Compatibility correction and final results

The first 137-case main selection passed, but a broader existing recovery
module exposed one real regression introduced by the initial strict ACTION-
only lookup: 1 failure / 47 passes, 14.396s. A supported standalone legacy
manual task stopped completing. The unique non-plan fallback restores it.
The old duplicate-confirmation test could pass with two null timestamps; it
now also requires a non-null completion time and COMPLETED status. No assertion
is weakened. The roadmap fixture is corrected to use the actual operating-plan
action and writer, rather than an unrealistic VALIDATE_PHASE parent.

| Final serial selection | Passed | JUnit seconds | Peak bytes | Datetime warnings |
| --- | ---: | ---: | ---: | ---: |
| Binding, retry, fit, MAO identity/arithmetic (`main-idempotent-qa03`) | 144 | 41.138 | 285638656 | 3083 |
| Complete delivery-recovery module (`delivery-idempotent-qa01`) | 48 | 12.005 | 232808448 | 353 |
| Authorization/notification/lifecycle/workspace/email acknowledgement | 37 | 17.970 | 240357376 | 712 |
| Worker/SMTP safety | 55 | 5.240 | 209846272 | 70 |
| Six MVP authorization/pagination/mock/policy/assumption modules | 90 | 28.969 | 239046656 | 1131 |

Earlier 137/143-case passes are intermediate, not additional totals. The five
final groups total 374 distinct selected cases, verified by case-sensitive
JUnit classname/name identities (the parameter IDs False/false are distinct).
All final groups have zero failures/errors/skips, exit 0/no OOM and zero cgroup
memory-cap events. Source/test/runner hashes are checked before/after each
fixture. Results are selected regressions, not a full-suite acceptance claim.

Tests use Python 3.15.1/pytest 9.1.1 and eight attested native SQLAlchemy 2.1.6
modules in the cached-image overlay, not a fresh canonical install/build.
One nonroot/read-only/network-none fixture runs at a time, 512 MiB/no swap,
one CPU/64 pids, noexec scratch and a 90-second PID1 lifetime. Existing host
RAM/disk floors stay unchanged. No install, pull, provider, retained volume or
database service is used. The wrapper adds delivery/delivery-red selections;
existing selections/assertions and containment limits are unchanged.

## Retained receipts and remaining gates

Raw logs/JUnit remain outside Git under
`C:/Users/NO/AppData/Local/Temp/cp-action-binding-20261023-qa01`.
The explicit portable PowerShell 7.6.8 wrapper refuses evidence overwrite.
Each line gives attempt: log SHA-256; JUnit SHA-256.

- `red-idempotent-qa01`: `bee2a40002794cd45e3ebbc6a391b4185a661adc67e981f25e0d094ed8150c5e`; `c33115b725cbf16a4d064c65553703e50898f4ffa3a52b466626f76e9d540529`.
- `red-idempotent-qa02`: `f3d895d38eca0720ff190dc3dd3fb7db83f4a307f086efaad6d838cdd85b24da`; `e31485571e95383afe98c8a3c7414c5d424b4fe9173d78c8283f0e9d1b96881c`.
- `main-idempotent-qa01`: `dc36721ac2cd781daaff12c7bd28598509755aaa56e4a67e36cd0ec70678c386`; `33e686b356c9e5f9a139351ac8096c7cd2672d55bcaa682bf23a48df92e9ee35`.
- `delivery-red-idempotent-qa01`: `8daf1e8d8c282f0773951aa5dda686d69e7bd07f3b7dee1cf9fdfd5a4db7d215`; `fe0e55b2848f5c3447b78d5d343a4c9a1f055b62a9c930e41157cc4b52c48b9d`.
- `main-idempotent-qa02`: `e3fcc54555c995996255d638d9ca6a583934343aa22d9432b8f9845908fc9ec2`; `e1a8490b6db711140fc9ba0a97cd0171c1892209abcd53dc7627c7f5d32298c1`.
- `delivery-idempotent-qa01`: `71bfa51431349f15f6e771d2f2b182853f9d3cb4b11b1c83d13fcbb8ecddafc9`; `e879de43e21c88f8d2ca18019f251b33a71a95834f6151987b8e3487a0dd6ccc`.
- `main-idempotent-qa03`: `762874fe3878b7d61bed080311b4ec597c919f1b24a8e548ea34e570de85b0f5`; `ee6e32125a4b5a6862c3d1a0c53dcb21b6aaf7d3c6c213591621228c880770cd`.
- `regression-idempotent-qa01`: `927ebddb5573ff40b15bd93499df2f351cd924f5d612c1fa1d242ca0f054002c`; `5ca566fcb358b653c03c56ed5f683c6a775ebc4332094ff4eb5ddeb28f76ddd7`.
- `worker-idempotent-qa01`: `938ea4662494e2468e6b650397c41ebe2cdb045742951c3e72480ec99392e0c1`; `465b9a934e282e5b9c6964dabf9a5b6836089b3f1e93571fa2104acda40a2e54`.
- `upstream-idempotent-qa01`: `4c8fe622ad08bbf15402cc949c51427b466b994d1f5622434646472f405a2d86`; `54005ffaf77722b159b59d7bcf884c70cb5cd7607a21fbb8953a2ec93ad52d7c`.

All 20 log/JUnit receipt hashes were rechecked after the final run. No owned
fixture remained running at readback; unrelated containers were preserved.

Read-only specialist review did not run tests. PostgreSQL owner/action-lock
serialization is not established by SQLite; a separate bounded race trial
was requested and remains unexecuted pending approval and resource checks.
Historical duplicates/reconciliation/review UX, indexed retained-data scale,
canonical build/audit/SBOM/notices, complete regression/restore, Windows/browser/
provider/payment/operator and the full recovered product/site/plan/workbook/
hub gates remain open. C: headroom dropped below 650 MiB during this increment;
no expanded build, unsafe cleanup or new service starts. Prior migration
results are not rerun or relabelled.
