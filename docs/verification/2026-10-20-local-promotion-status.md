# Local promotion gate — incomplete checkpoint, 2026-10-20

**Do not merge into main.** Robert accepted complete equivalent local
verification for Nicolai's one-time conditional promotion, not partial tests.
The candidate remains in draft PR #136 targeting `inspection`.

The [backend stable follow-up](2026-10-20-backend-stable-migration.md) records
the later Python 3.15 dependency/SDK/Redis/Stripe repairs and their focused
evidence. The newer dependencies and PostgreSQL driver require their own
complete-candidate gate; do not reuse the earlier frozen full-suite results.

The newer [canonical checkpoint and follow-up repairs](2026-10-20-canonical-checkpoint-78dbf04.md)
record the actual LF/Linux build, recoverable local asset regeneration,
compiled-app persistence/restart checks and the defects those checks exposed.
It distinguishes frozen `78dbf04` evidence from subsequent repairs and remaining
final-candidate work. Earlier counts and open items below are historical snapshots,
not an aggregate final-candidate pass. The daily version heartbeat remains
**PAUSED** by Robert's choice.

The [dependency record](2026-10-20-local-promotion-compliance.md) separately
records the approved exact-version license refresh. Its historical 198-component
gate passed before the subsequent frontend refresh; it is not the new
candidate's SBOM/license verdict or a promotion gate.

## Implemented repairs and focused evidence

### Subsequent source and native verification

The next source increment repairs the saved Phase 1 result's light/navy/teal
surface, landmark/focus, canonical continuation and complete blocker display.
Internal classifier tags are not turned into a founder-facing curriculum.
The live dashboard now exposes canonical validated/draft/stale progress and
evidence review rather than leaving these only in its legacy fallback. Invalid
or missing progress stays unknown, never inferred from completed forms.

Fresh public-page rendering exposed a real modal defect: auth CSS was imported
only by the lazy login page, leaving the first landing-page modal unstyled.
The modal now imports its shared styles directly. Its bilingual forms expose
real descriptions, individual invalid-state feedback and first-invalid focus.
The public footer again renders its no-guarantee disclaimer.

Canonical deliverables now select the owned current profile/active venture and
latest generated report. Missing current reports do not fall back to archived
ventures. The registry reuses canonical status enrichment rather than a second
readiness formula with incorrect phase 5/7 keys. VOS links/upserts use the exact
venture, phase and source identity; historical documents are preserved, and old
approvals are not attached to replacement drafts. The change feed no longer
reads a nonexistent BlockerEvent column or stringifies private trigger JSON.

Focused backend verification passed **77 tests** with native JUnit evidence on
Python **3.12.14**, pytest 9.1.1 and SQLAlchemy 2.0.41. This is not the target
Python 3.15/PostgreSQL gate. The expanded deployment/supply-chain/compliance
and Playwright toolchain configuration selection passed **60 tests**. It
retains seventeen required image scan targets, including both the canonical
Alpine application Node base and the separate glibc browser-runner source.
The source guards reproduced ten obsolete-contract
failures; after semantic repair all **250** passed, zero skips. They now execute
the actual journey presentation helpers, retain locked-route and scale-decision
invariants, and reject an absent source workspace rather than silently passing.

Frontend direct dependencies were refreshed to checked stable releases with
Robert's three exact-version release-age exceptions. That refresh passed
**728 tests**, lint, frozen install, build, Builder graph and dependency advisory
checks. The later exact-cost UI increment passed **731 frontend tests**, lint,
a native build and all 31 primary/recovery graph pairs. Its entry chunk still
exceeds the unchanged 500 kB advisory threshold. See the [current-stable audit](2026-10-20-current-stable-audit.md)
for exact scope and remaining backend/image/maintenance gaps. Shipping dist and
canonical Linux compliance evidence still require regeneration.

Post-refresh source-render browser checks passed **24 public/auth cases** and
a separate **12 controlled Phase 1 result cases** across English/Dutch and
390/1440 px, zero failures or skips. Registration now validates the trimmed
username before dispatch; fresh modal styles and the privacy link were checked
in the real browser. These verify display, focus, overflow, no invalid dispatch
and canonical destinations—not real login, persistence, the full dashboard or
four-engine acceptance. Do not add earlier attempts into one invented complete
browser pass count.

