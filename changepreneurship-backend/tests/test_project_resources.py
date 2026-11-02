from datetime import datetime, timedelta
import json

from src.models.assessment import User, UserSession, db


def _session_for(client, username):
    user = User(
        username=username,
        email=f"{username.replace(' ', '.').lower()}@example.test",
        password_hash="test-only-password-hash",
    )
    db.session.add(user)
    db.session.flush()
    session = UserSession(
        user_id=user.id,
        session_token=f"test-session-{user.id}",
        expires_at=datetime.utcnow() + timedelta(hours=1),
        is_active=True,
    )
    db.session.add(session)
    db.session.commit()
    client.set_cookie("session_token", session.session_token)
    return user.id


def _catalogue(**overrides):
    return [{
        "id": "business-plan",
        "title": "Changepreneurship business plan",
        "description": "Current strategy and operating plan.",
        "category": "Strategy",
        "kind": "Google Docs",
        "status": "current",
        "url": "https://docs.google.com/document/d/example/edit",
    } | overrides]


def _configure_private_catalogue(monkeypatch, tmp_path, allowed_ids):
    catalogue_path = tmp_path / "project-resources.json"
    catalogue_path.write_text(json.dumps(_catalogue()), encoding="utf-8")
    monkeypatch.setenv("CHANGEPRENEURSHIP_RESOURCE_USER_IDS", allowed_ids)
    monkeypatch.setenv("CHANGEPRENEURSHIP_RESOURCE_CATALOGUE", str(catalogue_path))


def test_project_resources_requires_a_valid_session(client):
    response = client.get("/api/v1/project-resources")

    assert response.status_code == 401
    assert "resources" not in response.get_json()


def test_project_resources_is_registered_once(app):
    routes = [rule for rule in app.url_map.iter_rules() if rule.rule == "/api/v1/project-resources"]

    assert len(routes) == 1


def test_project_resources_is_closed_without_verified_id_allowlist(client, monkeypatch):
    monkeypatch.delenv("CHANGEPRENEURSHIP_RESOURCE_USER_IDS", raising=False)
    monkeypatch.delenv("CHANGEPRENEURSHIP_RESOURCE_CATALOGUE", raising=False)
    _session_for(client, "Noodzakelijk Online")

    response = client.get("/api/v1/project-resources")

    assert response.status_code == 403
    assert "resources" not in response.get_json()


def test_project_resources_returns_private_catalogue_for_configured_immutable_id(
    app, client, monkeypatch, tmp_path
):
    user_id = _session_for(client, "Noodzakelijk Online")
    _configure_private_catalogue(monkeypatch, tmp_path, str(user_id))

    response = client.get("/api/v1/project-resources")

    assert response.status_code == 200
    assert response.get_json()["resources"][0]["id"] == "business-plan"
    assert response.headers["Cache-Control"] == "private, no-store"
    assert "Cookie" in response.headers["Vary"]


def test_project_resources_denies_user_id_not_on_allowlist(client, monkeypatch, tmp_path):
    allowed_id = _session_for(client, "Noodzakelijk Online")
    monkeypatch.setenv("CHANGEPRENEURSHIP_RESOURCE_USER_IDS", str(allowed_id + 1))
    catalogue_path = tmp_path / "project-resources.json"
    catalogue_path.write_text(json.dumps(_catalogue()), encoding="utf-8")
    monkeypatch.setenv("CHANGEPRENEURSHIP_RESOURCE_CATALOGUE", str(catalogue_path))

    response = client.get("/api/v1/project-resources")

    assert response.status_code == 403
    assert "resources" not in response.get_json()


def test_project_resources_fails_closed_when_private_catalogue_is_missing(client, monkeypatch):
    user_id = _session_for(client, "Noodzakelijk Online")
    monkeypatch.setenv("CHANGEPRENEURSHIP_RESOURCE_USER_IDS", str(user_id))
    monkeypatch.delenv("CHANGEPRENEURSHIP_RESOURCE_CATALOGUE", raising=False)

    response = client.get("/api/v1/project-resources")

    assert response.status_code == 503
    assert "resources" not in response.get_json()


def test_project_resources_fails_closed_when_private_catalogue_is_invalid(client, monkeypatch, tmp_path):
    user_id = _session_for(client, "Noodzakelijk Online")
    monkeypatch.setenv("CHANGEPRENEURSHIP_RESOURCE_USER_IDS", str(user_id))
    catalogue_path = tmp_path / "project-resources.json"
    catalogue_path.write_text(json.dumps(_catalogue(url="https://example.com/private")), encoding="utf-8")
    monkeypatch.setenv("CHANGEPRENEURSHIP_RESOURCE_CATALOGUE", str(catalogue_path))

    response = client.get("/api/v1/project-resources")

    assert response.status_code == 503
    assert "resources" not in response.get_json()
