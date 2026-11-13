"""Tests for conditional weak ETag and 304 Not Modified support on Flask API reads."""
from flask import Flask, jsonify

from src.main import app as main_app
from src.main import apply_conditional_api_etag


def test_conditional_etag_returns_304_on_matching_if_none_match():
    probe_app = Flask('conditional-etag-probe')
    probe_app.after_request(apply_conditional_api_etag)

    @probe_app.get('/api/v1/probe')
    def _probe():
        response = jsonify({'success': True, 'data': {'value': 42}})
        response.headers['Cache-Control'] = 'private, no-store'
        return response

    client = probe_app.test_client()
    first = client.get('/api/v1/probe')
    assert first.status_code == 200
    assert first.headers['Cache-Control'] == 'private, no-store'
    etag = first.headers.get('ETag')
    assert etag and etag.startswith('W/"')

    second = client.get('/api/v1/probe', headers={'If-None-Match': etag})
    assert second.status_code == 304
    assert second.data == b''
    assert second.headers['ETag'] == etag
    assert second.headers['Cache-Control'] == 'private, no-store'

    mismatch = client.get('/api/v1/probe', headers={'If-None-Match': 'W/"different"'})
    assert mismatch.status_code == 200
    assert mismatch.get_json() == {'success': True, 'data': {'value': 42}}


def test_conditional_etag_skips_auth_and_health_endpoints():
    client = main_app.test_client()
    health = client.get('/api/health')
    assert health.status_code == 200
    assert 'ETag' not in health.headers
