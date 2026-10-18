"""Evidence-aware discovery decisions, never automatic validation or demand scores."""
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP, localcontext
import hashlib
import json
import re

from src.data.discovery_fields import FINDINGS, FUNDING_MODELS, TEST_STAGES, LIFECYCLE_STAGES, EXCHANGE_KINDS, MARKET_UNITS, ALTERNATIVE_KINDS, COMPARISON_CHOICES, SIGNAL_STATES, INTENDED_DECISIONS, ECONOMIC_PRICING_MODES, BRAND_RECORD_KINDS, BRAND_PERMISSION_STATES, REGISTER_KEYS, TEXT_FIELDS
from src.services.foundation_evidence import FoundationEvidence, EvidenceLinkConflict
from src.data.discovery_fields import MARKETING_ACTIVITY_STATES, MARKETING_COMMUNICATION_MODES, MARKETING_CONTACT_STATES
from src.data.discovery_fields import CHANNEL_ROUTE_STATES, CHANNEL_DISTRIBUTION_MODES, CHANNEL_ACCESS_STATES, CHANNEL_AVAILABILITY_STATES
from src.data.discovery_fields import SALES_CHOICES, CUSTOMER_SUCCESS_CHOICES, VALUE_STREAMS_CHOICES, OPERATIONS_CHOICES, OPERATIONS_QUANTITIES, OPERATIONS_DATES
from src.data.discovery_fields import (SUPPLY_CHAIN_CHOICES, SUPPLY_CHAIN_AREA_FIELDS, SUPPLY_CHAIN_AREA_TOPICS,
    SUPPLY_CHAIN_CONTEXT_FIELDS, SUPPLY_CHAIN_DATES, SUPPLY_CHAIN_EVIDENCE_FIELDS)
from src.data.discovery_fields import (QUALITY_TOPICS, QUALITY_CONTEXT_FIELDS, QUALITY_AREA_FIELDS,
    QUALITY_STATES, QUALITY_DATES, QUALITY_EVIDENCE_FIELDS)
from src.data.discovery_fields import (ORGANISATION_PEOPLE_TOPICS, ORGANISATION_PEOPLE_STATES,
    ORGANISATION_PEOPLE_EVIDENCE_FIELDS, ORGANISATION_PEOPLE_DATES)
from src.data.discovery_fields import (CAPABILITIES_ASSETS_TOPICS, CAPABILITIES_ASSETS_STATES,
    CAPABILITIES_ASSETS_EVIDENCE_FIELDS, CAPABILITIES_ASSETS_DATES)
from src.data.discovery_fields import (TECHNOLOGY_ARCHITECTURE_TOPICS, TECHNOLOGY_ARCHITECTURE_STATES,
    TECHNOLOGY_ARCHITECTURE_EVIDENCE_FIELDS, TECHNOLOGY_ARCHITECTURE_DATES)
from src.data.discovery_fields import (DATA_KNOWLEDGE_TOPICS, DATA_KNOWLEDGE_STATES,
    DATA_KNOWLEDGE_EVIDENCE_FIELDS, DATA_KNOWLEDGE_DATES)
from src.data.discovery_fields import (IP_INNOVATION_TOPICS, IP_INNOVATION_STATES,
    IP_INNOVATION_EVIDENCE_FIELDS, IP_INNOVATION_DATES)
from src.data.discovery_fields import (PLANNING_CHANGE_TOPICS, PLANNING_CHANGE_STATES,
    PLANNING_CHANGE_REPORTED_STATES, PLANNING_CHANGE_EVIDENCE_FIELDS, PLANNING_CHANGE_DATES)
from src.data.discovery_fields import (STAKEHOLDER_TOPICS, STAKEHOLDER_STATES,
    STAKEHOLDER_REPORTED_STATES, STAKEHOLDER_EVIDENCE_FIELDS, STAKEHOLDER_DATES)
from src.data.discovery_fields import (EXTERNAL_RELATIONSHIP_TOPICS, EXTERNAL_RELATIONSHIP_TYPES,
    EXTERNAL_RELATIONSHIP_STATES, EXTERNAL_RELATIONSHIP_LIFECYCLE, EXTERNAL_ARRANGEMENT_STATES,
    EXTERNAL_RELATIONSHIP_EVIDENCE_FIELDS, EXTERNAL_RELATIONSHIP_DATES,
    _governance_observation_key, _governance_date_key)
from src.data.discovery_fields import (GOVERNANCE_TOPICS, GOVERNANCE_STATES, GOVERNANCE_DECISION_STATES,
    GOVERNANCE_EVIDENCE_FIELDS, GOVERNANCE_DATES)
from src.data.discovery_fields import (RISK_CONTEXT_FIELDS, SECURITY_RECORD_TYPES,
    OWNERSHIP_RECORD_TYPES, OWNERSHIP_STATES)
from src.data.discovery_fields import (PHYSICAL_RECORD_TYPES, PHYSICAL_STATES, PHYSICAL_SETTINGS,
    PHYSICAL_CONTROL_CONTEXTS)
from src.data.discovery_fields import (SCALING_RECORD_TYPES, SCALING_PHASES, SCALING_INTENTS,
    SCALING_STATES)
from src.data.discovery_fields import (LEGAL_RECORD_TYPES, LEGAL_REQUIREMENT_AREAS, LEGAL_APPLICABILITY,
    LEGAL_STATES)
from src.data.discovery_fields import (ETHICS_RECORD_TYPES, ETHICS_FOCUS_AREAS, ETHICS_APPLICABILITY,
    ETHICS_STATES)
from src.data.discovery_fields import INDUSTRY_RECORD_TYPES, INDUSTRY_STATES


class DiscoveryRegisterError(ValueError):
    """A submitted structured register cannot be stored safely."""


class ProblemLinkConflict(EvidenceLinkConflict):
    """A selected problem has changed since the founder reviewed it."""


class CustomerLinkConflict(EvidenceLinkConflict):
    """A selected customer record changed after its content was reviewed."""


class ValueLinkConflict(EvidenceLinkConflict):
    """A selected value promise changed after its content was reviewed."""


class OfferingLinkConflict(EvidenceLinkConflict):
    """A selected offering changed after its content was reviewed."""


class MarketLinkConflict(EvidenceLinkConflict):
    """A selected market account changed after its content was reviewed."""


def utc_today():
    return datetime.now(timezone.utc).date()


def _date(value):
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        raise ValueError('Invalid calendar date')
    return date.fromisoformat(value)


def validate_problem_links(value):
    if not isinstance(value, list) or len(value) > 50:
        raise DiscoveryRegisterError('Invalid problem links')
    result, seen = [], set()
    for link in value:
        if (not isinstance(link, dict) or set(link) != {'id', 'basis'}
                or not isinstance(link['id'], str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', link['id'])
                or link['id'] in seen or not isinstance(link['basis'], str)
                or not re.fullmatch('[0-9a-f]{64}', link['basis'])):
            raise DiscoveryRegisterError('Invalid problem link')
        result.append(dict(link))
        seen.add(link['id'])
    return result


def validate_exchange_flows(value):
    """Descriptive partial drafts only: no transfers, execution or auto-repair."""
    keys = {'id', 'kind', 'from_party', 'to_party', 'description', 'condition', 'risk_owner'}
    if not isinstance(value, list) or len(value) > 50:
        raise DiscoveryRegisterError('Invalid exchange flows')
    result, seen = [], set()
    for item in value:
        if (not isinstance(item, dict) or set(item) - keys
                or any(not isinstance(text, str) or len(text) > 2000 for text in item.values())
                or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', item.get('id', ''))
                or item['id'] in seen or item.get('kind', 'unknown') not in EXCHANGE_KINDS):
            raise DiscoveryRegisterError('Invalid exchange flow')
        row = {key: item.get(key, '').strip() for key in keys}
        row['kind'] = item.get('kind', 'unknown')
        result.append(row)
        seen.add(row['id'])
    return result


MARKET_CONTEXT_KEYS = ('unit', 'currency', 'geography', 'period', 'population', 'source', 'method', 'assumptions')
MARKET_AMOUNT_KEYS = ('tam', 'sam', 'som')
MARKET_RATIO_KEYS = ('sam_of_tam_percent', 'som_of_sam_percent', 'som_of_tam_percent')


def validate_market_estimate(value):
    """Strict decimal text; a qualitative market never requires this object."""
    if not isinstance(value, dict) or set(value) - set(MARKET_CONTEXT_KEYS + MARKET_AMOUNT_KEYS):
        raise DiscoveryRegisterError('Invalid market estimate')
    if not value:
        return {}
    if any(not isinstance(text, str) or len(text) > 2000 for text in value.values()):
        raise DiscoveryRegisterError('Invalid market estimate fields')
    result = {key: value.get(key, '').strip() for key in MARKET_CONTEXT_KEYS}
    result['unit'] = value.get('unit', 'unknown')
    if result['unit'] not in MARKET_UNITS:
        raise DiscoveryRegisterError('Invalid market estimate unit')
    currency = value.get('currency', '')
    if currency and (result['unit'] != 'currency' or not re.fullmatch(r'[A-Z]{3}', currency)):
        raise DiscoveryRegisterError('Invalid market estimate currency')
    result['currency'] = currency
    for key in MARKET_AMOUNT_KEYS:
        amount = value.get(key, '')
        if amount and (len(amount) > 40 or not re.fullmatch(r'(?:0|[1-9][0-9]*)(?:\.[0-9]{1,6})?', amount)
                       or Decimal(amount) > Decimal('1000000000000000')):
            raise DiscoveryRegisterError('Invalid market estimate amount')
        result[key] = amount
    return result


def review_market_estimate(value):
    """Compare declared same-scope estimates; never infer demand or revenue."""
    context = {key: value.get(key, 'unknown' if key == 'unit' else '') for key in MARKET_CONTEXT_KEYS}
    amounts = {key: value.get(key, '') for key in MARKET_AMOUNT_KEYS}
    result = {'status': 'not_provided' if not value else 'needs_review', 'is_estimate': True,
              'context': context, 'values': amounts, 'ratios': dict.fromkeys(MARKET_RATIO_KEYS),
              'missing_fields': [], 'issues': []}
    if not value:
        return result
    missing_context = [key for key in ('unit', 'geography', 'period', 'population', 'source', 'method', 'assumptions')
                       if not context[key] or (key == 'unit' and context[key] == 'unknown')]
    if context['unit'] == 'currency' and not context['currency']:
        missing_context.append('currency')
    missing_amounts = [key for key in MARKET_AMOUNT_KEYS if amounts[key] == '']
    result['missing_fields'] = missing_context + missing_amounts
    if missing_context:
        result['issues'].append('market_estimate_context_missing')
    if missing_amounts:
        result['issues'].append('market_estimate_amounts_missing')
    if result['missing_fields']:
        result['status'] = 'needs_input'
        return result
    tam, sam, som = (Decimal(amounts[key]) for key in MARKET_AMOUNT_KEYS)
    if not Decimal(0) <= som <= sam <= tam:
        result['issues'].append('market_estimate_hierarchy_invalid')
        return result
    # Bound inputs to 1e15/6 fractional places and use ample Decimal precision.
    # Explicit decimal rounding avoids binary float and denominator-zero fiction.
    with localcontext() as context:
        context.prec = 60
        for key, numerator, denominator in zip(MARKET_RATIO_KEYS, (sam, som, som), (tam, sam, tam)):
            if denominator == 0:
                if 'market_estimate_zero_denominator' not in result['issues']:
                    result['issues'].append('market_estimate_zero_denominator')
            else:
                result['ratios'][key] = format((numerator / denominator * 100).quantize(
                    Decimal('0.01'), rounding=ROUND_HALF_UP), '.2f')
    return result


def validate_alternative_comparisons(value):
    keys = {'id', 'name', 'kind', 'criterion', 'own_offer', 'alternative_offer', 'comparison', 'source', 'observed_on', 'limitations'}
    if not isinstance(value, list) or len(value) > 50:
        raise DiscoveryRegisterError('Invalid alternative comparisons')
    result, seen = [], set()
    for item in value:
        if (not isinstance(item, dict) or set(item) - keys
                or any(not isinstance(text, str) or len(text) > 2000 for text in item.values())
                or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', item.get('id', '')) or item['id'] in seen
                or item.get('kind', 'unknown') not in ALTERNATIVE_KINDS
                or item.get('comparison', 'unknown') not in COMPARISON_CHOICES):
            raise DiscoveryRegisterError('Invalid alternative comparison')
        row = {key: item.get(key, '').strip() for key in keys}
        row.update(kind=item.get('kind', 'unknown'), comparison=item.get('comparison', 'unknown'))
        if row['observed_on']:
            try:
                _date(row['observed_on'])
            except ValueError as exc:
                raise DiscoveryRegisterError('Invalid comparison date') from exc
        seen.add(row['id'])
        result.append(row)
    return result


def review_alternative_comparisons(items, today):
    result = {'status': 'not_provided' if not items else 'needs_review',
              'items': [], 'counts': dict.fromkeys(ALTERNATIVE_KINDS, 0)}
    for item in items:
        issues = ['comparison_' + key + '_missing' for key in
                  ('name', 'criterion', 'own_offer', 'alternative_offer', 'source', 'observed_on', 'limitations') if not item[key]]
        if item['kind'] == 'unknown':
            issues.append('comparison_kind_unknown')
        if item['comparison'] == 'unknown':
            issues.append('comparison_result_unknown')
        if item['observed_on'] and _date(item['observed_on']) > today:
            issues.append('comparison_observation_future')
        status = 'needs_input' if issues else 'needs_review'
        if item['comparison'] == 'not_comparable':
            issues.append('comparison_not_comparable')
        result['items'].append({'id': item['id'], 'kind': item['kind'], 'status': status, 'issues': issues})
        result['counts'][item['kind']] += 1
        if status == 'needs_input':
            result['status'] = 'needs_input'
    return result


SIGNAL_TEXT_KEYS = frozenset({'id', 'title', 'driver', 'indicator', 'watch_condition', 'latest_observation', 'observed_on',
    'source', 'limitations', 'reported_state', 'possible_consequence', 'planned_response', 'responsible_person', 'review_on'})
MAX_ENVIRONMENT_EVIDENCE_OCCURRENCES = 1000


def validate_early_warning_signals(value):
    if not isinstance(value, list) or len(value) > 50:
        raise DiscoveryRegisterError('Invalid early-warning signals')
    result, seen = [], set()
    for item in value:
        if (not isinstance(item, dict) or set(item) - (SIGNAL_TEXT_KEYS | {'evidence_links'})
                or any(not isinstance(item[key], str) or len(item[key]) > 2000 for key in SIGNAL_TEXT_KEYS & item.keys())
                or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', item.get('id', '')) or item['id'] in seen
                or item.get('reported_state', 'unknown') not in SIGNAL_STATES):
            raise DiscoveryRegisterError('Invalid early-warning signal')
        row = {key: item.get(key, '').strip() for key in SIGNAL_TEXT_KEYS}
        row['reported_state'] = item.get('reported_state', 'unknown')
        try:
            for key in ('observed_on', 'review_on'):
                if row[key]:
                    _date(row[key])
            row['evidence_links'] = FoundationEvidence.validate_links(item.get('evidence_links', []))
        except ValueError as exc:
            raise DiscoveryRegisterError('Invalid signal date or source') from exc
        seen.add(row['id'])
        result.append(row)
    return result


def environment_evidence_links(register):
    """Already-validated occurrences: do not deduplicate different reviewed bases."""
    return [link for item in register['items'] for subject in [item, *item['early_warning_signals']]
            for link in subject['evidence_links']]


def review_early_warning_signals(items, evidence, today):
    result = {'status': 'not_provided' if not items else 'needs_review', 'items': []}
    plan_keys = ('title', 'driver', 'indicator', 'watch_condition', 'possible_consequence', 'planned_response',
                 'responsible_person', 'review_on', 'limitations')
    for item in items:
        errors = {key: 'Complete this watch-plan detail.' for key in plan_keys if not item[key]}
        issues = ['signal_' + key + '_missing' for key in errors]
        known = item['reported_state'] != 'unknown'
        if known:
            for key in ('latest_observation', 'observed_on', 'source'):
                if not item[key]:
                    errors[key] = 'Describe and date the reported observation and its source.'
                    issues.append('signal_' + key + '_missing')
            if not item['evidence_links']:
                errors['evidence_links'] = 'Select the sources reviewed for this signal, not only its parent account.'
        if item['observed_on'] and _date(item['observed_on']) > today:
            errors['observed_on'] = 'An observation cannot be dated in the future.'
            issues.append('signal_observation_future')
        if item['review_on'] and item['observed_on'] and _date(item['review_on']) < _date(item['observed_on']):
            errors['review_on'] = 'The review date cannot precede the reported observation.'
            issues.append('signal_review_before_observation')
        due = bool(item['review_on'] and _date(item['review_on']) <= today)
        if due:
            issues.append('signal_review_due')
        if item['reported_state'] in {'observed', 'mixed'}:
            issues.append('signal_observed_reported' if item['reported_state'] == 'observed' else 'signal_mixed_reported')
        source = _source_review(item, evidence, allow_desk=True)
        if source['evidence_status'] != 'current' and (known or item['evidence_links']):
            issues.append('signal_needs_evidence')
        status = 'needs_input' if errors else 'needs_review'
        if errors:
            result['status'] = 'needs_input'
        result['items'].append({'id': item['id'], 'title': item['title'], 'reported_state': item['reported_state'],
            'status': status, 'issues': issues, 'field_errors': errors, 'review_due': due, **source})
    return result


OPTION_TEXT_KEYS = frozenset({'id', 'title', 'approach', 'expected_outcome', 'trade_off', 'resources_required',
    'dependencies', 'risks', 'reversibility', 'selection_criteria'})
CONDITION_TEXT_KEYS = frozenset({'id', 'title', 'condition', 'intended_decision', 'reported_state', 'observation',
    'observed_on', 'source', 'limitations', 'responsible_person', 'review_on'})
MAX_STRATEGY_EVIDENCE_OCCURRENCES = 1000


def validate_strategy_rows(value, *, conditions=False):
    keys = CONDITION_TEXT_KEYS if conditions else OPTION_TEXT_KEYS
    if not isinstance(value, list) or len(value) > 50:
        raise DiscoveryRegisterError('Invalid strategic rows')
    result, seen = [], set()
    for item in value:
        if (not isinstance(item, dict) or set(item) - (keys | {'evidence_links'})
                or any(not isinstance(item[key], str) or len(item[key]) > 2000 for key in keys & item.keys())
                or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', item.get('id', '')) or item['id'] in seen):
            raise DiscoveryRegisterError('Invalid strategic row')
        row = {key: item.get(key, '').strip() for key in keys}
        if conditions:
            row['intended_decision'] = item.get('intended_decision', 'unknown')
            row['reported_state'] = item.get('reported_state', 'unknown')
            if row['intended_decision'] not in INTENDED_DECISIONS or row['reported_state'] not in SIGNAL_STATES:
                raise DiscoveryRegisterError('Invalid reported decision state')
        try:
            for key in ('observed_on', 'review_on') if conditions else ():
                if row[key]:
                    _date(row[key])
            row['evidence_links'] = FoundationEvidence.validate_links(item.get('evidence_links', []))
        except ValueError as exc:
            raise DiscoveryRegisterError('Invalid strategic source or date') from exc
        seen.add(row['id'])
        result.append(row)
    return result


def validate_dependency_relation_ids(value):
    if (not isinstance(value, list) or len(value) > 50
            or any(not isinstance(identifier, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', identifier) for identifier in value)
            or len(set(value)) != len(value)):
        raise DiscoveryRegisterError('Invalid strategic dependency references')
    return list(value)


def strategy_evidence_links(register):
    return [link for item in register['items'] for subject in [item, *item['decision_options'], *item['decision_conditions']]
            for link in subject['evidence_links']]


def review_strategy_options(items, selected_id, evidence):
    result = {'status': 'not_provided' if not items else 'needs_review', 'selected_option_id': selected_id, 'items': []}
    for item in items:
        errors = {key: 'Describe this option and its trade-offs.' for key in sorted(OPTION_TEXT_KEYS - {'id'}) if not item[key]}
        issues = ['option_' + key + '_missing' for key in errors]
        source = _source_review(item, evidence)
        if source['evidence_status'] != 'current':
            issues.append('option_needs_evidence')
        status = 'needs_input' if errors else 'needs_review'
        if errors:
            result['status'] = 'needs_input'
        result['items'].append({'id': item['id'], 'title': item['title'], 'selected': item['id'] == selected_id,
            'status': status, 'issues': issues, 'field_errors': errors, **source})
    return result


def review_decision_conditions(items, evidence, today):
    result = {'status': 'not_provided' if not items else 'needs_review', 'items': []}
    for item in items:
        errors = {key: 'Complete this decision-condition detail.' for key in
                  ('title', 'condition', 'limitations', 'responsible_person', 'review_on') if not item[key]}
        issues = ['condition_' + key + '_missing' for key in errors]
        if item['intended_decision'] == 'unknown':
            errors['intended_decision'] = 'State which decision should be reviewed, not automatically executed.'
            issues.append('condition_intended_decision_unknown')
        known = item['reported_state'] != 'unknown'
        if known:
            for key in ('observation', 'observed_on', 'source'):
                if not item[key]:
                    errors[key] = 'Describe and date the reported condition and its source.'
                    issues.append('condition_' + key + '_missing')
            if not item['evidence_links']:
                errors['evidence_links'] = 'Select this condition’s own reviewed sources.'
        if item['observed_on'] and _date(item['observed_on']) > today:
            errors['observed_on'] = 'An observation cannot be dated in the future.'
            issues.append('condition_observation_future')
        if item['review_on'] and item['observed_on'] and _date(item['review_on']) < _date(item['observed_on']):
            errors['review_on'] = 'The review date cannot precede the observation.'
            issues.append('condition_review_before_observation')
        due = bool(item['review_on'] and _date(item['review_on']) <= today)
        if due:
            issues.append('condition_review_due')
        if item['reported_state'] in {'observed', 'mixed'}:
            issues.append('condition_' + item['reported_state'] + '_reported')
            if item['intended_decision'] in {'pivot', 'abandon'}:
                issues.append('pivot_condition_reported' if item['intended_decision'] == 'pivot' else 'abandonment_condition_reported')
        source = _source_review(item, evidence)
        if source['evidence_status'] != 'current' and (known or item['evidence_links']):
            issues.append('condition_needs_evidence')
        status = 'needs_input' if errors else 'needs_review'
        if errors:
            result['status'] = 'needs_input'
        result['items'].append({'id': item['id'], 'title': item['title'], 'intended_decision': item['intended_decision'],
            'reported_state': item['reported_state'], 'status': status, 'issues': issues, 'field_errors': errors,
            'review_due': due, **source})
    return result


def review_strategy_dependencies(identifiers, options):
    by_id = {option['id']: option for option in options}
    rows = []
    for identifier in identifiers:
        option = by_id.get(identifier)
        rows.append({'id': identifier, 'type': option['type'] if option else None,
            'target_component_id': option['target_component_id'] if option else None,
            'target_title': option.get('target_title') if option else None,
            'status': option['status'] if option else 'unavailable',
            'issues': list(option['issues']) if option else ['dependency_unavailable']})
    return {'status': 'needs_review' if rows else 'not_provided', 'items': rows}


def validate_register(value, kind):
    """Partial answers are valid drafts; corrupt shape is never normalized away."""
    if (not isinstance(value, dict) or set(value) != {'items'}
            or not isinstance(value['items'], list) or len(value['items']) > 50):
        raise DiscoveryRegisterError('Invalid discovery register')
    allowed = TEXT_FIELDS[kind] | {'evidence_links'} | {'customer': {'problem_links'}, 'value': {'customer_links'},
                                                       'offering': {'value_links'},
                                                       'business_model': {'offering_links', 'exchange_flows'},
                                                       'market': {'customer_links', 'market_estimate'},
                                                       'competition': {'market_links', 'alternative_comparisons'},
                                                       'environment': {'market_links', 'early_warning_signals'},
                                                       'strategy': {'decision_options', 'decision_conditions', 'dependency_relation_ids'},
                                                       'advantage': {'dependency_relation_ids'}, 'economic': {'dependency_relation_ids'},
                                                       'brand': {'dependency_relation_ids'}, 'marketing': {'dependency_relation_ids'},
                                                       'channels': {'dependency_relation_ids'}, 'sales': {'dependency_relation_ids'},
                                                       'customer_success': {'dependency_relation_ids'}, 'value_streams': {'dependency_relation_ids'}, 'operations': {'dependency_relation_ids'},
                                                       'supply_chain': {'dependency_relation_ids', *SUPPLY_CHAIN_EVIDENCE_FIELDS},
                                                       'quality_management': {'dependency_relation_ids', *QUALITY_EVIDENCE_FIELDS},
                                                       'performance_learning': {'dependency_relation_ids'},
                                                       'risk_control_audit': {'dependency_relation_ids'},
                                                       'security_privacy_resilience': {'dependency_relation_ids'},
                                                       'ownership_rights': {'dependency_relation_ids'},
                                                       'physical_footprint': {'dependency_relation_ids'},
                                                       'scaling_lifecycle': {'dependency_relation_ids'},
                                                       'legal_compliance': {'dependency_relation_ids'},
                                                       'ethics_impact_sustainability': {'dependency_relation_ids'},
                                                       'industry_modules': {'dependency_relation_ids'},
                                                       'organisation_people': {'dependency_relation_ids', *ORGANISATION_PEOPLE_EVIDENCE_FIELDS},
                                                       'capabilities_assets': {'dependency_relation_ids', *CAPABILITIES_ASSETS_EVIDENCE_FIELDS},
                                                       'technology_architecture': {'dependency_relation_ids', *TECHNOLOGY_ARCHITECTURE_EVIDENCE_FIELDS},
                                                       'data_knowledge': {'dependency_relation_ids', *DATA_KNOWLEDGE_EVIDENCE_FIELDS},
                                                       'ip_innovation': {'dependency_relation_ids', *IP_INNOVATION_EVIDENCE_FIELDS},
                                                       'planning_change': {'dependency_relation_ids', *PLANNING_CHANGE_EVIDENCE_FIELDS,
                                                           'initiative_state', 'benefit_observed_on', 'benefit_evidence_links',
                                                           'closed_on', 'closure_evidence_links',
                                                           *(area + '_state' for area in PLANNING_CHANGE_TOPICS)},
                                                       'stakeholders': {'dependency_relation_ids', *STAKEHOLDER_EVIDENCE_FIELDS,
                                                           'engagement_state',
                                                           *(area + '_state' for area in STAKEHOLDER_TOPICS)},
                                                       'external_relationships': {'dependency_relation_ids', *EXTERNAL_RELATIONSHIP_EVIDENCE_FIELDS,
                                                           'relationship_type', 'relationship_state', 'agreement_status', *EXTERNAL_RELATIONSHIP_DATES,
                                                           'agreement_observation',
                                                           *(area + '_state' for area in EXTERNAL_RELATIONSHIP_TOPICS)},
                                                       'governance_decisions': {'dependency_relation_ids', *GOVERNANCE_EVIDENCE_FIELDS,
                                                           'decision_status', *GOVERNANCE_DATES,
                                                           *(area + '_state' for area in GOVERNANCE_TOPICS)}}.get(kind, set())
    result, seen, evidence_occurrences = [], set(), 0
    for item in value['items']:
        if (not isinstance(item, dict) or set(item) - allowed
                or any(not isinstance(item[key], str) or len(item[key]) > 2000
                       for key in TEXT_FIELDS[kind] & item.keys())):
            raise DiscoveryRegisterError('Invalid discovery fields')
        row = {key: item.get(key, '').strip() for key in TEXT_FIELDS[kind]}
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', item.get('id', '')) or row['id'] in seen:
            raise DiscoveryRegisterError('Invalid discovery identity')
        seen.add(row['id'])
        # Missing choice is unknown, not affirmative support. Explicit invalid
        # choices (including empty strings) are rejected rather than coerced.
        row['finding'] = item.get('finding', 'unknown')
        if row['finding'] not in FINDINGS:
            raise DiscoveryRegisterError('Invalid discovery finding')
        if kind == 'customer':
            row['funding_model'] = item.get('funding_model', 'unknown')
            if row['funding_model'] not in FUNDING_MODELS:
                raise DiscoveryRegisterError('Invalid funding model')
            row['problem_links'] = validate_problem_links(item.get('problem_links', []))
        if kind == 'value':
            row['test_stage'] = item.get('test_stage', 'unknown')
            if row['test_stage'] not in TEST_STAGES:
                raise DiscoveryRegisterError('Invalid test stage')
            row['customer_links'] = validate_problem_links(item.get('customer_links', []))
        if kind == 'offering':
            row['lifecycle_stage'] = item.get('lifecycle_stage', 'unknown')
            if row['lifecycle_stage'] not in LIFECYCLE_STAGES:
                raise DiscoveryRegisterError('Invalid reported lifecycle stage')
            row['value_links'] = validate_problem_links(item.get('value_links', []))
        if kind == 'business_model':
            row['funding_model'] = item.get('funding_model', 'unknown')
            if row['funding_model'] not in FUNDING_MODELS:
                raise DiscoveryRegisterError('Invalid funding model')
            row['offering_links'] = validate_problem_links(item.get('offering_links', []))
            row['exchange_flows'] = validate_exchange_flows(item.get('exchange_flows', []))
        if kind == 'market':
            row['customer_links'] = validate_problem_links(item.get('customer_links', []))
            row['market_estimate'] = validate_market_estimate(item.get('market_estimate', {}))
        if kind == 'competition':
            row['market_links'] = validate_problem_links(item.get('market_links', []))
            row['alternative_comparisons'] = validate_alternative_comparisons(item.get('alternative_comparisons', []))
        if kind == 'environment':
            row['market_links'] = validate_problem_links(item.get('market_links', []))
            row['early_warning_signals'] = validate_early_warning_signals(item.get('early_warning_signals', []))
        if kind in {'strategy', 'advantage', 'economic', 'brand', 'marketing', 'channels', 'sales', 'customer_success', 'value_streams', 'operations', 'supply_chain', 'quality_management', 'organisation_people', 'capabilities_assets', 'technology_architecture', 'data_knowledge', 'ip_innovation', 'planning_change', 'stakeholders', 'external_relationships', 'governance_decisions', 'performance_learning', 'risk_control_audit', 'security_privacy_resilience', 'ownership_rights', 'physical_footprint', 'scaling_lifecycle', 'legal_compliance', 'ethics_impact_sustainability', 'industry_modules'}:
            row['dependency_relation_ids'] = validate_dependency_relation_ids(item.get('dependency_relation_ids', []))
        if kind == 'security_privacy_resilience':
            row['record_type'] = item.get('record_type', 'plan')
            if row['record_type'] not in SECURITY_RECORD_TYPES:
                raise DiscoveryRegisterError('Invalid security/privacy record type')
        if kind == 'ownership_rights':
            row['record_type'] = item.get('record_type', 'plan')
            row['ownership_state'] = item.get('ownership_state', 'unknown')
            if row['record_type'] not in OWNERSHIP_RECORD_TYPES or row['ownership_state'] not in OWNERSHIP_STATES:
                raise DiscoveryRegisterError('Invalid ownership record state')
        if kind == 'physical_footprint':
            row['record_type'] = item.get('record_type', 'plan')
            row['footprint_state'] = item.get('footprint_state', 'unknown')
            row['setting_type'] = item.get('setting_type', 'unknown')
            row['control_context'] = item.get('control_context', 'unknown')
            if (row['record_type'] not in PHYSICAL_RECORD_TYPES or row['footprint_state'] not in PHYSICAL_STATES
                    or row['setting_type'] not in PHYSICAL_SETTINGS or row['control_context'] not in PHYSICAL_CONTROL_CONTEXTS):
                raise DiscoveryRegisterError('Invalid physical footprint record state')
        if kind == 'scaling_lifecycle':
            row['record_type'] = item.get('record_type', 'plan')
            row['lifecycle_phase'] = item.get('lifecycle_phase', 'unknown')
            row['transition_intent'] = item.get('transition_intent', 'unknown')
            row['transition_state'] = item.get('transition_state', 'unknown')
            if (row['record_type'] not in SCALING_RECORD_TYPES or row['lifecycle_phase'] not in SCALING_PHASES
                    or row['transition_intent'] not in SCALING_INTENTS or row['transition_state'] not in SCALING_STATES):
                raise DiscoveryRegisterError('Invalid scaling/lifecycle record state')
        if kind == 'legal_compliance':
            row['record_type'] = item.get('record_type', 'plan')
            row['requirement_area'] = item.get('requirement_area', 'unknown')
            row['declared_applicability'] = item.get('declared_applicability', 'unknown')
            row['declared_state'] = item.get('declared_state', 'unknown')
            if (row['record_type'] not in LEGAL_RECORD_TYPES or row['requirement_area'] not in LEGAL_REQUIREMENT_AREAS
                    or row['declared_applicability'] not in LEGAL_APPLICABILITY or row['declared_state'] not in LEGAL_STATES):
                raise DiscoveryRegisterError('Invalid legal obligation record state')
        if kind == 'ethics_impact_sustainability':
            row['record_type'] = item.get('record_type', 'plan')
            row['focus_area'] = item.get('focus_area', 'unknown')
            row['declared_relevance'] = item.get('declared_relevance', 'unknown')
            row['declared_state'] = item.get('declared_state', 'unknown')
            if (row['record_type'] not in ETHICS_RECORD_TYPES or row['focus_area'] not in ETHICS_FOCUS_AREAS
                    or row['declared_relevance'] not in ETHICS_APPLICABILITY or row['declared_state'] not in ETHICS_STATES):
                raise DiscoveryRegisterError('Invalid impact review record state')
        if kind == 'industry_modules':
            row['record_type'] = item.get('record_type', 'plan')
            row['declared_state'] = item.get('declared_state', 'unknown')
            if row['record_type'] not in INDUSTRY_RECORD_TYPES or row['declared_state'] not in INDUSTRY_STATES:
                raise DiscoveryRegisterError('Invalid industry specialist-review state')
            for field in ('observed_on', 'review_on'):
                row[field] = item.get(field, '').strip() if isinstance(item.get(field, ''), str) else ''
                if row[field]:
                    try:
                        _date(row[field])
                    except ValueError as exc:
                        raise DiscoveryRegisterError('Invalid industry review date') from exc
        if kind == 'stakeholders':
            row['observed_on'] = item.get('observed_on', '').strip() if isinstance(item.get('observed_on', ''), str) else ''
            row['review_on'] = item.get('review_on', '').strip() if isinstance(item.get('review_on', ''), str) else ''
            state = item.get('engagement_state', 'unknown')
            if state not in STAKEHOLDER_REPORTED_STATES:
                raise DiscoveryRegisterError('Invalid reported stakeholder engagement state')
            row['engagement_state'] = state
            for area in STAKEHOLDER_TOPICS:
                area_state = item.get(area + '_state', 'unknown')
                if area_state not in STAKEHOLDER_STATES:
                    raise DiscoveryRegisterError('Invalid reported stakeholder review state')
                row[area + '_state'] = area_state
                try:
                    row[area + '_evidence_links'] = FoundationEvidence.validate_links(item.get(area + '_evidence_links', []))
                except ValueError as exc:
                    raise DiscoveryRegisterError('Invalid scoped stakeholder evidence') from exc
            for date_field in (*STAKEHOLDER_DATES, 'engagement_on', 'follow_up_on'):
                row[date_field] = item.get(date_field, '').strip() if isinstance(item.get(date_field, ''), str) else ''
                if row[date_field]:
                    try:
                        _date(row[date_field])
                    except ValueError as exc:
                        raise DiscoveryRegisterError('Invalid stakeholder review date') from exc
        if kind == 'supply_chain':
            for field, choices in SUPPLY_CHAIN_CHOICES.items():
                row[field] = item.get(field, 'unknown')
                if row[field] not in choices:
                    raise DiscoveryRegisterError('Invalid reported supply-chain state')
            try:
                for field in SUPPLY_CHAIN_EVIDENCE_FIELDS:
                    row[field] = FoundationEvidence.validate_links(item.get(field, []))
                for field in SUPPLY_CHAIN_DATES:
                    if row[field]:
                        _date(row[field])
            except ValueError as exc:
                raise DiscoveryRegisterError('Invalid scoped supply-chain evidence or date') from exc
        if kind == 'quality_management':
            for field in ('observed_on', 'review_on'):
                row[field] = item.get(field, '').strip() if isinstance(item.get(field, ''), str) else ''
            for area in QUALITY_TOPICS:
                state = item.get(area + '_state', 'unknown')
                if state not in QUALITY_STATES:
                    raise DiscoveryRegisterError('Invalid reported quality state')
                row[area + '_state'] = state
                date_field = 'reviewed_on' if area == 'review' else area + '_on'
                row[date_field] = item.get(date_field, '').strip() if isinstance(item.get(date_field, ''), str) else ''
                try:
                    row[area + '_evidence_links'] = FoundationEvidence.validate_links(item.get(area + '_evidence_links', []))
                    if row[date_field]:
                        _date(row[date_field])
                except ValueError as exc:
                    raise DiscoveryRegisterError('Invalid scoped quality evidence or date') from exc
        if kind == 'organisation_people':
            row['observed_on'] = item.get('observed_on', '').strip() if isinstance(item.get('observed_on', ''), str) else ''
            row['review_on'] = item.get('review_on', '').strip() if isinstance(item.get('review_on', ''), str) else ''
            for area in ORGANISATION_PEOPLE_TOPICS:
                state = item.get(area + '_state', 'unknown')
                if state not in ORGANISATION_PEOPLE_STATES:
                    raise DiscoveryRegisterError('Invalid reported organisation-level people state')
                row[area + '_state'] = state
                row[area + '_on'] = item.get(area + '_on', '').strip() if isinstance(item.get(area + '_on', ''), str) else ''
                try:
                    row[area + '_evidence_links'] = FoundationEvidence.validate_links(item.get(area + '_evidence_links', []))
                    if row[area + '_on']:
                        _date(row[area + '_on'])
                except ValueError as exc:
                    raise DiscoveryRegisterError('Invalid scoped organisation-level evidence or date') from exc
        if kind == 'capabilities_assets':
            row['observed_on'] = item.get('observed_on', '').strip() if isinstance(item.get('observed_on', ''), str) else ''
            row['review_on'] = item.get('review_on', '').strip() if isinstance(item.get('review_on', ''), str) else ''
            for area in CAPABILITIES_ASSETS_TOPICS:
                state = item.get(area + '_state', 'unknown')
                if state not in CAPABILITIES_ASSETS_STATES:
                    raise DiscoveryRegisterError('Invalid reported capability or resource state')
                row[area + '_state'] = state
                date_field = 'reviewed_on' if area == 'review' else area + '_on'
                row[date_field] = item.get(date_field, '').strip() if isinstance(item.get(date_field, ''), str) else ''
                try:
                    row[area + '_evidence_links'] = FoundationEvidence.validate_links(item.get(area + '_evidence_links', []))
                    if row[date_field]:
                        _date(row[date_field])
                except ValueError as exc:
                    raise DiscoveryRegisterError('Invalid scoped capability or asset evidence or date') from exc
        if kind == 'technology_architecture':
            row['observed_on'] = item.get('observed_on', '').strip() if isinstance(item.get('observed_on', ''), str) else ''
            row['review_on'] = item.get('review_on', '').strip() if isinstance(item.get('review_on', ''), str) else ''
            for area in TECHNOLOGY_ARCHITECTURE_TOPICS:
                state = item.get(area + '_state', 'unknown')
                if state not in TECHNOLOGY_ARCHITECTURE_STATES:
                    raise DiscoveryRegisterError('Invalid reported technology architecture state')
                row[area + '_state'] = state
                date_field = 'reviewed_on' if area == 'review_and_connections' else area + '_on'
                row[date_field] = item.get(date_field, '').strip() if isinstance(item.get(date_field, ''), str) else ''
                try:
                    row[area + '_evidence_links'] = FoundationEvidence.validate_links(item.get(area + '_evidence_links', []))
                    if row[date_field]:
                        _date(row[date_field])
                except ValueError as exc:
                    raise DiscoveryRegisterError('Invalid scoped technology evidence or date') from exc
        if kind == 'data_knowledge':
            row['observed_on'] = item.get('observed_on', '').strip() if isinstance(item.get('observed_on', ''), str) else ''
            row['review_on'] = item.get('review_on', '').strip() if isinstance(item.get('review_on', ''), str) else ''
            for area in DATA_KNOWLEDGE_TOPICS:
                state = item.get(area + '_state', 'unknown')
                if state not in DATA_KNOWLEDGE_STATES:
                    raise DiscoveryRegisterError('Invalid reported data knowledge state')
                row[area + '_state'] = state
                date_field = 'reviewed_on' if area == 'lifecycle_and_review' else area + '_on'
                row[date_field] = item.get(date_field, '').strip() if isinstance(item.get(date_field, ''), str) else ''
                try:
                    row[area + '_evidence_links'] = FoundationEvidence.validate_links(item.get(area + '_evidence_links', []))
                    if row[date_field]:
                        _date(row[date_field])
                except ValueError as exc:
                    raise DiscoveryRegisterError('Invalid scoped data knowledge evidence or date') from exc
        if kind == 'ip_innovation':
            row['observed_on'] = item.get('observed_on', '').strip() if isinstance(item.get('observed_on', ''), str) else ''
            row['review_on'] = item.get('review_on', '').strip() if isinstance(item.get('review_on', ''), str) else ''
            for area in IP_INNOVATION_TOPICS:
                state = item.get(area + '_state', 'unknown')
                if state not in IP_INNOVATION_STATES:
                    raise DiscoveryRegisterError('Invalid reported IP and innovation state')
                row[area + '_state'] = state
                date_field = 'reviewed_on' if area == 'commercialisation_and_review' else area + '_on'
                row[date_field] = item.get(date_field, '').strip() if isinstance(item.get(date_field, ''), str) else ''
                try:
                    row[area + '_evidence_links'] = FoundationEvidence.validate_links(item.get(area + '_evidence_links', []))
                    if row[date_field]:
                        _date(row[date_field])
                except ValueError as exc:
                    raise DiscoveryRegisterError('Invalid scoped IP and innovation evidence or date') from exc
        if kind == 'planning_change':
            row['initiative_state'] = item.get('initiative_state', 'unknown')
            if row['initiative_state'] not in PLANNING_CHANGE_REPORTED_STATES:
                raise DiscoveryRegisterError('Invalid reported initiative state')
            for date_field in (*PLANNING_CHANGE_DATES, 'closed_on'):
                if date_field in item and (not isinstance(item[date_field], str) or len(item[date_field]) > 10):
                    raise DiscoveryRegisterError('Invalid initiative date')
            row['observed_on'] = item.get('observed_on', '').strip() if isinstance(item.get('observed_on', ''), str) else ''
            row['review_on'] = item.get('review_on', '').strip() if isinstance(item.get('review_on', ''), str) else ''
            row['closed_on'] = item.get('closed_on', '').strip() if isinstance(item.get('closed_on', ''), str) else ''
            try:
                row['closure_evidence_links'] = FoundationEvidence.validate_links(item.get('closure_evidence_links', []))
                row['benefit_evidence_links'] = FoundationEvidence.validate_links(item.get('benefit_evidence_links', []))
            except ValueError as exc:
                raise DiscoveryRegisterError('Invalid initiative evidence links') from exc
            row['benefit_observation'] = item.get('benefit_observation', '').strip() if isinstance(item.get('benefit_observation', ''), str) else ''
            row['benefit_observed_on'] = item.get('benefit_observed_on', '').strip() if isinstance(item.get('benefit_observed_on', ''), str) else ''
            for area in PLANNING_CHANGE_TOPICS:
                state = item.get(area + '_state', 'unknown')
                if state not in PLANNING_CHANGE_STATES:
                    raise DiscoveryRegisterError('Invalid reported initiative-planning state')
                row[area + '_state'] = state
                date_field = 'reviewed_on' if area == 'review_and_benefit_follow_up' else area + '_on'
                row[date_field] = item.get(date_field, '').strip() if isinstance(item.get(date_field, ''), str) else ''
                try:
                    row[area + '_evidence_links'] = FoundationEvidence.validate_links(item.get(area + '_evidence_links', []))
                except ValueError as exc:
                    raise DiscoveryRegisterError('Invalid scoped initiative evidence') from exc
                for date_field in (area + '_on', 'reviewed_on' if area == 'review_and_benefit_follow_up' else None):
                    if date_field and row.get(date_field):
                        try:
                            _date(row[date_field])
                        except ValueError as exc:
                            raise DiscoveryRegisterError('Invalid initiative date') from exc
            for date_field in ('observed_on', 'review_on', 'closed_on', 'benefit_observed_on'):
                if row[date_field]:
                    try:
                        _date(row[date_field])
                    except ValueError as exc:
                        raise DiscoveryRegisterError('Invalid initiative date') from exc
        if kind == 'external_relationships':
            row['relationship_type'] = item.get('relationship_type', 'unknown')
            row['relationship_state'] = item.get('relationship_state', 'unknown')
            row['agreement_status'] = item.get('agreement_status', 'unknown')
            if row['relationship_type'] not in EXTERNAL_RELATIONSHIP_TYPES:
                raise DiscoveryRegisterError('Invalid external relationship type')
            if row['relationship_state'] not in EXTERNAL_RELATIONSHIP_LIFECYCLE:
                raise DiscoveryRegisterError('Invalid reported external relationship state')
            if row['agreement_status'] not in EXTERNAL_ARRANGEMENT_STATES:
                raise DiscoveryRegisterError('Invalid reported external arrangement state')
            try:
                for field in EXTERNAL_RELATIONSHIP_DATES:
                    if field in item and (not isinstance(item[field], str) or len(item[field]) > 10):
                        raise DiscoveryRegisterError('Invalid external relationship date')
                for field in EXTERNAL_RELATIONSHIP_EVIDENCE_FIELDS:
                    row[field] = FoundationEvidence.validate_links(item.get(field, []))
                for area in EXTERNAL_RELATIONSHIP_TOPICS:
                    state = item.get(area + '_state', 'unknown')
                    if state not in EXTERNAL_RELATIONSHIP_STATES:
                        raise DiscoveryRegisterError('Invalid external relationship review state')
                    row[area + '_state'] = state
                for field in EXTERNAL_RELATIONSHIP_DATES:
                    row[field] = item.get(field, '').strip() if isinstance(item.get(field, ''), str) else ''
                    if row[field]:
                        _date(row[field])
            except (ValueError, TypeError) as exc:
                raise DiscoveryRegisterError('Invalid external relationship evidence or date') from exc
            row['agreement_observation'] = item.get('agreement_observation', '').strip()
        if kind == 'governance_decisions':
            row['decision_status'] = item.get('decision_status', 'unknown')
            if row['decision_status'] not in GOVERNANCE_DECISION_STATES:
                raise DiscoveryRegisterError('Invalid reported governance decision status')
            try:
                for field in GOVERNANCE_DATES:
                    if field in item and (not isinstance(item[field], str) or len(item[field]) > 10):
                        raise DiscoveryRegisterError('Invalid governance observation date')
                for field in GOVERNANCE_EVIDENCE_FIELDS:
                    row[field] = FoundationEvidence.validate_links(item.get(field, []))
                for area in GOVERNANCE_TOPICS:
                    state = item.get(area + '_state', 'unknown')
                    if state not in GOVERNANCE_STATES:
                        raise DiscoveryRegisterError('Invalid governance review state')
                    row[area + '_state'] = state
                for field in GOVERNANCE_DATES:
                    row[field] = item.get(field, '').strip() if isinstance(item.get(field, ''), str) else ''
                    if row[field]:
                        _date(row[field])
            except (ValueError, TypeError) as exc:
                raise DiscoveryRegisterError('Invalid governance evidence or date') from exc
        if kind == 'operations':
            for field, choices in OPERATIONS_CHOICES.items():
                row[field] = item.get(field, 'unknown')
                if row[field] not in choices:
                    raise DiscoveryRegisterError('Invalid reported operational state')
            for field in OPERATIONS_QUANTITIES:
                value = item.get(field, '')
                if value and (len(value) > 40 or not re.fullmatch(r'(0|[1-9][0-9]*)(?:\.[0-9]{1,6})?', value)
                              or Decimal(value) > Decimal('1000000000000000')):
                    raise DiscoveryRegisterError('Invalid operational quantity')
        if kind == 'value_streams':
            for field, choices in VALUE_STREAMS_CHOICES.items():
                row[field] = item.get(field, 'unknown')
                if row[field] not in choices:
                    raise DiscoveryRegisterError('Invalid reported process state')
        if kind == 'customer_success':
            for field, choices in CUSTOMER_SUCCESS_CHOICES.items():
                row[field] = item.get(field, 'unknown')
                if row[field] not in choices:
                    raise DiscoveryRegisterError('Invalid reported customer-care state')
        if kind == 'sales':
            for field, choices in SALES_CHOICES.items():
                row[field] = item.get(field, 'unknown')
                if row[field] not in choices:
                    raise DiscoveryRegisterError('Invalid reported sales state')
        if kind == 'channels':
            for field, choices in (('route_state', CHANNEL_ROUTE_STATES), ('distribution_mode', CHANNEL_DISTRIBUTION_MODES),
                    ('access_status', CHANNEL_ACCESS_STATES), ('availability_state', CHANNEL_AVAILABILITY_STATES), ('conflict_state', SIGNAL_STATES)):
                row[field] = item.get(field, 'unknown')
                if row[field] not in choices:
                    raise DiscoveryRegisterError('Invalid reported channel state')
        if kind == 'marketing':
            for field, choices in (('activity_state', MARKETING_ACTIVITY_STATES),
                    ('communication_mode', MARKETING_COMMUNICATION_MODES), ('contact_status', MARKETING_CONTACT_STATES),
                    ('stop_state', SIGNAL_STATES)):
                row[field] = item.get(field, 'unknown')
                if row[field] not in choices:
                    raise DiscoveryRegisterError('Invalid reported marketing state')
        if kind == 'brand':
            for field, default, choices in (('record_kind', 'identity', BRAND_RECORD_KINDS),
                    ('permission_status', 'unknown', BRAND_PERMISSION_STATES), ('watch_state', 'unknown', SIGNAL_STATES)):
                row[field] = item.get(field, default)
                if row[field] not in choices:
                    raise DiscoveryRegisterError('Invalid reported brand state')
        if kind == 'economic':
            row['pricing_mode'] = item.get('pricing_mode', 'unknown')
            if row['pricing_mode'] not in ECONOMIC_PRICING_MODES:
                raise DiscoveryRegisterError('Invalid economic pricing mode')
        if kind == 'strategy':
            row['decision_options'] = validate_strategy_rows(item.get('decision_options', []))
            row['decision_conditions'] = validate_strategy_rows(item.get('decision_conditions', []), conditions=True)
            selection = item.get('selected_option_id', '')
            if selection and (not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', selection)
                              or selection not in {option['id'] for option in row['decision_options']}):
                raise DiscoveryRegisterError('Selected strategic option unavailable')
        for key in ('observed_on', 'review_on', 'opportunity_opens_on', 'opportunity_closes_on', 'retirement_on', 'permission_until', 'watch_observed_on',
                    'starts_on', 'ends_on', 'contact_until', 'stop_observed_on', 'access_until', 'conflict_observed_on',
                    'expected_close_on', 'price_approved_on', 'price_approval_until', 'discount_approved_on', 'discount_approval_until',
                    'agreement_on', 'outcome_on', 'payment_on', 'target_on', 'acceptance_on', 'acceptance_until',
                    'activation_on', 'adoption_on', 'issue_on', 'renewal_on', 'offboarding_on', 'privacy_on',
                    'due_on',
                    'effective_on', 'document_reviewed_on', 'control_observed_on', 'exception_observed_on', 'improvement_observed_on',
                    'resource_observed_on', 'delivery_on', 'maintenance_on', 'maintenance_due_on', 'improvement_on', *QUALITY_DATES, *ORGANISATION_PEOPLE_DATES, *CAPABILITIES_ASSETS_DATES, *TECHNOLOGY_ARCHITECTURE_DATES, *DATA_KNOWLEDGE_DATES, *IP_INNOVATION_DATES, *PLANNING_CHANGE_DATES, *STAKEHOLDER_DATES, *EXTERNAL_RELATIONSHIP_DATES, 'engagement_on', 'follow_up_on', 'closed_on'):
            if row.get(key):
                try:
                    _date(row[key])
                except ValueError as exc:
                    raise DiscoveryRegisterError('Invalid discovery date') from exc
        try:
            row['evidence_links'] = FoundationEvidence.validate_links(item.get('evidence_links', []))
        except ValueError as exc:
            raise DiscoveryRegisterError('Invalid discovery evidence') from exc
        if kind == 'environment':
            evidence_occurrences += len(row['evidence_links']) + sum(len(signal['evidence_links']) for signal in row['early_warning_signals'])
            if evidence_occurrences > MAX_ENVIRONMENT_EVIDENCE_OCCURRENCES:
                raise DiscoveryRegisterError('Too many environment evidence references')
        if kind == 'strategy':
            evidence_occurrences += len(row['evidence_links']) + sum(len(entry['evidence_links'])
                for entry in [*row['decision_options'], *row['decision_conditions']])
            if evidence_occurrences > MAX_STRATEGY_EVIDENCE_OCCURRENCES:
                raise DiscoveryRegisterError('Too many strategy evidence references')
        if kind in {'supply_chain', 'quality_management', 'organisation_people', 'capabilities_assets', 'technology_architecture', 'data_knowledge', 'ip_innovation', 'planning_change', 'stakeholders', 'external_relationships', 'governance_decisions'}:
            evidence_fields = (SUPPLY_CHAIN_EVIDENCE_FIELDS if kind == 'supply_chain' else QUALITY_EVIDENCE_FIELDS
                               if kind == 'quality_management' else ORGANISATION_PEOPLE_EVIDENCE_FIELDS
                               if kind == 'organisation_people' else CAPABILITIES_ASSETS_EVIDENCE_FIELDS if kind == 'capabilities_assets' else TECHNOLOGY_ARCHITECTURE_EVIDENCE_FIELDS if kind == 'technology_architecture' else DATA_KNOWLEDGE_EVIDENCE_FIELDS if kind == 'data_knowledge' else IP_INNOVATION_EVIDENCE_FIELDS if kind == 'ip_innovation' else PLANNING_CHANGE_EVIDENCE_FIELDS if kind == 'planning_change' else STAKEHOLDER_EVIDENCE_FIELDS if kind == 'stakeholders' else EXTERNAL_RELATIONSHIP_EVIDENCE_FIELDS if kind == 'external_relationships' else GOVERNANCE_EVIDENCE_FIELDS)
            evidence_occurrences += len(row['evidence_links']) + sum(len(row[field]) for field in evidence_fields)
            if kind == 'planning_change':
                evidence_occurrences += len(row['closure_evidence_links'])
            if evidence_occurrences > 1000:
                raise DiscoveryRegisterError('Select at most 1000 scoped evidence references across all records and scopes')
        result.append(row)
    return {'items': result}


def problem_basis(item, *, user_id, venture_id, component_context, applicability):
    """Bind the reviewed content and its owner/venture, not just a reused item ID."""
    value = {'kind': 'problem', 'user_id': user_id, 'venture_id': venture_id, 'item': item,
             'component_context': component_context, 'applicability': applicability}
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=False).encode('utf-8')).hexdigest()


def check_problem_submission(links, options):
    by_id = {option['id']: option for option in options}
    for link in links:
        option = by_id.get(link['id'])
        if option is None:
            raise DiscoveryRegisterError('Problem reference unavailable')
        if option['basis'] != link['basis']:
            raise ProblemLinkConflict('Selected problem changed')


def customer_basis(item, *, user_id, venture_id, component_context, applicability):
    value = {'kind': 'customer', 'user_id': user_id, 'venture_id': venture_id, 'item': item,
             'component_context': component_context, 'applicability': applicability}
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=False).encode('utf-8')).hexdigest()


