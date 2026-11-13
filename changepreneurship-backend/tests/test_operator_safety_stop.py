import base64
from pathlib import Path
from types import SimpleNamespace

import pytest

import src.models.user_action as user_action_module
from src.models.assessment import User, db
from src.models.data_consent_log import (
    CATEGORY_ACCOUNT_CONN,
    CATEGORY_OUTREACH,
    record_consent,
)
from src.models.email_send_log import EmailSendLog
from src.models.external_connection import (
    ExternalConnection,
    PERM_SEND,
    STATUS_ACTIVE,
)
from src.models.user_action import UserAction
from src.services.action_queue_worker import (
    ActionQueueWorker,
    _live_action_handler,
)
from src.services.email_smtp_executor import EmailSmtpExecutor
from src.services.insights_report_service import InsightsReportService
from src.services.llm_client import LLMClient
from src.services.stripe_checkout_service import (
    StripeCheckoutError,
    StripeCheckoutService,
)
from src.services.user_action_service import UserActionService
from src.utils.operator_safety_stop import (
    AI_PROVIDER,
    ENVIRONMENT_VARIABLE,
    EXTERNAL_ACTIONS,
    KNOWN_CAPABILITIES,
    STRIPE_CHECKOUT,
    OperatorSafetyStopActive,
    OperatorSafetyStopConfigurationError,
    is_capability_stopped,
    operator_safety_stop_status,
    parse_operator_safety_stop,
)
from src.utils.production_config import validate_production_environment


ROOT = Path(__file__).resolve().parents[2]
TEST_FERNET_KEY = base64.urlsafe_b64encode(bytes(range(32))).decode("ascii")


def _valid_production_environment(**overrides):
    env = {
        "SECRET_KEY": "s" * 64,
        "ENCRYPTION_KEY": TEST_FERNET_KEY,
        "DATABASE_URL": "postgresql://app:password@postgres:5432/changepreneurship",
        "REDIS_URL": "redis://:password@redis:6379/0",
        "ALLOWED_ORIGINS": "https://changepreneurship.example",
        "ENABLE_TEST_HELPERS": "false",
        "UPLOAD_MALWARE_SCANNER": "clamav",
        "UPLOAD_MALWARE_SCANNER_HOST": "clamav",
        "UPLOAD_MALWARE_SCANNER_PORT": "3310",
        "UPLOAD_MALWARE_SCANNER_TIMEOUT_SECONDS": "5",
    }
    env.update(overrides)
    return env


def test_parser_accepts_only_explicit_known_capabilities():
    assert parse_operator_safety_stop(None) == frozenset()
    assert parse_operator_safety_stop("  ") == frozenset()
    assert parse_operator_safety_stop(
        " AI_PROVIDER, stripe_checkout "
    ) == frozenset({AI_PROVIDER, STRIPE_CHECKOUT})
    assert parse_operator_safety_stop("all") == KNOWN_CAPABILITIES

    for unsafe in ("unknown", "ai_provider,,stripe_checkout", "all,ai_provider"):
        with pytest.raises(OperatorSafetyStopConfigurationError):
            parse_operator_safety_stop(unsafe)


def test_invalid_configuration_rejects_production_and_fails_closed_at_runtime():
    errors = validate_production_environment(
        _valid_production_environment(**{ENVIRONMENT_VARIABLE: "unknown"})
    )
    assert any(ENVIRONMENT_VARIABLE in error for error in errors)

    status = operator_safety_stop_status({ENVIRONMENT_VARIABLE: "unsafe-secret-value"})
    assert status == {
        "configuration_valid": False,
        "active_capabilities": sorted(KNOWN_CAPABILITIES),
    }
    assert "unsafe-secret-value" not in str(status)


def test_gate_rechecks_configuration_and_recovers_without_cached_state(monkeypatch):
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, AI_PROVIDER)
    assert is_capability_stopped(AI_PROVIDER) is True

    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "")
    assert is_capability_stopped(AI_PROVIDER) is False


