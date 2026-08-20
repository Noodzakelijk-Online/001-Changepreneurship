from datetime import datetime, timedelta

import pytest

from src.models.assessment import User, UserSession, db
from src.models.mvp_infrastructure import UserAction
from src.models.mvp_logic import CostEstimate, EvidenceRecord
from src.models.venture import Venture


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
        expires_at=datetime.utcnow() + timedelta(hours=1),
    ))
    db.session.commit()
    return user.id, {"Authorization": f"Bearer {token}"}


def _two_users_and_owner_venture(app):
    with app.app_context():
        owner_id, owner_headers = _user_with_session("mvp-policy-owner")
        attacker_id, attacker_headers = _user_with_session("mvp-policy-attacker")
        venture = Venture(user_id=owner_id, venture_name="Owner venture")
        db.session.add(venture)
        db.session.commit()
        return owner_id, owner_headers, attacker_id, attacker_headers, venture.id


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("post", "/api/mvp/logic/evidence", {"claim": "probe"}),
        ("get", "/api/mvp/logic/evidence", None),
        ("post", "/api/mvp/logic/evidence/guard-claim", {"claim_text": "probe"}),
        ("post", "/api/mvp/logic/assumptions", {"assumption_text": "probe"}),
        ("get", "/api/mvp/logic/assumptions", None),
        ("post", "/api/mvp/logic/founder-type", {}),
        ("post", "/api/mvp/logic/user-fit", {"text": "probe"}),
        ("post", "/api/mvp/logic/cost-estimates", {}),
        ("post", "/api/mvp/logic/spending-caps", {}),
        ("post", "/api/mvp/logic/spending-caps/check", {}),
        ("post", "/api/mvp/logic/ai-boundary/evaluate-action", {"action_payload": {}}),
        ("post", "/api/mvp/logic/professional-review/detect", {"text": "probe"}),
        ("post", "/api/mvp/logic/professional-review/check", {}),
        ("post", "/api/mvp/logic/connection-mode", {}),
        ("get", "/api/mvp/logic/connection-mode", None),
    ],
)
def test_every_caller_supplied_venture_id_requires_ownership(
    app, client, method, path, payload
):
    _owner_id, _owner_headers, _attacker_id, attacker_headers, venture_id = (
        _two_users_and_owner_venture(app)
    )
    if method == "get":
        response = client.get(
            f"{path}?venture_id={venture_id}", headers=attacker_headers
        )
    else:
        response = client.post(
            path,
            headers=attacker_headers,
            json={**payload, "venture_id": venture_id},
        )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Venture not found"


@pytest.mark.parametrize(
    ("case", "venture_id"),
    [
        ("boolean-true", True),
        ("boolean-false", False),
        ("integral-float", 1.0),
        ("fractional-float", 1.5),
        ("zero", 0),
        ("negative", -1),
        ("empty-string", ""),
        ("decimal-string", "1.0"),
        ("malformed-string", "not-an-id"),
        ("oversized-number", 2_147_483_648),
        ("oversized-string", "2147483648"),
        ("excessive-digits", "9" * 5_000),
    ],
)
def test_venture_id_must_be_a_positive_integer(app, client, case, venture_id):
    with app.app_context():
        _user_id, headers = _user_with_session(f"invalid-venture-{case}")

    response = client.post(
        "/api/mvp/logic/evidence/guard-claim",
        headers=headers,
        json={"venture_id": venture_id, "claim_text": "probe"},
    )

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "venture_id must be a positive integer",
        "success": False,
    }


def test_owner_can_create_evidence_and_use_policy_checks(app, client):
    with app.app_context():
        owner_id, owner_headers = _user_with_session("mvp-policy-valid-owner")
        venture = Venture(user_id=owner_id, venture_name="Valid owner venture")
        db.session.add(venture)
        db.session.commit()
        venture_id = venture.id

    created = client.post(
        "/api/mvp/logic/evidence",
        headers=owner_headers,
        json={
            "venture_id": venture_id,
            "claim": "Owner-validated demand",
            "evidence_strength": "strong_validation",
        },
    )
    guarded = client.post(
        "/api/mvp/logic/evidence/guard-claim",
        headers=owner_headers,
        json={"venture_id": str(venture_id), "claim_text": "validated demand"},
    )
    evaluated = client.post(
        "/api/mvp/logic/ai-boundary/evaluate-action",
        headers=owner_headers,
        json={
            "venture_id": venture_id,
            "action_payload": {"claim": "validated demand"},
        },
    )

    assert created.status_code == 201
    assert created.get_json()["evidence"]["user_id"] == owner_id
    assert guarded.status_code == 200
    assert guarded.get_json()["guard"]["allowed"] is True
    assert evaluated.status_code == 200
    assert evaluated.get_json()["ai_boundary_check"] == {
        "allowed": True,
        "violations": [],
        "rules": {},
    }


