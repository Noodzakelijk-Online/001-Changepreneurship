"""Real-PG publication authorization; Redis is an explicit protocol double.

Trusted local-exit metadata is seeded, not represented as SDK/process proof.
The baseline adapter exercises legacy publication to expose the missing guard;
it is not a fallback supported by production's new registered entrypoints.
"""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from hashlib import sha256
import json
from threading import Event
from time import monotonic, sleep, time
from uuid import uuid4

import pytest
from flask import Flask
from sqlalchemy import text

from src.models.ai_execution import AIExecution
from src.models.assessment import User, db
from src.models.credits import CreditLedgerEntry
from src.models.data_consent_log import CATEGORY_AI_PROCESSING, CATEGORY_SENSITIVE, record_consent
from src.routes import ai_routes
from src.services import ai_execution_service as executions, credit_service
from src.services.ai_execution_errors import AIExecutionUncertain
from src.services.insights_report_service import InsightsReportService
from tests.concurrency_probe import hold_concurrency_boundary, wait_for_concurrency_boundary
from tests.test_insights_provider_failure import _FakeRedis, _valid_cached_report
from tests.test_postgres_ai_execution_registry import registry
from tests.test_postgres_registered_insights_service import _setup


def _ready(registry, monkeypatch):
    app, service, prompt, owner, entry = _setup(registry, monkeypatch)
    redis = _FakeRedis()
    monkeypatch.setattr(service, '_get_redis', lambda: redis)
    report = _valid_cached_report(service.groq_model)
    with app.app_context():
        attempt = ai_routes._insights_attempt_key(service, owner, prompt)
        claim = executions.prepare_execution(owner, entry, attempt, str(uuid4()))
        assert executions.admit_execution(owner, claim)
        # Authorization fixture only. Genuine native evidence has its own suite.
        executions.record_observed_local_exit(owner, claim, 'SUCCEEDED')
        assert credit_service.settle_quote(entry, owner, 0.10, 5, 5,
            reconciliation_attempt_key=attempt,
            reconciliation_result_digest=ai_routes._insights_report_digest(report),
            reconciliation_publication_lease_expires_at=int(time()) + 60,
            execution_claim=claim)
        db.session.rollback()  # explicit receipt read/autobegin handoff
    return app, service, prompt, owner, entry, attempt, claim, report, redis


def _operation(fixture, operation, *, claim='original', report=None):
    _, service, prompt, owner, entry, _, original, expected, _ = fixture
    claim = original if claim == 'original' else claim
    report = expected if report is None else report
    name = ('publish_registered_cached_report' if operation == 'publish'
        else 'verify_registered_cached_report')
    method = getattr(service, name, None)
    if method is None:
        # RED reaches existing cache behavior, not AttributeError/unknown kwargs.
        confirmed = (service.publish_cached_report(owner, prompt, report)
            if operation == 'publish' else service.get_cached_report(owner, prompt) == report)
        return 'confirmed' if confirmed else 'unconfirmed'
    return method(owner, prompt, report, reservation_id=entry, execution_claim=claim).status


def _cache(fixture):
    _, service, prompt, owner, _, _, _, _, redis = fixture
    return redis, service._cache_key(owner, prompt)


@pytest.mark.parametrize('operation', ['publish', 'verify'])
@pytest.mark.parametrize('invalid', ['missing', 'token', 'foreign', 'rekey', 'request',
    'digest', 'raw', 'refunded', 'expired', 'no-lease', 'stop', 'revoke-ai',
    'revoke-sensitive', 'tombstone', 'unknown', 'category', 'action', 'calculation',
    'prompt', 'model', 'report'])