def check_customer_submission(links, options):
    by_id = {option['id']: option for option in options}
    for link in links:
        option = by_id.get(link['id'])
        if option is None:
            raise DiscoveryRegisterError('Customer reference unavailable')
        if option['basis'] != link['basis']:
            raise CustomerLinkConflict('Selected customer changed')


def value_basis(item, *, user_id, venture_id, component_context, applicability):
    value = {'kind': 'value', 'user_id': user_id, 'venture_id': venture_id, 'item': item,
             'component_context': component_context, 'applicability': applicability}
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=False).encode('utf-8')).hexdigest()


def check_value_submission(links, options):
    by_id = {option['id']: option for option in options}
    for link in links:
        option = by_id.get(link['id'])
        if option is None:
            raise DiscoveryRegisterError('Value promise reference unavailable')
        if option['basis'] != link['basis']:
            raise ValueLinkConflict('Selected value promise changed')


def offering_basis(item, *, user_id, venture_id, component_context, applicability):
    value = {'kind': 'offering', 'user_id': user_id, 'venture_id': venture_id, 'item': item,
             'component_context': component_context, 'applicability': applicability}
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=False).encode('utf-8')).hexdigest()


def check_offering_submission(links, options):
    by_id = {option['id']: option for option in options}
    for link in links:
        option = by_id.get(link['id'])
        if option is None:
            raise DiscoveryRegisterError('Offering reference unavailable')
        if option['basis'] != link['basis']:
            raise OfferingLinkConflict('Selected offering changed')


def market_basis(item, *, user_id, venture_id, component_context, applicability):
    value = {'kind': 'market', 'user_id': user_id, 'venture_id': venture_id, 'item': item,
             'component_context': component_context, 'applicability': applicability}
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=False).encode('utf-8')).hexdigest()


def check_market_submission(links, options):
    by_id = {option['id']: option for option in options}
    for link in links:
        option = by_id.get(link['id'])
        if option is None:
            raise DiscoveryRegisterError('Market reference unavailable')
        if option['basis'] != link['basis']:
            raise MarketLinkConflict('Selected market changed')


def evidence_identifiers(value, kind):
    """Bounded tolerant extraction for legacy reads, not a storage sanitizer."""
    try:
        register = validate_register(value, kind)
    except DiscoveryRegisterError:
        return []
    if kind == 'environment':
        return sorted({link['id'] for link in environment_evidence_links(register)})
    if kind == 'stakeholders':
        return sorted({link['id'] for item in register['items']
                       for key in ('evidence_links', *STAKEHOLDER_EVIDENCE_FIELDS) for link in item[key]})
    if kind == 'external_relationships':
        return sorted({link['id'] for item in register['items']
                       for key in ('evidence_links', *EXTERNAL_RELATIONSHIP_EVIDENCE_FIELDS) for link in item[key]})
    if kind == 'governance_decisions':
        return sorted({link['id'] for link in governance_decision_evidence_links(register)})
    if kind == 'strategy':
        return sorted({link['id'] for link in strategy_evidence_links(register)})
    if kind == 'supply_chain':
        return sorted({link['id'] for link in supply_chain_evidence_links(register)})
    if kind == 'quality_management':
        return sorted({link['id'] for item in register['items'] for key in ('evidence_links', *QUALITY_EVIDENCE_FIELDS) for link in item[key]})
    if kind == 'organisation_people':
        return sorted({link['id'] for item in register['items'] for key in ('evidence_links', *ORGANISATION_PEOPLE_EVIDENCE_FIELDS) for link in item[key]})
    if kind == 'capabilities_assets':
        return sorted({link['id'] for item in register['items'] for key in ('evidence_links', *CAPABILITIES_ASSETS_EVIDENCE_FIELDS) for link in item[key]})
    if kind == 'technology_architecture':
        return sorted({link['id'] for item in register['items'] for key in ('evidence_links', *TECHNOLOGY_ARCHITECTURE_EVIDENCE_FIELDS) for link in item[key]})
    if kind == 'data_knowledge':
        return sorted({link['id'] for item in register['items'] for key in ('evidence_links', *DATA_KNOWLEDGE_EVIDENCE_FIELDS) for link in item[key]})
    if kind == 'ip_innovation':
        return sorted({link['id'] for item in register['items'] for key in ('evidence_links', *IP_INNOVATION_EVIDENCE_FIELDS) for link in item[key]})
    return list({link['id'] for item in register['items'] for link in item['evidence_links']})


def supply_chain_evidence_links(register):
    return [link for item in register['items'] for key in ('evidence_links', *SUPPLY_CHAIN_EVIDENCE_FIELDS) for link in item[key]]


def quality_management_evidence_links(register):
    return [link for item in register['items'] for key in ('evidence_links', *QUALITY_EVIDENCE_FIELDS) for link in item[key]]


def organisation_people_evidence_links(register):
    return [link for item in register['items'] for key in ('evidence_links', *ORGANISATION_PEOPLE_EVIDENCE_FIELDS) for link in item[key]]


def capabilities_assets_evidence_links(register):
    return [link for item in register['items'] for key in ('evidence_links', *CAPABILITIES_ASSETS_EVIDENCE_FIELDS) for link in item[key]]


def technology_architecture_evidence_links(register):
    return [link for item in register['items'] for key in ('evidence_links', *TECHNOLOGY_ARCHITECTURE_EVIDENCE_FIELDS) for link in item[key]]


def data_knowledge_evidence_links(register):
    return [link for item in register['items'] for key in ('evidence_links', *DATA_KNOWLEDGE_EVIDENCE_FIELDS) for link in item[key]]


def ip_innovation_evidence_links(register):
    return [link for item in register['items'] for key in ('evidence_links', *IP_INNOVATION_EVIDENCE_FIELDS) for link in item[key]]


def planning_change_evidence_links(register):
    return [link for item in register['items'] for key in (
        'evidence_links', *PLANNING_CHANGE_EVIDENCE_FIELDS, 'closure_evidence_links', 'benefit_evidence_links')
        for link in item[key]]


def external_relationship_evidence_links(register):
    return [link for item in register['items'] for key in (
        'evidence_links', *EXTERNAL_RELATIONSHIP_EVIDENCE_FIELDS) for link in item[key]]


def governance_decision_evidence_links(register):
    return [link for item in register['items'] for key in (
        'evidence_links', *GOVERNANCE_EVIDENCE_FIELDS) for link in item[key]]


def quality_management_evidence_links(register):
    return [link for item in register['items'] for key in ('evidence_links', *QUALITY_EVIDENCE_FIELDS) for link in item[key]]


def _source_review(item, evidence, *, allow_desk=False):
    source = FoundationEvidence.review(item, evidence)
    # Research can describe context without proving behaviour or actual demand.
    if source['evidence_status'] == 'current' and any(
            row['strength'] not in ({'DESK_RESEARCH', 'DIRECT', 'BEHAVIORAL'} if allow_desk else {'DIRECT', 'BEHAVIORAL'})
            for row in source['linked_evidence']):
        source['evidence_status'] = 'weak'
    return source


def _linked_problem_status(links, options):
    if not links:
        return 'unlinked'
    by_id = {option['id']: option for option in options}
    statuses = []
    for link in links:
        option = by_id.get(link['id'])
        statuses.append('unavailable' if option is None else
                        'changed' if option['basis'] != link['basis'] else option['status'])
    return next(status for status in ('unavailable', 'changed', 'needs_review', 'current') if status in statuses)


def _customer_success_review(item, today):
    """Review one manual venture-customer record, never a platform account operation."""
    issues, errors, concepts = [], {}, set()
    def missing(code, keys):
        if any(not item[key] for key in keys):
            issues.append('customer_success_' + code)

    events = {
        'acceptance': item['acceptance_state'] == 'reported_accepted' or bool(item['acceptance_on']),
        'activation': item['activation_state'] in {'in_progress', 'reported_active', 'blocked'} or bool(item['activation_observation'] or item['activation_on']),
        'adoption': item['adoption_state'] in {'reported_adopting', 'limited', 'not_adopting'} or bool(item['adoption_observation'] or item['adoption_on']),
        'issue': item['issue_state'] != 'unknown' or bool(item['issue_observation'] or item['issue_on']),
        'renewal': item['renewal_state'] in {'reported_requested', 'reported_renewed', 'declined'} or bool(item['renewal_observation'] or item['renewal_on']),
        'offboarding': item['offboarding_state'] in {'requested', 'in_progress', 'reported_completed', 'cancelled'} or bool(item['offboarding_observation'] or item['offboarding_on']),
        'privacy': item['privacy_state'] in {'requested', 'in_progress', 'reported_completed', 'disputed'} or bool(item['privacy_observation'] or item['privacy_on']),
    }
    observed = any(events.values()) or bool(item['service_observation'] or item['observed_progress'] or item['observed_on']) or item['finding'] != 'unknown' or item['process_state'] == 'in_use'
    expired = bool(item['acceptance_until'] and _date(item['acceptance_until']) <= today)
    due = bool(item['review_on'] and _date(item['review_on']) <= today)
    dates = ('starts_on', 'target_on', 'acceptance_on', 'acceptance_until', 'activation_on', 'adoption_on', 'issue_on', 'renewal_on', 'offboarding_on', 'privacy_on', 'observed_on', 'review_on')
    review = {**{key: item[key] for key in CUSTOMER_SUCCESS_CHOICES}, **{key: item[key] for key in dates},
        **{key: item[key] for key in ('acceptance_scope', 'acceptance_origin', 'activation_observation', 'adoption_observation',
            'issue_observation', 'service_target', 'service_observation', 'renewal_observation', 'offboarding_scope',
            'offboarding_observation', 'privacy_scope', 'privacy_observation')},
        'acceptance_expired': expired, 'review_due': due,
        **{key: False for key in ('onboarding_executed', 'notification_sent', 'service_recovery_executed',
            'privacy_export_executed', 'privacy_deletion_executed', 'offboarding_executed', 'monitoring_active')}}
    if any(item[key] for key in ('customer_scope', 'service_outcome', 'customer_success_plans', 'retention', 'health_scores')):
        concepts.add('customer_success')
    if item['record_type'] == 'unknown':
        issues.append('customer_success_record_type_unknown')
    if item['record_type'] == 'process' and item['process_state'] == 'unknown':
        issues.append('customer_success_process_state_unknown')
    if item['record_type'] == 'process' and (any(events.values()) or item['service_observation']):
        issues.append('customer_success_record_scope_needs_review')
    if item['process_state'] in {'paused', 'retired'}:
        issues.append('customer_success_process_' + item['process_state'])
    if item['record_type'] == 'service_case':
        missing('case_context_missing', ('issue_impact', 'response_owner', 'service_scope'))
    if not item['starts_on']:
        issues.append('customer_success_start_missing')
    if item['target_on'] and item['starts_on'] and _date(item['target_on']) < _date(item['starts_on']):
        issues.append('customer_success_target_before_start')
    if item['target_on'] and _date(item['target_on']) <= today:
        issues.append('customer_success_target_review_due')
    if item['customer_acceptance'] or item['acceptance_state'] != 'unknown' or item['acceptance_on'] or item['acceptance_until']:
        missing('acceptance_context_missing', ('acceptance_criteria', 'acceptance_approver', 'acceptance_scope', 'acceptance_origin'))
        if item['acceptance_state'] == 'unknown':
            issues.append('customer_success_acceptance_unconfirmed')
    if item['acceptance_state'] in {'restricted', 'withdrawn'}:
        issues.append('customer_success_acceptance_' + item['acceptance_state'])
    if expired:
        issues.append('customer_success_acceptance_expired')
    if item['acceptance_on'] and item['acceptance_until'] and _date(item['acceptance_until']) < _date(item['acceptance_on']):
        errors['acceptance_until'] = 'The reported acceptance end cannot precede its reported date.'
        issues.append('customer_success_acceptance_end_before_event')
    onboarding = any(item[key] for key in ('onboarding', 'implementation', 'configuration', 'training', 'customer_education', 'activation', 'adoption')) or any(item[key] != 'unknown' for key in ('activation_state', 'adoption_state')) or events['activation'] or events['adoption']
    if onboarding:
        concepts.add('customer_onboarding')
        missing('onboarding_context_missing', ('implementation_steps', 'entry_conditions', 'exit_conditions', 'handoff_owner', 'handoff_context', 'version_scope'))
    for prefix in ('activation', 'adoption'):
        if item[prefix] or item[prefix + '_state'] != 'unknown' or events[prefix]:
            missing(prefix + '_criteria_missing', (prefix + '_criteria',))
    service = any(item[key] for key in ('support', 'service_desk', 'service_levels', 'complaint_management', 'incident_communication', 'service_recovery', 'service_target', 'service_observation', 'issue_observation', 'issue_impact', 'response_plan')) or events['issue']
    if service:
        concepts.add('customer_support')
        missing('service_context_missing', ('service_scope', 'service_target', 'service_measurement_window', 'service_measurement_method', 'response_owner'))
    if events['issue'] or item['incident_communication'] or item['service_recovery']:
        missing('response_context_missing', ('issue_impact', 'response_plan', 'response_owner', 'communication_scope'))
    if item['health_scores']:
        missing('health_context_missing', ('health_criteria', 'health_window', 'health_method', 'health_assumptions', 'observation_limits'))
    if any(item[key] for key in ('retention', 'renewal', 'churn_prevention', 'upselling_and_cross_selling', 'customer_success_plans')) or item['renewal_state'] != 'unknown' or events['renewal']:
        missing('relationship_context_missing', ('relationship_scope', 'service_outcome'))
    if item['customer_advocacy'] or item['reference_customers']:
        missing('advocacy_context_missing', ('advocacy_scope', 'permission_basis', 'permission_origin'))
        issues.append('customer_success_advocacy_permission_needs_review')
    if item['offboarding'] or item['offboarding_state'] != 'unknown' or events['offboarding']:
        missing('offboarding_context_missing', ('offboarding_scope', 'offboarding_owner'))
    if item['data_export_and_deletion'] or item['privacy_state'] not in {'unknown', 'not_requested'} or item['privacy_request_kind'] != 'unknown' or events['privacy']:
        missing('privacy_context_missing', ('privacy_scope', 'privacy_owner', 'privacy_basis'))
        if item['privacy_request_kind'] == 'unknown':
            issues.append('customer_success_privacy_kind_unknown')
        if item['privacy_state'] in {'unknown', 'not_requested'} and (item['privacy_observation'] or item['privacy_on']):
            issues.append('customer_success_privacy_state_unresolved')
    for prefix, reported in events.items():
        if reported:
            keys = (prefix + '_on',) if prefix == 'acceptance' else (prefix + '_on', prefix + '_observation')
            missing(prefix + '_observation_missing', keys)
    for prefix, states in (('activation', {'blocked'}), ('adoption', {'limited', 'not_adopting'}),
            ('issue', {'reported_open', 'in_progress', 'disputed'}), ('renewal', {'declined'}),
            ('offboarding', {'requested', 'in_progress', 'reported_completed', 'cancelled'}),
            ('privacy', {'requested', 'in_progress', 'reported_completed', 'disputed'})):
        if item[prefix + '_state'] in states:
            issues.append('customer_success_' + prefix + '_' + item[prefix + '_state'])
    if observed:
        missing('observation_context_missing', ('observed_on', 'service_measurement_window', 'service_measurement_method', 'observation_limits'))
        if item['finding'] == 'unknown':
            issues.append('customer_success_observation_finding_missing')
        if item['observed_on'] and item['starts_on'] and _date(item['observed_on']) < _date(item['starts_on']):
            issues.append('customer_success_observation_before_start')
    event_dates = [prefix + '_on' for prefix in events]
    for key in event_dates:
        if item[key] and _date(item[key]) > today:
            errors[key] = 'A reported customer event cannot be dated in the future.'
            issues.append('customer_success_' + key.removesuffix('_on') + '_observation_future')
    if item['review_on'] and any(item[key] and _date(item['review_on']) < _date(item[key]) for key in event_dates):
        errors['review_on'] = 'The review date cannot precede a reported customer event.'
        issues.append('customer_success_review_before_event')
    if not item['review_on']:
        issues.append('customer_success_review_date_missing')
    if due:
        issues.append('customer_success_review_due')
    return review, issues, errors, concepts, observed


