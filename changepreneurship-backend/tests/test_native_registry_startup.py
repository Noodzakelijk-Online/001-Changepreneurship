"""Split startup ownership and protocol checks; no database or provider access."""
import os
import json
from pathlib import Path
import subprocess
import sys
from queue import Queue
from threading import Event
from time import monotonic
from types import SimpleNamespace

import pytest

from src.services import owner_http_registry_runtime as outer
from src.services.insights_preparation_runtime import _PrewarmedInsightsProcess, PreparationUnavailable


def test_fresh_actual_sdk_registry_warms_without_founder_runtime_or_database_connection():
    probe = Path(__file__).parent / 'fixtures/sdk_registry_import_probe.py'
    result = subprocess.run([sys.executable, '-I', '-B', '-u', str(probe)],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10,
        env={key: os.environ[key] for key in ('SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP') if key in os.environ})
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {'sdk_guarded_model_free_warmup_without_connection': True}


def test_fresh_actual_sealer_warms_without_founder_runtime_or_database_connection():
    probe = Path(__file__).parent / 'fixtures/outer_sealer_import_probe.py'
    result = subprocess.run([sys.executable, '-I', '-B', '-u', str(probe)],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10,
        env={key: os.environ[key] for key in ('SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP') if key in os.environ})
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {'sealer_guarded_model_free_warmup_without_connection': True}


@pytest.mark.parametrize('variant', ['valid', 'invalid', 'empty'])
def test_offline_sdk_wrapper_preserves_actual_guard_and_frame_import_order(variant):
    fixture = Path(__file__).parent / 'fixtures/native_loopback_order_probe.py'
    request = {'model': 'synthetic-native',
        'messages': [{'role': 'user', 'content': 'synthetic-private-content'}],
        'response_format': {'type': 'json_object'}, 'temperature': 0.2,
        'max_tokens': 16, 'timeout': 4}
    payload = b'CP-AI-1\n'
    if variant != 'empty':
        frame = {'api_key': 'synthetic-native-worker-only', 'request': request,
            'remaining_seconds': 4} if variant == 'valid' else {}
        payload += json.dumps(frame).encode('ascii') + b'\n'
    environment = {key: os.environ[key] for key in ('SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP')
        if key in os.environ}
    result = subprocess.run([sys.executable, '-I', '-B', str(fixture), variant],
        input=payload, capture_output=True, env=environment, timeout=10)
    assert result.returncode == 0, result.stderr.decode('utf-8', errors='replace')
    assert json.dumps({'loopback_order_confirmed': variant}).encode('ascii') in result.stdout


class _Idle(_PrewarmedInsightsProcess):
    @staticmethod
    def _validate_configuration(configuration):
        assert configuration == {'idle': True}

    def _spawn(self):
        worker = Path(__file__).parent / 'fixtures/outer_registry_idle_owner.py'
        return subprocess.Popen([sys.executable, '-I', '-B', '-u', str(worker), str(os.getpid())],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            close_fds=True, env={key: os.environ[key] for key in ('SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP') if key in os.environ},
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)


def test_deferred_native_process_is_guarded_but_not_ready_until_exact_warm_ack():
    deadline = monotonic() + 3
    runner = _Idle({'idle': True}, startup_deadline=deadline, _defer_ready=True)
    try:
        assert runner._guard_ready and not runner._ready and not runner._startup_open
        assert runner._process.poll() is None
        runner._finish_warmup(deadline)
        assert runner._ready
        with pytest.raises(PreparationUnavailable):
            runner._finish_warmup(deadline)
    finally:
        assert runner.close(deadline=monotonic() + 1)
    assert runner._process.poll() is not None
    assert runner._process.stdin.closed and runner._process.stdout.closed


def _owner():
    owner = object.__new__(_PrewarmedInsightsProcess)
    owner._process = SimpleNamespace(poll=lambda: None)
    owner._job = object()
    owner._ready = owner._closed = owner._used = False
    owner._guard_ready = owner._startup_open = True
    owner._expired, owner._invalid = Event(), Event()
    return owner


