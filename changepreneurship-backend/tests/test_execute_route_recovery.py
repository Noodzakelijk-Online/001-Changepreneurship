from datetime import datetime, timedelta

from src.models.assessment import User, UserSession, db
from src.models.user_action import UserAction
from src.services.user_action_service import UserActionService
import src.models.user_action as user_action_module


def test_response_failure_preserves_committed_execute_authorization(
    app,
    client,
    monkeypatch,
):
    monkeypatch.setattr(
        user_action_module,
        'LIVE_EXECUTABLE_TYPES',
        {'SANDBOX_OUTREACH'},
    )
    monkeypatch.setattr(
        UserActionService,
        '_enqueue_live_action',
        staticmethod(lambda _action_id: True),
    )

    with app.app_context():
        user = User(
            username='execute-response-recovery',
            email='execute-response-recovery@example.test',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        db.session.add(UserSession(
            user_id=user.id,
            session_token='execute-response-recovery-token',
            expires_at=datetime.utcnow() + timedelta(hours=1),
        ))
        action = UserAction(
            user_id=user.id,
            action_type='SANDBOX_OUTREACH',
            approval_status='APPROVED',
            audit_trail=[],
        )
        db.session.add(action)
        db.session.commit()
        action_id = action.id

    original_prepare = UserActionService.prepare_execution

    def commit_then_fail_response(self, *args, **kwargs):
        original_prepare(self, *args, **kwargs)
        raise RuntimeError('response serialization failed')

    monkeypatch.setattr(
        UserActionService,
        'prepare_execution',
        commit_then_fail_response,
    )

    response = client.post(
        f'/api/v1/actions/{action_id}/execute',
        headers={
            'Authorization': 'Bearer execute-response-recovery-token',
        },
    )

    assert response.status_code == 500
    assert response.json['error_code'] == 'ACTION_EXECUTION_FAILED'
    with app.app_context():
        persisted = db.session.get(UserAction, action_id)
        assert persisted.approval_status == 'APPROVED'
        assert persisted.queued_at is not None
        assert sum(
            entry.get('event') == 'EXECUTION_REQUESTED'
            for entry in persisted.audit_trail
        ) == 1
