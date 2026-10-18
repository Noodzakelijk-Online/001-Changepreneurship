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


def _catalogue(**overrides):
    item = {
        "id": "business-plan",
        "title": "Changepreneurship business plan",
        "description": "Current strategy and operating plan.",
        "category": "Strategy",
        "kind": "Google Docs",
        "status": "current",
        "url": "https://docs.google.com/document/d/example/edit",
    }
    item.update(overrides)
    return json.dumps([item])


def test_project_resources_requires_a_valid_session(client):
    response = client.get("/api/v1/project-resources")

    assert response.status_code == 401
    assert "resources" not in response.get_json()


def test_project_resources_restricts_access_to_exact_configured_username(app, client, monkeypatch):
    monkeypatch.setenv("PROJECT_RESOURCES_ALLOWED_USERNAMES", "Noodzakelijk Online")
    monkeypatch.setenv("PROJECT_RESOURCES_CATALOG_JSON", _catalogue())
    _session_for(client, "another founder")

    response = client.get("/api/v1/project-resources")

    assert response.status_code == 403
    assert "resources" not in response.get_json()


def test_project_resources_returns_only_validated_catalogue_without_caching(app, client, monkeypatch):
    monkeypatch.setenv("PROJECT_RESOURCES_ALLOWED_USERNAMES", "Noodzakelijk Online")
    monkeypatch.setenv("PROJECT_RESOURCES_CATALOG_JSON", _catalogue())
    _session_for(client, "Noodzakelijk Online")

    response = client.get("/api/v1/project-resources")

    assert response.status_code == 200
    assert response.get_json()["resources"][0]["id"] == "business-plan"
    assert response.headers["Cache-Control"] == "private, no-store"
    assert "Cookie" in response.headers["Vary"]


def test_project_resources_default_owner_allow_list_serves_curated_catalogue(client, monkeypatch):
    monkeypatch.delenv("PROJECT_RESOURCES_ALLOWED_USERNAMES", raising=False)
    monkeypatch.delenv("PROJECT_RESOURCES_CATALOG_JSON", raising=False)
    _session_for(client, "Noodzakelijk Online")

    response = client.get("/api/v1/project-resources")

    assert response.status_code == 200
    ids = {item["id"] for item in response.get_json()["resources"]}
    assert {"business-plan", "financial-model", "project-intranet", "source-repository"} <= ids


def test_project_resources_owner_match_is_exact(client, monkeypatch):
    monkeypatch.setenv("PROJECT_RESOURCES_ALLOWED_USERNAMES", "Noodzakelijk Online")
    _session_for(client, "noodzakelijk online")

    response = client.get("/api/v1/project-resources")

    assert response.status_code == 403


def test_project_resources_fails_closed_when_catalogue_is_missing_or_invalid(client, monkeypatch):
    monkeypatch.setenv("PROJECT_RESOURCES_ALLOWED_USERNAMES", "Noodzakelijk Online")
    _session_for(client, "Noodzakelijk Online")

    for value in ("not-json", _catalogue(url="http://docs.google.com/document/d/example"),
                  _catalogue(url="https://example.com/private")):
        monkeypatch.setenv("PROJECT_RESOURCES_CATALOG_JSON", value)
        response = client.get("/api/v1/project-resources")
        assert response.status_code == 503
        assert "resources" not in response.get_json()
