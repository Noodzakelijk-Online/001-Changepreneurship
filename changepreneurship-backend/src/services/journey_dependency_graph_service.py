"""Canonical Venture Building Dependency Graph Service.

Connects Onboarding and Phases 1-7 into a unified Question X -> Question Y graph
without weakening phase gates or silently overwriting founder-entered answers.
Also derives read-only upstream context for Venture Builder components and
prefill defaults for Startup Tools.
"""
from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

CANONICAL_PHASE_IDS: tuple[str, ...] = (
    'self_discovery',
    'idea_discovery',
    'market_research',
    'business_pillars',
    'product_concept_testing',
    'business_development',
    'business_prototype_testing',
)

CANONICAL_PHASE_ORDER: list[dict[str, Any]] = [
    {
        'order': 1,
        'phase_id': 'self_discovery',
        'title': 'Self Discovery & Founder Readiness',
        'section_order': ['idea', 'capacity', 'readiness'],
    },
    {
        'order': 2,
        'phase_id': 'idea_discovery',
        'title': 'Idea Discovery & Concept Definition',
        'section_order': [
            'core-alignment',
            'skills-assessment',
            'problem-identification',
            'market-promise',
            'opportunity-scoring',
            'results',
        ],
    },
    {
        'order': 3,
        'phase_id': 'market_research',
        'title': 'Market Research & Evidence Validation',
        'section_order': [
            'problem-classification',
            'customer-research',
            'stakeholder-mapping',
            'competitive-analysis',
            'market-validation',
            'research-insights',
        ],
    },
    {
        'order': 4,
        'phase_id': 'business_pillars',
        'title': 'Business Pillars & Venture Design',
        'section_order': [
            'customer-segmentation',
            'value-proposition',
            'business-model',
            'financial-planning',
            'operational-strategy',
            'go-to-market',
            'business-plan',
        ],
    },
    {
        'order': 5,
        'phase_id': 'product_concept_testing',
        'title': 'Product Concept Testing',
        'section_order': ['test-design', 'method', 'response', 'evidence', 'results'],
    },
    {
        'order': 6,
        'phase_id': 'business_development',
        'title': 'Business Development & Operating Environment',
        'section_order': [
            'venture-summary',
            'financial-model',
            'go-to-market',
            'operations',
            'risk-roadmap',
            'results',
        ],
    },
    {
        'order': 7,
        'phase_id': 'business_prototype_testing',
        'title': 'Business Prototype Testing',
        'section_order': [
            'traction',
            'conversion',
            'delivery',
            'financial-reality',
            'customer-response',
            'founder-performance',
            'results',
        ],
    },
]

