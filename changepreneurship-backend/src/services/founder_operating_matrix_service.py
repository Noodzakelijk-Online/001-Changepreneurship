"""
FounderOperatingMatrixService — P7-1
======================================
Computes the Founder Operating Matrix overlay from available signals:
  - OnboardingSnapshot (starting_point, runway, time, answers)
  - UserTypeDetectionService result (user_type on User model)
  - EvidenceLedgerEntry count/strength (overconfidence detection)
  - FounderReadinessProfile Phase 1 scores

All logic is deterministic rule-based — AI may later explain it, not decide it.

Public API:
  compute(user_id) → dict (full matrix)
  guidance_modifiers(user_id) → dict (routing / safety / support modifiers only)
"""
import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Overlay catalogue
# ---------------------------------------------------------------------------
OVERLAY_DEFINITIONS: Dict[str, Dict[str, Any]] = {
    'first_time_founder': {
        'label': 'First-Time Founder',
        'support_style': 'foundational',
        'description': 'No prior venture experience. Needs structured guidance on basics.',
        'routing_modifier': None,
        'safety_modifier': None,
        'benchmark_cohort_hint': 'first_time',
    },
    'side_hustle_founder': {
        'label': 'Side-Hustle Founder',
        'support_style': 'lean_progress',
        'description': 'Has primary employment. Limited time; needs efficient, actionable steps.',
        'routing_modifier': 'prioritise_low_time_actions',
        'safety_modifier': 'check_employment_constraints',
        'benchmark_cohort_hint': 'side_hustle',
    },
    'failed_restart_founder': {
        'label': 'Failed/Restart Founder',
        'support_style': 'reflection_first',
        'description': 'Previous venture ended. Skip basic discovery; focus on what changed.',
        'routing_modifier': 'skip_basic_discovery',
        'safety_modifier': 'check_financial_recovery',
        'benchmark_cohort_hint': 'restart',
    },
    'nontechnical_founder': {
        'label': 'Non-Technical Founder',
        'support_style': 'no_code_first',
        'description': 'No coding/tech skills for a tech product. Avoid premature paid development.',
        'routing_modifier': 'avoid_premature_paid_development',
        'safety_modifier': 'recommend_no_code_manual_validation',
        'benchmark_cohort_hint': 'nontechnical',
    },
    'low_resource_founder': {
        'label': 'Low-Resource Founder',
        'support_style': 'zero_cost_first',
        'description': 'Limited capital or runway. Route to low/no-cost actions and add spend gates.',
        'routing_modifier': 'low_no_cost_route',
        'safety_modifier': 'spend_gate_required',
        'benchmark_cohort_hint': 'bootstrap',
    },
    'overconfident_under_validated': {
        'label': 'Overconfident / Under-Validated',
        'support_style': 'evidence_first',
        'description': 'High confidence with little supporting evidence. Stricter evidence reminders.',
        'routing_modifier': None,
        'safety_modifier': 'strict_evidence_reminders',
        'benchmark_cohort_hint': 'early_stage',
    },
    'corporate_transition_founder': {
        'label': 'Corporate-Transition Founder',
        'support_style': 'derisking_first',
        'description': 'Leaving or recently left corporate employment. Financial and legal runway critical.',
        'routing_modifier': 'check_non_compete_legal',
        'safety_modifier': 'check_financial_transition',
        'benchmark_cohort_hint': 'corporate_transition',
    },
    'returning_founder': {
        'label': 'Returning Founder',
        'support_style': 'reorientation',
        'description': 'Returning after a pause. Re-assess what changed in the market and with the founder.',
        'routing_modifier': 'reorientation_review',
        'safety_modifier': None,
        'benchmark_cohort_hint': 'returning',
    },
    'regulated_sector_founder': {
        'label': 'Regulated-Sector Founder',
        'support_style': 'compliance_aware',
        'description': 'Operating in a regulated domain. Professional review guidance triggered.',
        'routing_modifier': 'professional_review_required',
        'safety_modifier': 'compliance_check_required',
        'benchmark_cohort_hint': 'regulated',
    },
    'unknown_hybrid': {
        'label': 'Unknown / Hybrid',
        'support_style': 'standard',
        'description': 'Insufficient signal to classify confidently.',
        'routing_modifier': None,
        'safety_modifier': None,
        'benchmark_cohort_hint': 'general',
    },
}