def test_registered_cache_rejects_unowned_or_unsettled_authority(registry, monkeypatch, operation, invalid):
    fixture = _ready(registry, monkeypatch)
    app, service, prompt, owner, entry, attempt, claim, report, redis = fixture
    supplied = claim
    if invalid == 'missing':
        supplied = None
    elif invalid == 'token':
        supplied = executions.ExecutionClaim(claim.execution_id, 'x' * 43)
    elif invalid == 'foreign':
        supplied = registry[1]()[1]
    with app.app_context():
        row = db.session.get(CreditLedgerEntry, entry)
        execution = db.session.get(AIExecution, claim.execution_id)
        if invalid == 'rekey':
            execution.executor_claim_hash = sha256(b'x' * 43).hexdigest()
        elif invalid == 'request':
            row.description = credit_service._attempt_reconciliation_description('changed-request',
                ai_routes._insights_report_digest(report), int(time()) + 60)
        elif invalid == 'digest':
            row.description = credit_service._attempt_reconciliation_description(attempt, 'f' * 64, int(time()) + 60)
        elif invalid == 'raw':
            row.description = attempt
        elif invalid == 'refunded':
            assert credit_service.refund(entry, owner, execution_claim=claim)
        elif invalid in ('expired', 'no-lease'):
            marker = credit_service._attempt_reconciliation_description(attempt, ai_routes._insights_report_digest(report))
            row.description = marker + (':' + str(int(time()) - 1) if invalid == 'expired' else '')
        elif invalid == 'stop':
            execution.stop_requested_at = execution.local_exit_confirmed_at
        elif invalid.startswith('revoke-'):
            record_consent(owner, CATEGORY_AI_PROCESSING if invalid == 'revoke-ai' else CATEGORY_SENSITIVE, False)
        elif invalid == 'tombstone':
            db.session.get(User, owner).password_hash = 'DELETED'
        elif invalid == 'unknown':
            execution.provider_outcome = 'UNKNOWN'
        elif invalid == 'category':
            row.category = 'OUTREACH'
        elif invalid == 'action':
            row.action_type = 'other-action'
        elif invalid == 'calculation':
            row.calculation_version = 'legacy'
        db.session.commit()
        before = db.session.get(CreditLedgerEntry, entry).to_dict()
        db.session.rollback()
        if invalid == 'prompt':
            fixture = (*fixture[:2], prompt._replace(user='changed-private-prompt'), *fixture[3:])
        elif invalid == 'model':
            service.groq_model = 'changed-model'
        elif invalid == 'report':
            report['generated_at'] = '2026-01-01T00:00:00+00:00'
        if operation == 'verify':
            _, key = _cache(fixture)
            redis.setex(key, 60, json.dumps(report))
        assert _operation(fixture, operation, claim=supplied) == 'denied'
        db.session.remove()
        assert db.session.get(CreditLedgerEntry, entry).to_dict() == before
        if operation == 'publish':
            assert redis._values == {}


@pytest.mark.parametrize('operation', ['publish', 'verify'])
def test_registered_cache_confirms_exact_settled_report_without_serializing_claim(registry, monkeypatch, operation):
    fixture = _ready(registry, monkeypatch)
    app, service, prompt, owner, entry, _, claim, report, redis = fixture
    _, key = _cache(fixture)
    if operation == 'verify':
        redis.setex(key, 60, json.dumps(report))
    with app.app_context():
        assert _operation(fixture, operation) == 'confirmed'
        assert not db.session().in_transaction()
        assert json.loads(redis.get(key)) == report
        assert claim.token not in redis.get(key)
        assert claim.execution_id not in redis.get(key)
        row = db.session.get(CreditLedgerEntry, entry)
        assert row.status == 'CHARGED' and credit_service._parse_attempt_reconciliation_description(row.description)


@pytest.mark.parametrize('operation', ['publish', 'verify'])
@pytest.mark.parametrize('transaction', ['read-only', 'dirty', 'flushed'])
def test_registered_cache_never_ends_an_existing_parent_transaction(registry, monkeypatch, operation, transaction):
    fixture = _ready(registry, monkeypatch)
    app, _, _, owner, _, _, _, _, _ = fixture
    with app.app_context():
        user = db.session.get(User, owner)
        original = user.email
        if transaction != 'read-only':
            user.email = 'synthetic-uncommitted-publication@example.test'
            if transaction == 'flushed':
                db.session.flush()
        active = db.session().get_transaction()
        with pytest.raises(ValueError, match='transaction handoff'):
            _operation(fixture, operation)
        assert db.session().get_transaction() is active and active.is_active
        assert user.email == (original if transaction == 'read-only' else 'synthetic-uncommitted-publication@example.test')
        db.session.rollback()


