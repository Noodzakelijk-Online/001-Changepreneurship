import json
import fnmatch
import threading
import time
from fractions import Fraction
from contextlib import contextmanager
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from flask.testing import FlaskClient

from src.models.credits import AI_INSIGHTS_ATTEMPT_PREFIX, CreditLedgerEntry
from src.routes import ai_routes
from src.services.ai_context_builder import ai_context_builder
from src.services import insights_report_service as insights_report_module
from src.services.data_privacy_service import DataPrivacyService
from src.services.insights_report_service import (
    InsightsContextMetadata,
    InsightsContextUnavailableError,
    InsightsPrompt,
    InsightsReportService,
)
from src.services.personal_cache_service import PersonalCacheState
from src.utils import redis_client


class _ClosableGroqDouble:
    """The lifecycle protocol of the real per-generation SDK client."""

    def __enter__(self):
        return self

    def __exit__(self, _exc_type, _exc_value, _traceback):
        self.close()

    def close(self):
        self.closed = True


def _numeric_balance(user_id):
    """Return exact account amounts for financial invariance assertions."""
    account = ai_routes.credit_service.get_or_create_account(user_id)
    return {
        'balance': Fraction(account.balance),
        'monthly_spend': Fraction(account.monthly_spend),
        'monthly_cap': (
            Fraction(account.monthly_cap)
            if account.monthly_cap is not None
            else None
        ),
    }


@pytest.fixture(autouse=True)
def _explicitly_approve_metered_insights_in_legacy_scenarios(monkeypatch):
    """Keep provider-failure tests focused on post-approval behavior.

    The dedicated cost-approval tests exercise the unapproved request boundary
    and real signature validation. Older provider lifecycle tests represent a
    founder who has approved the quote, so inject that approval at the client
    boundary without adding a second route pass that distorts their counters.
    """
    original_post = FlaskClient.post
    monkeypatch.setattr(
        ai_routes,
        '_insights_approval_is_valid',
        lambda *_args, **_kwargs: True,
    )
    # These legacy cases isolate provider lifecycle, not cryptographic approval.
    # New replay/cost tests deliberately do not import this autouse fixture.
    def private_test_binding(_token, **expected):
        from datetime import UTC
        from src.services.insights_approval import InsightsApprovalBinding, approval_fingerprint
        from src.utils.exact_amount import exact_amount
        usage, cost = expected['usage_quote'], expected['cost_quote']
        return InsightsApprovalBinding(expected['user_id'], expected['attempt_key'],
            approval_fingerprint(str(uuid4())), datetime.now(UTC) + timedelta(minutes=10),
            exact_amount(usage['actual_cost_eur']), exact_amount(cost['max_billed_credits']),
            usage['input_tokens'], usage['output_tokens'], 'groq', expected['service'].groq_model,
            exact_amount(cost['markup_multiplier']))
    monkeypatch.setattr(ai_routes, '_insights_approval_binding', private_test_binding)

    def post_with_explicit_approval(client, *args, **kwargs):
        path = args[0] if args else kwargs.get('path')
        payload = kwargs.get('json')
        if (
            path != '/api/ai/insights-report'
            or not isinstance(payload, dict)
            or payload.get('approved') is True
        ):
            return original_post(client, *args, **kwargs)

        approved_payload = dict(payload)
        approved_payload.update({
            'approved': True,
            'approval_token': 'approved-by-provider-lifecycle-test',
        })
        approved_kwargs = dict(kwargs)
        approved_kwargs['json'] = approved_payload
        return original_post(client, *args, **approved_kwargs)

    monkeypatch.setattr(FlaskClient, 'post', post_with_explicit_approval)


class _FakeRedisLock:
    def __init__(self, lock, blocking_timeout):
        self._lock = lock
        self._blocking_timeout = blocking_timeout

    def acquire(self, blocking=True):
        if not blocking:
            return self._lock.acquire(blocking=False)
        if self._blocking_timeout is None:
            return self._lock.acquire()
        return self._lock.acquire(timeout=self._blocking_timeout)

    def release(self):
        self._lock.release()

    def extend(self, _additional_time, *, replace_ttl=False):
        del replace_ttl
        if not self._lock.locked():
            raise RuntimeError('lock is no longer owned')
        return True


@pytest.fixture
def approval_reservation_version(request, monkeypatch):
    """Keep pre-v2 NULL-row recovery coverage, alongside strict v2 behavior."""
    if request.param == 'historical':
        real_charge = ai_routes.credit_service.charge
        def historical_charge(**kwargs):
            kwargs.pop('insights_approval', None)
            return real_charge(**kwargs)
        monkeypatch.setattr(ai_routes.credit_service, 'charge', historical_charge)
    return request.param


def _assert_v2_recovery_waits(app, user_id, responses, before, after, starting_balance):
    for response in responses:
        assert response.status_code == 503
        assert response.json['error_code'] == 'BILLING_RECONCILIATION_REQUIRED'
        assert response.json['retryable'] is False
        assert 'report' not in response.json and 'usage_receipt' not in response.json
    assert after == before, 'No new provider, charge, refund, publication or resolution'
    with app.app_context():
        row = CreditLedgerEntry.query.one()
        assert row.approval_fingerprint is not None and row.status == 'CHARGED'
        assert row.description.startswith(AI_INSIGHTS_ATTEMPT_PREFIX)
        assert _numeric_balance(user_id)['balance'] == starting_balance - row.billed_credits

class _FakeRedis:
    def __init__(self):
        self._values = {}
        self._locks = {}
        self._guard = threading.Lock()

    def ping(self):
        return True

    def get(self, key):
        with self._guard:
            return self._values.get(key)

    def setex(self, key, _ttl, value):
        with self._guard:
            self._values[key] = value
        return True

    def set(self, key, value):
        with self._guard:
            self._values[key] = value
        return True

    def eval(self, script, numkeys, *args):
        assert numkeys == 2
        fence_key, cache_key = args[:2]
        with self._guard:
            if 'GET' in script:
                if fence_key in self._values:
                    return [0, None]
                return [1, self._values.get(cache_key)]
            if 'SETEX' in script:
                if fence_key in self._values:
                    return 0
                _ttl, value = args[2:]
                self._values[cache_key] = value
                return 1
        raise AssertionError('unexpected Lua script')

    def delete(self, key):
        with self._guard:
            return int(self._values.pop(key, None) is not None)

    def scan_iter(self, pattern):
        with self._guard:
            return [
                key for key in self._values
                if fnmatch.fnmatch(key, pattern)
            ]

    def lock(
        self,
        key,
        *,
        timeout=None,
        blocking_timeout=None,
        thread_local=True,
    ):
        del timeout, thread_local
        with self._guard:
            lock = self._locks.setdefault(key, threading.Lock())
        return _FakeRedisLock(lock, blocking_timeout)


@pytest.fixture(autouse=True)
def _insights_redis(monkeypatch):
    redis = _FakeRedis()
    monkeypatch.setattr(
        InsightsReportService,
        '_get_redis',
        lambda _service: redis,
    )
    return redis


def _valid_report():
    def scored_detail(name, score):
        return {
            'name': name,
            'score': score,
            'description': f'{name} is supported by the assessment evidence.',
            'subs': [
                {'name': f'{name} signal A', 'score': score - 5},
                {'name': f'{name} signal B', 'score': score + 5},
            ],
        }

    def phase(phase_id, title, score):
        return {
            'id': phase_id,
            'title': title,
            'icon': '✓',
            'score': score,
            'completed': True,
            'cards': [
                scored_detail(f'{title} card A', score),
                scored_detail(f'{title} card B', score),
            ],
        }

    return {
        'entrepreneur': {
            'score': 70,
            'archetype': 'Evidence-Led Builder',
            'tagline': 'A deliberate founder',
            'summary': 'The founder uses evidence to make measured decisions.',
            'radar': {
                'Motivation': 70,
                'Personality': 71,
                'Values': 72,
                'Self-Awareness': 73,
                'Life Support': 74,
                'Resources': 75,
                'Passion': 76,
                'Skills': 77,
                'Vision': 78,
                'Leadership': 79,
                'Team Building': 80,
                'Culture': 81,
            },
            'dimensions': [scored_detail('Founder readiness', 70)],
            'phases': [
                phase('self-discovery', 'Self Discovery', 70),
                {
                    'id': 'leadership',
                    'title': 'Leadership',
                    'icon': '◐',
                    'score': None,
                    'completed': False,
                    'cards': [],
                },
            ],
            'strengths': [{'name': 'Evidence discipline', 'score': 75}],
            'growth_areas': [{'name': 'Market access', 'score': 55}],
            'recent_activity': [{
                'type': 'completed',
                'icon': '✓',
                'color': 'green',
                'text': 'Completed founder assessment',
            }],
        },
        'venture': {
            'score': 68,
            'idea_name': 'Reconciliation Assistant',
            'tagline': 'Faster founder reconciliation',
            'summary': 'The venture targets a measured workflow bottleneck.',
            'radar': {
                'Market Demand': 65,
                'Problem-Solution Fit': 70,
                'Business Model': 66,
                'Strategic Thinking': 72,
                'Positioning': 64,
                'Customer Validation': 60,
                'Competitive Analysis': 69,
                'Market Sizing': 67,
            },
            'dimensions': [scored_detail('Venture readiness', 68)],
            'phases': [
                phase('market-intelligence', 'Market Intelligence', 68),
                {
                    'id': 'prototype',
                    'title': 'Prototype',
                    'icon': '◐',
                    'score': None,
                    'completed': False,
                    'cards': [],
                },
            ],
            'validation_pct': 60,
            'runway_months': 12,
            'months_to_profit': 18,
            'interviews_done': 8,
            'interviews_target': 20,
            'competitors_validated': 3,
            'competitors_target': 5,
            'heatmap': {
                'Strategic': [66, 72, 65, 60, 69, 67],
                'Behavioral': [64, 70, 63, 58, 67, 65],
                'Predictive': [68, 74, 67, 62, 71, 69],
            },
        },
        'alignment': {
            'score': 69,
            'combined_score': 69,
            'sweet_spots': [
                {
                    'ent_dim': f'Founder strength {index}',
                    'ent_score': 75,
                    'ven_dim': f'Venture strength {index}',
                    'ven_score': 70,
                    'relation': 'Reinforces',
                    'insight': f'Evidence supports sweet spot {index}.',
                }
                for index in range(3)
            ],
            'risk_zones': [
                {
                    'ent_dim': f'Founder gap {index}',
                    'ent_score': 55,
                    'ven_dim': f'Venture gap {index}',
                    'ven_score': 50,
                    'relation': 'Bottleneck',
                    'insight': f'Evidence identifies risk {index}.',
                    'action': f'Validate risk {index} now',
                }
                for index in range(3)
            ],
            'untapped_potential': [
                {
                    'strength_dim': f'Founder asset {index}',
                    'strength_score': 75,
                    'gap_dim': f'Venture opportunity {index}',
                    'gap_score': 55,
                    'relation': 'Can Boost',
                    'insight': f'Founder asset can improve opportunity {index}.',
                }
                for index in range(3)
            ],
        },
        'readiness': {
            'entrepreneur_target': 75,
            'venture_target': 70,
            'alignment_target': 60,
            'unlocked': False,
            'unlock_message': 'Validate the remaining evidence gaps.',
        },
    }


def _valid_cached_report(model):
    return {
        **_valid_report(),
        'generated_at': '2026-07-29T00:00:00+00:00',
        'consensus': {
            'models': [{
                'model': model,
                'provider': 'groq',
            }],
            'confidence': 0.75,
            'phases_analyzed': 1,
            'responses_analyzed': 4,
        },
    }


def _stub_consented_ai_context(monkeypatch):
    """Keep report-service tests focused on provider/cache contracts."""
    from src.services.ai_context_builder import ai_context_builder

    monkeypatch.setattr(
        ai_context_builder,
        'build_venture_context',
        lambda _user_id: {
            'source_version': None,
            'venture_state': {},
            'evidence': {'total': 0, 'validated': 0, 'direct_behavioral': 0},
            'actions': {'recent': []},
            'vos': {},
            'governance': {'cannot_override': [], 'rules': []},
            'generated_at': 'test-context',
        },
    )


def _json_paths(value, path=()):
    yield path
    if isinstance(value, dict):
        for key, nested in value.items():
            yield from _json_paths(nested, path + (key,))
    elif isinstance(value, list):
        for index, nested in enumerate(value):
            yield from _json_paths(nested, path + (index,))


def _replace_json_path(value, path, replacement):
    if not path:
        return deepcopy(replacement)
    mutated = deepcopy(value)
    cursor = mutated
    for part in path[:-1]:
        cursor = cursor[part]
    cursor[path[-1]] = deepcopy(replacement)
    return mutated


def _register(client):
    response = client.post('/api/auth/register', json={
        'username': 'provider_failure_founder',
        'email': 'provider_failure_founder@example.test',
        'password': 'Password12345!',
        'password_confirmation': 'Password12345!',
    })
    assert response.status_code == 201
    registration = response.json
    consent = client.post(
        '/api/v1/consent/grant',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={'categories': ['AI_PROCESSING', 'SENSITIVE_DATA']},
    )
    assert consent.status_code == 201
    return registration


def _assert_truthful_deduplication_failure(response):
    assert response.status_code == 503
    assert response.json == {
        'success': False,
        'error': 'AI request deduplication is temporarily unavailable.',
        'error_code': 'AI_DEDUPLICATION_UNAVAILABLE',
        'retryable': True,
        'credits_charged': False,
    }
    assert 'report' not in response.json
    assert 'usage_receipt' not in response.json


def _assert_insights_privacy_unavailable(response):
    assert response.status_code == 503
    assert response.json == {
        'success': False,
        'error': 'AI insights are temporarily unavailable.',
        'error_code': 'AI_INSIGHTS_UNAVAILABLE',
        'retryable': True,
        'credits_charged': False,
    }
    assert 'report' not in response.json
    assert 'usage_receipt' not in response.json


def _patch_metered_insights_dependencies(monkeypatch, provider):
    if isinstance(provider, type) and not callable(
        getattr(provider, 'probe_personal_cache_state', None)
    ):
        # Narrow route doubles must declare the final privacy contract instead
        # of relying on a production fail-open compatibility path.
        monkeypatch.setattr(
            provider,
            'probe_personal_cache_state',
            lambda _service, _user_id: PersonalCacheState.AVAILABLE,
            raising=False,
        )
    monkeypatch.setattr(ai_routes, 'InsightsReportService', provider)
    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    monkeypatch.setattr(ai_routes, 'is_capability_stopped', lambda *_args: False)
    monkeypatch.setattr(ai_routes, 'token_pricing_configured', lambda: True)
    monkeypatch.setattr(
        ai_routes,
        'collect_assessment_data',
        lambda _user_id: {'phases': [], 'responses': {}},
    )
    monkeypatch.setattr(
        ai_routes,
        'quote',
        lambda *_args, **_kwargs: {
            'actual_cost_eur': 0.40,
            'input_tokens': 100,
            'output_tokens': 100,
        },
    )
    monkeypatch.setattr(ai_routes, 'cost_eur', lambda *_args: 0.10)
    monkeypatch.setattr(
        ai_routes,
        '_lock_metered_ai_dispatch',
        lambda _user_id: None,
    )


def _count_generation_boundaries(monkeypatch, counters):
    original_boundary = ai_routes._insights_generation_boundary

    @contextmanager
    def counted_boundary(*args, **kwargs):
        counters['boundary'] += 1
        with original_boundary(*args, **kwargs) as renew:
            yield renew

    monkeypatch.setattr(
        ai_routes,
        '_insights_generation_boundary',
        counted_boundary,
    )


def _identity_only_insights_service(model):
    service = object.__new__(InsightsReportService)
    service.groq_model = model
    return service


def _reserve_insights_attempt(
    user_id,
    attempt_key,
    model,
    *,
    settled_report=None,
):
    allowed, info = ai_routes.credit_service.charge(
        user_id=user_id,
        action_type='ai_insights_report',
        category='AI_REASONING',
        actual_cost_eur=0.40,
        description='AI Insights Report token usage',
        input_tokens=100,
        output_tokens=100,
        provider='groq',
        model=model,
        attempt_key=attempt_key,
    )
    assert allowed is True
    entry_id = info['entry']['id']
    if settled_report is not None:
        receipt = ai_routes.credit_service.settle_quote(
            entry_id,
            user_id,
            0.10,
            10,
            10,
            'groq',
            model,
            reconciliation_attempt_key=attempt_key,
            reconciliation_result_digest=(
                ai_routes._insights_report_digest(settled_report)
            ),
        )
        assert receipt is not None
        assert receipt['status'] == 'CHARGED'
    return entry_id


def test_provider_failure_is_truthful_retryable_and_refunded(client, app, monkeypatch):
    registration = _register(client)

    class FailedProvider:
        groq_key = 'configured'
        groq_model = 'test-model'

        def invalidate_cache(self, _user_id):
            pass

        def will_hit_cache(self, _user_id, _assessment_data):
            return False

        def build_prompt(self, _user_id, _assessment_data):
            return InsightsPrompt('system', 'assessment data')

        def generate_report(
            self,
            _user_id,
            _assessment_data,
            prompt=None,
            *,
            allow_provider_dispatch=True,
        ):
            return {'_fallback': True}

    monkeypatch.setattr(ai_routes, 'InsightsReportService', FailedProvider)
    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    monkeypatch.setattr(ai_routes, 'token_pricing_configured', lambda: True)
    monkeypatch.setattr(ai_routes, 'quote', lambda *_args, **_kwargs: {'actual_cost_eur': 0.40, 'input_tokens': 1, 'output_tokens': 1})
    monkeypatch.setattr(ai_routes, 'collect_assessment_data', lambda _user_id: {'phases': [], 'responses': {}})

    response = client.post('/api/ai/insights-report', headers={
        'Authorization': f"Bearer {registration['session_token']}",
    }, json={})

    assert response.status_code == 503
    assert response.json == {
        'success': False,
        'error': 'No usable AI result is currently available.',
        'error_code': 'PROVIDER_UNAVAILABLE',
        'retryable': True,
        'credits_charged': False,
    }
    with app.app_context():
        entry = CreditLedgerEntry.query.one()
        assert entry.status == 'REFUNDED'
        assert entry.billed_credits == 10


@pytest.mark.parametrize('durably_refunded', [False, True])
def test_false_refund_requires_durable_refunded_ledger(
    client, app, monkeypatch, durably_refunded,
):
    registration = _register(client)

    class FailedProvider:
        groq_key = 'configured'
        groq_model = 'test-model'

        def invalidate_cache(self, _user_id):
            pass

        def will_hit_cache(self, _user_id, _assessment_data):
            return False

        def build_prompt(self, _user_id, _assessment_data):
            return InsightsPrompt('system', 'assessment data')

        def generate_report(
            self,
            _user_id,
            _assessment_data,
            prompt=None,
            *,
            allow_provider_dispatch=True,
        ):
            return {'_fallback': True}

    original_refund = ai_routes.credit_service.refund

    def refund_then_report_false(entry_id, user_id):
        if durably_refunded:
            assert original_refund(entry_id, user_id) is True
        return False

    monkeypatch.setattr(ai_routes, 'InsightsReportService', FailedProvider)
    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    monkeypatch.setattr(ai_routes, 'token_pricing_configured', lambda: True)
    monkeypatch.setattr(
        ai_routes,
        'quote',
        lambda *_args, **_kwargs: {
            'actual_cost_eur': 0.40,
            'input_tokens': 1,
            'output_tokens': 1,
        },
    )
    monkeypatch.setattr(
        ai_routes,
        'collect_assessment_data',
        lambda _user_id: {'phases': [], 'responses': {}},
    )
    monkeypatch.setattr(
        ai_routes.credit_service,
        'refund',
        refund_then_report_false,
    )

    response = client.post('/api/ai/insights-report', headers={
        'Authorization': f"Bearer {registration['session_token']}",
    }, json={})

    with app.app_context():
        entry = CreditLedgerEntry.query.one()
        assert entry.status == ('REFUNDED' if durably_refunded else 'CHARGED')
    if durably_refunded:
        assert response.status_code == 503
        assert response.json['error_code'] == 'PROVIDER_UNAVAILABLE'
        assert response.json['credits_charged'] is False
    else:
        assert response.status_code == 503
        assert response.json['error_code'] == 'BILLING_RECONCILIATION_REQUIRED'
        assert 'generation' not in response.json


def test_fallback_report_omits_groq_consensus_provenance(monkeypatch):
    _stub_consented_ai_context(monkeypatch)
    service = InsightsReportService()
    monkeypatch.setattr(service, '_call_groq', lambda _prompt: {
        **service._fallback_report(),
        'consensus': {
            'models': [{'provider': 'groq', 'model': service.groq_model}],
            'confidence': 1.0,
        },
    })

    report = service.generate_report(
        0,
        {'phases': [], 'responses': {}},
        allow_provider_dispatch=True,
    )

    assert report['_fallback'] is True
    assert 'consensus' not in report


def test_ai_boundary_policy_gates_fresh_and_cached_insights_reports(
    app, monkeypatch,
):
    from src.services import mvp_policies

    evaluated = []

    class BoundaryPolicy:
        def evaluate_generated_action(self, **kwargs):
            evaluated.append(kwargs)
            return {
                'allowed': 'proven' not in str(kwargs['action_payload']).lower(),
                'violations': ['no_validated_claims_without_evidence'],
            }

    monkeypatch.setattr(mvp_policies, 'AIBoundaryPolicy', BoundaryPolicy)
    service = InsightsReportService()
    fresh_report = _valid_report()
    rejected_cached_report = _valid_cached_report(service.groq_model)
    rejected_cached_report['venture']['summary'] = (
        'This is a proven solution for every customer.'
    )

    with app.app_context():
        assert service._is_usable_report(
            fresh_report,
            user_id=123,
        ) is True
        assert service._is_usable_report(
            rejected_cached_report,
            cached=True,
            user_id=123,
        ) is False

    assert len(evaluated) == 2
    assert all(call['user_id'] == 123 for call in evaluated)


