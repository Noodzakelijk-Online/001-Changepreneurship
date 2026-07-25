def test_mvp_mock_routes_are_hidden_when_test_helpers_are_not_enabled(client, monkeypatch):
    monkeypatch.setenv('FLASK_ENV', 'production')
    monkeypatch.setenv('ENABLE_TEST_HELPERS', 'true')

    assert client.post('/api/mvp/actions/1/execute-mock').status_code == 404
    assert client.post('/api/mvp/external-connections/stub').status_code == 404


def test_mvp_mock_routes_remain_auth_protected_in_an_explicit_test_environment(client, monkeypatch):
    monkeypatch.setenv('FLASK_ENV', 'development')
    monkeypatch.setenv('ENABLE_TEST_HELPERS', 'true')

    assert client.post('/api/mvp/actions/1/execute-mock').status_code == 401
    assert client.post('/api/mvp/external-connections/stub').status_code == 401