@pytest.mark.parametrize('mode', ['write-lost-ack', 'write-unavailable', 'fenced', 'changed-cache', 'equivalent-json'])
def test_registered_cache_ambiguous_write_uses_exact_fenced_readback(registry, monkeypatch, mode):
    fixture = _ready(registry, monkeypatch)
    app, service, _, owner, _, _, _, report, redis = fixture
    original = redis.eval

    def controlled_eval(script, count, *args):
        if 'SETEX' in script:
            if mode == 'fenced':
                redis.set('insights:erasure:' + str(owner), '1')
                return original(script, count, *args)
            if mode == 'write-lost-ack':
                original(script, count, *args)
            elif mode in ('changed-cache', 'equivalent-json'):
                changed = deepcopy(report)
                if mode == 'changed-cache':
                    changed['generated_at'] = '2026-01-01T00:00:00+00:00'
                else:
                    # Python compares False == 0, but these are not the same
                    # JSON/schema or settled payload digest.
                    changed['readiness']['unlocked'] = 0
                redis.setex(args[1], 60, json.dumps(changed))
            raise ConnectionError('synthetic-redis-ack-loss')
        return original(script, count, *args)

    monkeypatch.setattr(redis, 'eval', controlled_eval)
    with app.app_context():
        assert _operation(fixture, 'publish') == ('confirmed' if mode == 'write-lost-ack' else 'unconfirmed')
        assert not db.session().in_transaction()


@pytest.mark.parametrize('operation', ['publish', 'verify'])
def test_registered_cache_never_confirms_after_actual_postgres_backend_loss(registry, monkeypatch, operation):
    fixture = _ready(registry, monkeypatch)
    app, _, _, _, _, _, _, report, redis = fixture
    original = redis.eval
    _, key = _cache(fixture)
    redis.setex(key, 60, json.dumps(report))
    killed = False

    def disconnect(script, count, *args):
        nonlocal killed
        if not killed:
            killed = True
            pid = db.session.execute(text('SELECT pg_backend_pid()')).scalar_one()
            with app.app_context():
                assert db.session.execute(text('SELECT pg_terminate_backend(:pid)'), {'pid': pid}).scalar_one()
                db.session.commit()
        return original(script, count, *args)

    monkeypatch.setattr(redis, 'eval', disconnect)
    with app.app_context():
        with pytest.raises(AIExecutionUncertain):
            _operation(fixture, operation)
        assert killed
        # A Redis value may exist; it is never sufficient financial authority.
        assert redis.get(key) is not None
        db.session.remove()
        row = db.session.get(CreditLedgerEntry, fixture[4])
        assert row.status == 'CHARGED' and credit_service._parse_attempt_reconciliation_description(row.description)


def test_registered_cache_guard_serializes_real_consent_revocation(registry, monkeypatch):
    fixture = _ready(registry, monkeypatch)
    app, _, _, owner, _, _, _, _, redis = fixture
    reached, release = Event(), Event()
    original = redis.eval
    pids = {}

    def held_eval(script, count, *args):
        if 'SETEX' in script:
            pids['publisher'] = db.session.execute(text('SELECT pg_backend_pid()')).scalar_one()
            reached.set()
            hold_concurrency_boundary(release, name='registered-cache-write', timeout=10)
        return original(script, count, *args)

    monkeypatch.setattr(redis, 'eval', held_eval)

    def publish():
        with app.app_context():
            return _operation(fixture, 'publish')

    def revoke():
        with app.app_context():
            pids['revoker'] = db.session.execute(text('SELECT pg_backend_pid()')).scalar_one()
            record_consent(owner, CATEGORY_AI_PROCESSING, False)
            db.session.commit()
            return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        publisher = pool.submit(publish)
        try:
            wait_for_concurrency_boundary(reached, publisher, name='registered-cache-write', timeout=10)
            revoker = pool.submit(revoke)
            blocked = False
            until = monotonic() + 10
            while monotonic() < until:
                with app.app_context():
                    if 'revoker' in pids:
                        blockers = db.session.execute(text('SELECT pg_blocking_pids(:pid)'), {'pid': pids['revoker']}).scalar_one()
                        blocked = pids['publisher'] in blockers
                if blocked:
                    break
                sleep(0.02)
            assert blocked, 'Actual PG publisher/revoker lock dependency was not observed'
        finally:
            release.set()
        assert publisher.result(timeout=20) == 'confirmed'
        assert revoker.result(timeout=20) is True
    with app.app_context():
        assert _operation(fixture, 'verify') == 'denied'


