"""Real native-owner/PG control; not actual HTTP/auth/SDK route integration."""
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic, sleep
from uuid import uuid4

import pytest
from sqlalchemy import text

from src.models.assessment import User, db
from src.models.owner_http_operation import OwnerHTTPOperation
from src.services import owner_http_operation_service as operations
from src.services import owner_http_registry_runtime as runtime
from src.services.data_privacy_service import DataPrivacyService
from src.services.insights_preparation_runtime import _PrewarmedInsightsProcess
from tests.test_postgres_ai_boundaries import _seed_user
from tests.test_postgres_ai_execution_registry import registry
from tests.test_postgres_owner_http_operation import actual_cache
from tests.test_postgres_insights_http_runtime import redis_server


class _IdleOwner(_PrewarmedInsightsProcess):
    @staticmethod
    def _validate_configuration(configuration):
        assert configuration == {'idle': True}

    def _spawn(self):
        script = Path(__file__).parent / 'fixtures/outer_registry_idle_owner.py'
        return subprocess.Popen([sys.executable, '-I', '-B', '-u', str(script), str(os.getpid())],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env={key: os.environ[key] for key in ('SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP') if key in os.environ},
            close_fds=True, creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)


@contextmanager
def _controller(registry, monkeypatch, *, fault=None, faulty_role='primary'):
    app, _ = registry
    owner_id = _seed_user(app, [])
    owner = _IdleOwner({'idle': True}, startup_deadline=monotonic() + 10)
    control = None
    if fault is not None:
        original = runtime._worker_command
        count = 0

        def command():
            nonlocal count
            count += 1
            value = original()
            if count == (1 if faulty_role == 'sealer' else 2):
                wrapper = Path(__file__).parent / 'fixtures/outer_registry_fault_worker.py'
                return value[:4] + [str(wrapper), value[4], value[5], fault]
            return value

        monkeypatch.setattr(runtime, '_worker_command', command)
    try:
        with app.app_context():
            url = db.engine.url.render_as_string(hide_password=False)
        control = runtime.OwnerHTTPRegistry(owner, url, startup_deadline=monotonic() + 10)
        yield app, owner_id, owner, control
    finally:
        if control is not None:
            assert control.close(deadline=monotonic() + 2) is True
        assert owner.close(deadline=monotonic() + 2) is True


def _row(app, control):
    with app.app_context():
        db.session.remove()
        row = db.session.get(OwnerHTTPOperation, control._authority.binding.operation_id)
        return None if row is None else {
            'state': row.local_state, 'owner': row.user_id, 'exit': row.exit_confirmed_at,
            'stop': row.stop_requested_at}


def test_native_owner_pending_erasure_then_independent_observed_exit(registry, actual_cache, monkeypatch):
    with _controller(registry, monkeypatch) as (app, owner_id, owner, control):
        deletion_operation = str(uuid4())
        binding = control.prepare(deadline=monotonic() + 2)
        assert binding is control.binding
        assert control.bind_owner(owner_id, deadline=monotonic() + 2) is True
        assert owner._process.poll() is None
        with app.app_context():
            pending = DataPrivacyService().delete_account(owner_id, deletion_operation)
            assert pending['is_complete'] is False and pending['local_stop_pending'] is True
        result = control.finish(deadline=monotonic() + 4)
        assert result.status == 'confirmed'
        assert result.local_exit_confirmed is result.cleanup_confirmed is True
        assert result.value['local_state'] == 'EXIT_CONFIRMED'
        assert result.value['remote_cancellation_confirmed'] is False
        assert owner._process.poll() is not None
        assert control.finish(deadline=monotonic() + 4) is result
        with app.app_context():
            assert DataPrivacyService().delete_account(owner_id, deletion_operation)['is_complete'] is True


def test_unbound_record_is_sealed_only_after_original_owner_exit(registry, monkeypatch):
    with _controller(registry, monkeypatch) as (app, _, owner, control):
        with pytest.raises(runtime.OuterRegistryUnavailable):
            control.binding
        control.prepare(deadline=monotonic() + 2)
        assert _row(app, control)['state'] == 'PREPARED'
        assert owner._process.poll() is None
        result = control.finish(deadline=monotonic() + 4)
        assert result.status == 'confirmed'
        assert _row(app, control)['owner'] is None
        assert _row(app, control)['state'] == 'EXIT_CONFIRMED'
        with pytest.raises(runtime.OuterRegistryUnavailable):
            control.binding


