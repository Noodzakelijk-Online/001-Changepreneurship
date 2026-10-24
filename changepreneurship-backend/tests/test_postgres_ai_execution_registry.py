"""Real PG durable-state tests; no SDK subprocess or remote cancellation proof."""
from hashlib import sha256
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
import importlib.util
import json
from pathlib import Path
from threading import Event
from time import monotonic, sleep
from uuid import uuid4

from alembic.migration import MigrationContext
from alembic.operations import Operations
from flask import Flask
import pytest
from sqlalchemy import event, inspect, text
from sqlalchemy.exc import IntegrityError

from src.models.account_erasure_receipt import AccountErasureReceipt
from src.models.ai_execution import AIExecution
from src.models.assessment import User, db
from src.models.credits import AI_INSIGHTS_ATTEMPT_PREFIX, CATEGORY_AI_REASONING, CreditAccount, CreditLedgerEntry
from src.models.data_consent_log import CATEGORY_AI_PROCESSING, has_consent, record_consent
from src.routes import privacy as privacy_routes
from src.services import ai_execution_service as executions, credit_service
from src.services.data_privacy_service import DataPrivacyService
from tests.postgres_runtime import require_disposable_postgres_runtime_url
from tests.concurrency_probe import hold_concurrency_boundary, wait_for_concurrency_boundary
from tests.test_postgres_ai_boundaries import _seed_user


@pytest.fixture
def registry():
    app = Flask('ai-execution-registry-' + uuid4().hex)
    app.config.update(TESTING=True, SECRET_KEY='synthetic-registry-only',
        INVITATION_LOOKUP_KEY='synthetic-registry-invitation-only',
        SQLALCHEMY_DATABASE_URI=require_disposable_postgres_runtime_url(),
        SQLALCHEMY_TRACK_MODIFICATIONS=False)
    db.init_app(app)
    owners = []

    def prepare(user_id=None, create_execution=True):
        user_id = user_id or _seed_user(app, owners)
        attempt = AI_INSIGHTS_ATTEMPT_PREFIX + sha256(uuid4().bytes).hexdigest()
        with app.app_context():
            allowed, receipt = credit_service.charge(user_id=user_id,
                action_type='ai_insights_report', category=CATEGORY_AI_REASONING,
                actual_cost_eur=0.40, input_tokens=10, output_tokens=10,
                provider='groq', model='synthetic-registry', attempt_key=attempt)
            assert allowed is True
            reservation_id = receipt['entry']['id']
            claim = (executions.prepare_execution(user_id, reservation_id, attempt, str(uuid4()))
                     if create_execution else None)
            return user_id, claim, reservation_id, attempt

    yield app, prepare

    # Keep unresolved records intact. Only this fresh, confirmed-disposable
    # fixture's tmpfs database lifecycle removes them after the serial run;
    # do not bypass the production erasure gate to simplify test cleanup.
    with app.app_context():
        db.session.remove()
        db.engine.dispose()


def test_postgres_ai_execution_claim_is_durable_private_and_owner_bound(registry):
    app, prepare = registry
    user_id, claim, reservation_id, attempt = prepare()
    with app.app_context():
        old_pid = db.session.execute(text('SELECT pg_backend_pid()')).scalar_one()
        db.session.rollback()
        db.session.remove()
        db.engine.dispose()
        assert db.session.execute(text('SELECT pg_backend_pid()')).scalar_one() != old_pid
        row = db.session.get(AIExecution, claim.execution_id)
        assert row.reservation_id == reservation_id
        assert row.request_fingerprint == sha256(attempt.encode()).hexdigest()
        assert row.executor_claim_hash == sha256(claim.token.encode()).hexdigest()
        assert claim.token not in repr(claim)
        assert claim.token not in json.dumps(row.public_status())
        exported = DataPrivacyService().export_user_data(user_id)
        assert 'error' not in exported
        encoded = json.dumps(exported, default=str)
        assert row.executor_claim_hash not in encoded
        assert row.request_fingerprint not in encoded
        assert row.executor_incarnation not in encoded
        bad = executions.ExecutionClaim(claim.execution_id, 'x' * 43)
        with pytest.raises(executions.ExecutionUnavailable):
            executions.admit_execution(user_id, bad)
        with pytest.raises(executions.ActiveExecutionExists):
            executions.prepare_execution(user_id, reservation_id, attempt, str(uuid4()))
        # Real settled publication-marker format is not a fresh raw attempt.
        marker = credit_service._attempt_reconciliation_description(attempt, 'd' * 64)
        assert credit_service._parse_attempt_reconciliation_description(marker) is not None
        entry = db.session.get(CreditLedgerEntry, reservation_id)
        entry.description = marker
        db.session.commit()
        with pytest.raises(ValueError):
            executions.prepare_execution(user_id, reservation_id, marker, str(uuid4()))
        assert executions.admit_execution(user_id, claim) is False


