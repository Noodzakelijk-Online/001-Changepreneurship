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
import re
import unicodedata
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

_BROAD_AUDIENCE_PHRASES = (
    'everyone',
    'all businesses',
    'iedereen',
    'alle bedrijven',
)

# ── Regulated / high-risk keyword patterns ────────────────────────────────────
# This boolean taxonomy must remain a superset of professional-review rules:
# onboarding must never mark a venture safe when professional review blocks it.
_REGULATED_KEYWORDS = (
    'legal', 'law', 'lawyer', 'lawyers', 'attorney', 'litigation', 'contract',
    'intellectual property', 'employment law', 'paralegal', 'solicitor',
    'barrister', 'court', 'arbitration',
    'health', 'healthcare', 'medical', 'clinical', 'diagnosis', 'treatment',
    'therapy', 'pharma', 'pharmaceutical', 'pharmaceuticals', 'drug', 'drugs',
    'medicine', 'hospital', 'patient', 'mental health', 'wellness', 'nursing',
    'dentist', 'surgeon', 'prescription', 'fda', 'hipaa', 'ce marking',
    'surveillance', 'biometric', 'biometrics', 'gdpr', 'data broker',
    'finance', 'financial', 'bank', 'banks', 'banking', 'investment', 'trading',
    'broker', 'lending', 'credit', 'credit score', 'loan', 'mortgage',
    'insurance', 'cryptocurrency', 'crypto', 'blockchain', 'blockchain token',
    'defi', 'wallet', 'payment', 'payments', 'money transmission', 'fx', 'forex',
    'securities', 'sec filing', 'sec regulation', 'sec compliance',
    'sec reporting', 'sec registration', 'sec enforcement',
    'securities and exchange commission', 'fca', 'mifid', 'aml', 'kyc',
    'regulated financial',
    'employment', 'hr software', 'hiring', 'recruitment', 'payroll', 'patent',
    'trademark', 'copyright', 'licensing', 'ip rights', 'non-compete',
    'non-disclosure',
    'safety critical', 'aerospace', 'aviation', 'automotive', 'self-driving',
    'autonomous vehicle', 'nuclear', 'industrial safety', 'construction safety',
    'fire safety', 'electrical safety', 'weapon', 'weapons', 'defense',
    'military', 'explosive', 'pyrotechnic',
    'child', 'children', 'childcare', 'education children', 'school', 'schools',
    'public school',
    'government', 'public sector', 'council', 'nhs', 'government contract',
    'procurement', 'g-cloud', 'public service', 'public services', 'ministry', 'department',
    'local authority', 'tender',
    'alcohol', 'cannabis', 'cbd', 'gambling', 'food',
    # Supported Dutch onboarding vocabulary and ordinary inflections.
    'zorg', 'gezondheid', 'gezondheidszorg', 'medisch', 'medische', 'farmacie',
    'farmaceutisch', 'farmaceutische', 'geneesmiddel', 'geneesmiddelen',
    'financiën', 'financien', 'financieel', 'financiële', 'financiele',
    'bankieren', 'verzekering', 'verzekeringen', 'juridisch', 'juridische',
    'advocaat', 'advocaten', 'wapen', 'wapens', 'defensie', 'kind', 'kinderen',
    'onderwijs', 'scholen', 'gegevensprivacy', 'gegevensmakelaar',
    'biometrisch', 'biometrische', 'krediet', 'lening', 'leningen', 'voedsel',
    'gokken', 'kansspel', 'kansspelen', 'overheid', 'publieke sector',
)
_TOKEN_PATTERN = re.compile(r'[^\W_]+', re.UNICODE)

_EVIDENCE_CHOICES = {
    'none': False,
    'personalexperience': False,
    'customerconversations': True,
    'validated': True,
}
_RUNWAY_CHOICES = {
    'none': False,
    'underthreemonths': False,
    'threetosixmonths': True,
    'sixplusmonths': True,
}
_TIME_CHOICES = {
    'none': False,
    'underfivehours': False,
    'fivetofifteenhours': True,
    'fifteenplushours': True,
}


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ''


def normalize_tokens(value: Any) -> str:
    normalized = unicodedata.normalize('NFKC', str(value or '')).lower()
    return ' '.join(_TOKEN_PATTERN.findall(normalized))


def _contains_sec_acronym(value: Any) -> bool:
    normalized = unicodedata.normalize('NFKC', str(value or ''))
    return 'SEC' in _TOKEN_PATTERN.findall(normalized)


_IRREGULAR_PLURALS = {
    'child': 'children',
    'diagnosis': 'diagnoses',
}


def _normalized_phrase_variants(value: Any) -> tuple[str, ...]:
    """Return exact-token variants for a phrase's common English plural."""
    normalized = normalize_tokens(value)
    if not normalized:
        return ()
    words = normalized.split()
    last = words[-1]
    plural = _IRREGULAR_PLURALS.get(last)
    if plural is None and not last.endswith('s'):
        if len(last) > 1 and last.endswith('y') and last[-2] not in 'aeiou':
            plural = f'{last[:-1]}ies'
        elif last.endswith(('x', 'z', 'ch', 'sh')):
            plural = f'{last}es'
        else:
            plural = f'{last}s'
    if not plural or plural == last:
        return (normalized,)
    return (normalized, ' '.join([*words[:-1], plural]))


_REGULATED_PHRASES = tuple(
    variant
    for keyword in _REGULATED_KEYWORDS
    for variant in _normalized_phrase_variants(keyword)
)


def normalized_token_text(value: Any) -> str:
    """Return one token-normalized string padded for phrase-boundary checks."""
    return f' {normalize_tokens(value)} '