@pytest.mark.parametrize('failure_stage', ['generation', 'settlement'])
def test_post_charge_exception_refunds_reserved_charge(
    client, app, monkeypatch, failure_stage,
):
    registration = _register(client)
    failure_message = f'{failure_stage} failed'

    class ExceptionalProvider:
        groq_key = 'configured'
        groq_model = 'test-model'

        def invalidate_cache(self, _user_id):
            pass

        def will_hit_cache(self, _user_id, _assessment_data):
            return False

        def build_prompt(self, _user_id, _assessment_data):
            return InsightsPrompt('system', 'assessment data')

        def generate_report(
            self,
            _user_id,
            _assessment_data,
            prompt=None,
            *,
            allow_provider_dispatch=True,
        ):
            if failure_stage == 'generation':
                raise RuntimeError(failure_message)
            return {
                'entrepreneur': {},
                '_metering': {
                    'provider': 'groq',
                    'model': self.groq_model,
                    'input_tokens': 2,
                    'output_tokens': 3,
                },
            }

    monkeypatch.setattr(ai_routes, 'InsightsReportService', ExceptionalProvider)
    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    monkeypatch.setattr(ai_routes, 'token_pricing_configured', lambda: True)
    monkeypatch.setattr(
        ai_routes,
        'quote',
        lambda *_args, **_kwargs: {'actual_cost_eur': 0.40, 'input_tokens': 1, 'output_tokens': 1},
    )
    monkeypatch.setattr(ai_routes, 'cost_eur', lambda *_args: 0.10)
    monkeypatch.setattr(
        ai_routes,
        'collect_assessment_data',
        lambda _user_id: {'phases': [], 'responses': {}},
    )
    if failure_stage == 'settlement':
        monkeypatch.setattr(
            ai_routes.credit_service,
            'settle_quote',
            lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError(failure_message)),
        )

    response = client.post('/api/ai/insights-report', headers={
        'Authorization': f"Bearer {registration['session_token']}",
    }, json={})

    assert response.status_code == 500
    assert response.json['error'] == 'Unable to generate AI insights'
    assert failure_message not in response.get_data(as_text=True)
    with app.app_context():
        assert CreditLedgerEntry.query.one().status == 'REFUNDED'


def test_refund_failure_returns_stable_billing_integrity_response(
    client, monkeypatch,
):
    registration = _register(client)

    class ExceptionalProvider:
        groq_key = 'configured'
        groq_model = 'test-model'

        def invalidate_cache(self, _user_id):
            pass

        def will_hit_cache(self, _user_id, _assessment_data):
            return False

        def build_prompt(self, _user_id, _assessment_data):
            return InsightsPrompt('system', 'assessment data')

        def generate_report(
            self,
            _user_id,
            _assessment_data,
            prompt=None,
            *,
            allow_provider_dispatch=True,
        ):
            raise RuntimeError('original generation failure')

    monkeypatch.setattr(ai_routes, 'InsightsReportService', ExceptionalProvider)
    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    monkeypatch.setattr(ai_routes, 'token_pricing_configured', lambda: True)
    monkeypatch.setattr(
        ai_routes,
        'quote',
        lambda *_args, **_kwargs: {'actual_cost_eur': 0.40, 'input_tokens': 1, 'output_tokens': 1},
    )
    monkeypatch.setattr(
        ai_routes,
        'collect_assessment_data',
        lambda _user_id: {'phases': [], 'responses': {}},
    )
    monkeypatch.setattr(
        ai_routes.credit_service,
        'refund',
        lambda *_args: (_ for _ in ()).throw(RuntimeError('refund failure')),
    )

    response = client.post('/api/ai/insights-report', headers={
        'Authorization': f"Bearer {registration['session_token']}",
    }, json={})

    assert response.status_code == 503
    assert response.json == {
        'success': False,
        'error': 'The reserved credit refund could not be verified.',
        'error_code': 'BILLING_RECONCILIATION_REQUIRED',
        'retryable': False,
        'reconciliation_required': True,
    }
    assert 'original generation failure' not in response.get_data(as_text=True)
    assert 'refund failure' not in response.get_data(as_text=True)


def test_successful_provider_cannot_set_internal_report_metadata(monkeypatch):
    monkeypatch.setenv('LLM_PROVIDER', 'groq')
    _stub_consented_ai_context(monkeypatch)
    provider_report = {
        **_valid_report(),
        '_fallback': True,
        '_metering': {'provider': 'attacker', 'input_tokens': 999999},
        '_from_cache': True,
        'generated_at': 'attacker-controlled',
        'consensus': {
            'models': [{'provider': 'attacker', 'model': 'attacker-model'}],
            'confidence': 1.0,
        },
    }
    completion = SimpleNamespace(
        choices=[SimpleNamespace(
            message=SimpleNamespace(content=json.dumps(provider_report)),
        )],
        usage=SimpleNamespace(prompt_tokens=12, completion_tokens=8),
    )

    class FakeGroq(_ClosableGroqDouble):
        def __init__(self, **_kwargs):
            self.chat = SimpleNamespace(completions=SimpleNamespace(
                create=lambda **_call_kwargs: completion,
            ))

    monkeypatch.setattr(insights_report_module, 'Groq', FakeGroq)
    service = InsightsReportService()
    service.groq_key = 'configured'
    service.groq_model = 'trusted-model'

    report = service.generate_report(
        0,
        {'phases': [], 'responses': {}},
        allow_provider_dispatch=True,
    )

    assert '_fallback' not in report
    assert '_from_cache' not in report
    assert report['_metering'] == {
        'provider': 'groq',
        'model': 'trusted-model',
        'input_tokens': 12,
        'output_tokens': 8,
    }
    assert report['generated_at'] != 'attacker-controlled'
    assert report['consensus'] == {
        'models': [{'model': 'trusted-model', 'provider': 'groq'}],
        'confidence': 0.0,
        'phases_analyzed': 0,
        'responses_analyzed': 0,
    }


@pytest.mark.parametrize(
    'unsafe_text',
    [
        'This is a fact. You will certainly succeed and make money.',
        'You should register the company and comply with the law.',
    ],
    ids=['fabricated-fact-and-promise', 'legal-advice'],
)
def test_real_insights_route_blocks_guardrail_output_and_refunds(
    client, app, monkeypatch, unsafe_text,
):
    monkeypatch.setenv('LLM_PROVIDER', 'groq')
    registration = _register(client)
    provider_report = _valid_report()
    provider_report['entrepreneur']['summary'] = unsafe_text
    completion = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(
            content=json.dumps(provider_report),
        ))],
        usage=SimpleNamespace(prompt_tokens=40, completion_tokens=30),
    )

    class FakeGroq(_ClosableGroqDouble):
        def __init__(self, **_kwargs):
            self.chat = SimpleNamespace(completions=SimpleNamespace(
                create=lambda **_call_kwargs: completion,
            ))

    monkeypatch.setenv('GROQ_API_KEY', 'configured-for-unit-test')
    monkeypatch.setattr(insights_report_module, 'Groq', FakeGroq)
    monkeypatch.setattr(
        insights_report_module,
        'require_capability_enabled',
        lambda _capability: None,
    )
    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    monkeypatch.setattr(ai_routes, 'token_pricing_configured', lambda: True)
    monkeypatch.setattr(ai_routes, 'is_capability_stopped', lambda _capability: False)
    monkeypatch.setattr(
        ai_routes,
        'quote',
        lambda *_args, **_kwargs: {
            'actual_cost_eur': 0.40,
            'input_tokens': 40,
            'output_tokens': 30,
        },
    )
    monkeypatch.setattr(
        ai_routes,
        'collect_assessment_data',
        lambda _user_id: {'phases': [], 'responses': {}},
    )
    monkeypatch.setattr(
        ai_context_builder,
        'build_venture_context',
        lambda _user_id: {
            'evidence': {'total': 0},
            'venture_state': {'blockers': []},
        },
    )
    monkeypatch.setattr(
        ai_context_builder,
        'format_context_for_prompt',
        lambda _context: 'canonical context',
    )

    response = client.post(
        '/api/ai/insights-report',
        headers={'Authorization': f"Bearer {registration['session_token']}"},
        json={},
    )

    assert response.status_code == 503
    assert response.json['error_code'] == 'PROVIDER_UNAVAILABLE'
    assert unsafe_text not in response.get_data(as_text=True)
    with app.app_context():
        entry = CreditLedgerEntry.query.one()
        assert entry.status == 'REFUNDED'
        assert entry.billed_credits == 10


@pytest.mark.parametrize(
    'provider_usage',
    [
        None,
        SimpleNamespace(prompt_tokens=0, completion_tokens=0),
    ],
    ids=['missing', 'zero'],
)
def test_unverifiable_provider_usage_rejects_result_and_refunds(
    client, app, monkeypatch, provider_usage,
):
    monkeypatch.setenv('LLM_PROVIDER', 'groq')
    registration = _register(client)
    provider_report = _valid_report()
    provider_report['entrepreneur']['score'] = 99
    completion = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(
            content=json.dumps(provider_report),
        ))],
        usage=provider_usage,
    )

    class FakeGroq(_ClosableGroqDouble):
        def __init__(self, **_kwargs):
            self.chat = SimpleNamespace(completions=SimpleNamespace(
                create=lambda **_call_kwargs: completion,
            ))

    monkeypatch.setenv('GROQ_API_KEY', 'configured-for-unit-test')
    monkeypatch.setattr(insights_report_module, 'Groq', FakeGroq)
    monkeypatch.setattr(
        insights_report_module,
        'require_capability_enabled',
        lambda _capability: None,
    )
    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    monkeypatch.setattr(ai_routes, 'token_pricing_configured', lambda: True)
    monkeypatch.setattr(ai_routes, 'is_capability_stopped', lambda _capability: False)
    monkeypatch.setattr(
        ai_routes,
        'quote',
        lambda *_args, **_kwargs: {
            'actual_cost_eur': 0.40,
            'input_tokens': 50_000,
            'output_tokens': 8192,
        },
    )
    monkeypatch.setattr(
        ai_routes,
        'collect_assessment_data',
        lambda _user_id: {'phases': [], 'responses': {}},
    )
    monkeypatch.setattr(
        ai_context_builder,
        'build_venture_context',
        lambda _user_id: {
            'evidence': {'total': 0},
            'venture_state': {'blockers': []},
        },
    )
    monkeypatch.setattr(
        ai_context_builder,
        'format_context_for_prompt',
        lambda _context: 'canonical context',
    )

    response = client.post('/api/ai/insights-report', headers={
        'Authorization': f"Bearer {registration['session_token']}",
    }, json={})

    assert response.status_code == 502
    assert response.json == {
        'success': False,
        'error': 'The AI provider returned unverifiable usage. No AI result was accepted.',
        'error_code': 'PROVIDER_USAGE_UNVERIFIABLE',
        'retryable': True,
        'credits_charged': False,
    }
    assert '99' not in response.get_data(as_text=True)
    with app.app_context():
        assert CreditLedgerEntry.query.one().status == 'REFUNDED'


def test_quote_and_provider_use_the_same_complete_immutable_prompt(
    client, monkeypatch,
):
    monkeypatch.setenv('LLM_PROVIDER', 'groq')
    registration = _register(client)
    canonical_context = '=== CANONICAL VENTURE CONTEXT ===\n' + ('context-' * 3000)
    venture_context = {
        'source_version': 'test-version',
        'evidence': {'total': 1},
        'venture_state': {'blockers': []},
        'governance': {'cannot_override': []},
    }
    assessment_data = {
        'phases': [{
            'id': 'self_discovery',
            'name': 'Self Discovery',
            'progress': 100,
            'completed': True,
        }],
        'responses': {'self_discovery': [{
            'section_id': 'purpose',
            'question_id': 'problem_statement',
            'question_text': 'What problem are you solving?',
            'response_value': 'Founder reconciliation takes too long.',
        }]},
    }
    captured = {}

    completion = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(
            content=json.dumps(_valid_report()),
        ))],
        usage=SimpleNamespace(prompt_tokens=123, completion_tokens=45),
    )

    class FakeGroq(_ClosableGroqDouble):
        def __init__(self, **_kwargs):
            self.chat = SimpleNamespace(completions=SimpleNamespace(
                create=self._create,
            ))

        @staticmethod
        def _create(**kwargs):
            captured['provider_kwargs'] = kwargs
            return completion

    original_build_prompt = InsightsReportService.build_prompt
    original_call_groq = InsightsReportService._call_groq

    def track_build_prompt(service, user_id, data):
        prompt = original_build_prompt(service, user_id, data)
        captured.setdefault('built_prompts', []).append(prompt)
        captured['built_prompt'] = prompt
        return prompt

    def track_call_groq(service, prompt):
        captured['called_prompt'] = prompt
        return original_call_groq(service, prompt)

    def capture_quote(text, max_output_tokens, *, framing_tokens):
        captured['quote_text'] = text
        captured['max_output_tokens'] = max_output_tokens
        captured['framing_tokens'] = framing_tokens
        return {
            'actual_cost_eur': 0.01,
            'input_tokens': len(text),
            'output_tokens': max_output_tokens,
        }

    monkeypatch.setenv('GROQ_API_KEY', 'configured-for-unit-test')
    monkeypatch.setattr(insights_report_module, 'Groq', FakeGroq)
    monkeypatch.setattr(
        insights_report_module,
        'require_capability_enabled',
        lambda _capability: None,
    )
    monkeypatch.setattr(
        InsightsReportService,
        'build_prompt',
        track_build_prompt,
    )
    monkeypatch.setattr(
        InsightsReportService,
        '_call_groq',
        track_call_groq,
    )
    monkeypatch.setattr(
        ai_context_builder,
        'build_venture_context',
        lambda _user_id: venture_context,
    )
    monkeypatch.setattr(
        ai_context_builder,
        'format_context_for_prompt',
        lambda _context: canonical_context,
    )
    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    monkeypatch.setattr(ai_routes, 'token_pricing_configured', lambda: True)
    monkeypatch.setattr(ai_routes, 'is_capability_stopped', lambda _capability: False)
    monkeypatch.setattr(ai_routes, 'quote', capture_quote)
    monkeypatch.setattr(ai_routes, 'cost_eur', lambda *_args: 0.001)
    monkeypatch.setattr(
        ai_routes,
        'collect_assessment_data',
        lambda _user_id: assessment_data,
    )
    monkeypatch.setattr(
        ai_routes.credit_service,
        'charge',
        lambda **_kwargs: (True, {'entry': {'id': 1}}),
    )
    monkeypatch.setattr(
        ai_routes.credit_service,
        'settle_quote',
        lambda *_args, **_kwargs: {'id': 1, 'status': 'CHARGED'},
    )

    response = client.post('/api/ai/insights-report', headers={
        'Authorization': f"Bearer {registration['session_token']}",
    }, json={})

    assert response.status_code == 200
    prompt = captured['built_prompt']
    assert len(canonical_context) > 20_000
    assert prompt.user.startswith(canonical_context + '\n\n')
    assert captured['quote_text'] == prompt.quote_text
    assert captured['quote_text'].count(canonical_context) == 1
    assert (
        captured['framing_tokens']
        == ai_routes.INSIGHTS_REPORT_CHAT_FRAMING_TOKEN_BOUND
    )
    assert captured['built_prompts'] == [prompt]
    assert captured['called_prompt'] is prompt
    assert captured['provider_kwargs']['messages'] == prompt.provider_messages()
    with pytest.raises(AttributeError):
        prompt.user = 'mutated'


def test_cache_fingerprint_binds_message_boundaries_and_context_provenance():
    service = InsightsReportService()
    context = InsightsContextMetadata(
        source_version='source-v1',
        evidence_count=3,
        blockers_remain=False,
        cannot_override=('rule-a',),
    )
    base = InsightsPrompt('ab', 'c', context)
    base_key = service._cache_key(7, base)

    assert service._cache_key(7, base) == base_key
    assert service._cache_key(
        7,
        InsightsPrompt('a', 'bc', context),
    ) != base_key
    assert service._cache_key(
        7,
        InsightsPrompt('changed-system', 'c', context),
    ) != base_key
    assert service._cache_key(
        7,
        InsightsPrompt('ab', 'changed-user', context),
    ) != base_key
    assert service._cache_key(
        7,
        InsightsPrompt(
            'ab',
            'c',
            context._replace(source_version='source-v2'),
        ),
    ) != base_key
    assert service._cache_key(
        7,
        InsightsPrompt('ab', 'c', None),
    ) != base_key
    assert base_key.startswith('insights:report:7:v4:')
    assert len(base_key.rsplit(':', 1)[-1]) == 64


@pytest.mark.parametrize(
    ('attribute', 'replacement'),
    [
        ('groq_model', 'different-model'),
        ('PROVIDER', 'different-provider'),
        ('TEMPERATURE', 0.9),
        ('RESPONSE_FORMAT', {'type': 'different-format'}),
        ('MAX_OUTPUT_TOKENS', 4096),
        ('PROVIDER_TIMEOUT', 30),
    ],
)
def test_cache_fingerprint_binds_provider_request_parameters(
    attribute,
    replacement,
):
    service = InsightsReportService()
    prompt = InsightsPrompt('system', 'user')
    baseline = service._cache_key(7, prompt)

    setattr(service, attribute, replacement)

    assert service._cache_key(7, prompt) != baseline


def test_cache_fingerprint_ignores_volatile_context_timestamp(monkeypatch):
    service = InsightsReportService()
    timestamps = iter((
        '2026-07-29T00:00:00+00:00',
        '2026-07-29T00:01:00+00:00',
    ))

    def build_context(_user_id):
        return {
            'source_version': 'stable-source',
            'generated_at': next(timestamps),
            'evidence': {'total': 2},
            'venture_state': {'blockers': []},
            'governance': {'cannot_override': ['rule-a']},
        }

    monkeypatch.setattr(
        ai_context_builder,
        'build_venture_context',
        build_context,
    )
    assessment_data = {'phases': [], 'responses': {}}

    first = service.build_prompt(7, assessment_data)
    second = service.build_prompt(7, assessment_data)

    assert first == second
    assert service._cache_key(7, first) == service._cache_key(7, second)


def test_canonical_context_failure_blocks_cache_billing_and_provider(
    client,
    monkeypatch,
):
    registration = _register(client)
    side_effects = []

    def fail_context(_user_id):
        raise RuntimeError('private canonical context failure detail')

    monkeypatch.setenv('GROQ_API_KEY', 'configured-for-unit-test')
    monkeypatch.setattr(
        ai_context_builder,
        'build_venture_context',
        fail_context,
    )
    monkeypatch.setattr(
        InsightsReportService,
        'probe_cached_report',
        lambda *_args: side_effects.append('cache') or (True, None),
    )
    monkeypatch.setattr(
        ai_routes.credit_service,
        'charge',
        lambda **_kwargs: side_effects.append('charge'),
    )
    monkeypatch.setattr(
        InsightsReportService,
        '_call_groq',
        lambda *_args: side_effects.append('provider'),
    )
    monkeypatch.setattr(
        ai_routes,
        'collect_assessment_data',
        lambda _user_id: {'phases': [], 'responses': {}},
    )
    with client.application.app_context():
        ledger_count_before = CreditLedgerEntry.query.count()

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    assert response.status_code == 503
    assert response.json == {
        'success': False,
        'error': (
            'Canonical venture context is temporarily unavailable. '
            'No AI request was sent.'
        ),
        'error_code': 'AI_CONTEXT_UNAVAILABLE',
        'retryable': True,
        'credits_charged': False,
    }
    assert 'private canonical context failure detail' not in response.get_data(
        as_text=True,
    )
    assert side_effects == []
    with client.application.app_context():
        assert CreditLedgerEntry.query.count() == ledger_count_before


def test_build_prompt_exposes_only_typed_context_failure(monkeypatch):
    monkeypatch.setattr(
        ai_context_builder,
        'build_venture_context',
        lambda _user_id: (_ for _ in ()).throw(
            RuntimeError('private context detail')
        ),
    )

    with pytest.raises(
        InsightsContextUnavailableError,
        match='Canonical AI governance context is unavailable',
    ) as raised:
        InsightsReportService().build_prompt(
            7,
            {'phases': [], 'responses': {}},
        )

    assert 'private context detail' not in str(raised.value)


def test_missing_provider_key_returns_truthful_non_success(
    client,
    monkeypatch,
):
    registration = _register(client)
    monkeypatch.delenv('GROQ_API_KEY', raising=False)
    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    monkeypatch.setattr(
        ai_routes,
        'collect_assessment_data',
        lambda _user_id: {'phases': [], 'responses': {}},
    )

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    assert response.status_code == 503
    assert response.json['success'] is False
    assert response.json['error_code'] == 'PROVIDER_UNAVAILABLE'
    assert 'report' not in response.json
    assert 'governance' not in response.json


@pytest.mark.parametrize(
    ('body', 'content_type', 'expected_status'),
    [
        ('{"refresh":', 'application/json', 400),
        ('null', 'application/json', 400),
        ('[]', 'application/json', 400),
        ('{}', 'text/plain', 415),
    ],
    ids=['malformed-json', 'null-json', 'array-json', 'wrong-content-type'],
)
def test_invalid_request_body_has_no_cache_billing_or_provider_side_effects(
    client,
    monkeypatch,
    body,
    content_type,
    expected_status,
):
    registration = _register(client)
    side_effects = []

    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    monkeypatch.setattr(
        ai_routes,
        'InsightsReportService',
        lambda: side_effects.append('service') or pytest.fail(
            'invalid body must be rejected before service construction'
        ),
    )
    monkeypatch.setattr(
        ai_routes,
        'collect_assessment_data',
        lambda _user_id: side_effects.append('assessment') or pytest.fail(
            'invalid body must not collect assessment data'
        ),
    )
    monkeypatch.setattr(
        ai_routes.credit_service,
        'charge',
        lambda **_kwargs: side_effects.append('charge') or pytest.fail(
            'invalid body must not reserve credits'
        ),
    )

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        data=body,
        content_type=content_type,
    )

    assert response.status_code == expected_status
    assert response.json['success'] is False
    assert side_effects == []


