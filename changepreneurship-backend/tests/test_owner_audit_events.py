import hashlib
import json
from datetime import datetime, timedelta
from uuid import uuid4

import pytest

from src.models.assessment import User, db
from src.models.owner_audit_event import OwnerAuditEvent
from src.services.notification_reminder_worker import NotificationReminderWorker
from src.services.notification_service import NotificationService
from src.services.owner_audit_service import record_owner_event


def _register(client, username):
    response = client.post('/api/auth/register', json={
        'username': username,
        'email': f'{username}@example.test',
        'password': 'SecurePass123!',
    })
    assert response.status_code == 201
    return response.get_json()


def _headers(registration):
    return {'Authorization': f"Bearer {registration['session_token']}"}


def _user(username='audit-owner'):
    user = User(
        username=username,
        email=f'{username}@example.test',
        password_hash='hashed',
    )
    db.session.add(user)
    db.session.commit()
    return user


@pytest.mark.parametrize('private_key', (
    'answers',
    'credentials',
    'notification_body',
    'password',
))
def test_owner_audit_metadata_rejects_private_content_keys(app, private_key):
    with app.app_context():
        user = _user(f'audit-private-{private_key}')

        with pytest.raises(ValueError, match='Unsupported owner audit metadata'):
            record_owner_event(
                user_id=user.id,
                event_type='account.created',
                resource_type='user',
                resource_id=user.id,
                metadata={private_key: 'must-not-persist'},
            )

        assert OwnerAuditEvent.query.count() == 0


@pytest.mark.parametrize(('metadata', 'message'), (
    ({'changed_fields': ['email']}, 'changed fields'),
    ({'delivery_result': 'customer reply text'}, 'delivery result'),
    ({'phase_id': 'private founder answer'}, 'phase'),
    ({'reason': 'private founder answer'}, 'reason'),
    ({'revoked_session_count': -1}, 'session count'),
    ({'status': 'private notification body'}, 'status'),
))
def test_owner_audit_metadata_values_are_closed_and_bounded(
    app,
    metadata,
    message,
):
    with app.app_context():
        user = _user(f'audit-bounded-{message.replace(" ", "-")}')

        with pytest.raises(ValueError, match=message):
            record_owner_event(
                user_id=user.id,
                event_type='account.created',
                resource_type='user',
                resource_id=user.id,
                metadata=metadata,
            )


def test_owner_audit_event_resource_and_identifier_schema_is_closed(app):
    with app.app_context():
        user = _user('audit-name-boundaries')

        event = record_owner_event(
            user_id=user.id,
            event_type='account.created',
            resource_type='user',
            resource_id=user.id,
        )
        db.session.flush()

        assert event.event_type == 'account.created'
        assert event.resource_type == 'user'
        assert event.resource_id == str(user.id)
        assert len(event.correlation_key) == 32

        with pytest.raises(ValueError, match='event type'):
            record_owner_event(
                user_id=user.id,
                event_type='account.private_founder_email',
                resource_type='user',
                resource_id=user.id,
            )
        with pytest.raises(ValueError, match='event resource'):
            record_owner_event(
                user_id=user.id,
                event_type='account.created',
                resource_type='private_founder_email',
                resource_id=user.id,
            )
        for private_identifier in (
            None,
            True,
            'founder@example.test',
            'private-founder',
            -1,
        ):
            with pytest.raises(ValueError, match='positive integer'):
                record_owner_event(
                    user_id=user.id,
                    event_type='account.created',
                    resource_type='user',
                    resource_id=private_identifier,
                )


def test_explicit_long_correlation_keys_are_hashed_without_prefix_collisions(app):
    with app.app_context():
        user = _user('audit-correlation-owner')
        shared_prefix = 'secret-like-correlation-' + ('x' * 128)
        raw_keys = [f'{shared_prefix}-first', f'{shared_prefix}-second']

        events = [
            record_owner_event(
                user_id=user.id,
                event_type='account.created',
                resource_type='user',
                resource_id=user.id,
                correlation_key=raw_key,
            )
            for raw_key in raw_keys
        ]
        db.session.flush()

        stored = [event.correlation_key for event in events]
        assert stored == [
            hashlib.sha256(raw_key.encode('utf-8')).hexdigest()
            for raw_key in raw_keys
        ]
        assert stored[0] != stored[1]
        serialized = json.dumps([event.to_dict() for event in events])
        assert shared_prefix not in serialized
        assert all(raw_key not in serialized for raw_key in raw_keys)