@pytest.mark.parametrize('field,value', [('action_type', 'other_action'), ('category', 'OUTREACH')])
def test_postgres_ai_registry_rejects_non_insights_reservations(registry, field, value):
    app, prepare = registry
    user_id, _, reservation_id, attempt = prepare(create_execution=False)
    with app.app_context():
        entry = db.session.get(CreditLedgerEntry, reservation_id)
        setattr(entry, field, value)
        db.session.commit()
        with pytest.raises(executions.ExecutionUnavailable):
            executions.prepare_execution(user_id, reservation_id, attempt, str(uuid4()))
        assert AIExecution.query.filter_by(user_id=user_id).count() == 0


def test_postgres_ai_revocation_denies_admission_without_claiming_stopped(registry):
    app, prepare = registry
    user_id, claim, _, _ = prepare()
    with app.app_context():
        record_consent(user_id, CATEGORY_AI_PROCESSING, False)
        db.session.commit()
        row = db.session.get(AIExecution, claim.execution_id)
        assert row.admission_state == 'DENIED'
        assert row.stop_requested_at is not None
        assert row.public_status()['local_stop_pending'] is True
        assert executions.admit_execution(user_id, claim) is False
        record_consent(user_id, CATEGORY_AI_PROCESSING, True)
        db.session.commit()
        assert executions.admit_execution(user_id, claim) is False
        status = executions.record_observed_local_exit(user_id, claim, 'NOT_DISPATCHED')
        assert status['local_stop_pending'] is False
        assert status['remote_cancellation_confirmed'] is False


@pytest.mark.parametrize('mutation', ['revoke-regrant', 'refund'])
def test_postgres_ai_admission_refreshes_preloaded_rows_after_other_connection(registry, mutation):
    app, prepare = registry
    user_id, claim, reservation_id, _ = prepare()
    with app.app_context():
        stale = db.session.get(AIExecution, claim.execution_id)
        stale_reservation = db.session.get(CreditLedgerEntry, reservation_id)
        old_pid = db.session.execute(text('SELECT pg_backend_pid()')).scalar_one()
        # Hold an ordinary read transaction and strong ORM references, not a
        # dispatch lock. A separate application context gets another session.
        with app.app_context():
            assert db.session.execute(text('SELECT pg_backend_pid()')).scalar_one() != old_pid
            if mutation == 'revoke-regrant':
                record_consent(user_id, CATEGORY_AI_PROCESSING, False)
                db.session.commit()
                record_consent(user_id, CATEGORY_AI_PROCESSING, True)
                db.session.commit()
            else:
                # Historical/external mutation: the production helper must
                # now refuse refund until local execution exit is confirmed.
                assert credit_service.refund(reservation_id, user_id) is False
                db.session.execute(text("UPDATE credit_ledger_entry SET status='REFUNDED', refunded_at=CURRENT_TIMESTAMP WHERE id=:id"), {'id': reservation_id})
                db.session.commit()
        assert stale.admission_state == 'PREPARED' and stale.stop_requested_at is None
        assert stale_reservation.status == 'CHARGED'
        assert executions.admit_execution(user_id, claim) is False
        assert db.session.get(AIExecution, claim.execution_id).admission_state == 'DENIED'


