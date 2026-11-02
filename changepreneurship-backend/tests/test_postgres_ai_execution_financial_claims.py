"""Real-PG financial claim authorization, not SDK/remote cancellation proof."""
from hashlib import sha256
import inspect
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic, sleep, time
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from src.models.ai_execution import AIExecution
from src.models.assessment import db
from src.models.credits import AI_INSIGHTS_ATTEMPT_PREFIX, CATEGORY_AI_REASONING, CreditAccount, CreditLedgerEntry
from src.services import ai_execution_service as executions, credit_service
from src.routes import ai_routes
from tests.test_postgres_ai_execution_registry import registry
from tests.concurrency_probe import hold_concurrency_boundary, wait_for_concurrency_boundary

OPERATIONS = ['refund', 'settle', 'resolve', 'renew', 'relinquish', 'confirm-refund',
    'recovery-hint', 'auto-reconcile', 'charge-new', 'charge-unkeyed', 'private-refund']

ROUTE_OPERATIONS = ['reserved-refund', 'failed-dispatch-refund', 'settled-compensation',
    'refunded-receipt', 'publication-heartbeat', 'publication-relinquish']


def _route_apply(operation, identity, claim):
    user_id, _, entry_id, attempt = identity
    target = {
        'reserved-refund': ai_routes._refund_reserved_charge,
        'failed-dispatch-refund': ai_routes._refund_after_dispatch_failure,
        'settled-compensation': ai_routes._compensate_settled_attempt,
        'refunded-receipt': ai_routes._refunded_usage_receipt,
        'publication-heartbeat': ai_routes._InsightsPublicationLeaseHeartbeat,
        'publication-relinquish': ai_routes._relinquish_settled_attempt,
    }[operation]
    # Baseline uses the actual old helper, not an unsupported-keyword error.
    # Once the private parameter exists every case supplies it explicitly.
    kwargs = {'execution_claim': claim} if 'execution_claim' in inspect.signature(target).parameters else {}
    if operation == 'publication-heartbeat':
        heartbeat = target(entry_id, user_id, attempt, 'd' * 64, 60, **kwargs)
        assert heartbeat._thread.ident is None
        # Exercise its actual isolated Flask/DB session; no timer thread starts.
        return heartbeat._renew()
    if operation == 'publication-relinquish':
        return target(entry_id, user_id, attempt, 'd' * 64, **kwargs)
    result = target(entry_id, user_id, **kwargs)
    if operation == 'settled-compensation':
        return result is ai_routes._SettledCompensationOutcome.REFUNDED
    return bool(result)


@pytest.mark.parametrize('operation', ROUTE_OPERATIONS)
def test_postgres_route_helpers_preserve_valid_executor_authority(registry, operation):
    fixture = ('confirm-refund' if operation == 'refunded-receipt' else
        'renew' if operation.startswith('publication-') else 'resolve')
    app, identity = _known(registry, fixture)
    with app.app_context():
        assert _route_apply(operation, identity, identity[1]) is True
        db.session.remove()
        entry = db.session.get(CreditLedgerEntry, identity[2])
        assert entry.status == ('CHARGED' if operation.startswith('publication-') else 'REFUNDED')


@pytest.mark.parametrize('operation', ROUTE_OPERATIONS)
@pytest.mark.parametrize('authority', ['missing', 'wrong-token', 'foreign-owner', 'stale-token'])
def test_postgres_route_helpers_cannot_downgrade_missing_or_stale_claim(registry, operation, authority):
    fixture = ('confirm-refund' if operation == 'refunded-receipt' else
        'renew' if operation.startswith('publication-') else 'resolve')
    app, identity = _known(registry, fixture)
    user_id, claim, entry_id, _ = identity
    if authority == 'foreign-owner':
        claim = registry[1]()[1]
    elif authority == 'missing':
        claim = None
    elif authority == 'wrong-token':
        claim = executions.ExecutionClaim(claim.execution_id, 'x' * 43)
    elif authority == 'stale-token':
        with app.app_context():
            db.session.execute(text('UPDATE ai_execution SET executor_claim_hash=:digest WHERE id=:id'),
                {'digest': sha256(b'n' * 43).hexdigest(), 'id': claim.execution_id})
            db.session.commit()
    with app.app_context():
        before = _snapshot(user_id, entry_id)
        assert _route_apply(operation, identity, claim) is False
        db.session.remove()
        db.engine.dispose()
        assert _snapshot(user_id, entry_id) == before


