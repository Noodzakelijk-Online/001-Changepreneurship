"""Test-only isolated SDK transport; production worker has no endpoint override.

All SDK requests must match the fixed official origin/path. Only that request
is rewritten to this probe's loopback socket; no external transport fallback.
"""
import json
from pathlib import Path
import runpy
import socket
import sys
import time


def _install_transport(port, mode, marker):
    # Production imports the SDK only after its genuine guard, ready ACK,
    # received frame and validation. Keep test transport setup at that seam.
    import httpx

    real_client, real_transport = httpx.Client, httpx.HTTPTransport

    class LoopbackTransport(httpx.BaseTransport):
        def __init__(self):
            self.transport = real_transport(trust_env=False, retries=0)

        def handle_request(self, request):
            if (request.method != 'POST' or str(request.url) != 'https://api.groq.com/openai/v1/chat/completions'
                    or request.headers.get('authorization') != 'Bearer synthetic-native-worker-only'):
                raise RuntimeError('Unexpected offline probe request')
            if mode == 'sensitive-error':
                raise RuntimeError('synthetic-native-worker-only synthetic-private-content')
            url = request.url.copy_with(scheme='http', host='127.0.0.1', port=int(port))
            rewritten = httpx.Request(request.method, url, headers=request.headers,
                stream=request.stream, extensions=request.extensions)
            return self.transport.handle_request(rewritten)

        def close(self):
            self.transport.close()

    class OfflineClient(real_client):
        def __init__(self, *args, **kwargs):
            if kwargs.get('trust_env') is not False or 'transport' in kwargs:
                raise RuntimeError('Unexpected test client configuration')
            super().__init__(*args, **kwargs, transport=LoopbackTransport())

    httpx.Client = OfflineClient
    if mode == 'resolver':
        real_resolver = socket.getaddrinfo

        def blocked_resolver(host, *args, **kwargs):
            if host == '127.0.0.1':
                Path(marker).write_text('resolver-entered', encoding='ascii')
                time.sleep(10)
            return real_resolver(host, *args, **kwargs)

        socket.getaddrinfo = blocked_resolver


def main():
    worker, parent, port, mode, marker = sys.argv[1:]
    if mode == 'no-read':
        # A controlled IPC consumer that stops before reading a large frame.
        # This case proves pipe cleanup, not OS guard or SDK acceptance.
        assert sys.stdin.buffer.readline(16) == b'CP-AI-1\n'
        print(json.dumps({'kind': 'ready', 'version': 1}), flush=True)
        time.sleep(30)
        return 0
    sys.argv = [worker, parent]
    functions = runpy.run_path(worker, run_name='cp_native_worker_under_test')
    worker_main = functions['main']
    live = worker_main.__globals__  # run_path's returned dict may be a copy
    validate = live['validate_frame']

    def validated_transport(frame):
        result = validate(frame)  # invalid/absent input never imports HTTPX
        _install_transport(port, mode, marker)
        return result

    live['validate_frame'] = validated_transport
    if worker_main.__globals__['validate_frame'] is not validated_transport:
        raise RuntimeError('Offline transport hook is unconfirmed')
    code = worker_main()
    if mode == 'abnormal-exit':
        return 3
    if mode == 'extra-output':
        print(json.dumps({'kind': 'unexpected'}), flush=True)
    return code


if __name__ == '__main__':
    try:
        code = main()
    except BaseException:
        code = 2
    raise SystemExit(code)
