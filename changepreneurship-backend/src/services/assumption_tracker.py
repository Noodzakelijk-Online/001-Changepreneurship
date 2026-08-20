"""
AssumptionTracker ΓÇö Sprint 3 (S3-03)
======================================
CEO (Section 2.5): every assumption must be tracked and labelled.
Distinguishes: assumption / weak signal / partial validation / strong validation /
behavioral evidence / professional opinion / verified fact / user belief /
projection / speculation

Rules:
  - Template/system-generated starter claims are HYPOTHESIS records
  - AI_RESEARCH is reserved for a proven live-provider origin
  - User must explicitly mark assumption as Tested after validation
  - Dashboard shows: % tested vs assumed
"""
from dataclasses import dataclass, field
from typing import List, Optional
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

# Assumption types (confidence tier)
ASSUMPTION_TYPE_HYPOTHESIS = 'HYPOTHESIS'
ASSUMPTION_TYPE_USER_BELIEF = 'USER_BELIEF'
ASSUMPTION_TYPE_AI_RESEARCH = 'AI_RESEARCH'
ASSUMPTION_TYPE_DESK_RESEARCH = 'DESK_RESEARCH'
ASSUMPTION_TYPE_PROFESSIONAL_OPINION = 'PROFESSIONAL_OPINION'
ASSUMPTION_TYPE_WEAK_SIGNAL = 'WEAK_SIGNAL'
ASSUMPTION_TYPE_PARTIAL_VALIDATION = 'PARTIAL_VALIDATION'
ASSUMPTION_TYPE_STRONG_VALIDATION = 'STRONG_VALIDATION'
ASSUMPTION_TYPE_BEHAVIORAL_EVIDENCE = 'BEHAVIORAL_EVIDENCE'
ASSUMPTION_TYPE_VERIFIED_FACT = 'VERIFIED_FACT'

ASSUMPTION_TYPES = {
    ASSUMPTION_TYPE_HYPOTHESIS,
    ASSUMPTION_TYPE_USER_BELIEF,
    ASSUMPTION_TYPE_AI_RESEARCH,
    ASSUMPTION_TYPE_DESK_RESEARCH,
    ASSUMPTION_TYPE_PROFESSIONAL_OPINION,
    ASSUMPTION_TYPE_WEAK_SIGNAL,
    ASSUMPTION_TYPE_PARTIAL_VALIDATION,
    ASSUMPTION_TYPE_STRONG_VALIDATION,
    ASSUMPTION_TYPE_BEHAVIORAL_EVIDENCE,
    ASSUMPTION_TYPE_VERIFIED_FACT,
}

PROVENANCE_USER = 'USER'
PROVENANCE_TEMPLATE = 'TEMPLATE'
PROVENANCE_SYSTEM_RULE = 'SYSTEM_RULE'
PROVENANCE_ACTION_OUTCOME = 'ACTION_OUTCOME'
PROVENANCE_EVIDENCE = 'EVIDENCE'
PROVENANCE_AI_PROVIDER = 'AI_PROVIDER'
PROVENANCE_LEGACY_UNKNOWN = 'LEGACY_UNKNOWN'
ASSUMPTION_PROVENANCES = {
    PROVENANCE_USER,
    PROVENANCE_TEMPLATE,
    PROVENANCE_SYSTEM_RULE,
    PROVENANCE_ACTION_OUTCOME,
    PROVENANCE_EVIDENCE,
    PROVENANCE_AI_PROVIDER,
    PROVENANCE_LEGACY_UNKNOWN,
}

USER_CREATABLE_ASSUMPTION_TYPES = {
    ASSUMPTION_TYPE_HYPOTHESIS,
    ASSUMPTION_TYPE_USER_BELIEF,
}

EVIDENCE_DERIVED_ASSUMPTION_TYPES = {
    ASSUMPTION_TYPE_DESK_RESEARCH,
    ASSUMPTION_TYPE_PROFESSIONAL_OPINION,
    ASSUMPTION_TYPE_WEAK_SIGNAL,
    ASSUMPTION_TYPE_PARTIAL_VALIDATION,
    ASSUMPTION_TYPE_STRONG_VALIDATION,
    ASSUMPTION_TYPE_BEHAVIORAL_EVIDENCE,
    ASSUMPTION_TYPE_VERIFIED_FACT,
}

