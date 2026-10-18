from datetime import datetime, timedelta

import pytest

from src.models.assessment import User, UserSession, db
from src.models.data_consent_log import (
    CATEGORY_ACCOUNT_CONN,
    CATEGORY_OUTREACH,
    record_consent,
)
from src.models.external_connection import (
    PERM_DRAFT,
    PERM_SEND,
    STATUS_ACTIVE,
    ExternalConnection as CanonicalExternalConnection,
)
from src.models.mvp_infrastructure import ExternalConnection, UserAction
from src.models.mvp_logic import (
    ActionPermissionPolicy,
    ProfessionalReviewRequirement,
    SpendingCap,
    VentureConnectionMode,
)
from src.models.venture import Venture
from src.services.mvp_policies import AIBoundaryPolicy, SpendingCapService


def _owner_context(name):
    user = User(
        username=name,
        email=f"{name}@example.test",
        password_hash="hashed",
    )
    db.session.add(user)
    db.session.flush()
    token = f"{name}-token"
    db.session.add(
        UserSession(
            user_id=user.id,
            session_token=token,
            expires_at=datetime.utcnow() + timedelta(hours=1),
        )
    )
    venture = Venture(user_id=user.id, venture_name=f"{name} venture")
    db.session.add(venture)
    db.session.flush()
    connection = ExternalConnection(
        user_id=user.id,
        platform="email",
        connection_status="connected",
        connected_at=datetime.utcnow(),
    )
    db.session.add(connection)
    db.session.flush()
    action = UserAction(
        user_id=user.id,
        venture_id=venture.id,
        action_type="send",
        title="Send validation outreach",
        status="approved",
        external_platform="email",
        external_account_id=connection.id,
    )
    db.session.add(action)
    record_consent(user.id, CATEGORY_ACCOUNT_CONN, True)
    record_consent(user.id, CATEGORY_OUTREACH, True)
    db.session.commit()
    return (
        user.id,
        venture.id,
        action.id,
        {"Authorization": f"Bearer {token}"},
    )


@pytest.mark.parametrize(
    "payload",
    [
        {"permission_scope": "unknown"},
        {"execution_mode": "unknown"},
        {"allowed_operations": "execute"},
        {"allowed_operations": ["execute", "unknown"]},
        {
            "permission_scope": "prepare",
            "execution_mode": "external_execute",
            "allowed_operations": ["execute"],
        },
    ],
)
def test_permission_policy_rejects_invalid_or_contradictory_inputs(
    app, client, payload
):
    with app.app_context():
        _user_id, _venture_id, action_id, headers = _owner_context(
            f"policy-invalid-{len(str(payload))}"
        )

    response = client.post(
        f"/api/mvp/logic/actions/{action_id}/permission-policy",
        headers=headers,
        json=payload,
    )

    assert response.status_code == 400
    with app.app_context():
        assert ActionPermissionPolicy.query.filter_by(action_id=action_id).count() == 0


def test_permission_policy_enforces_scope_mode_operations_and_derived_effect(
    app, client
):
    with app.app_context():
        _user_id, _venture_id, action_id, headers = _owner_context(
            "policy-enforcement"
        )

    no_policy = client.get(
        f"/api/mvp/logic/actions/{action_id}/can-execute",
        headers=headers,
    )
    assert no_policy.status_code == 200
    assert no_policy.get_json()["execution_check"]["allowed"] is False

    created = client.post(
        f"/api/mvp/logic/actions/{action_id}/permission-policy",
        headers=headers,
        json={
            "permission_scope": "send",
            "execution_mode": "external_execute",
            "allowed_operations": ["execute", "send"],
        },
    )
    assert created.status_code == 201
    assert created.get_json()["permission_policy"]["requires_external_effect"] is True

    assert (
        client.get(
            f"/api/mvp/logic/actions/{action_id}/can-execute",
            headers=headers,
        ).get_json()["execution_check"]["allowed"]
        is True
    )
    assert (
        client.get(
            f"/api/mvp/logic/actions/{action_id}/can-execute?operation=submit",
            headers=headers,
        ).get_json()["execution_check"]["allowed"]
        is False
    )

    with app.app_context():
        policy = ActionPermissionPolicy.query.filter_by(action_id=action_id).one()
        policy.requires_external_effect = False
        db.session.commit()

    corrupted = client.get(
        f"/api/mvp/logic/actions/{action_id}/can-execute",
        headers=headers,
    )
    assert corrupted.get_json()["execution_check"]["allowed"] is False


