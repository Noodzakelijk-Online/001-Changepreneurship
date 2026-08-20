from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from src.models.assessment import User, db
from src.models.sandbox_execution_log import SandboxExecutionLog
from src.models.user_action import UserAction
from src.services.micromentor_integration import (
    MicroMentorIntegration,
    OutreachDraft,
)
from src.services.sandbox_webhook_executor import (
    PRE_CONTACT_RETRYABLE,
    SandboxWebhookExecutor,
)
import src.services.sandbox_webhook_executor as sandbox_executor_module
from src.utils.operator_safety_stop import (
    ENVIRONMENT_VARIABLE,
    EXTERNAL_ACTIONS,
    OperatorSafetyStopActive,
)


def test_micromentor_search_rechecks_external_action_stop_before_http(monkeypatch):
    post = Mock()
    monkeypatch.setattr(
        'src.services.micromentor_integration.requests.post',
        post,
    )
    monkeypatch.setenv('MICROMENTOR_API_URL', 'https://mentor.example.test')
    monkeypatch.setenv('MICROMENTOR_API_TOKEN', 'configured')
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, EXTERNAL_ACTIONS)

    with pytest.raises(OperatorSafetyStopActive):
        MicroMentorIntegration().search_mentors(['finance'])

    post.assert_not_called()


def test_micromentor_send_rechecks_external_action_stop_before_http(monkeypatch):
    post = Mock()
    monkeypatch.setattr(
        'src.services.micromentor_integration.requests.post',
        post,
    )
    monkeypatch.setenv('MICROMENTOR_API_URL', 'https://mentor.example.test')
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, EXTERNAL_ACTIONS)
    draft = OutreachDraft(
        subject='A focused question',
        body='Would you have time to talk?',
        mentor_id='mentor-1',
        platform='micromentor',
        estimated_read_time_seconds=15,
    )

    with pytest.raises(OperatorSafetyStopActive):
        MicroMentorIntegration().send_outreach(draft, 'oauth-token')

    post.assert_not_called()


