"""Bounded fixed transport grammar and in-context HTTP acceptance controls."""
import base64
import json
from time import monotonic

from flask import Flask, Response, has_app_context, has_request_context, jsonify, request
import pytest

from src.services.insights_http_runtime import (
    HTTPOutcome, MAX_BODY_BYTES, _body, _headers, _valid_response, validate_request,
)
from src.services.insights_http_worker import _exchange


@pytest.mark.parametrize('case', ['valid', 'nonce', 'operation', 'incarnation', 'source', 'token', 'extra', 'exit-capability'])
def test_outer_authentication_frame_is_exact_request_and_operation_bound(case):
    from src.services.insights_http_runtime import _authentication_frame
    from src.services.owner_http_registry_runtime import _binding_wire, _wire_binding
    from src.services.owner_http_operation_service import new_operation_authority
    authority = new_operation_authority()
    binding = authority.binding
    wire = _binding_wire(binding)
    assert authority.exit_capability not in json.dumps(wire)
    assert _wire_binding(wire).operation_id == binding.operation_id
    frame = {'kind': 'authenticate-bind', 'nonce': '1' * 32,
        'incarnation': binding.request_incarnation, 'operation_id': binding.operation_id,
        'selected_token': 'synthetic-cookie', 'credential_source': 'cookie'}
    headers = [['Authorization', 'Bearer '], ['Cookie', 'session_token=synthetic-cookie']]
    if case == 'nonce':
        frame['nonce'] = 'invalid'
    elif case == 'operation':
        frame['operation_id'] = 'different'
    elif case == 'incarnation':
        frame['incarnation'] = '2' * 32
    elif case == 'source':
        frame['credential_source'] = 'header'
    elif case == 'token':
        frame['selected_token'] = 'different'
    elif case == 'extra':
        frame['user_id'] = 1
    elif case == 'exit-capability':
        wire['exit_capability'] = authority.exit_capability
        with pytest.raises(ValueError):
            _wire_binding(wire)
    assert _authentication_frame(frame, binding, headers) is (case in ('valid', 'exit-capability'))


@pytest.mark.parametrize('header,cookie', [('Bearer synthetic-header', 'synthetic-cookie'),
    ('raw-synthetic', 'synthetic-cookie'), ('Bearer  ', 'synthetic-cookie'), ('', 'synthetic-cookie'), ('', '')])
def test_parent_and_actual_flask_select_identical_credential_source(header, cookie):
    from src.services.insights_http_runtime import _selected_credential
    from src.utils.auth import get_session_credential
    headers = [['Authorization', header], ['Cookie', 'session_token=' + cookie]]
    app = Flask('owned-credential-parity')
    with app.test_request_context(headers=dict(headers)):
        assert _selected_credential(headers) == get_session_credential()


@pytest.mark.parametrize('changed', ['nonce', 'operation_id', 'incarnation', 'extra', 'invalid-identity'])
def test_actual_exchange_never_enters_view_after_a_mismatched_authentication_ack(changed):
    from src.services.insights_http_runtime import _acceptance, _authentication_result, _mark_pending_transport
    from src.services.insights_owned_auth import install_owned_authentication
    from src.services.owner_http_registry_runtime import _binding_wire
    from src.services.owner_http_operation_service import new_operation_authority
    app, frames, entered = Flask('owned-auth-ack-' + changed), [], []
    from src.utils.api_policy import configure_api_policy
    configure_api_policy(app, allowed_origins=['https://app.example.test'])
    _mark_pending_transport(app)
    install_owned_authentication(app)
    binding = new_operation_authority().binding

    @app.post('/api/ai/insights-report')
    def view():
        entered.append(True)
        raise AssertionError('A mismatched ACK entered the founder route')

    def acknowledge():
        frame = frames[-1]
        if frame['kind'] != 'authenticate-bind':
            return _acceptance(frame)
        value = _authentication_result(frame, {'owner_id': 1, 'session_id': 1, 'status_code': 200})
        if changed in ('nonce', 'operation_id', 'incarnation'):
            value[changed] = 'different'
        elif changed == 'extra':
            value['extra'] = True
        else:
            value['value']['owner_id'] = None
        return value

    _exchange(app, {'request': _request(), 'deadline': monotonic() + 2,
        'incarnation': binding.request_incarnation, 'outer_binding': _binding_wire(binding)}, frames.append, acknowledge)
    assert entered == []
    assert [frame['kind'] for frame in frames] == ['authenticate-bind', 'response-ready', 'context-closed']
    assert frames[1]['status_code'] == 500


