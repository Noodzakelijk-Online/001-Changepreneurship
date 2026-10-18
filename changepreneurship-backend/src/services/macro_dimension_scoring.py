"""Provisional, source-labelled coverage scores for venture macro-dimensions.

These scores measure how much of the venture's existing component record has
been defined, not whether a venture is successful or independently verified.
Unknown components remain unassessed. This keeps internal framework detail in
the Brain while preserving provenance for its routing decisions.
"""
from __future__ import annotations

from typing import Any, Iterable

from src.services.phase1_rule_engine import DimensionResult, LEVEL_OK, LEVEL_WARNING


RULE_VERSION = "macro_component_coverage_v1"
SOURCE_KIND = "VENTURE_COMPONENT_RECORD"
EVIDENCE_STRENGTH_WEIGHT = {
    "BELIEF": 0,
    "OPINION": 1,
    "AI_RESEARCH": 1,
    "DESK_RESEARCH": 2,
    "INDIRECT": 3,
    "DIRECT": 4,
    "BEHAVIORAL": 5,
}

# CEO-source macro dimensions mapped to the canonical venture components.
# Problem-Solution Fit is included as the CEO list has 22 dimensions, although
# Issue #56's enumerated gap list omits it (the current profile has no score).
DIMENSION_COMPONENTS = {
    "strategic_positioning": (
        "competition_ecosystem", "strategic_choices", "competitive_advantage",
        "value_proposition",
    ),
    "problem_solution_fit": (
        "problem_opportunity", "customer_system", "assumptions_evidence",
        "offering_portfolio",
    ),
    "feasibility": (
        "offering_portfolio", "capabilities_assets", "technology_architecture",
        "operations_delivery",
    ),
    "operational_readiness": (
        "value_streams", "operations_delivery", "supply_chain",
        "quality_management", "organisation_people",
    ),
    "momentum_accountability": (
        "goals_outcomes", "performance_learning", "planning_projects_change",
        "governance_decisions",
    ),
    "communication": (
        "brand_narrative", "marketing_demand", "stakeholder_system",
        "customer_success",
    ),
    "technology": (
        "technology_architecture", "data_knowledge", "security_privacy_resilience",
        "ip_innovation",
    ),
    "impact_values": (
        "purpose_mission_vision", "stakeholder_system",
        "ethics_impact_sustainability", "goals_outcomes",
    ),
    "misuse_risk": (
        "assumptions_evidence", "risk_control_audit", "security_privacy_resilience",
        "governance_decisions",
    ),
    # Evidence Quality is scored from EvidenceLedgerEntry below, not these
    # component records. Empty tuple keeps it in the same composite adapter.
    "evidence_quality": (),
}

_MATURITY_POINTS = {
    "defined": 20,
    "testing": 35,
    "operating": 45,
    "improving": 50,
}
_EXCLUDED_APPLICABILITY = {"not_applicable", "deliberately_deferred"}


def _section(record: Any, name: str) -> Any:
    getter = getattr(record, "get_section", None)
    if callable(getter):
        try:
            return getter(name, [] if name in {"evidence", "metrics", "risks_controls"} else {})
        except (TypeError, ValueError):
            return [] if name in {"evidence", "metrics", "risks_controls"} else {}
    value = getattr(record, f"{name}_json", None)
    return value or ([] if name in {"evidence", "metrics", "risks_controls"} else {})


def _nonempty(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, dict, tuple, set)):
        return bool(value)
    return bool(value)


def _score_component(record: Any) -> tuple[int, int]:
    score = _MATURITY_POINTS.get(str(getattr(record, "maturity_level", "")).lower(), 0)
    score += 10 if _nonempty(getattr(record, "current_state", None)) else 0
    score += 5 if _nonempty(getattr(record, "desired_state", None)) else 0
    score += 5 if _nonempty(getattr(record, "accountable_owner", None)) else 0

    evidence = _section(record, "evidence")
    evidence_items = evidence if isinstance(evidence, list) else list(evidence.values()) if isinstance(evidence, dict) else []
    evidence_count = sum(1 for item in evidence_items if _nonempty(item))
    score += min(20, evidence_count * 10)

    metrics = _section(record, "metrics")
    metric_items = metrics if isinstance(metrics, list) else list(metrics.values()) if isinstance(metrics, dict) else []
    score += min(10, sum(1 for item in metric_items if _nonempty(item)) * 5)
    return min(100, score), evidence_count


def score_evidence_quality(evidence_entries: Iterable[Any]) -> int:
    """Return the existing evidence-strength score (0-100), without inventing data."""
    entries = list(evidence_entries or [])
    if not entries:
        return 0
    total = sum(
        EVIDENCE_STRENGTH_WEIGHT.get(str(getattr(entry, "strength", "BELIEF")).upper(), 0)
        for entry in entries
    )
    return min(100, int(total / len(entries) * 20))


