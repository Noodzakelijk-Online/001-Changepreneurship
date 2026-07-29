from src.models.assessment import User, db
from src.models.email_send_log import EmailSendLog
from src.models.sandbox_execution_log import SandboxExecutionLog
from src.models.sandbox_receipt import SandboxReceipt
from src.models.user_action import UserAction
from src.services.user_action_service import UserActionService


def _user_action(action_type):
    user = User(
        username=f'{action_type.lower()}-recovery',
        email=f'{action_type.lower()}-recovery@example.com',
        password_hash='hashed',
    )
    db.session.add(user)
    db.session.flush()
    action = UserAction(user_id=user.id, action_type=action_type, approval_status='EXECUTING')
    db.session.add(action)
    db.session.flush()
    return user, action


def test_sandbox_receipt_reconciles_a_crash_after_remote_acceptance(app):
    with app.app_context():
        user, action = _user_action('SANDBOX_OUTREACH')
        request_id = f'action-{action.id}'
        db.session.add(SandboxExecutionLog(
            user_id=user.id, action_id=action.id, executor_type='SANDBOX_WEBHOOK',
            execution_mode='LIVE_EXTERNAL_SEND', content_hash='x', outbound_payload={'request_id': request_id},
            external_request_id=request_id, approval_id=action.id, approval_status='EXECUTING', status='PENDING',
        ))
        db.session.add(SandboxReceipt(
            request_id=request_id, receipt_id='receipt-after-crash', action_id=action.id,
            user_id=user.id, action_type=action.action_type, payload={'request_id': request_id},
        ))
        db.session.commit()

        artifact = UserActionService()._reconcile_live_execution(action, user.id)

        assert artifact['external_receipt_id'] == 'receipt-after-crash'
        assert artifact['reconciled_delivery'] is True
        assert SandboxExecutionLog.query.filter_by(action_id=action.id, status='DELIVERED').count() == 1


def test_pending_smtp_attempt_requires_manual_resolution_instead_of_resend(app):
    with app.app_context():
        user, action = _user_action('SEND_OUTREACH')
        db.session.add(EmailSendLog(
            user_id=user.id, action_id=action.id, recipient_email='recipient@example.com',
            subject='Subject', content_hash='x', status='PENDING',
        ))
        db.session.commit()

        result = UserActionService()._reconcile_live_execution(action, user.id)

        assert result['requires_manual_resolution'] is True
        assert 'will not be sent automatically again' in result['reason']
