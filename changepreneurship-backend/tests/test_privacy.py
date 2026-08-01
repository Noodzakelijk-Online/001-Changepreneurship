import logging
from datetime import datetime
from uuid import uuid4

import pytest

from src.routes import privacy as privacy_routes
from src.models.assessment import Assessment, AssessmentResponse, User, db
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.external_connection import ExternalConnection as CanonicalExternalConnection
from src.models.founder_profile import FounderReadinessProfile
from src.models.market_research import CompetitorEntry
from src.models.mvp_logic import EvidenceRecord
from src.models.mvp_metrics import MeaningfulActivityEvent
from src.models.mvp_infrastructure import (
    ExternalConnection as MvpExternalConnection,
    FounderReadinessProfile as MvpFounderReadinessProfile,
)
from src.models.onboarding import OnboardingSnapshot
from src.models.notification import NotificationReminder
from src.models.subscription import UserSubscription
from src.models.ecosystem import VentureStateSnapshot
from src.models.user_action import BlockerEvent, UserAction
from src.models.venture import Venture
from src.models.workspace import (
    Workspace,
    WorkspaceAuditEvent,
    WorkspaceInvitation,
    WorkspaceMembership,
    invitation_email_digest,
)
from src.services.data_privacy_service import DataPrivacyService
from src.services.insights_report_service import InsightsReportService
from src.services import credit_service
from src.utils import redis_client


def _register(client, username: str):
    response = client.post('/api/auth/register', json={
        'username': username,
        'email': f'{username}@example.test',
        'password': 'SecurePass123!',
        'password_confirmation': 'SecurePass123!',
    })
    assert response.status_code == 201
    return response.json


def _headers(registration: dict):
    return {'Authorization': f"Bearer {registration['session_token']}"}


def _deletion_payload(operation_id=None):
    return {
        'confirm': 'DELETE MY ACCOUNT',
        'deletion_operation_id': operation_id or str(uuid4()),
    }


def test_privacy_export_redacts_credentials_without_removing_usage_token_counts():
    assert DataPrivacyService._is_sensitive_export_column('session_token') is True
    assert DataPrivacyService._is_sensitive_export_column('encrypted_access_token') is True
    assert DataPrivacyService._is_sensitive_export_column('claim_token') is True
    assert DataPrivacyService._is_sensitive_export_column('input_tokens') is False
    assert DataPrivacyService._is_sensitive_export_column('output_tokens') is False


def test_privacy_export_redacts_notification_reminder_claim_token(app, client):
    registration = _register(client, 'privacy_reminder_claim')
    claimed_at = datetime(2026, 7, 31, 8, 15)
    attempt_key = 'ai-insights-attempt:v1:' + ('b' * 64)
    with app.app_context():
        db.session.add(NotificationReminder(
            user_id=registration['user']['id'],
            title='Private reminder',
            body='Follow up with a customer.',
            due_at=datetime(2026, 8, 1, 9, 0),
            status='PROCESSING',
            claim_token='internal-worker-claim-token',
            claimed_at=claimed_at,
        ))
        db.session.commit()
        allowed, _info = credit_service.charge(
            user_id=registration['user']['id'],
            action_type='ai_insights_report',
            category='AI_REASONING',
            actual_cost_eur=0.10,
            description='AI Insights Report token usage',
            input_tokens=10,
            output_tokens=10,
            provider='groq',
            model='test-model',
            attempt_key=attempt_key,
        )
        assert allowed is True

    response = client.get(
        '/api/v1/privacy/export',
        headers=_headers(registration),
    )

    assert response.status_code == 200
    reminder = response.json['resources']['notification_reminder'][0]
    assert reminder['title'] == 'Private reminder'
    assert reminder['status'] == 'PROCESSING'
    assert reminder['claimed_at'] == claimed_at.isoformat()
    assert 'claim_token' not in reminder
    assert 'claim_token' in reminder['_redacted_fields']
    ledger = response.json['resources']['credit_ledger_entry'][0]
    assert ledger['description'] == 'AI Insights Report token usage'
    assert attempt_key not in response.get_data(as_text=True)


def test_privacy_export_failure_hides_private_exception_details(
    client,
    monkeypatch,
    caplog,
):
    registration = _register(client, 'privacy_export_failure')
    private_detail = 'private-export-founder-data'

    def fail_export(_user_id):
        raise RuntimeError(private_detail)

    monkeypatch.setattr(privacy_routes._privacy_svc, '_collect_export', fail_export)
    with caplog.at_level(
        logging.ERROR,
        logger='src.services.data_privacy_service',
    ):
        response = client.get(
            '/api/v1/privacy/export',
            headers=_headers(registration),
        )

    assert response.status_code == 500
    assert response.json == {
        'error': 'Export failed — please try again',
        'success': False,
    }
    assert 'RuntimeError' in caplog.text
    assert private_detail not in caplog.text
    assert private_detail not in response.get_data(as_text=True)


