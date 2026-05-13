# Changepreneurship — Phase Gate Matrix (P6-1)

Date: 2026-05-13
Branch: `eco-system-wiring`

This matrix is the authoritative reference for all 7 phase gate rules.
The `PhaseGateEvaluator` in `changepreneurship-backend/src/services/phase_gate_evaluator.py`
must implement these rules exactly.

---

## Gate Status Vocabulary

| Status | Meaning |
|--------|---------|
| `NOT_STARTED` | Assessment not yet begun |
| `IN_PROGRESS` | Assessment started but < 100% |
| `DRAFT_COMPLETE` | Form 100% done but evidence/artifact requirements missing |
| `VALIDATED_COMPLETE` | All form + artifact + evidence requirements met |
| `BLOCKED` | Hard blocker — next phase cannot unlock |

**CEO Doctrine:** `DRAFT_COMPLETE` NEVER satisfies the sequential prerequisite.
Only `VALIDATED_COMPLETE` unlocks the next phase.

---

## Phase 1 — Founder Readiness Profile

**Deliverable:** `FounderReadinessProfile`

| Gate dimension | Required value |
|---------------|---------------|
| Form completion | 100% |
| Required artifact | `FounderReadinessProfile` with `is_latest=True` |
| Required evidence | None (self-assessment phase) |
| Hard blocker | None |
| Draft completion criteria | Form 100% but `FounderReadinessProfile` missing |
| Validated completion criteria | Form 100% + `FounderReadinessProfile` exists |
| Unlocks | Phase 2 |
| Must NOT unlock | Phase 2 if profile missing |
| Stale condition | Profile re-generated from scratch (reset) |

---

## Phase 2 — Clarified Venture Concept

**Deliverable:** `VentureRecord`

| Gate dimension | Required value |
|---------------|---------------|
| Form completion | 100% |
| Required artifact | Active `VentureRecord` |
| Required fields | `problem_statement`, `target_user_hypothesis`, `value_proposition` (all non-empty) |
| Required evidence | None (ideation phase) |
| Hard blocker | None |
| Draft completion criteria | Form 100% but VentureRecord missing OR required fields empty |
| Validated completion criteria | Form 100% + VentureRecord + all 3 required fields |
| Unlocks | Phase 3 |
| Must NOT unlock | Phase 3 if VentureRecord missing |
| Stale condition | Fields reset or venture deactivated |

---

## Phase 3 — Market Validity Report

**Deliverable:** `MarketValidityReport`

| Gate dimension | Required value |
|---------------|---------------|
| Form completion | 100% |
| Required artifact | `MarketContext.target_segment` non-empty |
| Required evidence | ≥2 `EvidenceLedgerEntry` items total |
| Direct evidence requirement | ≥1 `EvidenceLedgerEntry` with `strength` in `{DIRECT, BEHAVIORAL}` |
| Competitor requirement | ≥1 `CompetitorEntry` |
| Hard blocker | None (missing evidence → DRAFT_COMPLETE, not hard block) |
| Draft completion criteria | Any of the above requirements missing |
| Validated completion criteria | All of the above present |
| Unlocks | Phase 4 |
| Must NOT unlock | Phase 4 if 0 direct/behavioral evidence |
| Stale condition | Evidence deleted, market segment reset |

---

## Phase 4 — Business Pillars Blueprint

**Deliverable:** `BusinessPillarsBlueprint`

| Gate dimension | Required value |
|---------------|---------------|
| Form completion | 100% |
| Required artifact | `BusinessPillarsBlueprint` (created after form submission) |
| Required evidence | ≥1 `EvidenceLedgerEntry` with `strength` in `{DIRECT, BEHAVIORAL}` |
| Hard blocker | Yes — 0 direct/behavioral evidence = HARD_BLOCK |
| Block level | `HARD_BLOCK` |
| Draft completion criteria | N/A — hard block if no evidence |
| Validated completion criteria | ≥1 direct/behavioral evidence |
| Unlocks | Phase 5 (if blueprint APPROVED) |
| Must NOT unlock | Phase 5 if no direct evidence |
| AI_RESEARCH does NOT count | True — AI research explicitly excluded |
| Stale condition | Evidence deleted below threshold |

