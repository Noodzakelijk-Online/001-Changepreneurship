"""Actual approved route -> native SDK -> PG/Redis -> retained ready/ACK guard.

Only the fixed SDK transport is redirected to disposable loopback. No provider
response, registry/SQL method or local-exit observation is fabricated.
"""
import base64
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
import json
from pathlib import Path
from time import monotonic, sleep
from uuid import UUID

import pytest
from sqlalchemy import text

from src.models.ai_execution import AIExecution
from src.models.assessment import db
from src.models.owner_http_operation import OwnerHTTPOperation
from src.models.credits import AI_INSIGHTS_CREDIT_DESCRIPTION, CreditLedgerEntry
from src.models.data_consent_log import CATEGORY_AI_PROCESSING, record_consent
from src.routes import ai_routes
from src.services import credit_service, insights_http_runtime as runtime
from src.utils.limiter import init_limiter
from tests.test_insights_provider_failure import _valid_report
from tests.test_postgres_ai_execution_controller import LOOPBACK
from tests.test_postgres_ai_execution_registry import registry
from tests.test_postgres_insights_preparation_runtime import _identity
from tests.test_postgres_insights_http_runtime import _configuration, redis_server


@pytest.fixture
def current_parent_cache(monkeypatch, redis_server):
    # Production configuration is fixed for a process, but this serial test
    # starts a fresh Redis port per case. Do not reuse the preceding closed
    # server's singleton for the real unmarked preview request. Lazy creation
    # still uses the actual production connection policy, not a Redis double.
    from src.utils import redis_client
    monkeypatch.setattr(redis_client, '_redis_client', None)
    yield
    if redis_client._redis_client is not None:
        redis_client._redis_client.close()


@pytest.mark.parametrize('mode', ['success', 'redis-lease-loss', 'invalid-quote',
    'missing-ack', 'backend-loss', 'raw-rebegin', 'close-mutation', 'settlement-ack-loss',
    'resolution-ack-loss'])
