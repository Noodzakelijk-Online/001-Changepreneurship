"""Venture measures stay contextual, evidence-aware and non-certifying."""
from datetime import date
import json
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import PERFORMANCE_CONTEXT_FIELDS, REGISTER_KEYS, TEXT_FIELDS
from src.data.performance_concept_details import PERFORMANCE_CONCEPT_DETAILS, PERFORMANCE_SOURCES
from src.data.venture_knowledge_catalog import APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE
from src.services.venture_discovery import DiscoveryRegisterError, evaluate_discovery, validate_register
from tests.test_venture_discovery import COMMON, source
from tests.venture_builder_client import versioned_post

PATH = '/api/v1/venture-builder/components/performance_learning'


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def review_for(*, evidence_by_id=None, **answers):
    return evaluate_discovery({**COMMON, 'performance_learning_register': {'items': [{'id': 'measure', **answers}]}},
        'performance_learning', today=date(2026, 10, 14), evidence_by_id=evidence_by_id)['discovery_review']['items'][0]


def test_measure_fields_are_registered_and_component_schema_exposes_connections(client):
    assert set(PERFORMANCE_CONTEXT_FIELDS) <= TEXT_FIELDS['performance_learning']
    result = client.get('/api/v1/venture-builder/components').get_json()
    component = next(row for row in result['components'] if row['id'] == 'performance_learning')
    register = next(row for row in component['inputs'] if row['key'] == REGISTER_KEYS['performance_learning'])
    assert register['dependency_connections_writable'] is True


def test_partial_measure_is_not_a_score_or_causal_claim():
    row = review_for(title='Pilot completion', decision_question='Can participants complete the repair request?')
    review = row['performance_learning_review']
    assert review['status'] == 'needs_input'
    assert 'indicator_name' in row['field_errors']
    assert review['causality_established'] is False
    assert review['impact_verified'] is False
    assert review['individual_performance_assessed'] is False
    assert review['decision_authorized'] is False


def test_measure_plan_is_not_mistaken_for_an_observed_result():
    row = review_for(title='Pilot completion', decision_question='Can participants complete the request?',
        intended_use='Decide which flow to improve.', indicator_name='Completion reported by participants',
        operational_definition='Participants reporting a completed request.', data_source='Pilot notes',
        collection_method='Ask at the end of each pilot.', review_cadence='Monthly',
        quality_limitations='Small self-selected pilot.', privacy_boundary='No names in the summary.')
    data = row['performance_learning_review']
    assert data['reported_observation'] is False
    assert data['status'] == 'needs_review'
    assert 'performance_report_needs_evidence' not in row['issues']


def test_report_requires_definition_date_and_current_source_without_asserting_impact(client):
    record, links = source(client)
    row = review_for(evidence_by_id={record.id: record}, title='Pilot completion', decision_question='Can participants complete the request?',
        intended_use='Improve the pilot.', indicator_name='Completion reports',
        operational_definition='Participant reports completion during the pilot.', data_source='Pilot interview notes',
        collection_method='Short interview.', quality_limitations='Small group; self-reported.',
        reported_value='3 of 5 participants reported completion.', finding='supports',
        finding_reason='Three participants reported completion; the group was small.', observed_on='2026-10-10',
        evidence_links=links)
    data = row['performance_learning_review']
    assert data['reported_observation'] is True
    assert data['source_review']['evidence_status'] == 'current'
    assert data['causality_established'] is False
    assert data['impact_verified'] is False
    assert 'performance_report_needs_evidence' not in row['issues']


def test_future_observation_and_invalid_date_fail_closed():
    row = review_for(title='Measure', decision_question='What changed?', indicator_name='Requests',
        operational_definition='Count received requests.', data_source='Request log',
        reported_value='5 requests', finding_reason='Reported by owner.', observed_on='2026-10-15')
    assert 'performance_observation_future' in row['issues']
    assert 'observed_on' in row['field_errors']
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items':[{'id':'measure','observed_on':'2026-02-31'}]}, 'performance_learning')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items':[{'id':'measure','employee_performance':'Individual appraisal'}]}, 'performance_learning')


def test_exact_concepts_are_scoped_and_source_checked_without_validation_claims():
    assert PERFORMANCE_SOURCES['cdc_program_evaluation_2024']['checked_on'] == '2026-10-14'
    assert len(PERFORMANCE_CONCEPT_DETAILS) == 2
    for detail in PERFORMANCE_CONCEPT_DETAILS:
        assert detail['components'] == ['performance_learning']
        assert detail['formula'] is None
        assert detail['knowledge_id'] in APPLICATION_SCOPES['performance_learning']
        assert detail['knowledge_id'] in DOCUMENTED_KNOWLEDGE
        assert DOCUMENTED_KNOWLEDGE[detail['knowledge_id']]['source_references'][0]['url'] == PERFORMANCE_SOURCES['cdc_program_evaluation_2024']['url']
    assert {'key_performance_indicator','impact_measurement_review'} <= set(APPLICATION_SCOPES['performance_learning'])
    assert {'key_performance_indicator','impact_measurement_review'} <= set(DOCUMENTED_KNOWLEDGE)


def test_versioned_component_round_trip_preserves_measure_and_review(client):
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'performance_learning_register': {'items': [{'id':'measure','title':'Pilot completion',
            'decision_question':'Can participants complete the request?', 'indicator_name':'Completion reports',
            'operational_definition':'Participant reports completion during the pilot.', 'data_source':'Pilot notes',
            'collection_method':'Short interview.', 'review_cadence':'Monthly',
            'quality_limitations':'Small self-selected group.', 'privacy_boundary':'No names in summaries.'}]}}})
    assert response.status_code == 200
    assert response.get_json()['discovery_review']['items']
    item = response.get_json()['discovery_review']['items'][0]
    assert item['performance_learning_review']['measure_defined'] is True
    public_payload = json.dumps(response.get_json()).lower()
    assert 'applied_knowledge' not in public_payload
    assert 'knowledge_id' not in public_payload
    assert 'cdc_program_evaluation_2024' not in public_payload
    state = client.get('/api/v1/venture-builder/components').get_json()
    component = next(row for row in state['components'] if row['id'] == 'performance_learning')
    register = component['draft_inputs']['performance_learning_register']
    assert register['items'][0]['indicator_name'] == 'Completion reports'
