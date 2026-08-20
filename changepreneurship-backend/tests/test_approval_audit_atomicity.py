import pytest

from src.models.assessment import User, db
from src.models.user_action import UserAction
from src.services import user_action_service as user_action_service_module
from src.services.user_action_service import UserActionService


def test_approval_audit_is_atomic_and_survives_later_cancellation(
    app,
    monkeypatch,
):
    with app.app_context():
        user = User(
            username='approval-audit-atomicity',
            email='approval-audit-atomicity@example.test',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        action = UserAction(
            user_id=user.id,
            action_type='HIGH_IMPACT_ACTION',
            approval_status='PROPOSED',
            audit_trail=[],
        )
        db.session.add(action)
        db.session.commit()

        monkeypatch.setattr(
            user_action_service_module._audit,
            'log_approval',
            lambda *_args, **_kwargs: pytest.fail(
                'approval must not perform a post-CAS audit commit'
            ),
        )

        service = UserActionService()
        service.approve_action(action.id, user.id, actor=f'user:{user.id}')
        service.cancel_action(action.id, user.id, 'Changed my mind')

        db.session.expire_all()
        persisted = db.session.get(UserAction, action.id)
        assert persisted.approval_status == 'CANCELLED'
        assert [
            entry['event']
            for entry in persisted.audit_trail
            if entry.get('event') in {'APPROVED', 'CANCELLED'}
        ] == ['APPROVED', 'CANCELLED']
