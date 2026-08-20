# Task Graph

**Date:** 2026-08-09

**PDF phase:** 086 — Task graph and dependency map

**Latest pre-closeout pushed baseline:**
`3288b8070899e773ed79cf8386c494474bd3aa24`
on [PR #77](https://github.com/Noodzakelijk-Online/001-Changepreneurship/pull/77).
Its exact-head backend `2,260 / 69`, frontend `197/197`, browser `84/84`,
compatibility `4/4`, aggregate, compliance, and infrastructure checks were
green. That evidence is historical for the current delta. The PR remains draft
and unmerged.

**Current tracked candidate:** the pushed baseline plus retention-decision
hardening, synchronized operator safety stops, a disposable production-mode
readiness rehearsal, and reconciled closeout records. Exact containing SHA,
final review, clean-clone verification, exact-head CI, Oracle, and exact
containing-commit graph evidence remain out-of-band after push. No containing
SHA is self-referentially claimed here.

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

  Tests --> Accumulated["Current closeout evidence"]
  Browser --> Accumulated
  Docs["Matrix, trace, report, operator record, and 30-item handoff"] --> Accumulated
  Operator["Disposable production-mode seven-service rehearsal"] --> Accumulated
  Accumulated --> Freeze["Commit candidate and record exact SHA"]
  Freeze --> Push["Push exact candidate to existing PR #77"]
  Push --> ExactLocal["Exact graph, clean clone, and final review"]
  Push --> Aggregate["Required jobs plus Repository CI gate"]
  Aggregate --> ExactChecks["Exact-head CI evidence"]
  ExactLocal --> Oracle["Mandatory final exact-candidate Oracle"]
  ExactChecks --> Oracle
  Oracle --> FinalOracle["Final candidate evidence recorded"]
  FinalOracle --> Owner["Owner approval, merge, tag, release, deploy"]
  Governance["Administrator applies declared main protection"] --> Phase068["Phase 068 exits Partial after verifier exit 0"]
  Phase068 --> Owner

  Provider["Real metered provider call"] -.-> Exclusions["Exactly four mandatory exclusions: explicitly unclaimed"]
  Stripe["Real Stripe event"] -.-> Exclusions
  Deployment -.-> Exclusions
  Human["Independent non-technical tester"] -.-> Phase081["Phase 081 N/A solely for the independent-human exclusion"]
  Phase081 -.-> Exclusions
```

## Current Gate State

| Node | State |
| --- | --- |
| Latest pre-closeout pushed baseline | `3288b807`; its exact-head checks were green and are historical for this delta; PR #77 remains draft and unmerged |
| Current tracked candidate | Repository-controlled retention and operator-readiness closeout is implemented; containing SHA and hosted exact-head evidence belong in PR #77 after push |
| Phase 074 API-usage audit | **Implemented**; focused retention/usage contracts pass `19/19`, and generic, padded, incoherent, or duplicated retention decisions fail closed |
| Backend and dependency aggregate | **PASS** on Python 3.12: `2,260 passed / 70 skipped / 0 failed` in `342.41s`; focused retention/usage `19/19`, deployment configuration `34/34`, `pip check`, and strict `pip-audit` pass |
| Frontend and deterministic artifacts | **PASS**: `197/197`, lint `0`, production audit clean; two path/hash/byte-identical host builds, `103` files and `9,362,755` bytes each; existing `508.95 kB` warning retained |
| Compose and release plumbing | **PASS**: `9`-service configuration, four-service build, release metadata `rc.2`, workflow parse `6` jobs, Node monitor `12` |
| Historical pre-freeze code graph | Staged-index Graphify 0.9.5 records `815` manifest entries, `791` files selected for re-extraction, `8,752` nodes, `17,332` post-build undirected links, and `538` raw communities. Raw JSON has `0` absolute source paths, `0` missing/blank/dangling endpoints, and `0` exact duplicate links, plus resolver self-loops `input-otp` and `sonner`. Generated-report community and knowledge-gap summaries are excluded as internally inconsistent; raw producer-edge collapse is not assessable from the persisted simple graph |
| PostgreSQL live-logical-stream recovery | Pass; `cleanup_status=dropped`, same-disposable-test-cluster isolation, independent target count `0` |
| Browser CI-profile/full/compatibility runtime | Current isolated CI wrapper passes Chromium `84/84` and compatibility `4/4`; historical full browser `668 passed / 2 conditional skips / 0 failed` remains supplemental; not exact-head PR CI |
| Frontend tests/lint | Pass; `197/197`, lint `0` after privacy/deletion closeout |
| Browser visual/responsive closeout | Pass; visual suite `11/11`, focused post-fix responsive `5/5` at 375–1920px |
| Live PostgreSQL 16 migration path | Pass; `3` tests in `103.71s` on a fresh separate tmpfs database |
| Live PostgreSQL 16 runtime/concurrency boundaries | Pass; `64` tests total (`49 + 15`) on a fresh tmpfs runtime database |
| Live PostgreSQL 16 retention | Pass; apply/legal-hold gate `1` test in `6.14s` |
| Production-mode operator rehearsal | **PASS**; PostgreSQL, Redis, ClamAV, backend, action worker, reminder worker, and frontend were healthy; migration/liveness/doctor checks passed; readiness truthfully degraded under three synchronized safety stops; exact resources were cleaned up |
| Exact-candidate closure | Out-of-band after push: containing SHA, final review, clean-clone verification, exact containing-commit graph evidence, exact-head PR checks, and final Oracle; these evidence steps do not create additional Partial phases |
| GitHub protection/rulesets | **Phase 068 Partial**; live required checks are absent and the exact declared-policy PUT returned HTTP `404` using a WRITE, non-admin credential. An administrator must apply `.github/repository-governance.json` and obtain verifier exit `0` |
| Phases 095/096/097 | **Implemented**; the completion matrix, final verification report, and response contract are reconciled to current evidence |
| Phase 081 independent human UAT | **N/A** solely because the genuinely independent non-technical-human result is a mandatory exclusion |
| Phase 115 final readiness | **Implemented** by the disposable production-mode rehearsal and operator record; excluded real deployment/provider/Stripe/independent-user proof remains unclaimed |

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
| Release/governance | VERSION, changelog, metadata checker, aggregate CI gate, governance verifier | Repository-controlled metadata/workflow checks pass; exact SHA/final review/clean clone/CI/Oracle/exact graph remain out-of-band. Phase 068 alone remains Partial for absent administrator-enforced `main` protection; merge/tag/release/deploy authority is separate workflow control |
| Final documentation | 116-row matrix, verification ledger, trace, roadmap, operator record, 30-item handoff | Reconciliation is recorded; Phases 095/096/097 and 115 are Implemented |

## Historical Evidence Boundary

The earlier accepted repository-preparation head
`3b09d49d881202f0ce5d2ddd891d9d6c1895ac8b`, its three workflow runs, and
Oracle PASS remain historical evidence only. The green exact-head checks on
`3288b807` are historical for the current closeout delta. They do not satisfy
any exact-candidate node changed afterward. The earlier Oracle accepted an
earlier repository state; the final Oracle for the pushed candidate remains
out-of-band. PR #77 remains draft and unmerged.

## Phase-086 Result

The graph covers founder state, provider truth, review/workers, billing
reversals, privacy, PostgreSQL recovery, current closeout evidence,
out-of-band exact-candidate gates, and external proof. Phase 086 documentation
is Implemented; containing SHA/review/clone/CI/Oracle/exact-graph evidence
remains out-of-band. The current matrix is **114 Implemented, 1 Partial, 0
Missing, 0 Blocked, and 1 N/A**. Phase 068 alone remains Partial until a
repository administrator applies the declared `main` protection and the live
verifier exits `0`; Phase 081 is N/A solely for the independent-human
exclusion. Phases 012, 074, 095, 096, 097, 100, and 115 are Implemented while
their explicitly excluded real-world proof remains unperformed and unclaimed.
