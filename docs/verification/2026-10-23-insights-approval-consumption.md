# AI Insights: durable one-use approval consumption — 2026-10-23

Increment after `92d01d5b3894b541794dcfbc3eeda3514bb45c7a`. This closes a
specific replay/financial-authority defect, not the complete production gate.
The recovered 17-message assignment and full 44-component/13-foundation scope
remain active. No public ingress activation, retained database migration,
deployment, main/inspection promotion or maintenance reactivation occurred.

## Defect and implementation

The signed cost quote bound report inputs and prices but had no one-use
identity. Replaying an approved refresh after completion or a provider-failure
refund could enter the request path again. Two real-signature/offline-SDK
regressions initially failed their required409 denial: observed200 and503.
The rate-limit reproduction made two SDK transport calls. No paid provider
or external network was used.

Version2 quotes now include a canonical random UUID4. Both actual consumers,
the existing route and private owned execution, validate the exact original
signature, owner, report, refresh intent, provider/model, token bounds, price,
multiplier and original600-second expiry. Recalculation does not issue fresh
approval authority. Version1 quotes require a fresh estimate; historical ledger
rows are not assigned invented identities.

A domain-separated SHA256 fingerprint of the UUID, not the serialized token,
is inserted in the existing credit ledger atomically with the reservation and
debit. User/account locks, an all-status lookup and a global unique constraint
prevent a second consumption. Expiry is rechecked after lock/reconciliation
waits and before debit. Refunding or resolving the original reservation does
not restore approval authority. Lost commit acknowledgement remains uncertain;
it is not treated as permission to debit, refund or dispatch again.

PostgreSQL/SQLite SQL triggers prohibit changing the fingerprint, including
clearing/replacing it or assigning one to a historical row. The migration adds
a nullable column, action/length check and unique constraint. Downgrade refuses
to discard any consumed identity; PostgreSQL takes the ledger lock first.
After consumption, do not drop the column or disable guards as a rollback
shortcut. Preserve the schema and use a reviewed forward repair. The full
migration chain and retained-backup restore still need separate acceptance.

Read-only replay denial happens before legacy cache/compensation recovery,
including genuinely signed expired consumed tokens. Because an earlier lock
can be released before recovery, that check alone was insufficient. Three
additional service guards prevent a new request from taking over, recovering
or automatically refunding any unresolved version2 reservation. Only the
original execution's existing direct settlement/refund/publication authority
can finish its normal path. Unresolved rows require operator reconciliation;
this increment does not invent that workflow or reconstruct executor claims.
Historical NULL-identity recovery behavior remains tested separately.

No token, prompt, report or new retention table is persisted. The field is not
in public ledger receipts and is redacted from the existing privacy export.
Normal account erasure retains its existing ownership/lifetime gates and
ledger purge. This is one-use approval consumption, not exactly-once provider
delivery, durable report recovery, cancellation or automatic refund authority.

## Verification and source identity

Final frozen source: index tree `58c5b323f6f75a0f87828aa95500d84f5fa6a036`.
The final SQLite archive's eleven changed Python files match staged bytes.
All production/migration members in the PostgreSQL archives also match final
staged bytes; two test files changed afterward, as distinguished below.

- Final serial SQLite/offline-SDK selection: **245 passed,0 failed,0 skipped**
  across seven nodes: replay19, cost approval16, SDK transport10, credits35,
  credit reconciliation4, privacy38, provider failure123. Real signed quotes,
  real Groq SDK with controlled HTTPX transport, expiry, rollback/ACK loss,
  refund replay, immutable identity, export and receipt redaction are covered.
  The legacy failure fixture uses synthetic verified bindings; it is not
  cryptographic proof. Separate real-signature tests provide that proof.
- Actual disposable PostgreSQL: **6 passed,0 failed,0 skipped**. Two separate
  connections racing the same approval produce one reservation/debit. Native
  SQL clearing/replacement fails with23514; duplicate insertion with23505.
  Actual incremental migration upgrade and permitted/refused downgrade run
  in isolated minimal schemas, not a retained database or full restore.
- First native registered HTTP selection: **2 passed/1 failed**. Settlement-
  and resolution-ACK-loss cases pass on the same production bytes. Success
  fails before request execution: `HTTP outer control warmup unconfirmed`.
- Expanded native HTTP verification: **0 passed/3 failed**, all at that same
  pre-execution warmup boundary. New assertions for a second native HTTP
  process replaying the same approval are present but **unreached**. They are
  not runtime acceptance. The cause is not established; sufficient measured
  free host RAM does not explain or waive these failures.
- Final Node26.12.1 serial selection: **975 tests;974 passed;1 failed;0 skipped;
  0 cancelled**. The real PostCSS/Nano ID dependency-graph test still cannot
  resolve `vite/package.json`. No frontend dependency graph was installed and
  no gate was skipped or stubbed. All eleven changed Python source identities
  remained unchanged during this run.
- Earlier broad SQLite result was239 pass/3 fail: old tests expected historical
  automatic recovery on newly fingerprinted rows. The final tests preserve all
  historical assertions and add separate version2 non-recovery cases. No
  historical acceptance was removed. Earlier28/82-check runs overlap the final
  selection and must not be summed as distinct coverage.
- Read-only specialist review identified the compensation race and reviewed
  the service guards, schema/export boundary and historical/v2 fixture split.
  This is source review, not independent production or legal certification.

The cached Python3.15.1/Groq1.7.0/PostgreSQL18.6/Redis8.10.2 image is fixed at
`sha256:619c003c5341b5b523f511de059a7f64be47afb9be40e4bfa6754ae976b3cf71`.
Fixtures use no network, nonroot/read-only execution and one serial workload.
SQLite/SQL caps remain512MiB; HTTP768MiB. Original startup10/request15/node120
seconds remain unchanged. All fixture terminal states report no OOM; services
are stopped. This is not evidence of Windows native HTTP acceptance.

Evidence outside Git: `cp-insights-approval-light-20261023-qa01`, final
`sqlite-final2-reports`, `pg-sql-reports`, both HTTP report sets, `node-final.json`
and logs. Frozen normalized archives:

| Selection | SHA256 |
| --- | --- |
| Final SQLite | `e60fcac1680ae733c53050ebb14af1aa5fd35c75705baee2a2092f1e9e197b5a` |
| PostgreSQL SQL | `c78e2a6d9d568b9dd781a6b32446237b7c6415a3e7e811720f04e16a887393a1` |
| First HTTP | `e808d3ff24c5d8608dc74588fd8e70b625d6c49dfe3a4eec0a3e03a9b76b9168` |
| Expanded HTTP | `4b6389991a0e9b70f231ef17d9b9888b4d487136a08b98b59d13a84d2af9ff1a` |

The SQL/first-HTTP archives predate final test-only changes in provider failure
and native HTTP acceptance. The expanded HTTP archive predates the final
provider-failure fixture correction; its three nodes fail before using it.
Do not describe those archives as a complete final-test-tree passing gate.

## Remaining release gates

Measure and repair outer-control startup under the original limits; prove the
second-native-process replay, full public owned-ingress/pool lifecycle, durable
outcome recovery and operator reconciliation. Browser NL/EN waiting/reload/
owner-switch behavior, exact graph/lint/build, complete backend/PostgreSQL/
migration/restore, dependency/license/SBOM, hosted CI, real provider/payment and
privacy/operator acceptance remain separate. The focused passes above do not
authorize promotion or deployment. Maintenance remains PAUSED.