def test_privacy_deletion_failure_hides_private_exception_details(
    client,
    monkeypatch,
    caplog,
):
    registration = _register(client, 'privacy_deletion_failure')
    private_detail = 'private-deletion-founder-data'

    def fail_deletion(_user_id, _operation_hash):
        raise RuntimeError(private_detail)

    monkeypatch.setattr(
        privacy_routes._privacy_svc,
        '_execute_deletion',
        fail_deletion,
    )
    with caplog.at_level(
        logging.ERROR,
        logger='src.services.data_privacy_service',
    ):
        response = client.post(
            '/api/v1/privacy/delete-account',
            headers=_headers(registration),
            json=_deletion_payload(),
        )

    assert response.status_code == 500
    assert response.json == {
        'receipt_id': None,
        'is_complete': False,
        'error': 'Deletion failed — please contact support',
        'success': False,
    }
    assert 'RuntimeError' in caplog.text
    assert private_detail not in caplog.text
    assert private_detail not in response.get_data(as_text=True)
    assert not any(
        header.startswith('session_token=;')
        for header in response.headers.getlist('Set-Cookie')
    )


@pytest.mark.parametrize('path', (
    '/api/v1/privacy/export',
    '/api/v1/privacy/connected-accounts',
))
def test_privacy_reads_require_authenticated_session(client, path):
    response = client.get(path)

    assert response.status_code == 401


def test_privacy_export_contains_the_authenticated_users_profile_and_evidence(app, client):
    registration = _register(client, 'privacy_export_owner')
    with app.app_context():
        user = db.session.get(User, registration['user']['id'])
        user.last_login = datetime(2026, 7, 27, 12, 30)
        user.user_type = 'career_switcher'
        user.user_type_detected_at = datetime(2026, 7, 26, 8, 15)
        user.user_type_confirmed = True
        db.session.add(EvidenceLedgerEntry(
            user_id=registration['user']['id'],
            evidence_type='customer_interview',
            strength='DIRECT',
            description='Interviewed a prospective customer.',
        ))
        db.session.add(OnboardingSnapshot(
            user_id=registration['user']['id'],
            problem_statement='A private onboarding concern.',
            raw_intake={'runway': '6 months'},
        ))
        db.session.add(MvpExternalConnection(
            user_id=registration['user']['id'],
            platform='export-test-platform',
            encrypted_access_token='must-not-leave-the-server',
        ))
        db.session.commit()

    response = client.get('/api/v1/privacy/export', headers=_headers(registration))

    assert response.status_code == 200
    profile = response.json['profile']
    assert profile['id'] == registration['user']['id']
    assert profile['email'] == 'privacy_export_owner@example.test'
    assert profile['username'] == 'privacy_export_owner'
    assert profile['created_at'] is not None
    assert profile['last_login'] == '2026-07-27T12:30:00'
    assert profile['user_type'] == 'career_switcher'
    assert profile['user_type_detected_at'] == '2026-07-26T08:15:00'
    assert profile['user_type_confirmed'] is True
    assert 'password_hash' not in profile
    assert 'password_hash' in profile['_redacted_fields']
    assert response.json['evidence'][0]['description'] == 'Interviewed a prospective customer.'
    onboarding = response.json['resources'][OnboardingSnapshot.__tablename__][0]
    assert onboarding['problem_statement'] == 'A private onboarding concern.'
    assert onboarding['raw_intake'] == {'runway': '6 months'}
    connection = response.json['resources'][MvpExternalConnection.__tablename__][0]
    assert 'encrypted_access_token' not in connection
    assert 'encrypted_access_token' in connection['_redacted_fields']