# Declarative edges for documentation, introspection, and API consumers.
JOURNEY_DEPENDENCY_GRAPH: dict[str, dict[str, dict[str, Any]]] = {
    'onboarding': {
        'q_problem': {'upstream': [], 'downstream': ['P1:idea_description', 'P2:problem-experiences', 'P6:bd-s1-1']},
        'q_who': {'upstream': [], 'downstream': ['P1:target_user_description', 'P2:target-customer', 'P3:primary-persona', 'P4:target-segments']},
        'q_evidence': {'upstream': [], 'downstream': ['P1:has_spoken_to_users', 'P3:customer-validation', 'P5:pct-s2-1']},
        'q_runway': {'upstream': [], 'downstream': ['P1:financial_runway_months', 'P4:funding-strategy']},
        'q_time': {'upstream': [], 'downstream': ['P1:weekly_available_hours', 'P3:validation-timeline', 'P4:launch-timeline']},
        'q_fear': {'upstream': [], 'downstream': ['P1:primary_fear', 'P4:risk-register', 'P6:bd-s5-1']},
        'q_regulatory': {'upstream': [], 'downstream': ['P1:legal_restrictions', 'P3:stakeholder-ecosystem', 'P6:bd-s4-1']},
    },
    'self_discovery': {
        'idea_description': {'upstream': ['ONB:q_problem'], 'downstream': ['P2:problem-experiences', 'P5:pct-s1-1', 'P6:bd-s1-1', 'VB:problem_opportunity']},
        'value_proposition': {'upstream': [], 'downstream': ['P2:value-proposition', 'P4:value-proposition-canvas', 'P5:pct-s1-3', 'P6:bd-s1-2', 'VB:value_proposition']},
        'target_user_description': {'upstream': ['ONB:q_who'], 'downstream': ['P2:target-customer', 'P3:primary-persona', 'P4:target-segments', 'VB:customer_system']},
        'weekly_available_hours': {'upstream': ['ONB:q_time'], 'downstream': ['P3:validation-timeline', 'P4:launch-timeline', 'P6:bd-s5-3', 'TOOLS:equity_split']},
        'financial_runway_months': {'upstream': ['ONB:q_runway'], 'downstream': ['P4:venture-financial-model', 'P4:funding-strategy', 'P6:bd-s2-4', 'TOOLS:unit_economics']},
        'has_spoken_to_users': {'upstream': ['ONB:q_evidence'], 'downstream': ['P3:customer-validation', 'P3:validation-methods', 'P5:pct-s2-1']},
        'legal_restrictions': {'upstream': ['ONB:q_regulatory'], 'downstream': ['P3:stakeholder-ecosystem', 'P6:bd-s4-1', 'P6:bd-s4-4', 'VB:legal_compliance', 'TOOLS:startup_formation']},
        'primary_fear': {'upstream': ['ONB:q_fear'], 'downstream': ['P4:risk-register', 'P6:bd-s5-1', 'VB:risk_control_audit']},
        'falsification_criteria': {'upstream': [], 'downstream': ['P3:success-metrics', 'P5:pct-s1-4']},
    },
    'idea_discovery': {
        'problem-experiences': {'upstream': ['ONB:q_problem', 'P1:idea_description'], 'downstream': ['P3:problem-type', 'P3:problem-urgency', 'P5:pct-s1-1', 'P6:bd-s1-1']},
        'problem-observation': {'upstream': ['P2:problem-experiences'], 'downstream': ['P3:problem-urgency', 'P3:primary-persona']},
        'value-proposition': {'upstream': ['P1:value_proposition'], 'downstream': ['P4:value-proposition-canvas', 'P4:unique-selling-proposition', 'P5:pct-s1-3', 'P6:bd-s1-2']},
        'target-customer': {'upstream': ['ONB:q_who', 'P1:target_user_description'], 'downstream': ['P3:primary-persona', 'P4:target-segments', 'P5:pct-s1-2', 'P6:bd-s1-3']},
        'opportunity-criteria': {'upstream': ['P2:problem-experiences', 'P2:value-proposition', 'P2:target-customer'], 'downstream': ['P3:market-validation']},
        'sector_family': {'upstream': ['ONB:q_regulatory'], 'downstream': ['P3:stakeholder-ecosystem', 'P6:bd-s4-1', 'VB:industry_modules']},
    },
    'market_research': {
        'problem-type': {'upstream': ['P2:problem-experiences', 'P2:problem-observation'], 'downstream': ['P4:value-proposition-canvas', 'P5:pct-s2-1']},
        'problem-urgency': {'upstream': ['P2:problem-experiences'], 'downstream': ['P4:segment-priority', 'P5:pct-s1-4']},
        'primary-persona': {'upstream': ['P1:target_user_description', 'P2:target-customer'], 'downstream': ['P4:target-segments', 'P5:pct-s1-2', 'P6:bd-s1-3']},
        'customer-validation': {'upstream': ['P1:has_spoken_to_users'], 'downstream': ['P3:validation-methods', 'P5:pct-s2-1']},
        'stakeholder-ecosystem': {'upstream': ['ONB:q_regulatory', 'P1:legal_restrictions', 'P2:sector_family'], 'downstream': ['P4:key-partnerships', 'P6:bd-s3-4', 'P6:bd-s4-1']},
        'competitor-identification': {'upstream': ['P2:target-customer', 'P3:primary-persona'], 'downstream': ['P3:competitive-advantage', 'P4:unique-selling-proposition', 'P6:bd-s1-4']},
        'competitive-advantage': {'upstream': ['P3:competitor-identification', 'P2:value-proposition'], 'downstream': ['P4:unique-selling-proposition', 'P6:bd-s1-4', 'VB:competition_alternatives']},
        'market-positioning': {'upstream': ['P3:competitive-advantage'], 'downstream': ['P4:unique-selling-proposition', 'P6:bd-s1-4', 'VB:strategy']},
        'validation-methods': {'upstream': ['P3:customer-validation', 'P1:falsification_criteria'], 'downstream': ['P5:pct-s2-1']},
        'success-metrics': {'upstream': ['P1:falsification_criteria'], 'downstream': ['P5:pct-s1-4']},
        'validation-timeline': {'upstream': ['P1:weekly_available_hours'], 'downstream': ['P4:launch-timeline']},
    },
    'business_pillars': {
        'target-segments': {'upstream': ['P2:target-customer', 'P3:primary-persona'], 'downstream': ['P4:segment-priority', 'P5:pct-s1-2', 'P6:bd-s1-3']},
        'segment-priority': {'upstream': ['P4:target-segments', 'P3:problem-urgency'], 'downstream': ['P5:pct-s1-2', 'P6:bd-s3-1']},
        'value-proposition-canvas': {'upstream': ['P2:value-proposition', 'P3:primary-persona'], 'downstream': ['P5:pct-s1-3', 'P6:bd-s1-2']},
        'unique-selling-proposition': {'upstream': ['P2:value-proposition', 'P3:competitive-advantage', 'P3:market-positioning'], 'downstream': ['P5:pct-s1-3', 'P6:bd-s1-2', 'P6:bd-s1-4']},
        'business-model-canvas': {'upstream': ['P4:target-segments', 'P4:value-proposition-canvas'], 'downstream': ['P6:bd-s1-1', 'VB:economic_model']},
        'revenue-model': {'upstream': ['P3:market-data'], 'downstream': ['P6:bd-s2-1', 'P6:bd-s2-2']},
        'financial-projections': {'upstream': ['P1:financial_runway_months', 'P4:venture-financial-model'], 'downstream': ['P6:bd-s2-3', 'P7:pt-s4-1', 'P7:pt-s4-2']},
        'venture-financial-model': {'upstream': ['P1:liquid_savings', 'P1:venture_experiment_budget'], 'downstream': ['P4:financial-projections', 'P6:bd-s2-4', 'P7:pt-s4-1', 'TOOLS:unit_economics']},
        'risk-register': {'upstream': ['ONB:q_fear', 'P1:primary_fear'], 'downstream': ['P6:bd-s5-1', 'P6:bd-s5-2', 'VB:risk_control_audit']},
        'funding-strategy': {'upstream': ['P1:financial_runway_months', 'P1:income_stable'], 'downstream': ['P6:bd-s2-4', 'TOOLS:startup_formation']},
        'key-resources': {'upstream': ['P1:domain_skill_level', 'P1:has_technical_cofounder', 'P2:current-skills'], 'downstream': ['P6:bd-s4-2', 'P6:bd-s4-4', 'VB:operations']},
        'key-partnerships': {'upstream': ['P3:stakeholder-ecosystem'], 'downstream': ['P6:bd-s3-4']},
        'customer-acquisition': {'upstream': ['P3:primary-persona', 'P4:segment-priority'], 'downstream': ['P6:bd-s3-1', 'TOOLS:growth_strategy']},
        'marketing-channels': {'upstream': ['P4:customer-acquisition'], 'downstream': ['P6:bd-s3-2', 'VB:channels', 'VB:marketing']},
        'launch-timeline': {'upstream': ['P1:weekly_available_hours', 'P3:validation-timeline'], 'downstream': ['P6:bd-s3-3', 'P6:bd-s5-3']},
    },
    'product_concept_testing': {
        'pct-s1-1': {'upstream': ['P2:problem-experiences', 'P4:value-proposition-canvas'], 'downstream': ['P5:pct-s2-4', 'P6:bd-s1-1']},
        'pct-s1-2': {'upstream': ['P4:segment-priority', 'P3:primary-persona'], 'downstream': ['P6:bd-s1-3']},
        'pct-s1-3': {'upstream': ['P4:unique-selling-proposition', 'P2:value-proposition'], 'downstream': ['P6:bd-s1-2']},
        'pct-s1-4': {'upstream': ['P1:falsification_criteria', 'P3:success-metrics'], 'downstream': ['P5:pct-s4-3']},
        'pct-s2-1': {'upstream': ['P3:customer-validation', 'P3:validation-methods'], 'downstream': ['P7:pt-s2-1']},
        'pct-s2-2': {'upstream': [], 'downstream': ['P5:pct-s3-5']},
        'pct-s2-4': {'upstream': ['P5:pct-s1-1'], 'downstream': ['P6:bd-s3-1']},
        'pct-s3-5': {'upstream': ['P5:pct-s2-2'], 'downstream': ['P5:pct-s4-3', 'P7:pt-s1-1']},
        'pct-s4-1': {'upstream': [], 'downstream': ['P6:bd-s1-2']},
        'pct-s4-4': {'upstream': ['P5:pct-s3-3', 'P5:pct-s4-2'], 'downstream': ['P6:bd-s1-1', 'P6:bd-s1-2']},
    },
    'business_development': {
        'bd-s1-1': {'upstream': ['P2:idea_clarified', 'P5:pct-s1-1', 'P5:pct-s4-4'], 'downstream': ['P7:pt-s3-1', 'VB:value_proposition']},
        'bd-s1-2': {'upstream': ['P4:unique-selling-proposition', 'P5:pct-s4-1'], 'downstream': ['P5:pct-s1-3', 'VB:value_proposition']},
        'bd-s1-3': {'upstream': ['P4:segment-priority', 'P5:pct-s1-2'], 'downstream': ['P7:pt-s5-1', 'VB:customer_system']},
        'bd-s1-4': {'upstream': ['P3:competitive-advantage', 'P3:market-positioning', 'P4:unique-selling-proposition'], 'downstream': ['VB:competition_alternatives']},
        'bd-s2-1': {'upstream': ['P4:revenue-model'], 'downstream': ['P7:pt-s4-1', 'VB:economic_model']},
        'bd-s2-2': {'upstream': ['P3:estimated_price_range', 'P4:revenue-model'], 'downstream': ['P7:pt-s4-1']},
        'bd-s2-3': {'upstream': ['P4:financial-projections', 'P4:venture-financial-model'], 'downstream': ['P7:pt-s4-2']},
        'bd-s2-4': {'upstream': ['P1:financial_runway_months', 'P4:funding-strategy'], 'downstream': ['VB:finance_capital']},
        'bd-s3-1': {'upstream': ['P4:customer-acquisition', 'P4:segment-priority'], 'downstream': ['P7:pt-s2-1']},
        'bd-s3-2': {'upstream': ['P4:marketing-channels'], 'downstream': ['VB:channels', 'VB:marketing']},
        'bd-s3-3': {'upstream': ['P4:launch-timeline'], 'downstream': ['P6:bd-s5-3']},
        'bd-s3-4': {'upstream': ['P4:key-partnerships', 'P3:stakeholder-ecosystem'], 'downstream': ['VB:external_relationships']},
        'bd-s4-1': {'upstream': ['ONB:q_regulatory', 'P1:legal_restrictions', 'P2:sector_family'], 'downstream': ['VB:legal_compliance', 'TOOLS:startup_formation']},
        'bd-s4-2': {'upstream': ['P4:key-resources'], 'downstream': ['P7:pt-s3-1', 'VB:operations']},
        'bd-s4-4': {'upstream': ['P1:legal_restrictions', 'P1:has_relevant_mentor', 'P4:key-resources'], 'downstream': ['P7:pt-s6-2']},
        'bd-s5-1': {'upstream': ['P1:primary_fear', 'P4:risk-register'], 'downstream': ['P6:bd-s5-2', 'VB:risk_control_audit']},
        'bd-s5-2': {'upstream': ['P6:bd-s5-1', 'P4:risk-register'], 'downstream': ['VB:risk_control_audit']},
        'bd-s5-3': {'upstream': ['P1:weekly_available_hours', 'P6:bd-s3-3'], 'downstream': ['P7:pt-s6-1', 'POST:roadmap']},
        'bd-s5-4': {'upstream': ['P6:bd-s5-3'], 'downstream': ['POST:roadmap']},
        'bd-s5-5': {'upstream': ['P6:bd-s5-4'], 'downstream': ['POST:roadmap']},
    },
    'business_prototype_testing': {
        'pt-s1-1': {'upstream': ['P1:paying_customers_exist', 'P5:pct-s3-5'], 'downstream': ['P7:pt-s1-2', 'POST:decision']},
        'pt-s1-2': {'upstream': ['P7:pt-s1-1'], 'downstream': ['POST:decision']},
        'pt-s2-1': {'upstream': ['P5:pct-s2-2', 'P6:bd-s3-1'], 'downstream': ['P7:pt-s2-2']},
        'pt-s2-2': {'upstream': ['P7:pt-s2-1'], 'downstream': ['P7:pt-s4-1']},
        'pt-s3-1': {'upstream': ['P6:bd-s4-2'], 'downstream': ['POST:decision']},
        'pt-s4-1': {'upstream': ['P4:financial-projections', 'P4:venture-financial-model', 'P6:bd-s2-1'], 'downstream': ['POST:decision']},
        'pt-s4-2': {'upstream': ['P4:financial-projections', 'P4:venture-financial-model', 'P6:bd-s2-3'], 'downstream': ['POST:decision']},
        'pt-s6-1': {'upstream': ['P6:bd-s5-3', 'P1:weekly_available_hours'], 'downstream': ['POST:decision']},
    },
}