def test_http_watchdog_and_close_never_target_a_substituted_process_handle():
    """Adapter regression only; native controller substitution has its own PG proof."""
    from types import SimpleNamespace
    from src.services.insights_http_runtime import InsightsHTTPRunner
    killed, finished = [], []
    original = SimpleNamespace(kill=lambda: killed.append('original'))
    replacement = SimpleNamespace(kill=lambda: killed.append('replacement'))
    runner = object.__new__(InsightsHTTPRunner)
    runner._registry = SimpleNamespace(_original=lambda: False, _process=original,
        finish=lambda **_kwargs: finished.append(True))
    runner._process, runner._outer_finishing = replacement, False
    runner._kill()
    assert killed == ['original']
    assert runner.close(deadline=monotonic() + 1) is False
    assert killed == ['original'] and finished == [True]


def test_invalid_owned_credential_still_reaches_the_ip_quota_then_scalar_denial():
    from src.services.insights_http_runtime import _acceptance, _authentication_result, _mark_pending_transport
    from src.services.insights_owned_auth import install_owned_authentication, owned_early_response
    from src.services.owner_http_registry_runtime import _binding_wire
    from src.services.owner_http_operation_service import new_operation_authority
    from src.utils.api_policy import configure_api_policy
    from src.utils.limiter import authenticated_user_or_ip
    app, frames, quotas = Flask('owned-invalid-ip-quota'), [], []
    configure_api_policy(app, allowed_origins=['https://app.example.test'])
    install_owned_authentication(app)
    _mark_pending_transport(app)
    binding = new_operation_authority().binding

    @app.before_request
    def quota():
        quotas.append(authenticated_user_or_ip())

    @app.post('/api/ai/insights-report')
    def view():
        return owned_early_response()

    def acknowledge():
        frame = frames[-1]
        return (_authentication_result(frame, {'owner_id': None, 'session_id': None, 'status_code': 401})
            if frame['kind'] == 'authenticate-bind' else _acceptance(frame))

    _exchange(app, {'request': _request(), 'deadline': monotonic() + 2,
        'incarnation': binding.request_incarnation, 'outer_binding': _binding_wire(binding)}, frames.append, acknowledge)
    assert quotas == ['192.0.2.8']
    assert frames[1]['status_code'] == 401 and frames[-1]['kind'] == 'context-closed'


@pytest.mark.parametrize('changed', ['body', 'headers', 'nonce', 'incarnation',
    'digest', 'status', 'extra', 'kind'])
def test_registered_wire_identity_covers_complete_response_and_request(changed):
    """Private grammar control, not an execution/SQL authority substitute."""
    from src.services.insights_owned_operation import _wire_digest
    from src.services.insights_http_runtime import _acceptance, _completion
    frame = {'kind': 'registered-response-ready', 'status_code': 200,
        'headers': [['X-Synthetic', 'original']], 'body': 'e30=',
        'nonce': '1' * 32, 'incarnation': '2' * 32}
    frame['digest'] = _wire_digest(frame['status_code'], frame['headers'], frame['body'],
        frame['nonce'], frame['incarnation'])
    assert _valid_response(frame)
    assert _acceptance(frame) == {'kind': 'accept', 'nonce': frame['nonce'],
        'incarnation': frame['incarnation'], 'digest': frame['digest']}
    assert _completion(frame) == dict(_acceptance(frame), kind='context-closed')
    if changed == 'body':
        frame['body'] = 'W10='
    elif changed == 'headers':
        frame['headers'][0][1] = 'changed'
    elif changed == 'nonce':
        frame['nonce'] = '3' * 32
    elif changed == 'incarnation':
        frame['incarnation'] = '4' * 32
    elif changed == 'digest':
        frame['digest'] = '0' * 64
    elif changed == 'status':
        frame['status_code'] = 201
    elif changed == 'extra':
        frame['untrusted_assurance'] = True
    else:
        frame['kind'] = 'response-ready'
    assert not _valid_response(frame)