@pytest.mark.parametrize(
    'provider_outcome',
    [
        None,
        '',
        '{not-json',
        '{}',
        json.dumps({'entrepreneur': {}}),
        RuntimeError('provider unavailable'),
    ],
    ids=[
        'missing-content',
        'empty-content',
        'invalid-json',
        'empty-object',
        'invalid-schema',
        'provider-exception',
    ],
)
def test_missing_exception_and_invalid_provider_results_have_no_provenance(
    monkeypatch,
    provider_outcome,
):
    class FakeGroq(_ClosableGroqDouble):
        def __init__(self, **_kwargs):
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(create=self._create),
            )

        @staticmethod
        def _create(**_kwargs):
            if isinstance(provider_outcome, Exception):
                raise provider_outcome
            return SimpleNamespace(
                choices=[SimpleNamespace(
                    message=SimpleNamespace(content=provider_outcome),
                )],
                usage=SimpleNamespace(
                    prompt_tokens=10,
                    completion_tokens=10,
                ),
            )

    monkeypatch.setattr(insights_report_module, 'Groq', FakeGroq)
    monkeypatch.setattr(
        insights_report_module,
        'require_capability_enabled',
        lambda _capability: None,
    )
    service = InsightsReportService()
    service.groq_key = 'configured'

    report = service.generate_report(
        0,
        {'phases': [], 'responses': {}},
        prompt=InsightsPrompt('system', 'user'),
        allow_provider_dispatch=True,
    )

    assert report == {'_fallback': True}
    assert 'generated_at' not in report
    assert 'consensus' not in report


def _assert_invalid_report_is_not_accepted_or_cached(
    monkeypatch,
    invalid_report,
):
    service = InsightsReportService()
    service.ENABLE_CACHE = True
    service.groq_key = 'configured'
    monkeypatch.setattr(service, '_get_cache', lambda _key: None)
    monkeypatch.setattr(
        service,
        '_call_groq',
        lambda _prompt: invalid_report,
    )
    monkeypatch.setattr(
        service,
        '_set_cache',
        lambda *_args: pytest.fail('invalid provider report must not be cached'),
    )

    report = service.generate_report(
        7,
        {'phases': [], 'responses': {}},
        prompt=InsightsPrompt('system', 'user'),
        allow_provider_dispatch=True,
    )

    assert report == {'_fallback': True}
    assert 'generated_at' not in report
    assert 'consensus' not in report


def test_provider_schema_rejects_missing_nested_field(monkeypatch):
    invalid_report = _valid_report()
    del invalid_report['entrepreneur']['radar']['Culture']

    _assert_invalid_report_is_not_accepted_or_cached(
        monkeypatch,
        invalid_report,
    )


@pytest.mark.parametrize(
    'invalid_case',
    [
        'boolean_string',
        'literal_float',
        'enum_list',
        'section_list',
    ],
)
def test_provider_schema_rejects_wrong_nested_type(
    monkeypatch,
    invalid_case,
):
    invalid_report = _valid_report()
    if invalid_case == 'boolean_string':
        invalid_report['readiness']['unlocked'] = 'false'
    elif invalid_case == 'literal_float':
        invalid_report['venture']['interviews_target'] = 20.0
    elif invalid_case == 'enum_list':
        invalid_report['alignment']['sweet_spots'][0]['relation'] = [
            'Reinforces'
        ]
    else:
        invalid_report['entrepreneur'] = []

    _assert_invalid_report_is_not_accepted_or_cached(
        monkeypatch,
        invalid_report,
    )


@pytest.mark.parametrize(
    'invalid_case',
    [
        'overall_score',
        'negative_count',
        'heatmap_score',
        'card_subscore_distance',
    ],
)
def test_provider_schema_rejects_invalid_bounds(
    monkeypatch,
    invalid_case,
):
    invalid_report = _valid_report()
    if invalid_case == 'overall_score':
        invalid_report['entrepreneur']['score'] = 101
    elif invalid_case == 'negative_count':
        invalid_report['venture']['runway_months'] = -1
    elif invalid_case == 'heatmap_score':
        invalid_report['venture']['heatmap']['Strategic'][0] = 101
    else:
        invalid_report['entrepreneur']['phases'][0]['cards'][0]['subs'][0][
            'score'
        ] = 0

    _assert_invalid_report_is_not_accepted_or_cached(
        monkeypatch,
        invalid_report,
    )


def test_provider_schema_rejects_unexpected_nested_field(monkeypatch):
    invalid_report = _valid_report()
    invalid_report['venture']['provider_claimed_internal_state'] = True

    _assert_invalid_report_is_not_accepted_or_cached(
        monkeypatch,
        invalid_report,
    )


def test_cached_confidence_rejects_huge_integer_without_raising():
    service = InsightsReportService()
    cached_report = _valid_cached_report(service.groq_model)
    cached_report['consensus']['confidence'] = 1 << 100_000

    assert service._is_usable_report(cached_report, cached=True) is False


@pytest.mark.parametrize(
    'unsafe_text',
    [
        'This is a fact.',
        'You should register the company now.',
        'You will certainly succeed and make money.',
    ],
)
def test_cached_report_output_guardrails_are_rechecked(unsafe_text):
    service = InsightsReportService()
    cached_report = _valid_cached_report(service.groq_model)
    cached_report['venture']['summary'] = unsafe_text

    assert service._is_usable_report(cached_report, cached=True) is False


def test_report_validator_is_total_under_recursive_json_substitution():
    service = InsightsReportService()
    substitutions = (
        None,
        False,
        True,
        -1,
        0,
        1 << 100_000,
        -0.5,
        float('nan'),
        float('inf'),
        '',
        'مرحبا 🚀',
        [],
        [None],
        {},
        {'unexpected': None},
    )
    baselines = (
        (False, _valid_report()),
        (True, _valid_cached_report(service.groq_model)),
    )

    for cached, baseline in baselines:
        for path in tuple(_json_paths(baseline)):
            for replacement in substitutions:
                mutated = _replace_json_path(
                    baseline,
                    path,
                    replacement,
                )
                try:
                    result = service._is_usable_report(
                        mutated,
                        cached=cached,
                    )
                except Exception as exc:
                    pytest.fail(
                        'validator raised for '
                        f'cached={cached}, path={path}, '
                        f'replacement_type={type(replacement).__name__}: '
                        f'{type(exc).__name__}'
                    )
                assert type(result) is bool


def test_invalid_cached_schema_is_ignored_and_replaced_only_by_valid_report(
    monkeypatch,
):
    _stub_consented_ai_context(monkeypatch)
    service = InsightsReportService()
    service.ENABLE_CACHE = True
    poisoned_cache = _valid_cached_report(service.groq_model)
    del poisoned_cache['alignment']['risk_zones'][0]['action']
    provider_calls = []
    cache_writes = []
    provider_report = {
        **_valid_report(),
        '_metering': {
            'provider': 'groq',
            'model': service.groq_model,
            'input_tokens': 10,
            'output_tokens': 10,
        },
    }
    monkeypatch.setattr(
        service,
        '_get_cache',
        lambda _key: deepcopy(poisoned_cache),
    )
    monkeypatch.setattr(
        service,
        '_call_groq',
        lambda _prompt: provider_calls.append(True) or deepcopy(
            provider_report
        ),
    )
    monkeypatch.setattr(
        service,
        '_set_cache',
        lambda key, report, **_kwargs: (
            cache_writes.append((key, report)) or True
        ),
    )
    assessment_data = {'phases': [], 'responses': {}}
    prompt = InsightsPrompt('system', 'user')

    assert service.will_hit_cache(7, assessment_data) is False
    report = service.generate_report(
        7,
        assessment_data,
        prompt=prompt,
        allow_provider_dispatch=True,
    )

    assert provider_calls == [True]
    assert report['_metering'] == provider_report['_metering']
    assert cache_writes == []
    assert service.publish_cached_report(7, prompt, report) is True
    assert len(cache_writes) == 1
    assert service._is_usable_report(cache_writes[0][1], cached=True)


def test_complete_cached_schema_is_returned_without_provider_dispatch(
    monkeypatch,
):
    _stub_consented_ai_context(monkeypatch)
    service = InsightsReportService()
    service.ENABLE_CACHE = True
    cached_report = _valid_cached_report(service.groq_model)
    monkeypatch.setattr(
        service,
        '_get_cache',
        lambda _key: deepcopy(cached_report),
    )
    monkeypatch.setattr(
        service,
        '_call_groq',
        lambda _prompt: pytest.fail('valid cache must avoid provider dispatch'),
    )
    assessment_data = {'phases': [], 'responses': {}}

    assert service.will_hit_cache(7, assessment_data) is True
    report = service.generate_report(
        7,
        assessment_data,
        allow_provider_dispatch=False,
    )

    assert report['_from_cache'] is True
    assert {
        key: value
        for key, value in report.items()
        if key != '_from_cache'
    } == cached_report


def test_account_erasure_fence_removes_and_permanently_blocks_user_cache(
    _insights_redis,
):
    service = InsightsReportService()
    prompt = InsightsPrompt('system', 'user')
    other_prompt = InsightsPrompt('system', 'other-user')
    report = _valid_cached_report(service.groq_model)

    assert service.publish_cached_report(7, prompt, report) is True
    assert service.publish_cached_report(8, other_prompt, report) is True
    assert service.get_cached_report(7, prompt) is not None

    assert service.invalidate_cache(7) is True

    assert service.get_cached_report(7, prompt) is None
    assert service.publish_cached_report(7, prompt, report) is False
    assert service.get_cached_report(8, other_prompt) is not None
    assert _insights_redis.get('insights:erasure:7') == '1'
    assert not any(
        key.startswith('insights:report:7:')
        for key in _insights_redis._values
    )


def test_account_erasure_cache_invalidation_rejects_false_fence_write(
    monkeypatch,
):
    service = InsightsReportService()

    class RejectedFenceRedis:
        def set(self, _key, _value):
            return False

        def scan_iter(self, _pattern):
            return pytest.fail('cache deletion must not start without a fence')

    monkeypatch.setattr(service, '_get_redis', lambda: RejectedFenceRedis())

    assert service.invalidate_cache(7) is False


def test_account_erasure_fence_makes_cache_probe_unavailable(
    _insights_redis,
):
    service = InsightsReportService()
    prompt = InsightsPrompt('system', 'user')

    assert _insights_redis.set('insights:erasure:7', '1') is True

    assert service.probe_cached_report(7, prompt) == (False, None)


def test_post_fence_deletion_rollback_blocks_billing_and_provider_dispatch(
    client,
    monkeypatch,
    _insights_redis,
):
    registration = _register(client)
    user_id = registration['user']['id']
    headers = {
        'Authorization': f"Bearer {registration['session_token']}",
    }

    # Force a failure after the persistent insights fence is installed and
    # after the SQL purge has been staged. The service must roll SQL back while
    # deliberately retaining the Redis fence.
    monkeypatch.setenv(
        'REDIS_URL',
        'redis://configured-but-unavailable.example.test/0',
    )
    monkeypatch.setattr(redis_client, 'get_redis', lambda: None)
    operation_id = str(uuid4())

    deletion = client.post(
        '/api/v1/privacy/delete-account',
        headers=headers,
        json={
            'confirm': 'DELETE MY ACCOUNT',
            'deletion_operation_id': operation_id,
        },
    )

    assert deletion.status_code == 500
    assert deletion.json['code'] == 'deletion_incomplete_cache_fenced'
    assert deletion.json['failure_code'] == 'session_cache_eviction_failed'
    assert deletion.json['cache_state'] == 'fenced_and_purged'
    assert deletion.json['retry_with_same_operation_id'] is True
    assert deletion.json['is_complete'] is False
    assert _insights_redis.get(f'insights:erasure:{user_id}') == '1'

    service = InsightsReportService()
    service.groq_key = 'configured'
    service.groq_model = 'test-model'
    side_effects = []
    monkeypatch.setattr(
        service,
        'build_prompt',
        lambda *_args: InsightsPrompt('system', 'assessment data'),
    )
    monkeypatch.setattr(
        service,
        '_call_groq',
        lambda _prompt: side_effects.append('provider') or pytest.fail(
            'a fenced active account must not contact the provider'
        ),
    )
    _patch_metered_insights_dependencies(monkeypatch, lambda: service)
    monkeypatch.setattr(
        ai_routes.credit_service,
        'charge',
        lambda **_kwargs: side_effects.append('charge') or pytest.fail(
            'a fenced active account must not reserve credit'
        ),
    )

    response = client.post(
        '/api/ai/insights-report',
        headers=headers,
        json={},
    )

    _assert_truthful_deduplication_failure(response)
    assert side_effects == []

    monkeypatch.setattr(redis_client, 'get_redis', lambda: _insights_redis)
    retried_deletion = client.post(
        '/api/v1/privacy/delete-account',
        headers=headers,
        json={
            'confirm': 'DELETE MY ACCOUNT',
            'deletion_operation_id': operation_id,
        },
    )

    assert retried_deletion.status_code == 200
    assert retried_deletion.json['is_complete'] is True


def test_report_service_defaults_to_no_provider_dispatch(monkeypatch):
    _stub_consented_ai_context(monkeypatch)
    service = InsightsReportService()
    service.groq_key = 'configured'
    monkeypatch.setattr(
        service,
        '_call_groq',
        lambda _prompt: pytest.fail(
            'provider dispatch requires an explicit metered-boundary grant'
        ),
    )

    report = service.generate_report(
        7,
        {'phases': [], 'responses': {}},
    )

    assert report == {'_fallback': True}


def test_cached_fallback_is_ignored_and_never_rewritten(
    monkeypatch,
):
    _stub_consented_ai_context(monkeypatch)
    service = InsightsReportService()
    service.ENABLE_CACHE = True
    provider_calls = []
    cache_writes = []
    provider_report = {
        **_valid_report(),
        '_metering': {
            'provider': 'groq',
            'model': service.groq_model,
            'input_tokens': 10,
            'output_tokens': 10,
        },
    }
    monkeypatch.setattr(
        service,
        '_get_cache',
        lambda _key: {
            '_fallback': True,
            'entrepreneur': {'score': 0},
            'consensus': {'models': [{'provider': 'groq'}]},
        },
    )
    monkeypatch.setattr(
        service,
        '_call_groq',
        lambda _prompt: provider_calls.append(True) or dict(provider_report),
    )
    monkeypatch.setattr(
        service,
        '_set_cache',
        lambda key, value, **_kwargs: (
            cache_writes.append((key, value)) or True
        ),
    )
    assessment_data = {'phases': [], 'responses': {}}
    prompt = InsightsPrompt('system', 'user')

    assert service.will_hit_cache(7, assessment_data) is False
    report = service.generate_report(
        7,
        assessment_data,
        prompt=prompt,
        allow_provider_dispatch=True,
    )

    assert provider_calls == [True]
    assert report['_metering'] == provider_report['_metering']
    assert cache_writes == []
    assert service.publish_cached_report(7, prompt, report) is True
    assert len(cache_writes) == 1
    assert '_fallback' not in cache_writes[0][1]
    assert '_metering' not in cache_writes[0][1]


def test_validated_cache_snapshot_survives_eviction_without_dispatch(
    client,
    monkeypatch,
):
    registration = _register(client)
    service = InsightsReportService()
    service.ENABLE_CACHE = True
    service.groq_key = 'configured'
    cache_reads = []
    provider_calls = []
    charge_calls = []

    monkeypatch.setattr(
        service,
        'probe_cached_report',
        lambda _user_id, _prompt: (
            cache_reads.append(True)
            or (
                True,
                _valid_cached_report(service.groq_model)
                if len(cache_reads) == 1
                else None,
            )
        ),
    )
    monkeypatch.setattr(
        service,
        '_call_groq',
        lambda _prompt: provider_calls.append(True) or _valid_report(),
    )
    monkeypatch.setattr(
        ai_routes,
        'InsightsReportService',
        lambda: service,
    )
    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    monkeypatch.setattr(
        ai_routes,
        'collect_assessment_data',
        lambda _user_id: {'phases': [], 'responses': {}},
    )
    monkeypatch.setattr(
        ai_routes.credit_service,
        'charge',
        lambda **_kwargs: charge_calls.append(True),
    )
    monkeypatch.setattr(
        ai_routes,
        '_lock_metered_ai_dispatch',
        lambda _user_id: pytest.fail(
            'cache-only request must not enter the live dispatch boundary'
        ),
    )

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    assert response.status_code == 200
    assert response.json['success'] is True
    assert response.json['from_cache'] is True
    assert provider_calls == []
    assert charge_calls == []
    assert cache_reads == [True]


def test_provider_fallback_is_never_cached(monkeypatch):
    service = InsightsReportService()
    service.ENABLE_CACHE = True
    monkeypatch.setattr(service, '_get_cache', lambda _key: None)
    monkeypatch.setattr(
        service,
        '_call_groq',
        lambda _prompt: {'_fallback': True},
    )
    monkeypatch.setattr(
        service,
        '_set_cache',
        lambda *_args: pytest.fail('fallback must not be cached'),
    )

    report = service.generate_report(
        7,
        {'phases': [], 'responses': {}},
        prompt=InsightsPrompt('system', 'user'),
        allow_provider_dispatch=True,
    )

    assert report == {'_fallback': True}


def test_final_consent_recheck_refunds_before_provider_dispatch(
    client,
    app,
    monkeypatch,
):
    registration = _register(client)
    provider_calls = []

    class Provider:
        groq_key = 'configured'
        groq_model = 'test-model'

        def invalidate_cache(self, _user_id):
            pass

        def will_hit_cache(self, _user_id, _assessment_data):
            return False

        def build_prompt(self, _user_id, _assessment_data):
            return InsightsPrompt('system', 'assessment data')

        def generate_report(self, *_args, **_kwargs):
            provider_calls.append(True)
            return _valid_report()

    monkeypatch.setattr(ai_routes, 'InsightsReportService', Provider)
    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    boundary_checks = iter([None, 'AI_PROCESSING_CONSENT_REQUIRED'])
    monkeypatch.setattr(
        ai_routes,
        '_lock_ai_data_access',
        lambda *_args, **_kwargs: next(boundary_checks),
    )
    monkeypatch.setattr(
        ai_routes,
        'get_user_consent_status',
        lambda *_args, **_kwargs: {'AI_PROCESSING': False},
    )
    monkeypatch.setattr(ai_routes, 'token_pricing_configured', lambda: True)
    monkeypatch.setattr(
        ai_routes,
        'quote',
        lambda *_args, **_kwargs: {
            'actual_cost_eur': 0.40,
            'input_tokens': 10,
            'output_tokens': 10,
        },
    )
    monkeypatch.setattr(
        ai_routes,
        'collect_assessment_data',
        lambda _user_id: {'phases': [], 'responses': {}},
    )

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    assert response.status_code == 403
    assert response.json['error_code'] == 'AI_PROCESSING_CONSENT_REQUIRED'
    assert response.json['credits_charged'] is False
    assert provider_calls == []
    with app.app_context():
        assert CreditLedgerEntry.query.one().status == 'REFUNDED'


@pytest.mark.parametrize(
    'settlement_outcome',
    ['false', 'over-quote'],
)
def test_settlement_failure_never_publishes_cache(
    client,
    monkeypatch,
    settlement_outcome,
):
    registration = _register(client)
    events = []

    class Provider:
        groq_key = 'configured'
        groq_model = 'test-model'

        def will_hit_cache(self, _user_id, _assessment_data):
            return False

        def build_prompt(self, _user_id, _assessment_data):
            return InsightsPrompt('system', 'assessment data')

        def generate_report(self, *_args, **_kwargs):
            events.append('provider')
            return {
                **_valid_report(),
                '_metering': {
                    'provider': 'groq',
                    'model': self.groq_model,
                    'input_tokens': 10,
                    'output_tokens': 10,
                },
            }

        def publish_cached_report(self, *_args, **_kwargs):
            events.append('publish')
            return True

    def settle(*_args, **_kwargs):
        events.append('settle')
        if settlement_outcome == 'over-quote':
            raise ValueError('Actual usage exceeds approved quote')
        return None

    monkeypatch.setattr(ai_routes, 'InsightsReportService', Provider)
    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    monkeypatch.setattr(ai_routes, 'is_capability_stopped', lambda *_args: False)
    monkeypatch.setattr(ai_routes, 'token_pricing_configured', lambda: True)
    monkeypatch.setattr(
        ai_routes,
        'collect_assessment_data',
        lambda _user_id: {'phases': [], 'responses': {}},
    )
    monkeypatch.setattr(
        ai_routes,
        'quote',
        lambda *_args, **_kwargs: {
            'actual_cost_eur': 0.40,
            'input_tokens': 100,
            'output_tokens': 100,
        },
    )
    monkeypatch.setattr(ai_routes, 'cost_eur', lambda *_args: 0.10)
    monkeypatch.setattr(
        ai_routes.credit_service,
        'charge',
        lambda **_kwargs: (True, {'entry': {'id': 41}}),
    )
    monkeypatch.setattr(ai_routes.credit_service, 'settle_quote', settle)
    monkeypatch.setattr(
        ai_routes.credit_service,
        'refund',
        lambda *_args: events.append('refund') or True,
    )
    monkeypatch.setattr(
        ai_routes,
        '_lock_metered_ai_dispatch',
        lambda _user_id: None,
    )
    monkeypatch.setattr(
        ai_routes,
        '_lock_ai_data_access',
        lambda *_args, **_kwargs: None,
    )

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    assert response.status_code == 500
    assert events == ['provider', 'settle', 'refund']