_REGULATED_SECTORS = frozenset({
    'health_wellness_care',
    'finance_insurance_accounting_fintech',
    'legal_compliance_governance',
    'biotech_life_sciences',
    'energy_cleantech_utilities',
})

_EVIDENCE_TO_PHASE1 = {
    'none': 'no',
    'personalExperience': 'no_but_know_them',
    'customerConversations': 'yes_briefly',
    'validated': 'yes_multiple',
}

_RUNWAY_BAND_TO_MONTHS = {
    'none': 0,
    'underThreeMonths': 2,
    'threeToSixMonths': 4,
    'sixPlusMonths': 9,
}

_TIME_BAND_TO_HOURS = {
    'none': 2,
    'underFiveHours': 4,
    'fiveToFifteenHours': 10,
    'fifteenPlusHours': 20,
}


def _clean_text(value: Any, max_len: int = 500) -> str:
    if value is None:
        return ''
    if isinstance(value, str):
        return value.strip()[:max_len]
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    if isinstance(value, list):
        parts = []
        for item in value[:3]:
            if isinstance(item, dict):
                title = str(item.get('title') or item.get('risk') or item.get('label') or '').strip()
                desc = str(item.get('description') or item.get('mitigation') or '').strip()
                combined = ' — '.join(p for p in (title, desc) if p)
                if combined:
                    parts.append(combined)
            elif item not in (None, ''):
                parts.append(str(item).strip())
        return '; '.join(parts)[:max_len]
    if isinstance(value, dict):
        parts = [f"{k}: {v}" for k, v in value.items() if v not in (None, '', [], {})]
        return ' | '.join(parts)[:max_len]
    return str(value)[:max_len]


def _to_float(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool) or value == '':
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_int(value: Any) -> Optional[int]:
    if value is None or isinstance(value, bool) or value == '':
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _item(source_phase: str, source_id: str, label: str, value: Any) -> Optional[dict[str, Any]]:
    text = _clean_text(value)
    if not text:
        return None
    return {
        'phase': source_phase,
        'source_id': source_id,
        'label': label,
        'value': text,
    }


