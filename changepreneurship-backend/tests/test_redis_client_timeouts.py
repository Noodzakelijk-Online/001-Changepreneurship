import sys
from types import SimpleNamespace

import src.utils.redis_client as redis_client
from src.services import insights_report_service


def test_redis_client_uses_bounded_network_timeouts(monkeypatch):
    calls = {}

    class Client:
        def ping(self):
            calls['pinged'] = True

    class Redis:
        @staticmethod
        def from_url(url, **kwargs):
            calls['url'] = url
            calls['kwargs'] = kwargs
            return Client()

    monkeypatch.setenv('REDIS_URL', 'redis://cache.example.test:6379/0')
    monkeypatch.setitem(sys.modules, 'redis', SimpleNamespace(Redis=Redis))
    monkeypatch.setattr(redis_client, '_redis_client', None)

    client = redis_client.get_redis_client()

    assert isinstance(client, Client)
    assert calls['pinged'] is True
    assert calls['kwargs']['socket_connect_timeout'] == 3
    assert calls['kwargs']['socket_timeout'] == 6
    assert calls['kwargs']['decode_responses'] is True


def test_insights_cache_reuses_the_bounded_shared_redis_client(monkeypatch):
    bounded_client = object()
    calls = []
    monkeypatch.setattr(
        insights_report_service,
        'get_redis_client',
        lambda: calls.append('get') or bounded_client,
    )
    service = insights_report_service.InsightsReportService()

    assert service._get_redis() is bounded_client
    assert service._get_redis() is bounded_client
    assert calls == ['get']


def test_session_cache_delete_is_best_effort(monkeypatch):
    deleted = []

    class AvailableRedis:
        def delete(self, key):
            deleted.append(key)
            return 0

    monkeypatch.setattr(redis_client, 'get_redis', lambda: AvailableRedis())
    assert redis_client.delete_session_cache('token-value') is True
    assert deleted == ['session:token-value']

    class UnavailableRedis:
        def delete(self, _key):
            raise RuntimeError('cache unavailable')

    monkeypatch.setattr(redis_client, 'get_redis', lambda: UnavailableRedis())
    assert redis_client.delete_session_cache('token-value') is False
