"""Organisation and culture stay aggregated, source-aware and non-classifying."""
from types import SimpleNamespace
import pytest

from src.data.discovery_fields import ORGANISATION_PEOPLE_EVIDENCE_FIELDS, ORGANISATION_PEOPLE_TOPICS, TEXT_FIELDS
from src.data.organisation_people_concept_details import ORGANISATION_PEOPLE_CONCEPT_DETAILS, ORGANISATION_PEOPLE_SOURCES
from src.data.venture_knowledge_catalog import APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE, VentureKnowledgeCatalog
from src.services.venture_discovery import DiscoveryRegisterError, evaluate_discovery, validate_register
from tests.test_venture_discovery import COMMON
from tests.venture_builder_client import versioned_post

PATH = '/api/v1/venture-builder/components/organisation_people'
ORIGINAL = ('organisation_design','teams_and_units','roles','responsibilities','job_architecture',
    'capacity_needs','hiring_approach','engagement_models','contractor_approach','onboarding','offboarding','succession_continuity',
    'learning_and_development','performance_approach','recognition_approach','reward_principles',
    'engagement','inclusion','wellbeing_principles','psychological_safety','internal_communication','culture','leadership','conflict_routes','employee_relations',
    'workforce_analytics')


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def review_for(**answers):
    result = evaluate_discovery({**COMMON, 'organisation_people_register': {'items': [{'id':'draft', **answers}]}},
        'organisation_people', today=__import__('datetime').date(2026, 9, 23))
    return result['discovery_review']['items'][0]


def test_all_original_topics_are_present_but_only_as_organization_level_inputs():
    actual = tuple(topic for group in ORGANISATION_PEOPLE_TOPICS.values() for topic in group)
    assert len(actual) == 26 and set(actual) == set(ORIGINAL)
    assert set(ORIGINAL) <= TEXT_FIELDS['organisation_people']
    assert len(ORGANISATION_PEOPLE_EVIDENCE_FIELDS) == 5
    assert not {'person_name','employee_id','health_data','salary_amount','performance_rating'} & TEXT_FIELDS['organisation_people']


def test_catalogue_exposes_existing_reviewed_connections_for_the_component(client):
    response = client.get('/api/v1/venture-builder/components')
    assert response.status_code == 200
    component = next(row for row in response.get_json()['components'] if row['id'] == 'organisation_people')
    register = next(row for row in component['inputs'] if row['key'] == 'organisation_people_register')
    assert register['register_type'] == 'organisation_people'
    assert register['dependency_connections_writable'] is True
    assert isinstance(register['dependency_options'], list)


def test_partial_plan_does_not_classify_people_or_calculate_workforce_metrics(client):
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'organisation_people_register': {'items': [{'id':'draft'}]}}})
    assert response.status_code == 200
    row = response.get_json()['discovery_review']['items'][0]
    review = row['organisation_people_review']
    assert review['status'] == 'not_provided'
    assert review['individual_records_processed'] is False
    assert review['employment_classification_made'] is False
    assert review['automated_people_decision_made'] is False
    assert review['quantitative_people_metrics_calculated'] is False
    assert row['dependency_review'] == {'status':'not_provided','items':[]}


def test_organization_plan_connects_to_internal_concepts_not_individual_records():
    row = review_for(title='Team design', organisation_scope='Delivery team', accountable_role='Founder role',
        structure_state='planned', organisation_design='Clarify work ownership', review_on='2026-10-01')
    review = row['organisation_people_review']
    assert review['status'] == 'needs_review'
    assert review['individual_records_processed'] is False
    assert row['dependency_review'] == {'status':'not_provided','items':[]}
    assert 'finding_not_established' in row['issues']


def test_brain_binds_private_structure_lens_without_exposing_framework_homework():
    values = {**COMMON, 'organisation_people_register': {'items': [{'id':'team', 'title':'Team design',
        'organisation_scope':'Delivery team', 'accountable_role':'Founder role', 'structure_state':'planned',
        'organisation_design':'Clarify work ownership'}]}}
    result = evaluate_discovery(values, 'organisation_people', today=__import__('datetime').date(2026, 9, 23))
    bound = VentureKnowledgeCatalog.bind_evaluation('organisation_people', result)
    assert result['applied_concepts'] == ['organisation_structure']
    assert bound['applied_knowledge'][0]['knowledge_id'] == 'organisation_structure'
    assert bound['applied_knowledge'][0]['source_references']
    assert 'framework' not in bound['applied_knowledge'][0]['application_scope'].lower()


def test_reported_culture_observation_needs_its_own_date_and_source():
    row = review_for(title='Team ways of working', organisation_scope='One team', accountable_role='Team lead role',
        culture_and_care_state='reported_in_place', culture='Shared working agreements',
        culture_and_care_observation='An anonymous team-level review was reported.', review_on='2026-10-01')
    assert 'organisation_people_culture_and_care_needs_evidence' in row['issues']
    assert 'culture_and_care_on' in row['field_errors']
    assert row['organisation_people_review']['areas']['culture_and_care']['source_review']['evidence_status'] == 'unlinked'


def test_person_specific_extra_fields_invalid_dates_and_unapproved_states_fail_closed():
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items':[{'id':'draft','person_name':'A'}]}, 'organisation_people')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items':[{'id':'draft','culture_and_care_state':'ranked'}]}, 'organisation_people')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items':[{'id':'draft','workforce_plan_on':'2026-02-31'}]}, 'organisation_people')


def test_source_checked_concepts_use_exact_index_rows_and_strict_scope():
    assert all(source['checked_on'] == '2026-09-23' for source in ORGANISATION_PEOPLE_SOURCES.values())
    assert len(ORGANISATION_PEOPLE_CONCEPT_DETAILS) == 6
    for detail in ORGANISATION_PEOPLE_CONCEPT_DETAILS:
        assert detail['components'] == ['organisation_people']
        assert detail['formula'] is None and detail['formula_status'] == 'not_applicable'
        assert detail['knowledge_id'] in APPLICATION_SCOPES['organisation_people']
        assert detail['knowledge_id'] in DOCUMENTED_KNOWLEDGE
        assert DOCUMENTED_KNOWLEDGE[detail['knowledge_id']]['source_index_ids'] == detail['index_ids']
