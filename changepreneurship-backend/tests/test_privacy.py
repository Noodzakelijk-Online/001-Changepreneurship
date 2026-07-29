from datetime import datetime

import pytest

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
from src.models.subscription import UserSubscription
from src.models.ecosystem import VentureStateSnapshot
from src.models.user_action import BlockerEvent, UserAction
from src.models.venture import Venture
from src.models.workspace import Workspace, WorkspaceMembership
from src.services.data_privacy_service import DataPrivacyService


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


def test_privacy_export_redacts_credentials_without_removing_usage_token_counts():
    assert DataPrivacyService._is_sensitive_export_column('session_token') is True
    assert DataPrivacyService._is_sensitive_export_column('encrypted_access_token') is True
    assert DataPrivacyService._is_sensitive_export_column('input_tokens') is False
    assert DataPrivacyService._is_sensitive_export_column('output_tokens') is False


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
    assert response.json == {'error': 'Connected accounts could not be loaded'}


def test_privacy_delete_requires_confirmation_and_invalidates_the_session(app, client):
    registration = _register(client, 'privacy_delete_owner')
    headers = _headers(registration)
    with app.app_context():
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

    deleted = client.post(
        '/api/v1/privacy/delete-account',
        headers=headers,
        json={'confirm': 'DELETE MY ACCOUNT'},
    )

    assert deleted.status_code == 200
    assert deleted.json['is_complete'] is True
    assert deleted.json['counts']['user_anonymized'] == 1
    assert client.get('/api/v1/privacy/export', headers=headers).status_code == 401
    with app.app_context():
        user = db.session.get(User, registration['user']['id'])
        assert user is not None
        assert user.email.endswith('@anonymized.invalid')
        assert user.username.startswith('deleted_')
        assert FounderReadinessProfile.query.filter_by(user_id=user.id).count() == 0
        assert VentureStateSnapshot.query.filter_by(user_id=user.id).count() == 0
        assert MvpExternalConnection.query.filter_by(user_id=user.id).count() == 0
        assert CanonicalExternalConnection.query.filter_by(user_id=user.id).count() == 0
        assert MvpFounderReadinessProfile.query.filter_by(user_id=user.id).count() == 0
        assert BlockerEvent.query.filter_by(user_id=user.id).count() == 0
        assert Venture.query.filter_by(user_id=user.id).count() == 0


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
        json={'confirm': 'DELETE MY ACCOUNT'},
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
        json={'confirm': 'DELETE MY ACCOUNT'},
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
        json={'confirm': 'DELETE MY ACCOUNT'},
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
            UserAction(user_id=owner_id, workspace_id=owned_workspace.id, action_type='SEND_MESSAGE'),
            UserAction(user_id=member_id, workspace_id=owned_workspace.id, action_type='SEND_MESSAGE'),
        ))
        db.session.commit()
        owned_workspace_id = owned_workspace.id
        shared_workspace_id = shared_workspace.id

    exported = client.get('/api/v1/privacy/export', headers=_headers(owner))

    assert exported.status_code == 200
    assert 'workspace' not in exported.json['resources']
    assert 'workspace_membership' not in exported.json['resources']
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
        json={'confirm': 'DELETE MY ACCOUNT'},
    )

    assert deleted.status_code == 200
    assert deleted.json['is_complete'] is True
    assert deleted.json['counts']['workspace'] == 1
    assert deleted.json['counts']['workspace_membership'] == 3
    assert deleted.json['counts']['workspace_action_links_cleared'] == 2
    with app.app_context():
        assert db.session.get(Workspace, owned_workspace_id) is None
        assert WorkspaceMembership.query.filter_by(workspace_id=owned_workspace_id).count() == 0
        assert db.session.get(Workspace, shared_workspace_id) is not None
        assert WorkspaceMembership.query.filter_by(workspace_id=shared_workspace_id, user_id=owner_id).count() == 0
        member_action = UserAction.query.filter_by(user_id=member_id).one()
        assert member_action.workspace_id is None
