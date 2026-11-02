"""Weighted evidence check for apparent founder overperformance.

This is a verification score, not a venture-readiness score. Missing evidence
is never imputed from self-report and cannot produce a verified result.
"""
from dataclasses import dataclass
from math import isfinite
from typing import Any, Mapping, Optional


OVERPERFORMANCE_COMPONENT_WEIGHTS = {
    'self_report_quality': 25,
    'internal_consistency': 20,
    'behavioral_completion': 20,
    'external_evidence': 25,
    'longitudinal_reliability': 10,
}

# Robert approved these operating thresholds on 2026-10-16: a complete weighted
# score of at least 75 and external-evidence score of at least 60. They do not
# override legal, financial, phase, or evidence gates elsewhere in routing.
VERIFIED_OVERPERFORMANCE_MIN_SCORE = 75.0
MIN_EXTERNAL_EVIDENCE_SCORE = 60.0


@dataclass(frozen=True)
class OverperformanceVerification:
    weighted_score: Optional[float]
    observed_weight: int
    missing_components: tuple[str, ...]
    is_complete: bool
    is_verified: bool


def score_overperformance_verification(
    component_scores: Mapping[str, Any] | None,
) -> OverperformanceVerification:
    """Apply the 25/20/20/25/10 formula without treating unknown as evidence.

    Component scores must be explicit numbers in [0, 100]. Invalid or absent
    values are reported as missing. The weighted total is returned only when
    all five components are available, so partial evidence cannot be mistaken
    for a low or high complete verification score.
    """
    supplied = component_scores if isinstance(component_scores, Mapping) else {}
    valid: dict[str, float] = {}
    missing: list[str] = []

    for component in OVERPERFORMANCE_COMPONENT_WEIGHTS:
        value = supplied.get(component)
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not isfinite(value)
            or not 0 <= value <= 100
        ):
            missing.append(component)
            continue
        valid[component] = float(value)

    observed_weight = sum(
        OVERPERFORMANCE_COMPONENT_WEIGHTS[key] for key in valid
    )
    is_complete = not missing
    weighted_score = None
    is_verified = False
    if is_complete:
        weighted_score = round(sum(
            valid[key] * weight / 100
            for key, weight in OVERPERFORMANCE_COMPONENT_WEIGHTS.items()
        ), 2)
        is_verified = (
            weighted_score >= VERIFIED_OVERPERFORMANCE_MIN_SCORE
            and valid['external_evidence'] >= MIN_EXTERNAL_EVIDENCE_SCORE
        )

    return OverperformanceVerification(
        weighted_score=weighted_score,
        observed_weight=observed_weight,
        missing_components=tuple(missing),
        is_complete=is_complete,
        is_verified=is_verified,
    )