def test_actual_registered_approved_http_retains_authority_until_acceptance(
        registry, redis_server, current_parent_cache, monkeypatch, tmp_path, mode):
    app, owner, token = _identity(registry)
    _, redis, redis_url = redis_server
    configuration = _configuration(registry, redis_url)
    configuration.update(model='synthetic-native', api_key='synthetic-native-worker-only')
    for variable, key in {'LLM_PROVIDER': 'provider', 'LLM_MODEL': 'model',
            'GROQ_API_KEY': 'api_key', 'REDIS_URL': 'redis_url',
            'LLM_INPUT_EUR_PER_M_TOKEN': 'input_rate',
            'LLM_OUTPUT_EUR_PER_M_TOKEN': 'output_rate'}.items():
        monkeypatch.setenv(variable, configuration[key])
    monkeypatch.delenv('OPERATOR_SAFETY_STOP', raising=False)
    app.config.update(SECRET_KEY=configuration['secret_key'], RATELIMIT_ENABLED=False)
    init_limiter(app)
    app.register_blueprint(ai_routes.ai_bp, url_prefix='/api/ai')
    headers = [['Authorization', 'Bearer ' + token], ['Content-Type', 'application/json']]
    # Obtain a genuinely signed quote through the actual unmarked route, not
    # a hand-constructed payload that only resembles an approval token.
    preview = app.test_client().post('/api/ai/insights-report', headers=dict(headers), json={})
    assert preview.status_code == 428
    approval = preview.json['quote']['approval_token']
    body = json.dumps({'approved': True, 'approval_token':
        'synthetic-invalid-signature' if mode == 'invalid-quote' else approval}).encode()
    ready, controls = [], []
    control_path = tmp_path / 'observed-control.txt'
    with LOOPBACK.loopback(response_content=json.dumps(_valid_report()), usage=(40, 30)) as (port, _, posts):
        original_command = runtime._worker_command()
        wrapper = Path(__file__).with_name('fixtures') / 'insights_registered_http_worker.py'
        monkeypatch.setattr(runtime, '_worker_command', lambda: original_command[:4] +
            [str(wrapper), original_command[4], original_command[5], str(port), mode, str(control_path)])
        runner = runtime.InsightsHTTPRunner(configuration, startup_deadline=monotonic() + 10)
        original_send = runner._send

        def send(raw, deadline):
            acknowledgement = json.loads(raw)
            if acknowledgement.get('kind') == 'authentication-result' and acknowledgement['value']['status_code'] == 200:
                with app.app_context():
                    outer = db.session.get(OwnerHTTPOperation, runner._registry.binding.operation_id)
                    assert outer.user_id == owner and outer.local_state == 'RUNNING'
                    assert outer.exit_confirmed_at is None
                    assert runner._process.poll() is None
                assert acknowledgement['value']['owner_id'] == owner
            if acknowledgement.get('kind') == 'accept' and 'incarnation' in acknowledgement:
                with app.app_context():
                    execution = AIExecution.query.filter_by(user_id=owner).one()
                    row = db.session.get(CreditLedgerEntry, execution.reservation_id)
                    assert execution.local_state == 'EXIT_CONFIRMED' and execution.provider_outcome == 'SUCCEEDED'
                    assert execution.outer_operation_id == runner._registry.binding.operation_id
                    assert str(UUID(execution.executor_incarnation)) == execution.executor_incarnation
                    assert row.status == 'CHARGED'
                    assert credit_service._parse_attempt_reconciliation_description(row.description)
                    db.session.rollback()
                ready.append(True)
                if mode == 'missing-ack':
                    return  # Actual child blocks; unchanged owner watchdog must stop it.
                if mode == 'backend-loss':
                    with app.app_context():
                        publishers = db.session.execute(text("SELECT pid FROM pg_stat_activity "
                            "WHERE application_name LIKE 'insights-preparation-%' "
                            "AND state = 'idle in transaction'")).scalars().all()
                        assert len(publishers) == 1
                        pid = publishers[0]
                        db.session.rollback()
                    revoker_pid = []

                    def revoke():
                        with app.app_context():
                            revoker_pid.append(db.session.execute(text('SELECT pg_backend_pid()')).scalar_one())
                            record_consent(owner, CATEGORY_AI_PROCESSING, False)
                            db.session.commit()

                    with ThreadPoolExecutor(max_workers=1) as pool:
                        future = pool.submit(revoke)
                        blocked, until = False, monotonic() + 3
                        while monotonic() < until:
                            with app.app_context():
                                if revoker_pid:
                                    blocked = pid in db.session.execute(text('SELECT pg_blocking_pids(:pid)'),
                                        {'pid': revoker_pid[0]}).scalar_one()
                            if blocked:
                                break
                            sleep(0.02)
                        try:
                            assert blocked, 'Original disclosure backend did not block the real revoker'
                        finally:
                            with app.app_context():
                                assert db.session.execute(text('SELECT pg_terminate_backend(:pid)'), {'pid': pid}).scalar_one()
                                db.session.commit()
                        future.result(timeout=3)
                    controls.append('original-backend-blocked-and-revocation-committed')
            return original_send(raw, deadline)

        monkeypatch.setattr(runner, '_send', send)
        try:
            started = monotonic()
            result = runner.request(method='POST', headers=headers, body=body,
                peer='192.0.2.18', deadline=monotonic() + 15)
            assert result.local_exit_confirmed and result.cleanup_confirmed, (
                result.reason, result.local_exit_confirmed, result.cleanup_confirmed,
                None if runner._registry._result is None else (
                    runner._registry._result.status, runner._registry._result.reason,
                    runner._registry._result.local_exit_confirmed, runner._registry._result.cleanup_confirmed))
            if mode in ('raw-rebegin', 'close-mutation', 'redis-lease-loss',
                    'settlement-ack-loss', 'resolution-ack-loss'):
                with app.app_context():
                    execution_status = db.session.query(AIExecution.admission_state,
                        AIExecution.local_state, AIExecution.provider_outcome).filter_by(user_id=owner).all()
                wire = {} if result.value is None else json.loads(base64.b64decode(result.value['body']))
                control_status = control_path.with_suffix('.execution.json')
                control_status = json.loads(control_status.read_text(encoding='ascii')) if control_status.exists() else None
                assert control_path.exists(), json.dumps([result.status, result.reason,
                    None if result.value is None else result.value['status_code'],
                    wire.get('error_code'), wire.get('execution_status'),
                    [tuple(row) for row in execution_status], len(posts), ready, control_status])
                assert control_path.read_text(encoding='ascii') == mode
            if mode == 'backend-loss':
                assert controls == ['original-backend-blocked-and-revocation-committed']
            if mode == 'missing-ack':
                # The original15s total budget now reserves2.25s for the
                # outer lifetime tail. Observe watchdog expiry of the work
                # phase, not a delay that consumes the sealer's cleanup tail.
                assert 12.5 <= monotonic() - started < 15.5
            successful = mode in ('success', 'redis-lease-loss')
            if successful:
                assert result.status == 'response', result.reason
                assert result.value['status_code'] == 200
                payload = json.loads(base64.b64decode(result.value['body']))
                assert payload['success'] is True and payload['from_cache'] is False
                assert payload['usage_receipt']['input_tokens'] == 40
                assert payload['usage_receipt']['output_tokens'] == 30
                assert len(posts) == 1 and ready == [True]
            elif mode in ('invalid-quote', 'settlement-ack-loss'):
                assert result.status == 'response' and result.value['status_code'] == 503
                payload = json.loads(base64.b64decode(result.value['body']))
                assert 'report' not in payload and 'usage_receipt' not in payload
                assert len(posts) == (0 if mode == 'invalid-quote' else 1)
                if mode == 'settlement-ack-loss':
                    assert payload['execution_status'] == 'pending'
                    assert 'credits_charged' not in payload and payload['retryable'] is False
            else:
                assert result.status == 'unconfirmed' and result.value is None
                assert len(posts) == 1 and ready == [True]
        finally:
            runner.close(deadline=monotonic() + 1)
        assert runner._process.poll() is not None
        assert runner._process.stdin.closed and runner._process.stdout.closed
    with app.app_context():
        db.session.remove()
        outer = OwnerHTTPOperation.query.filter_by(user_id=owner).one()
        assert outer.local_state == 'EXIT_CONFIRMED' and outer.exit_confirmed_at is not None
        rows = CreditLedgerEntry.query.filter_by(user_id=owner, action_type='ai_insights_report').all()
        if mode == 'invalid-quote':
            assert rows == [] and AIExecution.query.filter_by(user_id=owner).count() == 0
        else:
            assert len(rows) == 1 and rows[0].status == 'CHARGED' and rows[0].refunded_at is None
            from src.services.insights_approval import approval_fingerprint
            signed_approval = ai_routes._insights_approval_serializer().loads(approval)
            assert rows[0].approval_fingerprint == approval_fingerprint(signed_approval['approval_id'])
            marker = credit_service._parse_attempt_reconciliation_description(rows[0].description)
            if mode in ('success', 'redis-lease-loss'):
                assert marker is None and rows[0].description == AI_INSIGHTS_CREDIT_DESCRIPTION
                assert rows[0].actual_cost_eur_exact == Fraction(70, 1_000_000)
                keys = list(redis.scan_iter(f'insights:report:{owner}:*'))
                assert len(keys) == 1 and json.loads(redis.get(keys[0])) == payload['report']
                execution = AIExecution.query.filter_by(user_id=owner).one()
                public = json.dumps(payload)
                for private in (execution.executor_incarnation, execution.executor_claim_hash,
                        execution.request_fingerprint, outer.id, outer.binding_claim_hash,
                        outer.exit_capability_hash, outer.supervisor_incarnation, outer.worker_incarnation,
                        outer.request_incarnation, configuration['api_key'], configuration['database_url']):
                    assert private not in public
            else:
                if mode == 'resolution-ack-loss':
                    # COMMIT succeeded, its reply did not. Neither fabricated
                    # rollback/refund nor a second SDK attempt is justified.
                    assert marker is None and rows[0].description == AI_INSIGHTS_CREDIT_DESCRIPTION
                else:
                    assert marker is not None
    if mode == 'success':
        # A brand-new native HTTP owner/process must not turn the same signed
        # approval into another charge, SDK child or reconstructed success.
        with LOOPBACK.loopback(response_content=json.dumps(_valid_report()), usage=(40, 30)) as (port, _, replay_posts):
            monkeypatch.setattr(runtime, '_worker_command', lambda: original_command[:4] +
                [str(wrapper), original_command[4], original_command[5], str(port),
                    'success', str(tmp_path / 'replay-control.txt')])
            replay_runner = runtime.InsightsHTTPRunner(configuration, startup_deadline=monotonic() + 10)
            try:
                replay = replay_runner.request(method='POST', headers=headers, body=body,
                    peer='192.0.2.18', deadline=monotonic() + 15)
                assert replay.status == 'response', replay.reason
                assert replay.local_exit_confirmed and replay.cleanup_confirmed
                assert replay.value['status_code'] == 409
                rejected = json.loads(base64.b64decode(replay.value['body']))
                assert rejected['error_code'] == 'AI_APPROVAL_ALREADY_USED'
                assert rejected['retryable'] is False
                assert 'report' not in rejected and 'usage_receipt' not in rejected
                assert 'credits_charged' not in rejected
                assert replay_posts == []
            finally:
                replay_runner.close(deadline=monotonic() + 1)
        with app.app_context():
            assert CreditLedgerEntry.query.filter_by(user_id=owner).count() == 1
            assert AIExecution.query.filter_by(user_id=owner).count() == 1
            operations = OwnerHTTPOperation.query.filter_by(user_id=owner).all()
            assert len(operations) == 2
            assert all(operation.exit_confirmed_at is not None for operation in operations)
