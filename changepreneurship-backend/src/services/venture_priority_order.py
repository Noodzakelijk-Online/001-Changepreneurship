"""Canonical priority order for choosing the next venture-routing concern.

This orders decision concerns, not journey phase gates. Phase gates still decide
whether a phase is ready to start or validate.
"""

PRIORITY_SAFETY_LEGAL = 1
PRIORITY_STABILITY = 2
PRIORITY_CONTRADICTIONS = 3
PRIORITY_IDEA_CLARITY = 4
PRIORITY_MARKET_EVIDENCE = 5
PRIORITY_BUSINESS_MODEL = 6
PRIORITY_OPERATIONAL_CAPACITY = 7
PRIORITY_SUPPORT_CAPABILITY = 8
PRIORITY_COMMUNICATION = 9
PRIORITY_ACCELERATION = 10
PRIORITY_DEFAULT = 11

ROUTING_PRIORITY_ORDER = (
    (PRIORITY_SAFETY_LEGAL, "Safety and legality"),
    (PRIORITY_STABILITY, "Crisis, wellbeing, and financial stability"),
    (PRIORITY_CONTRADICTIONS, "Contradictions and data quality"),
    (PRIORITY_IDEA_CLARITY, "Idea and problem clarity"),
    (PRIORITY_MARKET_EVIDENCE, "Market demand and evidence"),
    (PRIORITY_BUSINESS_MODEL, "Business model coherence"),
    (PRIORITY_OPERATIONAL_CAPACITY, "Operational capacity and feasibility"),
    (PRIORITY_SUPPORT_CAPABILITY, "Support and capability gaps"),
    (PRIORITY_COMMUNICATION, "Communication readiness"),
    (PRIORITY_ACCELERATION, "Responsible acceleration"),
    (PRIORITY_DEFAULT, "Next normal venture-building question"),
)

_PRIORITY_BY_DIMENSION = {
    "legal_employment": PRIORITY_SAFETY_LEGAL,
    "legal": PRIORITY_SAFETY_LEGAL,
    "personal_stability": PRIORITY_STABILITY,
    "financial_readiness": PRIORITY_STABILITY,
    "financial": PRIORITY_STABILITY,
    "contradictions": PRIORITY_CONTRADICTIONS,
    "data_quality": PRIORITY_CONTRADICTIONS,
    "idea_clarity": PRIORITY_IDEA_CLARITY,
    "founder_idea_fit": PRIORITY_IDEA_CLARITY,
    "market_validity": PRIORITY_MARKET_EVIDENCE,
    "evidence_quality": PRIORITY_MARKET_EVIDENCE,
    "business_model": PRIORITY_BUSINESS_MODEL,
    "time_capacity": PRIORITY_OPERATIONAL_CAPACITY,
    "operational_discipline": PRIORITY_OPERATIONAL_CAPACITY,
    "network_mentorship": PRIORITY_SUPPORT_CAPABILITY,
    "support_network": PRIORITY_SUPPORT_CAPABILITY,
    "communication_ability": PRIORITY_COMMUNICATION,
}


def get_routing_priority_order() -> list[tuple[int, str]]:
    """Return a fresh, human-readable copy of the canonical ordered priorities."""
    return list(ROUTING_PRIORITY_ORDER)


def priority_for_dimension(dimension: str | None) -> int:
    """Return the canonical routing priority for a persisted blocker dimension."""
    return _PRIORITY_BY_DIMENSION.get(str(dimension or "").strip().lower(), PRIORITY_DEFAULT)