def _value_streams_review(item, today):
    """Inspect declared process context without interpreting rules or executing work."""
    issues, errors, concepts = [], {}, set()
    def missing(code, fields):
        if any(not item[key] for key in fields):
            issues.append('value_streams_' + code)
    handoff = any(item[key] for key in ('hand_offs', 'handoff_observation', 'handoff_sender', 'handoff_receiver', 'handoff_condition'))
    decision = any(item[key] for key in ('decision_points', 'business_rules', 'decision_observation', 'decision_owner', 'decision_criterion', 'alternative_paths'))
    exception_reported = item['exception_state'] != 'unknown' or bool(item['exception_observation'] or item['exception_observed_on'])
    exception_context = exception_reported or any(item[key] for key in ('exceptions', 'exception_trigger', 'exception_route', 'response_owner'))
    control_reported = item['control_state'] in {'reported_tested', 'reported_effective', 'reported_failed', 'mixed'} or bool(item['control_observation'] or item['control_observed_on'])
    control_context = control_reported or item['control_state'] != 'unknown' or any(item[key] for key in ('process_controls', 'control_purpose', 'control_scope', 'control_owner', 'control_method', 'expected_control_condition'))
    improvement_reported = item['improvement_state'] == 'reported_result' or bool(item['improvement_result'] or item['improvement_observed_on'])
    improvement_context = improvement_reported or item['improvement_state'] != 'unknown' or any(item[key] for key in ('process_improvement', 'proposed_change', 'expected_effect', 'proposed_test', 'change_owner', 'rollback_plan'))
    document_reported = item['document_state'] in {'reported_reviewed', 'reported_in_use'} or bool(item['document_reviewed_on'])
    document_context = document_reported or item['document_state'] != 'unknown' or any(item[key] for key in ('standard_operating_procedures', 'process_documentation', 'document_reference', 'document_owner', 'document_reviewer', 'review_basis', 'review_scope'))
    automation_context = item['automation_state'] in {'planned', 'reported_automated', 'mixed'} or any(item[key] for key in ('process_automation', 'automation_scope', 'automation_system', 'prerequisite_permissions', 'human_review_boundary', 'failure_condition', 'fallback_owner'))
    observed = bool(item['observed_activity'] or item['observed_outcome'] or item['handoff_observation'] or item['decision_observation'] or item['observed_on']) or control_reported or exception_reported or improvement_reported or item['automation_state'] in {'reported_automated', 'mixed'} or item['improvement_state'] == 'in_test' or item['finding'] != 'unknown'
    ended = bool(item['ends_on'] and _date(item['ends_on']) <= today)
    due = bool(item['review_on'] and _date(item['review_on']) <= today)
    dates = ('effective_on', 'ends_on', 'document_reviewed_on', 'control_observed_on', 'exception_observed_on', 'improvement_observed_on', 'observed_on', 'review_on')
    review = {**{key: item[key] for key in VALUE_STREAMS_CHOICES}, **{key: item[key] for key in dates},
        **{key: item[key] for key in ('version_label', 'document_reference', 'review_basis', 'review_scope', 'handoff_observation',
            'decision_observation', 'exception_observation', 'control_observation', 'automation_scope', 'automation_system',
            'observed_activity', 'observed_outcome', 'measurement_definition', 'measurement_window', 'proposed_change',
            'expected_effect', 'improvement_result', 'rollback_plan')},
        'effective_period_ended': ended, 'review_due': due,
        'workflow_executed': False, 'automation_authorized': False, 'control_verified': False, 'notification_sent': False}
    if item['record_type'] == 'unknown':
        issues.append('value_streams_record_type_unknown')
    if item['process_category'] == 'unknown':
        issues.append('value_streams_category_unknown')
    if any(item[key] for key in ('accountable_party', 'process_owners', 'decision_owner', 'response_owner', 'control_owner', 'document_owner', 'change_owner', 'fallback_owner')):
        concepts.add('process_owner')
        missing('ownership_context_missing', ('accountable_party', 'start_boundary', 'end_boundary', 'version_label', 'variant_scope'))
    if any(item[key] for key in ('start_boundary', 'end_boundary', 'activities', 'activity_sequence', 'inputs_and_outputs', 'end_to_end_value_streams', 'customer_facing_processes', 'management_processes', 'support_processes')) or handoff or decision or observed:
        concepts.add('process_mapping')
        missing('flow_context_missing', ('start_boundary', 'end_boundary', 'activity_sequence', 'input_description', 'output_description'))
    if any(item[key] for key in ('inputs_and_outputs', 'input_description', 'input_origin', 'input_acceptance', 'output_description', 'output_recipient', 'output_acceptance', 'recipient')) or observed:
        concepts.add('sipoc')
        missing('input_output_context_missing', ('input_origin', 'input_description', 'input_acceptance', 'activity_sequence', 'output_description', 'output_recipient', 'output_acceptance'))
    if item['input_description'] and item['input_description'].casefold() == item['output_description'].casefold():
        issues.append('value_streams_input_output_distinction_review')
    if item['start_boundary'] and item['start_boundary'].casefold() == item['end_boundary'].casefold():
        issues.append('value_streams_boundary_distinction_review')
    if handoff:
        missing('handoff_context_missing', ('handoff_sender', 'handoff_receiver', 'handoff_condition'))
        if item['handoff_sender'] and item['handoff_sender'].casefold() == item['handoff_receiver'].casefold():
            issues.append('value_streams_handoff_roles_review')
    if decision:
        missing('decision_context_missing', ('decision_owner', 'decision_criterion', 'alternative_paths'))
    if item['dependencies'] and not item['dependency_relation_ids']:
        issues.append('value_streams_dependencies_unlinked')
    if exception_context:
        missing('exception_context_missing', ('exception_trigger', 'exception_route', 'response_owner'))
    if exception_reported:
        missing('exception_observation_missing', ('exception_observation', 'exception_observed_on'))
    if item['exception_state'] in {'observed', 'mixed'}:
        issues.append('value_streams_exception_' + item['exception_state'] + '_reported')
    if control_context:
        missing('control_context_missing', ('control_purpose', 'control_scope', 'control_owner', 'control_method', 'expected_control_condition'))
    if control_reported:
        missing('control_observation_missing', ('control_observation', 'control_observed_on'))
    if item['control_state'] in {'reported_failed', 'mixed'}:
        issues.append('value_streams_control_' + item['control_state'])
    if document_context:
        missing('document_context_missing', ('version_label', 'document_reference', 'document_owner'))
        if item['document_state'] == 'unknown':
            issues.append('value_streams_document_state_unresolved')
    if document_reported:
        missing('document_review_context_missing', ('document_reviewer', 'review_basis', 'review_scope', 'document_reviewed_on'))
    if item['document_state'] in {'superseded', 'retired'}:
        issues.append('value_streams_document_' + item['document_state'])
    if automation_context:
        missing('automation_context_missing', ('automation_scope', 'automation_system', 'prerequisite_permissions', 'human_review_boundary', 'failure_condition', 'fallback_owner'))
        if item['automation_state'] == 'unknown':
            issues.append('value_streams_automation_state_unresolved')
    if improvement_context:
        missing('improvement_context_missing', ('proposed_change', 'expected_effect', 'proposed_test', 'change_owner', 'version_label', 'rollback_plan'))
    if improvement_reported:
        missing('improvement_observation_missing', ('improvement_result', 'improvement_observed_on'))
    if item['improvement_state'] == 'withdrawn':
        issues.append('value_streams_improvement_withdrawn')
    if any(item[key] for key in ('process_metrics', 'measurement_definition', 'measurement_window', 'measurement_unit', 'measurement_method')) or observed:
        missing('measurement_context_missing', ('measurement_definition', 'measurement_window', 'measurement_unit', 'measurement_method', 'observation_limits'))
    if observed:
        missing('observation_date_missing', ('observed_on',))
        if item['finding'] == 'unknown':
            issues.append('value_streams_observation_finding_missing')
    event_dates = ('document_reviewed_on', 'control_observed_on', 'exception_observed_on', 'improvement_observed_on')
    for key in event_dates:
        if item[key] and _date(item[key]) > today:
            errors[key] = 'A reported review or observation cannot be dated in the future.'
            issues.append('value_streams_' + key.removesuffix('_on') + '_future')
    if item['review_on'] and any(item[key] and _date(item['review_on']) < _date(item[key]) for key in event_dates):
        errors['review_on'] = 'The next review cannot precede a reported review or observation.'
        issues.append('value_streams_review_before_event')
    if item['ends_on'] and item['effective_on'] and _date(item['ends_on']) < _date(item['effective_on']):
        errors['ends_on'] = 'The declared end cannot precede the declared effective date.'
        issues.append('value_streams_end_before_effective')
    if item['observed_on'] and item['effective_on'] and _date(item['observed_on']) < _date(item['effective_on']):
        issues.append('value_streams_observation_before_effective')
    if item['observed_on'] and item['ends_on'] and _date(item['observed_on']) > _date(item['ends_on']):
        issues.append('value_streams_observation_after_end')
    if ended:
        issues.append('value_streams_effective_period_ended')
    if not item['review_on']:
        issues.append('value_streams_review_date_missing')
    if due:
        issues.append('value_streams_review_due')
    return review, issues, errors, concepts, observed, document_reported


def _operations_review(item, today, source):
    """Declared arrangements and bounded arithmetic, never an operations engine."""
    issues, errors, concepts = [], {}, set()
    def active(*keys):
        return any(item[key] for key in keys)
    def require(code, keys):
        if any(not item[key] for key in keys):
            issues.append('operations_' + code)
    events = {
        'resource': item['resource_state'] in {'reported_available', 'limited', 'unavailable'} or active('resource_observation', 'resource_observed_on'),
        'delivery': item['delivery_state'] in {'in_progress', 'reported_delivered', 'failed', 'cancelled'} or active('delivery_observation', 'delivery_on'),
        'acceptance': item['acceptance_state'] in {'reported_accepted', 'rejected', 'disputed'} or active('acceptance_observation', 'acceptance_on'),
        'maintenance': item['maintenance_state'] == 'reported_completed' or active('maintenance_observation', 'maintenance_on'),
        'control': item['control_state'] in {'reported_tested', 'reported_effective', 'reported_failed', 'mixed'} or active('control_observation', 'control_observed_on'),
        'improvement': item['improvement_state'] in {'in_test', 'reported_result'} or active('improvement_observation', 'improvement_on'),
    }
    resource = events['resource'] or item['resource_state'] != 'unknown' or active('capacity', 'resource_planning',
        'work_allocation', 'facilities', 'equipment', 'inventory', 'logistics', 'resource_scope', 'resource_owner', 'resource_limits', 'capacity_units')
    planning = resource or active('scheduling', 'demand_planning', 'demand_units', 'demand_basis', 'planning_assumptions', 'reporting_window')
    delivery = events['delivery'] or item['delivery_state'] != 'unknown' or active('production', 'service_delivery',
        'fulfilment', 'delivery_confirmation', 'delivery_scope', 'delivery_owner')
    acceptance = events['acceptance'] or item['acceptance_state'] != 'unknown' or active('acceptance_criteria', 'acceptance_party', 'acceptance_scope')
    maintenance = events['maintenance'] or item['maintenance_state'] != 'unknown' or active('maintenance', 'maintenance_scope',
        'maintenance_owner', 'maintenance_plan', 'maintenance_due_on')
    control = events['control'] or item['control_state'] != 'unknown' or active('operational_controls', 'control_scope',
        'control_owner', 'control_method', 'control_condition')
    improvement = events['improvement'] or item['improvement_state'] != 'unknown' or active('continuous_improvement',
        'proposed_change', 'expected_effect', 'change_owner', 'rollback_plan')
    exception = active('exception_handling', 'exception_trigger', 'exception_observation', 'response_plan', 'response_owner')
    measurement = active('productivity', 'operational_performance', 'observed_output_units', 'observed_work_hours',
        'measurement_method', 'observation_limits')
    observed = any(events.values()) or active('exception_observation', 'observed_on', 'observed_output_units', 'observed_work_hours')
    if item['record_type'] == 'unknown':
        issues.append('operations_record_type_unknown')
    if resource:
        require('resource_context_missing', ('resource_scope', 'resource_owner', 'resource_limits'))
        concepts.add('capacity')
    if planning:
        require('planning_context_missing', ('work_scope', 'output_unit', 'resource_scope', 'reporting_window', 'planning_assumptions'))
        concepts.add('capacity_planning')
    if active('demand_planning', 'demand_units', 'demand_basis'):
        require('demand_context_missing', ('demand_basis', 'planning_assumptions', 'reporting_window', 'work_scope', 'output_unit'))
        concepts.add('demand_planning')
    if delivery:
        require('delivery_context_missing', ('delivery_scope', 'delivery_owner', 'recipient'))
    if acceptance:
        require('acceptance_context_missing', ('acceptance_party', 'acceptance_criteria', 'acceptance_scope'))
    if item['acceptance_state'] == 'reported_accepted' and item['delivery_state'] != 'reported_delivered':
        issues.append('operations_acceptance_delivery_review')
    if maintenance:
        require('maintenance_context_missing', ('maintenance_scope', 'maintenance_owner', 'maintenance_plan', 'maintenance_due_on'))
    if control:
        require('control_context_missing', ('control_scope', 'control_owner', 'control_method', 'control_condition'))
    if improvement:
        require('improvement_context_missing', ('proposed_change', 'expected_effect', 'change_owner', 'rollback_plan'))
    if exception:
        require('exception_context_missing', ('exception_trigger', 'response_plan', 'response_owner'))
    if active('operational_documentation', 'document_reference', 'version_label'):
        require('documentation_context_missing', ('document_reference', 'version_label'))
    if active('cost_control'):
        require('cost_context_missing', ('work_scope', 'reporting_window', 'accountable_party', 'observation_limits'))
    if measurement:
        require('measurement_context_missing', ('work_scope', 'output_unit', 'resource_scope', 'reporting_window', 'measurement_method', 'observation_limits'))
        concepts.add('productivity')
    event_fields = {
        'resource': ('resource_observation', 'resource_observed_on'),
        'delivery': ('delivery_observation', 'delivery_on'),
        'acceptance': ('acceptance_observation', 'acceptance_on'),
        'maintenance': ('maintenance_observation', 'maintenance_on'),
        'control': ('control_observation', 'control_observed_on'),
        'improvement': ('improvement_observation', 'improvement_on'),
    }
    for domain, (text_field, date_field) in event_fields.items():
        if events[domain]:
            require(domain + '_observation_missing', (text_field, date_field))
        if item[date_field] and _date(item[date_field]) > today:
            issues.append('operations_' + domain + '_future')
            errors[date_field] = 'A reported observation cannot be dated in the future.'
    if observed:
        require('observation_context_missing', ('observed_on', 'measurement_method', 'observation_limits'))
        if item['finding'] not in {'supports', 'mixed', 'contradicts'}:
            issues.append('operations_observation_finding_missing')
        if source['evidence_status'] != 'current' or item['finding'] != 'supports':
            issues.append('operations_observation_needs_evidence')
    if item['review_on'] and any(item[field] and _date(item['review_on']) < _date(item[field]) for _, field in event_fields.values()):
        issues.append('operations_review_before_event')
        errors['review_on'] = 'Review cannot precede an explicitly reported operational event.'
    if item['starts_on'] and item['ends_on'] and _date(item['ends_on']) < _date(item['starts_on']):
        issues.append('operations_end_before_start')
        errors['ends_on'] = 'The operational window cannot end before it starts.'
    dates = [item[field] for _, field in event_fields.values() if item[field]]
    if item['observed_on']:
        dates.append(item['observed_on'])
    if item['starts_on'] and any(_date(value) < _date(item['starts_on']) for value in dates):
        issues.append('operations_observation_before_start')
    if item['ends_on'] and any(_date(value) > _date(item['ends_on']) for value in dates):
        issues.append('operations_observation_after_end')
    if item['ends_on'] and _date(item['ends_on']) <= today:
        issues.append('operations_period_ended')
    if maintenance and item['maintenance_due_on'] and _date(item['maintenance_due_on']) <= today:
        issues.append('operations_maintenance_due')
    for field, states in {
        'resource_state': {'limited', 'unavailable'}, 'delivery_state': {'failed', 'cancelled'},
        'acceptance_state': {'rejected', 'disputed'}, 'maintenance_state': {'overdue'},
        'control_state': {'reported_failed', 'mixed'}, 'improvement_state': {'withdrawn'},
    }.items():
        if item[field] in states:
            issues.append('operations_' + field.removesuffix('_state') + '_' + item[field])
    if not item['review_on']:
        issues.append('operations_review_date_missing')
    elif _date(item['review_on']) <= today:
        issues.append('operations_review_due')
    quantities = {'planning_status': 'not_provided', 'observed_status': 'not_provided',
        'values': {key: item[key] for key in OPERATIONS_QUANTITIES},
        'scope': {key: item[key] for key in ('work_scope', 'output_unit', 'resource_scope', 'reporting_window')},
        'planned_shortfall_units': None, 'planned_load_percent': None, 'observed_output_per_hour': None}
    scope_complete = all(quantities['scope'].values())
    def ratio(numerator, denominator, multiplier=1):
        with localcontext() as context:
            context.prec = 50
            return format((numerator / denominator * multiplier).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP), 'f')
    if active('demand_units', 'capacity_units'):
        quantities['planning_status'] = 'needs_input'
        if not scope_complete or not all(item[key] for key in ('demand_units', 'capacity_units', 'demand_basis', 'planning_assumptions')):
            issues.append('operations_planning_quantities_incomplete')
        else:
            demand, capacity = Decimal(item['demand_units']), Decimal(item['capacity_units'])
            shortfall = format(max(demand - capacity, Decimal(0)), 'f')
            quantities['planned_shortfall_units'] = shortfall.rstrip('0').rstrip('.') if '.' in shortfall else shortfall
            quantities['planning_status'] = 'calculated'
            if capacity == 0:
                quantities['planning_status'] = 'needs_review'
                issues.append('operations_capacity_zero')
            else:
                quantities['planned_load_percent'] = ratio(demand, capacity, 100)
            if demand > capacity:
                issues.append('operations_planned_shortfall')
    if active('observed_output_units', 'observed_work_hours'):
        quantities['observed_status'] = 'needs_input'
        if item['observed_work_hours'] and Decimal(item['observed_work_hours']) == 0:
            issues.append('operations_hours_zero')
            errors['observed_work_hours'] = 'Observed work hours must be positive to calculate output per hour.'
        elif (not scope_complete or not all(item[key] for key in ('observed_output_units', 'observed_work_hours',
                'observed_on', 'measurement_method', 'observation_limits')) or _date(item['observed_on']) > today):
            issues.append('operations_observed_quantities_incomplete')
        elif source['evidence_status'] != 'current' or item['finding'] != 'supports':
            quantities['observed_status'] = 'needs_review'
            issues.append('operations_productivity_needs_evidence')
        else:
            quantities['observed_status'] = 'calculated'
            quantities['observed_output_per_hour'] = ratio(Decimal(item['observed_output_units']), Decimal(item['observed_work_hours']))
    review_keys = (*OPERATIONS_CHOICES, *OPERATIONS_DATES, 'work_scope', 'output_unit', 'resource_scope', 'reporting_window',
        'resource_observation', 'delivery_observation', 'acceptance_party', 'acceptance_criteria', 'acceptance_scope',
        'acceptance_observation', 'maintenance_observation', 'control_observation', 'exception_observation',
        'improvement_observation', 'measurement_method', 'observation_limits', 'version_label', 'document_reference',
        'demand_basis', 'planning_assumptions', 'finding')
    review = {key: item[key] for key in review_keys}
    review.update(period_ended=bool(item['ends_on'] and _date(item['ends_on']) <= today),
        review_due=bool(item['review_on'] and _date(item['review_on']) <= today),
        delivery_executed=False, resource_reserved=False, inventory_updated=False, automation_authorized=False,
        quantities=quantities)
    return review, issues, errors, concepts


def _supply_chain_review(item, today, evidence):
    """One scoped relationship; each report owns its support, never authority."""
    issues, errors, concepts, areas = [], {}, set(), {}
    actual_states = {
        'selection': {'reported_selected', 'rejected', 'withdrawn'},
        'contract': {'reported_agreed', 'restricted', 'terminated'},
        'onboarding': {'in_progress', 'reported_completed', 'blocked'},
        'delivery': {'in_progress', 'reported_delivered', 'failed', 'cancelled'},
        'acceptance': {'reported_accepted', 'rejected', 'disputed'},
        'offboarding': {'in_progress', 'reported_completed', 'disputed'},
        'disruption': {'not_observed', 'observed', 'mixed'},
        'recovery': {'reported_tested', 'reported_recovered', 'failed', 'mixed'},
    }
    def require(code, fields):
        if any(not item[key] for key in fields):
            issues.append('supply_chain_' + code)
    for area, fields in SUPPLY_CHAIN_AREA_FIELDS.items():
        context = {key: item[key] for key in (*fields, *SUPPLY_CHAIN_AREA_TOPICS[area])}
        state = item.get(area + '_state')
        date_field = 'reviewed_on' if area == 'review' else area + '_on'
        observation, observed_on = item[area + '_observation'], item[date_field]
        links = item[area + '_evidence_links']
        observed = bool(observation or observed_on or state in actual_states.get(area, set())
                        or (area == 'ethical' and item['ethical_claim']))
        active = bool(observed or any(context.values()) or links or state not in (None, 'unknown'))
        # Non-topic auxiliary fields participate in their planning context but
        # do not manufacture a dated observation.
        if area == 'contract':
            active = active or any(item[key] for key in ('contract_until', 'retained_responsibility', 'outsourcing_scope'))
        if area == 'delivery':
            active = active or bool(item['inventory_scope'] or item['logistics_scope'])
        if area == 'risk':
            active = active or any(item[key] for key in ('concentration_scope', 'concentration_measure', 'concentration_denominator', 'concentration_limits'))
        if area == 'disruption':
            active = active or bool(item['dependency_condition'])
        source = _source_review({'evidence_links': links}, evidence)
        if active:
            require(area + '_context_missing', fields)
        if observed:
            require(area + '_observation_missing', (area + '_observation', area + '_on'))
            if source['evidence_status'] != 'current' or item['finding'] != 'supports':
                issues.append('supply_chain_' + area + '_needs_evidence')
        elif links and source['evidence_status'] != 'current':
            issues.append('supply_chain_' + area + '_needs_evidence')
        if observed_on and _date(observed_on) > today:
            issues.append('supply_chain_' + area + '_future')
            errors[area + '_on'] = 'A reported event cannot be dated in the future.'
        areas[area] = {'state': state, 'active': bool(active), 'observed': observed,
            'observation': observation, 'observed_on': observed_on, 'context': context, **source}
    if item['record_type'] == 'unknown':
        issues.append('supply_chain_record_type_unknown')
    if areas['selection']['active']:
        concepts.add('supplier_selection')
    if areas['contract']['active'] or areas['delivery']['active'] or areas['acceptance']['active']:
        concepts.add('procurement')
        require('procurement_context_missing', ('accountable_party', 'counterparty', 'work_scope', 'intended_output', 'recipient'))
    if any(item[key] for key in ('outsourcing', 'service_providers', 'outsourcing_scope', 'retained_responsibility')):
        concepts.add('outsourcing')
        require('outsourcing_context_missing', ('outsourcing_scope', 'retained_responsibility', 'responsibility_split', 'counterparty'))
    if areas['disruption']['active'] or areas['recovery']['active'] or item['dependency_condition']:
        concepts.add('supply_chain_resilience')
        require('dependency_context_missing', ('dependency_condition', 'fallback_plan', 'fallback_owner'))
        if not item['dependency_relation_ids']:
            issues.append('supply_chain_dependencies_unlinked')
    if any(item[key] for key in ('supplier_concentration', 'concentration_scope', 'concentration_measure', 'concentration_denominator', 'concentration_limits')):
        require('concentration_context_missing', ('concentration_scope', 'concentration_measure', 'concentration_denominator', 'concentration_limits'))
    if item['inventory'] or item['inventory_scope']:
        require('inventory_context_missing', ('inventory_scope', 'accountable_party'))
    if any(item[key] for key in ('warehousing', 'transportation', 'distribution', 'reverse_logistics', 'logistics_scope')):
        require('logistics_context_missing', ('logistics_scope', 'delivery_owner', 'handoff_condition'))
    if item['acceptance_state'] == 'reported_accepted' and (
            item['delivery_state'] != 'reported_delivered'
            or not item['delivery_on'] or not item['acceptance_on']
            or _date(item['acceptance_on']) < _date(item['delivery_on'])):
        issues.append('supply_chain_acceptance_delivery_review')
    if item['recovery_state'] == 'reported_recovered' and (
            item['disruption_state'] not in {'observed', 'mixed'}
            or not item['disruption_on'] or not item['recovery_on']
            or _date(item['recovery_on']) < _date(item['disruption_on'])):
        issues.append('supply_chain_recovery_disruption_review')
    if item['onboarding_state'] == 'reported_completed' and item['contract_state'] != 'reported_agreed':
        issues.append('supply_chain_onboarding_terms_review')
    adverse = {'selection': {'rejected', 'withdrawn'}, 'contract': {'restricted', 'terminated'},
        'onboarding': {'blocked'}, 'delivery': {'failed', 'cancelled'}, 'acceptance': {'rejected', 'disputed'},
        'offboarding': {'disputed'}, 'disruption': {'observed', 'mixed'}, 'recovery': {'failed', 'mixed'}}
    for area, states in adverse.items():
        if item[area + '_state'] in states:
            issues.append('supply_chain_' + area + '_' + item[area + '_state'])
    event_dates = [item[area + '_on'] for area in SUPPLY_CHAIN_AREA_FIELDS if item[area + '_on']]
    if item['review_on'] and any(_date(item['review_on']) < _date(value) for value in event_dates):
        errors['review_on'] = 'Review cannot precede an explicitly reported event.'
        issues.append('supply_chain_review_before_event')
    if item['starts_on'] and item['ends_on'] and _date(item['ends_on']) < _date(item['starts_on']):
        errors['ends_on'] = 'The arrangement cannot end before it starts.'
        issues.append('supply_chain_end_before_start')
    # Supplier selection, agreement negotiation and exit may legitimately be
    # reported outside the operational service period. Do not compare every
    # event date to starts_on/ends_on as if it were a delivery timestamp.
    expired = bool(item['contract_until'] and _date(item['contract_until']) <= today)
    ended = bool(item['ends_on'] and _date(item['ends_on']) <= today)
    due = bool(item['review_on'] and _date(item['review_on']) <= today)
    for flag, suffix in ((expired, 'contract_expired'), (ended, 'period_ended'), (due, 'review_due')):
        if flag:
            issues.append('supply_chain_' + suffix)
    if not item['review_on']:
        issues.append('supply_chain_review_date_missing')
    review = {key: item[key] for key in ('record_type', 'starts_on', 'ends_on', 'contract_until', 'observed_on', 'review_on', 'finding')}
    review.update(context={key: item[key] for key in SUPPLY_CHAIN_CONTEXT_FIELDS}, areas=areas,
        contract_expired=expired, period_ended=ended, review_due=due, purchase_executed=False,
        payment_executed=False, inventory_updated=False, account_access_changed=False,
        credentials_revoked=False, certification_granted=False, launch_authorized=False)
    return review, issues, errors, concepts


def _quality_management_review(item, today, evidence):
    """Review declared requirements and reports without certifying quality."""
    issues, errors, concepts, areas = [], {}, set(), {}
    actual_states = {'reported_effective', 'needs_change', 'mixed'}
    for area, topics in QUALITY_TOPICS.items():
        context_fields = (*topics, *QUALITY_AREA_FIELDS[area])
        context = {key: item[key] for key in context_fields}
        state = item.get(area + '_state', 'unknown')
        observation, observed_on = item[area + '_observation'], item[area + '_on']
        links = item[area + '_evidence_links']
        active = bool(any(context.values()) or observation or observed_on or links or state != 'unknown')
        if not active:
            continue
        if area == 'assurance':
            concepts.add('quality_assurance')
        elif area == 'control':
            concepts.add('quality_control')
        if not item['quality_scope'] or not item['accountable_owner']:
            issues.append('quality_' + area + '_ownership_or_scope_missing')
        if state == 'not_applicable' and not observation:
            errors[area + '_observation'] = 'Explain why this quality area does not apply.'
            issues.append('quality_' + area + '_not_applicable_needs_reason')
        reported = bool(observation or observed_on or state in actual_states)
        if reported:
            missing = [key for key, value in ((area + '_observation', observation), (area + '_on', observed_on)) if not value]
            if missing:
                for key in missing:
                    errors[key] = 'Describe and date this reported quality observation.'
                issues.append('quality_' + area + '_observation_incomplete')
            if not links:
                issues.append('quality_' + area + '_needs_evidence')
            source = _source_review({'evidence_links': links}, evidence)
            if links and source['evidence_status'] != 'current':
                issues.append('quality_' + area + '_needs_evidence')
            if observed_on and _date(observed_on) > today:
                errors[area + '_on'] = 'A reported quality observation cannot be dated in the future.'
                issues.append('quality_' + area + '_future')
            if state in actual_states:
                issues.append('quality_' + area + '_' + state)
        areas[area] = {
            'status': 'needs_review' if reported or state not in {'unknown', 'planned'} else 'planned',
            'reported_state': state, 'observation_on': observed_on or None,
            'source_review': _source_review({'evidence_links': links}, evidence),
            'execution_authorized': False, 'certification_claimed': False,
        }
    review_on = item['review_on']
    if areas and not review_on:
        issues.append('quality_review_date_missing')
    if review_on and _date(review_on) <= today:
        issues.append('quality_review_due')
    observed_dates = [row['observation_on'] for row in areas.values() if row['observation_on']]
    if review_on and observed_dates and _date(review_on) < max(_date(value) for value in observed_dates):
        errors['review_on'] = 'The review date cannot precede a quality observation.'
        issues.append('quality_review_before_observation')
    review = {
        'status': 'not_provided' if not areas else ('needs_input' if errors else 'needs_review'),
        'areas': areas, 'quality_scope': item['quality_scope'] or None,
        'accountable_owner': item['accountable_owner'] or None,
        'observed_areas': [area for area, row in areas.items() if row['observation_on']],
        'quality_management_system_certified': False,
        'requirements_confirmed': False,
        'approval_or_release_authorized': False,
    }
    if errors:
        review['status'] = 'needs_input'
    return review, issues, errors, concepts


def _performance_learning_review(item, today, evidence):
    """Review venture-level measures and reports without scoring performance."""
    issues, errors, concepts = [], {}, set()
    purpose = any(item[key] for key in ('intended_use', 'decision_question', 'intended_users'))
    measure = any(item[key] for key in ('indicator_name', 'operational_definition', 'unit_or_signal',
                                         'population_scope', 'comparison_scope', 'reporting_period'))
    reported = bool(item['reported_value'] or item['finding'] != 'unknown' or item['finding_reason']
                    or item['observed_on'])
    for concept, fields in {
        'key_performance_indicator': ('indicator_name', 'decision_question', 'intended_use'),
        'measurement': ('operational_definition', 'unit_or_signal', 'data_source', 'collection_method'),
        'management_control_system': ('review_cadence', 'intended_users', 'action_owner', 'next_action'),
        'impact_measurement_review': ('intended_change', 'population_scope', 'quality_limitations'),
    }.items():
        if any(item.get(key, '') for key in fields):
            concepts.add(concept)
    if purpose and not item['decision_question']:
        errors['decision_question'] = 'State the question this measure is meant to inform.'
        issues.append('performance_decision_question_missing')
    if measure and not item['operational_definition']:
        errors['operational_definition'] = 'Describe what counts as an observation.'
        issues.append('performance_definition_missing')
    if reported:
        if item['finding'] == 'unknown':
            errors['finding'] = 'State whether the reported observation supports, mixes or contradicts the risk statement.'
        for key, message in (
            ('indicator_name', 'Name the measure used for this report.'),
            ('operational_definition', 'Describe what was counted or observed.'),
            ('data_source', 'Name the source of this reported observation.'),
            ('observed_on', 'Date this reported observation.'),
            ('finding_reason', 'Explain what the report means and what remains uncertain.'),
        ):
            if not item[key]:
                errors[key] = message
        if errors:
            issues.append('performance_report_incomplete')
        source = _source_review(item, evidence)
        if source['evidence_status'] != 'current':
            issues.append('performance_report_needs_evidence')
        if item['observed_on'] and _date(item['observed_on']) > today:
            errors['observed_on'] = 'A reported observation cannot be dated in the future.'
            issues.append('performance_observation_future')
    else:
        source = _source_review(item, evidence)
    if item['review_on'] and _date(item['review_on']) <= today:
        issues.append('performance_review_due')
    if item['review_on'] and item['observed_on'] and _date(item['review_on']) < _date(item['observed_on']):
        errors['review_on'] = 'The review date cannot precede the reported observation.'
        issues.append('performance_review_before_observation')
    review = {
        'status': 'needs_input' if errors or not all(item[key] for key in ('title', 'decision_question', 'indicator_name', 'operational_definition')) else ('needs_review' if purpose or measure or reported else 'not_provided'),
        'purpose_defined': bool(item['decision_question'] and item['intended_use']),
        'measure_defined': bool(item['indicator_name'] and item['operational_definition']),
        'reported_observation': reported,
        'observation_on': item['observed_on'] or None,
        'review_on': item['review_on'] or None,
        'source_review': source,
        'causality_established': False,
        'impact_verified': False,
        'individual_performance_assessed': False,
        'decision_authorized': False,
    }
    return review, issues, errors, concepts


def _risk_control_review(item, today, evidence):
    """Review venture-scoped uncertainty and responses without scoring or certification."""
    issues, errors, concepts = [], {}, set()
    defined = any(item[key] for key in ('risk_statement', 'affected_scope', 'possible_consequences'))
    reported = bool(item['observed_condition'] or item['observed_on'] or item['finding'] != 'unknown')
    if defined:
        concepts.update(('risk_register', 'risk_assessment'))
    if item['risk_boundary']:
        concepts.add('risk_appetite')
    if item['response_or_contingency'] or item['existing_controls']:
        concepts.add('risk_treatment')
    if item['risk_statement'] and not item['possible_consequences']:
        issues.append('risk_consequences_missing')
    if item['existing_controls'] and not item['control_owner_role']:
        issues.append('risk_control_owner_missing')
    if reported:
        for key, message in (
            ('risk_statement', 'Describe the uncertainty being reported.'),
            ('affected_scope', 'State which venture activity, objective or group is in scope.'),
            ('observed_condition', 'Describe what was reportedly observed, separately from the risk plan.'),
            ('observed_on', 'Date the reported observation.'),
            ('finding_reason', 'Explain what the report supports and what remains uncertain.'),
        ):
            if not item[key]:
                errors[key] = message
        if errors:
            issues.append('risk_report_incomplete')
        source = _source_review(item, evidence)
        if not item['evidence_links'] or source['evidence_status'] != 'current':
            issues.append('risk_report_needs_evidence')
        if item['observed_on'] and _date(item['observed_on']) > today:
            errors['observed_on'] = 'A reported observation cannot be dated in the future.'
            issues.append('risk_observation_future')
    else:
        source = _source_review(item, evidence)
    review_due = bool(item['review_on'] and _date(item['review_on']) <= today)
    if review_due:
        issues.append('risk_review_due')
    if item['review_on'] and item['observed_on'] and _date(item['review_on']) < _date(item['observed_on']):
        errors['review_on'] = 'The review date cannot precede the reported observation.'
        issues.append('risk_review_before_observation')
    review = {
        'status': 'needs_input' if errors or not all(item[key] for key in ('title', 'risk_statement', 'affected_scope')) else ('needs_review' if defined or reported else 'not_provided'),
        'risk_defined': bool(item['risk_statement'] and item['affected_scope']),
        'consequences_described': bool(item['possible_consequences']),
        'controls_described': bool(item['existing_controls']),
        'response_described': bool(item['response_or_contingency']),
        'reported_observation': reported,
        'review_due': review_due,
        'observation_on': item['observed_on'] or None,
        'review_on': item['review_on'] or None,
        'source_review': source,
        'risk_score_calculated': False,
        'control_effectiveness_verified': False,
        'compliance_determined': False,
        'risk_acceptance_authorized': False,
    }
    return review, issues, errors, concepts