def _channels(monkeypatch, *, failed_role=None):
    events, channels = [], []
    class Channel:
        def __init__(self, configuration, *, startup_deadline, _defer_ready=False):
            self.role = configuration['role']
            self._ready = not _defer_ready
            self._closed = self._used = False
            self._failed = False
            self._invalid, self._expired, self._write_failed = Event(), Event(), Event()
            self._frames = Queue()
            self.killed = []
            self._process = SimpleNamespace(poll=lambda: None,
                kill=lambda: self.killed.append('original'), wait=lambda **_kwargs: 0)
            self._job = object()
            channels.append(self)
            events.append(('begin', self.role, _defer_ready, startup_deadline))
            if self.role == failed_role:
                error = PreparationUnavailable('Synthetic fixed startup failure')
                error.cleanup_owner = self
                raise error

        def _finish_warmup(self, deadline):
            events.append(('await', self.role, deadline))
            self._ready = True

        def close(self, *, deadline):
            events.append(('close', self.role, deadline))
            self._closed, self._ready = True, False
            return True

        def rpc(self, *_args, **_kwargs):
            raise AssertionError('Startup must never send a mutation or authentication RPC')

    monkeypatch.setattr(outer, '_OuterRegistryProcess', Channel)
    return events, channels


def test_control_imports_begin_before_http_warm_ready_without_sql_or_new_threads(monkeypatch):
    events, channels = _channels(monkeypatch)
    owner, deadline = _owner(), monotonic() + 10
    registry = outer.OwnerHTTPRegistry._begin_startup(owner, 'synthetic-private-url', startup_deadline=deadline)
    assert [event[:3] for event in events] == [('begin', 'sealer', True), ('begin', 'primary', True)]
    assert not registry._startup_complete and not registry._prepare_attempted
    assert not any(channel._ready for channel in channels)
    with pytest.raises(outer.OuterRegistryUnavailable):
        registry.prepare(deadline=monotonic() + 1)
    owner._ready, owner._startup_open = True, False
    registry._finish_startup(startup_deadline=deadline)
    assert registry._startup_complete and all(channel._ready for channel in channels)
    assert [event[:2] for event in events[-2:]] == [('await', 'sealer'), ('await', 'primary')]
    assert all(event[-1] == deadline for event in events)
    assert not registry._prepare_attempted
    with pytest.raises(outer.OuterRegistryUnavailable):
        registry._finish_startup(startup_deadline=deadline)
    assert registry.close(deadline=monotonic() + 1)


@pytest.mark.parametrize('changed', ['_guard_ready', '_startup_open', '_ready', '_used', '_closed', 'dead'])
def test_begin_requires_exact_guarded_live_startup_owner_before_any_control_spawn(monkeypatch, changed):
    events, _ = _channels(monkeypatch)
    owner = _owner()
    if changed == 'dead':
        owner._process.poll = lambda: 2
    else:
        setattr(owner, changed, changed in ('_ready', '_used', '_closed'))
    with pytest.raises(ValueError):
        outer.OwnerHTTPRegistry._begin_startup(owner, 'synthetic-private-url', startup_deadline=monotonic() + 10)
    assert events == []


@pytest.mark.parametrize('changed', ['process', 'job', 'closed', 'used', 'expired', 'invalid', 'not-ready'])
def test_finish_never_adopts_substituted_or_unhealthy_original_owner(monkeypatch, changed):
    events, channels = _channels(monkeypatch)
    owner = _owner()
    registry = outer.OwnerHTTPRegistry._begin_startup(owner, 'synthetic-private-url', startup_deadline=monotonic() + 10)
    owner._ready, owner._startup_open = True, False
    if changed == 'process': owner._process = SimpleNamespace(poll=lambda: None)
    elif changed == 'job': owner._job = object()
    elif changed == 'closed': owner._closed = True
    elif changed == 'used': owner._used = True
    elif changed == 'expired': owner._expired.set()
    elif changed == 'invalid': owner._invalid.set()
    else: owner._ready = False
    with pytest.raises(outer.OuterRegistryUnavailable):
        registry._finish_startup(startup_deadline=registry._startup_deadline)
    assert not registry._startup_complete
    assert not any(event[0] == 'await' for event in events)
    assert all(channel._closed for channel in channels)