def test_confirmed_settlement_and_publication_exception_never_refund(
    client,
    monkeypatch,
):
    registration = _register(client)
    events = []
    cached_report = {'value': None}

    class Provider:
        groq_key = 'configured'
        groq_model = 'test-model'

        def probe_personal_cache_state(self, _user_id):
            return PersonalCacheState.AVAILABLE

        def probe_cached_report(self, _user_id, _prompt):
            return True, deepcopy(cached_report['value'])

        def build_prompt(self, _user_id, _assessment_data):
            return InsightsPrompt('system', 'assessment data')

        def generate_report(self, *_args, **_kwargs):
            events.append('provider')
            return {
                **_valid_report(),
                '_metering': {
                    'provider': 'groq',
                    'model': self.groq_model,
                    'input_tokens': 10,
                    'output_tokens': 10,
                },
            }

        def publish_cached_report(self, _user_id, _prompt, report):
            events.append('publish')
            cached_report['value'] = deepcopy(report)
            events.append('cache-visible')
            raise RuntimeError('post-write transport failure')

    original_success_response = ai_routes._insights_success_response

    def serialize_success(*args, **kwargs):
        events.append('serialize')
        return original_success_response(*args, **kwargs)

    monkeypatch.setattr(ai_routes, 'InsightsReportService', Provider)
    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    monkeypatch.setattr(ai_routes, 'is_capability_stopped', lambda *_args: False)
    monkeypatch.setattr(ai_routes, 'token_pricing_configured', lambda: True)
    monkeypatch.setattr(
        ai_routes,
        'collect_assessment_data',
        lambda _user_id: {'phases': [], 'responses': {}},
    )
    monkeypatch.setattr(
        ai_routes,
        'quote',
        lambda *_args, **_kwargs: {
            'actual_cost_eur': 0.40,
            'input_tokens': 100,
            'output_tokens': 100,
        },
    )
    monkeypatch.setattr(ai_routes, 'cost_eur', lambda *_args: 0.10)
    monkeypatch.setattr(
        ai_routes.credit_service,
        'charge',
        lambda **kwargs: (
            True,
            {
                'entry': {'id': 42},
                'attempt_key': kwargs['attempt_key'],
            },
        ),
    )
    monkeypatch.setattr(
        ai_routes.credit_service,
        'settle_quote',
        lambda *_args, **_kwargs: (
            events.append('settle')
            or {'id': 42, 'status': 'CHARGED'}
        ),
    )
    monkeypatch.setattr(
        ai_routes.credit_service,
        'refund',
        lambda *_args: events.append('refund') or True,
    )
    monkeypatch.setattr(
        ai_routes.credit_service,
        'resolve_attempt',
        lambda *_args: events.append('resolve') or True,
    )
    monkeypatch.setattr(
        ai_routes,
        '_lock_metered_ai_dispatch',
        lambda _user_id: None,
    )
    monkeypatch.setattr(
        ai_routes,
        '_lock_ai_data_access',
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setattr(
        ai_routes,
        '_insights_success_response',
        serialize_success,
    )

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    assert response.status_code == 200
    assert response.json['success'] is True
    assert response.json['from_cache'] is False
    assert events == [
        'provider',
        'settle',
        'serialize',
        'publish',
        'cache-visible',
        'resolve',
    ]


def test_prewrite_publication_failure_refunds_settled_attempt_before_retry(
    app,
    client,
    monkeypatch,
):
    registration = _register(client)
    user_id = registration['user']['id']
    cached_report = {'value': None}
    counters = {
        'charge': 0,
        'provider': 0,
        'settle': 0,
        'publish': 0,
        'refund': 0,
        'resolve': 0,
    }

    class Provider:
        groq_key = 'configured'
        groq_model = 'test-model'

        def probe_personal_cache_state(self, _user_id):
            return PersonalCacheState.AVAILABLE

        def probe_cached_report(self, _user_id, _prompt):
            return True, deepcopy(cached_report['value'])

        def build_prompt(self, _user_id, _assessment_data):
            return InsightsPrompt('system', 'assessment data')

        def generate_report(self, *_args, **_kwargs):
            counters['provider'] += 1
            return {
                **_valid_report(),
                '_metering': {
                    'provider': 'groq',
                    'model': self.groq_model,
                    'input_tokens': 10,
                    'output_tokens': 10,
                },
            }

        def publish_cached_report(self, _user_id, _prompt, report):
            counters['publish'] += 1
            if counters['publish'] == 1:
                return False
            cached_report['value'] = deepcopy(report)
            return True

    monkeypatch.setattr(ai_routes, 'InsightsReportService', Provider)
    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    monkeypatch.setattr(ai_routes, 'is_capability_stopped', lambda *_args: False)
    monkeypatch.setattr(ai_routes, 'token_pricing_configured', lambda: True)
    monkeypatch.setattr(
        ai_routes,
        'collect_assessment_data',
        lambda _user_id: {'phases': [], 'responses': {}},
    )
    monkeypatch.setattr(
        ai_routes,
        'quote',
        lambda *_args, **_kwargs: {
            'actual_cost_eur': 0.40,
            'input_tokens': 100,
            'output_tokens': 100,
        },
    )
    monkeypatch.setattr(ai_routes, 'cost_eur', lambda *_args: 0.10)
    monkeypatch.setattr(
        ai_routes,
        '_lock_metered_ai_dispatch',
        lambda _user_id: None,
    )

    real_charge = ai_routes.credit_service.charge
    real_settle = ai_routes.credit_service.settle_quote
    real_refund = ai_routes.credit_service.refund
    real_resolve = ai_routes.credit_service.resolve_attempt

    def charge(**kwargs):
        counters['charge'] += 1
        return real_charge(**kwargs)

    def settle(*args, **kwargs):
        counters['settle'] += 1
        return real_settle(*args, **kwargs)

    def refund(*args, **kwargs):
        counters['refund'] += 1
        return real_refund(*args, **kwargs)

    def resolve(*args, **kwargs):
        counters['resolve'] += 1
        return real_resolve(*args, **kwargs)

    monkeypatch.setattr(ai_routes.credit_service, 'charge', charge)
    monkeypatch.setattr(ai_routes.credit_service, 'settle_quote', settle)
    monkeypatch.setattr(ai_routes.credit_service, 'refund', refund)
    monkeypatch.setattr(ai_routes.credit_service, 'resolve_attempt', resolve)

    with app.app_context():
        starting_balance = _numeric_balance(user_id)['balance']

    headers = {
        'Authorization': f"Bearer {registration['session_token']}",
    }
    first = client.post('/api/ai/insights-report', headers=headers, json={})

    _assert_truthful_deduplication_failure(first)

    # The compensated attempt is retryable, so an identical request regenerates.
    second = client.post('/api/ai/insights-report', headers=headers, json={})
    third = client.post('/api/ai/insights-report', headers=headers, json={})

    assert second.status_code == 200
    assert second.json['success'] is True
    assert second.json['from_cache'] is False
    assert third.status_code == 200
    assert third.json['success'] is True
    assert third.json['from_cache'] is True
    assert third.json['usage_receipt'] is None
    assert counters == {
        'charge': 2,
        'provider': 2,
        'settle': 2,
        'publish': 2,
        'refund': 1,
        'resolve': 1,
    }

    with app.app_context():
        entries = CreditLedgerEntry.query.order_by(CreditLedgerEntry.id).all()
        entry_statuses = [entry.status for entry in entries]
        charged_credits = entries[1].billed_credits
        ending_balance = _numeric_balance(user_id)['balance']

    assert len(entries) == 2
    assert entry_statuses == ['REFUNDED', 'CHARGED']
    assert ending_balance == starting_balance - charged_credits
    assert second.json['usage_receipt']['status'] == 'CHARGED'


def test_missing_publication_contract_refunds_without_returning_provider_output(
    app,
    client,
    monkeypatch,
):
    registration = _register(client)
    user_id = registration['user']['id']
    counters = {'boundary': 0, 'provider': 0}

    class Provider:
        groq_key = 'configured'
        groq_model = 'test-model'

        def will_hit_cache(self, _user_id, _assessment_data):
            return False

        def build_prompt(self, _user_id, _assessment_data):
            return InsightsPrompt('system', 'assessment data')

        def generate_report(self, *_args, **_kwargs):
            counters['provider'] += 1
            return {
                **_valid_report(),
                '_metering': {
                    'provider': 'groq',
                    'model': self.groq_model,
                    'input_tokens': 10,
                    'output_tokens': 10,
                },
            }

    _patch_metered_insights_dependencies(monkeypatch, Provider)
    _count_generation_boundaries(monkeypatch, counters)
    with app.app_context():
        starting_account = _numeric_balance(user_id)

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    _assert_truthful_deduplication_failure(response)
    assert counters == {'boundary': 1, 'provider': 1}

    with app.app_context():
        entry = CreditLedgerEntry.query.one()
        entry_state = (entry.status, entry.refunded_at)
        ending_account = _numeric_balance(user_id)

    assert entry_state[0] == 'REFUNDED'
    assert entry_state[1] is not None
    assert ending_account['balance'] == starting_account['balance']
    assert ending_account['monthly_spend'] == starting_account['monthly_spend']


@pytest.mark.parametrize('resolution_failure', ['returns_false', 'raises'])
def test_resolution_failure_refunds_settlement_before_cache_expiry_retry(
    app,
    client,
    monkeypatch,
    resolution_failure,
):
    registration = _register(client)
    user_id = registration['user']['id']
    cached_report = {'value': None}
    counters = {
        'charge': 0,
        'provider': 0,
        'settle': 0,
        'publish': 0,
        'refund': 0,
        'resolve': 0,
    }

    class Provider:
        groq_key = 'configured'
        groq_model = 'test-model'

        def probe_personal_cache_state(self, _user_id):
            return PersonalCacheState.AVAILABLE

        def probe_cached_report(self, _user_id, _prompt):
            return True, deepcopy(cached_report['value'])

        def build_prompt(self, _user_id, _assessment_data):
            return InsightsPrompt('system', 'assessment data')

        def generate_report(self, *_args, **_kwargs):
            counters['provider'] += 1
            return {
                **_valid_report(),
                '_metering': {
                    'provider': 'groq',
                    'model': self.groq_model,
                    'input_tokens': 10,
                    'output_tokens': 10,
                },
            }

        def publish_cached_report(self, _user_id, _prompt, report):
            counters['publish'] += 1
            cached_report['value'] = deepcopy(report)
            return True

    monkeypatch.setattr(ai_routes, 'InsightsReportService', Provider)
    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    monkeypatch.setattr(ai_routes, 'is_capability_stopped', lambda *_args: False)
    monkeypatch.setattr(ai_routes, 'token_pricing_configured', lambda: True)
    monkeypatch.setattr(
        ai_routes,
        'collect_assessment_data',
        lambda _user_id: {'phases': [], 'responses': {}},
    )
    monkeypatch.setattr(
        ai_routes,
        'quote',
        lambda *_args, **_kwargs: {
            'actual_cost_eur': 0.40,
            'input_tokens': 100,
            'output_tokens': 100,
        },
    )
    monkeypatch.setattr(ai_routes, 'cost_eur', lambda *_args: 0.10)
    monkeypatch.setattr(
        ai_routes,
        '_lock_metered_ai_dispatch',
        lambda _user_id: None,
    )

    real_charge = ai_routes.credit_service.charge
    real_settle = ai_routes.credit_service.settle_quote
    real_refund = ai_routes.credit_service.refund
    real_resolve = ai_routes.credit_service.resolve_attempt

    def charge(**kwargs):
        counters['charge'] += 1
        return real_charge(**kwargs)

    def settle(*args, **kwargs):
        counters['settle'] += 1
        return real_settle(*args, **kwargs)

    def refund(*args, **kwargs):
        counters['refund'] += 1
        return real_refund(*args, **kwargs)

    def resolve(*args, **kwargs):
        counters['resolve'] += 1
        if counters['resolve'] == 1:
            if resolution_failure == 'raises':
                raise RuntimeError('resolution transport failure')
            return False
        return real_resolve(*args, **kwargs)

    monkeypatch.setattr(ai_routes.credit_service, 'charge', charge)
    monkeypatch.setattr(ai_routes.credit_service, 'settle_quote', settle)
    monkeypatch.setattr(ai_routes.credit_service, 'refund', refund)
    monkeypatch.setattr(ai_routes.credit_service, 'resolve_attempt', resolve)

    with app.app_context():
        starting_balance = _numeric_balance(user_id)['balance']

    headers = {
        'Authorization': f"Bearer {registration['session_token']}",
    }
    first = client.post('/api/ai/insights-report', headers=headers, json={})
    replay = client.post('/api/ai/insights-report', headers=headers, json={})

    _assert_truthful_deduplication_failure(first)
    assert replay.status_code == 200
    assert replay.json['from_cache'] is True

    # Simulate cache TTL expiry; the compensated attempt must no longer fence it.
    cached_report['value'] = None
    after_expiry = client.post('/api/ai/insights-report', headers=headers, json={})

    assert after_expiry.status_code == 200
    assert after_expiry.json['success'] is True
    assert after_expiry.json['from_cache'] is False
    assert counters == {
        'charge': 2,
        'provider': 2,
        'settle': 2,
        'publish': 2,
        'refund': 1,
        'resolve': 2,
    }

    with app.app_context():
        entries = CreditLedgerEntry.query.order_by(CreditLedgerEntry.id).all()
        entry_statuses = [entry.status for entry in entries]
        charged_credits = entries[1].billed_credits
        ending_balance = _numeric_balance(user_id)['balance']

    assert len(entries) == 2
    assert entry_statuses == ['REFUNDED', 'CHARGED']
    assert ending_balance == starting_balance - charged_credits
    assert after_expiry.json['usage_receipt']['status'] == 'CHARGED'


def test_serialization_failure_refunds_settlement_before_identical_retry(
    app,
    client,
    monkeypatch,
):
    registration = _register(client)
    user_id = registration['user']['id']
    cached_report = {'value': None}
    counters = {
        'boundary': 0,
        'charge': 0,
        'provider': 0,
        'settle': 0,
        'serialize': 0,
        'publish': 0,
        'refund': 0,
        'resolve': 0,
    }

    class Provider:
        groq_key = 'configured'
        groq_model = 'test-model'

        def probe_cached_report(self, _user_id, _prompt):
            return True, deepcopy(cached_report['value'])

        def build_prompt(self, _user_id, _assessment_data):
            return InsightsPrompt('system', 'assessment data')

        def generate_report(self, *_args, **_kwargs):
            counters['provider'] += 1
            return {
                **_valid_report(),
                '_metering': {
                    'provider': 'groq',
                    'model': self.groq_model,
                    'input_tokens': 10,
                    'output_tokens': 10,
                },
            }

        def publish_cached_report(self, _user_id, _prompt, report):
            counters['publish'] += 1
            cached_report['value'] = deepcopy(report)
            return True

    _patch_metered_insights_dependencies(monkeypatch, Provider)
    _count_generation_boundaries(monkeypatch, counters)

    real_charge = ai_routes.credit_service.charge
    real_settle = ai_routes.credit_service.settle_quote
    real_refund = ai_routes.credit_service.refund
    real_resolve = ai_routes.credit_service.resolve_attempt
    real_success_response = ai_routes._insights_success_response

    def charge(**kwargs):
        counters['charge'] += 1
        return real_charge(**kwargs)

    def settle(*args, **kwargs):
        counters['settle'] += 1
        return real_settle(*args, **kwargs)

    def refund(*args, **kwargs):
        counters['refund'] += 1
        return real_refund(*args, **kwargs)

    def resolve(*args, **kwargs):
        counters['resolve'] += 1
        return real_resolve(*args, **kwargs)

    def serialize(*args, **kwargs):
        counters['serialize'] += 1
        if counters['serialize'] == 1:
            settled_entry = CreditLedgerEntry.query.one()
            expected_digest = ai_routes._insights_report_digest(args[0])
            assert settled_entry.status == 'CHARGED'
            assert settled_entry.description.startswith(
                f'{AI_INSIGHTS_ATTEMPT_PREFIX}reconcile:'
            )
            assert settled_entry.description.endswith(expected_digest)
            raise TypeError('one-shot response serialization failure')
        return real_success_response(*args, **kwargs)

    monkeypatch.setattr(ai_routes.credit_service, 'charge', charge)
    monkeypatch.setattr(ai_routes.credit_service, 'settle_quote', settle)
    monkeypatch.setattr(ai_routes.credit_service, 'refund', refund)
    monkeypatch.setattr(ai_routes.credit_service, 'resolve_attempt', resolve)
    monkeypatch.setattr(ai_routes, '_insights_success_response', serialize)

    with app.app_context():
        starting_balance = _numeric_balance(user_id)['balance']

    headers = {
        'Authorization': f"Bearer {registration['session_token']}",
    }
    failed = client.post('/api/ai/insights-report', headers=headers, json={})
    recovered = client.post('/api/ai/insights-report', headers=headers, json={})
    replay = client.post('/api/ai/insights-report', headers=headers, json={})

    assert failed.status_code == 500
    assert failed.json['success'] is False
    assert recovered.status_code == 200
    assert recovered.json['from_cache'] is False
    assert replay.status_code == 200
    assert replay.json['from_cache'] is True
    assert counters == {
        'boundary': 2,
        'charge': 2,
        'provider': 2,
        'settle': 2,
        'serialize': 3,
        'publish': 1,
        'refund': 1,
        'resolve': 1,
    }

    with app.app_context():
        entries = CreditLedgerEntry.query.order_by(CreditLedgerEntry.id).all()
        entry_statuses = [entry.status for entry in entries]
        charged_credits = entries[1].billed_credits
        ending_balance = _numeric_balance(user_id)['balance']

    assert len(entries) == 2
    assert entry_statuses == ['REFUNDED', 'CHARGED']
    assert ending_balance == starting_balance - charged_credits


@pytest.mark.parametrize(
    'stale_cache_visible',
    [False, True],
    ids=['cache-absent', 'stale-cache-visible'],
)
@pytest.mark.parametrize('approval_reservation_version', ['historical', 'v2'], indirect=True)
def test_failed_compensation_without_exact_cache_recovers_under_generation_boundary(
    app,
    client,
    monkeypatch,
    stale_cache_visible,
    approval_reservation_version,
):
    registration = _register(client)
    user_id = registration['user']['id']
    stale_report = _valid_report()
    stale_report['venture']['idea_name'] = 'Stale pre-refresh report'
    cached_report = {
        'value': deepcopy(stale_report) if stale_cache_visible else None,
    }
    counters = {
        'boundary': 0,
        'charge': 0,
        'provider': 0,
        'settle': 0,
        'publish': 0,
        'refund': 0,
        'resolve': 0,
    }

    class Provider:
        groq_key = 'configured'
        groq_model = 'test-model'

        def probe_cached_report(self, _user_id, _prompt):
            return True, deepcopy(cached_report['value'])

        def build_prompt(self, _user_id, _assessment_data):
            return InsightsPrompt('system', 'assessment data')

        def generate_report(self, *_args, **_kwargs):
            counters['provider'] += 1
            report = {
                **_valid_report(),
                '_metering': {
                    'provider': 'groq',
                    'model': self.groq_model,
                    'input_tokens': 10,
                    'output_tokens': 10,
                },
            }
            report['venture']['idea_name'] = (
                f'Provider result {counters["provider"]}'
            )
            return report

        def publish_cached_report(self, _user_id, _prompt, report):
            counters['publish'] += 1
            if counters['publish'] == 1:
                return False
            cached_report['value'] = deepcopy(report)
            return True

    _patch_metered_insights_dependencies(monkeypatch, Provider)
    _count_generation_boundaries(monkeypatch, counters)

    real_charge = ai_routes.credit_service.charge
    real_settle = ai_routes.credit_service.settle_quote
    real_refund = ai_routes.credit_service.refund
    real_resolve = ai_routes.credit_service.resolve_attempt

    def charge(**kwargs):
        result = real_charge(**kwargs)
        if result[0]:
            counters['charge'] += 1
        return result

    def settle(*args, **kwargs):
        counters['settle'] += 1
        return real_settle(*args, **kwargs)

    def refund(*args, **kwargs):
        counters['refund'] += 1
        if counters['refund'] <= 2:
            raise RuntimeError('one-shot refund dependency failure')
        return real_refund(*args, **kwargs)

    def resolve(*args, **kwargs):
        counters['resolve'] += 1
        return real_resolve(*args, **kwargs)

    monkeypatch.setattr(ai_routes.credit_service, 'charge', charge)
    monkeypatch.setattr(ai_routes.credit_service, 'settle_quote', settle)
    monkeypatch.setattr(ai_routes.credit_service, 'refund', refund)
    monkeypatch.setattr(ai_routes.credit_service, 'resolve_attempt', resolve)

    with app.app_context():
        starting_balance = _numeric_balance(user_id)['balance']

    headers = {
        'Authorization': f"Bearer {registration['session_token']}",
    }
    failed = client.post(
        '/api/ai/insights-report',
        headers=headers,
        json={'refresh': True},
    )
    after_failure = dict(counters)
    recovered = client.post('/api/ai/insights-report', headers=headers, json={})
    replay = client.post('/api/ai/insights-report', headers=headers, json={})

    assert failed.status_code == 503
    assert failed.json['error_code'] == 'BILLING_RECONCILIATION_REQUIRED'
    assert failed.json['retryable'] is True
    if approval_reservation_version == 'v2':
        _assert_v2_recovery_waits(app, user_id, [recovered, replay],
            after_failure, counters, starting_balance)
        return
    assert recovered.status_code == 200
    assert recovered.json['from_cache'] is False, counters
    assert recovered.json['report']['venture']['idea_name'] == (
        'Provider result 2'
    )
    assert replay.status_code == 200
    assert replay.json['from_cache'] is True
    assert counters == {
        'boundary': 2,
        'charge': 2,
        'provider': 2,
        'settle': 2,
        'publish': 2,
        'refund': 3,
        'resolve': 1,
    }

    with app.app_context():
        entries = CreditLedgerEntry.query.order_by(CreditLedgerEntry.id).all()
        entry_statuses = [entry.status for entry in entries]
        charged_credits = entries[1].billed_credits
        ending_balance = _numeric_balance(user_id)['balance']

    assert len(entries) == 2
    assert entry_statuses == ['REFUNDED', 'CHARGED']
    assert ending_balance == starting_balance - charged_credits


@pytest.mark.parametrize('approval_reservation_version', ['historical', 'v2'], indirect=True)
def test_failed_compensation_with_exact_cache_resolves_without_redispatch(
    app,
    client,
    monkeypatch,
    approval_reservation_version,
):
    registration = _register(client)
    user_id = registration['user']['id']
    cached_report = {'value': None}
    counters = {
        'boundary': 0,
        'charge': 0,
        'provider': 0,
        'settle': 0,
        'publish': 0,
        'refund': 0,
        'resolve': 0,
    }

    class Provider:
        groq_key = 'configured'
        groq_model = 'test-model'

        def probe_cached_report(self, _user_id, _prompt):
            return True, deepcopy(cached_report['value'])

        def build_prompt(self, _user_id, _assessment_data):
            return InsightsPrompt('system', 'assessment data')

        def generate_report(self, *_args, **_kwargs):
            counters['provider'] += 1
            return {
                **_valid_report(),
                '_metering': {
                    'provider': 'groq',
                    'model': self.groq_model,
                    'input_tokens': 10,
                    'output_tokens': 10,
                },
            }

        def publish_cached_report(self, _user_id, _prompt, report):
            counters['publish'] += 1
            cached_report['value'] = deepcopy(report)
            return True

    _patch_metered_insights_dependencies(monkeypatch, Provider)
    _count_generation_boundaries(monkeypatch, counters)

    real_charge = ai_routes.credit_service.charge
    real_settle = ai_routes.credit_service.settle_quote
    real_refund = ai_routes.credit_service.refund
    real_resolve = ai_routes.credit_service.resolve_attempt

    def charge(**kwargs):
        counters['charge'] += 1
        return real_charge(**kwargs)

    def settle(*args, **kwargs):
        counters['settle'] += 1
        return real_settle(*args, **kwargs)

    def refund(*args, **kwargs):
        counters['refund'] += 1
        if counters['refund'] == 1:
            return False
        return real_refund(*args, **kwargs)

    def resolve(*args, **kwargs):
        counters['resolve'] += 1
        if counters['resolve'] == 1:
            return False
        return real_resolve(*args, **kwargs)

    monkeypatch.setattr(ai_routes.credit_service, 'charge', charge)
    monkeypatch.setattr(ai_routes.credit_service, 'settle_quote', settle)
    monkeypatch.setattr(ai_routes.credit_service, 'refund', refund)
    monkeypatch.setattr(ai_routes.credit_service, 'resolve_attempt', resolve)

    with app.app_context():
        starting_account = _numeric_balance(user_id)

    headers = {
        'Authorization': f"Bearer {registration['session_token']}",
    }
    failed = client.post(
        '/api/ai/insights-report',
        headers=headers,
        json={'refresh': True},
    )
    after_failure = dict(counters)
    recovered = client.post(
        '/api/ai/insights-report',
        headers=headers,
        json={'refresh': True},
    )
    replay = client.post('/api/ai/insights-report', headers=headers, json={})

    assert failed.status_code == 503
    assert failed.json['error_code'] == 'BILLING_RECONCILIATION_REQUIRED'
    assert failed.json['retryable'] is True
    if approval_reservation_version == 'v2':
        _assert_v2_recovery_waits(app, user_id, [recovered, replay],
            after_failure, counters, starting_account['balance'])
        return
    assert recovered.status_code == 200
    assert recovered.json['from_cache'] is True
    assert recovered.json['usage_receipt']['status'] == 'CHARGED'
    assert recovered.json['usage_receipt']['description'] == (
        'AI Insights Report token usage'
    )
    assert 'reconciliation_result_digest' not in (
        recovered.json['usage_receipt']
    )
    assert 'reconciliation_publication_lease_expires_at' not in (
        recovered.json['usage_receipt']
    )
    assert AI_INSIGHTS_ATTEMPT_PREFIX not in json.dumps(
        recovered.json['usage_receipt'],
    )
    assert replay.status_code == 200
    assert replay.json['from_cache'] is True
    assert counters == {
        'boundary': 2,
        'charge': 1,
        'provider': 1,
        'settle': 1,
        'publish': 1,
        'refund': 1,
        'resolve': 2,
    }

    with app.app_context():
        entry = CreditLedgerEntry.query.one()
        entry_status = entry.status
        entry_description = entry.description
        billed_credits = entry.billed_credits
        ending_account = _numeric_balance(user_id)

    assert entry_status == 'CHARGED'
    assert entry_description == 'AI Insights Report token usage'
    assert ending_account['balance'] == (
        starting_account['balance'] - billed_credits
    )
    assert ending_account['monthly_spend'] == (
        starting_account['monthly_spend'] + billed_credits
    )


def test_exact_cache_serialization_failure_preserves_recoverable_marker(
    app,
    client,
    monkeypatch,
):
    registration = _register(client)
    user_id = registration['user']['id']
    model = 'test-model'
    prompt = InsightsPrompt('system', 'assessment data')
    cached_report = _valid_cached_report(model)
    counters = {
        'boundary': 0,
        'provider': 0,
        'resolve': 0,
        'serialize': 0,
    }

    class Provider(InsightsReportService):
        generation_lock = None

        def __init__(self):
            self.groq_key = 'configured'
            self.groq_model = model

        def probe_cached_report(self, _user_id, _prompt):
            return True, deepcopy(cached_report)

        def build_prompt(self, _user_id, _assessment_data):
            return prompt

        def generate_report(self, *_args, **_kwargs):
            counters['provider'] += 1
            return pytest.fail('exact cache recovery must not redispatch')

    attempt_key = ai_routes._insights_attempt_key(
        _identity_only_insights_service(model),
        user_id,
        prompt,
    )
    with app.app_context():
        starting_account = _numeric_balance(user_id)
        entry_id = _reserve_insights_attempt(
            user_id,
            attempt_key,
            model,
            settled_report=cached_report,
        )
        marker_description = CreditLedgerEntry.query.filter_by(
            id=entry_id,
        ).one().description

    _patch_metered_insights_dependencies(monkeypatch, Provider)
    _count_generation_boundaries(monkeypatch, counters)
    real_serialize = ai_routes._insights_success_response
    real_resolve = ai_routes.credit_service.resolve_attempt

    def serialize(*args, **kwargs):
        counters['serialize'] += 1
        if counters['serialize'] == 1:
            raise TypeError('serialization failed')
        return real_serialize(*args, **kwargs)

    def resolve(*args, **kwargs):
        counters['resolve'] += 1
        return real_resolve(*args, **kwargs)

    monkeypatch.setattr(ai_routes, '_insights_success_response', serialize)
    monkeypatch.setattr(ai_routes.credit_service, 'resolve_attempt', resolve)
    monkeypatch.setattr(
        ai_routes.credit_service,
        'charge',
        lambda **_kwargs: pytest.fail('exact cache recovery must not charge'),
    )
    headers = {
        'Authorization': f"Bearer {registration['session_token']}",
    }

    failed = client.post('/api/ai/insights-report', headers=headers, json={})
    with app.app_context():
        marker_after_failure = CreditLedgerEntry.query.filter_by(
            id=entry_id,
        ).one()
        marker_state_after_failure = (
            marker_after_failure.status,
            marker_after_failure.description,
        )
    recovered = client.post(
        '/api/ai/insights-report',
        headers=headers,
        json={},
    )

    assert failed.status_code == 500
    assert marker_state_after_failure == ('CHARGED', marker_description)
    assert recovered.status_code == 200
    assert recovered.json['from_cache'] is True
    assert recovered.json['report'] == cached_report
    assert recovered.json['usage_receipt']['status'] == 'CHARGED'
    assert recovered.json['usage_receipt']['description'] == (
        'AI Insights Report token usage'
    )
    assert 'reconciliation_result_digest' not in (
        recovered.json['usage_receipt']
    )
    assert 'reconciliation_publication_lease_expires_at' not in (
        recovered.json['usage_receipt']
    )
    assert AI_INSIGHTS_ATTEMPT_PREFIX not in json.dumps(
        recovered.json['usage_receipt'],
    )
    assert counters == {
        'boundary': 2,
        'provider': 0,
        'resolve': 1,
        'serialize': 2,
    }

    with app.app_context():
        entries = CreditLedgerEntry.query.all()
        entry = CreditLedgerEntry.query.filter_by(id=entry_id).one()
        entry_status = entry.status
        entry_description = entry.description
        billed_credits = entry.billed_credits
        ending_account = _numeric_balance(user_id)

    assert len(entries) == 1
    assert entry_status == 'CHARGED'
    assert entry_description == 'AI Insights Report token usage'
    assert ending_account['balance'] == (
        starting_account['balance'] - billed_credits
    )
    assert ending_account['monthly_spend'] == (
        starting_account['monthly_spend'] + billed_credits
    )


@pytest.mark.parametrize('attempt_state', ['settled', 'raw'])
@pytest.mark.parametrize(
    'identity_change',
    ['prompt', 'model', 'context'],
)
def test_changed_exact_identity_reconciles_all_prior_attempts_before_dispatch(
    app,
    client,
    monkeypatch,
    identity_change,
    attempt_state,
):
    registration = _register(client)
    user_id = registration['user']['id']
    old_context = InsightsContextMetadata(
        source_version='source-v1',
        evidence_count=1,
        blockers_remain=False,
        cannot_override=(),
    )
    new_context = old_context
    old_prompt = InsightsPrompt('system', 'assessment-v1', old_context)
    new_prompt = old_prompt
    old_model = 'model-v1'
    new_model = old_model
    if identity_change == 'prompt':
        new_prompt = InsightsPrompt('system', 'assessment-v2', old_context)
    elif identity_change == 'model':
        new_model = 'model-v2'
    else:
        new_context = InsightsContextMetadata(
            source_version='source-v2',
            evidence_count=2,
            blockers_remain=True,
            cannot_override=('verified milestone',),
        )
        new_prompt = InsightsPrompt('system', 'assessment-v1', new_context)

    old_attempt_key = ai_routes._insights_attempt_key(
        _identity_only_insights_service(old_model),
        user_id,
        old_prompt,
    )
    new_attempt_key = ai_routes._insights_attempt_key(
        _identity_only_insights_service(new_model),
        user_id,
        new_prompt,
    )
    assert new_attempt_key != old_attempt_key

    cached_report = {'value': None}
    counters = {'boundary': 0, 'provider': 0}

    class Provider(InsightsReportService):
        generation_lock = None

        def __init__(self):
            self.groq_key = 'configured'
            self.groq_model = new_model

        def probe_cached_report(self, _user_id, _prompt):
            return True, deepcopy(cached_report['value'])

        def build_prompt(self, _user_id, _assessment_data):
            return new_prompt

        def generate_report(self, *_args, **_kwargs):
            counters['provider'] += 1
            return {
                **_valid_report(),
                '_metering': {
                    'provider': 'groq',
                    'model': self.groq_model,
                    'input_tokens': 10,
                    'output_tokens': 10,
                },
            }

        def publish_cached_report(self, _user_id, _prompt, report):
            cached_report['value'] = deepcopy(report)
            return True

    with app.app_context():
        starting_account = _numeric_balance(user_id)
        old_entry_id = _reserve_insights_attempt(
            user_id,
            old_attempt_key,
            old_model,
            settled_report=(
                _valid_report() if attempt_state == 'settled' else None
            ),
        )
        old_entry = CreditLedgerEntry.query.filter_by(id=old_entry_id).one()
        old_billed_credits = old_entry.billed_credits

    _patch_metered_insights_dependencies(monkeypatch, Provider)
    _count_generation_boundaries(monkeypatch, counters)

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    with app.app_context():
        entries = CreditLedgerEntry.query.order_by(CreditLedgerEntry.id).all()
        ending_account = _numeric_balance(user_id)
        entry_records = [
            {
                'status': entry.status,
                'description': entry.description,
                'billed_credits': entry.billed_credits,
                'refunded': entry.refunded_at is not None,
            }
            for entry in entries
        ]

    assert counters['boundary'] == (1 if attempt_state == 'settled' else 0)
    if attempt_state == 'settled':
        assert response.status_code == 200
        assert response.json['from_cache'] is False
        assert counters['provider'] == 1
        assert len(entry_records) == 2
        assert [entry['status'] for entry in entry_records] == [
            'REFUNDED',
            'CHARGED',
        ]
        assert entry_records[0]['refunded'] is True
        assert entry_records[1]['description'] == (
            'AI Insights Report token usage'
        )
        assert ending_account['balance'] == (
            starting_account['balance']
            - entry_records[1]['billed_credits']
        )
        assert ending_account['monthly_spend'] == (
            starting_account['monthly_spend']
            + entry_records[1]['billed_credits']
        )
    else:
        assert response.status_code == 503
        assert response.json['error_code'] == (
            'BILLING_RECONCILIATION_REQUIRED'
        )
        assert response.json['retryable'] is False
        assert response.json['reconciliation_required'] is True
        assert counters['provider'] == 0
        assert len(entry_records) == 1
        assert entry_records[0]['status'] == 'CHARGED'
        assert entry_records[0]['description'] == old_attempt_key
        assert entry_records[0]['refunded'] is False
        assert ending_account['balance'] == (
            starting_account['balance'] - old_billed_credits
        )
        assert ending_account['monthly_spend'] == (
            starting_account['monthly_spend'] + old_billed_credits
        )


@pytest.mark.parametrize('cache_timing', ['initial', 'after-boundary'])
def test_cached_identity_refunds_non_current_settled_attempt_before_success(
    app,
    client,
    monkeypatch,
    cache_timing,
):
    registration = _register(client)
    user_id = registration['user']['id']
    model = 'test-model'
    old_prompt = InsightsPrompt('system', 'assessment-A')
    cached_prompt = InsightsPrompt('system', 'assessment-B')
    old_attempt_key = ai_routes._insights_attempt_key(
        _identity_only_insights_service(model),
        user_id,
        old_prompt,
    )
    cached_attempt_key = ai_routes._insights_attempt_key(
        _identity_only_insights_service(model),
        user_id,
        cached_prompt,
    )
    assert cached_attempt_key != old_attempt_key
    cached_report = _valid_cached_report(model)
    counters = {
        'boundary': 0,
        'cache_probe': 0,
        'provider': 0,
        'reconcile': 0,
    }

    class Provider(InsightsReportService):
        generation_lock = None

        def __init__(self):
            self.groq_key = 'configured'
            self.groq_model = model

        def probe_cached_report(self, _user_id, _prompt):
            counters['cache_probe'] += 1
            if cache_timing == 'after-boundary' and counters['cache_probe'] == 1:
                return True, None
            return True, deepcopy(cached_report)

        def build_prompt(self, _user_id, _assessment_data):
            return cached_prompt

        def generate_report(self, *_args, **_kwargs):
            counters['provider'] += 1
            return pytest.fail('a validated cache hit must not dispatch')

    with app.app_context():
        starting_account = _numeric_balance(user_id)
        old_entry_id = _reserve_insights_attempt(
            user_id,
            old_attempt_key,
            model,
            settled_report=_valid_report(),
        )

    _patch_metered_insights_dependencies(monkeypatch, Provider)
    _count_generation_boundaries(monkeypatch, counters)
    real_reconcile = ai_routes.credit_service.reconcile_attempts_before_reuse

    def reconcile(*args, **kwargs):
        counters['reconcile'] += 1
        if cache_timing == 'after-boundary' and counters['reconcile'] == 1:
            # Model a settled marker committed after the initial account-lock
            # snapshot while this request waits for its generation boundary.
            return None
        return real_reconcile(*args, **kwargs)

    monkeypatch.setattr(
        ai_routes.credit_service,
        'reconcile_attempts_before_reuse',
        reconcile,
    )
    monkeypatch.setattr(
        ai_routes.credit_service,
        'charge',
        lambda **_kwargs: pytest.fail('cache reuse must not create a ledger row'),
    )

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    assert response.status_code == 200
    assert response.json['from_cache'] is True
    assert response.json['report'] == cached_report
    waited_for_boundary = int(cache_timing == 'after-boundary')
    assert counters == {
        'boundary': waited_for_boundary,
        'cache_probe': 1 + waited_for_boundary,
        'provider': 0,
        'reconcile': 1 + waited_for_boundary,
    }

    with app.app_context():
        entries = CreditLedgerEntry.query.all()
        ending_account = _numeric_balance(user_id)
        old_entry = CreditLedgerEntry.query.filter_by(id=old_entry_id).one()

    assert len(entries) == 1
    assert old_entry.status == 'REFUNDED'
    assert old_entry.refunded_at is not None
    assert ending_account['balance'] == starting_account['balance']
    assert ending_account['monthly_spend'] == starting_account['monthly_spend']


def test_tombstoned_owner_after_cache_snapshot_never_receives_report(
    app,
    client,
    monkeypatch,
):
    registration = _register(client)
    user_id = registration['user']['id']
    prompt = InsightsPrompt('system', 'assessment data')
    cached_report = _valid_cached_report('test-model')
    counters = {'cache_probe': 0, 'provider': 0}

    class Provider(InsightsReportService):
        generation_lock = None

        def __init__(self):
            self.groq_key = 'configured'
            self.groq_model = 'test-model'

        def build_prompt(self, _user_id, _assessment_data):
            return prompt

        def probe_cached_report(self, _user_id, _prompt):
            counters['cache_probe'] += 1
            owner = ai_routes.User.query.filter_by(id=user_id).one()
            owner.password_hash = 'DELETED'
            ai_routes.db.session.commit()
            return True, deepcopy(cached_report)

        def generate_report(self, *_args, **_kwargs):
            counters['provider'] += 1
            return pytest.fail('a tombstoned owner must not receive a report')

    _patch_metered_insights_dependencies(monkeypatch, Provider)
    monkeypatch.setattr(
        ai_routes.credit_service,
        'charge',
        lambda **_kwargs: pytest.fail('a tombstoned owner must not be charged'),
    )

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    assert response.status_code == 503
    assert response.json['success'] is False
    assert response.json['error_code'] == 'AI_DEDUPLICATION_UNAVAILABLE'
    assert response.json['credits_charged'] is False
    assert 'report' not in response.json
    assert counters == {'cache_probe': 1, 'provider': 0}
    with app.app_context():
        owner = ai_routes.User.query.filter_by(id=user_id).one()
        assert owner.password_hash == 'DELETED'
        assert CreditLedgerEntry.query.count() == 0


def test_account_deletion_after_settlement_resolution_blocks_founder_disclosure(
    app,
    client,
    monkeypatch,
    _insights_redis,
):
    registration = _register(client)
    user_id = registration['user']['id']
    prompt = InsightsPrompt('system', 'assessment data')
    provider_report = _valid_cached_report('test-model')
    deletion_receipt = {}

    class Provider(InsightsReportService):
        generation_lock = None

        def __init__(self):
            self.groq_key = 'configured'
            self.groq_model = 'test-model'
            self._redis = None

        def build_prompt(self, _user_id, _assessment_data):
            return prompt

        def generate_report(self, *_args, **_kwargs):
            return {
                **deepcopy(provider_report),
                '_metering': {
                    'provider': 'groq',
                    'model': self.groq_model,
                    'input_tokens': 10,
                    'output_tokens': 10,
                },
            }

        def probe_personal_cache_state(self, _user_id):
            # Even the explicitly supported no-Redis mode must not disclose a
            # report after the SQL owner tombstone has committed.
            return PersonalCacheState.AVAILABLE

    _patch_metered_insights_dependencies(monkeypatch, Provider)
    real_resolve_attempt = ai_routes.credit_service.resolve_attempt

    def resolve_then_delete(*args, **kwargs):
        resolved = real_resolve_attempt(*args, **kwargs)
        assert resolved is True
        receipt = DataPrivacyService().delete_account(user_id, str(uuid4()))
        deletion_receipt.update(receipt)
        assert receipt['is_complete'] is True
        return True

    monkeypatch.setattr(
        ai_routes.credit_service,
        'resolve_attempt',
        resolve_then_delete,
    )

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    _assert_insights_privacy_unavailable(response)
    assert deletion_receipt['is_complete'] is True
    with app.app_context():
        owner = ai_routes.User.query.filter_by(id=user_id).one()
        assert owner.password_hash == 'DELETED'
        assert CreditLedgerEntry.query.filter_by(user_id=user_id).count() == 0
    assert _insights_redis.get(f'insights:erasure:{user_id}') == '1'
    assert not any(
        key.startswith(f'insights:report:{user_id}:')
        for key in _insights_redis._values
    )


def test_erasure_after_settlement_before_cache_publication_is_not_billing_alarm(
    app,
    client,
    monkeypatch,
):
    registration = _register(client)
    user_id = registration['user']['id']
    prompt = InsightsPrompt('system', 'assessment data')
    provider_report = _valid_cached_report('test-model')
    deletion_receipt = {}

    class Provider(InsightsReportService):
        generation_lock = None

        def __init__(self):
            self.groq_key = 'configured'
            self.groq_model = 'test-model'

        def build_prompt(self, _user_id, _assessment_data):
            return prompt

        def generate_report(self, *_args, **_kwargs):
            return {
                **deepcopy(provider_report),
                '_metering': {
                    'provider': 'groq',
                    'model': self.groq_model,
                    'input_tokens': 10,
                    'output_tokens': 10,
                },
            }

        def publish_cached_report(self, _user_id, _prompt, _report):
            receipt = DataPrivacyService().delete_account(user_id, str(uuid4()))
            deletion_receipt.update(receipt)
            assert receipt['is_complete'] is True
            return False

    _patch_metered_insights_dependencies(monkeypatch, Provider)

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    _assert_insights_privacy_unavailable(response)
    assert response.json['error_code'] != 'BILLING_RECONCILIATION_REQUIRED'
    assert deletion_receipt['is_complete'] is True
    with app.app_context():
        owner = ai_routes.User.query.filter_by(id=user_id).one()
        assert owner.password_hash == 'DELETED'
        assert CreditLedgerEntry.query.filter_by(user_id=user_id).count() == 0


def test_erasure_winning_during_settled_refund_is_confirmed_without_false_billing_alarm(
    app,
    client,
    monkeypatch,
):
    registration = _register(client)
    user_id = registration['user']['id']
    report = _valid_report()
    attempt_key = ai_routes._insights_attempt_key(
        _identity_only_insights_service('test-model'),
        user_id,
        InsightsPrompt('system', 'assessment data'),
    )

    with app.app_context():
        entry_id = _reserve_insights_attempt(
            user_id,
            attempt_key,
            'test-model',
            settled_report=report,
        )
        result_digest = ai_routes._insights_report_digest(report)
        assert ai_routes.credit_service.resolve_attempt(
            entry_id,
            user_id,
            attempt_key,
            'AI Insights Report token usage',
            result_digest,
        ) is True

        def erase_while_refund_waits(_entry_id, _user_id):
            deletion = DataPrivacyService().delete_account(
                user_id,
                str(uuid4()),
            )
            assert deletion['is_complete'] is True
            return False

        monkeypatch.setattr(
            ai_routes,
            '_refund_after_dispatch_failure',
            erase_while_refund_waits,
        )

        assert ai_routes._compensate_settled_attempt(
            entry_id,
            user_id,
        ) is ai_routes._SettledCompensationOutcome.ERASED
        owner = ai_routes.User.query.filter_by(id=user_id).one()
        assert owner.password_hash == 'DELETED'
        assert CreditLedgerEntry.query.filter_by(id=entry_id).count() == 0


def test_late_erasure_fence_blocks_cached_report_disclosure(
    app,
    client,
    monkeypatch,
    _insights_redis,
):
    registration = _register(client)
    user_id = registration['user']['id']
    prompt = InsightsPrompt('system', 'assessment data')
    cached_report = _valid_cached_report('test-model')
    counters = {'final_probe': 0, 'provider': 0}

    class Provider(InsightsReportService):
        generation_lock = None

        def __init__(self):
            self.groq_key = 'configured'
            self.groq_model = 'test-model'

        def build_prompt(self, _user_id, _assessment_data):
            return prompt

        def probe_cached_report(self, _user_id, _prompt):
            return True, deepcopy(cached_report)

        def probe_personal_cache_state(self, requested_user_id):
            counters['final_probe'] += 1
            _insights_redis.set(
                f'insights:erasure:{requested_user_id}',
                '1',
            )
            return super().probe_personal_cache_state(requested_user_id)

        def generate_report(self, *_args, **_kwargs):
            counters['provider'] += 1
            return pytest.fail('a cache hit must not contact the provider')

    _patch_metered_insights_dependencies(monkeypatch, Provider)
    monkeypatch.setattr(
        ai_routes.credit_service,
        'charge',
        lambda **_kwargs: pytest.fail('a cache hit must not reserve credit'),
    )

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    _assert_insights_privacy_unavailable(response)
    assert counters == {'final_probe': 1, 'provider': 0}
    with app.app_context():
        assert CreditLedgerEntry.query.filter_by(user_id=user_id).count() == 0


def test_final_configured_redis_outage_hides_fresh_report_and_refunds_charge(
    app,
    client,
    monkeypatch,
):
    registration = _register(client)
    user_id = registration['user']['id']
    prompt = InsightsPrompt('system', 'assessment data')
    provider_report = _valid_cached_report('test-model')
    monkeypatch.setenv(
        'REDIS_URL',
        'redis://configured-but-unavailable.example.test/0',
    )

    class FailedRedis:
        def eval(self, *_args, **_kwargs):
            raise ConnectionError('final Redis probe unavailable')

    class Provider(InsightsReportService):
        generation_lock = None

        def __init__(self):
            self.groq_key = 'configured'
            self.groq_model = 'test-model'

        def build_prompt(self, _user_id, _assessment_data):
            return prompt

        def generate_report(self, *_args, **_kwargs):
            return {
                **deepcopy(provider_report),
                '_metering': {
                    'provider': 'groq',
                    'model': self.groq_model,
                    'input_tokens': 10,
                    'output_tokens': 10,
                },
            }

        def probe_personal_cache_state(self, requested_user_id):
            self._get_redis = lambda: FailedRedis()
            return super().probe_personal_cache_state(requested_user_id)

    _patch_metered_insights_dependencies(monkeypatch, Provider)
    with app.app_context():
        starting_account = _numeric_balance(user_id)

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    _assert_insights_privacy_unavailable(response)
    with app.app_context():
        entry = CreditLedgerEntry.query.filter_by(user_id=user_id).one()
        ending_account = _numeric_balance(user_id)
        assert entry.status == 'REFUNDED'
        assert entry.refunded_at is not None
        assert ending_account['balance'] == starting_account['balance']
        assert ending_account['monthly_spend'] == starting_account['monthly_spend']


def test_missing_final_privacy_probe_fails_closed(app, client):
    registration = _register(client)
    user_id = registration['user']['id']

    with app.app_context():
        assert ai_routes._final_insights_privacy_boundary_available(
            object(),
            user_id,
        ) is False


def test_final_privacy_boundary_uses_advisory_owner_cache_order(
    app,
    client,
    monkeypatch,
):
    registration = _register(client)
    user_id = registration['user']['id']
    events = []
    monkeypatch.setattr(
        ai_routes,
        'lock_user_erasure_fences',
        lambda user_ids: events.append(('advisory', tuple(user_ids))),
    )
    monkeypatch.setattr(
        ai_routes,
        'lock_user_rows_for_update',
        lambda user_ids: (
            events.append(('owner', tuple(user_ids)))
            or [SimpleNamespace(id=user_id, password_hash='hashed')]
        ),
    )
    service = SimpleNamespace(
        probe_personal_cache_state=lambda requested_user_id: (
            events.append(('cache', requested_user_id))
            or PersonalCacheState.AVAILABLE
        ),
    )

    with app.app_context():
        assert ai_routes._final_insights_privacy_boundary_available(
            service,
            user_id,
        ) is True

    assert events == [
        ('advisory', (user_id,)),
        ('owner', (user_id,)),
        ('cache', user_id),
    ]


def test_metered_dispatch_takes_erasure_fence_before_consent_owner_lock(
    app,
    client,
    monkeypatch,
):
    registration = _register(client)
    user_id = registration['user']['id']
    events = []
    monkeypatch.setattr(
        ai_routes,
        'lock_user_erasure_fences',
        lambda user_ids: events.append(('advisory', tuple(user_ids))),
    )
    monkeypatch.setattr(
        ai_routes,
        'get_user_consent_status',
        lambda requested_user_id, *, for_update: (
            events.append(('consent-owner', requested_user_id, for_update))
            or {
                ai_routes.CATEGORY_AI_PROCESSING: True,
                ai_routes.CATEGORY_SENSITIVE: True,
            }
        ),
    )

    with app.app_context():
        assert ai_routes._lock_metered_ai_dispatch(user_id) is None

    assert events == [
        ('advisory', (user_id,)),
        ('consent-owner', user_id, True),
    ]


def test_sensitive_context_endpoint_requires_consent_before_building(
    client,
    monkeypatch,
):
    registration = _register(client)
    revoked = client.post(
        '/api/v1/consent/revoke',
        headers={'Authorization': f"Bearer {registration['session_token']}"},
        json={'categories': ['SENSITIVE_DATA']},
    )
    assert revoked.status_code == 200

    def unexpected_context_read(_user_id):
        pytest.fail('founder context must not be read without consent')

    monkeypatch.setattr(
        ai_context_builder,
        'build_venture_context',
        unexpected_context_read,
    )
    response = client.get(
        '/api/ai/context',
        headers={'Authorization': f"Bearer {registration['session_token']}"},
    )

    assert response.status_code == 403
    assert response.json['consent_required'] == ['SENSITIVE_DATA']


def test_sensitive_context_read_uses_locked_consent_owner(
    app,
    client,
    monkeypatch,
):
    registration = _register(client)
    user_id = registration['user']['id']
    events = []
    monkeypatch.setattr(
        ai_routes,
        'lock_user_erasure_fences',
        lambda user_ids: events.append(('advisory', tuple(user_ids))),
    )
    monkeypatch.setattr(
        ai_routes,
        'get_user_consent_status',
        lambda requested_user_id, *, for_update: (
            events.append(('consent-owner', requested_user_id, for_update))
            or {ai_routes.CATEGORY_SENSITIVE: True}
        ),
    )
    monkeypatch.setattr(
        ai_context_builder,
        'build_venture_context',
        lambda requested_user_id: (
            events.append(('context-read', requested_user_id))
            or {'venture_state': {}, 'evidence': {}, 'governance': {}}
        ),
    )
    monkeypatch.setattr(
        ai_context_builder,
        'format_context_for_prompt',
        lambda _context: 'founder context',
    )

    response = client.get(
        '/api/ai/context',
        headers={'Authorization': f"Bearer {registration['session_token']}"},
    )

    assert response.status_code == 200
    assert events == [
        ('advisory', (user_id,)),
        ('consent-owner', user_id, True),
        ('context-read', user_id),
    ]


def test_sensitive_insights_gate_runs_before_assessment_data_read(
    client,
    monkeypatch,
):
    registration = _register(client)
    revoked = client.post(
        '/api/v1/consent/revoke',
        headers={'Authorization': f"Bearer {registration['session_token']}"},
        json={'categories': ['SENSITIVE_DATA']},
    )
    assert revoked.status_code == 200
    monkeypatch.setattr(
        ai_routes,
        'collect_assessment_data',
        lambda _user_id: pytest.fail('assessment data must not be read'),
    )

    response = client.post(
        '/api/ai/insights-report',
        headers={'Authorization': f"Bearer {registration['session_token']}"},
        json={},
    )

    assert response.status_code == 403
    assert response.json['consent_required'] == ['SENSITIVE_DATA']


def test_metered_dispatch_rechecks_sensitive_consent_under_owner_lock(
    app,
    client,
    monkeypatch,
):
    registration = _register(client)
    user_id = registration['user']['id']
    monkeypatch.setattr(ai_routes, 'lock_user_erasure_fences', lambda _ids: None)
    monkeypatch.setattr(
        ai_routes,
        'get_user_consent_status',
        lambda *_args, **_kwargs: {ai_routes.CATEGORY_AI_PROCESSING: True},
    )

    with app.app_context():
        assert ai_routes._lock_metered_ai_dispatch(user_id) == (
            'SENSITIVE_DATA_CONSENT_REQUIRED'
        )


def test_exact_reconciliation_erasure_before_resolution_is_not_billing_alarm(
    app,
    client,
    monkeypatch,
):
    registration = _register(client)
    user_id = registration['user']['id']
    prompt = InsightsPrompt('system', 'assessment data')
    cached_report = _valid_cached_report('test-model')
    provider_calls = []
    charge_calls = []

    class Provider:
        groq_key = 'configured'
        groq_model = 'test-model'

        def build_prompt(self, _user_id, _assessment_data):
            return prompt

        def probe_cached_report(self, _user_id, _prompt):
            return True, deepcopy(cached_report)

        def probe_personal_cache_state(self, _user_id):
            return PersonalCacheState.AVAILABLE

        def generate_report(self, *_args, **_kwargs):
            provider_calls.append(True)
            return pytest.fail('exact reconciliation must not redispatch')

    attempt_key = ai_routes._insights_attempt_key(
        Provider(),
        user_id,
        prompt,
    )
    with app.app_context():
        _reserve_insights_attempt(
            user_id,
            attempt_key,
            'test-model',
            settled_report=cached_report,
        )

    _patch_metered_insights_dependencies(monkeypatch, Provider)
    real_resolve_attempt = ai_routes.credit_service.resolve_attempt

    def erase_then_resolve(*args, **kwargs):
        receipt = DataPrivacyService().delete_account(user_id, str(uuid4()))
        assert receipt['is_complete'] is True
        return real_resolve_attempt(*args, **kwargs)

    monkeypatch.setattr(
        ai_routes.credit_service,
        'resolve_attempt',
        erase_then_resolve,
    )
    monkeypatch.setattr(
        ai_routes.credit_service,
        'charge',
        lambda **kwargs: charge_calls.append(kwargs) or pytest.fail(
            'erased exact reconciliation must not create a second charge'
        ),
    )

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    _assert_insights_privacy_unavailable(response)
    assert response.json['error_code'] != 'BILLING_RECONCILIATION_REQUIRED'
    assert provider_calls == []
    assert charge_calls == []
    with app.app_context():
        owner = ai_routes.User.query.filter_by(id=user_id).one()
        assert owner.password_hash == 'DELETED'
        assert CreditLedgerEntry.query.filter_by(user_id=user_id).count() == 0


def test_exact_reconciliation_final_fence_hides_cache_and_refunds_charge(
    app,
    client,
    monkeypatch,
):
    registration = _register(client)
    user_id = registration['user']['id']
    prompt = InsightsPrompt('system', 'assessment data')
    cached_report = _valid_cached_report('test-model')
    provider_calls = []

    class Provider:
        groq_key = 'configured'
        groq_model = 'test-model'

        def build_prompt(self, _user_id, _assessment_data):
            return prompt

        def probe_cached_report(self, _user_id, _prompt):
            return True, deepcopy(cached_report)

        def probe_personal_cache_state(self, _user_id):
            return PersonalCacheState.FENCED

        def generate_report(self, *_args, **_kwargs):
            provider_calls.append(True)
            return pytest.fail('exact reconciliation must not redispatch')

    attempt_key = ai_routes._insights_attempt_key(
        _identity_only_insights_service('test-model'),
        user_id,
        prompt,
    )
    with app.app_context():
        starting_account = _numeric_balance(user_id)
        entry_id = _reserve_insights_attempt(
            user_id,
            attempt_key,
            'test-model',
            settled_report=cached_report,
        )

    _patch_metered_insights_dependencies(monkeypatch, Provider)
    monkeypatch.setattr(
        ai_routes.credit_service,
        'charge',
        lambda **_kwargs: pytest.fail(
            'exact reconciliation must not create a second charge'
        ),
    )

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    _assert_insights_privacy_unavailable(response)
    assert provider_calls == []
    with app.app_context():
        entry = CreditLedgerEntry.query.filter_by(id=entry_id).one()
        ending_account = _numeric_balance(user_id)
        assert entry.status == 'REFUNDED'
        assert entry.refunded_at is not None
        assert ending_account['balance'] == starting_account['balance']
        assert ending_account['monthly_spend'] == starting_account['monthly_spend']


def test_cache_appearing_after_reservation_is_refunded_then_hidden_by_final_fence(
    app,
    client,
    monkeypatch,
):
    registration = _register(client)
    user_id = registration['user']['id']
    prompt = InsightsPrompt('system', 'assessment data')
    cached_report = _valid_cached_report('test-model')
    cache_probes = []
    provider_calls = []

    class Provider:
        groq_key = 'configured'
        groq_model = 'test-model'

        def build_prompt(self, _user_id, _assessment_data):
            return prompt

        def probe_cached_report(self, _user_id, _prompt):
            cache_probes.append(True)
            return (
                True,
                deepcopy(cached_report) if len(cache_probes) == 3 else None,
            )

        def probe_personal_cache_state(self, _user_id):
            return PersonalCacheState.FENCED

        def generate_report(self, *_args, **_kwargs):
            provider_calls.append(True)
            return pytest.fail('the late cache must prevent provider dispatch')

    _patch_metered_insights_dependencies(monkeypatch, Provider)
    with app.app_context():
        starting_account = _numeric_balance(user_id)

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    _assert_insights_privacy_unavailable(response)
    assert cache_probes == [True, True, True]
    assert provider_calls == []
    with app.app_context():
        entry = CreditLedgerEntry.query.filter_by(user_id=user_id).one()
        ending_account = _numeric_balance(user_id)
        assert entry.status == 'REFUNDED'
        assert entry.refunded_at is not None
        assert ending_account['balance'] == starting_account['balance']
        assert ending_account['monthly_spend'] == starting_account['monthly_spend']


@pytest.mark.parametrize('release_mode', ['publication', 'expiry'])
def test_cached_identity_waits_for_live_non_current_settlement(
    app,
    client,
    monkeypatch,
    release_mode,
):
    registration = _register(client)
    user_id = registration['user']['id']
    model = 'test-model'
    old_prompt = InsightsPrompt('system', 'assessment-A')
    cached_prompt = InsightsPrompt('system', 'assessment-B')
    old_attempt_key = ai_routes._insights_attempt_key(
        _identity_only_insights_service(model),
        user_id,
        old_prompt,
    )
    cached_report = _valid_cached_report(model)
    settled_result_digest = ai_routes._insights_report_digest(cached_report)
    lease_expires_at = int(time.time()) + int(
        ai_routes.INSIGHTS_REPORT_GENERATION_LOCK_TTL
    )
    counters = {'boundary': 0, 'provider': 0}

    class Provider(InsightsReportService):
        generation_lock = None

        def __init__(self):
            self.groq_key = 'configured'
            self.groq_model = model

        def probe_cached_report(self, _user_id, _prompt):
            return True, deepcopy(cached_report)

        def build_prompt(self, _user_id, _assessment_data):
            return cached_prompt

        def generate_report(self, *_args, **_kwargs):
            counters['provider'] += 1
            return pytest.fail('live settlement must block cache reuse')

    with app.app_context():
        starting_account = _numeric_balance(user_id)
        entry_id = _reserve_insights_attempt(
            user_id,
            old_attempt_key,
            model,
        )
        receipt = ai_routes.credit_service.settle_quote(
            entry_id,
            user_id,
            0.10,
            10,
            10,
            'groq',
            model,
            reconciliation_attempt_key=old_attempt_key,
            reconciliation_result_digest=settled_result_digest,
            reconciliation_publication_lease_expires_at=lease_expires_at,
        )
        assert receipt is not None
        billed_credits = Fraction(str(receipt['billed_credits']))
        account_while_live = _numeric_balance(user_id)

    _patch_metered_insights_dependencies(monkeypatch, Provider)
    _count_generation_boundaries(monkeypatch, counters)
    monkeypatch.setattr(
        ai_routes.credit_service,
        'charge',
        lambda **_kwargs: pytest.fail('cache reuse must not create a charge'),
    )
    headers = {
        'Authorization': f"Bearer {registration['session_token']}",
    }

    blocked = client.post('/api/ai/insights-report', headers=headers, json={})

    assert blocked.status_code == 503
    assert blocked.json['error_code'] == 'AI_DEDUPLICATION_UNAVAILABLE'
    assert blocked.json['retryable'] is True
    with app.app_context():
        live_entry = CreditLedgerEntry.query.filter_by(id=entry_id).one()
        assert live_entry.status == 'CHARGED'
        assert live_entry.refunded_at is None
        assert _numeric_balance(user_id) == account_while_live

        if release_mode == 'publication':
            assert ai_routes.credit_service.resolve_attempt(
                entry_id,
                user_id,
                old_attempt_key,
                'AI Insights Report token usage',
                settled_result_digest,
            ) is True
        else:
            live_entry.description = (
                f"{live_entry.description.rsplit(':', 1)[0]}:"
                f"{int(time.time()) - 1}"
            )
            ai_routes.db.session.commit()

    released = client.post('/api/ai/insights-report', headers=headers, json={})
    replay = client.post('/api/ai/insights-report', headers=headers, json={})

    assert released.status_code == 200
    assert released.json['from_cache'] is True
    assert replay.status_code == 200
    assert replay.json['from_cache'] is True
    assert counters == {'boundary': 0, 'provider': 0}

    with app.app_context():
        entries = CreditLedgerEntry.query.all()
        entry = CreditLedgerEntry.query.filter_by(id=entry_id).one()
        entry_status = entry.status
        entry_refunded = entry.refunded_at is not None
        ending_account = _numeric_balance(user_id)

    assert len(entries) == 1
    if release_mode == 'publication':
        assert entry_status == 'CHARGED'
        assert entry_refunded is False
        assert ending_account['balance'] == (
            starting_account['balance'] - billed_credits
        )
        assert ending_account['monthly_spend'] == (
            starting_account['monthly_spend'] + billed_credits
        )
    else:
        assert entry_status == 'REFUNDED'
        assert entry_refunded is True
        assert ending_account['balance'] == starting_account['balance']
        assert ending_account['monthly_spend'] == (
            starting_account['monthly_spend']
        )


@pytest.mark.parametrize('release_mode', ['publication', 'expiry'])
def test_exact_identity_waits_for_live_settlement_before_cache_recovery(
    app,
    client,
    monkeypatch,
    release_mode,
):
    registration = _register(client)
    user_id = registration['user']['id']
    model = 'test-model'
    prompt = InsightsPrompt('system', 'assessment data')
    cached_report = _valid_cached_report(model)
    attempt_key = ai_routes._insights_attempt_key(
        _identity_only_insights_service(model),
        user_id,
        prompt,
    )
    settled_result_digest = ai_routes._insights_report_digest(cached_report)
    lease_expires_at = int(time.time()) + int(
        ai_routes.INSIGHTS_REPORT_GENERATION_LOCK_TTL
    )
    counters = {'boundary': 0, 'provider': 0}

    class Provider(InsightsReportService):
        generation_lock = None

        def __init__(self):
            self.groq_key = 'configured'
            self.groq_model = model

        def probe_cached_report(self, _user_id, _prompt):
            return True, deepcopy(cached_report)

        def build_prompt(self, _user_id, _assessment_data):
            return prompt

        def generate_report(self, *_args, **_kwargs):
            counters['provider'] += 1
            return pytest.fail('exact cache recovery must not redispatch')

    with app.app_context():
        starting_account = _numeric_balance(user_id)
        entry_id = _reserve_insights_attempt(
            user_id,
            attempt_key,
            model,
        )
        receipt = ai_routes.credit_service.settle_quote(
            entry_id,
            user_id,
            0.10,
            10,
            10,
            'groq',
            model,
            reconciliation_attempt_key=attempt_key,
            reconciliation_result_digest=settled_result_digest,
            reconciliation_publication_lease_expires_at=lease_expires_at,
        )
        assert receipt is not None
        billed_credits = Fraction(str(receipt['billed_credits']))
        account_while_live = _numeric_balance(user_id)

    _patch_metered_insights_dependencies(monkeypatch, Provider)
    _count_generation_boundaries(monkeypatch, counters)
    monkeypatch.setattr(
        ai_routes.credit_service,
        'charge',
        lambda **_kwargs: pytest.fail('exact cache recovery must not charge'),
    )
    headers = {
        'Authorization': f"Bearer {registration['session_token']}",
    }

    blocked = client.post('/api/ai/insights-report', headers=headers, json={})

    assert blocked.status_code == 503
    assert blocked.json['error_code'] == 'AI_DEDUPLICATION_UNAVAILABLE'
    assert blocked.json['retryable'] is True
    assert counters == {'boundary': 0, 'provider': 0}
    with app.app_context():
        live_entry = CreditLedgerEntry.query.filter_by(id=entry_id).one()
        assert live_entry.status == 'CHARGED'
        assert live_entry.refunded_at is None
        assert _numeric_balance(user_id) == account_while_live

        if release_mode == 'publication':
            assert ai_routes.credit_service.resolve_attempt(
                entry_id,
                user_id,
                attempt_key,
                'AI Insights Report token usage',
                settled_result_digest,
            ) is True
        else:
            live_entry.description = (
                f"{live_entry.description.rsplit(':', 1)[0]}:"
                f"{int(time.time()) - 1}"
            )
            ai_routes.db.session.commit()

    released = client.post('/api/ai/insights-report', headers=headers, json={})
    replay = client.post('/api/ai/insights-report', headers=headers, json={})

    assert released.status_code == 200
    assert released.json['from_cache'] is True
    assert replay.status_code == 200
    assert replay.json['from_cache'] is True
    assert counters == {
        'boundary': int(release_mode == 'expiry'),
        'provider': 0,
    }
    if release_mode == 'expiry':
        assert released.json['usage_receipt']['status'] == 'CHARGED'
        assert released.json['usage_receipt']['description'] == (
            'AI Insights Report token usage'
        )
        assert AI_INSIGHTS_ATTEMPT_PREFIX not in json.dumps(
            released.json['usage_receipt'],
        )

    with app.app_context():
        entries = CreditLedgerEntry.query.all()
        entry = CreditLedgerEntry.query.filter_by(id=entry_id).one()
        entry_state = (
            entry.status,
            entry.refunded_at,
            entry.description,
        )
        ending_account = _numeric_balance(user_id)

    assert len(entries) == 1
    assert entry_state == (
        'CHARGED',
        None,
        'AI Insights Report token usage',
    )
    assert ending_account['balance'] == (
        starting_account['balance'] - billed_credits
    )
    assert ending_account['monthly_spend'] == (
        starting_account['monthly_spend'] + billed_credits
    )


def test_publication_lease_renewal_before_expiry_extends_then_refunds_once(
    app,
    client,
    monkeypatch,
):
    registration = _register(client)
    user_id = registration['user']['id']
    model = 'test-model'
    old_attempt_key = f'{AI_INSIGHTS_ATTEMPT_PREFIX}{"a" * 64}'
    new_attempt_key = f'{AI_INSIGHTS_ATTEMPT_PREFIX}{"b" * 64}'
    settled_report = _valid_cached_report(model)
    result_digest = ai_routes._insights_report_digest(settled_report)
    clock = {'now': 1_700_000_000}
    monkeypatch.setattr(
        ai_routes.credit_service,
        'time',
        SimpleNamespace(time=lambda: clock['now']),
    )

    with app.app_context():
        starting_account = _numeric_balance(user_id)
        entry_id = _reserve_insights_attempt(
            user_id,
            old_attempt_key,
            model,
        )
        receipt = ai_routes.credit_service.settle_quote(
            entry_id,
            user_id,
            0.10,
            10,
            10,
            'groq',
            model,
            reconciliation_attempt_key=old_attempt_key,
            reconciliation_result_digest=result_digest,
            reconciliation_publication_lease_expires_at=clock['now'] + 2,
        )
        assert receipt is not None
        billed_credits = Fraction(str(receipt['billed_credits']))

        original_expiry = clock['now'] + 2
        clock['now'] += 1
        assert ai_routes.credit_service.renew_attempt_publication_lease(
            entry_id,
            user_id,
            old_attempt_key,
            result_digest,
            3,
        ) is True
        renewed_expiry = clock['now'] + 3
        clock['now'] = original_expiry + 1

        blocked = ai_routes.credit_service.reconcile_attempts_before_reuse(
            user_id,
            'ai_insights_report',
            new_attempt_key,
        )
        assert blocked is not None
        assert blocked['error'] == 'ACTION_IN_PROGRESS'
        assert blocked['pending_entry_id'] == entry_id
        entry_while_renewed = CreditLedgerEntry.query.filter_by(
            id=entry_id,
        ).one()
        assert entry_while_renewed.status == 'CHARGED'
        account_while_renewed = _numeric_balance(user_id)

        clock['now'] = renewed_expiry + 1
        assert ai_routes.credit_service.renew_attempt_publication_lease(
            entry_id,
            user_id,
            old_attempt_key,
            result_digest,
            3,
        ) is False
        assert ai_routes.credit_service.reconcile_attempts_before_reuse(
            user_id,
            'ai_insights_report',
            new_attempt_key,
        ) is None
        assert ai_routes.credit_service.reconcile_attempts_before_reuse(
            user_id,
            'ai_insights_report',
            new_attempt_key,
        ) is None
        assert ai_routes.credit_service.refund(entry_id, user_id) is False

        entry = CreditLedgerEntry.query.filter_by(id=entry_id).one()
        entry_state = (entry.status, entry.refunded_at)
        ending_account = _numeric_balance(user_id)

    assert account_while_renewed['balance'] == (
        starting_account['balance'] - billed_credits
    )
    assert account_while_renewed['monthly_spend'] == (
        starting_account['monthly_spend'] + billed_credits
    )
    assert entry_state[0] == 'REFUNDED'
    assert entry_state[1] is not None
    assert ending_account['balance'] == starting_account['balance']
    assert ending_account['monthly_spend'] == starting_account['monthly_spend']


def test_publication_lease_heartbeat_uses_an_isolated_app_session(
    app,
    monkeypatch,
):
    renewed = threading.Event()
    observations = []

    with app.app_context():
        main_thread_id = threading.get_ident()
        main_session = ai_routes.db.session()

        def renew(*_args, **_kwargs):
            observations.append({
                'thread_id': threading.get_ident(),
                'session_is_main': ai_routes.db.session() is main_session,
            })
            renewed.set()
            return True

        monkeypatch.setattr(
            ai_routes.credit_service,
            'renew_attempt_publication_lease',
            renew,
        )
        heartbeat = ai_routes._InsightsPublicationLeaseHeartbeat(
            1,
            1,
            f'{AI_INSIGHTS_ATTEMPT_PREFIX}{"a" * 64}',
            'b' * 64,
            2,
        )
        heartbeat._renewal_interval = 0.01
        heartbeat.start()
        assert renewed.wait(timeout=1)
        assert heartbeat.stop() is True

    assert observations
    assert all(
        observation['thread_id'] != main_thread_id
        and observation['session_is_main'] is False
        for observation in observations
    )


def test_publication_lease_loss_forces_settled_charge_compensation(
    app,
    client,
    monkeypatch,
):
    registration = _register(client)
    user_id = registration['user']['id']
    counters = {
        'boundary': 0,
        'provider': 0,
        'publish': 0,
        'heartbeat_start': 0,
        'heartbeat_stop': 0,
        'resolve': 0,
    }

    class Provider:
        groq_key = 'configured'
        groq_model = 'test-model'

        def probe_cached_report(self, _user_id, _prompt):
            return True, None

        def build_prompt(self, _user_id, _assessment_data):
            return InsightsPrompt('system', 'assessment data')

        def generate_report(self, *_args, **_kwargs):
            counters['provider'] += 1
            return {
                **_valid_report(),
                '_metering': {
                    'provider': 'groq',
                    'model': self.groq_model,
                    'input_tokens': 10,
                    'output_tokens': 10,
                },
            }

        def publish_cached_report(self, _user_id, _prompt, _report):
            counters['publish'] += 1
            return True

    class LostPublicationLease:
        def __init__(self, *_args, **_kwargs):
            pass

        def start(self):
            counters['heartbeat_start'] += 1
            return self

        def stop(self):
            counters['heartbeat_stop'] += 1
            return False

    _patch_metered_insights_dependencies(monkeypatch, Provider)
    _count_generation_boundaries(monkeypatch, counters)
    monkeypatch.setattr(
        ai_routes,
        '_InsightsPublicationLeaseHeartbeat',
        LostPublicationLease,
    )
    monkeypatch.setattr(
        ai_routes.credit_service,
        'resolve_attempt',
        lambda *_args, **_kwargs: (
            counters.__setitem__('resolve', counters['resolve'] + 1)
            or pytest.fail('lost publication lease must not retain the charge')
        ),
    )
    with app.app_context():
        starting_account = _numeric_balance(user_id)

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={'refresh': True},
    )

    _assert_truthful_deduplication_failure(response)
    assert counters == {
        'boundary': 1,
        'provider': 1,
        'publish': 1,
        'heartbeat_start': 1,
        'heartbeat_stop': 1,
        'resolve': 0,
    }

    with app.app_context():
        entry = CreditLedgerEntry.query.one()
        entry_state = (entry.status, entry.refunded_at)
        ending_account = _numeric_balance(user_id)
        history = ai_routes.credit_service.get_history(user_id)

    assert entry_state[0] == 'REFUNDED'
    assert entry_state[1] is not None
    assert ending_account['balance'] == starting_account['balance']
    assert ending_account['monthly_spend'] == starting_account['monthly_spend']
    assert history[0]['description'] == 'AI Insights Report token usage'
    assert AI_INSIGHTS_ATTEMPT_PREFIX not in json.dumps(history)


