"""Unactivated service seam: real PG, guarded actual SDK, loopback transport.

No HTTP-route activation or whole-request-budget claim. Explicitly labeled
control-outcome substitutions below test conservative service classification.
"""
from contextlib import contextmanager
from dataclasses import replace
import json
import os
import sys
from time import monotonic, time

import pytest
from flask import Flask
from sqlalchemy import text

from src.models.assessment import User, db
from src.models.ai_execution import AIExecution
from src.models.credits import CATEGORY_AI_REASONING, CreditLedgerEntry
from src.routes import ai_routes
from src.services import ai_execution_controller as controller, ai_execution_registry_channel as channel_module
from src.services import ai_native_runtime as native, credit_service
from src.services.ai_execution_errors import AIExecutionUncertain
from src.services.insights_report_service import InsightsContextMetadata, InsightsPrompt, InsightsReportService, RegisteredInsightsContext, RegisteredInsightsResult
from src.services.ai_execution_service import ExecutionClaim
from tests.test_insights_provider_failure import _valid_report
from tests.test_postgres_ai_boundaries import _seed_user
from tests.test_postgres_ai_execution_controller import LOOPBACK
from tests.test_postgres_ai_execution_registry import registry


def test_private_context_is_not_implicitly_flask_json_serializable():
    """Serialization control, no real DB/SDK execution or real credentials."""
    context = RegisteredInsightsContext(1, 2, 'synthetic-attempt', 'synthetic-identity',
        '{"private":"synthetic-founder"}', 'postgresql+psycopg://synthetic:synthetic-password@invalid/db',
        monotonic() + 12)
    with pytest.raises(TypeError):
        Flask('private-context-json').json.dumps(context)


def test_private_result_is_not_implicitly_flask_json_serializable():
    """Synthetic typed evidence; does not authorize a financial transition."""
    execution = controller.RegisteredOutcome(native.NativeOutcome('SUCCEEDED', 'COMPLETED', True,
        True, True, {'kind': 'response', 'content': 'synthetic-private-report', 'input_tokens': 1, 'output_tokens': 1}),
        ExecutionClaim('synthetic-execution', 'synthetic-private-token'), True, True,
        {'local_state': 'EXIT_CONFIRMED', 'provider_outcome': 'SUCCEEDED'})
    result = RegisteredInsightsResult('usable', execution, {'private': 'synthetic-founder'})
    with pytest.raises(TypeError):
        Flask('private-result-json').json.dumps(result)


def _setup(registry, monkeypatch):
    app, _ = registry
    monkeypatch.setenv('LLM_PROVIDER', 'groq')
    monkeypatch.setenv('LLM_MODEL', 'synthetic-native')
    monkeypatch.setenv('GROQ_API_KEY', 'synthetic-native-worker-only')
    monkeypatch.delenv('OPERATOR_SAFETY_STOP', raising=False)
    service = InsightsReportService()
    prompt = InsightsPrompt('synthetic-private-system', 'synthetic-private-founder',
        InsightsContextMetadata('synthetic-source', 0, False, ()))
    user_id = _seed_user(app, [])
    with app.app_context():
        attempt = ai_routes._insights_attempt_key(service, user_id, prompt)
        allowed, receipt = credit_service.charge(user_id=user_id,
            action_type='ai_insights_report', category=CATEGORY_AI_REASONING,
            actual_cost_eur=0.4, input_tokens=100, output_tokens=100,
            provider='groq', model=service.groq_model, attempt_key=attempt)
        assert allowed is True
        entry_id = receipt['entry']['id']
        # Receipt serialization re-reads expired objects after charge commits.
        # Explicitly finish that read transaction; the binder must not do it.
        assert db.session().in_transaction()
        db.session.rollback()
        assert not db.session().in_transaction()
    return app, service, prompt, user_id, entry_id


def _context(service, prompt, user_id, entry_id):
    return service.bind_registered_generation(user_id, entry_id, prompt, deadline=monotonic() + 12)


def _changed_context(context, **changes):
    # Controlled in-process mutation, not a supported public deserializer.
    fields = {name: getattr(context, name) for name in context.__slots__}
    return RegisteredInsightsContext(**{**fields, **changes})