def _security_privacy_review(item, today, evidence):
    """Review protection plans and separately reported events or exercises."""
    issues, errors, concepts = [], {}, set()
    record_type = item['record_type']
    planning = record_type == 'plan'
    reported = not planning
    if item['protection_scope'] or item['security_objective']:
        concepts.add('cybersecurity')
    if item['information_or_service']:
        concepts.add('privacy')
    if record_type == 'reported_event':
        concepts.add('incident_response')
    if record_type == 'reported_exercise' or item['response_and_recovery']:
        concepts.add('business_continuity')
    if not item['planned_safeguards']:
        issues.append('security_safeguards_not_described')
    if not item['warning_signal']:
        issues.append('security_warning_signal_not_described')
    if not item['response_and_recovery']:
        issues.append('security_response_or_recovery_not_described')
    if not item['review_on']:
        issues.append('security_review_date_missing')
    if reported:
        if not all(item[key] for key in ('observed_condition', 'observed_on', 'finding_reason')):
            errors['observed_condition'] = 'Describe and date the reported event or exercise and its interpretation limits.'
            issues.append('security_report_incomplete')
        if item['finding'] == 'unknown':
            errors['finding'] = 'Choose the reported finding for this event or exercise.'
            issues.append('security_report_finding_missing')
        source = _source_review(item, evidence)
        if not item['evidence_links'] or source['evidence_status'] != 'current':
            issues.append('security_report_needs_evidence')
        if item['observed_on'] and _date(item['observed_on']) > today:
            errors['observed_on'] = 'A reported event or exercise cannot be dated in the future.'
            issues.append('security_observation_future')
    else:
        source = _source_review(item, evidence)
        if any(item[key] for key in ('observed_condition', 'observed_on', 'finding_reason')) or item['finding'] != 'unknown':
            errors['record_type'] = 'Choose a reported event or exercise to record an observation; a plan is not a report.'
            issues.append('security_plan_contains_report')
    if item['review_on'] and _date(item['review_on']) <= today:
        issues.append('security_review_due')
    if item['review_on'] and item['observed_on'] and _date(item['review_on']) < _date(item['observed_on']):
        errors['review_on'] = 'The review date cannot precede the reported observation.'
        issues.append('security_review_before_observation')
    review = {
        'status': 'needs_input' if errors or not all(item[key] for key in ('title', 'protection_scope', 'security_objective', 'accountable_role')) else 'needs_review',
        'record_type': record_type,
        'scope_defined': bool(item['protection_scope'] and item['information_or_service']),
        'objective_declared': bool(item['security_objective']),
        'safeguards_described': bool(item['planned_safeguards']),
        'accountable_role_declared': bool(item['accountable_role']),
        'warning_signal_described': bool(item['warning_signal']),
        'response_and_recovery_described': bool(item['response_and_recovery']),
        'reported_observation': reported,
        'observation_on': item['observed_on'] or None,
        'review_on': item['review_on'] or None,
        'source_review': source,
        'control_effectiveness_verified': False,
        'privacy_compliance_determined': False,
        'incident_response_executed': False,
        'recovery_test_verified': False,
        'security_readiness_certified': False,
    }
    return review, issues, errors, concepts


def _ownership_rights_review(item, today, evidence):
    """Review founder-described arrangements without determining legal effect."""
    issues, errors, concepts = [], {}, set()
    record_type = item['record_type']
    reported = record_type != 'plan'
    if item['venture_scope'] or item['parties_or_roles']:
        concepts.add('venture_ownership_arrangement')
    if item['economic_rights_summary'] or item['decision_rights_summary']:
        concepts.add('venture_shareholder_rights_context')
    for key, issue in (
        ('contribution_summary', 'ownership_contributions_not_described'),
        ('economic_rights_summary', 'ownership_economic_terms_not_described'),
        ('decision_rights_summary', 'ownership_decision_terms_not_described'),
        ('change_and_transfer_terms', 'ownership_change_terms_not_described'),
    ):
        if not item[key]:
            issues.append(issue)
    if not item['review_on']:
        issues.append('ownership_review_date_missing')
    if reported:
        if item['ownership_state'] in {'unknown', 'being_discussed', 'proposed'}:
            errors['ownership_state'] = 'Choose a reported state for an arrangement or change report.'
            issues.append('ownership_report_state_unresolved')
        for key, message in (
            ('venture_scope', 'State which venture and arrangement scope this report concerns.'),
            ('parties_or_roles', 'Describe the roles in the reported arrangement without names.'),
            ('observed_condition', 'Describe what was reported, separately from the plan.'),
            ('observed_on', 'Date the reported arrangement or change.'),
            ('finding_reason', 'Explain what the report supports and what remains uncertain.'),
        ):
            if not item[key]:
                errors[key] = message
        if item['finding'] == 'unknown':
            errors['finding'] = 'Choose the reported finding, including mixed or uncertain information.'
        source = _source_review(item, evidence)
        if not item['evidence_links'] or source['evidence_status'] != 'current':
            issues.append('ownership_report_needs_evidence')
        if item['observed_on'] and _date(item['observed_on']) > today:
            errors['observed_on'] = 'A reported arrangement or change cannot be dated in the future.'
            issues.append('ownership_observation_future')
    else:
        source = _source_review(item, evidence)
        if item['ownership_state'] in {'reported_agreed', 'disputed', 'ended'}:
            errors['ownership_state'] = 'Choose a reported arrangement record for an observed or agreed state.'
            issues.append('ownership_plan_contains_report')
        if item['observed_condition'] or item['observed_on'] or item['finding_reason'] or item['finding'] != 'unknown':
            errors['record_type'] = 'Choose a reported arrangement or change to record an observation; a plan is not a report.'
            issues.append('ownership_plan_contains_report')
    review_due = bool(item['review_on'] and _date(item['review_on']) <= today)
    if review_due:
        issues.append('ownership_review_due')
    if item['review_on'] and item['observed_on'] and _date(item['review_on']) < _date(item['observed_on']):
        errors['review_on'] = 'The review date cannot precede the reported arrangement or change.'
        issues.append('ownership_review_before_observation')
    review = {
        'status': 'needs_input' if errors or not all(item[key] for key in ('title', 'venture_scope', 'parties_or_roles', 'accountable_role')) else 'needs_review',
        'record_type': record_type,
        'ownership_state': item['ownership_state'],
        'scope_defined': bool(item['venture_scope'] and item['parties_or_roles']),
        'contributions_described': bool(item['contribution_summary']),
        'economic_rights_described': bool(item['economic_rights_summary']),
        'decision_rights_described': bool(item['decision_rights_summary']),
        'change_terms_described': bool(item['change_and_transfer_terms']),
        'reported_observation': reported,
        'observation_on': item['observed_on'] or None,
        'review_on': item['review_on'] or None,
        'review_due': review_due,
        'source_review': source,
        'legal_title_verified': False,
        'agreement_execution_verified': False,
        'cap_table_calculated': False,
        'legal_entitlement_determined': False,
    }
    return review, issues, errors, concepts


def _physical_footprint_review(item, today, evidence):
    """Review physical-site plans and dated observations without certification."""
    issues, errors, concepts = [], {}, set()
    record_type = item['record_type']
    reported = record_type != 'plan'
    if item['setting_type'] != 'unknown' or item['operating_scope'] or item['geographic_scope']:
        concepts.add('venture_physical_scope_and_place')
    if any(item[key] for key in ('resource_needs', 'energy_and_utilities', 'materials_and_waste')):
        concepts.add('venture_physical_resource_and_emissions_scope')
    if not item['work_pattern']:
        issues.append('physical_work_pattern_not_described')
    if not item['access_and_inclusion']:
        issues.append('physical_access_not_considered')
    if not item['resource_needs']:
        issues.append('physical_resource_needs_not_described')
    if not item['physical_continuity']:
        issues.append('physical_continuity_not_described')
    if not item['review_on']:
        issues.append('physical_review_date_missing')
    if item['setting_type'] == 'unknown':
        issues.append('physical_setting_unresolved')
    if item['control_context'] == 'unknown':
        issues.append('physical_control_context_unresolved')
    if item['setting_type'] not in {'unknown', 'remote_or_distributed'} and not item['geographic_scope']:
        issues.append('physical_geographic_scope_missing')
    if reported:
        if item['footprint_state'] not in {'reported_active', 'changed', 'disrupted', 'paused', 'ended'}:
            errors['footprint_state'] = 'Choose a reported state for an observation or change record.'
            issues.append('physical_report_state_unresolved')
        for key, message in (
            ('operating_scope', 'Describe which venture operations this report concerns.'),
            ('observed_condition', 'Describe what was observed or changed.'),
            ('observed_on', 'Date the reported observation or change.'),
            ('finding_reason', 'Explain what the report supports and what remains uncertain.'),
        ):
            if not item[key]:
                errors[key] = message
        if item['finding'] == 'unknown':
            errors['finding'] = 'Choose the reported finding, including mixed or uncertain information.'
        source = _source_review(item, evidence)
        if not item['evidence_links'] or source['evidence_status'] != 'current':
            issues.append('physical_report_needs_evidence')
        if item['observed_on'] and _date(item['observed_on']) > today:
            errors['observed_on'] = 'A reported observation or change cannot be dated in the future.'
            issues.append('physical_observation_future')
    else:
        source = _source_review(item, evidence)
        if item['footprint_state'] in {'reported_active', 'changed', 'disrupted', 'paused', 'ended'}:
            errors['footprint_state'] = 'Choose a report record for an observed or active state.'
            issues.append('physical_plan_contains_report')
        if item['observed_condition'] or item['observed_on'] or item['finding_reason'] or item['finding'] != 'unknown':
            errors['record_type'] = 'Choose a reported observation or change to record observed information; a plan is not a report.'
            issues.append('physical_plan_contains_report')
    review_due = bool(item['review_on'] and _date(item['review_on']) <= today)
    if review_due:
        issues.append('physical_review_due')
    if item['review_on'] and item['observed_on'] and _date(item['review_on']) < _date(item['observed_on']):
        errors['review_on'] = 'The review date cannot precede the reported observation.'
        issues.append('physical_review_before_observation')
    review = {
        'status': 'needs_input' if errors or not all(item[key] for key in ('title', 'setting_type', 'operating_scope', 'accountable_role')) else 'needs_review',
        'record_type': record_type,
        'footprint_state': item['footprint_state'],
        'setting_type': item['setting_type'],
        'scope_defined': bool(item['setting_type'] != 'unknown' and item['operating_scope']),
        'geographic_scope_declared': bool(item['geographic_scope']),
        'site_reference_declared': bool(item['site_reference']),
        'control_context_declared': item['control_context'] != 'unknown',
        'work_pattern_described': bool(item['work_pattern']),
        'access_considered': bool(item['access_and_inclusion']),
        'resources_considered': bool(item['resource_needs'] or item['energy_and_utilities'] or item['materials_and_waste']),
        'continuity_context_described': bool(item['physical_continuity']),
        'reported_observation': reported,
        'observation_on': item['observed_on'] or None,
        'review_on': item['review_on'] or None,
        'review_due': review_due,
        'source_review': source,
        'footprint_calculated': False,
        'emissions_calculated': False,
        'safety_verified': False,
        'environmental_compliance_determined': False,
        'site_address_collected': False,
    }
    return review, issues, errors, concepts


def _scaling_lifecycle_review(item, today, evidence):
    """Review a founder-chosen transition without stage classification or action."""
    issues, errors, concepts = [], {}, set()
    reported = item['record_type'] != 'plan'
    reported_states = {'reported_in_progress', 'reported_completed', 'reported_deferred', 'reported_cancelled'}
    if item['lifecycle_phase'] == 'unknown':
        issues.append('scaling_phase_unresolved')
    if item['transition_intent'] == 'unknown':
        issues.append('scaling_intent_unresolved')
    if not item['decision_triggers']:
        issues.append('scaling_decision_conditions_missing')
    if not item['horizon_and_sequence']:
        issues.append('scaling_sequence_missing')
    if not item['capacity_and_investment']:
        issues.append('scaling_capacity_context_missing')
    if not item['quality_and_impact_guardrails']:
        issues.append('scaling_guardrails_missing')
    if not item['review_on']:
        issues.append('scaling_review_date_missing')
    if item['transition_intent'] in {'wind_down', 'close_or_exit', 'transfer_or_succeed'} and not item['continuity_and_handover']:
        issues.append('scaling_continuity_context_missing')
    if item['lifecycle_phase'] != 'unknown':
        concepts.add('venture_organizational_lifecycle_context')
    if item['transition_intent'] == 'grow':
        concepts.update(('venture_growth_path_choice', 'venture_growth_strategy_choice'))
    if item['capacity_and_investment'] or item['operating_model_changes']:
        concepts.update(('venture_scalability_constraints', 'venture_operational_scalability_context'))
    if item['operating_model_changes']:
        concepts.add('venture_organizational_lifecycle_context')
    if item['transition_intent'] == 'pivot':
        concepts.add('venture_pivot_choice')
    if item['transition_intent'] in {'wind_down', 'close_or_exit'}:
        concepts.add('venture_exit_option')
    if item['transition_intent'] == 'transfer_or_succeed':
        concepts.update(('venture_exit_option', 'venture_succession_planning_context', 'venture_founder_succession_context'))
    if reported:
        if item['transition_state'] not in reported_states:
            errors['transition_state'] = 'Choose a reported transition state for this review or transition report.'
            issues.append('scaling_report_state_unresolved')
        for key, message in (
            ('observed_change', 'Describe the reported change, including whether it is underway, completed, deferred or cancelled.'),
            ('observed_on', 'Date the reported transition or review.'),
            ('finding_reason', 'Explain what this report supports and what remains uncertain.'),
        ):
            if not item[key]:
                errors[key] = message
        if item['finding'] == 'unknown':
            errors['finding'] = 'Choose what the report indicates, including mixed or uncertain findings.'
        source = _source_review(item, evidence)
        if not item['evidence_links'] or source['evidence_status'] != 'current':
            issues.append('scaling_report_needs_evidence')
        if item['observed_on'] and _date(item['observed_on']) > today:
            errors['observed_on'] = 'A reported transition or review cannot be dated in the future.'
            issues.append('scaling_report_future')
    else:
        source = _source_review(item, evidence)
        if item['transition_state'] in reported_states:
            errors['transition_state'] = 'Choose a planned state or use a reported transition/review record.'
            issues.append('scaling_plan_contains_report')
        if item['observed_change'] or item['observed_on'] or item['finding_reason'] or item['finding'] != 'unknown':
            errors['record_type'] = 'Choose a reported transition or review to record observed information; a plan is not a report.'
            issues.append('scaling_plan_contains_report')
    review_due = bool(item['review_on'] and _date(item['review_on']) <= today)
    if review_due:
        issues.append('scaling_review_due')
    if item['review_on'] and item['observed_on'] and _date(item['review_on']) < _date(item['observed_on']):
        errors['review_on'] = 'The review date cannot precede the reported transition or review.'
        issues.append('scaling_review_before_observation')
    review = {
        'status': 'needs_input' if errors or not all(item[key] for key in ('title', 'venture_scope', 'accountable_role')) else 'needs_review',
        'record_type': item['record_type'], 'lifecycle_phase': item['lifecycle_phase'],
        'transition_intent': item['transition_intent'], 'transition_state': item['transition_state'],
        'scope_defined': bool(item['venture_scope']), 'decision_conditions_described': bool(item['decision_triggers']),
        'sequence_described': bool(item['horizon_and_sequence']),
        'capacity_considered': bool(item['capacity_and_investment']),
        'operating_model_change_described': bool(item['operating_model_changes']),
        'guardrails_described': bool(item['quality_and_impact_guardrails']),
        'continuity_described': bool(item['continuity_and_handover']),
        'reported_transition': reported, 'observation_on': item['observed_on'] or None,
        'review_on': item['review_on'] or None, 'review_due': review_due, 'source_review': source,
        'growth_rate_calculated': False, 'lifecycle_stage_assigned': False,
        'transition_recommended': False, 'transition_executed': False,
        'exit_authorized': False, 'outcome_verified': False,
    }
    return review, issues, errors, concepts


def _legal_compliance_review(item, today, evidence):
    """Structure a human-owned obligation inventory without legal determinations."""
    issues, errors, concepts = [], {}, set()
    reported = item['record_type'] != 'plan'
    reported_states = {'reported_complete', 'changed', 'overdue_reported', 'disputed'}
    if item['requirement_area'] == 'unknown':
        issues.append('legal_area_unresolved')
    if item['declared_applicability'] in {'unknown', 'potentially_relevant', 'disputed_or_unclear'}:
        issues.append('legal_applicability_needs_human')
    if not item['jurisdiction_scope']:
        issues.append('legal_jurisdiction_missing')
    if not item['authority_or_source']:
        issues.append('legal_authority_reference_missing')
    if not item['obligation_or_question']:
        issues.append('legal_question_missing')
    if not item['accountable_role']:
        errors['accountable_role'] = 'Name the responsible role, not a legal conclusion.'
    if not item['review_on']:
        issues.append('legal_review_date_missing')
    if reported:
        if item['declared_state'] not in reported_states:
            errors['declared_state'] = 'Choose a reported status for an obligation or review report.'
            issues.append('legal_report_state_unresolved')
        for key, message in (
            ('observed_obligation_or_change', 'Describe the reported obligation, change or review.'),
            ('observed_on', 'Date the reported obligation, change or review.'),
            ('finding_reason', 'Explain what the report supports and what remains uncertain.'),
        ):
            if not item[key]:
                errors[key] = message
        if item['finding'] == 'unknown':
            errors['finding'] = 'Choose what this report indicates, including uncertain or mixed findings.'
        source = _source_review(item, evidence)
        if not item['evidence_links'] or source['evidence_status'] != 'current':
            issues.append('legal_report_needs_evidence')
        if item['observed_on'] and _date(item['observed_on']) > today:
            errors['observed_on'] = 'A reported obligation or change cannot be dated in the future.'
            issues.append('legal_report_future')
    else:
        source = _source_review(item, evidence)
        if item['declared_state'] in reported_states:
            errors['declared_state'] = 'Choose a planned state or use a reported obligation/review record.'
            issues.append('legal_plan_contains_report')
        if item['observed_obligation_or_change'] or item['observed_on'] or item['finding_reason'] or item['finding'] != 'unknown':
            errors['record_type'] = 'Choose a reported obligation or review to record observed information; a plan is not a report.'
            issues.append('legal_plan_contains_report')
    review_due = bool(item['review_on'] and _date(item['review_on']) <= today)
    if review_due:
        issues.append('legal_review_due')
    if item['review_on'] and item['observed_on'] and _date(item['review_on']) < _date(item['observed_on']):
        errors['review_on'] = 'The review date cannot precede the reported information.'
        issues.append('legal_review_before_observation')
    if item['requirement_area'] != 'unknown':
        concepts.add('venture_regulatory_context')
    if item['authority_or_source'] or item['obligation_or_question']:
        concepts.add('venture_legal_source_review_context')
    review = {
        'status': 'needs_input' if errors or not all(item[key] for key in ('title', 'jurisdiction_scope', 'obligation_or_question', 'accountable_role')) else 'needs_review',
        'record_type': item['record_type'], 'requirement_area': item['requirement_area'],
        'declared_applicability': item['declared_applicability'], 'declared_state': item['declared_state'],
        'venture_scope_defined': bool(item['venture_and_activity_scope']),
        'jurisdiction_scope_defined': bool(item['jurisdiction_scope']),
        'authority_or_source_recorded': bool(item['authority_or_source']),
        'obligation_question_recorded': bool(item['obligation_or_question']),
        'response_described': bool(item['planned_response']), 'accountable_role_defined': bool(item['accountable_role']),
        'due_on': item['due_on'] or None, 'reported_obligation': reported,
        'observation_on': item['observed_on'] or None, 'review_on': item['review_on'] or None,
        'review_due': review_due, 'source_review': source,
        'obligation_applicability_determined': False, 'compliance_verified': False,
        'filing_submitted': False, 'permit_authorized': False, 'legal_advice_provided': False,
    }
    return review, issues, errors, concepts


def _ethics_impact_review(item, today, evidence):
    """Keep impact questions and founder reports reviewable without certification."""
    issues, errors, concepts = [], {}, set()
    reported = item['record_type'] != 'plan'
    reported_states = {'reported_addressed', 'changed', 'unresolved', 'mixed'}
    if item['focus_area'] == 'unknown':
        issues.append('impact_focus_unresolved')
    if item['declared_relevance'] in {'unknown', 'potentially_relevant', 'disputed_or_unclear'}:
        issues.append('impact_relevance_needs_human')
    if not item['affected_groups']:
        issues.append('impact_affected_groups_missing')
    if not item['potential_or_observed_effect']:
        issues.append('impact_effect_missing')
    if not item['accountable_role']:
        errors['accountable_role'] = 'Name the responsible role.'
    if not item['review_on']:
        issues.append('impact_review_date_missing')
    if reported:
        if item['declared_state'] not in reported_states:
            errors['declared_state'] = 'Choose a reported state for an observation or review.'
            issues.append('impact_report_state_unresolved')
        for key, message in (
            ('observed_change', 'Describe the reported observation or change.'),
            ('observed_on', 'Date the reported information.'),
            ('finding_reason', 'Explain what is supported and what remains uncertain.'),
        ):
            if not item[key]:
                errors[key] = message
        if item['finding'] == 'unknown':
            errors['finding'] = 'Choose what the report indicates, including uncertain or mixed findings.'
        source = _source_review(item, evidence)
        if not item['evidence_links'] or source['evidence_status'] != 'current':
            issues.append('impact_report_needs_evidence')
        if item['observed_on'] and _date(item['observed_on']) > today:
            errors['observed_on'] = 'A reported impact observation cannot be dated in the future.'
            issues.append('impact_report_future')
    else:
        source = _source_review(item, evidence)
        if item['declared_state'] in reported_states:
            errors['declared_state'] = 'Choose a planned state or use a reported observation/review.'
            issues.append('impact_plan_contains_report')
        if item['observed_change'] or item['observed_on'] or item['finding_reason'] or item['finding'] != 'unknown':
            errors['record_type'] = 'A plan is not a report; choose a reported record for observations.'
            issues.append('impact_plan_contains_report')
    review_due = bool(item['review_on'] and _date(item['review_on']) <= today)
    if review_due:
        issues.append('impact_review_due')
    if item['review_on'] and item['observed_on'] and _date(item['review_on']) < _date(item['observed_on']):
        errors['review_on'] = 'The review date cannot precede reported information.'
        issues.append('impact_review_before_observation')
    concepts = {'responsible_business_conduct'}
    if item['focus_area'] == 'people_and_rights':
        concepts.add('business_human_rights')
    if item['focus_area'] == 'suppliers_and_partners':
        concepts.update(('responsible_sourcing', 'sustainable_supply_chain_due_diligence'))
    if item['input_and_perspectives']:
        concepts.add('meaningful_stakeholder_engagement')
    if item['intended_outcome'] or item['measure_and_baseline'] or item['observed_change']:
        concepts.add('impact_measurement_review')
    review = {
        'status': 'needs_input' if errors or not all(item[key] for key in ('title', 'affected_groups', 'potential_or_observed_effect', 'accountable_role')) else 'needs_review',
        'record_type': item['record_type'], 'focus_area': item['focus_area'],
        'declared_relevance': item['declared_relevance'], 'declared_state': item['declared_state'],
        'venture_scope_defined': bool(item['venture_activity_scope']), 'affected_groups_described': bool(item['affected_groups']),
        'effect_described': bool(item['potential_or_observed_effect']), 'input_described': bool(item['input_and_perspectives']),
        'response_described': bool(item['response_or_safeguard']), 'accountable_role_defined': bool(item['accountable_role']),
        'intended_outcome_described': bool(item['intended_outcome']), 'measure_described': bool(item['measure_and_baseline']),
        'reported_observation': reported, 'observation_on': item['observed_on'] or None,
        'review_on': item['review_on'] or None, 'review_due': review_due, 'source_review': source,
        'impact_calculated': False, 'positive_impact_verified': False, 'rights_assessed': False,
        'supplier_certified': False, 'consent_established': False,
    }
    return review, issues, errors, concepts


def _industry_specialist_review(item, today, evidence):
    """Route industry questions to current sources and responsible humans only."""
    issues, errors, concepts = [], {}, set()
    # Keep this trigger deliberately literal: only a founder-entered mention
    # of human rights selects the source-backed human-rights review concept.
    # Sector, activity, geography or legal applicability are never inferred.
    explicit_context = ' '.join(item.get(key, '') for key in (
        'industry_or_sector', 'activity_scope', 'specialist_question'))
    normalized_context = re.sub(r'[^a-z0-9]+', ' ', explicit_context.casefold()).strip()
    if re.search(r'\bhuman rights\b', normalized_context):
        concepts.add('business_human_rights')
    reported = item['record_type'] == 'reported_review'
    if not item['industry_or_sector']:
        issues.append('industry_sector_missing')
    if not item['geography_scope']:
        issues.append('industry_geography_missing')
    if not item['activity_scope']:
        issues.append('industry_activity_missing')
    if not item['specialist_question']:
        issues.append('industry_question_missing')
    if not item['reference_source']:
        issues.append('industry_source_missing')
    if not item['accountable_role']:
        errors['accountable_role'] = 'Name the accountable venture role.'
    if item['declared_state'] in {'unknown', 'potentially_relevant', 'disputed_or_unclear'}:
        issues.append('industry_human_review_needed')
    if item['declared_state'] == 'needs_specialist_review' and not item['specialist_role']:
        issues.append('industry_specialist_role_missing')
    if not item['review_on']:
        issues.append('industry_review_date_missing')
    if item['review_on'] and _date(item['review_on']) <= today:
        issues.append('industry_review_due')
    if reported:
        if item['declared_state'] not in {'routed_to_legal_or_risk', 'not_relevant_by_responsible_human'}:
            issues.append('industry_report_state_unresolved')
            errors['declared_state'] = 'A reported review needs a human-reported route or non-relevance decision.'
        for key, message in (
            ('specialist_role', 'Record the specialist role involved, not a personal assessment.'),
            ('reported_decision', 'Describe the reported specialist decision or routing.'),
            ('observed_on', 'Date the reported specialist review.'),
            ('finding_reason', 'Explain what the report supports and what remains unresolved.'),
        ):
            if not item[key]:
                errors[key] = message
        if item['finding'] == 'unknown':
            errors['finding'] = 'Choose what the reported review indicates.'
        source = _source_review(item, evidence)
        if not item['evidence_links'] or source['evidence_status'] != 'current':
            issues.append('industry_report_needs_evidence')
        if item['observed_on'] and _date(item['observed_on']) > today:
            errors['observed_on'] = 'A reported specialist review cannot be dated in the future.'
            issues.append('industry_report_future')
    elif any(item[key] for key in ('reported_decision', 'observed_on', 'finding_reason')) or item['finding'] != 'unknown':
        errors['record_type'] = 'A plan is not a specialist-review report; select the reported review record.'
        issues.append('industry_plan_contains_report')
    if item['review_on'] and item['observed_on'] and _date(item['review_on']) < _date(item['observed_on']):
        errors['review_on'] = 'The review date cannot precede the reported review.'
        issues.append('industry_review_before_observation')
    return {
        'status': 'needs_input' if errors or not all(item[key] for key in ('title', 'industry_or_sector', 'geography_scope', 'activity_scope', 'specialist_question', 'accountable_role')) else 'needs_review',
        'record_type': item['record_type'], 'declared_state': item['declared_state'],
        'industry_scope_defined': bool(item['industry_or_sector']), 'geography_scope_defined': bool(item['geography_scope']),
        'activity_scope_defined': bool(item['activity_scope']), 'specialist_question_defined': bool(item['specialist_question']),
        'source_recorded': bool(item['reference_source']), 'accountable_role_defined': bool(item['accountable_role']),
        'specialist_role_recorded': bool(item['specialist_role']), 'reported_review': reported,
        'observation_on': item['observed_on'] or None, 'review_on': item['review_on'] or None,
        'review_due': bool(item['review_on'] and _date(item['review_on']) <= today),
        'source_review': _source_review(item, evidence),
        'sector_requirements_determined': False, 'legal_compliance_verified': False,
        'safety_assessed': False, 'operation_authorized': False,
    }, issues, errors, concepts


def _organisation_people_review(item, today, evidence):
    """Review organization-level plans and reported observations only."""
    issues, errors, concepts, areas = [], {}, set(), {}
    reported_states = {'reported_in_place', 'needs_change', 'mixed'}
    for area, topics in ORGANISATION_PEOPLE_TOPICS.items():
        context = {key: item[key] for key in topics}
        state = item.get(area + '_state', 'unknown')
        date_field = 'reviewed_on' if area == 'review' else area + '_on'
        observation, observed_on = item[area + '_observation'], item[date_field]
        links = item[area + '_evidence_links']
        active = bool(any(context.values()) or observation or observed_on or links or state != 'unknown')
        if not active:
            continue
        if area == 'structure':
            concepts.add('organisation_structure')
        elif area == 'workforce_plan':
            concepts.add('strategic_workforce_planning')
        elif area == 'culture_and_care':
            concepts.update(('employee_engagement', 'psychological_safety'))
        elif area == 'review':
            concepts.update(('people_analytics', 'workforce_analytics'))
        if not item['organisation_scope'] or not item['accountable_role']:
            issues.append('organisation_people_' + area + '_scope_or_role_missing')
        if state == 'not_applicable' and not observation:
            errors[area + '_observation'] = 'Explain why this organization-level topic does not apply.'
            issues.append('organisation_people_' + area + '_not_applicable_needs_reason')
        reported = bool(observation or observed_on or state in reported_states)
        if reported:
            for key, value in ((area + '_observation', observation), (date_field, observed_on)):
                if not value:
                    errors[key] = 'Describe and date this organization-level report.'
            if not links:
                issues.append('organisation_people_' + area + '_needs_evidence')
            source = _source_review({'evidence_links': links}, evidence)
            if links and source['evidence_status'] != 'current':
                issues.append('organisation_people_' + area + '_needs_evidence')
            if observed_on and _date(observed_on) > today:
                errors[date_field] = 'A reported observation cannot be dated in the future.'
                issues.append('organisation_people_' + area + '_future')
            if state in reported_states:
                issues.append('organisation_people_' + area + '_' + state)
        areas[area] = {'status': 'needs_review' if reported or state not in {'unknown', 'planned'} else 'planned',
            'reported_state': state, 'observation_on': observed_on or None,
            'source_review': _source_review({'evidence_links': links}, evidence), 'individual_records_processed': False,
            'employment_classification_made': False, 'automated_people_decision_made': False}
    if areas and not item['review_on']:
        issues.append('organisation_people_review_date_missing')
    if item['review_on'] and _date(item['review_on']) <= today:
        issues.append('organisation_people_review_due')
    observed_dates = [row['observation_on'] for row in areas.values() if row['observation_on']]
    if item['review_on'] and observed_dates and _date(item['review_on']) < max(_date(value) for value in observed_dates):
        errors['review_on'] = 'The review date cannot precede an observation.'
        issues.append('organisation_people_review_before_observation')
    review = {'status': 'not_provided' if not areas else ('needs_input' if errors else 'needs_review'),
        'areas': areas, 'organisation_scope': item['organisation_scope'] or None,
        'accountable_role': item['accountable_role'] or None, 'review_on': item['review_on'] or None,
        'individual_records_processed': False, 'employment_classification_made': False,
        'automated_people_decision_made': False, 'quantitative_people_metrics_calculated': False}
    if errors:
        review['status'] = 'needs_input'
    return review, issues, errors, concepts


def _capabilities_assets_review(item, today, evidence):
    """Qualitative venture-level capability/resource plans, never valuation or purchase approval."""
    issues, errors, concepts, areas = [], {}, set(), {}
    reported_states = {'reported_in_place', 'needs_change', 'mixed'}
    concept_map = {
        'capability_direction': ('venture_capability', 'resource_based_view', 'distinctive_capability', 'dynamic_capability'),
        'resource_access': ('venture_resource', 'resource_based_view'),
        'assets_and_rights': ('resource_based_view',),
        'gaps_and_options': ('dynamic_capability',),
        'review': ('dynamic_capability',),
    }
    for area, topics in CAPABILITIES_ASSETS_TOPICS.items():
        details = {key: item[key] for key in topics}
        state = item.get(area + '_state', 'unknown')
        date_field = 'reviewed_on' if area == 'review' else area + '_on'
        observation, observed_on = item[area + '_observation'], item[date_field]
        links = item[area + '_evidence_links']
        active = bool(any(details.values()) or observation or observed_on or links or state != 'unknown')
        if not active:
            continue
        concepts.update(concept_map[area])
        if not item['venture_scope'] or not item['accountable_role']:
            issues.append('capabilities_assets_' + area + '_scope_or_role_missing')
        if state == 'not_applicable' and not observation:
            errors[area + '_observation'] = 'Explain why this venture-level area does not apply.'
            issues.append('capabilities_assets_' + area + '_not_applicable_needs_reason')
        reported = bool(observation or observed_on or state in reported_states)
        if reported:
            if not observation:
                errors[area + '_observation'] = 'Describe what is actually reported; keep plans separate.'
            if not observed_on:
                errors[date_field] = 'Date the reported observation.'
            if not links:
                issues.append('capabilities_assets_' + area + '_needs_evidence')
            source = _source_review({'evidence_links': links}, evidence)
            if links and source['evidence_status'] != 'current':
                issues.append('capabilities_assets_' + area + '_needs_evidence')
            if observed_on and _date(observed_on) > today:
                errors[date_field] = 'A reported observation cannot be dated in the future.'
                issues.append('capabilities_assets_' + area + '_future')
            if state in reported_states:
                issues.append('capabilities_assets_' + area + '_' + state)
        areas[area] = {'status': 'needs_review' if reported or state not in {'unknown', 'planned'} else 'planned',
            'reported_state': state, 'observation_on': observed_on or None,
            'source_review': _source_review({'evidence_links': links}, evidence),
            'asset_valuation_made': False, 'legal_ownership_determined': False,
            'procurement_or_access_action_taken': False}
    if areas and not item['review_on']:
        issues.append('capabilities_assets_review_date_missing')
    if item['review_on'] and _date(item['review_on']) <= today:
        issues.append('capabilities_assets_review_due')
    observed_dates = [row['observation_on'] for row in areas.values() if row['observation_on']]
    if item['review_on'] and observed_dates and _date(item['review_on']) < max(_date(value) for value in observed_dates):
        errors['review_on'] = 'The review date cannot precede a reported observation.'
        issues.append('capabilities_assets_review_before_observation')
    review = {'status': 'not_provided' if not areas else ('needs_input' if errors else 'needs_review'),
        'areas': areas, 'venture_scope': item['venture_scope'] or None,
        'accountable_role': item['accountable_role'] or None, 'review_on': item['review_on'] or None,
        'asset_valuation_made': False, 'legal_ownership_determined': False,
        'procurement_or_access_action_taken': False, 'quantitative_readiness_score_calculated': False}
    if errors:
        review['status'] = 'needs_input'
    return review, issues, errors, concepts


