from datetime import datetime, timedelta

import pytest

from src.models.assessment import User, UserSession, db
from src.models.credits import (
    CreditLedgerEntry, InstitutionalVerificationRequest, billed_credits_for,
)
from src.routes.ai_routes import (
    _insights_approval_is_valid,
    _insights_cost_quote,
    _insights_approval_serializer,
)
from src.services import credit_service


def _user(username, token):
    user = User(
        username=username,
        email=f'{username}@example.com',
        password_hash='hashed',
    )
    db.session.add(user)
    db.session.flush()
    db.session.add(UserSession(
        user_id=user.id,
        session_token=token,
        expires_at=datetime.utcnow() + timedelta(hours=1),
    ))
    db.session.flush()
    return user


def _headers(token):
    return {'Authorization': f'Bearer {token}'}


def test_verified_organization_uses_uniform_rate_and_default_rate(app):
    with app.app_context():
        founder = _user('institutional-founder', 'founder-token')
        db.session.add(InstitutionalVerificationRequest(
            user_id=founder.id,
            institution_type='UNIVERSITY',
            organization_name='Example University',
            official_website='https://university.example',
            status='VERIFIED',
        ))
        db.session.commit()

        assert credit_service.markup_multiplier_for_user(founder.id) == 2.5
        assert credit_service.estimate_credits(0.40, user_id=founder.id) == 10
        assert credit_service.estimate_credits(0.40) == 10

        with pytest.raises(ValueError, match='active pricing policy'):
            credit_service.charge(
                user_id=founder.id,
                action_type='legacy_rate_attempt',
                category='AI_REASONING',
                actual_cost_eur=0.40,
                markup_multiplier=1.75,
            )

        allowed, charge = credit_service.charge(
            user_id=founder.id,
            action_type='institutional_quote',
            category='AI_REASONING',
            actual_cost_eur=0.40,
            input_tokens=10,
            output_tokens=10,
        )
        assert allowed is True
        assert charge['entry']['billed_credits'] == 10
        assert charge['entry']['markup_multiplier'] == 2.5


def test_billing_usage_displays_uniform_rate_for_verified_organization(app, client):
    with app.app_context():
        founder = _user('billing-institution', 'billing-institution-token')
        db.session.add(InstitutionalVerificationRequest(
            user_id=founder.id,
            institution_type='NONPROFIT',
            organization_name='Example Foundation',
            official_website='https://foundation.example',
            status='VERIFIED',
        ))
        db.session.commit()

    response = client.get(
        '/api/v1/billing/usage',
        headers=_headers('billing-institution-token'),
    )
    assert response.status_code == 200
    assert response.get_json()['pricing']['actual_cost_markup'] == 2.5


def test_historical_quote_settlement_keeps_its_reserved_rate_after_policy_change(app):
    with app.app_context():
        founder = _user('quote-founder', 'quote-token')
        verification = InstitutionalVerificationRequest(
            user_id=founder.id,
            institution_type='INCUBATOR',
            organization_name='Example Incubator',
            official_website='https://incubator.example',
            status='VERIFIED',
        )
        db.session.add(verification)
        db.session.commit()

        allowed, charge = credit_service.charge(
            user_id=founder.id,
            action_type='institutional_quote',
            category='AI_REASONING',
            actual_cost_eur=0.40,
            input_tokens=100,
            output_tokens=100,
        )
        assert allowed is True
        assert charge['entry']['markup_multiplier'] == 2.5
        # Simulate a quote reserved under the former 1.75x policy. Settlement
        # must honour this immutable historical snapshot after the policy change.
        reserved_entry = db.session.get(CreditLedgerEntry, charge['entry']['id'])
        reserved_entry.markup_multiplier = 1.75
        verification.status = 'REVOKED'
        db.session.commit()

        receipt = credit_service.settle_quote(
            charge['entry']['id'], founder.id, actual_cost_eur=0.20,
            input_tokens=50, output_tokens=50,
        )
        assert receipt['billed_credits'] == 4
        assert receipt['markup_multiplier'] == 1.75
        assert credit_service.markup_multiplier_for_user(founder.id) == 2.5


