import json
import fnmatch
import threading
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest

from src.models.credits import CreditLedgerEntry
from src.routes import ai_routes
from src.services.ai_context_builder import ai_context_builder
from src.services import insights_report_service as insights_report_module
from src.services.insights_report_service import (
    InsightsContextMetadata,
    InsightsPrompt,
    InsightsReportService,
)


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
        json={'categories': ['AI_PROCESSING']},
    )
    assert consent.status_code == 201
    return registration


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

    class FakeGroq:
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
    registration = _register(client)
    provider_report = _valid_report()
    provider_report['entrepreneur']['score'] = 99
    completion = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(
            content=json.dumps(provider_report),
        ))],
        usage=provider_usage,
    )

    class FakeGroq:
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

    class FakeGroq:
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
    class FakeGroq:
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


def test_report_service_defaults_to_no_provider_dispatch(monkeypatch):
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
        lambda **_kwargs: (True, {'entry': {'id': 42}}),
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
        ai_routes,
        '_lock_metered_ai_dispatch',
        lambda _user_id: None,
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
    ]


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

    def resolve(entry_id, _user_id, attempt_key, _description):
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
    monkeypatch.setattr(ai_routes, 'cost_eur', lambda *_args: 0.10)
    monkeypatch.setattr(ai_routes.credit_service, 'charge', charge)
    monkeypatch.setattr(ai_routes.credit_service, 'settle_quote', settle)
    monkeypatch.setattr(ai_routes.credit_service, 'resolve_attempt', resolve)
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
    monkeypatch.setattr(ai_routes, 'cost_eur', lambda *_args: 0.10)
    monkeypatch.setattr(ai_routes.credit_service, 'charge', charge)
    monkeypatch.setattr(ai_routes.credit_service, 'settle_quote', settle)
    monkeypatch.setattr(ai_routes.credit_service, 'refund', refund)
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
