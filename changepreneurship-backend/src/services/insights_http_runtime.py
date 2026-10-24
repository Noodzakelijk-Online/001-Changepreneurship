"""Internal owned HTTP transport; not public registered/native route activation.

Warm explicitly, post-fork and outside request admission. Only the fixed
insights path is supported. Approved fresh generation requires the actual
registered claim and retained final-disclosure guard. Preview/cache-only success
is still denied. Whole HTTP-owner erasure and durable retry identity remain
activation gates. No public listener/pool, caller switch, endpoint override,
cold spawn or direct SDK fallback exists.
"""
import base64
import binascii
import ipaddress
import os
from pathlib import Path
import re
import subprocess
import sys
from time import monotonic

from src.services.insights_preparation_runtime import (
    PreparationOutcome, PreparationUnavailable, _PrewarmedInsightsProcess, _valid_deadline,
)

MAX_BODY_BYTES = 262_144
MAX_HEADERS_BYTES = 32_768
REQUEST_HEADERS = frozenset({'authorization', 'cookie', 'origin', 'referer',
    'content-type', 'idempotency-key', 'accept', 'accept-language',
    'access-control-request-method', 'access-control-request-headers'})
_HEADER_NAME = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]{1,128}")
_NONCE = re.compile(r'[0-9a-f]{32}')
_PENDING_TRANSPORT = object()


def _mark_pending_transport(app):
    # Fixed trusted startup marker, never a config/input/helper-mode option.
    app.extensions['changepreneurship_owned_http'] = _PENDING_TRANSPORT


def _is_pending_transport(app):
    return app.extensions.get('changepreneurship_owned_http') is _PENDING_TRANSPORT


class HTTPOutcome(PreparationOutcome):
    """Private immutable transport observation, not a public completion receipt."""
    __slots__ = ()

    def __repr__(self):
        return 'HTTPOutcome()'


def _worker_command():
    worker = Path(__file__).with_name('insights_http_worker.py').resolve(strict=True)
    return [sys.executable, '-I', '-B', '-u', str(worker), str(os.getpid())]


def _spawn_worker():
    environment = {key: os.environ[key] for key in ('SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP')
        if key in os.environ}
    return subprocess.Popen(_worker_command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, env=environment, close_fds=True,
        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)


def _headers(value, *, request):
    if not isinstance(value, list) or len(value) > 64:
        raise ValueError('Invalid HTTP headers')
    seen, total, result = set(), 0, []
    for pair in value:
        if (not isinstance(pair, (list, tuple)) or len(pair) != 2
                or any(not isinstance(part, str) for part in pair)):
            raise ValueError('Invalid HTTP header pair')
        name, content = pair
        lower = name.lower()
        if (_HEADER_NAME.fullmatch(name) is None or len(content) > 8192
                or any(ord(char) < 32 and char != '\t' or ord(char) == 127 or ord(char) > 255 for char in content)
                or request and (lower not in REQUEST_HEADERS or lower in seen)):
            raise ValueError('Unsupported HTTP header')
        if not request and lower in ('connection', 'transfer-encoding', 'upgrade', 'trailer',
                'keep-alive', 'proxy-authenticate', 'proxy-authorization', 'te'):
            raise ValueError('Hop-by-hop response header is not supported')
        seen.add(lower)
        total += len(name) + len(content)
        if total > MAX_HEADERS_BYTES:
            raise ValueError('HTTP headers exceed bound')
        result.append([name, content])
    return result


