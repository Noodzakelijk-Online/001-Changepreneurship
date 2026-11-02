"""Venture capacity planning is not an assessment of the founder as a person."""
from datetime import date
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import COMPONENT_KINDS, TEXT_FIELDS, public_input
from src.data.venture_component_specs import VENTURE_COMPONENT_SPECS
from src.services.venture_discovery import DiscoveryRegisterError, evaluate_discovery, validate_register
from tests.test_venture_discovery import COMMON
from tests.venture_builder_client import versioned_post

PATH = '/api/v1/venture-builder/components/founder_readiness'


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def register_for(**answers):
    return {'items': [{'id': 'capacity', 'title': 'Next build stage', **answers}]}


def evaluate(register):
    return evaluate_discovery({**COMMON, 'build_capacity_register': register},
                              'build_capacity', today=date(2026, 10, 14))


def test_capacity_plan_is_progressive_and_founder_facing_not_a_framework_or_person_assessment():
    assert COMPONENT_KINDS['founder_readiness'] == 'build_capacity'
    schema = public_input('build_capacity')
    assert schema['key'] == 'build_capacity_register'
    assert [section['key'] for section in schema['sections']] == [
        'build_scope', 'support_and_gaps', 'readiness_conditions', 'capacity_evidence',
    ]
    fields = {field['key'] for section in schema['sections'] for field in section['fields']}
    assert {'build_scope', 'current_capacity', 'capacity_constraints', 'capability_gaps',
            'available_support', 'support_needed', 'readiness_conditions'} <= fields
    assert not {'framework_name', 'methodology', 'medical_history', 'mental_health', 'personality_score',
                'founder_readiness_score'} & TEXT_FIELDS['build_capacity']
    specs = {component_id: dependencies for component_id, _title, _domain, _definition, dependencies in VENTURE_COMPONENT_SPECS}
    assert 'venture_identity' in specs['founder_readiness']


def test_capacity_review_checks_planning_context_without_scoring_or_verifying_people():
    row = evaluate(register_for(build_scope='Prepare the next prototype',
                                current_capacity='Two part-time collaborators'))['discovery_review']['items'][0]
    review = row['build_capacity_review']
    assert row['field_errors'] == {}
    assert {'build_capacity_constraints_unspecified', 'build_capacity_gaps_unspecified',
            'build_capacity_support_unspecified'} <= set(row['issues'])
    assert review['scope_declared'] is True
    assert review['person_readiness_assessed'] is False
    assert review['capacity_verified'] is False
    assert review['launch_authorized'] is False


def test_capacity_requires_work_scope_and_available_capacity_but_keeps_draft():
    row = evaluate(register_for(build_scope='Prototype'))['discovery_review']['items'][0]
    assert 'current_capacity' in row['field_errors']
    assert row['build_capacity_review']['person_readiness_assessed'] is False


def test_capacity_rejects_unknown_fields_and_oversized_details():
    for row in (
        {'id': 'capacity', 'title': 'Plan', 'founder_readiness_score': 'ready'},
        {'id': 'capacity', 'title': 'Plan', 'current_capacity': 'x' * 2001},
    ):
        with pytest.raises(DiscoveryRegisterError):
            validate_register({'items': [row]}, 'build_capacity')


def test_versioned_save_and_catalogue_reload_preserve_the_plan_and_non_scoring_review(client):
    register = register_for(build_scope='Prepare the next prototype',
                            current_capacity='Two part-time collaborators',
                            capacity_constraints='Limited time', support_needed='Access to user feedback')
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON, 'build_capacity_register': register}})
    assert response.status_code == 200
    body = response.get_json()
    assert body['component']['draft_inputs']['build_capacity_register']['items'][0]['support_needed'] == 'Access to user feedback'
    review = body['discovery_review']['items'][0]['build_capacity_review']
    assert review['person_readiness_assessed'] is False
    assert review['capacity_verified'] is False

    catalogue = client.get('/api/v1/venture-builder/components')
    assert catalogue.status_code == 200
    component = next(row for row in catalogue.get_json()['components'] if row['id'] == 'founder_readiness')
    assert component['title'] == 'Build capacity and support'
    assert component['draft_inputs']['build_capacity_register']['items'][0]['current_capacity'] == 'Two part-time collaborators'