def test_privacy_export_and_list_include_only_the_owners_canonical_connections(app, client):
    registration = _register(client, 'privacy_connection_owner')
    other_registration = _register(client, 'privacy_connection_other')
    with app.app_context():
        connection = CanonicalExternalConnection(
            user_id=registration['user']['id'],
            platform='EMAIL',
            connection_status='ACTIVE',
            connected_at=datetime(2026, 7, 25, 12, 0),
        )
        connection._encrypted_access_token = 'encrypted-owner-token'
        other_connection = CanonicalExternalConnection(
            user_id=other_registration['user']['id'],
            platform='LINKEDIN',
            connection_status='ACTIVE',
            connected_at=datetime(2026, 7, 25, 13, 0),
        )
        other_connection._encrypted_access_token = 'encrypted-other-token'
        db.session.add_all((connection, other_connection))
        db.session.commit()
        connection_id = connection.id

    headers = _headers(registration)
    exported = client.get('/api/v1/privacy/export', headers=headers)
    listed = client.get('/api/v1/privacy/connected-accounts', headers=headers)

    assert exported.status_code == 200
    assert [account['provider'] for account in exported.json['connected_accounts']] == ['EMAIL']
    assert exported.json['connected_accounts'][0]['connected_at'] == '2026-07-25T12:00:00'
    assert set(exported.json['connected_accounts'][0]) == {'provider', 'connected_at'}
    exported_connections = exported.json['resources'][CanonicalExternalConnection.__tablename__]
    assert len(exported_connections) == 1
    exported_connection = exported_connections[0]
    assert exported_connection['platform'] == 'EMAIL'
    assert 'encrypted_access_token' not in exported_connection
    assert 'encrypted_access_token' in exported_connection['_redacted_fields']
    assert listed.status_code == 200
    assert len(listed.json['connections']) == 1
    listed_connection = listed.json['connections'][0]
    assert listed_connection['id'] == connection_id
    assert listed_connection['provider'] == 'EMAIL'
    assert listed_connection['connected_at'] == '2026-07-25T12:00:00'
    assert 'encrypted_access_token' not in listed_connection


def test_privacy_connected_accounts_reports_query_failures(app, client, monkeypatch):
    registration = _register(client, 'privacy_connection_failure')

    class FailingQuery:
        def filter_by(self, **_kwargs):
            raise RuntimeError('forced connection query failure')

    monkeypatch.setattr(CanonicalExternalConnection, 'query', FailingQuery())
    response = client.get(
        '/api/v1/privacy/connected-accounts',
        headers=_headers(registration),
    )

    assert response.status_code == 500
    assert response.json == {
        'error': 'Connected accounts could not be loaded',
        'success': False,
    }


def test_privacy_delete_requires_confirmation_and_invalidates_the_session(app, client):
    registration = _register(client, 'privacy_delete_owner')
    headers = _headers(registration)
    with app.app_context():
        user = db.session.get(User, registration['user']['id'])
        user.last_login = datetime(2026, 7, 27, 12, 30)
        user.user_type = 'impact_founder'
        user.user_type_detected_at = datetime(2026, 7, 26, 8, 15)
        user.user_type_confirmed = True
        db.session.add(FounderReadinessProfile(user_id=registration['user']['id']))
        db.session.add(VentureStateSnapshot(
            user_id=registration['user']['id'],
            snapshot_data={'founder_name': 'privacy_delete_owner'},
        ))
        db.session.add(MvpExternalConnection(
            user_id=registration['user']['id'],
            platform='test-platform',
            encrypted_access_token='encrypted-token',
        ))
        canonical_connection = CanonicalExternalConnection(
            user_id=registration['user']['id'],
            platform='EMAIL',
        )
        canonical_connection._encrypted_access_token = 'encrypted-canonical-token'
        db.session.add(canonical_connection)
        db.session.add(MvpFounderReadinessProfile(user_id=registration['user']['id']))
        db.session.add(BlockerEvent(
            user_id=registration['user']['id'],
            blocker_type='test_blocker',
            severity_level=1,
        ))
        db.session.add(Venture(user_id=registration['user']['id'], venture_name='Private venture'))
        db.session.commit()

    missing_confirmation = client.post('/api/v1/privacy/delete-account', headers=headers, json={})

    assert missing_confirmation.status_code == 422
    invalid_operation = client.post(
        '/api/v1/privacy/delete-account',
        headers=headers,
        json={
            'confirm': 'DELETE MY ACCOUNT',
            'deletion_operation_id': 'not-a-recovery-uuid',
        },
    )
    assert invalid_operation.status_code == 422
    assert invalid_operation.json['code'] == 'invalid_deletion_operation'

    deleted = client.post(
        '/api/v1/privacy/delete-account',
        headers=headers,
        json=_deletion_payload(),
    )

    assert deleted.status_code == 200
    assert deleted.json['is_complete'] is True
    assert deleted.json['counts']['user_anonymized'] == 1
    assert any(
        header.startswith('session_token=;') and 'Path=/' in header
        for header in deleted.headers.getlist('Set-Cookie')
    )
    assert client.get('/api/v1/privacy/export', headers=headers).status_code == 401
    with app.app_context():
        user = db.session.get(User, registration['user']['id'])
        assert user is not None
        assert user.email.endswith('@anonymized.invalid')
        assert user.username.startswith('deleted_')
        assert user.password_hash == 'DELETED'
        assert user.created_at is None
        assert user.last_login is None
        assert user.user_type is None
        assert user.user_type_detected_at is None
        assert user.user_type_confirmed is False
        assert FounderReadinessProfile.query.filter_by(user_id=user.id).count() == 0
        assert VentureStateSnapshot.query.filter_by(user_id=user.id).count() == 0
        assert MvpExternalConnection.query.filter_by(user_id=user.id).count() == 0
        assert CanonicalExternalConnection.query.filter_by(user_id=user.id).count() == 0
        assert MvpFounderReadinessProfile.query.filter_by(user_id=user.id).count() == 0
        assert BlockerEvent.query.filter_by(user_id=user.id).count() == 0
        assert Venture.query.filter_by(user_id=user.id).count() == 0