def test_owned_invocation_is_not_a_public_json_receipt():
    from src.services.insights_owned_operation import _Invocation
    app = Flask('owned-private-value')
    with app.test_request_context():
        invocation = _Invocation(monotonic() + 2, '1' * 32)
        with pytest.raises(TypeError):
            app.json.dumps(invocation)


def _request(**changes):
    return {'method': 'POST', 'headers': [['Authorization', 'Bearer synthetic'],
        ['Cookie', 'session_token=synthetic-cookie'], ['Origin', 'https://app.example.test'],
        ['Idempotency-Key', 'synthetic-request']],
        'body': base64.b64encode(b'\x00synthetic-body\xff').decode('ascii'),
        'peer': '192.0.2.8', **changes}


@pytest.mark.parametrize('change', [
    {'method': 'DELETE'}, {'method': True}, {'peer': 'untrusted.invalid'},
    {'peer': '192.0.2.8\nInjected'}, {'body': '%%%INVALID'}, {'body': 'YR=='},
    {'path': '/api/another-route'}, {'body': 'YQ==' * MAX_BODY_BYTES},
    {'headers': [['X-Forwarded-For', '127.0.0.1']]},
    {'headers': [['Authorization', 'Bearer a'], ['authorization', 'Bearer b']]},
    {'headers': [['Origin', 'https://app.example.test\r\nX-Injected: 1']]},
    {'headers': [['Content-Length', '1']]},
    {'headers': [['Transfer-Encoding', 'chunked']]},
    {'headers': [['Origin', 'https://app.example.test\x7f']]},
])
def test_owned_http_rejects_unsupported_request_transport(change):
    with pytest.raises(ValueError):
        validate_request(_request(**change))


def test_owned_http_transport_preserves_exact_body_and_credential_source_until_acceptance():
    app, events, frames = Flask('owned-exchange-order'), [], []

    @app.before_request
    def before():
        events.append('before')

    @app.post('/api/ai/insights-report')
    def view():
        events.append('view')
        assert request.get_data() == b'\x00synthetic-body\xff'
        assert request.remote_addr == '192.0.2.8'
        assert request.headers['Authorization'] == 'Bearer synthetic'
        assert request.cookies['session_token'] == 'synthetic-cookie'
        assert request.headers['Origin'] == 'https://app.example.test'
        assert request.headers['Idempotency-Key'] == 'synthetic-request'
        response = jsonify({'success': False, 'error': 'synthetic-denial'})
        response.status_code = 403
        response.call_on_close(lambda: events.append('close'))
        response.headers.add('X-Synthetic-Repeated', 'a')
        response.headers.add('X-Synthetic-Repeated', 'b')
        return response

    @app.after_request
    def after(response):
        events.append('after')
        response.headers['X-Synthetic-Final'] = 'after'
        return response

    @app.teardown_request
    def teardown_request(_error):
        events.append('request-teardown')

    @app.teardown_appcontext
    def teardown_app(_error):
        events.append('app-teardown')

    def emit(frame):
        frames.append(frame)
        events.append(frame['kind'])
        if frame['kind'] == 'response-ready':
            assert has_request_context() and has_app_context()
            assert ['X-Synthetic-Final', 'after'] in frame['headers']
            assert [pair[1] for pair in frame['headers'] if pair[0] == 'X-Synthetic-Repeated'] == ['a', 'b']
        else:
            assert not has_request_context() and not has_app_context()

    def acknowledge():
        assert has_request_context() and has_app_context()
        events.append('accept')
        return {'kind': 'accept', 'nonce': frames[0]['nonce']}

    _exchange(app, {'request': _request(), 'deadline': monotonic() + 2}, emit, acknowledge)
    assert events == ['before', 'view', 'after', 'response-ready', 'accept', 'close',
        'request-teardown', 'app-teardown', 'context-closed']
    assert json.loads(_body(frames[0]['body']))['error'] == 'synthetic-denial'