def test_external_permission_policy_still_requires_current_approval(app, client):
    with app.app_context():
        _user_id, _venture_id, action_id, headers = _owner_context(
            "policy-current-approval"
        )

    created = client.post(
        f"/api/mvp/logic/actions/{action_id}/permission-policy",
        headers=headers,
        json={
            "permission_scope": "send",
            "execution_mode": "external_execute",
            "allowed_operations": ["execute"],
        },
    )
    assert created.status_code == 201

    with app.app_context():
        action = db.session.get(UserAction, action_id)
        action.status = "edited"
        db.session.commit()

    execution_check = client.get(
        f"/api/mvp/logic/actions/{action_id}/can-execute",
        headers=headers,
    ).get_json()["execution_check"]
    assert execution_check["allowed"] is False
    assert "approval" in execution_check["reason"].lower()


def test_external_action_type_cannot_be_reclassified_as_internal(app, client):
    with app.app_context():
        _user_id, _venture_id, action_id, headers = _owner_context(
            "policy-action-derived-effect"
        )

    response = client.post(
        f"/api/mvp/logic/actions/{action_id}/permission-policy",
        headers=headers,
        json={
            "permission_scope": "prepare",
            "execution_mode": "assisted",
            "allowed_operations": ["execute"],
        },
    )

    assert response.status_code == 400
    assert response.get_json()["error_code"] == "INVALID_PERMISSION_POLICY"
    with app.app_context():
        assert ActionPermissionPolicy.query.filter_by(action_id=action_id).count() == 0


def test_external_permission_rechecks_both_consents_and_owned_active_connection(
    app,
    client,
):
    with app.app_context():
        user_id, _venture_id, action_id, headers = _owner_context(
            "policy-live-controls"
        )

    created = client.post(
        f"/api/mvp/logic/actions/{action_id}/permission-policy",
        headers=headers,
        json={
            "permission_scope": "send",
            "execution_mode": "external_execute",
            "allowed_operations": ["execute"],
        },
    )
    assert created.status_code == 201

    with app.app_context():
        record_consent(user_id, CATEGORY_OUTREACH, False)
        db.session.commit()
    missing_consent = client.get(
        f"/api/mvp/logic/actions/{action_id}/can-execute",
        headers=headers,
    ).get_json()["execution_check"]
    assert missing_consent["allowed"] is False
    assert missing_consent["consent_required"] == [CATEGORY_OUTREACH]

    with app.app_context():
        record_consent(user_id, CATEGORY_OUTREACH, True)
        action = db.session.get(UserAction, action_id)
        connection = db.session.get(ExternalConnection, action.external_account_id)
        connection.connection_status = "revoked"
        connection.revoked_at = datetime.utcnow()
        db.session.commit()
    inactive = client.get(
        f"/api/mvp/logic/actions/{action_id}/can-execute",
        headers=headers,
    ).get_json()["execution_check"]
    assert inactive["allowed"] is False
    assert "active owned" in inactive["reason"].lower()


