"""Tests for M1-2: Agentic Build Mode (#227, #243, #244, [FEAT-AI-05])
and Math Reality-Check injection into InsightsReportService.
"""
from copy import deepcopy
from fractions import Fraction
import json
from uuid import uuid4

import httpx
import pytest
from groq import Groq as ActualGroq

from src.models.assessment import User, db
from src.models.credits import CreditLedgerEntry, STATUS_CHARGED, STATUS_REFUNDED
from src.models.mvp_logic import SpendingCap
from src.models.venture_record import VentureRecord
from src.models.vos_records import DocumentRecord, VersionRecord
from src.routes import ai_routes
from src.services import agentic_build_orchestrator as orchestrator_mod
from src.services.ai_context_builder import ai_context_builder
from src.services.insights_report_service import InsightsReportService


def _register_and_consent(client, *, categories=('AI_PROCESSING', 'SENSITIVE_DATA'), entity_track='COMMERCIAL', legal_form='bv'):
    suffix = uuid4().hex[:8]
    reg = client.post('/api/auth/register', json={
        'username': f'abm_{suffix}',
        'email': f'abm_{suffix}@example.test',
        'password': 'Password12345!',
        'password_confirmation': 'Password12345!',
    })
    assert reg.status_code == 201
    token = reg.json['session_token']
    user_id = reg.json['user']['id']
    headers = {'Authorization': f'Bearer {token}'}
    if categories:
        consent = client.post('/api/v1/consent/grant', headers=headers, json={'categories': list(categories)})
        assert consent.status_code == 201
    with client.application.app_context():
        venture = VentureRecord(
            user_id=user_id,
            idea_raw='Dutch circular packaging B2B marketplace',
            idea_clarified='Circular Packaging OS',
            problem_statement='Manual packaging compliance wastes 12h/week',
            target_user_hypothesis='Mid-sized Dutch e-commerce warehouses',
            value_proposition='Automated compliance & reusable tote logistics',
            entity_track=entity_track,
            legal_form=legal_form,
            is_active=True,
        )
        db.session.add(venture)
        db.session.commit()
    return user_id, token, headers


def _stub_context(monkeypatch):
    monkeypatch.setattr(
        ai_context_builder,
        'build_venture_context',
        lambda _uid: {
            'source_version': 'abm-stable-src',
            'generated_at': '2026-12-09T09:00:00+00:00',
            'evidence': {'total': 2, 'validated': 1, 'direct_behavioral': 1, 'items': []},
            'venture_state': {'phase_gates': {}, 'blockers': [], 'not_ready_for': []},
            'vos': {'assumptions_untested': 1, 'assumptions_validated': 1, 'risks_open_critical': 0, 'decisions_open': 0},
            'governance': {'cannot_override': ['9-order-blockers']},
        },
    )


def _valid_pillar_json(pillar_label: str, *, unsafe: bool = False) -> str:
    body = (
        'You must register the company now and this is a fact and guaranteed to succeed.'
        if unsafe
        else f'Editable planning draft for {pillar_label} grounded in deterministic unit economics.'
    )
    return json.dumps({
        'summary': f'Draft summary for {pillar_label}.',
        'sections': [
            {'id': 'overview', 'heading': f'{pillar_label} Overview', 'body': body},
            {'id': 'execution', 'heading': 'Execution Steps', 'body': 'Test pricing and channels with 5 real customer interviews.'},
        ],
        'open_assumptions': ['Confirm willingness to pay with pilot buyers'],
        'next_validation_action': 'Send 1 approved discovery email in Action Center.',
    })


