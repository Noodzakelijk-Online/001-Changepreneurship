"""Actual prewarmed PG registry; no cold fallback after uncertain preparation."""
import os
import sys
from time import monotonic

import pytest
from sqlalchemy import text

from src.models.ai_execution import AIExecution
from src.models.assessment import db
from src.models.credits import CreditLedgerEntry
from src.models.owner_http_operation import OwnerHTTPOperation
from src.services import ai_execution_controller as controller
from src.services import ai_execution_registry_channel as registry_channel
from src.services import ai_native_runtime as native, credit_service
from src.services import owner_http_operation_service as outer
from tests.test_postgres_ai_execution_controller import LOOPBACK
from tests.test_postgres_ai_execution_registry import registry


@pytest.mark.parametrize('fault', ['prepare-ack-loss', 'owner-lock-stall'])
def test_prewarmed_registry_fault_never_sends_input_or_invents_disposition(registry, monkeypatch, fault):
    app, prepare = registry
    owner, _, reservation, attempt = prepare(create_execution=False)
    authority = outer.new_operation_authority()
    with app.app_context():
        assert outer.prepare_operation(authority)
        assert outer.bind_owner(authority.binding, owner)
    processes, acknowledgements = [], []
    spawn_native, spawn_registry = native._spawn_worker, registry_channel._spawn_registry

    def capture(spawn):
        def start():
            process = spawn()
            processes.append(process)
            return process
        return start

    monkeypatch.setattr(native, '_spawn_worker', capture(spawn_native))
    monkeypatch.setattr(registry_channel, '_spawn_registry', capture(spawn_registry))
    channel = registry_channel.RegistryChannel.warm(app.config['SQLALCHEMY_DATABASE_URI'],
        startup_deadline=monotonic() + 5)
    assert channel.is_warm(app.config['SQLALCHEMY_DATABASE_URI'])
    if fault == 'prepare-ack-loss':
        receive = registry_channel.RegistryChannel._receive

        def lose_prepared(channel, deadline):
            reply = receive(channel, deadline)
            if reply.get('kind') == 'prepared':
                acknowledgements.append(True)  # actual COMMIT/reply, not fake SQL
                raise registry_channel.RegistryUnavailable('Synthetic prepare ACK lost')
            return reply

        monkeypatch.setattr(registry_channel.RegistryChannel, '_receive', lose_prepared)
    with LOOPBACK.loopback() as (port, _, posts):
        monkeypatch.setattr(native, '_worker_command', lambda: [sys.executable,
            '-I', '-B', '-u', str(LOOPBACK.WRAPPER), str(LOOPBACK.WORKER),
            str(os.getpid()), str(port), 'success', 'unused-synthetic-marker'])
        with app.app_context():
            if fault == 'owner-lock-stall':
                db.session.execute(text('SELECT id FROM "user" WHERE id=:id FOR UPDATE'), {'id': owner})
            started = monotonic()
            try:
                with pytest.raises(controller.AIExecutionUncertain):
                    controller.run_registered_groq(app.config['SQLALCHEMY_DATABASE_URI'],
                        owner, reservation, attempt, LOOPBACK.request(), 'synthetic-native-worker-only',
                        deadline=started + 8, outer_binding=authority.binding, registry_channel=channel)
            finally:
                db.session.rollback()
            assert monotonic() - started < 8.4
        assert posts == []
    assert len(processes) == 1  # original prewarmed registry; SDK never admitted
    for process in processes:
        assert process.poll() is not None
        assert process.stdin.closed and process.stdout.closed
    with app.app_context():
        rows = AIExecution.query.filter_by(user_id=owner).all()
        if fault == 'prepare-ack-loss':
            assert acknowledgements == [True] and len(rows) == 1
            assert rows[0].admission_state == 'PREPARED' and rows[0].local_state == 'NOT_STARTED'
            assert rows[0].outer_operation_id == authority.binding.operation_id
        else:
            assert rows == []
        assert db.session.get(CreditLedgerEntry, reservation).status == 'CHARGED'
        assert db.session.get(OwnerHTTPOperation, authority.binding.operation_id).local_state == 'RUNNING'
        db.session.rollback()
        if fault == 'prepare-ack-loss':
            assert credit_service.refund(reservation, owner) is False
        # The lock-stall case proves the controller did not refund. It does
        # not redefine the legacy helper's no-execution administrative policy.


def test_prewarmed_registry_has_no_owner_claim_or_database_connection(registry):
    app, _ = registry
    channel = registry_channel.RegistryChannel.warm(app.config['SQLALCHEMY_DATABASE_URI'],
        startup_deadline=monotonic() + 5)
    try:
        assert channel.claim is None and not channel._prepare_attempted
        assert channel.is_warm(app.config['SQLALCHEMY_DATABASE_URI'])
        with app.app_context():
            assert db.session.execute(text('SELECT count(*) FROM pg_stat_activity WHERE application_name=:name'),
                {'name': 'cp_ai_registry_' + channel.incarnation}).scalar_one() == 0
        assert not channel.is_warm('postgresql+psycopg://wrong-database')
    finally:
        assert channel.close(deadline=monotonic() + 1)
    assert channel._process.poll() is not None
    assert channel._process.stdin.closed and channel._process.stdout.closed


@pytest.mark.parametrize('poison', ['reader', 'writer', 'unsolicited-frame'])
def test_prewarmed_registry_rejects_known_poison_before_preparation(registry, poison):
    app, _ = registry
    channel = registry_channel.RegistryChannel.warm(app.config['SQLALCHEMY_DATABASE_URI'],
        startup_deadline=monotonic() + 5)
    try:
        if poison == 'reader':
            channel._invalid.set()
        elif poison == 'writer':
            channel._write_failed.set()
        else:
            channel._frames.put_nowait({'kind': 'unsolicited'})
        assert not channel.is_warm(app.config['SQLALCHEMY_DATABASE_URI'])
        with pytest.raises(registry_channel.RegistryUnavailable):
            channel.prepare(app.config['SQLALCHEMY_DATABASE_URI'], 1, 1, 'synthetic',
                deadline=monotonic() + 5)
        assert channel.claim is None and not channel._prepare_attempted
    finally:
        assert channel.close(deadline=monotonic() + 1)


def test_compatibility_constructor_reaps_original_child_after_invalid_binding(registry, monkeypatch):
    app, prepare = registry
    owner, _, reservation, attempt = prepare(create_execution=False)
    processes = []
    spawn = registry_channel._spawn_registry

    def capture():
        process = spawn()
        processes.append(process)
        return process

    monkeypatch.setattr(registry_channel, '_spawn_registry', capture)
    with pytest.raises(outer.OuterOperationUnavailable):
        registry_channel.RegistryChannel(app.config['SQLALCHEMY_DATABASE_URI'], owner,
            reservation, attempt, deadline=monotonic() + 5, outer_binding=object())
    assert len(processes) == 1 and processes[0].poll() is not None
    assert processes[0].stdin.closed and processes[0].stdout.closed
