"""Actual blueprint/auth/quote/SDK/PG path; Redis is a protocol double.

The genuine Groq SDK uses offline HTTP transport. No native owned HTTP executor,
real Redis server, global middleware or remote provider acceptance is claimed.
"""
from copy import deepcopy
from fractions import Fraction
import json

import pytest

from src.models.assessment import db
from src.models.credits import CreditLedgerEntry
from src.routes import ai_routes
from src.services import credit_service
from src.services.insights_report_service import InsightsReportService
from src.utils.limiter import init_limiter
from tests.test_insights_groq_transport import offline_groq
from tests.test_postgres_ai_execution_registry import registry
from tests.test_postgres_insights_preparation_runtime import _identity


@pytest.mark.parametrize('mode', ['confidence-int', 'confidence-negative-zero', 'invalid-score-float'])
def test_actual_route_rejects_equal_numeric_cache_with_different_settled_digest(
        registry, monkeypatch, offline_groq, mode):
    _assert_publication_identity(registry, monkeypatch, offline_groq, mode)


@pytest.mark.parametrize('mode', ['exact', 'key-order'])
def test_actual_route_accepts_exact_canonical_readback_after_lost_ack(
        registry, monkeypatch, offline_groq, mode):
    _assert_publication_identity(registry, monkeypatch, offline_groq, mode)


def _assert_publication_identity(registry, monkeypatch, offline_groq, mode):
    app, owner, token = _identity(registry)
    app.config['RATELIMIT_ENABLED'] = False
    init_limiter(app)
    app.register_blueprint(ai_routes.ai_bp, url_prefix='/api/ai')
    outcome, requests, redis = offline_groq
    outcome['value'] = 'success'
    observations, resolutions = [], []
    original_eval = redis.eval
    original_resolve = credit_service.resolve_attempt

    def cache_write_loses_ack(script, count, *args):
        if 'SETEX' not in script or not args[1].startswith('insights:report:'):
            return original_eval(script, count, *args)
        expected = json.loads(args[-1])
        observed = deepcopy(expected)
        if mode.startswith('confidence-'):
            assert expected['consensus']['confidence'] == 0.0
            observed['consensus']['confidence'] = 0 if mode == 'confidence-int' else -0.0
        elif mode == 'invalid-score-float':
            observed['entrepreneur']['score'] = float(observed['entrepreneur']['score'])
        elif mode == 'key-order':
            observed = dict(reversed(list(observed.items())))
        assert observed == expected  # this is the unsafe legacy comparison
        assert InsightsReportService()._is_usable_report(observed, cached=True, user_id=owner) is (mode != 'invalid-score-float')
        expected_digest = ai_routes._insights_report_digest(expected)
        observed_digest = ai_routes._insights_report_digest(observed)
        assert (observed_digest == expected_digest) is (mode in ('exact', 'key-order'))
        observations.append((expected_digest, observed_digest))
        original_eval(script, count, *args[:-1], json.dumps(observed))
        raise OSError('synthetic cache write acknowledgement lost')

    def resolve(*args, **kwargs):
        resolutions.append(args[0])
        return original_resolve(*args, **kwargs)

    monkeypatch.setattr(redis, 'eval', cache_write_loses_ack)
    monkeypatch.setattr(credit_service, 'resolve_attempt', resolve)
    with app.app_context():
        account = credit_service.get_or_create_account(owner)
        before = Fraction(account.balance), Fraction(account.monthly_spend)
        db.session.rollback()
    headers = {'Authorization': 'Bearer ' + token}
    client = app.test_client()
    preview = client.post('/api/ai/insights-report', headers=headers, json={})
    assert preview.status_code == 428
    assert requests == []
    response = client.post('/api/ai/insights-report', headers=headers, json={
        'approved': True, 'approval_token': preview.json['quote']['approval_token'],
    })
    assert len(requests) == 1 and len(observations) == 1
    different = mode not in ('exact', 'key-order')
    if different and response.status_code == 200:
        # Establish the real baseline failure before the expected-status RED:
        # the distinct cache payload also cleared the ORIGINAL settled marker.
        assert len(resolutions) == 1
        with app.app_context():
            db.session.remove()
            entry = CreditLedgerEntry.query.filter_by(user_id=owner).one()
            assert entry.status == 'CHARGED' and entry.refunded_at is None
            assert credit_service._parse_attempt_reconciliation_description(entry.description) is None
    assert response.status_code == (503 if different else 200)
    assert response.json['success'] is (not different)
    if different:
        assert 'report' not in response.json and 'usage_receipt' not in response.json
        assert response.json['error_code'] == 'AI_DEDUPLICATION_UNAVAILABLE'
        assert resolutions == []  # a different payload cannot clear the marker
    else:
        assert response.json['from_cache'] is False
        assert len(resolutions) == 1
    with app.app_context():
        db.session.remove()
        db.engine.dispose()  # fresh PG connection, not retained ORM state
        entry = CreditLedgerEntry.query.filter_by(user_id=owner).one()
        account = credit_service.get_or_create_account(owner)
        assert entry.status == ('REFUNDED' if different else 'CHARGED')
        assert (entry.refunded_at is not None) is different
        marker = credit_service._parse_attempt_reconciliation_description(entry.description)
        if different:
            # Compensation preserves the settled identity in the refunded
            # audit record; clearing it is not a safe definition of rejection.
            assert marker is not None and marker[1] == observations[0][0]
            assert (Fraction(account.balance), Fraction(account.monthly_spend)) == before
        else:
            assert marker is None
            assert entry.input_tokens == 40 and entry.output_tokens == 30
            assert entry.actual_cost_eur_exact == Fraction(100, 1_000_000)
