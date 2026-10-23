"""Typed uncertainty through actual service/route and real PostgreSQL billing.

Provider exceptions are controlled propagation probes, not native cancellation
or network acceptance. Quote signatures, consent, raw reservations and balances
use the production code and an explicitly disposable PostgreSQL fixture.
"""
from fractions import Fraction
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from src.models.ai_execution import AIExecution
from src.models.assessment import User, db
from src.models.credits import AI_INSIGHTS_ATTEMPT_PREFIX, CreditAccount, CreditLedgerEntry
from src.routes import ai_routes
from src.services import ai_execution_service as executions
from src.services.ai_execution_controller import AIExecutionUncertain
from src.services.insights_report_service import InsightsPrompt, InsightsReportService
from tests.test_insights_provider_failure import _FakeRedis
from tests.test_postgres_ai_boundaries import _configure_live_report, _request_report_once, _seed_user
from tests.test_postgres_ai_execution_registry import registry


class ControlledSDK:
    def __init__(self, callback):
        self.closed = False
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=lambda **_kwargs: callback()))

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.closed = True


def _service(monkeypatch, callback):
    redis, clients = _FakeRedis(), []
    monkeypatch.setenv('LLM_PROVIDER', 'groq')
    monkeypatch.setenv('LLM_MODEL', 'llama-3.3-70b-versatile')
    monkeypatch.setenv('GROQ_API_KEY', 'synthetic-uncertainty-only')
    monkeypatch.delenv('OPERATOR_SAFETY_STOP', raising=False)
    monkeypatch.setattr(InsightsReportService, '_get_redis', lambda _self: redis)

    def create(**_kwargs):
        client = ControlledSDK(callback)
        clients.append(client)
        return client

    monkeypatch.setattr('groq.Groq', create)
    monkeypatch.setattr(InsightsReportService, 'build_prompt',
        lambda *_args: InsightsPrompt('synthetic system', 'synthetic founder context'))
    return redis, clients


@pytest.mark.parametrize('boundary', ['provider', 'generate-report'])
def test_service_preserves_same_uncertainty_and_closes_client(monkeypatch, caplog, boundary):
    failure = AIExecutionUncertain('synthetic-sensitive-error-do-not-expose')

    def uncertain():
        raise failure

    redis, clients = _service(monkeypatch, uncertain)
    service = InsightsReportService()
    with pytest.raises(AIExecutionUncertain) as raised:
        if boundary == 'provider':
            service._call_groq(InsightsPrompt('synthetic system', 'synthetic context'))
        else:
            service.generate_report(123, {'phases': [], 'responses': {}},
                allow_provider_dispatch=True, bypass_cache=True)
    assert raised.value is failure
    assert len(clients) == 1 and clients[0].closed
    assert 'synthetic-sensitive-error-do-not-expose' not in caplog.text
    assert not any(key.startswith('insights:report:') for key in redis._values)


