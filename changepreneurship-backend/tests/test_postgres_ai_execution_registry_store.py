"""Actual PG ORM/Core decisions, full-row invariants, canonical races and faults."""
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
from threading import Event
from time import monotonic, sleep
from uuid import UUID, uuid4

import pytest
from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError

from src.models.assessment import User, db
from src.models.ai_execution import AIExecution
from src.models.data_consent_log import DataConsentLog, record_consent
from src.services import ai_execution_policy as policy, ai_execution_service as orm
from src.services.ai_execution_registry_store import ExecutionRegistryStore
from src.services import owner_http_operation_service as outer
from src.services.owner_http_operation_identity import OwnerHTTPBinding
from tests.test_postgres_ai_execution_registry import registry


def _url(app):
    with app.app_context():
        return db.engine.url.render_as_string(hide_password=False)


def _rows(app, owner):
    with app.app_context():
        db.session.remove()
        return [dict(row) for row in db.session.execute(text('SELECT * FROM ai_execution '
            'WHERE user_id=:owner ORDER BY id'), {'owner': owner}).mappings()]


def _reservation(app, reservation):
    with app.app_context():
        return dict(db.session.execute(text('SELECT * FROM credit_ledger_entry WHERE id=:id'),
            {'id': reservation}).mappings().one())


def _call(app, adapter, name, *args, **kwargs):
    with app.app_context():
        return getattr(adapter, name)(*args, **kwargs)


def _prepare(registry, adapter_name, *, bound=False):
    app, prepare = registry
    owner, _, reservation, attempt = prepare(create_execution=False)
    binding = None
    if bound:
        authority = outer.new_operation_authority()
        with app.app_context():
            outer.prepare_operation(authority)
            assert outer.bind_owner(authority.binding, owner)
        binding = authority.binding
    incarnation = str(uuid4())
    adapter = orm if adapter_name == 'orm' else ExecutionRegistryStore(_url(app), incarnation)
    started = datetime.now(UTC).replace(tzinfo=None)
    claim = _call(app, adapter, 'prepare_execution', owner, reservation, attempt, incarnation, outer_binding=binding)
    ended = datetime.now(UTC).replace(tzinfo=None)
    row, = _rows(app, owner)
    assert set(row) == set(policy.EXECUTION_FIELDS)
    assert row['id'] == claim.execution_id and str(UUID(row['id'])) == row['id']
    assert row['user_id'] == owner and row['reservation_id'] == reservation
    assert row['outer_operation_id'] == (None if binding is None else binding.operation_id)
    assert row['executor_incarnation'] == incarnation
    assert row['executor_claim_hash'] == sha256(claim.token.encode()).hexdigest()
    assert row['request_fingerprint'] == sha256(attempt.encode()).hexdigest()
    assert started <= row['created_at'] <= ended
    assert (row['admission_state'], row['local_state'], row['provider_outcome']) == ('PREPARED', 'NOT_STARTED', 'NOT_DISPATCHED')
    assert all(row[name] is None for name in ('admitted_at', 'stop_requested_at', 'local_exit_confirmed_at'))
    return app, owner, reservation, adapter, claim, binding, row


@pytest.mark.parametrize('bound', [False, True])
@pytest.mark.parametrize('scenario', ['success', 'unknown', 'preinput-exit', 'revoked',
    'refunded', 'wrong-category', 'wrong-action', 'changed-attempt', 'invalid-exit'])
