import json

import pytest

import src.main as main


def _assert_error_contract(response, status_code, error):
    assert response.status_code == status_code
    assert response.is_json
    assert response.json['success'] is False
    assert response.json['error'] == error
    assert isinstance(response.json['error'], str)


@pytest.mark.parametrize('path', ['/api/users', '/api/v1/users'])
def test_legacy_and_v1_errors_share_the_contract(client, path):
    response = client.get(path)

    _assert_error_contract(response, 401, 'No session token provided')


@pytest.mark.parametrize('path', ['/api', '/api/not-a-registered-route'])
def test_api_404_is_json_and_normalized(client, path):
    response = client.get(path)

    _assert_error_contract(response, 404, 'Not found')


@pytest.mark.parametrize('debug', [False, True])
def test_unhandled_api_500_is_generic_in_every_runtime_mode(app, client, monkeypatch, debug):
    def fail():
        raise RuntimeError('provider-token-must-never-reach-the-client')

    monkeypatch.setitem(app.config, 'DEBUG', debug)
    monkeypatch.setitem(app.view_functions, 'health', fail)

    response = client.get('/api/health')

    _assert_error_contract(response, 500, 'Internal server error')
    assert b'provider-token' not in response.data


def test_existing_error_fields_are_preserved(app, client, monkeypatch):
    def unavailable(*_args, **_kwargs):
        raise RuntimeError('database unavailable')

    with app.app_context():
        monkeypatch.setattr(main.db.session, 'execute', unavailable)
        response = client.get('/api/readiness')

    _assert_error_contract(response, 503, 'Service Unavailable')
    assert response.json['status'] == 'not_ready'


def test_success_and_binary_responses_are_not_rewritten(app, client, monkeypatch):
    assert client.get('/api/health').json == {'status': 'ok'}

    def binary_failure():
        return app.response_class(
            b'\x00\xff',
            status=400,
            mimetype='application/octet-stream',
        )

    monkeypatch.setitem(app.view_functions, 'health', binary_failure)
    response = client.get('/api/health')

    assert response.status_code == 400
    assert response.data == b'\x00\xff'
    assert response.mimetype == 'application/octet-stream'


def test_operator_route_inventory_is_deterministic_and_machine_readable(app):
    result = app.test_cli_runner().invoke(args=['api-contracts'])

    assert result.exit_code == 0
    inventory = json.loads(result.output)
    assert inventory['schema_version'] == 1
    assert inventory['error_envelope']['required'] == {
        'error': 'string',
        'success': False,
    }
    assert inventory['routes'] == sorted(
        inventory['routes'],
        key=lambda route: route['path'],
    )
    assert {'path': '/api/health', 'methods': ['GET']} in inventory['routes']
    assert {'path': '/api/v1/users', 'methods': ['GET', 'POST']} in inventory['routes']
