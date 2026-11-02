"""Fixed internal HTTP worker; no listener, caller commands or public activation."""
import base64
from contextlib import nullcontext, redirect_stdout
from io import BytesIO
import logging
from pathlib import Path
import secrets
import sys
from time import monotonic


def _exchange(app, payload, emit, read_frame, *, registry_channel=None):
    from src.services.insights_http_runtime import (
        _acceptance, _body, _completion, _headers, _valid_response, validate_request,
    )
    from src.services.insights_owned_operation import _disclosure_for, _owned_invocation
    from src.services.insights_preparation_runtime import _valid_deadline
    if not _valid_deadline(payload['deadline']) or monotonic() >= payload['deadline']:
        raise TimeoutError('Owned HTTP admission expired')
    validate_request(payload['request'])
    specification, deadline = payload['request'], payload['deadline']
    body = _body(specification['body'])
    environ = {'REQUEST_METHOD': specification['method'], 'SCRIPT_NAME': '',
        'PATH_INFO': '/api/ai/insights-report', 'QUERY_STRING': '',
        'SERVER_NAME': 'owned.insights.invalid', 'SERVER_PORT': '443',
        'SERVER_PROTOCOL': 'HTTP/1.1', 'REMOTE_ADDR': specification['peer'],
        'wsgi.version': (1, 0), 'wsgi.url_scheme': 'https', 'wsgi.input': BytesIO(body),
        'wsgi.errors': sys.stderr, 'wsgi.multithread': False, 'wsgi.multiprocess': True,
        'wsgi.run_once': True, 'CONTENT_LENGTH': str(len(body))}
    for name, value in specification['headers']:
        environ['CONTENT_TYPE' if name.lower() == 'content-type'
            else 'HTTP_' + name.upper().replace('-', '_')] = value
    nonce = secrets.token_hex(16)
    outer_binding = None
    if 'outer_binding' in payload:
        from src.services.owner_http_registry_runtime import _wire_binding
        outer_binding = _wire_binding(payload['outer_binding'])

    def authenticate(token, source):
        from src.services.insights_http_runtime import _authentication_result
        from src.services.owner_http_registry_runtime import _valid_authentication
        frame = {'kind': 'authenticate-bind', 'nonce': secrets.token_hex(16),
            'incarnation': outer_binding.request_incarnation, 'operation_id': outer_binding.operation_id,
            'selected_token': token, 'credential_source': source}
        emit(frame)
        reply = read_frame()
        if (not isinstance(reply, dict) or not _valid_authentication(reply.get('value'))
                or reply != _authentication_result(frame, reply['value']) or monotonic() >= deadline):
            raise ValueError('Owned authentication acknowledgement is unconfirmed')
        return reply['value']
    # Unlike test_client/wsgi_app, the context remains pushed through the
    # private acceptance exchange. That alone is NOT evidence of a healthy
    # database transaction or registered execution. Non-preflight 2xx requires
    # the exact approved route claim and retained final-disclosure guard.
    with app.request_context(environ), (_owned_invocation(deadline, payload['incarnation'],
            outer_binding=outer_binding, authenticate=authenticate if outer_binding is not None else None,
            registry_channel=registry_channel)
            if 'incarnation' in payload else nullcontext()):
        if monotonic() >= deadline:
            raise TimeoutError('Owned HTTP dispatch expired')
        try:
            response = app.full_dispatch_request()
        except Exception as error:
            response = app.handle_exception(error)
        try:
            if response.is_streamed or response.direct_passthrough:
                raise ValueError('Streaming owned HTTP responses are not supported')
            disclosure = _disclosure_for(response)
            if specification['method'] != 'OPTIONS' and response.status_code < 400 and disclosure is None:
                raise ValueError('Registered response assurance is unavailable')
            data = response.get_data()
            from src.services.insights_http_runtime import MAX_BODY_BYTES
            if len(data) > MAX_BODY_BYTES:
                raise ValueError('Owned HTTP response exceeds bound')
            if (specification['method'] == 'OPTIONS' and response.status_code < 400
                    and (response.status_code not in (200, 204) or data)):
                raise ValueError('Invalid owned preflight response')
            frame = {'kind': 'response-ready', 'status_code': response.status_code,
                'headers': _headers(list(response.headers.items()), request=False),
                'body': base64.b64encode(data).decode('ascii'), 'nonce': nonce}
            if disclosure is not None:
                frame.update(kind='registered-response-ready', incarnation=payload['incarnation'])
                frame['digest'] = disclosure.seal(response, frame)
            if not _valid_response(frame):
                raise ValueError('Invalid owned HTTP response framing')
            if monotonic() >= deadline:
                raise TimeoutError('Owned HTTP work expired')
            emit(frame)
            acknowledgement = read_frame()
            if acknowledgement != _acceptance(frame) or monotonic() >= deadline:
                raise ValueError('Owned HTTP response acceptance is unconfirmed')
            if disclosure is not None:
                disclosure.accept(response, frame)
        finally:
            response.close()
        if disclosure is not None:
            disclosure.finish(response, frame)
    # Teardown failure prevents this acknowledgement and discards the response.
    if monotonic() >= deadline:
        raise TimeoutError('Owned HTTP context cleanup expired')
    emit(_completion(frame))


def main():
    if len(sys.argv) != 2 or sys.stdin.buffer.readline(32) != b'CP-INSIGHTS-HTTP-4\n':
        return 2
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from src.services.ai_network_worker import arm_parent_guard
    from src.services.insights_preparation_worker import emit, read_frame
    from src.services.insights_preparation_runtime import _valid_deadline
    arm_parent_guard(int(sys.argv[1]))
    emit({'kind': 'guard-ready', 'version': 1})
    startup = read_frame()
    if (set(startup) != {'configuration', 'startup_deadline'}
            or not _valid_deadline(startup['startup_deadline'])):
        return 2
    configuration, startup_deadline = startup['configuration'], startup['startup_deadline']
    logging.disable(logging.CRITICAL)
    with redirect_stdout(sys.stderr):
        from src.services.insights_http_app import create_insights_http_app
        from src.services.insights_http_runtime import _mark_pending_transport
        app = create_insights_http_app(configuration)
        _mark_pending_transport(app)
        from src.services.ai_execution_registry_channel import RegistryChannel
        channel = RegistryChannel.warm(configuration['database_url'], startup_deadline=startup_deadline)
    cleanup_deadline = startup_deadline
    try:
        emit({'kind': 'warm-ready', 'version': 1})
        payload = read_frame()
        if (set(payload) != {'op', 'request', 'deadline', 'incarnation', 'outer_binding'} or payload['op'] != 'http'
                or not _valid_deadline(payload['deadline'])):
            return 2
        cleanup_deadline = payload['deadline']
        # App logs/stdout cannot become private protocol frames.
        def safe_emit(frame):
            with redirect_stdout(protocol_stream):
                emit(frame)

        protocol_stream = sys.stdout
        with redirect_stdout(sys.stderr):
            _exchange(app, payload, safe_emit, read_frame, registry_channel=channel)
    finally:
        if not channel.close(deadline=cleanup_deadline):
            raise RuntimeError('Owned registry cleanup is unconfirmed')
    return 0


if __name__ == '__main__':
    try:
        status = main()
    except BaseException:
        status = 2
    raise SystemExit(status)
