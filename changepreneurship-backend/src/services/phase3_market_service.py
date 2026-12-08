"""
Phase 3 Market Research Service ΓÇö Sprint 9
==========================================
CEO Section 3.3 Phase 3: "Does the world care?"

Responsibilities:
- Evaluate evidence quality (strength hierarchy from VentureRecord)
- Generate Market Validity Report (MVR)
- Generate interview/outreach scripts
- Build competitor map
- Test assumptions from Phase 2 CVC
- Recommend proceed / revise / pivot / stop

Evidence strength (from venture_record.py, CEO Section 2.5):
  BELIEF < OPINION < DESK_RESEARCH < AI_RESEARCH < INDIRECT < DIRECT < BEHAVIORAL
  (0)      (1)       (2)             (3)            (4)        (5)      (6)
"""
import logging
from datetime import datetime
from typing import Optional

from src.models.venture_record import (
    VentureRecord,
    VENTURE_STATUS_VALIDATED,
    EVIDENCE_STRENGTH_ORDER, EVIDENCE_TYPE_CHOICES,
)

logger = logging.getLogger(__name__)

# ΓöÇΓöÇ Evidence threshold for each recommendation ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ
# CEO: minimum DIRECT or BEHAVIORAL evidence to proceed safely
MIN_PROCEED_SCORE      = 30   # out of 100
MIN_CONFIDENT_SCORE    = 55
STRONG_EVIDENCE_SCORE  = 75

# Minimum number of distinct evidence items to generate a full MVR
MIN_EVIDENCE_FOR_REPORT = 2

# ΓöÇΓöÇ Competitors ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ
MAX_COMPETITORS = 10


def _is_stale_evidence(item) -> bool:
    """Return canonical freshness for model instances and serialized evidence."""
    if isinstance(item, dict):
        return bool(
            item.get('is_stale')
            or item.get('stale')
            or item.get('evidence_status') == 'STALE'
        )

    is_stale = getattr(item, 'is_stale', False)
    return is_stale if isinstance(is_stale, bool) else False


def _fresh_evidence(evidence_items: list) -> list:
    return [item for item in evidence_items if not _is_stale_evidence(item)]


