"""Actual PG Core/ORM equivalence, canonical locks and no late-owner adoption."""
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Event
from time import monotonic, sleep
from uuid import uuid4

import pytest
from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError

from src.models.assessment import db, User
from src.models.owner_http_operation import OwnerHTTPOperation
from src.services import owner_http_operation_service as orm
from src.services import owner_http_sealer as core
from src.services.owner_http_operation_identity import OwnerHTTPAuthority, OwnerHTTPBinding
from tests.test_postgres_ai_execution_registry import registry
from tests.test_postgres_owner_http_operation import _prepared


def _snapshot(app, authority):
    with app.app_context():
        db.session.remove()
        return dict(db.session.execute(text('SELECT * FROM owner_http_operation WHERE id=:id'),
            {'id': authority.binding.operation_id}).mappings().one())


def _url(app):
    with app.app_context():
        return db.engine.url.render_as_string(hide_password=False)


@pytest.mark.parametrize('state,bound', [('PREPARED', False), ('RUNNING', True),
    ('UNKNOWN', False), ('UNKNOWN', True), ('EXIT_CONFIRMED', False), ('EXIT_CONFIRMED', True)])
@pytest.mark.parametrize('stopped', [False, True])
@pytest.mark.parametrize('observed_exit', [False, True])
def test_core_and_orm_finalizers_have_same_full_row_transition(registry, state, bound, stopped, observed_exit):
    statuses = []
    for adapter in ('orm', 'core'):
        app, _, authority = _prepared(registry, bound=bound)
        with app.app_context():
            row = db.session.get(OwnerHTTPOperation, authority.binding.operation_id)
            row.local_state = state
            if stopped:
                row.stop_requested_at = datetime(2026, 1, 1)
            if state == 'EXIT_CONFIRMED':
                row.exit_confirmed_at = datetime(2026, 1, 2)
            db.session.commit()
        before = _snapshot(app, authority)
        started = datetime.now(UTC).replace(tzinfo=None)
        if adapter == 'orm':
            with app.app_context():
                status = (orm.confirm_observed_outer_exit if observed_exit else orm.record_outer_unknown)(authority)
        else:
            status = core.ParentSealer(_url(app), authority).seal(observed_exit=observed_exit)
        ended = datetime.now(UTC).replace(tzinfo=None)
        after = _snapshot(app, authority)
        for name in before:
            if name not in ('local_state', 'exit_confirmed_at'):
                assert after[name] == before[name], name
        assert after['local_state'] == (state if state == 'EXIT_CONFIRMED'
            else 'EXIT_CONFIRMED' if observed_exit else 'UNKNOWN')
        if state == 'EXIT_CONFIRMED' or not observed_exit:
            assert after['exit_confirmed_at'] == before['exit_confirmed_at']
        else:
            assert started <= after['exit_confirmed_at'] <= ended
        statuses.append(status)
    assert statuses[0] == statuses[1]


@pytest.mark.parametrize('field', ['operation_id', 'request_incarnation',
    'supervisor_incarnation', 'worker_incarnation', 'token', 'exit_capability', 'child-forgery'])
def test_core_and_orm_reject_wrong_parent_authority_without_mutation(registry, field):
    app, _, authority = _prepared(registry)
    binding = authority.binding
    fields = {name: getattr(binding, name) for name in OwnerHTTPBinding.__slots__}
    capability = authority.exit_capability
    if field == 'exit_capability':
        capability = 'x' * 43
    elif field == 'child-forgery':
        capability = binding.token
    else:
        fields[field] = 'f' * 32 if field == 'request_incarnation' else 'x' * 43 if field == 'token' else str(uuid4())
    wrong = OwnerHTTPAuthority(OwnerHTTPBinding(**fields), capability)
    before = _snapshot(app, authority)
    for adapter in ('orm', 'core'):
        with pytest.raises(orm.OuterOperationUnavailable):
            if adapter == 'orm':
                with app.app_context():
                    orm.confirm_observed_outer_exit(wrong)
            else:
                core.ParentSealer(_url(app), wrong).seal(observed_exit=True)
        assert _snapshot(app, authority) == before


