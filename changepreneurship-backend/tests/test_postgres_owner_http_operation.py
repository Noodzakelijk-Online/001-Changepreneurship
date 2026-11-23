"""Actual PG lifetime policy/migration, not original-handle exit observation."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
from threading import Barrier, Event, get_ident
from time import monotonic, sleep
from uuid import uuid4

from alembic.migration import MigrationContext
from alembic.operations import Operations
import pytest
from sqlalchemy import event, inspect, text
from sqlalchemy.exc import IntegrityError

from src.models.ai_execution import AIExecution
from src.models.assessment import User, UserSession, db
from src.models.credits import AI_INSIGHTS_ATTEMPT_PREFIX, CATEGORY_AI_REASONING, CreditLedgerEntry
from src.models.data_consent_log import CATEGORY_AI_PROCESSING, DataConsentLog, has_consent, record_consent
from src.models.owner_http_operation import OwnerHTTPOperation, TRANSITION_GUARD
from src.services import ai_execution_service as sdk, credit_service
from src.services import owner_http_operation_service as outer
from src.services.data_privacy_service import DataPrivacyService
from tests.test_postgres_ai_boundaries import _seed_user
from tests.test_postgres_ai_execution_registry import registry
from tests.test_postgres_insights_http_runtime import redis_server


def _session(app, user_id, *, expired=False, active=True):
    token = 'synthetic-selected-' + uuid4().hex
    with app.app_context():
        row = UserSession(user_id=user_id, session_token=token, is_active=active,
            expires_at=datetime.utcnow() + timedelta(seconds=-1 if expired else 60))
        db.session.add(row)
        db.session.commit()
        identity = row.id
    return token, identity


@pytest.mark.parametrize('case', ['valid', 'unknown', 'expired', 'inactive', 'revoked', 'get-no-consent'])
def test_outer_scalar_authentication_commit_and_consent_contract(registry, case):
    app, user_id, authority = _prepared(registry, bound=False)
    token, session_id = _session(app, user_id, expired=case == 'expired', active=case != 'inactive')
    if case == 'unknown':
        token = 'unknown-synthetic-token'
    with app.app_context():
        if case in ('revoked', 'get-no-consent'):
            record_consent(user_id, CATEGORY_AI_PROCESSING, False)
            db.session.commit()  # persist the actual revocation before fresh authentication
        loaded = []

        def entity_loaded(_session, instance):
            if isinstance(instance, (User, UserSession, DataConsentLog)):
                loaded.append(type(instance).__name__)

        session = db.session()
        event.listen(session, 'loaded_as_persistent', entity_loaded)
        try:
            result = outer.authenticate_and_bind_owner(authority.binding, token,
                bind_for_ai=case != 'get-no-consent')
        finally:
            event.remove(session, 'loaded_as_persistent', entity_loaded)
        assert loaded == [], 'Authentication hydrated founder/session/consent entities before binding ACK'
        assert not session.in_transaction()
        expected = 200 if case in ('valid', 'get-no-consent') else 403 if case == 'revoked' else 401
        assert result == {'owner_id': user_id if expected in (200, 403) else None,
            'session_id': session_id if expected in (200, 403) else None, 'status_code': expected}
        # Read from an independent connection, not the service's identity map.
        with db.engine.connect() as connection:
            row = connection.execute(text('SELECT user_id, local_state, stop_requested_at '
                'FROM owner_http_operation WHERE id=:id'), {'id': authority.binding.operation_id}).one()
        assert row.user_id == (user_id if case == 'valid' else None)
        assert row.local_state == ('RUNNING' if case == 'valid' else 'UNKNOWN' if case == 'revoked' else 'PREPARED')
        assert (row.stop_requested_at is not None) is (case == 'revoked')


@pytest.mark.parametrize('mutation', ['inactive', 'remap', 'expire', 'delete'])
def test_outer_authentication_rechecks_session_after_actual_owner_lock_wait(registry, mutation):
    app, user_id, authority = _prepared(registry, bound=False)
    token, session_id = _session(app, user_id)
    replacement = _seed_user(app, []) if mutation == 'remap' else None
    executor = ThreadPoolExecutor(max_workers=1)

    def authenticate():
        with app.app_context():
            return outer.authenticate_and_bind_owner(authority.binding, token, bind_for_ai=True)

    with app.app_context():
        db.session.query(User.id).filter_by(id=user_id).with_for_update().one()
        blocker = db.session.execute(text('SELECT pg_backend_pid()')).scalar_one()
        future = None
        try:
            future = executor.submit(authenticate)
            blocked = False
            until = monotonic() + 2
            while monotonic() < until and not future.done():
                # The lock holder stays in one transaction while the worker connects.
                db.session.execute(text('SELECT pg_stat_clear_snapshot()'))
                blocked = db.session.execute(text('SELECT EXISTS (SELECT 1 FROM pg_stat_activity '
                    'WHERE :blocker = ANY(pg_blocking_pids(pid)))'), {'blocker': blocker}).scalar_one()
                if blocked:
                    break
                sleep(0.01)
            assert blocked, 'Authentication never reached the actual canonical owner lock'
            row = db.session.get(UserSession, session_id)
            if mutation == 'inactive':
                row.is_active = False
            elif mutation == 'remap':
                row.user_id = replacement
            elif mutation == 'expire':
                row.expires_at = datetime.utcnow() - timedelta(seconds=1)
            else:
                db.session.delete(row)
            db.session.commit()
            assert future.result(timeout=3) == {'owner_id': None, 'session_id': None, 'status_code': 401}
        finally:
            db.session.rollback()
            executor.shutdown(wait=True)
        row = db.session.get(OwnerHTTPOperation, authority.binding.operation_id)
        assert row.user_id is None and row.local_state == 'PREPARED'


def test_outer_authentication_positive_identity_is_not_returned_on_commit_loss(registry, monkeypatch):
    app, user_id, authority = _prepared(registry, bound=False)
    token, _ = _session(app, user_id)
    with app.app_context():
        session = db.session()
        original = session.commit

        def lost_ack():
            original()
            raise ConnectionError('synthetic post-commit acknowledgement loss')

        monkeypatch.setattr(session, 'commit', lost_ack)
        with pytest.raises(ConnectionError):
            outer.authenticate_and_bind_owner(authority.binding, token, bind_for_ai=True)
        with db.engine.connect() as connection:
            assert connection.execute(text('SELECT user_id FROM owner_http_operation WHERE id=:id'),
                {'id': authority.binding.operation_id}).scalar_one() == user_id


@pytest.mark.parametrize('bind_for_ai', [True, False])
def test_outer_session_expiry_after_outer_row_lock_wait_rolls_back_binding(registry, bind_for_ai):
    app, user_id, authority = _prepared(registry, bound=False)
    token, session_id = _session(app, user_id)
    executor = ThreadPoolExecutor(max_workers=1)

    def authenticate():
        with app.app_context():
            return outer.authenticate_and_bind_owner(authority.binding, token, bind_for_ai=bind_for_ai)

    with app.app_context():
        expiry = datetime.utcnow() + timedelta(seconds=0.5)
        row = db.session.get(UserSession, session_id)
        row.expires_at = expiry
        db.session.commit()
        db.session.query(OwnerHTTPOperation.id).filter_by(
            id=authority.binding.operation_id).with_for_update().one()
        blocker = db.session.execute(text('SELECT pg_backend_pid()')).scalar_one()
        future = None
        try:
            future = executor.submit(authenticate)
            blocked = False
            until = monotonic() + 2
            while monotonic() < until and not future.done():
                db.session.execute(text('SELECT pg_stat_clear_snapshot()'))
                blocked = db.session.execute(text('SELECT EXISTS (SELECT 1 FROM pg_stat_activity '
                    'WHERE :blocker = ANY(pg_blocking_pids(pid)))'), {'blocker': blocker}).scalar_one()
                if blocked:
                    break
                sleep(0.01)
            assert blocked, 'Authentication never reached the actual outer-row lock'
            while datetime.utcnow() <= expiry:
                sleep(0.01)
            db.session.rollback()
            assert future.result(timeout=3) == {'owner_id': None, 'session_id': None, 'status_code': 401}
        finally:
            db.session.rollback()
            executor.shutdown(wait=True)
        row = db.session.get(OwnerHTTPOperation, authority.binding.operation_id)
        assert row.user_id is None and row.bound_at is None and row.local_state == 'PREPARED'



def _prepared(registry, *, bound=True):
    app, _ = registry
    user_id = _seed_user(app, [])
    authority = outer.new_operation_authority()
    with app.app_context():
        assert outer.prepare_operation(authority) is True
        if bound:
            assert outer.bind_owner(authority.binding, user_id) is True
    return app, user_id, authority


def _charge(user_id, binding=None):
    attempt = AI_INSIGHTS_ATTEMPT_PREFIX + uuid4().hex * 2
    allowed, info = credit_service.charge(user_id=user_id,
        action_type='ai_insights_report', category=CATEGORY_AI_REASONING,
        actual_cost_eur=0.01, provider='groq', model='synthetic-outer',
        input_tokens=10, output_tokens=10, attempt_key=attempt, outer_binding=binding)
    return allowed, info, attempt


@pytest.fixture
def actual_cache(redis_server, monkeypatch):
    from src.utils import redis_client
    monkeypatch.setenv('REDIS_URL', redis_server[2])
    monkeypatch.setattr(redis_client, '_redis_client', None)
    yield redis_server[1]
    if redis_client._redis_client is not None:
        redis_client._redis_client.close()


def test_outer_preparation_is_durable_payload_free_private_and_separate(registry):
    app, user_id, authority = _prepared(registry, bound=False)
    binding = authority.binding
    with app.app_context():
        row = db.session.get(OwnerHTTPOperation, binding.operation_id)
        assert row.user_id is None and row.local_state == 'PREPARED'
        assert row.binding_claim_hash == sha256(binding.token.encode()).hexdigest()
        assert row.exit_capability_hash == sha256(authority.exit_capability.encode()).hexdigest()
        assert row.binding_claim_hash != row.exit_capability_hash
        assert CreditLedgerEntry.query.filter_by(user_id=user_id).count() == 0
        assert AIExecution.query.filter_by(user_id=user_id).count() == 0
        db.session.remove()
        db.engine.dispose()
        assert db.session.get(OwnerHTTPOperation, binding.operation_id).local_state == 'PREPARED'
        db.session.rollback()
        assert outer.bind_owner(binding, user_id) is True
        exported = DataPrivacyService().export_user_data(user_id)
        assert 'error' not in exported
        encoded = json.dumps(exported, default=str)
        for private in (binding.operation_id, binding.token, authority.exit_capability,
                binding.request_incarnation, binding.supervisor_incarnation,
                binding.worker_incarnation, sha256(binding.token.encode()).hexdigest(),
                sha256(authority.exit_capability.encode()).hexdigest()):
            assert private not in encoded
            assert private not in repr(authority) and private not in repr(binding)
        assert exported['resources']['owner_http_operation'][0]['local_state'] == 'RUNNING'
        for private in (binding, authority):
            with pytest.raises(TypeError):
                app.json.dumps(private)
            with pytest.raises(AttributeError):
                private.token = 'changed'


@pytest.mark.parametrize('fault', ['child-as-parent', 'child-secret-as-exit', 'wrong-exit', 'wrong-bind', 'incarnation', 'missing'])
def test_outer_capability_roles_and_incarnations_cannot_be_substituted(registry, fault):
    app, user_id, authority = _prepared(registry, bound=False)
    binding = authority.binding
    with app.app_context():
        if fault == 'child-as-parent':
            action = lambda: outer.confirm_observed_outer_exit(binding)
        elif fault == 'child-secret-as-exit':
            action = lambda: outer.confirm_observed_outer_exit(outer.OwnerHTTPAuthority(binding, binding.token))
        elif fault == 'wrong-exit':
            action = lambda: outer.confirm_observed_outer_exit(outer.OwnerHTTPAuthority(binding, 'x' * 43))
        else:
            replacement = outer.OwnerHTTPBinding(
                str(uuid4()) if fault == 'missing' else binding.operation_id,
                'a' * 32 if fault == 'incarnation' else binding.request_incarnation,
                binding.supervisor_incarnation, binding.worker_incarnation,
                'x' * 43 if fault == 'wrong-bind' else binding.token)
            action = lambda: outer.bind_owner(replacement, user_id)
        with pytest.raises(outer.OuterOperationUnavailable):
            action()
        row = db.session.get(OwnerHTTPOperation, binding.operation_id)
        assert row.user_id is None and row.exit_confirmed_at is None


@pytest.mark.parametrize('state', ['sealed', 'unknown'])
def test_outer_late_binding_cannot_reopen_terminal_or_unknown_preparation(registry, state):
    app, user_id, authority = _prepared(registry, bound=False)
    with app.app_context():
        if state == 'sealed':
            assert outer.confirm_observed_outer_exit(authority)['execution_unresolved'] is False
        else:
            assert outer.record_outer_unknown(authority)['execution_unresolved'] is True
        with pytest.raises(outer.OuterOperationUnavailable):
            outer.bind_owner(authority.binding, user_id)
        with pytest.raises(IntegrityError):
            outer.prepare_operation(authority)
        row = db.session.get(OwnerHTTPOperation, authority.binding.operation_id)
        assert row.user_id is None
        db.session.rollback()
        first = outer.confirm_observed_outer_exit(authority)
        timestamp = db.session.get(OwnerHTTPOperation, authority.binding.operation_id).exit_confirmed_at
        db.session.rollback()
        assert outer.confirm_observed_outer_exit(authority) == first
        assert db.session.get(OwnerHTTPOperation, authority.binding.operation_id).exit_confirmed_at == timestamp


def test_outer_deletion_waits_before_any_reservation_then_purges_after_exit(registry, actual_cache):
    app, user_id, authority = _prepared(registry)
    operation = str(uuid4())
    with app.app_context():
        pending = DataPrivacyService().delete_account(user_id, operation)
        assert pending['is_complete'] is False and pending['receipt_id'] is None
        assert pending['code'] == 'ai_execution_stop_pending' and pending['local_stop_pending'] is True
        assert pending['remote_cancellation_confirmed'] is False
        assert db.session.get(User, user_id).password_hash != 'DELETED'
        assert not has_consent(user_id, CATEGORY_AI_PROCESSING)
        assert CreditLedgerEntry.query.filter_by(user_id=user_id).count() == 0
        row = db.session.get(OwnerHTTPOperation, authority.binding.operation_id)
        assert row.stop_requested_at is not None and row.exit_confirmed_at is None
        db.session.rollback()
        assert outer.confirm_observed_outer_exit(authority)['execution_unresolved'] is False
        completed = DataPrivacyService().delete_account(user_id, operation)
        assert completed['is_complete'] is True
        assert db.session.get(OwnerHTTPOperation, authority.binding.operation_id) is None


def test_outer_current_permit_does_not_bypass_sdk_or_billing_fences(registry):
    app, user_id, authority = _prepared(registry)
    with app.app_context():
        assert _charge(user_id)[0] is False
        allowed, info, attempt = _charge(user_id, authority.binding)
        assert allowed is True
        reservation = info['entry']['id']
        db.session.rollback()  # explicit committed receipt-read handoff
        with pytest.raises(outer.OuterOperationUnavailable):
            sdk.prepare_execution(user_id, reservation, attempt, str(uuid4()))
        claim = sdk.prepare_execution(user_id, reservation, attempt, str(uuid4()), outer_binding=authority.binding)
        assert db.session.get(AIExecution, claim.execution_id).outer_operation_id == authority.binding.operation_id
        db.session.rollback()
        assert sdk.admit_execution(user_id, claim, outer_binding=authority.binding) is True
        assert _charge(user_id, authority.binding)[0] is False
        assert CreditLedgerEntry.query.filter_by(user_id=user_id, action_type='ai_insights_report').count() == 1
        record_consent(user_id, CATEGORY_AI_PROCESSING, False)
        db.session.commit()
        assert sdk.execution_stop_requested(user_id, claim) is True
        # Bookkeeping observation only: no actual native process in this test.
        sdk.record_observed_local_exit(user_id, claim, 'REJECTED', input_attempted=True)
        assert credit_service.refund(reservation, user_id, execution_claim=claim) is True
        assert _charge(user_id, authority.binding)[0] is False
        db.session.rollback()
        assert outer.confirm_observed_outer_exit(authority)['execution_unresolved'] is False


def test_outer_invalid_explicit_permit_is_rejected_even_without_pending_row(registry):
    app, user_id, authority = _prepared(registry, bound=False)
    with app.app_context():
        assert _charge(user_id, authority.binding)[0] is False
        assert _charge(user_id, object())[0] is False
        assert CreditLedgerEntry.query.filter_by(user_id=user_id).count() == 0


def test_outer_binding_materializes_no_full_user_or_consent_payload(registry):
    app, user_id, authority = _prepared(registry, bound=False)
    with app.app_context():
        session = db.session()
        loaded = []

        def observe(_session, instance):
            loaded.append(type(instance))

        event.listen(session, 'loaded_as_persistent', observe)
        try:
            assert outer.bind_owner(authority.binding, user_id) is True
        finally:
            event.remove(session, 'loaded_as_persistent', observe)
        assert User not in loaded and DataConsentLog not in loaded


@pytest.mark.parametrize('path', ['orm', 'core', 'sql'])
@pytest.mark.parametrize('state', ['PREPARED', 'RUNNING', 'UNKNOWN'])
def test_outer_pending_evidence_cannot_be_deleted_before_exit(registry, path, state):
    app, _, authority = _prepared(registry, bound=state != 'PREPARED')
    operation_id = authority.binding.operation_id
    with app.app_context():
        if state == 'UNKNOWN':
            outer.record_outer_unknown(authority)
        with pytest.raises(IntegrityError):
            if path == 'orm':
                db.session.delete(db.session.get(OwnerHTTPOperation, operation_id))
                db.session.flush()
            elif path == 'core':
                db.session.execute(OwnerHTTPOperation.__table__.delete().where(OwnerHTTPOperation.id == operation_id))
            else:
                db.session.execute(text('DELETE FROM owner_http_operation WHERE id=:id'), {'id': operation_id})
        db.session.rollback()
        assert db.session.get(OwnerHTTPOperation, operation_id).exit_confirmed_at is None
        db.session.rollback()
        outer.confirm_observed_outer_exit(authority)
        db.session.delete(db.session.get(OwnerHTTPOperation, operation_id))
        db.session.commit()
        with pytest.raises(outer.OuterOperationUnavailable):
            outer.confirm_observed_outer_exit(authority)


def test_outer_composite_ancestry_export_and_erasure_stay_owner_scoped(registry, actual_cache):
    app, user_id, authority = _prepared(registry)
    _, other_id, other = _prepared(registry)
    with app.app_context():
        allowed, info, attempt = _charge(user_id, authority.binding)
        assert allowed is True
        reservation = info['entry']['id']
        db.session.rollback()
        claim = sdk.prepare_execution(user_id, reservation, attempt, str(uuid4()), outer_binding=authority.binding)
        with pytest.raises(IntegrityError):
            db.session.execute(text('UPDATE ai_execution SET outer_operation_id=:other WHERE id=:id'),
                {'other': other.binding.operation_id, 'id': claim.execution_id})
        db.session.rollback()
        _, owned = DataPrivacyService._owned_model_ids(user_id)
        assert owned[OwnerHTTPOperation] == {authority.binding.operation_id}
        assert owned[AIExecution] == {claim.execution_id}
        exported = DataPrivacyService().export_user_data(user_id)
        assert 'error' not in exported and other.binding.operation_id not in json.dumps(exported, default=str)
        db.session.rollback()
        sdk.record_observed_local_exit(user_id, claim, 'NOT_DISPATCHED', input_attempted=False)
        assert credit_service.refund(reservation, user_id, execution_claim=claim) is True
        db.session.rollback()
        outer.confirm_observed_outer_exit(authority)
        assert DataPrivacyService().delete_account(user_id, str(uuid4()))['is_complete'] is True
        assert db.session.get(AIExecution, claim.execution_id) is None
        assert db.session.get(OwnerHTTPOperation, authority.binding.operation_id) is None
        assert db.session.get(OwnerHTTPOperation, other.binding.operation_id).user_id == other_id
        assert db.session.get(User, other_id).password_hash != 'DELETED'


def test_outer_exit_does_not_erase_unknown_sdk_or_charged_evidence(registry):
    app, user_id, authority = _prepared(registry)
    with app.app_context():
        allowed, info, attempt = _charge(user_id, authority.binding)
        assert allowed
        reservation = info['entry']['id']
        db.session.rollback()
        claim = sdk.prepare_execution(user_id, reservation, attempt, str(uuid4()), outer_binding=authority.binding)
        assert sdk.admit_execution(user_id, claim, outer_binding=authority.binding)
        sdk.record_observed_local_exit(user_id, claim, 'UNKNOWN', input_attempted=True)
        outer.confirm_observed_outer_exit(authority)
        pending = DataPrivacyService().delete_account(user_id, str(uuid4()))
        assert pending['is_complete'] is False and pending['local_stop_pending'] is False
        assert pending['code'] == 'ai_execution_reconciliation_pending'
        assert db.session.get(AIExecution, claim.execution_id).provider_outcome == 'UNKNOWN'
        assert db.session.get(CreditLedgerEntry, reservation).status == 'CHARGED'


def test_outer_mutation_cannot_silently_commit_an_existing_transaction(registry):
    app, _, _ = _prepared(registry, bound=False)
    authority = outer.new_operation_authority()
    with app.app_context():
        db.session.execute(text('SELECT 1'))
        transaction = db.session().get_transaction()
        with pytest.raises(outer.OuterOperationUnavailable, match='fresh transaction'):
            outer.prepare_operation(authority)
        assert db.session().get_transaction() is transaction and transaction.is_active
        db.session.rollback()
        assert outer.prepare_operation(authority) is True


@pytest.mark.parametrize('fault', ['owner', 'clear-owner', 'incarnation', 'hash', 'unknown-restart', 'false-exit', 'clear-stop', 'terminal-restart'])
def test_outer_postgres_constraints_and_transition_trigger_reject_rewrites(registry, fault):
    app, user_id, authority = _prepared(registry)
    other = _seed_user(app, [])
    with app.app_context():
        if fault == 'unknown-restart':
            outer.record_outer_unknown(authority)
        elif fault == 'clear-stop':
            record_consent(user_id, CATEGORY_AI_PROCESSING, False)
            db.session.commit()
        elif fault == 'terminal-restart':
            outer.confirm_observed_outer_exit(authority)
        mutation = {'owner': 'user_id=:other', 'clear-owner': 'user_id=NULL,bound_at=NULL',
            'incarnation': "request_incarnation='aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'",
            'hash': "exit_capability_hash=repeat('c',64)", 'unknown-restart': "local_state='RUNNING'",
            'false-exit': "local_state='EXIT_CONFIRMED'", 'clear-stop': 'stop_requested_at=NULL',
            'terminal-restart': "local_state='RUNNING',exit_confirmed_at=NULL"}[fault]
        with pytest.raises(IntegrityError):
            db.session.execute(text('UPDATE owner_http_operation SET ' + mutation + ' WHERE id=:id'),
                {'id': authority.binding.operation_id, 'other': other})
        db.session.rollback()
        assert db.session.get(OwnerHTTPOperation, authority.binding.operation_id).user_id == user_id


@pytest.mark.parametrize('same_owner', [True, False])
def test_outer_simultaneous_binding_has_one_immutable_winner(registry, same_owner):
    app, first_owner, authority = _prepared(registry, bound=False)
    second_owner = first_owner if same_owner else _seed_user(app, [])
    barrier = Barrier(2)

    def bind(user_id):
        with app.app_context():
            barrier.wait(timeout=3)
            try:
                return user_id, outer.bind_owner(authority.binding, user_id)
            except outer.OuterOperationUnavailable:
                return user_id, False

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(bind, [first_owner, second_owner]))
    assert sorted(result for _, result in outcomes) == [False, True]
    winner = next(owner for owner, result in outcomes if result)
    with app.app_context():
        assert db.session.get(OwnerHTTPOperation, authority.binding.operation_id).user_id == winner


def test_outer_parent_sealing_serializes_late_binding_without_lock_inversion(registry):
    app, user_id, authority = _prepared(registry, bound=False)
    held, release = Event(), Event()
    roles, pids = {}, {}

    def observe(connection, _cursor, statement, _parameters, _context, _many):
        role = roles.get(get_ident())
        if role and 'owner_http_operation' in statement:
            if role == 'parent' and statement.lstrip().startswith('UPDATE owner_http_operation'):
                pids['parent'] = connection.connection.driver_connection.info.backend_pid
                held.set()
                assert release.wait(4)
            elif role == 'bind' and 'FOR UPDATE' in statement:
                pids['bind'] = connection.connection.driver_connection.info.backend_pid

    def parent():
        roles[get_ident()] = 'parent'
        with app.app_context():
            return outer.confirm_observed_outer_exit(authority)

    def bind():
        roles[get_ident()] = 'bind'
        with app.app_context():
            with pytest.raises(outer.OuterOperationUnavailable):
                outer.bind_owner(authority.binding, user_id)

    with app.app_context():
        engine = db.engine
    event.listen(engine, 'before_cursor_execute', observe)
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            finishing = pool.submit(parent)
            try:
                assert held.wait(3)
                binding = pool.submit(bind)
                blocked, until = False, monotonic() + 3
                while monotonic() < until:
                    if 'bind' in pids:
                        with app.app_context():
                            blocked = pids['parent'] in db.session.execute(text('SELECT pg_blocking_pids(:pid)'),
                                {'pid': pids['bind']}).scalar_one()
                        if blocked:
                            break
                    sleep(0.02)
                assert blocked, 'Real binding did not wait on the original sealing transaction'
            finally:
                release.set()
            assert finishing.result(timeout=3)['execution_unresolved'] is False
            binding.result(timeout=3)
    finally:
        release.set()
        event.remove(engine, 'before_cursor_execute', observe)
    with app.app_context():
        row = db.session.get(OwnerHTTPOperation, authority.binding.operation_id)
        assert row.user_id is None and row.local_state == 'EXIT_CONFIRMED'


@pytest.mark.parametrize('operation', ['prepare', 'exit'])
def test_outer_missing_commit_ack_is_not_a_success_receipt(registry, monkeypatch, operation):
    app, _, authority = _prepared(registry, bound=False)
    if operation == 'prepare':
        authority = outer.new_operation_authority()
    with app.app_context():
        session = db.session()
        commit = session.commit

        def lose_reply():
            commit()
            raise OSError('synthetic commit acknowledgement lost')

        with monkeypatch.context() as patch:
            patch.setattr(session, 'commit', lose_reply)
            with pytest.raises(OSError):
                (outer.prepare_operation if operation == 'prepare' else outer.confirm_observed_outer_exit)(authority)
        row = db.session.get(OwnerHTTPOperation, authority.binding.operation_id)
        assert row is not None
        assert (row.exit_confirmed_at is not None) is (operation == 'exit')


def test_outer_migration_preserves_unbound_unknown_evidence_and_owner_fk(registry):
    app, _ = registry
    root = Path(__file__).resolve().parents[1] / 'migrations/versions'
    revisions = []
    for name in ('20261023_01_ai_execution_registry.py', '20261023_02_ai_input_disposition.py',
            '20261023_03_owner_http_operation.py'):
        spec = importlib.util.spec_from_file_location('outer_migration_' + str(len(revisions)), root / name)
        revision = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(revision)
        revisions.append(revision)
    assert revisions[-1].GUARD.strip() == TRANSITION_GUARD.strip()
    with app.app_context(), db.engine.connect() as connection:
        transaction = connection.begin()
        try:
            schema = 'outer_migration_' + uuid4().hex
            connection.execute(text('CREATE SCHEMA ' + schema))
            connection.execute(text('SET LOCAL search_path TO ' + schema))
            connection.execute(text('CREATE TABLE "user" (id INTEGER PRIMARY KEY)'))
            connection.execute(text('CREATE TABLE credit_ledger_entry (id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES "user"(id),status VARCHAR(20),description VARCHAR(255))'))
            with Operations.context(MigrationContext.configure(connection)):
                for revision in revisions:
                    revision.upgrade()
                connection.execute(text("INSERT INTO owner_http_operation (id,request_incarnation,supervisor_incarnation,"
                    "worker_incarnation,binding_claim_hash,exit_capability_hash,local_state,created_at) "
                    "VALUES (:id,:request,:supervisor,:worker,:binding,:exit,'PREPARED',CURRENT_TIMESTAMP)"),
                    {'id': str(uuid4()), 'request': 'a' * 32, 'supervisor': str(uuid4()), 'worker': str(uuid4()),
                     'binding': 'b' * 64, 'exit': 'c' * 64})
                for state in ('PREPARED', 'UNKNOWN'):
                    connection.execute(text('UPDATE owner_http_operation SET local_state=:state'), {'state': state})
                    with pytest.raises(RuntimeError, match='unresolved outer HTTP'):
                        revisions[-1].downgrade()
                with connection.begin_nested() as savepoint:
                    with pytest.raises(IntegrityError):
                        connection.execute(text("UPDATE owner_http_operation SET local_state='PREPARED'"))
                    savepoint.rollback()
                connection.execute(text("UPDATE owner_http_operation SET local_state='EXIT_CONFIRMED',exit_confirmed_at=CURRENT_TIMESTAMP"))
                revisions[-1].downgrade()
                revisions[-1].upgrade()
            assert inspect(connection).has_table('owner_http_operation', schema=schema)
            assert 'outer_operation_id' in {column['name'] for column in inspect(connection).get_columns('ai_execution', schema=schema)}
            assert 'fk_ai_execution_outer_owner' in {fk['name'] for fk in inspect(connection).get_foreign_keys('ai_execution', schema=schema)}
        finally:
            transaction.rollback()
