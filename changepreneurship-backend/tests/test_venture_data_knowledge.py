"""Data/knowledge planning stays descriptive, source-scoped and non-executing."""
from datetime import date
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import DATA_KNOWLEDGE_EVIDENCE_FIELDS, DATA_KNOWLEDGE_TOPICS, TEXT_FIELDS
from src.data.data_knowledge_concept_details import DATA_KNOWLEDGE_CONCEPT_DETAILS, DATA_KNOWLEDGE_SOURCES
from src.data.venture_knowledge_catalog import DOCUMENTED_KNOWLEDGE, VentureKnowledgeCatalog
from src.services.venture_discovery import DiscoveryRegisterError, evaluate_discovery, validate_register
from tests.test_venture_discovery import COMMON
from tests.venture_builder_client import versioned_post

PATH = '/api/v1/venture-builder/components/data_knowledge'
TOPICS = (
    'data_asset_scope', 'intended_data_use', 'decision_and_user_needs', 'use_boundaries',
    'data_owner_role', 'data_steward_role', 'data_decision_rights', 'shared_data_responsibilities',
    'data_definitions', 'data_model_scope', 'reference_and_master_data', 'metadata_description', 'authoritative_source',
    'quality_requirements', 'known_quality_limits', 'data_lineage', 'change_and_provenance_record', 'evidence_relationships',
    'data_creation_and_collection', 'storage_and_access_arrangement', 'sharing_and_reuse', 'retention_and_disposition',
    'knowledge_capture', 'review_triggers',
)


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def review_for(**answers):
    result = evaluate_discovery({**COMMON, 'data_knowledge_register': {'items': [{'id': 'draft', **answers}]}},
        'data_knowledge', today=date(2026, 9, 23))
    return result, result['discovery_review']['items'][0]


def test_data_topics_are_scoped_and_exclude_dataset_contents():
    actual = tuple(topic for group in DATA_KNOWLEDGE_TOPICS.values() for topic in group)
    assert actual == TOPICS and len(actual) == 24 and len(DATA_KNOWLEDGE_EVIDENCE_FIELDS) == 5
    assert set(TOPICS) <= TEXT_FIELDS['data_knowledge']
    assert not {'dataset_contents', 'personal_data', 'credentials', 'security_incident', 'retention_delete_now'} & TEXT_FIELDS['data_knowledge']


def test_catalogue_exposes_five_progressive_groups_and_existing_relations(client):
    response = client.get('/api/v1/venture-builder/components')
    assert response.status_code == 200
    component = next(row for row in response.get_json()['components'] if row['id'] == 'data_knowledge')
    register = next(row for row in component['inputs'] if row['key'] == 'data_knowledge_register')
    assert register['register_type'] == 'data_knowledge'
    assert register['dependency_connections_writable'] is True
    assert len(register['sections']) == 5


def test_reported_data_requires_its_own_dated_scoped_source():
    _, row = review_for(title='Information plan', venture_scope='First service', accountable_role='Data role',
        quality_and_traceability_state='reported_in_place', quality_requirements='Current definitions for service decisions', review_on='2026-10-01')
    assert 'data_knowledge_quality_and_traceability_needs_evidence' in row['issues']
    assert 'quality_and_traceability_on' in row['field_errors']
    assert row['data_knowledge_review']['areas']['quality_and_traceability']['source_review']['evidence_status'] == 'unlinked'


def test_review_does_not_inspect_data_score_quality_certify_or_execute():
    _, row = review_for(title='Information plan', venture_scope='First service', accountable_role='Data role',
        ownership_and_stewardship_state='planned', data_owner_role='Product role', review_on='2026-10-01')
    review = row['data_knowledge_review']
    assert review['areas']['ownership_and_stewardship']['status'] == 'planned'
    for key in ('dataset_or_personal_data_inspected', 'privacy_or_security_compliance_certified', 'data_quality_score_calculated', 'access_or_retention_action_executed'):
        assert review[key] is False
    assert row['dependency_review']['status'] == 'not_provided'


def test_invalid_private_fields_states_and_dates_fail_closed():
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'draft', 'dataset_contents': 'private'}]}, 'data_knowledge')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'draft', 'lifecycle_and_review_state': 'deleted'}]}, 'data_knowledge')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'draft', 'quality_and_traceability_on': '2026-02-31'}]}, 'data_knowledge')


def test_only_executed_data_concepts_bind_to_source_checked_private_brain():
    values = {**COMMON, 'data_knowledge_register': {'items': [{'id': 'plan', 'title': 'Data plan',
        'venture_scope': 'First service', 'accountable_role': 'Data owner role',
        'purpose_and_boundaries_state': 'planned', 'intended_data_use': 'Use summary measures to review service needs'}]}}
    result = evaluate_discovery(values, 'data_knowledge', today=date(2026, 9, 23))
    bound = VentureKnowledgeCatalog.bind_evaluation('data_knowledge', result)
    ids = {row['knowledge_id'] for row in bound['applied_knowledge']}
    assert ids == {'venture_data_architecture'}
    assert all(row['source_references'] for row in bound['applied_knowledge'])
    assert {entry['knowledge_id'] for entry in DATA_KNOWLEDGE_CONCEPT_DETAILS} <= set(DOCUMENTED_KNOWLEDGE)
    assert {'uk_data_ownership_model', 'uk_data_quality_framework', 'uk_metadata_guidance'} <= DATA_KNOWLEDGE_SOURCES.keys()


def test_real_component_write_round_trips_the_register_and_private_review(client):
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON, 'data_knowledge_register': {'items': [{
        'id': 'plan', 'title': 'Information plan', 'venture_scope': 'Initial service', 'accountable_role': 'Data role',
        'purpose_and_boundaries_state': 'planned', 'intended_data_use': 'Review service needs from aggregate records', 'review_on': '2026-10-01'}]}}})
    assert response.status_code == 200
    body = response.get_json()
    assert body['component']['draft_inputs']['data_knowledge_register']['items'][0]['intended_data_use'] == 'Review service needs from aggregate records'
    assert body['discovery_review']['kind'] == 'data_knowledge'
    assert body['discovery_review']['items'][0]['data_knowledge_review']['dataset_or_personal_data_inspected'] is False
