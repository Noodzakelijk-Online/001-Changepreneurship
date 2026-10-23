"""Actual PG status projection, not proof of native process exit or cancellation."""
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
from time import monotonic, sleep

import pytest
from sqlalchemy import event, text

from src.models.assessment import User, UserSession, db
from src.models.credits import CreditLedgerEntry
from src.models.data_consent_log import CATEGORY_AI_PROCESSING, record_consent
from src.services import ai_execution_service as sdk
from src.services import owner_http_operation_service as outer
from tests.test_postgres_ai_execution_registry import registry
from tests.test_postgres_owner_http_operation import _session


@pytest.mark.parametrize('case', ['none', 'outer-active', 'outer-stopping',
    'sdk-prepared', 'sdk-stopping', 'sdk-exited-unknown', 'sdk-exited-raw-charge'])
def test_projection_preserves_lifetime_and_financial_uncertainty_without_writes(registry, case):
    from src.services.privacy_execution_status import read_privacy_state
    app, prepare = registry
    owner, claim, entry, _ = prepare(create_execution=case.startswith('sdk-'))
    token, session_id = _session(app, owner)
    with app.app_context():
        if case.startswith('outer-'):
            authority = outer.new_operation_authority()
            assert outer.prepare_operation(authority)
            assert outer.bind_owner(authority.binding, owner)
        if case in ('outer-stopping', 'sdk-stopping'):
            record_consent(owner, CATEGORY_AI_PROCESSING, False)
            db.session.commit()
        if case.startswith('sdk-exited-'):
            assert sdk.admit_execution(owner, claim)
            # Trusted SQL fixture transition for projection testing only.
            # Actual native lifetime evidence is covered by separate probes.
            sdk.record_observed_local_exit(owner, claim,
                'UNKNOWN' if case.endswith('unknown') else 'SUCCEEDED', input_attempted=True)
        db.session.rollback()
        writes = []
        from sqlalchemy import event

        def reject_writes(_connection, _cursor, statement, _parameters, _context, _many):
            if statement.lstrip().split(' ', 1)[0].upper() in {'INSERT', 'UPDATE', 'DELETE'}:
                writes.append(statement.split(' ', 1)[0])

        event.listen(db.engine, 'before_cursor_execute', reject_writes)
        try:
            result = read_privacy_state(owner, session_id, token, include_consent=True)
        finally:
            event.remove(db.engine, 'before_cursor_execute', reject_writes)
        local = case in ('outer-active', 'outer-stopping', 'sdk-prepared', 'sdk-stopping')
        unresolved = case.startswith('sdk-')
        assert result['execution'] == {
            'version': 1,
            'state': 'confirmation_pending' if local else 'outcome_pending' if unresolved else 'no_execution_blocker',
            'local_execution_pending': local,
            'local_stop_pending': case in ('outer-stopping', 'sdk-stopping'),
            'reconciliation_pending': unresolved,
            'remote_cancellation_confirmed': False,
        }
        assert writes == [] and not db.session().in_transaction()
        assert result['consent'][CATEGORY_AI_PROCESSING] is (case not in ('outer-stopping', 'sdk-stopping'))
        wire = str(result)
        assert token not in wire
        assert set(result) == {'execution', 'consent'}
        if claim is not None:
            assert claim.execution_id not in wire and claim.token not in wire
        assert db.session.get(CreditLedgerEntry, entry).status == 'CHARGED'


@pytest.mark.parametrize('case', ['wrong-owner', 'wrong-session', 'expired', 'inactive'])
def test_projection_rechecks_exact_authenticated_session(registry, case):
    from src.services.privacy_execution_status import PrivacyStatusUnauthorized, read_privacy_state
    app, prepare = registry
    owner, _, _, _ = prepare(create_execution=False)
    token, session_id = _session(app, owner)
    other, _, _, _ = prepare(create_execution=False)
    _, other_session = _session(app, owner)
    with app.app_context():
        if case in ('expired', 'inactive'):
            session = db.session.get(UserSession, session_id)
            if case == 'expired':
                session.expires_at = datetime.utcnow() - timedelta(seconds=1)
            else:
                session.is_active = False
            db.session.commit()
        with pytest.raises(PrivacyStatusUnauthorized):
            read_privacy_state(other if case == 'wrong-owner' else owner,
                other_session if case == 'wrong-session' else session_id, token)
        assert not db.session().in_transaction()


