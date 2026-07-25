from datetime import datetime, timedelta

from src.models.assessment import User, UserSession, db
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.user_action import UserAction
from src.models.vos_records import AssumptionRecord


def _headers(app, username):
    with app.app_context():
        user = User(username=username, email=f'{username}@example.com', password_hash='hashed')
        db.session.add(user)
        db.session.flush()
        db.session.add(UserSession(
            user_id=user.id,
            session_token=f'{username}-token',
            expires_at=datetime.utcnow() + timedelta(hours=1),
        ))
        db.session.commit()
        return user.id, {'Authorization': f'Bearer {username}-token'}


def test_active_owner_history_endpoints_bound_the_last_large_dataset_page(app, client):
    action_user_id, action_headers = _headers(app, 'large-action-owner')
    evidence_user_id, evidence_headers = _headers(app, 'large-evidence-owner')
    assumption_user_id, assumption_headers = _headers(app, 'large-assumption-owner')
    base = datetime(2026, 1, 1)

    with app.app_context():
        db.session.add_all(
            UserAction(
                user_id=action_user_id,
                action_type='DRAFT_DOCUMENT',
                title=f'Action {index}',
                approval_status='EXECUTED',
                proposed_at=base + timedelta(minutes=index),
            )
            for index in range(251)
        )
        db.session.add_all(
            EvidenceLedgerEntry(
                user_id=evidence_user_id,
                evidence_type='survey',
                strength='DIRECT',
                description=f'Evidence {index}',
                created_at=base + timedelta(minutes=index),
            )
            for index in range(251)
        )
        db.session.add_all(
            AssumptionRecord(
                user_id=assumption_user_id,
                assumption_text=f'Assumption {index}',
                assumption_type='HYPOTHESIS',
                status='TESTED',
                updated_at=base + timedelta(minutes=index),
            )
            for index in range(251)
        )
        db.session.commit()

    action = client.get('/api/v1/actions/history?include_pending=false&page=3&per_page=100', headers=action_headers)
    evidence = client.get('/api/v1/evidence?page=3&per_page=100', headers=evidence_headers)
    assumptions = client.get('/api/v1/vos/assumptions?page=3&per_page=100', headers=assumption_headers)

    assert action.status_code == evidence.status_code == assumptions.status_code == 200
    assert action.json['total'] == evidence.json['total'] == assumptions.json['count'] == 251
    assert action.json['page'] == evidence.json['page'] == assumptions.json['page'] == 3
    assert action.json['pages'] == evidence.json['pages'] == assumptions.json['pages'] == 3
    assert len(action.json['history']) == len(evidence.json['entries']) == len(assumptions.json['assumptions']) == 51
    assert action.json['has_next'] is evidence.json['has_next'] is assumptions.json['has_next'] is False
