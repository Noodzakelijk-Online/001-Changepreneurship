import json
import logging
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest

from src.routes import dashboard as dashboard_routes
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
from src.models.credits import (
    CHECKOUT_STATUS_PARTIALLY_REVERSED,
    CreditCheckoutIntent,
    CreditPurchaseAdjustment,
)
from src.models.subscription import UserSubscription
from src.models.ecosystem import VentureStateSnapshot
from src.models.user_action import BlockerEvent, UserAction
from src.models.venture import Venture
from src.models.vos_records import (
    AutomationJobRecord,
    FinancialRecord,
    OpportunityRecord,
    OpportunityStageRecord,
)
from src.models.workspace import (
    Workspace,
    WorkspaceAuditEvent,
    WorkspaceInvitation,
    WorkspaceMembership,
    invitation_email_digest,
)
from src.services.data_privacy_service import DataPrivacyService
from src.services.insights_report_service import InsightsReportService
from src.services.personal_cache_service import (
    dashboard_summary_cache_key,
    personal_cache_erasure_fence_key,
)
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


def _assert_dashboard_data_blocked(response, private_marker):
    assert response.status_code == 503
    assert response.json['success'] is False
    assert response.json['error_code'] == 'DASHBOARD_DATA_UNAVAILABLE'
    assert response.json['retryable'] is True
    assert 'data' not in response.json
    assert private_marker not in response.get_data(as_text=True)


class _ErasureRedis:
    def __init__(self):
        self.values = {}

    def set(self, key, value, ex=None):
        del ex
        self.values[key] = str(value)
        return True

    def get(self, key):
        return self.values.get(key)

    def eval(self, script, numkeys, *args):
        assert numkeys == 2
        fence_key, cache_key = args[:2]
        if 'GET' in script:
            if fence_key in self.values:
                return [0, None]
            return [1, self.values.get(cache_key)]
        if 'SETEX' in script:
            if fence_key in self.values:
                return 0
            _ttl, value = args[2:]
            self.values[cache_key] = value
            return 1
        raise AssertionError('unexpected Lua script')

    def delete(self, key):
        return int(self.values.pop(key, None) is not None)

    def scan_iter(self, pattern):
        prefix = pattern.removesuffix('*')
        return [key for key in self.values if key.startswith(prefix)]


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