def test_core_and_orm_full_row_flows_and_credit_nonmutation_match(registry, bound, scenario):
    signatures = []
    for name in ('orm', 'core'):
        app, owner, reservation, adapter, claim, binding, initial = _prepare(registry, name, bound=bound)
        try:
            if scenario == 'revoked':
                with app.app_context():
                    record_consent(owner, 'AI_PROCESSING', False)
                    db.session.commit()
                    record_consent(owner, 'AI_PROCESSING', True)
                    db.session.commit()
            elif scenario in ('refunded', 'wrong-category', 'wrong-action', 'changed-attempt'):
                assignment, values = {
                    'refunded': ("status='REFUNDED',refunded_at=CURRENT_TIMESTAMP", {}),
                    'wrong-category': ('category=:value', {'value': 'OUTREACH'}),
                    'wrong-action': ('action_type=:value', {'value': 'other_action'}),
                    'changed-attempt': ('description=:value', {'value': policy.AI_INSIGHTS_ATTEMPT_PREFIX + 'b' * 64}),
                }[scenario]
                with app.app_context():
                    db.session.execute(text('UPDATE credit_ledger_entry SET ' + assignment + ' WHERE id=:id'),
                        {'id': reservation, **values})
                    db.session.commit()
            credit_before = _reservation(app, reservation)
            if scenario == 'invalid-exit':
                before = _rows(app, owner)
                with pytest.raises(ValueError, match='Disposition conflicts with admission'):
                    _call(app, adapter, 'record_observed_local_exit', owner, claim, 'SUCCEEDED', input_attempted=True)
                assert _rows(app, owner) == before
                assert _reservation(app, reservation) == credit_before
                signatures.append('invalid-exit-denied')
                continue
            admitted = False if scenario == 'preinput-exit' else _call(app, adapter, 'admit_execution', owner, claim, outer_binding=binding)
            assert admitted is (scenario in ('success', 'unknown'))
            before_poll = _rows(app, owner)
            stopped = _call(app, adapter, 'execution_stop_requested', owner, claim)
            assert stopped is (scenario not in ('success', 'unknown', 'preinput-exit'))
            assert _rows(app, owner) == before_poll
            if scenario == 'unknown':
                status = _call(app, adapter, 'record_execution_unknown', owner, claim)
                assert status['local_state'] == 'UNKNOWN' and status['execution_unresolved']
                assert status['provider_reconciliation_pending']
                assert _call(app, adapter, 'execution_stop_requested', owner, claim) is False
            outcome = 'SUCCEEDED' if scenario == 'success' else 'UNKNOWN' if scenario == 'unknown' else 'NOT_DISPATCHED'
            start_exit = datetime.now(UTC).replace(tzinfo=None)
            status = _call(app, adapter, 'record_observed_local_exit', owner, claim, outcome, input_attempted=admitted)
            end_exit = datetime.now(UTC).replace(tzinfo=None)
            final, = _rows(app, owner)
            for field in initial:
                if field not in ('admission_state', 'local_state', 'provider_outcome', 'admitted_at', 'stop_requested_at', 'local_exit_confirmed_at'):
                    assert final[field] == initial[field], field
            assert start_exit <= final['local_exit_confirmed_at'] <= end_exit
            assert (final['admitted_at'] is not None) is admitted
            assert (final['stop_requested_at'] is not None) is stopped
            assert status['local_state'] == 'EXIT_CONFIRMED' and not status['execution_unresolved']
            assert status['remote_cancellation_confirmed'] is False
            assert status['provider_reconciliation_pending'] is (scenario == 'unknown')
            assert _call(app, adapter, 'record_execution_unknown', owner, claim) == status
            assert _call(app, adapter, 'record_observed_local_exit', owner, claim, 'UNKNOWN', input_attempted=True) == status
            assert _call(app, adapter, 'admit_execution', owner, claim, outer_binding=binding) is False
            assert _call(app, adapter, 'execution_stop_requested', owner, claim) is True
            assert _rows(app, owner) == [final]
            assert _reservation(app, reservation) == credit_before
            signatures.append(status)
        finally:
            if name == 'core': adapter.close()
    assert signatures[0] == signatures[1]