@pytest.mark.parametrize('authority', ['valid', 'wrong-token'])
def test_postgres_failed_dispatch_refund_retains_claim_across_real_aborted_transaction(registry, authority):
    app, identity = _known(registry, 'resolve')
    user_id, claim, entry_id, _ = identity
    if authority == 'wrong-token':
        claim = executions.ExecutionClaim(claim.execution_id, 'x' * 43)
    with app.app_context():
        before = _snapshot(user_id, entry_id)
        with pytest.raises(DBAPIError):
            db.session.execute(text('SELECT 1/0'))
        assert _route_apply('failed-dispatch-refund', identity, claim) is (authority == 'valid')
        db.session.remove()
        db.engine.dispose()
        after = _snapshot(user_id, entry_id)
        if authority == 'wrong-token':
            assert after == before
        else:
            assert after[0]['status'] == 'REFUNDED'
            assert after[1] == before[1] + before[0]['billed_credits']


def _known(registry, operation):
    app, prepare = registry
    identity = prepare()
    user_id, claim, entry_id, attempt = identity
    with app.app_context():
        assert executions.admit_execution(user_id, claim)
        executions.record_observed_local_exit(user_id, claim, 'SUCCEEDED')
        if operation != 'settle':
            # Historical settled-marker fixture. This is not represented as
            # an actual SDK/metering settlement in this authorization test.
            marker = credit_service._attempt_reconciliation_description(attempt,
                'd' * 64, int(time()) + 60 if operation in ('renew', 'relinquish') else None)
            db.session.execute(text('UPDATE credit_ledger_entry SET description=:marker WHERE id=:id'),
                {'marker': marker, 'id': entry_id})
            if operation == 'confirm-refund':
                db.session.execute(text("UPDATE credit_ledger_entry SET status='REFUNDED', "
                    'refunded_at=CURRENT_TIMESTAMP WHERE id=:id'), {'id': entry_id})
            db.session.commit()
    return app, identity


def _snapshot(user_id, entry_id):
    entry = db.session.get(CreditLedgerEntry, entry_id)
    account = CreditAccount.query.filter_by(user_id=user_id).one()
    return entry.to_dict(), account.balance, account.monthly_spend, CreditLedgerEntry.query.filter_by(user_id=user_id).count()


def _apply(operation, identity, *, supplied=False, claim=None):
    user_id, _, entry_id, attempt = identity
    kwargs = {'execution_claim': claim} if supplied else {}
    if operation == 'refund':
        return credit_service.refund(entry_id, user_id, **kwargs)
    if operation == 'settle':
        return credit_service.settle_quote(entry_id, user_id, 0.10, 5, 5,
            reconciliation_attempt_key=attempt, reconciliation_result_digest='d' * 64,
            reconciliation_publication_lease_expires_at=int(time()) + 60, **kwargs)
    if operation == 'resolve':
        return credit_service.resolve_attempt(entry_id, user_id, attempt,
            reconciliation_result_digest='d' * 64, **kwargs)
    if operation == 'renew':
        return credit_service.renew_attempt_publication_lease(entry_id, user_id, attempt, 'd' * 64, 60, **kwargs)
    if operation == 'relinquish':
        return credit_service.relinquish_attempt_publication_lease(entry_id, user_id, attempt, 'd' * 64, **kwargs)
    if operation == 'confirm-refund':
        return credit_service.is_refund_confirmed(entry_id, user_id, **kwargs)
    if operation == 'recovery-hint':
        with pytest.raises(credit_service.UnresolvedAIExecution):
            credit_service.get_reconciliation_attempt(user_id, 'ai_insights_report', attempt, **kwargs)
        return False
    if operation == 'private-refund':
        assert credit_service._lock_available_owner(user_id)
        account = credit_service.get_or_create_account(user_id, for_update=True)
        entry = db.session.get(CreditLedgerEntry, entry_id)
        with pytest.raises(credit_service.UnresolvedAIExecution):
            credit_service._refund_unresolved_attempt_locked(entry, account)
        db.session.rollback()
        return False
    new_key = AI_INSIGHTS_ATTEMPT_PREFIX + sha256(uuid4().bytes).hexdigest()
    if operation == 'auto-reconcile':
        result = credit_service.reconcile_attempts_before_reuse(user_id, 'ai_insights_report', new_key)
        assert result and result['error'] == 'ACTION_MANUAL_RECONCILIATION_REQUIRED'
        return False
    allowed, result = credit_service.charge(user_id=user_id, action_type='ai_insights_report',
        category=CATEGORY_AI_REASONING, actual_cost_eur=0.10,
        attempt_key=new_key if operation == 'charge-new' else None)
    assert not allowed and result['error'] == 'ACTION_MANUAL_RECONCILIATION_REQUIRED'
    return False