def test_lost_delete_response_is_recovered_without_an_erased_session(app, client):
    registration = _register(client, 'privacy_lost_http_success')
    operation_id = str(uuid4())

    deleted = client.post(
        '/api/v1/privacy/delete-account',
        headers=_headers(registration),
        json=_deletion_payload(operation_id),
    )
    assert deleted.status_code == 200
    original_receipt_id = deleted.json['receipt_id']

    anonymous_client = app.test_client()
    recovered = anonymous_client.post(
        '/api/v1/privacy/delete-account/recover',
        json={'deletion_operation_id': operation_id},
    )
    repeated = anonymous_client.post(
        '/api/v1/privacy/delete-account/recover',
        json={'deletion_operation_id': operation_id},
    )

    assert recovered.status_code == repeated.status_code == 200
    assert recovered.json == repeated.json
    assert recovered.json['receipt_id'] == original_receipt_id
    assert recovered.json['is_complete'] is True
    assert set(recovered.json) == {
        'deleted_at',
        'is_complete',
        'receipt_id',
    }
    assert any(
        header.startswith('session_token=;') and 'Path=/' in header
        for header in recovered.headers.getlist('Set-Cookie')
    )


def test_deletion_recovery_unknown_and_invalid_bearers_fail_identically(
    app,
    client,
):
    invalid = client.post(
        '/api/v1/privacy/delete-account/recover',
        json={'deletion_operation_id': 'founder@example.test'},
    )
    unknown = client.post(
        '/api/v1/privacy/delete-account/recover',
        json={'deletion_operation_id': str(uuid4())},
    )

    assert invalid.status_code == unknown.status_code == 404
    assert invalid.json == unknown.json == {
        'error': 'Deletion receipt not found',
        'success': False,
    }
    assert not any(
        header.startswith('session_token=;')
        for header in invalid.headers.getlist('Set-Cookie')
    )


def test_privacy_delete_fences_and_removes_only_the_owners_insights_cache(
    app,
    client,
    monkeypatch,
):
    registration = _register(client, 'privacy_cache_owner')
    owner_id = registration['user']['id']
    other_id = owner_id + 1_000_000

    class RecordingRedis:
        def __init__(self):
            self.values = {
                f'insights:report:{owner_id}:first': 'private-report-one',
                f'insights:report:{owner_id}:second': 'private-report-two',
                f'insights:report:{other_id}:first': 'other-report',
            }

        def set(self, key, value):
            self.values[key] = value
            return True

        def scan_iter(self, pattern):
            prefix = pattern.removesuffix('*')
            return [key for key in self.values if key.startswith(prefix)]

        def delete(self, key):
            return int(self.values.pop(key, None) is not None)

    redis = RecordingRedis()
    monkeypatch.setattr(
        InsightsReportService,
        '_get_redis',
        lambda _service: redis,
    )

    deleted = client.post(
        '/api/v1/privacy/delete-account',
        headers=_headers(registration),
        json=_deletion_payload(),
    )

    assert deleted.status_code == 200
    assert deleted.json['is_complete'] is True
    assert deleted.json['counts']['insights_report_cache_invalidated'] == 1
    assert redis.values[f'insights:erasure:{owner_id}'] == '1'
    assert not any(
        key.startswith(f'insights:report:{owner_id}:')
        for key in redis.values
    )
    assert redis.values[f'insights:report:{other_id}:first'] == 'other-report'