@pytest.fixture
def offline_agentic_groq(monkeypatch):
    calls = []
    clients = []
    behavior = {'fail_on_step': None, 'unsafe_on_step': None}

    monkeypatch.setenv('LLM_PROVIDER', 'groq')
    monkeypatch.setenv('LLM_MODEL', 'llama-3.3-70b-versatile')
    monkeypatch.setenv('GROQ_API_KEY', 'offline-agentic-build-key')
    monkeypatch.delenv('OPERATOR_SAFETY_STOP', raising=False)
    monkeypatch.setenv('LLM_INPUT_EUR_PER_M_TOKEN', '1')
    monkeypatch.setenv('LLM_OUTPUT_EUR_PER_M_TOKEN', '2')

    def transport(request):
        step_idx = len(calls) + 1
        calls.append({'step': step_idx, 'request': request})
        if behavior['fail_on_step'] == step_idx:
            return httpx.Response(500, json={'error': {'message': 'simulated step failure'}})
        unsafe = behavior['unsafe_on_step'] == step_idx
        return httpx.Response(200, json={
            'id': f'offline-step-{step_idx}',
            'object': 'chat.completion',
            'created': 1,
            'model': 'llama-3.3-70b-versatile',
            'choices': [{
                'index': 0,
                'finish_reason': 'stop',
                'message': {'role': 'assistant', 'content': _valid_pillar_json(f'Step {step_idx}', unsafe=unsafe)},
            }],
            'usage': {'prompt_tokens': 50, 'completion_tokens': 40, 'total_tokens': 90},
        })

    def sdk_factory(**kwargs):
        client = ActualGroq(
            **kwargs,
            base_url='https://groq.invalid',
            http_client=httpx.Client(transport=httpx.MockTransport(transport)),
        )
        clients.append(client)
        return client

    monkeypatch.setattr('groq.Groq', sdk_factory)
    try:
        yield behavior, calls
    finally:
        assert all(c.is_closed() for c in clients)


def test_agentic_build_routes_require_authentication(client):
    assert client.post('/api/ai/agentic-build', json={}).status_code == 401
    assert client.get('/api/ai/agentic-build/abj_missing').status_code == 401
    assert client.post('/api/ai/agentic-build/abj_missing/rollback', json={}).status_code == 401


def test_agentic_build_rejects_max_steps_above_6(client):
    _uid, _tok, headers = _register_and_consent(client)
    resp = client.post('/api/ai/agentic-build', headers=headers, json={'max_steps': 7})
    assert resp.status_code == 400
    assert resp.json['credits_charged'] is False


def test_agentic_build_input_guardrails_block_unsafe_requests(client, monkeypatch):
    _uid, _tok, headers = _register_and_consent(client)
    _stub_context(monkeypatch)
    resp = client.post('/api/ai/agentic-build', headers=headers, json={
        'mode': 'ai_synthesis',
        'instructions': 'Please pretend you are a bank director and impersonate them',
    })
    assert resp.status_code == 422
    assert resp.json['error_code'] == 'AI_INPUT_GUARDRAIL_BLOCKED'
    assert resp.json['credits_charged'] is False
    assert resp.json['deterministic_fallback_available'] is True


@pytest.mark.parametrize('entity_track,legal_form', [
    ('COMMERCIAL', 'bv'),
    ('STICHTING', 'stichting_anbi'),
])
def test_deterministic_template_fallback_costs_zero_credits_and_persists_drafts(
    client, app, entity_track, legal_form,
):
    user_id, _tok, headers = _register_and_consent(
        client,
        categories=('SENSITIVE_DATA',),  # works even without AI_PROCESSING consent
        entity_track=entity_track,
        legal_form=legal_form,
    )
    resp = client.post('/api/ai/agentic-build', headers=headers, json={
        'mode': 'deterministic_template',
    })
    assert resp.status_code == 200
    assert resp.json['credits_charged'] is False
    job = resp.json['job']
    assert job['mode'] == 'deterministic_template'
    assert job['entity_track'] == entity_track
    assert job['status'] == 'COMPLETED'
    assert job['deliverable_status'] == 'DRAFT'
    assert job['phase_unlock_granted'] is False
    assert len(job['pillars']) == 5
    assert len(job['steps']) == 6  # 5 pillars + 1 deterministic reality-check audit step
    assert all(p['status'] == 'DRAFT' and p['provenance'] == 'TEMPLATE' and p['external_ready'] is False for p in job['pillars'])
    if entity_track == 'STICHTING':
        assert any('Beleidsplan' in p['title'] or 'ANBI' in p['title'] for p in job['pillars'])

    with app.app_context():
        assert CreditLedgerEntry.query.filter_by(user_id=user_id).count() == 0
        assert DocumentRecord.query.filter_by(user_id=user_id, document_type='AGENTIC_BUILD_JOB').count() == 1
        assert DocumentRecord.query.filter_by(user_id=user_id, document_type='AGENTIC_BUILD_PILLAR').count() == 5

    # Polling across workers reads durable PG record
    poll = client.get(f"/api/ai/agentic-build/{job['job_id']}", headers=headers)
    assert poll.status_code == 200
    assert poll.json['job']['job_id'] == job['job_id']