@pytest.mark.parametrize('operation', OPERATIONS)
def test_postgres_registered_known_exit_cannot_authorize_claimless_financial_action(registry, operation):
    app, identity = _known(registry, operation)
    user_id, _, entry_id, _ = identity
    with app.app_context():
        before = _snapshot(user_id, entry_id)
        result = _apply(operation, identity)
        assert result is None if operation == 'settle' else result is False
        db.session.remove()
        db.engine.dispose()
        assert _snapshot(user_id, entry_id) == before


@pytest.mark.parametrize('operation', OPERATIONS[:7])
@pytest.mark.parametrize('invalid', ['wrong-token', 'wrong-execution', 'foreign-owner', 'dict', 'stale-token', 'surrogate-token'])
def test_postgres_financial_claim_rejects_wrong_or_stale_authority(registry, operation, invalid):
    app, identity = _known(registry, operation)
    user_id, claim, entry_id, _ = identity
    if invalid == 'foreign-owner':
        _, prepare = registry
        foreign_claim = prepare()[1]
    with app.app_context():
        before = _snapshot(user_id, entry_id)
        bad = claim
        if invalid == 'wrong-token':
            bad = executions.ExecutionClaim(claim.execution_id, 'x' * 43)
        elif invalid == 'wrong-execution':
            bad = executions.ExecutionClaim(str(uuid4()), claim.token)
        elif invalid == 'foreign-owner':
            bad = foreign_claim
        elif invalid == 'dict':
            bad = {'execution_id': claim.execution_id, 'token': claim.token}
        elif invalid == 'surrogate-token':
            bad = executions.ExecutionClaim(claim.execution_id, '\ud800' * 43)
        elif invalid == 'stale-token':
            stale = db.session.get(AIExecution, claim.execution_id)
            old_hash = stale.executor_claim_hash
            with app.app_context():
                # Controlled external rekey, not a production takeover API or
                # selected operator policy. The old ORM object stays stale.
                db.session.execute(text('UPDATE ai_execution SET executor_claim_hash=:digest WHERE id=:id'),
                    {'digest': sha256(b'n' * 43).hexdigest(), 'id': claim.execution_id})
                db.session.commit()
            assert stale.executor_claim_hash == old_hash
        result = _apply(operation, identity, supplied=True, claim=bad)
        assert result is None if operation == 'settle' else result is False
        db.session.remove()
        db.engine.dispose()
        assert _snapshot(user_id, entry_id) == before


@pytest.mark.parametrize('operation', ['refund', 'settle'])
def test_postgres_explicit_claim_does_not_downgrade_to_unregistered_legacy(registry, operation):
    app, prepare = registry
    identity = prepare(create_execution=False)
    user_id, _, entry_id, _ = identity
    with app.app_context():
        before = _snapshot(user_id, entry_id)
        wrong = executions.ExecutionClaim(str(uuid4()), 'x' * 43)
        result = _apply(operation, identity, supplied=True, claim=wrong)
        assert result is None if operation == 'settle' else result is False
        db.session.remove()
        assert _snapshot(user_id, entry_id) == before