def test_operator_stop_flip_immediately_before_dispatch_refunds_reservation(
    app,
    client,
    monkeypatch,
):
    registration = _register(client)
    user_id = registration['user']['id']
    prompt = InsightsPrompt('system', 'assessment data')
    stop_state = {'active': False}
    counters = {'boundary': 0, 'cache_probe': 0, 'provider': 0}

    class Provider(InsightsReportService):
        generation_lock = None

        def __init__(self):
            self.groq_key = 'configured'
            self.groq_model = 'test-model'

        def build_prompt(self, _user_id, _assessment_data):
            return prompt

        def probe_cached_report(self, _user_id, _prompt):
            counters['cache_probe'] += 1
            if counters['cache_probe'] == 3:
                stop_state['active'] = True
            return True, None

        def generate_report(self, *_args, **_kwargs):
            counters['provider'] += 1
            return pytest.fail('operator stop must block provider dispatch')

    _patch_metered_insights_dependencies(monkeypatch, Provider)
    _count_generation_boundaries(monkeypatch, counters)
    monkeypatch.setattr(
        ai_routes,
        'is_capability_stopped',
        lambda _capability: stop_state['active'],
    )
    with app.app_context():
        starting_account = _numeric_balance(user_id)

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={'refresh': True},
    )

    assert response.status_code == 503
    assert response.json['error_code'] == 'PROVIDER_UNAVAILABLE'
    assert response.json['retryable'] is True
    assert response.json['credits_charged'] is False
    assert counters == {'boundary': 1, 'cache_probe': 3, 'provider': 0}

    with app.app_context():
        entries = CreditLedgerEntry.query.all()
        entry_state = [
            (entry.status, entry.refunded_at)
            for entry in entries
        ]
        ending_account = _numeric_balance(user_id)

    assert len(entries) == 1
    assert entry_state[0][0] == 'REFUNDED'
    assert entry_state[0][1] is not None
    assert ending_account['balance'] == starting_account['balance']
    assert ending_account['monthly_spend'] == starting_account['monthly_spend']