def test_ai_insights_approval_token_binds_institutional_rate(app):
    class Provider:
        groq_model = 'quote-test-model'

    with app.app_context():
        founder = _user('signed-quote-founder', 'signed-quote-token')
        db.session.add(InstitutionalVerificationRequest(
            user_id=founder.id,
            institution_type='UNIVERSITY',
            organization_name='Example University',
            official_website='https://university.example',
            status='VERIFIED',
        ))
        db.session.commit()
        usage = {
            'actual_cost_eur': 0.40,
            'input_tokens': 100,
            'output_tokens': 200,
        }
        quote = _insights_cost_quote(
            founder.id, 'institutional-quote-key', False, Provider(), usage,
        )
        assert quote['markup_multiplier'] == 2.5
        assert quote['max_billed_credits'] == 10
        assert _insights_approval_is_valid(
            quote['approval_token'],
            user_id=founder.id,
            attempt_key='institutional-quote-key',
            force_refresh=False,
            service=Provider(),
            usage_quote=usage,
            cost_quote=quote,
        )

        signed_payload = _insights_approval_serializer().loads(quote['approval_token'])
        signed_payload['markup_multiplier'] = 1.75
        tampered_token = _insights_approval_serializer().dumps(signed_payload)
        assert not _insights_approval_is_valid(
            tampered_token,
            user_id=founder.id,
            attempt_key='institutional-quote-key',
            force_refresh=False,
            service=Provider(),
            usage_quote=usage,
            cost_quote=quote,
        )


@pytest.mark.parametrize('bad_multiplier', [True, [], {}, 'bad', float('nan')])
def test_billed_credits_rejects_unapproved_or_malformed_rate(bad_multiplier):
    with pytest.raises(ValueError, match='approved pricing tier'):
        billed_credits_for(0.40, bad_multiplier)


def test_owner_request_requires_auth_and_only_reviewer_can_verify(app, client):
    with app.app_context():
        founder = _user('request-founder', 'founder-token')
        reviewer = _user('pricing-reviewer', 'reviewer-token')
        reviewer_id = reviewer.id
        db.session.commit()
        app.config['INSTITUTIONAL_VERIFICATION_REVIEWER_USER_IDS'] = frozenset()

    url = '/api/v1/credits/institutional-verification'
    payload = {
        'institution_type': 'NONPROFIT',
        'organization_name': 'Example Foundation',
        'official_website': 'https://foundation.example',
    }
    assert client.get(url).status_code == 401
    assert client.post(url, json=payload).status_code == 401
    response = client.post(url, json=payload, headers=_headers('founder-token'))
    assert response.status_code == 201
    request_id = response.get_json()['request']['id']

    assert client.post(
        f'/api/v1/admin/institutional-verifications/{request_id}/decision',
        json={'decision': 'VERIFIED', 'review_note': 'Checked'},
        headers=_headers('reviewer-token'),
    ).status_code == 503
    app.config['INSTITUTIONAL_VERIFICATION_REVIEWER_USER_IDS'] = frozenset({reviewer_id})
    assert client.get(
        '/api/v1/admin/institutional-verifications',
        headers=_headers('founder-token'),
    ).status_code == 403
    approved = client.post(
        f'/api/v1/admin/institutional-verifications/{request_id}/decision',
        json={'decision': 'VERIFIED', 'review_note': 'Official site confirmed'},
        headers=_headers('reviewer-token'),
    )
    assert approved.status_code == 200
    assert approved.get_json()['request']['status'] == 'VERIFIED'
    status = client.get(url, headers=_headers('founder-token'))
    assert status.get_json()['pricing_status'] == 'STANDARD'
    assert status.get_json()['verification_status'] == 'VERIFIED'
    assert status.get_json()['markup_multiplier'] == 2.5


def test_request_validation_and_reviewer_self_review_are_rejected(app, client):
    with app.app_context():
        founder = _user('self-reviewer', 'self-token')
        app.config['INSTITUTIONAL_VERIFICATION_REVIEWER_USER_IDS'] = frozenset({founder.id})
        db.session.commit()

    url = '/api/v1/credits/institutional-verification'
    invalid = {
        'institution_type': [],
        'organization_name': 'Example Foundation',
        'official_website': 'https://foundation.example',
    }
    assert client.post(url, json=invalid, headers=_headers('self-token')).status_code == 400
    response = client.post(url, json={
        'institution_type': 'NONPROFIT',
        'organization_name': 'Example Foundation',
        'official_website': 'http://foundation.example',
    }, headers=_headers('self-token'))
    assert response.status_code == 400
    response = client.post(url, json={
        'institution_type': 'NONPROFIT',
        'organization_name': 'Example Foundation',
        'official_website': 'https://foundation.example',
    }, headers=_headers('self-token'))
    request_id = response.get_json()['request']['id']
    decision = client.post(
        f'/api/v1/admin/institutional-verifications/{request_id}/decision',
        json={'decision': 'VERIFIED', 'review_note': 'self-review attempt'},
        headers=_headers('self-token'),
    )
    assert decision.status_code == 403


def test_duplicate_pending_request_is_rejected(app, client):
    with app.app_context():
        _user('pending-founder', 'pending-token')
        db.session.commit()
    payload = {
        'institution_type': 'UNIVERSITY',
        'organization_name': 'Example University',
        'official_website': 'https://university.example',
    }
    url = '/api/v1/credits/institutional-verification'
    headers = _headers('pending-token')
    assert client.post(url, json=payload, headers=headers).status_code == 201
    assert client.post(url, json=payload, headers=headers).status_code == 409
