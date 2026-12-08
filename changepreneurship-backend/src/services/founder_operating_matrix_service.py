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

from src.services.first_snapshot_service import contains_regulated_phrase
from src.services.readiness_status import READINESS_LEVEL_LABELS, readiness_status_label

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

# CEO launch taxonomy: these are internal routing overlays, not fixed founder
# identities. The source explicitly asks the platform to support these 30
# profiles while adapting to mixed and changing users. Populate the same
# explanation fields as dimension enrichment so downstream consumers have a
# consistent, evidence-aware contract.
_CEO_FOUNDER_OVERLAYS = {
    'repeat_founder': ('Repeat Founder', 'reorientation', 'Has prior venture experience; revisit what changed rather than assuming either success or failure.', 'reorientation_review', None, 'repeat'),
    'full_time_founder': ('Full-Time Founder', 'focused_execution', 'Works on the venture as a primary occupation; intensity still depends on runway and personal capacity.', None, 'check_runway_and_burnout', 'full_time'),
    'necessity_entrepreneur': ('Necessity Entrepreneur', 'stability_first', 'Entrepreneurship may be driven by limited employment alternatives; protect income and avoid pressure-led commitments.', 'income_stability_first', 'protect_financial_stability', 'necessity'),
    'opportunity_entrepreneur': ('Opportunity Entrepreneur', 'evidence_first', 'Pursues an identified opportunity; validate access, demand, and willingness to pay before scaling.', 'validate_opportunity_access', None, 'opportunity'),
    'domain_expert_founder': ('Domain-Expert Founder', 'customer_translation', 'Brings relevant domain knowledge; translate expertise into independently tested customer value.', 'customer_validation_before_build', None, 'domain_expert'),
    'technical_founder': ('Technical Founder', 'commercial_validation', 'Has technical capability; keep customer discovery and commercial proof visible alongside product work.', 'commercial_validation_before_buildout', None, 'technical'),
    'commercial_founder': ('Commercial Founder', 'evidence_first', 'Has commercial or sales strengths; ground demand claims in recorded customer evidence.', 'record_customer_evidence', None, 'commercial'),
    'operations_founder': ('Operations Founder', 'systems_first', 'Has operational strengths; validate customer demand before optimizing delivery systems.', 'validate_before_operational_scale', None, 'operations'),
    'creative_founder': ('Creative Founder', 'prototype_first', 'Has creative or product strengths; pair concept development with direct problem validation.', 'test_concept_with_customers', None, 'creative'),
    'impact_founder': ('Impact Founder', 'mission_and_viability', 'Builds around a social or environmental mission; test impact outcomes and financial sustainability together.', 'validate_impact_and_viability', 'impact_claims_need_evidence', 'impact'),
    'academic_deep_tech_founder': ('Academic / Deep-Tech Founder', 'commercialisation_first', 'Builds on research or deep technology; surface IP, regulatory, buyer, and commercialization questions early.', 'professional_commercialisation_review', 'review_ip_and_regulatory_risk', 'academic_deep_tech'),
    'accidental_entrepreneur': ('Accidental Entrepreneur', 'orientation_first', 'May have entered entrepreneurship without a deliberate transition plan; clarify goals, constraints, and desired commitment.', 'clarify_founder_intent', None, 'accidental'),
    'solo_operator': ('Freelancer / Solo Operator', 'lean_progress', 'Operates independently; keep scope, capacity, and dependence on the founder explicit.', 'low_capacity_route', 'check_single_person_dependency', 'solo_operator'),
    'team_founder': ('Team Founder', 'coordination_first', 'Builds with others; clarify ownership, decision rights, and complementary responsibilities.', 'clarify_team_roles', 'document_team_decisions', 'team'),
    'overachiever_founder': ('Overachiever Founder', 'sustainable_pacing', 'May take on more than available capacity supports; limit work-in-progress and validate priorities.', 'limit_work_in_progress', 'monitor_overcommitment', 'overachiever'),
    'cautious_over_analytical_founder': ('Cautious / Over-Analytical Founder', 'small_experiments', 'May delay action while seeking certainty; use small, reversible tests without lowering evidence standards.', 'timeboxed_low_cost_experiment', None, 'cautious_over_analytical'),
    'portfolio_founder': ('Portfolio Founder', 'portfolio_prioritisation', 'Runs or explores multiple ventures; make time, capital, and attention trade-offs explicit.', 'prioritise_venture_portfolio', 'check_shared_resource_exposure', 'portfolio'),
    'nonstandard_working_style_founder': ('Neurodiverse / Non-Standard Working-Style Founder', 'adaptable_structure', 'May benefit from a working rhythm tailored to individual needs; do not infer a diagnosis or prescribe a single style.', 'offer_adaptable_task_format', 'avoid_diagnostic_inference', 'nonstandard_working_style'),
    'immigrant_cross_cultural_founder': ('Immigrant / Cross-Cultural Founder', 'context_aware', 'May navigate cross-cultural, language, work-status, or network constraints; ask rather than assume which apply.', 'check_user_selected_context_constraints', 'professional_review_for_status_questions', 'immigrant_cross_cultural'),
    'socially_isolated_founder': ('Socially Isolated Founder', 'support_network_first', 'May have limited founder or professional support; offer optional human support and avoid treating isolation as a diagnosis.', 'identify_optional_support_network', 'check_support_before_high_stakes_steps', 'socially_isolated'),
}