@pytest.mark.parametrize('category', ['AI_PROCESSING', 'SENSITIVE_DATA'])
@pytest.mark.parametrize('latest', [False, True])
def test_core_and_orm_latest_consent_is_maximum_id_per_category_not_timestamp(registry, category, latest):
    app, prepare = registry
    for name in ('orm', 'core'):
        owner, _, reservation, attempt = prepare(create_execution=False)
        with app.app_context():
            for granted, stamp in ((not latest, datetime(2099, 1, 1)), (latest, datetime(2000, 1, 1))):
                db.session.add(DataConsentLog(user_id=owner, data_category=category,
                    consent_given=granted, consented_at=stamp))
                db.session.commit()
            # A later unrelated category must not replace the chosen category.
            db.session.add(DataConsentLog(user_id=owner, data_category='BENCHMARK_SHARING', consent_given=True))
            db.session.commit()
        incarnation = str(uuid4())
        adapter = orm if name == 'orm' else ExecutionRegistryStore(_url(app), incarnation)
        try:
            if latest:
                assert _call(app, adapter, 'prepare_execution', owner, reservation, attempt, incarnation)
                assert len(_rows(app, owner)) == 1
            else:
                with pytest.raises(policy.ExecutionUnavailable):
                    _call(app, adapter, 'prepare_execution', owner, reservation, attempt, incarnation)
                assert _rows(app, owner) == []
        finally:
            if name == 'core': adapter.close()


@pytest.mark.parametrize('method', ['admit_execution', 'execution_stop_requested', 'record_execution_unknown', 'record_observed_local_exit'])
@pytest.mark.parametrize('kind', ['wrong-token', 'wrong-id', 'wrong-owner', 'unicode-token', 'tombstone'])
def test_core_and_orm_reject_claim_owner_and_tombstone_without_mutation(registry, method, kind):
    app, owner, _, _, claim, _, _ = _prepare(registry, 'orm')
    if kind == 'tombstone':
        with app.app_context():
            db.session.get(User, owner).password_hash = 'DELETED'
            db.session.commit()
    supplied = policy.ExecutionClaim(str(uuid4()) if kind == 'wrong-id' else claim.execution_id,
        'x' * 43 if kind == 'wrong-token' else '\ud800' * 43 if kind == 'unicode-token' else claim.token)
    other = registry[1](create_execution=False)[0] if kind == 'wrong-owner' else owner
    before = _rows(app, owner)
    for name in ('orm', 'core'):
        adapter = orm if name == 'orm' else ExecutionRegistryStore(_url(app), str(uuid4()))
        try:
            expected = UnicodeEncodeError if kind == 'unicode-token' else policy.ExecutionUnavailable
            with pytest.raises(expected):
                _call(app, adapter, method, other, supplied,
                    *(['UNKNOWN'] if method == 'record_observed_local_exit' else []))
            assert _rows(app, owner) == before
        finally:
            if name == 'core': adapter.close()


@pytest.mark.parametrize('field', ['operation_id', 'request_incarnation', 'supervisor_incarnation', 'worker_incarnation', 'token', 'absent'])
def test_core_and_orm_prepare_never_bypass_unresolved_outer_or_wrong_binding(registry, field):
    app, prepare = registry
    for name in ('orm', 'core'):
        owner, _, reservation, attempt = prepare(create_execution=False)
        authority = outer.new_operation_authority()
        with app.app_context():
            outer.prepare_operation(authority)
            assert outer.bind_owner(authority.binding, owner)
        values = {key: getattr(authority.binding, key) for key in OwnerHTTPBinding.__slots__}
        if field != 'absent':
            values[field] = 'f' * 32 if field == 'request_incarnation' else 'x' * 43 if field == 'token' else str(uuid4())
        binding = None if field == 'absent' else OwnerHTTPBinding(**values)
        incarnation = str(uuid4())
        adapter = orm if name == 'orm' else ExecutionRegistryStore(_url(app), incarnation)
        try:
            with pytest.raises(outer.OuterOperationUnavailable):
                _call(app, adapter, 'prepare_execution', owner, reservation, attempt, incarnation, outer_binding=binding)
            assert _rows(app, owner) == []
        finally:
            if name == 'core': adapter.close()


