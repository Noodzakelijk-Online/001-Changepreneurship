# Action venture binding — 2026-10-23

Status: forward action attribution is repaired and selected integration and
safety regressions pass. This is not full product, MAO, PostgreSQL, shipping
image, provider, browser or deployment acceptance. Issue #118 remains open.

## Reproduced defects

The initial 13-case selection fails all 13 assertions (7.517s, no errors or
skips, exit 1/no OOM). Actual routes and dispatcher show that:

- State sync drops the canonical venture ID and reuses another venture's
  action when its input hash is unchanged.
- Proposal/approval tasks, manual completion metrics and outcome evidence use
  the owner's latest record rather than the action's specified venture.
- Dispatch follows a changed legacy link, and foreign/conflicting references
  do not prevent outcome mutation.

The fixture uses owned inactive record 11, current record 22, foreign record
33 and legacy Venture 101 -> record 11. It preserves the partial uniqueness
constraint: only one active canonical record per owner. Provider dispatch is
spied, never sent. The later legacy-outcome fixture explicitly obtains a new
approval; an old executed legacy-only action without frozen attribution is
instead covered by a separate rejection test, not retroactively blessed.

## Implemented identity contract

`ActionVentureBinding` keeps canonical `VentureRecord.id` (`venture_id`) and
legacy `Venture.id` (`mvp_venture_id`) separate. It verifies both ownership
boundaries and explicit dual-reference agreement. It accepts an owned
pre-Phase-2 legacy venture whose database bridge is still null. That is not
the same as an explicit null/invalid ID supplied in a payload: malformed,
boolean, nonpositive, oversized, foreign and conflicting IDs are rejected.

New proposals receive their canonical snapshot BEFORE deduplication/content
hashing. New owner, workspace and system-auto approvals append a strictly
typed versioned binding to their existing audit evidence. Approval does not
rewrite the reviewed payload or old audit entries. Explicit unbound approval
is recorded as such, and later adding a venture does not match that approval.

Readers validate current references against recorded approval evidence.
Unbound historical work stays unscoped; it does not acquire the latest venture.
Legacy recipient payloads stored as strings/lists remain readable as unscoped
history, while new proposals require an object. Old bound actions without
approval-time binding cannot authorize fresh execution. Historical legacy-only
outcomes/manual retry projections without canonical evidence are held for
review rather than following a mutable bridge. No historical row is rewritten.

Scope is used in proposal/approval/manual-start projections, dispatcher,
manual completion and outcome evidence/VOS recording. Invalid binding returns
founder-safe `ACTION_VENTURE_BINDING_INVALID` / HTTP 409 before those mutations.
Workspace rejection remains possible even when approval scope is invalid.

Additional coordinated changes:

- Sync preserves the owner-checked state ID. Its source version is the bounded
  64-character SHA-256 of input version, action contract and venture identity;
  different ventures cannot reuse the same action on an equal input hash.
  An eight-digit historical ID in post-journey sync exercises this boundary.
- Phase 2-7 callers pass the actual submitted venture to the phase-action
  helper. Its dedup/hash/system approval use the same binding contract, rather
  than owner+action-type dedup across ventures. The helper and state-machine
  tests pass; this is not complete phase 2-7 provider/submission acceptance.
- Fit queries join canonical records to all owned legacy links and select the
  latest applicable assessment. A raw canonical/legacy numeric collision no
  longer selects an unrelated permissive fit. Existing restrictive fallback
  remains; malformed claim-time references do not obstruct receipt recovery.
- Dedup includes the legacy-only hash alias so adding a canonical snapshot
  cannot bypass an old unresolved ambiguous send. No receipt is deleted.
- Durable completed/ambiguous reconciliation still precedes fresh dispatch;
  definitely pre-contact retry requires fresh binding validation. The three
  new classification controls stub that boundary, not real provider receipts.
- MAO's batch path checks typed approval binding when it exists without adding
  per-row database lookups. Three actual aggregate tests cover matching,
  conflicting and boolean-version audit evidence. Historic reports without
  such evidence retain their documented CURRENT-link limitation.

## Final serial verification on the same production sources

| Selection | Passed | JUnit seconds | Peak bytes | Deprecation warnings |
| --- | ---: | ---: | ---: | ---: |
| Main: binding, fit, MAO identity/arithmetic (`main-qa05`) | 72 | 27.131 | 256073728 | 1738 |
| Authorization, notifications, lifecycle, workspace, email acknowledgement (`regression-qa02`) | 37 | 16.677 | 238002176 | 713 |
| Six MVP authorization/pagination/mock/policy/assumption modules (`upstream-qa02`) | 90 | 30.460 | 236425216 | 1131 |
| Queue worker and SMTP safety modules (`worker-qa01`) | 55 | 4.621 | 209707008 | 70 |

These are **254 distinct selected cases**, not a full-suite result. Each final
selection has zero failures/errors/skips, exit 0/no OOM, and zero cgroup memory
cap events. Existing datetime deprecations remain; this is not warning-free.
Only tests/fixture corrections change between the final selections, not the
production implementation. Earlier passing selections are not added again.