def test_privacy_delete_evicts_every_cached_session(app, client, monkeypatch):
    class RecordingRedis:
        def __init__(self):
            self.values = {}

        def set(self, key, value, ex=None):
            self.values[key] = str(value)
            return True

        def get(self, key):
            return self.values.get(key)

        def scan_iter(self, pattern):
            prefix = pattern.removesuffix('*')
            return [key for key in self.values if key.startswith(prefix)]

        def delete(self, key):
            return int(self.values.pop(key, None) is not None)

    redis = RecordingRedis()
    monkeypatch.setattr(redis_client, 'get_redis', lambda: redis)
    monkeypatch.setattr(
        InsightsReportService,
        '_get_redis',
        lambda _service: redis,
    )
    registration = _register(client, 'privacy_session_cache')
    login = client.post('/api/auth/login', json={
        'username': 'privacy_session_cache',
        'password': 'SecurePass123!',
    })
    assert login.status_code == 200
    tokens = [registration['session_token'], login.json['session_token']]
    assert all(f'session:{token}' in redis.values for token in tokens)

    deleted = client.post(
        '/api/v1/privacy/delete-account',
        headers=_headers(registration),
        json=_deletion_payload(),
    )

    assert deleted.status_code == 200
    assert deleted.json['is_complete'] is True
    assert all(f'session:{token}' not in redis.values for token in tokens)
    for token in tokens:
        assert client.get(
            '/api/auth/verify',
            headers={'Authorization': f'Bearer {token}'},
        ).status_code == 401


def test_privacy_delete_rolls_back_when_configured_session_cache_is_unavailable(
    app,
    client,
    monkeypatch,
):
    monkeypatch.setenv('REDIS_URL', 'redis://configured-but-unavailable.test/0')
    monkeypatch.setattr(redis_client, 'get_redis', lambda: None)
    monkeypatch.setattr(
        InsightsReportService,
        'invalidate_cache',
        lambda *_: True,
    )
    registration = _register(client, 'privacy_session_cache_failure')
    user_id = registration['user']['id']

    response = client.post(
        '/api/v1/privacy/delete-account',
        headers=_headers(registration),
        json=_deletion_payload(),
    )

    assert response.status_code == 500
    assert response.json['is_complete'] is False
    assert response.json['receipt_id'] is None
    assert response.json['code'] == 'session_cache_eviction_failed'
    with app.app_context():
        assert db.session.get(User, user_id).password_hash != 'DELETED'
        from src.models.account_erasure_receipt import AccountErasureReceipt
        assert AccountErasureReceipt.query.filter_by(
            anonymized_user_id=user_id,
        ).count() == 0


def test_privacy_delete_fails_closed_when_insights_cache_cannot_be_fenced(
    app,
    client,
    monkeypatch,
):
    registration = _register(client, 'privacy_cache_failure')
    owner_id = registration['user']['id']

    class UnavailableRedis:
        def set(self, _key, _value):
            raise RuntimeError('cache unavailable')

    monkeypatch.setattr(
        InsightsReportService,
        '_get_redis',
        lambda _service: UnavailableRedis(),
    )

    response = client.post(
        '/api/v1/privacy/delete-account',
        headers=_headers(registration),
        json=_deletion_payload(),
    )

    assert response.status_code == 500
    assert response.json == {
        'receipt_id': None,
        'is_complete': False,
        'error': (
            'Deletion could not safely clear cached AI insights; '
            'no account data was changed.'
        ),
        'errors': [{
            'resource': 'insights_report_cache',
            'code': 'delete_failed',
        }],
        'success': False,
    }
    with app.app_context():
        user = db.session.get(User, owner_id)
        assert user.email == 'privacy_cache_failure@example.test'
        assert user.password_hash != 'DELETED'


def test_privacy_delete_refuses_to_claim_success_while_a_recurring_subscription_is_active(app, client):
    registration = _register(client, 'privacy_subscription_owner')
    headers = _headers(registration)
    with app.app_context():
        db.session.add(UserSubscription(
            user_id=registration['user']['id'],
            stripe_subscription_id='sub_active_test',
        ))
        db.session.commit()

    response = client.post(
        '/api/v1/privacy/delete-account',
        headers=headers,
        json=_deletion_payload(),
    )

    assert response.status_code == 409
    assert response.json['code'] == 'active_subscription'
    with app.app_context():
        user = db.session.get(User, registration['user']['id'])
        assert user.email == 'privacy_subscription_owner@example.test'