def test_readiness_and_cli_expose_only_safe_active_identifiers(
    app,
    client,
    monkeypatch,
):
    monkeypatch.setenv(
        ENVIRONMENT_VARIABLE,
        f"{STRIPE_CHECKOUT},{EXTERNAL_ACTIONS}",
    )

    response = client.get("/api/readiness")
    assert response.status_code == 200
    assert response.json == {
        "status": "degraded",
        "operator_safety_stop": {
            "configuration_valid": True,
            "active_capabilities": [EXTERNAL_ACTIONS, STRIPE_CHECKOUT],
        },
    }

    result = app.test_cli_runner().invoke(args=["operator-safety-stop-status"])
    assert result.exit_code == 0
    assert "configuration_valid: true" in result.output
    assert f"active_capabilities: {EXTERNAL_ACTIONS},{STRIPE_CHECKOUT}" in result.output

    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "do-not-echo-this")
    invalid = app.test_cli_runner().invoke(args=["operator-safety-stop-status"])
    assert invalid.exit_code != 0
    assert "do-not-echo-this" not in invalid.output
    assert ",".join(sorted(KNOWN_CAPABILITIES)) in invalid.output


def test_compose_passes_the_operator_stop_to_backend_and_workers():
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "OPERATOR_SAFETY_STOP: ${OPERATOR_SAFETY_STOP:-}" in compose
    assert "environment: *backend-environment" in compose


def test_llm_client_blocks_before_dispatch_and_recovers_by_toggle(monkeypatch):
    calls = []
    client = LLMClient(provider="groq")
    monkeypatch.setattr(
        client,
        "_generate_groq",
        lambda *_args: calls.append("provider") or "provider result",
    )
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, AI_PROVIDER)

    with pytest.raises(OperatorSafetyStopActive, match="No provider request was sent"):
        client._try_provider("groq", "prompt", None, None)
    assert calls == []

    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "")
    assert client._try_provider("groq", "prompt", None, None) == "provider result"
    assert calls == ["provider"]


def test_direct_insights_boundary_returns_fallback_without_groq_contact(monkeypatch):
    calls = []

    class ForbiddenGroq:
        def __init__(self, **_kwargs):
            calls.append("provider")

    monkeypatch.setenv("GROQ_API_KEY", "configured-for-unit-test")
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, AI_PROVIDER)
    monkeypatch.setattr('groq.Groq', ForbiddenGroq)

    report = InsightsReportService()._call_groq("private assessment prompt")

    assert report["_fallback"] is True
    assert calls == []


def test_direct_insights_rechecks_operator_stop_after_sdk_import(monkeypatch):
    import builtins
    from src.services.insights_report_service import InsightsPrompt
    calls = []

    class ForbiddenGroq:
        def __init__(self, **_kwargs):
            calls.append('provider')
            raise AssertionError('Operator stop changed while the SDK was importing')

    monkeypatch.setenv('LLM_PROVIDER', 'groq')
    monkeypatch.setenv('LLM_MODEL', 'llama-3.3-70b-versatile')
    monkeypatch.setenv('GROQ_API_KEY', 'configured-for-unit-test')
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, '')
    monkeypatch.setattr('groq.Groq', ForbiddenGroq)
    original_import = builtins.__import__

    def import_then_stop(name, *args, **kwargs):
        module = original_import(name, *args, **kwargs)
        if name == 'groq':
            calls.append('sdk-import')
            monkeypatch.setenv(ENVIRONMENT_VARIABLE, AI_PROVIDER)
        return module

    monkeypatch.setattr(builtins, '__import__', import_then_stop)
    report = InsightsReportService()._call_groq(InsightsPrompt('synthetic system', 'synthetic context'))
    assert report == {'_fallback': True}
    assert calls == ['sdk-import']


