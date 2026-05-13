"""
FirstSnapshotService — P5-2
============================
Deterministic classification and snapshot for the first 15-minute CEO intake.

Computes:
  - founder_readiness signal (HIGH / MEDIUM / LOW)
  - idea_clarity signal (CLEAR / ROUGH / NONE)
  - evidence_signal (EXISTS / WEAK / NONE)
  - initial_phase_route (1-7)
  - confidence (HIGH / MEDIUM / LOW) + reason
  - main_risk (text)
  - recommended_next_step (text)
  - what_not_do_yet (list of texts)
  - is_regulated (bool)
  - regulatory_caution (text or None)

All logic is deterministic rule-based — AI may later explain it, not decide it.
"""
import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# ── Starting point → recommended starting phase ───────────────────────────────
_STARTING_POINT_PHASE = {
    'vague_idea':           1,
    'no_idea':              1,
    'impact':               1,
    'returning':            1,
    'restart_after_failure': 1,
    'clear_idea':           2,
    'side_hustle':          3,
    'team_venture':         2,
    'regulated_high_risk':  1,
}

# ── Regulated / high-risk keyword patterns ────────────────────────────────────
_REGULATED_KEYWORDS = (
    'health', 'medical', 'pharma', 'drug', 'finance', 'financial', 'bank',
    'insurance', 'legal', 'law', 'crypto', 'blockchain', 'weapon', 'defense',
    'nuclear', 'alcohol', 'cannabis', 'cbd', 'gambling', 'child', 'childcare',
    'education children', 'school', 'surveillance', 'biometric', 'gdpr',
    'data broker', 'credit score', 'lending', 'fda', 'hipaa', 'sec',
)