---

## Phase 5 — Product Concept Test Result

**Deliverable:** `ConceptTestResult`

| Gate dimension | Required value |
|---------------|---------------|
| Form completion | 100% |
| Required artifact | `BusinessPillarsBlueprint.deliverable_status == 'APPROVED'` |
| Required evidence | Implicitly satisfied by Phase 4 gate |
| Hard blocker | Yes — Blueprint not APPROVED = HARD_BLOCK |
| Block level | `HARD_BLOCK` |
| Draft completion criteria | N/A — hard block if blueprint not approved |
| Validated completion criteria | Blueprint APPROVED |
| Unlocks | Phase 6 (if adoption_signal ≠ NONE) |
| Must NOT unlock | Phase 6 if concept test shows adoption_signal = NONE |
| Stale condition | Blueprint reset to DRAFT |

---

## Phase 6 — Personalized Venture Environment

**Deliverable:** `VentureEnvironment`

| Gate dimension | Required value |
|---------------|---------------|
| Form completion | 100% |
| Required artifact | `ConceptTestResult.adoption_signal` ≠ `NONE` |
| Valid adoption signals | `STRONG`, `MODERATE`, `WEAK` |
| Hard blocker | Yes — adoption_signal == NONE or no ConceptTestResult = HARD_BLOCK |
| Block level | `HARD_BLOCK` |
| Draft completion criteria | N/A — hard block if no adoption signal |
| Validated completion criteria | ConceptTestResult with adoption_signal ≠ NONE |
| Unlocks | Phase 7 (if VentureEnvironment APPROVED) |
| Must NOT unlock | Phase 7 if adoption_signal = NONE |
| Stale condition | ConceptTestResult reset, adoption signal removed |

---

## Phase 7 — Business Prototype Test Report

**Deliverable:** `PrototypeTestReport`

| Gate dimension | Required value |
|---------------|---------------|
| Form completion | 100% |
| Required artifact | `VentureEnvironment.deliverable_status == 'APPROVED'` |
| Required evidence | Implicitly satisfied by Phase 6 gate |
| Hard blocker | Yes — VentureEnvironment not APPROVED = HARD_BLOCK |
| Block level | `HARD_BLOCK` |
| Draft completion criteria | N/A — hard block if environment not approved |
| Validated completion criteria | VentureEnvironment APPROVED |
| Unlocks | Venture graduation |
| Must NOT unlock | Graduation if environment not approved |
| Stale condition | VentureEnvironment reset to DRAFT |

---

## Cross-Phase Rules

1. **Sequential prerequisite**: Phase N+1 is BLOCKED unless Phase N is `VALIDATED_COMPLETE`.
2. **DRAFT_COMPLETE ≠ prerequisite**: A founder in DRAFT_COMPLETE cannot unlock the next phase.
3. **AI cannot validate**: AI-generated output does not satisfy any gate requirement.
4. **AI_RESEARCH strength**: Explicitly excluded from Phase 4 evidence gate.
5. **Form alone is never enough**: Every phase except Phase 1/2 requires evidence or artifact approval beyond form completion.
6. **Gate evaluation errors fail safe**: Any exception in the evaluator returns HARD_BLOCK, preventing accidental unlock.
7. **External-ready requires VALIDATED_COMPLETE source**: No deliverable from a DRAFT_COMPLETE phase can be external-ready.

---

## Guard Test Coverage (P6-1)

See `playwright/tests/guard.spec.js` Guard-AQ through Guard-AX (tests 155-162) for structural guards
that verify the gate evaluator implements each phase's rules.

See `playwright/tests/ecosystem-source-of-truth.spec.js` Suite 17 for runtime tests covering
blocked/draft/validated paths per phase.