@contextmanager
def _network(monkeypatch, *, content=None, mode='success', usage=(40, 30)):
    processes, bodies = [], []
    sdk_spawn, registry_spawn = native._spawn_worker, channel_module._spawn_registry

    def capture(spawn):
        def run():
            process = spawn()
            processes.append(process)
            return process
        return run

    monkeypatch.setattr(native, '_spawn_worker', capture(sdk_spawn))
    monkeypatch.setattr(channel_module, '_spawn_registry', capture(registry_spawn))
    with LOOPBACK.loopback(mode, response_content=json.dumps(_valid_report()) if content is None else content,
            usage=usage, request_bodies=bodies) as (port, started, posts):
        monkeypatch.setattr(native, '_worker_command', lambda: [sys.executable,
            '-I', '-B', '-u', str(LOOPBACK.WRAPPER), str(LOOPBACK.WORKER),
            str(os.getpid()), str(port), 'success', 'unused-synthetic-marker'])
        yield posts, bodies, started
    for process in processes:
        assert process.poll() is not None
        assert process.stdin.closed and process.stdout.closed


@pytest.mark.parametrize('transaction', ['read-only', 'dirty', 'flushed'])
def test_binding_never_silently_ends_parent_transaction(registry, monkeypatch, transaction):
    app, service, prompt, user_id, entry_id = _setup(registry, monkeypatch)
    with app.app_context():
        assert ai_routes._lock_metered_ai_dispatch(user_id) is None
        user = db.session.get(User, user_id)
        original_email = user.email
        if transaction != 'read-only':
            user.email = 'synthetic-pending-edit@example.test'
            if transaction == 'flushed':
                db.session.flush()
        active = db.session().get_transaction()
        with pytest.raises(ValueError, match='transaction handoff'):
            _context(service, prompt, user_id, entry_id)
        assert db.session().get_transaction() is active and active.is_active
        assert user.email == (original_email if transaction == 'read-only' else 'synthetic-pending-edit@example.test')
        # The caller, not the binder, explicitly chooses how to finish it.
        db.session.rollback()
        assert _context(service, prompt, user_id, entry_id).reservation_id == entry_id


def test_context_is_private_frozen_and_budget_independent_of_request_identity(registry, monkeypatch):
    app, service, prompt, user_id, entry_id = _setup(registry, monkeypatch)
    with app.app_context():
        first = _context(service, prompt, user_id, entry_id)
        second = _context(service, prompt, user_id, entry_id)
        assert first.deadline < second.deadline
        assert first.attempt_key == second.attempt_key == ai_routes._insights_attempt_key(service, user_id, prompt)
        assert first.request_identity == second.request_identity
        assert json.loads(first.request_json) == service._provider_request(prompt)
        assert first.request_json == second.request_json
        assert not db.session().in_transaction()
        for secret in (prompt.user, prompt.system, first.database_url, service.groq_key):
            assert secret not in repr(first)
        with pytest.raises(AttributeError):
            first.reservation_id = entry_id + 1


@pytest.mark.parametrize('change', ['prompt', 'context', 'model', 'temperature', 'provider-timeout',
    'database', 'owner', 'attempt', 'request-json', 'expired-budget', 'dict', 'parent-transaction'])
def test_changed_binding_is_rejected_before_controller(registry, monkeypatch, change):
    app, service, prompt, user_id, entry_id = _setup(registry, monkeypatch)
    with app.app_context():
        context = _context(service, prompt, user_id, entry_id)
        if change == 'prompt':
            prompt = prompt._replace(user='changed-private-founder')
        elif change == 'context':
            prompt = prompt._replace(context=prompt.context._replace(source_version='changed-source'))
        elif change == 'model':
            service.groq_model = 'changed-model'
        elif change == 'temperature':
            service.TEMPERATURE = 0.4
        elif change == 'provider-timeout':
            service.PROVIDER_TIMEOUT = 30
        elif change == 'database':
            context = _changed_context(context, database_url='postgresql+psycopg://synthetic.invalid/unrelated')
        elif change == 'owner':
            context = _changed_context(context, user_id=user_id + 1)
        elif change == 'attempt':
            context = _changed_context(context, attempt_key='changed-attempt')
        elif change == 'request-json':
            context = _changed_context(context, request_json='{}')
        elif change == 'expired-budget':
            context = _changed_context(context, deadline=monotonic() - 1)
        elif change == 'dict':
            context = {'user_id': user_id, 'reservation_id': entry_id}
        else:
            db.session.execute(text('SELECT 1'))
        monkeypatch.setattr(controller, 'run_registered_groq', lambda *_a, **_k: pytest.fail('No controller admission is allowed'))
        with pytest.raises(ValueError):
            service.generate_registered_report(context, {'phases': [], 'responses': {}}, prompt=prompt)