Actual Groq 1.7.0/HTTPX 0.28.1 offline tests reproduced hidden retries and
exact-money quote/refresh failures. The repaired provider boundary dispatches
once and always closes its client. Quotes/signatures serialize exact amounts,
fractional balances remain usable after settlement, and subcent prices are not
rounded to zero before cap checks. The final seven-module selection passed
**194 tests** on Python **3.12.14** with real SDK MockTransport and no paid calls.
Independent review then reproduced precision-neighbor and positive-underflow
bypasses in the generic cap comparison. Its check now retains exact caller
amounts and compares the stored cap's declared decimal value without changing
creation/storage, response types or approval policy. The expanded ten-module
run passed **290 tests**, zero failures/errors/skips, on that native SDK
environment. Previously lost cap-storage precision cannot be recovered by this
repair. The hard whole-operation deadline and target-runtime/full backend gate
remain distinct gaps.

The optional-AI cost approval surface no longer uses white text on the light
page or rounds positive subcent prices to zero. It validates explicit EUR,
bounded exact amounts, server eligibility flags and an approval token before
enabling approval; malformed/unsupported quotes show bilingual recovery copy.
Controlled source rendering passed **68 cases** and **four keyboard cases** in
English/Dutch at 390/1440 px, including long exact decimals, cap/credit limits,
missing fields and invalid quotes. Sampled text contrast was at least 4.88:1;
controls measured at least 44 px, without horizontal overflow or API calls.
Final copy/CTA review corrected the misleading instruction to lower an already
exceeded cap. A monthly-limit block now links to review credits and limits,
not a purchase label implying that prepaid credits increase the monthly cap.
After those narrow changes, twelve affected locale/width render cases and the
complete 731-test frontend/lint/native-build/graph selection passed again;
the earlier 68/four cases are retained as their own snapshot, not relabeled.
This is component-display/interaction proof, not real metered billing or
canonical compiled deployment acceptance. Other loading/consent/error surfaces
on the AI page still require their own contrast review.

### Earlier checkpoint evidence

| Area | Repair | Actual verification |
| --- | --- | --- |
| Navigation | Connect SideNav to the shared four-task registry; retain supporting and account routes | Repaired navigation matrix 23/25 passed; its remaining Phase 1 crash was subsequently repaired and resource heading corrected |
| Phase 1 | Derive section ranges from stable step IDs, include all 13 steps, show all six experience/support answers in review | Pure regressions passed; real browser submission later succeeded with all six fields, then exposed a separate result-screen defect |
| Billing | Wire the existing financial snapshot validator into loading and recovery; reject malformed display fields instead of rendering objects or inferring zero values | Unit coverage passed; updated browser gate remains incomplete |
| Optional AI | Show explicit request UI instead of an indefinite initial loading screen; retain consent, cost approval and session fences | Unit coverage passed; remaining browser matrix uses this repaired bundle |
| Client record IDs | Preserve cryptographic randomness when HTTP test origins lack the convenience randomUUID API | CSPRNG fallback unit tests passed; final HTTP-DNS/Compose test still required |
| PostgreSQL action history | Initialize append-event sequences on UPDATE; forward repair for metadata-created/stamped databases | Focused PostgreSQL repair checks passed, including monotonic history and rejected unauthorized history edits/erasure |
| SMTP | Avoid unbounded implicit local-host DNS; derive EHLO address from the connected socket | Four red regressions before repair; 110 focused tests subsequently passed with unchanged slow-drip deadline and TLS/SNI behavior |
| AI audit logger | Make directory initialization match existing nonfatal redacted write policy; honor disabled logging before filesystem access | Two red regressions before repair; 257 focused tests passed on Python 3.15 with read-only source and no writable log mount |
| CI configuration | Correct deleted MVP import, explicit Trivy 0.76.0 selection, separate native-host build from canonical Linux shipping comparison | 38 deployment tests passed; corrected 12-module import smoke passed in an isolated read-only Python 3.15 container |

Frontend source checkpoint: **716 Node 26.12 tests passed, zero skips; ESLint
passed after correcting a test regex lint error.** This is not browser proof.

A preceding Linux frontend source snapshot
`bf230b0f8eabe618dbee9d4861d64e8dc97f2943` built twice byte-identically and passed
the emitted graph audit: 31 import pairs, 159 recovery modules, 45 singletons.
It includes the Phase 1, billing, optional-AI and navigation fixes, but not the
later cryptographic-ID fallback. The next build stopped on that test regex lint
error before producing a final bundle. **Shipping dist has not been regenerated
for this complete source checkpoint. Do not waive its freshness gate.**

## Broad gates: real red and incomplete results

- Initial broad Python 3.15 run: 6,220 passed, 16 failed, 42 subtests.
  Most failures exposed the audit-log initialization issue; the image also
  lacked Bash. Its remaining SMTP failure was independently reproduced and
  repaired. A complete rerun is still required.