@pytest.mark.parametrize('state', ['RUNNING', 'UNKNOWN', 'EXIT_CONFIRMED'])
@pytest.mark.parametrize('observed_exit', [False, True])
def test_core_and_orm_keep_deleted_owner_write_fence(registry, state, observed_exit):
    for adapter in ('orm', 'core'):
        app, owner, authority = _prepared(registry)
        with app.app_context():
            if state == 'UNKNOWN':
                orm.record_outer_unknown(authority)
            elif state == 'EXIT_CONFIRMED':
                orm.confirm_observed_outer_exit(authority)
            db.session.get(User, owner).password_hash = 'DELETED'
            db.session.commit()
        before = _snapshot(app, authority)
        def finish():
            if adapter == 'core':
                return core.ParentSealer(_url(app), authority).seal(observed_exit=observed_exit)
            with app.app_context():
                return (orm.confirm_observed_outer_exit if observed_exit else orm.record_outer_unknown)(authority)
        if state == 'EXIT_CONFIRMED':
            assert finish()['local_state'] == state
        else:
            with pytest.raises(ValueError, match='deleted accounts cannot receive new data'):
                finish()
        assert _snapshot(app, authority) == before


def test_core_sealer_never_recreates_missing_operation(registry):
    app, _ = registry
    absent = orm.new_operation_authority()
    with pytest.raises(orm.OuterOperationUnavailable):
        core.ParentSealer(_url(app), absent).seal(observed_exit=True)
    with app.app_context():
        assert db.session.get(OwnerHTTPOperation, absent.binding.operation_id) is None


def test_core_sealer_rejects_late_binding_instead_of_inverting_user_lock_order(registry, monkeypatch):
    app, owner, authority = _prepared(registry, bound=False)
    observed, resume = Event(), Event()
    observe = core._observe_owner
    def paused(connection, operation_id):
        result = observe(connection, operation_id)
        assert result is None
        observed.set()
        assert resume.wait(3)
        return result
    monkeypatch.setattr(core, '_observe_owner', paused)
    store = core.ParentSealer(_url(app), authority)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(store.seal, observed_exit=True)
        try:
            assert observed.wait(2)
            with app.app_context():
                assert orm.bind_owner(authority.binding, owner)
        finally:
            resume.set()
        with pytest.raises(orm.OuterOperationUnavailable):
            future.result(timeout=3)
    row = _snapshot(app, authority)
    assert row['user_id'] == owner and row['local_state'] == 'RUNNING' and row['exit_confirmed_at'] is None


def test_core_sealing_first_blocks_late_binding_without_lock_inversion(registry):
    app, owner, authority = _prepared(registry, bound=False)
    store = core.ParentSealer(_url(app), authority)
    held, release = Event(), Event()
    pids = {}
    with app.app_context():
        engine = db.engine
    def pause(connection, _cursor, statement, _parameters, _context, _many):
        if statement.startswith('UPDATE owner_http_operation'):
            driver = connection.connection.driver_connection
            pids['seal'] = driver.info.backend_pid
            held.set()
            until = monotonic() + 3
            while not release.wait(0.01):
                assert monotonic() < until
                # Controlled schedule only. Keep the fixed1s idle timeout;
                # never disable it merely to hold this test boundary open.
                with driver.cursor() as cursor:
                    cursor.execute('SELECT 1')
    def binding(connection, _cursor, statement, _parameters, _context, _many):
        if 'owner_http_operation' in statement and 'FOR UPDATE' in statement:
            pids['bind'] = connection.connection.driver_connection.info.backend_pid
    def bind():
        with app.app_context():
            with pytest.raises(orm.OuterOperationUnavailable):
                orm.bind_owner(authority.binding, owner)
    event.listen(store._engine, 'before_cursor_execute', pause)
    event.listen(engine, 'before_cursor_execute', binding)
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            finishing = pool.submit(store.seal, observed_exit=True)
            try:
                assert held.wait(2)
                binder = pool.submit(bind)
                blocked = False
                until = monotonic() + 2
                while monotonic() < until:
                    if 'bind' in pids:
                        with engine.connect() as observer:
                            blocked = pids['seal'] in observer.execute(text('SELECT pg_blocking_pids(:pid)'),
                                {'pid': pids['bind']}).scalar_one()
                    if blocked:
                        break
                    sleep(0.01)
                assert blocked, 'Binding did not wait on the actual Core sealer transaction'
            finally:
                release.set()
            assert finishing.result(timeout=3)['local_state'] == 'EXIT_CONFIRMED'
            binder.result(timeout=3)
    finally:
        release.set()
        event.remove(store._engine, 'before_cursor_execute', pause)
        event.remove(engine, 'before_cursor_execute', binding)
    row = _snapshot(app, authority)
    assert row['user_id'] is None and row['local_state'] == 'EXIT_CONFIRMED'


