"""Group-level stakeholder records keep input, evidence and impact distinct."""
from datetime import date

import pytest

from src.data.discovery_fields import COMPONENT_KINDS, STAKEHOLDER_EVIDENCE_FIELDS, TEXT_FIELDS, public_input
from src.data.venture_knowledge_catalog import VentureKnowledgeCatalog
from src.services.venture_discovery import DiscoveryRegisterError, evaluate_discovery, validate_register


def _evaluate(**answers):
    values = {'stakeholder_register': {'items': [{
        'id': 'community-group', 'title': 'Local residents',
        'stakeholder_group': 'People living near the proposed work',
        'venture_relationship': 'May experience construction noise',
        'possible_effect': 'Changes to access and quiet hours',
        **answers,
    }]}}
    return evaluate_discovery(values, 'stakeholders', today=date(2026, 10, 14))


def test_stakeholder_component_is_a_progressive_group_level_register():
    assert COMPONENT_KINDS['stakeholder_system'] == 'stakeholders'
    schema = public_input('stakeholders')
    assert schema['key'] == 'stakeholder_register'
    assert len(schema['sections']) == 4
    schema_fields = {field['key'] for section in schema['sections'] for field in section['fields']}
    assert set(STAKEHOLDER_EVIDENCE_FIELDS) <= schema_fields
    assert not {'framework_name', 'influence_score', 'consent_status', 'representativeness_score'} & TEXT_FIELDS['stakeholders']


def test_group_context_uses_only_source_checked_internal_knowledge():
    result = _evaluate()
    bound = VentureKnowledgeCatalog.bind_evaluation('stakeholder_system', result)
    ids = {entry['knowledge_id'] for entry in bound['applied_knowledge']}
    assert ids == {'business_human_rights', 'responsible_business_conduct'}
    assert all(entry['source_references'] for entry in bound['applied_knowledge'])
    item = result['discovery_review']['items'][0]
    assert item['stakeholder_review']['engagement_independently_verified'] is False
    assert item['stakeholder_review']['consent_established'] is False
    assert item['stakeholder_review']['representativeness_established'] is False


def test_planned_participation_does_not_claim_reported_engagement():
    result = _evaluate(engagement_state='planned', engagement_method='Optional accessible listening session')
    item = result['discovery_review']['items'][0]
    assert item['stakeholder_review']['engagement_state'] == 'planned'
    assert item['stakeholder_review']['engagement_independently_verified'] is False
    assert 'stakeholders_engagement_not_reported' in item['issues']
    assert 'meaningful_stakeholder_engagement' not in result['applied_concepts']


def test_reported_input_needs_own_method_date_sources_and_limits():
    result = _evaluate(engagement_state='reported', reported_input='Residents raised access concerns')
    item = result['discovery_review']['items'][0]
    assert item['field_errors']['engagement_method']
    assert item['field_errors']['engagement_on']
    assert 'reported_input' not in item['field_errors']
    assert 'stakeholders_engagement_needs_evidence' in item['issues']
    assert 'stakeholders_engagement_limits_missing' in item['issues']
    assert item['stakeholder_review']['consent_established'] is False


def test_invalid_private_or_lifecycle_fields_fail_closed():
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'draft', 'individual_name': 'Do not store names'}]}, 'stakeholders')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'draft', 'engagement_state': 'endorsed'}]}, 'stakeholders')
