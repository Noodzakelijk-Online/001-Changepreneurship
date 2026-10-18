"""The client may correct a reviewed source, but never rebase a stale record."""
from types import SimpleNamespace

import pytest
from sqlalchemy.orm.exc import StaleDataError

from src.services.foundation_evidence import EvidenceLinkConflict
from src.services.venture_discovery import ProblemLinkConflict
from src.services.venture_architecture_service import ComponentConflictError, VentureArchitectureService


@pytest.mark.parametrize('operation', ['compose', 'update'])
@pytest.mark.parametrize('exception,kind', [
    (EvidenceLinkConflict, 'linked_evidence'), (ProblemLinkConflict, 'linked_evidence'),
    (ComponentConflictError, 'component'), (StaleDataError, 'component')])
def test_conflict_discriminator_is_explicit_and_preserves_record_lock(client, monkeypatch, operation, exception, kind):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token',
                        lambda: (SimpleNamespace(id=91), None, None, 200))
    def conflict(*args, **kwargs):
        raise exception('Private exception detail must not reach the caller')
    monkeypatch.setattr(VentureArchitectureService, operation, conflict)
    route = '/api/v1/venture-builder/components/problem_opportunity'
    response = (client.post(route + '/compose', json={'base_version': 1, 'inputs': {}})
                if operation == 'compose' else client.put(route, json={'base_version': 1, 'inputs': {}}))
    data = response.get_json()
    assert response.status_code == 409
    assert data['error_code'] == 'VENTURE_COMPONENT_CONFLICT'
    assert data['conflict_kind'] == kind
    assert 'Private exception' not in data['error']
    if kind == 'linked_evidence':
        assert 'Refresh' in data['error'] and 'review' in data['error']
    else:
        assert 'Reload' in data['error']
