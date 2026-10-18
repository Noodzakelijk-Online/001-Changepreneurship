"""Innovation/IP planning remains high-level and never determines legal status."""
from datetime import date
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import IP_INNOVATION_EVIDENCE_FIELDS, IP_INNOVATION_TOPICS, TEXT_FIELDS
from src.data.ip_innovation_concept_details import IP_INNOVATION_CONCEPT_DETAILS, IP_INNOVATION_SOURCES
from src.data.venture_knowledge_catalog import DOCUMENTED_KNOWLEDGE, VentureKnowledgeCatalog
from src.services.venture_discovery import DiscoveryRegisterError, evaluate_discovery, validate_register
from tests.test_venture_discovery import COMMON
from tests.venture_builder_client import versioned_post

PATH = '/api/v1/venture-builder/components/ip_innovation'
TOPICS = (
    'innovation_goal', 'innovation_opportunity', 'intended_beneficiary', 'commercial_use_context',
    'intangible_asset_types', 'creation_and_contribution_roles', 'existing_rights_context', 'third_party_material_use', 'open_source_or_open_content_use',
    'development_work_scope', 'partner_and_contributor_context', 'access_and_use_arrangements', 'confidentiality_and_disclosure_controls',
    'protection_options_for_expert_review', 'jurisdiction_and_market_context', 'search_or_clearance_questions', 'disclosure_timing_and_risks',
    'commercialisation_path', 'licensing_or_sharing_intent', 'cost_and_resource_assumptions', 'review_triggers', 'next_expert_question',
)


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def review_for(**answers):
    return evaluate_discovery({**COMMON, 'ip_innovation_register': {'items': [{'id': 'draft', **answers}]}},
        'ip_innovation', today=date(2026, 9, 23))


def test_ip_innovation_topics_are_progressive_and_exclude_secret_disclosures():
    assert tuple(topic for group in IP_INNOVATION_TOPICS.values() for topic in group) == TOPICS
    assert len(TOPICS) == 22 and len(IP_INNOVATION_EVIDENCE_FIELDS) == 5
    assert set(TOPICS) <= TEXT_FIELDS['ip_innovation']
    assert not {'invention_disclosure', 'secret_content', 'patentability_result', 'legal_opinion', 'ownership_finding'} & TEXT_FIELDS['ip_innovation']


def test_catalogue_exposes_five_scoped_groups_and_relations(client):
    response = client.get('/api/v1/venture-builder/components')
    assert response.status_code == 200
    component = next(row for row in response.get_json()['components'] if row['id'] == 'ip_innovation')
    register = next(row for row in component['inputs'] if row['key'] == 'ip_innovation_register')
    assert register['register_type'] == 'ip_innovation'
    assert register['dependency_connections_writable'] is True
    assert len(register['sections']) == 5


def test_reported_ip_condition_requires_its_own_dated_source():
    result = review_for(title='Innovation plan', venture_scope='Initial product', accountable_role='Product owner',
        knowledge_and_rights_state='reported_in_place', intangible_asset_types='Software and product name', review_on='2026-10-01')
    row = result['discovery_review']['items'][0]
    assert 'ip_innovation_knowledge_and_rights_needs_evidence' in row['issues']
    assert 'knowledge_and_rights_on' in row['field_errors']
    assert row['ip_innovation_review']['areas']['knowledge_and_rights']['source_review']['evidence_status'] == 'unlinked'


def test_review_does_not_determine_ownership_or_rights_or_execute_actions():
    row = review_for(title='Innovation plan', venture_scope='Initial product', accountable_role='Product owner',
        protection_and_exposure_state='planned', protection_options_for_expert_review='Discuss with qualified IP counsel', review_on='2026-10-01')['discovery_review']['items'][0]
    review = row['ip_innovation_review']
    for key in ('ownership_or_rights_determined', 'patentability_or_clearance_assessed', 'legal_advice_provided', 'filing_or_commercial_action_executed'):
        assert review[key] is False
        assert review['areas']['protection_and_exposure'][key] is False


def test_only_used_ip_concepts_are_bound_to_source_checked_private_brain():
    result = review_for(title='Innovation plan', venture_scope='Initial product', accountable_role='Product owner',
        innovation_direction_state='planned', innovation_goal='Improve a user outcome', review_on='2026-10-01')
    bound = VentureKnowledgeCatalog.bind_evaluation('ip_innovation', result)
    assert {row['knowledge_id'] for row in bound['applied_knowledge']} == {'venture_innovation_strategy'}
    assert all(row['source_references'] for row in bound['applied_knowledge'])
    assert {entry['knowledge_id'] for entry in IP_INNOVATION_CONCEPT_DETAILS} <= set(DOCUMENTED_KNOWLEDGE)
    assert 'wipo_sme_ip_strategy_checklist' in IP_INNOVATION_SOURCES


def test_private_or_invalid_ip_fields_states_and_dates_fail_closed():
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'draft', 'secret_content': 'do not store'}]}, 'ip_innovation')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'draft', 'knowledge_and_rights_state': 'protected'}]}, 'ip_innovation')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'draft', 'knowledge_and_rights_on': '2026-02-31'}]}, 'ip_innovation')


def test_real_component_write_round_trips_the_plan_and_private_review(client):
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON, 'ip_innovation_register': {'items': [{
        'id': 'plan', 'title': 'Innovation plan', 'venture_scope': 'Initial product', 'accountable_role': 'Product owner',
        'innovation_direction_state': 'planned', 'innovation_goal': 'Improve a user outcome', 'review_on': '2026-10-01'}]}}})
    assert response.status_code == 200
    body = response.get_json()
    assert body['component']['draft_inputs']['ip_innovation_register']['items'][0]['innovation_goal'] == 'Improve a user outcome'
    assert body['discovery_review']['kind'] == 'ip_innovation'
    assert body['discovery_review']['items'][0]['ip_innovation_review']['legal_advice_provided'] is False
