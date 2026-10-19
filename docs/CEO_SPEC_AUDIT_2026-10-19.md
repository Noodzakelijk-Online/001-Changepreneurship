# CEO-spec vs repository audit — 2026-10-19

## Scope

Fresh eight-track source comparison of inspection snapshot
`696d27dd7c31671e2045ab30d6ee766d73585380` against the CEO requirements and
current Business Plan in connected Google Drive, with code, tests, issues, PRs,
branch refs, and hosted CI checked. Independent read-only reviews covered
product/components, readiness/safeguards, finance/billing, actions/consent,
GTM/mentorship, outcomes/documents, architecture/privacy, and release/governance.
This is not production, legal, deployment, provider, or authenticated-founder
acceptance. No database/service or provider account was started or changed.

## Executive result

The repository has a substantial seven-phase platform, 44 venture-component
specifications/persistence contracts, private framework bindings, owner-scoped
records, readiness/evidence gates, prepaid billing, guarded actions, consent
controls, exports, and outcome follow-up foundations. It is not complete
against the CEO/Business Plan and is not production accepted. The Builder was
ignoring backend `next_focus`; this candidate adds a bilingual opt-in next-step
prompt that preserves drafts and does not auto-navigate. Three distinct new
findings were filed: [#117](https://github.com/Noodzakelijk-Online/001-Changepreneurship/issues/117),
[#118](https://github.com/Noodzakelijk-Online/001-Changepreneurship/issues/118),
[#119](https://github.com/Noodzakelijk-Online/001-Changepreneurship/issues/119).

| Track | Evidence and disposition |
|---|---|
| 1. Brain/components/flow | 44 component records and private knowledge bindings exist. The ignored `next_focus` recommendation is now exposed as an opt-in CTA. Existing phase routing and draft preservation remain. |
| 2. Readiness/safeguards | 16 founder labels exist in a classifier, but canonical Phase 1 does not call it; profile/response contains no classified founder type. The UI exposes 9 score/level pairs versus 22 source macro-dimensions; further scoring is internal/provisional and not calibrated outcome evidence. Related #54/#56/#58/#60. Market validity/business model have later-phase gates; no canonical Phase 1 bypass was demonstrated. |
| 3. Finance/billing | Prepaid credits and individual Stripe Checkout exist. Institutional pooled budgets, invoices, cohort operations, and privacy-safe usage reporting do not. The financial sheet is a planning model, not actual cash, signed financing, or validated runway. No unsupported prices/commitments added; #64/#68 remain. |
| 4. Actions/consent | Canonical action lifecycle is substantially implemented, but two authenticated legacy MVP POST routes still mutate permission-policy/outcome records contrary to the canonical-lifecycle ADR. No in-repo frontend caller was found. Filed #117; check external-client compatibility before retirement and preserve history. |
| 5. GTM/mentorship | Mentor discovery/ranking exists; provider OAuth, external matching/contact send, and reply/meeting/advice tracking are not connected. Channel attribution/funnel reporting is absent. Business Plan schedules OAuth/channel work for months 6–12, so these are roadmap items, not launch regressions. Related #62/#63/#68. |
| 6. Outcomes/docs/exports | Longitudinal capture and consent follow-up exist, but the KPI calculator has no production API/report caller. Six audience drafts are temporary UI state and Markdown-only. PDF infrastructure exists; current-head authenticated acceptance remains unverified. Existing #63/#65/#67 remain open for their respective acceptance. The separate “Meaningful Action Outcome” composite is not computed/reported; filed #118. |
| 7. Architecture/privacy | Active versioned user-level Phase-1 and venture-scoped JSON MVP readiness stores are both read/written by adapters/routes; they can diverge. Filed #119 to select canonical ownership and plan provenance-preserving migration. No export/erasure omission was proven. The Venture/VentureRecord split is already tracked; privacy, retention, legal review, and restore drill remain operational gates. |
| 8. Release/governance | Remote refs contain only `inspection` and `main`; no open PRs. PRs #109–112, #114, #116 merged to `inspection`. PR #113 is a `main`-only deployment wording commit and is deliberately separate. Old matrix/checkpoint/worklog pages falsely described stale main/detached revisions as current; their pointers are corrected. Hosted Actions were blocked before job steps by account spending/billing limits—not an application test result. |

## Source interpretation

- Internal frameworks remain behind the Brain; the knowledge catalogue is the
  runtime binding. `VentureArchitectureService.INTERNAL_METHODS` is an unused
  declaration, not proof that frameworks leak to users or that binding is absent.
- The Business Plan's institutional operations and financial targets are not
  shipped capabilities. Y5 revenue/EBITDA and Y3 funding need remain model
  assumptions; no evidence establishes actual cash or secured funding.
- “Meaningful Action Outcome” requires approved and executed action, verifiable
  status/response, and a changed venture record. Proposal, approval, or
  unverified self-report alone do not qualify; this is distinct from #63.
- Duplicate readiness stores indicate consistency/canonicalization risk, not a
  proven privacy export or deletion failure.

## Candidate verification and limits

- Frontend focused recommendation tests: **17 passed**. Full frontend suite:
  **698 passed**; lint passed; production build succeeded with the existing
  large-chunk warning. Generated `dist/` files were restored and excluded.
- Browser inspection reached the public landing page; the authenticated Builder
  route redirected to auth because no authenticated backend session was
  available. No authenticated UI acceptance is claimed.
- Backend pytest was not run on this HEAD: host Python lacks pytest and
  read-only Compose inspection showed `POSTGRES_PASSWORD` unset. No database or
  stack was started. Earlier backend results on another SHA are not attributed
  to this candidate.
- Exact-head hosted Actions failed before job steps due the account spending/
  billing limit. No billing setting was changed; CI is unavailable, not passed.
- Issues #54/#56/#58/#60, #61/#62, #63–#65, #67/#68 and #117–#119 remain open
  for their own implementation/acceptance. Backend exact-head regression,
  migrations/restore rehearsal, deployment, provider/Stripe, privacy/legal, and
  authenticated-founder acceptance remain unverified or outstanding.

## Branch evidence

At audit time local and `origin/inspection` were
`696d27dd7c31671e2045ab30d6ee766d73585380`; `origin/main` was
`693a1cd64bcd1a239bdbb655fac19c81fa63fbc8`. PR #113 targets `main` and is
excluded. This audit and any resulting push target only `inspection`; promotion
to `main` remains a separate co-founder-controlled step.