@pytest.mark.parametrize('correlation_key', (
    '',
    '   ',
    'x' * 4097,
    '\u00e9' * 2049,
    '\ud800',
))
def test_invalid_explicit_correlation_input_is_rejected(
    app,
    correlation_key,
):
    with app.app_context():
        user = _user('audit-correlation-boundary')

        with pytest.raises(ValueError, match='correlation key'):
            record_owner_event(
                user_id=user.id,
                event_type='account.created',
                resource_type='user',
                resource_id=user.id,
                correlation_key=correlation_key,
            )


def test_explicit_correlation_accepts_the_exact_utf8_byte_limit(app):
    with app.app_context():
        user = _user('audit-correlation-exact-boundary')
        correlation_key = '\u00e9' * 2048

        event = record_owner_event(
            user_id=user.id,
            event_type='account.created',
            resource_type='user',
            resource_id=user.id,
            correlation_key=correlation_key,
        )
        db.session.flush()

        assert event.correlation_key == hashlib.sha256(
            correlation_key.encode('utf-8')
        ).hexdigest()


def test_notification_audit_hashes_the_exact_stored_dedupe_key(app):
    with app.app_context():
        user = _user('audit-notification-correlation')
        dedupe_key = '  exact-notification-dedupe-key  '

        notification, created = NotificationService.emit(
            user.id,
            kind='audit_test',
            title='Verify exact audit correlation',
            dedupe_key=dedupe_key,
        )
        event = OwnerAuditEvent.query.filter_by(
            user_id=user.id,
            event_type='notification.created',
        ).one()

        assert created is True
        assert notification.dedupe_key == dedupe_key
        assert event.correlation_key == hashlib.sha256(
            notification.dedupe_key.encode('utf-8')
        ).hexdigest()
        assert dedupe_key not in json.dumps(event.to_dict())


def test_owner_audit_event_uses_the_callers_transaction(app):
    with app.app_context():
        user = _user()
        user_id = user.id
        user.username = 'rolled-back-owner'
        record_owner_event(
            user_id=user_id,
            event_type='account.profile_updated',
            resource_type='user',
            resource_id=user_id,
            metadata={'changed_fields': ['username']},
        )

        db.session.rollback()

        assert db.session.get(User, user_id).username == 'audit-owner'
        assert OwnerAuditEvent.query.filter_by(user_id=user_id).count() == 0


def test_owner_audit_events_reject_orm_update_and_delete(app):
    with app.app_context():
        user = _user('audit-append-only')
        event = record_owner_event(
            user_id=user.id,
            event_type='account.created',
            resource_type='user',
            resource_id=user.id,
            metadata={'status': 'ACTIVE'},
        )
        db.session.commit()
        event_id = event.id

        event.event_metadata = {'status': 'INACTIVE'}
        with pytest.raises(RuntimeError, match='append-only'):
            db.session.commit()
        db.session.rollback()

        event = db.session.get(OwnerAuditEvent, event_id)
        db.session.delete(event)
        with pytest.raises(RuntimeError, match='account erasure'):
            db.session.commit()
        db.session.rollback()

        assert db.session.get(OwnerAuditEvent, event_id) is not None


def test_account_and_notification_lifecycle_events_are_metadata_only(app, client):
    registration = _register(client, 'audit-lifecycle')
    user_id = registration['user']['id']
    private_body = 'Private founder notification body'

    with app.app_context():
        notification, created = NotificationService.emit(
            user_id,
            kind='audit_test',
            title='Review a lifecycle event',
            body=private_body,
            data={'private_answer': 'must remain outside the audit ledger'},
        )
        assert created is True
        rows = OwnerAuditEvent.query.filter_by(user_id=user_id).order_by(
            OwnerAuditEvent.id.asc()
        ).all()
        event_types = [row.event_type for row in rows]
        assert event_types == [
            'account.created',
            'account.session_created',
            'notification.created',
        ]
        assert rows[-1].resource_id == str(notification.id)
        serialized = json.dumps([row.to_dict() for row in rows])
        assert private_body not in serialized
        assert 'must remain outside the audit ledger' not in serialized
        assert registration['session_token'] not in serialized