def test_postgres_ai_unknown_execution_blocks_new_claim_even_after_external_refund(registry):
    app, prepare = registry
    user_id, claim, reservation_id, _ = prepare()
    with app.app_context():
        assert executions.admit_execution(user_id, claim) is True
        executions.record_observed_local_exit(user_id, claim, 'UNKNOWN')
        # Exercise independence from the legacy financial helper. This does
        # not authorize production refund of an unknown provider outcome.
        assert credit_service.refund(reservation_id, user_id) is False
        db.session.execute(text("UPDATE credit_ledger_entry SET status='REFUNDED', refunded_at=CURRENT_TIMESTAMP WHERE id=:id"), {'id': reservation_id})
        db.session.commit()
        attempt = AI_INSIGHTS_ATTEMPT_PREFIX + sha256(uuid4().bytes).hexdigest()
        allowed, receipt = credit_service.charge(user_id=user_id,
            action_type='ai_insights_report', category=CATEGORY_AI_REASONING,
            actual_cost_eur=0.40, input_tokens=10, output_tokens=10,
            provider='groq', model='synthetic-registry', attempt_key=attempt)
        assert allowed is False
        assert receipt['error'] == 'ACTION_MANUAL_RECONCILIATION_REQUIRED'
        with pytest.raises(executions.ActiveExecutionExists):
            executions.prepare_execution(user_id, reservation_id, attempt, str(uuid4()))
        assert AIExecution.query.filter_by(user_id=user_id).count() == 1


def test_postgres_ai_unknown_retains_charge_and_blocks_completed_erasure(registry, monkeypatch):
    app, prepare = registry
    user_id, claim, reservation_id, _ = prepare()
    with app.app_context():
        assert executions.admit_execution(user_id, claim) is True
        assert executions.admit_execution(user_id, claim) is False
        status = executions.record_execution_unknown(user_id, claim)
        assert status['local_state'] == 'UNKNOWN'
        entry = db.session.get(CreditLedgerEntry, reservation_id)
        charged = (entry.billed_credits, entry.balance_after)
        db.session.remove()
        db.engine.dispose()
        monkeypatch.setattr(privacy_routes, 'verify_session_token', lambda: (db.session.get(User, user_id), None, None, None))
        with app.test_request_context('/privacy/delete-account', method='POST', json={
            'confirm': 'DELETE MY ACCOUNT', 'deletion_operation_id': str(uuid4()),
        }):
            response, code = privacy_routes.delete_account.__wrapped__()
            assert code == 409
            pending = response.get_json()
            assert pending['code'] == 'ai_execution_stop_pending'
            assert pending['is_complete'] is False and pending['receipt_id'] is None
            assert pending['local_stop_pending'] is True
        assert not has_consent(user_id, CATEGORY_AI_PROCESSING)
        assert AccountErasureReceipt.query.filter_by(anonymized_user_id=user_id).count() == 0
        assert db.session.get(User, user_id).password_hash != 'DELETED'
        row = db.session.get(AIExecution, claim.execution_id)
        assert row.local_state == 'UNKNOWN' and row.stop_requested_at is not None
        assert row.provider_outcome == 'UNKNOWN'
        with app.app_context():
            status = executions.record_observed_local_exit(user_id, claim, 'UNKNOWN')
        assert row.local_exit_confirmed_at is None  # deliberately retained stale ORM object
        assert status['local_stop_pending'] is False
        entry = db.session.get(CreditLedgerEntry, reservation_id)
        assert entry.status == 'CHARGED' and entry.refunded_at is None
        assert (entry.billed_credits, entry.balance_after) == charged
        pending = DataPrivacyService().delete_account(user_id, str(uuid4()))
        assert pending['code'] == 'ai_execution_reconciliation_pending'
        assert pending['is_complete'] is False and pending['local_stop_pending'] is False
        assert db.session.get(AIExecution, claim.execution_id) is not None
        assert db.session.get(CreditLedgerEntry, reservation_id).status == 'CHARGED'