def normalized_text_contains_phrase(
    normalized_text: str,
    phrase: Any,
) -> bool:
    """Match a phrase in an already-normalized and boundary-padded string."""
    normalized_phrase = normalize_tokens(phrase)
    return bool(normalized_phrase) and f' {normalized_phrase} ' in normalized_text


def normalized_text_contains_regulated_phrase(
    normalized_text: str,
    phrase: Any,
) -> bool:
    """Match one regulated phrase including its controlled plural variant."""
    return any(
        normalized_text_contains_phrase(normalized_text, variant)
        for variant in _normalized_phrase_variants(phrase)
    )


def contains_normalized_phrase(
    value: Any,
    phrase: Any,
) -> bool:
    """Match a normalized phrase on token boundaries."""
    return normalized_text_contains_phrase(
        normalized_token_text(value),
        phrase,
    )


def contains_regulated_phrase(value: Any) -> bool:
    """Match the canonical regulated-domain phrases on normalized tokens."""
    normalized_text = normalized_token_text(value)
    return _contains_sec_acronym(value) or any(
        normalized_text_contains_phrase(normalized_text, phrase)
        for phrase in _REGULATED_PHRASES
    )


def _has_problem_statement(value: Any) -> bool:
    return len(_text(value)) >= 20


def _has_specific_audience(value: Any) -> bool:
    audience = _text(value)
    if len(audience) < 15:
        return False
    normalized_audience = normalized_token_text(audience)
    return not any(
        normalized_text_contains_phrase(normalized_audience, phrase)
        for phrase in _BROAD_AUDIENCE_PHRASES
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
            logger.error(
                '[FirstSnapshotService] compute failed error_type=%s',
                type(exc).__name__,
            )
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
                'ai_execution_plan': 'AI will draft your starter Step 0 & Phase 1 intake brief once you retry.',
                'founder_direction_needed': 'Confirm your top-level problem focus and acceptable weekly commitment.',
            }

    # ------------------------------------------------------------------
    def _compute(self, starting_point: str, answers: Dict[str, Any]) -> Dict[str, Any]:
        runway = _text(answers.get('q_runway')).lower()
        time_pw = _text(answers.get('q_time')).lower()
        evidence = _text(answers.get('q_evidence')).lower()
        problem = _text(answers.get('q_problem'))
        who = _text(answers.get('q_who'))
        fear = _text(answers.get('q_fear'))
        regulatory = _text(answers.get('q_regulatory')).lower()

        # ── Signals ──────────────────────────────────────────────────────
        has_runway = _RUNWAY_CHOICES.get(runway)
        if has_runway is None:
            has_runway = bool(runway) and not any(
                word in runway
                for word in ['0', 'none', 'nothing', 'zero', 'no money', 'broke']
            )
        has_time = _TIME_CHOICES.get(time_pw)
        if has_time is None:
            has_time = bool(time_pw) and not any(
                word in time_pw
                for word in ['0', 'no time', 'none', 'not available']
            )
        has_evidence = _EVIDENCE_CHOICES.get(evidence)
        if has_evidence is None:
            has_evidence = not (
                any(word in evidence for word in ['none', 'no proof', 'zero', 'nothing'])
                or len(evidence) < 10
            )
        has_problem = _has_problem_statement(problem)
        has_who = _has_specific_audience(who)
        no_problem = not has_problem

        # ── Regulated / high-risk classification ─────────────────────────
        combined_text = ' '.join([problem, who, regulatory, fear])
        is_regulated = (
            starting_point == 'regulated_high_risk'
            or regulatory in {'yes', 'unsure'}
            or contains_regulated_phrase(combined_text)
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
        if evidence == 'validated' or (
            evidence not in _EVIDENCE_CHOICES
            and has_evidence
            and len(evidence) > 50
        ):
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
            evidence in _EVIDENCE_CHOICES or len(evidence) > 20,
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

        # ── AI execution plan vs. founder top-level direction ─────────────
        if is_regulated:
            ai_execution_plan = (
                'AI prepares your domain compliance checklist, privacy/regulatory review brief, '
                'and compliant customer discovery script before any build steps run.'
            )
            founder_direction_needed = (
                'Confirm at top level whether you want to enter this regulated market and '
                'approve the compliance scope before outreach.'
            )
        elif not has_evidence:
            ai_execution_plan = (
                'AI drafts 5 tailored customer interview scripts, a pain-validation survey, and '
                'synthesizes buyer responses into your venture brief.'
            )
            founder_direction_needed = (
                'Choose the specific buyer segment and real-world pain AI should validate first.'
            )
        elif not has_runway:
            ai_execution_plan = (
                'AI models a zero-code pre-sell path and configures a strict zero-waste burn cap '
                'across your operating plan.'
            )
            founder_direction_needed = (
                'Set your personal weekly hour ceiling and cash boundary so execution protects your runway.'
            )
        elif starting_point == 'side_hustle':
            ai_execution_plan = (
                'AI drafts positioning copy, pricing tiers, and a weekly side-hustle outreach '
                'cadence built from your existing proof.'
            )
            founder_direction_needed = (
                'Approve your preferred pricing posture and primary acquisition channel.'
            )
        else:
            ai_execution_plan = (
                'AI populates your Step 0–4 knowledge graph and drafts your starter venture '
                'brief, buyer map, and economics baseline.'
            )
            founder_direction_needed = (
                'Set top-level direction: confirm the venture model and customer promise that '
                'fit your long-term goals.'
            )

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
            'ai_execution_plan':    ai_execution_plan,
            'founder_direction_needed': founder_direction_needed,
            # Legacy aliases for backward compat
            'biggest_risk':         main_risk,
            'next_step':            recommended_next_step,
            'do_not_do_yet':        what_not_do,
            'has_evidence':         has_evidence,
        }