def test_connection_mode_is_validated_and_capped_by_live_state(app, client):
    with app.app_context():
        user_id, venture_id, _action_id, headers = _owner_context(
            "connection-mode-live"
        )

    invalid = client.post(
        "/api/mvp/logic/connection-mode",
        headers=headers,
        json={"venture_id": venture_id, "connection_mode": "pretend_connected"},
    )
    unavailable = client.post(
        "/api/mvp/logic/connection-mode",
        headers=headers,
        json={
            "venture_id": venture_id,
            "connection_mode": "fully_connected_mode",
        },
    )
    assert invalid.status_code == 400
    assert unavailable.status_code == 400

    with app.app_context():
        connection = CanonicalExternalConnection(
            user_id=user_id,
            platform="EMAIL",
            connection_status=STATUS_ACTIVE,
            permission_level=PERM_DRAFT,
        )
        db.session.add(connection)
        db.session.commit()
        connection_id = connection.id

    partial = client.post(
        "/api/mvp/logic/connection-mode",
        headers=headers,
        json={
            "venture_id": venture_id,
            "connection_mode": "partially_connected_mode",
        },
    )
    assert partial.status_code == 201

    with app.app_context():
        db.session.get(
            CanonicalExternalConnection,
            connection_id,
        ).permission_level = PERM_SEND
        db.session.commit()
    full = client.post(
        "/api/mvp/logic/connection-mode",
        headers=headers,
        json={
            "venture_id": venture_id,
            "connection_mode": "fully_connected_mode",
        },
    )
    assert full.status_code == 201

    with app.app_context():
        record_consent(user_id, CATEGORY_OUTREACH, False)
        db.session.commit()
    downgraded = client.get(
        f"/api/mvp/logic/connection-mode?venture_id={venture_id}",
        headers=headers,
    )
    assert downgraded.status_code == 200
    mode = downgraded.get_json()["connection_mode"]
    assert mode["requested_connection_mode"] == "fully_connected_mode"
    assert mode["live_connection_mode"] == "partially_connected_mode"
    assert mode["connection_mode"] == "partially_connected_mode"

    with app.app_context():
        assert VentureConnectionMode.query.filter_by(user_id=user_id).count() == 2


@pytest.mark.parametrize("invalid_mode", [False, 0, [], {}, ""])
def test_connection_mode_rejects_explicit_non_string_or_empty_values(
    app,
    client,
    invalid_mode,
):
    with app.app_context():
        user_id, venture_id, _action_id, headers = _owner_context(
            f"connection-mode-shape-{type(invalid_mode).__name__}"
        )

    response = client.post(
        "/api/mvp/logic/connection-mode",
        headers=headers,
        json={
            "venture_id": venture_id,
            "connection_mode": invalid_mode,
        },
    )

    assert response.status_code == 400
    with app.app_context():
        assert VentureConnectionMode.query.filter_by(user_id=user_id).count() == 0


def test_invalid_saved_connection_mode_fails_closed_without_leaking_raw_value(
    app,
    client,
):
    with app.app_context():
        user_id, venture_id, _action_id, headers = _owner_context(
            "connection-mode-invalid-row"
        )
        db.session.add(VentureConnectionMode(
            user_id=user_id,
            venture_id=venture_id,
            connection_mode="legacy_unsafe_connected",
            explanation="stale legacy row",
        ))
        db.session.commit()

    response = client.get(
        f"/api/mvp/logic/connection-mode?venture_id={venture_id}",
        headers=headers,
    )

    assert response.status_code == 200
    mode = response.get_json()["connection_mode"]
    assert mode["connection_mode"] == "manual_mode"
    assert mode["requested_connection_mode"] == "manual_mode"
    assert mode["live_connection_mode"] == "manual_mode"
    assert mode["active_connection_count"] == 0
    assert "invalid" in mode["explanation"].lower()
    assert "legacy_unsafe_connected" not in response.get_data(as_text=True)


def test_null_action_professional_review_blocks_every_action_for_the_venture(
    app, client
):
    with app.app_context():
        user_id, venture_id, _action_id, headers = _owner_context(
            "professional-venture-wide"
        )
        requirement = ProfessionalReviewRequirement(
            user_id=user_id,
            venture_id=venture_id,
            category="legal",
            trigger_reason="A contract requires professional review.",
            required_before_action_type=None,
            status="required",
        )
        db.session.add(requirement)
        db.session.commit()
        requirement_id = requirement.id

    checked = client.post(
        "/api/mvp/logic/professional-review/check",
        headers=headers,
        json={"venture_id": venture_id, "action_type": "submit"},
    )

    assert checked.status_code == 200
    result = checked.get_json()["professional_review_check"]
    assert result["allowed"] is False
    assert [item["id"] for item in result["requirements"]] == [requirement_id]