def test_real_registered_sdk_report_retains_private_financial_authority(registry, monkeypatch):
    app, service, prompt, user_id, entry_id = _setup(registry, monkeypatch)
    original = controller.run_registered_groq
    deadlines = []

    def observe(*args, **kwargs):
        deadlines.append(kwargs['deadline'])
        return original(*args, **kwargs)

    monkeypatch.setattr(controller, 'run_registered_groq', observe)
    with app.app_context(), _network(monkeypatch) as (posts, bodies, _):
        context = _context(service, prompt, user_id, entry_id)
        result = service.generate_registered_report(context, {'phases': [], 'responses': {}}, prompt=prompt)
        assert result.status == 'usable' and len(posts) == 1
        assert deadlines == [context.deadline]
        expected_body = json.loads(context.request_json)
        expected_body.pop('timeout')  # SDK I/O option, not a JSON body field.
        assert bodies[0] == expected_body
        assert result.report['_metering']['input_tokens'] == 40
        assert result.report['_metering']['output_tokens'] == 30
        assert result.execution_claim.token not in repr(result)
        assert result.execution_claim.token not in json.dumps(result.report)
        assert prompt.user not in repr(result)
        assert result.execution.completed_provider_response is not None
        receipt = credit_service.settle_quote(entry_id, user_id, 0.1, 40, 30,
            reconciliation_attempt_key=context.attempt_key,
            reconciliation_result_digest=ai_routes._insights_report_digest(result.report),
            reconciliation_publication_lease_expires_at=int(time()) + 60,
            execution_claim=result.execution_claim)
        assert receipt and receipt['status'] == 'CHARGED'


@pytest.mark.parametrize('failure', ['json', 'schema', 'guardrail', 'zero-usage', 'postprocessing'])
def test_known_sdk_outcome_and_claim_survive_rejected_report(registry, monkeypatch, caplog, failure):
    app, service, prompt, user_id, entry_id = _setup(registry, monkeypatch)
    report = _valid_report()
    if failure == 'schema':
        report = {}
    elif failure == 'guardrail':
        report['entrepreneur']['summary'] = 'You will certainly succeed and make money.'
    if failure == 'postprocessing':
        def reject(*_args):
            raise RuntimeError('synthetic-private-exception-do-not-log')
        monkeypatch.setattr(service, '_finalize_report', reject)
    content = 'not-json' if failure == 'json' else json.dumps(report)
    with app.app_context(), _network(monkeypatch, content=content,
            usage=(0, 0) if failure == 'zero-usage' else (40, 30)) as (posts, _, _):
        context = _context(service, prompt, user_id, entry_id)
        result = service.generate_registered_report(context, {}, prompt=prompt)
        assert len(posts) == 1 and result.report is None
        assert result.status == ('usage_unverifiable' if failure == 'zero-usage' else 'unusable')
        assert result.execution.completed_provider_response is not None
        assert ai_routes._refund_reserved_charge(entry_id, user_id, execution_claim=result.execution_claim)
        assert db.session.get(CreditLedgerEntry, entry_id).status == 'REFUNDED'
        assert 'synthetic-private-exception-do-not-log' not in caplog.text


def test_clean_registered_no_input_returns_claim_not_a_report(registry, monkeypatch):
    app, service, prompt, user_id, entry_id = _setup(registry, monkeypatch)
    monkeypatch.setattr(controller, 'is_capability_stopped', lambda _capability: True)
    with app.app_context(), _network(monkeypatch) as (posts, _, _):
        context = _context(service, prompt, user_id, entry_id)
        result = service.generate_registered_report(context, {}, prompt=prompt)
        assert posts == [] and result.status == 'not_dispatched' and result.report is None
        assert result.execution.native.input_attempted is False
        assert ai_routes._refund_reserved_charge(entry_id, user_id, execution_claim=result.execution_claim)


def test_sdk_unknown_never_enters_report_fallback_or_refund(registry, monkeypatch):
    app, service, prompt, user_id, entry_id = _setup(registry, monkeypatch)
    monkeypatch.setattr(service, '_parse_provider_report', lambda *_args: pytest.fail('Unknown execution must not parse a report'))
    with app.app_context(), _network(monkeypatch, mode='http-error') as (posts, _, _):
        context = _context(service, prompt, user_id, entry_id)
        with pytest.raises(AIExecutionUncertain):
            service.generate_registered_report(context, {}, prompt=prompt)
        assert len(posts) == 1
        entry = db.session.get(CreditLedgerEntry, entry_id)
        execution = AIExecution.query.filter_by(reservation_id=entry_id).one()
        assert entry.status == 'CHARGED' and entry.description == context.attempt_key
        assert execution.provider_outcome == 'UNKNOWN'