def test_cost_estimate_action_id_requires_ownership(app, client):
    owner_id, owner_headers, attacker_id, attacker_headers, venture_id = (
        _two_users_and_owner_venture(app)
    )
    with app.app_context():
        action = UserAction(
            user_id=owner_id,
            venture_id=venture_id,
            action_type="validation",
            title="Owner action",
        )
        db.session.add(action)
        db.session.commit()
        action_id = action.id

    attacked = client.post(
        "/api/mvp/logic/cost-estimates",
        headers=attacker_headers,
        json={"action_id": action_id, "estimated_direct_cost": 2},
    )
    created = client.post(
        "/api/mvp/logic/cost-estimates",
        headers=owner_headers,
        json={
            "venture_id": venture_id,
            "action_id": action_id,
            "estimated_direct_cost": 2,
        },
    )

    assert attacked.status_code == 404
    assert attacked.get_json()["error"] == "Action not found"
    assert created.status_code == 201
    assert created.get_json()["cost_estimate"]["action_id"] == action_id
    with app.app_context():
        assert CostEstimate.query.filter_by(user_id=attacker_id).count() == 0
        assert CostEstimate.query.filter_by(user_id=owner_id).count() == 1


def test_cross_user_evidence_cannot_be_injected_or_probed(app, client):
    owner_id, owner_headers, attacker_id, attacker_headers, venture_id = (
        _two_users_and_owner_venture(app)
    )
    with app.app_context():
        db.session.add(EvidenceRecord(
            user_id=owner_id,
            venture_id=venture_id,
            claim="Private owner evidence",
            evidence_strength="strong_validation",
        ))
        db.session.commit()

    injected = client.post(
        "/api/mvp/logic/evidence",
        headers=attacker_headers,
        json={
            "venture_id": venture_id,
            "claim": "Forged cross-user evidence",
            "evidence_strength": "strong_validation",
        },
    )
    probed = client.post(
        "/api/mvp/logic/evidence/guard-claim",
        headers=attacker_headers,
        json={"venture_id": venture_id, "claim_text": "probe"},
    )

    assert injected.status_code == 404
    assert probed.status_code == 404
    with app.app_context():
        assert EvidenceRecord.query.filter_by(user_id=attacker_id).count() == 0

    owner_result = client.post(
        "/api/mvp/logic/evidence/guard-claim",
        headers=owner_headers,
        json={"venture_id": venture_id, "claim_text": "Private owner evidence"},
    )
    assert owner_result.status_code == 200
    assert owner_result.get_json()["guard"]["allowed"] is True


def test_legacy_cross_user_evidence_cannot_change_owner_ai_boundary(app, client):
    owner_id, owner_headers, attacker_id, _attacker_headers, venture_id = (
        _two_users_and_owner_venture(app)
    )
    with app.app_context():
        db.session.add(EvidenceRecord(
            user_id=attacker_id,
            venture_id=venture_id,
            claim="Legacy poisoned evidence",
            evidence_strength="strong_validation",
        ))
        db.session.commit()

    guarded = client.post(
        "/api/mvp/logic/evidence/guard-claim",
        headers=owner_headers,
        json={"venture_id": venture_id, "claim_text": "validated demand"},
    )
    evaluated = client.post(
        "/api/mvp/logic/ai-boundary/evaluate-action",
        headers=owner_headers,
        json={
            "venture_id": venture_id,
            "action_payload": {"claim": "validated demand"},
        },
    )

    assert guarded.status_code == 200
    assert guarded.get_json()["guard"]["allowed"] is False
    assert evaluated.status_code == 200
    assert evaluated.get_json()["ai_boundary_check"] == {
        "allowed": False,
        "violations": ["no_validated_claims_without_evidence"],
        "rules": {
            "no_validated_claims_without_evidence": (
                "AI must downgrade unsupported claims to assumption language."
            )
        },
    }
