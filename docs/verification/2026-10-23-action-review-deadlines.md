# Pending action review deadlines — 2026-10-23

Status: scoped approval/projection repair, not production acceptance. The full
recovered 17-message / 44-component / 13-foundation assignment remains active.
Main/inspection, provider access, deployment and paused automation are unchanged.

## Reproduced failures and contract

New proposals already record a 72-hour `expires_at`, documented in
`UserActionService` as the default expiry for pending actions. The owner and
workspace approval paths accepted PROPOSED/legacy REVIEWED records without
checking this deadline. They also accepted the separate `is_stale` source-change
flag. The only TTL sweep has no repository caller/scheduler registration; it
cannot be relied on as an approval gate. No new expiry duration is introduced.

The actual first native SQLite RED is **12 failed / 102 passed**, JUnit 34.097s,
exit 1/no OOM, zero memory-cap events, peak 269279232 bytes, 2128 datetime
warnings. Four owner HTTP requests return 200 rather than rejecting obsolete
approval; four workspace helper calls incorrectly approve; four late task
projections misleadingly create PROPOSED work. Both pending lifecycle states
and the independent expiry/source-change cases are covered. No provider call
or production database is involved.

The initial guard passes 170 selected cases (45.159s, peak 293834752 bytes,
3359 warnings). That is an intermediate result, not a final total. Review then
identified a check-to-payload-validation timing gap. A controlled clock advances
from just before to just after the deadline across the acknowledgement
method-call boundary, without sleeping or mutating the action. The initial
timing fixture uses a non-email action and therefore takes acknowledgement's
fast path; it does not prove email field/hash validation. The actual timing RED has
2 failures / 128 passes, JUnit 35.405s, exit 1/no OOM/cap events, peak
280133632 bytes, 2247 warnings. Both owner and workspace validation must
finish before the eligibility check. These failures are retained, not hidden
by the intermediate green selection. The first timing repair passes 172 cases
(47.033s, peak 295911424 bytes, 3387 warnings), also intermediate. Final timing
coverage additionally exercises a genuine email recipient/subject/body and its
valid content digest before advancing the clock; those are separate from the
original non-email RED controls.

## Implemented behavior

- A shared read-only pending-proposal predicate checks PROPOSED/legacy REVIEWED
  only. Expiry and the independent source-change flag both prevent new approval.
  A recorded deadline equal to the observed time is expired; naive database
  timestamps mean UTC, while aware timestamps retain their instant/offset.
- Historical rows with no recorded deadline keep their prior compatibility
  behavior; absence is not silently interpreted as expired. New proposals keep
  their existing 72-hour deadline. No historical backfill is performed.
- Owner approval checks after payload validation using the timestamp persisted
  as `approved_at` and in its approval audit. Workspace checks after binding/
  payload validation and before mutation/transition. Its existing transition
  timestamp is separate: this is a wall-clock eligibility check, not an exact
  commit-time, monotonic-clock or PostgreSQL-concurrency guarantee.
- Rejected approval attempts leave source state, payload, timestamps and audit
  unchanged. Owner responses use the existing 400 ACTION_APPROVAL_REJECTED;
  workspace responses use the existing 409 not-reviewable path. Workspace
  rejection remains available rather than forcing approval or deleting history.
- A missing proposal task is materialized BLOCKED when its source needs fresh
  review. Existing task history is not rewritten. Recovery remains retry-driven,
  not a durable outbox or a global uniqueness guarantee.
- Already-approved execution is not invalidated by the old proposal deadline.
  The existing stale-input, consent, commitment, owner/binding, dispatch and
  receipt safeguards remain separate. A real authenticated manual lifecycle
  control executes/confirms approved work with an old proposal deadline.

Exact-boundary tests exercise one microsecond before/equal/after across naive
UTC, aware UTC and UTC+02:00, with both naive/aware observation time. These are
pure clock controls, not native PostgreSQL timestamp or concurrency evidence.
Other tests exercise persisted SQLite and authenticated owner/workspace routes.

