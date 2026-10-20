"""Organization relationships keep plans, reported status, evidence and legal effect distinct."""
from datetime import date
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import (
    COMPONENT_KINDS, EXTERNAL_RELATIONSHIP_EVIDENCE_FIELDS, EXTERNAL_RELATIONSHIP_TOPICS, TEXT_FIELDS, public_input,
)
from src.data.external_relationship_concept_details import EXTERNAL_RELATIONSHIP_CONCEPT_DETAILS, EXTERNAL_RELATIONSHIP_SOURCES
from src.data.venture_knowledge_catalog import DOCUMENTED_KNOWLEDGE, VentureKnowledgeCatalog
from src.services.venture_discovery import DiscoveryRegisterError, evaluate_discovery, validate_register
from tests.test_venture_discovery import COMMON
from tests.venture_builder_client import versioned_post

PATH = '/api/v1/venture-builder/components/external_relationships'


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def review_for(**answers):
    return evaluate_discovery({**COMMON, 'external_relationship_register': {'items': [{
        'id': 'partner', 'title': 'Regional university', 'counterparty_context': 'Regional university',
        'counterparty_role': 'Research collaborator', 'venture_objective': 'Validate a service concept', **answers,
    }]}}, 'external_relationships', today=date(2026, 10, 14))


def test_external_relationship_component_is_scoped_and_progressive():
    assert COMPONENT_KINDS['external_relationships'] == 'external_relationships'
    schema = public_input('external_relationships')
    assert schema['key'] == 'external_relationship_register'
    assert len(schema['sections']) == 5
    fields = {field['key'] for section in schema['sections'] for field in section['fields']}
    assert set(EXTERNAL_RELATIONSHIP_EVIDENCE_FIELDS) <= fields
    assert {'dependency_relation_ids', 'agreement_observation', 'possible_adverse_impacts'} <= fields
    assert 'alternative_if_no_agreement' in fields
    assert not {'framework_name', 'contract_text', 'partner_score', 'trust_score', 'agreement_validity', 'contact_authorized'} & TEXT_FIELDS['external_relationships']


def test_plans_and_selected_counterparties_are_not_reported_relationships():
    result = review_for(relationship_state='selected', agreement_status='planned', agreement_observation='Draft outline under discussion')
    row = result['discovery_review']['items'][0]
    review = row['external_relationship_review']
    assert review['relationship_state'] == 'selected'
    assert review['relationship_independently_verified'] is False
    assert review['legal_effect_or_validity_determined'] is False
    assert review['contact_or_agreement_executed'] is False
    assert 'external_relationships_lifecycle_needs_evidence' not in row['issues']


def test_reported_relationship_and_arrangement_need_separate_dated_sources():
    result = review_for(relationship_state='active_reported', finding_reason='An initial collaboration session was held',
        observed_on='2026-10-10', agreement_status='reported_in_effect', agreement_observation='A collaboration outline was reported',
        agreement_on='2026-10-10', review_on='2026-11-01')
    row = result['discovery_review']['items'][0]
    assert 'external_relationships_lifecycle_needs_evidence' in row['issues']
    assert 'external_relationships_agreement_needs_evidence' in row['issues']
    assert row['external_relationship_review']['legal_effect_or_validity_determined'] is False


def test_private_contract_text_unknown_states_and_invalid_dates_fail_closed():
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'partner', 'contract_text': 'Do not store agreement text'}]}, 'external_relationships')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'partner', 'relationship_state': 'approved'}]}, 'external_relationships')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'partner', 'agreement_on': '2026-02-31'}]}, 'external_relationships')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'partner', 'agreement_on': 20261014}]}, 'external_relationships')


def test_relational_knowledge_is_source_backed_and_component_scoped():
    result = review_for(contributions_and_governance_state='planned', venture_contribution='Access to a test environment',
        counterparty_contribution='Research feedback')
    bound = VentureKnowledgeCatalog.bind_evaluation('external_relationships', result)
    assert 'venture_relational_view' in {row['knowledge_id'] for row in bound['applied_knowledge']}
    assert all(row['source_references'] for row in bound['applied_knowledge'])
    assert {'venture_relational_view'} <= set(DOCUMENTED_KNOWLEDGE)
    assert {'relational_view_research', 'dyer_singh_relational_view'} <= set(EXTERNAL_RELATIONSHIP_SOURCES)


def test_possible_relationship_impact_binds_the_source_scoped_responsibility_concept():
    result = review_for(dependence_and_responsible_conduct_state='planned',
        possible_adverse_impacts='A supplier change could affect service continuity for customers.')
    bound = VentureKnowledgeCatalog.bind_evaluation('external_relationships', result)
    entry = next(item for item in bound['applied_knowledge']
        if item['knowledge_id'] == 'responsible_business_conduct')
    assert 'external_relationships' in entry['components']
    assert entry['source_references']


def test_negotiation_context_activates_only_from_explicit_no_agreement_alternative():
    generic = review_for(dependency_and_alternatives='We depend on a regional partner for access.')
    assert 'negotiation_batna' not in generic['applied_concepts']

    explicit = review_for(alternative_if_no_agreement='Use our existing internal research route.')
    row = explicit['discovery_review']['items'][0]
    bound = VentureKnowledgeCatalog.bind_evaluation('external_relationships', explicit)
    assert 'negotiation_batna' in explicit['applied_concepts']
    assert row['external_relationship_review']['no_agreement_alternative_reported'] is True
    assert row['external_relationship_review']['no_agreement_alternative_feasibility_assessed'] is False
    assert 'negotiation_batna' in {item['knowledge_id'] for item in bound['applied_knowledge']}


def test_planned_relationship_without_alternative_gets_plain_language_review_action():
    result = review_for(relationship_state='selected', agreement_status='planned')
    row = result['discovery_review']['items'][0]
    assert 'external_relationships_no_agreement_alternative_needs_review' in row['issues']
    assert 'if this planned relationship does not go ahead' in row['next_action']
    assert 'BATNA' not in row['next_action']


def test_component_write_persists_reported_plan_without_claiming_execution(client):
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON, 'external_relationship_register': {'items': [{
        'id': 'draft-partner', 'title': 'Regional university', 'counterparty_context': 'Regional university',
        'counterparty_role': 'Research collaborator', 'venture_objective': 'Validate a service concept',
        'relationship_state': 'proposed', 'agreement_status': 'planned', 'dependency_relation_ids': [],
    }]}}})
    assert response.status_code == 200
    body = response.get_json()
    item = body['component']['draft_inputs']['external_relationship_register']['items'][0]
    assert item['agreement_status'] == 'planned'
    review = body['discovery_review']['items'][0]['external_relationship_review']
    assert review['contact_or_agreement_executed'] is False
    assert review['legal_effect_or_validity_determined'] is False
