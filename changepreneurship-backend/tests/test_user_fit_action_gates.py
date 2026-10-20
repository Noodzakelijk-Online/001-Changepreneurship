from datetime import datetime, timedelta

import pytest

from src.models.assessment import User, UserSession, db
from src.models.mvp_infrastructure import Venture
from src.models.mvp_logic import UserFitAssessment
from src.models.user_action import UserAction
from src.services.user_action_service import UserActionService


def _owner(name):
    owner = User(username=name, email=f"{name}@example.test", password_hash="hashed")
    db.session.add(owner)
    db.session.flush()
    token = f"{name}-session"
    db.session.add(UserSession(
        user_id=owner.id,
        session_token=token,
        expires_at=datetime.utcnow() + timedelta(hours=1),
    ))
    db.session.flush()
    venture = Venture(user_id=owner.id, venture_name="Test venture")
    db.session.add(venture)
    db.session.commit()
    return owner.id, venture.id, {"Authorization": f"Bearer {token}"}


def _fit(user_id, venture_id, category, blocked_actions):
    assessment = UserFitAssessment(
        user_id=user_id,
        venture_id=venture_id,
        fit_category=category,
        allowed_mode={
            "hard_exclusion": "refuse_direction",
            "permanent_non_fit": "expectation_reset_only",
            "temporary_non_fit": "stabilization",
        }[category],
    )
    assessment.set_blocked_actions(blocked_actions)
    db.session.add(assessment)
    db.session.commit()
    return assessment


def test_hard_exclusion_prevents_action_proposal_for_assessed_venture(app):
    with app.app_context():
        user_id, venture_id, _headers = _owner("user-fit-hard-exclusion")
        _fit(user_id, venture_id, "hard_exclusion", ["all_build_actions"])

        with pytest.raises(ValueError):
            UserActionService().propose_action(
                user_id=user_id,
                action_type="START_PHASE",
                action_data={"mvp_venture_id": venture_id},
                source="mvp_journey",
            )
        with pytest.raises(ValueError):
            UserActionService().propose_action(
                user_id=user_id,
                action_type="START_PHASE",
                action_data={},
            )

        assert UserAction.query.filter_by(user_id=user_id).count() == 0


def test_permanent_non_fit_blocks_normal_venture_progression(app):
    with app.app_context():
        user_id, venture_id, _headers = _owner("user-fit-permanent")
        _fit(
            user_id,
            venture_id,
            "permanent_non_fit",
            ["normal_venture_progression", "fundraising", "paid_execution"],
        )

        with pytest.raises(ValueError):
            UserActionService().propose_action(
                user_id=user_id,
                action_type="COLLECT_CUSTOMER_FEEDBACK",
                action_data={"mvp_venture_id": venture_id},
            )


def test_temporary_non_fit_blocks_high_commitment_but_allows_free_learning(app):
    with app.app_context():
        user_id, venture_id, _headers = _owner("user-fit-temporary")
        _fit(
            user_id,
            venture_id,
            "temporary_non_fit",
            ["paid_execution", "high_commitment_actions", "fundraising"],
        )
        service = UserActionService()

        with pytest.raises(ValueError):
            service.propose_action(
                user_id=user_id,
                action_type="TAKE_LOAN",
                action_data={"mvp_venture_id": venture_id},
            )

        action = service.propose_action(
            user_id=user_id,
            action_type="COLLECT_CUSTOMER_FEEDBACK",
            action_data={"mvp_venture_id": venture_id},
        )
        assert action.approval_status == "PROPOSED"


def test_latest_fit_is_rechecked_at_approval_and_execution(app):
    with app.app_context():
        user_id, venture_id, _headers = _owner("user-fit-recheck")
        service = UserActionService()
        proposed = service.propose_action(
            user_id=user_id,
            action_type="TAKE_LOAN",
            action_data={"mvp_venture_id": venture_id},
        )
        approved = service.propose_action(
            user_id=user_id,
            action_type="PAID_ADS",
            action_data={"mvp_venture_id": venture_id, "requires_spend": True},
        )
        approved.approval_status = "APPROVED"
        db.session.commit()
        _fit(
            user_id,
            venture_id,
            "temporary_non_fit",
            ["paid_execution", "high_commitment_actions", "fundraising"],
        )

        with pytest.raises(ValueError):
            service.approve_action(proposed.id, user_id)
        with pytest.raises(ValueError):
            service.prepare_execution(approved.id, user_id)


def test_action_api_returns_a_founder_safe_fit_block(app, client):
    with app.app_context():
        user_id, venture_id, headers = _owner("user-fit-api-block")
        _fit(user_id, venture_id, "hard_exclusion", ["all_build_actions"])

    response = client.post(
        "/api/v1/actions/propose",
        headers=headers,
        json={
            "action_type": "START_PHASE",
            "action_data": {"mvp_venture_id": venture_id},
        },
    )

    assert response.status_code == 409
    assert response.json["error_code"] == "USER_FIT_ACTION_BLOCKED"
    assert "hard_exclusion" not in response.get_data(as_text=True)


@pytest.mark.parametrize(
    ("category", "expected_title"),
    [
        ("hard_exclusion", "Change the direction before proceeding"),
        ("permanent_non_fit", "Reset expectations before continuing"),
        ("temporary_non_fit", "Stabilization first"),
    ],
)
def test_journey_state_pauses_action_creation_for_non_fit(
    app, client, category, expected_title
):
    with app.app_context():
        user_id, venture_id, headers = _owner(f"user-fit-journey-{category}")
        blocked_actions = {
            "hard_exclusion": ["all_build_actions"],
            "permanent_non_fit": ["normal_venture_progression", "fundraising", "paid_execution"],
            "temporary_non_fit": ["paid_execution", "high_commitment_actions", "fundraising"],
        }[category]
        _fit(user_id, venture_id, category, blocked_actions)

    response = client.post(
        "/api/mvp/journey-state",
        headers=headers,
        json={"venture_id": venture_id, "create_action": True},
    )

    assert response.status_code == 200
    journey = response.json["journey_state"]
    assert journey["current_action"] is None
    assert journey["next_step_card"]["blocked"] is True
    assert journey["next_step_card"]["title"] == expected_title
    assert category not in response.get_data(as_text=True)