@pytest.mark.parametrize('terminal', ['resolved', 'refunded'])
@pytest.mark.parametrize('keyed', [False, True], ids=['unkeyed', 'keyed'])
def test_postgres_fully_reconciled_historical_execution_does_not_block_new_work(registry, terminal, keyed):
    app, identity = _known(registry, 'settle')
    user_id, claim, entry_id, attempt = identity
    with app.app_context():
        if terminal == 'refunded':
            assert credit_service.refund(entry_id, user_id, execution_claim=claim)
            assert credit_service.is_refund_confirmed(entry_id, user_id, execution_claim=claim)
        else:
            assert _apply('settle', identity, supplied=True, claim=claim)
            hint = credit_service.get_reconciliation_attempt(user_id, 'ai_insights_report', attempt, execution_claim=claim)
            assert hint['id'] == entry_id
            assert credit_service.resolve_attempt(entry_id, user_id, attempt,
                reconciliation_result_digest='d' * 64, execution_claim=claim)
        allowed, receipt = credit_service.charge(user_id=user_id,
            action_type='ai_insights_report', category=CATEGORY_AI_REASONING, actual_cost_eur=0.10,
            attempt_key=AI_INSIGHTS_ATTEMPT_PREFIX + sha256(uuid4().bytes).hexdigest() if keyed else None)
        assert allowed and receipt['entry']['id'] != entry_id
        assert AIExecution.query.filter_by(user_id=user_id).count() == 1


@pytest.mark.parametrize('operation', ['settle', 'resolve', 'renew', 'relinquish', 'recovery-hint'])
def test_postgres_valid_claim_cannot_be_used_for_changed_request_marker(registry, operation):
    app, identity = _known(registry, operation)
    user_id, claim, entry_id, _ = identity
    changed = AI_INSIGHTS_ATTEMPT_PREFIX + sha256(uuid4().bytes).hexdigest()
    with app.app_context():
        marker = changed if operation == 'settle' else credit_service._attempt_reconciliation_description(
            changed, 'd' * 64, int(time()) + 60 if operation in ('renew', 'relinquish') else None)
        db.session.execute(text('UPDATE credit_ledger_entry SET description=:marker WHERE id=:id'),
            {'marker': marker, 'id': entry_id})
        db.session.commit()
        before = _snapshot(user_id, entry_id)
        result = _apply(operation, (user_id, claim, entry_id, changed), supplied=True, claim=claim)
        assert result is None if operation == 'settle' else result is False
        db.session.remove()
        assert _snapshot(user_id, entry_id) == before


@pytest.mark.parametrize('operation', ['refund', 'settle'])
def test_postgres_financial_claim_is_rechecked_after_real_owner_lock_wait(registry, operation):
    app, identity = _known(registry, operation)
    user_id, claim, entry_id, _ = identity
    held, release, entering = Event(), Event(), Event()
    pids = {}
    with app.app_context():
        before = _snapshot(user_id, entry_id)

    def rekey_under_owner_lock():
        with app.app_context():
            try:
                pids['holder'] = db.session.execute(text('SELECT pg_backend_pid()')).scalar_one()
                assert credit_service._lock_available_owner(user_id)
                db.session.execute(text('UPDATE ai_execution SET executor_claim_hash=:digest WHERE id=:id'),
                    {'digest': sha256(b'n' * 43).hexdigest(), 'id': claim.execution_id})
                held.set()
                hold_concurrency_boundary(release, name='financial-claim-rekey-before-commit')
                db.session.commit()
            finally:
                db.session.remove()

    def mutate_after_wait():
        with app.app_context():
            try:
                pids['waiting'] = db.session.execute(text('SELECT pg_backend_pid()')).scalar_one()
                # Load the old claim-bearing row before its holder commits.
                old = db.session.get(AIExecution, claim.execution_id)
                assert old.executor_claim_hash == sha256(claim.token.encode()).hexdigest()
                entering.set()
                return _apply(operation, identity, supplied=True, claim=claim)
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=2) as workers:
        holder = workers.submit(rekey_under_owner_lock)
        try:
            wait_for_concurrency_boundary(held, holder, name='financial-claim-owner-held')
            waiting = workers.submit(mutate_after_wait)
            wait_for_concurrency_boundary(entering, waiting, name='financial-claim-mutator-entered')
            with app.app_context():
                deadline = monotonic() + 10
                while monotonic() < deadline:
                    blockers = db.session.execute(text('SELECT pg_blocking_pids(:pid)'), {'pid': pids['waiting']}).scalar_one()
                    if pids['holder'] in blockers:
                        break
                    assert not waiting.done(), 'Mutation bypassed owner serialization'
                    sleep(0.01)
                else:
                    raise AssertionError('Expected PostgreSQL owner lock wait not observed')
        finally:
            release.set()
        holder.result(timeout=20)
        result = waiting.result(timeout=20)
        assert result is None if operation == 'settle' else result is False
    with app.app_context():
        assert _snapshot(user_id, entry_id) == before
