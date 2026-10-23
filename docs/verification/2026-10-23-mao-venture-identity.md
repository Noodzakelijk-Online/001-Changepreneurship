# MAO owner-scoped venture identity — 2026-10-23

Status: the report's ID-domain defect is reproduced and repaired. This is not
completion of action attribution, issue #118, or production acceptance.

## Defect and scoped change

MVP action writers put `Venture.id` in `mvp_venture_id`, whereas SMTP/VOS
receipts reference `VentureRecord.id`. The report previously compared those
numbers directly. A valid legacy 100 -> canonical 1 link was missed; a raw ID
collision could count an absent, unlinked or other-owner legacy reference.
The earlier integration fixture accidentally hid this distinction by storing
a canonical record ID under the legacy key without creating a legacy row.
That fixture now uses the explicit canonical `venture_id` field.

The report now loads candidate legacy links in one batch, keyed by both legacy
ID and owner. The existing independent canonical-record ownership check stays.
Canonical-only references still work; explicit dual references must agree
after resolution. Missing/null/malformed, boolean, nonpositive, oversized,
foreign or conflicting references remain unverified, not successful outcomes.
Signed-64-bit validation prevents oversized JSON integers reaching SQLite's
integer binding. There is no latest-record fallback or stored-data rewrite.

The schema permits one ACTIVE canonical record per owner, not one record in
total: the unique index is partial (`uq_venture_record_user_active`). Inactive
history must remain eligible. Tests include an owned inactive record and a
newer active record, with deliberately colliding legacy/canonical numbers.
No schema constraint was weakened to make the fixture work.

Activation, consent, cohort suppression, 40% target, exact arithmetic and
unknown-outcome treatment remain unchanged. Excluded references remain in
the activation denominator. The returned provenance explains the ID domains;
limitations explicitly say the legacy bridge is the CURRENT owned linkage,
not an immutable snapshot of its approval-time value.

## Actual regression evidence

The final pre-fix selection completes **29 tests: 11 failures, 18 passes**,
no errors/skips, 11.663s. Assertions show both false negatives and false
positives in the actual report using persisted synthetic SQLite rows. The
five prior arithmetic cases and existing consent/suppression/auth cases run
alongside them; arithmetic query fakes remain separate from persisted tests.

After the service change, the selection plus zero/oversized-ID controls
completes **31 passes**, 10.336s. A read-only specialist then identifies a
useful additional boundary: both owners must have qualifying receipts, so
the foreign legacy row is included in the batch query and the composite
dictionary key itself must enforce ownership. That extra case is added.
The final unchanged production code completes **32 passes**, no failures,
errors or skips, **10.173s**, with **959 datetime deprecation warnings**.
This is not warning-free verification.

Final container state is `exited|0|false`; all memory cap/OOM events are zero,
peak **244035584 bytes**. Inputs have matching hashes before/after the run.
Python 3.15.1, pytest 9.1.1 and all eight native SQLAlchemy 2.1.6 modules are
attested through the existing explicit source/checked-bytecode candidate
layout. This is NOT a fresh canonical dependency install or image build.

The fixed cached fixture runs serially: network none, read-only, nonroot,
dropped capabilities/no-new-privileges, noexec scratch, one CPU, 64 pids,
512 MiB/no extra swap and a 90-second PID1 bound. No PostgreSQL service,
SMTP delivery, provider call, production secret or retained database is used.
It bootstraps a disposable SQLite file, then the repository fixture uses a
separate in-memory test database. Direct in-memory application startup is
not repaired or proved by that test bootstrap.

## Earlier fixture failures retained

The first attempt failed 16 cases at setup because it created two active
records for an owner, violating the existing partial unique index. It is
not the intended product RED. The next attempt correctly reproduced eight
ID-domain defects, but its additional boolean result was a fixture artefact:
SQLAlchemy JSON change detection can regard `True` and `1` as equal. The
final fixture includes a distinct case marker, expires the JSON attribute,
and verifies persisted reference types/values before calling the report.
The final 29-case RED above, not either preliminary attempt, is authoritative.

Raw logs/JUnit remain outside Git. SHA-256 identities:

- Initial two-active-record setup log: `f7652bcde7b3ffbceba305188345231cf7af3a6a191b306f89c4820ba71ab008`.
- Initial setup JUnit: `a515abeafac1359fd03c348e4f6363a70c9acf7ede576644a4791885c24a98a9`.
- Preliminary 25-case log: `6edb9ac97f3f3042f8abf9b40162805e791dd51c507f9a00d3d489dcf54d3e5d`.
- Preliminary JUnit: `8113aa4582c1525d521d419600de75082a9ea783c04a9ad782cad89747987993`.
- Final pre-fix 29-case RED log: `059fce98c3dc31b2b05645e60c15bbe59e2f61a5f2ad7e4b8b221e8016b30454`.
- Final RED JUnit: `3c3ae0d95a74e4b91e5e74521b6e5a5489efb9a77c3ef2da46752f44fdec8cfd`.
- Intermediate 31-case GREEN log: `d339756ba7ff0545971894d89fbe90f6d542b0421e6541655ce75a4fc6c19909`.
- Intermediate GREEN JUnit: `70ea33a14e9800f594cea66dcd9a33953c9ab1cc9b55a77d5b581453c2ec639e`.
- Final 32-case GREEN log: `d48fd5c818cba974f185307897af21775a91b210477fcf07a041ceaf001543c6`.
- Final GREEN JUnit: `1c23164cffdf68468d81721b3e054c346c0553068400303a522dca57b26f88af`.

## Separate remaining pipeline and release gates

The actual `sync_from_venture_state` action writer currently preserves neither
venture-reference key, although its source state contains a canonical ID.
MVP writers have the legacy key but do not supply the Venture-State activation
flag/source-version pair by themselves. This report correction does not make
those paths a fully working end-to-end MAO pipeline.

Execution, proposed/approved/manual VOS records and outcome recording still
independently select the owner's latest record. Historical active/inactive
records show why those writers/readers need a coordinated owner-safe binding
contract and approval-preserving tests. No historical attribution is rewritten
and no missing reference is guessed here. Immutable approval-time identity,
direct-memory SQLite boot, PostgreSQL and full action/MAO acceptance remain open.

The expanded backend-build question remains pending; C: is about 1.3 GiB free.
Canonical Alpine build/pip check/audit/SBOM/notices, complete regression/restore,
Windows/browser/provider/payment/operator evidence, and the full recovered
17-message / 44-component / 13-foundation plan/workbook/resource-hub scope stay
open. No promotion to inspection/main, deployment or automation activation.