def test_postgres_ai_registry_database_constraints_reject_false_completion_and_wrong_owner(registry):
    app, prepare = registry
    user_id, claim, reservation_id, _ = prepare()
    other_id, _, other_reservation, _ = prepare(create_execution=False)
    with app.app_context():
        row = db.session.get(AIExecution, claim.execution_id)
        row.local_state = 'EXIT_CONFIRMED'
        with pytest.raises(IntegrityError):
            db.session.flush()
        db.session.rollback()
        # A raw SQL caller cannot rebind a reservation to another account,
        # even when both individual IDs exist.
        with pytest.raises(IntegrityError) as rejected:
            db.session.execute(text('UPDATE ai_execution SET user_id = :owner WHERE id = :id'),
                               {'owner': other_id, 'id': claim.execution_id})
        assert rejected.value.orig.diag.constraint_name == 'fk_ai_execution_reservation_owner'
        db.session.rollback()
        assert db.session.get(AIExecution, claim.execution_id).user_id == user_id
        with pytest.raises(executions.ExecutionUnavailable):
            executions.admit_execution(other_id, claim)
        assert db.session.get(CreditLedgerEntry, reservation_id).user_id == user_id
        assert db.session.get(CreditLedgerEntry, other_reservation).user_id == other_id


def test_postgres_ai_registry_migration_refuses_pending_evidence_loss(registry):
    app, prepare = registry
    path = Path(__file__).resolve().parents[1] / 'migrations/versions/20261023_01_ai_execution_registry.py'
    specification = importlib.util.spec_from_file_location('ai_execution_registry_migration', path)
    migration = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(migration)
    with app.app_context():
        db.session.remove()
        # Transaction-local, uniquely named schema in the disposable fixture.
        # No other testcase's unresolved evidence is discarded for this drill.
        schema = 'registry_migration_' + uuid4().hex
        with db.engine.connect() as connection:
            transaction = connection.begin()
            try:
                connection.execute(text('CREATE SCHEMA ' + schema))
                connection.execute(text('SET LOCAL search_path TO ' + schema))
                connection.execute(text('CREATE TABLE "user" (id INTEGER PRIMARY KEY)'))
                connection.execute(text('CREATE TABLE credit_ledger_entry (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES "user"(id), status VARCHAR(20), description VARCHAR(255))'))
                with Operations.context(MigrationContext.configure(connection)):
                    migration.upgrade()
                    connection.execute(text('INSERT INTO "user" VALUES (1)'))
                    connection.execute(text("INSERT INTO credit_ledger_entry VALUES (1,1,'CHARGED',:attempt)"),
                        {'attempt': AI_INSIGHTS_ATTEMPT_PREFIX + 'a' * 64})
                    connection.execute(text('''INSERT INTO ai_execution
                        (id,user_id,reservation_id,request_fingerprint,executor_incarnation,executor_claim_hash,
                         admission_state,local_state,provider_outcome,created_at)
                        VALUES (:id,1,1,:fingerprint,:incarnation,:claim,'PREPARED','NOT_STARTED','NOT_DISPATCHED',CURRENT_TIMESTAMP)'''),
                        {'id': str(uuid4()), 'fingerprint': 'a' * 64, 'incarnation': str(uuid4()), 'claim': 'b' * 64})
                    with pytest.raises(RuntimeError, match='unresolved AI execution'):
                        migration.downgrade()
                    connection.execute(text("UPDATE ai_execution SET admission_state='ADMITTED', admitted_at=CURRENT_TIMESTAMP, local_state='EXIT_CONFIRMED', local_exit_confirmed_at=CURRENT_TIMESTAMP, provider_outcome='UNKNOWN'"))
                    with pytest.raises(RuntimeError, match='unresolved AI execution'):
                        migration.downgrade()
                    connection.execute(text("UPDATE ai_execution SET provider_outcome='REJECTED'"))
                    connection.execute(text("UPDATE credit_ledger_entry SET status='REFUNDED'"))
                    migration.downgrade()
                    migration.upgrade()
                assert inspect(connection).has_table('ai_execution', schema=schema)
                indexes = {index['name'] for index in inspect(connection).get_indexes('ai_execution', schema=schema)}
                assert 'uq_ai_execution_pending_owner' in indexes
                assert connection.execute(text('SELECT count(*) FROM ai_execution')).scalar_one() == 0
            finally:
                transaction.rollback()