# ---------------------------------------------------------------------------
# Signal keyword banks
# ---------------------------------------------------------------------------
_NONTECHNICAL_SIGNALS = [
    'no coding', 'not technical', 'non-technical', 'nontechnical',
    'no tech skills', 'cannot code', "can't code", 'no programming',
    'not a developer', 'not a coder', 'no developer',
]
_LOW_RESOURCE_SIGNALS = [
    '0 months', 'no runway', 'no savings', 'broke', 'no money', 'zero runway',
    'very little money', 'limited budget', 'minimal capital', 'no capital',
    'bootstrap only', 'no investment',
]
_REGULATED_KEYWORDS = (
    'health', 'medical', 'pharma', 'drug', 'finance', 'financial', 'bank',
    'insurance', 'legal', 'law', 'crypto', 'blockchain', 'weapon', 'defense',
    'nuclear', 'alcohol', 'cannabis', 'cbd', 'gambling', 'child', 'childcare',
    'school', 'surveillance', 'biometric', 'gdpr', 'data broker',
    'credit score', 'lending', 'fda', 'hipaa', 'sec',
)
_OVERCONFIDENT_SCORE_THRESHOLD = 70   # self-reported Phase 1 score ≥ 70
_OVERCONFIDENT_EVIDENCE_MAX    = 1    # but evidence count ≤ this


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------
class FounderOperatingMatrixService:
    """
    Compute the Founder Operating Matrix for a given user.
    Uses available DB records; never raises — falls back to unknown/hybrid.
    """

    def compute(self, user_id: int) -> Dict[str, Any]:
        """Full matrix computation."""
        try:
            return self._compute(user_id)
        except Exception as exc:
            logger.exception('[FounderOperatingMatrixService] compute failed: %s', exc)
            return self._fallback(user_id)

    def guidance_modifiers(self, user_id: int) -> Dict[str, Any]:
        """
        Lightweight variant — returns only the modifier fields for use by
        VentureGuidanceService without the full matrix.
        """
        matrix = self.compute(user_id)
        return {
            'routing_modifiers': matrix.get('routing_modifiers', []),
            'safety_modifiers':  matrix.get('safety_modifiers', []),
            'support_style':     matrix.get('support_style', 'standard'),
            'primary_overlay':   matrix.get('primary_overlay'),
            'computation_warnings': matrix.get('computation_warnings', []),
        }

    # ------------------------------------------------------------------
    # Core computation
    # ------------------------------------------------------------------
    def _compute(self, user_id: int) -> Dict[str, Any]:
        # 1. Gather signals from DB
        intake_data   = self._get_intake(user_id)
        user_type     = self._get_user_type(user_id)
        evidence_info = self._get_evidence_info(user_id)
        phase1_scores = self._get_phase1_scores(user_id)
        phase1_matrix = self._get_phase1_matrix(user_id)
        is_regulated  = self._check_regulated(intake_data)
        computation_warnings: List[Dict[str, str]] = []
        computation_warnings.extend(intake_data.get('computation_warnings', []))
        computation_warnings.extend(evidence_info.get('computation_warnings', []))
        computation_warnings.extend(phase1_scores.get('computation_warnings', []))
        computation_warnings.extend(phase1_matrix.get('computation_warnings', []))

        starting_point = intake_data.get('starting_point', '')
        raw_intake     = intake_data.get('raw_intake', {}) or {}

        # Combine free-text signals
        all_text = ' '.join([
            str(raw_intake.get('q_problem', '')),
            str(raw_intake.get('q_who', '')),
            str(raw_intake.get('q_fear', '')),
            str(raw_intake.get('q_regulatory', '')),
            str(raw_intake.get('q_evidence', '')),
            str(raw_intake.get('q_runway', '')),
            str(intake_data.get('existing_evidence', '')),
            user_type or '',
        ]).lower()

        overlays: List[str] = []
        evidence_used: List[str] = []

        # ── Detect each overlay ───────────────────────────────────────
        # 1. Side-hustle
        if starting_point == 'side_hustle' or user_type == 'SIDE_HUSTLER':
            overlays.append('side_hustle_founder')
            evidence_used.append('starting_point=side_hustle or user_type=SIDE_HUSTLER')

        # 2. Failed/restart
        if starting_point in ('restart_after_failure',) or user_type == 'FAILED_FOUNDER':
            overlays.append('failed_restart_founder')
            evidence_used.append('starting_point=restart_after_failure or user_type=FAILED_FOUNDER')

        # 3. Non-technical
        if any(sig in all_text for sig in _NONTECHNICAL_SIGNALS):
            overlays.append('nontechnical_founder')
            evidence_used.append('nontechnical keyword in intake')

        # 4. Low-resource
        runway_text = str(raw_intake.get('q_runway', '') or intake_data.get('runway_months', '')).lower()
        if (any(sig in runway_text for sig in _LOW_RESOURCE_SIGNALS) or
                evidence_info.get('runway_flag') is True):
            overlays.append('low_resource_founder')
            evidence_used.append('low runway signal in intake')

        # 5. Overconfident/under-validated
        p1_avg = phase1_scores.get('average_score')
        ev_count = evidence_info.get('total_count')
        if (p1_avg is not None and
                ev_count is not None and
                p1_avg >= _OVERCONFIDENT_SCORE_THRESHOLD and
                ev_count <= _OVERCONFIDENT_EVIDENCE_MAX):
            overlays.append('overconfident_under_validated')
            evidence_used.append(
                f'phase1_avg={p1_avg:.0f} with evidence_count={ev_count}'
            )

        # 6. Corporate transition
        if user_type == 'CAREER_SWITCHER':
            overlays.append('corporate_transition_founder')
            evidence_used.append('user_type=CAREER_SWITCHER')

        # 7. Regulated sector
        if is_regulated or starting_point == 'regulated_high_risk' or user_type == 'DEEP_TECH':
            overlays.append('regulated_sector_founder')
            evidence_used.append('regulated sector signal')

        # 8. Returning
        if starting_point == 'returning':
            overlays.append('returning_founder')
            evidence_used.append('starting_point=returning')

        # 9. Team venture — not a separate overlay but influences first_time detection
        is_team = starting_point == 'team_venture'

        # 10. First-time founder (default when no other strong signal and not restart)
        has_strong_overlay = bool(set(overlays) - {'regulated_sector_founder'})
        if not has_strong_overlay and 'failed_restart_founder' not in overlays and 'returning_founder' not in overlays:
            overlays.append('first_time_founder')
            evidence_used.append('default — no prior experience signal detected')

        # Deduplicate while preserving order
        seen = set()
        unique_overlays = []
        for o in overlays:
            if o not in seen:
                seen.add(o)
                unique_overlays.append(o)

        # Primary = first detected overlay
        primary = unique_overlays[0] if unique_overlays else 'unknown_hybrid'
        secondary = unique_overlays[1:] if len(unique_overlays) > 1 else []

        # Determine confidence
        if len(evidence_used) == 1 and primary == 'first_time_founder':
            confidence = 'LOW'
        elif len(evidence_used) >= 2:
            confidence = 'HIGH'
        else:
            confidence = 'MEDIUM'

        # Merge routing/safety modifiers from all active overlays
        routing_modifiers = list(filter(None, [
            OVERLAY_DEFINITIONS[o]['routing_modifier']
            for o in unique_overlays
            if o in OVERLAY_DEFINITIONS
        ]))
        safety_modifiers = list(filter(None, [
            OVERLAY_DEFINITIONS[o]['safety_modifier']
            for o in unique_overlays
            if o in OVERLAY_DEFINITIONS
        ]))

        # Support style from primary
        support_style = OVERLAY_DEFINITIONS.get(primary, {}).get('support_style', 'standard')

        # Benchmark cohort hints
        benchmark_cohort_hints = [
            OVERLAY_DEFINITIONS[o]['benchmark_cohort_hint']
            for o in unique_overlays
            if o in OVERLAY_DEFINITIONS
        ]

        dimensions = phase1_matrix.get('dimensions', {})
        active_blockers = phase1_matrix.get('active_blockers', [])
        operating_recommendation = phase1_matrix.get('operating_recommendation', '')
        recommended_route = phase1_matrix.get('recommended_route', '')

        # Generate human-readable narrative from dimension scores + overlay
        narrative = self._generate_narrative(
            dimensions=dimensions,
            active_blockers=active_blockers,
            primary_overlay=primary,
            recommended_route=recommended_route,
        )
        if narrative and (not operating_recommendation or operating_recommendation.startswith('Canonical')):
            operating_recommendation = narrative

        return {
            'version':                'v1',
            'primary_overlay':        primary,
            'secondary_overlays':     secondary,
            'all_overlays':           unique_overlays,
            'confidence':             confidence,
            'evidence_used':          evidence_used,
            'evidence_count':         ev_count,
            'support_style':          support_style,
            'routing_modifiers':      routing_modifiers,
            'safety_modifiers':       safety_modifiers,
            'benchmark_cohort_hints': benchmark_cohort_hints,
            'user_confirmed':         False,  # set to True when user explicitly confirms/corrects
            'dimensions':             dimensions,
            'active_blockers':        active_blockers,
            'pattern_tags':           phase1_matrix.get('pattern_tags', []),
            'operating_recommendation': operating_recommendation,
            'recommended_route':      recommended_route,
            'narrative':              narrative,
            'source_version': {
                'evidence_source': 'EvidenceLedgerEntry',
                'phase1_source': 'FounderReadinessProfile',
                'schema_version': 'founder_matrix_v1',
            },
            'computation_warnings':   computation_warnings,
            'overlay_details': {
                o: {
                    'label':       OVERLAY_DEFINITIONS[o]['label'],
                    'description': OVERLAY_DEFINITIONS[o]['description'],
                }
                for o in unique_overlays
                if o in OVERLAY_DEFINITIONS
            },
        }

    # ------------------------------------------------------------------
    # DB helpers
    # ------------------------------------------------------------------
    def _get_intake(self, user_id: int) -> Dict[str, Any]:
        try:
            from src.models.onboarding import OnboardingSnapshot
            snap = OnboardingSnapshot.query.filter_by(user_id=user_id).first()
            if snap:
                raw = snap.raw_intake or {}
                # Answers may be flat in raw_intake OR nested under 'answers' key
                answers = raw.get('answers') or {}
                flat = {
                    'q_problem':    raw.get('q_problem')    or answers.get('q_problem', ''),
                    'q_who':        raw.get('q_who')        or answers.get('q_who', ''),
                    'q_fear':       raw.get('q_fear')       or answers.get('q_fear', ''),
                    'q_regulatory': raw.get('q_regulatory') or answers.get('q_regulatory', ''),
                    'q_evidence':   raw.get('q_evidence')   or answers.get('q_evidence', ''),
                    'q_runway':     raw.get('q_runway')     or answers.get('q_runway', ''),
                    'q_goal':       raw.get('q_goal')       or answers.get('q_goal', ''),
                }
                return {
                    'starting_point': snap.starting_point or '',
                    'runway_months': snap.runway_months or '',
                    'existing_evidence': snap.existing_evidence or '',
                    'raw_intake': {**flat, **{k: v for k, v in raw.items() if k not in flat}},
                }
        except Exception as exc:
            logger.warning('[FounderOperatingMatrix] intake lookup failed user_id=%s: %s', user_id, exc)
            return {
                'starting_point': '',
                'runway_months': '',
                'existing_evidence': '',
                'raw_intake': {},
                'computation_warnings': [{
                    'source': 'intake_lookup',
                    'message': 'Onboarding intake signal unavailable',
                    'severity': 'degraded_signal',
                }],
            }
        return {'starting_point': '', 'runway_months': '', 'existing_evidence': '', 'raw_intake': {}}

    def _get_user_type(self, user_id: int) -> Optional[str]:
        try:
            from src.models.assessment import User
            user = User.query.get(user_id)
            return getattr(user, 'user_type', None) if user else None
        except Exception:
            return None

    def _get_evidence_info(self, user_id: int) -> Dict[str, Any]:
        """Returns total evidence count and a low-runway flag."""
        try:
            from src.models.ecosystem import EvidenceLedgerEntry
            total = EvidenceLedgerEntry.query.filter_by(user_id=user_id).count()
            return {'total_count': total, 'runway_flag': False}
        except Exception as exc:
            logger.warning('[FounderOperatingMatrix] evidence lookup failed user_id=%s: %s', user_id, exc)
            return {
                'total_count': None,
                'runway_flag': False,
                'lookup_error': True,
                'computation_warnings': [{
                    'source': 'evidence_lookup',
                    'message': 'Evidence Ledger signal unavailable',
                    'severity': 'degraded_signal',
                }],
            }

    def _get_phase1_scores(self, user_id: int) -> Dict[str, Any]:
        """Returns average Phase 1 self-assessment score (0-100) if available."""
        try:
            from src.models.founder_profile import FounderReadinessProfile
            profile = FounderReadinessProfile.query.filter_by(user_id=user_id).first()
            if not profile:
                return {}
            # FounderReadinessProfile stores typed Phase 1 dimensions. These field
            # names must stay aligned with src.models.founder_profile.
            scores = []
            score_fields = [
                getattr(profile, 'idea_clarity_score', None),
                getattr(profile, 'founder_idea_fit_score', None),
                getattr(profile, 'founder_market_fit_score', None),
                getattr(profile, 'market_validity_score', None),
                getattr(profile, 'business_model_score', None),
                getattr(profile, 'motivation_quality_score', None),
            ]
            for s in score_fields:
                if s is not None:
                    try:
                        scores.append(float(s))
                    except (TypeError, ValueError):
                        pass
            if not scores:
                return {}
            return {'average_score': sum(scores) / len(scores)}
        except Exception as exc:
            logger.warning('[FounderOperatingMatrix] phase1 score lookup failed user_id=%s: %s', user_id, exc)
            return {
                'computation_warnings': [{
                    'source': 'phase1_score_lookup',
                    'message': 'Founder readiness score signal unavailable',
                    'severity': 'degraded_signal',
                }],
            }

    def _get_phase1_matrix(self, user_id: int) -> Dict[str, Any]:
        """Return the Phase 1 readiness dimensions folded into the canonical matrix."""
        try:
            from src.models.founder_profile import FounderReadinessProfile
            profile = FounderReadinessProfile.query.filter_by(user_id=user_id, is_latest=True).first()
            if not profile:
                profile = FounderReadinessProfile.query.filter_by(user_id=user_id).first()
            if not profile:
                return {}
            data = profile.to_dict()
            route = data.get('recommended_route') or ''
            blockers = data.get('active_blockers') or []
            pattern_tags = []
            if data.get('founder_type'):
                pattern_tags.append(f"founder_type:{data['founder_type']}")
            pattern_tags.extend(data.get('compensation_rules_applied') or [])
            operating_recommendation = ''
            if blockers:
                first = blockers[0]
                operating_recommendation = (
                    first.get('unlock_condition') or first.get('reason') or 'Resolve founder readiness blocker.'
                )
            elif route:
                operating_recommendation = f'Canonical Phase 1 route: {route}.'
            return {
                'dimensions': data.get('dimensions') or {},
                'active_blockers': blockers,
                'pattern_tags': pattern_tags,
                'operating_recommendation': operating_recommendation,
                'recommended_route': route,
            }
        except Exception as exc:
            logger.warning('[FounderOperatingMatrix] phase1 matrix lookup failed user_id=%s: %s', user_id, exc)
            return {
                'computation_warnings': [{
                    'source': 'phase1_matrix_lookup',
                    'message': 'Founder readiness matrix signal unavailable',
                    'severity': 'degraded_signal',
                }],
            }

    def _check_regulated(self, intake_data: Dict[str, Any]) -> bool:
        """Check if intake answers indicate a regulated domain."""
        raw = intake_data.get('raw_intake', {}) or {}
        text_to_check = ' '.join([
            str(raw.get('q_problem', '') or ''),
            str(raw.get('q_regulatory', '') or ''),
            str(raw.get('q_who', '') or ''),
            str(intake_data.get('existing_evidence', '') or ''),
        ]).lower()
        return any(kw in text_to_check for kw in _REGULATED_KEYWORDS)

    def _generate_narrative(
        self,
        dimensions: Dict[str, Any],
        active_blockers: list,
        primary_overlay: str,
        recommended_route: str,
    ) -> str:
        """
        Generate a human-readable 2-3 sentence summary from dimension scores.
        CEO §11.12: "Your strongest assets are..., your current risks are...,
        your recommended operating style is..."
        Returns empty string if no dimensions available.
        """
        if not dimensions:
            return ''

        _DIM_LABELS = {
            'motivation_quality':  'motivation',
            'idea_clarity':        'idea clarity',
            'founder_idea_fit':    'founder-idea fit',
            'founder_market_fit':  'founder-market fit',
            'market_validity':     'market validity',
            'business_model':      'business model',
            'financial_readiness': 'financial readiness',
            'time_capacity':       'time and capacity',
            'personal_stability':  'personal stability',
            'skills_experience':   'skills and experience',
            'evidence_quality':    'evidence quality',
            'network_mentorship':  'network and mentorship',
            'legal_employment':    'legal and employment',
        }

        # Sort dimensions by score descending
        scored = [(k, v.get('score', 0)) for k, v in dimensions.items() if isinstance(v, dict) and v.get('score') is not None]
        scored.sort(key=lambda x: x[1], reverse=True)

        strengths = [_DIM_LABELS.get(k, k) for k, s in scored if s >= 80][:3]
        watches   = [_DIM_LABELS.get(k, k) for k, s in scored if s < 65][:3]

        parts = []
        if strengths:
            parts.append(f"Your strongest assets are {', '.join(strengths)}.")
        if watches:
            parts.append(f"Areas that need attention: {', '.join(watches)}.")
        elif not active_blockers:
            parts.append("No significant gaps detected at this stage.")

        if active_blockers:
            first = active_blockers[0]
            reason = first.get('reason') or first.get('description') or 'an active blocker'
            parts.append(f"Active constraint: {reason}")

        overlay_style = {
            'side_hustle_founder':       'prioritise low-time validation steps; avoid heavy commitments until the venture earns independently.',
            'first_time_founder':        'take structured, evidence-first steps; validate before building.',
            'low_resource_founder':      'focus on zero-cost validation methods before spending.',
            'non_technical_founder':     'use no-code tools and manual prototypes; delay custom development.',
            'corporate_transition_founder': 'run validation in parallel with employment before committing fully.',
            'failed_restart_founder':    'apply learning from previous attempt; validate assumptions that failed before.',
        }
        style = overlay_style.get(primary_overlay)
        if style:
            parts.append(f"Recommended operating style: {style}")
        elif recommended_route == 'CONTINUE':
            parts.append("Recommended operating style: continue structured progress — conditions are favourable.")
        elif recommended_route == 'PAUSE':
            parts.append("Recommended operating style: pause and stabilise before resuming venture activity.")

        return ' '.join(parts)

    # ------------------------------------------------------------------
    # Fallback
    # ------------------------------------------------------------------
    def _fallback(self, user_id: int) -> Dict[str, Any]:
        defn = OVERLAY_DEFINITIONS['unknown_hybrid']
        return {
            'primary_overlay':        'unknown_hybrid',
            'secondary_overlays':     [],
            'all_overlays':           ['unknown_hybrid'],
            'confidence':             'LOW',
            'evidence_used':          ['computation_failed'],
            'support_style':          defn['support_style'],
            'routing_modifiers':      [],
            'safety_modifiers':       [],
            'benchmark_cohort_hints': [defn['benchmark_cohort_hint']],
            'user_confirmed':         False,
            'dimensions':             {},
            'active_blockers':        [],
            'pattern_tags':           [],
            'operating_recommendation': '',
            'recommended_route':      '',
            'source_version': {
                'evidence_source': 'EvidenceLedgerEntry',
                'phase1_source': 'FounderReadinessProfile',
                'schema_version': 'founder_matrix_v1',
            },
            'computation_warnings': [{
                'source': 'matrix_compute',
                'message': 'Founder matrix computation failed',
                'severity': 'degraded_signal',
            }],
            'overlay_details': {
                'unknown_hybrid': {
                    'label':       defn['label'],
                    'description': defn['description'],
                }
            },
        }
