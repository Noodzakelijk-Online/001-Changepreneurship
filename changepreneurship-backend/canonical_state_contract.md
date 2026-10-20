# Platform Truth Contract — Canonical State Reference

## Purpose

This document defines the **single source of truth** for all venture state decisions
on the Changepreneurship platform. Every product surface must read from these fields.
No surface may invent its own completion semantics.

**Authority**: `VentureStateService.get_or_compute(user_id)` → `GET /api/v1/venture/state`

---

## Canonical State Shape

```json
{
  "venture_state": {
    "current_phase_id": "market_research",
    "current_phase": 3,
    "venture_mode": "VALIDATE",

    "phase_gates": {
      "self_discovery": {
        "status": "VALIDATED_COMPLETE",
        "locked": false,
        "progress_percentage": 100,
        "validation_missing": [],
        "name": "Self Discovery",
        "order": 1
      },
      "idea_discovery": {
        "status": "DRAFT_COMPLETE",
        "locked": false,
        "progress_percentage": 100,
        "validation_missing": ["Define target customer segment"],
        "name": "Idea Discovery",
        "order": 2
      },
      "market_research": {
        "status": "IN_PROGRESS",
        "locked": false,
        "progress_percentage": 62,
        "validation_missing": ["Add 1 competitor", "Add DIRECT evidence"],
        "name": "Market Research",
        "order": 3
      }
    },

    "phase_summary": {
      "validated_complete_count": 1,
      "draft_complete_count": 1,
      "in_progress_count": 1,
      "blocked_count": 0,
      "not_started_count": 4,
      "next_recommended_phase": "market_research"
    },

    "validated_complete_phases": [1],
    "draft_complete_phases": [2],
    "completed_phases": [1],

    "evidence_summary": {
      "total_count": 5,
      "direct_count": 1,
      "behavioral_count": 0,
      "indirect_count": 2,
      "ai_research_count": 2,
      "missing_required": ["Add at least 1 DIRECT or BEHAVIORAL evidence"],
      "has_direct_evidence": true
    },

    "next_required_action": {
      "type": "ADD_EVIDENCE",
      "priority": "HIGH",
      "phase": "market_research",
      "phase_id": "market_research",
      "message": "Add customer interview evidence to unlock Phase 3 validation"
    },

    "source_version": {
      "inputs_hash": "sha256:abc123...",
      "computed_at": "2026-05-10T10:00:00"
    }
  }
}
```

---

## Status Vocabulary

### Phase Status (phase_gates[id].status)

| Status | Meaning | Rules |
|--------|---------|-------|
| `NOT_STARTED` | No meaningful work done | No assessment, no artifact |
| `IN_PROGRESS` | Started but form not 100% | Assessment exists, responses < total |
| `DRAFT_COMPLETE` | Form 100% but validation criteria missing | `form_completed=true` + `validation_missing` non-empty |
| `VALIDATED_COMPLETE` | All validation criteria met | `form_completed=true` + artifact exists + evidence gates met |
| `BLOCKED` | Cannot progress — prerequisite not met | Previous phase not `VALIDATED_COMPLETE` |

**CRITICAL RULES:**
- `VALIDATED_COMPLETE` is the **only** real product completion
- `DRAFT_COMPLETE` is **NOT** done — it is a signal that the form is filled but the venture is unvalidated
- `completed_phases` array **never** includes phases in `DRAFT_COMPLETE`
- `draft_complete_phases` array is separate from `completed_phases`

### Evidence Status (per evidence item)

| Evidence Status | Strength Values | Meaning |
|-----------------|-----------------|---------|
| `VALIDATING` | `DIRECT`, `BEHAVIORAL` | Counts for direct evidence gate |
| `SUPPORTING` | `INDIRECT` | Corroborating evidence |
| `INFORMING` | `DESK_RESEARCH`, `AI_RESEARCH` | Background, not validation |
| `WEAK` | `BELIEF`, `OPINION` | Assumption, not evidence |
| `STALE` | any | `stale_at` has passed or manually flagged |

**CRITICAL RULES:**
- `AI_RESEARCH` is **never** "validated" — it is `INFORMING`
- Only fresh `DIRECT` + `BEHAVIORAL` evidence counts toward phase evidence gates
- Founder-entered names or booleans never create authoritative validation
- Authenticated peer review requires an explicit reviewer workflow; it cannot be inferred from free text
- Total evidence count ≠ validating evidence count