def test_identical_username_update_is_an_audit_free_no_op(app, client):
    registration = _register(client, 'audit-username-no-op')

    response = client.patch(
        '/api/v1/users/me',
        headers=_headers(registration),
        json={'username': registration['user']['username']},
    )

    assert response.status_code == 200
    assert response.json['user']['username'] == registration['user']['username']
    with app.app_context():
        assert OwnerAuditEvent.query.filter_by(
            user_id=registration['user']['id'],
            event_type='account.profile_updated',
        ).count() == 0


def test_notification_mark_read_intentionally_has_no_lifecycle_audit(app, client):
    registration = _register(client, 'audit-read-noise-policy')
    user_id = registration['user']['id']
    with app.app_context():
        notification, created = NotificationService.emit(
            user_id,
            kind='audit_read_policy',
            title='Read-state noise policy',
        )
        assert created is True
        notification_id = notification.id
        event_types_before = [
            event.event_type
            for event in OwnerAuditEvent.query.filter_by(user_id=user_id)
            .order_by(OwnerAuditEvent.id)
            .all()
        ]

    response = client.post(
        f'/api/v1/notifications/{notification_id}/read',
        headers=_headers(registration),
    )

    assert response.status_code == 200
    assert response.json['notification']['read_at'] is not None
    with app.app_context():
        event_types_after = [
            event.event_type
            for event in OwnerAuditEvent.query.filter_by(user_id=user_id)
            .order_by(OwnerAuditEvent.id)
            .all()
        ]
        assert event_types_after == event_types_before


def test_reminder_delivery_records_worker_outcome_without_message_content(
    app,
    client,
):
    registration = _register(client, 'audit-reminder-delivery')
    user_id = registration['user']['id']
    private_body = 'Private reminder message content'

    with app.app_context():
        reminder, created = NotificationService.schedule_reminder(
            user_id,
            operation_id='66666666-6666-4666-8666-666666666666',
            title='Review private evidence',
            body=private_body,
            due_at=datetime.utcnow() + timedelta(minutes=1),
        )
        assert created is True
        reminder.due_at = datetime.utcnow() - timedelta(seconds=1)
        db.session.commit()

        assert NotificationReminderWorker().run_once(
            now=datetime.utcnow()
        ) == 'delivered'
        delivery_event = OwnerAuditEvent.query.filter_by(
            user_id=user_id,
            event_type='reminder.delivery_recorded',
        ).one()
        assert delivery_event.actor_kind == 'WORKER'
        assert delivery_event.event_metadata == {
            'delivery_result': 'DELIVERED',
            'status': 'DELIVERED',
        }
        assert private_body not in json.dumps(delivery_event.to_dict())


def test_privacy_export_contains_only_the_owners_audit_events(app, client):
    owner = _register(client, 'audit-export-owner')
    other = _register(client, 'audit-export-other')

    response = client.get(
        '/api/v1/privacy/export',
        headers=_headers(owner),
    )

    assert response.status_code == 200
    rows = response.get_json()['resources']['owner_audit_event']
    assert rows
    assert {row['user_id'] for row in rows} == {owner['user']['id']}
    assert other['user']['id'] not in {row['user_id'] for row in rows}
    assert all('event_metadata' in row for row in rows)


def test_account_erasure_removes_owned_audit_events(app, client):
    registration = _register(client, 'audit-erasure-owner')
    user_id = registration['user']['id']
    with app.app_context():
        assert OwnerAuditEvent.query.filter_by(user_id=user_id).count() == 2

    response = client.post(
        '/api/v1/privacy/delete-account',
        headers=_headers(registration),
        json={
            'confirm': 'DELETE MY ACCOUNT',
            'deletion_operation_id': str(uuid4()),
        },
    )

    assert response.status_code == 200
    assert response.get_json()['is_complete'] is True
    with app.app_context():
        assert OwnerAuditEvent.query.filter_by(user_id=user_id).count() == 0
        anonymized_user = db.session.get(User, user_id)
        assert anonymized_user.password_hash == 'DELETED'
        assert anonymized_user.created_at is None