def test_sandbox_rechecks_external_action_stop_at_http_boundary(
    app,
    client,
    monkeypatch,
):
    def deliver(_url, *, data, headers, timeout):
        response = client.post(
            '/api/v1/sandbox/receive',
            data=data,
            headers=headers,
        )
        return SimpleNamespace(
            status_code=response.status_code,
            json=response.get_json,
            text=response.get_data(as_text=True),
        )

    post = Mock(side_effect=deliver)
    monkeypatch.setattr(
        'src.services.sandbox_webhook_executor.requests.post',
        post,
    )
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, EXTERNAL_ACTIONS)

    with app.app_context():
        user = User(
            username='sandbox-stop-boundary',
            email='sandbox-stop-boundary@example.test',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        action = UserAction(
            user_id=user.id,
            action_type='SANDBOX_OUTREACH',
            action_data={'message': 'Do not send while stopped'},
            approval_status='EXECUTING',
        )
        db.session.add(action)
        db.session.commit()

        with pytest.raises(OperatorSafetyStopActive):
            SandboxWebhookExecutor().execute(action, user.id)

        post.assert_not_called()
        stopped_log = SandboxExecutionLog.query.filter_by(
            action_id=action.id,
        ).one()
        stopped_request_id = stopped_log.external_request_id
        assert stopped_log.status == 'FAILED'
        assert stopped_log.result_summary == PRE_CONTACT_RETRYABLE

        monkeypatch.setenv(ENVIRONMENT_VARIABLE, '')
        result = SandboxWebhookExecutor().execute(action, user.id)

        assert result['external_receipt_id']
        assert result['external_request_id'] == stopped_request_id
        post.assert_called_once()


def test_sandbox_restores_definitely_unsent_if_stop_activates_after_pending(
    app,
    client,
    monkeypatch,
):
    def deliver(_url, *, data, headers, timeout):
        response = client.post(
            '/api/v1/sandbox/receive',
            data=data,
            headers=headers,
        )
        return SimpleNamespace(
            status_code=response.status_code,
            json=response.get_json,
            text=response.get_data(as_text=True),
        )

    post = Mock(side_effect=deliver)
    monkeypatch.setattr(
        'src.services.sandbox_webhook_executor.requests.post',
        post,
    )
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, '')
    original_check = sandbox_executor_module.require_capability_enabled
    checks = 0

    def activate_stop_on_final_check(capability):
        nonlocal checks
        checks += 1
        if checks == 2:
            monkeypatch.setenv(ENVIRONMENT_VARIABLE, EXTERNAL_ACTIONS)
        return original_check(capability)

    monkeypatch.setattr(
        sandbox_executor_module,
        'require_capability_enabled',
        activate_stop_on_final_check,
    )

    with app.app_context():
        user = User(
            username='sandbox-late-stop-boundary',
            email='sandbox-late-stop-boundary@example.test',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        action = UserAction(
            user_id=user.id,
            action_type='SANDBOX_OUTREACH',
            action_data={'message': 'Stop after pending commit'},
            approval_status='EXECUTING',
        )
        db.session.add(action)
        db.session.commit()

        with pytest.raises(OperatorSafetyStopActive):
            SandboxWebhookExecutor().execute(action, user.id)

        post.assert_not_called()
        stopped_log = SandboxExecutionLog.query.filter_by(
            action_id=action.id,
        ).one()
        stopped_request_id = stopped_log.external_request_id
        assert stopped_log.status == 'FAILED'
        assert stopped_log.result_summary == PRE_CONTACT_RETRYABLE

        monkeypatch.setenv(ENVIRONMENT_VARIABLE, '')
        monkeypatch.setattr(
            sandbox_executor_module,
            'require_capability_enabled',
            original_check,
        )
        result = SandboxWebhookExecutor().execute(action, user.id)

        assert result['external_request_id'] == stopped_request_id
        post.assert_called_once()


def test_sandbox_revalidates_owner_after_pending_before_provider_contact(
    app,
    monkeypatch,
):
    import src.models.assessment as assessment_module

    post = Mock()
    monkeypatch.setattr(
        'src.services.sandbox_webhook_executor.requests.post',
        post,
    )
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, '')
    original_lock = assessment_module.lock_user_rows_for_update
    original_erasure_fence = assessment_module.lock_user_erasure_fences
    owner_lock_calls = 0
    erasure_fence_calls = 0
    record_ids = {}

    def track_owner_lock(user_ids, *, session=None):
        nonlocal owner_lock_calls
        if session is None:
            owner_lock_calls += 1
        return original_lock(user_ids, session=session)

    def deletion_wins_on_erasure_fence(user_ids, *, session=None):
        nonlocal erasure_fence_calls
        if session is None:
            erasure_fence_calls += 1
        if session is None and erasure_fence_calls == 1:
            SandboxExecutionLog.query.filter_by(
                action_id=record_ids['action_id'],
            ).delete(synchronize_session=False)
            UserAction.query.filter_by(
                id=record_ids['action_id'],
            ).delete(synchronize_session=False)
            owner = db.session.get(User, record_ids['user_id'])
            owner.password_hash = 'DELETED'
            db.session.commit()
        return original_erasure_fence(user_ids, session=session)

    monkeypatch.setattr(
        assessment_module,
        'lock_user_rows_for_update',
        track_owner_lock,
    )
    monkeypatch.setattr(
        assessment_module,
        'lock_user_erasure_fences',
        deletion_wins_on_erasure_fence,
    )

    with app.app_context():
        user = User(
            username='sandbox-owner-final-fence',
            email='sandbox-owner-final-fence@example.test',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        action = UserAction(
            user_id=user.id,
            action_type='SANDBOX_OUTREACH',
            action_data={'message': 'Do not disclose after erasure'},
            approval_status='EXECUTING',
        )
        db.session.add(action)
        db.session.commit()
        record_ids.update(user_id=user.id, action_id=action.id)

        with pytest.raises(
            RuntimeError,
            match='Sandbox action owner is no longer active',
        ):
            SandboxWebhookExecutor().execute(action, user.id)

        assert owner_lock_calls == 2
        assert erasure_fence_calls == 1
        post.assert_not_called()


def test_sandbox_signing_failure_remains_definitely_unsent(
    app,
    monkeypatch,
):
    post = Mock()
    monkeypatch.setattr(
        'src.services.sandbox_webhook_executor.requests.post',
        post,
    )
    monkeypatch.setattr(
        sandbox_executor_module,
        'sign_sandbox_body',
        Mock(side_effect=RuntimeError('signing unavailable')),
    )
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, '')

    with app.app_context():
        user = User(
            username='sandbox-signing-precontact',
            email='sandbox-signing-precontact@example.test',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        action = UserAction(
            user_id=user.id,
            action_type='SANDBOX_OUTREACH',
            action_data={'message': 'Stay definitely unsent'},
            approval_status='EXECUTING',
        )
        db.session.add(action)
        db.session.commit()

        with pytest.raises(RuntimeError, match='signing unavailable'):
            SandboxWebhookExecutor().execute(action, user.id)

        log = SandboxExecutionLog.query.filter_by(
            action_id=action.id,
        ).one()
        assert log.status == 'FAILED'
        assert log.result_summary == PRE_CONTACT_RETRYABLE
        post.assert_not_called()