@pytest.mark.parametrize('mode', ['wrong-nonce', 'extra-field', 'expired', 'close-error', 'teardown-error'])
def test_owned_http_ack_or_cleanup_failure_never_confirms_context_completion(mode, monkeypatch):
    from src.services import insights_http_worker
    app, frames, closed = Flask('owned-exchange-failure-' + mode), [], []
    payload = {'request': _request(), 'deadline': monotonic() + 2}
    clock = [monotonic()]
    monkeypatch.setattr(insights_http_worker, 'monotonic', lambda: clock[0])

    @app.post('/api/ai/insights-report')
    def denied():
        response = jsonify({'error': 'synthetic-denial'})
        response.status_code = 403

        def close():
            closed.append(True)
            if mode == 'close-error':
                raise RuntimeError('synthetic-close-failure')
        response.call_on_close(close)
        return response

    @app.teardown_appcontext
    def teardown(_error):
        if mode == 'teardown-error':
            raise RuntimeError('synthetic-teardown-failure')

    def acknowledge():
        frame = {'kind': 'accept', 'nonce': frames[0]['nonce']}
        if mode == 'wrong-nonce':
            frame['nonce'] = '0' * 32
        elif mode == 'extra-field':
            frame['assured'] = True
        elif mode == 'expired':
            clock[0] = payload['deadline'] + 1
        return frame

    with pytest.raises((RuntimeError, ValueError, TimeoutError)):
        _exchange(app, payload, frames.append, acknowledge)
    assert not any(frame['kind'] == 'context-closed' for frame in frames)
    assert not has_request_context() and not has_app_context()
    assert closed == [True]


def test_owned_http_expired_admission_never_executes_the_view():
    app, calls = Flask('expired-owned-admission'), []

    @app.post('/api/ai/insights-report')
    def view():
        calls.append('view')
        return '{}', 403

    with pytest.raises(TimeoutError):
        _exchange(app, {'request': _request(), 'deadline': monotonic() - 1},
            lambda _: calls.append('emit'), lambda: calls.append('accept'))
    assert calls == []


@pytest.mark.parametrize('mode', ['success', 'redirect', 'stream', 'passthrough', 'oversized'])
def test_owned_http_denies_unassured_or_unbounded_responses(mode):
    app, frames = Flask('owned-response-' + mode), []

    @app.post('/api/ai/insights-report')
    def view():
        if mode == 'stream':
            return Response(iter(['synthetic']), status=403)
        response = Response('x' * (MAX_BODY_BYTES + 1) if mode == 'oversized' else '{}',
            status=200 if mode == 'success' else 302 if mode == 'redirect' else 403)
        response.direct_passthrough = mode == 'passthrough'
        return response

    with pytest.raises(ValueError):
        _exchange(app, {'request': _request(), 'deadline': monotonic() + 2},
            frames.append, lambda: pytest.fail('No response can be accepted'))
    assert frames == []


@pytest.mark.parametrize('change', [{'status_code': True}, {'status_code': 199}, {'nonce': 'bad'},
    {'body': '%%%invalid'}, {'headers': [['Connection', 'keep-alive']]},
    {'headers': [['Content-Length', '1']]},
    {'headers': [['Content-Length', '2'], ['Content-Length', '2']]},
    {'headers': [['X-Bad', 'DEL\x7f']]}])
def test_owned_http_response_grammar_is_strict(change):
    response = {'kind': 'response-ready', 'status_code': 403, 'headers': [],
        'body': 'e30=', 'nonce': 'a' * 32, **change}
    assert _valid_response(response) is False


def test_owned_http_observations_are_private_and_immutable():
    result = HTTPOutcome('unconfirmed', 'CONTROL', True, False, False)
    assert repr(result) == 'HTTPOutcome()'
    with pytest.raises(TypeError):
        bool(result)
    with pytest.raises(TypeError):
        Flask('private-http-outcome').json.dumps(result)
    with pytest.raises(AttributeError):
        result.status = 'response'
    assert _headers([['Set-Cookie', 'a=1'], ['Set-Cookie', 'b=2']], request=False) == [
        ['Set-Cookie', 'a=1'], ['Set-Cookie', 'b=2']]
