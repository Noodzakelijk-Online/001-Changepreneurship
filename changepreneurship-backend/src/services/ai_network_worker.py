"""Standalone network-only worker. No application/ORM imports or endpoint override.

Run only through ai_native_runtime. Secret-free bootstrap precedes OS guard
acknowledgement; the single sensitive frame follows durable parent admission.
Isolation is lifetime/environment isolation, not a hostile-code sandbox.
"""
import ctypes
import json
import math
import os
import signal
import sys

MAX_REQUEST_BYTES = 1_048_576
MAX_RESPONSE_BYTES = 262_144


def emit(value):
    encoded = json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(',', ':')).encode('utf-8') + b'\n'
    if len(encoded) > MAX_RESPONSE_BYTES:
        raise ValueError('Response frame exceeds bound')
    sys.stdout.buffer.write(encoded)
    sys.stdout.buffer.flush()


def arm_parent_guard(expected_parent):
    if sys.platform == 'linux':
        library = ctypes.CDLL(None, use_errno=True)
        library.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
        library.prctl.restype = ctypes.c_int
        if library.prctl(1, signal.SIGKILL, 0, 0, 0) != 0 or os.getppid() != expected_parent:
            raise RuntimeError('Parent guard unavailable')
    elif sys.platform != 'win32':
        raise RuntimeError('Unsupported worker platform')
    # Windows parent has already assigned its non-inheritable kill-on-close
    # Job before writing bootstrap. The child cannot authorize that assignment.


def finite_number(value, minimum, maximum):
    return (not isinstance(value, bool) and isinstance(value, (int, float))
        and math.isfinite(value) and minimum <= value <= maximum)


def validate_frame(frame):
    if not isinstance(frame, dict) or set(frame) != {'api_key', 'request', 'remaining_seconds'}:
        raise ValueError('Invalid worker frame')
    key, request = frame['api_key'], frame['request']
    if (not isinstance(key, str) or not 1 <= len(key) <= 4096
            or any(ord(char) < 32 for char in key)):
        raise ValueError('Invalid provider key')
    if not finite_number(frame['remaining_seconds'], 0.001, 120):
        raise ValueError('Invalid remaining budget')
    if not isinstance(request, dict) or set(request) != {
        'model', 'messages', 'response_format', 'temperature', 'max_tokens', 'timeout',
    }:
        raise ValueError('Invalid provider request fields')
    if not isinstance(request['model'], str) or not 1 <= len(request['model']) <= 256:
        raise ValueError('Invalid model')
    if request['response_format'] != {'type': 'json_object'}:
        raise ValueError('Invalid response format')
    if not finite_number(request['temperature'], 0, 2) or not finite_number(request['timeout'], 0.001, 120):
        raise ValueError('Invalid provider limits')
    if type(request['max_tokens']) is not int or not 1 <= request['max_tokens'] <= 32768:
        raise ValueError('Invalid token limit')
    messages = request['messages']
    if not isinstance(messages, list) or not 1 <= len(messages) <= 32:
        raise ValueError('Invalid provider messages')
    total_content = 0
    for message in messages:
        if (not isinstance(message, dict) or set(message) != {'role', 'content'}
                or message['role'] not in ('system', 'user', 'assistant')
                or not isinstance(message['content'], str)):
            raise ValueError('Invalid provider message')
        total_content += len(message['content'])
        if total_content >= MAX_REQUEST_BYTES:
            raise ValueError('Provider messages exceed frame bound')
    return frame


def main():
    # A fresh pipe contains only this tiny secret-free bootstrap. No SDK import,
    # application credential or founder input is needed to arm the local guard.
    if len(sys.argv) != 2 or sys.stdin.buffer.readline(16) != b'CP-AI-1\n':
        return 2
    arm_parent_guard(int(sys.argv[1]))
    emit({'kind': 'ready', 'version': 1})
    raw = sys.stdin.buffer.readline(MAX_REQUEST_BYTES + 1)
    if not raw:
        return 0  # admission denied or bootstrap supervisor exited
    if len(raw) > MAX_REQUEST_BYTES or not raw.endswith(b'\n'):
        return 2
    frame = validate_frame(json.loads(raw.decode('utf-8', errors='strict')))
    # Never read a second request or accept SDK configuration from environment.
    import groq
    import httpx

    request = dict(frame['request'])
    request['timeout'] = min(request['timeout'], frame['remaining_seconds'])
    try:
        with groq.Groq(api_key=frame['api_key'], max_retries=0,
                base_url='https://api.groq.com',
                http_client=httpx.Client(trust_env=False)) as client:
            response = client.chat.completions.create(**request)
        content = response.choices[0].message.content
        if not isinstance(content, str) or response.usage is None:
            raise ValueError('Missing completion data')
        usage = (response.usage.prompt_tokens, response.usage.completion_tokens)
        if any(type(value) is not int or not 0 <= value <= 2**31 - 1 for value in usage):
            raise ValueError('Invalid completion usage')
        emit({'kind': 'response', 'content': content,
            'input_tokens': usage[0], 'output_tokens': usage[1]})
    except Exception:
        # A failure after possible POST is not proof of provider rejection.
        # Never emit exception text, SDK error bodies, headers or tracebacks.
        emit({'kind': 'unknown', 'code': 'sdk_error'})
    return 0


if __name__ == '__main__':
    try:
        result = main()
    except BaseException:
        result = 2  # no traceback; parent classifies attempted transmission
    raise SystemExit(result)
