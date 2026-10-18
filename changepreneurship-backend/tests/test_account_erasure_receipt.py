import json
import re
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from src.services import data_privacy_service as data_privacy_module
from src.models.account_erasure_receipt import AccountErasureReceipt
from src.models.assessment import User, db
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.user_action import UserAction
from src.models.vos_records import AutomationJobRecord, FinancialRecord, IdeaRecord
from src.models.venture_record import VentureRecord
from src.services.data_privacy_service import DataPrivacyService
from src.services.insights_report_service import InsightsReportService
from src.services.personal_cache_service import personal_cache_erasure_fence_key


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


class _ReceiptErasureRedis:
    def __init__(self):
        self.values = {}

    def set(self, key, value):
        self.values[key] = str(value)
        return True

    def get(self, key):
        return self.values.get(key)

    def delete(self, key):
        return int(self.values.pop(key, None) is not None)

    def scan_iter(self, pattern):
        prefix = pattern.removesuffix('*')
        return [key for key in self.values if key.startswith(prefix)]


def test_erasure_receipt_is_minimal_pseudonymized_and_idempotent(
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
        assert 'minimal pseudonymized proof' in first['retained_note']
        assert 'controller can link' in first['retained_note']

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


def test_account_erasure_removes_financial_records_before_provenance_sources(
    app,
    monkeypatch,
):
    monkeypatch.setattr(InsightsReportService, 'invalidate_cache', lambda *_: True)

    with app.app_context():
        user = _user('financial-erasure-owner')
        venture = VentureRecord(user_id=user.id, version=1, is_active=True)
        db.session.add(venture)
        db.session.flush()
        evidence = EvidenceLedgerEntry(
            user_id=user.id,
            venture_id=venture.id,
            evidence_type='invoice',
            strength='BEHAVIORAL',
            description='Source evidence for a financial entry.',
        )
        db.session.add(evidence)
        db.session.flush()
        original = FinancialRecord(
            user_id=user.id,
            venture_id=venture.id,
            record_kind='COST',
            record_basis='ACTUAL',
            amount='145.25',
            currency='EUR',
            period_start=datetime(2026, 9, 1).date(),
            source_label='Founder-reported invoice',
            source_evidence_id=evidence.id,
        )
        db.session.add(original)
        db.session.flush()
        correction = FinancialRecord(
            user_id=user.id,
            venture_id=venture.id,
            record_kind='COST',
            record_basis='ACTUAL',
            amount='154.25',
            currency='EUR',
            period_start=datetime(2026, 9, 1).date(),
            source_label='Corrected founder-reported invoice',
            source_evidence_id=evidence.id,
            supersedes_record_id=original.id,
        )
        db.session.add(correction)
        db.session.add(IdeaRecord(
            user_id=user.id,
            venture_id=venture.id,
            version=1,
            snapshot={'idea_raw': 'Internal idea history subject to account erasure.'},
            source_label='FOUNDER_EDIT',
            source_version='a' * 64,
        ))
        db.session.add(UserAction(
            user_id=user.id,
            action_type='ERASURE_TEST_JOB',
            approval_status='PROPOSED',
            audit_trail=[],
        ))
        db.session.commit()

        result = DataPrivacyService().delete_account(user.id, str(uuid4()))

        assert result['is_complete'] is True
        assert result['counts']['financial_record'] == 2
        assert result['counts']['idea_record'] == 1
        assert result['counts']['automation_job_record'] == 1
        assert result['counts']['evidence_ledger_entry'] >= 1
        assert result['counts']['venture_record'] >= 1
        assert FinancialRecord.query.filter_by(user_id=user.id).count() == 0
        assert IdeaRecord.query.filter_by(user_id=user.id).count() == 0
        assert AutomationJobRecord.query.filter_by(user_id=user.id).count() == 0
        assert EvidenceLedgerEntry.query.filter_by(user_id=user.id).count() == 0
        assert VentureRecord.query.filter_by(user_id=user.id).count() == 0


def test_erasure_receipt_rolls_back_with_the_account_deletion(
    app,
    monkeypatch,
):
    personal_cache = _ReceiptErasureRedis()
    monkeypatch.setattr(
        InsightsReportService,
        '_get_redis',
        lambda _service: personal_cache,
    )

    with app.app_context():
        user = _user('receipt-rollback-owner')
        user_id = user.id
        operation_id = str(uuid4())
        db.session.add(EvidenceLedgerEntry(
            user_id=user_id,
            evidence_type='customer_interview',
            strength='DIRECT',
            description='Must survive the forced final commit failure.',
        ))
        db.session.commit()

        session = db.session()
        real_commit = session.commit

        def fail_after_flush():
            session.flush()
            raise RuntimeError('forced final commit failure')

        monkeypatch.setattr(session, 'commit', fail_after_flush)
        result = DataPrivacyService().delete_account(user_id, operation_id)

        assert result['is_complete'] is False
        assert result['code'] == 'deletion_incomplete_cache_fenced'
        assert result['failure_code'] == 'database_commit_failed'
        assert result['cache_state'] == 'fenced_and_purged'
        assert result['retry_with_same_operation_id'] is True
        assert personal_cache.get(
            personal_cache_erasure_fence_key(user_id)
        ) == '1'
        assert AccountErasureReceipt.query.filter_by(
            anonymized_user_id=user_id,
        ).count() == 0
        assert db.session.get(User, user_id).password_hash == 'hashed'
        assert EvidenceLedgerEntry.query.filter_by(user_id=user_id).count() == 1

        monkeypatch.setattr(session, 'commit', real_commit)
        retried = DataPrivacyService().delete_account(user_id, operation_id)
        assert retried['is_complete'] is True
        assert AccountErasureReceipt.query.filter_by(
            anonymized_user_id=user_id,
        ).count() == 1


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
        real_rollback = session.rollback

        def commit_then_lose_acknowledgement():
            real_commit()
            raise ConnectionError('simulated lost commit acknowledgement')

        def rollback_then_lose_acknowledgement():
            real_rollback()
            raise ConnectionError('simulated lost rollback acknowledgement')

        monkeypatch.setattr(session, 'commit', commit_then_lose_acknowledgement)
        monkeypatch.setattr(session, 'rollback', rollback_then_lose_acknowledgement)
        result = DataPrivacyService().delete_account(user_id, str(uuid4()))

        assert result['is_complete'] is True
        assert re.fullmatch(r'del_[0-9a-f]{32}', result['receipt_id'])
        assert AccountErasureReceipt.query.filter_by(
            anonymized_user_id=user_id,
        ).one().receipt_id == result['receipt_id']
        assert db.session.get(User, user_id).password_hash == 'DELETED'


def test_erasure_receipt_unknown_commit_status_discloses_persistent_cache_fence(
    app,
    monkeypatch,
):
    personal_cache = _ReceiptErasureRedis()
    monkeypatch.setattr(
        InsightsReportService,
        '_get_redis',
        lambda _service: personal_cache,
    )

    with app.app_context():
        user = _user('receipt-unknown-commit-status')
        user_id = user.id
        operation_id = str(uuid4())
        session = db.session()

        class UnavailableRecoverySession:
            def __init__(self, **_kwargs):
                pass

            def __enter__(self):
                raise ConnectionError('receipt recovery connection unavailable')

            def __exit__(self, *_args):
                return False

        monkeypatch.setattr(
            data_privacy_module,
            'Session',
            UnavailableRecoverySession,
        )

        def fail_after_flush():
            session.flush()
            raise ConnectionError('commit acknowledgement unavailable')

        monkeypatch.setattr(session, 'commit', fail_after_flush)
        result = DataPrivacyService().delete_account(user_id, operation_id)

        assert result['is_complete'] is False
        assert result['code'] == 'deletion_status_unknown'
        assert result['failure_code'] == (
            'commit_acknowledgement_and_receipt_recovery_failed'
        )
        assert result['cache_state'] == 'fenced_and_purged'
        assert result['retry_with_same_operation_id'] is True
        assert personal_cache.get(
            personal_cache_erasure_fence_key(user_id)
        ) == '1'
        assert db.session.get(User, user_id).password_hash == 'hashed'


def test_erasure_receipt_unknown_when_commit_and_rollback_acknowledgements_fail(
    app,
    monkeypatch,
):
    personal_cache = _ReceiptErasureRedis()
    monkeypatch.setattr(
        InsightsReportService,
        '_get_redis',
        lambda _service: personal_cache,
    )

    with app.app_context():
        user = _user('receipt-unknown-commit-and-rollback')
        user_id = user.id
        operation_id = str(uuid4())
        session = db.session()
        real_rollback = session.rollback
        rollback_calls = 0

        def fail_after_flush():
            session.flush()
            raise ConnectionError('commit acknowledgement unavailable')

        def rollback_then_lose_acknowledgement():
            nonlocal rollback_calls
            real_rollback()
            rollback_calls += 1
            if rollback_calls == 1:
                raise ConnectionError('rollback acknowledgement unavailable')

        monkeypatch.setattr(session, 'commit', fail_after_flush)
        monkeypatch.setattr(session, 'rollback', rollback_then_lose_acknowledgement)
        result = DataPrivacyService().delete_account(user_id, operation_id)

        assert result['is_complete'] is False
        assert result['code'] == 'deletion_status_unknown'
        assert result['failure_code'] == (
            'commit_acknowledgement_and_rollback_failed'
        )
        assert result['cache_state'] == 'fenced_and_purged'
        assert result['retry_with_same_operation_id'] is True
        assert 'same deletion operation ID' in result['operator_instruction']
        assert personal_cache.get(
            personal_cache_erasure_fence_key(user_id)
        ) == '1'
        assert AccountErasureReceipt.query.filter_by(
            anonymized_user_id=user_id,
        ).count() == 0
        assert db.session.get(User, user_id).password_hash == 'hashed'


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