- Initial PostgreSQL run: 132 passed, seven failed and 15 teardown errors.
  Fixes include the real sequence defect, owner-specific fixture erasure
  authorization and AI fixtures obtaining both required consents and real
  signed approval tokens. A first focused run passed 70 and failed five stale
  consent fixtures; the final focused repair run passed all 14 tests.
  Full PostgreSQL, new-head upgrade/downgrade, retention and backup/restore
  equivalence remain required.
- Initial specialist/visual browser matrix: 71/91 passed; repaired navigation
  matrix: 23/25 passed, including all ten compiled recovery cases, all three
  first-value journeys and all three genuine connection tests.
- The remaining 709-test selection is **paused, not finished**. At the safety
  stop it recorded 491 passing attempts, 45 distinct failing tests and two
  conditional skips. Eight queue cases were excluded and require the real
  isolated PostgreSQL/Redis/worker stack. Different snapshots and retries must
  not be added together into a final-head pass count.
- The actual Compose CI browser run failed 42 distinct tests. Besides the
  repaired issues and stale selectors, four recovery cases exposed the
  HTTP-DNS randomUUID problem. Final Compose and four-engine compatibility
  runs remain required.

## Known remaining application and test work

1. Run real persisted Phase 1-to-dashboard/next-stage browser acceptance on the
   final compiled candidate. The low-contrast result presentation is repaired
   and directly rendered, but controlled display tests do not prove the full
   post-submission path or newly restored dashboard progress.
2. Reconcile 25 ecosystem-contract failures, including legacy endpoint 404s,
   against current canonical services before restoring routes or changing tests.
3. Finish final compiled landing/modal/locale and responsive acceptance. The
   ten source-guard mismatches are repaired with 250 passing native checks;
   this is not a replacement for real authenticated browser behavior.
4. Review changed visual baselines against the documented overhaul; never
   blindly accept screenshots. Preserve conflict/version tests without
   pretending an empty typed identity register is ready.
5. Rebuild the complete final frontend/backend images, regenerate shipping
   assets, rerun graph/freshness, audits, SBOM, image and full-history scans,
   then run the complete local workflow matrix at one recorded candidate.

## Capacity and recovery boundary

C: previously reached less than the agreed **4 GiB free** threshold. The old
browser runner and isolated synthetic backend subsequently exited; they are
not paused/resumable live work. During Robert's scoped cleanup, their logs
were compressed and SHA-256 roundtrip-verified before the stopped containers
were removed. Their reports remain preserved outside Git. All Docker volumes,
source changes, retained backups and recovery archives were kept.

A new frozen `7bdc163` Python 3.15 matrix completed prerequisites, 36 taxonomy
checks and all 12 MVP imports, but was interrupted around 39% of the broad
suite and 51% of the PostgreSQL suite. PostgreSQL shut down cleanly at
11:09:18 UTC; both test runners exited 137 at 11:09:48 UTC. These times precede
the second cleanup script's start at 11:10:18 UTC. The shutdown cause is
unknown. No complete pytest verdict or backup/restore drill was produced;
later route repairs are not covered by this frozen source. Its source,
harness and partial evidence remain preserved.

Docker then became unavailable during cleanup and read-only follow-up. A later
read-only check returned Docker Engine **29.6.2** again; no daemon or existing
runner was restarted by this work. C: was above the capacity floor. Do not
resume missing/terminal runners or claim that interrupted checks passed: the
full matrix needs a new isolated run against one recorded source checkpoint.

Read-only inspection also found an older `7bdc163` broad pytest process live
again and a later old-source PostgreSQL report. These were not started by this
increment and cannot validate its changed source. The PostgreSQL rerun reports
135 passes, one failure and five errors: those six cases require a separate
migration database that was absent after the disposable tmpfs cluster was
reinitialized. A fresh harness must initialize both test databases explicitly.
Do not reinterpret this harness failure or the old-source backup drill as
final-candidate application/retained-backup acceptance. Restart origin remains
unknown; inspection did not establish the unrelated autoheal service as cause.

An explicit cleanup command for this task's reproducible temporary copies was
rejected by the execution policy before execution. No filesystem material was
removed by that command; do not bypass the rejection through another shell or
tool. No broad Docker prune, production-volume deletion, permission change,
deployment, provider call or main promotion was performed.

Detailed red/green reports and browser handoff are retained outside Git. They
are evidence of scoped local behavior, not deployment, durable-log ownership,
real provider acceptance, legal certification or a complete production release.
