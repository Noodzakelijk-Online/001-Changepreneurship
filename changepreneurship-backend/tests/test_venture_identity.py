"""Founder-described venture identity and scope stay distinct from legal status."""
from datetime import date
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import COMPONENT_KINDS, TEXT_FIELDS, public_input
from src.services.venture_discovery import DiscoveryRegisterError, evaluate_discovery, validate_register
from tests.test_venture_discovery import COMMON
from tests.venture_builder_client import versioned_post

PATH = '/api/v1/venture-builder/components/venture_identity'


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def register_for(**answers):
    return {'items': [{'id': 'venture', 'title': 'Changepreneurship', **answers}]}


def evaluate(register):
    return evaluate_discovery({**COMMON, 'venture_identity_register': register},
                              'venture_identity', today=date(2026, 10, 14))


def test_identity_register_is_progressive_and_keeps_scope_questions_founder_facing():
    assert COMPONENT_KINDS['venture_identity'] == 'venture_identity'
    schema = public_input('venture_identity')
    assert schema['key'] == 'venture_identity_register'
    assert [section['key'] for section in schema['sections']] == [
        'venture_description', 'venture_boundaries', 'identity_evidence',
    ]
    fields = [field['key'] for section in schema['sections'] for field in section['fields']]
    assert len(fields) == len(set(fields))
    assert {'venture_description', 'included_scope', 'excluded_scope', 'geographic_scope',
            'operating_context'} <= set(fields)
    assert not {'legal_entity_status', 'registration_number', 'launch_authorized',
                'framework_name', 'methodology'} & TEXT_FIELDS['venture_identity']


def test_identity_requires_a_description_and_in_scope_boundary_but_keeps_other_context_optional():
    result = evaluate(register_for(venture_description='A tool that simplifies venture-building',
                                   included_scope='Guided venture development'))
    row = result['discovery_review']['items'][0]
    assert row['field_errors'] == {}
    assert 'venture_identity_exclusions_unclear' in row['issues']
    assert row['venture_identity_review']['included_scope_declared'] is True
    assert row['venture_identity_review']['excluded_scope_declared'] is False
    assert row['venture_identity_review']['legal_status_verified'] is False
    assert row['venture_identity_review']['launch_authorized'] is False


def test_multiple_identity_candidates_are_not_merged_or_ranked():
    register = {'items': [
        {'id': 'first', 'title': 'Option A', 'venture_description': 'A venture', 'included_scope': 'Tool'},
        {'id': 'second', 'title': 'Option B', 'venture_description': 'A venture', 'included_scope': 'Service'},
    ]}
    result = evaluate(register)
    assert all('venture_identity_multiple_candidates' in row['issues']
               for row in result['discovery_review']['items'])
    assert all(row['venture_identity_review']['launch_authorized'] is False
               for row in result['discovery_review']['items'])


def test_identity_rejects_unrecognized_fields_and_oversized_text_without_normalizing():
    for row in (
        {'id': 'venture', 'title': 'Venture', 'legal_entity_status': 'registered'},
        {'id': 'venture', 'title': 'Venture', 'venture_description': 'x' * 2001},
    ):
        with pytest.raises(DiscoveryRegisterError):
            validate_register({'items': [row]}, 'venture_identity')


def test_versioned_write_and_catalogue_read_preserve_the_venture_boundary(client):
    register = register_for(venture_description='A guided venture-building tool',
                            included_scope='Planning and evidence', excluded_scope='Legal advice',
                            geographic_scope='The Netherlands')
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON, 'venture_identity_register': register}})
    assert response.status_code == 200
    body = response.get_json()
    saved = body['component']['draft_inputs']['venture_identity_register']['items'][0]
    assert saved['included_scope'] == 'Planning and evidence'
    assert body['discovery_review']['kind'] == 'venture_identity'
    review = body['discovery_review']['items'][0]['venture_identity_review']
    assert review['legal_status_verified'] is False
    assert review['launch_authorized'] is False

    catalogue = client.get('/api/v1/venture-builder/components')
    assert catalogue.status_code == 200
    component = next(row for row in catalogue.get_json()['components'] if row['id'] == 'venture_identity')
    assert component['draft_inputs']['venture_identity_register']['items'][0]['excluded_scope'] == 'Legal advice'