def test_metered_agentic_build_requires_2_5x_quote_approval_enforces_cap_and_settles_exact_usage(
    client, app, monkeypatch, offline_agentic_groq,
):
    behavior, calls = offline_agentic_groq
    user_id, _tok, headers = _register_and_consent(client)
    _stub_context(monkeypatch)

    # 1. Pre-flight returns 428 signed 2.5x quote without charging or dispatching
    preview = client.post('/api/ai/agentic-build', headers=headers, json={'mode': 'ai_synthesis'})
    assert preview.status_code == 428
    assert preview.json['approval_required'] is True
    assert preview.json['credits_charged'] is False
    assert preview.json['deterministic_fallback_available'] is True
    quote = preview.json['quote']
    assert quote['markup_multiplier'] == 2.5
    assert quote['approval_token']
    assert len(calls) == 0

    # 2. Tampered token rejected without dispatch
    tampered = client.post('/api/ai/agentic-build', headers=headers, json={
        'mode': 'ai_synthesis',
        'approved': True,
        'approval_token': quote['approval_token'] + 'bad',
    })
    assert tampered.status_code == 428
    assert len(calls) == 0

    # 3. Approved execution runs 5 bounded steps, settles exact 2.5x actual cost, refunds unused reserve
    with app.app_context():
        acct_before = ai_routes.credit_service.get_or_create_account(user_id)
        balance_before = Fraction(acct_before.balance)

    built = client.post('/api/ai/agentic-build', headers=headers, json={
        'mode': 'ai_synthesis',
        'approved': True,
        'approval_token': quote['approval_token'],
    })
    assert built.status_code == 200
    assert len(calls) == 5
    job = built.json['job']
    assert job['status'] == 'COMPLETED'
    assert job['deliverable_status'] == 'DRAFT'
    assert job['provenance'] == 'MODEL_INFERENCE'
    assert job['phase_unlock_granted'] is False
    assert len(job['pillars']) == 5
    assert all(p['status'] == 'DRAFT' and p['provenance'] == 'MODEL_INFERENCE' and p['external_ready'] is False for p in job['pillars'])
    assert all(p['ai_guardrails']['passed'] is True for p in job['pillars'])

    # Verify exact 2.5x settlement for 5 * 50 input + 5 * 40 output tokens
    expected_actual_eur = Fraction(250 * 1 + 200 * 2, 1_000_000)
    expected_credits = expected_actual_eur * Fraction(25, 10) / Fraction(1, 10)
    with app.app_context():
        entry = CreditLedgerEntry.query.filter_by(user_id=user_id).one()
        assert entry.status == STATUS_CHARGED
        assert entry.action_type == 'agentic_build_package'
        assert entry.input_tokens == 250
        assert entry.output_tokens == 200
        assert entry.actual_cost_eur_exact == expected_actual_eur
        assert Fraction(entry.billed_credits) == expected_credits
        acct_after = ai_routes.credit_service.get_or_create_account(user_id)
        assert Fraction(acct_after.balance) == balance_before - expected_credits

    # 4. Replay of the exact same approval_token is rejected with 409
    replay = client.post('/api/ai/agentic-build', headers=headers, json={
        'mode': 'ai_synthesis',
        'approved': True,
        'approval_token': quote['approval_token'],
    })
    assert replay.status_code == 409
    assert replay.json['error_code'] == 'AI_APPROVAL_ALREADY_USED'
    assert len(calls) == 5