# Confidence tier order (higher index = stronger)
ASSUMPTION_CONFIDENCE_ORDER = [
    ASSUMPTION_TYPE_HYPOTHESIS,         # 0
    ASSUMPTION_TYPE_USER_BELIEF,        # 0
    ASSUMPTION_TYPE_AI_RESEARCH,        # 1 ΓÇö CEO: AI outputs are never VERIFIED
    ASSUMPTION_TYPE_DESK_RESEARCH,      # 2
    ASSUMPTION_TYPE_WEAK_SIGNAL,        # 3
    ASSUMPTION_TYPE_PROFESSIONAL_OPINION,  # 4
    ASSUMPTION_TYPE_PARTIAL_VALIDATION, # 5
    ASSUMPTION_TYPE_STRONG_VALIDATION,  # 6
    ASSUMPTION_TYPE_BEHAVIORAL_EVIDENCE,# 7
    ASSUMPTION_TYPE_VERIFIED_FACT,      # 8
]

def normalize_assumption_dict(
    raw_assumption: dict,
    *,
    default_provenance: str = PROVENANCE_LEGACY_UNKNOWN,
) -> dict:
    """Return the canonical JSON shape without preserving false AI origin."""
    if not isinstance(raw_assumption, dict):
        return {
            'claim': str(raw_assumption or '').strip(),
            'assumption_type': ASSUMPTION_TYPE_HYPOTHESIS,
            'provenance': default_provenance,
            'tested': False,
        }

    normalized = dict(raw_assumption)
    legacy_type = normalized.pop('type', None)
    assumption_type = str(
        normalized.get('assumption_type') or legacy_type or ''
    ).strip().upper()
    if assumption_type == 'BELIEF':
        assumption_type = ASSUMPTION_TYPE_USER_BELIEF
    if assumption_type not in ASSUMPTION_TYPES:
        assumption_type = ASSUMPTION_TYPE_HYPOTHESIS

    provenance = str(
        normalized.get('provenance') or default_provenance
    ).strip().upper()
    if provenance not in ASSUMPTION_PROVENANCES:
        provenance = default_provenance

    # No legacy record contains durable proof of a real provider invocation.
    if (
        assumption_type == ASSUMPTION_TYPE_AI_RESEARCH
        and provenance != PROVENANCE_AI_PROVIDER
    ):
        assumption_type = ASSUMPTION_TYPE_HYPOTHESIS
    raw_evidence_ids = normalized.get('evidence_ids')
    evidence_ids = []
    if isinstance(raw_evidence_ids, list):
        for evidence_id in raw_evidence_ids:
            if (
                isinstance(evidence_id, int)
                and not isinstance(evidence_id, bool)
                and evidence_id > 0
                and evidence_id not in evidence_ids
            ):
                evidence_ids.append(evidence_id)
    if raw_evidence_ids is not None:
        normalized['evidence_ids'] = evidence_ids

    # JSON projections cannot claim evidence-derived confidence after their
    # links normalize to nothing. Ownership is enforced at every write route;
    # the successor database migration enforces it for relational records.
    if (
        assumption_type in EVIDENCE_DERIVED_ASSUMPTION_TYPES
        and not evidence_ids
    ):
        assumption_type = ASSUMPTION_TYPE_HYPOTHESIS
    if provenance == PROVENANCE_EVIDENCE and not evidence_ids:
        provenance = (
            default_provenance
            if default_provenance != PROVENANCE_EVIDENCE
            else PROVENANCE_LEGACY_UNKNOWN
        )

    status = str(normalized.get('status') or '').strip().upper()
    if status == 'VALIDATED' and not evidence_ids:
        normalized['status'] = (
            'TESTED' if normalized.get('tested') else 'UNTESTED'
        )

    normalized['assumption_type'] = assumption_type
    normalized['provenance'] = provenance
    normalized['tested'] = bool(normalized.get('tested', False))
    return normalized


def normalize_assumption_list(
    assumptions: Optional[List[dict]],
    *,
    default_provenance: str = PROVENANCE_LEGACY_UNKNOWN,
) -> List[dict]:
    return [
        normalize_assumption_dict(
            assumption,
            default_provenance=default_provenance,
        )
        for assumption in (assumptions or [])
        if isinstance(assumption, (dict, str))
    ]