def test_other_owners_uncertainty_is_not_disclosed(registry):
    from src.services.privacy_execution_status import read_privacy_state
    app, prepare = registry
    prepare()
    owner, _, _, _ = prepare(create_execution=False)
    token, session_id = _session(app, owner)
    with app.app_context():
        result = read_privacy_state(owner, session_id, token)
        assert set(result) == {'execution'}
        assert result['execution']['state'] == 'no_execution_blocker'
        assert result['execution']['reconciliation_pending'] is False


def test_projection_refuses_an_existing_transaction_without_rolling_it_back(registry):
    from src.services.privacy_execution_status import PrivacyStatusUnavailable, read_privacy_state
    app, prepare = registry
    owner, _, _, _ = prepare(create_execution=False)
    token, session_id = _session(app, owner)
    with app.app_context():
        db.session.execute(text('SELECT 1'))
        with pytest.raises(PrivacyStatusUnavailable, match='handoff required'):
            read_privacy_state(owner, session_id, token)
        assert db.session().in_transaction()
        db.session.rollback()


@pytest.mark.parametrize('failure', ['query', 'rollback', 'budget'])
def test_projection_failure_never_becomes_a_clear_status(registry, monkeypatch, failure):
    from src.services import privacy_execution_status as status
    app, prepare = registry
    owner, _, _, _ = prepare(create_execution=False)
    token, session_id = _session(app, owner)
    with app.app_context():
        if failure == 'query':
            def fail_query(*_args, **_kwargs):
                raise RuntimeError('synthetic-private-database-detail')
            monkeypatch.setattr(status, 'lock_user_erasure_fences', fail_query)
        elif failure == 'rollback':
            original = db.session().rollback
            failed = False

            def fail_first_rollback():
                nonlocal failed
                if not failed:
                    failed = True
                    raise RuntimeError('synthetic-private-cleanup-detail')
                original()
            monkeypatch.setattr(db.session(), 'rollback', fail_first_rollback)
        else:
            # Exhaust the absolute budget between setting SQL limits and work.
            moments = iter([0.0, 0.0, 3.0])
            monkeypatch.setattr(status, 'monotonic', lambda: next(moments, 3.0))
        with pytest.raises(status.PrivacyStatusUnavailable) as caught:
            status.read_privacy_state(owner, session_id, token)
        assert str(caught.value) == 'Privacy status unavailable'
        assert not db.session().in_transaction()


def test_expiry_during_status_queries_is_rechecked_before_disclosure(registry):
    from src.services.privacy_execution_status import PrivacyStatusUnauthorized, read_privacy_state
    app, prepare = registry
    owner, _, _, _ = prepare(create_execution=False)
    token, session_id = _session(app, owner)
    with app.app_context():
        selected = db.session.get(UserSession, session_id)
        selected.expires_at = datetime.utcnow() + timedelta(milliseconds=100)
        db.session.commit()
        waited = False

        def delay_after_session_read(_conn, _cursor, statement, *_args):
            nonlocal waited
            if not waited and 'owner_http_operation' in statement:
                waited = True
                sleep(0.15)

        event.listen(db.engine, 'before_cursor_execute', delay_after_session_read)
        try:
            with pytest.raises(PrivacyStatusUnauthorized):
                read_privacy_state(owner, session_id, token)
        finally:
            event.remove(db.engine, 'before_cursor_execute', delay_after_session_read)
        assert waited and not db.session().in_transaction()


def test_actual_owner_lock_timeout_fails_closed_and_releases_transaction(registry):
    from src.services.privacy_execution_status import PrivacyStatusUnavailable, read_privacy_state
    app, prepare = registry
    owner, _, _, _ = prepare(create_execution=False)
    token, session_id = _session(app, owner)

    def read():
        with app.app_context():
            started = monotonic()
            with pytest.raises(PrivacyStatusUnavailable):
                read_privacy_state(owner, session_id, token)
            assert not db.session().in_transaction()
            return monotonic() - started

    with ThreadPoolExecutor(max_workers=1) as worker:
        with app.app_context():
            db.session.query(User.id).filter_by(id=owner).with_for_update().one()
            try:
                elapsed = worker.submit(read).result(timeout=5)
            finally:
                db.session.rollback()
        assert elapsed < 2, 'Status query exceeded its bounded SQL wait budget'


