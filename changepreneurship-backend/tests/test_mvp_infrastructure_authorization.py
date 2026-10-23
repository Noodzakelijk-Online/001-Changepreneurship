from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from src.models.assessment import User, UserSession, db
from src.models.mvp_infrastructure import (
    ExternalConnection,
    FounderReadinessProfile,
    PhaseGate,
    UserAction,
)
from src.models.user_action import UserAction as CanonicalUserAction
from src.models.venture import Venture
from src.routes import mvp_infrastructure as mvp_routes
from src.services.mvp_journey_orchestrator import MVPJourneyOrchestrator


def _user_with_session(name):
    user = User(
        username=name,
        email=f"{name}@example.test",
        password_hash="hashed",
    )
    db.session.add(user)
    db.session.flush()
    token = f"{name}-token"
    db.session.add(UserSession(
        user_id=user.id,
        session_token=token,
        expires_at=datetime.now(UTC).replace(tzinfo=None) + timedelta(hours=1),
    ))
    return user, {"Authorization": f"Bearer {token}"}


def _cross_user_references(app):
    with app.app_context():
        owner, _owner_headers = _user_with_session("mvp-reference-owner")
        attacker, attacker_headers = _user_with_session("mvp-reference-attacker")
        venture = Venture(user_id=owner.id, venture_name="Private owner venture")
        connection = ExternalConnection(
            user_id=owner.id,
            platform="private-platform",
        )
        db.session.add_all([venture, connection])
        db.session.commit()
        return (
            attacker.id,
            attacker_headers,
            venture.id,
            connection.id,
        )


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("get", "/api/mvp/journey-state", {}),
        ("post", "/api/mvp/journey-state", {"create_action": True}),
        ("post", "/api/mvp/bootstrap-from-assessment", {"create_action": True}),
        ("post", "/api/mvp/readiness-profile", {"summary": "probe"}),
        ("post", "/api/mvp/decide-next-step", {"create_action": True}),
        ("post", "/api/mvp/phase-gates", {"phase_id": "market_research"}),
        (
            "post",
            "/api/mvp/actions",
            {"action_type": "manual", "title": "Cross-user probe"},
        ),
    ],
)
def test_mvp_mutations_return_the_same_404_for_foreign_and_missing_ventures(
    app,
    client,
    method,
    path,
    payload,
):
    attacker_id, attacker_headers, venture_id, _connection_id = (
        _cross_user_references(app)
    )

    if method == "get":
        foreign = client.get(
            f"{path}?venture_id={venture_id}",
            headers=attacker_headers,
        )
        missing = client.get(
            f"{path}?venture_id={venture_id + 999_999}",
            headers=attacker_headers,
        )
    else:
        foreign = client.post(
            path,
            headers=attacker_headers,
            json={**payload, "venture_id": venture_id},
        )
        missing = client.post(
            path,
            headers=attacker_headers,
            json={**payload, "venture_id": venture_id + 999_999},
        )

    assert foreign.status_code == missing.status_code == 404
    assert foreign.get_json() == missing.get_json()
    assert foreign.get_json()["error"] == "Venture not found"
    with app.app_context():
        assert FounderReadinessProfile.query.filter_by(user_id=attacker_id).count() == 0
        assert PhaseGate.query.filter_by(user_id=attacker_id).count() == 0
        assert UserAction.query.filter_by(user_id=attacker_id).count() == 0
        assert CanonicalUserAction.query.filter_by(user_id=attacker_id).count() == 0


def test_action_mutation_returns_the_same_404_for_foreign_and_missing_accounts(
    app,
    client,
):
    attacker_id, attacker_headers, _venture_id, connection_id = (
        _cross_user_references(app)
    )
    payload = {
        "action_type": "manual",
        "title": "External account probe",
    }

    foreign = client.post(
        "/api/mvp/actions",
        headers=attacker_headers,
        json={**payload, "external_account_id": connection_id},
    )
    missing = client.post(
        "/api/mvp/actions",
        headers=attacker_headers,
        json={**payload, "external_account_id": connection_id + 999_999},
    )

    assert foreign.status_code == missing.status_code == 404
    assert foreign.get_json() == missing.get_json()
    assert foreign.get_json()["error"] == "External connection not found"
    with app.app_context():
        assert UserAction.query.filter_by(user_id=attacker_id).count() == 0
        assert CanonicalUserAction.query.filter_by(user_id=attacker_id).count() == 0