def test_core_runtime_settings_and_scalar_decoding_match_existing_engine(registry):
    app, _, authority = _prepared(registry)
    store = core.ParentSealer(_url(app), authority)
    try:
        with store._engine.begin() as connection:
            for setting, expected in (('statement_timeout', '1s'), ('lock_timeout', '500ms'),
                    ('idle_in_transaction_session_timeout', '1s')):
                assert connection.execute(text('SELECT current_setting(:setting)'), {'setting': setting}).scalar_one() == expected
            value = connection.execute(text('SELECT CAST(:stamp AS TIMESTAMP) AS stamp,'
                'CAST(:flag AS BOOLEAN) AS flag,CAST(:owner AS INTEGER) AS owner,CAST(:marker AS TEXT) AS marker'),
                {'stamp': datetime(2026, 1, 1), 'flag': True, 'owner': 123, 'marker': 'synthetic-scalar'}).mappings().one()
            assert dict(value) == {'stamp': datetime(2026, 1, 1), 'flag': True, 'owner': 123, 'marker': 'synthetic-scalar'}
            assert type(value['flag']) is bool and type(value['owner']) is int
    finally:
        store.close()


def test_core_lost_commit_ack_retains_actual_commit_without_retry(registry, monkeypatch):
    app, _, authority = _prepared(registry)
    store = core.ParentSealer(_url(app), authority)
    commit = store._engine.dialect.do_commit
    def lost(connection):
        commit(connection)
        raise OSError('synthetic actual commit acknowledgement lost')
    monkeypatch.setattr(store._engine.dialect, 'do_commit', lost)
    with pytest.raises(OSError):
        store.seal(observed_exit=True)
    assert _snapshot(app, authority)['local_state'] == 'EXIT_CONFIRMED'
    with pytest.raises(orm.OuterOperationUnavailable):
        store.seal(observed_exit=True)


def test_core_connection_loss_before_update_never_fabricates_completion(registry):
    app, _, authority = _prepared(registry)
    store = core.ParentSealer(_url(app), authority)
    with app.app_context():
        observer_engine = db.engine
    def terminate(connection, _cursor, statement, _parameters, _context, _many):
        if statement.startswith('UPDATE owner_http_operation'):
            pid = connection.connection.driver_connection.info.backend_pid
            with observer_engine.begin() as observer:
                assert observer.execute(text('SELECT pg_terminate_backend(:pid)'), {'pid': pid}).scalar_one()
    event.listen(store._engine, 'before_cursor_execute', terminate)
    try:
        with pytest.raises(DBAPIError):
            store.seal(observed_exit=True)
    finally:
        event.remove(store._engine, 'before_cursor_execute', terminate)
    assert _snapshot(app, authority)['local_state'] == 'RUNNING'


@pytest.mark.parametrize('lock', ['advisory', 'user', 'operation'])
def test_core_sealer_actual_lock_wait_is_observed_bounded_and_never_fake_ack(registry, lock):
    app, owner, authority = _prepared(registry)
    store = core.ParentSealer(_url(app), authority)
    with app.app_context():
        engine = db.engine
        with engine.connect() as blocker:
            if lock == 'advisory':
                blocker.execute(text('SELECT pg_advisory_xact_lock(:ns,:owner)'), {'ns': 0x43485052, 'owner': owner})
            elif lock == 'user':
                blocker.execute(text('SELECT id FROM "user" WHERE id=:owner FOR UPDATE'), {'owner': owner})
            else:
                blocker.execute(text('SELECT id FROM owner_http_operation WHERE id=:id FOR UPDATE'), {'id': authority.binding.operation_id})
            pid = blocker.execute(text('SELECT pg_backend_pid()')).scalar_one()
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(store.seal, observed_exit=True)
                blocked = False
                until = monotonic() + 2
                while monotonic() < until and not future.done():
                    with engine.connect() as observer:
                        blocked = observer.execute(text('SELECT EXISTS(SELECT 1 FROM pg_stat_activity '
                            'WHERE application_name=:name AND :pid=ANY(pg_blocking_pids(pid)))'),
                            {'name': 'outer-registry-' + authority.binding.supervisor_incarnation, 'pid': pid}).scalar_one()
                    if blocked:
                        break
                    sleep(0.01)
                assert blocked, 'Actual canonical lock wait was not observed'
                with pytest.raises(DBAPIError):
                    future.result(timeout=2)
                assert not future.running()
            blocker.rollback()
    assert _snapshot(app, authority)['local_state'] == 'RUNNING'
    with pytest.raises(orm.OuterOperationUnavailable):
        store.seal(observed_exit=True)