def test_privacy_export_sanitizes_financial_ids_and_erasure_detaches_records(
    app,
    client,
):
    registration = _register(client, 'privacy_billing_record')
    user_id = registration['user']['id']
    with app.app_context():
        intent = CreditCheckoutIntent(
            checkout_key='private-checkout-key',
            user_id=user_id,
            credits=100,
            amount_cents=1000,
            currency='eur',
            status=CHECKOUT_STATUS_PARTIALLY_REVERSED,
            provider_session_id='cs_private',
            provider_payment_intent_id='pi_private',
            provider_charge_id='ch_private',
            provider_livemode=False,
            reversed_amount_cents=100,
            reversed_credits=10,
            expires_at=datetime.utcnow() + timedelta(hours=1),
        )
        db.session.add(intent)
        db.session.flush()
        adjustment = CreditPurchaseAdjustment(
            checkout_intent_id=intent.id,
            user_id=user_id,
            provider_object_id='re_private',
            provider_charge_id='ch_private',
            kind='REFUND',
            status='succeeded',
            amount_cents=100,
            effective_amount_cents=100,
            is_active=True,
            provider_event_id='evt_private',
            last_event_created=1_700_000_000,
            last_financial_event_created=1_700_000_000,
            last_financial_event_type='refund.updated',
        )
        db.session.add(adjustment)
        financial_record = FinancialRecord(
            user_id=user_id,
            record_kind='COST',
            record_basis='ACTUAL',
            amount=145.25,
            currency='EUR',
            period_start=date(2026, 9, 1),
            period_end=date(2026, 9, 30),
            source_label='Founder-provided expense record',
        )
        db.session.add(financial_record)
        db.session.commit()
        intent_id = intent.id
        adjustment_id = adjustment.id
        financial_record_id = financial_record.id

    exported = client.get(
        '/api/v1/privacy/export',
        headers=_headers(registration),
    )

    assert exported.status_code == 200
    exported_intent = exported.json['resources']['credit_checkout_intent'][0]
    exported_adjustment = (
        exported.json['resources']['credit_purchase_adjustment'][0]
    )
    exported_financial_record = exported.json['resources']['financial_record'][0]
    assert exported_intent['reversed_credits'] == 10
    assert exported_adjustment['kind'] == 'REFUND'
    assert exported_adjustment['effective_amount_cents'] == 100
    assert exported_financial_record['record_basis'] == 'ACTUAL'
    assert exported_financial_record['source_label'] == 'Founder-provided expense record'
    for private_value in (
        'private-checkout-key',
        'cs_private',
        'pi_private',
        'ch_private',
        're_private',
        'evt_private',
    ):
        assert private_value not in exported.get_data(as_text=True)

    deleted = client.post(
        '/api/v1/privacy/delete-account',
        headers=_headers(registration),
        json=_deletion_payload(),
    )
    assert deleted.status_code == 200
    assert deleted.json['counts']['credit_checkout_intents_retained'] == 1
    assert deleted.json['counts']['credit_purchase_adjustment'] == 1
    retained_note = deleted.json['retained_note']
    assert 'pseudonymized financial-reconciliation data' in retained_note
    assert 'not anonymous' in retained_note
    assert 're-associate them through its Stripe account' in retained_note
    assert 'applicable lawful basis' in retained_note
    assert 'retention duration' in retained_note
    assert 'All personal data has been removed or anonymized' not in retained_note
    with app.app_context():
        retained_intent = db.session.get(CreditCheckoutIntent, intent_id)
        retained_adjustment = db.session.get(
            CreditPurchaseAdjustment,
            adjustment_id,
        )
        assert retained_intent.user_id is None
        assert retained_adjustment.user_id is None
        assert db.session.get(FinancialRecord, financial_record_id) is None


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


def test_privacy_export_includes_only_the_owners_mvp_readiness_profiles(app, client):
    registration = _register(client, 'privacy_mvp_readiness_export_owner')
    other_registration = _register(client, 'privacy_mvp_readiness_export_other')
    with app.app_context():
        owner_profile = MvpFounderReadinessProfile(
            user_id=registration['user']['id'],
            venture_readiness_status='ready_with_gaps',
            summary='Owner readiness summary.',
        )
        owner_profile.set_dimension('financial_readiness', {
            'status': 'strong',
            'evidence_note': 'Owner-private financial evidence.',
        })
        other_profile = MvpFounderReadinessProfile(
            user_id=other_registration['user']['id'],
            venture_readiness_status='not_ready',
            summary='Other user readiness summary.',
        )
        db.session.add_all((owner_profile, other_profile))
        db.session.commit()
        owner_profile_id = owner_profile.id

    exported = client.get(
        '/api/v1/privacy/export',
        headers=_headers(registration),
    )

    assert exported.status_code == 200
    rows = exported.json['resources'][MvpFounderReadinessProfile.__tablename__]
    assert len(rows) == 1
    assert rows[0]['id'] == owner_profile_id
    assert rows[0]['user_id'] == registration['user']['id']
    assert rows[0]['venture_readiness_status'] == 'ready_with_gaps'
    assert json.loads(rows[0]['financial_readiness']) == {
        'status': 'strong',
        'evidence_note': 'Owner-private financial evidence.',
    }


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
                dashboard_summary_cache_key(owner_id): 'private-dashboard',
                dashboard_summary_cache_key(other_id): 'other-dashboard',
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
    assert dashboard_summary_cache_key(owner_id) not in redis.values
    assert redis.values[f'insights:report:{other_id}:first'] == 'other-report'
    assert redis.values[dashboard_summary_cache_key(other_id)] == 'other-dashboard'