@pytest.mark.parametrize('fault', ['prepare-ack', 'bind-ack', 'oversized'])
def test_lost_primary_ack_keeps_real_commit_and_independent_sealer(registry, monkeypatch, fault):
    with _controller(registry, monkeypatch, fault=fault) as (app, owner_id, _, control):
        if fault == 'bind-ack':
            control.prepare(deadline=monotonic() + 2)
            operation = lambda: control.bind_owner(owner_id, deadline=monotonic() + 2)
        else:
            operation = lambda: control.prepare(deadline=monotonic() + 2)
        with pytest.raises(runtime.OuterRegistryUnavailable):
            operation()
        row = _row(app, control)
        assert row['state'] == ('RUNNING' if fault == 'bind-ack' else 'PREPARED')
        assert row['owner'] == (owner_id if fault == 'bind-ack' else None)
        with pytest.raises(runtime.OuterRegistryUnavailable):
            operation()  # no mutation replay, even after known durable effect
        result = control.finish(deadline=monotonic() + 4)
        assert result.status == 'confirmed'
        assert _row(app, control)['state'] == 'EXIT_CONFIRMED'


def test_lost_final_ack_is_not_fabricated_rollback_or_success(registry, monkeypatch):
    with _controller(registry, monkeypatch, fault='exit-ack', faulty_role='sealer') as (app, owner_id, _, control):
        control.prepare(deadline=monotonic() + 2)
        assert control.bind_owner(owner_id, deadline=monotonic() + 2)
        result = control.finish(deadline=monotonic() + 4)
        assert result.status == 'unconfirmed' and result.value is None
        assert result.local_exit_confirmed and result.cleanup_confirmed
        assert _row(app, control)['state'] == 'EXIT_CONFIRMED'  # actual commit survived its ACK
        assert control.finish(deadline=monotonic() + 4) is result


def test_missing_row_is_never_recreated_by_sealer(registry, monkeypatch):
    with _controller(registry, monkeypatch) as (app, _, _, control):
        control.prepare(deadline=monotonic() + 2)
        # Inject missing-record storage fault through legal confirmed-row delete;
        # this is not a native-exit assertion or a trigger bypass.
        with app.app_context():
            operations.confirm_observed_outer_exit(control._authority)
            row = db.session.get(OwnerHTTPOperation, control._authority.binding.operation_id)
            db.session.delete(row)
            db.session.commit()
        result = control.finish(deadline=monotonic() + 4)
        assert result.status == 'unconfirmed' and result.value is None
        assert _row(app, control) is None


def test_no_prepare_never_manufactures_registered_completion(registry, monkeypatch):
    with _controller(registry, monkeypatch) as (app, _, _, control):
        result = control.finish(deadline=monotonic() + 4)
        assert result.status == 'unconfirmed' and result.input_attempted is False
        assert result.local_exit_confirmed and result.cleanup_confirmed
        assert _row(app, control) is None


def test_busy_native_close_stays_unknown_even_after_later_reaping(registry, monkeypatch):
    with _controller(registry, monkeypatch) as (app, owner_id, owner, control):
        control.prepare(deadline=monotonic() + 2)
        assert control.bind_owner(owner_id, deadline=monotonic() + 2)
        assert owner._ownership.acquire(blocking=False)
        try:
            result = control.finish(deadline=monotonic() + 4)
        finally:
            owner._ownership.release()
        assert result.status == 'unconfirmed' and result.local_exit_confirmed is False
        assert _row(app, control)['state'] == 'UNKNOWN'
        assert owner.close(deadline=monotonic() + 2)
        assert control.finish(deadline=monotonic() + 4) is result
        assert _row(app, control)['state'] == 'UNKNOWN'


def test_original_handle_substitution_cannot_authorize_completion_or_kill_replacement(registry, monkeypatch):
    with _controller(registry, monkeypatch) as (app, owner_id, owner, control):
        control.prepare(deadline=monotonic() + 2)
        assert control.bind_owner(owner_id, deadline=monotonic() + 2)
        original = owner._process
        replacement = subprocess.Popen([sys.executable, '-I', '-B', '-c', 'import time; time.sleep(30)'],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)
        owner._process = replacement
        try:
            result = control.finish(deadline=monotonic() + 4)
            assert result.status == 'unconfirmed' and result.local_exit_confirmed is False
            assert replacement.poll() is None
            assert original.poll() is not None
            assert _row(app, control)['state'] == 'UNKNOWN'
        finally:
            owner._process = original
            replacement.kill()
            replacement.wait(timeout=2)
        assert control.finish(deadline=monotonic() + 4) is result


def test_false_cleanup_signal_remains_unknown_despite_terminal_handle(registry, monkeypatch):
    with _controller(registry, monkeypatch) as (app, owner_id, owner, control):
        control.prepare(deadline=monotonic() + 2)
        assert control.bind_owner(owner_id, deadline=monotonic() + 2)
        original = owner.close

        def false_cleanup(*, deadline):
            assert original(deadline=deadline)
            return False

        with monkeypatch.context() as patch:
            patch.setattr(owner, 'close', false_cleanup)
            result = control.finish(deadline=monotonic() + 4)
        assert owner._process.poll() is not None
        assert result.status == 'unconfirmed' and result.cleanup_confirmed is False
        assert _row(app, control)['state'] == 'UNKNOWN'