def _body(value):
    if not isinstance(value, str) or len(value) > 4 * ((MAX_BODY_BYTES + 2) // 3):
        raise ValueError('HTTP body exceeds bound')
    try:
        decoded = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError('Invalid HTTP body encoding') from None
    if len(decoded) > MAX_BODY_BYTES or base64.b64encode(decoded).decode('ascii') != value:
        raise ValueError('Invalid HTTP body encoding')
    return decoded


def validate_request(value):
    if (not isinstance(value, dict) or set(value) != {'method', 'headers', 'body', 'peer'}
            or value['method'] not in ('GET', 'POST', 'OPTIONS')
            or not isinstance(value['peer'], str) or len(value['peer']) > 64):
        raise ValueError('Invalid owned HTTP request')
    try:
        ipaddress.ip_address(value['peer'])
    except ValueError:
        raise ValueError('A normalized trusted peer IP is required') from None
    _headers(value['headers'], request=True)
    _body(value['body'])


def _valid_response(value):
    if not isinstance(value, dict):
        return False
    registered = value.get('kind') == 'registered-response-ready'
    keys = {'kind', 'status_code', 'headers', 'body', 'nonce'}
    if registered:
        keys |= {'incarnation', 'digest'}
    if (set(value) != keys
            or value['kind'] not in ('response-ready', 'registered-response-ready')
            or type(value['status_code']) is not int
            or not 200 <= value['status_code'] <= 599 or not isinstance(value['nonce'], str)
            or _NONCE.fullmatch(value['nonce']) is None):
        return False
    try:
        _headers(value['headers'], request=False)
        body = _body(value['body'])
        lengths = [content for name, content in value['headers'] if name.lower() == 'content-length']
        if lengths and (len(lengths) != 1 or re.fullmatch(r'[0-9]{1,12}', lengths[0]) is None
                or int(lengths[0]) != len(body)):
            return False
        if registered:
            from src.services.insights_report_identity import _wire_digest
            if (value['status_code'] != 200 or not isinstance(value['incarnation'], str)
                    or _NONCE.fullmatch(value['incarnation']) is None
                    or value['digest'] != _wire_digest(value['status_code'], value['headers'],
                        value['body'], value['nonce'], value['incarnation'])):
                return False
    except ValueError:
        return False
    return True


def _acceptance(frame):
    value = {'kind': 'accept', 'nonce': frame['nonce']}
    if frame['kind'] == 'registered-response-ready':
        value.update(incarnation=frame['incarnation'], digest=frame['digest'])
    return value


def _completion(frame):
    return dict(_acceptance(frame), kind='context-closed')


def _selected_credential(headers):
    from werkzeug.http import parse_cookie
    values = {name.lower(): content for name, content in headers}
    token = values.get('authorization', '')
    if token.startswith('Bearer '):
        token = token[7:].strip()
    if token:
        return token, 'header'
    token = parse_cookie(values.get('cookie', '')).get('session_token', '')
    return (token, 'cookie') if token else ('', None)


def _authentication_frame(frame, binding, headers):
    return (isinstance(frame, dict) and set(frame) == {'kind', 'nonce', 'incarnation',
            'operation_id', 'selected_token', 'credential_source'}
        and frame['kind'] == 'authenticate-bind'
        and isinstance(frame['nonce'], str) and _NONCE.fullmatch(frame['nonce']) is not None
        and frame['incarnation'] == binding.request_incarnation
        and frame['operation_id'] == binding.operation_id
        and (frame['selected_token'], frame['credential_source']) == _selected_credential(headers))


def _authentication_result(frame, value):
    return {key: frame[key] for key in ('nonce', 'incarnation', 'operation_id')} | {
        'kind': 'authentication-result', 'value': value}


class InsightsHTTPRunner(_PrewarmedInsightsProcess):
    """One prewarmed full-dispatch request and explicit in-context acceptance."""
    _BOOTSTRAP = b'CP-INSIGHTS-HTTP-4\n'
    _MAX_REPLY_FRAMES = 6  # guard, warm, authentication, response, context, EOF

    def __init__(self, configuration, *, startup_deadline):
        self._registry, self._outer_finishing = None, False
        super().__init__(configuration, startup_deadline=startup_deadline)
        try:
            self._registry._finish_startup(startup_deadline=startup_deadline)
        except BaseException as error:
            self._registry = getattr(error, 'cleanup_owner', None)
            try:
                self.close(deadline=startup_deadline)
            except Exception:
                self._kill()
            unavailable = PreparationUnavailable('HTTP outer control warmup unconfirmed')
            unavailable.cleanup_owner = self
            raise unavailable from None

    def _after_configuration_sent(self, configuration, startup_deadline):
        from src.services.owner_http_registry_runtime import OwnerHTTPRegistry
        try:
            self._registry = OwnerHTTPRegistry._begin_startup(self, configuration['database_url'],
                startup_deadline=startup_deadline)
        except BaseException as error:
            self._registry = getattr(error, 'cleanup_owner', None)
            raise

    def _shutdown(self, deadline):
        cleaned = super()._shutdown(deadline)
        registry = getattr(self, '_registry', None)
        if registry is not None and not registry._prepare_attempted:
            # Startup/idle failure only. A prepared or lost-prepare-ACK owner
            # must retain its independent sealer for normal finalization.
            controls_clean = registry.close(deadline=deadline)
            self.cleanup_confirmed = cleaned and controls_clean
            return self.cleanup_confirmed
        return cleaned

    def close(self, *, deadline):
        if self._registry is not None and not self._registry._original():
            # Never close/wait/kill streams belonging to a substituted owner.
            # The controller may reap ONLY its retained original handle and
            # must keep the resulting observation unconfirmed.
            if not self._outer_finishing:
                self._outer_finishing = True
                try:
                    self._registry.finish(deadline=deadline)
                finally:
                    self._outer_finishing = False
            return False
        cleaned = super().close(deadline=deadline)
        if not cleaned or self._outer_finishing or self._registry is None:
            return cleaned
        if not self._registry._prepare_attempted:
            return self._registry.close(deadline=deadline) and cleaned
        self._outer_finishing = True
        try:
            outcome = self._registry.finish(deadline=deadline)
            return outcome.cleanup_confirmed and cleaned
        finally:
            self._outer_finishing = False

    def _kill(self):
        registry = getattr(self, '_registry', None)
        if registry is not None and not registry._original():
            try:
                registry._process.kill()
            except OSError:
                pass
            return
        super()._kill()

    @staticmethod
    def _validate_configuration(configuration):
        from src.services.insights_http_app import validate_http_configuration
        validate_http_configuration(configuration)

    @staticmethod
    def _configuration_frame(configuration, startup_work_deadline):
        return {'configuration': configuration, 'startup_deadline': startup_work_deadline}

    def _spawn(self):
        return _spawn_worker()

    def request(self, *, method, headers, body, peer, deadline):
        if not isinstance(body, bytes) or len(body) > MAX_BODY_BYTES:
            raise ValueError('Invalid owned HTTP body')
        request = {'method': method, 'headers': _headers(headers, request=True),
            'body': base64.b64encode(body).decode('ascii'), 'peer': peer}
        validate_request(request)
        if not _valid_deadline(deadline, self.CLEANUP_SECONDS + 0.1):
            raise ValueError('Invalid owned HTTP budget')
        tail = min(2.25, max(self.CLEANUP_SECONDS, (deadline - monotonic()) * 0.15))
        work_deadline = deadline - tail
        native_deadline = deadline - min(1.75, tail * 0.6)
        if not self._ownership.acquire(blocking=False):
            raise PreparationUnavailable('Concurrent HTTP admission denied')
        attempted, accepted, value, lifetime = False, False, None, None
        try:
            if self._used or self._closed or not self._ready:
                raise PreparationUnavailable('HTTP worker is not available')
            from src.services.owner_http_registry_runtime import _binding_wire
            binding = self._registry.prepare(deadline=work_deadline)
            incarnation = binding.request_incarnation
            raw = self._encode({'op': 'http', 'request': request, 'deadline': work_deadline,
                'incarnation': incarnation, 'outer_binding': _binding_wire(binding)})
            self._used, self._ready = True, False
            self._arm_deadline(work_deadline)
            attempted = True
            self._send(raw, work_deadline)
            reply = self._receive(work_deadline)
            if isinstance(reply, dict) and reply.get('kind') == 'authenticate-bind':
                if method == 'OPTIONS' or not _authentication_frame(reply, binding, request['headers']):
                    raise PreparationUnavailable('Invalid owned authentication request')
                identity = self._registry.authenticate_and_bind(reply['selected_token'],
                    bind_for_ai=method == 'POST', deadline=work_deadline)
                self._send(self._encode(_authentication_result(reply, identity)), work_deadline)
                reply = self._receive(work_deadline)
            if not _valid_response(reply):
                raise PreparationUnavailable('Invalid owned HTTP response')
            # Fresh generation success needs the exact route claim and a live
            # final-disclosure guard, not merely a 2xx status. There
            # is deliberately no caller-controlled opt-in around this gate.
            registered = reply['kind'] == 'registered-response-ready'
            if registered and reply['incarnation'] != incarnation:
                raise PreparationUnavailable('Registered response incarnation changed')
            if method != 'OPTIONS' and reply['status_code'] < 400 and not registered:
                raise PreparationUnavailable('Registered response assurance is unavailable')
            if (method == 'OPTIONS' and reply['status_code'] < 400
                    and (reply['status_code'] not in (200, 204) or _body(reply['body']))):
                raise PreparationUnavailable('Invalid owned preflight response')
            self._send(self._encode(_acceptance(reply)), work_deadline)
            completed = self._receive(work_deadline)
            if completed != _completion(reply):
                raise PreparationUnavailable('HTTP context cleanup is unconfirmed')
            if self._process.wait(timeout=max(0, work_deadline - monotonic())) != 0:
                raise PreparationUnavailable('HTTP process exit is unconfirmed')
            accepted, value = True, {key: reply[key] for key in ('status_code', 'headers', 'body')}
        except Exception:
            accepted, value = False, None
        finally:
            if self._registry._original():
                self._shutdown(native_deadline)
            self._ownership.release()
            self._outer_finishing = True
            try:
                lifetime = self._registry.finish(deadline=deadline)
            except Exception:
                accepted, value = False, None
            finally:
                self._outer_finishing = False
        if (not self.local_exit_confirmed or not self.cleanup_confirmed or self._invalid.is_set()
                or self._expired.is_set() or monotonic() >= deadline
                or lifetime is None or lifetime.status != 'confirmed'):
            accepted, value = False, None
        cleaned = self.cleanup_confirmed and lifetime is not None and lifetime.cleanup_confirmed
        result = HTTPOutcome('response' if accepted else 'unconfirmed',
            'COMPLETED' if accepted else 'DEADLINE_OR_CONTROL', attempted,
            self.local_exit_confirmed, cleaned, value)
        if monotonic() >= deadline:
            return HTTPOutcome('unconfirmed', 'DEADLINE_OR_CLEANUP', attempted,
                self.local_exit_confirmed, cleaned)
        return result