def test_dashboard_in_flight_generation_cannot_publish_after_erasure_fence(
    client,
    monkeypatch,
):
    registration = _register(client, 'privacy_dashboard_cache_race')
    owner_id = registration['user']['id']

    class RaceRedis:
        def __init__(self):
            self.values = {}

        def set(self, key, value):
            self.values[key] = value
            return True

        def eval(self, script, numkeys, *args):
            assert numkeys == 2
            fence_key, cache_key = args[:2]
            if 'GET' in script:
                if fence_key in self.values:
                    return [0, None]
                return [1, self.values.get(cache_key)]
            if 'SETEX' in script:
                if fence_key in self.values:
                    return 0
                _ttl, value = args[2:]
                self.values[cache_key] = value
                return 1
            raise AssertionError('unexpected Lua script')

    redis = RaceRedis()
    monkeypatch.setattr(dashboard_routes, 'get_redis_client', lambda: redis)

    def generate_after_erasure_started(user_id):
        assert user_id == owner_id
        redis.set(personal_cache_erasure_fence_key(user_id), '1')
        return {'private_founder_summary': 'must not be republished'}

    monkeypatch.setattr(
        dashboard_routes.dashboard_service,
        'generate_executive_summary',
        generate_after_erasure_started,
    )

    response = client.get(
        '/api/dashboard/executive-summary',
        headers=_headers(registration),
    )

    _assert_dashboard_data_blocked(response, 'must not be republished')
    assert dashboard_summary_cache_key(owner_id) not in redis.values
    assert redis.values[personal_cache_erasure_fence_key(owner_id)] == '1'


def test_dashboard_configured_cache_failure_blocks_generation(
    client,
    monkeypatch,
):
    registration = _register(client, 'privacy_dashboard_cache_unavailable')
    monkeypatch.setenv('REDIS_URL', 'redis://configured-but-unavailable.test/0')
    monkeypatch.setattr(dashboard_routes, 'get_redis_client', lambda: None)
    monkeypatch.setattr(
        dashboard_routes.dashboard_service,
        'generate_executive_summary',
        lambda _user_id: pytest.fail(
            'configured Redis failure must block founder-data generation'
        ),
    )

    response = client.get(
        '/api/dashboard/executive-summary',
        headers=_headers(registration),
    )

    _assert_dashboard_data_blocked(response, 'private-founder-data')


def test_dashboard_unconfigured_cache_keeps_deterministic_local_fallback(
    client,
    monkeypatch,
):
    registration = _register(client, 'privacy_dashboard_no_cache')
    monkeypatch.delenv('REDIS_URL', raising=False)
    monkeypatch.setattr(dashboard_routes, 'get_redis_client', lambda: None)
    monkeypatch.setattr(
        dashboard_routes.dashboard_service,
        'generate_executive_summary',
        lambda _user_id: {'local_rule_summary': 'available without Redis'},
    )

    response = client.get(
        '/api/dashboard/executive-summary',
        headers=_headers(registration),
    )

    assert response.status_code == 200
    assert response.json['success'] is True
    assert response.json['data'] == {
        'local_rule_summary': 'available without Redis',
    }


def test_dashboard_unconfigured_cache_blocks_tombstone_after_generation(
    app,
    client,
    monkeypatch,
):
    registration = _register(client, 'privacy_dashboard_no_cache_erasure')
    owner_id = registration['user']['id']
    private_marker = 'must not escape after erasure'
    monkeypatch.delenv('REDIS_URL', raising=False)
    monkeypatch.setattr(dashboard_routes, 'get_redis_client', lambda: None)

    def generate_then_tombstone(user_id):
        assert user_id == owner_id
        owner = dashboard_routes.db.session.get(dashboard_routes.User, user_id)
        owner.password_hash = 'DELETED'
        dashboard_routes.db.session.commit()
        return {'private_founder_summary': private_marker}

    monkeypatch.setattr(
        dashboard_routes.dashboard_service,
        'generate_executive_summary',
        generate_then_tombstone,
    )

    response = client.get(
        '/api/dashboard/executive-summary',
        headers=_headers(registration),
    )

    _assert_dashboard_data_blocked(response, private_marker)
    with app.app_context():
        owner = dashboard_routes.db.session.get(dashboard_routes.User, owner_id)
        assert owner.password_hash == 'DELETED'