def strongest_assumption_type_from_evidence(evidence_entries) -> str:
    """Derive confidence only from durable evidence, never request payloads."""
    fresh_entries = [
        entry for entry in evidence_entries
        if not getattr(entry, 'is_stale', False)
    ]
    if not fresh_entries:
        return ASSUMPTION_TYPE_HYPOTHESIS
    strength_map = {
        'BEHAVIORAL': ASSUMPTION_TYPE_BEHAVIORAL_EVIDENCE,
        'DIRECT': ASSUMPTION_TYPE_STRONG_VALIDATION,
        'INDIRECT': ASSUMPTION_TYPE_PARTIAL_VALIDATION,
        'DESK_RESEARCH': ASSUMPTION_TYPE_DESK_RESEARCH,
        'OPINION': ASSUMPTION_TYPE_WEAK_SIGNAL,
        'BELIEF': ASSUMPTION_TYPE_HYPOTHESIS,
        # AI_RESEARCH without a durable provider receipt is only a hypothesis.
        'AI_RESEARCH': ASSUMPTION_TYPE_HYPOTHESIS,
    }
    return max(
        (
            strength_map.get(
                str(getattr(entry, 'strength', '') or '').upper(),
                ASSUMPTION_TYPE_HYPOTHESIS,
            )
            for entry in fresh_entries
        ),
        key=lambda value: ASSUMPTION_CONFIDENCE_ORDER.index(value),
        default=ASSUMPTION_TYPE_HYPOTHESIS,
    )


def evidence_supports_validation(evidence_entries) -> bool:
    """A validated claim needs fresh direct or behavioral evidence."""
    return any(
        not getattr(entry, 'is_stale', False)
        and getattr(entry, 'evidence_status', 'WEAK') == 'VALIDATING'
        for entry in evidence_entries
    )