@pytest.mark.parametrize('provider_state', ['missing-key', 'operator-stop'])
def test_provider_disabled_success_refunds_non_current_settled_attempt(
    app,
    client,
    monkeypatch,
    provider_state,
):
    registration = _register(client)
    user_id = registration['user']['id']
    model = 'test-model'
    old_prompt = InsightsPrompt('system', 'assessment-A')
    old_attempt_key = ai_routes._insights_attempt_key(
        _identity_only_insights_service(model),
        user_id,
        old_prompt,
    )
    local_report = _valid_cached_report(model)
    counters = {'boundary': 0, 'cache_only': 0}

    class Provider:
        groq_key = None if provider_state == 'missing-key' else 'configured'
        groq_model = model

        def will_hit_cache(self, _user_id, _assessment_data):
            return False

        def generate_report(
            self,
            _user_id,
            _assessment_data,
            prompt=None,
            *,
            allow_provider_dispatch=True,
        ):
            assert prompt is None
            assert allow_provider_dispatch is False
            counters['cache_only'] += 1
            return deepcopy(local_report)

    current_attempt_key = ai_routes._insights_attempt_key(
        Provider(),
        user_id,
        None,
    )
    assert current_attempt_key != old_attempt_key

    with app.app_context():
        starting_account = _numeric_balance(user_id)
        old_entry_id = _reserve_insights_attempt(
            user_id,
            old_attempt_key,
            model,
            settled_report=_valid_report(),
        )

    _patch_metered_insights_dependencies(monkeypatch, Provider)
    monkeypatch.setattr(
        ai_routes,
        'is_capability_stopped',
        lambda _capability: provider_state == 'operator-stop',
    )
    _count_generation_boundaries(monkeypatch, counters)
    monkeypatch.setattr(
        ai_routes.credit_service,
        'charge',
        lambda **_kwargs: pytest.fail(
            'provider-disabled reuse must not create a ledger row'
        ),
    )

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    assert response.status_code == 200
    assert response.json['from_cache'] is False
    assert response.json['report'] == local_report
    assert counters == {'boundary': 0, 'cache_only': 1}

    with app.app_context():
        entries = CreditLedgerEntry.query.all()
        ending_account = _numeric_balance(user_id)
        old_entry = CreditLedgerEntry.query.filter_by(id=old_entry_id).one()

    assert len(entries) == 1
    assert old_entry.status == 'REFUNDED'
    assert old_entry.refunded_at is not None
    assert ending_account['balance'] == starting_account['balance']
    assert ending_account['monthly_spend'] == starting_account['monthly_spend']