def _technology_architecture_review(item, today, evidence):
    """Review declared system plans and dated reports, not technical compliance."""
    issues, errors, concepts, areas = [], {}, set(), {}
    reported_states = {'reported_in_place', 'needs_change', 'mixed'}
    concept_map = {
        'purpose_and_scope': ('venture_it_governance',),
        'design_and_dependencies': ('venture_it_governance', 'venture_technical_debt'),
        'data_and_integration': ('venture_systems_integration',),
        'delivery_and_operation': ('venture_it_governance',),
        'review_and_connections': ('venture_it_governance', 'venture_technical_debt'),
    }
    for area, topics in TECHNOLOGY_ARCHITECTURE_TOPICS.items():
        details = {key: item[key] for key in topics}
        state = item.get(area + '_state', 'unknown')
        date_field = 'reviewed_on' if area == 'review_and_connections' else area + '_on'
        observation, observed_on = item[area + '_observation'], item[date_field]
        links = item[area + '_evidence_links']
        active = bool(any(details.values()) or observation or observed_on or links or state != 'unknown')
        if not active:
            continue
        concepts.update(concept_map[area])
        if not item['venture_scope'] or not item['accountable_role']:
            issues.append('technology_architecture_' + area + '_scope_or_role_missing')
        if state == 'not_applicable' and not observation:
            errors[area + '_observation'] = 'Explain why this technology-planning area does not apply.'
            issues.append('technology_architecture_' + area + '_not_applicable_needs_reason')
        reported = bool(observation or observed_on or state in reported_states)
        if reported:
            if not observation:
                errors[area + '_observation'] = 'Describe the reported condition separately from the plan.'
            if not observed_on:
                errors[date_field] = 'Date the reported observation.'
            if not links:
                issues.append('technology_architecture_' + area + '_needs_evidence')
            source = _source_review({'evidence_links': links}, evidence)
            if links and source['evidence_status'] != 'current':
                issues.append('technology_architecture_' + area + '_needs_evidence')
            if observed_on and _date(observed_on) > today:
                errors[date_field] = 'A reported observation cannot be dated in the future.'
                issues.append('technology_architecture_' + area + '_future')
            if state in reported_states:
                issues.append('technology_architecture_' + area + '_' + state)
        areas[area] = {'status': 'needs_review' if reported or state not in {'unknown', 'planned'} else 'planned',
            'reported_state': state, 'observation_on': observed_on or None,
            'source_review': _source_review({'evidence_links': links}, evidence),
            'architecture_approved': False, 'security_or_privacy_certified': False,
            'supplier_access_or_configuration_changed': False}
    if areas and not item['review_on']:
        issues.append('technology_architecture_review_date_missing')
    if item['review_on'] and _date(item['review_on']) <= today:
        issues.append('technology_architecture_review_due')
    observed_dates = [row['observation_on'] for row in areas.values() if row['observation_on']]
    if item['review_on'] and observed_dates and _date(item['review_on']) < max(_date(value) for value in observed_dates):
        errors['review_on'] = 'The review date cannot precede a reported observation.'
        issues.append('technology_architecture_review_before_observation')
    review = {'status': 'not_provided' if not areas else ('needs_input' if errors else 'needs_review'),
        'areas': areas, 'venture_scope': item['venture_scope'] or None,
        'accountable_role': item['accountable_role'] or None, 'review_on': item['review_on'] or None,
        'architecture_approved': False, 'security_or_privacy_certified': False,
        'supplier_access_or_configuration_changed': False, 'technical_readiness_score_calculated': False}
    if errors:
        review['status'] = 'needs_input'
    return review, issues, errors, concepts


def _data_knowledge_review(item, today, evidence):
    """Review data plans and founder reports; inspect no dataset or person records."""
    issues, errors, concepts, areas = [], {}, set(), {}
    reported_states = {'reported_in_place', 'needs_change', 'mixed'}
    concept_map = {
        'purpose_and_boundaries': ('venture_data_architecture',),
        'ownership_and_stewardship': ('venture_data_governance', 'venture_data_ownership', 'venture_data_stewardship'),
        'meaning_and_structure': ('venture_data_architecture', 'venture_data_metadata'),
        'quality_and_traceability': ('venture_data_quality', 'venture_data_lineage'),
        'lifecycle_and_review': ('venture_data_governance', 'venture_data_ownership'),
    }
    for area, topics in DATA_KNOWLEDGE_TOPICS.items():
        details = {key: item[key] for key in topics}
        state = item.get(area + '_state', 'unknown')
        date_field = 'reviewed_on' if area == 'lifecycle_and_review' else area + '_on'
        observation, observed_on = item[area + '_observation'], item[date_field]
        links = item[area + '_evidence_links']
        active = bool(any(details.values()) or observation or observed_on or links or state != 'unknown')
        if not active:
            continue
        concepts.update(concept_map[area])
        if not item['venture_scope'] or not item['accountable_role']:
            issues.append('data_knowledge_' + area + '_scope_or_role_missing')
        if state == 'not_applicable' and not observation:
            errors[area + '_observation'] = 'Explain why this data-planning area does not apply.'
            issues.append('data_knowledge_' + area + '_not_applicable_needs_reason')
        reported = bool(observation or observed_on or state in reported_states)
        if reported:
            if not observation:
                errors[area + '_observation'] = 'Describe the reported condition separately from the plan.'
            if not observed_on:
                errors[date_field] = 'Date the reported observation.'
            if not links:
                issues.append('data_knowledge_' + area + '_needs_evidence')
            source = _source_review({'evidence_links': links}, evidence)
            if links and source['evidence_status'] != 'current':
                issues.append('data_knowledge_' + area + '_needs_evidence')
            if observed_on and _date(observed_on) > today:
                errors[date_field] = 'A reported observation cannot be dated in the future.'
                issues.append('data_knowledge_' + area + '_future')
            if state in reported_states:
                issues.append('data_knowledge_' + area + '_' + state)
        areas[area] = {'status': 'needs_review' if reported or state not in {'unknown', 'planned'} else 'planned',
            'reported_state': state, 'observation_on': observed_on or None,
            'source_review': _source_review({'evidence_links': links}, evidence),
            'dataset_or_personal_data_inspected': False, 'privacy_or_security_compliance_certified': False,
            'data_quality_score_calculated': False, 'access_or_retention_action_executed': False}
    if areas and not item['review_on']:
        issues.append('data_knowledge_review_date_missing')
    if item['review_on'] and _date(item['review_on']) <= today:
        issues.append('data_knowledge_review_due')
    observed_dates = [row['observation_on'] for row in areas.values() if row['observation_on']]
    if item['review_on'] and observed_dates and _date(item['review_on']) < max(_date(value) for value in observed_dates):
        errors['review_on'] = 'The review date cannot precede a reported observation.'
        issues.append('data_knowledge_review_before_observation')
    review = {'status': 'not_provided' if not areas else ('needs_input' if errors else 'needs_review'),
        'areas': areas, 'venture_scope': item['venture_scope'] or None,
        'accountable_role': item['accountable_role'] or None, 'review_on': item['review_on'] or None,
        'dataset_or_personal_data_inspected': False, 'privacy_or_security_compliance_certified': False,
        'data_quality_score_calculated': False, 'access_or_retention_action_executed': False}
    if errors:
        review['status'] = 'needs_input'
    return review, issues, errors, concepts


def _ip_innovation_review(item, today, evidence):
    """Review venture-level plans and reports without legal status findings."""
    issues, errors, concepts, areas = [], {}, set(), {}
    reported_states = {'reported_in_place', 'needs_change', 'mixed'}
    concept_map = {
        'innovation_direction': ('venture_innovation_strategy',),
        'knowledge_and_rights': ('venture_ip_strategy', 'venture_ip_trade_secret_context'),
        'development_and_collaboration': ('venture_ip_strategy', 'venture_ip_licensing_context'),
        'protection_and_exposure': ('venture_ip_strategy', 'venture_ip_patent_context'),
        'commercialisation_and_review': ('venture_innovation_strategy', 'venture_ip_licensing_context'),
    }
    for area, topics in IP_INNOVATION_TOPICS.items():
        details = {key: item[key] for key in topics}
        state = item.get(area + '_state', 'unknown')
        date_field = 'reviewed_on' if area == 'commercialisation_and_review' else area + '_on'
        observation, observed_on = item[area + '_observation'], item[date_field]
        links = item[area + '_evidence_links']
        active = bool(any(details.values()) or observation or observed_on or links or state != 'unknown')
        if not active:
            continue
        concepts.update(concept_map[area])
        if not item['venture_scope'] or not item['accountable_role']:
            issues.append('ip_innovation_' + area + '_scope_or_role_missing')
        if state == 'not_applicable' and not observation:
            errors[area + '_observation'] = 'Explain why this planning area does not apply.'
            issues.append('ip_innovation_' + area + '_not_applicable_needs_reason')
        reported = bool(observation or observed_on or state in reported_states)
        if reported:
            if not observation:
                errors[area + '_observation'] = 'Describe the reported condition separately from the plan.'
            if not observed_on:
                errors[date_field] = 'Date the reported observation.'
            if not links:
                issues.append('ip_innovation_' + area + '_needs_evidence')
            source = _source_review({'evidence_links': links}, evidence)
            if links and source['evidence_status'] != 'current':
                issues.append('ip_innovation_' + area + '_needs_evidence')
            if observed_on and _date(observed_on) > today:
                errors[date_field] = 'A reported observation cannot be dated in the future.'
                issues.append('ip_innovation_' + area + '_future')
            if state in reported_states:
                issues.append('ip_innovation_' + area + '_' + state)
        areas[area] = {'status': 'needs_review' if reported or state not in {'unknown', 'planned'} else 'planned',
            'reported_state': state, 'observation_on': observed_on or None,
            'source_review': _source_review({'evidence_links': links}, evidence),
            'ownership_or_rights_determined': False, 'patentability_or_clearance_assessed': False,
            'legal_advice_provided': False, 'filing_or_commercial_action_executed': False}
    if areas and not item['review_on']:
        issues.append('ip_innovation_review_date_missing')
    if item['review_on'] and _date(item['review_on']) <= today:
        issues.append('ip_innovation_review_due')
    observed_dates = [row['observation_on'] for row in areas.values() if row['observation_on']]
    if item['review_on'] and observed_dates and _date(item['review_on']) < max(_date(value) for value in observed_dates):
        errors['review_on'] = 'The review date cannot precede a reported observation.'
        issues.append('ip_innovation_review_before_observation')
    review = {'status': 'not_provided' if not areas else ('needs_input' if errors else 'needs_review'),
        'areas': areas, 'venture_scope': item['venture_scope'] or None,
        'accountable_role': item['accountable_role'] or None, 'review_on': item['review_on'] or None,
        'ownership_or_rights_determined': False, 'patentability_or_clearance_assessed': False,
        'legal_advice_provided': False, 'filing_or_commercial_action_executed': False}
    if errors:
        review['status'] = 'needs_input'
    return review, issues, errors, concepts


def _stakeholder_review(item, today, evidence):
    """Review group-level intent and reported input without asserting legitimacy."""
    issues, errors, concepts, areas = [], {}, set(), {}
    observed_dates = []
    for area, topics in STAKEHOLDER_TOPICS.items():
        date_field = ('engagement_on' if area == 'reported_engagement' else
                      'follow_up_on' if area == 'follow_up_and_review' else area + '_on')
        state = item.get(area + '_state', 'unknown')
        observation = item.get(area + '_observation', '')
        links = item.get(area + '_evidence_links', [])
        active = bool(any(item.get(key) for key in topics) or observation or item.get(date_field) or links or state != 'unknown')
        if not active:
            continue
        if area == 'group_and_effect':
            concepts.update(('business_human_rights', 'responsible_business_conduct'))
        if area == 'reported_engagement' and state == 'reported':
            concepts.add('meaningful_stakeholder_engagement')
        if state == 'not_applicable' and not observation:
            errors[area + '_observation'] = 'Explain why this area does not apply.'
            issues.append('stakeholders_' + area + '_not_applicable_needs_reason')
        reported = bool(observation or item.get(date_field) or links or state == 'reported')
        source = _source_review({'evidence_links': links}, evidence)
        if reported:
            if not observation:
                errors[area + '_observation'] = 'Describe the reported observation separately from the plan.'
            if not item.get(date_field):
                errors[date_field] = 'Date the reported observation.'
            if not links or source['evidence_status'] != 'current':
                issues.append('stakeholders_' + area + '_needs_evidence')
            if item.get(date_field):
                observed_dates.append(item[date_field])
                if _date(item[date_field]) > today:
                    errors[date_field] = 'A reported observation cannot be dated in the future.'
                    issues.append('stakeholders_' + area + '_future')
        areas[area] = {'status': 'needs_review' if reported or state not in {'unknown', 'planned'} else 'planned',
            'reported_state': state, 'observation_on': item.get(date_field) or None,
            'source_review': source}

    engagement_state = item.get('engagement_state', 'unknown')
    engagement_reported = engagement_state == 'reported' or bool(item.get('reported_input') or item.get('engagement_on'))
    engagement_links = item.get('reported_engagement_evidence_links', [])
    engagement_source = _source_review({'evidence_links': engagement_links}, evidence)
    if engagement_reported:
        concepts.add('meaningful_stakeholder_engagement')
        for field, message in (
            ('engagement_method', 'Describe how input was invited or received.'),
            ('reported_input', 'Summarize the input at group level; avoid identifying individuals.'),
            ('engagement_on', 'Date the reported input.'),
        ):
            if not item.get(field):
                errors[field] = message
        if not engagement_links or engagement_source['evidence_status'] != 'current':
            issues.append('stakeholders_engagement_needs_evidence')
        if item.get('engagement_on'):
            observed_dates.append(item['engagement_on'])
            if _date(item['engagement_on']) > today:
                errors['engagement_on'] = 'Reported input cannot be dated in the future.'
                issues.append('stakeholders_engagement_future')
        if not item.get('limitations_and_absence'):
            issues.append('stakeholders_engagement_limits_missing')
    elif engagement_state in {'planned', 'in_progress'}:
        issues.append('stakeholders_engagement_not_reported')

    follow_up_reported = bool(item.get('follow_up_observation') or item.get('follow_up_on'))
    follow_up_source = _source_review({'evidence_links': item.get('follow_up_and_review_evidence_links', [])}, evidence)
    if follow_up_reported:
        if not item.get('follow_up_observation'):
            errors['follow_up_observation'] = 'Describe the reported follow-up separately from the plan.'
        if not item.get('follow_up_on'):
            errors['follow_up_on'] = 'Date the reported follow-up.'
        if not item.get('follow_up_and_review_evidence_links') or follow_up_source['evidence_status'] != 'current':
            issues.append('stakeholders_follow_up_needs_evidence')
        if item.get('follow_up_on'):
            observed_dates.append(item['follow_up_on'])
            if _date(item['follow_up_on']) > today:
                errors['follow_up_on'] = 'A reported follow-up cannot be dated in the future.'
                issues.append('stakeholders_follow_up_future')
    elif item.get('follow_up_action') and not item.get('accountable_role'):
        errors['accountable_role'] = 'Assign a role to the planned follow-up.'

    for date_field in ('follow_up_due_on',):
        if item.get(date_field) and _date(item[date_field]) < today:
            issues.append('stakeholders_follow_up_due')
    review_on = item.get('review_on')
    if areas or engagement_reported or item.get('follow_up_action'):
        if not review_on:
            issues.append('stakeholders_review_date_missing')
        elif _date(review_on) <= today:
            issues.append('stakeholders_review_due')
        if review_on and observed_dates and _date(review_on) < max(_date(value) for value in observed_dates):
            errors['review_on'] = 'The review date cannot precede reported input or observations.'
            issues.append('stakeholders_review_before_observation')

    review = {'status': 'not_provided' if not areas and not engagement_reported and not item.get('follow_up_action') else ('needs_input' if errors else 'needs_review'),
        'areas': areas, 'engagement_state': engagement_state,
        'engagement_source_review': engagement_source, 'follow_up_source_review': follow_up_source,
        'engagement_independently_verified': False, 'consent_established': False,
        'representativeness_established': False, 'support_or_legitimacy_established': False}
    if errors:
        review['status'] = 'needs_input'
    return review, issues, errors, concepts


def _external_relationship_review(item, today, evidence):
    """Connect a reported relationship design to evidence without implying a contract or outcome."""
    issues, errors, concepts, areas = [], {}, set(), {}
    observed_dates = []
    for area, topics in EXTERNAL_RELATIONSHIP_TOPICS.items():
        date_field = 'reviewed_on' if area == 'review_and_transition' else area + '_on'
        state = item.get(area + '_state', 'unknown')
        observation = item.get(area + '_observation', '')
        links = item.get(area + '_evidence_links', [])
        active = bool(any(item.get(key) for key in topics) or observation or item.get(date_field)
                      or links or state != 'unknown')
        if not active:
            continue
        if area in {'contributions_and_governance', 'arrangements_and_boundaries'}:
            concepts.add('venture_relational_view')
        if area == 'dependence_and_responsible_conduct' and item.get('possible_adverse_impacts'):
            concepts.add('responsible_business_conduct')
        if state == 'not_applicable' and not observation:
            errors[area + '_observation'] = 'Explain why this relationship area does not apply.'
            issues.append('external_relationships_' + area + '_not_applicable_needs_reason')
        reported = bool(observation or item.get(date_field) or links or state in {'reported', 'disputed'})
        source = _source_review({'evidence_links': links}, evidence)
        if reported:
            if not observation:
                errors[area + '_observation'] = 'Describe the reported observation separately from the plan.'
            if not item.get(date_field):
                errors[date_field] = 'Date the reported observation.'
            if not links or source['evidence_status'] != 'current':
                issues.append('external_relationships_' + area + '_needs_evidence')
            if item.get(date_field):
                observed_dates.append(item[date_field])
                if _date(item[date_field]) > today:
                    errors[date_field] = 'A reported relationship observation cannot be dated in the future.'
                    issues.append('external_relationships_' + area + '_future')
        areas[area] = {'status': 'needs_review' if reported or state not in {'unknown', 'planned'} else 'planned',
            'reported_state': state, 'observation_on': item.get(date_field) or None, 'source_review': source}

    # Activate this private framework only from the founder's explicit,
    # dedicated no-agreement alternative, never generic dependency text.
    no_agreement_alternative = item.get('alternative_if_no_agreement', '').strip()
    if no_agreement_alternative:
        concepts.add('negotiation_batna')
    elif item.get('relationship_state') in {'proposed', 'selected'} and item.get('agreement_status') == 'planned':
        issues.append('external_relationships_no_agreement_alternative_needs_review')

    lifecycle = item.get('relationship_state', 'unknown')
    lifecycle_reported = lifecycle in {'active_reported', 'paused_reported', 'ended_reported'}
    lifecycle_source = _source_review({'evidence_links': item.get('evidence_links', [])}, evidence)
    if lifecycle_reported:
        if not item.get('finding_reason'):
            errors['finding_reason'] = 'Describe the reported relationship status and its limits.'
        if not item.get('observed_on'):
            errors['observed_on'] = 'Date the reported relationship status.'
        if not item.get('evidence_links') or lifecycle_source['evidence_status'] != 'current':
            issues.append('external_relationships_lifecycle_needs_evidence')
        if item.get('observed_on'):
            observed_dates.append(item['observed_on'])
            if _date(item['observed_on']) > today:
                errors['observed_on'] = 'A reported relationship status cannot be dated in the future.'
                issues.append('external_relationships_lifecycle_future')
    if lifecycle == 'ended_reported' and not item.get('ended_on'):
        errors['ended_on'] = 'Date the reported relationship end.'

    agreement_state = item.get('agreement_status', 'unknown')
    agreement_reported = agreement_state in {'reported_in_effect', 'reported_changed', 'reported_ended'}
    agreement_links = item.get('arrangements_and_boundaries_evidence_links', [])
    agreement_source = _source_review({'evidence_links': agreement_links}, evidence)
    if agreement_reported:
        if not item.get('agreement_observation'):
            errors['agreement_observation'] = 'Summarize the reported arrangement and its limits; do not paste contract text.'
        if not item.get('agreement_on'):
            errors['agreement_on'] = 'Date the reported arrangement observation.'
        if not agreement_links or agreement_source['evidence_status'] != 'current':
            issues.append('external_relationships_agreement_needs_evidence')
        if item.get('agreement_on'):
            observed_dates.append(item['agreement_on'])
            if _date(item['agreement_on']) > today:
                errors['agreement_on'] = 'A reported arrangement cannot be dated in the future.'
                issues.append('external_relationships_agreement_future')
    if agreement_state == 'reported_ended' and item.get('agreement_until') and item.get('agreement_on') and _date(item['agreement_until']) < _date(item['agreement_on']):
        errors['agreement_until'] = 'The reported end date cannot precede the arrangement observation.'

    follow_up = item.get('follow_up_action', '')
    if follow_up and not item.get('accountable_role'):
        errors['accountable_role'] = 'Assign a role to the planned relationship follow-up.'
    if item.get('follow_up_due_on') and _date(item['follow_up_due_on']) < today:
        issues.append('external_relationships_follow_up_due')
    review_on = item.get('review_on')
    has_activity = bool(areas or lifecycle_reported or agreement_reported or follow_up)
    if has_activity and not review_on:
        issues.append('external_relationships_review_date_missing')
    if review_on and _date(review_on) <= today:
        issues.append('external_relationships_review_due')
    if review_on and observed_dates and _date(review_on) < max(_date(value) for value in observed_dates):
        errors['review_on'] = 'The review date cannot precede a reported relationship observation.'
        issues.append('external_relationships_review_before_observation')

    review = {'status': 'not_provided' if not has_activity else ('needs_input' if errors else 'needs_review'),
        'relationship_state': lifecycle, 'agreement_status': agreement_state, 'areas': areas,
        'no_agreement_alternative_reported': bool(no_agreement_alternative),
        'no_agreement_alternative_feasibility_assessed': False,
        'lifecycle_source_review': lifecycle_source, 'agreement_source_review': agreement_source,
        'review_on': review_on or None, 'relationship_independently_verified': False,
        'legal_effect_or_validity_determined': False, 'partner_suitability_assessed': False,
        'mutual_benefit_or_advantage_established': False, 'contact_or_agreement_executed': False}
    if errors:
        review['status'] = 'needs_input'
    return review, issues, errors, concepts


def _governance_decision_review(item, today, evidence):
    """Review role-based governance reports without determining authority or compliance."""
    issues, errors, concepts, areas = [], {}, set(), {}
    observed_dates = []
    concept_map = {
        'scope_and_principles': ('venture_governance_design', 'venture_startup_governance'),
        'authority_and_decisions': ('venture_governance_design', 'venture_decision_rights'),
        'oversight_and_accountability': ('venture_governance_design',),
        'decision_record': ('venture_decision_rights', 'venture_governance_design'),
        'implementation_observation': ('venture_decision_rights',),
        'review_and_learning': ('venture_governance_design', 'venture_startup_governance'),
    }
    for area, topics in GOVERNANCE_TOPICS.items():
        date_field = _governance_date_key(area)
        state = item.get(area + '_state', 'unknown')
        observation_field = _governance_observation_key(area)
        observation = item.get(observation_field, '')
        links = item.get(area + '_evidence_links', [])
        active = bool(any(item.get(key) for key in topics) or observation or item.get(date_field)
                      or links or state != 'unknown')
        if not active:
            continue
        concepts.update(concept_map[area])
        if state == 'not_applicable' and not observation:
            errors[observation_field] = 'Explain why this governance area does not apply.'
            issues.append('governance_decisions_' + area + '_not_applicable_needs_reason')
        reported = bool(observation or item.get(date_field) or links or state in {'reported', 'disputed'})
        source = _source_review({'evidence_links': links}, evidence)
        if reported:
            if not observation:
                errors[observation_field] = 'Describe the reported governance condition separately from the plan.'
            if not item.get(date_field):
                errors[date_field] = 'Date the reported governance observation.'
            if not links or source['evidence_status'] != 'current':
                issues.append('governance_decisions_' + area + '_needs_evidence')
            if item.get(date_field):
                observed_dates.append(item[date_field])
                if _date(item[date_field]) > today:
                    errors[date_field] = 'A reported governance observation cannot be dated in the future.'
                    issues.append('governance_decisions_' + area + '_future')
        areas[area] = {'status': 'needs_review' if reported or state not in {'unknown', 'planned'} else 'planned',
            'reported_state': state, 'observation_on': item.get(date_field) or None, 'source_review': source}

    status = item.get('decision_status', 'unknown')
    reported_statuses = {'made_reported', 'implemented_reported', 'deferred_reported', 'withdrawn_reported', 'superseded_reported'}
    decision_source = _source_review({'evidence_links': item.get('decision_record_evidence_links', [])}, evidence)
    if status in reported_statuses:
        if not item.get('decision_question') or not item.get('decision_rationale') or not item.get('authorized_role'):
            errors['decision_record_observation'] = 'Record the question, role and rationale for the reported decision.'
        if not item.get('decision_record'):
            errors['decision_record'] = 'Describe the recorded decision and its limits.'
        if not item.get('decision_on'):
            errors['decision_on'] = 'Date the reported decision.'
        if not item.get('decision_record_evidence_links') or decision_source['evidence_status'] != 'current':
            issues.append('governance_decisions_decision_record_needs_evidence')
        if item.get('decision_on'):
            observed_dates.append(item['decision_on'])
            if _date(item['decision_on']) > today:
                errors['decision_on'] = 'A reported decision cannot be dated in the future.'
                issues.append('governance_decisions_decision_future')
    implementation_source = _source_review({'evidence_links': item.get('implementation_observation_evidence_links', [])}, evidence)
    implementation_reported = bool(item.get('implementation_observation') or item.get('implementation_observation_on')
        or item.get('implementation_observation_evidence_links') or item.get('implementation_observation_state') in {'reported', 'disputed'})
    if implementation_reported:
        if not item.get('implementation_observation'):
            errors['implementation_observation'] = 'Describe what was observed about implementation.'
        if not item.get('implementation_observation_on'):
            errors['implementation_observation_on'] = 'Date the implementation observation.'
        if not item.get('implementation_observation_evidence_links') or implementation_source['evidence_status'] != 'current':
            issues.append('governance_decisions_implementation_observation_needs_evidence')
        if item.get('decision_status') != 'implemented_reported':
            issues.append('governance_decisions_implementation_without_reported_decision')
        if item.get('implementation_observation_on'):
            observed_dates.append(item['implementation_observation_on'])
            if _date(item['implementation_observation_on']) > today:
                errors['implementation_observation_on'] = 'A reported implementation observation cannot be dated in the future.'
                issues.append('governance_decisions_implementation_future')

    if status == 'implemented_reported' and not implementation_reported:
        issues.append('governance_decisions_implementation_observation_missing')
    if status in reported_statuses and not item.get('review_on'):
        issues.append('governance_decisions_review_date_missing')
    if item.get('follow_up_action') and not item.get('governance_review_owner'):
        errors['governance_review_owner'] = 'Assign a role to the planned governance follow-up.'
    review_on = item.get('review_on')
    follow_up_due_on = item.get('follow_up_due_on')
    if follow_up_due_on and _date(follow_up_due_on) <= today:
        issues.append('governance_decisions_follow_up_due')
    if review_on and _date(review_on) <= today:
        issues.append('governance_decisions_review_due')
    if review_on and observed_dates and _date(review_on) < max(_date(value) for value in observed_dates):
        errors['review_on'] = 'The review date cannot precede a reported governance observation.'
        issues.append('governance_decisions_review_before_observation')

    has_activity = bool(areas or status != 'unknown' or implementation_reported)
    review = {'status': 'not_provided' if not has_activity else ('needs_input' if errors else 'needs_review'),
        'decision_status': status, 'areas': areas, 'decision_source_review': decision_source,
        'implementation_source_review': implementation_source, 'review_on': review_on or None,
        'legal_authority_established': False, 'compliance_determined': False,
        'governance_effectiveness_verified': False, 'decision_execution_verified': False}
    if errors:
        review['status'] = 'needs_input'
    return review, issues, errors, concepts


def _planning_change_review(item, today, evidence):
    """Connect initiative intent, reports and benefit observations without execution claims."""
    issues, errors, concepts, areas = [], {}, set(), {}
    concept_map = {
        'purpose_and_benefit': ('venture_initiative', 'venture_benefits_realization'),
        'scope_and_output': ('venture_project_charter', 'milestone'),
        'dependencies_and_capacity': ('venture_project_portfolio', 'venture_project_governance'),
        'adoption_and_change': ('venture_change_management', 'venture_change_readiness', 'venture_stakeholder_adoption'),
        'review_and_benefit_follow_up': ('venture_benefits_realization', 'venture_project_governance'),
    }
    reported_states = {'reported_in_place', 'needs_change', 'mixed'}
    decision_context_review = None
    observed_dates = []
    for area, topics in PLANNING_CHANGE_TOPICS.items():
        date_field = 'reviewed_on' if area == 'review_and_benefit_follow_up' else area + '_on'
        state = item.get(area + '_state', 'unknown')
        observation = item.get(area + '_observation', '')
        links = item.get(area + '_evidence_links', [])
        active = bool(any(item.get(key) for key in topics) or observation or item.get(date_field) or links or state != 'unknown')
        if not active:
            continue
        concepts.update(concept_map[area])
        if area == 'dependencies_and_capacity':
            # Use bounded-decision context only to check whether the founder's
            # existing priority and capacity prompts have enough context. This
            # is not a person-level diagnosis or a ranking of initiatives.
            concepts.add('behavioral_economics_bounded_rationality')
            priority_recorded = bool(item.get('priority_rationale'))
            capacity_recorded = bool(item.get('capacity_assumptions'))
            decision_context_review = {
                'priority_rationale_recorded': priority_recorded,
                'capacity_assumptions_recorded': capacity_recorded,
                'work_ranked_or_allocated': False,
            }
            if not priority_recorded or not capacity_recorded:
                issues.append('planning_change_priority_context_incomplete')
        if not item.get('venture_scope') or not item.get('accountable_role'):
            issues.append('planning_change_' + area + '_scope_or_role_missing')
        if state == 'not_applicable' and not observation:
            errors[area + '_observation'] = 'Explain why this initiative-planning area does not apply.'
            issues.append('planning_change_' + area + '_not_applicable_needs_reason')
        reported = bool(observation or item.get(date_field) or state in reported_states)
        source = _source_review({'evidence_links': links}, evidence)
        if reported:
            if not observation:
                errors[area + '_observation'] = 'Describe the reported condition separately from the plan.'
            if not item.get(date_field):
                errors[date_field] = 'Date the reported observation.'
            if not links or source['evidence_status'] != 'current':
                issues.append('planning_change_' + area + '_needs_evidence')
            if item.get(date_field):
                observed_dates.append(item[date_field])
                if _date(item[date_field]) > today:
                    errors[date_field] = 'A reported observation cannot be dated in the future.'
                    issues.append('planning_change_' + area + '_future')
            if state in reported_states:
                issues.append('planning_change_' + area + '_' + state)
        areas[area] = {'status': 'needs_review' if reported or state not in {'unknown', 'planned'} else 'planned',
            'reported_state': state, 'observation_on': item.get(date_field) or None,
            'source_review': source}

    initiative_state = item.get('initiative_state', 'unknown')
    lifecycle_reported = initiative_state not in {'unknown', 'proposed'}
    lifecycle_source = _source_review({'evidence_links': item.get('evidence_links', [])}, evidence)
    if lifecycle_reported:
        if not item.get('finding_reason'):
            errors['finding_reason'] = 'Describe the reported initiative status and its limits.'
        if not item.get('observed_on'):
            errors['observed_on'] = 'Date the reported initiative status.'
        if not item.get('evidence_links') or lifecycle_source['evidence_status'] != 'current':
            issues.append('planning_change_status_needs_evidence')
        if item.get('observed_on'):
            observed_dates.append(item['observed_on'])
            if _date(item['observed_on']) > today:
                errors['observed_on'] = 'A reported initiative status cannot be dated in the future.'
                issues.append('planning_change_status_future')
    closure_required = initiative_state in {'handed_off', 'closed'}
    if closure_required:
        if not item.get('benefit_owner_after_handoff'):
            errors['benefit_owner_after_handoff'] = 'Name the accountable role for benefit follow-up after hand-off or closure.'
            issues.append('planning_change_benefit_owner_missing')
        if not item.get('closure_observation'):
            errors['closure_observation'] = 'Describe what was handed off or closed; this does not prove the intended benefit.'
        if not item.get('closed_on'):
            errors['closed_on'] = 'Date the reported hand-off or closure.'
        closure_source = _source_review({'evidence_links': item.get('closure_evidence_links', [])}, evidence)
        if not item.get('closure_evidence_links') or closure_source['evidence_status'] != 'current':
            issues.append('planning_change_closure_needs_evidence')
        if item.get('closed_on'):
            observed_dates.append(item['closed_on'])
            if _date(item['closed_on']) > today:
                errors['closed_on'] = 'A reported hand-off or closure cannot be dated in the future.'
                issues.append('planning_change_closure_future')
    else:
        closure_source = _source_review({'evidence_links': item.get('closure_evidence_links', [])}, evidence)

    benefit_reported = bool(item.get('benefit_observation') or item.get('benefit_observed_on') or item.get('benefit_evidence_links'))
    benefit_source = _source_review({'evidence_links': item.get('benefit_evidence_links', [])}, evidence)
    if benefit_reported:
        concepts.update(('venture_benefits_realization', 'goal'))
        if not item.get('benefit_observation'):
            errors['benefit_observation'] = 'Describe the observed change separately from the expected benefit.'
        if not item.get('benefit_observed_on'):
            errors['benefit_observed_on'] = 'Date the reported benefit observation.'
        if not item.get('benefit_evidence_links') or benefit_source['evidence_status'] != 'current':
            issues.append('planning_change_benefit_needs_evidence')
        if item.get('benefit_observed_on'):
            observed_dates.append(item['benefit_observed_on'])
            if _date(item['benefit_observed_on']) > today:
                errors['benefit_observed_on'] = 'A benefit observation cannot be dated in the future.'
                issues.append('planning_change_benefit_future')

    review_on = item.get('review_on')
    if areas and not review_on:
        issues.append('planning_change_review_date_missing')
    if review_on and _date(review_on) <= today:
        issues.append('planning_change_review_due')
    if review_on and observed_dates and _date(review_on) < max(_date(value) for value in observed_dates):
        errors['review_on'] = 'The review date cannot precede a reported observation.'
        issues.append('planning_change_review_before_observation')
    review = {'status': 'not_provided' if not areas and not closure_required and not benefit_reported else ('needs_input' if errors else 'needs_review'),
        'initiative_state': initiative_state, 'areas': areas,
        'venture_scope': item.get('venture_scope') or None, 'accountable_role': item.get('accountable_role') or None,
        'review_on': review_on or None, 'closure_source_review': closure_source,
        'lifecycle_source_review': lifecycle_source,
        'decision_context_review': decision_context_review,
        'reported_benefit_observation': benefit_reported, 'benefit_source_review': benefit_source,
        'initiative_executed': False, 'output_accepted': False, 'benefit_independently_verified': False,
        'launch_or_funding_authorized': False}
    if errors:
        review['status'] = 'needs_input'
    return review, issues, errors, concepts