@pytest.mark.parametrize(
    "path,payload",
    [
        (
            "/api/mvp/logic/professional-review/detect",
            {"text": ["not", "text"]},
        ),
        (
            "/api/mvp/logic/professional-review/detect",
            {"text": "contract", "action_type": {"bad": "shape"}},
        ),
        (
            "/api/mvp/logic/professional-review/check",
            {"action_type": ["submit"]},
        ),
    ],
)
def test_professional_review_rejects_non_string_inputs(app, client, path, payload):
    with app.app_context():
        _user_id, venture_id, _action_id, headers = _owner_context(
            f"professional-invalid-{len(str(payload))}"
        )

    response = client.post(
        path,
        headers=headers,
        json={**payload, "venture_id": venture_id},
    )

    assert response.status_code == 400
    with app.app_context():
        assert ProfessionalReviewRequirement.query.count() == 0


def test_evidence_only_validates_the_linked_claim(app, client):
    with app.app_context():
        _user_id, venture_id, _action_id, headers = _owner_context(
            "evidence-claim-link"
        )

    created = client.post(
        "/api/mvp/logic/evidence",
        headers=headers,
        json={
            "venture_id": venture_id,
            "claim": "Owner-validated demand",
            "evidence_strength": "strong_validation",
        },
    )
    assert created.status_code == 201

    related = client.post(
        "/api/mvp/logic/evidence/guard-claim",
        headers=headers,
        json={"venture_id": venture_id, "claim_text": "validated demand"},
    )
    unrelated = client.post(
        "/api/mvp/logic/evidence/guard-claim",
        headers=headers,
        json={
            "venture_id": venture_id,
            "claim_text": "Our unit economics are proven profitable",
        },
    )
    unrelated_ai = client.post(
        "/api/mvp/logic/ai-boundary/evaluate-action",
        headers=headers,
        json={
            "venture_id": venture_id,
            "action_payload": {
                "claim": "Our unit economics are proven profitable",
            },
        },
    )

    assert related.get_json()["guard"]["allowed"] is True
    assert unrelated.get_json()["guard"]["allowed"] is False
    assert unrelated_ai.get_json()["ai_boundary_check"]["allowed"] is False
    assert unrelated_ai.get_json()["ai_boundary_check"]["violations"] == [
        "no_validated_claims_without_evidence"
    ]


def test_ai_boundary_ignores_structural_field_names_without_claim_text():
    result = AIBoundaryPolicy().evaluate_generated_action(
        user_id=7,
        venture_id=None,
        action_payload={"competitors_validated": 3},
    )

    assert result["allowed"] is True
    assert result["violations"] == []


@pytest.mark.parametrize(
    "path,field,value",
    [
        ("/api/mvp/logic/spending-caps", "amount", -1),
        ("/api/mvp/logic/spending-caps", "amount", float("nan")),
        ("/api/mvp/logic/spending-caps", "amount", float("inf")),
        ("/api/mvp/logic/spending-caps", "amount", float("-inf")),
        ("/api/mvp/logic/spending-caps/check", "billed_price", -1),
        ("/api/mvp/logic/spending-caps/check", "billed_price", float("nan")),
        ("/api/mvp/logic/spending-caps/check", "billed_price", float("inf")),
        ("/api/mvp/logic/spending-caps/check", "billed_price", float("-inf")),
    ],
)
def test_spending_cap_endpoints_reject_negative_and_non_finite_values(
    app, client, path, field, value
):
    with app.app_context():
        _user_id, venture_id, _action_id, headers = _owner_context(
            f"spending-invalid-{field}-{repr(value)}"
        )

    response = client.post(
        path,
        headers=headers,
        json={"venture_id": venture_id, field: value},
    )

    assert response.status_code == 400
    with app.app_context():
        assert SpendingCap.query.count() == 0


@pytest.mark.parametrize("value", [-0.01, float("nan"), float("inf")])
def test_spending_cap_service_rejects_invalid_values_for_direct_callers(app, value):
    with app.app_context(), pytest.raises(
        ValueError, match="non-negative finite number"
    ):
        SpendingCapService().create_cap(user_id=1, amount=value)


def test_spending_cap_check_fails_closed_for_invalid_legacy_cap(app):
    with app.app_context():
        db.session.add(SpendingCap(user_id=1, amount=-1, cap_type="per_action"))
        db.session.commit()

        result = SpendingCapService().check_per_action_cap(
            user_id=1,
            venture_id=None,
            billed_price=0,
        )

    assert result["allowed"] is False
    assert result["requires_approval"] is True
