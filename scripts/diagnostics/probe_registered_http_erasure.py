"""RED-capable whole-HTTP-lifetime diagnostic; not ordinary release acceptance.

Run only in the existing disposable, network-disabled Linux PG/Redis fixture:
python -B -m pytest ../scripts/diagnostics/probe_registered_http_erasure.py -vv -s

The invariant is intentionally not xfailed: completed erasure while the actual
HTTP owner remains alive is a failing result, never a successful privacy check.
Only fixed test-wrapper pause points and an offline SDK transport are added.
"""
from concurrent.futures import ThreadPoolExecutor
import importlib
import json
import os
from pathlib import Path
import pkgutil
import socket
import sys
from time import monotonic
from uuid import uuid4

import pytest
from sqlalchemy import text

BACKEND = Path(__file__).resolve().parents[2] / 'changepreneurship-backend'
sys.path.insert(0, str(BACKEND))

# This diagnostic lives outside tests/, so pytest does not load that directory's
# conftest model registration. Match the application's actual model imports.
import src.models as models_package
for module in pkgutil.iter_modules(models_package.__path__):
    importlib.import_module(f'{models_package.__name__}.{module.name}')

from src.models.ai_execution import AIExecution
from src.models.assessment import db
from src.models.credits import AI_INSIGHTS_ATTEMPT_PREFIX, AI_INSIGHTS_CREDIT_DESCRIPTION, CreditLedgerEntry
from src.routes import ai_routes
from src.services import credit_service, insights_http_runtime as runtime
from src.services.data_privacy_service import DataPrivacyService
from src.utils.limiter import init_limiter
from tests.test_insights_provider_failure import _valid_report
from tests.test_postgres_ai_execution_controller import LOOPBACK
from tests.test_postgres_ai_execution_registry import registry
from tests.test_postgres_insights_preparation_runtime import _identity
from tests.test_postgres_insights_http_runtime import _configuration, redis_server
from tests.test_postgres_registered_insights_http import current_parent_cache


@pytest.mark.parametrize('phase', ['preparation', 'sdk-exited', 'resolution'])
def test_account_erasure_must_wait_for_original_http_owner_exit(
        registry, redis_server, current_parent_cache, monkeypatch, phase):
    expected = 'postgresql+psycopg://deadline_ci@127.0.0.1:55432/cp_deadline_ci'
    if (sys.platform != 'linux'
            or os.environ.get('CP_AI_PG_LIFETIME_PROBE') != 'disposable-loopback-only'
            or os.environ.get('POSTGRES_RUNTIME_DATABASE_URL') != expected
            or os.environ.get('POSTGRES_RUNTIME_DATABASE_CONFIRMED_DISPOSABLE') != 'true'):
        pytest.fail('Only the explicitly disposable Linux loopback fixture is allowed')
    app, owner, token = _identity(registry)
    _, _, redis_url = redis_server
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
    preview = app.test_client().post('/api/ai/insights-report', headers=dict(headers), json={})
    assert preview.status_code == 428
    body = json.dumps({'approved': True, 'approval_token': preview.json['quote']['approval_token']}).encode()
    observation = None
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        listener.listen(1)
        listener.settimeout(13)
        with LOOPBACK.loopback(response_content=json.dumps(_valid_report()), usage=(40, 30)) as (port, _, posts):
            original_command = runtime._worker_command()
            wrapper = BACKEND / 'tests/fixtures/insights_registered_http_worker.py'
            monkeypatch.setattr(runtime, '_worker_command', lambda: original_command[:4] +
                [str(wrapper), original_command[4], original_command[5], str(port),
                 'erasure-' + phase, str(listener.getsockname()[1])])
            runner = runtime.InsightsHTTPRunner(configuration, startup_deadline=monotonic() + 10)
            try:
                with ThreadPoolExecutor(max_workers=1) as pool:
                    future = pool.submit(runner.request, method='POST', headers=headers,
                        body=body, peer='192.0.2.18', deadline=monotonic() + 15)
                    connection, _ = listener.accept()
                    with connection:
                        connection.settimeout(3)
                        try:
                            assert connection.recv(64) == ('erasure-' + phase + '\n').encode('ascii')
                            assert runner._process.poll() is None
                            with app.app_context():
                                execution = AIExecution.query.filter_by(user_id=owner).first()
                                row = CreditLedgerEntry.query.filter_by(user_id=owner,
                                    action_type='ai_insights_report').first()
                                if phase == 'preparation':
                                    assert execution is None and row is None and len(posts) == 0
                                else:
                                    assert execution.local_state == 'EXIT_CONFIRMED'
                                    assert execution.provider_outcome == 'SUCCEEDED' and len(posts) == 1
                                    marker = credit_service._parse_attempt_reconciliation_description(row.description)
                                    # Raw pre-settlement is also an unresolved financial fence.
                                    if phase == 'sdk-exited':
                                        assert row.description.startswith(AI_INSIGHTS_ATTEMPT_PREFIX)
                                    else:
                                        assert marker is None and row.description == AI_INSIGHTS_CREDIT_DESCRIPTION
                                db.session.rollback()
                                db.session.execute(text("SET LOCAL statement_timeout = '3s'"))
                                db.session.execute(text("SET LOCAL lock_timeout = '2s'"))
                                receipt = DataPrivacyService().delete_account(owner, str(uuid4()))
                                observation = {'phase': phase,
                                    'http_owner_still_alive': runner._process.poll() is None,
                                    'deletion_complete': receipt.get('is_complete'),
                                    'deletion_code': receipt.get('code')}
                                print(json.dumps(observation), flush=True)
                                # The SDK may have exited, but the original
                                # HTTP owner still retains this request. The
                                # durable outer register now takes precedence
                                # over the independent financial pending state.
                                assert receipt.get('code') == 'ai_execution_stop_pending'
                                assert receipt.get('local_stop_pending') is True
                                assert receipt.get('remote_cancellation_confirmed') is False
                        finally:
                            connection.sendall(b'release\n')
                    result = future.result(timeout=16)
                    assert result.local_exit_confirmed and result.cleanup_confirmed
            finally:
                runner.close(deadline=monotonic() + 1)
            assert runner._process.poll() is not None
            assert runner._process.stdin.closed and runner._process.stdout.closed
            print(json.dumps({'phase': phase, 'original_http_exit_and_cleanup_confirmed': True}), flush=True)
    assert observation is not None and observation['http_owner_still_alive'] is True
    assert observation['deletion_complete'] is False, 'Completed erasure while original HTTP owner was still alive'
