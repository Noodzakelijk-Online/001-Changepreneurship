import sys
from types import SimpleNamespace

import src.utils.redis_client as redis_client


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
