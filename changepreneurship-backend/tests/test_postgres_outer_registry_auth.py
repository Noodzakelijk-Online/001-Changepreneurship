"""Real bounded scalar-authentication RPC; separate to retain120s node budget."""
from time import monotonic

import pytest

from src.services import owner_http_registry_runtime as runtime
from tests.test_postgres_ai_execution_registry import registry
from tests.test_postgres_owner_http_operation import _session
from tests.test_postgres_outer_registry_runtime import _controller, _row


@pytest.mark.parametrize('case', ['valid', 'unknown', 'expired', 'inactive', 'get', 'lost-ack'])
def test_real_registry_scalar_authentication_is_single_attempt_and_commit_before_ack(registry, monkeypatch, case):
    with _controller(registry, monkeypatch,
            fault='bind-ack' if case == 'lost-ack' else None) as (app, user_id, owner, control):
        token, session_id = _session(app, user_id, expired=case == 'expired', active=case != 'inactive')
        control.prepare(deadline=monotonic() + 2)
        if case == 'unknown':
            token = 'unknown-synthetic-token'
        if case == 'lost-ack':
            with pytest.raises(runtime.OuterRegistryUnavailable):
                control.authenticate_and_bind(token, bind_for_ai=True, deadline=monotonic() + 2)
        else:
            result = control.authenticate_and_bind(token, bind_for_ai=case != 'get', deadline=monotonic() + 2)
            expected = 200 if case in ('valid', 'get') else 401
            assert result == {'owner_id': user_id if expected == 200 else None,
                'session_id': session_id if expected == 200 else None, 'status_code': expected}
            assert token not in repr(result)
        assert owner._process.poll() is None
        assert _row(app, control)['owner'] == (user_id if case in ('valid', 'lost-ack') else None)
        with pytest.raises(runtime.OuterRegistryUnavailable):
            control.authenticate_and_bind(token, bind_for_ai=True, deadline=monotonic() + 2)
        with pytest.raises(runtime.OuterRegistryUnavailable):
            control.bind_owner(user_id, deadline=monotonic() + 2)
        assert control.finish(deadline=monotonic() + 4).status == 'confirmed'