@pytest.mark.parametrize('admitted', [False, True])
@pytest.mark.parametrize('state', ['stop', 'unknown', 'exited'])
def test_outer_only_state_change_denies_admission_or_requests_stop(registry, admitted, state):
    for name in ('orm', 'core'):
        app, owner, _, adapter, claim, binding, _ = _prepare(registry, name, bound=True)
        try:
            if admitted:
                assert _call(app, adapter, 'admit_execution', owner, claim, outer_binding=binding)
            assignment = {
                'stop': 'stop_requested_at=CURRENT_TIMESTAMP',
                'unknown': "local_state='UNKNOWN'",
                'exited': "local_state='EXIT_CONFIRMED',exit_confirmed_at=CURRENT_TIMESTAMP",
            }[state]
            before, = _rows(app, owner)
            with app.app_context():
                db.session.execute(text('UPDATE owner_http_operation SET ' + assignment + ' WHERE id=:id'),
                    {'id': binding.operation_id})
                db.session.commit()
            # No consent or inner-execution stop mutation can mask this branch.
            assert _rows(app, owner) == [before]
            assert before['stop_requested_at'] is None
            if admitted:
                assert _call(app, adapter, 'execution_stop_requested', owner, claim) is True
                assert _rows(app, owner) == [before]
            else:
                assert _call(app, adapter, 'admit_execution', owner, claim, outer_binding=binding) is False
                after, = _rows(app, owner)
                assert after['admission_state'] == 'DENIED' and after['stop_requested_at'] is not None
                assert after['local_state'] == 'NOT_STARTED' and after['admitted_at'] is None
        finally:
            if name == 'core': adapter.close()


@pytest.mark.parametrize('field', ['operation_id', 'request_incarnation', 'supervisor_incarnation', 'worker_incarnation', 'token', 'absent'])
def test_admission_rejects_wrong_binding_after_valid_bound_preparation(registry, field):
    for name in ('orm', 'core'):
        app, owner, _, adapter, claim, binding, _ = _prepare(registry, name, bound=True)
        values = {key: getattr(binding, key) for key in OwnerHTTPBinding.__slots__}
        if field != 'absent':
            values[field] = 'f' * 32 if field == 'request_incarnation' else 'x' * 43 if field == 'token' else str(uuid4())
        invalid = None if field == 'absent' else OwnerHTTPBinding(**values)
        try:
            assert _call(app, adapter, 'admit_execution', owner, claim, outer_binding=invalid) is False
            row, = _rows(app, owner)
            assert row['admission_state'] == 'DENIED' and row['stop_requested_at'] is not None
            assert row['local_state'] == 'NOT_STARTED' and row['admitted_at'] is None
        finally:
            if name == 'core': adapter.close()


def test_tombstoned_owner_cannot_prepare_a_new_execution(registry):
    app, prepare = registry
    for name in ('orm', 'core'):
        owner, _, reservation, attempt = prepare(create_execution=False)
        with app.app_context():
            db.session.get(User, owner).password_hash = 'DELETED'
            db.session.commit()
        incarnation = str(uuid4())
        adapter = orm if name == 'orm' else ExecutionRegistryStore(_url(app), incarnation)
        try:
            with pytest.raises(policy.ExecutionUnavailable):
                _call(app, adapter, 'prepare_execution', owner, reservation, attempt, incarnation)
            assert _rows(app, owner) == []
        finally:
            if name == 'core': adapter.close()


@pytest.mark.parametrize('outcome,refund', [(None, False), ('UNKNOWN', True), ('SUCCEEDED', False)])
def test_core_and_orm_keep_unresolved_execution_and_financial_fences(registry, outcome, refund):
    app, owner, reservation, _, claim, _, _ = _prepare(registry, 'orm')
    with app.app_context():
        if outcome is not None:
            assert orm.admit_execution(owner, claim)
            orm.record_observed_local_exit(owner, claim, outcome, input_attempted=True)
        if refund:
            db.session.execute(text("UPDATE credit_ledger_entry SET status='REFUNDED',refunded_at=CURRENT_TIMESTAMP WHERE id=:id"), {'id': reservation})
            db.session.commit()
    before = _rows(app, owner)
    for name in ('orm', 'core'):
        incarnation = str(uuid4())
        adapter = orm if name == 'orm' else ExecutionRegistryStore(_url(app), incarnation)
        try:
            with pytest.raises(policy.ActiveExecutionExists):
                _call(app, adapter, 'prepare_execution', owner, reservation,
                    policy.AI_INSIGHTS_ATTEMPT_PREFIX + 'c' * 64, incarnation)
            assert _rows(app, owner) == before
        finally:
            if name == 'core': adapter.close()