for _overlay_key, (_label, _style, _description, _route, _safety, _cohort) in _CEO_FOUNDER_OVERLAYS.items():
    OVERLAY_DEFINITIONS[_overlay_key] = {
        'label': _label,
        'support_style': _style,
        'description': _description,
        'routing_modifier': _route,
        'safety_modifier': _safety,
        'benchmark_cohort_hint': _cohort,
    }


def _overlay_explanation(key: str, definition: Dict[str, Any]) -> Dict[str, str]:
    """Return a stable evidence-and-action contract for any active overlay."""
    route = definition.get('routing_modifier')
    safety = definition.get('safety_modifier')
    return {
        'status_label': 'Unclassified' if key == 'unknown_hybrid' else 'Active',
        'meaning': definition['description'],
        'impact_on_route': route or 'No route change unless a measured constraint or risk makes it relevant.',
        'recommended_action': (
            'Request relevant context only if it affects the next decision; do not infer a founder profile.'
            if key == 'unknown_hybrid'
            else route or safety or 'Keep the current route; refresh this context when it changes.'
        ),
        'evidence_basis': (
            'No reliable profile classification signal is available.'
            if key == 'unknown_hybrid'
            else f"Explicit intake/profile signal for {key}; see evidence_used for the record-level basis."
        ),
    }


