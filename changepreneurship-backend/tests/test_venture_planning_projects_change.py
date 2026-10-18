"""Initiative planning links intention, delivery review and later benefit evidence."""
from datetime import date
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import (
    PLANNING_CHANGE_EVIDENCE_FIELDS, PLANNING_CHANGE_TOPICS, TEXT_FIELDS,
)
from src.data.planning_change_concept_details import (
    PLANNING_CHANGE_CONCEPT_DETAILS, PLANNING_CHANGE_SOURCES,
)
from src.data.venture_knowledge_catalog import DOCUMENTED_KNOWLEDGE, VentureKnowledgeCatalog
from src.models.mvp_logic import VentureComponentRecord
from src.services.venture_discovery import DiscoveryRegisterError, evaluate_discovery, validate_register
from tests.test_venture_discovery import COMMON
from tests.venture_builder_client import versioned_post

PATH = '/api/v1/venture-builder/components/planning_projects_change'
TOPICS = tuple(topic for area in PLANNING_CHANGE_TOPICS.values() for topic in area)


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def review_for(**answers):
    return evaluate_discovery({**COMMON, 'planning_change_register': {'items': [{'id': 'draft', **answers}]}},
        'planning_change', today=date(2026, 10, 14))


def test_topics_are_progressive_and_avoid_framework_assignments():
    assert len(TOPICS) == 24
    assert len(PLANNING_CHANGE_EVIDENCE_FIELDS) == 5
    assert set(TOPICS) <= TEXT_FIELDS['planning_change']
    assert not {'framework_name', 'methodology', 'project_score', 'benefit_proven', 'launch_authorization'} & TEXT_FIELDS['planning_change']


def test_catalogue_exposes_progressive_groups_and_existing_component_relations(client):
    response = client.get('/api/v1/venture-builder/components')
    assert response.status_code == 200
    component = next(row for row in response.get_json()['components'] if row['id'] == 'planning_projects_change')
    register = next(row for row in component['inputs'] if row['key'] == 'planning_change_register')
    assert register['register_type'] == 'planning_change'
    assert register['dependency_connections_writable'] is True
    assert len(register['sections']) == 5


def test_closure_is_not_benefit_and_requires_post_handoff_owner_and_evidence():
    row = review_for(title='Customer onboarding improvement', venture_scope='Onboarding', accountable_role='Operations lead',
        initiative_state='closed', intended_outcome='Reduce setup friction', expected_benefit='Fewer support requests',
        closure_observation='Work was handed to operations', closed_on='2026-10-10',
        closure_evidence_links=[] )['discovery_review']['items'][0]
    review = row['planning_change_review']
    assert row['field_errors']['benefit_owner_after_handoff']
    assert row['field_errors']['closure_evidence_links'] if 'closure_evidence_links' in row['field_errors'] else 'planning_change_closure_needs_evidence' in row['issues']
    assert review['initiative_state'] == 'closed'
    assert review['benefit_independently_verified'] is False
    assert review['reported_benefit_observation'] is False
    assert 'finding_reason' in row['field_errors']
    assert 'observed_on' in row['field_errors']
    assert 'planning_change_closure_needs_evidence' in row['issues']


def test_reported_area_requires_separate_date_and_its_own_current_source():
    row = review_for(title='Launch a new onboarding path', venture_scope='Onboarding', accountable_role='Product owner',
        adoption_and_change_state='reported_in_place', affected_stakeholders='New customers', review_on='2026-10-20')[
            'discovery_review']['items'][0]
    assert 'planning_change_adoption_and_change_needs_evidence' in row['issues']
    assert 'adoption_and_change_observation' in row['field_errors']
    assert 'adoption_and_change_on' in row['field_errors']
    assert row['planning_change_review']['areas']['adoption_and_change']['source_review']['evidence_status'] == 'unlinked'


def test_benefit_report_is_separate_from_deliverable_and_not_independently_verified():
    row = review_for(title='Launch a new onboarding path', venture_scope='Onboarding', accountable_role='Product owner',
        intended_deliverables='Updated onboarding guide', benefit_observation='Support contacts fell in the observed cohort',
        benefit_observed_on='2026-10-10', benefit_evidence_links=[], review_on='2026-10-20')[
            'discovery_review']['items'][0]
    assert 'planning_change_benefit_needs_evidence' in row['issues']
    assert row['planning_change_review']['reported_benefit_observation'] is True
    assert row['planning_change_review']['benefit_independently_verified'] is False


def test_only_relevant_source_checked_concepts_are_bound_to_private_brain():
    result = review_for(title='Launch a new onboarding path', venture_scope='Onboarding', accountable_role='Product owner',
        adoption_and_change_state='planned', adoption_support='Offer optional guided setup', review_on='2026-10-20')
    bound = VentureKnowledgeCatalog.bind_evaluation('planning_projects_change', result)
    assert {row['knowledge_id'] for row in bound['applied_knowledge']} == {
        'venture_change_management', 'venture_change_readiness', 'venture_stakeholder_adoption',
    }
    assert all(row['source_references'] for row in bound['applied_knowledge'])
    assert {entry['knowledge_id'] for entry in PLANNING_CHANGE_CONCEPT_DETAILS} <= set(DOCUMENTED_KNOWLEDGE)
    assert {'pmi_benefits_realization', 'pmi_governance', 'pmi_benefit_lifecycle'} <= set(PLANNING_CHANGE_SOURCES)