class FirstSnapshotService:
    """
    Compute the enhanced first-session snapshot from intake answers.
    Single public method: compute(starting_point, answers) → dict.
    """

    def compute(self, starting_point: str, answers: Dict[str, Any]) -> Dict[str, Any]:
        """
        Build the full first snapshot from raw intake data.
        Always returns a dict — never raises.
        """
        try:
            return self._compute(starting_point, answers)
        except Exception as exc:
            logger.exception('[FirstSnapshotService] compute failed: %s', exc)
            return {
                'stage': 'Unknown Stage',
                'founder_readiness': 'LOW',
                'idea_clarity': 'NONE',
                'evidence_signal': 'NONE',
                'initial_phase_route': 1,
                'confidence': 'LOW',
                'confidence_reason': 'Computation failed — defaulting to safest path.',
                'main_risk': 'Unable to assess risk — please retry.',
                'recommended_next_step': 'Start at Phase 1: Self Discovery.',
                'what_not_do_yet': [],
                'all_risks': [],
                'is_regulated': False,
                'regulatory_caution': None,
            }

    # ------------------------------------------------------------------
    def _compute(self, starting_point: str, answers: Dict[str, Any]) -> Dict[str, Any]:
        runway     = (answers.get('q_runway', '')     or '').lower()
        time_pw    = (answers.get('q_time', '')       or '').lower()
        evidence   = (answers.get('q_evidence', '')   or '').lower()
        problem    = (answers.get('q_problem', '')    or '')
        who        = (answers.get('q_who', '')        or '')
        fear       = (answers.get('q_fear', '')       or '').lower()
        regulatory = (answers.get('q_regulatory', '') or '').lower()

        # ── Signals ──────────────────────────────────────────────────────
        low_runway = any(w in runway for w in ['0', 'none', 'nothing', 'zero', 'no money', 'broke'])
        low_time   = any(w in time_pw for w in ['0', 'no time', 'none', 'not available'])
        no_evidence = any(w in evidence for w in ['none', 'no proof', 'zero', 'nothing']) or len(evidence) < 10
        no_problem  = len(problem.strip()) < 20
        broad_who   = len(who.strip()) < 15 or 'everyone' in who.lower()

        has_runway   = not low_runway
        has_time     = not low_time
        has_evidence = not no_evidence
        has_problem  = not no_problem
        has_who      = not broad_who

        # ── Regulated / high-risk classification ─────────────────────────
        combined_text = ' '.join([problem, who, regulatory, fear]).lower()
        is_regulated = (
            starting_point == 'regulated_high_risk'
            or any(kw in combined_text for kw in _REGULATED_KEYWORDS)
        )

        regulatory_caution: Optional[str] = None
        if is_regulated:
            regulatory_caution = (
                'Your venture appears to operate in a regulated or high-risk domain. '
                'Legal, compliance, and safety review must happen before any external communication, '
                'fundraising, or product development. '
                'Do not launch publicly without appropriate professional advice.'
            )

        # ── Founder-readiness signal ──────────────────────────────────────
        readiness_score = sum([has_runway, has_time, has_problem, has_who])
        if readiness_score >= 3:
            founder_readiness = 'HIGH'
        elif readiness_score >= 2:
            founder_readiness = 'MEDIUM'
        else:
            founder_readiness = 'LOW'

        # ── Idea clarity signal ───────────────────────────────────────────
        if starting_point in ('clear_idea', 'side_hustle') and has_problem and has_who:
            idea_clarity = 'CLEAR'
        elif starting_point == 'no_idea' or (no_problem and not has_who):
            idea_clarity = 'NONE'
        else:
            idea_clarity = 'ROUGH'

        # ── Evidence signal ───────────────────────────────────────────────
        if has_evidence and len(evidence) > 50:
            evidence_signal = 'EXISTS'
        elif has_evidence:
            evidence_signal = 'WEAK'
        else:
            evidence_signal = 'NONE'

        # ── Stage ─────────────────────────────────────────────────────────
        if starting_point == 'side_hustle':
            stage = 'Early Traction Stage'
        elif starting_point == 'regulated_high_risk':
            stage = 'High-Risk / Regulated Stage'
        elif starting_point == 'team_venture':
            stage = 'Team Venture Stage'
        elif starting_point == 'restart_after_failure':
            stage = 'Restart Stage (prior experience)'
        elif starting_point == 'clear_idea' and has_evidence:
            stage = 'Concept Validation Stage'
        elif starting_point == 'no_idea':
            stage = 'Idea Discovery Stage'
        else:
            stage = 'Rough Idea Stage'

        # ── Risks ─────────────────────────────────────────────────────────
        risks: List[str] = []
        if is_regulated:
            risks.append('Regulated domain — legal/compliance review required before any public action')
        if not has_runway:
            risks.append('Financial runway is limited — avoid spending before first validation')
        if not has_time:
            risks.append('Time availability is very limited — set a minimum weekly commitment')
        if not has_evidence:
            risks.append('No market evidence yet — building before validation is the #1 cause of failure')
        if not has_problem:
            risks.append('Problem is not clearly defined — first step is problem articulation')
        if not has_who:
            risks.append('Target user is too broad — "everyone" is not a customer segment')
        if starting_point == 'returning':
            risks.append('Previous failure risk — ensure root cause analysis before restarting')

        main_risk = risks[0] if risks else 'Complete Phase 1 to identify specific readiness gaps'

        # ── Initial phase route ───────────────────────────────────────────
        initial_phase_route = _STARTING_POINT_PHASE.get(starting_point, 1)
        if is_regulated:
            initial_phase_route = 1  # always start from beginning for regulated

        # ── Confidence ────────────────────────────────────────────────────
        data_quality = sum([
            len(problem) > 30,
            len(who) > 20,
            len(evidence) > 20,
            bool(runway),
            bool(time_pw),
        ])
        if data_quality >= 4:
            confidence = 'HIGH'
            confidence_reason = 'All key signals present — snapshot is reliable.'
        elif data_quality >= 2:
            confidence = 'MEDIUM'
            confidence_reason = 'Some answers are sparse — snapshot direction is correct but may need update.'
        else:
            confidence = 'LOW'
            confidence_reason = 'Minimal answers provided — snapshot is directional only. Complete Phase 1 for clarity.'

        # ── Recommended next step ─────────────────────────────────────────
        if is_regulated:
            recommended_next_step = (
                'Before anything else: get legal and compliance guidance for your specific domain. '
                'Then begin Phase 1: Self Discovery.'
            )
        elif starting_point == 'side_hustle':
            recommended_next_step = 'Complete Phase 3: Market Research to validate what\'s working and why'
        elif starting_point == 'no_idea':
            recommended_next_step = 'Complete Phase 1: Self Discovery to find which type of venture fits you'
        elif not has_evidence:
            recommended_next_step = (
                'Before building anything: talk to 5 potential customers about the problem '
                '(Phase 3 validation interview)'
            )
        elif starting_point in ('team_venture',):
            recommended_next_step = 'Map team roles in Phase 1 before moving to Phase 2 concept definition'
        else:
            recommended_next_step = (
                'Complete Phase 1: Self Discovery to understand your founder readiness '
                'and get a personalised route'
            )

        # ── Do not do yet ─────────────────────────────────────────────────
        what_not_do: List[str] = []
        if is_regulated:
            what_not_do.append('Do not launch, fundraise, or build any product without legal/compliance review')
        if not has_runway:
            what_not_do.append('Do not quit your job or take on debt before validating demand')
        if not has_evidence:
            what_not_do.append('Do not build a product yet — validate the problem first')
        what_not_do.append('Do not spend money on branding, legal, or tech before Phase 3 is complete')
        what_not_do = what_not_do[:3]

        return {
            'stage':                stage,
            'founder_readiness':    founder_readiness,
            'idea_clarity':         idea_clarity,
            'evidence_signal':      evidence_signal,
            'initial_phase_route':  initial_phase_route,
            'confidence':           confidence,
            'confidence_reason':    confidence_reason,
            'main_risk':            main_risk,
            'recommended_next_step': recommended_next_step,
            'what_not_do_yet':      what_not_do,
            'all_risks':            risks,
            'is_regulated':         is_regulated,
            'regulatory_caution':   regulatory_caution,
            # Legacy aliases for backward compat
            'biggest_risk':         main_risk,
            'next_step':            recommended_next_step,
            'do_not_do_yet':        what_not_do,
            'has_evidence':         has_evidence,
        }
