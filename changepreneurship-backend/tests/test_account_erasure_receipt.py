import json
import re
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from src.models.account_erasure_receipt import AccountErasureReceipt
from src.models.assessment import User, db
from src.models.ecosystem import EvidenceLedgerEntry
from src.services.data_privacy_service import DataPrivacyService
from src.services.insights_report_service import InsightsReportService


def _user(username, *, deleted=False):
    user = User(
        username=username,
        email=f'{username}@example.test',
        password_hash='hashed',
    )
    db.session.add(user)
    db.session.commit()
    if deleted:
        anonymous_token = uuid4().hex
        user.username = f'deleted_{anonymous_token}'
        user.email = f'deleted_{anonymous_token}@anonymized.invalid'
        user.password_hash = 'DELETED'
        user.created_at = None
        user.last_login = None
        user.user_type = None
        user.user_type_detected_at = None
        user.user_type_confirmed = False
        db.session.commit()
    return user


def test_erasure_receipt_is_durable_non_identifying_and_idempotent(
    app,
    monkeypatch,
):
    monkeypatch.setattr(InsightsReportService, 'invalidate_cache', lambda *_: True)

    with app.app_context():
        user = _user('private-erasure-owner')
        user_id = user.id
        operation_id = str(uuid4())
        first = DataPrivacyService().delete_account(user_id, operation_id)

        assert first['is_complete'] is True
        assert re.fullmatch(r'del_[0-9a-f]{32}', first['receipt_id'])
        assert 'anonymized_user_id' not in first
        assert 'private-erasure-owner' not in json.dumps(first)
        assert all(type(value) is int for value in first['counts'].values())

        persisted = AccountErasureReceipt.query.filter_by(
            anonymized_user_id=user_id,
        ).one()
        assert persisted.to_dict() == {
            key: first[key]
            for key in ('receipt_id', 'deleted_at', 'counts')
        }

        # The first response may be lost after commit. A direct service retry
        # must recover the one durable receipt without repeating erasure.
        assert DataPrivacyService().delete_account(user_id, operation_id) == first
        conflict = DataPrivacyService().delete_account(user_id, str(uuid4()))
        assert conflict['code'] == 'deletion_operation_conflict'
        assert db.session().in_transaction() is False
        assert AccountErasureReceipt.query.filter_by(
            anonymized_user_id=user_id,
        ).count() == 1


def test_erasure_receipt_rolls_back_with_the_account_deletion(
    app,
    monkeypatch,
):
    monkeypatch.setattr(InsightsReportService, 'invalidate_cache', lambda *_: True)

    with app.app_context():
        user = _user('receipt-rollback-owner')
        user_id = user.id
        db.session.add(EvidenceLedgerEntry(
            user_id=user_id,
            evidence_type='customer_interview',
            strength='DIRECT',
            description='Must survive the forced final commit failure.',
        ))
        db.session.commit()

        session = db.session()

        def fail_after_flush():
            session.flush()
            raise RuntimeError('forced final commit failure')

        monkeypatch.setattr(session, 'commit', fail_after_flush)
        result = DataPrivacyService().delete_account(user_id, str(uuid4()))

        assert result['is_complete'] is False
        assert result['code'] == 'commit_failed'
        assert AccountErasureReceipt.query.filter_by(
            anonymized_user_id=user_id,
        ).count() == 0
        assert db.session.get(User, user_id).password_hash == 'hashed'
        assert EvidenceLedgerEntry.query.filter_by(user_id=user_id).count() == 1


def test_erasure_receipt_recovers_a_lost_commit_acknowledgement(
    app,
    monkeypatch,
):
    monkeypatch.setattr(InsightsReportService, 'invalidate_cache', lambda *_: True)

    with app.app_context():
        user = _user('receipt-lost-commit-ack')
        user_id = user.id
        session = db.session()
        real_commit = session.commit

        def commit_then_lose_acknowledgement():
            real_commit()
            raise ConnectionError('simulated lost commit acknowledgement')

        monkeypatch.setattr(session, 'commit', commit_then_lose_acknowledgement)
        result = DataPrivacyService().delete_account(user_id, str(uuid4()))

        assert result['is_complete'] is True
        assert re.fullmatch(r'del_[0-9a-f]{32}', result['receipt_id'])
        assert AccountErasureReceipt.query.filter_by(
            anonymized_user_id=user_id,
        ).one().receipt_id == result['receipt_id']
        assert db.session.get(User, user_id).password_hash == 'DELETED'


@pytest.mark.parametrize('counts', (
    {'user': 'private founder content'},
    {'private_founder_email': 1},
    {'user_anonymized': True},
    {'user_anonymized': -1},
))
def test_erasure_receipt_rejects_private_or_non_count_payloads(
    app,
    counts,
):
    with app.app_context():
        with pytest.raises(ValueError, match='bounded integers'):
            AccountErasureReceipt.bounded_counts(counts)


def test_erasure_receipt_requires_anonymization_and_is_orm_immutable(app):
    with app.app_context():
        active_user = _user('active-receipt-owner')
        db.session.add(AccountErasureReceipt(
            receipt_id=f"del_{'b' * 32}",
            anonymized_user_id=active_user.id,
            deleted_at=datetime.now(timezone.utc),
            operation_token_hash=AccountErasureReceipt.operation_hash(str(uuid4())),
            counts={'user_anonymized': 1},
        ))
        with pytest.raises(RuntimeError, match='anonymized account'):
            db.session.commit()
        db.session.rollback()

        deleted_user = _user('immutable-receipt-owner', deleted=True)
        receipt = AccountErasureReceipt(
            receipt_id=f"del_{'c' * 32}",
            anonymized_user_id=deleted_user.id,
            deleted_at=datetime.now(timezone.utc),
            operation_token_hash=AccountErasureReceipt.operation_hash(str(uuid4())),
            counts={'user_anonymized': 1},
        )
        db.session.execute(
            AccountErasureReceipt.__table__.insert().values(
                receipt_id=receipt.receipt_id,
                anonymized_user_id=receipt.anonymized_user_id,
                deleted_at=receipt.deleted_at,
                operation_token_hash=receipt.operation_token_hash,
                counts=receipt.counts,
            )
        )
        db.session.commit()
        receipt_id = receipt.receipt_id

        receipt = db.session.get(AccountErasureReceipt, receipt_id)
        receipt.counts = {'user_anonymized': 0}
        with pytest.raises(RuntimeError, match='immutable'):
            db.session.commit()
        db.session.rollback()

        receipt = db.session.get(AccountErasureReceipt, receipt_id)
        db.session.delete(receipt)
        with pytest.raises(RuntimeError, match='immutable'):
            db.session.commit()
        db.session.rollback()

        assert db.session.get(AccountErasureReceipt, receipt_id) is not None