@pytest.mark.parametrize('operation', ['prepare', 'admit', 'poll', 'unknown', 'exit'])
def test_actual_commit_then_lost_ack_never_returns_or_replays_a_command(registry, monkeypatch, operation):
    app, prepare = registry
    owner, _, reservation, attempt = prepare(create_execution=False)
    incarnation = str(uuid4())
    store = ExecutionRegistryStore(_url(app), incarnation)
    claim = None
    if operation != 'prepare':
        claim = store.prepare_execution(owner, reservation, attempt, incarnation)
        if operation != 'admit': assert store.admit_execution(owner, claim)
    commit = store._engine.dialect.do_commit
    def lost(connection):
        commit(connection)
        raise OSError('synthetic actual commit acknowledgement lost')
    monkeypatch.setattr(store._engine.dialect, 'do_commit', lost)
    with pytest.raises(OSError):
        if operation == 'prepare': store.prepare_execution(owner, reservation, attempt, incarnation)
        elif operation == 'admit': store.admit_execution(owner, claim)
        elif operation == 'poll': store.execution_stop_requested(owner, claim)
        elif operation == 'unknown': store.record_execution_unknown(owner, claim)
        else: store.record_observed_local_exit(owner, claim, 'UNKNOWN', input_attempted=True)
    assert store._failed and store._closed
    row, = _rows(app, owner)
    assert row['local_state'] == {'prepare': 'NOT_STARTED', 'admit': 'RUNNING', 'poll': 'RUNNING', 'unknown': 'UNKNOWN', 'exit': 'EXIT_CONFIRMED'}[operation]
    with pytest.raises(policy.ExecutionUnavailable):
        store.prepare_execution(owner, reservation, attempt, incarnation)
    assert _rows(app, owner) == [row]


def test_actual_backend_termination_before_update_cannot_fabricate_admission(registry):
    app, owner, _, store, claim, _, before = _prepare(registry, 'core')
    with app.app_context(): engine = db.engine
    def terminate(connection, _cursor, statement, _params, _context, _many):
        if statement.startswith('UPDATE ai_execution'):
            with engine.begin() as observer:
                assert observer.execute(text('SELECT pg_terminate_backend(:pid)'),
                    {'pid': connection.connection.driver_connection.info.backend_pid}).scalar_one()
    event.listen(store._engine, 'before_cursor_execute', terminate)
    try:
        with pytest.raises(DBAPIError): store.admit_execution(owner, claim)
    finally:
        event.remove(store._engine, 'before_cursor_execute', terminate)
        store.close()
    assert _rows(app, owner) == [before]
    assert store._failed


