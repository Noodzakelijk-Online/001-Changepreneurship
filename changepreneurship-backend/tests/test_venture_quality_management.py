"""Quality reports stay scoped, source-aware and non-certifying."""
from types import SimpleNamespace
import pytest

from src.data.discovery_fields import QUALITY_EVIDENCE_FIELDS, QUALITY_TOPICS, TEXT_FIELDS
from src.data.quality_concept_details import QUALITY_CONCEPT_DETAILS, QUALITY_SOURCES
from src.data.venture_knowledge_catalog import APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE, VentureKnowledgeCatalog
from src.models.mvp_logic import VentureComponentRecord
from src.services.venture_discovery import DiscoveryRegisterError, evaluate_discovery, validate_register
from tests.test_venture_discovery import COMMON
from tests.venture_builder_client import versioned_post

PATH = '/api/v1/venture-builder/components/quality_management'
ORIGINAL = ('quality_policy', 'quality_objectives', 'customer_requirements', 'product_service_standards', 'acceptance_criteria',
    'quality_assurance', 'quality_control', 'testing', 'verification', 'validation', 'defect_management',
    'corrective_action', 'preventive_action', 'root_cause_analysis', 'quality_audits', 'supplier_quality',
    'customer_complaints', 'continuous_improvement', 'quality_records', 'management_review')


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def review_for(**answers):
    result = evaluate_discovery({**COMMON, 'quality_management_register': {'items': [{'id': 'draft', **answers}]}},
        'quality_management', today=__import__('datetime').date(2026, 9, 23))
    return result['discovery_review']['items'][0]


def test_all_twenty_original_quality_topics_are_distinct_inputs():
    actual = tuple(topic for area in QUALITY_TOPICS.values() for topic in area)
    assert set(actual) == set(ORIGINAL)
    assert len(set(actual)) == 20
    assert set(ORIGINAL) <= TEXT_FIELDS['quality_management']
    assert len(QUALITY_EVIDENCE_FIELDS) == 5


def test_component_catalogue_exposes_reviewed_connections_for_quality_records(client):
    response = client.get('/api/v1/venture-builder/components')
    assert response.status_code == 200
    component = next(row for row in response.get_json()['components'] if row['id'] == 'quality_management')
    register = next(row for row in component['inputs'] if row['key'] == 'quality_management_register')
    assert register['dependency_connections_writable'] is True
    assert isinstance(register['dependency_options'], list)
    assert isinstance(register['dependency_malformed_count'], int)


def test_partial_quality_draft_is_not_certification_or_release_approval(client):
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'quality_management_register': {'items': [{'id': 'draft'}]}}})
    assert response.status_code == 200
    review = response.get_json()['discovery_review']['items'][0]['quality_management_review']
    assert review['status'] == 'not_provided'
    assert review['quality_management_system_certified'] is False
    assert review['requirements_confirmed'] is False
    assert review['approval_or_release_authorized'] is False
    item = response.get_json()['discovery_review']['items'][0]
    assert item['dependency_review'] == {'status': 'not_provided', 'items': []}


def test_a_plan_is_not_a_reported_quality_result():
    row = review_for(title='Release checks', quality_scope='Release process', accountable_owner='Owner',
        quality_assurance='Peer review planned', assurance_state='planned', process_controls='Two-person check')
    assert 'assurance' in row['quality_management_review']['areas']
    assert row['quality_management_review']['areas']['assurance']['status'] == 'planned'
    assert 'quality_assurance_needs_evidence' not in row['issues']
    assert row['quality_management_review']['areas']['assurance']['certification_claimed'] is False


def test_reported_effectiveness_needs_its_own_dated_source_and_keeps_claim_reviewable():
    row = review_for(title='Release checks', quality_scope='Release process', accountable_owner='Owner', review_on='2026-10-01',
        assurance_state='reported_effective', assurance_observation='Owner reports peer review was completed.', assurance_on='2026-09-20')
    assert 'quality_assurance_needs_evidence' in row['issues']
    assert 'quality_assurance_observation_incomplete' not in row['issues']
    area = row['quality_management_review']['areas']['assurance']
    assert area['source_review']['evidence_status'] == 'unlinked'
    assert area['execution_authorized'] is False


def test_invalid_quality_status_and_dates_fail_closed():
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'draft', 'assurance_state': 'approved'}]}, 'quality_management')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'draft', 'assurance_on': '2026-02-31'}]}, 'quality_management')
    row = review_for(quality_scope='Service', accountable_owner='Owner', assurance_state='not_applicable')
    assert 'quality_assurance_not_applicable_needs_reason' in row['issues']
    assert 'assurance_observation' in row['field_errors']


def test_documented_quality_concepts_have_exact_source_scope_and_component_binding():
    assert QUALITY_SOURCES['asq_quality_assurance_control']['checked_on'] == '2026-09-23'
    assert len(QUALITY_CONCEPT_DETAILS) == 2
    for detail in QUALITY_CONCEPT_DETAILS:
        assert detail['components'] == ['quality_management']
        assert detail['formula'] is None and detail['formula_status'] == 'not_applicable'
        assert detail['knowledge_id'] in APPLICATION_SCOPES['quality_management']
        assert detail['knowledge_id'] in DOCUMENTED_KNOWLEDGE
        assert DOCUMENTED_KNOWLEDGE[detail['knowledge_id']]['source_references'][0]['url'] == QUALITY_SOURCES['asq_quality_assurance_control']['url']


def test_direction_area_does_not_bind_an_undocumented_operations_concept():
    result = evaluate_discovery({**COMMON, 'quality_management_register': {'items': [{
        'id': 'direction', 'title': 'Service requirements', 'quality_scope': 'Service design',
        'accountable_owner': 'Service owner', 'quality_policy': 'Review the declared service requirements',
    }]}}, 'quality_management', today=__import__('datetime').date(2026, 9, 23))
    assert 'operations_quality' not in result['applied_concepts']
    bound = VentureKnowledgeCatalog.bind_evaluation('quality_management', result)
    assert bound['applied_knowledge'] == []


def test_assurance_and_control_concepts_bind_through_their_actual_review_areas():
    result = evaluate_discovery({**COMMON, 'quality_management_register': {'items': [{
        'id': 'assurance', 'title': 'Release checks', 'quality_scope': 'Release process',
        'accountable_owner': 'Owner', 'quality_assurance': 'Peer review planned',
        'assurance_state': 'planned', 'process_controls': 'Two-person check',
    }]}}, 'quality_management', today=__import__('datetime').date(2026, 9, 23))
    assert result['applied_concepts'] == ['quality_assurance']
    bound = VentureKnowledgeCatalog.bind_evaluation('quality_management', result)
    assert [entry['knowledge_id'] for entry in bound['applied_knowledge']] == ['quality_assurance']


def test_component_compose_persists_only_the_quality_concept_for_the_active_area(client):
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'quality_management_register': {'items': [{
            'id': 'quality', 'title': 'Release checks', 'quality_scope': 'Release process',
            'accountable_owner': 'Owner', 'quality_policy': 'Review requirements before release',
            'quality_assurance': 'Peer review planned', 'assurance_state': 'planned',
            'process_controls': 'Two-person check',
        }]}}})
    assert response.status_code == 200
    body = response.get_json()
    assert 'operations_quality' not in str(body)
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id='quality_management').one()
    private_context = record.get_section('brain_context', {})
    assert private_context['applied_concepts'] == ['quality_assurance']
    assert [entry['knowledge_id'] for entry in private_context['applied_knowledge']] == ['quality_assurance']