@pytest.mark.parametrize('surface', ['execution', 'consent'])
@pytest.mark.parametrize('case', ['valid', 'missing', 'expired', 'unavailable', 'unauthorized', 'cleanup-failed'])
def test_authenticated_routes_keep_private_no_store_and_never_expose_failure_details(
        registry, monkeypatch, surface, case):
    from src.routes.privacy import privacy_bp
    from src.routes.safety import safety_bp
    from src.services import privacy_execution_status as status
    app, prepare = registry
    app.register_blueprint(privacy_bp, url_prefix='/api/v1')
    app.register_blueprint(safety_bp, url_prefix='/api/v1')
    owner, _, _, _ = prepare(create_execution=False)
    other, _, _, _ = prepare()
    token, session_id = _session(app, owner, expired=case == 'expired')
    if case in ('unavailable', 'unauthorized', 'cleanup-failed'):
        def fail_projection(*_args, **_kwargs):
            if case == 'unauthorized':
                raise status.PrivacyStatusUnauthorized('synthetic-private-auth-detail')
            raise status.PrivacyStatusUnavailable('synthetic-private-database-detail')
        monkeypatch.setattr(status, 'read_privacy_state', fail_projection)
    endpoint = '/api/v1/privacy/execution-status' if surface == 'execution' else '/api/v1/consent/status'
    # Query-string owner/session IDs are never an authority or an input.
    endpoint += f'?user_id={other}&session_id={session_id + 1}'
    headers = {} if case == 'missing' else {'Authorization': f'Bearer {token}'}
    with app.app_context():
        original = db.session.rollback
        if case == 'cleanup-failed':
            calls = 0

            def cleanup_fails_after_auth_handoff():
                nonlocal calls
                calls += 1
                if calls > 1:
                    raise RuntimeError('synthetic-private-rollback-detail')
                original()
            monkeypatch.setattr(db.session, 'rollback', cleanup_fails_after_auth_handoff)
        try:
            response = app.test_client().get(endpoint, headers=headers)
        finally:
            monkeypatch.setattr(db.session, 'rollback', original)
            db.session.rollback()
        expected = 200 if case == 'valid' else 503 if case in ('unavailable', 'cleanup-failed') else 401
        assert response.status_code == expected
        assert response.headers['Cache-Control'] == 'private, no-store'
        wire = response.get_data(as_text=True)
        assert token not in wire and 'synthetic-private-' not in wire
        if case == 'valid':
            assert response.json['execution']['state'] == 'no_execution_blocker'
            if surface == 'consent':
                assert response.json['user_id'] == owner
        else:
            assert 'execution' not in response.json


@pytest.mark.parametrize('lifetime', ['sdk', 'outer'])
def test_actual_consent_commit_and_readback_never_turn_stop_intent_into_confirmed_exit(registry, lifetime):
    from src.routes.safety import safety_bp
    app, prepare = registry
    app.register_blueprint(safety_bp, url_prefix='/api/v1')
    owner, claim, entry, _ = prepare(create_execution=lifetime == 'sdk')
    token, _ = _session(app, owner)
    if lifetime == 'outer':
        with app.app_context():
            authority = outer.new_operation_authority()
            assert outer.prepare_operation(authority)
            assert outer.bind_owner(authority.binding, owner)
    client = app.test_client()
    headers = {'Authorization': f'Bearer {token}'}
    assert client.post('/api/v1/consent/revoke', headers=headers,
        json={'categories': [CATEGORY_AI_PROCESSING]}).status_code == 200
    status = client.get('/api/v1/consent/status', headers=headers)
    assert status.status_code == 200
    assert status.json['consent'][CATEGORY_AI_PROCESSING]['granted'] is False
    assert status.json['execution']['local_execution_pending'] is True
    assert status.json['execution']['local_stop_pending'] is True
    assert status.json['execution']['remote_cancellation_confirmed'] is False
    assert client.post('/api/v1/consent/grant', headers=headers,
        json={'categories': [CATEGORY_AI_PROCESSING]}).status_code == 201
    status = client.get('/api/v1/consent/status', headers=headers)
    assert status.json['consent'][CATEGORY_AI_PROCESSING]['granted'] is True
    assert status.json['execution']['local_stop_pending'] is True
    with app.app_context():
        if claim:
            assert sdk.admit_execution(owner, claim) is False
        assert db.session.get(CreditLedgerEntry, entry).status == 'CHARGED'
