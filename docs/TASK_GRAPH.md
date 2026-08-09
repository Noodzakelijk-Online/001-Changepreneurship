# Task Graph

**Date:** 2026-08-08

**PDF phase:** 086 — Task graph and dependency map

**Prior pushed baseline:** `c73e7dd99cbc637279903b442c6bc0fcfbefaad2`
on [PR #77](https://github.com/Noodzakelijk-Online/001-Changepreneurship/pull/77).
Its CI is historical only. The PR remains draft and unmerged.

**Accumulated pre-freeze candidate basis:** prior tip plus the closeout delta.
Observed repository-controlled checks are recorded below; the candidate is not
yet frozen. Exact containing SHA, final whole-candidate reviews, clean-clone
verification, exact-head CI, Oracle, and exact containing-commit Graphify remain
out-of-band after freeze/push. No candidate SHA or result is claimed here.

```mermaid
flowchart TD
  Config["Fail-closed configuration and provider readiness"] --> Auth["Authentication and owner session"]
  Auth --> Onboarding["Truthful onboarding and regulatory classification"]
  Onboarding --> Assessment["Owner-scoped assessment save and resume"]
  Assessment --> Evidence["Evidence and provenance"]
  Evidence --> Recommendation["Canonical context and deterministic/provider recommendation"]
  Recommendation --> Dashboard["Dashboard, next actions, and export"]

  Review["Workspace review and no self-review"] --> Action["Queue-only external action"]
  Action --> Worker["Claim, lease, heartbeat, retry, receipt, and stop"]

  Checkout["Hosted Checkout and durable provider identities"] --> Inbox["Signed webhook event inbox"]
  Inbox --> Reversal["Refund, dispute, reinstatement, and negative liability"]
  Backfill["Legacy identity dry gate and authorized backfill"] --> Checkout

  Privacy["Export, deletion, consent, and retention"] --> Reversal
  Migration["Alembic reversal migration"] --> Reversal

  Recovery["PostgreSQL live logical stream drill"] --> Cleanup["Claim-bound drop or quarantine"]
  Cleanup --> LocalProof["Supplemental local proof"]
  Retained["Real retained-backup artifact"] -. "part of deployed-environment exclusion" .-> Deployment["Real deployed environment and retained backup"]

  Config --> Tests["Focused and aggregate tests"]
  Dashboard --> Tests
  Worker --> Tests
  Reversal --> Tests
  Privacy --> Tests
  Migration --> Tests
  LocalProof --> Tests
  Sanitizer["Real sanitizer browser regression"] --> Selection["@critical selection: 9 suites, 28 tests"]
  Selection --> Browser["Local CI-profile, full, visual, and compatibility runtime suites"]

  Tests --> Accumulated["Accumulated pre-freeze evidence"]
  Browser --> Accumulated
  Docs["Matrix, trace, report, and 30-item handoff"] --> Accumulated
  Accumulated --> Freeze["Freeze candidate and record exact SHA"]
  Freeze --> Push["Push exact candidate to existing PR #77"]
  Push --> ExactLocal["Exact Graphify, clean clone, and final normal/high-risk reviews"]
  Push --> Aggregate["Required jobs plus Repository CI gate"]
  Aggregate --> Phase074["Phase 074 corrected exact-head green"]
  ExactLocal --> Oracle["Mandatory final exact-candidate Oracle"]
  Phase074 --> Oracle
  Oracle --> FinalOracle["Accepted final Oracle: Phases 095/096/097/115"]
  FinalOracle --> Owner["Owner approval, merge, tag, release, deploy"]

  Provider["Real metered provider call"] -.-> Exclusions["Exactly four mandatory exclusions: explicitly unclaimed"]
  Stripe["Real Stripe event"] -.-> Exclusions
  Deployment -.-> Exclusions
  Human["Independent non-technical tester"] -.-> Phase081["Phase 081 N/A solely for the independent-human exclusion"]
  Phase081 -.-> Exclusions
```

## Current Gate State

| Node | State |
| --- | --- |
| Prior pushed PR | `c73e7dd`; its published checks are historical only; PR #77 remains draft and unmerged |
| Accumulated pre-freeze candidate | Observed component results are recorded, but no frozen exact-candidate or final-review PASS is claimed |
| Phase 074 API-usage audit | **Partial**; current counts are local pre-freeze inventory only, pending a corrected green exact-head run |
| Backend and dependency aggregate | **PASS** on Python 3.12: `2,259 passed / 70 skipped / 0 failed` in `599.97s`; focused AI/auth/retention/credit `168 passed`; `pip check` and strict `pip-audit` pass |
| Frontend and deterministic artifacts | **PASS**: `197/197`, lint `0`, production audit clean; two path/hash/byte-identical host builds, `103` files and `9,362,755` bytes each; existing `508.95 kB` warning retained |
| Compose and release plumbing | **PASS**: `9`-service configuration, four-service build, release metadata `rc.2`, workflow parse `6` jobs, Node monitor `12` |
| Historical pre-freeze code graph | Staged-index Graphify 0.9.5 records `815` manifest entries, `791` files selected for re-extraction, `8,752` nodes, `17,332` post-build undirected links, and `538` raw communities. Raw JSON has `0` absolute source paths, `0` missing/blank/dangling endpoints, and `0` exact duplicate links, plus resolver self-loops `input-otp` and `sonner`. Generated-report community and knowledge-gap summaries are excluded as internally inconsistent; raw producer-edge collapse is not assessable from the persisted simple graph |
| PostgreSQL live-logical-stream recovery | Pass; `cleanup_status=dropped`, same-disposable-test-cluster isolation, independent target count `0` |
| Browser CI-profile/full/compatibility runtime | Historical pre-late-race pass: local CI-profile `83/83`, compatibility `4/4`, full `668 passed / 2 conditional skips / 0 failed`; current focused account-deletion race `5/5`; not exact-head PR CI |
| Frontend tests/lint | Pass; `197/197`, lint `0` after privacy/deletion closeout |
| Browser visual/responsive closeout | Pass; visual suite `11/11`, focused post-fix responsive `5/5` at 375–1920px |
| Live PostgreSQL 16 migration path | Pass; `3` tests in `103.71s` on a fresh separate tmpfs database |
| Live PostgreSQL 16 runtime/concurrency boundaries | Pass; `64` tests total (`49 + 15`) on a fresh tmpfs runtime database |
| Live PostgreSQL 16 retention | Pass; apply/legal-hold gate `1` test in `6.14s` |
| Exact-candidate closure | Unclaimed after freeze/push: exact containing SHA, final whole-candidate normal/high-risk reviews, clean-clone verification, exact containing-commit Graphify, exact-head PR checks, and final Oracle |
| GitHub protection/rulesets | The live query exited `2` and proves neither presence nor absence; owner/platform proof is an unclaimed workflow control, separate from the four mandatory exclusions |
| Phases 095/096/097 | **Partial**; pending the mandatory final Oracle's accepted verdict |
| Phase 081 independent human UAT | **N/A** solely because the genuinely independent non-technical-human result is a mandatory exclusion |
| Phase 115 final readiness | **Partial**; pending the mandatory final Oracle's accepted verdict; excluded real-world proof remains unclaimed |

## Dependency Contract

| Node | Repository evidence | Downstream proof |
| --- | --- | --- |
| Configuration/auth | Placeholder rejection, pricing validation, public allowlist, token/session/origin guards | Hardened backend/security aggregate |
| Assessment/evidence | Save coordination, exact completion, stale fencing, provenance, locks | PostgreSQL and browser critical path |
| Recommendation/dashboard | Canonical context, consent/pricing/credit, failure truth, sanitizer, per-source UI states | Provider tests and browser suites; the real provider call is a mandatory exclusion and remains unclaimed |
| Review/action/workers | Tenant roles, approval, queue, leases, heartbeat, idempotency, receipts, callbacks, stops | Worker/action/E2E aggregate |
| Billing | Hosted Checkout, mode identity, webhook inbox, reversal migration, backfill gate, liability | Hardened backend/PostgreSQL gates pass; the real Stripe event is a mandatory exclusion and remains unclaimed |
| Privacy | Export/delete/consent/retention/support, stale-owner recovery | Backend/PostgreSQL/browser aggregate |
| PostgreSQL recovery | Live stream, dump hash, sentinel, claim, quarantine/drop | Focused tests; retained-backup proof remains external |
| Release/governance | VERSION, changelog, metadata checker, aggregate CI gate, governance verifier | Repository-controlled metadata/workflow checks pass; exact SHA/final reviews/clean clone/CI/Oracle/exact graph remain unclaimed. Owner governance and merge/tag/release/deploy authority are separate workflow controls, not mandatory exclusions |
| Final documentation | 116-row matrix, verification ledger, trace, roadmap, 30-item handoff | Accumulated reconciliation is recorded; Phases 095/096/097/115 remain Partial until the mandatory final Oracle is accepted |

## Historical Evidence Boundary

The earlier accepted repository-preparation head
`3b09d49d881202f0ce5d2ddd891d9d6c1895ac8b`, its three workflow runs, and
Oracle PASS remain historical evidence only. The CI published for `c73e7dd` is
historical only as well. They do not satisfy any node added or
changed by the accumulated pre-freeze closeout delta. That Oracle accepted
repository-controlled preparation only; it is not the mandatory final Oracle
for the current candidate. PR #77 remains draft and unmerged.

## Phase-086 Result

The graph covers founder state, provider truth, review/workers, billing
reversals, privacy, PostgreSQL recovery, accumulated pre-freeze evidence,
out-of-band exact-candidate gates, and external proof. Phase 086 documentation
is Implemented; freeze-dependent exact SHA/review/clone/CI/Oracle/Graphify
evidence remains unclaimed. The current pre-freeze matrix is **110 Implemented,
5 Partial, 0 Missing, 0 Blocked, and 1 N/A**. Phase 074 awaits a corrected green
exact-head run; Phases 095, 096, 097, and 115 await the mandatory final Oracle's
accepted verdict; Phase 081 is N/A solely for the independent-human exclusion.
Phases 012 and 100 remain Implemented while excluded real proof remains
unclaimed.
