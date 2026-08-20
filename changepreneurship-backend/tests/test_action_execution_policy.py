"""
Tests for ActionExecutionPolicyService (Sprint 3 email executor wiring).

The policy is what prepare_execution() consults to decide whether an action
goes down the live-executor path or the manual-confirmation path. Getting
this wrong either (a) leaves a live executor unreachable, or (b) lets a user
attempt a live send with no working connection — this suite exists specifically
to lock in the connection-health gating added in Sprint 3.
"""
from datetime import datetime, timedelta

from src.models.assessment import db, User
from src.models.data_consent_log import (
    CATEGORY_ACCOUNT_CONN,
    CATEGORY_OUTREACH,
    record_consent,
)
from src.models.user_action import UserAction
from src.models.external_connection import ExternalConnection, STATUS_ACTIVE, STATUS_REVOKED, PERM_SEND, PERM_DRAFT
from src.services.action_execution_policy import ActionExecutionPolicyService


def _make_user(email="policyuser@example.com", *, outreach_consent=True):
    user = User(username=email.split("@")[0], email=email, password_hash="hashed")
    db.session.add(user)
    db.session.flush()
    record_consent(user.id, CATEGORY_ACCOUNT_CONN, True)
    if outreach_consent:
        record_consent(user.id, CATEGORY_OUTREACH, True)
    return user


def _make_action(user_id, action_type="SEND_VALIDATION_OUTREACH", **kwargs):
    action = UserAction(user_id=user_id, action_type=action_type, **kwargs)
    db.session.add(action)
    db.session.flush()
    return action


def test_no_connection_blocks_with_missing_connection(app):
    with app.app_context():
        user = _make_user()
        db.session.commit()
        action = _make_action(user.id)
        db.session.commit()

        result = ActionExecutionPolicyService().evaluate(action, user.id)

        assert result["can_execute_live"] is False
        assert result["execution_mode"] == "CONNECTION_REQUIRED"
        assert result["blocked_reason"] == "missing_connection"
        assert result["required_platform"] == "EMAIL"


def test_active_connection_with_send_permission_allows_live_execution(app, monkeypatch):
    import src.models.user_action as user_action_module
    monkeypatch.setattr(user_action_module, "LIVE_EXECUTABLE_TYPES", {"SEND_VALIDATION_OUTREACH"})

    with app.app_context():
        user = _make_user()
        db.session.commit()
        conn = ExternalConnection(
            user_id=user.id, platform="EMAIL", connection_status=STATUS_ACTIVE,
            permission_level=PERM_SEND,
        )
        db.session.add(conn)
        db.session.flush()
        action = _make_action(user.id)
        db.session.commit()

        result = ActionExecutionPolicyService().evaluate(action, user.id)

        assert result["can_execute_live"] is True
        assert result["execution_mode"] == "LIVE_EXTERNAL_SEND"
        assert result["blocked_reason"] is None
        assert result["connection_id"] == conn.id


def test_missing_outreach_consent_blocks_live_execution(app, monkeypatch):
    import src.models.user_action as user_action_module
    monkeypatch.setattr(
        user_action_module,
        "LIVE_EXECUTABLE_TYPES",
        {"SEND_VALIDATION_OUTREACH"},
    )

    with app.app_context():
        user = _make_user(outreach_consent=False)
        conn = ExternalConnection(
            user_id=user.id,
            platform="EMAIL",
            connection_status=STATUS_ACTIVE,
            permission_level=PERM_SEND,
        )
        db.session.add(conn)
        action = _make_action(user.id)
        db.session.commit()

        result = ActionExecutionPolicyService().evaluate(action, user.id)

        assert result["can_execute_live"] is False
        assert result["execution_mode"] == "DRAFT_ONLY"
        assert result["blocked_reason"] == "missing_outreach_consent"
        assert result["consent_required"] == ["EXTERNAL_OUTREACH"]
        assert result["retryable"] is False


def test_revoked_outreach_consent_blocks_live_execution(app, monkeypatch):
    import src.models.user_action as user_action_module
    monkeypatch.setattr(
        user_action_module,
        "LIVE_EXECUTABLE_TYPES",
        {"SEND_VALIDATION_OUTREACH"},
    )

    with app.app_context():
        user = _make_user(email="revoked-consent@example.com")
        conn = ExternalConnection(
            user_id=user.id,
            platform="EMAIL",
            connection_status=STATUS_ACTIVE,
            permission_level=PERM_SEND,
        )
        db.session.add(conn)
        action = _make_action(user.id)
        record_consent(user.id, CATEGORY_OUTREACH, False)
        db.session.commit()

        result = ActionExecutionPolicyService().evaluate(action, user.id)

        assert result["can_execute_live"] is False
        assert result["blocked_reason"] == "missing_outreach_consent"


