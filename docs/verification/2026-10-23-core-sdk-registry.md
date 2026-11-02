# Core-only SDK execution registry — 2026-10-23

Status: focused implementation and bounded verification, not production
acceptance. This follows the [outer-sealer checkpoint](2026-10-23-core-outer-sealer.md).
The full recovered product assignment, 44 components, 13 foundations and all
release gates remain active. Main/inspection are not changed by these checks.

## Change and boundaries

The SDK registry worker now uses a fixed SQLAlchemy Core adapter rather than
initializing a second Flask application and ORM model graph. This addresses
the final cold-start dependency observed in the previous registered-wrapper
trace; that observation alone did not establish the sole cause of all failures.
The adapter opens no database connection before genuine warm-ready. It does
not defer ORM initialization until after that acknowledgement.

The ORM and Core paths share pure identity, reservation, consent, state-transition
and public-status decisions. Existing identity/error imports remain exact
reexports. Public status still loads only its original five fields; a new
regression caught an initial private-field loading expansion and was fixed.
No schema migration, credit-account mutation, new permission or provider call
is introduced by the adapter.

Every command retains canonical advisory-then-User locking, tombstoned-owner
denial, exact execution claim and owner binding, raw reservation/fingerprint
matching, latest-ID consent for each required category, unresolved-execution
and financial fences, monotone stop/exit handling and commit-before-ACK.
The SDK binding never acquires or selects the parent exit capability/hash.
Failure poisons the store; it cannot replay preparation or reconnect a failed
command. A persisted unknown outcome never authorizes refund or redispatch.
Actual native observers, complete HTTP models, scalar authentication, primary
and sealer roles, zero SDK retries and protocol sequencing remain intact.

Fixed startup 10s/request 15s/cleanup 0.5s and per-node 120s budgets are unchanged.
Serial offline fixtures retain network-none/nonroot/read-only/one CPU/96 pids,
512MiB and 716800KiB host-RAM floor for unit/PG policy; native HTTP retains
768MiB and 1572864KiB floor. No pull/build, paid provider, retained database,
global installation, daemon restart or frontend dependency installation.

## Source and regressions

The original worker fails the model-free fresh-interpreter probe at its Flask
import: 1 failure/67 passes. Core1 passes 68 startup checks. Core2 deliberately
exposes the public-status projection regression: 42 unit passes/1 failure,
plus 68 startup and 39 outer-sealer passes. Both RED runs remain evidence.

Core3 frozen archive SHA-256:
`669b9533320f7e6649bef98a3e605860d2ced33628e99c847a0bc5972816df0d`.
Tree: `6d28a351ed5e3acbbf79043f2c508a48693f8c29`.
Core4 adds thirteen independently reviewed PG cases only; production and
other test bytes match Core3. Core4 archive SHA-256:
`424d5bbb2b97cc2e8da0199162da9fb1d951b939c70552fc4e47f3456aeaea84`.
Tree: `ba90edf7659d0298fd9a2e51f86c2bbc21814350`.
Only three unchanged dependency inputs were LF-normalized to match the cached
fixture. No dependency version was substituted.

Static AST/byte comparison checks all 13 changed Python files against the
archive, the exact old clock/identities, unchanged execution DDL/defaults,
financial rules, owner lock/stop/unresolved helpers and command/ACK protocol.
The comparison is supplementary source evidence, not runtime acceptance.

## Verified so far

- Core3: 43 SDK policy/URL/commit unit cases, 68 startup cases and 39 outer-sealer
  cases pass (150 total). Peak240762880 bytes, no memory-cap/OOM events.
- Core3 actual PG: 63 new equivalence/fault/race cases, 40 existing execution
  registry cases, 98 financial-claim cases and 46 outer-sealer cases pass.
  The 52-case outer-operation module has 51 passes/1 failed lock-observation
  precondition: authentication did not reach the real outer-row wait before
  its short session expiry. This is not a passed concurrency assertion; it
  remains recorded. Fixture exits1, PG stops cleanly, no OOM/cap events.
- Core4: 312 actual PG cases pass (76 adapter, 40 existing execution registry,
  98 financial claims, 52 outer operations, 46 outer sealer). This includes the
  earlier missed lock precondition on repetition, without changing its expiry,
  deadlines or production code; the earlier failure remains recorded and no
  repeatability guarantee is inferred. Peak338665472 bytes, no cap/OOM events,
  clean PG stop and fixture exit0.
- The expanded 76 actual PG adapter cases include outer-only stop,
  unknown/exit after preparation, wrong admission binding and owner tombstone
  preparation. Real commit-then-lost-ACK, backend termination, all four canonical
  lock waits, competing preparation and admission/revocation races are covered.
- Core4: 54 native PG/process cases pass: 7 prewarmed-registry overlap,
  13 SDK execution controller, 20 outer registry lifecycle, 6 scalar auth and
  8 uncertainty cases. This includes lost prepared/exit ACKs, real backend
  disconnect, guarded local stop without remote-cancellation claims, poisoned
  channels, invalid roles, blocked SQL and cleanup authority. Peak413106176
  bytes, no cap/OOM events, clean PG stop and fixture exit0.
- Core4 registered HTTP batch A: 5/5 pass (success including new-process consumed
  approval replay, invalid quote, missing ACK, backend loss and raw rebegin).
  All intended markers are reached, not merely constructor completion.
  Peak605466624 bytes under768MiB, no cap/OOM events, clean PG stop/exit0.
- Core4 registered HTTP batch B: 4/4 pass (close mutation, Redis lease loss,
  settlement ACK loss and resolution ACK loss), reaching their actual target
  assertions. Peak617611264 bytes, no cap/OOM events, clean PG stop/exit0.
  Thus all 9 selected HTTP scenarios pass on this frozen source. This is a
  successful bounded serial run, not repeatability or full release acceptance.
- Core4 whole-owner erasure: 3/3 pass (preparation, SDK-exited, resolution).
  Deletion stays incomplete/stop-pending while the original HTTP owner lives,
  even after SDK exit or resolution; its original exit/cleanup is subsequently
  confirmed. This is not complete-purge, backup-retention or remote-erasure
  acceptance. Peak578428928 bytes, no cap/OOM events, clean PG stop/exit0.
- Core4 uninstrumented full constructor: ready 8.061s within the unchanged 10s
  startup budget, cleanup confirmed; peak263946240 bytes under512MiB, no
  cap/OOM events and fixture exit0. No request is admitted and no PG/Redis
  service or provider is used in this startup-only observation. Its existing
  external probe closes with a separate1s deadline; production's cleanup
  reserve is unchanged. One observation is not a robust speedup guarantee.

Final scoped selection: 528 passed, 0 failures/errors/skips (150 unit/startup,
312 PG policy, 54 native process/auth/uncertainty, 9 HTTP, 3 erasure), plus the
separate real constructor observation. Initial RED/intermittent evidence
above is not discarded. Current-source HTTP passes do not substitute for the
complete product or platform release matrix.

The fresh-interpreter import probe directly exercises the Linux parent guard.
It does not establish Windows Job ownership: that requires the real channel
and platform lifecycle matrix. No shared-policy comparison is represented as
independent proof of every original policy; unchanged baseline AST, existing
financial/privacy tests and native acceptance remain separate checks.

Full release, Windows lifecycle, migration/restore,
frontend/browser, deployed auth/privacy, provider/payment and operator
acceptance remain open. No deployment, public ingress or main promotion.