@pytest.mark.parametrize('initial_mode', ('fenced', 'unavailable'))
def test_dashboard_initial_privacy_boundary_failure_blocks_generation(
    client,
    monkeypatch,
    initial_mode,
):
    registration = _register(client, f'privacy_dashboard_initial_{initial_mode}')

    class InitialProbeRedis:
        def eval(self, script, numkeys, *_args):
            assert numkeys == 2
            assert 'GET' in script
            if initial_mode == 'fenced':
                return [0, None]
            raise RuntimeError('cache unavailable during initial probe')

    monkeypatch.setattr(
        dashboard_routes,
        'get_redis_client',
        lambda: InitialProbeRedis(),
    )
    monkeypatch.setattr(
        dashboard_routes.dashboard_service,
        'generate_executive_summary',
        lambda _user_id: pytest.fail(
            'an unverified cache boundary must block founder-data generation'
        ),
    )

    response = client.get(
        '/api/dashboard/executive-summary',
        headers=_headers(registration),
    )

    _assert_dashboard_data_blocked(response, 'private-founder-data')


@pytest.mark.parametrize('cache_hit', (True, False))
def test_dashboard_operational_cache_boundary_allows_verified_response(
    client,
    monkeypatch,
    cache_hit,
):
    registration = _register(client, f'privacy_dashboard_ok_{cache_hit}')
    private_marker = f'verified-dashboard-{cache_hit}'
    boundary_events = []

    class WorkingRedis:
        def __init__(self):
            self.values = {}
            self.reads = 0
            if cache_hit:
                self.values[dashboard_summary_cache_key(
                    registration['user']['id']
                )] = json.dumps({'summary': private_marker})

        def eval(self, script, numkeys, *args):
            assert numkeys == 2
            _fence_key, cache_key = args[:2]
            if 'GET' in script:
                self.reads += 1
                boundary_events.append(f'redis-read-{self.reads}')
                return [1, self.values.get(cache_key)]
            if 'SETEX' in script:
                boundary_events.append('redis-write')
                _ttl, value = args[2:]
                self.values[cache_key] = value
                return 1
            raise AssertionError('unexpected Lua script')

    redis = WorkingRedis()
    generation_calls = []
    monkeypatch.setattr(dashboard_routes, 'get_redis_client', lambda: redis)
    monkeypatch.setattr(
        dashboard_routes,
        'lock_user_erasure_fences',
        lambda user_ids: boundary_events.append(('advisory', tuple(user_ids))),
    )
    monkeypatch.setattr(
        dashboard_routes,
        'lock_user_rows_for_update',
        lambda user_ids: (
            boundary_events.append(('owner', tuple(user_ids)))
            or [SimpleNamespace(id=registration['user']['id'], password_hash='hashed')]
        ),
    )
    monkeypatch.setattr(
        dashboard_routes.dashboard_service,
        'generate_executive_summary',
        lambda user_id: generation_calls.append(user_id) or {
            'summary': private_marker,
        },
    )

    response = client.get(
        '/api/dashboard/executive-summary',
        headers=_headers(registration),
    )

    assert response.status_code == 200
    assert response.json['data'] == {'summary': private_marker}
    assert response.json.get('from_cache', False) is cache_hit
    assert redis.reads == 2
    assert len(generation_calls) == int(not cache_hit)
    final_read_index = boundary_events.index('redis-read-2')
    assert boundary_events[final_read_index - 2:final_read_index] == [
        ('advisory', (registration['user']['id'],)),
        ('owner', (registration['user']['id'],)),
    ]