def test_partial_control_constructor_failure_retains_both_original_cleanup_owners(monkeypatch):
    events, channels = _channels(monkeypatch, failed_role='primary')
    with pytest.raises(outer.OuterRegistryUnavailable) as error:
        outer.OwnerHTTPRegistry._begin_startup(_owner(), 'synthetic-private-url', startup_deadline=monotonic() + 10)
    registry = error.value.cleanup_owner
    assert registry._primary is channels[1] and registry._sealer is channels[0]
    assert not registry._startup_complete and not registry._prepare_attempted
    assert all(channel._closed for channel in channels)
    assert {event[1] for event in events if event[0] == 'close'} == {'primary', 'sealer'}


@pytest.mark.parametrize('fault', ['exited', 'invalid', 'write-failed', 'failed', 'eof', 'process', 'job', 'first-dies-during-second'])
def test_control_health_and_original_handles_are_rechecked_before_adoption(monkeypatch, fault):
    events, channels = _channels(monkeypatch)
    owner = _owner()
    registry = outer.OwnerHTTPRegistry._begin_startup(owner, 'synthetic-private-url', startup_deadline=monotonic() + 10)
    owner._ready, owner._startup_open = True, False
    channel = channels[0]
    if fault == 'exited': channel._process.poll = lambda: 0
    elif fault == 'invalid': channel._invalid.set()
    elif fault == 'write-failed': channel._write_failed.set()
    elif fault == 'failed': channel._failed = True
    elif fault == 'eof': channel._frames.put(None)
    elif fault == 'process':
        channel._process = SimpleNamespace(poll=lambda: None, kill=lambda: channel.killed.append('replacement'))
    elif fault == 'job': channel._job = object()
    else:
        finish = channels[1]._finish_warmup
        def second(deadline):
            finish(deadline)
            channel._process.poll = lambda: 0
        channels[1]._finish_warmup = second
    with pytest.raises(outer.OuterRegistryUnavailable):
        registry._finish_startup(startup_deadline=registry._startup_deadline)
    assert not registry._startup_complete and not registry._prepare_attempted
    assert 'replacement' not in channel.killed
    if fault in ('process', 'job'):
        assert channel.killed == ['original']
        assert not registry.close(deadline=monotonic() + 1)


def test_deferred_native_warmup_cannot_renew_the_original_startup_deadline():
    deadline = monotonic() + 3
    runner = _Idle({'idle': True}, startup_deadline=deadline, _defer_ready=True)
    try:
        with pytest.raises(PreparationUnavailable):
            runner._finish_warmup(deadline + 1)
        assert not runner._ready
    finally:
        assert runner.close(deadline=monotonic() + 1)


def test_control_adoption_cannot_renew_startup_budget(monkeypatch):
    events, channels = _channels(monkeypatch)
    owner, deadline = _owner(), monotonic() + 10
    registry = outer.OwnerHTTPRegistry._begin_startup(owner, 'synthetic-private-url', startup_deadline=deadline)
    owner._ready, owner._startup_open = True, False
    with pytest.raises(outer.OuterRegistryUnavailable):
        registry._finish_startup(startup_deadline=deadline + 1)
    assert not registry._startup_complete and all(channel._closed for channel in channels)
    assert not any(event[0] == 'await' for event in events)


@pytest.mark.parametrize('prepared', [False, True])
@pytest.mark.parametrize('native_clean,control_clean', [(True, True), (True, False), (False, True), (False, False)])
def test_http_shutdown_closes_only_unprepared_controls_and_keeps_exit_distinct(monkeypatch, prepared, native_clean, control_clean):
    from src.services.insights_http_runtime import InsightsHTTPRunner
    closed = []
    runner = object.__new__(InsightsHTTPRunner)
    def native_shutdown(owner, _deadline):
        owner.local_exit_confirmed = True
        owner.cleanup_confirmed = native_clean
        return native_clean
    monkeypatch.setattr(_PrewarmedInsightsProcess, '_shutdown', native_shutdown)
    runner._registry = SimpleNamespace(_prepare_attempted=prepared,
        close=lambda **_kwargs: closed.append(True) or control_clean)
    assert runner._shutdown(monotonic() + 1) is (native_clean and (prepared or control_clean))
    assert closed == ([] if prepared else [True])
    assert runner.local_exit_confirmed is True
    assert runner.cleanup_confirmed is (native_clean and (prepared or control_clean))