@pytest.mark.parametrize('state', ['PREPARED', 'RUNNING', 'EXIT_UNKNOWN'])
@pytest.mark.parametrize('transition', ['refund', 'settle', 'resolve', 'renew', 'relinquish', 'reconcile', 'recovery_hint'])
def test_postgres_ai_execution_blocks_unproven_financial_transitions(registry, state, transition):
    """Exercise real credit helpers, not only the execution admission gate."""
    app, prepare = registry
    user_id, claim, reservation_id, attempt = prepare()
    with app.app_context():
        if state != 'PREPARED':
            assert executions.admit_execution(user_id, claim) is True
        if state == 'EXIT_UNKNOWN':
            executions.record_observed_local_exit(user_id, claim, 'UNKNOWN')
        # A pre-existing publication marker cannot override execution evidence.
        # Use its real format to exercise automatic cross-identity refunds too.
        if transition in ('renew', 'relinquish', 'reconcile', 'recovery_hint'):
            import time
            entry = db.session.get(CreditLedgerEntry, reservation_id)
            entry.description = credit_service._attempt_reconciliation_description(
                attempt, 'd' * 64, int(time.time()) + 60 if transition != 'reconcile' else None)
            db.session.commit()
        before = db.session.get(CreditLedgerEntry, reservation_id).to_dict()
        balance = credit_service.get_balance(user_id)
        if transition == 'refund':
            assert credit_service.refund(reservation_id, user_id, execution_claim=claim) is False
        elif transition == 'settle':
            assert credit_service.settle_quote(reservation_id, user_id, 0.10, 5, 5, execution_claim=claim) is None
        elif transition == 'resolve':
            assert credit_service.resolve_attempt(reservation_id, user_id, attempt, execution_claim=claim) is False
        elif transition == 'renew':
            assert credit_service.renew_attempt_publication_lease(
                reservation_id, user_id, attempt, 'd' * 64, 60, execution_claim=claim) is False
        elif transition == 'relinquish':
            assert credit_service.relinquish_attempt_publication_lease(
                reservation_id, user_id, attempt, 'd' * 64, execution_claim=claim) is False
        elif transition == 'recovery_hint':
            with pytest.raises(credit_service.UnresolvedAIExecution):
                credit_service.get_reconciliation_attempt(user_id, 'ai_insights_report', attempt, execution_claim=claim)
        else:
            blocked = credit_service.reconcile_attempts_before_reuse(
                user_id, 'ai_insights_report', AI_INSIGHTS_ATTEMPT_PREFIX + 'e' * 64)
            assert blocked['error'] == 'ACTION_MANUAL_RECONCILIATION_REQUIRED'
        db.session.remove()
        assert db.session.get(CreditLedgerEntry, reservation_id).to_dict() == before
        assert credit_service.get_balance(user_id) == balance


@pytest.mark.parametrize('attempt_mode', ['new', 'none'])
def test_postgres_ai_unknown_blocks_recharge_and_reuse_after_legacy_refund(registry, attempt_mode):
    app, prepare = registry
    user_id, claim, reservation_id, _ = prepare()
    with app.app_context():
        assert executions.admit_execution(user_id, claim) is True
        executions.record_observed_local_exit(user_id, claim, 'UNKNOWN')
        # Simulate a historical/external ledger mutation, not permission for
        # the production refund helper to discard uncertain execution state.
        db.session.execute(text("UPDATE credit_ledger_entry SET status='REFUNDED', refunded_at=CURRENT_TIMESTAMP WHERE id=:id"), {'id': reservation_id})
        db.session.commit()
        assert credit_service.is_refund_confirmed(reservation_id, user_id, execution_claim=claim) is False
        from src.routes import ai_routes
        assert ai_routes._compensate_settled_attempt(reservation_id, user_id) is ai_routes._SettledCompensationOutcome.UNRESOLVED
        assert ai_routes._refunded_usage_receipt(reservation_id, user_id) is None
        balance = credit_service.get_balance(user_id)
        count = CreditLedgerEntry.query.filter_by(user_id=user_id).count()
        attempt = AI_INSIGHTS_ATTEMPT_PREFIX + sha256(uuid4().bytes).hexdigest()
        allowed, receipt = credit_service.charge(user_id=user_id,
            action_type='ai_insights_report', category=CATEGORY_AI_REASONING,
            actual_cost_eur=0.40, input_tokens=10, output_tokens=10,
            provider='groq', model='synthetic-registry',
            attempt_key=attempt if attempt_mode == 'new' else None)
        assert allowed is False
        assert receipt['error'] == 'ACTION_MANUAL_RECONCILIATION_REQUIRED'
        blocked = credit_service.reconcile_attempts_before_reuse(user_id, 'ai_insights_report', attempt)
        assert blocked['error'] == 'ACTION_MANUAL_RECONCILIATION_REQUIRED'
        assert CreditLedgerEntry.query.filter_by(user_id=user_id).count() == count
        assert credit_service.get_balance(user_id) == balance