@pytest.mark.parametrize('final_mode', ('fenced', 'unavailable'))
def test_dashboard_cache_hit_requires_a_final_privacy_boundary_probe(
    client,
    monkeypatch,
    final_mode,
):
    registration = _register(client, f'privacy_dashboard_hit_{final_mode}')
    private_marker = f'private-cache-hit-{final_mode}'

    class FinalProbeRedis:
        def __init__(self):
            self.reads = 0

        def eval(self, script, numkeys, *args):
            assert numkeys == 2
            assert 'GET' in script
            self.reads += 1
            if self.reads == 1:
                return [1, json.dumps({'summary': private_marker})]
            if final_mode == 'fenced':
                return [0, None]
            raise RuntimeError('cache unavailable during final probe')

    redis = FinalProbeRedis()
    monkeypatch.setattr(dashboard_routes, 'get_redis_client', lambda: redis)
    monkeypatch.setattr(
        dashboard_routes.dashboard_service,
        'generate_executive_summary',
        lambda _user_id: pytest.fail('a cache hit must not regenerate'),
    )

    response = client.get(
        '/api/dashboard/executive-summary',
        headers=_headers(registration),
    )

    _assert_dashboard_data_blocked(response, private_marker)
    assert redis.reads == 2


@pytest.mark.parametrize('final_mode', ('fenced', 'unavailable'))
def test_dashboard_generated_summary_requires_a_final_privacy_boundary_probe(
    client,
    monkeypatch,
    final_mode,
):
    registration = _register(client, f'privacy_dashboard_write_{final_mode}')
    private_marker = f'private-generated-{final_mode}'

    class FinalProbeRedis:
        def __init__(self):
            self.values = {}
            self.reads = 0

        def eval(self, script, numkeys, *args):
            assert numkeys == 2
            _fence_key, cache_key = args[:2]
            if 'GET' in script:
                self.reads += 1
                if self.reads == 1:
                    return [1, None]
                if final_mode == 'fenced':
                    return [0, None]
                raise RuntimeError('cache unavailable during final probe')
            if 'SETEX' in script:
                _ttl, value = args[2:]
                self.values[cache_key] = value
                return 1
            raise AssertionError('unexpected Lua script')

    redis = FinalProbeRedis()
    monkeypatch.setattr(dashboard_routes, 'get_redis_client', lambda: redis)
    monkeypatch.setattr(
        dashboard_routes.dashboard_service,
        'generate_executive_summary',
        lambda _user_id: {'summary': private_marker},
    )

    response = client.get(
        '/api/dashboard/executive-summary',
        headers=_headers(registration),
    )

    _assert_dashboard_data_blocked(response, private_marker)
    assert redis.reads == 2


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
    personal_cache = _ErasureRedis()
    monkeypatch.setenv('REDIS_URL', 'redis://configured-but-unavailable.test/0')
    monkeypatch.setattr(redis_client, 'get_redis', lambda: None)
    monkeypatch.setattr(
        InsightsReportService,
        '_get_redis',
        lambda _service: personal_cache,
    )
    registration = _register(client, 'privacy_session_cache_failure')
    user_id = registration['user']['id']
    operation_id = str(uuid4())

    response = client.post(
        '/api/v1/privacy/delete-account',
        headers=_headers(registration),
        json=_deletion_payload(operation_id),
    )

    assert response.status_code == 500
    assert response.json['is_complete'] is False
    assert response.json['receipt_id'] is None
    assert response.json['code'] == 'deletion_incomplete_cache_fenced'
    assert response.json['failure_code'] == 'session_cache_eviction_failed'
    assert response.json['cache_state'] == 'fenced_and_purged'
    assert response.json['session_cache_state'] == 'unknown_or_partially_evicted'
    assert response.json['retry_with_same_operation_id'] is True
    assert personal_cache.get(
        personal_cache_erasure_fence_key(user_id)
    ) == '1'
    with app.app_context():
        assert db.session.get(User, user_id).password_hash != 'DELETED'
        from src.models.account_erasure_receipt import AccountErasureReceipt
        assert AccountErasureReceipt.query.filter_by(
            anonymized_user_id=user_id,
        ).count() == 0

    monkeypatch.setattr(redis_client, 'get_redis', lambda: personal_cache)
    retried = client.post(
        '/api/v1/privacy/delete-account',
        headers=_headers(registration),
        json=_deletion_payload(operation_id),
    )

    assert retried.status_code == 200
    assert retried.json['is_complete'] is True
    with app.app_context():
        from src.models.account_erasure_receipt import AccountErasureReceipt
        assert AccountErasureReceipt.query.filter_by(
            anonymized_user_id=user_id,
        ).count() == 1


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
    assert response.json['receipt_id'] is None
    assert response.json['is_complete'] is False
    assert response.json['code'] == 'deletion_cache_boundary_unconfirmed'
    assert response.json['failure_code'] == (
        'personal_cache_fence_or_purge_failed'
    )
    assert response.json['cache_state'] == 'unknown_or_partially_fenced'
    assert response.json['retry_with_same_operation_id'] is True
    assert 'no account data was changed' not in response.json['error'].lower()
    assert response.json['errors'] == [{
        'resource': 'founder_data_cache',
        'code': 'fence_or_purge_failed',
    }]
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
    user_id = registration['user']['id']
    operation_id = str(uuid4())
    personal_cache = _ErasureRedis()
    monkeypatch.setattr(
        InsightsReportService,
        '_get_redis',
        lambda _service: personal_cache,
    )
    with app.app_context():
        db.session.add(UserAction(
            user_id=user_id,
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
        json=_deletion_payload(operation_id),
    )

    assert response.status_code == 500
    assert response.json['is_complete'] is False
    assert response.json['code'] == 'deletion_incomplete_cache_fenced'
    assert response.json['failure_code'] == 'user_owned_record_purge_failed'
    assert response.json['cache_state'] == 'fenced_and_purged'
    assert response.json['retry_with_same_operation_id'] is True
    assert personal_cache.get(personal_cache_erasure_fence_key(user_id)) == '1'
    with app.app_context():
        user = db.session.get(User, user_id)
        assert user.email == 'privacy_rollback_owner@example.test'
        assert EvidenceLedgerEntry.query.filter_by(user_id=user.id).count() == 1
    monkeypatch.undo()
    assert client.get('/api/v1/privacy/export', headers=headers).status_code == 200

    retried = client.post(
        '/api/v1/privacy/delete-account',
        headers=headers,
        json=_deletion_payload(operation_id),
    )
    assert retried.status_code == 200
    assert retried.json['is_complete'] is True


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
        opportunity = OpportunityRecord(
            user_id=user_id,
            opportunity_type='PILOT',
            title='Private pilot prospect',
            description='Founder-entered opportunity details.',
            stage='QUALIFIED',
        )
        db.session.add(opportunity)
        db.session.flush()
        db.session.add(OpportunityStageRecord(
            user_id=user_id,
            opportunity_id=opportunity.id,
            from_stage='DISCOVERED',
            to_stage='QUALIFIED',
            change_reason='Pilot fit confirmed.',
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


def test_privacy_export_includes_owner_scoped_opportunities_and_stage_history(app, client):
    registration = _register(client, 'privacy_opportunity_export_owner')
    user_id = registration['user']['id']
    with app.app_context():
        opportunity = OpportunityRecord(
            user_id=user_id,
            opportunity_type='GRANT',
            title='Private grant application',
            description='Non-public funding notes.',
            stage='ENGAGED',
            estimated_value='12500.00',
            currency='EUR',
        )
        db.session.add(opportunity)
        db.session.flush()
        db.session.add(OpportunityStageRecord(
            user_id=user_id,
            opportunity_id=opportunity.id,
            from_stage='QUALIFIED',
            to_stage='ENGAGED',
            change_reason='Application started.',
        ))
        db.session.commit()

    exported = client.get('/api/v1/privacy/export', headers=_headers(registration))

    assert exported.status_code == 200
    resources = exported.json['resources']
    assert resources['opportunity_record'][0]['title'] == 'Private grant application'
    assert resources['opportunity_record'][0]['estimated_value'] == '12500.00'
    assert resources['opportunity_stage_record'][0]['to_stage'] == 'ENGAGED'
    assert resources['opportunity_stage_record'][0]['change_reason'] == 'Application started.'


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
        job_event = AutomationJobRecord.query.filter_by(
            action_id=member_action.id,
        ).filter_by(event_type='APPROVED').one()
        assert job_event.actor_label == 'user'
        assert str(owner_id) not in job_event.actor_label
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