@pytest.mark.parametrize('lock', ['advisory', 'user', 'execution', 'reservation'])
def test_actual_lock_wait_is_observed_and_keeps_original_fixed_timeout(registry, lock):
    app, owner, reservation, store, claim, _, before = _prepare(registry, 'core')
    with app.app_context(): engine = db.engine
    with engine.connect() as blocker:
        statements = {
            'advisory': ('SELECT pg_advisory_xact_lock(:ns,:owner)', {'ns': 0x43485052, 'owner': owner}),
            'user': ('SELECT id FROM "user" WHERE id=:owner FOR UPDATE', {'owner': owner}),
            'execution': ('SELECT id FROM ai_execution WHERE id=:id FOR UPDATE', {'id': claim.execution_id}),
            'reservation': ('SELECT id FROM credit_ledger_entry WHERE id=:id FOR UPDATE', {'id': reservation}),
        }
        sql, params = statements[lock]
        blocker.execute(text(sql), params)
        blocker_pid = blocker.execute(text('SELECT pg_backend_pid()')).scalar_one()
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(store.admit_execution, owner, claim)
            blocked, until = False, monotonic() + 2
            while monotonic() < until and not future.done():
                with engine.connect() as observer:
                    blocked = observer.execute(text('SELECT EXISTS(SELECT 1 FROM pg_stat_activity '
                        'WHERE application_name=:name AND :pid=ANY(pg_blocking_pids(pid)))'),
                        {'name': 'cp_ai_registry_' + before['executor_incarnation'], 'pid': blocker_pid}).scalar_one()
                if blocked: break
                sleep(0.01)
            assert blocked, 'Actual canonical lock wait was not observed'
            with pytest.raises(DBAPIError): future.result(timeout=2)
        blocker.rollback()
    assert _rows(app, owner) == [before]
    assert store._failed and store._closed


def test_core_and_orm_competing_preparations_have_one_immutable_winner(registry):
    app, prepare = registry
    owner, _, reservation, attempt = prepare(create_execution=False)
    incarnation = str(uuid4())
    store = ExecutionRegistryStore(_url(app), incarnation)
    start = Event()
    def prepare_one(name):
        assert start.wait(2)
        try:
            return _call(app, orm if name == 'orm' else store, 'prepare_execution',
                owner, reservation, attempt, str(uuid4()) if name == 'orm' else incarnation)
        except policy.ActiveExecutionExists:
            return 'existing'
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            one, two = pool.submit(prepare_one, 'orm'), pool.submit(prepare_one, 'core')
            start.set()
            results = [one.result(timeout=3), two.result(timeout=3)]
        assert sum(isinstance(result, policy.ExecutionClaim) for result in results) == 1
        assert results.count('existing') == 1 and len(_rows(app, owner)) == 1
    finally:
        store.close()


def test_core_admission_holds_real_owner_fence_until_commit_then_revocation_stops(registry):
    app, owner, _, store, claim, _, _ = _prepare(registry, 'core')
    with app.app_context(): engine = db.engine
    held, release = Event(), Event()
    pids = {}
    def pause(connection, _cursor, statement, _params, _context, _many):
        if statement.startswith('SELECT * FROM ai_execution'):
            driver = connection.connection.driver_connection
            pids['admit'] = driver.info.backend_pid
            held.set()
            until = monotonic() + 3
            while not release.wait(0.01):
                assert monotonic() < until
                # Keep the fixed idle timeout; no timeout is raised/disabled.
                with driver.cursor() as cursor: cursor.execute('SELECT 1')
    def revoke():
        with app.app_context():
            pids['revoke'] = db.session.execute(text('SELECT pg_backend_pid()')).scalar_one()
            record_consent(owner, 'AI_PROCESSING', False)
            db.session.commit()
    event.listen(store._engine, 'before_cursor_execute', pause)
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            admission = pool.submit(store.admit_execution, owner, claim)
            try:
                assert held.wait(2)
                revocation = pool.submit(revoke)
                blocked, until = False, monotonic() + 2
                while monotonic() < until:
                    if 'revoke' in pids:
                        with engine.connect() as observer:
                            blocked = pids['admit'] in observer.execute(text('SELECT pg_blocking_pids(:pid)'), {'pid': pids['revoke']}).scalar_one()
                    if blocked: break
                    sleep(0.01)
                assert blocked, 'Revoker did not wait on the actual SDK owner transaction'
            finally:
                release.set()
            assert admission.result(timeout=3) is True
            revocation.result(timeout=3)
    finally:
        release.set()
        event.remove(store._engine, 'before_cursor_execute', pause)
    try:
        assert store.execution_stop_requested(owner, claim) is True
        row, = _rows(app, owner)
        assert row['admission_state'] == 'ADMITTED' and row['local_state'] == 'RUNNING'
        assert row['stop_requested_at'] is not None and row['local_exit_confirmed_at'] is None
    finally:
        store.close()
