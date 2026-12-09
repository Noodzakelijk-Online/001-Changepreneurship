"""Private framework orchestration for the living venture architecture."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List

from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord
from src.models.venture import Venture
from src.data.venture_knowledge_catalog import VentureKnowledgeCatalog
from src.services.venture_economics import ECONOMIC_INPUTS, evaluate_economics
from src.services.venture_cash import CASH_INPUTS
from src.services.venture_experiments import EXPERIMENT_INPUTS, EXPERIMENT_DESIGNS
from src.data.venture_component_specs import VENTURE_COMPONENT_SPECS
from src.services.venture_kernel import FoundationConflictError, VentureKernel
from src.services.foundation_evidence import FoundationEvidence
from src.services.venture_goals import GOAL_INPUTS, evaluate_goals, validate_register
from src.services.component_history import project_history
from src.services.component_relations import (
    ComponentRelations, ComponentRelationsError, guard_generic_dependencies, split_dependencies,
)
from src.data.discovery_fields import COMPONENT_KINDS, REGISTER_KEYS, REGISTER_LABELS, STAKEHOLDER_EVIDENCE_FIELDS, EXTERNAL_RELATIONSHIP_EVIDENCE_FIELDS, GOVERNANCE_EVIDENCE_FIELDS, public_input
from src.services.venture_discovery import (
    DiscoveryRegisterError, validate_register as validate_discovery_register,
    evaluate_discovery, evidence_identifiers, problem_basis, check_problem_submission,
    customer_basis, check_customer_submission, value_basis, check_value_submission,
    offering_basis, check_offering_submission, market_basis, check_market_submission, environment_evidence_links, strategy_evidence_links, supply_chain_evidence_links, quality_management_evidence_links, organisation_people_evidence_links, capabilities_assets_evidence_links, technology_architecture_evidence_links, data_knowledge_evidence_links, ip_innovation_evidence_links, planning_change_evidence_links, external_relationship_evidence_links, governance_decision_evidence_links,
)


class VentureNotFoundError(ValueError):
    pass


class InvalidVentureIdError(ValueError):
    pass


class ComponentConflictError(ValueError):
    pass


class InvalidComponentVersionError(ValueError):
    pass


class UnknownComponentError(ValueError):
    pass


class VentureArchitectureService:
    """Keeps the complete venture model durable, connected and founder-friendly."""

    # Framework routing is intentionally server-only. The result is expressed as
    # an actionable component decision, never as a framework lesson.
    INTERNAL_METHODS = {
        "foundation": ("Business Motivation Model", "Theory of Change"),
        "governance": ("Corporate governance", "Stakeholder mapping"),
        "market": ("Jobs to Be Done", "PESTEL", "Five Forces"),
        "strategy": ("VRIO", "Scenario planning", "Strategic trade-offs"),
        "value": ("Value Proposition Canvas", "Business Model Canvas", "Unit economics"),
        "access": ("STP", "Customer journey", "Sales funnel"),
        "operations": ("SIPOC", "Theory of Constraints", "ISO quality"),
        "enablers": ("Business architecture", "Data governance", "Innovation portfolio"),
        "viability": ("Financial modelling", "Corporate finance", "Compliance management"),
        "assurance": ("Enterprise risk management", "NIST CSF", "ESG and impact"),
        "evolution": ("OKRs", "Balanced Scorecard", "Portfolio management"),
    }

    # id, founder-facing name, domain, concise purpose, dependencies
    SPECS = VENTURE_COMPONENT_SPECS

    CORE_WEDGE_COMPONENT_IDS = (
        "founder_readiness",
        "problem_opportunity",
        "customer_system",
        "value_proposition",
        "assumptions_evidence",
    )
    VALIDATION_OFFER_COMPONENT_IDS = (
        "venture_identity",
        "purpose_mission_vision",
        "goals_outcomes",
        "market_demand",
        "offering_portfolio",
        "business_model",
        "economic_model",
        "brand_narrative",
        "marketing_demand",
        "channels_distribution",
        "sales_operations",
        "stakeholder_system",
        "finance_capital",
        "legal_compliance",
    )
    TIER_CORE_WEDGE = "core_wedge"
    TIER_VALIDATION_OFFER = "validation_and_offer"
    TIER_FULL_ARCHITECTURE = "full_architecture"

    COVERAGE_CHOICES = (
        ("active_internally", "Handled internally"),
        ("partner_provided", "Provided by a partner"),
        ("outsourced", "Outsourced"),
        ("automated", "Automated"),
        ("planned", "Planned"),
        ("experimenting", "Being tested"),
        ("deliberately_deferred", "Deliberately deferred"),
        ("not_applicable", "Not applicable"),
        ("unknown", "Not yet decided"),
    )
    VALID_APPLICABILITY = {key for key, _label in COVERAGE_CHOICES}
    VALID_MATURITY = {"unknown", "defined", "testing", "operating", "improving"}
    RECORD_SECTIONS = {
        "contributors": list, "boundaries": list, "assumptions": list, "evidence": list,
        "inputs": dict, "outputs": dict, "dependencies": list, "stakeholders": list,
        "capabilities_resources": list, "processes": list, "activities": list, "resources": list,
        "policies": list, "business_rules": list, "data_systems": list,
        "financial_effects": dict, "metrics": list, "metric_thresholds": list,
        "risks_controls": list, "obligations": list, "decisions": list, "actions": list,
    }
    DEFAULT_INPUTS = (
        ("current_state", "What is true about this area today?", True),
        ("desired_state", "What would good look like in the next stage?", True),
        ("accountable_owner", "Who is accountable for moving this forward?", True),
        ("key_assumption", "What must be tested or clarified before relying on this?", True),
    )

    @classmethod
    def _spec(cls, component_id: str) -> Dict[str, Any]:
        for component_id_, name, domain, definition, dependencies in cls.SPECS:
            if component_id_ == component_id:
                inputs = cls.DEFAULT_INPUTS + {"economic_model": ECONOMIC_INPUTS, "finance_capital": CASH_INPUTS, "assumptions_evidence": EXPERIMENT_INPUTS, "goals_outcomes": GOAL_INPUTS}.get(component_id, ())
                if component_id in COMPONENT_KINDS:
                    kind = COMPONENT_KINDS[component_id]
                    inputs += ((REGISTER_KEYS[kind], REGISTER_LABELS[kind], kind != 'economic'),)
                return {"id": component_id_, "title": name, "domain": domain, "definition": definition, "outcome": definition, "dependencies": list(dependencies), "inputs": inputs}
        raise UnknownComponentError("Unknown venture component")

    @classmethod
    def component_tier(cls, component_id: str) -> tuple[str, int]:
        if component_id in cls.CORE_WEDGE_COMPONENT_IDS:
            return cls.TIER_CORE_WEDGE, 1
        if component_id in cls.VALIDATION_OFFER_COMPONENT_IDS:
            return cls.TIER_VALIDATION_OFFER, 2
        return cls.TIER_FULL_ARCHITECTURE, 3

    @staticmethod
    def _fresh_direct_behavioral_count(user_id: int) -> int:
        from src.models.ecosystem import EvidenceLedgerEntry
        from src.models.venture_record import EvidenceItem

        now = datetime.utcnow()
        valid_strengths = ("DIRECT", "BEHAVIORAL")
        ledger_items = (
            EvidenceLedgerEntry.query
            .filter_by(user_id=user_id)
            .filter(EvidenceLedgerEntry.strength.in_(valid_strengths))
            .all()
        )
        fresh_ledger = sum(
            1
            for item in ledger_items
            if not (getattr(item, "stale_at", None) and item.stale_at <= now)
        )
        record_items = (
            EvidenceItem.query
            .filter_by(user_id=user_id)
            .filter(EvidenceItem.strength.in_(valid_strengths))
            .all()
        )
        fresh_record = sum(
            1
            for item in record_items
            if not (getattr(item, "stale_at", None) and item.stale_at <= now)
        )
        return fresh_ledger + fresh_record

    @staticmethod
    def _has_validated_phase(user_id: int) -> bool:
        """Check canonical VALIDATED_COMPLETE status (never Assessment.is_completed / DRAFT_COMPLETE)."""
        try:
            from src.services.venture_state_service import VentureStateService
            result = VentureStateService().compute_phase_gates_for_authorization(user_id)
            phase_gates = result.get("phase_gates") if isinstance(result, dict) else None
            if not isinstance(phase_gates, dict):
                return False
            return any(
                isinstance(gate, dict) and gate.get("status") == "VALIDATED_COMPLETE"
                for gate in phase_gates.values()
            )
        except Exception:
            return False

    @classmethod
    def progressive_unlock_status(
        cls,
        user_id: int,
        venture_id: int | None = None,
        *,
        founder_preview_override: bool | None = None,
    ) -> Dict[str, Any]:
        del venture_id  # Evidence ledger unlocks progressively at owner scope.
        if founder_preview_override is None:
            from src.models.onboarding import OnboardingSnapshot
            snapshot = OnboardingSnapshot.query.filter_by(user_id=user_id).first()
            raw = snapshot.raw_intake if snapshot and isinstance(snapshot.raw_intake, dict) else {}
            founder_preview_override = bool(raw.get("founder_preview_override", False))

        direct_behavioral_count = cls._fresh_direct_behavioral_count(user_id)
        has_validated_phase = cls._has_validated_phase(user_id) if direct_behavioral_count >= 1 else False

        unlocked_tiers = [cls.TIER_CORE_WEDGE]
        if direct_behavioral_count >= 1:
            unlocked_tiers.append(cls.TIER_VALIDATION_OFFER)
        if direct_behavioral_count >= 2 or (direct_behavioral_count >= 1 and has_validated_phase):
            if cls.TIER_VALIDATION_OFFER not in unlocked_tiers:
                unlocked_tiers.append(cls.TIER_VALIDATION_OFFER)
            unlocked_tiers.append(cls.TIER_FULL_ARCHITECTURE)

        effective_tiers = (
            [cls.TIER_CORE_WEDGE, cls.TIER_VALIDATION_OFFER, cls.TIER_FULL_ARCHITECTURE]
            if founder_preview_override
            else unlocked_tiers
        )
        unlocked_ids = [
            spec[0]
            for spec in cls.SPECS
            if cls.component_tier(spec[0])[0] in effective_tiers
        ]
        locked_ids = [spec[0] for spec in cls.SPECS if spec[0] not in unlocked_ids]
        return {
            "unlocked_tiers": unlocked_tiers,
            "effective_tiers": effective_tiers,
            "unlocked_component_ids": unlocked_ids,
            "locked_component_ids": locked_ids,
            "direct_behavioral_evidence_count": direct_behavioral_count,
            "founder_preview_override": bool(founder_preview_override),
            "core_wedge_component_ids": list(cls.CORE_WEDGE_COMPONENT_IDS),
        }

    @classmethod
    def _component_public(cls, spec: Dict[str, Any], record: VentureComponentRecord | None = None, *, unlocked_tiers: Iterable[str] | None = None) -> Dict[str, Any]:
        tier_id, tier_order = cls.component_tier(spec["id"])
        result = {
            "id": spec["id"],
            "title": spec["title"],
            "phase": spec["domain"].replace("_", " ").title(),
            "outcome": spec["outcome"],
            "tier": tier_id,
            "tier_order": tier_order,
            "unlocked": True if unlocked_tiers is None else (tier_id in unlocked_tiers),
            "inputs": [{"key": key, "label": label, "required": required} for key, label, required in spec["inputs"]],
        }
        strategy_dependencies = None
        for field in result['inputs']:
            if spec['id'] == 'economic_model' and field['key'] in {entry[0] for entry in ECONOMIC_INPUTS}:
                field['group'] = 'economic_scenario'
            if field['key'] == 'goal_register':
                field['kind'] = 'goal_register'
            if spec['id'] in COMPONENT_KINDS:
                kind = COMPONENT_KINDS[spec['id']]
                if field['key'] == REGISTER_KEYS[kind]:
                    field.update(public_input(kind))
                    if kind == 'customer':
                        field['problem_options'] = cls._problem_options(record.user_id, record.venture_id) if record else []
                    elif kind in {'value', 'market'}:
                        field['customer_options'] = cls._customer_options(record.user_id, record.venture_id) if record else []
                    elif kind == 'offering':
                        field['value_options'] = cls._value_options(record.user_id, record.venture_id) if record else []
                    elif kind == 'business_model':
                        field['offering_options'] = cls._offering_options(record.user_id, record.venture_id) if record else []
                    elif kind in {'competition', 'environment'}:
                        field['market_options'] = cls._market_options(record.user_id, record.venture_id) if record else []
                    elif kind in {'strategy', 'advantage', 'economic', 'brand', 'marketing', 'channels', 'sales', 'customer_success', 'value_streams', 'operations', 'supply_chain', 'quality_management', 'organisation_people', 'capabilities_assets', 'technology_architecture', 'data_knowledge', 'ip_innovation', 'planning_change', 'stakeholders', 'external_relationships', 'governance_decisions', 'performance_learning', 'risk_control_audit', 'security_privacy_resilience', 'ownership_rights', 'physical_footprint', 'scaling_lifecycle', 'legal_compliance', 'ethics_impact_sustainability', 'industry_modules'}:
                        strategy_dependencies = cls._component_dependency_snapshot(record.user_id, record.venture_id, spec['id']) if record else {
                            'dependency_options': [], 'dependency_connections_writable': True, 'dependency_malformed_count': 0}
                        field.update(strategy_dependencies)
        if spec['id'] == 'assumptions_evidence':
            for field in result['inputs']:
                if field['key'].startswith('experiment_'):
                    field['group'] = 'observed_test'
                if field['key'] == 'experiment_design':
                    field['options'] = [dict(option) for option in EXPERIMENT_DESIGNS]
        if record:
            result["state"] = {"applicability": record.applicability, "maturity_level": record.maturity_level, "confidence_level": record.confidence_level, "accountable_owner": record.accountable_owner, "current_state": record.current_state, "version": record.version, "updated_at": record.updated_at.isoformat() if record.updated_at else None}
            # Persisted founder answers are safe to resume in the UI. The
            # internal methods that interpret them remain server-side only.
            result["draft_inputs"] = record.get_section("inputs", () if spec['id'] in COMPONENT_KINDS else {})
            outputs = record.get_section("outputs", None)
            evaluation = outputs.get("last_result") if isinstance(outputs, dict) else None
            if isinstance(evaluation, dict):
                result["last_result"] = evaluation
            if isinstance(outputs, dict) and isinstance(outputs.get("analysis_review"), dict):
                # Keep the prior analysis visible, but never imply that it
                # still reflects facts changed after it was composed.
                result["analysis_review"] = outputs["analysis_review"]
            if spec['id'] == 'goals_outcomes' and isinstance(result['draft_inputs'], dict) and (result['draft_inputs'] or evaluation):
                current = cls._goal_evaluation(record.user_id, record.venture_id, result['draft_inputs'])
                current.pop('applied_concepts', None)
                current.pop('applied_knowledge', None)
                result['last_result'] = {**(evaluation if isinstance(evaluation, dict) else {}), **current}
        if spec['id'] in COMPONENT_KINDS and (not isinstance(result['draft_inputs'], dict)
                                                 or result['draft_inputs']):
                # Preserve legacy numeric-edit invalidation: a catalogue read
                # must not invent a fresh calculation after generic PUT.
                legacy_uncomputed = (spec['id'] == 'economic_model' and isinstance(result['draft_inputs'], dict)
                    and 'economic_register' not in result['draft_inputs'] and not isinstance(evaluation, dict))
                if not legacy_uncomputed:
                    current = cls._discovery_evaluation(record.user_id, record.venture_id, spec['id'], result['draft_inputs'],
                                                        dependency_snapshot=strategy_dependencies)
                    current.pop('applied_concepts', None)
                    current.pop('applied_knowledge', None)
                    # Historical/manual output is not authority for this
                    # process review, especially claimed execution or approval.
                    result['last_result'] = (current if spec['id'] in {'economic_model', 'value_streams', 'operations_delivery', 'supply_chain', 'quality_management', 'organisation_people', 'capabilities_assets', 'technology_architecture', 'data_knowledge', 'ip_innovation', 'planning_projects_change', 'stakeholder_system', 'external_relationships', 'governance_decisions', 'performance_learning', 'risk_control_audit', 'security_privacy_resilience', 'ownership_rights', 'physical_footprint', 'scaling_lifecycle', 'legal_compliance', 'ethics_impact_sustainability', 'industry_modules'} else
                        {**(evaluation if isinstance(evaluation, dict) else {}), **current})
        return result

    @classmethod
    def _problem_options(cls, user_id, venture_id):
        # Every lookup includes both scope keys. Reused item IDs across ventures
        # never authorize or disclose a foreign problem.
        record = cls._record_for(user_id, venture_id, 'problem_opportunity')
        if record is None:
            return []
        values = record.get_section('inputs', {})
        if not isinstance(values, dict):
            return []
        try:
            register = validate_discovery_register(values.get('problem_register', {'items': []}), 'problem')
        except DiscoveryRegisterError:
            return []
        review = evaluate_discovery(values, 'problem', evidence_by_id=FoundationEvidence.load(
            user_id, venture_id, evidence_identifiers(register, 'problem')))
        context = {key: (values[key] if isinstance(values.get(key), str) else '')
                   for key, _label, _required in cls.DEFAULT_INPUTS}
        incomplete_context = any(not value.strip() for value in context.values())
        by_id = {row['id']: row for row in review['discovery_review']['items']}
        return [{'id': item['id'], 'title': item['title'],
                 'basis': problem_basis(item, user_id=user_id, venture_id=venture_id,
                                        component_context=context, applicability=record.applicability),
                 'status': 'needs_review' if incomplete_context or by_id[item['id']]['issues']
                 or record.applicability in {'not_applicable', 'deliberately_deferred'} else 'current',
                 'preview': {**item, 'component_context': context, 'applicability': record.applicability,
                             'evidence_status': by_id[item['id']]['evidence_status']}}
                for item in register['items']]

    @classmethod
    def _customer_options(cls, user_id, venture_id):
        record = cls._record_for(user_id, venture_id, 'customer_system')
        if record is None:
            return []
        values = record.get_section('inputs', {})
        if not isinstance(values, dict):
            return []
        try:
            register = validate_discovery_register(values.get('customer_register', {'items': []}), 'customer')
        except DiscoveryRegisterError:
            return []
        review = evaluate_discovery(values, 'customer', evidence_by_id=FoundationEvidence.load(
            user_id, venture_id, evidence_identifiers(register, 'customer')),
            problem_options=cls._problem_options(user_id, venture_id))
        context = {key: (values[key] if isinstance(values.get(key), str) else '')
                   for key, _label, _required in cls.DEFAULT_INPUTS}
        incomplete_context = any(not value.strip() for value in context.values())
        by_id = {item['id']: item for item in review['discovery_review']['items']}
        return [{'id': item['id'], 'title': item['title'],
                 'basis': customer_basis(item, user_id=user_id, venture_id=venture_id,
                                         component_context=context, applicability=record.applicability),
                 'status': 'needs_review' if incomplete_context or by_id[item['id']]['issues']
                 or record.applicability in {'not_applicable', 'deliberately_deferred'} else 'current',
                 'preview': {**item, 'component_context': context, 'applicability': record.applicability,
                             'evidence_status': by_id[item['id']]['evidence_status'],
                             'problem_status': by_id[item['id']]['problem_status']}}
                for item in register['items']]

    @classmethod
    def _value_options(cls, user_id, venture_id):
        record = cls._record_for(user_id, venture_id, 'value_proposition')
        if record is None:
            return []
        values = record.get_section('inputs', {})
        if not isinstance(values, dict):
            return []
        try:
            register = validate_discovery_register(values.get('value_register', {'items': []}), 'value')
        except DiscoveryRegisterError:
            return []
        review = evaluate_discovery(values, 'value', evidence_by_id=FoundationEvidence.load(
            user_id, venture_id, evidence_identifiers(register, 'value')),
            customer_options=cls._customer_options(user_id, venture_id))
        context = {key: (values[key] if isinstance(values.get(key), str) else '')
                   for key, _label, _required in cls.DEFAULT_INPUTS}
        incomplete_context = any(not value.strip() for value in context.values())
        by_id = {item['id']: item for item in review['discovery_review']['items']}
        return [{'id': item['id'], 'title': item['title'],
                 'basis': value_basis(item, user_id=user_id, venture_id=venture_id,
                                      component_context=context, applicability=record.applicability),
                 'status': 'needs_review' if incomplete_context or by_id[item['id']]['issues']
                 or record.applicability in {'not_applicable', 'deliberately_deferred'} else 'current',
                 'preview': {**item, 'component_context': context, 'applicability': record.applicability,
                             'evidence_status': by_id[item['id']]['evidence_status'],
                             'customer_status': by_id[item['id']]['customer_status']}}
                for item in register['items']]

    @classmethod
    def _offering_options(cls, user_id, venture_id):
        record = cls._record_for(user_id, venture_id, 'offering_portfolio')
        if record is None:
            return []
        values = record.get_section('inputs', {})
        if not isinstance(values, dict):
            return []
        try:
            register = validate_discovery_register(values.get('offering_register', {'items': []}), 'offering')
        except DiscoveryRegisterError:
            return []
        review = evaluate_discovery(values, 'offering', evidence_by_id=FoundationEvidence.load(
            user_id, venture_id, evidence_identifiers(register, 'offering')),
            value_options=cls._value_options(user_id, venture_id))
        context = {key: (values[key] if isinstance(values.get(key), str) else '')
                   for key, _label, _required in cls.DEFAULT_INPUTS}
        incomplete_context = any(not value.strip() for value in context.values())
        by_id = {item['id']: item for item in review['discovery_review']['items']}
        return [{'id': item['id'], 'title': item['title'],
                 'basis': offering_basis(item, user_id=user_id, venture_id=venture_id,
                                         component_context=context, applicability=record.applicability),
                 'status': 'needs_review' if incomplete_context or by_id[item['id']]['issues']
                 or item['lifecycle_stage'] in {'deprecating', 'retired'}
                 or record.applicability in {'not_applicable', 'deliberately_deferred'} else 'current',
                 'preview': {**item, 'component_context': context, 'applicability': record.applicability,
                             'evidence_status': by_id[item['id']]['evidence_status'],
                             'value_status': by_id[item['id']]['value_status']}}
                for item in register['items']]

    @classmethod
    def _market_options(cls, user_id, venture_id):
        records = VentureComponentRecord.query.filter_by(user_id=user_id, venture_id=venture_id,
                                                         component_id='market_demand').limit(2).all()
        if len(records) != 1:
            return []
        record = records[0]
        values = record.get_section('inputs', ())
        if not isinstance(values, dict):
            return []
        try:
            register = validate_discovery_register(values.get('market_register', {'items': []}), 'market')
        except DiscoveryRegisterError:
            return []
        review = evaluate_discovery(values, 'market', evidence_by_id=FoundationEvidence.load(
            user_id, venture_id, evidence_identifiers(register, 'market')),
            customer_options=cls._customer_options(user_id, venture_id))
        context = {key: (values[key] if isinstance(values.get(key), str) else '')
                   for key, _label, _required in cls.DEFAULT_INPUTS}
        incomplete_context = any(not value.strip() for value in context.values())
        by_id = {item['id']: item for item in review['discovery_review']['items']}
        return [{'id': item['id'], 'title': item['title'],
                 'basis': market_basis(item, user_id=user_id, venture_id=venture_id,
                                      component_context=context, applicability=record.applicability),
                 'status': 'needs_review' if incomplete_context or by_id[item['id']]['issues']
                 or record.applicability in {'not_applicable', 'deliberately_deferred'} else 'current',
                 'preview': {**item, 'component_context': context, 'applicability': record.applicability,
                             'evidence_status': by_id[item['id']]['evidence_status'],
                             'customer_status': by_id[item['id']]['customer_status']}}
                for item in register['items']]

    @classmethod
    def _strategy_dependency_snapshot(cls, user_id, venture_id, *, include_live=True):
        # Retain the established internal entry point for strategy callers.
        return cls._component_dependency_snapshot(user_id, venture_id, 'strategic_choices', include_live=include_live)

    @classmethod
    def _component_dependency_snapshot(cls, user_id, venture_id, component_id, *, include_live=True):
        if component_id not in {'strategic_choices', 'competitive_advantage', 'economic_model', 'brand_narrative', 'marketing_demand', 'channels_distribution', 'sales_operations', 'customer_success', 'value_streams', 'operations_delivery', 'supply_chain', 'quality_management', 'organisation_people', 'capabilities_assets', 'technology_architecture', 'data_knowledge', 'ip_innovation', 'planning_projects_change', 'stakeholder_system', 'external_relationships', 'governance_decisions', 'performance_learning', 'risk_control_audit', 'security_privacy_resilience', 'ownership_rights', 'physical_footprint', 'scaling_lifecycle', 'legal_compliance', 'ethics_impact_sustainability', 'industry_modules'}:
            raise ValueError('Unsupported component dependency register')
        # The graph's live-attention pass must only inspect canonical identity
        # availability here. It must never recursively request another graph.
        with db.session.no_autoflush:
            if include_live:
                graph = cls._relations_graph(user_id, venture_id)
                part = graph.parts[component_id]
                record = graph.records.get(component_id)
                rows = graph.rows[component_id]
            else:
                record = cls._record_for(user_id, venture_id, component_id)
                part = split_dependencies(record, component_id)
                titles = {spec[0]: spec[1] for spec in cls.SPECS}
                rows = [{**relation, 'target_title': titles.get(relation['target_component_id']),
                         'current_basis': relation['reviewed_basis'], 'status': 'current', 'issues': []}
                        for relation in part['valid']]
            return {'dependency_options': rows, 'dependency_malformed_count': part['malformed_count'],
                    'dependency_connections_writable': part['writable'] and (
                        record is None or isinstance(record.get_section('version_history', ()), list))}

    @classmethod
    def _validate_discovery_submission(cls, user_id, venture_id, component_id, values):
        kind = COMPONENT_KINDS[component_id]
        key = REGISTER_KEYS[kind]
        if kind == 'economic' and key not in values:
            return dict(values)
        # Omission starts an empty register only for a new draft. An explicitly
        # supplied null/string/unknown schema always fails without sanitizing.
        register = validate_discovery_register(values.get(key, {'items': []}), kind)
        options = cls._problem_options(user_id, venture_id) if kind == 'customer' else []
        customer_options = cls._customer_options(user_id, venture_id) if kind in {'value', 'market'} else []
        value_options = cls._value_options(user_id, venture_id) if kind == 'offering' else []
        offering_options = cls._offering_options(user_id, venture_id) if kind == 'business_model' else []
        market_options = cls._market_options(user_id, venture_id) if kind in {'competition', 'environment'} else []
        submission_groups = ([environment_evidence_links(register)] if kind == 'environment'
                             else [strategy_evidence_links(register)] if kind == 'strategy'
                             else [supply_chain_evidence_links(register)] if kind == 'supply_chain'
                             else [quality_management_evidence_links(register)] if kind == 'quality_management'
                             else [organisation_people_evidence_links(register)] if kind == 'organisation_people'
                             else [capabilities_assets_evidence_links(register)] if kind == 'capabilities_assets'
                             else [technology_architecture_evidence_links(register)] if kind == 'technology_architecture'
                             else [data_knowledge_evidence_links(register)] if kind == 'data_knowledge'
                             else [ip_innovation_evidence_links(register)] if kind == 'ip_innovation'
                             else [planning_change_evidence_links(register)] if kind == 'planning_change'
                             else [external_relationship_evidence_links(register)] if kind == 'external_relationships'
                             else [governance_decision_evidence_links(register)] if kind == 'governance_decisions'
                             else [[link for item in register['items'] for field in ('evidence_links', *STAKEHOLDER_EVIDENCE_FIELDS) for link in item[field]]] if kind == 'stakeholders'
                             else [item['evidence_links'] for item in register['items']])
        for links in submission_groups:
            try:
                FoundationEvidence.check_submission(user_id, venture_id, links)
            except ValueError as exc:
                from src.services.foundation_evidence import EvidenceLinkConflict
                if isinstance(exc, EvidenceLinkConflict):
                    raise
                raise DiscoveryRegisterError('Evidence reference unavailable') from exc
        for item in register['items']:
            if kind == 'customer':
                check_problem_submission(item['problem_links'], options)
            elif kind in {'value', 'market'}:
                check_customer_submission(item['customer_links'], customer_options)
            elif kind == 'offering':
                check_value_submission(item['value_links'], value_options)
            elif kind == 'business_model':
                check_offering_submission(item['offering_links'], offering_options)
            elif kind in {'competition', 'environment'}:
                check_market_submission(item['market_links'], market_options)
        if kind in {'strategy', 'advantage', 'economic', 'brand', 'marketing', 'channels', 'sales', 'customer_success', 'value_streams', 'operations', 'supply_chain', 'quality_management', 'organisation_people', 'capabilities_assets', 'technology_architecture', 'data_knowledge', 'ip_innovation', 'planning_change', 'stakeholders', 'external_relationships', 'governance_decisions', 'performance_learning', 'risk_control_audit', 'security_privacy_resilience', 'ownership_rights', 'physical_footprint', 'scaling_lifecycle', 'legal_compliance', 'ethics_impact_sustainability', 'industry_modules'}:
            canonical = cls._component_dependency_snapshot(user_id, venture_id, component_id, include_live=False)
            available = {relation['id'] for relation in canonical['dependency_options']}
            if any(identifier not in available for item in register['items'] for identifier in item['dependency_relation_ids']):
                raise DiscoveryRegisterError('Component dependency reference unavailable')
        return {**values, key: register}

    @classmethod
    def _discovery_evaluation(cls, user_id, venture_id, component_id, values, *, include_dependencies=True, dependency_snapshot=None, allow_calculation=False):
        if component_id == 'economic_model':
            return cls._economic_evaluation(user_id, venture_id, values, include_dependencies=include_dependencies,
                dependency_snapshot=dependency_snapshot, allow_calculation=allow_calculation)
        kind = COMPONENT_KINDS[component_id]
        if not isinstance(values, dict):
            # Keep malformed persisted containers visibly blocked. This is a
            # read projection only, never a repair or replacement of raw JSON.
            values = {REGISTER_KEYS[kind]: None}
        if kind in {'strategy', 'advantage', 'brand', 'marketing', 'channels', 'sales', 'customer_success', 'value_streams', 'operations', 'supply_chain', 'quality_management', 'organisation_people', 'capabilities_assets', 'technology_architecture', 'data_knowledge', 'ip_innovation', 'planning_change', 'stakeholders', 'external_relationships', 'governance_decisions', 'performance_learning', 'risk_control_audit', 'security_privacy_resilience', 'ownership_rights', 'physical_footprint', 'scaling_lifecycle', 'legal_compliance', 'ethics_impact_sustainability', 'industry_modules'} and dependency_snapshot is None:
            dependency_snapshot = cls._component_dependency_snapshot(user_id, venture_id, component_id, include_live=include_dependencies)
        dependency_snapshot = dependency_snapshot or {}
        result = evaluate_discovery(values, kind, evidence_by_id=FoundationEvidence.load(
            user_id, venture_id, evidence_identifiers(values.get(REGISTER_KEYS[kind]), kind)),
            problem_options=cls._problem_options(user_id, venture_id) if kind == 'customer' else [],
            customer_options=cls._customer_options(user_id, venture_id) if kind in {'value', 'market'} else [],
            value_options=cls._value_options(user_id, venture_id) if kind == 'offering' else [],
            offering_options=cls._offering_options(user_id, venture_id) if kind == 'business_model' else [],
            market_options=cls._market_options(user_id, venture_id) if kind in {'competition', 'environment'} else [],
            dependency_options=dependency_snapshot.get('dependency_options', []),
            dependency_malformed_count=dependency_snapshot.get('dependency_malformed_count', 0))
        spec = cls._spec(component_id)
        missing = [label for key, label, required in spec['inputs'] if required and not values.get(key)]
        if result['field_errors'].get(REGISTER_KEYS[kind]) and REGISTER_LABELS[kind] not in missing:
            missing.append(REGISTER_LABELS[kind])
        if missing:
            result.update(status='needs_input', applied_concepts=[])
            result['action_card']['status'] = 'blocked'
            # Keep a reported contradiction visible even in an incomplete draft.
            if not result['discovery_review']['items']:
                result.update(decision=cls._decision(spec, values, missing), action_card=cls._action(spec, values, missing))
        result.update(missing_inputs=missing, evidence_request=cls._evidence_request(spec, values, missing),
                      build_steps=cls._build_steps(spec, missing))
        return VentureKnowledgeCatalog.bind_evaluation(component_id, result)

    @classmethod
    def _economic_missing(cls, values):
        required = list(cls.DEFAULT_INPUTS)
        if 'economic_register' not in values or any(values.get(key) not in (None, '') for key, _, _ in ECONOMIC_INPUTS):
            required += list(ECONOMIC_INPUTS)
        return [label for key, label, needed in required if needed and not values.get(key)]

    @classmethod
    def _economic_signature(cls, values):
        return {key: values.get(key) for key, _, _ in (*cls.DEFAULT_INPUTS, *ECONOMIC_INPUTS)}

    @staticmethod
    def _scenario_review(result, status=None):
        return {'status': status or result['status'], 'field_errors': result.get('field_errors', {}),
            'calculated_metrics': result.get('calculated_metrics', {}),
            'scenario_currency': result.get('scenario_currency'), 'scenario_unit': result.get('scenario_unit'),
            'decision': result['decision'], 'analysis_notes': result.get('analysis_notes', [])}

    @classmethod
    def _saved_scenario_review(cls, values, outputs):
        # Derived values are never accepted merely because a caller or legacy
        # record labels them a calculation. Validate against the exact bounded
        # calculator, but publish nothing when the saved calculation is absent
        # or invalidated. No write or automatic re-analysis is performed here.
        expected = cls._scenario_review(evaluate_economics(values))
        cache = outputs.get('economic_scenario')
        if cache is not None:
            if (isinstance(cache, dict) and set(cache) == {'inputs', 'review'}
                    and cache.get('inputs') == cls._economic_signature(values)
                    and cache.get('review') == expected):
                return expected
            return None
        previous = outputs.get('last_result')
        if not isinstance(previous, dict):
            return None
        if 'scenario_review' in previous:
            return expected if previous['scenario_review'] == expected else None
        # Prior six-input records predate the cache. Check all arithmetic and
        # scope fields; never spread arbitrary persisted result keys publicly.
        keys = ('status', 'field_errors', 'calculated_metrics', 'scenario_currency', 'scenario_unit')
        return expected if all(previous.get(key) == expected.get(key) for key in keys) else None

    @classmethod
    def _economic_evaluation(cls, user_id, venture_id, values, *, include_dependencies=True, dependency_snapshot=None, allow_calculation=False):
        malformed = not isinstance(values, dict)
        values = {'economic_register': None} if malformed else values
        has_register = 'economic_register' in values
        has_scenario = not has_register or any(values.get(key) not in (None, '') for key, _, _ in ECONOMIC_INPUTS)
        calc_concepts = []
        if malformed or not has_scenario:
            scenario = cls._scenario_review({'status': 'not_provided', 'decision': 'No monthly calculation has been provided.'})
        elif allow_calculation:
            calculated = evaluate_economics(values)
            calc_concepts = calculated['applied_concepts']
            scenario = cls._scenario_review(calculated)
        else:
            record = cls._record_for(user_id, venture_id, 'economic_model')
            outputs = record.get_section('outputs', ()) if record else {}
            outputs = outputs if isinstance(outputs, dict) else {}
            scenario = cls._saved_scenario_review(values, outputs)
            if scenario is None:
                scenario = cls._scenario_review({'status': 'needs_recalculation',
                    'decision': 'Run the scenario analysis explicitly before relying on these changed inputs.'})
        if malformed:
            scenario = cls._scenario_review({'status': 'needs_input', 'field_errors': {'unit_label': 'Recover the saved input structure before calculating.'},
                'decision': 'The saved inputs require explicit recovery.'})
        if allow_calculation and has_scenario and not malformed:
            result = dict(calculated)
        else:
            result = {**scenario, 'status': 'needs_review' if scenario['status'] == 'needs_recalculation' else scenario['status'],
                'action_card': {'title': 'Review the monthly scenario', 'why_now': scenario['decision'],
                                'status': 'blocked' if scenario['status'] in {'needs_input', 'needs_recalculation'} else 'ready'},
                'applied_concepts': []}
        # Keep exact old decisions/action labels when a saved calculation is
        # projected; this reads the same six-input function without publishing
        # fresh metrics after an invalidating edit.
        if not allow_calculation and scenario['status'] in {'ready_for_review', 'needs_review', 'needs_input'} and not malformed:
            current = evaluate_economics(values)
            result['action_card'] = current['action_card']
        if has_register:
            if dependency_snapshot is None:
                dependency_snapshot = cls._component_dependency_snapshot(user_id, venture_id, 'economic_model', include_live=include_dependencies)
            review = evaluate_discovery(values, 'economic', evidence_by_id=FoundationEvidence.load(
                user_id, venture_id, evidence_identifiers(values.get('economic_register'), 'economic')),
                dependency_options=dependency_snapshot['dependency_options'], dependency_malformed_count=dependency_snapshot['dependency_malformed_count'])
            result.update(discovery_review=review['discovery_review'])
            result['field_errors'] = {**result.get('field_errors', {}), **review['field_errors']}
            result['analysis_notes'] = [*result.get('analysis_notes', []), *review.get('analysis_notes', [])]
            result['applied_concepts'] = sorted(set(calc_concepts) | set(review['applied_concepts']))
            if review['field_errors'] or review['discovery_review']['items'] or scenario['status'] == 'not_provided':
                result.update(decision=review['decision'], action_card=review['action_card'])
            result['status'] = 'needs_input' if result['field_errors'] else 'needs_review'
        else:
            result['applied_concepts'] = calc_concepts
        common_missing = [label for key, label, _ in cls.DEFAULT_INPUTS if not values.get(key)]
        if common_missing:
            result.update(status='needs_input', calculated_metrics={}, applied_concepts=[])
            result['action_card'] = {**result['action_card'], 'status': 'blocked'}
        result.update(scenario_review=scenario, missing_inputs=cls._economic_missing(values))
        spec = cls._spec('economic_model')
        result.update(evidence_request=cls._evidence_request(spec, values, result['missing_inputs']),
                      build_steps=cls._build_steps(spec, result['missing_inputs']))
        # Ensure old scope metadata cannot leak through the public old/new merge.
        result.update(scenario_currency=scenario.get('scenario_currency'), scenario_unit=scenario.get('scenario_unit'))
        return VentureKnowledgeCatalog.bind_evaluation('economic_model', result)

    @classmethod
    def _goal_evaluation(cls, user_id, venture_id, values):
        register = values.get('goal_register')
        identifiers = []
        if isinstance(register, dict) and isinstance(register.get('goals'), list):
            for goal in register['goals']:
                if isinstance(goal, dict):
                    try:
                        identifiers.extend(link['id'] for link in FoundationEvidence.validate_links(goal.get('evidence_links', [])))
                    except ValueError:
                        pass
        result = evaluate_goals(values, evidence_by_id=FoundationEvidence.load(user_id, venture_id, identifiers))
        spec = cls._spec('goals_outcomes')
        missing = [label for key, label, required in spec['inputs'] if required and not values.get(key)]
        if result['field_errors'].get('goal_register') and 'Goals and decision conditions' not in missing:
            missing.append('Goals and decision conditions')
        if missing:
            result.update(status='needs_input', applied_concepts=[], decision=cls._decision(spec, values, missing),
                          action_card=cls._action(spec, values, missing))
        result.update(missing_inputs=missing, evidence_request=cls._evidence_request(spec, values, missing),
                      build_steps=cls._build_steps(spec, missing))
        return VentureKnowledgeCatalog.bind_evaluation('goals_outcomes', result)

    @classmethod
    def catalogue(
        cls,
        user_id: int,
        venture_id: int | None = None,
        *,
        progressive: bool = False,
        founder_preview_override: bool | None = None,
    ) -> Dict[str, Any]:
        venture_id = cls._resolve_owned_venture(user_id, venture_id)
        records = cls._ensure_records(user_id, venture_id)
        # A catalogue visit initializes the living venture architecture.  This
        # must survive the request teardown even before a founder composes the
        # first component.
        db.session.commit()
        unlock_status = cls.progressive_unlock_status(
            user_id,
            venture_id,
            founder_preview_override=founder_preview_override,
        )
        effective_tiers = set(unlock_status["effective_tiers"])
        by_id = {record.component_id: record for record in records}
        specs_to_project = (
            [spec for spec in cls.SPECS if cls.component_tier(spec[0])[0] in effective_tiers]
            if progressive
            else cls.SPECS
        )
        components = [
            cls._component_public(
                cls._spec(spec[0]),
                by_id[spec[0]],
                unlocked_tiers=effective_tiers,
            )
            for spec in specs_to_project
        ]
        active = [record for record in records if record.applicability not in {"unknown", "planned", "deliberately_deferred", "not_applicable"}]
        return {
            "components": components,
            "coverage_choices": [{"value": key, "label": label} for key, label in cls.COVERAGE_CHOICES],
            "summary": {
                "total": len(components),
                "catalog_total": len(cls.SPECS),
                "active": len(active),
                "needs_definition": len([record for record in records if record.maturity_level == "unknown" and record.applicability != "not_applicable"]),
                "next_focus": cls._next_focus(records),
                "progressive_filtered": progressive,
                "unlocked_tiers": unlock_status["unlocked_tiers"],
                "effective_tiers": unlock_status["effective_tiers"],
                "core_wedge_count": len(cls.CORE_WEDGE_COMPONENT_IDS),
                "unlocked_count": len(unlock_status["unlocked_component_ids"]),
                "locked_count": len(unlock_status["locked_component_ids"]),
                "direct_behavioral_evidence_count": unlock_status["direct_behavioral_evidence_count"],
                "founder_preview_override": unlock_status["founder_preview_override"],
            },
            "operating_principle": "Changepreneurship connects the relevant business methods in the background, so you can focus on the venture decision, evidence and next action.",
        }

    @classmethod
    def progressive_catalogue(
        cls,
        user_id: int,
        venture_id: int | None = None,
        *,
        founder_preview_override: bool | None = None,
    ) -> Dict[str, Any]:
        return cls.catalogue(
            user_id,
            venture_id,
            progressive=True,
            founder_preview_override=founder_preview_override,
        )

    @classmethod
    def history(cls, user_id: int, component_id: str, venture_id=None) -> Dict[str, Any]:
        # Unlike catalogue(), inspection must not initialize any records or
        # flush pending state. Resolve ownership before selecting a snapshot.
        with db.session.no_autoflush:
            venture_id = cls._resolve_owned_venture(user_id, venture_id)
            cls._spec(component_id)
            return project_history(cls._record_for(user_id, venture_id, component_id), component_id)

    @classmethod
    def _relation_live_attention(cls, user_id, venture_id, records):
        """Supported live review signals, never a general semantic verifier."""
        attention = set()
        by_id = {record.component_id: record for record in records}
        today = datetime.now(timezone.utc).date()
        for record in records:
            if record.review_date and record.review_date.date() <= today:
                attention.add(record.component_id)
            inputs = record.get_section('inputs', () if record.component_id in COMPONENT_KINDS else {})
            if not isinstance(inputs, dict):
                attention.add(record.component_id)
            if isinstance(inputs, dict) and inputs:
                if record.component_id in COMPONENT_KINDS:
                    review = cls._discovery_evaluation(user_id, venture_id, record.component_id, inputs, include_dependencies=False)
                    if record.component_id == 'offering_portfolio' and 'offering_register' in inputs:
                        # A current fingerprint is not assurance that a reported
                        # retiring offer remains available to dependent work.
                        # Validate before inspecting legacy JSON; dates alone
                        # never infer a lifecycle transition or execute one.
                        try:
                            offerings = validate_discovery_register(inputs['offering_register'], 'offering')['items']
                            if any(item['lifecycle_stage'] in {'deprecating', 'retired'} for item in offerings):
                                attention.add(record.component_id)
                        except DiscoveryRegisterError:
                            attention.add(record.component_id)
                    if (review.get('field_errors') or (record.component_id in {'economic_model', 'brand_narrative', 'marketing_demand', 'channels_distribution', 'sales_operations', 'customer_success', 'value_streams', 'operations_delivery', 'supply_chain'} and review.get('missing_inputs'))
                            or any(row['issues'] for row in review.get('discovery_review', {}).get('items', []))
                            or review.get('scenario_review', {}).get('status') in {'needs_input', 'needs_review', 'needs_recalculation'}):
                        attention.add(record.component_id)
                elif record.component_id == 'goals_outcomes':
                    review = cls._goal_evaluation(user_id, venture_id, inputs)
                    if review.get('field_errors') or any(row['issues'] for row in review['goal_review']['goals']):
                        attention.add(record.component_id)
            outputs = record.get_section('outputs', {})
            reports = outputs.get('kernel_claims', {}) if isinstance(outputs, dict) else {}
            if not isinstance(reports, dict):
                attention.add(record.component_id)
                continue
            for criterion_id, report in reports.items():
                if not isinstance(report, dict):
                    attention.add(record.component_id)
                    continue
                try:
                    criterion = VentureKernel.spec(criterion_id)
                    if criterion[3][0] != record.component_id or not all(key in by_id for key in criterion[3]):
                        raise ValueError('Incomplete foundation scope')
                    VentureKernel.validate_claim({key: report.get(key) for key in VentureKernel.CLAIM_FIELDS}, today, allow_due=True)
                    recorded_at = datetime.fromisoformat(report.get('recorded_at', ''))
                    if (recorded_at.tzinfo is None or recorded_at.date() > today or report.get('recorded_by') != user_id
                            or report.get('assessment') != 'supporting' or report.get('review_on', '') <= today.isoformat()
                            or report.get('basis_schema') != VentureKernel.BASIS_SCHEMA
                            or report.get('basis') != VentureKernel.basis(criterion, by_id)):
                        attention.add(record.component_id)
                    links = FoundationEvidence.validate_links(report.get('evidence_links', []))
                except (ValueError, TypeError, OverflowError):
                    attention.add(record.component_id)
                    continue
                if links:
                    evidence = FoundationEvidence.load(user_id, venture_id, [link['id'] for link in links])
                    if FoundationEvidence.review(report, evidence)['evidence_status'] != 'current':
                        attention.add(record.component_id)
        return attention

    @classmethod
    def _relations_graph(cls, user_id, venture_id, records=None):
        if records is None:
            records = VentureComponentRecord.query.filter_by(user_id=user_id, venture_id=venture_id).all()
        return ComponentRelations(records, [cls._spec(spec[0]) for spec in cls.SPECS], user_id, venture_id,
                                  live_attention=cls._relation_live_attention(user_id, venture_id, records))

    @classmethod
    def connections(cls, user_id, component_id, venture_id=None):
        with db.session.no_autoflush:
            venture_id = cls._resolve_owned_venture(user_id, venture_id)
            cls._spec(component_id)
            return cls._relations_graph(user_id, venture_id).project(component_id)

    @classmethod
    def update_connections(cls, user_id, component_id, body, venture_id=None):
        with db.session.no_autoflush:
            venture_id = cls._resolve_owned_venture(user_id, venture_id)
            spec = cls._spec(component_id)
            if not isinstance(body, dict) or set(body) - {'base_version', 'venture_id', 'relations'}:
                raise ComponentRelationsError('Invalid component connection request')
            graph = cls._relations_graph(user_id, venture_id)
            record = graph.records.get(component_id)
            cls._check_write_version(record, body.get('base_version'))
            replacement = graph.replacement(component_id, body.get('relations'))
        if record is None:
            # A failed validation cannot initialize any component. The source
            # alone is initialized here; the unique index fences creation races.
            record = VentureComponentRecord(user_id=user_id, venture_id=venture_id,
                component_id=component_id, component_name=spec['title'], domain=spec['domain'],
                definition=spec['definition'], version=1)
            db.session.add(record)
            db.session.flush()
        record.set_section('dependencies', replacement)
        # JsonTextMixin treats fallback=None as {}; use a distinct non-dict
        # sentinel so corrupt legacy JSON is not normalized during invalidation.
        outputs = record.get_section('outputs', ())
        if isinstance(outputs, dict):
            outputs.pop('calculated_metrics', None)
            outputs['analysis_review'] = {
                'status': 'needs_review',
                'changed_fields': ['dependencies'],
                'message': 'Saved analysis may no longer reflect these updated facts. Re-run the analysis to refresh it.',
                'evidence_note': 'Founder-provided information and references are not independently verified.',
            }
            record.set_section('outputs', outputs)
        context = record.get_section('brain_context', ())
        if isinstance(context, dict):
            context.update(applied_concepts=[], applied_knowledge=[])
            record.set_section('brain_context', context)
        cls._record_history(record, 'component_record_updated')
        db.session.commit()
        # Acknowledgment is of a snapshot, not a cross-record transaction lock.
        # Expire loaded targets so the returned review detects concurrent writes.
        db.session.expire_all()
        with db.session.no_autoflush:
            result = cls._relations_graph(user_id, venture_id).project(component_id)
            result['component'] = cls._component_public(spec, record)
        return result

    @classmethod
    def update_coverage(cls, user_id, component_id, body, venture_id=None):
        """Record an explicit arrangement without asserting evidence or maturity."""
        venture_id = cls._resolve_owned_venture(user_id, venture_id)
        cls._spec(component_id)
        fields = {"applicability", "accountable_owner", "current_state"}
        if not isinstance(body, dict) or set(body) - (fields | {"base_version", "venture_id"}):
            raise ValueError("Invalid component coverage fields")
        if type(body.get("base_version")) is not int or body["base_version"] < 1:
            raise ValueError("Provide the current component version")
        status = body.get("applicability")
        if not isinstance(status, str) or status not in cls.VALID_APPLICABILITY:
            raise ValueError("Invalid applicability")
        for field, limit in (("accountable_owner", 160), ("current_state", 4000)):
            if not isinstance(body.get(field), str) or len(body[field]) > limit:
                raise ValueError("Invalid component coverage text")
        values = {field: body[field].strip() for field in fields}
        if status == "not_applicable" and not values["current_state"]:
            raise ValueError("Explain why this component is not applicable")
        cls._ensure_records(user_id, venture_id)
        record = cls._record_for(user_id, venture_id, component_id)
        if record.version != body["base_version"]:
            raise ComponentConflictError("Venture facts changed")
        # Reuse history, invalidation and the ORM version check in one transaction.
        return cls.update(user_id, component_id, values, venture_id, base_version=body["base_version"])

    @staticmethod
    def _check_write_version(record, base_version):
        if type(base_version) is not int or base_version < 1:
            raise InvalidComponentVersionError("Provide the current component version")
        if base_version != (record.version if record is not None else 1):
            raise ComponentConflictError("Venture facts changed")

    @staticmethod
    def _preserved_market_notes(spec, saved_inputs, submitted_inputs):
        # The structured market workflow must not discard pre-existing notes.
        # Unknown payloads remain storage-only, including full UI draft echoes
        # and explicit replacements. Preserve JSON types and null, with no
        # coercion, register migration, or input into new market reasoning.
        if spec['id'] not in {'market_demand', 'competition_ecosystem', 'external_environment', 'strategic_choices', 'competitive_advantage', 'economic_model', 'brand_narrative', 'marketing_demand', 'channels_distribution', 'sales_operations', 'customer_success', 'value_streams', 'operations_delivery', 'supply_chain', 'quality_management', 'organisation_people', 'capabilities_assets', 'technology_architecture', 'data_knowledge', 'ip_innovation', 'planning_projects_change', 'stakeholder_system', 'external_relationships', 'governance_decisions', 'performance_learning', 'risk_control_audit', 'security_privacy_resilience', 'ownership_rights', 'physical_footprint', 'scaling_lifecycle', 'legal_compliance', 'ethics_impact_sustainability', 'industry_modules'}:
            return {}
        known_keys = {key for key, _label, _required in spec['inputs']}
        return {key: value for key, value in {**saved_inputs, **submitted_inputs}.items()
                if key not in known_keys}

    @classmethod
    def compose(cls, user_id: int, component_id: str, values: Dict[str, Any], venture_id: int | None = None, *, base_version=None) -> Dict[str, Any]:
        venture_id = cls._resolve_owned_venture(user_id, venture_id)
        spec = cls._spec(component_id)
        record = cls._record_for(user_id, venture_id, component_id)
        cls._check_write_version(record, base_version)
        if record is None:
            cls._ensure_records(user_id, venture_id)
            record = cls._record_for(user_id, venture_id, component_id)
            cls._check_write_version(record, base_version)
        preserved_market_notes = {}
        if component_id in COMPONENT_KINDS:
            key = REGISTER_KEYS[COMPONENT_KINDS[component_id]]
            saved_inputs = record.get_section('inputs', ())
            if not isinstance(saved_inputs, dict):
                raise DiscoveryRegisterError('Saved discovery inputs require explicit recovery')
            if component_id == 'economic_model':
                values = {**{key: saved_inputs[key] for key, _, _ in (*cls.DEFAULT_INPUTS, *ECONOMIC_INPUTS) if key in saved_inputs}, **values}
            preserved_market_notes = cls._preserved_market_notes(spec, saved_inputs, values)
            if component_id in {'market_demand', 'competition_ecosystem', 'external_environment', 'strategic_choices', 'competitive_advantage', 'economic_model', 'brand_narrative', 'marketing_demand', 'channels_distribution', 'sales_operations', 'customer_success', 'value_streams', 'operations_delivery', 'supply_chain', 'quality_management', 'organisation_people', 'capabilities_assets', 'technology_architecture', 'data_knowledge', 'ip_innovation', 'planning_projects_change', 'stakeholder_system', 'external_relationships', 'governance_decisions', 'performance_learning', 'risk_control_audit', 'security_privacy_resilience', 'ownership_rights', 'physical_footprint', 'scaling_lifecycle', 'legal_compliance', 'ethics_impact_sustainability', 'industry_modules'}:
                values = {key: value for key, value in values.items() if key not in preserved_market_notes}
            if key not in values and key in saved_inputs:
                values = {**values, key: saved_inputs[key]}
            values = cls._validate_discovery_submission(user_id, venture_id, component_id, values)
        structured_key = REGISTER_KEYS[COMPONENT_KINDS[component_id]] if component_id in COMPONENT_KINDS else None
        cleaned = {key: value if key == structured_key else str(value).strip()
                   for key, value in (values or {}).items() if value is not None}
        if component_id == 'goals_outcomes':
            cleaned['goal_register'] = validate_register(values.get('goal_register'))
            for goal in cleaned['goal_register']['goals']:
                FoundationEvidence.check_submission(user_id, venture_id, goal['evidence_links'])
        missing = (cls._economic_missing(cleaned) if component_id == 'economic_model' else
                   [label for key, label, required in spec["inputs"] if required and not cleaned.get(key)])
        status = "needs_input" if missing else "ready_for_review"
        decision = cls._decision(spec, cleaned, missing)
        action = cls._action(spec, cleaned, missing)
        brain_context = VentureKnowledgeCatalog.context_for(component_id, spec["domain"], cleaned)
        evaluation = (cls._goal_evaluation(user_id, venture_id, cleaned) if component_id == 'goals_outcomes'
                      else cls._discovery_evaluation(user_id, venture_id, component_id, cleaned, allow_calculation=True) if component_id in COMPONENT_KINDS
                      else VentureKnowledgeCatalog.evaluate(component_id, cleaned))
        if evaluation:
            applied_concepts = evaluation.pop("applied_concepts", [])
            applied_knowledge = evaluation.pop("applied_knowledge", [])
            for key, label, _required in spec["inputs"]:
                if key in evaluation.get("field_errors", {}) and label not in missing:
                    missing.append(label)
            if missing:
                evaluation.update(status="needs_input")
                if component_id != 'economic_model':
                    evaluation['calculated_metrics'] = {}
                # Numeric validation has its own corrective decision and blocked
                # action. Do not replace these with the earlier generic ready
                # action just because all common text fields were supplied.
                if not evaluation.get("field_errors"):
                    evaluation.update(decision=cls._decision(spec, cleaned, missing),
                                      action_card=cls._action(spec, cleaned, missing))
            brain_context["applied_concepts"] = [] if missing and component_id != 'economic_model' else applied_concepts
            brain_context["applied_knowledge"] = [] if missing and component_id != 'economic_model' else applied_knowledge
            status, decision, action = evaluation["status"], evaluation["decision"], evaluation["action_card"]
        cls._save_build(record, spec, {**preserved_market_notes, **cleaned}, missing, decision, action, brain_context)
        public_result = {"status": status, "missing_inputs": missing, "decision": decision, "evidence_request": cls._evidence_request(spec, cleaned, missing), "action_card": action, "build_steps": cls._build_steps(spec, missing), **evaluation}
        outputs = record.get_section("outputs", {})
        outputs.pop("analysis_review", None)
        outputs.update(calculated_metrics=evaluation.get("calculated_metrics", {}), last_result=public_result)
        if component_id == 'economic_model':
            outputs['economic_scenario'] = {'inputs': cls._economic_signature(cleaned), 'review': evaluation['scenario_review']}
        record.set_section("outputs", outputs)
        cls._record_history(record, "component_composed")
        db.session.commit()
        next_focus = cls._next_focus(cls._ensure_records(user_id, venture_id))
        component = cls._component_public(spec, record)
        if component_id in {'strategic_choices', 'competitive_advantage', 'economic_model', 'brand_narrative', 'marketing_demand', 'channels_distribution', 'sales_operations', 'customer_success', 'value_streams', 'operations_delivery', 'supply_chain', 'quality_management', 'organisation_people', 'capabilities_assets', 'technology_architecture', 'data_knowledge', 'ip_innovation', 'planning_projects_change', 'stakeholder_system', 'external_relationships', 'governance_decisions', 'performance_learning', 'risk_control_audit', 'security_privacy_resilience', 'ownership_rights', 'physical_footprint', 'scaling_lifecycle', 'legal_compliance', 'ethics_impact_sustainability', 'industry_modules'}:
            # Reproject against the committed source facts as well as targets;
            # cycles may acquire attention when this saved choice changes.
            public_result = {**public_result, **component.get('last_result', {})}
        return {"component": component, "record": record.to_dict(), **public_result, "next_focus": next_focus}

    @classmethod
    def update(cls, user_id: int, component_id: str, values: Dict[str, Any], venture_id: int | None = None, *, base_version=None) -> Dict[str, Any]:
        venture_id = cls._resolve_owned_venture(user_id, venture_id)
        spec = cls._spec(component_id)
        # Retain the checked ORM object: clean identity-map entries are weakly
        # referenced, so discarding it can reload a concurrent write as a new
        # baseline and accidentally defeat optimistic locking.
        record = cls._record_for(user_id, venture_id, component_id)
        cls._check_write_version(record, base_version)
        cls._ensure_records(user_id, venture_id)
        if record is None:
            record = cls._record_for(user_id, venture_id, component_id)
        cls._check_write_version(record, base_version)
        preserved_market_notes = {}
        if component_id in COMPONENT_KINDS and not isinstance(record.get_section('inputs', ()), dict):
            raise DiscoveryRegisterError('Saved discovery inputs require explicit recovery')
        if component_id in COMPONENT_KINDS and 'inputs' in values:
            if not isinstance(values['inputs'], dict):
                raise DiscoveryRegisterError('Invalid discovery inputs')
            key = REGISTER_KEYS[COMPONENT_KINDS[component_id]]
            saved_inputs = record.get_section('inputs', {})
            if component_id == 'economic_model':
                values = {**values, 'inputs': {
                    **{key: saved_inputs[key] for key, _, _ in (*cls.DEFAULT_INPUTS, *ECONOMIC_INPUTS) if key in saved_inputs}, **values['inputs']}}
            preserved_market_notes = cls._preserved_market_notes(spec, saved_inputs, values['inputs'])
            if key not in values['inputs'] and key in saved_inputs:
                values = {**values, 'inputs': {**values['inputs'], key: saved_inputs[key]}}
            values = {**values, 'inputs': cls._validate_discovery_submission(
                user_id, venture_id, component_id, values['inputs'])}
        applicability = values.get("applicability", record.applicability)
        explanation = values.get("current_state", record.current_state)
        if applicability == "not_applicable" and (
            not isinstance(explanation, str) or not explanation.strip()
        ):
            raise ValueError("Explain in current_state why this component is not applicable")
        decision_inputs_changed = (
            "inputs" in values and values["inputs"] != record.get_section("inputs", {})
        ) or any(
            section in values and values[section] != record.get_section(section, expected_type())
            for section, expected_type in (("evidence", list), ("assumptions", list), ("dependencies", list))
        ) or any(
            field in values and values[field] != getattr(record, field)
            for field in ("current_state", "desired_state", "accountable_owner", "applicability")
        )
        economic_scenario_changed = component_id == 'economic_model' and (
            ('inputs' in values and cls._economic_signature(values['inputs']) != cls._economic_signature(record.get_section('inputs', {})))
            or any(field in values and values[field] != getattr(record, field)
                   for field in ('current_state', 'desired_state', 'accountable_owner')))
        changed_fact_names = []
        if "inputs" in values and values["inputs"] != record.get_section("inputs", {}):
            prior_inputs = record.get_section("inputs", {})
            next_inputs = values["inputs"]
            if isinstance(prior_inputs, dict) and isinstance(next_inputs, dict):
                changed_fact_names.extend(
                    key for key in set(prior_inputs) | set(next_inputs)
                    if prior_inputs.get(key) != next_inputs.get(key)
                )
            else:
                changed_fact_names.append("inputs")
        changed_fact_names.extend(
            field for field in ("current_state", "desired_state", "accountable_owner", "applicability")
            if field in values and values[field] != getattr(record, field)
        )
        changed_fact_names.extend(
            section for section, expected_type in (("evidence", list), ("assumptions", list), ("dependencies", list))
            if section in values and values[section] != record.get_section(section, expected_type())
        )
        for field in ("applicability", "lifecycle_status", "current_state", "desired_state", "maturity_level", "accountable_owner", "confidence_level"):
            if field in values:
                value = values[field]
                if field == "applicability" and value not in cls.VALID_APPLICABILITY:
                    raise ValueError("Invalid applicability")
                if field == "maturity_level" and value not in cls.VALID_MATURITY:
                    raise ValueError("Invalid maturity level")
                setattr(record, field, value)
        for section, expected_type in cls.RECORD_SECTIONS.items():
            if section in values:
                value = values[section]
                if not isinstance(value, expected_type):
                    raise ValueError(f"{section} must be a {expected_type.__name__}")
                if section == 'dependencies':
                    guard_generic_dependencies(record, value)
                if section == "outputs":
                    derived = {
                        'economic_scenario', 'last_result', 'calculated_metrics',
                        'next_action', 'decision', 'analysis_review',
                    }
                    if component_id == 'economic_model' and derived.intersection(value):
                        raise ValueError("Economic scenario outputs must be generated by the server evaluator")
                    # These fields are server-owned. Ignore caller-supplied
                    # copies while still allowing unrelated founder-authored
                    # outputs in the same update request.
                    value = {key: item for key, item in value.items() if key not in derived}
                    if "kernel_claims" in value:
                        raise ValueError("Foundation reports must be updated through the foundation review")
                    prior_outputs = record.get_section('outputs', {})
                    if isinstance(prior_outputs, dict):
                        value = {
                            **prior_outputs,
                            **value,
                            **{key: prior_outputs[key] for key in derived if key in prior_outputs},
                        }
                    if component_id == 'economic_model':
                        # Scenario projections are exclusively generated by
                        # the checked evaluator, like other derived outputs.
                        if isinstance(prior_outputs, dict) and 'economic_scenario' in prior_outputs:
                            value['economic_scenario'] = prior_outputs['economic_scenario']
                    reports = record.get_section("outputs", {}).get("kernel_claims")
                    if reports is not None:
                        value = {**value, "kernel_claims": reports}
                if section == 'inputs' and component_id == 'goals_outcomes' and 'goal_register' in value:
                    value = {**value, 'goal_register': validate_register(value['goal_register'])}
                    for goal in value['goal_register']['goals']:
                        FoundationEvidence.check_submission(user_id, venture_id, goal['evidence_links'])
                if section == 'inputs' and preserved_market_notes:
                    value = {**preserved_market_notes, **value}
                record.set_section(section, value)
        # These canonical fields are also displayed in the resumable form.
        # A record edit must not be silently undone by composing an old draft.
        draft_inputs = record.get_section("inputs", {})
        for field in ("current_state", "desired_state", "accountable_owner"):
            if field in values:
                draft_inputs[field] = values[field]
        record.set_section("inputs", draft_inputs)
        for field in ("target_date", "review_date"):
            if field in values:
                record_value = values[field]
                if record_value in (None, ""):
                    setattr(record, field, None)
                elif isinstance(record_value, str):
                    try:
                        setattr(record, field, datetime.fromisoformat(record_value.replace("Z", "+00:00")))
                    except ValueError as exc:
                        raise ValueError(f"{field} must be an ISO-8601 date or datetime") from exc
                else:
                    raise ValueError(f"{field} must be an ISO-8601 date or datetime")
        if decision_inputs_changed:
            outputs = record.get_section("outputs", {})
            if economic_scenario_changed:
                outputs.pop('economic_scenario', None)
            # Keep the prior analysis available for comparison, but explicitly
            # mark it stale and remove top-level metrics that could look current.
            outputs.pop("calculated_metrics", None)
            outputs["analysis_review"] = {
                "status": "needs_review",
                "changed_fields": sorted(set(changed_fact_names)),
                "message": "Saved analysis may no longer reflect these updated facts. Re-run the analysis to refresh it.",
                "evidence_note": "Founder-provided information and references are not independently verified.",
            }
            record.set_section("outputs", outputs)
            # Applied provenance describes the current calculation only. Once
            # its inputs change, retain reference knowledge but not a claim
            # that the old analysis was applied to the new facts.
            context = record.get_section("brain_context", {})
            context.update(applied_concepts=[], applied_knowledge=[])
            record.set_section("brain_context", context)
        cls._record_history(record, "component_record_updated")
        db.session.commit()
        return {"component": cls._component_public(spec, record), "record": record.to_dict()}

    @classmethod
    def foundations(cls, user_id, venture_id=None, evidence_after=None):
        venture_id = cls._resolve_owned_venture(user_id, venture_id)
        choices = FoundationEvidence.choices(user_id, venture_id, evidence_after)
        records = cls._ensure_records(user_id, venture_id)
        db.session.commit()
        return {**cls._foundation_review(user_id, venture_id, records), **choices}

    @staticmethod
    def _foundation_review(user_id, venture_id, records):
        identifiers = set()
        for record in records:
            reports = record.get_section('outputs', {}).get('kernel_claims', {})
            if not isinstance(reports, dict):
                continue
            for report in reports.values():
                if not isinstance(report, dict):
                    continue
                try:
                    identifiers.update(link['id'] for link in FoundationEvidence.validate_links(report.get('evidence_links', [])))
                except ValueError:
                    continue
        return VentureKernel.evaluate(records, evidence_by_id=FoundationEvidence.load(user_id, venture_id, identifiers))

    @classmethod
    def update_foundation(cls, user_id, criterion_id, body, venture_id=None):
        venture_id = cls._resolve_owned_venture(user_id, venture_id)
        spec = VentureKernel.spec(criterion_id)
        if set(body) - {"venture_id", "base_version", "basis", "claim"}:
            raise ValueError("Unknown foundation request field")
        if type(body.get("base_version")) is not int or body["base_version"] < 1:
            raise ValueError("Provide the current foundation version")
        if not isinstance(body.get("basis"), str) or len(body["basis"]) != 64:
            raise ValueError("Provide the reviewed foundation basis")
        report = VentureKernel.validate_claim(body.get("claim"))
        FoundationEvidence.check_submission(user_id, venture_id, report.get('evidence_links', []))
        records = cls._ensure_records(user_id, venture_id)
        by_id = {record.component_id: record for record in records}
        record = by_id[spec[3][0]]
        basis = VentureKernel.basis(spec, by_id)
        if record.version != body["base_version"] or basis != body["basis"]:
            raise FoundationConflictError("Venture facts changed; reload and review before saving")
        report.update(basis=basis, basis_schema=VentureKernel.BASIS_SCHEMA,
                      recorded_by=user_id, recorded_at=datetime.now(timezone.utc).isoformat())
        outputs = record.get_section("outputs", {})
        reports = outputs.get("kernel_claims", {})
        outputs["kernel_claims"] = {**reports, criterion_id: report}
        record.set_section("outputs", outputs)
        cls._record_history(record, "foundation_reported")
        # ORM version checks make competing component writes fail rather than
        # overwrite the newly recorded review. The whole request is atomic.
        db.session.commit()
        return {**cls._foundation_review(user_id, venture_id, records),
                **FoundationEvidence.choices(user_id, venture_id)}

    @staticmethod
    def _resolve_owned_venture(
        user_id: int,
        venture_id: int | str | None,
    ) -> int | None:
        if venture_id is None:
            return None
        if type(venture_id) is int:
            normalized_id = venture_id
        elif (
            isinstance(venture_id, str)
            and venture_id.isascii()
            and venture_id.isdigit()
            and len(venture_id) <= 10
            and (venture_id == "0" or not venture_id.startswith("0"))
        ):
            normalized_id = int(venture_id)
        else:
            raise InvalidVentureIdError("Invalid venture ID")
        if not 1 <= normalized_id <= 2_147_483_647:
            raise InvalidVentureIdError("Invalid venture ID")
        if Venture.query.filter_by(id=normalized_id, user_id=user_id).first() is None:
            raise VentureNotFoundError("Venture not found")
        return normalized_id

    @classmethod
    def _ensure_records(cls, user_id: int, venture_id: int | None) -> List[VentureComponentRecord]:
        query = VentureComponentRecord.query.filter_by(user_id=user_id, venture_id=venture_id)
        records = query.all()
        existing = {record.component_id: record for record in records}
        if len(existing) != len(records):
            raise RuntimeError('Duplicate component identities require a preserving reconciliation before use')
        missing = []
        for component_id, name, domain, definition, _dependencies in cls.SPECS:
            if component_id not in existing:
                missing.append(dict(user_id=user_id, venture_id=venture_id, component_id=component_id,
                                    component_name=name, domain=domain, definition=definition))
            elif not existing[component_id].definition:
                existing[component_id].definition = definition
        if missing:
            dialect = db.session.get_bind().dialect.name
            if dialect == 'sqlite':
                from sqlalchemy.dialects.sqlite import insert
            elif dialect == 'postgresql':
                from sqlalchemy.dialects.postgresql import insert
            else:
                raise RuntimeError('Component initialization requires SQLite or PostgreSQL')
            table = VentureComponentRecord.__table__
            columns = ['user_id', 'component_id'] if venture_id is None else ['user_id', 'venture_id', 'component_id']
            predicate = table.c.venture_id.is_(None) if venture_id is None else table.c.venture_id.is_not(None)
            # An explicit conflict target fails closed on an unmigrated DB.
            # Keep loaded ORM instances: refreshing them here could defeat the
            # version baseline already checked by compose/update.
            db.session.execute(insert(table).values(missing).on_conflict_do_nothing(
                index_elements=columns, index_where=predicate))
        db.session.flush()
        existing.update({record.component_id: record for record in query.all()})
        return [existing[component_id] for component_id, *_ in cls.SPECS]

    @staticmethod
    def _record_for(user_id: int, venture_id: int | None, component_id: str) -> VentureComponentRecord | None:
        return VentureComponentRecord.query.filter_by(user_id=user_id, venture_id=venture_id, component_id=component_id).first()

    @classmethod
    def _save_build(cls, record: VentureComponentRecord, spec: Dict[str, Any], values: Dict[str, str], missing: List[str], decision: str, action: Dict[str, str], brain_context: Dict[str, Any]) -> None:
        record.current_state = values.get("current_state") or record.current_state
        record.desired_state = values.get("desired_state") or record.desired_state
        record.accountable_owner = values.get("accountable_owner") or record.accountable_owner
        # Composing a draft does not reassess existing operational choices or
        # evidence. In particular, complete text inputs are not proof and must
        # never raise confidence merely because all required fields are filled.
        # Draft completeness establishes a definition, not live operations or
        # an experiment. Applicability remains an explicit founder decision.
        if record.maturity_level == "unknown" and not missing:
            record.maturity_level = "defined"
        record.set_section("inputs", values)
        for section, additions in (
            ("dependencies", spec["dependencies"]),
            ("assumptions", [values["key_assumption"]] if values.get("key_assumption") else []),
            ("decisions", [{"summary": decision, "source": "component_composition"}]),
            ("actions", [{**action, "source": "component_composition"}]),
        ):
            if section == 'dependencies' and not split_dependencies(record, record.component_id)['writable']:
                continue  # Keep a malformed legacy container available for recovery.
            existing = record.get_section(section, [])
            record.set_section(section, existing + [item for item in additions if item not in existing])
        record.set_section("outputs", {**record.get_section("outputs", {}), "next_action": action["title"], "decision": decision})
        record.set_section("brain_context", brain_context)

    @staticmethod
    def _record_history(record: VentureComponentRecord, event: str) -> None:
        history = record.get_section("version_history", [])
        record.version += 1
        snapshot = record.to_dict()
        snapshot.pop("version_history", None)
        history.append({"version": record.version, "event": event, "at": datetime.now(timezone.utc).isoformat(), "snapshot": snapshot})
        record.set_section("version_history", history[-30:])

    @classmethod
    def _next_focus(cls, records: Iterable[VentureComponentRecord]) -> str | None:
        by_id = {record.component_id: record for record in records}
        goals = by_id.get('goals_outcomes')
        if goals and goals.applicability != 'not_applicable' and goals.get_section('inputs', {}).get('goal_register'):
            review = cls._goal_evaluation(goals.user_id, goals.venture_id, goals.get_section('inputs', {}))
            if any((row['decision_signal'] in ('stop', 'pivot') and row['signal_reason'])
                   or {'overdue', 'review_due', 'timing_review'}.intersection(row['issues'])
                   for row in review['goal_review']['goals']):
                return 'goals_outcomes'
        for component_id in COMPONENT_KINDS:
            record = by_id.get(component_id)
            inputs = record.get_section('inputs', ()) if record else {}
            if record and record.applicability != 'not_applicable' and (not isinstance(inputs, dict) or inputs):
                review = cls._discovery_evaluation(record.user_id, record.venture_id, component_id, inputs)
                discovery_review = review.get('discovery_review', {'items': [], 'malformed': False})
                if discovery_review['malformed']:
                    return component_id
                if any({'contradiction_reported', 'mixed_findings', 'opportunity_window_elapsed'}.intersection(row['issues'])
                       for row in discovery_review['items']):
                    return component_id
                if component_id == 'economic_model':
                    if (review.get('scenario_review', {}).get('status') in {'needs_input', 'needs_review', 'needs_recalculation'}
                            or any(row['issues'] for row in discovery_review['items'])):
                        return component_id
                    continue
                if component_id in {'brand_narrative', 'marketing_demand', 'channels_distribution', 'sales_operations', 'customer_success', 'value_streams', 'operations_delivery', 'supply_chain', 'quality_management', 'organisation_people', 'capabilities_assets', 'technology_architecture', 'data_knowledge', 'ip_innovation', 'planning_projects_change', 'stakeholder_system', 'external_relationships', 'governance_decisions', 'risk_control_audit', 'security_privacy_resilience', 'ownership_rights', 'physical_footprint', 'scaling_lifecycle', 'legal_compliance', 'ethics_impact_sustainability', 'industry_modules'} and any(row['issues'] for row in discovery_review['items']):
                    return component_id
                if component_id == 'offering_portfolio' and any(
                        row.get('value_status') in {'changed', 'needs_review', 'unavailable'}
                        or {'retirement_date_due', 'retirement_date_future'}.intersection(row['issues'])
                        for row in review['discovery_review']['items']):
                    return component_id
                if component_id == 'business_model' and any(
                        row.get('offering_status') in {'changed', 'needs_review', 'unavailable'}
                        or 'offering_lifecycle_needs_review' in row['issues']
                        for row in review['discovery_review']['items']):
                    return component_id
                if component_id == 'market_demand' and any(
                        row.get('customer_status') in {'changed', 'needs_review', 'unavailable'}
                        or {'market_estimate_hierarchy_invalid', 'market_estimate_zero_denominator'}.intersection(row['issues'])
                        for row in review['discovery_review']['items']):
                    return component_id
                if component_id == 'competition_ecosystem' and any(
                        row.get('market_status') in {'changed', 'needs_review', 'unavailable'}
                        or {'comparison_not_comparable', 'comparison_observation_future'}.intersection(row['issues'])
                        for row in review['discovery_review']['items']):
                    return component_id
                if component_id == 'external_environment' and any(
                        row.get('market_status') in {'changed', 'needs_review', 'unavailable'}
                        or {'signal_observed_reported', 'signal_mixed_reported', 'signal_review_due', 'signal_needs_evidence',
                            'signal_observation_future', 'signal_review_before_observation'}.intersection(row['issues'])
                        for row in review['discovery_review']['items']):
                    return component_id
                if component_id == 'strategic_choices' and any(
                        {'dependency_needs_review', 'dependency_structure_malformed', 'pivot_condition_reported',
                         'abandonment_condition_reported', 'condition_observed_reported', 'condition_mixed_reported',
                         'condition_review_due', 'condition_needs_evidence', 'option_needs_evidence',
                         'condition_observation_future', 'condition_review_before_observation'}.intersection(row['issues'])
                        for row in review['discovery_review']['items']):
                    return component_id
                if component_id == 'competitive_advantage' and any(
                        {'dependency_needs_review', 'dependency_structure_malformed', 'advantage_claim_needs_evidence',
                         'advantage_actions_not_evidence', 'advantage_durability_context_missing',
                         'advantage_replication_context_missing', 'advantage_substitution_context_missing'}.intersection(row['issues'])
                        for row in review['discovery_review']['items']):
                    return component_id
        # Relation attention is evaluated read-time; no downstream record is
        # rewritten and no declaration promotes confidence or authorizes work.
        if by_id:
            first = next(iter(by_id.values()))
            graph = cls._relations_graph(first.user_id, first.venture_id, list(by_id.values()))
            for component_id, *_ in cls.SPECS:
                if by_id[component_id].applicability != 'not_applicable' and (
                        graph.parts[component_id]['malformed_count'] or
                        any(row['issues'] for row in graph.rows[component_id])):
                    return component_id
        for component_id, *_ in cls.SPECS:
            record = by_id[component_id]
            if record.applicability == "not_applicable":
                continue
            # Explicit exclusion is acknowledged for a work suggestion only;
            # it does not satisfy the independently evaluated foundations.
            if record.maturity_level == "unknown" and all(by_id[dependency].maturity_level != "unknown" or by_id[dependency].applicability == "not_applicable" for dependency in cls._spec(component_id)["dependencies"]):
                return component_id
        if by_id["performance_learning"].applicability != "not_applicable":
            return "performance_learning"
        return next((component_id for component_id, *_ in cls.SPECS
                     if by_id[component_id].applicability != "not_applicable"), None)

    @staticmethod
    def _decision(spec: Dict[str, Any], values: Dict[str, str], missing: List[str]) -> str:
        if missing:
            return "Complete the missing inputs before treating this part of the venture as a decision. Changepreneurship keeps the uncertainty visible rather than filling gaps with assumptions."
        return f"Define {spec['title'].lower()} around the current state, desired state and accountable owner you supplied. The brain will keep its dependencies, evidence needs and next action connected to the wider venture."

    @staticmethod
    def _action(spec: Dict[str, Any], values: Dict[str, str], missing: List[str]) -> Dict[str, str]:
        if missing:
            return {"title": "Complete the decision inputs", "why_now": f"{len(missing)} essential input(s) are missing.", "status": "blocked"}
        return {"title": f"Validate the key assumption for {spec['title'].lower()}", "why_now": "This keeps the component evidence-led before it becomes a fixed operating commitment.", "status": "ready"}

    @staticmethod
    def _evidence_request(spec: Dict[str, Any], values: Dict[str, str], missing: List[str]) -> str:
        if missing:
            return "Specify the current decision inputs first; then Changepreneurship can ask for the evidence that matters."
        return f"Collect direct evidence that tests: {values.get('key_assumption') or 'the central assumption in this component'}."

    @staticmethod
    def _build_steps(spec: Dict[str, Any], missing: List[str]) -> List[str]:
        if missing:
            return ["Clarify the current state.", "Name the accountable owner.", "State the assumption that needs evidence."]
        return ["Review the component with its accountable owner.", "Collect the requested evidence.", "Reassess the connected venture decisions after the evidence changes."]