def test_milestone_and_benefit_concept_aliases_bind_to_their_documented_ids():
    result = review_for(title='Improve onboarding', venture_scope='Customer onboarding', accountable_role='Product owner',
        intended_deliverables='A revised setup guide', benefit_observation='Support requests changed',
        benefit_observed_on='2026-10-10', review_on='2026-10-20')
    assert {'milestone', 'goal'} <= set(result['applied_concepts'])
    bound = VentureKnowledgeCatalog.bind_evaluation('planning_projects_change', result)
    assert {'milestone', 'goal'} <= {entry['knowledge_id'] for entry in bound['applied_knowledge']}


def test_priority_review_uses_existing_rationale_and_capacity_prompts_without_framework_leak():
    incomplete = review_for(title='Improve customer onboarding', venture_scope='Onboarding', accountable_role='Product owner',
        sequence_and_timing='After the billing update')
    row = incomplete['discovery_review']['items'][0]
    review = row['planning_change_review']
    assert row['next_action'] == (
        'Record the reason for this priority and the capacity assumptions it depends on; no work is ranked or allocated.'
    )
    assert review['decision_context_review'] == {
        'priority_rationale_recorded': False,
        'capacity_assumptions_recorded': False,
        'work_ranked_or_allocated': False,
    }
    assert 'behavioral_economics_bounded_rationality' in incomplete['applied_concepts']
    assert not any('bounded rationality' in str(value).lower() or 'framework' in str(value).lower()
                   for value in (row['next_action'], review))

    complete = review_for(title='Improve customer onboarding', venture_scope='Onboarding', accountable_role='Product owner',
        priority_rationale='This removes a current onboarding blocker',
        capacity_assumptions='One product owner for two days', sequence_and_timing='After the billing update')
    complete_row = complete['discovery_review']['items'][0]
    complete_review = complete_row['planning_change_review']['decision_context_review']
    assert complete_review == {
        'priority_rationale_recorded': True,
        'capacity_assumptions_recorded': True,
        'work_ranked_or_allocated': False,
    }
    assert 'planning_change_priority_context_incomplete' not in complete_row['issues']
    assert 'behavioral_economics_bounded_rationality' in complete['applied_concepts']
    bound = VentureKnowledgeCatalog.bind_evaluation('planning_projects_change', complete)
    assert 'behavioral_economics_bounded_rationality' in {
        entry['knowledge_id'] for entry in bound['applied_knowledge']
    }


def test_invalid_private_fields_states_and_dates_fail_closed():
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'draft', 'framework_name': 'Benefits realization'}]}, 'planning_change')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'draft', 'initiative_state': 'approved'}]}, 'planning_change')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'draft', 'benefit_observed_on': '2026-02-31'}]}, 'planning_change')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'draft', 'benefit_observed_on': 20261014}]}, 'planning_change')


def test_component_write_persists_founder_plan_and_private_review(client):
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON, 'planning_change_register': {'items': [{
        'id': 'plan', 'title': 'Improve customer onboarding', 'venture_scope': 'Onboarding', 'accountable_role': 'Product owner',
        'purpose_and_benefit_state': 'planned', 'intended_outcome': 'Reduce setup friction',
        'dependency_relation_ids': [], 'review_on': '2026-11-01'}]}}})
    assert response.status_code == 200
    body = response.get_json()
    assert body['component']['draft_inputs']['planning_change_register']['items'][0]['intended_outcome'] == 'Reduce setup friction'
    assert body['discovery_review']['kind'] == 'planning_change'
    review = body['discovery_review']['items'][0]['planning_change_review']
    assert review['initiative_executed'] is False
    assert review['launch_or_funding_authorized'] is False


def test_priority_context_improves_next_action_but_stays_private_inside_brain(client):
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON, 'planning_change_register': {'items': [{
        'id': 'priority', 'title': 'Improve customer onboarding', 'venture_scope': 'Onboarding',
        'accountable_role': 'Product owner', 'sequence_and_timing': 'After the billing update',
    }]}}})
    assert response.status_code == 200
    data = response.get_json()
    assert data['discovery_review']['items'][0]['next_action'] == (
        'Record the reason for this priority and the capacity assumptions it depends on; no work is ranked or allocated.'
    )
    assert 'behavioral_economics_bounded_rationality' not in str(data)
    assert 'applied_concepts' not in str(data)
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id='planning_projects_change').one()
    private_context = record.get_section('brain_context', {})
    assert 'behavioral_economics_bounded_rationality' in private_context['applied_concepts']
    assert any(item['knowledge_id'] == 'behavioral_economics_bounded_rationality'
               for item in private_context['applied_knowledge'])