def test_postgres_ai_known_exit_preserves_settlement_publication_and_refund(registry):
    app, prepare = registry
    user_id, claim, reservation_id, attempt = prepare()
    with app.app_context():
        assert executions.admit_execution(user_id, claim) is True
        executions.record_observed_local_exit(user_id, claim, 'SUCCEEDED')
        # SDK success is not settlement. Registered raw receipts cannot be
        # silently cleared through legacy no-digest paths.
        assert credit_service.resolve_attempt(reservation_id, user_id, attempt, execution_claim=claim) is False
        assert credit_service.settle_quote(reservation_id, user_id, 0.10, 5, 5, execution_claim=claim) is None
        import time
        receipt = credit_service.settle_quote(reservation_id, user_id, 0.10, 5, 5,
            reconciliation_attempt_key=attempt, reconciliation_result_digest='d' * 64,
            reconciliation_publication_lease_expires_at=int(time.time()) + 60, execution_claim=claim)
        assert receipt is not None
        assert credit_service.renew_attempt_publication_lease(reservation_id, user_id, attempt, 'd' * 64, 60, execution_claim=claim) is True
        assert credit_service.relinquish_attempt_publication_lease(reservation_id, user_id, attempt, 'd' * 64, execution_claim=claim) is True
        assert credit_service.resolve_attempt(reservation_id, user_id, attempt,
            reconciliation_result_digest='d' * 64, execution_claim=claim) is True
        assert executions.unresolved_execution_query(user_id).first() is None
        assert credit_service.refund(reservation_id, user_id, execution_claim=claim) is True
        assert credit_service.is_refund_confirmed(reservation_id, user_id, execution_claim=claim) is True

    other, denied, entry_id, _ = prepare()
    with app.app_context():
        executions.request_execution_stop(other)
        executions.record_observed_local_exit(other, denied, 'NOT_DISPATCHED')
        assert credit_service.refund(entry_id, other, execution_claim=denied) is True
        assert credit_service.is_refund_confirmed(entry_id, other, execution_claim=denied) is True


def test_postgres_ai_registration_serializes_unkeyed_charge_on_real_owner_lock(registry):
    """A committed registry row must be seen after waiting on its owner lock."""
    app, prepare = registry
    user_id, _, reservation_id, attempt = prepare(create_execution=False)
    flushed, release, charging = Event(), Event(), Event()
    pids = {}

    def register():
        with app.app_context():
            session = db.session()

            def hold_registration(session, _context):
                if any(isinstance(row, AIExecution) for row in session.new):
                    pids['owner'] = session.execute(text('SELECT pg_backend_pid()')).scalar_one()
                    flushed.set()
                    hold_concurrency_boundary(release, name='registry-before-commit')

            event.listen(session, 'after_flush', hold_registration)
            try:
                return executions.prepare_execution(user_id, reservation_id, attempt, str(uuid4()))
            finally:
                event.remove(session, 'after_flush', hold_registration)
                db.session.remove()

    def charge_without_key():
        with app.app_context():
            try:
                pids['charge'] = db.session.execute(text('SELECT pg_backend_pid()')).scalar_one()
                charging.set()
                return credit_service.charge(user_id=user_id, action_type='ai_insights_report',
                    category=CATEGORY_AI_REASONING, actual_cost_eur=0.40)
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=2) as workers:
        registration = workers.submit(register)
        try:
            wait_for_concurrency_boundary(flushed, registration, name='registry-flushed-owner-held')
            charge = workers.submit(charge_without_key)
            wait_for_concurrency_boundary(charging, charge, name='registry-concurrent-charge')
            with app.app_context():
                deadline = monotonic() + 10
                while monotonic() < deadline:
                    blockers = db.session.execute(text('SELECT pg_blocking_pids(:pid)'), {'pid': pids['charge']}).scalar_one()
                    if pids['owner'] in blockers:
                        break
                    if charge.done():
                        raise AssertionError('Charge escaped the owner serialization boundary')
                    sleep(0.01)
                else:
                    raise AssertionError('Expected PostgreSQL owner blocker not observed')
        finally:
            release.set()
        claim = registration.result(timeout=20)
        allowed, blocked = charge.result(timeout=20)
    assert allowed is False
    assert blocked['error'] == 'ACTION_MANUAL_RECONCILIATION_REQUIRED'
    with app.app_context():
        assert AIExecution.query.filter_by(id=claim.execution_id, user_id=user_id).count() == 1
        assert CreditLedgerEntry.query.filter_by(user_id=user_id).count() == 1


