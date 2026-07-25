import builtins

import pytest

from src.models import external_connection


def test_production_refuses_plaintext_external_connection_tokens(monkeypatch):
    monkeypatch.setenv('FLASK_ENV', 'production')
    real_import = builtins.__import__

    def missing_cryptography(name, *args, **kwargs):
        if name.startswith('cryptography'):
            raise ImportError('simulated missing cryptography')
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, '__import__', missing_cryptography)

    with pytest.raises(RuntimeError, match='cryptography must be installed'):
        external_connection._get_fernet()