def test_http_hook_retains_partial_registry_before_base_startup_cleanup(monkeypatch):
    from src.services.insights_http_runtime import InsightsHTTPRunner
    closed = []
    partial = SimpleNamespace(_prepare_attempted=False, _original=lambda: True,
        close=lambda **_kwargs: closed.append(True) or True)
    def fail(*_args, **_kwargs):
        error = outer.OuterRegistryUnavailable('Synthetic partial control owner')
        error.cleanup_owner = partial
        raise error
    monkeypatch.setattr(outer.OwnerHTTPRegistry, '_begin_startup', fail)
    class IdleHTTP(InsightsHTTPRunner):
        _BOOTSTRAP = _Idle._BOOTSTRAP
        _spawn = _Idle._spawn
        @staticmethod
        def _validate_configuration(configuration):
            assert configuration == {'database_url': 'synthetic-private-url'}
        @staticmethod
        def _configuration_frame(configuration, startup_work_deadline):
            return {'idle': True}
    with pytest.raises(PreparationUnavailable) as error:
        IdleHTTP({'database_url': 'synthetic-private-url'}, startup_deadline=monotonic() + 3)
    owner = error.value.cleanup_owner
    assert owner._registry is partial and closed
    assert owner.local_exit_confirmed and owner.cleanup_confirmed
    assert owner._process.poll() is not None
    assert owner._process.stdin.closed and owner._process.stdout.closed


@pytest.mark.parametrize('changed', ['primary', 'sealer', 'role-swap'])
def test_whole_channel_substitution_never_closes_replacements_or_loses_originals(monkeypatch, changed):
    _, channels = _channels(monkeypatch)
    owner = _owner()
    registry = outer.OwnerHTTPRegistry._begin_startup(owner, 'synthetic-private-url', startup_deadline=monotonic() + 10)
    touched = []
    replacement = SimpleNamespace(close=lambda **_kwargs: touched.append('close'),
        _kill=lambda: touched.append('kill'))
    if changed == 'role-swap':
        registry._primary, registry._sealer = registry._sealer, registry._primary
    else:
        setattr(registry, '_' + changed, replacement)
    owner._ready, owner._startup_open = True, False
    with pytest.raises(outer.OuterRegistryUnavailable):
        registry._finish_startup(startup_deadline=registry._startup_deadline)
    assert not registry._startup_complete and touched == []
    assert all(channel._closed for channel in channels)
    assert not registry.close(deadline=monotonic() + 1)
    assert touched == []


@pytest.mark.parametrize('field', ['_primary', '_sealer'])
@pytest.mark.parametrize('changed', ['process', 'job', 'object'])
def test_every_control_rpc_requires_its_retained_role_process_and_job(monkeypatch, field, changed):
    _, channels = _channels(monkeypatch)
    owner = _owner()
    registry = outer.OwnerHTTPRegistry._begin_startup(owner, 'synthetic-private-url', startup_deadline=monotonic() + 10)
    owner._ready, owner._startup_open = True, False
    registry._finish_startup(startup_deadline=registry._startup_deadline)
    original = getattr(registry, field)
    assert registry._rpc_channel(field) is original
    touched = []
    if changed == 'process':
        original._process = SimpleNamespace(poll=lambda: None, kill=lambda: touched.append('kill'))
    elif changed == 'job': original._job = object()
    else:
        setattr(registry, field, SimpleNamespace(rpc=lambda *_args, **_kwargs: touched.append('rpc'),
            close=lambda **_kwargs: touched.append('close')))
    with pytest.raises(outer.OuterRegistryUnavailable):
        registry._rpc_channel(field)
    if field == '_primary':
        registry._prepared = True
        with pytest.raises(outer.OuterRegistryUnavailable):
            registry.bind_owner(1, deadline=monotonic() + 1)
        registry._bind_attempted = False
        with pytest.raises(outer.OuterRegistryUnavailable):
            registry.authenticate_and_bind('synthetic-selected-token', bind_for_ai=True, deadline=monotonic() + 1)
    assert touched == []
    assert not registry.close(deadline=monotonic() + 1)
    assert touched == []