@pytest.mark.parametrize('boundary', ['service-fallback', 'route-exception', 'failed-database'])
@pytest.mark.parametrize('registered', [False, True], ids=['raw-only', 'registered-unknown'])
def test_postgres_uncertainty_never_becomes_refund_or_repeated_dispatch(
        registry, monkeypatch, caplog, boundary, registered):
    app, _ = registry
    user_id = _seed_user(app, [])
    calls, financial_calls = [], []
    failure_text = 'synthetic-sensitive-error-do-not-expose'

    def uncertain():
        calls.append('controlled-provider-boundary')
        if registered:
            entry = CreditLedgerEntry.query.filter_by(user_id=user_id).one()
            reservation, attempt = entry.id, entry.description
            # Explicit test setup: release the legacy parent lock before using
            # the real registry service. No native worker is launched here.
            db.session.rollback()
            claim = executions.prepare_execution(user_id, reservation, attempt, str(uuid4()))
            executions.record_execution_unknown(user_id, claim)
        if boundary == 'failed-database':
            # Actual PG transaction failure with the authenticated ORM owner
            # expired. The uncertainty response must not refresh it or query
            # the failed session before request teardown rolls it back.
            db.session.expire_all()
            with pytest.raises(DBAPIError) as database_error:
                db.session.execute(text('SELECT 1 / 0'))
            assert database_error.value.orig.sqlstate == '22012'
        raise AIExecutionUncertain(failure_text)

    _configure_live_report(monkeypatch, user_id, uncertain)
    if boundary == 'failed-database':
        monkeypatch.setattr(ai_routes, 'verify_session_token',
            lambda: (db.session.get(User, user_id), None, None, None))
    clients, redis = [], None
    if boundary == 'service-fallback':
        redis, clients = _service(monkeypatch, uncertain)
        monkeypatch.setattr(ai_routes, 'InsightsReportService', InsightsReportService)
    with app.app_context():
        account = ai_routes.credit_service.get_or_create_account(user_id)
        starting = (Fraction(account.balance), Fraction(account.monthly_spend))

    for name in ('refund', 'is_refund_confirmed', 'settle_quote', 'resolve_attempt',
            'relinquish_attempt_publication_lease'):
        original = getattr(ai_routes.credit_service, name)

        def observe(*args, _name=name, _original=original, **kwargs):
            financial_calls.append(_name)
            return _original(*args, **kwargs)

        monkeypatch.setattr(ai_routes.credit_service, name, observe)

    status, preview = _request_report_once(app, {})
    assert status == 428 and calls == []
    body = {'approved': True, 'approval_token': preview['quote']['approval_token']}
    status, payload = _request_report_once(app, body)
    assert financial_calls == [], 'Typed uncertainty must not invoke refund/settlement/marker resolution'
    assert status == 503
    assert payload == {
        'success': False,
        'error': 'AI execution could not be confirmed. The reservation requires reconciliation before retrying.',
        'error_code': 'AI_EXECUTION_UNCONFIRMED',
        'execution_status': 'pending',
        'retryable': False,
        'reconciliation_required': True,
    }
    assert len(calls) == 1
    if clients:
        assert len(clients) == 1 and clients[0].closed
    assert failure_text not in repr(payload) and failure_text not in caplog.text

    with app.app_context():
        db.session.remove()
        db.engine.dispose()  # fresh session/connection, not retained ORM proof
        entry = CreditLedgerEntry.query.filter_by(user_id=user_id).one()
        assert entry.status == 'CHARGED' and entry.refunded_at is None
        from src.services.insights_approval import approval_fingerprint
        approved = ai_routes._insights_approval_serializer().loads(body['approval_token'])
        assert entry.approval_fingerprint == approval_fingerprint(approved['approval_id'])
        assert entry.description.startswith(AI_INSIGHTS_ATTEMPT_PREFIX)
        debit = Fraction(entry.billed_credits)
        assert debit > 0
        assert (Fraction(entry.balance_after), Fraction(entry.billed_credits)) == (starting[0] - debit, debit)
        account = CreditAccount.query.filter_by(user_id=user_id).one()
        assert (Fraction(account.balance), Fraction(account.monthly_spend)) == (starting[0] - debit, starting[1] + debit)
        assert AIExecution.query.filter_by(user_id=user_id).count() == int(registered)

    # This is a second HTTP attempt, not automatic provider retry. The durable
    # one-use approval fence denies it before legacy raw/registry recovery.
    repeated_status, repeated = _request_report_once(app, body)
    assert repeated_status == 409
    assert repeated['success'] is False
    assert repeated['error_code'] == 'AI_APPROVAL_ALREADY_USED'
    assert repeated['retryable'] is False
    assert 'report' not in repeated and 'usage_receipt' not in repeated
    assert 'credits_charged' not in repeated
    assert len(calls) == 1 and financial_calls == []
    with app.app_context():
        assert CreditLedgerEntry.query.filter_by(user_id=user_id).count() == 1
        assert CreditLedgerEntry.query.filter_by(user_id=user_id).one().status == 'CHARGED'
    if redis is not None:
        assert not any(key.startswith('insights:report:') for key in redis._values)