def _explicit_profile_overlays(raw_intake: Dict[str, Any]) -> List[str]:
    """Resolve only explicitly supplied founder-type selections; never infer identity."""
    aliases = {key.replace('_', ' '): key for key in OVERLAY_DEFINITIONS}
    aliases.update({value['label'].casefold(): key for key, value in OVERLAY_DEFINITIONS.items()})
    aliases.update({
        'failed/restart founder': 'failed_restart_founder',
        'freelancer/solo operator': 'solo_operator',
        'neurodiverse or non-standard working-style founder': 'nonstandard_working_style_founder',
        'hybrid/unknown founder type': 'unknown_hybrid',
    })
    values: List[Any] = []
    for field in ('founder_type', 'founder_types', 'founder_profile_types', 'operating_profile_overlays'):
        value = raw_intake.get(field)
        if isinstance(value, str):
            values.append(value)
        elif isinstance(value, (list, tuple, set)):
            values.extend(item for item in value if isinstance(item, str))
    resolved = []
    for value in values:
        normalized = ' '.join(value.casefold().replace('_', ' ').split())
        key = aliases.get(normalized)
        if key and key not in resolved:
            resolved.append(key)
    return resolved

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
            logger.error(
                '[FounderOperatingMatrixService] compute failed '
                'user_id=%s error_type=%s',
                user_id,
                type(exc).__name__,
            )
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

        # Structured profile selections are the only basis for the broader CEO
        # founder-type taxonomy. Free text is deliberately not used to assign
        # these personal/contextual overlays.
        for profile_overlay in _explicit_profile_overlays(raw_intake):
            if profile_overlay == 'unknown_hybrid':
                continue
            overlays.append(profile_overlay)
            evidence_used.append(f'explicit founder profile selection={profile_overlay}')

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

        # Deduplicate while preserving order
        seen = set()
        unique_overlays = []
        for o in overlays:
            if o not in seen:
                seen.add(o)
                unique_overlays.append(o)

        # Missing founder-history evidence is not evidence of being a first-time
        # founder. Preserve an explicit unclassified state instead.
        if not unique_overlays:
            unique_overlays.append('unknown_hybrid')

        # Primary = first detected overlay
        primary = unique_overlays[0] if unique_overlays else 'unknown_hybrid'
        secondary = unique_overlays[1:] if len(unique_overlays) > 1 else []

        # Determine confidence
        if primary == 'unknown_hybrid' or not evidence_used:
            confidence = 'LOW'
        elif len(evidence_used) == 1 and primary == 'first_time_founder':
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

        # P3: Enrich dimensions with status_label, meaning, impact, action, evidence_basis
        dimensions = self._enrich_dimensions(dimensions)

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
                    **_overlay_explanation(o, OVERLAY_DEFINITIONS[o]),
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
            logger.warning(
                '[FounderOperatingMatrix] intake lookup failed '
                'user_id=%s error_type=%s',
                user_id,
                type(exc).__name__,
            )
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
            from src.models.assessment import User, db
            user = db.session.get(User, user_id)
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
            logger.warning(
                '[FounderOperatingMatrix] evidence lookup failed '
                'user_id=%s error_type=%s',
                user_id,
                type(exc).__name__,
            )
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
            logger.warning(
                '[FounderOperatingMatrix] phase1 score lookup failed '
                'user_id=%s error_type=%s',
                user_id,
                type(exc).__name__,
            )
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
            dimensions = dict(data.get('dimensions') or {})
            try:
                from src.services.human_enablement_service import HumanEnablementService
                health = HumanEnablementService().evaluate_health(user_id)
                runway = health.get('runway') if isinstance(health, dict) else None
                fin_dim = dimensions.get('financial_readiness')
                if (
                    isinstance(fin_dim, dict)
                    and isinstance(fin_dim.get('level'), int)
                    and not isinstance(fin_dim.get('level'), bool)
                    and isinstance(runway, dict)
                    and isinstance(runway.get('status_level'), int)
                    and not isinstance(runway.get('status_level'), bool)
                ):
                    synced_level = max(int(fin_dim['level']), int(runway['status_level']))
                    fin_copy = dict(fin_dim)
                    fin_copy['level'] = synced_level
                    fin_copy['status_label'] = readiness_status_label(synced_level)
                    eff = runway.get('effective_months')
                    safe_win = runway.get('safe_experiment_window_months')
                    prov_label = runway.get('provenance_label') or 'Self-estimated (V0)'
                    if eff is not None and safe_win is not None:
                        fin_copy['evidence_basis'] = (
                            f"{prov_label} · {eff:.1f}m effective runway ({safe_win:.1f}m safe experiment window)"
                        )
                        if runway.get('ledger_contradiction') and runway.get('ledger_implied_runway_months') is not None:
                            fin_copy['meaning_override'] = (
                                f"Financial Records imply {runway['ledger_implied_runway_months']:.1f}m runway vs "
                                f"{eff:.1f}m effective buffer ({safe_win:.1f}m safe experiment window; {prov_label})."
                            )
                        elif runway.get('income_stable'):
                            fin_copy['meaning_override'] = (
                                f"Stable outside income confirmed alongside {eff:.1f}m effective unencumbered buffer ({prov_label})."
                            )
                        else:
                            fin_copy['meaning_override'] = (
                                f"{eff:.1f}m effective unencumbered runway yields {safe_win:.1f}m safe experiment window "
                                f"after {runway.get('reemployment_months', 3.0):.0f}m re-employment parachute ({prov_label})."
                            )
                    dimensions['financial_readiness'] = fin_copy

                idea_state = health.get('idea_clarity') if isinstance(health, dict) else None
                idea_dim = dimensions.get('idea_clarity')
                if (
                    isinstance(idea_dim, dict)
                    and isinstance(idea_state, dict)
                    and isinstance(idea_state.get('status_level'), int)
                    and not isinstance(idea_state.get('status_level'), bool)
                    and (
                        idea_state.get('has_live_signal')
                        or not isinstance(idea_dim.get('level'), int)
                    )
                ):
                    synced_idea_level = int(idea_state['status_level'])
                    idea_copy = dict(idea_dim)
                    idea_copy['level'] = synced_idea_level
                    if (
                        isinstance(idea_state.get('score'), int)
                        and not isinstance(idea_state.get('score'), bool)
                    ):
                        idea_copy['score'] = int(idea_state['score'])
                    idea_copy['status_label'] = readiness_status_label(synced_idea_level)
                    idea_prov_label = idea_state.get('provenance_label') or 'Raw thesis (V0)'
                    direct_cnt = int(idea_state.get('direct_evidence_count') or 0)
                    interview_cnt = int(idea_state.get('interview_count') or 0)
                    pivot_cnt = int(idea_state.get('pivot_count') or 0)
                    falsifiable_cnt = int(idea_state.get('falsifiable_assumption_count') or 0)
                    idea_copy['evidence_basis'] = (
                        f"{idea_prov_label} · {direct_cnt} direct evidence · "
                        f"{falsifiable_cnt} falsifiable assumption(s) · {pivot_cnt} pivot(s)"
                    )
                    if idea_state.get('churn_warning'):
                        idea_copy['meaning_override'] = (
                            f"{pivot_cnt} concept switches recorded with only {interview_cnt} customer interview(s) — "
                            f"validate the current thesis before pivoting again ({idea_prov_label})."
                        )
                    elif idea_state.get('broad_target_detected'):
                        idea_copy['meaning_override'] = (
                            f"Target audience is too broad or unsegmented; define a specific beachhead persona ({idea_prov_label})."
                        )
                    elif idea_state.get('feature_only_detected') or idea_state.get('idea_is_just_features') is True:
                        idea_copy['meaning_override'] = (
                            f"Concept reads as product features without clear user pain or measurable outcome ({idea_prov_label})."
                        )
                    elif synced_idea_level == 0:
                        idea_copy['meaning_override'] = (
                            f"Structured concept validated by {direct_cnt} direct customer evidence signal(s) ({idea_prov_label})."
                        )
                    elif synced_idea_level == 1:
                        idea_copy['meaning_override'] = (
                            f"Desk-structured concept defined, awaiting 2+ direct customer conversations and explicit kill criteria "
                            f"to unlock Strong ({idea_prov_label})."
                        )
                    dimensions['idea_clarity'] = idea_copy
            except Exception as health_exc:
                logger.warning(
                    '[FounderOperatingMatrix] live enablement enrichment skipped user_id=%s error_type=%s',
                    user_id,
                    type(health_exc).__name__,
                )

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
                'dimensions': dimensions,
                'active_blockers': blockers,
                'pattern_tags': pattern_tags,
                'operating_recommendation': operating_recommendation,
                'recommended_route': route,
            }
        except Exception as exc:
            logger.warning(
                '[FounderOperatingMatrix] phase1 matrix lookup failed '
                'user_id=%s error_type=%s',
                user_id,
                type(exc).__name__,
            )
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
        regulatory = str(raw.get('q_regulatory', '') or '').strip().lower()
        text_to_check = ' '.join([
            str(raw.get('q_problem', '') or ''),
            str(raw.get('q_who', '') or ''),
            str(raw.get('q_fear', '') or ''),
            str(intake_data.get('existing_evidence', '') or ''),
        ])
        return (
            regulatory in {'yes', 'unsure'}
            or contains_regulated_phrase(text_to_check)
        )

    def _enrich_dimensions(self, dimensions: Dict[str, Any]) -> Dict[str, Any]:
        """
        P3: Enrich each dimension with:
          - status_label: 'Strong' | 'Adequate' | 'Watch' | 'Warning' | 'Blocked'
          - meaning: what this score means in plain language
          - impact_on_route: how it affects the operating recommendation
          - recommended_action: what to do to improve it
          - evidence_basis: what signals were used (if available)

        Does NOT change any existing keys — only adds the extra ones.
        """
        if not dimensions:
            return dimensions

        _LEVEL_LABELS = READINESS_LEVEL_LABELS

        _DIMENSION_META: Dict[str, Dict[str, str]] = {
            'motivation_quality': {
                'Strong':   'High intrinsic motivation — you are building this because it matters deeply to you, not just for money.',
                'Adequate': 'Motivation is present and functional. Could strengthen by connecting more explicitly to personal purpose.',
                'Watch':    'Motivation appears partially external or unclear. Risk of early dropout when obstacles arise.',
                'Warning':  'Weak motivation signal detected. This is the most common reason founders quit during validation.',
                'Blocked':  'No clear motivation signal. Proceeding without resolving this creates high dropout risk.',
                'impact':   'Low motivation correlates directly with founder dropout under stress — the most common cause of venture failure.',
                'action_strong': 'Use your motivation as fuel — you can sustain through harder validation phases.',
                'action_adequate': 'Tie your core purpose explicitly to a measurable customer outcome so motivation holds under pressure.',
                'action_watch':  'Write down the specific problem you are solving and who it is for. Reconnect to that before each week.',
                'action_warning': 'Consider whether you are building this for yourself or someone else. Extrinsic motivation alone is fragile.',
            },
            'idea_clarity': {
                'Strong':     'Clear, specific problem statement with a defined target customer and value proposition.',
                'Adequate':   'Core idea is defined but lacks direct customer conversations or explicit falsification criteria.',
                'Watch':      'Idea is still broad or multiple competing versions exist. Needs narrowing before building.',
                'Warning':    'Multiple unclear or conflicting ideas. Attempting to validate an unclear idea is expensive and inconclusive.',
                'Soft Block': 'Concept describes features or tools without articulating concrete customer pain or buyer outcome.',
                'Hard Block': 'No clear problem or specific beachhead customer is defined yet. Focus on narrowing before validation.',
                'Hard Stop':  'Idea clarity is blocked at a critical level; narrow the problem and buyer before validation.',
                'Blocked':    'No clear idea yet. Focus on discovery before validation.',
                'impact':     'Fuzzy ideas produce fuzzy evidence — customers cannot give useful feedback on something the founder cannot clearly describe.',
                'action_strong':   'Your idea is clear and externally evidenced — keep stress-testing pricing and willingness to pay.',
                'action_adequate': 'Complete 2+ direct customer interviews and write 1 falsifiable kill criterion in Idea Discovery to unlock Strong.',
                'action_watch':    'Write a one-sentence problem statement: "I help [specific customer] who struggles with [specific problem]."',
                'action_warning':  'Stop trying to validate until you can explain the buyer, pain, and measurable outcome in 20 seconds.',
            },
            'founder_idea_fit': {
                'Strong':   'Strong personal connection to the problem — you have direct experience with it.',
                'Adequate': 'Reasonable connection to the problem area. Gaps can be filled with customer research.',
                'Watch':    'Limited personal experience with the problem. Risk of building on assumptions, not reality.',
                'Warning':  'Low personal connection. This increases the chance of misunderstanding customer needs.',
                'Blocked':  'No evident connection between founder and problem. High risk of fundamental misalignment.',
                'impact':   'Founders without direct problem experience need more customer conversations to compensate — but can still succeed.',
                'action_strong': 'Your lived experience is a competitive advantage — surface it in customer conversations.',
                'action_adequate': 'Deepen problem intimacy with 2-3 targeted customer shadowing or workaround interviews.',
                'action_watch':  'Add 3 customer interviews specifically to test your assumptions about the problem.',
                'action_warning': 'Before building, do 5 problem interviews with real target customers. Ask about their current workarounds.',
            },
            'founder_market_fit': {
                'Strong':   'Strong knowledge of the target market — existing relationships, deep domain experience, or prior industry work.',
                'Adequate': 'Reasonable market knowledge. Some gaps that customer research can fill.',
                'Watch':    'Limited market knowledge. Entering a market without deep knowledge increases blind spots.',
                'Warning':  'Low market understanding. High risk of building a solution the market does not need.',
                'Blocked':  'Insufficient market signal. Do not invest further until you understand the market better.',
                'impact':   'Market knowledge affects pricing, positioning, and channel selection — critical for Phase 3 onward.',
                'action_strong': 'Leverage your market connections — identify 3 potential early adopters or partners you can reach.',
                'action_adequate': 'Sharpen channel and buyer insight by analyzing 3 active competitors and interviewing 2 insiders.',
                'action_watch':  'Research 5 direct and 5 indirect competitors in depth. Document how they acquire customers.',
                'action_warning': 'Spend 10 hours on market research before continuing. Use Phase 3 tools to structure this.',
            },
            'market_validity': {
                'Strong':   'Evidence shows a real, sizable, accessible market with existing demand or clear signals.',
                'Adequate': 'Market validity indicated by research. Needs more direct evidence to confirm.',
                'Watch':    'Market validity is uncertain. Could be too small, too competitive, or poorly timed.',
                'Warning':  'Weak market signal. Significant risk the market is not large or accessible enough.',
                'Blocked':  'No valid market signal. Proceeding risks building for a non-existent demand.',
                'impact':   'Market validity is a prerequisite for Phase 3. A product with no market is unscalable regardless of execution quality.',
                'action_strong': 'Use your market validation to define the most accessible early adopter segment — this becomes your focus for Phase 4.',
                'action_adequate': 'Upgrade desk research into 2+ direct buyer conversations confirming urgency and willingness to switch.',
                'action_watch':  'Add at least 2 direct evidence data points: customer interviews, competitor analysis, or market research reports.',
                'action_warning': 'Pause Phase 3 progress and run a structured market sizing exercise. Use real numbers, not assumptions.',
            },
            'business_model': {
                'Strong':   'Clear, tested revenue model with evidence of customer willingness to pay.',
                'Adequate': 'Business model is defined and plausible. Has not yet been externally validated.',
                'Watch':    'Business model is vague or untested. Revenue assumptions are theoretical only.',
                'Warning':  'Unclear how the business makes money. This must be resolved before Phase 4.',
                'Blocked':  'No viable business model identified. Do not proceed until one is defined and tested.',
                'impact':   'Without a clear business model, Phase 4 (Business Pillars) cannot be completed meaningfully.',
                'action_strong': 'Test your pricing assumption with 5 customers before Phase 4. Even informal signals are valuable.',
                'action_adequate': 'Validate unit economics and price sensitivity with 3 target buyers via concrete offer or deposit tests.',
                'action_watch':  'Define your primary revenue stream, pricing model, and customer acquisition channel explicitly.',
                'action_warning': 'Run a pricing experiment: ask 3 target customers what they would pay and why.',
            },
            'financial_readiness': {
                'Strong':     'Strong financial runway — 12+ months unencumbered buffer with stable outside income.',
                'Adequate':   'Adequate runway for core validation (6+ months effective buffer above your re-employment parachute).',
                'Watch':      'Limited runway (3-6 months effective buffer). Financial pressure may distort validation decisions.',
                'Soft Block': 'Constrained safe experiment window (<3m runway or <1m buffer above re-employment parachute). Paid commitments are paused.',
                'Hard Block': 'Critical financial shortage (<1m effective runway or high debt without stable income). Focus on stabilization first.',
                'Hard Stop':  'Acute household financial risk (high debt, dependants, and unstable income). Pause paid venture commitments.',
                'Warning':    'Short runway creates urgency that can corrupt validation — founders accept bad evidence to feel progress.',
                'Blocked':    'Financial instability is a hard block. Venture decisions made under acute financial pressure are unreliable.',
                'impact':     'Financial pressure is the #1 reason founders validate poorly — they need the idea to work, so they see what they want.',
                'action_strong': 'Your runway gives you validation quality — take the time to get genuine evidence.',
                'action_adequate': 'Protect your 6+ month effective buffer by setting strict experiment spending caps until pre-sales land.',
                'action_watch':  'Verify exact cashflow and outside income in Financial Records. Protect your re-employment parachute.',
                'action_warning': 'Stabilise personal finances or extend unencumbered runway before investing more in the venture.',
            },
            'health_energy': {
                'Strong':     'Consistently strong physical and mental energy reserve for structured execution.',
                'Adequate':   'Workable energy reserve to sustain steady validation cycles.',
                'Watch':      'Moderate fatigue or strain; pace weekly commitments carefully.',
                'Soft Block': 'Low energy reserve risks burnout and reactive decisions — focus only on recovery-safe tasks.',
                'Hard Block': 'Depleted energy requires rest and stabilization before high-stakes venture work.',
                'Hard Stop':  'Severe exhaustion or health strain detected — pause venture commitments and prioritize recovery.',
                'Warning':    'Low energy limits recovery margin.',
                'Blocked':    'Acute energy depletion blocks reliable execution.',
                'impact':     'Sustainable energy determines cognitive clarity and execution consistency over months of validation.',
                'action_strong': 'Maintain sustainable sleep and recovery routines as pace increases.',
                'action_adequate': 'Preserve ~20% weekly buffer capacity so steady discovery never slips into chronic fatigue.',
                'action_watch':  'Schedule recovery blocks and keep weekly scope bounded to core discovery tasks.',
                'action_warning': 'Defer non-essential sprints until energy stabilizes above 3/5.',
            },
            'time_capacity': {
                'Strong':   '20+ hours/week available for the venture. Enough to execute structured validation.',
                'Adequate': '10-20 hours/week. Slower progress but sustainable if systems are efficient.',
                'Watch':    'Less than 10 hours/week. Progress will be slow; milestones need adjustment.',
                'Warning':  'Very limited time. Risk of false starts and abandoned validation loops.',
                'Blocked':  'No meaningful time available. The venture cannot make progress in its current form.',
                'impact':   'Validation requires scheduling and follow-through. Time capacity determines how quickly you can gather evidence.',
                'action_strong': 'Block dedicated venture time in your calendar — protect it like a meeting with an investor.',
                'action_adequate': 'Protect 10-20 recurring deep-work hours/week and limit WIP to one hypothesis per sprint.',
                'action_watch':  'Identify the 2-3 hours per week you can reliably protect. Design tasks that fit that window.',
                'action_warning': 'Do not start a phase you cannot complete. Short time bursts create false starts — plan for completion.',
            },
            'personal_stability': {
                'Strong':   'Stable personal situation — relationships, health, living situation not under acute pressure.',
                'Adequate': 'Manageable personal situation. Some background stress but not venture-blocking.',
                'Watch':    'Elevated personal stress that may intermittently affect venture decisions and follow-through.',
                'Warning':  'Significant personal instability that is likely to affect judgment and consistency.',
                'Blocked':  'Personal situation is a hard block. Stabilising personal life before continuing is the only responsible next step.',
                'impact':   'Acute personal stress reduces the quality of validation decisions and follow-through. It is not a character flaw — it is a constraint.',
                'action_strong': 'Your stable foundation is an asset — protect it as the venture grows.',
                'action_adequate': 'Align household expectations early and keep fixed weekly boundaries around peak commitments.',
                'action_watch':  'Identify your top personal stressor. Can it be reduced, delegated, or scheduled around?',
                'action_warning': 'Reduce venture intensity temporarily. Protecting stability is not failure — it is the CEO decision.',
            },
            'skills_experience': {
                'Strong':   'Relevant skills directly applicable to building and validating the venture.',
                'Adequate': 'Core skills present. Some skill gaps that can be filled by advisors or contractors.',
                'Watch':    'Skill gaps that could slow execution or increase error risk in key areas.',
                'Warning':  'Multiple significant skill gaps. High risk of under-executing on key elements.',
                'Blocked':  'Fundamental skill gap that prevents viable execution without a co-founder or advisor.',
                'impact':   'Skill gaps are not blockers on their own — they need to be compensated by advisors, co-founders, or specific learning.',
                'action_strong': 'Use your skill advantage to execute faster — you spend less time on learning curves.',
                'action_adequate': 'Cover remaining secondary skill gaps via a targeted advisor or short-term specialist rather than learning everything solo.',
                'action_watch':  'Identify your top 2 skill gaps. For each: find one advisor, course, or co-founder candidate.',
                'action_warning': 'Do not try to fill all skill gaps alone. Identify the one critical gap that most affects the next phase and address it specifically.',
            },
            'evidence_quality': {
                'Strong':   'Strong evidence base: multiple direct, behavioral, or high-quality research signals.',
                'Adequate': 'Reasonable evidence. Mix of indirect and some direct signals. More direct evidence would strengthen confidence.',
                'Watch':    'Limited or mostly indirect evidence. Key decisions are based on assumptions, not validated signals.',
                'Warning':  'Weak evidence. Significant risk that decisions are based on wishful thinking rather than market signals.',
                'Blocked':  'No credible evidence. Any path forward is speculative.',
                'impact':   'Evidence quality determines how much you can trust gate decisions. Low evidence = low confidence = higher pivot risk.',
                'action_strong': 'Ensure your evidence covers all 7 phases — gaps in one phase can create downstream validation failures.',
                'action_adequate': 'Convert remaining indirect/desk notes into 2+ direct or behavioral customer proofs to unlock Strong.',
                'action_watch':  'For your top 3 assumptions, add one direct evidence data point each. Customer interview > survey > desk research.',
                'action_warning': 'Stop building on assumptions. Run 3 problem interviews this week. Real customer words are worth more than internal logic.',
            },
            'network_mentorship': {
                'Strong':   'Strong network with relevant industry contacts and access to experienced mentors.',
                'Adequate': 'Some relevant connections. Network can be expanded with deliberate effort.',
                'Watch':    'Limited relevant network. Isolated validation is slower and riskier.',
                'Warning':  'Weak network in the target domain. High risk of missing critical market signals available through connections.',
                'Blocked':  'No relevant network. Proceed with structured outreach before Phase 4 onward.',
                'impact':   'Network quality affects evidence quality, mentor access, and eventual customer reach. It is an asset that compounds.',
                'action_strong': 'Activate your network early — introductions compound faster than cold outreach.',
                'action_adequate': 'Schedule a bi-weekly sounding-board check-in with an experienced operator or domain mentor.',
                'action_watch':  'Identify 3 people who know your target customers. Ask for an introduction, not just advice.',
                'action_warning': 'Join one structured founder community this month. The goal is not learning — it is proximity to people who know your market.',
            },
            'legal_employment': {
                'Strong':   'No material legal constraints — free to operate, commercialise, and contract.',
                'Adequate': 'Minor legal considerations that are manageable. No active constraints on venture activities.',
                'Watch':    'Potential legal constraints (employment IP, non-compete) that need verification before certain actions.',
                'Warning':  'Likely legal constraints that need professional review before any external commitment.',
                'Blocked':  'Active legal constraint that prevents commercialisation or external commitment without professional advice.',
                'impact':   'Unresolved legal constraints can invalidate contracts, lose IP ownership, or create liability — avoid external commitments without clarity.',
                'action_strong': 'No action needed. Review only if role or employment situation changes.',
                'action_adequate': 'Document clear separation of hours, devices, and IP outside your employer before commercial invoicing.',
                'action_watch':  'Have a lawyer or trusted advisor review your employment contract for IP and non-compete clauses before external outreach.',
                'action_warning': 'Do not sign any external agreements or share equity until a professional has reviewed your employment contract.',
            },
        }

        enriched = {}
        for dim_id, dim_val in dimensions.items():
            if not isinstance(dim_val, dict):
                enriched[dim_id] = dim_val
                continue

            level = dim_val.get('level')
            if not isinstance(level, (int, float)) or isinstance(level, bool):
                # Unassessed dimensions must remain absent from the operating
                # matrix instead of becoming an invented level-3 "Watch".
                continue
            level_int = int(level)
            status_label = _LEVEL_LABELS.get(level_int, 'Watch')

            meta = _DIMENSION_META.get(dim_id, {})
            legacy_alias = {
                'Soft Block': 'Watch',
                'Hard Block': 'Warning',
                'Hard Stop': 'Blocked',
            }.get(status_label, status_label)
            meaning = (
                dim_val.get('meaning_override')
                or meta.get(status_label)
                or meta.get(legacy_alias)
                or f'Level {level_int} — {status_label}'
            )

            impact = meta.get('impact', '')
            if level_int == 0:
                recommended_action = meta.get('action_strong', 'Maintain current approach.')
            elif level_int == 1:
                recommended_action = meta.get('action_adequate') or meta.get('action_strong', 'Maintain current approach.')
            elif level_int == 2:
                recommended_action = meta.get('action_watch', 'Monitor this area closely.')
            else:
                recommended_action = meta.get('action_warning', 'Prioritise improvement in this area.')

            entry = dict(dim_val)
            entry.pop('meaning_override', None)
            entry.setdefault('status_label', status_label)
            entry['meaning'] = meaning
            entry['impact_on_route'] = impact
            entry['recommended_action'] = recommended_action or ''
            enriched[dim_id] = entry

        return enriched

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
                    **_overlay_explanation('unknown_hybrid', defn),
                }
            },
        }