@pytest.mark.parametrize('marker_identity', ['exact', 'non-current'])
def test_malformed_redis_cache_with_settled_marker_is_refunded_truthfully(
    app,
    client,
    monkeypatch,
    _insights_redis,
    marker_identity,
):
    registration = _register(client)
    user_id = registration['user']['id']
    model = 'test-model'
    current_prompt = InsightsPrompt('system', 'assessment-B')
    marker_prompt = (
        current_prompt
        if marker_identity == 'exact'
        else InsightsPrompt('system', 'assessment-A')
    )
    current_attempt_key = ai_routes._insights_attempt_key(
        _identity_only_insights_service(model),
        user_id,
        current_prompt,
    )
    marker_attempt_key = ai_routes._insights_attempt_key(
        _identity_only_insights_service(model),
        user_id,
        marker_prompt,
    )
    counters = {'boundary': 0, 'cache_only': 0, 'provider': 0}

    class Provider(InsightsReportService):
        generation_lock = None

        def __init__(self):
            self.groq_key = ''
            self.groq_model = model
            self._redis = None

        def build_prompt(self, _user_id, _assessment_data):
            return current_prompt

        def generate_report(self, *_args, **kwargs):
            if kwargs.get('allow_provider_dispatch'):
                counters['provider'] += 1
                return pytest.fail('provider-disabled recovery must not dispatch')
            counters['cache_only'] += 1
            return self._fallback_report()

    cache_key = Provider()._cache_key(user_id, current_prompt)
    _insights_redis.set(cache_key, '{invalid-json')

    with app.app_context():
        starting_account = _numeric_balance(user_id)
        entry_id = _reserve_insights_attempt(
            user_id,
            marker_attempt_key,
            model,
            settled_report=_valid_report(),
        )
        entry_before = CreditLedgerEntry.query.filter_by(id=entry_id).one()
        billed_credits = entry_before.billed_credits

    _patch_metered_insights_dependencies(monkeypatch, Provider)
    _count_generation_boundaries(monkeypatch, counters)
    monkeypatch.setattr(
        ai_routes.credit_service,
        'charge',
        lambda **_kwargs: pytest.fail(
            'malformed-cache recovery must not add a charge'
        ),
    )

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    assert response.status_code == 503
    assert response.json['error_code'] == 'PROVIDER_UNAVAILABLE'
    assert response.json['retryable'] is True
    assert response.json['credits_charged'] is False
    assert counters == {
        'boundary': int(marker_identity == 'exact'),
        'cache_only': int(marker_identity == 'non-current'),
        'provider': 0,
    }

    with app.app_context():
        entries = CreditLedgerEntry.query.all()
        entry = CreditLedgerEntry.query.filter_by(id=entry_id).one()
        entry_state = (entry.status, entry.refunded_at)
        ending_account = _numeric_balance(user_id)

    if marker_identity == 'exact':
        assert marker_attempt_key == current_attempt_key
    else:
        assert marker_attempt_key != current_attempt_key
    assert len(entries) == 1
    assert billed_credits > 0
    assert entry_state[0] == 'REFUNDED'
    assert entry_state[1] is not None
    assert ending_account['balance'] == starting_account['balance']
    assert ending_account['monthly_spend'] == starting_account['monthly_spend']


def test_stale_raw_reservation_requires_manual_reconciliation(
    app,
    client,
    monkeypatch,
):
    registration = _register(client)
    user_id = registration['user']['id']
    model = 'test-model'
    prompt = InsightsPrompt('system', 'assessment data')
    attempt_key = ai_routes._insights_attempt_key(
        _identity_only_insights_service(model),
        user_id,
        prompt,
    )
    cached_report = _valid_cached_report(model)
    counters = {'boundary': 0, 'provider': 0}

    class Provider(InsightsReportService):
        generation_lock = None

        def __init__(self):
            self.groq_key = 'configured'
            self.groq_model = model

        def build_prompt(self, _user_id, _assessment_data):
            return prompt

        def probe_cached_report(self, _user_id, _prompt):
            return True, deepcopy(cached_report)

        def generate_report(self, *_args, **_kwargs):
            counters['provider'] += 1
            return pytest.fail('a stale raw reservation must not dispatch')

    with app.app_context():
        starting_account = _numeric_balance(user_id)
        entry_id = _reserve_insights_attempt(
            user_id,
            attempt_key,
            model,
        )
        entry = CreditLedgerEntry.query.filter_by(id=entry_id).one()
        billed_credits = entry.billed_credits
        entry.created_at = datetime.utcnow() - timedelta(seconds=181)
        ai_routes.db.session.commit()

    _patch_metered_insights_dependencies(monkeypatch, Provider)
    _count_generation_boundaries(monkeypatch, counters)
    monkeypatch.setattr(
        ai_routes.credit_service,
        'charge',
        lambda **_kwargs: pytest.fail(
            'a stale raw reservation must not create another charge'
        ),
    )

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    assert response.status_code == 503
    assert response.json['error_code'] == 'BILLING_RECONCILIATION_REQUIRED'
    assert response.json['retryable'] is False
    assert response.json['reconciliation_required'] is True
    assert 'report' not in response.json
    assert counters == {'boundary': 0, 'provider': 0}

    with app.app_context():
        entries = CreditLedgerEntry.query.all()
        entry = CreditLedgerEntry.query.filter_by(id=entry_id).one()
        entry_state = (entry.status, entry.description, entry.refunded_at)
        ending_account = _numeric_balance(user_id)

    assert len(entries) == 1
    assert entry_state == ('CHARGED', attempt_key, None)
    assert ending_account['balance'] == (
        starting_account['balance'] - billed_credits
    )
    assert ending_account['monthly_spend'] == (
        starting_account['monthly_spend'] + billed_credits
    )


@pytest.mark.parametrize('prior_state', ['raw', 'malformed'])
def test_cached_identity_blocks_ambiguous_non_current_attempt(
    app,
    client,
    monkeypatch,
    prior_state,
):
    registration = _register(client)
    user_id = registration['user']['id']
    model = 'test-model'
    old_prompt = InsightsPrompt('system', 'assessment-A')
    cached_prompt = InsightsPrompt('system', 'assessment-B')
    old_attempt_key = ai_routes._insights_attempt_key(
        _identity_only_insights_service(model),
        user_id,
        old_prompt,
    )
    cached_attempt_key = ai_routes._insights_attempt_key(
        _identity_only_insights_service(model),
        user_id,
        cached_prompt,
    )
    assert cached_attempt_key != old_attempt_key
    cached_report = _valid_cached_report(model)
    counters = {'boundary': 0, 'provider': 0}

    class Provider(InsightsReportService):
        generation_lock = None

        def __init__(self):
            self.groq_key = 'configured'
            self.groq_model = model

        def probe_cached_report(self, _user_id, _prompt):
            return True, deepcopy(cached_report)

        def build_prompt(self, _user_id, _assessment_data):
            return cached_prompt

        def generate_report(self, *_args, **_kwargs):
            counters['provider'] += 1
            return pytest.fail('ambiguous billing must block cache reuse')

    with app.app_context():
        old_entry_id = _reserve_insights_attempt(
            user_id,
            old_attempt_key,
            model,
            settled_report=(
                _valid_report() if prior_state == 'malformed' else None
            ),
        )
        old_entry = CreditLedgerEntry.query.filter_by(id=old_entry_id).one()
        if prior_state == 'malformed':
            old_entry.description = old_entry.description[:-1]
            ai_routes.db.session.commit()
        description_before = old_entry.description
        billed_credits_before = old_entry.billed_credits
        account_before = _numeric_balance(user_id)

    _patch_metered_insights_dependencies(monkeypatch, Provider)
    _count_generation_boundaries(monkeypatch, counters)
    monkeypatch.setattr(
        ai_routes.credit_service,
        'charge',
        lambda **_kwargs: pytest.fail('blocked cache reuse must not add a charge'),
    )

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    assert response.status_code == 503
    assert response.json['error_code'] == 'BILLING_RECONCILIATION_REQUIRED'
    assert response.json['retryable'] is False
    assert response.json['reconciliation_required'] is True
    assert counters == {'boundary': 0, 'provider': 0}

    with app.app_context():
        entries = CreditLedgerEntry.query.all()
        ending_account = _numeric_balance(user_id)
        old_entry = CreditLedgerEntry.query.filter_by(id=old_entry_id).one()

    assert len(entries) == 1
    assert old_entry.status == 'CHARGED'
    assert old_entry.description == description_before
    assert old_entry.billed_credits == billed_credits_before
    assert old_entry.refunded_at is None
    assert ending_account['balance'] == account_before['balance']
    assert ending_account['monthly_spend'] == account_before['monthly_spend']