class JourneyDependencyGraphService:
    """Computes read-only cross-phase context, prefill suggestions, and checks."""

    def build_user_context(self, user_id: int) -> Dict[str, Any]:
        """Return full dependency context across Onboarding, Phases 1-7, Builder & Tools."""
        stages = self._load_stages(user_id)
        phase_links = {
            phase_id: self._build_phase_links_from_stages(stages, phase_id)
            for phase_id in CANONICAL_PHASE_IDS
        }
        knowledge_graph: Dict[str, Any] = {}
        try:
            from src.services.knowledge_graph_engine import KnowledgeGraphEngine
            kg = KnowledgeGraphEngine().evaluate_graph(user_id, preloaded_stages=stages)
            knowledge_graph = {
                'knowledge_graph_version': kg['knowledge_graph_version'],
                'summary': kg['summary'],
                'computed_formulas': kg['computed_formulas'],
                'stale_nodes': kg['stale_nodes'],
                'cross_phase_contradictions': kg['cross_phase_contradictions'],
                'node_index': kg['node_index'],
            }
        except Exception as exc:
            logger.warning(
                'KnowledgeGraphEngine enrichment skipped in build_user_context (error_type=%s)',
                type(exc).__name__,
            )
        return {
            'dependency_graph_version': '3.0',
            'canonical_phase_order': CANONICAL_PHASE_ORDER,
            'stages': stages,
            'phase_links': phase_links,
            'venture_builder_seed': self._build_venture_builder_seed(stages),
            'startup_tools_prefill': self._build_startup_tools_prefill(stages),
            'knowledge_graph': knowledge_graph,
        }

    def build_phase_links(self, user_id: int, phase_id: str) -> Dict[str, Any]:
        """Return targeted upstream links, prefill drafts, and checks for one phase."""
        stages = self._load_stages(user_id)
        payload = self._build_phase_links_from_stages(stages, phase_id)
        try:
            from src.services.knowledge_graph_engine import KnowledgeGraphEngine
            kg = KnowledgeGraphEngine().evaluate_graph(user_id, preloaded_stages=stages)
            phase_num = CANONICAL_PHASE_IDS.index(phase_id) + 1
            prefix = f'P{phase_num}:'
            payload['dependency_graph_version'] = '3.0'
            payload['knowledge_nodes'] = {
                nid: entry
                for nid, entry in kg['node_index'].items()
                if nid.startswith(prefix)
            }
            payload['stale_nodes'] = [s for s in kg['stale_nodes'] if s['node_id'].startswith(prefix)]
        except Exception as exc:
            logger.warning(
                'KnowledgeGraphEngine enrichment skipped in build_phase_links (error_type=%s)',
                type(exc).__name__,
            )
        return payload

    # ── Data collection across canonical tables ──────────────────────────────

    def _load_stages(self, user_id: int) -> Dict[str, Any]:
        from src.models.onboarding import OnboardingSnapshot
        from src.models.founder_profile import FounderReadinessProfile
        from src.models.venture_record import VentureRecord
        from src.models.market_research import MarketContext, CompetitorEntry, MarketValidityReport
        from src.models.business_pillars import BusinessPillarsData, BusinessPillarsBlueprint
        from src.models.concept_testing import ConceptTestData, ConceptTestResult
        from src.models.business_development import BusinessDevData, VentureEnvironment
        from src.models.prototype_testing import PrototypeTestData, PrototypeTestResult
        from src.models.ecosystem import EvidenceLedgerEntry
        from src.models.assessment import Assessment, AssessmentResponse

        stages: dict[str, Any] = {
            'onboarding': {},
            'phase_1': {},
            'phase_2': {},
            'phase_3': {},
            'phase_4': {},
            'phase_5': {},
            'phase_6': {},
            'phase_7': {},
        }

        # Stage 0: Onboarding
        snap = (
            OnboardingSnapshot.query
            .filter_by(user_id=user_id)
            .order_by(OnboardingSnapshot.id.desc())
            .first()
        )
        if snap:
            raw_intake = snap.raw_intake if isinstance(snap.raw_intake, dict) else {}
            answers = raw_intake.get('answers') if isinstance(raw_intake.get('answers'), dict) else dict(raw_intake)
            if snap.problem_statement and not answers.get('q_problem'):
                answers['q_problem'] = snap.problem_statement
            if snap.target_user and not answers.get('q_who'):
                answers['q_who'] = snap.target_user
            if snap.existing_evidence and not answers.get('q_evidence'):
                answers['q_evidence'] = snap.existing_evidence
            if snap.runway_months and not answers.get('q_runway'):
                answers['q_runway'] = snap.runway_months
            if snap.time_per_week and not answers.get('q_time'):
                answers['q_time'] = snap.time_per_week
            stages['onboarding'] = {
                'completed': bool(snap.completed),
                'starting_point': snap.starting_point,
                'recommended_phase': snap.recommended_starting_phase,
                'answers': answers,
            }

        # Phase 1: FounderReadinessProfile
        frp = (
            FounderReadinessProfile.query
            .filter_by(user_id=user_id)
            .order_by(FounderReadinessProfile.id.desc())
            .first()
        )
        if frp:
            raw_ai = frp.raw_ai_analysis if isinstance(frp.raw_ai_analysis, dict) else {}
            macro = frp.macro_dimension_assessments if isinstance(frp.macro_dimension_assessments, dict) else {}
            pulse = macro.get('_enablement_pulse') if isinstance(macro.get('_enablement_pulse'), dict) else {}
            runway_snap = raw_ai.get('runway_snapshot') if isinstance(raw_ai.get('runway_snapshot'), dict) else {}
            p1_inputs = raw_ai.get('_phase1_inputs') if isinstance(raw_ai.get('_phase1_inputs'), dict) else {}
            stages['phase_1'] = {
                'overall_readiness_level': frp.overall_readiness_level,
                'recommended_route': frp.recommended_route,
                'financial_readiness_score': frp.financial_readiness_score,
                'idea_clarity_score': frp.idea_clarity_score,
                'active_blockers': frp.active_blockers if isinstance(frp.active_blockers, list) else [],
                'runway_months': pulse.get('financial_runway_months') if pulse.get('financial_runway_months') is not None else runway_snap.get('runway_months'),
                'liquid_savings': pulse.get('liquid_savings') if pulse.get('liquid_savings') is not None else runway_snap.get('liquid_savings'),
                'monthly_essential_burn': pulse.get('monthly_essential_burn') if pulse.get('monthly_essential_burn') is not None else runway_snap.get('monthly_essential_burn'),
                'monthly_outside_income': pulse.get('monthly_outside_income') if pulse.get('monthly_outside_income') is not None else runway_snap.get('monthly_outside_income'),
                'venture_experiment_budget': pulse.get('venture_experiment_budget') if pulse.get('venture_experiment_budget') is not None else runway_snap.get('venture_experiment_budget'),
                'income_stable': pulse.get('income_stable') if pulse.get('income_stable') is not None else runway_snap.get('income_stable'),
                'weekly_available_hours': p1_inputs.get('weekly_available_hours') if p1_inputs.get('weekly_available_hours') is not None else pulse.get('weekly_available_hours'),
                'has_non_compete': bool(p1_inputs.get('has_non_compete') or pulse.get('has_non_compete')),
                'employer_ip_risk': bool(p1_inputs.get('employer_ip_risk') or pulse.get('employer_ip_risk')),
                'immigration_restriction': bool(p1_inputs.get('immigration_restriction')),
                'has_technical_cofounder': p1_inputs.get('has_technical_cofounder'),
                'has_relevant_mentor': p1_inputs.get('has_relevant_mentor'),
                'using_nocode_tools': p1_inputs.get('using_nocode_tools'),
                'domain_skill_level': p1_inputs.get('domain_skill_level'),
                'relevant_experience_years': p1_inputs.get('relevant_experience_years'),
                'has_spoken_to_users': p1_inputs.get('has_spoken_to_users') or pulse.get('has_spoken_to_users'),
                'paying_customers_exist': pulse.get('paying_customers_exist'),
                'inputs': p1_inputs,
            }

        # Active Venture (Phase 2)
        venture = (
            VentureRecord.query
            .filter_by(user_id=user_id, is_active=True)
            .order_by(VentureRecord.version.desc(), VentureRecord.id.desc())
            .first()
        )
        venture_id = venture.id if venture else None

        def _assessment_map(phase_key: str) -> dict[str, Any]:
            assessment = (
                Assessment.query
                .filter_by(user_id=user_id, phase_id=phase_key)
                .order_by(Assessment.started_at.desc(), Assessment.id.desc())
                .first()
            )
            if not assessment:
                return {}
            rows = AssessmentResponse.query.filter_by(assessment_id=assessment.id).all()
            return {row.question_id: row.get_response_value() for row in rows}

        p2_responses = _assessment_map('idea_discovery')
        p3_responses = _assessment_map('market_research')
        p4_responses = _assessment_map('business_pillars')

        if venture or p2_responses:
            stages['phase_2'] = {
                'venture_id': venture_id,
                'status': venture.status if venture else None,
                'idea_raw': venture.idea_raw if venture else p2_responses.get('problem-experiences'),
                'idea_clarified': venture.idea_clarified if venture else None,
                'problem_statement': (venture.problem_statement if venture else None) or p2_responses.get('problem-experiences'),
                'target_user_hypothesis': (venture.target_user_hypothesis if venture else None) or p2_responses.get('target-customer'),
                'value_proposition': (venture.value_proposition if venture else None) or p2_responses.get('value-proposition'),
                'sector_family': (venture.sector if venture else None) or p2_responses.get('sector_family'),
                'venture_type': venture.venture_type if venture else None,
                'assumptions': venture.assumptions if (venture and isinstance(venture.assumptions, list)) else [],
                'responses': p2_responses,
            }

        # Phase 3
        market_ctx = (
            MarketContext.query.filter_by(user_id=user_id, venture_id=venture_id).order_by(MarketContext.id.desc()).first()
            or MarketContext.query.filter_by(user_id=user_id).order_by(MarketContext.id.desc()).first()
        )
        competitors_q = CompetitorEntry.query.filter_by(user_id=user_id)
        if venture_id is not None:
            competitors = competitors_q.filter_by(venture_id=venture_id).all() or competitors_q.all()
        else:
            competitors = competitors_q.all()
        mvr = (
            MarketValidityReport.query.filter_by(user_id=user_id, venture_id=venture_id).order_by(MarketValidityReport.id.desc()).first()
            if venture_id else None
        )
        ev_q = EvidenceLedgerEntry.query.filter_by(user_id=user_id)
        if venture_id is not None:
            ev_rows = ev_q.filter((EvidenceLedgerEntry.venture_id == venture_id) | (EvidenceLedgerEntry.venture_id.is_(None))).all()
        else:
            ev_rows = ev_q.all()
        direct_ev = [e for e in ev_rows if not e.is_stale and e.strength in ('DIRECT', 'BEHAVIORAL')]

        stages['phase_3'] = {
            'target_segment': market_ctx.target_segment if market_ctx else None,
            'willingness_to_pay': market_ctx.willingness_to_pay if market_ctx else None,
            'estimated_price_range': market_ctx.estimated_price_range if market_ctx else None,
            'pain_intensity': market_ctx.pain_intensity if market_ctx else None,
            'competitors': [c.to_dict() for c in competitors[:5]],
            'validity_score': (mvr.report_data or {}).get('validity_score') if (mvr and isinstance(mvr.report_data, dict)) else None,
            'final_recommendation': (mvr.report_data or {}).get('final_recommendation') if (mvr and isinstance(mvr.report_data, dict)) else None,
            'evidence_count': len(ev_rows),
            'direct_evidence_count': len(direct_ev),
            'responses': p3_responses,
        }

        # Phase 4
        pillars_row = (
            BusinessPillarsData.query.filter_by(user_id=user_id, venture_id=venture_id).first()
            or BusinessPillarsData.query.filter_by(user_id=user_id).first()
        )
        bp_row = (
            BusinessPillarsBlueprint.query.filter_by(user_id=user_id, venture_id=venture_id).order_by(BusinessPillarsBlueprint.id.desc()).first()
            if venture_id else BusinessPillarsBlueprint.query.filter_by(user_id=user_id).order_by(BusinessPillarsBlueprint.id.desc()).first()
        )
        pillars_dict = dict(pillars_row.pillars) if (pillars_row and isinstance(pillars_row.pillars, dict)) else {}
        bp_data = dict(bp_row.blueprint_data) if (bp_row and isinstance(bp_row.blueprint_data, dict)) else {}
        stages['phase_4'] = {
            'pillars': pillars_dict,
            'blueprint': bp_data,
            'coherence_score': bp_row.coherence_score if bp_row else None,
            'responses': p4_responses,
        }

        # Phase 5
        c_data = (
            ConceptTestData.query.filter_by(user_id=user_id, venture_id=venture_id).first()
            or ConceptTestData.query.filter_by(user_id=user_id).first()
        )
        c_res = (
            ConceptTestResult.query.filter_by(user_id=user_id, venture_id=venture_id).order_by(ConceptTestResult.generated_at.desc()).first()
            if venture_id else ConceptTestResult.query.filter_by(user_id=user_id).order_by(ConceptTestResult.generated_at.desc()).first()
        )
        stages['phase_5'] = {
            'responses': dict(c_data.responses) if (c_data and isinstance(c_data.responses, dict)) else {},
            'adoption_signal': c_res.adoption_signal if c_res else None,
            'decision': c_res.decision if c_res else None,
            'result': c_res.result_data if (c_res and isinstance(c_res.result_data, dict)) else {},
        }

        # Phase 6
        bd_data = (
            BusinessDevData.query.filter_by(user_id=user_id, venture_id=venture_id).first()
            or BusinessDevData.query.filter_by(user_id=user_id).first()
        )
        env_row = (
            VentureEnvironment.query.filter_by(user_id=user_id, venture_id=venture_id).order_by(VentureEnvironment.id.desc()).first()
            if venture_id else VentureEnvironment.query.filter_by(user_id=user_id).order_by(VentureEnvironment.id.desc()).first()
        )
        stages['phase_6'] = {
            'responses': dict(bd_data.responses) if (bd_data and isinstance(bd_data.responses, dict)) else {},
            'readiness_score': env_row.readiness_score if env_row else None,
            'decision': env_row.decision if env_row else None,
            'environment': env_row.environment_data if (env_row and isinstance(env_row.environment_data, dict)) else {},
        }

        # Phase 7
        pt_data = (
            PrototypeTestData.query.filter_by(user_id=user_id, venture_id=venture_id).first()
            or PrototypeTestData.query.filter_by(user_id=user_id).first()
        )
        pt_res = (
            PrototypeTestResult.query.filter_by(user_id=user_id, venture_id=venture_id).order_by(PrototypeTestResult.generated_at.desc()).first()
            if venture_id else PrototypeTestResult.query.filter_by(user_id=user_id).order_by(PrototypeTestResult.generated_at.desc()).first()
        )
        stages['phase_7'] = {
            'responses': dict(pt_data.responses) if (pt_data and isinstance(pt_data.responses, dict)) else {},
            'scale_readiness': pt_res.scale_readiness if pt_res else None,
            'scale_score': pt_res.scale_score if pt_res else None,
            'decision': pt_res.decision if pt_res else None,
            'report': pt_res.result_data if (pt_res and isinstance(pt_res.result_data, dict)) else {},
        }

        return stages

    # ── Per-phase question link synthesis ────────────────────────────────────

    def _build_phase_links_from_stages(self, stages: dict[str, Any], phase_id: str) -> Dict[str, Any]:
        onb = stages.get('onboarding') or {}
        onb_ans = onb.get('answers') or {}
        p1 = stages.get('phase_1') or {}
        p1_in = p1.get('inputs') or {}
        p2 = stages.get('phase_2') or {}
        p2_r = p2.get('responses') or {}
        p3 = stages.get('phase_3') or {}
        p3_r = p3.get('responses') or {}
        p4 = stages.get('phase_4') or {}
        p4_r = p4.get('responses') or {}
        p4_p = p4.get('pillars') or {}
        p4_bp = p4.get('blueprint') or {}
        p5 = stages.get('phase_5') or {}
        p5_r = p5.get('responses') or {}
        p6 = stages.get('phase_6') or {}
        p6_r = p6.get('responses') or {}
        p7 = stages.get('phase_7') or {}
        p7_r = p7.get('responses') or {}

        questions: dict[str, dict[str, Any]] = {}
        graph_spec = JOURNEY_DEPENDENCY_GRAPH.get(phase_id, {})

        def register(qid: str, upstream: list[Optional[dict[str, Any]]], prefill: Any = None, checks: list[str] | None = None):
            clean_up = [u for u in upstream if u is not None]
            questions[qid] = {
                'upstream': clean_up,
                'downstream': graph_spec.get(qid, {}).get('downstream', []),
                'suggested_prefill': prefill if prefill not in (None, '', [], {}) else None,
                'consistency_checks': [c for c in (checks or []) if c],
            }

        problem_text = (
            p2.get('problem_statement')
            or p1_in.get('idea_description')
            or onb_ans.get('q_problem')
        )
        target_text = (
            p4_r.get('segment-priority')
            or p3_r.get('primary-persona')
            or p3.get('target_segment')
            or p2.get('target_user_hypothesis')
            or p1_in.get('target_user_description')
            or onb_ans.get('q_who')
        )
        val_prop_text = (
            p4_r.get('unique-selling-proposition')
            or p4_p.get('value_proposition')
            or p2.get('value_proposition')
            or p1_in.get('value_proposition')
        )
        runway_months = p1.get('runway_months')
        is_regulated = (
            onb_ans.get('q_regulatory') == 'yes'
            or p2.get('sector_family') in _REGULATED_SECTORS
            or p1.get('has_non_compete')
            or p1.get('employer_ip_risk')
            or p1.get('immigration_restriction')
        )

        if phase_id == 'self_discovery':
            register('idea_description', [_item('Onboarding', 'q_problem', 'Initial idea / problem', onb_ans.get('q_problem'))], prefill=onb_ans.get('q_problem'))
            register('target_user_description', [_item('Onboarding', 'q_who', 'Initial target user', onb_ans.get('q_who'))], prefill=onb_ans.get('q_who'))
            register('primary_fear', [_item('Onboarding', 'q_fear', 'Primary risk / fear', onb_ans.get('q_fear'))], prefill=onb_ans.get('q_fear'))
            register('has_spoken_to_users', [_item('Onboarding', 'q_evidence', 'Starting evidence level', onb_ans.get('q_evidence'))], prefill=_EVIDENCE_TO_PHASE1.get(onb_ans.get('q_evidence')))
            register('financial_runway_months', [_item('Onboarding', 'q_runway', 'Runway estimate', onb_ans.get('q_runway'))], prefill=_RUNWAY_BAND_TO_MONTHS.get(onb_ans.get('q_runway')))
            register('weekly_available_hours', [_item('Onboarding', 'q_time', 'Weekly time band', onb_ans.get('q_time'))], prefill=_TIME_BAND_TO_HOURS.get(onb_ans.get('q_time')))
            legal_check = 'Onboarding flagged a potentially regulated or high-risk sector — review legal/IP restrictions carefully.' if onb_ans.get('q_regulatory') in ('yes', 'unsure') else None
            register('legal_restrictions', [_item('Onboarding', 'q_regulatory', 'Regulatory sector check', onb_ans.get('q_regulatory'))], checks=[legal_check])

        elif phase_id == 'idea_discovery':
            register('problem-experiences', [_item('Onboarding', 'q_problem', 'Onboarding problem', onb_ans.get('q_problem')), _item('Phase 1', 'idea_description', 'Phase 1 concept', p1_in.get('idea_description'))], prefill=p1_in.get('idea_description') or onb_ans.get('q_problem'))
            register('value-proposition', [_item('Phase 1', 'value_proposition', 'Phase 1 value proposition', p1_in.get('value_proposition'))], prefill=p1_in.get('value_proposition'))
            register('target-customer', [_item('Onboarding', 'q_who', 'Onboarding audience', onb_ans.get('q_who')), _item('Phase 1', 'target_user_description', 'Phase 1 target user', p1_in.get('target_user_description'))], prefill=p1_in.get('target_user_description') or onb_ans.get('q_who'))
            cap_warn = None
            if p1.get('domain_skill_level') is not None and (p1.get('domain_skill_level') or 0) <= 1 and not p1.get('has_technical_cofounder'):
                cap_warn = 'Phase 1 recorded low domain skill without a technical co-founder — factor delivery feasibility into your sector choice.'
            register('sector_family', [_item('Onboarding', 'q_regulatory', 'Regulatory exposure', onb_ans.get('q_regulatory'))], checks=[cap_warn])

        elif phase_id == 'market_research':
            register('problem-type', [_item('Phase 1', 'idea_description', 'Idea framing', p1_in.get('idea_description')), _item('Phase 2', 'problem-experiences', 'Validated problem notes', p2.get('problem_statement'))])
            register('problem-urgency', [_item('Phase 2', 'problem-experiences', 'Problem experience', p2.get('problem_statement'))])
            register('primary-persona', [_item('Phase 1', 'target_user_description', 'Initial user', p1_in.get('target_user_description')), _item('Phase 2', 'target-customer', 'Target customer', p2.get('target_user_hypothesis'))], prefill=p2.get('target_user_hypothesis') or p1_in.get('target_user_description'))
            register('customer-validation', [_item('Phase 1', 'has_spoken_to_users', 'Prior user contact', p1.get('has_spoken_to_users'))])
            reg_warn = 'Upstream legal/regulatory constraints detected (Onboarding/Phase 1/Sector). Explicitly document regulators and compliance gates.' if is_regulated else None
            register('stakeholder-ecosystem', [_item('Phase 2', 'sector_family', 'Sector', p2.get('sector_family')), _item('Onboarding', 'q_regulatory', 'Regulatory indicator', onb_ans.get('q_regulatory'))], checks=[reg_warn])
            register('competitive-advantage', [_item('Phase 2', 'value-proposition', 'Value proposition', p2.get('value_proposition'))], prefill=p2.get('value_proposition'))
            register('validation-methods', [_item('Phase 1', 'falsification_criteria', 'Falsification test criteria', p1_in.get('falsification_criteria')), _item('Phase 3', 'customer-validation', 'Chosen validation focus', p3_r.get('customer-validation'))], prefill=p1_in.get('falsification_criteria'))
            register('success-metrics', [_item('Phase 1', 'falsification_criteria', 'What would prove this wrong', p1_in.get('falsification_criteria'))])
            time_warn = None
            weekly_hrs = _to_float(p1.get('weekly_available_hours'))
            if weekly_hrs is not None and weekly_hrs < 8 and p3_r.get('validation-timeline') == '1-month':
                time_warn = f'With {weekly_hrs:.0f}h/week available from Phase 1, a 1-month validation timeline is aggressive.'
            register('validation-timeline', [_item('Phase 1', 'weekly_available_hours', 'Weekly capacity', f"{weekly_hrs:.0f}h/week" if weekly_hrs is not None else None)], checks=[time_warn])

        elif phase_id == 'business_pillars':
            register('target-segments', [_item('Phase 2', 'target-customer', 'Target customer', p2.get('target_user_hypothesis')), _item('Phase 3', 'primary-persona', 'Primary persona', p3_r.get('primary-persona'))])
            register('segment-priority', [_item('Phase 4', 'target-segments', 'Entered segments', p4_r.get('target-segments')), _item('Phase 3', 'problem-urgency', 'Problem urgency', p3_r.get('problem-urgency'))])
            register('value-proposition-canvas', [_item('Phase 2', 'value-proposition', 'Core promise', p2.get('value_proposition')), _item('Phase 3', 'primary-persona', 'Primary persona', p3_r.get('primary-persona'))], prefill=p2.get('value_proposition'))
            register('unique-selling-proposition', [_item('Phase 2', 'value-proposition', 'Value proposition', p2.get('value_proposition')), _item('Phase 3', 'competitive-advantage', 'Competitive advantage', p3_r.get('competitive-advantage')), _item('Phase 3', 'market-positioning', 'Positioning', p3_r.get('market-positioning'))], prefill=p3_r.get('competitive-advantage') or p2.get('value_proposition'))
            register('revenue-model', [_item('Phase 3', 'estimated_price_range', 'Estimated price range', p3.get('estimated_price_range')), _item('Phase 3', 'willingness_to_pay', 'Willingness to pay', p3.get('willingness_to_pay'))])
            starting_cash = _to_float(p1.get('liquid_savings')) or _to_float(p1.get('venture_experiment_budget'))
            register('venture-financial-model', [_item('Phase 1', 'liquid_savings', 'Personal liquid savings', p1.get('liquid_savings')), _item('Phase 1', 'venture_experiment_budget', 'Experiment budget', p1.get('venture_experiment_budget')), _item('Phase 1', 'financial_runway_months', 'Runway months', runway_months)], prefill={'starting_cash_available': str(int(starting_cash)) if starting_cash is not None else ''})
            runway_warn = None
            if runway_months is not None and _to_float(runway_months) < 3 and not p1.get('income_stable'):
                runway_warn = f'Phase 1 shows {runway_months}m runway without stable outside income — pure bootstrapping carries high crunch risk.'
            register('funding-strategy', [_item('Phase 1', 'financial_runway_months', 'Effective runway', f"{runway_months}m" if runway_months is not None else None), _item('Phase 1', 'income_stable', 'Outside income stability', 'Stable' if p1.get('income_stable') else ('Unstable' if p1.get('income_stable') is False else None))], checks=[runway_warn])
            register('risk-register', [_item('Phase 1', 'primary_fear', 'Founder primary concern', p1_in.get('primary_fear'))], prefill=[{'risk': p1_in.get('primary_fear'), 'likelihood': '3', 'impact': '4', 'mitigation': ''}] if p1_in.get('primary_fear') else None)
            register('key-partnerships', [_item('Phase 3', 'stakeholder-ecosystem', 'Stakeholder map', p3_r.get('stakeholder-ecosystem'))])
            register('customer-acquisition', [_item('Phase 3', 'primary-persona', 'Primary persona', p3_r.get('primary-persona')), _item('Phase 4', 'segment-priority', 'Priority segment', p4_r.get('segment-priority'))])

        elif phase_id == 'product_concept_testing':
            register('pct-s1-1', [_item('Phase 2', 'problem_statement', 'Core problem', p2.get('problem_statement')), _item('Phase 4', 'value-proposition-canvas', 'Value proposition canvas', p4_r.get('value-proposition-canvas') or p4_p.get('value_proposition'))], prefill=p2.get('idea_clarified') or p2.get('problem_statement'))
            register('pct-s1-2', [_item('Phase 4', 'segment-priority', 'Priority segment', p4_r.get('segment-priority')), _item('Phase 3', 'primary-persona', 'Primary persona', p3_r.get('primary-persona'))], prefill=target_text)
            register('pct-s1-3', [_item('Phase 4', 'unique-selling-proposition', 'Phase 4 USP', val_prop_text)], prefill=val_prop_text)
            register('pct-s1-4', [_item('Phase 1', 'falsification_criteria', 'Falsification criteria', p1_in.get('falsification_criteria')), _item('Phase 3', 'success-metrics', 'Market research metrics', p3_r.get('success-metrics'))], prefill=p3_r.get('success-metrics') or p1_in.get('falsification_criteria'))
            register('pct-s2-1', [_item('Phase 3', 'customer-validation', 'Preferred method', p3_r.get('customer-validation')), _item('Phase 3', 'validation-methods', 'Planned methods', p3_r.get('validation-methods'))], prefill=p3_r.get('validation-methods'))

        elif phase_id == 'business_development':
            register('bd-s1-1', [_item('Phase 2', 'idea_clarified', 'Clarified concept', p2.get('idea_clarified') or p2.get('problem_statement')), _item('Phase 5', 'pct-s4-4', 'Post-test refinements', p5_r.get('pct-s4-4'))], prefill=p5_r.get('pct-s1-1') or p2.get('idea_clarified') or problem_text)
            register('bd-s1-2', [_item('Phase 4', 'unique-selling-proposition', 'USP', val_prop_text), _item('Phase 5', 'pct-s4-1', 'What resonated most', p5_r.get('pct-s4-1'))], prefill=val_prop_text)
            register('bd-s1-3', [_item('Phase 5', 'pct-s1-2', 'Tested audience', p5_r.get('pct-s1-2')), _item('Phase 4', 'segment-priority', 'Priority segment', p4_r.get('segment-priority'))], prefill=p5_r.get('pct-s1-2') or target_text)
            register('bd-s1-4', [_item('Phase 3', 'competitive-advantage', 'Advantage', p3_r.get('competitive-advantage')), _item('Phase 3', 'market-positioning', 'Positioning', p3_r.get('market-positioning'))], prefill=p3_r.get('competitive-advantage'))
            register('bd-s2-1', [_item('Phase 4', 'revenue-model', 'Selected revenue model', p4_r.get('revenue-model') or p4_p.get('revenue_model'))], prefill=p4_p.get('revenue_model') or p4_r.get('revenue-model'))
            register('bd-s2-2', [_item('Phase 3', 'estimated_price_range', 'Price range', p3.get('estimated_price_range')), _item('Phase 3', 'willingness_to_pay', 'WTP', p3.get('willingness_to_pay'))])
            fm_bp = p4_bp.get('financial_model') if isinstance(p4_bp.get('financial_model'), dict) else {}
            register('bd-s2-3', [_item('Phase 4', 'financial-projections', 'Financial projections', p4_p.get('cost_structure') or p4_r.get('financial-projections'))], prefill=p4_r.get('financial-projections'))
            register('bd-s2-4', [_item('Phase 1', 'financial_runway_months', 'Personal runway', f"{runway_months}m" if runway_months is not None else None), _item('Phase 4', 'funding-strategy', 'Funding strategy', p4_r.get('funding-strategy')), _item('Phase 4', 'venture-financial-model', 'Starting cash available', fm_bp.get('starting_cash_available'))], prefill=p4_r.get('funding-strategy'))
            register('bd-s3-1', [_item('Phase 4', 'customer-acquisition', 'Acquisition plan', p4_r.get('customer-acquisition'))], prefill=p4_r.get('customer-acquisition'))
            register('bd-s3-2', [_item('Phase 4', 'marketing-channels', 'Primary channel', p4_r.get('marketing-channels'))], prefill=p4_r.get('marketing-channels'))
            register('bd-s3-3', [_item('Phase 4', 'launch-timeline', 'Launch horizon', p4_r.get('launch-timeline'))])
            register('bd-s3-4', [_item('Phase 4', 'key-partnerships', 'Key partnerships', p4_r.get('key-partnerships'))], prefill=p4_r.get('key-partnerships'))
            legal_checks = []
            if p1.get('has_non_compete') or p1.get('employer_ip_risk') or p1.get('immigration_restriction'):
                legal_checks.append('Phase 1 flagged legal/IP/visa restrictions — resolve ownership/freedom-to-operate before incorporation.')
            if onb_ans.get('q_regulatory') == 'yes' or p2.get('sector_family') in _REGULATED_SECTORS:
                legal_checks.append('Regulated sector detected — include licensing & compliance counsel in your legal plan.')
            register('bd-s4-1', [_item('Phase 1', 'legal_restrictions', 'Legal flags', {'non_compete': p1.get('has_non_compete'), 'employer_ip': p1.get('employer_ip_risk'), 'visa': p1.get('immigration_restriction')} if (p1.get('has_non_compete') or p1.get('employer_ip_risk') or p1.get('immigration_restriction')) else None), _item('Phase 2', 'sector_family', 'Sector', p2.get('sector_family'))], checks=legal_checks)
            register('bd-s4-2', [_item('Phase 4', 'key-resources', 'Key resources', p4_p.get('operations') or p4_r.get('key-resources'))], prefill=p4_p.get('operations'))
            register('bd-s5-1', [_item('Phase 4', 'risk-register', 'Phase 4 risk register', p4_bp.get('risk_register') or p4_r.get('risk-register')), _item('Phase 1', 'primary_fear', 'Primary founder concern', p1_in.get('primary_fear'))], prefill=_clean_text(p4_bp.get('risk_register') or p4_r.get('risk-register') or p1_in.get('primary_fear')))
            register('bd-s5-2', [_item('Phase 6', 'bd-s5-1', 'Top identified risks', p6_r.get('bd-s5-1') or p4_r.get('risk-register'))])

        elif phase_id == 'business_prototype_testing':
            register('pt-s1-1', [_item('Phase 1', 'paying_customers_exist', 'Baseline paying customers at intake', 'Yes' if p1.get('paying_customers_exist') else 'No'), _item('Phase 5', 'pct-s3-5', 'Concept test commitments', p5_r.get('pct-s3-5'))])
            register('pt-s2-1', [_item('Phase 5', 'pct-s2-2', 'Phase 5 people contacted', p5_r.get('pct-s2-2')), _item('Phase 6', 'bd-s3-1', 'Planned outreach', p6_r.get('bd-s3-1'))])
            register('pt-s4-1', [_item('Phase 4', 'financial-projections', 'Planned revenue/projections', p4_r.get('financial-projections')), _item('Phase 6', 'bd-s2-1', 'Planned revenue model', p6_r.get('bd-s2-1'))])
            register('pt-s4-2', [_item('Phase 4', 'financial-projections', 'Planned costs', p4_p.get('cost_structure') or p4_r.get('financial-projections')), _item('Phase 6', 'bd-s2-3', 'Planned cost assumptions', p6_r.get('bd-s2-3'))])
            register('pt-s6-1', [_item('Phase 6', 'bd-s5-3', '30-day execution plan', p6_r.get('bd-s5-3')), _item('Phase 1', 'weekly_available_hours', 'Weekly hours capacity', p1.get('weekly_available_hours'))])

        return {
            'phase_id': phase_id,
            'section_order': next((p['section_order'] for p in CANONICAL_PHASE_ORDER if p['phase_id'] == phase_id), []),
            'questions': questions,
        }

    # ── Downstream Venture Builder & Startup Tools seeding ───────────────────

    def _build_venture_builder_seed(self, stages: dict[str, Any]) -> Dict[str, Any]:
        p1 = stages.get('phase_1') or {}
        p1_in = p1.get('inputs') or {}
        p2 = stages.get('phase_2') or {}
        p3 = stages.get('phase_3') or {}
        p3_r = p3.get('responses') or {}
        p4 = stages.get('phase_4') or {}
        p4_p = p4.get('pillars') or {}
        p4_r = p4.get('responses') or {}
        p4_bp = p4.get('blueprint') or {}
        p5 = stages.get('phase_5') or {}
        p6 = stages.get('phase_6') or {}
        p6_r = p6.get('responses') or {}

        def pack(phase: str, title: str, fields: dict[str, Any]) -> dict[str, Any]:
            clean = {k: _clean_text(v, 360) for k, v in fields.items() if _clean_text(v)}
            return {'source_phase': phase, 'title': title, 'items': clean}

        return {
            'problem_opportunity': pack('Phase 2', 'Validated Problem Space', {
                'Problem statement': p2.get('problem_statement') or p1_in.get('idea_description'),
                'Problem urgency': p3_r.get('problem-urgency'),
                'Sector': p2.get('sector_family'),
            }),
            'customer_system': pack('Phase 3 / 4', 'Target Customer & Priority Segment', {
                'Priority segment': p4_r.get('segment-priority') or p3.get('target_segment'),
                'Primary persona': p3_r.get('primary-persona') or p2.get('target_user_hypothesis'),
                'Acquisition approach': p6_r.get('bd-s3-1') or p4_r.get('customer-acquisition'),
            }),
            'value_proposition': pack('Phase 4 / 5', 'Value Proposition & Concept Signal', {
                'USP': p4_r.get('unique-selling-proposition') or p2.get('value_proposition'),
                'Value canvas': p4_p.get('value_proposition') or p4_r.get('value-proposition-canvas'),
                'Phase 5 signal': p5.get('adoption_signal'),
            }),
            'market_arena': pack('Phase 3', 'Market Validity & Evidence', {
                'Target segment': p3.get('target_segment'),
                'Validity score': p3.get('validity_score'),
                'Direct evidence count': p3.get('direct_evidence_count'),
            }),
            'competition_alternatives': pack('Phase 3', 'Competitive Positioning', {
                'Competitors tracked': len(p3.get('competitors') or []),
                'Competitive advantage': p3_r.get('competitive-advantage') or p6_r.get('bd-s1-4'),
                'Market positioning': p3_r.get('market-positioning'),
            }),
            'economic_model': pack('Phase 4 / 6', 'Revenue & Financial Architecture', {
                'Revenue model': p4_p.get('revenue_model') or p6_r.get('bd-s2-1'),
                'Pricing & WTP': p6_r.get('bd-s2-2') or p3.get('estimated_price_range'),
                'Cost structure': p4_p.get('cost_structure') or p6_r.get('bd-s2-3'),
            }),
            'finance_capital': pack('Phase 1 / 4', 'Founder Runway & Funding Plan', {
                'Personal runway (months)': p1.get('runway_months'),
                'Funding strategy': p4_r.get('funding-strategy') or p6_r.get('bd-s2-4'),
                'Financial model': p4_bp.get('financial_model'),
            }),
            'channels': pack('Phase 4 / 6', 'Distribution & Acquisition Channels', {
                'Primary marketing channel': p4_r.get('marketing-channels') or p6_r.get('bd-s3-2'),
                'First customers': p6_r.get('bd-s3-1') or p4_r.get('customer-acquisition'),
            }),
            'operations': pack('Phase 4 / 6', 'Operating Architecture', {
                'Key processes': p6_r.get('bd-s4-2') or p4_p.get('operations'),
                'Tools & systems': p6_r.get('bd-s4-3'),
            }),
            'legal_compliance': pack('Phase 1 / 6', 'Legal Structure & Safeguards', {
                'Legal structure': p6_r.get('bd-s4-1'),
                'Non-compete flag': 'Yes' if p1.get('has_non_compete') else 'No',
                'Employer IP risk': 'Yes' if p1.get('employer_ip_risk') else 'No',
            }),
            'risk_control_audit': pack('Phase 1 / 4 / 6', 'Cross-Phase Risk Register', {
                'Primary founder concern': p1_in.get('primary_fear'),
                'Top risks': p6_r.get('bd-s5-1') or p4_bp.get('risk_register'),
                'Mitigation plan': p6_r.get('bd-s5-2'),
            }),
            'founder_readiness': pack('Phase 1', 'Founder Capacity & Support', {
                'Weekly hours': p1.get('weekly_available_hours'),
                'Domain skill (0-5)': p1.get('domain_skill_level'),
                'Recommended route': p1.get('recommended_route'),
            }),
        }

    def _build_startup_tools_prefill(self, stages: dict[str, Any]) -> Dict[str, Any]:
        p1 = stages.get('phase_1') or {}
        p2 = stages.get('phase_2') or {}
        p3 = stages.get('phase_3') or {}
        p3_r = p3.get('responses') or {}
        p4 = stages.get('phase_4') or {}
        p4_r = p4.get('responses') or {}
        p4_bp = p4.get('blueprint') or {}
        fm = p4_bp.get('financial_model') if isinstance(p4_bp.get('financial_model'), dict) else {}
        p6_r = (stages.get('phase_6') or {}).get('responses') or {}

        monthly_burn = _to_float(p1.get('monthly_essential_burn'))
        if monthly_burn is None and _to_float(fm.get('year_1_costs')) is not None:
            monthly_burn = round(_to_float(fm.get('year_1_costs')) / 12.0, 2)

        return {
            'unit_economics': {
                'cash_on_hand': _to_float(fm.get('starting_cash_available')) or _to_float(p1.get('liquid_savings')),
                'monthly_fixed_burn': monthly_burn,
                'monthly_outside_income': _to_float(p1.get('monthly_outside_income')),
                'estimated_price_range': p3.get('estimated_price_range'),
                'revenue_model': p4_r.get('revenue-model') or p6_r.get('bd-s2-1'),
            },
            'growth_strategy': {
                'target_segment': p4_r.get('segment-priority') or p3.get('target_segment') or p2.get('target_user_hypothesis'),
                'primary_channel': p4_r.get('marketing-channels') or p6_r.get('bd-s3-2'),
                'competitive_advantage': p3_r.get('competitive-advantage') or p6_r.get('bd-s1-4'),
                'launch_timeline': p4_r.get('launch-timeline'),
            },
            'startup_formation': {
                'sector_family': p2.get('sector_family'),
                'legal_structure': p6_r.get('bd-s4-1'),
                'funding_strategy': p4_r.get('funding-strategy'),
                'has_non_compete': bool(p1.get('has_non_compete')),
                'employer_ip_risk': bool(p1.get('employer_ip_risk')),
            },
            'equity_split': {
                'founder_weekly_hours': _to_float(p1.get('weekly_available_hours')),
                'domain_skill_level': _to_int(p1.get('domain_skill_level')),
                'has_technical_cofounder': p1.get('has_technical_cofounder'),
                'cash_contributed': _to_float(p1.get('liquid_savings')),
            },
        }
