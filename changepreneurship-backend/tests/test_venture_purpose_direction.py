"""Founder-friendly direction capture with conservative completeness review."""
from datetime import date
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import COMPONENT_KINDS, TEXT_FIELDS, public_input
from src.data.venture_component_specs import VENTURE_COMPONENT_SPECS
from src.services.venture_discovery import DiscoveryRegisterError, evaluate_discovery, validate_register
from tests.test_venture_discovery import COMMON
from tests.venture_builder_client import versioned_post

PATH = '/api/v1/venture-builder/components/purpose_mission_vision'


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def register_for(**answers):
    return {'items': [{'id': 'direction', 'title': 'Changepreneurship', **answers}]}


def evaluate(register):
    return evaluate_discovery({**COMMON, 'purpose_direction_register': register},
                              'purpose_direction', today=date(2026, 10, 14))


def test_direction_input_is_progressive_and_connected_to_goals_without_exposing_framework_terms():
    assert COMPONENT_KINDS['purpose_mission_vision'] == 'purpose_direction'
    schema = public_input('purpose_direction')
    assert schema['key'] == 'purpose_direction_register'
    assert [section['key'] for section in schema['sections']] == [
        'why_this_matters', 'change_and_direction', 'guiding_choices', 'direction_evidence',
    ]
    fields = [field['key'] for section in schema['sections'] for field in section['fields']]
    assert len(fields) == len(set(fields))
    assert {'purpose_statement', 'intended_change', 'intended_beneficiaries', 'guiding_principles'} <= set(fields)
    assert not {'framework_name', 'methodology', 'business_motivation_model', 'theory_of_change'} & TEXT_FIELDS['purpose_direction']
    specs = {component_id: dependencies for component_id, _title, _domain, _definition, dependencies in VENTURE_COMPONENT_SPECS}
    assert 'purpose_mission_vision' in specs['goals_outcomes']


def test_direction_review_checks_presence_not_quality_or_impact():
    row = evaluate(register_for(purpose_statement='Help teams build ventures clearly',
                                intended_change='More founders can make informed venture choices'))['discovery_review']['items'][0]
    review = row['purpose_direction_review']
    assert row['field_errors'] == {}
    assert 'purpose_beneficiaries_unspecified' in row['issues']
    assert review['purpose_declared'] is True
    assert review['intended_change_declared'] is True
    assert review['purpose_quality_verified'] is False
    assert review['impact_verified'] is False
    assert review['launch_authorized'] is False


def test_direction_requires_core_intent_and_preserves_partial_drafts():
    row = evaluate(register_for(purpose_statement='A purpose without a change'))['discovery_review']['items'][0]
    assert 'intended_change' in row['field_errors']
    assert row['purpose_direction_review']['launch_authorized'] is False


def test_unknown_fields_and_oversized_answers_are_rejected():
    for row in (
        {'id': 'direction', 'title': 'Direction', 'framework_name': 'Theory of Change'},
        {'id': 'direction', 'title': 'Direction', 'purpose_statement': 'x' * 2001},
    ):
        with pytest.raises(DiscoveryRegisterError):
            validate_register({'items': [row]}, 'purpose_direction')


def test_versioned_write_and_catalogue_read_preserve_direction_and_conservative_review(client):
    register = register_for(purpose_statement='Help founders build ventures',
                            intended_change='Enable clearer, more informed venture decisions',
                            intended_beneficiaries='Founders and teams')
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON, 'purpose_direction_register': register}})
    assert response.status_code == 200
    body = response.get_json()
    assert body['component']['draft_inputs']['purpose_direction_register']['items'][0]['intended_change'] == 'Enable clearer, more informed venture decisions'
    review = body['discovery_review']['items'][0]['purpose_direction_review']
    assert review['impact_verified'] is False
    assert review['launch_authorized'] is False

    catalogue = client.get('/api/v1/venture-builder/components')
    assert catalogue.status_code == 200
    component = next(row for row in catalogue.get_json()['components'] if row['id'] == 'purpose_mission_vision')
    assert component['title'] == 'Direction and intended change'
    assert component['draft_inputs']['purpose_direction_register']['items'][0]['purpose_statement'] == 'Help founders build ventures'
