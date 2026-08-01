import hashlib
import json
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import UUID

import pytest
from requests.exceptions import Timeout
from sqlalchemy.orm import Query

from src.models.assessment import User, db
from src.models.sandbox_execution_log import SandboxExecutionLog
from src.models.user_action import UserAction
from src.services.sandbox_webhook_executor import (
    PRE_CONTACT_RETRYABLE,
    SandboxWebhookExecutor,
)


def _receiver_post(client):
    def post(_url, *, data, headers, timeout):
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

    return post


def test_sandbox_retry_does_not_deliver_the_same_action_twice(
    app,
    client,
    monkeypatch,
):
    post = Mock(side_effect=_receiver_post(client))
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
        result = executor.execute(action, user.id)

        with pytest.raises(RuntimeError, match='already executed'):
            executor.execute(action, user.id)

        UUID(result['external_request_id'])
        assert result['external_request_id'] != f'action-{action.id}'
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


def test_sandbox_delivery_locks_action_before_sending(app, client, monkeypatch):
    events = []

    def send(*args, **kwargs):
        events.append('send')
        return _receiver_post(client)(*args, **kwargs)

    monkeypatch.setattr(
        'src.services.sandbox_webhook_executor.requests.post',
        Mock(side_effect=send),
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

    assert 'lock' in events
    assert events.index('lock') < events.index('send')


def test_sandbox_executor_rejects_an_unpersisted_receipt(app, monkeypatch):
    def forged_response(_url, *, data, headers, timeout):
        payload = json.loads(data)
        return SimpleNamespace(
            status_code=200,
            json=lambda: {
                'request_id': payload['request_id'],
                'receipt_id': 'forged-receipt',
            },
            text='',
        )

    monkeypatch.setattr(
        'src.services.sandbox_webhook_executor.requests.post',
        Mock(side_effect=forged_response),
    )

    with app.app_context():
        user = User(
            username='sandbox-forged-receipt',
            email='sandbox-forged-receipt@example.com',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        action = UserAction(
            user_id=user.id,
            action_type='SANDBOX_OUTREACH',
            action_data={'message': 'Reject a forged receipt'},
            approval_status='EXECUTING',
        )
        db.session.add(action)
        db.session.commit()

        with pytest.raises(RuntimeError, match='persist the matching receipt'):
            SandboxWebhookExecutor().execute(action, user.id)

        log = SandboxExecutionLog.query.filter_by(action_id=action.id).one()
        assert log.status == 'PENDING'
        assert log.external_receipt_id is None


def test_sandbox_executor_redacts_remote_failure_details(app, monkeypatch):
    private_detail = 'provider-token=private founder-plan=private'

    def rejected_response(*_args, **_kwargs):
        return SimpleNamespace(
            status_code=503,
            json=lambda: {},
            text=private_detail,
        )

    monkeypatch.setattr(
        'src.services.sandbox_webhook_executor.requests.post',
        Mock(side_effect=rejected_response),
    )

    with app.app_context():
        user = User(
            username='sandbox-private-response',
            email='sandbox-private-response@example.com',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        action = UserAction(
            user_id=user.id,
            action_type='SANDBOX_OUTREACH',
            action_data={'message': 'Redact the remote response'},
            approval_status='EXECUTING',
        )
        db.session.add(action)
        db.session.commit()

        with pytest.raises(RuntimeError) as raised:
            SandboxWebhookExecutor().execute(action, user.id)

        assert str(raised.value) == 'Sandbox receive returned HTTP 503'
        assert private_detail not in str(raised.value)


def test_sandbox_executor_redacts_request_exception_and_cause(app, monkeypatch):
    private_detail = 'provider-token=private founder-plan=private'
    monkeypatch.setattr(
        'src.services.sandbox_webhook_executor.requests.post',
        Mock(side_effect=Timeout(private_detail)),
    )

    with app.app_context():
        user = User(
            username='sandbox-private-timeout',
            email='sandbox-private-timeout@example.com',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        action = UserAction(
            user_id=user.id,
            action_type='SANDBOX_OUTREACH',
            action_data={'message': 'Redact the request exception'},
            approval_status='EXECUTING',
        )
        db.session.add(action)
        db.session.commit()

        with pytest.raises(RuntimeError) as raised:
            SandboxWebhookExecutor().execute(action, user.id)

        log = SandboxExecutionLog.query.filter_by(action_id=action.id).one()
        assert str(raised.value) == 'Sandbox executor failed (Timeout)'
        assert raised.value.__cause__ is None
        assert log.result_summary == 'Sandbox response unavailable: Timeout'
        assert private_detail not in str(raised.value)
        assert private_detail not in log.result_summary


def test_sandbox_definitely_unsent_retry_reuses_persisted_audit_metadata(
    app,
    client,
    monkeypatch,
):
    post = Mock(side_effect=_receiver_post(client))
    monkeypatch.setattr(
        'src.services.sandbox_webhook_executor.requests.post',
        post,
    )

    with app.app_context():
        user = User(
            username='sandbox-pending-metadata',
            email='sandbox-pending-metadata@example.com',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        action = UserAction(
            user_id=user.id,
            action_type='SANDBOX_OUTREACH',
            action_data={'message': 'Reuse persisted delivery metadata'},
            approval_status='EXECUTING',
        )
        db.session.add(action)
        db.session.flush()
        started_at = datetime(2026, 1, 2, 3, 4, 5)
        payload = {
            'request_id': '560717c1-d26d-42b9-aedf-401c3712665f',
            'action_id': action.id,
            'action_type': action.action_type,
            'user_id': user.id,
            'venture_id': None,
            'phase_id': action.phase_id,
            'source_version': action.source_version,
            'action_data': action.action_data,
            'sent_at': started_at.isoformat(),
        }
        content_hash = SandboxExecutionLog.payload_hash({
            key: payload[key]
            for key in (
                'action_id',
                'action_type',
                'user_id',
                'venture_id',
                'phase_id',
                'source_version',
                'action_data',
            )
        })
        db.session.add(SandboxExecutionLog(
            user_id=user.id,
            action_id=action.id,
            connection_id=71,
            executor_type='SANDBOX_WEBHOOK',
            execution_mode='LIVE_EXTERNAL_SEND',
            content_hash=content_hash,
            outbound_payload=payload,
            external_request_id=payload['request_id'],
            execution_started_at=started_at,
            approval_id=action.id,
            approval_status=action.approval_status,
            status='FAILED',
            result_summary=PRE_CONTACT_RETRYABLE,
        ))
        db.session.commit()

        result = SandboxWebhookExecutor().execute(
            action,
            user.id,
            connection_id=72,
        )

        assert result['external_request_id'] == payload['request_id']
        assert result['execution_started_at'] == started_at.isoformat()
        assert result['content_hash'] == content_hash
        assert result['connection_id'] == 71
        assert post.call_count == 1