def test_stripe_stop_blocks_new_checkout_but_not_signed_webhook_reconciliation(
    monkeypatch,
):
    calls = {"checkout": 0, "webhook": 0}

    class FakeStripeClient:
        def __init__(self, _api_key):
            def create(_params=None, _options=None):
                calls["checkout"] += 1
                return {"id": "cs_test", "url": "https://checkout.example.test"}

            self.v1 = SimpleNamespace(
                checkout=SimpleNamespace(
                    sessions=SimpleNamespace(create=create),
                ),
            )

    class FakeWebhook:
        @staticmethod
        def construct_event(payload, signature, secret):
            calls["webhook"] += 1
            assert payload == b"{}"
            assert signature == "signature"
            assert secret == "whsec_test"
            return {
                "id": "evt_signed_reconciliation",
                "type": "checkout.session.completed",
                "livemode": False,
                "created": 1_700_000_000,
            }

    fake_stripe = SimpleNamespace(
        StripeClient=FakeStripeClient,
        Webhook=FakeWebhook,
    )
    monkeypatch.setattr(StripeCheckoutService, "_stripe", staticmethod(lambda: fake_stripe))
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_example")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "whsec_test")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://changepreneurship.example")
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, STRIPE_CHECKOUT)

    with pytest.raises(StripeCheckoutError, match="No checkout session was created"):
        StripeCheckoutService.create_session(1, 100)
    assert calls["checkout"] == 0

    event = StripeCheckoutService.construct_event(b"{}", "signature")
    assert event["type"] == "checkout.session.completed"
    assert calls["webhook"] == 1