@dataclass
class Assumption:
    id: str
    venture_id: Optional[int]
    claim: str
    assumption_type: str
    source: str
    tested: bool = False
    test_result: Optional[str] = None
    supporting_evidence: List[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    tested_at: Optional[str] = None

    @property
    def confidence_tier(self):
        try:
            return ASSUMPTION_CONFIDENCE_ORDER.index(self.assumption_type)
        except ValueError:
            return 0

    def to_dict(self):
        return {
            'id': self.id,
            'venture_id': self.venture_id,
            'claim': self.claim,
            'assumption_type': self.assumption_type,
            'confidence_tier': self.confidence_tier,
            'confidence_label': self._confidence_label(),
            'source': self.source,
            'tested': self.tested,
            'test_result': self.test_result,
            'supporting_evidence': self.supporting_evidence,
            'created_at': self.created_at,
            'tested_at': self.tested_at,
        }

    def _confidence_label(self):
        labels = {
            ASSUMPTION_TYPE_HYPOTHESIS: 'Hypothesis — not yet supported by evidence',
            ASSUMPTION_TYPE_USER_BELIEF: 'User Belief ΓÇö no external validation',
            ASSUMPTION_TYPE_AI_RESEARCH: 'AI Research ΓÇö not independently verified',
            ASSUMPTION_TYPE_DESK_RESEARCH: 'Desk Research ΓÇö secondary sources only',
            ASSUMPTION_TYPE_WEAK_SIGNAL: 'Weak Signal ΓÇö limited direct evidence',
            ASSUMPTION_TYPE_PROFESSIONAL_OPINION: 'Professional Opinion ΓÇö expert but not user validation',
            ASSUMPTION_TYPE_PARTIAL_VALIDATION: 'Partial Validation ΓÇö some evidence, not conclusive',
            ASSUMPTION_TYPE_STRONG_VALIDATION: 'Strong Validation ΓÇö multiple corroborating sources',
            ASSUMPTION_TYPE_BEHAVIORAL_EVIDENCE: 'Behavioral Evidence ΓÇö actions speak louder than words',
            ASSUMPTION_TYPE_VERIFIED_FACT: 'Verified Fact ΓÇö independently confirmed',
        }
        return labels.get(self.assumption_type, 'Unknown')


@dataclass
class AssumptionSummary:
    venture_id: Optional[int]
    total: int
    tested: int
    untested: int
    tested_pct: float
    by_type: dict
    pending: List[dict]
    high_risk_untested: List[dict]


class AssumptionTracker:
    """
    Stateless tracker. Works on lists of Assumption dicts (from VentureRecord.assumptions).
    Production: reads/writes VentureRecord.assumptions JSON column.
    """

    def create_assumption(
        self,
        venture_id: Optional[int],
        claim: str,
        assumption_type: str,
        source: str = PROVENANCE_USER,
    ) -> Assumption:
        """
        Create a new assumption with explicit provenance.

        AI_RESEARCH is accepted only for a caller that supplies the durable
        AI_PROVIDER provenance. Template/local generation remains HYPOTHESIS.
        """
        source = str(source or PROVENANCE_LEGACY_UNKNOWN).strip().upper()
        if source not in ASSUMPTION_PROVENANCES:
            source = PROVENANCE_LEGACY_UNKNOWN
        if assumption_type not in ASSUMPTION_TYPES:
            assumption_type = ASSUMPTION_TYPE_HYPOTHESIS
        if (
            assumption_type == ASSUMPTION_TYPE_AI_RESEARCH
            and source != PROVENANCE_AI_PROVIDER
        ):
            assumption_type = ASSUMPTION_TYPE_HYPOTHESIS
            logger.warning(
                "Unproven AI assumption origin downgraded to %s",
                ASSUMPTION_TYPE_HYPOTHESIS,
            )

        assumption_id = f"a_{venture_id or 0}_{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')}"
        return Assumption(
            id=assumption_id,
            venture_id=venture_id,
            claim=claim,
            assumption_type=assumption_type,
            source=source,
        )

    def mark_tested(
        self,
        assumption: Assumption,
        test_result: str,
        evidence_ids: Optional[List[str]] = None,
        new_type: Optional[str] = None,
    ) -> Assumption:
        """
        User explicitly marks assumption as tested.
        Optionally upgrades assumption_type based on evidence.
        """
        assumption.tested = True
        assumption.test_result = test_result
        assumption.tested_at = datetime.utcnow().isoformat()
        if evidence_ids:
            assumption.supporting_evidence = evidence_ids
        if new_type and new_type in ASSUMPTION_CONFIDENCE_ORDER:
            assumption.assumption_type = new_type
        return assumption

    def get_assumption_confidence(self, assumption: Assumption) -> dict:
        return {
            'tier': assumption.confidence_tier,
            'label': assumption._confidence_label(),
            'can_use_externally': assumption.assumption_type not in (
                ASSUMPTION_TYPE_USER_BELIEF,
                ASSUMPTION_TYPE_AI_RESEARCH,
            ),
        }

    def get_pending_validation(self, assumptions: List[dict]) -> List[dict]:
        """Returns list of untested assumptions from a raw dict list."""
        return [a for a in assumptions if not a.get('tested', False)]

    def compute_summary(self, assumptions: List[dict], venture_id=None) -> AssumptionSummary:
        """Compute summary statistics for an assumption list."""
        assumptions = normalize_assumption_list(assumptions)
        total = len(assumptions)
        tested = sum(1 for a in assumptions if a.get('tested', False))
        untested = total - tested
        tested_pct = round(tested / total * 100, 1) if total else 0.0

        by_type = {}
        for a in assumptions:
            t = a.get('assumption_type', 'UNKNOWN')
            by_type[t] = by_type.get(t, 0) + 1

        pending = [a for a in assumptions if not a.get('tested', False)]

        # High-risk: any unsupported/AI/belief assumption that is untested.
        high_risk = [
            a for a in pending
            if a.get('assumption_type') in (
                ASSUMPTION_TYPE_HYPOTHESIS,
                ASSUMPTION_TYPE_USER_BELIEF,
                ASSUMPTION_TYPE_AI_RESEARCH,
            )
        ]

        return AssumptionSummary(
            venture_id=venture_id,
            total=total,
            tested=tested,
            untested=untested,
            tested_pct=tested_pct,
            by_type=by_type,
            pending=[a for a in pending[:10]],
            high_risk_untested=high_risk[:5],
        )

    def update_with_evidence(
        self,
        assumption: Assumption,
        evidence_type: str,
        evidence_strength: str,
        description: str,
    ) -> Assumption:
        """
        Updates assumption confidence based on submitted evidence.
        Maps evidence strength to assumption type upgrade.
        """
        strength_to_type = {
            'BEHAVIORAL': ASSUMPTION_TYPE_BEHAVIORAL_EVIDENCE,
            'DIRECT': ASSUMPTION_TYPE_STRONG_VALIDATION,
            'INDIRECT': ASSUMPTION_TYPE_PARTIAL_VALIDATION,
            'DESK_RESEARCH': ASSUMPTION_TYPE_DESK_RESEARCH,
            # Provider-free "AI research" cannot establish provenance or confidence.
            'AI_RESEARCH': ASSUMPTION_TYPE_HYPOTHESIS,
            'OPINION': ASSUMPTION_TYPE_PROFESSIONAL_OPINION,
            'BELIEF': ASSUMPTION_TYPE_USER_BELIEF,
        }
        new_type = strength_to_type.get(evidence_strength, assumption.assumption_type)

        # Only upgrade, never downgrade
        current_tier = assumption.confidence_tier
        new_tier = ASSUMPTION_CONFIDENCE_ORDER.index(new_type) if new_type in ASSUMPTION_CONFIDENCE_ORDER else 0
        if new_tier > current_tier:
            assumption.assumption_type = new_type

        assumption.supporting_evidence.append(f"{evidence_type}: {description[:100]}")
        return assumption