def test_reusing_context_cannot_dispatch_again(registry, monkeypatch):
    app, service, prompt, user_id, entry_id = _setup(registry, monkeypatch)
    with app.app_context(), _network(monkeypatch) as (posts, _, _):
        context = _context(service, prompt, user_id, entry_id)
        assert service.generate_registered_report(context, {}, prompt=prompt).status == 'usable'
        db.session.rollback()  # Explicitly finish postprocessing's read transaction.
        with pytest.raises(AIExecutionUncertain):
            service.generate_registered_report(context, {}, prompt=prompt)
        assert len(posts) == 1


@pytest.mark.parametrize('missing', ['exit-ack', 'registry-cleanup', 'local-exit', 'native-cleanup',
    'durable-status', 'provider-match', 'claim', 'response', 'success-input', 'no-input-contradiction'])
def test_unconfirmed_control_evidence_never_becomes_a_refundable_report(registry, monkeypatch, missing):
    """Actual PG/SDK result, then explicitly injected lost/contradictory ACK."""
    app, service, prompt, user_id, entry_id = _setup(registry, monkeypatch)
    original = controller.run_registered_groq

    def lose_evidence(*args, **kwargs):
        outcome = original(*args, **kwargs)
        assert outcome.completed_provider_response is not None
        if missing == 'exit-ack':
            return replace(outcome, registry_confirmed=False)
        if missing == 'registry-cleanup':
            return replace(outcome, registry_cleanup_confirmed=False)
        if missing == 'local-exit':
            return replace(outcome, native=replace(outcome.native, local_exit_confirmed=False))
        if missing == 'native-cleanup':
            return replace(outcome, native=replace(outcome.native, cleanup_confirmed=False))
        if missing == 'durable-status':
            return replace(outcome, durable_status=None)
        if missing == 'provider-match':
            return replace(outcome, durable_status={**outcome.durable_status, 'provider_outcome': 'UNKNOWN'})
        if missing == 'claim':
            return replace(outcome, claim=None)
        if missing == 'response':
            return replace(outcome, native=replace(outcome.native, response=None))
        if missing == 'success-input':
            return replace(outcome, native=replace(outcome.native, input_attempted=False))
        return replace(outcome, native=replace(outcome.native, provider_outcome='NOT_DISPATCHED', response=None),
            durable_status={**outcome.durable_status, 'provider_outcome': 'NOT_DISPATCHED'})

    monkeypatch.setattr(controller, 'run_registered_groq', lose_evidence)
    monkeypatch.setattr(service, '_parse_provider_report', lambda *_args: pytest.fail('Unconfirmed evidence must precede report interpretation'))
    with app.app_context(), _network(monkeypatch) as (posts, _, _):
        context = _context(service, prompt, user_id, entry_id)
        with pytest.raises(AIExecutionUncertain):
            service.generate_registered_report(context, {}, prompt=prompt)
        assert len(posts) == 1
        assert db.session.get(CreditLedgerEntry, entry_id).status == 'CHARGED'


def test_wrong_reservation_is_rejected_by_actual_broker_before_any_sdk_post(registry, monkeypatch):
    app, service, prompt, user_id, entry_id = _setup(registry, monkeypatch)
    with app.app_context(), _network(monkeypatch) as (posts, _, _):
        context = _changed_context(_context(service, prompt, user_id, entry_id), reservation_id=entry_id + 1_000_000)
        with pytest.raises(AIExecutionUncertain):
            service.generate_registered_report(context, {}, prompt=prompt)
        assert posts == []
        assert db.session.get(CreditLedgerEntry, entry_id).status == 'CHARGED'


def test_postprocessing_uncertainty_is_not_downgraded_to_known_failure(registry, monkeypatch):
    app, service, prompt, user_id, entry_id = _setup(registry, monkeypatch)

    def pending(*_args):
        raise AIExecutionUncertain('synthetic-unconfirmed-postprocessing')

    monkeypatch.setattr(service, '_finalize_report', pending)
    with app.app_context(), _network(monkeypatch) as (posts, _, _):
        context = _context(service, prompt, user_id, entry_id)
        with pytest.raises(AIExecutionUncertain):
            service.generate_registered_report(context, {}, prompt=prompt)
        assert len(posts) == 1
        assert db.session.get(CreditLedgerEntry, entry_id).status == 'CHARGED'