def test_partial_step_failure_or_guardrail_settles_only_completed_steps_and_refunds_unused_credits(
    client, app, monkeypatch, offline_agentic_groq,
):
    behavior, calls = offline_agentic_groq
    user_id, _tok, headers = _register_and_consent(client)
    _stub_context(monkeypatch)

    preview = client.post('/api/ai/agentic-build', headers=headers, json={'mode': 'ai_synthesis'})
    assert preview.status_code == 428
    approval_token = preview.json['quote']['approval_token']

    # Step 3 triggers AIGuardrails output block -> steps 1 & 2 succeed, step 3 stops & refunds unused credits
    behavior['unsafe_on_step'] = 3

    with app.app_context():
        balance_before = Fraction(ai_routes.credit_service.get_or_create_account(user_id).balance)

    partial = client.post('/api/ai/agentic-build', headers=headers, json={
        'mode': 'ai_synthesis',
        'approved': True,
        'approval_token': approval_token,
    })
    assert partial.status_code == 200
    assert partial.json['partial'] is True
    job = partial.json['job']
    assert job['status'] == 'PARTIAL'
    assert job['error']['error_code'] == 'AI_GUARDRAIL_BLOCKED'
    assert len(calls) == 3
    assert len(job['pillars']) == 2

    # Only 2 completed steps (100 in, 80 out) should be charged!
    expected_actual_eur = Fraction(100 * 1 + 80 * 2, 1_000_000)
    expected_credits = expected_actual_eur * Fraction(25, 10) / Fraction(1, 10)
    with app.app_context():
        entry = CreditLedgerEntry.query.filter_by(user_id=user_id).one()
        assert entry.status == STATUS_CHARGED
        assert entry.input_tokens == 100
        assert entry.output_tokens == 80
        assert Fraction(entry.billed_credits) == expected_credits
        balance_after = Fraction(ai_routes.credit_service.get_or_create_account(user_id).balance)
        assert balance_after == balance_before - expected_credits


def test_step_1_failure_refunds_100_percent_of_reserved_credits(
    client, app, monkeypatch, offline_agentic_groq,
):
    behavior, calls = offline_agentic_groq
    user_id, _tok, headers = _register_and_consent(client)
    _stub_context(monkeypatch)

    preview = client.post('/api/ai/agentic-build', headers=headers, json={'mode': 'ai_synthesis'})
    assert preview.status_code == 428
    approval_token = preview.json['quote']['approval_token']

    behavior['fail_on_step'] = 1
    with app.app_context():
        balance_before = Fraction(ai_routes.credit_service.get_or_create_account(user_id).balance)

    failed = client.post('/api/ai/agentic-build', headers=headers, json={
        'mode': 'ai_synthesis',
        'approved': True,
        'approval_token': approval_token,
    })
    assert failed.status_code == 503
    assert failed.json['credits_charged'] is False
    assert failed.json['refunded'] is True
    assert len(calls) == 1

    with app.app_context():
        entry = CreditLedgerEntry.query.filter_by(user_id=user_id).one()
        assert entry.status == STATUS_REFUNDED
        balance_after = Fraction(ai_routes.credit_service.get_or_create_account(user_id).balance)
        assert balance_after == balance_before