## Final verification

| Final serial selection | Passed | JUnit seconds | Peak bytes | Datetime warnings |
| --- | ---: | ---: | ---: | ---: |
| Binding/retry/deadlines/fit/MAO identity/arithmetic | 174 | 43.006 | 293986304 | 3411 |
| Authorization/notification/lifecycle/workspace/email acknowledgement | 41 | 18.680 | 238354432 | 836 |
| Complete delivery recovery | 48 | 11.423 | 234508288 | 353 |
| Worker/SMTP safety | 55 | 3.940 | 210804736 | 70 |
| Six MVP authorization/pagination/mock/policy/assumption modules | 90 | 30.890 | 236433408 | 1131 |

These five groups total 408 distinct case-sensitive JUnit classname/name
identities, independently counted after the final run. All final groups have
exit 0, zero failures/errors/skips/OOM/cap events and unchanged before/after
bound-input hashes. Intermediate 170/172-case passes are not added again.
Datetime deprecation warnings remain; this is selected regression coverage,
not a full-suite or production-acceptance result. No final production source
changes occurred between these five selections.

The unchanged fixture uses cached-image Python 3.15.1/pytest 9.1.1 plus eight
attested native SQLAlchemy 2.1.6 modules, not a fresh canonical install/build.
One nonroot/read-only/network-none fixture runs at a time, 512 MiB/no swap,
one CPU/64 pids, 90-second PID1 ceiling. No pull/download/install, PG/Redis
service, provider, retained volume or production data is used in this increment.
Existing host resource floors remain in force.

## Live tool-version readback