def test_connection_with_draft_only_permission_is_blocked(app):
    """CEO §7.2: sending requires explicit SEND permission, not just DRAFT."""
    with app.app_context():
        user = _make_user()
        db.session.commit()
        conn = ExternalConnection(
            user_id=user.id, platform="EMAIL", connection_status=STATUS_ACTIVE,
            permission_level=PERM_DRAFT,
        )
        db.session.add(conn)
        db.session.flush()
        action = _make_action(user.id)
        db.session.commit()

        result = ActionExecutionPolicyService().evaluate(action, user.id)

        assert result["can_execute_live"] is False
        assert result["blocked_reason"] == "insufficient_permission"


def test_revoked_connection_is_blocked(app):
    with app.app_context():
        user = _make_user()
        db.session.commit()
        conn = ExternalConnection(
            user_id=user.id, platform="EMAIL", connection_status=STATUS_REVOKED,
            permission_level=PERM_SEND,
        )
        db.session.add(conn)
        db.session.flush()
        action = _make_action(user.id)
        db.session.commit()

        result = ActionExecutionPolicyService().evaluate(action, user.id)

        assert result["can_execute_live"] is False
        assert result["blocked_reason"] == "missing_connection"


def test_expired_token_is_blocked_with_token_expired_reason(app):
    with app.app_context():
        user = _make_user()
        db.session.commit()
        conn = ExternalConnection(
            user_id=user.id, platform="EMAIL", connection_status=STATUS_ACTIVE,
            permission_level=PERM_SEND, expires_at=datetime.utcnow() - timedelta(days=1),
        )
        db.session.add(conn)
        db.session.flush()
        action = _make_action(user.id)
        db.session.commit()

        result = ActionExecutionPolicyService().evaluate(action, user.id)

        assert result["can_execute_live"] is False
        assert result["blocked_reason"] == "token_expired"


def test_action_type_with_no_platform_mapping_is_manual_only(app):
    with app.app_context():
        user = _make_user()
        db.session.commit()
        action = _make_action(user.id, action_type="CONTINUE_PHASE")
        db.session.commit()

        result = ActionExecutionPolicyService().evaluate(action, user.id)

        assert result["can_execute_live"] is False
        assert result["execution_mode"] == "MANUAL_SEND_REQUIRED"
        assert result["blocked_reason"] == "no_live_executor"
        assert result["required_platform"] is None


def test_stale_action_is_always_manual_regardless_of_connection(app):
    with app.app_context():
        user = _make_user()
        db.session.commit()
        conn = ExternalConnection(
            user_id=user.id, platform="EMAIL", connection_status=STATUS_ACTIVE,
            permission_level=PERM_SEND,
        )
        db.session.add(conn)
        action = _make_action(user.id, is_stale=True)
        db.session.commit()

        result = ActionExecutionPolicyService().evaluate(action, user.id)

        assert result["can_execute_live"] is False
        assert result["blocked_reason"] == "stale_action"


def test_sandbox_outreach_never_requires_a_connection(app, monkeypatch):
    """SANDBOX_OUTREACH is an internal test executor — CEO §7.2 approval rules
    don't apply the same way since nothing external is contacted."""
    import src.models.user_action as user_action_module
    monkeypatch.setattr(user_action_module, "LIVE_EXECUTABLE_TYPES", {"SANDBOX_OUTREACH"})

    with app.app_context():
        user = _make_user()
        db.session.commit()
        action = _make_action(user.id, action_type="SANDBOX_OUTREACH")
        db.session.commit()

        result = ActionExecutionPolicyService().evaluate(action, user.id)

        assert result["can_execute_live"] is True
        assert result["execution_mode"] == "LIVE_EXTERNAL_SEND"


def test_email_type_not_in_live_executable_types_falls_back_to_manual(app):
    """When EMAIL_EXECUTOR_ENABLED is off, LIVE_EXECUTABLE_TYPES excludes the
    email types entirely — even a perfectly healthy connection must not go live."""
    import src.models.user_action as user_action_module
    monkeypatch_value = set()  # simulates EMAIL_EXECUTOR_ENABLED=false
    original = user_action_module.LIVE_EXECUTABLE_TYPES
    user_action_module.LIVE_EXECUTABLE_TYPES = monkeypatch_value
    try:
        with app.app_context():
            user = _make_user()
            db.session.commit()
            conn = ExternalConnection(
                user_id=user.id, platform="EMAIL", connection_status=STATUS_ACTIVE,
                permission_level=PERM_SEND,
            )
            db.session.add(conn)
            db.session.flush()
            action = _make_action(user.id)
            db.session.commit()

            result = ActionExecutionPolicyService().evaluate(action, user.id)

            assert result["can_execute_live"] is False
            assert result["blocked_reason"] == "no_live_executor"
    finally:
        user_action_module.LIVE_EXECUTABLE_TYPES = original
