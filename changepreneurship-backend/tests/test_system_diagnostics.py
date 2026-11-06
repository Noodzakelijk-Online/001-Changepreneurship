"""Diagnostics authorization must run before any host reads or tool execution."""
from datetime import datetime, timedelta

import pytest

from src.models.assessment import User, UserSession, db
from src.routes import system_diagnostics as routes


ENDPOINTS = (
    ("GET", "/system/diagnostics/status"),
    ("POST", "/system/diagnostics/run"),
    ("GET", "/system/diagnostics/latest"),
    ("GET", "/system/diagnostics/history"),
    ("POST", "/system/diagnostics/self-heal"),
    ("GET", "/system/ai-evaluation"),
    ("GET", "/system/resources"),
)


def register(client):
    response = client.post("/api/auth/register", json={
        "username": "diagnostics_reader", "email": "diagnostics@example.test",
        "password": "SecurePass123!", "password_confirmation": "SecurePass123!",
    })
    assert response.status_code == 201
    return response.json["session_token"]


def prohibit_host_work(monkeypatch):
    def unexpected(*args, **kwargs):
        raise AssertionError("Unauthorized request reached diagnostic work")
    monkeypatch.setattr(routes.ScannerOrchestrator, "execute_diagnostics", unexpected)
    monkeypatch.setattr(routes.ScannerOrchestrator, "get_latest_report", unexpected)
    monkeypatch.setattr(routes.ScannerOrchestrator, "get_history", unexpected)
    monkeypatch.setattr(routes, "get_ai_evaluation_matrix", unexpected)
    monkeypatch.setattr(routes, "run_gopsutil_monitor", unexpected)


def assert_routes(client, status, token=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    for method, path in ENDPOINTS:
        response = client.open("/api/v1" + path, method=method, headers=headers)
        assert response.status_code == status, (path, response.json)


def test_missing_and_arbitrary_tokens_never_reach_diagnostics(client, monkeypatch):
    prohibit_host_work(monkeypatch)
    assert_routes(client, 401)
    assert_routes(client, 401, "arbitrary-nonempty-token")


def test_founder_and_expired_operator_are_denied(client, app, monkeypatch):
    token = register(client)
    with app.app_context():
        user_id = User.query.filter_by(username="diagnostics_reader").one().id
    monkeypatch.setitem(app.config, "DIAGNOSTICS_OPERATOR_USER_IDS", "")
    prohibit_host_work(monkeypatch)
    assert_routes(client, 403, token)
    monkeypatch.setitem(app.config, "DIAGNOSTICS_OPERATOR_USER_IDS", str(user_id))
    with app.app_context():
        session = UserSession.query.filter_by(session_token=token).one()
        session.expires_at = datetime.utcnow() - timedelta(seconds=1)
        db.session.commit()
    assert_routes(client, 401, token)


def test_verified_operator_can_read_history(client, app, monkeypatch):
    token = register(client)
    with app.app_context():
        user_id = User.query.filter_by(username="diagnostics_reader").one().id
    monkeypatch.setitem(app.config, "DIAGNOSTICS_OPERATOR_USER_IDS", str(user_id))
    monkeypatch.setattr(routes.ScannerOrchestrator, "get_history", lambda: [])
    response = client.get("/api/v1/system/diagnostics/history", headers={
        "Authorization": f"Bearer {token}",
    })
    assert response.status_code == 200
    assert response.json == {"history": [], "count": 0}


def test_malformed_operator_configuration_does_not_grant_access(client, app, monkeypatch):
    token = register(client)
    monkeypatch.setitem(app.config, "DIAGNOSTICS_OPERATOR_USER_IDS", [True, 1.5, -1, "bad"])
    prohibit_host_work(monkeypatch)
    assert_routes(client, 403, token)


def operator_headers(client, app, monkeypatch):
    token = register(client)
    with app.app_context():
        user_id = User.query.filter_by(username="diagnostics_reader").one().id
    monkeypatch.setitem(app.config, "DIAGNOSTICS_OPERATOR_USER_IDS", str(user_id))
    return {"Authorization": f"Bearer {token}"}


def test_latest_does_not_implicitly_run_tools(client, app, monkeypatch):
    headers = operator_headers(client, app, monkeypatch)
    prohibit_host_work(monkeypatch)
    monkeypatch.setattr(routes.ScannerOrchestrator, "get_latest_report", lambda: None)
    assert client.get("/api/v1/system/diagnostics/latest", headers=headers).status_code == 404


def test_operator_mutation_modes_are_unsupported_without_side_effects(client, app, monkeypatch):
    headers = operator_headers(client, app, monkeypatch)
    prohibit_host_work(monkeypatch)
    for path, payload in (
        ("/system/diagnostics/run", {"mode": "self_heal"}),
        ("/system/diagnostics/run", {"mode": "self_improve"}),
        ("/system/diagnostics/self-heal", {}),
    ):
        response = client.post("/api/v1" + path, json=payload, headers=headers)
        assert response.status_code == 501
        assert response.json["status"] == "not_applied"
        assert response.json["actions_taken"] == []


@pytest.mark.parametrize("payload", [[], False, 0, {"mode": []}, {"mode": {}}, {"mode": None}])
def test_invalid_mode_payload_is_400_not_an_execution(client, app, monkeypatch, payload):
    headers = operator_headers(client, app, monkeypatch)
    prohibit_host_work(monkeypatch)
    response = client.post("/api/v1/system/diagnostics/run", json=payload, headers=headers)
    assert response.status_code == 400
