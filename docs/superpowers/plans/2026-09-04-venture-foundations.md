# Venture foundations implementation plan

**Goal:** Implement the objective's complete 13-point venture kernel as a live,
reviewable foundation assessment connected to the existing component records.

**Architecture:** A pure kernel evaluator maps all thirteen criteria to canonical
components. Typed founder-reported claims live in a reserved portion of the
owning component's outputs. Each claim captures the facts reviewed; changed
facts, expired reviews, uncertainty and contradictions require renewed review.
The authenticated API enforces ownership, freshness and optimistic concurrency.
The Builder shows the next incomplete foundation and an expandable editor,
without exposing framework machinery or declaring production/legal approval.

**Tech stack:** Existing Flask/SQLAlchemy, React and Playwright. No new dependency
or schema migration. Work remains in the existing detached development worktree.

**Spec:** `docs/VENTURE_ARCHITECTURE_GOAL_AUDIT.md` and the authoritative
`goal-objective.md` (SHA-256 recorded in that audit), section
"The irreducible venture kernel". This implements that complete section, not a
replacement for all 30 MBA families, 44 components or production acceptance.

## Constraints and data contract

- All thirteen criteria remain required: boundary, accountable actors, purpose,
  problem, beneficiaries, value proposition, offering, delivery, resources,
  sustainability, governance, evidence/feedback and legal/ethical boundary.
- Claim fields: `statement`, `evidence_summary`, `source_reference`, `observed_on`,
  `review_on`, `assessment` (supporting/contradicting/uncertain).
- Require nonblank bounded strings, strict ISO calendar dates, no future
  observation and a future review date. Reject unknown fields and malformed JSON.
- GET includes criterion ID, title, question, mapped component IDs, owner version,
  current basis fingerprint, saved claim, reasons and status. PUT requires the
  owner version and basis fingerprint shown to the user; stale edits return409.
- Generic component updates cannot replace the reserved `outputs.kernel_claims`.
  All other custom outputs and founder work survive foundation changes.
- Status: missing, documented or needs_review. Documented means a recorded
  founder assessment, never independent validation, legality or launch consent.
- Recompute on each read; never cache stale completion. Show one next action.

## Task 1: Backend assessment and persistence

Create `src/services/venture_kernel.py` and `tests/test_venture_kernel.py`.
Modify architecture service and existing Builder routes.

- [x] Write failing real-route tests: empty catalogue exposes all13 missing;
  each literal criterion can be saved/reloaded; all13 recorded yields review
  only; stale basis/owner version cannot write; foreign ventures indistinguishable
  from absent ones; generic output writes cannot forge/erase claims.
- [x] Add validation regressions for malformed body, dates, assessment and source,
  plus changed linked facts, overdue reviews and contradictory evidence.
- [x] Run the tests before implementation and observe the expected missing API.
- [x] Implement evaluator and authenticated GET/PUT integration; compare the
  owner version atomically when writing outputs/history in the same transaction.
  ORM version checking covers existing compose/update writers as well.
- [x] Run focused backend tests including the existing architecture/economics
  and route-error contract suites; correct any regression.

Example public request (date values shown are illustrative):

```json
{
  "base_version": 1,
  "basis": "fingerprint returned by GET",
  "claim": {
    "statement": "A local repair service for household appliances.",
    "evidence_summary": "The founder has reviewed the written scope.",
    "source_reference": "Scope decision dated 2026-09-04",
    "observed_on": "2026-09-04",
    "review_on": "2026-12-04",
    "assessment": "supporting"
  }
}
```

## Task 2: Founder-facing workflow and final verification

Create `src/components/venture/VentureFoundations.jsx` and
`playwright/tests/venture-foundations.spec.js`. Modify `VentureBuilderPage.jsx`.

- [x] Write and run a browser regression for entry, progressive disclosure,
  save, reload, review-needed evidence and mobile form bounds.
- [x] Implement a compact summary with one next action and expandable thirteen
  criterion list, a single selected editor and visible save/failure states.
  Saved source text remains plain text; no external fetch or paid action.
- [x] Refresh the foundation assessment after a component composition. Editing
  a pending form must not silently rebase onto a newer fingerprint.
- [x] Run frontend tests/lint/build and real isolated-API browser tests at
  desktop/mobile sizes; visually inspect final screenshots outside the repo.
- [x] Obtain read-only review, update the completion audit and record exact
  evidence and remaining full-goal gaps. Do not commit, push or deploy.

Verified 2026-09-05: 272 selected backend tests, 196 frontend tests, lint/build,
and six real-API Chromium tests. See the audit for warnings, test-environment
rate-limit settings and remaining full-goal work. This is a documentation/review
layer, not proof of all foundation claims or production acceptance.