All runs use the fixed cached diagnostic image, real eight-module native
SQLAlchemy 2.1.6 overlay, Python 3.15.1/pytest 9.1.1 and the previously verified
source/checked-bytecode candidate layout. No new dependency installation or
canonical image build occurs. Fixtures run one at a time, network none,
nonroot/read-only, dropped capabilities/no-new-privileges, one CPU/64 pids,
512 MiB/no extra swap, noexec scratch, 90-second PID1 ceiling. Retained database
volumes, production secrets, external providers and public ingress are unused.
App tests bootstrap a disposable SQLite file and reset to isolated test
databases; direct in-memory application boot remains a separate open defect.

## Retained intermediate failures and evidence identities

The first main attempt is 51 passes/1 test failure: the new test assumed every
old audit entry had `event`. Using `get` handles the existing mixed audit
format; the production resolver already did so. A subsequent 67-case run
passes, but predates the final historical-manual retry guard. The next
69-case run fails only because its new test omits the existing required
`result_summary` argument. After that fixture correction 69 pass; three MAO
audit regressions then produce the final 72-case result.

The first 37-case regression has 36 passes/1 actual compatibility regression:
legacy text recipient data gets 409. The read-side unscoped-history fix restores
that test without accepting malformed new proposals or using latest venture.
The first MVP selection has 89 passes/1 invalid fixture: it invents legacy ID
31 without a Venture row. Creating the owned pre-Phase-2 row repairs the
fixture, not weakens ownership. All intermediate logs/JUnit remain retained.

Raw evidence is outside Git under `cp-action-binding-20261023-qa01`.
Each line gives attempt: log SHA-256; JUnit SHA-256.

- `red-qa01`: `098be71d6531e29256a0717e5ce881a70972f85b0d0e2e09295b97b34bb60e68`; `828790b3f2935077f4dd50705ab629dbd571594b1342581f5f25b580daf8cd39`.
- `main-qa01`: `7b0b0fcc33a066d4b1718464681830a6d74352c7e8d28ecaa11b7829ba8d934d`; `6b0a3fc9cd8d2e427fc532763f11945fcba8b2d85cf21a9358e0fe01343aad22`.
- `main-qa02`: `f4c6f00e5d9fc1bf4c3bcf69730444fb79e6d403000e23e0484c1a7ace325bcd`; `4ab549492124da05797e667d0fed663a9dea304fd6d4a6ff4c4ab462ff5aea05`.
- `main-qa03`: `2d0432c2c25c8b4d25330d10c47f9af5dfc0c9e012ac015c396f4f4836ed8f23`; `39e1e042becd1071c9cab74d57280dc1a95ddd952de1ad6953ff317326de4862`.
- `main-qa04`: `4a460a5fed775485eac65261591dc6a572ec390890949f58c10fe6b53b372d49`; `7f0735bd51eec9b5ba65121e213729680b6df7f3be8fe0d8283e365191fb3e58`.
- `main-qa05`: `80e4dfb8ec0691127c0cf8137b4fcf95ef417ca6f0d2da61aa38046743aa12b2`; `b46a120cdb25ca70d20cd85a6d4e6ddaa1b6e78c01e7f037433b8244e5f959bc`.
- `regression-qa01`: `f0ee36b6babc60af5dec681f95ac553f31a81796d920e48779a3d7e93b4ca981`; `ce58a01a76945ac33fb3729c5d9973c814ce788abc8d1b16e8d6431e8be3cdd1`.
- `regression-qa02`: `b4529b9a98fad466142a5df5456015046b5b4bb241f11d1b4fb2182927cd5c50`; `bff7a54ffa76c8739b07c5f77873db812b15c2af6b988c1e3e7552e3b597d9b0`.
- `upstream-qa01`: `99c0591635b44f948f500869170b1eda3c47a0ef292612b462f3383ad10e3d23`; `78b7b65e97621f04946902afc804853c5da4587ba785108a45cf530b1e17e5a5`.
- `upstream-qa02`: `e8b7b38b8461186c01bbcebe3596e137ac94bfb7cc602b94e26133735fbbb44b`; `cd25dc7746059801fdeca768732ebbe0ba195c2fefefea7250d6a2c65b2fcbeb`.
- `worker-qa01`: `01b372f5bd084863d656e4907166e20263da1b0421a0c66aae539e0dd7bad408`; `b889334d534205869689774777ab775d3c9f5d519db68f503284513e605b5d29`.

## Still required before rollout or promotion

Historic tasks/outreach/evidence may already contain wrong or unknown links.
This increment deliberately performs no automatic correction. Audit and human
reconciliation of retained attributions, clear founder-facing review UX, real
SMTP/provider acceptance, PostgreSQL concurrency and full phase journeys remain
required. A 409 is not a claim that missing historical attribution was recovered.
Existing non-blocking projection failure boundaries are not redesigned here.

The independent read-only review identified ownership, receipt classification,
null/history, manual retry and source-version edge cases addressed above. It
does not replace production acceptance. SQLAlchemy JSON persistence guidance
was checked through Context7 against the
[upstream documentation](https://github.com/sqlalchemy/sqlalchemy/blob/main/doc/build/core/custom_types.rst);
tests replace dictionaries/lists and verify actual persisted behavior.

Canonical Alpine build/pip check/audit/SBOM/notices, complete regression/restore,
Windows/browser/provider/payment/operator and the full recovered 17-message /
44-component / 13-foundation plan/site/workbook/resource-hub obligations remain
open. C: headroom remains about 1.2 GiB; the separate expanded-build request is
pending. Main/inspection are not promoted, no deployment occurs, maintenance
automation stays paused, and no retained data or account permission is changed.