def test_oversized_numeric_string_reference_returns_bounded_not_found(app, client):
    with app.app_context():
        user, headers = _user_with_session("mvp-oversized-reference")
        db.session.commit()
        user_id = user.id

    response = client.post(
        "/api/mvp/readiness-profile",
        headers=headers,
        json={"venture_id": "9" * 5000, "summary": "Must not be persisted"},
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Venture not found"
    with app.app_context():
        assert FounderReadinessProfile.query.filter_by(user_id=user_id).count() == 0


@pytest.mark.parametrize("venture_id", [0, "", False])
def test_journey_rejects_explicit_invalid_reference_values(
    app,
    client,
    venture_id,
):
    with app.app_context():
        _user, headers = _user_with_session(
            f"mvp-invalid-reference-{type(venture_id).__name__}"
        )
        db.session.commit()

    response = client.post(
        "/api/mvp/journey-state",
        headers=headers,
        json={"venture_id": venture_id},
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Venture not found"


def test_journey_state_exposes_founder_view_not_internal_framework_payload(
    app, client, monkeypatch
):
    with app.app_context():
        _user, headers = _user_with_session("mvp-founder-view-contract")
        db.session.commit()

    def internal_state(*_args, **_kwargs):
        return {
            "party_explanation": "Build your venture step by step.",
            "mvp_status": {"code": "needs_validation", "label": "Needs validation"},
            "venture": {"id": 17, "venture_name": "My venture", "secret": "private"},
            "readiness_profile": {"dimensions": {"financial_runway": {"score": 12}}},
            "founder_type": {"founder_type": "internal_classifier_code"},
            "decision": {"risk_level": "internal_risk_level", "route": "internal_route"},
            "phase_gate": {"gate_status": "internal_gate"},
            "current_action": {
                "id": 23,
                "title": "Talk to a customer",
                "approval_status": "PROPOSED",
                "action_data": {"internal": "payload"},
            },
            "next_step_card": {
                "title": "Talk to a customer",
                "why_this_now": "Learn whether the problem is real.",
                "blocked": False,
                "unlock_condition": "",
                "risk_level": "internal_risk_level",
                "primary_api_action": "/internal/route",
            },
            "evidence_summary": {
                "message": "No evidence is recorded yet.",
                "counts_by_strength": {"verified_fact": 4},
            },
            "assumption_summary": {
                "message": "One assumption needs testing.",
                "high_risk_untested": [{"private": "detail"}],
            },
            "risk_summary": {
                "is_hard_blocked": False,
                "professional_review_requirements": [{"private": "detail"}],
            },
            "mentor_recommendation": {"recommendations": [{"score": 98}]},
            "mvp_completeness": {"checks": {"has_structured_readiness_profile": True}},
        }

    monkeypatch.setattr(mvp_routes.MVPJourneyOrchestrator, "get_state", internal_state)
    response = client.get("/api/mvp/journey-state", headers=headers)

    assert response.status_code == 200
    journey = response.get_json()["journey_state"]
    assert journey["mvp_status"] == {"label": "Needs validation"}
    assert journey["venture"] == {"id": 17, "name": "My venture"}
    assert journey["current_action"] == {
        "id": 23,
        "title": "Talk to a customer",
        "approval_status": "PROPOSED",
    }
    assert journey["evidence_summary"] == {"message": "No evidence is recorded yet."}
    assert journey["risk_summary"] == {"is_hard_blocked": False}
    response_body = response.get_data(as_text=True)
    for internal_value in (
        "readiness_profile",
        "financial_runway",
        "internal_classifier_code",
        "internal_risk_level",
        "internal_route",
        "counts_by_strength",
        "professional_review_requirements",
        "primary_api_action",
        "private",
    ):
        assert internal_value not in response_body


def test_owned_venture_and_external_account_references_still_mutate(app, client):
    with app.app_context():
        owner, owner_headers = _user_with_session("mvp-owned-references")
        venture = Venture(user_id=owner.id, venture_name="Owned venture")
        connection = ExternalConnection(
            user_id=owner.id,
            platform="owned-platform",
        )
        db.session.add_all([venture, connection])
        db.session.commit()
        venture_id = venture.id
        connection_id = connection.id
        owner_id = owner.id

    readiness = client.post(
        "/api/mvp/readiness-profile",
        headers=owner_headers,
        json={"venture_id": venture_id, "summary": "Owned readiness"},
    )
    gate = client.post(
        "/api/mvp/phase-gates",
        headers=owner_headers,
        json={"venture_id": venture_id, "phase_id": "market_research"},
    )
    action = client.post(
        "/api/mvp/actions",
        headers=owner_headers,
        json={
            "venture_id": venture_id,
            "external_account_id": connection_id,
            "action_type": "manual",
            "title": "Owned action",
        },
    )

    assert readiness.status_code == 200
    assert gate.status_code == action.status_code == 201
    assert action.json["action"]["action_data"]["mvp_venture_id"] == venture_id
    assert action.json["action"]["action_data"]["mvp_external_account_id"] == connection_id
    with app.app_context():
        assert CanonicalUserAction.query.filter_by(user_id=owner_id).count() == 1
        assert UserAction.query.filter_by(user_id=owner_id).count() == 0


def test_mvp_journey_proposes_and_reuses_canonical_action(app):
    with app.app_context():
        owner, _headers = _user_with_session('mvp-canonical-journey-action')
        owner_id = owner.id
        # A canonical action may reference only an existing owned legacy
        # venture. Pre-Phase-2 legitimately has no detailed record yet.
        db.session.add(Venture(id=31, user_id=owner_id, venture_name='Pre-Phase-2 idea'))
        db.session.commit()
        orchestrator = MVPJourneyOrchestrator()
        decision = SimpleNamespace(
            next_action_type='START_PHASE',
            recommended_action_payload={'phase': 'market_research'},
            explanation='Proceed to structured market research.',
            recommended_action_title='Start market research',
            phase='market_research',
        )

        proposed = orchestrator._get_or_create_current_action(
            user_id=owner_id,
            venture_id=31,
            decision=decision,
            existing_action=None,
        )
        latest = orchestrator._latest_action(user_id=owner_id, venture_id=31)
        reused = orchestrator._get_or_create_current_action(
            user_id=owner_id,
            venture_id=31,
            decision=decision,
            existing_action=latest,
        )

        assert proposed.id == reused.id
        assert proposed.action_type == 'START_PHASE'
        assert proposed.approval_status == 'APPROVED'
        assert proposed.phase_id == 'market_research'
        assert proposed.source == 'mvp_journey'
        assert proposed.action_data['mvp_venture_id'] == 31
        assert CanonicalUserAction.query.filter_by(user_id=owner_id).count() == 1
        assert UserAction.query.filter_by(user_id=owner_id).count() == 0


@pytest.mark.parametrize(
    ("path", "target"),
    [
        ("/api/mvp/journey-state", "journey"),
        ("/api/mvp/bootstrap-from-assessment", "bootstrap"),
    ],
)
def test_unexpected_mvp_mutation_errors_redact_response_and_logs(
    app,
    client,
    monkeypatch,
    caplog,
    path,
    target,
):
    with app.app_context():
        _user, headers = _user_with_session(f"mvp-private-error-{target}")
        db.session.commit()
    private_detail = f"private-founder-payload-{target}"

    def fail(*_args, **_kwargs):
        raise RuntimeError(private_detail)

    if target == "journey":
        monkeypatch.setattr(mvp_routes.MVPJourneyOrchestrator, "get_state", fail)
    else:
        monkeypatch.setattr(mvp_routes.AssessmentToMVPAdapter, "bootstrap", fail)
    caplog.set_level("ERROR", logger=mvp_routes.__name__)

    response = client.post(path, headers=headers, json={})

    assert response.status_code == 500
    assert response.get_json()["error"] == "Internal server error"
    assert private_detail not in response.get_data(as_text=True)
    assert private_detail not in caplog.text
    assert "RuntimeError" in caplog.text
