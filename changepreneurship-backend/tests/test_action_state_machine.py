import pytest

from src.models.assessment import db, User
from src.models.user_action import UserAction
from src.utils.action_loop import create_phase_action


def test_canonical_action_requires_approval_before_execution_and_records_its_path():
    action = UserAction(approval_status='PROPOSED', audit_trail=[])

    assert not action.transition('EXECUTED')
    assert action.transition('APPROVED', actor='founder')
    assert action.transition('MANUAL_SEND_REQUIRED', actor='system')
    assert action.transition('EXECUTED', actor='founder')
    assert action.transition('OUTCOME_RECORDED', actor='founder')
    assert [event['event'] for event in action.audit_trail] == [
        'APPROVED', 'MANUAL_SEND_REQUIRED', 'EXECUTED', 'OUTCOME_RECORDED',
    ]


@pytest.mark.parametrize('status', [
    'PROPOSED', 'APPROVED', 'EXECUTING', 'MANUAL_SEND_REQUIRED',
    'CONNECTION_REQUIRED', 'DRAFT_ONLY',
])
def test_every_open_canonical_action_can_fail(status):
    action = UserAction(approval_status=status, audit_trail=[])

    assert action.transition('FAILED', actor='system')
    assert action.approval_status == 'FAILED'


def test_phase_action_loop_uses_the_canonical_auto_approval_transition(app):
    with app.app_context():
        user = User(username='state-machine', email='state-machine@example.com', password_hash='hashed')
        db.session.add(user)
        db.session.commit()

        action = create_phase_action(user.id, phase_num=2, is_blocked=False, db=db)

        assert action.approval_status == 'APPROVED'
        assert [event['event'] for event in action.audit_trail] == ['PROPOSED', 'APPROVED']
