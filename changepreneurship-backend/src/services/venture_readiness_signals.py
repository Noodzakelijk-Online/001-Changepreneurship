"""Resolve persisted Phase 3/4 signals for venture routing.

Phase 1 does not assess later-phase market or business-model readiness. This
resolver derives those dimensions only from current, owner-scoped venture
artifacts; absent or invalidated artifacts remain unassessed.
"""

from typing import Any

from src.models.assessment import db
from src.models.business_pillars import BusinessPillarsBlueprint
from src.models.market_research import MarketValidityReport
from src.models.venture_record import VentureRecord
from src.services.phase1_rule_engine import (
    LEVEL_HARD_BLOCK,
    LEVEL_OK,
    LEVEL_SOFT_BLOCK,
    LEVEL_WARNING,
)

_NON_CURRENT_STATUSES = frozenset({
    "STALE", "INVALIDATED", "OUTDATED", "SUPERSEDED", "ARCHIVED", "BLOCKED",
})


def _market_validity_level(report_data: Any) -> int | None:
    """Map the Phase 3 report's established score bands to readiness levels."""
    if not isinstance(report_data, dict):
        return None
    score = report_data.get("validity_score")
    if isinstance(score, bool) or not isinstance(score, (int, float)) or not 0 <= score <= 100:
        return None
    if score >= 70:
        return LEVEL_OK
    if score >= 45:
        return LEVEL_WARNING
    if score >= 25:
        return LEVEL_SOFT_BLOCK
    return LEVEL_HARD_BLOCK


def _business_model_level(blueprint_data: Any, ready_for_concept_testing: Any) -> int | None:
    """Use the stored Phase 4 structural-coherence decision, not a synthetic score."""
    if isinstance(blueprint_data, dict) and isinstance(blueprint_data.get("is_coherent"), bool):
        coherent = blueprint_data["is_coherent"]
    elif ready_for_concept_testing is True:
        # A legacy positive value is enough to establish coherence, but a false
        # database default without a coherence result is not evidence of failure.
        return LEVEL_OK
    else:
        return None
    return LEVEL_OK if coherent else LEVEL_HARD_BLOCK


def resolve_persisted_venture_readiness(user_id: int) -> dict[str, int]:
    """Return current market/model levels for the authenticated user's active venture."""
    venture = VentureRecord.query.filter_by(user_id=user_id, is_active=True).first()
    if not venture:
        return {}

    levels: dict[str, int] = {}
    report = (
        MarketValidityReport.query
        .filter_by(user_id=user_id, venture_id=venture.id, invalidated_at=None)
        .order_by(MarketValidityReport.generated_at.desc(), MarketValidityReport.id.desc())
        .first()
    )
    if report and str(report.deliverable_status).upper() not in _NON_CURRENT_STATUSES:
        level = _market_validity_level(report.report_data)
        if level is not None:
            levels["market_validity_level"] = level

    blueprint = (
        BusinessPillarsBlueprint.query
        .filter_by(user_id=user_id, venture_id=venture.id, invalidated_at=None)
        .order_by(BusinessPillarsBlueprint.generated_at.desc(), BusinessPillarsBlueprint.id.desc())
        .first()
    )
    if blueprint and str(blueprint.deliverable_status).upper() not in _NON_CURRENT_STATUSES:
        level = _business_model_level(
            blueprint.blueprint_data,
            blueprint.ready_for_concept_testing,
        )
        if level is not None:
            levels["business_model_level"] = level

    return levels