@pytest.mark.parametrize('mutation', ['bool-int', 'int-float'])
def test_registered_cache_verification_compares_canonical_digest_not_python_equality(registry, monkeypatch, mutation):
    fixture = _ready(registry, monkeypatch)
    app, _, _, _, _, _, _, report, redis = fixture
    changed = deepcopy(report)
    if mutation == 'bool-int':
        changed['readiness']['unlocked'] = 0
    else:
        changed['entrepreneur']['score'] = float(changed['entrepreneur']['score'])
    assert changed == report  # the old Python comparison is not exact JSON
    assert ai_routes._insights_report_digest(changed) != ai_routes._insights_report_digest(report)
    _, key = _cache(fixture)
    redis.setex(key, 60, json.dumps(changed))
    with app.app_context():
        assert _operation(fixture, 'verify') == 'unconfirmed'


def test_registered_cache_never_confirms_a_lease_that_expires_during_redis_io(registry, monkeypatch):
    fixture = _ready(registry, monkeypatch)
    app, _, _, _, entry, _, _, _, redis = fixture
    with app.app_context():
        expiry = credit_service._parse_attempt_reconciliation_description(
            db.session.get(CreditLedgerEntry, entry).description)[2]
        db.session.rollback()
        original = redis.eval

        def expired_after_write(script, count, *args):
            observed = original(script, count, *args)
            if 'SETEX' in script:
                # Controlled clock advance; no sleep or increased deadline.
                monkeypatch.setattr(credit_service.time, 'time', lambda: expiry + 1)
            return observed

        monkeypatch.setattr(redis, 'eval', expired_after_write)
        with pytest.raises(AIExecutionUncertain):
            _operation(fixture, 'publish')
        assert not db.session().in_transaction()


def test_registered_cache_observation_is_private_and_requires_explicit_status(registry, monkeypatch):
    fixture = _ready(registry, monkeypatch)
    app, service, prompt, owner, entry, _, claim, report, _ = fixture
    with app.app_context():
        observation = service.publish_registered_cached_report(owner, prompt, report,
            reservation_id=entry, execution_claim=claim)
        assert observation.status == 'confirmed'
        with pytest.raises(TypeError):
            bool(observation)
        with pytest.raises(TypeError):
            Flask('registered-cache-json').json.dumps(observation)
        with pytest.raises(AttributeError):
            observation.status = 'confirmed'


@pytest.mark.parametrize('operation', ['publish', 'verify'])
@pytest.mark.parametrize('replacement', ['raw-commit', 'raw-rollback',
    'raw-commit-idle', 'raw-rollback-idle',
    'connection-rebegin', 'session-rebegin', 'invalidate'])
def test_registered_cache_never_refences_a_replaced_database_transaction(
        registry, monkeypatch, record_property, operation, replacement):
    fixture = _ready(registry, monkeypatch)
    app, _, _, _, entry, _, _, report, redis = fixture
    _, key = _cache(fixture)
    redis.setex(key, 60, json.dumps(report))
    original_eval = redis.eval
    original_state = credit_service._registered_publication_state
    state_calls = []
    replaced = []

    def observe_state(*args, **kwargs):
        state_calls.append(True)
        return original_state(*args, **kwargs)

    def replace_transaction(script, count, *args):
        if not replaced:
            replaced.append(True)
            session = db.session()
            connection = session.connection()
            session_transaction = session.get_transaction()
            root_transaction = connection.get_transaction()
            identity = connection.execute(text(
                'SELECT pg_backend_pid(), pg_current_xact_id()::text')).one()
            if replacement.startswith('raw-'):
                driver = connection.connection.driver_connection
                if replacement.startswith('raw-commit'):
                    driver.commit()
                else:
                    driver.rollback()
                # Same SQLAlchemy identities, same backend and INTRANS state:
                # only the database transaction identity exposes lost locks.
                assert session.get_transaction() is session_transaction
                assert connection.get_transaction() is root_transaction
                assert session_transaction.is_active and root_transaction.is_active
                if replacement.endswith('-idle'):
                    assert driver.info.transaction_status.name == 'IDLE'
                else:
                    with driver.cursor() as cursor:
                        cursor.execute('BEGIN')
                        cursor.execute('SELECT pg_backend_pid(), pg_current_xact_id()::text')
                        changed = cursor.fetchone()
                    assert changed[0] == identity[0] and changed[1] != identity[1]
                    assert driver.info.transaction_status.name == 'INTRANS'
            elif replacement == 'connection-rebegin':
                connection.commit()
                connection.begin()
                assert session.get_transaction() is session_transaction
                assert connection.get_transaction() is not root_transaction
            elif replacement == 'session-rebegin':
                session.rollback()
                session.begin()
                assert session.get_transaction() is not session_transaction
            else:
                connection.invalidate()
                assert connection.invalidated
        return original_eval(script, count, *args)

    monkeypatch.setattr(credit_service, '_registered_publication_state', observe_state)
    monkeypatch.setattr(redis, 'eval', replace_transaction)
    with app.app_context():
        before = db.session.get(CreditLedgerEntry, entry).to_dict()
        db.session.rollback()
        with pytest.raises(AIExecutionUncertain):
            _operation(fixture, operation)
        record_property('authorization_queries', len(state_calls))
        assert replaced == [True]
        # Never reacquire owner/execution/ledger locks after losing the guard.
        assert len(state_calls) == 1
        assert not db.session().in_transaction()
        db.session.remove()
        row = db.session.get(CreditLedgerEntry, entry)
        assert row.to_dict() == before
        assert row.status == 'CHARGED'
        assert credit_service._parse_attempt_reconciliation_description(row.description)
        # A Redis value is possible; loss of SQL authority is not a refund or
        # evidence of non-publication, and must not erase the settled marker.
        assert redis.get(key) is not None