def test_deleted_account_cannot_receive_new_owner_rows(app):
    with app.app_context():
        user = User(
            username='privacy_deleted_gate_owner',
            email='privacy_deleted_gate_owner@example.test',
            password_hash='DELETED',
        )
        db.session.add(user)
        db.session.commit()

        db.session.add(EvidenceLedgerEntry(
            user_id=user.id,
            evidence_type='customer_interview',
            strength='DIRECT',
            description='must not be accepted after account deletion',
        ))
        with pytest.raises(ValueError, match='deleted accounts cannot receive new data'):
            db.session.commit()
        db.session.rollback()

        db.session.add(Workspace(name='must not survive account deletion', owner_id=user.id))
        with pytest.raises(ValueError, match='deleted accounts cannot receive new data'):
            db.session.commit()
        db.session.rollback()

        user.last_login = datetime.utcnow()
        with pytest.raises(ValueError, match='deleted accounts cannot receive new data'):
            db.session.commit()
        db.session.rollback()

        active_owner = User(
            username='privacy_active_audit_owner',
            email='privacy_active_audit_owner@example.test',
            password_hash='hashed',
        )
        db.session.add(active_owner)
        db.session.flush()
        workspace = Workspace(name='Active audit workspace', owner_id=active_owner.id)
        db.session.add(workspace)
        db.session.flush()
        db.session.add(WorkspaceAuditEvent(
            workspace_id=workspace.id,
            event_type='must_not_reference_deleted_actor',
            actor_user_id=user.id,
            subject_user_id=active_owner.id,
        ))
        with pytest.raises(ValueError, match='deleted accounts cannot receive new data'):
            db.session.commit()
        db.session.rollback()