def evaluate_discovery(values, kind, *, evidence_by_id=None, problem_options=None, customer_options=None, value_options=None, offering_options=None, market_options=None, dependency_options=None, dependency_malformed_count=0, today=None):
    today = today or utc_today()
    register_key = REGISTER_KEYS[kind]
    try:
        register = validate_register(values.get(register_key, {'items': []}), kind)
    except DiscoveryRegisterError:
        return {'status': 'needs_input', 'decision': 'The saved register cannot be interpreted. Review the stored answers before replacing them.',
                'action_card': {'title': 'Review the saved register', 'why_now': 'The original data has not been changed.', 'status': 'blocked'},
                'field_errors': {register_key: 'The saved register has an invalid structure. No rows were discarded or repaired.'},
                'calculated_metrics': {}, 'discovery_review': {'kind': kind, 'items': [], 'malformed': True,
                    'evaluated_on': today.isoformat(), 'launch_authorized': False}, 'applied_concepts': []}
    rows, applied = [], set()
    for item in register['items']:
        errors, issues, concepts, exchange_review = {}, [], set(), []
        market_estimate = None
        comparison_review = None
        signal_review = None
        option_review = condition_review = dependency_review = brand_review = marketing_review = channels_review = sales_review = customer_success_review = value_streams_review = operations_review = supply_chain_review = quality_management_review = performance_learning_review = risk_control_review = security_privacy_review = ownership_review = physical_footprint_review = scaling_lifecycle_review = legal_compliance_review = ethics_impact_review = industry_modules_review = organisation_people_review = capabilities_assets_review = technology_architecture_review = data_knowledge_review = ip_innovation_review = planning_change_review = stakeholder_review = external_relationship_review = governance_decision_review = venture_identity_review = purpose_direction_review = build_capacity_review = None
        required = {'problem': ('title', 'affected_population', 'problem_owners'),
                    'customer': ('title', 'customer_segments', 'users', 'decision_makers', 'payers', 'budget_holders'),
                    'value': ('title', 'target_stakeholder', 'stakeholder_job', 'value_promise'),
                    'offering': ('title',),
                    'business_model': ('title', 'value_creation_logic', 'value_delivery_logic', 'value_capture_logic',
                                       'cost_structure', 'revenue_or_funding_streams'),
                    'market': ('title', 'market_definition', 'category_definition', 'market_boundaries', 'market_segments'),
                    'competition': ('title', 'stakeholder_job', 'comparison_scope'),
                    'environment': ('title', 'geographic_scope', 'time_horizon'),
                    'strategy': ('title', 'decision_owner', 'decision_question', 'strategic_intent', 'will_not_do'),
                    'advantage': ('title', 'intended_beneficiary', 'claimed_benefit', 'reference_alternative', 'comparison_scope'),
                    'economic': ('title', 'accountable_party', 'pricing_basis', 'currency'),
                    'brand': ('title', 'accountable_party', 'audience_context'),
                    'marketing': ('title', 'accountable_party', 'audience_context', 'objective', 'message', 'channel_context'),
                    'channels': ('title', 'accountable_party', 'audience_context', 'offer_scope', 'route_purpose'),
                    'sales': ('title', 'accountable_party', 'audience_context', 'offer_scope', 'commercial_purpose'),
                    'customer_success': ('title', 'accountable_party', 'customer_scope', 'offer_scope', 'service_outcome'),
                    'value_streams': ('title', 'accountable_party', 'recipient', 'value_outcome', 'start_boundary', 'end_boundary'),
                    'operations': ('title', 'accountable_party', 'work_scope', 'output_unit', 'recipient'),
               'supply_chain': SUPPLY_CHAIN_CONTEXT_FIELDS[:6],
               'quality_management': ('title', 'quality_scope', 'accountable_owner'),
                    'organisation_people': ('title', 'organisation_scope', 'accountable_role'),
                    'capabilities_assets': ('title', 'venture_scope', 'accountable_role'),
                    'technology_architecture': ('title', 'venture_scope', 'accountable_role'),
                    'data_knowledge': ('title', 'venture_scope', 'accountable_role'),
                    'ip_innovation': ('title', 'venture_scope', 'accountable_role'),
                    'planning_change': ('title', 'venture_scope', 'accountable_role'),
                    'stakeholders': ('title', 'stakeholder_group', 'venture_relationship', 'possible_effect'),
                    'external_relationships': ('title', 'counterparty_context', 'counterparty_role', 'venture_objective'),
                    'governance_decisions': ('title', 'venture_scope'),
                    'venture_identity': ('title', 'venture_description', 'included_scope'),
                    'purpose_direction': ('title', 'purpose_statement', 'intended_change'),
                    'build_capacity': ('title', 'build_scope', 'current_capacity'),
                    'performance_learning': ('title', 'decision_question', 'indicator_name', 'operational_definition'),
                    'risk_control_audit': ('title', 'risk_statement', 'affected_scope'),
                    'security_privacy_resilience': ('title', 'protection_scope', 'security_objective', 'accountable_role'),
                    'ownership_rights': ('title', 'venture_scope', 'parties_or_roles', 'accountable_role'),
                    'physical_footprint': ('title', 'setting_type', 'operating_scope', 'accountable_role'),
                    'scaling_lifecycle': ('title', 'venture_scope', 'desired_change', 'accountable_role'),
                    'legal_compliance': ('title', 'requirement_area', 'jurisdiction_scope', 'obligation_or_question', 'accountable_role'),
                    'ethics_impact_sustainability': ('title', 'focus_area', 'affected_groups', 'potential_or_observed_effect', 'accountable_role'),
                    'industry_modules': ('title', 'industry_or_sector', 'geography_scope', 'activity_scope', 'specialist_question', 'accountable_role')}[kind]
        for key in required:
            if not item[key]:
                errors[key] = 'Add this detail, or explain why the role does not apply.'
        if kind == 'venture_identity':
            if not item['excluded_scope']:
                issues.append('venture_identity_exclusions_unclear')
            if not item['geographic_scope']:
                issues.append('venture_identity_geography_unspecified')
            if len(register['items']) > 1:
                issues.append('venture_identity_multiple_candidates')
            source_review = _source_review(item, evidence_by_id or {})
            venture_identity_review = {
                'status': 'needs_input' if errors else 'needs_review',
                'included_scope_declared': bool(item['included_scope']),
                'excluded_scope_declared': bool(item['excluded_scope']),
                'geographic_scope_declared': bool(item['geographic_scope']),
                'operating_context_declared': bool(item['operating_context']),
                'source_review': source_review,
                'identity_is_legal_entity_verified': False,
                'legal_status_verified': False,
                'launch_authorized': False,
            }
        elif kind == 'purpose_direction':
            if not item['intended_beneficiaries']:
                issues.append('purpose_beneficiaries_unspecified')
            if not item['future_direction']:
                issues.append('purpose_future_direction_unspecified')
            if not item['guiding_principles']:
                issues.append('purpose_guiding_principles_unspecified')
            if not item['trade_offs']:
                issues.append('purpose_trade_offs_unspecified')
            purpose_direction_review = {
                'status': 'needs_input' if errors else ('needs_review' if issues else 'recorded'),
                'purpose_declared': bool(item['purpose_statement']),
                'intended_change_declared': bool(item['intended_change']),
                'beneficiaries_declared': bool(item['intended_beneficiaries']),
                'future_direction_declared': bool(item['future_direction']),
                'guiding_principles_declared': bool(item['guiding_principles']),
                'trade_offs_declared': bool(item['trade_offs']),
                'source_review': _source_review(item, evidence_by_id or {}),
                'purpose_quality_verified': False,
                'impact_verified': False,
                'launch_authorized': False,
            }
        elif kind == 'build_capacity':
            if not item['capacity_constraints']:
                issues.append('build_capacity_constraints_unspecified')
            if not item['capability_gaps']:
                issues.append('build_capacity_gaps_unspecified')
            if not item['support_needed']:
                issues.append('build_capacity_support_unspecified')
            build_capacity_review = {
                'status': 'needs_input' if errors else ('needs_review' if issues else 'recorded'),
                'scope_declared': bool(item['build_scope']),
                'current_capacity_declared': bool(item['current_capacity']),
                'constraints_declared': bool(item['capacity_constraints']),
                'capability_gaps_declared': bool(item['capability_gaps']),
                'available_support_declared': bool(item['available_support']),
                'support_needed_declared': bool(item['support_needed']),
                'readiness_conditions_declared': bool(item['readiness_conditions']),
                'source_review': _source_review(item, evidence_by_id or {}),
                'person_readiness_assessed': False,
                'capacity_verified': False,
                'launch_authorized': False,
            }
        elif kind == 'problem':
            if not item['problem_statement'] and not item['opportunity_statement']:
                errors['problem_statement'] = 'Describe the problem or opportunity before drawing conclusions.'
            concepts.add('problem_statement')
            if bool(item['root_causes']) != bool(item['symptoms']):
                issues.append('causes_need_separation')
            if item['root_causes'] or item['symptoms']:
                concepts.add('root_cause_analysis')
            if not item['current_alternatives'] and not item['existing_coping_mechanisms']:
                issues.append('alternatives_not_described')
            opens, closes = item['opportunity_opens_on'], item['opportunity_closes_on']
            if opens and closes and _date(opens) > _date(closes):
                errors['opportunity_closes_on'] = 'The opportunity window cannot close before it opens.'
            elif closes and _date(closes) < today:
                issues.append('opportunity_window_elapsed')
            elif opens and _date(opens) > today:
                issues.append('opportunity_window_not_open')
        elif kind == 'customer':
            concepts.update(('customer_discovery', 'buying_centre'))
            if item['funding_model'] == 'unknown':
                errors['funding_model'] = 'State whether delivery depends on sales, external funding, or both.'
            if not item['funding_logic']:
                errors['funding_logic'] = 'Explain whose budget pays for delivery and how access is decided.'
            if item['funding_model'] in ('commercial', 'mixed'):
                for key in ('willingness_to_pay', 'ability_to_pay'):
                    if not item[key]:
                        errors[key] = 'Distinguish reported willingness from the means and authority to pay.'
            if item['funding_model'] in ('noncommercial', 'mixed'):
                issues.append('funding_route_needs_review')
            if not item['purchase_process'] or not item['decision_criteria']:
                issues.append('decision_process_not_described')
            if not item['jobs_to_be_done']:
                issues.append('customer_job_not_described')
            else:
                concepts.add('jobs_to_be_done')
            if item['pains']:
                concepts.add('customer_pain_point')
                if not item['needs']:
                    issues.append('pain_need_connection_missing')
            if item['gains']:
                concepts.add('customer_gain')
                if not item['jobs_to_be_done']:
                    issues.append('gain_job_connection_missing')
            if not item['accessibility_requirements']:
                issues.append('access_needs_not_described')
        elif kind == 'value':
            concepts.add('value_proposition')
            if not any(item[key] for key in ('functional_benefits', 'economic_benefits', 'emotional_benefits',
                                              'social_benefits', 'impact_benefits')):
                issues.append('benefits_not_described')
            # Only the existence of a declared connection is checked; these
            # narratives are not compared by keywords or scored as semantic fit.
            selected_customers = [option for option in (customer_options or [])
                                  if any(link['id'] == option['id'] and link['basis'] == option['basis']
                                         for link in item['customer_links'])]
            if item['pain_relievers'] or item['gain_creators']:
                concepts.add('value_proposition_canvas')
            if item['pain_relievers'] and not any(option.get('preview', {}).get('pains') for option in selected_customers):
                issues.append('pain_relief_context_missing')
            if item['gain_creators'] and not any(option.get('preview', {}).get('gains') for option in selected_customers):
                issues.append('gain_creation_context_missing')
            if not item['positioning_statement'] or not item['category_position'] or not item['alternative_context']:
                issues.append('positioning_context_missing')
            if item['positioning_statement'] or item['category_position'] or item['alternative_context']:
                concepts.add('positioning')
            if not item['points_of_parity'] or not item['points_of_difference']:
                issues.append('parity_difference_need_review')
            if item['points_of_parity']:
                concepts.add('points_of_parity')
            if item['points_of_difference']:
                concepts.add('points_of_difference')
            if not item['reason_to_believe'] or not item['supporting_proof']:
                issues.append('proof_not_described')
            if item['claims'] and not item['claim_substantiation']:
                issues.append('claim_substantiation_missing')
            if not item['value_proposition_tests'] or item['test_stage'] == 'unknown':
                issues.append('test_plan_missing')
            if item['test_stage'] != 'unknown':
                for key in ('test_hypothesis', 'test_method', 'test_measure', 'test_decision_rule'):
                    if not item[key]:
                        errors[key] = 'Describe the declared test design before interpreting its result.'
                if any(key in errors for key in ('test_hypothesis', 'test_method', 'test_measure', 'test_decision_rule')):
                    issues.append('test_design_incomplete')
            if item['test_stage'] != 'observed':
                issues.append('test_not_observed')
                if item['finding'] != 'unknown':
                    errors['test_stage'] = 'Do not treat a planned or unfinished test as observed evidence.'
            elif item['finding'] == 'unknown':
                issues.append('test_finding_missing')
            if item['value_proposition_tests']:
                concepts.add('assumption_testing')
            if item['test_stage'] == 'observed' and not item['observed_on']:
                errors['observed_on'] = 'Date the actual test observations.'
            if item['test_stage'] == 'observed' and not item['observed_result']:
                errors['observed_result'] = 'Record what actually happened, not the result that was hoped for.'
                issues.append('test_result_missing')
        elif kind == 'offering':
            # These are declared shape/condition checks, not portfolio allocation,
            # promise-fit scoring or inferred market introduction/growth stages.
            concepts.add('product_portfolio')
            if not any(item[key] for key in ('products', 'services', 'platforms', 'experiences', 'content',
                    'marketplaces', 'memberships', 'licences', 'data_products', 'physical_products',
                    'digital_products', 'hybrid_offerings')):
                errors['products'] = 'Describe at least one form of offering; the other forms may remain blank.'
                issues.append('offering_shape_missing')
            if not item['deliverables']:
                errors['deliverables'] = 'Describe what the recipient actually receives.'
                issues.append('offering_output_missing')
            if any(item[key] for key in ('product_variants', 'service_packages', 'features', 'capabilities', 'skus', 'bundles')):
                concepts.add('product_line')
            if any(item[key] for key in ('product_variants', 'service_packages', 'features', 'capabilities',
                                        'skus', 'bundles', 'deliverables')) and not item['acceptance_criteria']:
                issues.append('acceptance_criteria_missing')
            stage = item['lifecycle_stage']
            if stage == 'unknown':
                issues.append('lifecycle_stage_unknown')
            if stage != 'unknown' or item['product_lifecycle']:
                concepts.add('product_lifecycle')
            if stage in {'active', 'pilot'}:
                if not item['delivery_constraints'] or not item['service_levels']:
                    issues.append('delivery_conditions_missing')
                if not item['support_plan']:
                    issues.append('support_conditions_missing')
            if (item['warranties'] or item['guarantees']) and (not item['support_plan'] or not item['delivery_constraints']):
                issues.append('warranty_guarantee_needs_review')
            for key, issue in (('documentation', 'documentation_missing'), ('accessibility', 'accessibility_not_described'),
                               ('localisation', 'localisation_not_described')):
                if not item[key]:
                    issues.append(issue)
            if item['product_roadmap']:
                concepts.add('product_roadmap')
            if not item['product_roadmap'] or (stage in {'active', 'pilot'} and (
                    not item['release_version'] or not item['acceptance_criteria'])) or (
                    stage == 'planned' and item['release_version']):
                issues.append('roadmap_release_needs_review')
            if stage in {'active', 'pilot', 'deprecating', 'retired'} and (not item['release_version'] or not item['versioning']):
                issues.append('versioning_missing')
            if stage in {'deprecating', 'retired'}:
                if not item['transition_plan'] or not item['deprecation_and_retirement']:
                    issues.append('transition_plan_missing')
                if not item['retirement_on']:
                    issues.append('retirement_date_missing')
                elif stage == 'retired' and _date(item['retirement_on']) > today:
                    errors['retirement_on'] = 'A reported completed retirement cannot be dated in the future.'
                    issues.append('retirement_date_future')
                elif stage == 'deprecating' and _date(item['retirement_on']) <= today:
                    issues.append('retirement_date_due')
        elif kind == 'business_model':
            concepts.update(('value_creation', 'value_delivery', 'value_capture', 'business_model_canvas'))
            if not item['delivery_responsibility']:
                issues.append('delivery_responsibility_missing')
            if not all(item[key] for key in ('key_activities', 'key_resources', 'channels', 'customer_relationships')):
                issues.append('operating_inputs_missing')
            if item['funding_model'] == 'unknown':
                errors['funding_model'] = 'Describe whether this model depends on sales, non-commercial funding or both.'
            if item['revenue_or_funding_streams'] or item['funding_model'] != 'unknown':
                concepts.add('revenue_model')
            if not item['funding_conditions']:
                issues.append('funding_conditions_missing')
            if not item['transaction_parties']:
                issues.append('transaction_parties_missing')
            if not item['transaction_structure']:
                issues.append('transaction_structure_missing')
            if item['key_partners'] and not item['partner_incentives']:
                issues.append('partner_incentives_missing')
            if item['platform_sides'] or item['marketplace_mechanics']:
                concepts.add('multi_sided_platform')
                if not all(item[key] for key in ('platform_sides', 'transaction_parties', 'customer_relationships', 'partner_incentives')):
                    issues.append('platform_context_incomplete')
            if item['network_effects']:
                concepts.add('network_effects')
                if not item['platform_sides'] or not item['business_model_dependencies']:
                    issues.append('network_effect_context_missing')
            if item['cross_subsidisation'] and not all(item[key] for key in ('revenue_or_funding_streams', 'cost_structure', 'funding_conditions')):
                issues.append('cross_subsidy_context_missing')
            if not item['risk_allocation']:
                issues.append('risk_allocation_missing')
            if item['business_model_dependencies'] and not item['dependency_fallback']:
                issues.append('dependency_fallback_missing')
            for flow in item['exchange_flows']:
                flow_issues = []
                if flow['kind'] == 'unknown':
                    flow_issues.append('flow_kind_unknown')
                if not flow['from_party'] or not flow['to_party']:
                    flow_issues.append('flow_party_missing')
                elif flow['from_party'].casefold() == flow['to_party'].casefold():
                    flow_issues.append('flow_same_party_needs_review')
                for key, issue in (('description', 'flow_description_missing'), ('condition', 'flow_condition_missing'),
                                   ('risk_owner', 'flow_risk_owner_missing')):
                    if not flow[key]:
                        flow_issues.append(issue)
                exchange_review.append({'id': flow['id'], 'kind': flow['kind'], 'issues': flow_issues})
                issues.extend(issue for issue in flow_issues if issue not in issues)
        elif kind == 'market':
            concepts.add('market_segmentation')
            market_estimate = review_market_estimate(item['market_estimate'])
            issues.extend(market_estimate['issues'])
            if market_estimate['status'] == 'needs_input':
                errors['market_estimate'] = 'Complete the estimate amounts and their shared unit, scope, source, method and assumptions.'
            for scope, amount, concept in (('tam_scope', 'tam', 'total_addressable_market'),
                                          ('sam_scope', 'sam', 'serviceable_available_market'),
                                          ('som_scope', 'som', 'serviceable_obtainable_market')):
                if item[scope] or item['market_estimate'].get(amount, '') != '':
                    concepts.add(concept)
            if any(item[key] for key in ('tam_scope', 'sam_scope', 'som_scope')) and not all(
                    item[key] for key in ('tam_scope', 'sam_scope', 'som_scope')):
                issues.append('market_scope_needs_review')
            if not item['demand_drivers'] or not item['demand_constraints']:
                issues.append('demand_context_missing')
            if not item['market_accessibility'] or not item['route_to_market_availability']:
                issues.append('market_access_context_missing')
            if item['market_size'] or item['observed_demand'] or item['market_estimate']:
                concepts.add('market_potential')
            if item['observed_demand'] and (not item['observation_method'] or not item['observation_limits']):
                issues.append('market_observation_context_missing')
        elif kind == 'competition':
            concepts.add('competitor')
            comparison_review = review_alternative_comparisons(item['alternative_comparisons'], today)
            for comparison in comparison_review['items']:
                issues.extend(issue for issue in comparison['issues'] if issue not in issues)
            if comparison_review['status'] == 'needs_input':
                errors['alternative_comparisons'] = 'Complete each reported comparison, its source, observation date and limitations.'
            if not any(item[key] for key in ('direct_competitors', 'indirect_competitors', 'substitutes',
                                            'internal_customer_solutions', 'do_nothing_alternative')) and not item['alternative_comparisons']:
                issues.append('alternative_context_missing')
            if any(item[key] for key in ('substitutes', 'internal_customer_solutions', 'do_nothing_alternative')) or any(
                    comparison['kind'] in {'substitute', 'internal', 'do_nothing'} for comparison in item['alternative_comparisons']):
                concepts.add('threat_of_substitutes')
                if not item['stakeholder_job'] or not item['comparison_scope']:
                    issues.append('substitute_context_missing')
            forces = ('supplier_power', 'buyer_power', 'rivalry', 'threat_of_entry')
            if any(item[key] for key in (*forces, 'entry_barriers', 'exit_barriers', 'network_effects')):
                concepts.add('porters_five_forces')
                if not all(item[key] for key in forces) or not item['substitutes'] or not item['comparison_scope']:
                    issues.append('structural_context_incomplete')
            if item['switching_costs']:
                concepts.add('switching_costs')
                if not item['stakeholder_job'] or not item['comparison_scope']:
                    issues.append('switching_context_missing')
            if not item['observation_method'] or not item['observation_limits']:
                issues.append('competition_observation_context_missing')
            if item['competitive_groups'] and not item['competitor_positioning']:
                issues.append('group_context_missing')
            if item['white_spaces'] and not any(item[key] for key in ('direct_competitors', 'indirect_competitors', 'substitutes')):
                issues.append('opportunity_comparison_context_missing')
        elif kind == 'environment':
            if any(item[key] for key in ('political_environment', 'economic_environment', 'social_and_demographic_change',
                                        'technology_developments', 'environmental_conditions', 'legal_and_regulatory_developments')):
                concepts.add('pestel_analysis')
            if item['scenario_drivers'] or item['early_warning_signals']:
                concepts.add('scenario_planning')
            if item['early_warning_indicators'] or item['early_warning_signals']:
                concepts.add('key_risk_indicator')
            signal_review = review_early_warning_signals(item['early_warning_signals'], evidence_by_id or {}, today)
            for signal in signal_review['items']:
                issues.extend(issue for issue in signal['issues'] if issue not in issues)
            if signal_review['status'] == 'needs_input':
                errors['early_warning_signals'] = 'Complete the watch plans and review the dated observations and their own sources.'
            if any(item[key] for key in ('legal_and_regulatory_developments', 'public_policy', 'industry_standards')) and not item['jurisdiction']:
                issues.append('environment_jurisdiction_missing')
            if not item['observation_method'] or not item['observation_limits']:
                issues.append('environment_observation_context_missing')
            if item['early_warning_indicators'] and not item['scenario_drivers']:
                issues.append('environment_driver_context_missing')
        elif kind == 'strategy':
            concepts.add('strategic_choice')
            option_review = review_strategy_options(item['decision_options'], item['selected_option_id'], evidence_by_id or {})
            condition_review = review_decision_conditions(item['decision_conditions'], evidence_by_id or {}, today)
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            for review, key in ((option_review, 'decision_options'), (condition_review, 'decision_conditions')):
                for entry in review['items']:
                    issues.extend(issue for issue in entry['issues'] if issue not in issues)
                if review['status'] == 'needs_input':
                    errors[key] = 'Complete the missing details in the reported options or conditions.'
            if item['decision_options'] and not item['selected_option_id']:
                errors['selected_option_id'] = 'Explicitly select an option, or keep this as an unfinished decision.'
            if item['selected_option_id'] and not item['selection_reason']:
                errors['selection_reason'] = 'Explain the reported selection against the stated criteria.'
            if len(item['decision_options']) < 2 and not item['alternatives_not_compared_reason']:
                errors['alternatives_not_compared_reason'] = 'Explain why alternatives have not been compared yet.'
            if item['will_not_do'] or item['strategic_trade_offs'] or item['selected_option_id']:
                concepts.add('strategic_trade_offs')
            if item['resource_allocation'] or item['selected_option_id']:
                concepts.add('opportunity_cost')
                if not item['resource_allocation'] or not item['will_not_do']:
                    issues.append('foregone_alternative_context_missing')
            if any(item[key] for key in ('build_buy_or_partner_choices', 'make_or_buy_choices', 'vertical_integration_choices')):
                concepts.add('make_or_buy_decision')
                selected = next((entry for entry in item['decision_options'] if entry['id'] == item['selected_option_id']), None)
                if not selected or not all(selected[key] for key in ('resources_required', 'dependencies', 'risks')):
                    issues.append('make_buy_context_missing')
            if not any(item[key] for key in ('target_market', 'product_scope', 'customer_scope', 'geographic_scope')):
                issues.append('strategy_scope_missing')
            if not item['observation_method'] or not item['observation_limits']:
                issues.append('strategy_observation_context_missing')
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        if kind == 'advantage':
            concepts.add('vrio_framework')
            mechanisms = ('differentiating_capabilities', 'proprietary_assets', 'intellectual_property', 'data_advantage',
                'cost_advantage', 'scale_advantage', 'brand_advantage', 'trust_advantage', 'distribution_advantage',
                'location_advantage', 'learning_curves', 'switching_costs', 'network_effects', 'community',
                'ecosystem_position', 'regulatory_advantage', 'capital_advantage', 'talent_advantage', 'speed_advantage')
            declared_mechanism = any(item[key] for key in mechanisms)
            if any(not item[key] for key in required):
                issues.append('advantage_comparison_incomplete')
            if declared_mechanism:
                concepts.add('resource_based_view')
                if not item['organizational_ability']:
                    issues.append('advantage_ability_missing')
                if not item['rival_availability']:
                    issues.append('advantage_rarity_context_missing')
            if any(item[key] for key in ('differentiating_capabilities', 'organizational_ability', 'talent_advantage', 'speed_advantage')):
                concepts.add('distinctive_capability')
                if not item['observed_difference']:
                    issues.append('advantage_observed_difference_missing')
            if (declared_mechanism or item['replication_difficulty']) and not item['replication_route']:
                issues.append('advantage_replication_context_missing')
            if (declared_mechanism or item['claimed_benefit']) and not item['substitution_route']:
                issues.append('advantage_substitution_context_missing')
            if any(item[key] for key in ('advantage_durability', 'replication_difficulty')) and not all(
                    item[key] for key in ('durability_horizon', 'failure_condition', 'threats_to_the_advantage')):
                issues.append('advantage_durability_context_missing')
            if not item['observation_method'] or not item['observation_limits']:
                issues.append('advantage_observation_context_missing')
            if item['finding'] != 'unknown' and not item['observed_difference'] and 'advantage_observed_difference_missing' not in issues:
                issues.append('advantage_observed_difference_missing')
            if item['moat_strengthening_actions']:
                if not item['action_owner']:
                    issues.append('advantage_action_owner_missing')
                if not item['observed_difference']:
                    issues.append('advantage_actions_not_evidence')
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        elif kind == 'economic':
            mode = item['pricing_mode']
            if mode == 'unknown':
                issues.append('economic_pricing_mode_unknown')
            if mode in {'per_unit', 'mixed'}:
                concepts.add('usage_based_pricing')
                if not all(item[key] for key in ('charging_unit', 'usage_unit', 'metering_method', 'conversion_rule', 'cost_aggregation')):
                    issues.append('economic_usage_context_missing')
            if mode in {'cost_plus', 'mixed'}:
                concepts.add('cost_plus_pricing')
                if not all(item[key] for key in ('cost_aggregation', 'markup', 'markup_interpretation')):
                    issues.append('economic_cost_plus_context_missing')
            if (item['markup'] or item['margin']) and not item['markup_interpretation']:
                issues.append('economic_markup_margin_distinction_missing')
            if (mode in {'commission', 'mixed'} or item['commissions']) and not all(
                    item[key] for key in ('commissions', 'commission_base', 'partner_economics')):
                issues.append('economic_commission_context_missing')
            if (mode in {'funded', 'mixed'} or item['subsidies_donations_or_grants']) and not all(
                    item[key] for key in ('funding_conditions', 'promised_vs_received')):
                issues.append('economic_funding_context_missing')
            if any(item[key] for key in ('prepayment', 'wallet_or_credit_balance', 'payment_methods', 'payment_timing',
                                        'billing_frequency', 'invoicing', 'payment_terms', 'credit_risk')) and not all(
                    item[key] for key in ('payment_methods', 'payment_timing', 'billing_frequency', 'invoicing', 'payment_terms', 'promised_vs_received')):
                issues.append('economic_collection_context_missing')
            if (item['prepayment'] or item['wallet_or_credit_balance']) and not item['refunds']:
                issues.append('economic_refund_context_missing')
            if item['tax_and_vat'] and not item['jurisdiction']:
                issues.append('economic_tax_context_missing')
            if item['revenue_recognition'] and not item['accounting_scope']:
                issues.append('economic_recognition_context_missing')
            if not item['observation_method'] or not item['observation_limits']:
                issues.append('economic_observation_context_missing')
            if item['finding'] != 'unknown' and not item['observed_result']:
                issues.append('economic_observed_result_missing')
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        elif kind == 'brand':
            record_kind = item['record_kind']
            claim = record_kind in {'public_claim', 'testimonial', 'case_study'} or bool(
                item['public_claim'] or item['testimonials'] or item['case_studies'])
            asset = record_kind == 'asset' or bool(item['brand_assets'])
            watch = record_kind == 'watch_report' or bool(item['watch_condition'] or item['brand_risk_monitoring'] or item['watch_observed_on']) or item['watch_state'] != 'unknown'
            permission_expired = bool(item['permission_until'] and _date(item['permission_until']) <= today)
            watch_due = bool(watch and item['review_on'] and _date(item['review_on']) <= today)
            brand_review = {'record_kind': record_kind, 'permission_status': item['permission_status'],
                'permission_expired': permission_expired, 'watch_state': item['watch_state'], 'watch_review_due': watch_due,
                'publication_authorized': False, 'monitoring_active': False,
                **{key: item[key] for key in ('permission_scope', 'permission_until', 'watch_observed_on', 'review_on')}}
            if record_kind in {'identity', 'employer_brand'} or item['brand_identity'] or item['intended_perception']:
                concepts.add('brand_identity')
                if not item['intended_perception']:
                    issues.append('brand_intended_perception_missing')
            if record_kind == 'employer_brand' and not item['employer_brand']:
                issues.append('brand_employer_context_missing')
            if claim:
                if not item['public_claim']:
                    issues.append('brand_claim_missing')
                if not item['attribution']:
                    issues.append('brand_attribution_missing')
                if not item['material_connection']:
                    issues.append('brand_material_connection_missing')
            if claim or asset:
                if not item['origin_reference']:
                    issues.append('brand_origin_missing')
                if not item['permission_scope']:
                    issues.append('brand_permission_scope_missing')
                if item['permission_status'] in {'unknown', 'requested'}:
                    issues.append('brand_permission_unconfirmed')
            if item['permission_status'] in {'restricted', 'withdrawn'}:
                issues.append('brand_permission_' + item['permission_status'])
            if permission_expired:
                issues.append('brand_permission_expired')
            if (claim or item['observed_perception'] or item['finding'] != 'unknown') and not all(item[key] for key in ('observation_method', 'observation_limits')):
                issues.append('brand_observation_context_missing')
            if item['finding'] != 'unknown' and not item['observed_perception']:
                issues.append('brand_observed_perception_missing')
            if item['observed_perception'] or item['finding'] != 'unknown':
                concepts.add('brand_image')
            if record_kind == 'crisis_plan' or item['crisis_communications']:
                if not item['response_plan'] or not item['response_owner']:
                    issues.append('brand_response_context_missing')
            if watch:
                if not all(item[key] for key in ('watch_condition', 'response_plan', 'response_owner', 'review_on', 'observation_limits')):
                    issues.append('brand_watch_plan_incomplete')
                if item['watch_state'] != 'unknown' and not all(item[key] for key in (
                        'watch_observed_on', 'observed_perception', 'origin_reference', 'observation_method')):
                    issues.append('brand_watch_observation_missing')
                if item['watch_state'] in {'observed', 'mixed'}:
                    issues.append('brand_watch_' + item['watch_state'] + '_reported')
                if watch_due:
                    issues.append('brand_watch_review_due')
                if item['watch_observed_on'] and _date(item['watch_observed_on']) > today:
                    errors['watch_observed_on'] = 'A reported observation cannot be dated in the future.'
                    issues.append('brand_watch_observation_future')
                if item['watch_observed_on'] and item['review_on'] and _date(item['review_on']) < _date(item['watch_observed_on']):
                    errors['review_on'] = 'The review date cannot precede the watch observation.'
                    issues.append('brand_watch_review_before_observation')
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        elif kind == 'marketing':
            mode = item['communication_mode']
            direct = mode in {'direct_contact', 'mixed'}
            result_reported = bool(item['reported_result'] or item['reported_spend']) or item['activity_state'] == 'reported_completed' or item['finding'] != 'unknown'
            measurement = result_reported or bool(item['attribution'] or item['attribution_rule'] or item['conversion'] or item['marketing_performance'])
            stop_plan = bool(item['stop_condition'] or item['stop_observation'] or item['stop_observed_on']) or item['stop_state'] != 'unknown'
            contact_expired = bool(item['contact_until'] and _date(item['contact_until']) <= today)
            due = bool(item['review_on'] and _date(item['review_on']) <= today)
            marketing_review = {'contact_expired': contact_expired, 'review_due': due,
                'send_authorized': False, 'monitoring_active': False, 'budget_executed': False,
                **{key: item[key] for key in ('activity_state', 'communication_mode', 'contact_status', 'contact_scope',
                    'contact_until', 'stop_state', 'stop_observed_on', 'review_on', 'starts_on', 'ends_on', 'observed_on',
                    'contact_basis', 'contact_origin', 'planned_budget', 'reported_spend', 'budget_scope', 'stop_observation')}}
            if any(item[key] for key in ('audience_context', 'objective', 'message', 'segmentation', 'targeting')):
                concepts.add('targeting')
            if item['activity_state'] == 'unknown':
                issues.append('marketing_activity_state_unknown')
            if not item['starts_on'] or not item['ends_on']:
                issues.append('marketing_window_missing')
            if item['starts_on'] and item['ends_on'] and _date(item['ends_on']) < _date(item['starts_on']):
                errors['ends_on'] = 'The planned activity cannot end before its start.'
                issues.append('marketing_window_reversed')
            if mode == 'unknown':
                issues.append('marketing_communication_mode_unknown')
            contact_context = direct or item['contact_status'] == 'reported_basis' or bool(item['contact_basis'] or item['contact_origin'])
            if contact_context and not all(item[key] for key in ('contact_basis', 'contact_scope', 'contact_origin', 'observation_limits')):
                issues.append('marketing_contact_context_missing')
            if direct and item['contact_status'] == 'unknown':
                issues.append('marketing_contact_basis_unconfirmed')
            if direct and item['contact_status'] == 'not_applicable':
                issues.append('marketing_contact_status_incompatible')
            if any(item[key] for key in ('lead_generation', 'lead_nurturing', 'referral_marketing', 'lifecycle_marketing')) and not item['contact_scope']:
                # These descriptions may concern a public audience. Ask for
                # scope instead of inferring personal contact or a legal right.
                issues.append('marketing_contact_scope_unresolved')
            if item['contact_status'] in {'restricted', 'withdrawn'}:
                issues.append('marketing_contact_' + item['contact_status'])
            if contact_expired:
                issues.append('marketing_contact_expired')
            if measurement:
                concepts.add('marketing_attribution')
                if not all(item[key] for key in ('observation_period', 'measurement_method', 'event_definition', 'attribution_rule', 'observation_limits')):
                    issues.append('marketing_measurement_context_missing')
            if result_reported:
                if not item['reported_result']:
                    issues.append('marketing_result_missing')
                if not item['observed_on']:
                    issues.append('marketing_result_date_missing')
                if item['finding'] == 'unknown':
                    issues.append('marketing_result_finding_missing')
                if item['activity_state'] in {'unknown', 'planned'}:
                    issues.append('marketing_result_state_needs_review')
                if item['observed_on'] and item['starts_on'] and _date(item['observed_on']) < _date(item['starts_on']):
                    issues.append('marketing_result_before_start')
            if (item['activity_state'] == 'reported_completed' and item['observed_on'] and item['ends_on']
                    and _date(item['observed_on']) < _date(item['ends_on'])):
                issues.append('marketing_completion_before_end')
            if (item['planned_budget'] or item['reported_spend'] or item['marketing_budget']) and not item['budget_scope']:
                issues.append('marketing_budget_context_missing')
            if item['reported_spend'] and not item['planned_budget']:
                issues.append('marketing_budget_plan_missing')
            if not item['stop_condition'] or not item['review_on']:
                issues.append('marketing_review_plan_missing')
            if stop_plan and (not item['response_plan'] or not item['response_owner']):
                issues.append('marketing_response_context_missing')
            if item['stop_state'] != 'unknown' and not all(item[key] for key in ('stop_observation', 'stop_observed_on', 'observation_limits')):
                issues.append('marketing_stop_observation_missing')
            if item['stop_state'] in {'observed', 'mixed'}:
                issues.append('marketing_stop_' + item['stop_state'] + '_reported')
            if due:
                issues.append('marketing_review_due')
            if item['stop_observed_on'] and _date(item['stop_observed_on']) > today:
                errors['stop_observed_on'] = 'A reported stop-condition observation cannot be dated in the future.'
                issues.append('marketing_stop_observation_future')
            if item['stop_observed_on'] and item['review_on'] and _date(item['review_on']) < _date(item['stop_observed_on']):
                errors['review_on'] = 'The review date cannot precede the stop-condition observation.'
                issues.append('marketing_stop_review_before_observation')
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        elif kind == 'channels':
            mode = item['distribution_mode']
            intermediary = mode in {'indirect', 'mixed'} or any(item[key] for key in (
                'indirect_distribution', 'platforms_and_app_stores', 'resellers', 'distributors', 'affiliates', 'franchises', 'agents'))
            direct_route = mode in {'direct', 'mixed'} or bool(item['direct_distribution'])
            availability_reported = item['availability_state'] in {'reported_available', 'limited', 'unavailable'}
            result_reported = bool(item['reported_performance'] or item['reported_costs']) or item['finding'] != 'unknown'
            observed_use = availability_reported or result_reported
            conflict_plan = bool(item['channel_conflict'] or item['conflict_condition'] or item['conflict_observation'] or item['conflict_observed_on']) or item['conflict_state'] != 'unknown'
            conflict_reported = bool(item['conflict_observation'] or item['conflict_observed_on']) or item['conflict_state'] != 'unknown'
            access_expired = bool(item['access_until'] and _date(item['access_until']) <= today)
            due = bool(item['review_on'] and _date(item['review_on']) <= today)
            channels_review = {'access_expired': access_expired, 'review_due': due,
                'connection_authorized': False, 'distribution_executed': False, 'monitoring_active': False,
                **{key: item[key] for key in ('route_state', 'distribution_mode', 'access_status', 'availability_state', 'conflict_state',
                    'starts_on', 'ends_on', 'observed_on', 'access_until', 'conflict_observed_on', 'review_on',
                    'access_basis', 'access_scope', 'access_origin', 'availability_scope', 'capacity_limits', 'access_needs',
                    'alternative_access', 'planned_costs', 'reported_costs', 'cost_scope', 'reported_performance', 'conflict_observation')}}
            if any(item[key] for key in ('audience_context', 'offer_scope', 'route_purpose', 'accountable_party')):
                concepts.add('distribution_channel')
            if item['route_state'] == 'unknown':
                issues.append('channels_route_state_unknown')
            if item['route_state'] in {'suspended', 'retired'}:
                issues.append('channels_route_' + item['route_state'])
            if mode == 'unknown':
                issues.append('channels_distribution_mode_unknown')
            if not item['starts_on']:
                issues.append('channels_start_missing')
            if item['starts_on'] and item['ends_on'] and _date(item['ends_on']) < _date(item['starts_on']):
                errors['ends_on'] = 'The planned route cannot end before its start.'
                issues.append('channels_window_reversed')
            if direct_route:
                concepts.add('direct_channel')
                if not all(item[key] for key in ('channel_owner', 'operator', 'handoff_owner', 'handoff_process')):
                    issues.append('channels_direct_responsibility_missing')
            if intermediary:
                concepts.add('indirect_channel')
                if not all(item[key] for key in ('counterparty', 'operator', 'handoff_owner', 'handoff_process')):
                    issues.append('channels_intermediary_context_missing')
                if mode == 'direct':
                    issues.append('channels_distribution_context_needs_review')
            if item['access_status'] == 'unknown':
                issues.append('channels_access_unconfirmed')
            access_context = intermediary or item['access_status'] in {'reported_basis', 'not_applicable'} or bool(item['access_basis'] or item['access_origin'])
            if access_context and not all(item[key] for key in ('access_basis', 'access_scope', 'access_origin', 'observation_limits')):
                issues.append('channels_access_context_missing')
            if intermediary and item['access_status'] == 'not_applicable':
                issues.append('channels_access_status_incompatible')
            if item['access_status'] in {'restricted', 'withdrawn'}:
                issues.append('channels_access_' + item['access_status'])
            if access_expired:
                issues.append('channels_access_expired')
            if item['availability_state'] == 'unknown':
                issues.append('channels_availability_unknown')
            if item['availability_state'] in {'limited', 'unavailable'}:
                issues.append('channels_availability_' + item['availability_state'])
            if availability_reported and not all(item[key] for key in ('availability_scope', 'capacity_limits', 'access_needs', 'alternative_access')):
                issues.append('channels_availability_context_missing')
            if item['accessibility_and_availability'] and not all(item[key] for key in ('audience_context', 'access_needs', 'alternative_access', 'availability_scope')):
                issues.append('channels_access_needs_context_missing')
            if observed_use or item['channel_performance']:
                if not all(item[key] for key in ('observation_period', 'measurement_method', 'performance_definition', 'observation_limits')):
                    issues.append('channels_measurement_context_missing')
            if observed_use:
                if not item['observed_on']:
                    issues.append('channels_observation_date_missing')
                if item['finding'] == 'unknown':
                    issues.append('channels_observation_finding_missing')
                if item['route_state'] in {'unknown', 'planned'}:
                    issues.append('channels_result_state_needs_review')
                if item['observed_on'] and item['starts_on'] and _date(item['observed_on']) < _date(item['starts_on']):
                    issues.append('channels_observation_before_start')
                if item['observed_on'] and item['ends_on'] and _date(item['observed_on']) > _date(item['ends_on']):
                    issues.append('channels_observation_after_end')
            if result_reported and not item['reported_performance']:
                issues.append('channels_result_missing')
            if (item['planned_costs'] or item['reported_costs'] or item['channel_economics']) and not item['cost_scope']:
                issues.append('channels_cost_context_missing')
            if item['reported_costs'] and not item['planned_costs']:
                issues.append('channels_cost_plan_missing')
            if not item['review_on']:
                issues.append('channels_review_date_missing')
            if conflict_plan:
                concepts.add('channel_conflict')
                if not all(item[key] for key in ('conflict_condition', 'response_plan', 'response_owner')):
                    issues.append('channels_conflict_plan_missing')
            if conflict_reported and not all(item[key] for key in ('conflict_observation', 'conflict_observed_on', 'observation_limits')):
                issues.append('channels_conflict_observation_missing')
            if item['conflict_state'] in {'observed', 'mixed'}:
                issues.append('channels_conflict_' + item['conflict_state'] + '_reported')
            if due:
                issues.append('channels_review_due')
            if item['conflict_observed_on'] and _date(item['conflict_observed_on']) > today:
                errors['conflict_observed_on'] = 'A reported conflict observation cannot be dated in the future.'
                issues.append('channels_conflict_observation_future')
            if item['conflict_observed_on'] and item['review_on'] and _date(item['review_on']) < _date(item['conflict_observed_on']):
                errors['review_on'] = 'The review date cannot precede the conflict observation.'
                issues.append('channels_conflict_review_before_observation')
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        elif kind in {'operations', 'supply_chain'}:
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        elif kind == 'value_streams':
            value_streams_review, flow_issues, flow_errors, flow_concepts, flow_observed, document_reported = _value_streams_review(item, today)
            issues.extend(flow_issues)
            errors.update(flow_errors)
            concepts.update(flow_concepts)
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        elif kind == 'customer_success':
            customer_success_review, care_issues, care_errors, care_concepts, care_observed = _customer_success_review(item, today)
            issues.extend(care_issues)
            errors.update(care_errors)
            concepts.update(care_concepts)
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        elif kind == 'sales':
            opportunity = item['record_type'] == 'opportunity'
            partner = bool(item['partner_sales'])
            qualification_reported = item['qualification_state'] != 'unknown' or bool(item['qualification_observation'])
            agreement_reported = item['agreement_state'] in {'reported_agreed', 'reported_signed', 'disputed', 'withdrawn'} or bool(item['agreement_on'])
            outcome_reported = item['outcome_state'] in {'reported_won', 'reported_lost', 'abandoned'} or bool(item['outcome_observation'] or item['outcome_on'])
            payment_reported = item['payment_state'] in {'reported_received', 'disputed', 'refunded'} or bool(item['payment_observation'] or item['payment_on'])
            approval_reported = any(item[prefix + '_approval_status'] == 'reported_approved' or item[prefix + '_approved_on'] for prefix in ('price', 'discount'))
            sales_observed = bool(item['observed_progress'] or item['observed_on']) or qualification_reported or agreement_reported or outcome_reported or payment_reported or approval_reported or item['process_state'] == 'in_use' or item['opportunity_stage'] == 'reported_closed' or item['finding'] != 'unknown'
            contact_expired = bool(item['contact_until'] and _date(item['contact_until']) <= today)
            price_expired = bool(item['price_approval_until'] and _date(item['price_approval_until']) <= today)
            discount_expired = bool(item['discount_approval_until'] and _date(item['discount_approval_until']) <= today)
            due = bool(item['review_on'] and _date(item['review_on']) <= today)
            sales_review = {**{key: item[key] for key in SALES_CHOICES},
                **{key: item[key] for key in ('starts_on', 'expected_close_on', 'observed_on', 'review_on', 'contact_until',
                    'price_approved_on', 'price_approval_until', 'discount_approved_on', 'discount_approval_until', 'agreement_on', 'outcome_on', 'payment_on',
                    'contact_basis', 'contact_scope', 'contact_origin', 'price_approval_approver', 'price_approval_scope', 'price_approval_origin',
                    'discount_approval_approver', 'discount_approval_scope', 'discount_approval_origin', 'proposed_price', 'proposed_discount', 'terms_scope',
                    'agreement_scope', 'agreement_origin', 'qualification_observation', 'observed_progress', 'outcome_observation', 'payment_observation',
                    'forecast_scope', 'forecast_method', 'forecast_assumptions')},
                'contact_expired': contact_expired, 'price_approval_expired': price_expired, 'discount_approval_expired': discount_expired,
                'review_due': due, 'send_authorized': False, 'agreement_executed': False, 'payment_executed': False, 'monitoring_active': False}
            if any(item[key] for key in ('audience_context', 'offer_scope', 'commercial_purpose', 'sales_model', 'stage_entry_conditions', 'stage_exit_conditions')):
                concepts.add('sales_process')
            if item['record_type'] == 'unknown':
                issues.append('sales_record_type_unknown')
            if item['record_type'] == 'process' and item['process_state'] == 'unknown':
                issues.append('sales_process_state_unknown')
            if opportunity and item['opportunity_stage'] == 'unknown':
                issues.append('sales_opportunity_stage_unknown')
            if (item['record_type'] == 'process' and (item['opportunity_stage'] != 'unknown' or item['outcome_state'] != 'unknown'
                    or agreement_reported or outcome_reported or payment_reported)
                    or opportunity and item['process_state'] != 'unknown'):
                issues.append('sales_record_scope_needs_review')
            if item['process_state'] in {'paused', 'retired'}:
                issues.append('sales_process_' + item['process_state'])
            if not item['starts_on']:
                issues.append('sales_start_missing')
            if not all(item[key] for key in ('stage_entry_conditions', 'stage_exit_conditions', 'next_step')):
                issues.append('sales_progress_context_missing')
            if partner and not all(item[key] for key in ('party_role', 'handoff_owner', 'handoff_context', 'contact_scope', 'terms_scope', 'observation_limits')):
                issues.append('sales_partner_context_missing')
            if item['lead_qualification'] or item['qualification_criteria'] or qualification_reported:
                concepts.add('lead_qualification')
                if not item['qualification_criteria']:
                    issues.append('sales_qualification_criteria_missing')
            if qualification_reported and not item['qualification_observation']:
                issues.append('sales_qualification_observation_missing')
            if item['qualification_state'] in {'not_fit', 'mixed'}:
                issues.append('sales_qualification_' + item['qualification_state'] + '_reported')
            if opportunity and item['contact_status'] == 'unknown':
                issues.append('sales_contact_unconfirmed')
            contact_context = partner or item['contact_status'] in {'reported_basis', 'not_applicable'} or any(item[key] for key in ('contact_basis', 'contact_scope', 'contact_origin', 'contact_until'))
            if contact_context and not all(item[key] for key in ('contact_basis', 'contact_scope', 'contact_origin', 'observation_limits')):
                issues.append('sales_contact_context_missing')
            if item['contact_status'] in {'restricted', 'withdrawn'}:
                issues.append('sales_contact_' + item['contact_status'])
            if contact_expired:
                issues.append('sales_contact_expired')
            for prefix in ('price', 'discount'):
                status = item[prefix + '_approval_status']
                narrative = item['pricing_approval' if prefix == 'price' else 'discount_approval']
                context = bool(item['proposed_' + prefix] or narrative or item[prefix + '_approved_on'] or item[prefix + '_approval_until']) or status != 'unknown'
                if context:
                    if status == 'unknown':
                        issues.append('sales_' + prefix + '_approval_unconfirmed')
                    if not all(item[key] for key in (prefix + '_approval_approver', prefix + '_approval_scope', prefix + '_approval_origin', 'terms_scope', 'observation_limits')):
                        issues.append('sales_' + prefix + '_approval_context_missing')
                if status == 'reported_approved' and not item[prefix + '_approved_on']:
                    issues.append('sales_' + prefix + '_approval_date_missing')
                if status in {'restricted', 'withdrawn'}:
                    issues.append('sales_' + prefix + '_approval_' + status)
                approved, until = item[prefix + '_approved_on'], item[prefix + '_approval_until']
                if until and _date(until) <= today:
                    issues.append('sales_' + prefix + '_approval_expired')
                if approved and _date(approved) > today:
                    errors[prefix + '_approved_on'] = 'A reported approval cannot be dated in the future.'
                    issues.append('sales_' + prefix + '_approval_future')
                if approved and until and _date(until) < _date(approved):
                    errors[prefix + '_approval_until'] = 'The reported approval end cannot precede its approval date.'
                    issues.append('sales_' + prefix + '_approval_end_before_approval')
            if item['agreement_state'] != 'unknown' or agreement_reported or item['agreement_scope'] or item['agreement_origin']:
                if not item['agreement_scope'] or not item['agreement_origin']:
                    issues.append('sales_agreement_context_missing')
            if agreement_reported:
                if not item['agreement_on']:
                    issues.append('sales_agreement_date_missing')
                if item['agreement_state'] == 'unknown':
                    issues.append('sales_agreement_state_unresolved')
            if item['agreement_state'] in {'disputed', 'withdrawn'}:
                issues.append('sales_agreement_' + item['agreement_state'])
            if item['opportunity_stage'] == 'reported_closed' and item['outcome_state'] in {'unknown', 'open'}:
                issues.append('sales_closed_outcome_unresolved')
            if outcome_reported and not all(item[key] for key in ('outcome_observation', 'outcome_on')):
                issues.append('sales_outcome_context_missing')
            if item['outcome_state'] == 'reported_won' and item['agreement_state'] not in {'reported_agreed', 'reported_signed'}:
                issues.append('sales_won_agreement_needs_review')
            if payment_reported and not all(item[key] for key in ('payment_observation', 'payment_on')):
                issues.append('sales_payment_context_missing')
            if item['payment_state'] in {'disputed', 'refunded'}:
                issues.append('sales_payment_' + item['payment_state'] + '_reported')
            if sales_observed:
                if not all(item[key] for key in ('observed_on', 'observation_period', 'measurement_method', 'observation_limits')):
                    issues.append('sales_observation_context_missing')
                if item['finding'] == 'unknown':
                    issues.append('sales_observation_finding_missing')
                if item['observed_on'] and item['starts_on'] and _date(item['observed_on']) < _date(item['starts_on']):
                    issues.append('sales_observation_before_start')
            for key in ('agreement_on', 'outcome_on', 'payment_on'):
                if item[key] and _date(item[key]) > today:
                    errors[key] = 'A reported commercial observation cannot be dated in the future.'
                    issues.append('sales_' + key.removesuffix('_on') + '_observation_future')
            if item['review_on'] and any(item[key] and _date(item['review_on']) < _date(item[key])
                    for key in ('price_approved_on', 'discount_approved_on', 'agreement_on', 'outcome_on', 'payment_on')):
                errors['review_on'] = 'The review date cannot precede a reported approval, agreement, outcome or payment event.'
                issues.append('sales_review_before_event')
            if item['expected_close_on'] and item['starts_on'] and _date(item['expected_close_on']) < _date(item['starts_on']):
                issues.append('sales_expected_close_before_start')
            if opportunity and item['outcome_state'] in {'unknown', 'open'} and item['expected_close_on'] and _date(item['expected_close_on']) <= today:
                issues.append('sales_expected_close_review_due')
            if any(item[key] for key in ('forecasting', 'forecast_scope', 'forecast_method', 'forecast_assumptions')):
                concepts.add('forecasting')
                if not all(item[key] for key in ('forecast_scope', 'forecast_method', 'forecast_assumptions', 'observation_limits')):
                    issues.append('sales_forecast_context_missing')
            if item['sales_compensation'] and not item['compensation_scope']:
                issues.append('sales_compensation_context_missing')
            if not item['review_on']:
                issues.append('sales_review_date_missing')
            if due:
                issues.append('sales_review_due')
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        finding = item['finding']
        if kind not in {'performance_learning', 'risk_control_audit', 'security_privacy_resilience', 'ownership_rights', 'physical_footprint', 'scaling_lifecycle', 'legal_compliance', 'ethics_impact_sustainability'}:
            if finding in ('mixed', 'contradicts'):
                issues.insert(0, 'mixed_findings' if finding == 'mixed' else 'contradiction_reported')
            if finding != 'unknown':
                if not item['finding_reason']:
                    errors['finding_reason'] = 'Explain the reported finding and what remains uncertain.'
                if not item['observed_on']:
                    errors['observed_on'] = 'Date the observations behind this finding.'
                if not item['review_on']:
                    errors['review_on'] = 'Set a date to revisit the finding.'
                if kind == 'problem':
                    concepts.add('problem_validation')
            else:
                issues.append('finding_not_established')
            if item['observed_on'] and _date(item['observed_on']) > today:
                errors['observed_on'] = 'An observation cannot be dated in the future.'
            if item['review_on'] and item['observed_on'] and _date(item['review_on']) < _date(item['observed_on']):
                errors['review_on'] = 'The review date cannot precede the observation.'
            if item['review_on'] and _date(item['review_on']) <= today:
                issues.append('review_due')
        source = _source_review(item, evidence_by_id or {}, allow_desk=kind == 'environment')
        performance_reported = bool(item.get('reported_value') or item['finding'] != 'unknown'
                                     or item['finding_reason'] or item['observed_on'])
        if source['evidence_status'] != 'current' and (kind not in {'performance_learning', 'risk_control_audit', 'security_privacy_resilience', 'ownership_rights', 'physical_footprint', 'scaling_lifecycle', 'legal_compliance', 'ethics_impact_sustainability'}
                or performance_reported or item['evidence_links']):
            issues.append('needs_evidence')
        if kind == 'operations':
            operations_review, operation_issues, operation_errors, operation_concepts = _operations_review(item, today, source)
            issues.extend(operation_issues)
            errors.update(operation_errors)
            concepts.update(operation_concepts)
        if kind == 'supply_chain':
            supply_chain_review, supply_issues, supply_errors, supply_concepts = _supply_chain_review(item, today, evidence_by_id or {})
            issues.extend(supply_issues)
            errors.update(supply_errors)
            concepts.update(supply_concepts)
        if kind == 'quality_management':
            quality_management_review, quality_issues, quality_errors, quality_concepts = _quality_management_review(item, today, evidence_by_id or {})
            issues.extend(quality_issues)
            errors.update(quality_errors)
            concepts.update(quality_concepts)
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        if kind == 'performance_learning':
            performance_learning_review, performance_issues, performance_errors, performance_concepts = _performance_learning_review(item, today, evidence_by_id or {})
            issues.extend(performance_issues)
            errors.update(performance_errors)
            concepts.update(performance_concepts)
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        if kind == 'risk_control_audit':
            risk_control_review, risk_issues, risk_errors, risk_concepts = _risk_control_review(item, today, evidence_by_id or {})
            issues.extend(risk_issues)
            errors.update(risk_errors)
            concepts.update(risk_concepts)
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        if kind == 'security_privacy_resilience':
            security_privacy_review, security_issues, security_errors, security_concepts = _security_privacy_review(item, today, evidence_by_id or {})
            issues.extend(security_issues)
            errors.update(security_errors)
            concepts.update(security_concepts)
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        if kind == 'ownership_rights':
            ownership_review, ownership_issues, ownership_errors, ownership_concepts = _ownership_rights_review(item, today, evidence_by_id or {})
            issues.extend(ownership_issues)
            errors.update(ownership_errors)
            concepts.update(ownership_concepts)
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        if kind == 'physical_footprint':
            physical_footprint_review, physical_issues, physical_errors, physical_concepts = _physical_footprint_review(item, today, evidence_by_id or {})
            issues.extend(physical_issues)
            errors.update(physical_errors)
            concepts.update(physical_concepts)
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        if kind == 'scaling_lifecycle':
            scaling_lifecycle_review, scaling_issues, scaling_errors, scaling_concepts = _scaling_lifecycle_review(item, today, evidence_by_id or {})
            issues.extend(scaling_issues)
            errors.update(scaling_errors)
            concepts.update(scaling_concepts)
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        if kind == 'legal_compliance':
            legal_compliance_review, legal_issues, legal_errors, legal_concepts = _legal_compliance_review(item, today, evidence_by_id or {})
            issues.extend(legal_issues)
            errors.update(legal_errors)
            concepts.update(legal_concepts)
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        if kind == 'ethics_impact_sustainability':
            ethics_impact_review, impact_issues, impact_errors, impact_concepts = _ethics_impact_review(item, today, evidence_by_id or {})
            issues.extend(impact_issues)
            errors.update(impact_errors)
            concepts.update(impact_concepts)
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        if kind == 'industry_modules':
            industry_modules_review, industry_issues, industry_errors, industry_concepts = _industry_specialist_review(item, today, evidence_by_id or {})
            issues.extend(industry_issues)
            errors.update(industry_errors)
            concepts.update(industry_concepts)
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        if kind == 'organisation_people':
            organisation_people_review, people_issues, people_errors, people_concepts = _organisation_people_review(item, today, evidence_by_id or {})
            issues.extend(people_issues)
            errors.update(people_errors)
            concepts.update(people_concepts)
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        if kind == 'capabilities_assets':
            capabilities_assets_review, asset_issues, asset_errors, asset_concepts = _capabilities_assets_review(item, today, evidence_by_id or {})
            issues.extend(asset_issues)
            errors.update(asset_errors)
            concepts.update(asset_concepts)
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        if kind == 'technology_architecture':
            technology_architecture_review, technology_issues, technology_errors, technology_concepts = _technology_architecture_review(item, today, evidence_by_id or {})
            issues.extend(technology_issues)
            errors.update(technology_errors)
            concepts.update(technology_concepts)
        if kind == 'data_knowledge':
            data_knowledge_review, data_issues, data_errors, data_concepts = _data_knowledge_review(item, today, evidence_by_id or {})
            issues.extend(data_issues)
            errors.update(data_errors)
            concepts.update(data_concepts)
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        if kind == 'ip_innovation':
            ip_innovation_review, ip_issues, ip_errors, ip_concepts = _ip_innovation_review(item, today, evidence_by_id or {})
            issues.extend(ip_issues)
            errors.update(ip_errors)
            concepts.update(ip_concepts)
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        if kind == 'planning_change':
            planning_change_review, initiative_issues, initiative_errors, initiative_concepts = _planning_change_review(item, today, evidence_by_id or {})
            issues.extend(initiative_issues)
            errors.update(initiative_errors)
            concepts.update(initiative_concepts)
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        if kind == 'stakeholders':
            stakeholder_review, stakeholder_issues, stakeholder_errors, stakeholder_concepts = _stakeholder_review(item, today, evidence_by_id or {})
            issues.extend(stakeholder_issues)
            errors.update(stakeholder_errors)
            concepts.update(stakeholder_concepts)
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        if kind == 'external_relationships':
            external_relationship_review, relationship_issues, relationship_errors, relationship_concepts = _external_relationship_review(item, today, evidence_by_id or {})
            issues.extend(relationship_issues)
            errors.update(relationship_errors)
            concepts.update(relationship_concepts)
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        if kind == 'governance_decisions':
            governance_decision_review, governance_issues, governance_errors, governance_concepts = _governance_decision_review(item, today, evidence_by_id or {})
            issues.extend(governance_issues)
            errors.update(governance_errors)
            concepts.update(governance_concepts)
            dependency_review = review_strategy_dependencies(item['dependency_relation_ids'], dependency_options or [])
            if any(entry['status'] == 'unavailable' for entry in dependency_review['items']):
                issues.append('dependency_unavailable')
            if any(entry['status'] != 'current' for entry in dependency_review['items']):
                issues.append('dependency_needs_review')
            if dependency_malformed_count:
                issues.append('dependency_structure_malformed')
        if kind == 'value_streams':
            if flow_observed and (source['evidence_status'] != 'current' or finding != 'supports'):
                issues.append('value_streams_observation_needs_evidence')
            if document_reported and source['evidence_status'] != 'current':
                issues.append('value_streams_document_review_needs_evidence')
        if kind == 'customer_success':
            if care_observed and (source['evidence_status'] != 'current' or finding != 'supports'):
                issues.append('customer_success_observation_needs_evidence')
            if item['acceptance_state'] == 'reported_accepted' and source['evidence_status'] != 'current':
                issues.append('customer_success_acceptance_needs_evidence')
            if (item['customer_advocacy'] or item['reference_customers']) and source['evidence_status'] != 'current':
                issues.append('customer_success_advocacy_needs_evidence')
        if kind == 'sales':
            if sales_observed and (source['evidence_status'] != 'current' or finding != 'supports'):
                issues.append('sales_observation_needs_evidence')
            if item['contact_status'] == 'reported_basis' and source['evidence_status'] != 'current':
                issues.append('sales_contact_needs_evidence')
            for prefix in ('price', 'discount'):
                if (item[prefix + '_approval_status'] == 'reported_approved' or item[prefix + '_approved_on']) and source['evidence_status'] != 'current':
                    issues.append('sales_' + prefix + '_approval_needs_evidence')
        if kind == 'channels':
            if observed_use and (source['evidence_status'] != 'current' or finding != 'supports'):
                issues.append('channels_observation_needs_evidence')
            if item['access_status'] == 'reported_basis' and source['evidence_status'] != 'current':
                issues.append('channels_access_needs_evidence')
            if conflict_reported and source['evidence_status'] != 'current':
                issues.append('channels_conflict_needs_evidence')
        if kind == 'economic' and item['observed_result'] and (source['evidence_status'] != 'current' or finding != 'supports'):
            issues.append('economic_result_needs_evidence')
        if kind == 'brand':
            if (claim or item['observed_perception']) and (
                    source['evidence_status'] != 'current' or finding != 'supports'):
                issues.append('brand_claim_needs_evidence')
            if item['watch_state'] != 'unknown' and source['evidence_status'] != 'current':
                issues.append('brand_watch_needs_evidence')
        if kind == 'marketing':
            if result_reported and (source['evidence_status'] != 'current' or finding != 'supports'):
                issues.append('marketing_result_needs_evidence')
            if item['contact_status'] == 'reported_basis' and source['evidence_status'] != 'current':
                issues.append('marketing_contact_needs_evidence')
            if item['stop_state'] != 'unknown' and source['evidence_status'] != 'current':
                issues.append('marketing_stop_needs_evidence')
        if kind == 'advantage' and (item['claimed_benefit'] or item['observed_difference']) and (
                source['evidence_status'] != 'current' or finding != 'supports'):
            issues.append('advantage_claim_needs_evidence')
        if kind == 'value' and item['claims'] and (source['evidence_status'] != 'current'
                or item['finding'] != 'supports' or item['test_stage'] != 'observed'):
            issues.append('claims_need_evidence')
        if kind == 'business_model' and item['network_effects'] and (
                source['evidence_status'] != 'current' or item['finding'] != 'supports'):
            issues.append('network_effects_need_evidence')
        if kind == 'market' and item['observed_demand'] and (
                source['evidence_status'] != 'current' or item['finding'] != 'supports'):
            issues.append('observed_demand_needs_evidence')
        if kind == 'competition' and any(item[key] for key in ('market_shares', 'competitor_economics', 'white_spaces')) and (
                source['evidence_status'] != 'current' or item['finding'] != 'supports'):
            issues.append('competition_claims_need_evidence')
        problem_status = None
        customer_status = None
        value_status = None
        offering_status = None
        market_status = None
        if kind == 'customer':
            problem_status = _linked_problem_status(item['problem_links'], problem_options or [])
            if problem_status != 'current':
                issues.append('problem_link_needs_review')
        if kind in {'value', 'market'}:
            customer_status = _linked_problem_status(item['customer_links'], customer_options or [])
            if customer_status != 'current':
                issues.append('customer_link_needs_review')
        if kind == 'offering':
            value_status = _linked_problem_status(item['value_links'], value_options or [])
            if value_status != 'current':
                issues.append('value_link_needs_review')
        if kind == 'business_model':
            offering_status = _linked_problem_status(item['offering_links'], offering_options or [])
            if offering_status != 'current':
                issues.append('offering_link_needs_review')
            if any(option.get('preview', {}).get('lifecycle_stage') in {'deprecating', 'retired'}
                   and any(link['id'] == option['id'] for link in item['offering_links'])
                   for option in (offering_options or [])):
                issues.append('offering_lifecycle_needs_review')
        if kind in {'competition', 'environment'}:
            market_status = _linked_problem_status(item['market_links'], market_options or [])
            if market_status != 'current':
                issues.append('market_link_needs_review')
        if errors:
            issues.append('needs_input')
        # Every reported conclusion remains a reviewable claim. "Current"
        # below means sources/links current, never independently validated.
        action = ('Review the reported contradiction before relying on this item.' if 'contradiction_reported' in issues else
                  'Resolve the mixed observations before relying on this item.' if 'mixed_findings' in issues else
                  ('Complete the scoped protection plan or choose a reported event/exercise to capture a dated observation. Do not include credentials, exploit details, customer identifiers or sensitive incident data.' if errors else
                   'Review the stated protection scope, safeguards, accountable role and recovery plan; reported events and exercises need their own current sources. No control, compliance, incident response or recovery is verified or executed.') if kind == 'security_privacy_resilience' else
                  ('Complete the arrangement scope using roles, then describe contributions, rights and unresolved terms; choose a report only for dated, sourced information.' if errors else
                   'Review the founder-described arrangement, contribution and rights summaries, change conditions and current sources with the accountable role. This does not verify legal ownership, calculate a cap table, interpret an agreement or provide legal advice.') if kind == 'ownership_rights' else
                  ('Describe the operating places, broad geography, work pattern, access needs, resources and continuity plan. Keep plans separate from dated, sourced observations; do not enter an exact private address.' if errors else
                   'Review the declared operating scope, access, resources and continuity assumptions with the accountable role. This does not calculate emissions or a footprint, verify safety or accessibility, or determine compliance.') if kind == 'physical_footprint' else
                  ('Clarify the direction, decision conditions, sequence, capacity needs and safeguards; a plan is not evidence that a transition has happened.' if errors else
                   'Review the founder-chosen direction, assumptions, dependencies and effects with the accountable role. This does not assign a lifecycle stage, forecast growth, recommend a transition or execute an exit.') if kind == 'scaling_lifecycle' else
                  ('Describe the possible obligation, jurisdiction, authoritative source, accountable role and next review; keep plans separate from dated reports.' if errors else
                    'Review the founder-maintained obligation question with the responsible human and an authoritative jurisdiction-specific source. This does not determine applicability, confirm compliance, authorize permits, submit filings or provide legal advice.') if kind == 'legal_compliance' else
                  ('Describe who may be affected, possible effects, missing perspectives, a proportionate response and what remains uncertain; do not claim verified impact.' if errors else
                   'Review possible effects and the reported response with affected people where appropriate and the accountable role. This does not assess human rights, prove positive impact, establish consent or certify a supplier.') if kind == 'ethics_impact_sustainability' else
                  ('Describe the sector, geography, activity and specialist question, then add a source, accountable role and review date.' if errors else
                   'Review this sector question with a responsible specialist and current authoritative source. Route any possible duty to legal review and material uncertainty to risk review; this does not determine requirements, assess safety, verify compliance or authorize operation.') if kind == 'industry_modules' else
                  ('Describe the venture and its included scope; the excluded boundary and geography can be clarified over time.' if errors else
                   'Review the intended venture boundary and any alternatives; this working description does not establish legal status or authorize launch.') if kind == 'venture_identity' else
                  ('Complete the core organisation plan using roles rather than names; no individual assessment or employment classification is made.' if errors else
                   'Review this team-level plan, its capacity assumptions and scoped sources with the accountable role; no workforce metrics or employment decisions are produced.') if kind == 'organisation_people' else
                  ('Complete the venture-level technology plan without including credentials, secrets or confidential detail.' if errors else
                   'Review the declared system boundaries, dependencies, operating assumptions and sources; no architecture approval, certification or system change is produced.') if kind == 'technology_architecture' else
                  ('Complete the venture-level IP and innovation plan using high-level descriptions only; do not enter confidential invention details or treat this as legal advice.' if errors else
                   'Review the venture-level innovation and IP choices with an authorised specialist; no rights status, patentability, legal clearance or filing decision is determined.') if kind == 'ip_innovation' else
                  ("Complete the initiative's purpose, owner and scope; plans and reports must remain separate." if errors else
                   'Record the reason for this priority and the capacity assumptions it depends on; no work is ranked or allocated.' if 'planning_change_priority_context_incomplete' in issues else
                   'Review intended outcomes, scope, dependencies, adoption and later benefit observations with the accountable role; closure is not proof of benefit and no work, funding or launch is authorized.') if kind == 'planning_change' else
                  ('Complete the venture-level data plan using descriptions and roles only; do not enter dataset contents or personal information.' if errors else
                   'Review data purpose, ownership, meaning, quality and lifecycle plans against their scoped sources; no dataset, access rule or retention action is executed.') if kind == 'data_knowledge' else
                  ('Complete the venture-level capability and resource plan; do not enter asset valuations or treat options as purchases.' if errors else
                   'Review capability needs, resource access, asset constraints and scoped sources with the accountable role; no valuation, ownership judgement or purchase action is produced.') if kind == 'capabilities_assets' else
                  'Review the scoped supplier report and its own sources, terms, responsibilities and fallback; no purchase, access change or certification is authorized.' if any(issue.startswith('supply_chain_') for issue in issues) else
                  'Review the independent resource, delivery and recipient-acceptance declarations and scoped quantities; no work, reservation or inventory change is executed.' if any(issue.startswith('operations_') for issue in issues) else
                  'Review the declared document version, reported control or exception and accountable response; no process, rule, automation or action is executed.' if any(issue.startswith('value_streams_') for issue in issues) else
                  'Review the record-specific acceptance restriction, withdrawal or expiry; no customer or platform account has been changed.' if {'customer_success_acceptance_restricted', 'customer_success_acceptance_withdrawn', 'customer_success_acceptance_expired'}.intersection(issues) else
                  'Review the reported customer condition, its scope and dated sources with the responsible party; no onboarding, message, recovery, renewal, offboarding or privacy operation is executed.' if any(issue.startswith('customer_success_') for issue in issues) else
                  'Review the record-specific contact or commercial approval restriction, withdrawal or expiry; no permission, agreement or payment is authorized.' if any(issue in issues for issue in (
                      'sales_contact_withdrawn', 'sales_contact_restricted', 'sales_contact_expired', 'sales_price_approval_withdrawn',
                      'sales_price_approval_restricted', 'sales_price_approval_expired', 'sales_discount_approval_withdrawn',
                      'sales_discount_approval_restricted', 'sales_discount_approval_expired')) else
                  'Review the reported agreement, payment or process condition with its owner; no record, action or transaction has been changed.' if {'sales_agreement_disputed', 'sales_agreement_withdrawn', 'sales_payment_disputed_reported', 'sales_payment_refunded_reported', 'sales_process_paused', 'sales_process_retired'}.intersection(issues) else
                  'Review the reported access restriction, withdrawal or expiry before relying on this route; no connection or distribution is authorized.' if {'channels_access_withdrawn', 'channels_access_restricted', 'channels_access_expired'}.intersection(issues) else
                  'Review the reported conflict, suspension or retirement with its responsible owner; no route, connection or response has been changed.' if {'channels_conflict_observed_reported', 'channels_conflict_mixed_reported', 'channels_route_suspended', 'channels_route_retired'}.intersection(issues) else
                  'Reconcile the reported observation date with the planned route window; dates and route state have not been changed.' if {'channels_observation_before_start', 'channels_observation_after_end'}.intersection(issues) else
                  'Review the reported contact restriction, withdrawal or expiry before relying on this activity; no contact or sending is authorized.' if {'marketing_contact_withdrawn', 'marketing_contact_restricted', 'marketing_contact_expired'}.intersection(issues) else
                  'Review the reported stop condition with its owner; the activity has not been stopped, paused or sent automatically.' if {'marketing_stop_observed_reported', 'marketing_stop_mixed_reported'}.intersection(issues) else
                  'Reconcile the reported result or completion date with the planned activity window; early completion may be legitimate and no date or state has been changed.' if {'marketing_result_before_start', 'marketing_completion_before_end'}.intersection(issues) else
                  'Review the reported abandonment condition with the decision owner; no abandonment has been executed.' if 'abandonment_condition_reported' in issues else
                  'Review the reported pivot condition with the decision owner; no pivot has been executed.' if 'pivot_condition_reported' in issues else
                  'Review the reported decision condition and its own sources before any decision.' if {'condition_observed_reported', 'condition_mixed_reported'}.intersection(issues) else
                  'Review the referenced component connections before relying on this claim or choice.' if {'dependency_needs_review', 'dependency_structure_malformed'}.intersection(issues) else
                  'Review the reported external signal and its own sources; no event or response has been independently verified.' if {'signal_observed_reported', 'signal_mixed_reported'}.intersection(issues) else
                  'Review the linked market scope and its underlying customer, problem and source conditions.' if market_status and market_status != 'current' else
                  'Review the linked offering, its reported lifecycle and the underlying promise and source conditions.' if offering_status and offering_status != 'current' else
                  'Review the linked promise and its underlying customer, problem and source conditions before relying on this offering.' if value_status and value_status != 'current' else
                  ('Check the linked people, their observations and their underlying problem before interpreting market demand.'
                   if kind == 'market' else 'Check the linked people, their observations and their underlying problem before relying on this promise.') if customer_status and customer_status != 'current' else
                  'Check the linked problem and its current evidence.' if problem_status and problem_status != 'current' else
                  'Review the reported retirement timing and the transition plan with the accountable owner.' if {'retirement_date_due', 'retirement_date_future'}.intersection(issues) else
                  'Review the estimate hierarchy and declared shared scope before using the ratios.' if 'market_estimate_hierarchy_invalid' in issues else
                  'Review the zero denominator; no ratio is defined for that comparison.' if 'market_estimate_zero_denominator' in issues else
                  'Review the incompatible comparison scopes without ranking either alternative.' if 'comparison_not_comparable' in issues else
                  'Review the warning plan, its timing and its own current sources.' if {'signal_review_due', 'signal_needs_evidence', 'signal_observation_future', 'signal_review_before_observation'}.intersection(issues) else
                  'Review the decision-condition timing and the current sources for each option and condition.' if {'condition_review_due', 'condition_needs_evidence', 'option_needs_evidence', 'condition_observation_future', 'condition_review_before_observation'}.intersection(issues) else
                  'Review the reported use restrictions, withdrawal or expiry before relying on this material; no publication is authorized.' if {'brand_permission_withdrawn', 'brand_permission_restricted', 'brand_permission_expired'}.intersection(issues) else
                  'Review the dated reported watch condition and planned response with its owner; no event is independently verified and no message has been sent.' if {'brand_watch_observed_reported', 'brand_watch_mixed_reported', 'brand_watch_review_due'}.intersection(issues) else
                  'Review this specific claim or material, its own sources and reported use conditions; desired identity is not observed reputation or permission to publish.' if any(issue.startswith('brand_') for issue in issues) else
                  'Review the declared usage, cost, charge and collection conditions separately from the monthly calculation; no payment or accounting entry has been executed.' if any(issue.startswith('economic_') for issue in issues) else
                  'Review the process or opportunity, qualification, contact conditions, approvals and reported outcomes separately; no sales action, agreement or payment is executed.' if any(issue.startswith('sales_') for issue in issues) else
                  'Review the route, access conditions, responsibilities and reported availability separately; narrative accessibility is not certification and no distribution is executed.' if any(issue.startswith('channels_') for issue in issues) else
                  'Review the activity plan, record-specific contact conditions and reported measurements separately; no campaign, consent grant or expenditure has been executed.' if any(issue.startswith('marketing_') for issue in issues) else
                  'Consider what the venture would do if this planned relationship does not go ahead; no option is ranked or checked for feasibility.' if 'external_relationships_no_agreement_alternative_needs_review' in issues else
                  'Separate the proposed strengthening actions from actual observed differences; no action has been executed.' if 'advantage_actions_not_evidence' in issues else
                  'Review the claimed benefit against current observations and the stated alternative; no advantage has been established.' if 'advantage_claim_needs_evidence' in issues else
                  'Describe the ability to use the declared resources and who else can obtain comparable benefits.' if {'advantage_ability_missing', 'advantage_rarity_context_missing'}.intersection(issues) else
                  'Challenge the copying and substitution routes, time horizon and conditions that could erode the claimed benefit.' if {'advantage_replication_context_missing', 'advantage_substitution_context_missing', 'advantage_durability_context_missing'}.intersection(issues) else
                  'Complete the comparison, separate observations and action ownership before relying on this advantage claim.' if any(issue.startswith('advantage_') for issue in issues) else
                  'Substantiate the reported claims before communicating them as established results.' if {'claim_substantiation_missing', 'claims_need_evidence'}.intersection(issues) else
                  'Collect or refresh direct observations for this item.' if 'needs_evidence' in issues else
                  'Complete the missing core details.' if errors else
                  'Review the timing and the remaining assumptions.' if issues else
                  'Review the reported finding with the accountable owner; this is not independent validation.')
        row = {'id': item['id'], 'title': item['title'], 'status': 'needs_input' if errors else 'needs_review',
               'issues': issues, 'field_errors': errors, 'next_action': action, **source}
        if problem_status is not None:
            row['problem_status'] = problem_status
        if customer_status is not None:
            row['customer_status'] = customer_status
        if value_status is not None:
            row['value_status'] = value_status
        if offering_status is not None:
            row['offering_status'] = offering_status
            row['exchange_review'] = exchange_review
        if market_estimate is not None:
            row['market_estimate'] = market_estimate
        if comparison_review is not None:
            row.update(comparison_review=comparison_review, market_status=market_status)
        if signal_review is not None:
            row.update(signal_review=signal_review, market_status=market_status)
        if option_review is not None:
            row.update(option_review=option_review, condition_review=condition_review, dependency_review=dependency_review)
        elif dependency_review is not None:
            row['dependency_review'] = dependency_review
        if brand_review is not None:
            row['brand_review'] = brand_review
        if marketing_review is not None:
            row['marketing_review'] = marketing_review
        if channels_review is not None:
            row['channels_review'] = channels_review
        if sales_review is not None:
            row['sales_review'] = sales_review
        if customer_success_review is not None:
            row['customer_success_review'] = customer_success_review
        if value_streams_review is not None:
            row['value_streams_review'] = value_streams_review
        if operations_review is not None:
            row['operations_review'] = operations_review
        if supply_chain_review is not None:
            row['supply_chain_review'] = supply_chain_review
        if quality_management_review is not None:
            row['quality_management_review'] = quality_management_review
        if performance_learning_review is not None:
            row['performance_learning_review'] = performance_learning_review
        if risk_control_review is not None:
            row['risk_control_review'] = risk_control_review
        if security_privacy_review is not None:
            row['security_privacy_review'] = security_privacy_review
        if ownership_review is not None:
            row['ownership_review'] = ownership_review
        if physical_footprint_review is not None:
            row['physical_footprint_review'] = physical_footprint_review
        if scaling_lifecycle_review is not None:
            row['scaling_lifecycle_review'] = scaling_lifecycle_review
        if legal_compliance_review is not None:
            row['legal_compliance_review'] = legal_compliance_review
        if ethics_impact_review is not None:
            row['ethics_impact_review'] = ethics_impact_review
        if industry_modules_review is not None:
            row['industry_modules_review'] = industry_modules_review
        if organisation_people_review is not None:
            row['organisation_people_review'] = organisation_people_review
        if capabilities_assets_review is not None:
            row['capabilities_assets_review'] = capabilities_assets_review
        if technology_architecture_review is not None:
            row['technology_architecture_review'] = technology_architecture_review
        if data_knowledge_review is not None:
            row['data_knowledge_review'] = data_knowledge_review
        if ip_innovation_review is not None:
            row['ip_innovation_review'] = ip_innovation_review
        if planning_change_review is not None:
            row['planning_change_review'] = planning_change_review
        if stakeholder_review is not None:
            row['stakeholder_review'] = stakeholder_review
        if external_relationship_review is not None:
            row['external_relationship_review'] = external_relationship_review
        if governance_decision_review is not None:
            row['governance_decision_review'] = governance_decision_review
        if venture_identity_review is not None:
            row['venture_identity_review'] = venture_identity_review
        if purpose_direction_review is not None:
            row['purpose_direction_review'] = purpose_direction_review
        if build_capacity_review is not None:
            row['build_capacity_review'] = build_capacity_review
        rows.append(row)
        applied.update(concepts)
    fields = {}
    if not rows:
        fields[register_key] = 'Add a first item. Unfinished answers can be saved.'
    elif any(row['field_errors'] for row in rows):
        fields[register_key] = 'Complete the missing core details; the remaining questions can be explored gradually.'
    priority = ('contradiction_reported', 'mixed_findings',
                'quality_control_needs_change', 'quality_assurance_needs_change', 'quality_improvement_needs_change',
                'supply_chain_contract_restricted', 'supply_chain_contract_terminated', 'supply_chain_contract_expired',
                'supply_chain_acceptance_rejected', 'supply_chain_acceptance_disputed', 'supply_chain_onboarding_blocked',
                'supply_chain_disruption_observed', 'supply_chain_disruption_mixed', 'supply_chain_recovery_failed',
                'supply_chain_recovery_mixed', 'supply_chain_review_due', 'supply_chain_period_ended',
                'operations_acceptance_rejected', 'operations_acceptance_disputed', 'operations_delivery_failed',
                'operations_resource_unavailable', 'operations_control_reported_failed', 'operations_control_mixed',
                'operations_maintenance_overdue', 'operations_maintenance_due', 'operations_review_due', 'operations_period_ended',
                'operations_planned_shortfall', 'operations_capacity_zero', 'operations_hours_zero',
                'value_streams_document_retired', 'value_streams_document_superseded', 'value_streams_control_reported_failed',
                'value_streams_control_mixed', 'value_streams_exception_observed_reported', 'value_streams_exception_mixed_reported',
                'value_streams_improvement_withdrawn', 'value_streams_review_due', 'value_streams_effective_period_ended',
                'customer_success_acceptance_withdrawn', 'customer_success_acceptance_restricted', 'customer_success_acceptance_expired',
                'customer_success_privacy_disputed', 'customer_success_issue_disputed', 'customer_success_activation_blocked',
                'customer_success_issue_reported_open', 'customer_success_issue_in_progress', 'customer_success_adoption_not_adopting',
                'customer_success_adoption_limited', 'customer_success_renewal_declined', 'customer_success_process_paused',
                'customer_success_process_retired', 'customer_success_review_due', 'customer_success_target_review_due',
                'brand_permission_withdrawn', 'brand_permission_restricted', 'brand_permission_expired',
                'sales_contact_withdrawn', 'sales_contact_restricted', 'sales_contact_expired',
                'sales_price_approval_withdrawn', 'sales_price_approval_restricted', 'sales_price_approval_expired',
                'sales_discount_approval_withdrawn', 'sales_discount_approval_restricted', 'sales_discount_approval_expired',
                'sales_agreement_disputed', 'sales_agreement_withdrawn', 'sales_payment_disputed_reported', 'sales_payment_refunded_reported',
                'sales_process_paused', 'sales_process_retired', 'sales_review_due',
                'channels_access_withdrawn', 'channels_access_restricted', 'channels_access_expired',
                'channels_conflict_mixed_reported', 'channels_conflict_observed_reported', 'channels_route_suspended', 'channels_route_retired',
                'channels_availability_unavailable', 'channels_availability_limited', 'channels_review_due',
                'channels_observation_before_start', 'channels_observation_after_end',
                'marketing_contact_withdrawn', 'marketing_contact_restricted', 'marketing_contact_expired',
                'marketing_stop_mixed_reported', 'marketing_stop_observed_reported', 'marketing_review_due',
                'marketing_result_before_start', 'marketing_completion_before_end',
                'brand_watch_mixed_reported', 'brand_watch_observed_reported', 'brand_watch_review_due',
                'abandonment_condition_reported', 'pivot_condition_reported',
                'condition_mixed_reported', 'condition_observed_reported', 'dependency_needs_review', 'dependency_structure_malformed',
                'industry_human_review_needed', 'industry_report_state_unresolved', 'industry_review_due', 'industry_source_missing',
                'signal_mixed_reported', 'signal_observed_reported',
                'market_link_needs_review', 'offering_link_needs_review', 'offering_lifecycle_needs_review',
                'value_link_needs_review', 'customer_link_needs_review', 'problem_link_needs_review',
                'retirement_date_due', 'retirement_date_future',
                'market_estimate_hierarchy_invalid', 'market_estimate_zero_denominator',
                'comparison_not_comparable', 'comparison_observation_future',
                'signal_review_due', 'signal_needs_evidence', 'signal_observation_future', 'signal_review_before_observation',
                'condition_review_due', 'condition_needs_evidence', 'option_needs_evidence', 'condition_observation_future', 'condition_review_before_observation',
                'brand_claim_needs_evidence', 'brand_watch_needs_evidence', 'brand_permission_unconfirmed',
                'external_relationships_no_agreement_alternative_needs_review',
                'marketing_result_needs_evidence', 'marketing_contact_needs_evidence', 'marketing_contact_status_incompatible',
                'economic_result_needs_evidence', 'economic_usage_context_missing', 'economic_cost_plus_context_missing',
                'economic_collection_context_missing', 'economic_funding_context_missing',
                'advantage_actions_not_evidence', 'advantage_claim_needs_evidence',
                'advantage_ability_missing', 'advantage_rarity_context_missing', 'advantage_replication_context_missing',
                'advantage_substitution_context_missing', 'advantage_durability_context_missing',
                'claim_substantiation_missing', 'claims_need_evidence', 'needs_evidence',
                'opportunity_window_elapsed', 'review_due', 'needs_input')
    focus = min(rows, key=lambda row: (min((priority.index(issue) for issue in row['issues'] if issue in priority), default=len(priority)), row['id'])) if rows else None
    decision = focus['next_action'] if focus else ('Describe the people, intended outcome and promise before relying on it.'
        if kind == 'value' else 'Describe what will be provided and which promise it should deliver.' if kind == 'offering'
        else 'Describe how value is created, delivered and sustained, and who participates.' if kind == 'business_model'
        else 'Describe the market, category, boundaries and segments before interpreting demand.' if kind == 'market'
        else 'Describe the stakeholder outcome, alternatives and comparison scope before drawing conclusions.' if kind == 'competition'
        else 'Describe the external context, geographic scope and time horizon before relying on it.' if kind == 'environment'
        else 'Describe the decision, its owner, the intended direction and what will not be pursued.' if kind == 'strategy'
        else 'Describe a pricing or funding arrangement and its accountable party; the monthly scenario is separate and optional.' if kind == 'economic'
        else 'Describe one specific identity, claim, material or watch plan, its intended audience and accountable party.' if kind == 'brand'
        else 'Describe one activity, its audience, objective, message, channel and responsible party before relying on its outcomes.' if kind == 'marketing'
        else 'Describe one route, its audience, offer, purpose and accountable party before relying on its access or availability.' if kind == 'channels'
        else 'Describe a commercial process or one opportunity, its audience, offer, purpose and accountable party.' if kind == 'sales'
        else 'Describe a customer-care process, scoped relationship or reported service case, its offer, intended outcome and responsible party.' if kind == 'customer_success'
        else 'Describe one scoped sourcing arrangement, partner relationship or delivery case, its counterparty, intended output and accountable party.' if kind == 'supply_chain'
        else 'Clarify the quality requirement that matters most, how it is checked, and what observation would change the approach.' if kind == 'quality_management'
        else 'Clarify the quality requirement that matters most, how it is checked, and what observation would change the approach.' if kind == 'quality_management'
        else 'Describe one operational arrangement or delivery case, its work scope, output unit, recipient and accountable party.' if kind == 'operations'
        else 'Describe one bounded process or value stream, its recipient, intended value, start, end and accountable party.' if kind == 'value_streams'
        else 'Describe which groups may be affected, what input would help, and how to respond to it.' if kind == 'stakeholders'
        else 'Describe one external organization relationship, its scope, contributions, boundaries and review; this does not establish a contract or authorize contact.' if kind == 'external_relationships'
        else 'Describe the venture scope, decision roles and review approach; plans and reports do not establish legal authority or compliance.' if kind == 'governance_decisions'
        else 'Describe the venture, its intended scope and what is explicitly outside it.' if kind == 'venture_identity'
        else 'Describe why this venture matters and the change it is working toward; principles and trade-offs can be added gradually.' if kind == 'purpose_direction'
        else 'Describe the work ahead, the capacity and constraints you have, and the support that would help; this is not a personal readiness score.' if kind == 'build_capacity'
        else 'Describe what information or service needs protection, the safeguards and responsible review role; keep plans separate from reported incidents or exercises.' if kind == 'security_privacy_resilience'
        else 'Describe the arrangement, roles and planned terms, and set a review date; reported arrangements or changes need their own date, source and interpretation limits.' if kind == 'ownership_rights'
        else 'Describe where and how the venture operates, its access and resource needs, and how physical disruption would be handled; do not enter a private address.' if kind == 'physical_footprint'
        else 'Describe the venture direction, what would change, the conditions and safeguards, and who reviews it; no growth path or transition is prescribed.' if kind == 'scaling_lifecycle'
        else 'Describe the sector, geography and activity; record the specialist question, a current source, responsible role and next review. No industry rules or determinations are supplied.' if kind == 'industry_modules'
        else 'Describe a possible obligation or question, its activity and jurisdiction, an authoritative source, an accountable role and review date; no legal conclusion is made.' if kind == 'legal_compliance'
        else 'Describe who may be affected and how, what input or safeguard is needed, and what should be reviewed; no impact is certified.' if kind == 'ethics_impact_sustainability'
        else 'Describe a first problem or customer group before relying on assumptions.')
    return {'status': 'needs_input' if fields else 'needs_review', 'decision': decision,
            'action_card': {'title': 'Review ' + (focus['title'] or 'this item') if focus else 'Add the first item',
                            'why_now': decision, 'status': 'blocked' if fields else 'ready'},
            'field_errors': fields, 'calculated_metrics': {},
            'discovery_review': {'kind': kind, 'items': rows, 'evaluated_on': today.isoformat(),
                'next_item_id': focus['id'] if focus else None, 'malformed': False, 'launch_authorized': False},
            'analysis_notes': ['Findings are founder-reported, not independently verified.',
                'Current sources do not prove demand, fit, permission, funding or safe operation.',
                'Free-text details are not automatically verified for truth or legal sufficiency.',
                *(['Relationship plans and reported states are not verified agreements, legal advice, partner approval, permission to contact, or proof of mutual benefit.'] if kind == 'external_relationships' else []),
                *(['Governance arrangements and decision records are founder-reported; this review does not establish legal authority, compliance, governance effectiveness or execution. Check applicable law and formal instruments with qualified advisers.'] if kind == 'governance_decisions' else []),
                *(['This is a founder-described working identity and scope, not a verified legal entity, registered status, public claim or authorization to launch.',
                   'Multiple candidate records are not merged or automatically ranked; choose and maintain the venture scope deliberately.'] if kind == 'venture_identity' else []),
                *(['Purpose and intended change are founder-described direction, not proof of social benefit, impact, suitability or public commitment.',
                   'This review checks whether key direction fields are present; it does not judge the quality of a mission or infer semantic alignment with other venture components.',
                   'The next architecture step is to translate this direction into outcomes and goals; no outcome or launch is authorized by this record.'] if kind == 'purpose_direction' else []),
                *(['Capacity and support are founder-reported planning context, not a readiness assessment of any person or team.',
                   'Do not enter medical, psychological, financial-account or other unnecessary sensitive personal details; record only venture-relevant constraints and support needs.',
                   'Availability, skill, support and resources are not independently verified, reserved or committed by this review.'] if kind == 'build_capacity' else []),
                *(['Use this register for high-level venture scope only; never enter credentials, security secrets, exploit instructions, customer identities or unnecessary sensitive incident details.',
                   'A planned safeguard is not evidence that it is implemented or effective. A reported event or exercise needs its own date, source and interpretation limits.',
                   'This component does not determine privacy-law compliance, certify security, receive alerts, contact people, contain an incident, activate a fallback or prove recovery. Physical/product safety and jurisdiction-specific legal duties require separate qualified review.'] if kind == 'security_privacy_resilience' else []),
                *(['Use role labels rather than personal names and keep signed instruments and identity documents out of this register. A reported arrangement or change needs its own date, current source and interpretation limits.',
                   'This review does not determine legal title, enforceability, tax treatment, voting power, control, regulatory status, agreement execution or whether funding is appropriate. Qualified legal and financial advice is required for formal arrangements.'] if kind == 'ownership_rights' else []),
                *(['Use broad geographic areas or neutral site references; do not enter exact private home addresses, individual schedules, access codes or sensitive security details.',
                   'This review does not calculate a physical, carbon or environmental footprint; verify building safety, accessibility or resource availability; or determine environmental or legal compliance. Seek qualified local review where required.'] if kind == 'physical_footprint' else []),
                *(['Lifecycle phases and growth measures are not universal; the phase shown is founder-described and is not a maturity or readiness classification.',
                   'Growth is optional and may concern outcomes beyond turnover or headcount. This review does not forecast growth, recommend a pivot, authorize financing, transfer authority, execute a wind-down or verify results. Formal legal, tax, employment, financing and transaction decisions require qualified review.'] if kind == 'scaling_lifecycle' else []),
                *(['Applicability, compliance, permits, filings and legal sufficiency are not determined or verified; all declarations are founder-reported and require responsible human review against current, jurisdiction-specific authoritative information.',
                    'This register is not legal advice and does not submit filings, authorize activity, or establish that an obligation is complete. Seek qualified legal or regulatory advice for decisions.'] if kind == 'legal_compliance' else []),
                *(['Potential effects and observations are founder-reported prompts, not a human-rights assessment, legal conclusion, assurance or certification.',
                   'Reported activities or outputs do not prove outcomes, attribution, additionality or positive impact; a response plan does not prove that harm was prevented or remedied.',
                   'Input from a person or group does not by itself establish consent, representation or support. Use appropriate, safe and accessible engagement and qualified review.'] if kind == 'ethics_impact_sustainability' else []),
                *(['This register routes sector questions only. It contains no sector rulebook and does not determine legal applicability, safety, compliance or authorization to operate.',
                   'Check current authoritative information with a qualified human specialist; record possible legal duties in Legal and regulatory obligations and material uncertainty in Risk, controls and audit.'] if kind == 'industry_modules' else []),
                *(['Recorded proof and claim substantiation do not establish advertising legality or independent validation.',
                   'Comparison and pain/benefit checks identify missing context, not semantic fit or causal proof.'] if kind == 'value' else []),
                *(['Reported operational states do not infer market introduction, growth, maturity or decline.',
                   'Lifecycle and retirement entries are descriptions, never commands to release, withdraw or delete anything.',
                   'Written warranty, guarantee, accessibility or localisation details are not verified compliance or enforceability.',
                   'Portfolio and delivery checks do not establish value fit, acceptance, allocation quality or operational readiness.'] if kind == 'offering' else []),
                *(['Exchange flows describe reported arrangements; they never initiate transfers, payments or external actions.',
                   'Funding narratives and current sources do not establish profitability, solvency, legal authority or viable network effects.',
                   'Structural checks do not verify party identity, contractual risk allocation or operational readiness.'] if kind == 'business_model' else []),
                *(['Market estimates share a founder-declared unit, geography, period and population; comparable scope is not independently verified.',
                   'Ratios use declared estimates, not observed demand, sales, revenue or probability of success.',
                   'Narrative figures and evidence counts are never converted into market amounts; separate rows are not aggregated.',
                   'No currency conversion or external market measurement is performed.'] if kind == 'market' else []),
                *(['Alternative counts count reported records only, not market shares, rankings or market coverage.',
                   'Similar and different describe founder-reported comparisons, never inferred superiority or preference.',
                   'Account-level evidence does not automatically verify each individual comparison or its declared source.',
                   'Empty answers do not establish an absence of competition or an uncontested opportunity.',
                   'Structural checks do not score competitive forces, infer elasticity or verify competitor economics.'] if kind == 'competition' else []),
                *(['Published research can be a current source for external context; it does not verify a reported event or legal obligation.',
                   'Warning signals are founder-reported watch plans and observations, not predictions or probabilities.',
                   'Each signal has its own reviewed sources; account-level sources do not verify its observation.',
                   'Reported states, dates and planned responses never execute actions, send notifications or establish compliance.',
                   'Unknown or not-observed states are not proof that an external event will not occur.'] if kind == 'environment' else []),
                *(['Selections are explicit founder-reported choices, never automatically ranked winners.',
                   'Trade-offs and foregone alternatives are qualitative; no monetary opportunity cost or optimal allocation is calculated.',
                   'Each option and decision condition has independent reviewed sources; account evidence does not verify those rows.',
                   'Observed conditions request human review; they never execute continuation, pivot or abandonment.',
                   'Dependency references reuse the owned component-connection graph; current means unchanged, not approved or independently true.'] if kind == 'strategy' else []),
                *(['Benefits, rarity, copying difficulty and durability are reported claims, not a score or competitive verdict.',
                   'Resource possession does not establish the organizational ability to use it or superiority over alternatives.',
                   'Intellectual-property, regulatory and proprietary-data statements do not establish legal validity, enforceability or lawful access.',
                   'Network membership and switching friction do not prove beneficial network effects or durable value.',
                   'Planned strengthening actions are separate from observations; none are automatically executed.',
                   'Current sources and component connections mean unchanged reviewed context, not independent verification.'] if kind == 'advantage' else []),
                *(['Arrangements are reported policies, not executed prices, payments, refunds, invoices or accounting entries.',
                   'Narrative currencies, units, discounts, taxes, commissions and funding never change the separate monthly scenario or get aggregated across arrangements.',
                   'Markup and margin are not interchangeable; declared interpretation is reviewed without deriving numbers from text.',
                   'Tax, VAT and revenue-recognition context does not establish legal or accounting compliance.',
                   'Promised funding and balances are not received cash. Current sources do not establish demand, collection or sustainability.',
                   'The platform tariff is separate; no arrangement changes provider rates, wallets or billing.'] if kind == 'economic' else []),
                *(['Desired identity is distinct from reported audience perception; no reputation score or favorable image is inferred.',
                   'Each record concerns one specific claim, material or watch plan; its sources and permission do not validate other records or every assertion within its narrative fields.',
                   'Reported permission, attribution and material connections are declarations, not legal clearance or authorization to publish.',
                   'Reported permission ends on the stated date, including today; expiry requests review and never changes the saved permission state.',
                   'Testimonial and case-study content is not generated, independently verified or published by this review.',
                   'Watch reports are manual observations, not live monitoring; review dates do not imply an incident and response plans never send messages.'] if kind == 'brand' else []),
                *(['Marketing records describe proposed activities and founder-reported observations, not independently executed or verified campaigns.',
                   'Intended audience segments do not infer sensitive traits, create lead lists or establish permission to contact individuals.',
                   'Each record has its own reviewed sources and contact conditions; no other activity supplies its evidence or permission.',
                   'Reported contact basis and scope never grant platform consent, account access, legal compliance or sending authorization.',
                   'Contact expiry is inclusive of the stated end date; dates and stop observations request review without changing activity states or executing responses.',
                   'Attribution assigns reported credit under a declared rule, not causal impact or independently observed demand.',
                   'Planned budgets and reported expenditure remain separate text: no conversion rates, acquisition costs, returns, currency conversion or economic-scenario changes are inferred.',
                   'No advertising, outreach, publication, scraping, monitoring, payment or provider action is executed.'] if kind == 'marketing' else []),
                *(['Access conditions and availability are independent founder-reported declarations, not verified rights or working distribution.',
                   'Each route has its own reviewed sources, access scope and responsible parties; another record supplies no permission or proof.',
                   'Access expiry includes the stated end date and requests review without changing saved rights or availability.',
                   'Intermediary narratives request context; they do not establish a contract, platform integration, listing or legal relationship.',
                   'Planned routes, reported use and planned responses remain distinct; dates do not execute opening, suspension, retirement or remedies.',
                   'Accessibility needs and alternatives are review inputs, never a certification or inference that physical or digital routes are accessible.',
                   'Cost and performance narratives are not summed, ranked or converted; the separate economic calculator is unchanged.',
                   'No account connection, permission change, distribution, consent grant, contact, monitoring, payment or provider action is executed.'] if kind == 'channels' else []),
                *(['A commercial process is distinct from a scoped opportunity; process states and reported opportunity outcomes do not validate each other.',
                   'Qualification is not contact consent, verified identity, willingness to pay or permission to send a proposal.',
                   'Price approval, discount approval, agreement, outcome and payment are independent record-local declarations, never platform grants or legal determinations.',
                   'Current record-level sources do not independently verify every narrative claim or supply another record with approval or permission.',
                   'Expiry includes the stated end date; expected close dates and review dates request review without changing stages or outcomes.',
                   'Forecasts, quotas, proposed terms, reported payments and compensation remain text; no probability, weighted revenue, conversion, payout or currency arithmetic is inferred.',
                   'No action is created, approved, queued or executed; no contact, consent change, signature, connection, accounting entry, payment or provider operation occurs.'] if kind == 'sales' else []),
                *(['A venture-customer relationship is distinct from the founder platform account; a service case is a manual report, not an integrated ticket.',
                   'Acceptance, activation, adoption, issues, renewal, offboarding and privacy handling are independent founder-reported declarations.',
                   'Sources and reported acceptance are record-local and never verify another customer or every narrative assertion.',
                   'Acceptance expiry includes its end date without rewriting its state. Target dates and review dates do not infer a breach, churn, incident or completion.',
                   'Health narratives are not scores; service targets are not observed performance or proof of contractual compliance.',
                   'Advocacy and reference-customer descriptions never authorize publication, contact or consent changes.',
                   'Reported export or deletion concerns only the declared operation and scope; no founder account export, deletion, recovery or session change occurs.',
                   'No onboarding, notification, reminder, support bundle, recovery, action, provider, payment or privacy operation is executed.'] if kind == 'customer_success' else []),
                *(['A process definition is reported design and scoped observations, not an executable workflow or verified map.',
                   'Input requirements, intended outputs, hand-off conditions and reported acceptance remain distinct; no order or outcome is inferred from prose.',
                   'A named reviewer and reported document version do not establish operating authority, compliance or platform permission.',
                   'Declared control effectiveness is not independently verified; control targets and metrics never become scores or calculated performance.',
                   'Automation systems, business rules, paths, URLs and expressions remain inert text; no external document or script is fetched or executed.',
                   'Improvements distinguish proposed effects from reported results without a causal or financial claim.',
                   'Period end includes the stated end date and only requests review; no state, queue, consent, notification, account or provider is changed.',
                   'Each record owns its evidence and review context; another record supplies no permission, version or proof.'] if kind == 'value_streams' else []),
                *(['Planned demand and capacity share founder-declared output units, work, resources and period; comparability is not independently verified.',
                   'Shortfall and planned load are arithmetic on declared plans, not forecasts, utilization or delivery confirmation.',
                   'Output per hour uses explicitly reported quantities and current scoped sources, not independent verification or quality measurement.',
                   'Recipient acceptance, delivery and resource availability remain separate reported facts; dates never change their states.',
                   'No work, reservation, order, inventory update, equipment operation, payment, privacy operation or notification is executed.',
                   'Rows are never aggregated and numeric values are never inferred from narrative text.'] if kind == 'operations' else []),
                *(['Selection, terms, onboarding, delivery, acceptance, offboarding, disruption and recovery are independent founder reports.',
                   'Each report uses its own reviewed sources; general context and another report do not attest an ethical claim or outcome.',
                   'Current sources mean reviewed records are unchanged, not independently verified facts or ethical certification.',
                   'Supplier and partner onboarding never changes founder accounts, external access, credentials or consent.',
                   'No purchase, payment, inventory update, account operation, notification or supplier switch is executed.',
                   'No supplier ranking, concentration percentage, resilience score or arithmetic is inferred from narrative statements.'] if kind == 'supply_chain' else []),
                *(['Quality policies and standards are venture-declared context, not confirmation of applicable requirements.',
                   'Planned prevention, performed checks, reported defects and verified corrective outcomes remain separate.',
                   'Each quality area uses its own evidence; one source does not validate another area or establish conformity.',
                   'No defect rate, capability score, certification, audit independence, release or compliance determination is inferred.'] if kind == 'quality_management' else []),
                *(['Group-level descriptions are not a complete population map; the register does not rank or profile named people.',
                   'A planned method is not evidence that engagement occurred; reported input has its own date, sources and limits.',
                   'A contact list, interview or survey alone does not establish consent, representation, support or legitimacy.',
                   'No individual-level consent is collected or inferred, and no contact or follow-up is executed.'] if kind == 'stakeholders' else [])],
            'applied_concepts': sorted(applied) if not fields else []}