def test_smtp_boundary_creates_no_attempt_and_makes_no_connection_when_stopped(
    app,
    monkeypatch,
):
    monkeypatch.setenv("ENCRYPTION_KEY", TEST_FERNET_KEY)
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, EXTERNAL_ACTIONS)
    monkeypatch.setattr(
        "src.services.email_smtp_executor._run_smtp_delivery_with_deadline",
        lambda *_args, **_kwargs: pytest.fail("SMTP must not be contacted"),
    )

    with app.app_context():
        user = User(
            username="operator-stop-email",
            email="operator-stop-email@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        record_consent(user.id, CATEGORY_ACCOUNT_CONN, True)
        record_consent(user.id, CATEGORY_OUTREACH, True)
        connection = ExternalConnection(
            user_id=user.id,
            platform="EMAIL",
            connection_status=STATUS_ACTIVE,
            permission_level=PERM_SEND,
            smtp_host="smtp.example.test",
            smtp_port=587,
            smtp_username="sender@example.test",
        )
        connection.access_token = "test-password"
        action = UserAction(
            user_id=user.id,
            action_type="SEND_VALIDATION_OUTREACH",
            approval_status="EXECUTING",
            action_data={
                "recipient_email": "recipient@example.test",
                "subject": "Subject",
                "message_body": "Message",
            },
        )
        db.session.add_all([connection, action])
        db.session.commit()

        with pytest.raises(OperatorSafetyStopActive, match="Complete it manually"):
            EmailSmtpExecutor().execute(
                action,
                user.id,
                connection_id=connection.id,
            )

        assert EmailSendLog.query.filter_by(action_id=action.id).count() == 0
        assert action.approval_status == "EXECUTING"


def test_user_execution_stays_approved_and_paused_when_stopped(
    app,
    monkeypatch,
):
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, EXTERNAL_ACTIONS)
    monkeypatch.setattr(
        user_action_module,
        "LIVE_EXECUTABLE_TYPES",
        {"SEND_VALIDATION_OUTREACH"},
    )
    monkeypatch.setattr(
        UserActionService,
        "_enqueue_live_action",
        staticmethod(lambda _action_id: True),
    )

    with app.app_context():
        user = User(
            username="operator-stop-action",
            email="operator-stop-action@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.commit()
        service = UserActionService()
        action = service.propose_action(
            user_id=user.id,
            action_type="SEND_VALIDATION_OUTREACH",
            action_data={
                "recipient_email": "recipient@example.test",
                "subject": "Reviewed subject",
                "message_body": "Message",
            },
        )
        digest = action.to_dict()["content_hash"]
        service.approve_action(
            action.id,
            user.id,
            acknowledged_content_hash=digest,
        )

        result = service.prepare_execution(
            action.id,
            user.id,
            acknowledged_content_hash=digest,
        )

        assert result["action"]["approval_status"] == "APPROVED"
        assert result["execution_policy"]["blocked_reason"] == "operator_safety_stop"
        assert result["artifact"]["artifact_type"] == "ACTION_EXECUTION_PAUSED"
        assert result["artifact"]["execution_pending"] is True
        assert result["artifact"]["provider_contacted"] is False
        assert result["artifact"]["retryable"] is True
        assert "resume through the queue" in result["artifact"]["message"]


def test_worker_leaves_stopped_approved_action_unclaimed_then_resumes(
    monkeypatch,
):
    class Action:
        id = 7
        user_id = 11
        action_type = "SANDBOX_OUTREACH"
        approval_status = "APPROVED"
        is_stale = False
        audit_trail = []
        result_data = None
        failure_reason = None
        execution_finished_at = None
        queued_at = object()

        def transition(self, status, actor="system", data=None):
            allowed = {
                "APPROVED": {"EXECUTING"},
                "EXECUTING": {"EXECUTED", "FAILED"},
            }
            if status not in allowed.get(self.approval_status, set()):
                return False
            self.approval_status = status
            self.audit_trail = [
                *self.audit_trail,
                {"event": status, "by": actor, "data": data or {}},
            ]
            return True

    calls = []
    action = Action()
    worker = ActionQueueWorker()
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, EXTERNAL_ACTIONS)
    monkeypatch.setattr(user_action_module, "LIVE_EXECUTABLE_TYPES", {"SANDBOX_OUTREACH"})
    monkeypatch.setattr(
        UserActionService,
        "_reconcile_live_execution",
        staticmethod(lambda *_args: None),
    )
    monkeypatch.setattr(
        UserActionService,
        "_run_live_executor",
        lambda *_args: calls.append("provider") or {"provider_receipt": "ok"},
    )
    monkeypatch.setattr(
        worker,
        "dequeue",
        lambda timeout: {"action_id": action.id, "attempt": 1},
    )
    monkeypatch.setattr(worker, "acknowledge", lambda _payload: True)

    paused = worker.run_once(
        handler=_live_action_handler,
        load_action=lambda _action_id: action,
        persist=lambda: None,
        timeout=1,
    )

    assert paused == "paused"
    assert action.approval_status == "APPROVED"
    assert action.audit_trail == []
    assert calls == []

    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "")
    resumed = worker.run_once(
        handler=_live_action_handler,
        load_action=lambda _action_id: action,
        persist=lambda: None,
        timeout=1,
    )

    assert resumed == "executed"
    assert action.approval_status == "EXECUTED"
    assert calls == ["provider"]


def test_worker_restores_payload_when_stop_activates_during_dequeue(monkeypatch):
    from src.services.action_queue_worker import PROCESSING_KEY, QUEUE_KEY

    class Redis:
        def __init__(self):
            self.queue = ['{"action_id": 7, "attempt": 1}']
            self.processing = []

        def brpoplpush(self, source, destination, timeout):
            assert source == QUEUE_KEY
            assert destination == PROCESSING_KEY
            raw = self.queue.pop()
            self.processing.insert(0, raw)
            monkeypatch.setenv(ENVIRONMENT_VARIABLE, EXTERNAL_ACTIONS)
            return raw

        def eval(self, _script, keys, *args):
            assert keys == 2
            processing_key, queue_key, raw, replacement = args
            assert processing_key == PROCESSING_KEY
            assert queue_key == QUEUE_KEY
            if raw not in self.processing:
                return 0
            self.processing.remove(raw)
            self.queue.insert(0, replacement)
            return 1

    redis = Redis()
    worker = ActionQueueWorker(redis)
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "")

    outcome = worker.run_once(
        handler=lambda *_args, **_kwargs: pytest.fail("handler must not run"),
        load_action=lambda _action_id: pytest.fail("loader must not run"),
        claim_action=lambda *_args: pytest.fail("claimer must not run"),
        persist=lambda: pytest.fail("persist must not run"),
        timeout=1,
    )

    assert outcome == "paused"
    assert redis.processing == []
    assert redis.queue == ['{"action_id": 7, "attempt": 1}']