def test_deleted_account_can_remove_lingering_owner_rows(app):
    with app.app_context():
        user = User(
            username='privacy_deleted_cleanup_owner',
            email='privacy_deleted_cleanup_owner@example.test',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        lingering_entry = EvidenceLedgerEntry(
            user_id=user.id,
            evidence_type='customer_interview',
            strength='DIRECT',
            description='legacy row awaiting deletion-only cleanup',
        )
        db.session.add(lingering_entry)
        db.session.commit()

        user.password_hash = 'DELETED'
        db.session.commit()
        lingering_entry_id = lingering_entry.id

        db.session.delete(lingering_entry)
        db.session.commit()

        assert db.session.get(EvidenceLedgerEntry, lingering_entry_id) is None

        db.session.add(EvidenceLedgerEntry(
            user_id=user.id,
            evidence_type='customer_interview',
            strength='DIRECT',
            description='must still be rejected after deletion-only cleanup',
        ))
        with pytest.raises(ValueError, match='deleted accounts cannot receive new data'):
            db.session.commit()
        db.session.rollback()

        user.last_login = datetime.utcnow()
        with pytest.raises(ValueError, match='deleted accounts cannot receive new data'):
            db.session.commit()
        db.session.rollback()


def test_privacy_delete_rolls_back_when_a_purge_step_fails(app, client, monkeypatch):
    registration = _register(client, 'privacy_rollback_owner')
    headers = _headers(registration)
    with app.app_context():
        db.session.add(UserAction(
            user_id=registration['user']['id'],
            action_type='DRAFT_DOCUMENT',
            action_data={'title': 'rollback test'},
        ))
        db.session.add(EvidenceLedgerEntry(
            user_id=registration['user']['id'],
            evidence_type='customer_interview',
            strength='DIRECT',
            description='Must survive a failed deletion transaction.',
        ))
        db.session.commit()

    class FailingRows:
        def count(self):
            return 0

        def delete(self):
            raise RuntimeError('forced user-action purge failure')

    class FailingQuery:
        def filter_by(self, **_kwargs):
            return FailingRows()

    monkeypatch.setattr(UserAction, 'query', FailingQuery())
    response = client.post(
        '/api/v1/privacy/delete-account',
        headers=headers,
        json=_deletion_payload(),
    )

    assert response.status_code == 500
    assert response.json['is_complete'] is False
    with app.app_context():
        user = db.session.get(User, registration['user']['id'])
        assert user.email == 'privacy_rollback_owner@example.test'
        assert EvidenceLedgerEntry.query.filter_by(user_id=user.id).count() == 1
    monkeypatch.undo()
    assert client.get('/api/v1/privacy/export', headers=headers).status_code == 200


def test_privacy_delete_purges_every_mapped_user_owned_model_and_child_rows(app, client):
    registration = _register(client, 'privacy_complete_purge_owner')
    user_id = registration['user']['id']
    headers = _headers(registration)
    with app.app_context():
        assessment = Assessment(user_id=user_id, phase_id='market', phase_name='Market Research')
        db.session.add(assessment)
        db.session.flush()
        assessment_id = assessment.id
        db.session.add(AssessmentResponse(
            assessment_id=assessment_id,
            section_id='market',
            question_id='problem',
            question_text='What problem are you solving?',
            response_type='text',
            response_value='A private founder problem.',
        ))
        db.session.add(OnboardingSnapshot(
            user_id=user_id,
            problem_statement='Sensitive intake details.',
            raw_intake={'runway': '6 months'},
        ))
        db.session.add(CompetitorEntry(user_id=user_id, name='Private competitor'))
        db.session.add(EvidenceRecord(
            user_id=user_id,
            claim='A private MVP evidence record.',
        ))
        db.session.add(MeaningfulActivityEvent(
            user_id=user_id,
            activity_type='evidence_uploaded',
            is_meaningful=True,
        ))
        db.session.commit()

    response = client.post(
        '/api/v1/privacy/delete-account',
        headers=headers,
        json=_deletion_payload(),
    )

    assert response.status_code == 200
    assert response.json['is_complete'] is True
    with app.app_context():
        for mapper in db.Model.registry.mappers:
            model = mapper.class_
            if model is not User and 'user_id' in mapper.local_table.c:
                assert model.query.filter_by(user_id=user_id).count() == 0, model.__tablename__
        assert AssessmentResponse.query.filter_by(assessment_id=assessment_id).count() == 0


def test_privacy_export_and_deletion_handle_owned_workspaces_without_exposing_members(app, client):
    owner = _register(client, 'privacy_workspace_owner')
    member = _register(client, 'privacy_workspace_member')
    shared_owner = _register(client, 'privacy_workspace_shared_owner')
    owner_id = owner['user']['id']
    member_id = member['user']['id']

    with app.app_context():
        owned_workspace = Workspace(name='Private owner workspace', owner_id=owner_id)
        shared_workspace = Workspace(name='Shared workspace', owner_id=shared_owner['user']['id'])
        db.session.add_all((owned_workspace, shared_workspace))
        db.session.flush()
        db.session.add_all((
            WorkspaceMembership(workspace_id=owned_workspace.id, user_id=owner_id, role='owner'),
            WorkspaceMembership(workspace_id=owned_workspace.id, user_id=member_id, role='member'),
            WorkspaceMembership(workspace_id=shared_workspace.id, user_id=shared_owner['user']['id'], role='owner'),
            WorkspaceMembership(workspace_id=shared_workspace.id, user_id=owner_id, role='reviewer'),
            WorkspaceInvitation(
                workspace_id=shared_workspace.id,
                email_digest=invitation_email_digest(
                    owner['user']['email'], app.config['INVITATION_LOOKUP_KEY']
                ),
                token_hash='1' * 64,
                role='reviewer',
                expires_at=datetime.max,
            ),
            WorkspaceInvitation(
                workspace_id=shared_workspace.id,
                email_digest=invitation_email_digest(
                    member['user']['email'], app.config['INVITATION_LOOKUP_KEY']
                ),
                token_hash='2' * 64,
                role='member',
                status='ACCEPTED',
                invited_by_user_id=owner_id,
                accepted_by_user_id=member_id,
                expires_at=datetime.max,
            ),
            WorkspaceAuditEvent(
                workspace_id=shared_workspace.id,
                event_type='review.approved',
                actor_user_id=owner_id,
                subject_user_id=member_id,
            ),
            WorkspaceAuditEvent(
                workspace_id=shared_workspace.id,
                event_type='review.submitted',
                actor_user_id=member_id,
                subject_user_id=owner_id,
            ),
            UserAction(user_id=owner_id, workspace_id=owned_workspace.id, action_type='SEND_MESSAGE'),
            UserAction(
                user_id=member_id,
                workspace_id=owned_workspace.id,
                action_type='SEND_MESSAGE',
                audit_trail=[{
                    'event': 'APPROVED',
                    'at': '2026-07-28T00:00:00',
                    'by': f'user:{owner_id}',
                    'data': {
                        'review_decision': 'approve',
                        'reviewer_user_id': owner_id,
                        'subject_user_id': member_id,
                    },
                }],
            ),
        ))
        db.session.commit()
        owned_workspace_id = owned_workspace.id
        shared_workspace_id = shared_workspace.id

    exported = client.get('/api/v1/privacy/export', headers=_headers(owner))

    assert exported.status_code == 200
    assert 'workspace' not in exported.json['resources']
    assert 'workspace_membership' not in exported.json['resources']
    assert 'workspace_invitation' not in exported.json['resources']
    assert 'workspace_audit_event' not in exported.json['resources']
    assert exported.json['owned_workspaces'] == [{
        'id': owned_workspace_id,
        'name': 'Private owner workspace',
        'created_at': exported.json['owned_workspaces'][0]['created_at'],
        'updated_at': exported.json['owned_workspaces'][0]['updated_at'],
        'memberships': [
            {
                'role': 'owner', 'is_owner': True, 'revoked_at': None,
                'created_at': exported.json['owned_workspaces'][0]['memberships'][0]['created_at'],
            },
            {
                'role': 'member', 'is_owner': False, 'revoked_at': None,
                'created_at': exported.json['owned_workspaces'][0]['memberships'][1]['created_at'],
            },
        ],
    }]
    assert exported.json['member_workspaces'] == [{
        'workspace': {
            'id': shared_workspace_id,
            'name': 'Shared workspace',
            'created_at': exported.json['member_workspaces'][0]['workspace']['created_at'],
            'updated_at': exported.json['member_workspaces'][0]['workspace']['updated_at'],
        },
        'membership': {
            'id': exported.json['member_workspaces'][0]['membership']['id'],
            'role': 'reviewer',
            'revoked_at': None,
            'created_at': exported.json['member_workspaces'][0]['membership']['created_at'],
            'updated_at': exported.json['member_workspaces'][0]['membership']['updated_at'],
        },
    }]
    assert 'owner_id' not in exported.json['member_workspaces'][0]['workspace']
    assert 'user_id' not in exported.json['member_workspaces'][0]['membership']

    deleted = client.post(
        '/api/v1/privacy/delete-account',
        headers=_headers(owner),
        json=_deletion_payload(),
    )

    assert deleted.status_code == 200
    assert deleted.json['is_complete'] is True
    assert deleted.json['counts']['workspace'] == 1
    assert deleted.json['counts']['workspace_membership'] == 3
    assert deleted.json['counts']['workspace_invitation'] == 1
    assert deleted.json['counts']['workspace_invitations_redacted'] == 1
    assert deleted.json['counts']['workspace_audit_events_redacted'] == 2
    assert deleted.json['counts']['user_action_audit_trails_redacted'] == 1
    assert deleted.json['counts']['workspace_action_links_cleared'] == 2
    with app.app_context():
        assert db.session.get(Workspace, owned_workspace_id) is None
        assert WorkspaceMembership.query.filter_by(workspace_id=owned_workspace_id).count() == 0
        assert db.session.get(Workspace, shared_workspace_id) is not None
        assert WorkspaceMembership.query.filter_by(workspace_id=shared_workspace_id, user_id=owner_id).count() == 0
        surviving_invitation = WorkspaceInvitation.query.filter_by(
            workspace_id=shared_workspace_id
        ).one()
        assert surviving_invitation.invited_by_user_id is None
        assert surviving_invitation.accepted_by_user_id == member_id
        audit_events = WorkspaceAuditEvent.query.filter_by(
            workspace_id=shared_workspace_id
        ).order_by(WorkspaceAuditEvent.id).all()
        assert audit_events[0].actor_user_id is None
        assert audit_events[0].subject_user_id == member_id
        assert audit_events[1].actor_user_id == member_id
        assert audit_events[1].subject_user_id is None
        member_action = UserAction.query.filter_by(user_id=member_id).one()
        assert member_action.workspace_id is None
        assert member_action.audit_trail[0]['by'] == 'deleted_user'
        assert member_action.audit_trail[0]['data']['reviewer_user_id'] is None
        assert member_action.audit_trail[0]['data']['subject_user_id'] == member_id


def test_secret_key_rotation_does_not_leave_the_deleted_invitee_digest(
    app,
    client,
):
    owner = _register(client, 'privacy_invite_rotation_owner')
    target = _register(client, 'privacy_invite_rotation_target')
    other = _register(client, 'privacy_invite_rotation_other')
    workspace = client.post(
        '/api/v1/workspaces',
        headers=_headers(owner),
        json={'name': 'Rotation-safe invitations'},
    )
    assert workspace.status_code == 201
    workspace_id = workspace.json['workspace']['id']
    for registration in (target, other):
        invited = client.post(
            f'/api/v1/workspaces/{workspace_id}/members',
            headers=_headers(owner),
            json={
                'email': registration['user']['email'],
                'role': 'member',
            },
        )
        assert invited.status_code == 202

    with app.app_context():
        target_digest = invitation_email_digest(target['user']['email'])
        other_digest = invitation_email_digest(other['user']['email'])
        assert WorkspaceInvitation.query.filter_by(
            workspace_id=workspace_id,
            email_digest=target_digest,
        ).count() == 1
        app.config['SECRET_KEY'] = 'rotated-session-secret'

    deleted = client.post(
        '/api/v1/privacy/delete-account',
        headers=_headers(target),
        json=_deletion_payload(),
    )

    assert deleted.status_code == 200
    with app.app_context():
        assert WorkspaceInvitation.query.filter_by(
            workspace_id=workspace_id,
            email_digest=target_digest,
        ).count() == 0
        surviving = WorkspaceInvitation.query.filter_by(
            workspace_id=workspace_id,
        ).one()
        assert surviving.email_digest == other_digest
        assert surviving.status == 'PENDING'