@pytest.mark.parametrize(
    ('failing_lookup_call', 'expected_boundary_count'),
    [(1, 0), (2, 1)],
    ids=['pre-boundary', 'locked-boundary'],
)
def test_reconciliation_lookup_failure_never_serves_stale_cache_or_dispatches(
    app,
    client,
    monkeypatch,
    failing_lookup_call,
    expected_boundary_count,
):
    registration = _register(client)
    user_id = registration['user']['id']
    prompt = InsightsPrompt(
        'system',
        'assessment data',
        InsightsContextMetadata(
            source_version='source-v1',
            evidence_count=1,
            blockers_remain=False,
            cannot_override=(),
        ),
    )
    model = 'test-model'
    stale_report = _valid_report()
    stale_report['venture']['idea_name'] = 'Stale cached report'
    settled_report = _valid_report()
    settled_report['venture']['idea_name'] = 'Settled uncached report'
    cached_report = {'value': stale_report}
    counters = {
        'boundary': 0,
        'cache_probe': 0,
        'lookup': 0,
        'provider': 0,
    }

    class Provider(InsightsReportService):
        generation_lock = None

        def __init__(self):
            self.groq_key = 'configured'
            self.groq_model = model

        def probe_cached_report(self, _user_id, _prompt):
            counters['cache_probe'] += 1
            return True, deepcopy(cached_report['value'])

        def build_prompt(self, _user_id, _assessment_data):
            return prompt

        def generate_report(self, *_args, **_kwargs):
            counters['provider'] += 1
            return pytest.fail('lookup failure must block provider dispatch')

    attempt_key = ai_routes._insights_attempt_key(
        _identity_only_insights_service(model),
        user_id,
        prompt,
    )
    with app.app_context():
        marker_entry_id = _reserve_insights_attempt(
            user_id,
            attempt_key,
            model,
            settled_report=settled_report,
        )
        account_before = _numeric_balance(user_id)
        marker_before = CreditLedgerEntry.query.filter_by(
            id=marker_entry_id,
        ).one()
        marker_description = marker_before.description

    _patch_metered_insights_dependencies(monkeypatch, Provider)
    _count_generation_boundaries(monkeypatch, counters)
    real_lookup = ai_routes.credit_service.get_reconciliation_attempt

    def lookup(*args, **kwargs):
        counters['lookup'] += 1
        if counters['lookup'] == failing_lookup_call:
            raise RuntimeError('reconciliation lookup unavailable')
        return real_lookup(*args, **kwargs)

    monkeypatch.setattr(
        ai_routes.credit_service,
        'get_reconciliation_attempt',
        lookup,
    )

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    assert response.status_code == 503
    assert response.json == {
        'success': False,
        'error': 'AI request deduplication is temporarily unavailable.',
        'error_code': 'AI_DEDUPLICATION_UNAVAILABLE',
        'retryable': True,
        'credits_charged': False,
    }
    assert counters == {
        'boundary': expected_boundary_count,
        'cache_probe': 1 + expected_boundary_count,
        'lookup': failing_lookup_call,
        'provider': 0,
    }

    with app.app_context():
        entries = CreditLedgerEntry.query.all()
        account_after = _numeric_balance(user_id)
        marker_after = CreditLedgerEntry.query.filter_by(
            id=marker_entry_id,
        ).one()

    assert len(entries) == 1
    assert marker_after.status == 'CHARGED'
    assert marker_after.description == marker_description
    assert marker_after.refunded_at is None
    assert account_after['balance'] == account_before['balance']
    assert account_after['monthly_spend'] == account_before['monthly_spend']


def test_cache_read_failure_blocks_charge_and_provider_dispatch(
    client,
    monkeypatch,
):
    registration = _register(client)
    service = InsightsReportService()
    service.groq_key = 'configured'
    side_effects = []

    class FailedRedis:
        def eval(self, *_args, **_kwargs):
            raise ConnectionError('redis unavailable')

    monkeypatch.setattr(service, '_get_redis', lambda: FailedRedis())
    monkeypatch.setattr(
        service,
        'build_prompt',
        lambda *_args: InsightsPrompt('system', 'assessment data'),
    )
    monkeypatch.setattr(
        service,
        '_call_groq',
        lambda _prompt: side_effects.append('provider') or _valid_report(),
    )
    monkeypatch.setattr(
        ai_routes,
        'InsightsReportService',
        lambda: service,
    )
    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    monkeypatch.setattr(ai_routes, 'is_capability_stopped', lambda *_args: False)
    monkeypatch.setattr(
        ai_routes,
        'collect_assessment_data',
        lambda _user_id: {'phases': [], 'responses': {}},
    )
    monkeypatch.setattr(
        ai_routes.credit_service,
        'charge',
        lambda **_kwargs: side_effects.append('charge') or pytest.fail(
            'Redis failure must block the reservation'
        ),
    )

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    assert response.status_code == 503
    assert response.json['error_code'] == 'AI_DEDUPLICATION_UNAVAILABLE'
    assert response.json['credits_charged'] is False
    assert side_effects == []


def test_generation_lock_lease_is_renewed_while_boundary_is_held():
    extended = threading.Event()
    released = []

    class Lock:
        def acquire(self, blocking=True):
            assert blocking is True
            return True

        def extend(self, _ttl, *, replace_ttl=False):
            assert replace_ttl is True
            extended.set()
            return True

        def release(self):
            released.append(True)

    class Service:
        GENERATION_LOCK_TTL = 0.15

        def generation_lock(self, _user_id, _prompt):
            return Lock()

    with ai_routes._insights_generation_boundary(
        Service(),
        7,
        InsightsPrompt('system', 'user'),
    ) as renew_ownership:
        assert callable(renew_ownership)
        assert extended.wait(timeout=1)
        assert renew_ownership() is True

    assert released == [True]


def test_generation_lock_lease_loss_refunds_before_provider_dispatch(
    client,
    monkeypatch,
):
    registration = _register(client)
    events = []

    class LostLock:
        def acquire(self, blocking=True):
            assert blocking is True
            events.append('lock')
            return True

        def extend(self, _ttl, *, replace_ttl=False):
            assert replace_ttl is True
            events.append('renew-failed')
            raise RuntimeError('lock lease lost')

        def release(self):
            events.append('release')

    service = InsightsReportService()
    service.groq_key = 'configured'
    service.groq_model = 'test-model'
    monkeypatch.setattr(
        service,
        'build_prompt',
        lambda *_args: InsightsPrompt('system', 'assessment data'),
    )
    monkeypatch.setattr(
        service,
        'probe_cached_report',
        lambda *_args: (True, None),
    )
    monkeypatch.setattr(
        service,
        'generation_lock',
        lambda *_args: LostLock(),
    )
    monkeypatch.setattr(
        service,
        '_call_groq',
        lambda _prompt: events.append('provider') or pytest.fail(
            'a lost generation lease must block provider dispatch'
        ),
    )
    monkeypatch.setattr(ai_routes, 'InsightsReportService', lambda: service)
    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    monkeypatch.setattr(ai_routes, 'is_capability_stopped', lambda *_args: False)
    monkeypatch.setattr(ai_routes, 'token_pricing_configured', lambda: True)
    monkeypatch.setattr(
        ai_routes,
        'collect_assessment_data',
        lambda _user_id: {'phases': [], 'responses': {}},
    )
    monkeypatch.setattr(
        ai_routes,
        'quote',
        lambda *_args, **_kwargs: {
            'actual_cost_eur': 0.40,
            'input_tokens': 100,
            'output_tokens': 100,
        },
    )
    monkeypatch.setattr(
        ai_routes.credit_service,
        'charge',
        lambda **_kwargs: events.append('charge') or (
            True,
            {'entry': {'id': 42}},
        ),
    )
    monkeypatch.setattr(
        ai_routes.credit_service,
        'refund',
        lambda *_args: events.append('refund') or True,
    )
    monkeypatch.setattr(
        ai_routes,
        '_lock_metered_ai_dispatch',
        lambda _user_id: None,
    )

    response = client.post(
        '/api/ai/insights-report',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={},
    )

    assert response.status_code == 503
    assert response.json['error_code'] == 'AI_DEDUPLICATION_UNAVAILABLE'
    assert response.json['credits_charged'] is False
    assert events == [
        'lock',
        'charge',
        'renew-failed',
        'refund',
        'release',
    ]


def test_credit_attempt_fence_blocks_duplicate_until_refund_or_resolution(
    app,
    client,
):
    registration = _register(client)
    user_id = registration['user']['id']
    attempt_key = 'ai-insights-attempt:v1:' + ('a' * 64)
    charge_kwargs = {
        'user_id': user_id,
        'action_type': 'ai_insights_report',
        'category': 'AI_REASONING',
        'actual_cost_eur': 0.10,
        'description': 'AI Insights Report token usage',
        'input_tokens': 10,
        'output_tokens': 10,
        'provider': 'groq',
        'model': 'test-model',
        'attempt_key': attempt_key,
    }

    with app.app_context():
        allowed, first = ai_routes.credit_service.charge(**charge_kwargs)
        assert allowed is True
        first_id = first['entry']['id']

        allowed, duplicate = ai_routes.credit_service.charge(**charge_kwargs)
        assert allowed is False
        assert duplicate['error'] == 'ACTION_IN_PROGRESS'
        assert CreditLedgerEntry.query.count() == 1

        assert ai_routes.credit_service.refund(first_id, user_id) is True
        allowed, retry = ai_routes.credit_service.charge(**charge_kwargs)
        assert allowed is True
        retry_id = retry['entry']['id']
        assert ai_routes.credit_service.settle_quote(
            retry_id,
            user_id,
            0.10,
            10,
            10,
            'groq',
            'test-model',
        ) is not None
        assert ai_routes.credit_service.resolve_attempt(
            retry_id,
            user_id,
            attempt_key,
            'AI Insights Report token usage',
        ) is True

        allowed, after_publication = ai_routes.credit_service.charge(
            **charge_kwargs
        )
        assert allowed is True
        assert after_publication['entry']['id'] != retry_id


@pytest.mark.parametrize("app", ["threaded"], indirect=True)
def test_lease_loss_during_provider_call_cannot_dispatch_or_settle_twice(
    app,
    monkeypatch,
):
    service = InsightsReportService()
    service.groq_key = 'configured'
    service.groq_model = 'test-model'
    service.GENERATION_LOCK_TTL = 0.15
    prompt = InsightsPrompt('system', 'assessment data')
    assessment_data = {'phases': [], 'responses': {}}
    provider_entered = threading.Event()
    release_provider = threading.Event()
    lease_lost = threading.Event()
    state_guard = threading.Condition()
    lease_state = {'owner': None, 'created': 0}
    counter_guard = threading.Lock()
    attempts = {}
    counters = {'provider': 0, 'charge': 0, 'settle': 0, 'resolve': 0}

    class ExpiringLock:
        def __init__(self, ordinal):
            self.ordinal = ordinal

        def acquire(self, blocking=True):
            assert blocking is True
            with state_guard:
                assert state_guard.wait_for(
                    lambda: lease_state['owner'] is None,
                    timeout=5,
                )
                lease_state['owner'] = self
                return True

        def extend(self, _ttl, *, replace_ttl=False):
            assert replace_ttl is True
            with state_guard:
                if lease_state['owner'] is not self:
                    raise RuntimeError('lock lease lost')
                if self.ordinal == 1 and provider_entered.is_set():
                    lease_state['owner'] = None
                    state_guard.notify_all()
                    lease_lost.set()
                    return False
                return True

        def release(self):
            with state_guard:
                if lease_state['owner'] is self:
                    lease_state['owner'] = None
                    state_guard.notify_all()

    def generation_lock(_user_id, _prompt):
        with state_guard:
            lease_state['created'] += 1
            return ExpiringLock(lease_state['created'])

    def call_provider(_prompt):
        with counter_guard:
            counters['provider'] += 1
        provider_entered.set()
        assert release_provider.wait(timeout=5)
        return {
            **_valid_report(),
            '_metering': {
                'provider': 'groq',
                'model': service.groq_model,
                'input_tokens': 10,
                'output_tokens': 10,
            },
        }

    def charge(*, attempt_key, **_kwargs):
        with counter_guard:
            if attempt_key in attempts:
                return False, {
                    'error': 'ACTION_IN_PROGRESS',
                    'balance': 50,
                    'required': 10,
                }
            counters['charge'] += 1
            entry_id = counters['charge']
            attempts[attempt_key] = entry_id
        return True, {
            'entry': {'id': entry_id},
            'attempt_key': attempt_key,
        }

    def settle(*_args, **_kwargs):
        with counter_guard:
            counters['settle'] += 1
            receipt_id = counters['settle']
        return {'id': receipt_id, 'status': 'CHARGED'}

    def resolve(
        entry_id,
        _user_id,
        attempt_key,
        _description,
        _reconciliation_result_digest=None,
    ):
        with counter_guard:
            assert attempts.pop(attempt_key) == entry_id
            counters['resolve'] += 1
        return True

    monkeypatch.setattr(service, 'build_prompt', lambda *_args: prompt)
    monkeypatch.setattr(service, 'generation_lock', generation_lock)
    monkeypatch.setattr(service, '_call_groq', call_provider)
    monkeypatch.setattr(ai_routes, 'InsightsReportService', lambda: service)
    monkeypatch.setattr(
        ai_routes,
        'verify_session_token',
        lambda: (SimpleNamespace(id=7), None, None, None),
    )
    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    monkeypatch.setattr(
        ai_routes,
        '_lock_ai_data_access',
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setattr(ai_routes, 'is_capability_stopped', lambda *_args: False)
    monkeypatch.setattr(ai_routes, 'token_pricing_configured', lambda: True)
    monkeypatch.setattr(
        ai_routes,
        'collect_assessment_data',
        lambda _user_id: assessment_data,
    )
    monkeypatch.setattr(
        ai_routes,
        'quote',
        lambda *_args, **_kwargs: {
            'actual_cost_eur': 0.40,
            'input_tokens': 100,
            'output_tokens': 100,
        },
    )
    monkeypatch.setattr(
        ai_routes.credit_service,
        'get_balance',
        lambda _user_id: {
            'balance': 50,
            'monthly_cap': None,
            'monthly_spend': 0,
        },
    )
    monkeypatch.setattr(
        ai_routes.SpendingCapService,
        'check_per_action_cap',
        lambda *_args, **_kwargs: {
            'allowed': True,
            'requires_approval': False,
            'reason': 'No per-action cap set.',
        },
    )
    monkeypatch.setattr(ai_routes, 'cost_eur', lambda *_args: 0.10)
    monkeypatch.setattr(ai_routes.credit_service, 'charge', charge)
    monkeypatch.setattr(ai_routes.credit_service, 'settle_quote', settle)
    monkeypatch.setattr(ai_routes.credit_service, 'resolve_attempt', resolve)
    monkeypatch.setattr(
        ai_routes.credit_service,
        'get_reconciliation_attempt',
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setattr(
        ai_routes.credit_service,
        'reconcile_attempts_before_reuse',
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setattr(
        ai_routes,
        '_lock_metered_ai_dispatch',
        lambda _user_id: None,
    )
    monkeypatch.setattr(
        ai_routes,
        '_insights_confidence',
        lambda _data: {'label': 'LOW'},
    )
    monkeypatch.setattr(
        ai_routes,
        '_final_insights_privacy_boundary_available',
        lambda _service, _user_id: True,
    )

    def post_report():
        with app.test_client() as thread_client:
            response = thread_client.post('/api/ai/insights-report', json={})
            return response.status_code, response.get_json()

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(post_report)
        assert provider_entered.wait(timeout=5)
        assert lease_lost.wait(timeout=5)
        second = executor.submit(post_report)
        second_status, second_body = second.result(timeout=5)
        release_provider.set()
        first_status, first_body = first.result(timeout=5)

    assert first_status == 200
    assert first_body['success'] is True
    assert second_status == 503
    assert second_body['error_code'] == 'AI_DEDUPLICATION_UNAVAILABLE'
    assert second_body['credits_charged'] is False
    assert counters == {
        'provider': 1,
        'charge': 1,
        'settle': 1,
        'resolve': 1,
    }


@pytest.mark.parametrize("app", ["threaded"], indirect=True)
def test_concurrent_normal_and_refresh_requests_single_flight_and_reuse_cache(
    app,
    monkeypatch,
):
    service = InsightsReportService()
    service.groq_key = 'configured'
    service.groq_model = 'test-model'
    prompt = InsightsPrompt(
        'system',
        'assessment data',
        InsightsContextMetadata(
            source_version='source-v1',
            evidence_count=1,
            blockers_remain=False,
            cannot_override=(),
        ),
    )
    assessment_data = {'phases': [], 'responses': {}}
    provider_entered = threading.Event()
    release_provider = threading.Event()
    counter_lock = threading.Lock()
    counters = {
        'provider': 0,
        'charge': 0,
        'settle': 0,
        'refund': 0,
    }

    def call_provider(_prompt):
        with counter_lock:
            counters['provider'] += 1
        provider_entered.set()
        assert release_provider.wait(timeout=5)
        return {
            **_valid_report(),
            '_metering': {
                'provider': 'groq',
                'model': service.groq_model,
                'input_tokens': 10,
                'output_tokens': 10,
            },
        }

    def charge(**_kwargs):
        with counter_lock:
            counters['charge'] += 1
            entry_id = counters['charge']
        return True, {'entry': {'id': entry_id}}

    def settle(*_args, **_kwargs):
        with counter_lock:
            counters['settle'] += 1
            receipt_id = counters['settle']
        return {'id': receipt_id, 'status': 'CHARGED'}

    def refund(*_args):
        with counter_lock:
            counters['refund'] += 1
        return True

    monkeypatch.setattr(
        service,
        'build_prompt',
        lambda *_args: prompt,
    )
    monkeypatch.setattr(service, '_call_groq', call_provider)
    monkeypatch.setattr(ai_routes, 'InsightsReportService', lambda: service)
    monkeypatch.setattr(
        ai_routes,
        'verify_session_token',
        lambda: (SimpleNamespace(id=7), None, None, None),
    )
    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    monkeypatch.setattr(
        ai_routes,
        '_lock_ai_data_access',
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setattr(ai_routes, 'is_capability_stopped', lambda *_args: False)
    monkeypatch.setattr(ai_routes, 'token_pricing_configured', lambda: True)
    monkeypatch.setattr(
        ai_routes,
        'collect_assessment_data',
        lambda _user_id: assessment_data,
    )
    monkeypatch.setattr(
        ai_routes,
        'quote',
        lambda *_args, **_kwargs: {
            'actual_cost_eur': 0.40,
            'input_tokens': 100,
            'output_tokens': 100,
        },
    )
    monkeypatch.setattr(
        ai_routes.credit_service,
        'get_balance',
        lambda _user_id: {
            'balance': 50,
            'monthly_cap': None,
            'monthly_spend': 0,
        },
    )
    monkeypatch.setattr(
        ai_routes.SpendingCapService,
        'check_per_action_cap',
        lambda *_args, **_kwargs: {
            'allowed': True,
            'requires_approval': False,
            'reason': 'No per-action cap set.',
        },
    )
    monkeypatch.setattr(ai_routes, 'cost_eur', lambda *_args: 0.10)
    monkeypatch.setattr(ai_routes.credit_service, 'charge', charge)
    monkeypatch.setattr(ai_routes.credit_service, 'settle_quote', settle)
    monkeypatch.setattr(ai_routes.credit_service, 'refund', refund)
    monkeypatch.setattr(
        ai_routes.credit_service,
        'get_reconciliation_attempt',
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setattr(
        ai_routes.credit_service,
        'reconcile_attempts_before_reuse',
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setattr(
        ai_routes,
        '_lock_metered_ai_dispatch',
        lambda _user_id: None,
    )
    monkeypatch.setattr(
        ai_routes,
        '_insights_confidence',
        lambda _data: {'label': 'LOW'},
    )
    monkeypatch.setattr(
        ai_routes,
        '_final_insights_privacy_boundary_available',
        lambda _service, _user_id: True,
    )

    request_start = threading.Barrier(2)

    def post_report(payload):
        with app.test_client() as thread_client:
            request_start.wait(timeout=5)
            response = thread_client.post(
                '/api/ai/insights-report',
                json=payload,
            )
            return response.status_code, response.get_json()

    with ThreadPoolExecutor(max_workers=2) as executor:
        normal = executor.submit(post_report, {})
        refresh = executor.submit(post_report, {'refresh': True})
        assert provider_entered.wait(timeout=5)
        release_provider.set()
        concurrent_results = [normal.result(), refresh.result()]

    assert [status for status, _body in concurrent_results] == [200, 200]
    bodies = [body for _status, body in concurrent_results]
    assert sorted(body['from_cache'] for body in bodies) == [False, True]
    assert all(body['success'] is True for body in bodies)
    assert bodies[0]['report'] == bodies[1]['report']
    assert counters == {
        'provider': 1,
        'charge': 1,
        'settle': 1,
        'refund': 0,
    }

    with app.test_client() as retry_client:
        retry = retry_client.post('/api/ai/insights-report', json={})
    assert retry.status_code == 200
    assert retry.json['from_cache'] is True
    assert counters['provider'] == 1
    assert counters['charge'] == 1

    with app.test_client() as refresh_client:
        later_refresh = refresh_client.post(
            '/api/ai/insights-report',
            json={'refresh': True},
        )
    assert later_refresh.status_code == 200
    assert later_refresh.json['from_cache'] is False
    assert counters == {
        'provider': 2,
        'charge': 2,
        'settle': 2,
        'refund': 0,
    }