def assess_macro_dimensions(
    records: Iterable[Any],
    evidence_entries: Iterable[Any] = (),
) -> dict[str, dict[str, Any]]:
    """Return only dimensions supported by non-default component records.

    A low coverage score maps only to a non-blocking warning. The CEO source
    does not supply calibrated severity thresholds for these nine dimensions;
    existing explicit safety, legal, financial, and phase gates remain
    authoritative for hard blocks.
    """
    records_by_component = {}
    for record in records:
        component_id = getattr(record, "component_id", None)
        if component_id:
            records_by_component.setdefault(component_id, []).append(record)

    assessments: dict[str, dict[str, Any]] = {}
    for dimension, component_ids in DIMENSION_COMPONENTS.items():
        if dimension == "evidence_quality":
            evidence = list(evidence_entries or [])
            if evidence:
                score = score_evidence_quality(evidence)
                level = 0 if score >= 80 else LEVEL_OK if score >= 65 else LEVEL_WARNING
                assessments[dimension] = {
                    "status": "ASSESSED",
                    "score": score,
                    "level": level,
                    "score_meaning": "evidence-strength signal, not independent verification",
                    "source_kind": "EVIDENCE_LEDGER_ENTRY",
                    "source_record_ids": sorted({
                        int(entry.id) for entry in evidence
                        if getattr(entry, "id", None) is not None
                    }),
                    "source_records": [
                        {
                            "record_id": int(entry.id) if getattr(entry, "id", None) is not None else None,
                            "evidence_type": getattr(entry, "evidence_type", None),
                            "strength": str(getattr(entry, "strength", "BELIEF")).upper(),
                            "created_at": (
                                entry.created_at.isoformat()
                                if getattr(entry, "created_at", None) is not None
                                else None
                            ),
                        }
                        for entry in sorted(evidence, key=lambda item: getattr(item, "id", 0) or 0)
                    ],
                    "component_ids": [],
                    "evidence_item_count": len(evidence),
                    "confidence": "LOW",
                    "rule_version": "evidence_strength_weight_v1",
                }
            continue
        applicable = []
        for component_id in component_ids:
            for record in records_by_component.get(component_id, []):
                applicability = str(getattr(record, "applicability", "unknown")).lower()
                if applicability in _EXCLUDED_APPLICABILITY:
                    continue
                score, evidence_count = _score_component(record)
                has_signal = (
                    applicability not in {"", "unknown", "planned"}
                    or str(getattr(record, "maturity_level", "unknown")).lower() != "unknown"
                    or _nonempty(getattr(record, "current_state", None))
                    or evidence_count > 0
                )
                if has_signal:
                    applicable.append((component_id, record, score, evidence_count))

        if not applicable:
            continue

        score = round(sum(item[2] for item in applicable) / len(applicable))
        # Coverage is informative; without a CEO-calibrated risk rubric it may
        # contribute a warning, but never a global hard block or hard stop.
        level = 0 if score >= 80 else LEVEL_OK if score >= 65 else LEVEL_WARNING
        assessments[dimension] = {
            "status": "ASSESSED",
            "score": score,
            "level": level,
            "score_meaning": "component-record coverage, not independent validation",
            "source_kind": SOURCE_KIND,
            "source_record_ids": sorted({int(record.id) for _, record, _, _ in applicable if getattr(record, "id", None) is not None}),
            "source_records": [
                {
                    "record_id": int(record.id) if getattr(record, "id", None) is not None else None,
                    "component_id": component_id,
                    "updated_at": (
                        record.updated_at.isoformat()
                        if getattr(record, "updated_at", None) is not None
                        else None
                    ),
                }
                for component_id, record, _, _ in sorted(
                    applicable,
                    key=lambda item: (item[0], getattr(item[1], "id", 0) or 0),
                )
            ],
            "component_ids": sorted({component_id for component_id, _, _, _ in applicable}),
            "evidence_item_count": sum(item[3] for item in applicable),
            "confidence": "LOW",
            "rule_version": RULE_VERSION,
        }
    return assessments


def composite_inputs(assessments: dict[str, dict[str, Any]]) -> dict[str, DimensionResult]:
    """Adapt source-backed dimension assessments to the existing composite."""
    result = {}
    for key, assessment in (assessments or {}).items():
        if key not in DIMENSION_COMPONENTS or assessment.get("status") != "ASSESSED":
            continue
        score = assessment.get("score")
        level = assessment.get("level")
        if type(score) is not int or not 0 <= score <= 100 or type(level) is not int:
            continue
        result[key] = DimensionResult(
            score=score,
            level=min(LEVEL_WARNING, max(0, level)),
            warnings=["Provisional component-coverage signal; source confidence is low."],
        )
    return result


def assess_owner_venture(
    user_id: int,
    venture_id: int | None,
    venture_record_id: int | None = None,
) -> dict[str, dict[str, Any]]:
    """Load only this owner's current venture-component records."""
    from src.models.mvp_logic import VentureComponentRecord

    query = VentureComponentRecord.query.filter_by(user_id=user_id)
    if venture_id is None:
        query = query.filter(VentureComponentRecord.venture_id.is_(None))
    else:
        query = query.filter_by(venture_id=venture_id)
    records = query.all()

    from src.models.ecosystem import EvidenceLedgerEntry
    evidence_query = EvidenceLedgerEntry.query.filter_by(user_id=user_id)
    if venture_record_id is None:
        evidence_query = evidence_query.filter(EvidenceLedgerEntry.venture_id.is_(None))
    else:
        evidence_query = evidence_query.filter_by(venture_id=venture_record_id)
    return assess_macro_dimensions(records, evidence_query.all())