def test_worker_defers_post_claim_stop_without_consuming_the_attempt(monkeypatch):
    class Action:
        id = 8
        user_id = 12
        action_type = "SANDBOX_OUTREACH"
        approval_status = "APPROVED"
        is_stale = False
        audit_trail = []
        result_data = None
        failure_reason = None
        execution_finished_at = None
        queued_at = object()

        def transition(self, status, actor="system", data=None):
            allowed = {
                "APPROVED": {"EXECUTING"},
                "EXECUTING": {"EXECUTED", "FAILED"},
            }
            if status not in allowed.get(self.approval_status, set()):
                return False
            self.approval_status = status
            self.audit_trail = [
                *self.audit_trail,
                {"event": status, "by": actor, "data": data or {}},
            ]
            return True

    action = Action()
    worker = ActionQueueWorker()
    calls = []
    claims = {"count": 0}
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "")
    monkeypatch.setattr(
        worker,
        "dequeue",
        lambda timeout: {"action_id": action.id, "attempt": 1},
    )
    monkeypatch.setattr(worker, "acknowledge", lambda _payload: True)
    monkeypatch.setattr(worker, "_schedule_retry_at", lambda *_args, **_kwargs: True)

    def claim(_action_id, attempt, idempotency_key, claim_token):
        claims["count"] += 1
        data = {
            "attempt": attempt,
            "idempotency_key": idempotency_key,
            "claim_token": claim_token,
        }
        if action.approval_status == "APPROVED":
            assert action.transition(
                "EXECUTING",
                actor="action_queue_worker",
                data=data,
            )
            monkeypatch.setenv(ENVIRONMENT_VARIABLE, EXTERNAL_ACTIONS)
        else:
            action.audit_trail = [
                *action.audit_trail,
                {"event": "EXECUTION_CLAIMED", "by": "action_queue_worker", "data": data},
            ]
        return action

    dependencies = {
        "handler": lambda *_args, **_kwargs: calls.append("provider") or {"ok": True},
        "load_action": lambda _action_id: action,
        "claim_action": claim,
        "verify_claim": lambda _action_id, attempt, token: (
            action
            if worker._claim_matches(action, attempt, token)
            else None
        ),
        "persist": lambda: None,
        "timeout": 1,
    }
    assert worker.run_once(**dependencies) == "paused"
    assert action.approval_status == "EXECUTING"
    assert action.failure_reason is None
    assert action.audit_trail[-1]["event"] == "RETRY_SCHEDULED"
    assert action.audit_trail[-1]["data"]["attempt"] == 1
    assert calls == []

    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "")
    assert worker.run_once(**dependencies) == "executed"
    assert claims["count"] == 2
    assert action.approval_status == "EXECUTED"
    assert calls == ["provider"]


def test_ai_route_source_does_not_log_tracebacks_or_return_raw_exceptions():
    source = (ROOT / "changepreneurship-backend/src/routes/ai_routes.py").read_text(
        encoding="utf-8"
    )
    insights_handler = source.split(
        "def get_insights_report():", 1
    )[1].split("def get_phase_summary():", 1)[0]
    assert "exc_info=True" not in insights_handler
    assert "'error': str(" not in insights_handler
    assert "'error': 'Unable to generate AI insights'" in insights_handler