@pytest.mark.parametrize('transition', ['resolve', 'renew', 'relinquish'])
def test_postgres_ai_completed_execution_cannot_revive_preloaded_refunded_marker(registry, transition):
    app, prepare = registry
    user_id, claim, entry_id, attempt = prepare()
    with app.app_context():
        assert executions.admit_execution(user_id, claim) is True
        executions.record_observed_local_exit(user_id, claim, 'SUCCEEDED')
        import time
        assert credit_service.settle_quote(entry_id, user_id, 0.10, 5, 5,
            reconciliation_attempt_key=attempt, reconciliation_result_digest='d' * 64,
            reconciliation_publication_lease_expires_at=int(time.time()) + 60, execution_claim=claim) is not None
        stale = db.session.get(CreditLedgerEntry, entry_id)
        marker = stale.description
        with app.app_context():
            assert credit_service.refund(entry_id, user_id, execution_claim=claim) is True
        assert stale.status == 'CHARGED'
        if transition == 'resolve':
            result = credit_service.resolve_attempt(entry_id, user_id, attempt, reconciliation_result_digest='d' * 64, execution_claim=claim)
        elif transition == 'renew':
            result = credit_service.renew_attempt_publication_lease(entry_id, user_id, attempt, 'd' * 64, 60, execution_claim=claim)
        else:
            result = credit_service.relinquish_attempt_publication_lease(entry_id, user_id, attempt, 'd' * 64, execution_claim=claim)
        assert result is False
        db.session.remove()
        entry = db.session.get(CreditLedgerEntry, entry_id)
        assert entry.status == 'REFUNDED' and entry.description == marker


@pytest.mark.parametrize('transition', ['refund', 'settle'])
def test_postgres_ai_financial_transition_preserves_other_connection_account_credit(registry, transition):
    app, prepare = registry
    user_id, claim, entry_id, attempt = prepare()
    with app.app_context():
        assert executions.admit_execution(user_id, claim) is True
        executions.record_observed_local_exit(user_id, claim, 'SUCCEEDED')
        stale = CreditAccount.query.filter_by(user_id=user_id).first()
        starting_balance, starting_spend = stale.balance, stale.monthly_spend
        with app.app_context():
            _, created = credit_service.grant_paid_credits(user_id, 5, 0.50,
                'synthetic-test-credit', uuid4().hex)
            assert created is True  # ledger service only; no payment provider called
        assert stale.balance == starting_balance
        if transition == 'refund':
            assert credit_service.refund(entry_id, user_id, execution_claim=claim) is True
            expected_balance, expected_spend = starting_balance + 15, starting_spend - 10
        else:
            import time
            assert credit_service.settle_quote(entry_id, user_id, 0.10, 5, 5,
                reconciliation_attempt_key=attempt, reconciliation_result_digest='d' * 64,
                reconciliation_publication_lease_expires_at=int(time.time()) + 60, execution_claim=claim) is not None
            expected_balance = starting_balance + 5 + Fraction(15, 2)
            expected_spend = starting_spend - Fraction(15, 2)
        db.session.remove()
        account = CreditAccount.query.filter_by(user_id=user_id).first()
        assert account.balance == expected_balance
        assert account.monthly_spend == expected_spend