The official latest-stable release APIs were checked again on 2026-10-23:
[PowerShell 7.6.8](https://github.com/PowerShell/PowerShell/releases/tag/v7.6.8),
[Git for Windows 2.56.0.windows.3](https://github.com/git-for-windows/git/releases/tag/v2.56.0.windows.3)
and [Gitleaks 8.30.1](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1)
still match the existing portable tools. The
[official Windows static Docker index](https://download.docker.com/win/static/stable/x86_64/)
lists 29.9.2 as its highest version. `docker/cli/releases/latest` returns 404;
that failure is not misreported as an up-to-date check. The installed daemon
is not upgraded or restarted.

[GitHub CLI 2.103.1](https://github.com/cli/cli/releases/tag/v2.103.1) was published
at 2026-10-23T16:24:01Z; the available portable tool is 2.103.0. The official
amd64 ZIP is 15195839 bytes, SHA-256
`a1d22e6f0dea586cf69478aaccbc6e3370dbc954c383cd412b9959635591dc5f`.
Its changelog concerns skill-warning/auth hints and a dependency update, not
application runtime behavior. Approval for this exact portable patch was
requested separately; it has not been downloaded or installed. This is an
explicit latest-tool gap, not an all-tools-current or automated-maintenance
claim. Other project dependency/tool inventories are not wholly refreshed by
these five lookups. The recurring check stays paused.

## Receipts and remaining gates

Publication preflight did encounter an execution error: the previously checked
temporary scanner executable was no longer present. The shell continued because
a command-not-found error left the old LASTEXITCODE unchanged; code commit
`1a8903c0d34da03ce727ca442f0a441946cfcb84` was pushed before its secret scan.
That failed launch is not reported as a passing pre-commit scan. Subsequent
commands use terminating PowerShell errors. The existing cached 8.30.1 ZIP
matched the fresh official asset digest
`d29144deff3a68aa93ced33dddf84b7fdc26070add4aa0f4513094c8332afc4e`;
it was extracted without download into a new task-only temporary directory.
The executable matched the previously verified SHA-256
`17157e2ee8b76fc8b1d8bee607a250e34b8a8023c8bc81822d4b5ee4d78fcb7c`.
A real post-commit `gitleaks git` scan of exactly
`b94ebaa923a6bf931e9119b036fa8f24edfee477..1a8903c0d34da03ce727ca442f0a441946cfcb84`
then scanned one commit / approximately 23962 bytes, exit 0, no leaks found.
The earlier failed launch remains failed; the later successful scan does not
retroactively make it a pre-commit pass. No application source changed as part
of restoring the tool. This chronology remains explicit.

Raw logs/JUnit stay outside Git under
`C:/Users/NO/AppData/Local/Temp/cp-action-binding-20261023-qa01`.
Each pair lists log SHA-256; JUnit SHA-256, not customer data or runtime output.

- `red-expiry-qa01`: `26e30660189fd7de12b7518ff5552705726ca1bfb5d5252597199c7e8b840ac9`; `662100df1dfd9833269b9e476e5cf79142c2475b55db1dfd52905b022f1788b9`.
- `main-expiry-qa01` (intermediate): `be3d464541abdcb7a73ae220f43f7f95147a5f6a5cf94a703c4159357bf36deb`; `9e9391d6d18f280e7c1217e7f627ddc9f3a6c2fd4a11f6adcd3add8fe941b50f`.
- `red-expiry-timing-qa01`: `353b8a1457c8b4c69510b3f4b2f8d9b95880ec51d53c0a8acac404c3706256f3`; `8ad3e119d25fba1812c77c4637e8fa3712e649391b6466003655821011517797`.
- `main-expiry-qa02` (intermediate): `23539c88e69bd2ba9a6b5dc35606eebf05a883df7f531def26ffd24211ac2a61`; `9481be04df572dd36f3970bbb6d7baec1e73398b2686a1632651f0fa99df7ac3`.
- `regression-expiry-qa01`: `04815155e7cecb64b5b9bea1c2f3abe7e36dc632ff9108e2c187a037918eab51`; `b63b5bf54ef3e7bf134a64f03388c44b7ad01e095d80bcbe99c61069e2a7ab18`.
- `main-expiry-qa03`: `b1f4bc8f7e8ecbbe6d9f3424c4cb345834e68e285cfbbc4b157fe3d9cb9ad7b8`; `e81b13d363badcb82357b6f3fef96539f615fd3a93772cd73f55ee9c182ae203`.
- `delivery-expiry-qa01`: `2a754a07a0fa3fb6b9e82b93a0d3a21a0dca22282a757a4a1440fe05e6728123`; `3069746a6d046f9027657dc5fda657f5b0dfb28b95daebc9280407e0da80a048`.
- `worker-expiry-qa01`: `103f1bcd787dc72fb468bd8c31fb9a61592916412941cd16e7aae5ecc4526a8f`; `7d809c9612a0397695300f8c49db3e6161ba1d63ae2d3c318cd2afed8bcc1ca4`.
- `upstream-expiry-qa01`: `4fd10db173059de9415306c04857a1e91dd6f64f0ff4425e656e1b10fcaaff6a`; `ba4a5d8567fa362a5969ea04d2ce5fc9e96ecc3814d758a17092698e8036d22d`.

All 18 log/JUnit hashes were rechecked. All owned fixture handles are terminal;
unrelated running containers are preserved. Read-only specialist review found
no scoped blocker and independently checked the 174/41-case receipt pairs.

Read-only specialist review confirms the existing pending-only TTL contract and
does not run tests or services. The unregistered sweep remains unscheduled;
pending/review listings may still show expired historical records, and current
generic errors are not a refreshed-proposal UX. No old task/status/flag is
rewritten and no new scheduler is activated. That follow-up remains explicit.

PostgreSQL race approval and expanded canonical-build approval remain pending.
C: headroom fell below 650 MiB earlier in this increment, then recovered above
2 GiB without any cleanup by this task. No heavy build or unsafe cleanup is attempted.
Historical reconciliation/review/indexing, full canonical build/audit/SBOM/
notices/regression/restore, PostgreSQL upgrade/concurrency, Windows/browser,
real provider/payment/operator and full recovered product/site/plan/workbook/
hub acceptance remain open. Earlier migration results are not rerun or relabelled.
