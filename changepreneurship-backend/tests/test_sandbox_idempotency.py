from types import SimpleNamespace
import hashlib
import json
from unittest.mock import Mock

import pytest
from sqlalchemy.orm import Query

from src.models.assessment import User, db
from src.models.sandbox_execution_log import SandboxExecutionLog
from src.models.user_action import UserAction
from src.services.sandbox_webhook_executor import SandboxWebhookExecutor


def test_sandbox_retry_does_not_deliver_the_same_action_twice(app, monkeypatch):
    response = SimpleNamespace(status_code=201, json=lambda: {'receipt_id': 'receipt-1'})
    post = Mock(return_value=response)
    monkeypatch.setattr(
        'src.services.sandbox_webhook_executor.requests.post',
        post,
    )

    with app.app_context():
        user = User(username='sandbox-idempotency', email='sandbox-idempotency@example.com', password_hash='hashed')
        action = UserAction(
            user_id=1,
            action_type='SANDBOX_OUTREACH',
            action_data={'message': 'Validate this idea'},
            approval_status='EXECUTING',
        )
        db.session.add(user)
        db.session.flush()
        action.user_id = user.id
        db.session.add(action)
        db.session.commit()

        executor = SandboxWebhookExecutor()
        executor.execute(action, user.id)

        with pytest.raises(RuntimeError, match='already executed'):
            executor.execute(action, user.id)

        assert post.call_count == 1
        assert SandboxExecutionLog.query.filter_by(action_id=action.id, status='DELIVERED').count() == 1


def test_sandbox_retry_recognizes_legacy_full_payload_hash(app, monkeypatch):
    post = Mock()
    monkeypatch.setattr(
        'src.services.sandbox_webhook_executor.requests.post',
        post,
    )

    with app.app_context():
        user = User(username='sandbox-legacy-idempotency', email='sandbox-legacy@example.com', password_hash='hashed')
        db.session.add(user)
        db.session.flush()
        action = UserAction(
            user_id=user.id,
            action_type='SANDBOX_OUTREACH',
            action_data={'message': 'Legacy delivery'},
            approval_status='EXECUTING',
        )
        db.session.add(action)
        db.session.flush()
        legacy_payload = {
            'request_id': 'legacy-request',
            'action_id': action.id,
            'action_type': action.action_type,
            'user_id': user.id,
            'venture_id': None,
            'phase_id': action.phase_id,
            'source_version': action.source_version,
            'action_data': action.action_data,
            'sent_at': '2026-01-01T00:00:00',
        }
        legacy_hash = hashlib.sha256(
            json.dumps(legacy_payload, sort_keys=True).encode()
        ).hexdigest()
        db.session.add(SandboxExecutionLog(
            user_id=user.id,
            action_id=action.id,
            executor_type='SANDBOX_WEBHOOK',
            execution_mode='LIVE_EXTERNAL_SEND',
            content_hash=legacy_hash,
            outbound_payload=legacy_payload,
            external_request_id='legacy-request',
            external_receipt_id='legacy-receipt',
            approval_id=action.id,
            approval_status='EXECUTING',
            status='DELIVERED',
        ))
        db.session.commit()

        with pytest.raises(RuntimeError, match='already executed'):
            SandboxWebhookExecutor().execute(action, user.id)

    post.assert_not_called()


def test_sandbox_delivery_locks_action_before_sending(app, monkeypatch):
    events = []
    response = SimpleNamespace(status_code=201, json=lambda: {'receipt_id': 'receipt-lock'})
    monkeypatch.setattr(
        'src.services.sandbox_webhook_executor.requests.post',
        Mock(side_effect=lambda *args, **kwargs: (events.append('send'), response)[1]),
    )

    original_with_for_update = Query.with_for_update

    def tracked_with_for_update(query, *args, **kwargs):
        events.append('lock')
        return original_with_for_update(query, *args, **kwargs)

    monkeypatch.setattr(Query, 'with_for_update', tracked_with_for_update)

    with app.app_context():
        user = User(username='sandbox-lock', email='sandbox-lock@example.com', password_hash='hashed')
        db.session.add(user)
        db.session.flush()
        action = UserAction(
            user_id=user.id,
            action_type='SANDBOX_OUTREACH',
            action_data={'message': 'Lock before send'},
            approval_status='EXECUTING',
        )
        db.session.add(action)
        db.session.commit()

        SandboxWebhookExecutor().execute(action, user.id)

    assert events[:2] == ['lock', 'send']