def test_fresh_actual_supervisor_never_imports_database_or_founder_models():
    probe = Path(__file__).parent / 'fixtures/outer_supervisor_import_probe.py'
    result = subprocess.run([sys.executable, '-I', '-B', '-u', str(probe)],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=5,
        env={key: os.environ[key] for key in ('SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP') if key in os.environ})
    assert result.returncode == 0, result.stderr
    import json
    observed = json.loads(result.stdout)
    assert observed['supervisor_import_without_database_models'] is True
    assert observed['registered_response_validation_without_database_models'] is True


def test_fresh_actual_http_app_keeps_all_models_without_loading_provider_sdk():
    probe = Path(__file__).parent / 'fixtures/insights_http_app_import_probe.py'
    result = subprocess.run([sys.executable, '-I', '-B', '-u', str(probe)],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10,
        env={key: os.environ[key] for key in ('SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP') if key in os.environ})
    assert result.returncode == 0, result.stderr
    import json
    observed = json.loads(result.stdout)
    assert observed['http_app_without_provider_sdk'] is True
    assert observed['complete_model_modules_loaded'] is True


@pytest.mark.parametrize('mode', ['success', 'invalid-quote', 'missing-ack', 'backend-loss', 'raw-rebegin',
    'close-mutation', 'redis-lease-loss', 'settlement-ack-loss', 'resolution-ack-loss',
    'erasure-preparation', 'erasure-sdk-exited', 'erasure-resolution'])
def test_registered_wrapper_stays_light_and_observes_before_original_model_factory(mode):
    probe = Path(__file__).parent / 'fixtures/registered_wrapper_order_probe.py'
    result = subprocess.run([sys.executable, '-I', '-B', '-u', str(probe), mode],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10,
        env={key: os.environ[key] for key in ('SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP') if key in os.environ})
    assert result.returncode == 0, result.stderr
    import json
    observed = json.loads(result.stdout)
    assert observed['wrapper_light_before_entrypoint_probe'] is True
    assert observed['listener_precedes_original_factory'] is True
    assert observed['mode'] == mode


def test_database_service_reexports_exact_identity_and_digest_objects():
    from src.services import owner_http_operation_identity as identity
    from src.services import owner_http_operation_service as service
    from src.services import insights_owned_operation as owned
    from src.services import insights_report_identity as report
    for name in ('OuterOperationUnavailable', 'OwnerHTTPAuthority', 'OwnerHTTPBinding',
            '_PrivateValue', '_binding', '_authority', 'new_operation_authority'):
        assert getattr(service, name) is getattr(identity, name)
    assert owned._wire_digest is report._wire_digest


@pytest.mark.parametrize('database', [
    'postgresql+psycopg://synthetic@127.0.0.1:1/unused?unsupported_option=1',
    'postgresql+psycopg://synthetic@127.0.0.1:1/',
])
@pytest.mark.parametrize('role', ['primary', 'sealer'])
def test_actual_guarded_control_retains_full_sql_url_policy_before_warm_ready(database, role):
    configuration = {'database_url': database, 'role': role,
        'authority': outer._authority_wire(outer.new_operation_authority())}
    outer._validate_wire_configuration(configuration)  # explicitly not URL-policy approval
    with pytest.raises(PreparationUnavailable) as error:
        outer._OuterRegistryProcess(configuration, startup_deadline=monotonic() + 10)
    owner = error.value.cleanup_owner
    assert not owner._ready and owner._closed
    assert owner.local_exit_confirmed and owner.cleanup_confirmed
    assert owner._process.poll() == 2
    assert owner._process.stdin.closed and owner._process.stdout.closed