---

## What Each Surface Must Use

| Surface | Source | Field |
|---------|--------|-------|
| Dashboard progress ring | `phase_summary.validated_complete_count / 7` | Never `is_completed` |
| Sidebar phase check | `phase_gates[id].status == VALIDATED_COMPLETE` | Never `is_completed` |
| Mind Map phase node status | `phase_gates[id].status` | Never `_DONE` including DRAFT_COMPLETE |
| Mind Map recommended action | `next_required_action` | From VentureState only |
| Mind Map critical gap | `phase_gates[id].validation_missing` | Not local assessment |
| Evidence Ledger status | `evidence_status` from adapter | Strength → status mapping |
| Value Zone ACTIVE | `VALIDATED_COMPLETE` phases only | Not DRAFT_COMPLETE |
| Venture Profile completed | `phase_summary.validated_complete_count` | Not deliverable presence count |
| Assessment API `canonical_status` | `phase_gates[id].status` | Added alongside form fields |
| Progress API `/phases` | `phase_gates` | Already canonical |
| Analytics completed | `validated_complete_count` | Already canonical |
| Action Center | `next_required_action` | Already canonical |

---

## What Assessment Context Is Allowed To Do

- Track active form editing state (which question is answered, local draft)
- Cache `form_completed` (= `is_completed`) for form UI display
- Show form progress percentage (= `progress_percentage`) for the active form
- NOT: decide if a phase is "done" for product gates
- NOT: unlock the next phase
- NOT: show green "completed" badge for `DRAFT_COMPLETE` phases

---

## Phase Validation Criteria (per PhaseGateEvaluator)

| Phase | Form Complete | Artifact Required | Evidence Gate |
|-------|--------------|-------------------|---------------|
| 1 — Self Discovery | 7/7 questions | `FounderReadinessProfile` | None |
| 2 — Idea Discovery | 8/8 questions | `VentureRecord` with `problem_statement + target_user_hypothesis + value_proposition` | None |
| 3 — Market Research | 13/13 questions | `MarketContext.target_segment` + ≥1 `CompetitorEntry` | ≥2 evidence items, ≥1 DIRECT/BEHAVIORAL |
| 4 — Business Pillars | 13/13 questions | Current-venture `BusinessPillarsBlueprint`, `APPROVED` and not invalidated | ≥1 DIRECT/BEHAVIORAL |
| 5 — Product Concept Testing | 3/3 questions | Current-venture `ConceptTestResult` with explicit `adoption_signal`, not invalidated | None |
| 6 — Business Development | 3/3 questions | Positive Phase 5 adoption signal plus current-venture `VentureEnvironment`, `APPROVED`, not invalidated, with `decision` | None |
| 7 — Business Prototype Testing | 3/3 questions | Current-venture `PrototypeTestResult` with `scale_readiness` and recognized `decision`, not invalidated; current-venture approved environment | None |

Phase 5 may be complete with an explicit `NONE` adoption signal because that records
the observed test outcome; Phase 6 remains blocked until a later reviewed test has a
positive signal. Phase 7 completion does not imply scaling: the report's
decision determines `SCALE`, `PIVOT`, `PAUSE`, `STOP`, or `CONTINUE`. Phase 4–7
deliverables must belong to the active venture; outputs from another venture or
invalidated outputs cannot satisfy the gate.

If form is 100% but artifact or evidence gate is missing → `DRAFT_COMPLETE` with `validation_missing`.

---

## Legacy Fields (Compatibility Only)

These fields exist for backward compat but must NOT be used for product gating:

| Field | Allowed In | Prohibited In |
|-------|------------|---------------|
| `is_completed` | Assessment form UI, AssessmentContext | Sidebar, Dashboard, Mind Map, Value Zone, Action Center |
| `progress_percentage` (Assessment) | Form progress display | Phase unlock decisions |
| `completed_phases` (from deliverable count) | `venture_profile` legacy | Dashboard, Analytics |

---

## Enforcement

Architectural guards enforce these rules in `playwright/tests/guard.spec.js`.
Platform consistency tests enforce cross-surface agreement in `playwright/tests/platform-source-of-truth.spec.js`.