@pytest.mark.parametrize('operation', ['publish', 'verify'])
@pytest.mark.parametrize('completion', ['commit', 'rollback'])
def test_registered_cache_checks_server_transaction_after_final_authorization(
        registry, monkeypatch, operation, completion):
    fixture = _ready(registry, monkeypatch)
    app, _, _, _, entry, _, _, report, redis = fixture
    _, key = _cache(fixture)
    redis.setex(key, 60, json.dumps(report))
    original = credit_service._registered_publication_state
    calls = []

    def finish_after_authorization(*args, **kwargs):
        allowed = original(*args, **kwargs)
        calls.append(True)
        if len(calls) == 2:
            assert allowed
            connection = db.session().connection()
            identity = connection.execute(text(
                'SELECT pg_backend_pid(), pg_current_xact_id()::text')).one()
            driver = connection.connection.driver_connection
            if completion == 'commit':
                driver.commit()
            else:
                driver.rollback()
            with driver.cursor() as cursor:
                cursor.execute('BEGIN')
                cursor.execute('SELECT pg_backend_pid(), pg_current_xact_id()::text')
                changed = cursor.fetchone()
            assert changed[0] == identity[0] and changed[1] != identity[1]
        return allowed

    monkeypatch.setattr(credit_service, '_registered_publication_state', finish_after_authorization)
    with app.app_context():
        before = db.session.get(CreditLedgerEntry, entry).to_dict()
        db.session.rollback()
        with pytest.raises(AIExecutionUncertain):
            _operation(fixture, operation)
        assert len(calls) == 2
        assert not db.session().in_transaction()
        db.session.remove()
        assert db.session.get(CreditLedgerEntry, entry).to_dict() == before


@pytest.mark.parametrize('operation', ['publish', 'verify'])
@pytest.mark.parametrize('replacement', ['raw-rebegin', 'session-rebegin'])
@pytest.mark.parametrize('when', ['before-state', 'after-state'])
def test_registered_cache_captures_authority_before_initial_state_query(
        registry, monkeypatch, operation, replacement, when):
    fixture = _ready(registry, monkeypatch)
    app, _, _, _, entry, _, _, report, redis = fixture
    _, key = _cache(fixture)
    redis.setex(key, 60, json.dumps(report))
    original, calls = credit_service._registered_publication_state, []

    def replace():
        session = db.session()
        if replacement == 'session-rebegin':
            session.rollback()
            session.begin()
        else:
            driver = session.connection().connection.driver_connection
            driver.commit()
            with driver.cursor() as cursor:
                cursor.execute('BEGIN')
                cursor.execute('SELECT pg_current_xact_id()')
                cursor.fetchone()

    def state(*args, **kwargs):
        calls.append(True)
        if len(calls) == 1 and when == 'before-state':
            replace()
        allowed = original(*args, **kwargs)
        if len(calls) == 1 and when == 'after-state':
            replace()
        return allowed

    monkeypatch.setattr(credit_service, '_registered_publication_state', state)
    with app.app_context():
        before = db.session.get(CreditLedgerEntry, entry).to_dict()
        db.session.rollback()
        with pytest.raises(AIExecutionUncertain):
            _operation(fixture, operation)
        assert calls == [True]
        assert not db.session().in_transaction()
        db.session.remove()
        assert db.session.get(CreditLedgerEntry, entry).to_dict() == before