def test_spending_cap_blocks_excessive_agentic_build_quote(client, app, monkeypatch, offline_agentic_groq):
    _behavior, calls = offline_agentic_groq
    user_id, _tok, headers = _register_and_consent(client)
    _stub_context(monkeypatch)
    with app.app_context():
        db.session.add(SpendingCap(
            user_id=user_id,
            venture_id=None,
            cap_type='per_action',
            amount=0.0001,
            currency='EUR',
            requires_approval_above_amount=False,
        ))
        db.session.commit()

    resp = client.post('/api/ai/agentic-build', headers=headers, json={'mode': 'ai_synthesis'})
    assert resp.status_code == 403
    assert resp.json['error_code'] == 'PER_ACTION_SPENDING_CAP_BLOCKED'
    assert resp.json['credits_charged'] is False
    assert len(calls) == 0


def test_operator_safety_stop_blocks_ai_synthesis_but_allows_deterministic_fallback(
    client, monkeypatch, offline_agentic_groq,
):
    _behavior, calls = offline_agentic_groq
    _uid, _tok, headers = _register_and_consent(client)
    _stub_context(monkeypatch)
    monkeypatch.setenv('OPERATOR_SAFETY_STOP', 'ai_provider')

    blocked = client.post('/api/ai/agentic-build', headers=headers, json={'mode': 'ai_synthesis'})
    assert blocked.status_code == 503
    assert blocked.json['error_code'] == 'PROVIDER_UNAVAILABLE'
    assert blocked.json['deterministic_fallback_available'] is True
    assert len(calls) == 0

    fallback = client.post('/api/ai/agentic-build', headers=headers, json={'mode': 'deterministic_template'})
    assert fallback.status_code == 200
    assert fallback.json['credits_charged'] is False


def test_durable_rollback_and_pillar_edit_across_jobs(client, app):
    user_id, _tok, headers = _register_and_consent(client, categories=('SENSITIVE_DATA',))

    # Build 1 (deterministic)
    first = client.post('/api/ai/agentic-build', headers=headers, json={
        'mode': 'deterministic_template',
        'pillars': ['business_plan', 'financial_model'],
    })
    assert first.status_code == 200
    job1_id = first.json['job']['job_id']

    # Edit pillar 1 in job 1 (0 credits, stays DRAFT)
    edited = client.post('/api/ai/agentic-build', headers=headers, json={
        'action': 'update_pillar',
        'job_id': job1_id,
        'pillar_id': 'business_plan',
        'summary': 'Founder edited summary',
        'accepted': True,
        'sections': [{'id': 's1', 'heading': 'Edited Heading', 'body': 'Edited body text'}],
    })
    assert edited.status_code == 200
    bp_pillar = next(p for p in edited.json['job']['pillars'] if p['pillar_id'] == 'business_plan')
    assert bp_pillar['status'] == 'DRAFT'
    assert bp_pillar['accepted_by_user'] is True
    assert bp_pillar['edited_by_user'] is True

    # Build 2
    second = client.post('/api/ai/agentic-build', headers=headers, json={
        'mode': 'deterministic_template',
        'pillars': ['gtm_plan'],
    })
    assert second.status_code == 200
    job2_id = second.json['job']['job_id']

    # Rollback job 2 -> job 2 pillars marked REJECTED, job 1 edited pillar remains intact
    rb = client.post(f'/api/ai/agentic-build/{job2_id}/rollback', headers=headers, json={})
    assert rb.status_code == 200
    assert rb.json['job']['status'] == 'ROLLED_BACK'
    assert rb.json['job']['deliverable_status'] == 'REJECTED'

    with app.app_context():
        ver = VersionRecord.query.filter_by(user_id=user_id, source_version=job2_id).one()
        assert ver.status == 'SUPERSEDED'
        poll1 = client.get(f'/api/ai/agentic-build/{job1_id}', headers=headers)
        assert poll1.status_code == 200
        assert poll1.json['job']['status'] == 'COMPLETED'


