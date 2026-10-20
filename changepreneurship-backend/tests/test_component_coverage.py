from tests.venture_builder_client import versioned_post, versioned_put
from types import SimpleNamespace

import pytest

from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord


API = '/api/v1/venture-builder/components'
STATUSES = ['active_internally', 'partner_provided', 'outsourced', 'automated', 'planned', 'experimenting', 'deliberately_deferred', 'not_applicable', 'unknown']


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def component(client, identity='physical_footprint'):
    return next(row for row in client.get(API).get_json()['components'] if row['id'] == identity)


def payload(client, identity='physical_footprint', **changes):
    row = component(client, identity)
    return {'base_version': row['state'].get('version', 1), 'applicability': 'not_applicable', 'current_state': 'A fully remote service with no premises or physical delivery.', 'accountable_owner': 'Founder', **changes}


@pytest.mark.parametrize('status', STATUSES)
def test_all_nine_coverage_choices_persist_without_claiming_readiness(client, status):
    request = payload(client, applicability=status)
    response = versioned_put(client, API + '/physical_footprint/coverage', json=request)
    assert response.status_code == 200
    saved = response.get_json()['component']['state']
    assert saved['applicability'] == status
    assert saved['accountable_owner'] == 'Founder'
    assert saved['current_state'] == request['current_state']
    assert saved['version'] == request['base_version'] + 1
    assert saved['maturity_level'] == 'unknown'
    assert saved['confidence_level'] == 'low'
    db.session.remove()
    resumed = component(client)
    assert resumed['state'] == saved
    assert resumed['draft_inputs']['current_state'] == request['current_state']
    assert 'brain_context' not in str(response.get_json())


@pytest.mark.parametrize('changes', [
    {'base_version': True}, {'base_version': None}, {'base_version': '1'}, {'base_version': 0},
    {'applicability': 'complete'}, {'applicability': []}, {'current_state': ''},
    {'current_state': '   '}, {'current_state': False}, {'current_state': 'x' * 4001},
    {'accountable_owner': []}, {'accountable_owner': 'x' * 161}, {'outputs': {'injected': True}},
])
def test_invalid_coverage_requests_are_atomic(client, changes):
    before = component(client)
    response = versioned_put(client, API + '/physical_footprint/coverage', json=payload(client, **changes))
    assert response.status_code == 400
    assert response.get_json()['error_code'] == 'INVALID_COMPONENT_COVERAGE'
    assert component(client) == before


@pytest.mark.parametrize('body', [[], ['not an object'], 'text', True, 12])
def test_non_object_coverage_body_returns_safe_400(client, body):
    response = versioned_put(client, API + '/physical_footprint/coverage', json=body)
    assert response.status_code == 400


def test_stale_coverage_cannot_overwrite_a_newer_owner(client):
    first = payload(client)
    assert versioned_put(client, API + '/physical_footprint/coverage', json=first).status_code == 200
    stale = versioned_put(client, API + '/physical_footprint/coverage', json={**first, 'accountable_owner': 'Stale owner'})
    assert stale.status_code == 409
    assert component(client)['state']['accountable_owner'] == 'Founder'


def test_status_change_marks_prior_analysis_stale_and_preserves_manual_outputs(client):
    route = API + '/venture_identity'
    versioned_put(client, route, json={'outputs': {'owner_note': 'Keep this'}})
    versioned_post(client, route + '/compose', json={'inputs': {'current_state': 'Scoped idea', 'desired_state': 'Test', 'accountable_owner': 'Founder', 'key_assumption': 'Demand'}})
    current = component(client, 'venture_identity')
    response = versioned_put(client, route + '/coverage', json=payload(client, 'venture_identity', applicability='planned', current_state='Scoped idea'))
    assert response.status_code == 200
    assert current.get('last_result')
    updated = response.get_json()['component']
    assert updated['last_result']
    assert updated['analysis_review']['status'] == 'needs_review'
    assert updated['analysis_review']['changed_fields'] == ['applicability']
    assert response.get_json()['record']['outputs']['owner_note'] == 'Keep this'


def test_excluded_component_is_not_suggested_as_undefined_next_work(client):
    data = payload(client, 'venture_identity')
    assert versioned_put(client, API + '/venture_identity/coverage', json=data).status_code == 200
    assert client.get(API).get_json()['summary']['next_focus'] == 'purpose_mission_vision'


def test_foreign_and_missing_ventures_are_indistinguishable_without_mutation(client):
    from src.models.venture import Venture
    venture = Venture(user_id=92, venture_name='Private venture')
    db.session.add(venture)
    db.session.commit()
    data = payload(client)
    before = VentureComponentRecord.query.count()
    foreign = versioned_put(client, API + '/physical_footprint/coverage', json={**data, 'venture_id': venture.id})
    missing = versioned_put(client, API + '/physical_footprint/coverage', json={**data, 'venture_id': venture.id + 1000000})
    assert foreign.status_code == missing.status_code == 404
    assert foreign.get_json() == missing.get_json()
    assert VentureComponentRecord.query.count() == before


def test_unknown_component_is_404_and_coverage_requires_auth(client, monkeypatch):
    data = payload(client)
    assert versioned_put(client, API + '/unknown_component/coverage', json=data).status_code == 404
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (None, None, {'error': 'Unauthorized'}, 401))
    assert versioned_put(client, API + '/physical_footprint/coverage', json=data).status_code == 401


@pytest.mark.parametrize('exclude_all', [False, True])
def test_focus_fallback_never_suggests_an_excluded_component(client, exclude_all):
    component(client)
    for record in VentureComponentRecord.query.filter_by(user_id=91).all():
        record.maturity_level = 'defined'
        if exclude_all or record.component_id in {'performance_learning', 'risk_control_audit'}:
            record.applicability = 'not_applicable'
            record.current_state = 'Deliberate exclusion recorded for this test'
    db.session.commit()
    focus = client.get(API).get_json()['summary']['next_focus']
    assert focus is None if exclude_all else focus == 'venture_identity'
