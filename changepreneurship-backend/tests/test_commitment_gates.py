from datetime import datetime, timedelta

import pytest

from src.models.assessment import User, UserSession, db
from src.models.commitment_gate import CommitmentConfirmation
from src.models.user_action import UserAction
from src.services.commitment_gate_service import COMMITMENT_DISCLOSURE_VERSION


def _owner(name):
    user = User(username=name, email=f'{name}@example.test', password_hash='hashed')
    db.session.add(user)
    db.session.flush()
    token = f'{name}-session'
    db.session.add(UserSession(
        user_id=user.id,
        session_token=token,
        expires_at=datetime.utcnow() + timedelta(hours=1),
    ))
    db.session.commit()
    return user.id, {'Authorization': f'Bearer {token}'}


def _action(user_id, action_type='TAKE_LOAN', status='PROPOSED', action_data=None, title=None):
    action = UserAction(
        user_id=user_id,
        action_type=action_type,
        action_data=action_data or {},
        title=title or action_type.replace('_', ' ').title(),
        approval_status=status,
        audit_trail=[],
    )
    db.session.add(action)
    db.session.commit()
    return action.id


@pytest.mark.parametrize('commitment_type', [
    'QUIT_JOB', 'INCORPORATE', 'TAKE_LOAN', 'SIGN_LEASE', 'ACCEPT_INVESTMENT',
    'HIRE_DEVELOPER', 'BUY_INVENTORY', 'PAID_ADS', 'PUBLIC_LAUNCH',
    'SEND_INVESTOR_MATERIALS',
])
def test_all_commitment_types_block_approval_until_owner_confirms(app, client, commitment_type):
    with app.app_context():
        user_id, headers = _owner(f'commitment-{commitment_type.lower()}')
        action_id = _action(user_id, commitment_type)

    blocked = client.post(f'/api/v1/actions/{action_id}/approve', headers=headers, json={})
    assert blocked.status_code == 409
    assert blocked.json['error_code'] == 'COMMITMENT_CONFIRMATION_REQUIRED'
    assert blocked.json['commitment_type'] == commitment_type

    confirmed = client.post(
        f'/api/v1/commitment-gates/{action_id}/confirm',
        headers=headers,
        json={
            'commitment_type': commitment_type,
            'acknowledged': True,
            'disclosure_version': COMMITMENT_DISCLOSURE_VERSION,
        },
    )
    assert confirmed.status_code == 200
    assert confirmed.json['confirmation']['commitment_type'] == commitment_type

    approved = client.post(f'/api/v1/actions/{action_id}/approve', headers=headers, json={})
    assert approved.status_code == 200


def test_execute_is_blocked_for_preapproved_commitment_without_confirmation(app, client):
    with app.app_context():
        user_id, headers = _owner('commitment-execute')
        action_id = _action(user_id, 'SIGN_LEASE', status='APPROVED')

    blocked = client.post(f'/api/v1/actions/{action_id}/execute', headers=headers, json={})
    assert blocked.status_code == 409
    assert blocked.json['error_code'] == 'COMMITMENT_CONFIRMATION_REQUIRED'


def test_confirmation_requires_exact_acknowledgement_type_and_disclosure_version(app, client):
    with app.app_context():
        user_id, headers = _owner('commitment-invalid')
        action_id = _action(user_id, 'INCORPORATE')

    base = {'commitment_type': 'INCORPORATE', 'acknowledged': True,
            'disclosure_version': COMMITMENT_DISCLOSURE_VERSION}
    for patch in (
        {'acknowledged': False},
        {'commitment_type': 'TAKE_LOAN'},
        {'disclosure_version': 'old-version'},
    ):
        response = client.post(
            f'/api/v1/commitment-gates/{action_id}/confirm',
            headers=headers,
            json={**base, **patch},
        )
        assert response.status_code == 409
        assert response.json['error_code'] == 'COMMITMENT_CONFIRMATION_INVALID'


def test_confirmation_is_owner_scoped_and_fingerprint_bound(app, client):
    with app.app_context():
        owner_id, owner_headers = _owner('commitment-owner')
        other_id, other_headers = _owner('commitment-other')
        action_id = _action(owner_id, 'HIGH_IMPACT_ACTION', action_data={
            'commitment_type': 'TAKE_LOAN', 'amount': 10000,
        })

    not_found = client.post(
        f'/api/v1/commitment-gates/{action_id}/confirm',
        headers=other_headers,
        json={'commitment_type': 'TAKE_LOAN', 'acknowledged': True,
              'disclosure_version': COMMITMENT_DISCLOSURE_VERSION},
    )
    assert not_found.status_code == 404

    confirmed = client.post(
        f'/api/v1/commitment-gates/{action_id}/confirm',
        headers=owner_headers,
        json={'commitment_type': 'TAKE_LOAN', 'acknowledged': True,
              'disclosure_version': COMMITMENT_DISCLOSURE_VERSION},
    )
    assert confirmed.status_code == 200
    with app.app_context():
        confirmation = CommitmentConfirmation.query.filter_by(action_id=action_id).one()
        action = UserAction.query.get(action_id)
        action.action_data = {'commitment_type': 'TAKE_LOAN', 'amount': 20000}
        db.session.commit()
        assert confirmation.action_fingerprint

    blocked_after_mutation = client.post(
        f'/api/v1/actions/{action_id}/approve', headers=owner_headers, json={}
    )
    assert blocked_after_mutation.status_code == 409
    assert blocked_after_mutation.json['error_code'] == 'COMMITMENT_CONFIRMATION_REQUIRED'


def test_commitment_language_in_generic_action_is_detected(app, client):
    with app.app_context():
        user_id, headers = _owner('commitment-text-detection')
        action_id = _action(
            user_id,
            'HIGH_IMPACT_ACTION',
            action_data={'next_step': 'Sign a commercial lease'},
        )

    response = client.post(f'/api/v1/actions/{action_id}/approve', headers=headers, json={})
    assert response.status_code == 409
    assert response.json['commitment_type'] == 'SIGN_LEASE'


@pytest.mark.parametrize(('language', 'commitment_type'), [
    ('Hire a software developer before validation', 'HIRE_DEVELOPER'),
    ('Buy initial inventory', 'BUY_INVENTORY'),
    ('Launch paid advertising', 'PAID_ADS'),
    ('Launch publicly next week', 'PUBLIC_LAUNCH'),
    ('Send investor materials externally', 'SEND_INVESTOR_MATERIALS'),
])
def test_new_high_consequence_language_requires_confirmation(
    app, client, language, commitment_type
):
    with app.app_context():
        user_id, headers = _owner(f'commitment-language-{commitment_type.lower()}')
        action_id = _action(
            user_id,
            'HIGH_IMPACT_ACTION',
            action_data={'next_step': language},
        )

    response = client.post(
        f'/api/v1/actions/{action_id}/approve', headers=headers, json={}
    )
    assert response.status_code == 409
    assert response.json['error_code'] == 'COMMITMENT_CONFIRMATION_REQUIRED'
    assert response.json['commitment_type'] == commitment_type