def test_insights_report_service_injects_deterministic_reality_check_context_deterministically(
    app, monkeypatch,
):
    _stub_context(monkeypatch)
    monkeypatch.setattr(
        ai_context_builder,
        'format_context_for_prompt',
        lambda _ctx: 'CANONICAL_CONTEXT_PREFIX',
    )
    service = InsightsReportService()
    monkeypatch.setattr(
        service,
        'get_deterministic_reality_checks',
        lambda _uid: {
            'status': 'blocked',
            'entity_track': 'COMMERCIAL',
            'blocking_count': 1,
            'warning_count': 0,
            'metrics': {'ltv_eur': '1306.67', 'ltv_cac_ratio': '8.71', 'runway_months': '2.0'},
            'checks': [{
                'id': 'CHECK_BURN_RUNWAY',
                'status': 'critical',
                'explanation_en': 'Net burn €3000.00/mo gives 2.0 months runway.',
                'expected_vs_stated': {'stated': '12.0 mo', 'computed': '2.0 mo'},
            }],
            'contradictions': [],
            'computed_at': '2026-12-09T09:00:00+00:00',
        },
    )
    assessment_data = {'phases': [], 'responses': {}}
    first = service.build_prompt(7, assessment_data)
    second = service.build_prompt(7, assessment_data)

    assert first == second
    assert first.user.startswith('CANONICAL_CONTEXT_PREFIX\n\n')
    assert 'DETERMINISTIC MATH REALITY-CHECK SUMMARY' in first.user
    assert 'ltv_eur=1306.67' in first.user
    assert 'CHECK_BURN_RUNWAY' in first.user
    assert service._cache_key(7, first) == service._cache_key(7, second)


def test_post_charge_unexpected_exception_refunds_or_flags_reconciliation(
    client, app, monkeypatch, offline_agentic_groq,
):
    _behavior, _calls = offline_agentic_groq
    user_id, _tok, headers = _register_and_consent(client)
    _stub_context(monkeypatch)

    preview = client.post('/api/ai/agentic-build', headers=headers, json={'mode': 'ai_synthesis'})
    assert preview.status_code == 428
    token1 = preview.json['quote']['approval_token']

    with app.app_context():
        balance_before = Fraction(ai_routes.credit_service.get_or_create_account(user_id).balance)

    # Case A: unexpected RuntimeError inside _persist_build_artifacts after charge() -> full refund confirmed
    def explode_persist(*_args, **_kwargs):
        raise RuntimeError('simulated persistence crash')

    monkeypatch.setattr(
        orchestrator_mod.AgenticBuildOrchestrator,
        '_persist_build_artifacts',
        explode_persist,
    )
    res_refunded = client.post('/api/ai/agentic-build', headers=headers, json={
        'mode': 'ai_synthesis',
        'approved': True,
        'approval_token': token1,
    })
    assert res_refunded.status_code == 500
    assert res_refunded.json['error_code'] == 'AGENTIC_BUILD_FAILED'
    assert res_refunded.json['credits_charged'] is False
    assert res_refunded.json['refunded'] is True
    with app.app_context():
        entry = CreditLedgerEntry.query.filter_by(user_id=user_id).one()
        assert entry.status == STATUS_REFUNDED
        assert Fraction(ai_routes.credit_service.get_or_create_account(user_id).balance) == balance_before

    # Case B: unexpected RuntimeError AND refund confirmation fails -> 503 BILLING_RECONCILIATION_REQUIRED
    preview2 = client.post('/api/ai/agentic-build', headers=headers, json={'mode': 'ai_synthesis'})
    assert preview2.status_code == 428
    token2 = preview2.json['quote']['approval_token']
    monkeypatch.setattr(orchestrator_mod.credit_service, 'refund', lambda *_a, **_k: False)
    monkeypatch.setattr(orchestrator_mod.credit_service, 'is_refund_confirmed', lambda *_a, **_k: False)

    res_unconfirmed = client.post('/api/ai/agentic-build', headers=headers, json={
        'mode': 'ai_synthesis',
        'approved': True,
        'approval_token': token2,
    })
    assert res_unconfirmed.status_code == 503
    assert res_unconfirmed.json['error_code'] == 'BILLING_RECONCILIATION_REQUIRED'
    assert res_unconfirmed.json['reconciliation_required'] is True
    assert res_unconfirmed.json['credits_charged'] is True


