# Local promotion gate — incomplete checkpoint, 2026-10-20

**Do not merge into main.** Robert accepted complete equivalent local
verification for Nicolai's one-time conditional promotion, not partial tests.
The candidate remains in draft PR #136 targeting `inspection`.

The [dependency record](2026-10-20-local-promotion-compliance.md) separately
records the approved exact-version license refresh. Its 198-component gate
passed; this does not make the application ready for promotion.

## Implemented repairs and focused evidence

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

1. Finish Phase 1 ResultScreen's light/navy/teal presentation. Actual screenshots
   show low-contrast legacy dark-theme text on the light canvas. Submission
   succeeds, but the view lacks the guided result landmark and expected CTA.
   Preserve canonical route destination and readiness gates; do not merely
   relax the browser assertion.
2. Reconcile 25 ecosystem-contract failures, including legacy endpoint 404s,
   against current canonical services before restoring routes or changing tests.
3. Review ten source-guard mismatches and remaining landing/modal/locale and
   responsive assertions semantically. Several selectors have been updated,
   but loaded browser workers have not rerun them.
4. Review changed visual baselines against the documented overhaul; never
   blindly accept screenshots. Preserve conflict/version tests without
   pretending an empty typed identity register is ready.
5. Rebuild the complete final frontend/backend images, regenerate shipping
   assets, rerun graph/freshness, audits, SBOM, image and full-history scans,
   then run the complete local workflow matrix at one recorded candidate.

## Capacity and recovery boundary

C: reached less than the agreed **4 GiB free** threshold. The owned browser
runner `cp-browser-remaining-20261020` is Docker-paused; its isolated synthetic
backend `cp-browser-default-backend-20261020` remains running with a RAM-backed
database and no published ports or provider credentials. Preserve both until
resuming or deliberately abandoning that partial run. Only resume after
verifying sufficient disk headroom; rerun the interrupted case separately.

An explicit cleanup command for this task's reproducible temporary copies was
rejected by the execution policy before execution. No filesystem material was
removed by that command; do not bypass the rejection through another shell or
tool. No broad Docker prune, production-volume deletion, permission change,
deployment, provider call or main promotion was performed.

Detailed red/green reports and browser handoff are retained outside Git. They
are evidence of scoped local behavior, not deployment, durable-log ownership,
real provider acceptance, legal certification or a complete production release.