class Phase3MarketService:
    """Core Phase 3 logic ΓÇö stateless, all data via arguments."""

    # ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ
    # 1. Evidence scoring
    # ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

    def score_evidence(self, evidence_items: list) -> dict:
        """
        Returns {score: 0ΓÇô100, breakdown, recommendation, evidence_count}.
        Score is weighted: higher-strength items count more.
        CEO: BEHAVIORAL > DIRECT > INDIRECT (must be the dominant type).
        """
        fresh_evidence_items = _fresh_evidence(evidence_items)
        if not fresh_evidence_items:
            return {
                'score': 0,
                'recommendation': 'NO_EVIDENCE',
                'breakdown': {},
                'evidence_count': 0,
                'has_behavioral': False,
                'has_direct': False,
            }

        breakdown: dict[str, int] = {s: 0 for s in EVIDENCE_STRENGTH_ORDER}
        total_weight = 0
        max_possible = len(fresh_evidence_items) * 6  # max strength index = 6 (BEHAVIORAL)

        for item in fresh_evidence_items:
            strength = item.get('strength') if isinstance(item, dict) else item.strength
            idx = EVIDENCE_STRENGTH_ORDER.index(strength) if strength in EVIDENCE_STRENGTH_ORDER else 0
            breakdown[strength] = breakdown.get(strength, 0) + 1
            total_weight += idx

        raw_score = int((total_weight / max_possible) * 100) if max_possible else 0

        # Boost for BEHAVIORAL evidence (strongest CEO signal)
        behavioral_count = breakdown.get('BEHAVIORAL', 0)
        direct_count = breakdown.get('DIRECT', 0)
        if behavioral_count >= 2:
            raw_score = min(100, raw_score + 15)
        elif direct_count >= 3:
            raw_score = min(100, raw_score + 8)

        # Penalty for evidence that's all BELIEF / OPINION
        belief_count = breakdown.get('BELIEF', 0) + breakdown.get('OPINION', 0)
        if belief_count == len(fresh_evidence_items):
            raw_score = min(raw_score, 15)

        # Recommendation
        if raw_score >= STRONG_EVIDENCE_SCORE:
            recommendation = 'PROCEED'
        elif raw_score >= MIN_CONFIDENT_SCORE:
            recommendation = 'PROCEED_WITH_CAUTION'
        elif raw_score >= MIN_PROCEED_SCORE:
            recommendation = 'MORE_VALIDATION_NEEDED'
        else:
            recommendation = 'INSUFFICIENT_EVIDENCE'

        return {
            'score': raw_score,
            'recommendation': recommendation,
            'breakdown': breakdown,
            'evidence_count': len(fresh_evidence_items),
            'has_behavioral': behavioral_count > 0,
            'has_direct': direct_count > 0,
        }

    # ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ
    # 2. Assumption testing
    # ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

    def evaluate_assumptions(self, assumptions: list, evidence_items: list) -> dict:
        """
        For each assumption from Phase 2 CVC, determine if it's:
          CONFIRMED / REJECTED / PARTIALLY / UNTESTED
        based on the submitted evidence items.
        """
        fresh_evidence_items = _fresh_evidence(evidence_items)
        results = []
        evidence_descriptions = [
            (e.get('description', '') if isinstance(e, dict) else e.description).lower()
            for e in fresh_evidence_items
        ]

        for assumption in assumptions:
            # Handle both plain strings and dicts with 'text' or 'assumption' keys
            if isinstance(assumption, str):
                text = assumption.lower()
                tested = False
                test_result = None
            else:
                text = (
                    assumption.get('claim')
                    or assumption.get('text')
                    or assumption.get('assumption')
                    or ''
                ).lower()
                tested = assumption.get('tested', False)
                test_result = assumption.get('test_result')

            if not text:
                continue

            # Simple keyword match ΓÇö a proper NLP approach would be ideal
            # but for MVP this is sufficient
            matched_evidence = [d for d in evidence_descriptions if any(
                word in d for word in text.split() if len(word) > 4
            )]

            if tested:
                outcome = test_result or 'PARTIALLY'
            elif matched_evidence:
                outcome = 'PARTIALLY'
            else:
                outcome = 'UNTESTED'

            results.append({
                'assumption': text,
                'status': outcome,
                'evidence_count': len(matched_evidence),
            })

        confirmed = sum(1 for r in results if r['status'] == 'CONFIRMED')
        rejected  = sum(1 for r in results if r['status'] == 'REJECTED')
        untested  = sum(1 for r in results if r['status'] == 'UNTESTED')

        return {
            'results': results,
            'confirmed': confirmed,
            'rejected': rejected,
            'untested': untested,
            'total': len(results),
        }

    # ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ
    # 3. Market Validity Report (MVR) generation
    # ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

    def generate_market_validity_report(
        self,
        venture_record: VentureRecord,
        evidence_items: list,
        competitors: list,
        market_data: dict,
    ) -> dict:
        """
        CEO Section 3.3: "At the end of Phase 3, the user receives a Market Validity Report."

        market_data keys expected:
          - target_segment: str
          - pain_intensity: UNKNOWN | LOW | MEDIUM | HIGH | CRITICAL
          - willingness_to_pay: bool
          - estimated_price_range: str (optional)
          - market_timing: str (optional)
          - market_size_note: str (optional)
        """
        evidence_score = self.score_evidence(evidence_items)
        assumption_eval = self.evaluate_assumptions(
            venture_record.assumptions or [], evidence_items
        )

        pain = market_data.get('pain_intensity', 'MEDIUM')
        wtp  = market_data.get('willingness_to_pay', False)

        # Overall market validity — 50% actual evidence quality + 50% market signals
        evidence_weight = evidence_score['score'] * 0.50
        market_signals = [
            evidence_score['has_direct'] or evidence_score['has_behavioral'],
            pain in ('HIGH', 'CRITICAL'),
            bool(wtp),
            len(competitors) > 0,
        ]
        if assumption_eval['total'] > 0:
            market_signals.append(
                assumption_eval['rejected'] < assumption_eval['total'] * 0.5
            )
        market_weight = int(sum(market_signals) / len(market_signals) * 50)
        validity_score = int(evidence_weight + market_weight)

        # Final recommendation
        if validity_score >= 70:
            final_rec = 'PROCEED_TO_PHASE4'
        elif validity_score >= 45:
            final_rec = 'MORE_VALIDATION_NEEDED'
        elif validity_score >= 25:
            final_rec = 'REVISE_IDEA'
        else:
            final_rec = 'PIVOT_OR_STOP'

        # Gaps ΓÇö what the user still needs to fill
        gaps = []
        if evidence_score['evidence_count'] < 3:
            gaps.append('More evidence needed ΓÇö target at least 3 distinct sources')
        if not evidence_score['has_direct']:
            gaps.append('No direct evidence yet ΓÇö speak to real potential customers/beneficiaries')
        if pain not in ('HIGH', 'CRITICAL'):
            gaps.append('Pain intensity is low ΓÇö the problem may not be urgent enough')
        if not wtp and venture_record.venture_type == 'FORPROFIT':
            gaps.append('Willingness to pay not confirmed ΓÇö test pricing assumptions')
        if assumption_eval['untested'] > 0:
            gaps.append(f"{assumption_eval['untested']} assumption(s) still untested")

        return {
            'generated_at': datetime.utcnow().isoformat(),
            'venture_id': venture_record.id,
            'evidence_score': evidence_score,
            'assumption_evaluation': assumption_eval,
            'competitor_count': len(competitors),
            'market_data': market_data,
            'validity_score': validity_score,
            'final_recommendation': final_rec,
            'validation_gaps': gaps,
            'pain_assessment': pain,
            'willingness_to_pay': wtp,
            'ready_for_business_pillars': final_rec == 'PROCEED_TO_PHASE4',
        }

    # ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ
    # 4. Interview script generation
    # ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

    def generate_interview_script(self, venture: VentureRecord) -> dict:
        """
        CEO: "The platform may prepare outreach messages, interview scripts,
        research plans, survey questions, and evidence templates."
        """
        problem = venture.problem_statement or 'your problem area'
        target  = venture.target_user_hypothesis or 'potential users'
        vp      = venture.value_proposition or 'your solution'

        return {
            'intro': (
                f"Hi [Name], I'm exploring an idea around {problem}. "
                f"I'd love 15 minutes to understand how you currently deal with this. "
                f"Not selling anything ΓÇö purely looking to learn."
            ),
            'questions': [
                f"Tell me about the last time you experienced {problem}.",
                "How did you handle it? What did you try?",
                "What was most frustrating about that experience?",
                "What does a good solution look like to you?",
                f"If {vp} existed, what would make you trust it enough to use it?",
                "What would you expect to pay for a solution like that, per month?",
                "Who else in your organisation/network deals with this?",
                "Is there anything I haven't asked that I should understand?",
            ],
            'closing': (
                "Thank you ΓÇö this is extremely helpful. May I follow up if I have more questions? "
                "I'll share what I build if it ever comes to life."
            ),
            'target_profile': target,
            'note': (
                "Aim for 5ΓÇô10 conversations before drawing conclusions. "
                "Look for patterns, not just individual opinions. "
                "CEO rule: curiosity Γëá demand. Payment or repeat behaviour = demand."
            ),
        }

    # ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ
    # 5. Validate competitor submission
    # ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

    def validate_competitor(self, data: dict) -> tuple[bool, str]:
        name = (data.get('name') or '').strip()
        if not name:
            return False, 'Competitor name is required'
        if len(name) > 200:
            return False, 'Name too long'
        return True, ''