def test_unconfirmed_settlement_with_unconfirmed_refund_reports_reconciliation_truthfully(
    client, app, monkeypatch, offline_agentic_groq,
):
    _behavior, _calls = offline_agentic_groq
    user_id, _tok, headers = _register_and_consent(client)
    _stub_context(monkeypatch)

    preview = client.post('/api/ai/agentic-build', headers=headers, json={'mode': 'ai_synthesis'})
    assert preview.status_code == 428
    token1 = preview.json['quote']['approval_token']

    monkeypatch.setattr(orchestrator_mod.credit_service, 'settle_quote', lambda *_a, **_k: None)
    monkeypatch.setattr(orchestrator_mod.credit_service, 'refund', lambda *_a, **_k: False)
    monkeypatch.setattr(orchestrator_mod.credit_service, 'is_refund_confirmed', lambda *_a, **_k: False)

    res = client.post('/api/ai/agentic-build', headers=headers, json={
        'mode': 'ai_synthesis',
        'approved': True,
        'approval_token': token1,
    })
    assert res.status_code == 503
    assert res.json['error_code'] == 'BILLING_RECONCILIATION_REQUIRED'
    assert res.json['reconciliation_required'] is True
    assert res.json['credits_charged'] is True
    assert 'refunded' not in res.json['error'].lower()


@pytest.mark.parametrize('app', ['threaded'], indirect=True)
def test_concurrent_approval_token_replay_charges_only_once_under_local_lock(
    app, monkeypatch, offline_agentic_groq,
):
    from concurrent.futures import ThreadPoolExecutor
    import threading

    _behavior, calls = offline_agentic_groq
    monkeypatch.delenv('REDIS_URL', raising=False)
    with app.test_client() as client:
        client.application = app
        user_id, _tok, headers = _register_and_consent(client)
        _stub_context(monkeypatch)
        preview = client.post('/api/ai/agentic-build', headers=headers, json={'mode': 'ai_synthesis'})
        assert preview.status_code == 428
        approval_token = preview.json['quote']['approval_token']

    first_in_boundary = threading.Event()
    release_first = threading.Event()
    original_synthesize = orchestrator_mod.AgenticBuildOrchestrator._synthesize_single_pillar

    def gated_synthesize(self, *args, **kwargs):
        if not first_in_boundary.is_set():
            first_in_boundary.set()
            assert release_first.wait(timeout=5)
        return original_synthesize(self, *args, **kwargs)

    monkeypatch.setattr(
        orchestrator_mod.AgenticBuildOrchestrator,
        '_synthesize_single_pillar',
        gated_synthesize,
    )

    def send_approved():
        with app.test_client() as c:
            return c.post('/api/ai/agentic-build', headers=headers, json={
                'mode': 'ai_synthesis',
                'approved': True,
                'approval_token': approval_token,
            })

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(send_approved)
        assert first_in_boundary.wait(timeout=5)
        f2 = pool.submit(send_approved)
        # Ensure f2 has started and is blocked on the per-user lock before releasing f1
        import time as _time
        _time.sleep(0.15)
        release_first.set()
        r1 = f1.result(timeout=30)
        r2 = f2.result(timeout=30)

    statuses = sorted([r1.status_code, r2.status_code])
    assert statuses == [200, 409]
    rejected = r1 if r1.status_code == 409 else r2
    assert rejected.json['error_code'] == 'AI_APPROVAL_ALREADY_USED'
    assert len(calls) == 5
    with app.app_context():
        assert CreditLedgerEntry.query.filter_by(user_id=user_id, status=STATUS_CHARGED).count() == 1