@pytest.mark.parametrize('role,operation', [('primary', 'exit'), ('sealer', 'prepare'), ('sealer', 'bind')])
def test_roles_cannot_cross_prepare_binding_and_exit_capabilities(registry, monkeypatch, role, operation):
    with _controller(registry, monkeypatch) as (_, _, _, control):
        control.prepare(deadline=monotonic() + 2)
        channel = control._primary if role == 'primary' else control._sealer
        with pytest.raises(runtime.OuterRegistryUnavailable):
            channel.rpc(operation, monotonic() + 2)
        assert control.finish(deadline=monotonic() + 4).status == 'confirmed'


def test_admitted_control_never_cold_spawns_processes(registry, monkeypatch):
    with _controller(registry, monkeypatch) as (_, owner_id, _, control):
        def denied(*_args, **_kwargs):
            raise AssertionError('Cold process creation inside operation')
        monkeypatch.setattr(subprocess, 'Popen', denied)
        control.prepare(deadline=monotonic() + 2)
        assert control.bind_owner(owner_id, deadline=monotonic() + 2)
        assert control.finish(deadline=monotonic() + 4).status == 'confirmed'


@pytest.mark.parametrize('stage', ['prepare', 'bind'])
def test_stopped_original_owner_cannot_prepare_or_bind_new_work(registry, monkeypatch, stage):
    with _controller(registry, monkeypatch) as (app, owner_id, owner, control):
        if stage == 'bind':
            control.prepare(deadline=monotonic() + 2)
        assert owner.close(deadline=monotonic() + 2)
        with pytest.raises(runtime.OuterRegistryUnavailable):
            if stage == 'prepare':
                control.prepare(deadline=monotonic() + 2)
            else:
                control.bind_owner(owner_id, deadline=monotonic() + 2)
        row = _row(app, control)
        assert row is None if stage == 'prepare' else row['owner'] is None
        result = control.finish(deadline=monotonic() + 4)
        assert result.status == ('unconfirmed' if stage == 'prepare' else 'confirmed')


def test_real_blocked_owner_sql_is_bounded_and_does_not_fake_binding(registry, monkeypatch):
    with _controller(registry, monkeypatch) as (app, owner_id, _, control):
        control.prepare(deadline=monotonic() + 2)
        executor = ThreadPoolExecutor(max_workers=1)
        future = None
        with app.app_context():
            db.session.query(User.id).filter_by(id=owner_id).with_for_update().one()
            blocker = db.session.execute(text('SELECT pg_backend_pid()')).scalar_one()
            start = monotonic()
            try:
                future = executor.submit(control.bind_owner, owner_id, deadline=monotonic() + 2)
                blocked = False
                until = monotonic() + 1
                while monotonic() < until and not future.done():
                    blocked = db.session.execute(text('SELECT EXISTS (SELECT 1 FROM pg_stat_activity '
                        'WHERE :blocker = ANY(pg_blocking_pids(pid)))'), {'blocker': blocker}).scalar_one()
                    if blocked:
                        break
                    sleep(0.01)
                assert blocked, 'Actual owner-lock wait was not observed'
                with pytest.raises(runtime.OuterRegistryUnavailable):
                    future.result(timeout=3)
            finally:
                db.session.rollback()  # release before joining on any failure
                executor.shutdown(wait=True)
        assert monotonic() - start < 2
        assert _row(app, control)['owner'] is None
        assert control.finish(deadline=monotonic() + 4).status == 'confirmed'


@pytest.mark.parametrize('role,operation', [('primary', 'exit'), ('sealer', 'prepare')])
def test_real_worker_rejects_wrong_role_even_without_client_validation(registry, monkeypatch, role, operation):
    with _controller(registry, monkeypatch) as (app, _, _, control):
        if role == 'primary':
            control.prepare(deadline=monotonic() + 2)
        channel = control._primary if role == 'primary' else control._sealer
        channel._send(channel._encode({'op': operation, 'seq': channel._seq + 1}), monotonic() + 2)
        with pytest.raises(runtime.PreparationUnavailable):
            channel._receive(monotonic() + 2)
        assert channel._process.wait(timeout=2) == 2
        row = _row(app, control)
        assert row is None if role == 'sealer' else row['state'] == 'PREPARED'
        result = control.finish(deadline=monotonic() + 4)
        assert result.status == ('unconfirmed' if role == 'sealer' else 'confirmed')
